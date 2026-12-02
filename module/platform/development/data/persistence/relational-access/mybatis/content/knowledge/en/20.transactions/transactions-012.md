# Thiết kế thử lại giao dịch có kiểm soát và thao tác lũy đẳng

Thử lại giao dịch hữu ích khi lỗi có tính tạm thời, chẳng hạn một giao dịch bị từ chối do xung đột tuần tự hóa hoặc deadlock. Nhưng retry cũng có thể làm lặp thay đổi dữ liệu nếu lần trước đã commit mà ứng dụng không nhận được phản hồi, hoặc nếu một tác dụng phụ ngoài database bị chạy lại.

Thiết kế đúng cần hai hợp đồng bổ sung nhau: **retry có kiểm soát** quyết định khi nào được chạy lại và chạy lại phạm vi nào; **lũy đẳng** giúp nhiều lần thực hiện cùng một yêu cầu logic không tạo thêm hiệu ứng ngoài ý định. MyBatis thực thi SQL và quản lý session theo cấu hình, không tự suy ra hai hợp đồng này từ tên Mapper.

## 1. Phân biệt ba tình huống trước khi retry

| Tình huống | Ví dụ | Hướng xử lý |
|---|---|---|
| Transaction chắc chắn bị hủy bởi lỗi tạm thời đã nhận diện | Serialization failure | Có thể thử lại toàn bộ nghiệp vụ trong transaction mới |
| Lỗi không thể tự hết bằng retry | Đầu vào sai, không đủ tồn kho, thiếu quyền | Trả lỗi nghiệp vụ/cấu hình, không lặp vô ích |
| Kết quả commit chưa rõ | Mất kết nối khi chờ xác nhận commit | Đối soát hoặc phát lại bằng khóa lũy đẳng theo giao thức đã thiết kế |

Không coi mọi `SQLException`, `PersistenceException` hoặc `DataAccessException` là retryable. Những nhóm exception đó chứa nhiều nguyên nhân khác nhau.

Với PostgreSQL, SQLSTATE `40001` biểu thị serialization failure; `40P01` là deadlock detected. Chúng là những ứng viên cần có chính sách retry phù hợp. Unique violation không mặc nhiên là lỗi tạm thời; nó có thể là dữ liệu nghiệp vụ đã tồn tại. Xem [hướng dẫn retry của PostgreSQL](https://www.postgresql.org/docs/current/mvcc-serialization-failure-handling.html).

Các hệ quản trị khác có mã và semantics riêng. Không sao chép nguyên allowlist PostgreSQL sang MySQL hoặc SQL Server rồi kết luận chính sách đã đúng.

## 2. Retry toàn bộ quyết định nghiệp vụ trong transaction mới

Một luồng đọc rồi ghi:

```text
Đọc dữ liệu hiện tại
    -> Kiểm tra điều kiện
    -> Tính giá trị cần ghi
    -> Ghi dữ liệu
    -> Commit
```

Nếu transaction bị từ chối do cạnh tranh, chỉ chạy lại statement cuối có thể tiếp tục sử dụng quyết định đã tính từ dữ liệu cũ. Lần thử mới phải thực hiện lại những phần logic cần dựa trên trạng thái hiện tại.

```text
Attempt 1: mở session -> đọc/kiểm tra/ghi -> lỗi -> rollback -> close
Chờ ngoài transaction
Attempt 2: mở session mới -> đọc/kiểm tra/ghi lại -> commit -> close
```

Không chạy vòng lặp retry bên trong một transaction đã bị lỗi hoặc đã đánh dấu rollback-only. Không giữ cùng raw Mapper, executor hoặc snapshot qua các lần thử.

Dữ liệu nhận dạng **yêu cầu logic** phải ổn định, còn các quyết định phụ thuộc trạng thái database cần được tính lại. Đây là hai loại dữ liệu khác nhau.

## 3. Lũy đẳng không đồng nghĩa chỉ gọi một lần

Giả sử một yêu cầu giữ hàng có khóa `REQ-123`:

```text
Lần đầu: giữ 2 sản phẩm -> tạo reservation 900.
Lần phát lại cùng yêu cầu: trả reservation 900, không giữ thêm 2 sản phẩm.
```

Hệ thống vẫn có thể nhận nhiều lần gọi. Điều được bảo vệ là hiệu ứng nghiệp vụ và kết quả của cùng yêu cầu, không phải số lần mạng hay phương thức Java được gọi.

Một phép gán cố định có thể có tính lũy đẳng ở mức dữ liệu:

```sql
UPDATE profile SET display_name = ? WHERE id = ?;
```

Nhưng toàn bộ nghiệp vụ đi kèm có thể không lũy đẳng nếu mỗi lần lại ghi thêm audit, tăng version, gửi thông báo hoặc tạo một đối tượng mới. Cần xác định ranh giới hiệu ứng mà hợp đồng muốn bảo vệ.

Một phép giảm tồn kho tương đối không lũy đẳng nếu thực hiện lại không có nhận diện yêu cầu:

```sql
UPDATE inventory SET available = available - 2 WHERE ...;
```

Do đó, retry cần phối hợp với một cơ chế chống thực hiện lặp khi có khả năng phát lại cùng yêu cầu.

## 4. Ví dụ PostgreSQL: dùng unique key cho yêu cầu giữ hàng

Schema minh họa:

```sql
CREATE TABLE inventory (
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_key VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    UNIQUE (tenant_id, request_key)
);
```

`request_key` được tạo cho một yêu cầu logic và giữ nguyên qua retry hoặc phát lại. Nó được giới hạn trong tenant để không trộn kết quả giữa các đơn vị dữ liệu.

Thuật toán trong một transaction:

1. Thử tạo reservation với khóa yêu cầu.
2. Nếu khóa đã tồn tại, đọc kết quả đã lưu, kiểm tra payload tương ứng và trả lại.
3. Nếu tạo mới, trừ tồn kho bằng SQL có điều kiện.
4. Commit cả reservation và thay đổi tồn kho cùng nhau.
5. Nếu không đủ tồn kho hoặc lỗi, rollback transaction mới đó.

Bản ghi reservation được insert trước nhưng chưa được coi là thành công bền vững cho tới commit. Nếu bước trừ tồn kho thất bại, rollback hủy cả bản ghi vừa tạo.

Ví dụ lưu kết quả **thành công đã commit**. Nó không lưu mọi lỗi nghiệp vụ như “không đủ tồn kho” để phát lại cùng phản hồi mãi mãi. Nếu sản phẩm cần lưu cả kết quả thất bại, phải mở rộng mô hình trạng thái và hợp đồng phản hồi một cách riêng biệt.

## 5. Mapper thể hiện rõ quyền thực hiện và quyền phát lại

Đầu vào dùng Java 17:

```java
package com.example.reservations;

public record ReserveRequest(
        long reservationId,
        long tenantId,
        String requestKey,
        String sku,
        int quantity) {
    public ReserveRequest {
        if (reservationId <= 0 || tenantId <= 0 || quantity <= 0
                || requestKey == null || requestKey.isBlank()
                || requestKey.length() > 80 || sku == null || sku.isBlank()
                || sku.length() > 100) {
            throw new IllegalArgumentException("Yêu cầu giữ hàng không hợp lệ");
        }
    }
}
```

Kết quả đọc lại:

```java
package com.example.reservations;

public record ReservationRow(Long id, String sku, Integer quantity) {
}
```

Mapper PostgreSQL:

```java
package com.example.reservations;

import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ReservationMapper {
    @Insert({
        "INSERT INTO reservation (id, tenant_id, request_key, sku, quantity)",
        "VALUES (#{request.reservationId}, #{request.tenantId},",
        "        #{request.requestKey}, #{request.sku}, #{request.quantity})",
        "ON CONFLICT (tenant_id, request_key) DO NOTHING"
    })
    int insertIfAbsent(@Param("request") ReserveRequest request);

    @Select({
        "SELECT id, sku, quantity FROM reservation",
        "WHERE tenant_id = #{tenantId} AND request_key = #{requestKey}"
    })
    @Options(useCache = false)
    @ConstructorArgs({
        @Arg(column = "id", javaType = Long.class, id = true),
        @Arg(column = "sku", javaType = String.class),
        @Arg(column = "quantity", javaType = Integer.class)
    })
    ReservationRow findByRequestKey(@Param("tenantId") long tenantId,
                                    @Param("requestKey") String requestKey);

    @Update({
        "UPDATE inventory SET available = available - #{quantity}",
        "WHERE tenant_id = #{tenantId} AND sku = #{sku}",
        "  AND available >= #{quantity}"
    })
    int decrease(@Param("tenantId") long tenantId,
                 @Param("sku") String sku,
                 @Param("quantity") int quantity);
}
```

`ON CONFLICT` chỉ xử lý xung đột trên khóa yêu cầu đã nêu. Một lỗi khóa chính khác hoặc constraint khác không bị mặc định coi là cùng một yêu cầu. Cú pháp này là của PostgreSQL; xem [tài liệu INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).

Không thay unique constraint bằng một lần `SELECT` trước insert. Hai giao dịch có thể cùng thấy “chưa tồn tại”; database cần bảo vệ tính duy nhất khi chúng cạnh tranh.

## 6. Một attempt phải hoàn tất transaction trước khi trả kết quả

```java
package com.example.reservations;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public class ReservationAttempt {
    private final SqlSessionFactory sqlSessionFactory;

    public ReservationAttempt(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public long execute(ReserveRequest request) {
        Objects.requireNonNull(request);

        try (SqlSession session = sqlSessionFactory.openSession(
                ExecutorType.SIMPLE, TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                ReservationMapper mapper = session.getMapper(ReservationMapper.class);
                int inserted = mapper.insertIfAbsent(request);
                long resultId;

                if (inserted == 0) {
                    ReservationRow existing = mapper.findByRequestKey(
                            request.tenantId(), request.requestKey());
                    if (existing == null) {
                        throw new IllegalStateException("Không đọc được kết quả yêu cầu đã tồn tại");
                    }
                    if (!existing.sku().equals(request.sku())
                            || existing.quantity() != request.quantity()) {
                        throw new IllegalArgumentException(
                                "Khóa yêu cầu đã được dùng cho nội dung khác");
                    }
                    resultId = existing.id();
                } else if (inserted == 1) {
                    if (mapper.decrease(request.tenantId(), request.sku(),
                            request.quantity()) != 1) {
                        throw new IllegalStateException("Không đủ tồn kho hoặc SKU không tồn tại");
                    }
                    resultId = request.reservationId();
                } else {
                    throw new IllegalStateException("Số dòng insert không phù hợp");
                }

                session.commit();
                return resultId;
            } catch (RuntimeException | Error failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Ví dụ giả định MyBatis thuần dùng transaction JDBC, schema và Mapper đã được cấu hình đúng. `SIMPLE` cho phép kiểm tra số dòng ngay theo cách thực thi thông thường.

READ COMMITTED là một phần hợp đồng của mẫu PostgreSQL này: khi `ON CONFLICT DO NOTHING` gặp khóa yêu cầu do giao dịch khác tạo, statement có thể chờ kết quả của giao dịch đó; lần SELECT tiếp theo đọc bản ghi đã commit nếu nhánh xung đột được chọn. Nếu dùng isolation khác, cần kiểm chứng snapshot và cơ chế retry tương ứng.

Trong cửa sổ cho phép phát lại, bản ghi kết quả phải được giữ ổn định theo chính sách ứng dụng; không xóa/chỉnh reservation tùy ý rồi kỳ vọng khóa yêu cầu vẫn luôn trả cùng kết quả. Hệ thống phức tạp thường cần một bản ghi lũy đẳng riêng lưu kết quả độc lập với vòng đời đối tượng nghiệp vụ.

`reservationId` là ứng viên do ứng dụng cấp trước khi attempt chạy. Nếu cùng request key đã thành công với một id khác, nhánh phát lại trả **id đã lưu**, không trả id ứng viên mới. Payload so sánh phải gồm đủ những thuộc tính có ý nghĩa nghiệp vụ; ví dụ nhỏ này chỉ có SKU và số lượng.

## 7. Vòng retry có allowlist, giới hạn và backoff ngoài transaction

Một khung retry minh họa cho lỗi PostgreSQL đã nhận diện:

```java
package com.example.reservations;

import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class PgTransactionRetry {
    private PgTransactionRetry() {}

    public static <T> T run(Supplier<T> freshTransactionAttempt) {
        int maxAttempts = 3; // Bao gồm lần đầu.
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

        for (int attempt = 1; ; attempt++) {
            try {
                return freshTransactionAttempt.get();
            } catch (RuntimeException failure) {
                if (!isRetryablePgFailure(failure) || attempt >= maxAttempts) {
                    throw failure;
                }

                long remaining = deadline - System.nanoTime();
                long capMillis = Math.min(500L, 50L << (attempt - 1));
                long delayMillis = ThreadLocalRandom.current().nextLong(capMillis + 1);
                if (remaining <= 0
                        || TimeUnit.MILLISECONDS.toNanos(delayMillis) >= remaining) {
                    throw failure;
                }

                try {
                    Thread.sleep(delayMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    IllegalStateException cancelled = new IllegalStateException(
                            "Đã ngừng chờ thử lại giao dịch", interrupted);
                    cancelled.addSuppressed(failure);
                    throw cancelled;
                }
                if (System.nanoTime() >= deadline) {
                    throw failure;
                }
            }
        }
    }

    private static boolean isRetryablePgFailure(Throwable failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof SQLException sqlException) {
                for (SQLException sql = sqlException; sql != null;
                        sql = sql.getNextException()) {
                    String state = sql.getSQLState();
                    if ("40001".equals(state) || "40P01".equals(state)) {
                        return true;
                    }
                }
            }
        }
        return false;
    }
}
```

Cách kết hợp:

```java
ReserveRequest request = new ReserveRequest(
        900L, 10L, "REQ-123", "SKU-A", 2);

long reservationId = PgTransactionRetry.run(() -> attemptService.execute(request));
```

Mỗi `execute` mở và kết thúc session của nó. Khi vòng retry đi tới bước chờ, transaction trước đã được rollback/đóng theo contract của attempt.

Khung này là chính sách nhỏ cho database đã nêu. Nó không retry mọi lỗi kết nối, không retry lỗi nghiệp vụ và không coi mọi unique violation là tạm thời. Ngân sách hai giây kiểm soát việc bắt đầu lần thử tiếp theo và chờ; nó không tự ngắt một statement đang chạy. Cần cấu hình timeout statement/transaction cùng giới hạn thời gian cấp trên để có ngân sách thực thi phù hợp.

Backoff có jitter giúp các tác vụ vừa xung đột không đồng loạt chạy lại đúng một thời điểm. Giới hạn số lần giúp tránh một vòng lặp vô tận khi nguyên nhân chưa được giải quyết.

## 8. Với Spring, đặt retry bên ngoài ranh giới transaction của mỗi attempt

Mẫu dễ sai:

```java
@Transactional
public void process() {
    for (...) {
        // Gặp lỗi transaction rồi thử tiếp trong cùng phạm vi này.
    }
}
```

Một transaction đã lỗi hoặc rollback-only không trở thành sạch chỉ vì vòng lặp chạy tiếp. Retry phải bao quanh một attempt có ranh giới transaction phù hợp, không nằm trong chính transaction đang được retry.

Có thể dùng một bean riêng có method transaction được gọi qua proxy, hoặc `TransactionTemplate` để mỗi lần callback thực hiện một transaction theo cấu hình đã chọn. Nếu đang có transaction bên ngoài, propagation mặc định có thể làm các attempt cùng tham gia phạm vi đó; phải kiểm soát hợp đồng để thực sự có transaction mới cho từng attempt.

Không thêm `REQUIRES_NEW` tùy ý rồi bỏ qua việc nó commit độc lập với nghiệp vụ ngoài. Nếu chủ đích là retry một đơn vị công việc riêng, ranh giới này cần được thiết kế và kiểm chứng cùng tài nguyên pool. Cách quản lý transaction bằng callback được mô tả trong [tài liệu TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

Exception từ MyBatis-Spring có thể được chuyển/bọc. Bộ phân loại lỗi cần dựa trên mã nguyên nhân được bảo tồn và đường tích hợp thực tế, không so khớp chuỗi thông báo đã dịch.

## 9. Kết quả commit chưa rõ cần khóa yêu cầu và đối soát

Giả sử database đã commit reservation `900`, nhưng kết nối mất trước khi ứng dụng nhận xác nhận. Nếu ứng dụng tạo một yêu cầu logic mới và lại giảm tồn kho, hiệu ứng bị lặp.

Phát lại với cùng `(tenant_id, request_key)` cho phép nhận ra kết quả trước đó. Nếu lần trước đã commit, nhánh xung đột đọc kết quả; nếu lần trước rollback, lần mới có thể thực hiện công việc. Đây là lý do cần lưu dấu nhận dạng cùng thay đổi nghiệp vụ trong cùng transaction.

Tuy vậy, không nên mặc định mọi lỗi mạng có thể tự retry ngay. Cần xem trạng thái yêu cầu, deadline, chính sách phản hồi chưa xác định và cách client/worker đối soát. Ví dụ vòng retry phía trên chỉ cho phép hai nhóm SQLSTATE đã nêu; nó không tự phân loại tất cả lỗi commit không rõ kết quả.

Một câu trả lời “chưa xác định, có thể kiểm tra lại bằng request key” có thể đúng hơn việc báo chắc chắn thất bại rồi để người dùng tạo yêu cầu mới không liên quan.

## 10. Giới hạn của khóa lũy đẳng cần được công bố

Một hợp đồng lũy đẳng đầy đủ cần xác định:

| Nội dung | Câu hỏi cần quyết định |
|---|---|
| Phạm vi khóa | Theo tenant, người gọi, loại thao tác hay toàn hệ thống? |
| Payload | Cùng khóa nhưng nội dung khác thì từ chối thế nào? |
| Kết quả lưu | Lưu id, mã phản hồi hay toàn bộ dữ liệu phản hồi? |
| Thời hạn | Khóa được giữ bao lâu và sau khi hết hạn có được tạo hiệu ứng mới không? |
| Trạng thái đang xử lý | Lời gọi đồng thời chờ, trả trạng thái hay tiếp tục đối soát? |
| Kết quả thất bại | Có lưu lỗi nghiệp vụ để phát lại cùng kết quả không? |
| Thay đổi về sau | Hủy đối tượng hoặc sửa dữ liệu có làm mất lịch sử yêu cầu không? |

Không dùng một cache trong bộ nhớ của một instance thay unique constraint hoặc kho lưu trữ bền vững khi nhiều instance có thể nhận cùng yêu cầu. Cache có thể hỗ trợ tốc độ, nhưng không tự bảo vệ khi process restart hoặc yêu cầu chạy đồng thời ở nơi khác.

Cũng không để request key vô tình được tái tạo cho mỗi attempt. Khóa mới khiến hệ thống coi đó là yêu cầu mới dù người gọi chỉ đang thử lại.

## 11. Tác dụng phụ ngoài database không được chạy lặp tùy ý

Trong callback retry, tránh gửi thông báo, ghi file hoặc gọi một API tạo hiệu ứng mà không có cơ chế chống lặp riêng. Rollback database không thu hồi tác dụng phụ đã xảy ra.

Có thể ghi một outbox event cùng transaction nghiệp vụ, rồi worker phát hành sau commit. Worker và nơi nhận vẫn cần nhận diện event/request để chịu được giao hàng lặp. “Sau commit” không đồng nghĩa bên nhận chắc chắn chỉ thấy một lần.

Nếu một API ngoài hỗ trợ idempotency key, cần giữ khóa và payload theo đúng hợp đồng của API đó. Không suy ra cơ chế unique key trong database cục bộ tự bảo vệ mọi hệ thống bên ngoài.

## 12. Tránh nhân số lần thử giữa nhiều tầng

Một hệ thống có gateway thử ba lần, service thử ba lần và tác vụ nền lại thử ba lần có thể tạo nhiều lần thực thi hơn người thiết kế một tầng dự kiến.

Cần chọn nơi sở hữu retry của một lỗi, chia sẻ ngân sách thời gian và giữ khóa yêu cầu xuyên các lần phát lại. Các số đo nên gồm request key/correlation id phù hợp, số attempt, nhóm lỗi, thời gian backoff, thời gian transaction và kết quả cuối.

Không chỉ đếm “retry thành công”. Tỷ lệ retry cao có thể cho thấy tài nguyên nóng, transaction dài, thứ tự khóa chưa tốt hoặc thiếu một constraint/giao thức ghi phù hợp. Retry là một phần xử lý cạnh tranh, không thay thế việc giảm nguyên nhân.

## 13. Kiểm chứng bằng lỗi và cạnh tranh có chủ đích

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Cùng khóa, cùng payload được gọi hai lần | Cùng kết quả, tồn kho chỉ giảm một lần |
| Hai lời gọi đồng thời cùng khóa | Unique constraint cùng transaction ngăn hiệu ứng kép |
| Cùng khóa, payload khác | Bị từ chối, không dùng lại kết quả cho nội dung khác |
| Lỗi sau insert reservation nhưng trước commit | Không có reservation thành công hoặc tồn kho giảm riêng lẻ |
| Serialization failure/deadlock được mô phỏng đúng database | Attempt cũ kết thúc, attempt mới đọc/ghi lại toàn bộ logic |
| Không đủ tồn kho | Không bị vòng retry kỹ thuật lặp vô ích |
| Commit thành công nhưng phản hồi bị mất | Phát lại cùng khóa có thể tìm kết quả đã lưu |
| Hết số lần hoặc deadline | Dừng thử lại và báo trạng thái phù hợp |
| Thread bị interrupt trong backoff | Dừng chờ, bảo tồn tín hiệu interrupt |
| Worker phát outbox lặp | Nơi nhận/consumer không tạo hiệu ứng ngoài hợp đồng |

Các ca về deadlock, SQLSTATE, snapshot và commit cần môi trường database/driver phù hợp. Mock Mapper có thể kiểm tra một phần luồng điều khiển nhưng không chứng minh unique key và hai transaction thật sự phối hợp đúng.

Khi kiểm tra dữ liệu cuối, dùng session/kết nối độc lập sau khi ranh giới transaction đã hoàn tất. Quan sát cả dữ liệu nghiệp vụ lẫn dấu nhận dạng yêu cầu để phát hiện những trường hợp đã trả kết quả đúng nhưng vẫn tạo hiệu ứng lặp.

Một thiết kế retry tốt có phạm vi, allowlist lỗi và ngân sách rõ; một thiết kế lũy đẳng tốt giữ nhận dạng cùng kết quả của yêu cầu trong một hợp đồng bền vững. Kết hợp hai phần đó với session mới cho mỗi attempt giúp ứng dụng MyBatis xử lý cạnh tranh và phát lại mà vẫn kiểm soát được SQL cùng hiệu ứng nghiệp vụ.