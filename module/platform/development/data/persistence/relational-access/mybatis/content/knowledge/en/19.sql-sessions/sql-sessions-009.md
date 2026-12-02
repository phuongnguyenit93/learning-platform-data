# Commit, rollback và đóng phiên đúng phạm vi

Một thao tác ghi thành công ở mức statement chưa đồng nghĩa dữ liệu đã commit. `commit` kết thúc giao dịch theo hướng chấp nhận thay đổi; `rollback` hủy phần thay đổi chưa commit trong giao dịch đó; `close` kết thúc việc sử dụng session và giải phóng tài nguyên theo cơ chế tích hợp.

Với MyBatis thuần, mã mở `SqlSession` thường chịu trách nhiệm quyết định commit/rollback và bảo đảm đóng phiên. Với MyBatis-Spring, transaction manager cùng `SqlSessionTemplate` sở hữu các bước này. Điều quan trọng là xác định đúng ai quản lý giao dịch và một đơn vị công việc gồm những statement nào.

## 1. Tách ba trách nhiệm trước khi viết mã

| Thao tác | Mục đích | Không nên hiểu thành |
|---|---|---|
| `commit()` | Chấp nhận thay đổi của giao dịch thuộc quyền session quản lý | Đóng session hoặc bảo đảm mọi tác vụ bên ngoài database cũng hoàn tất |
| `rollback()` | Hủy thay đổi chưa commit trong giao dịch hiện tại | Hoàn tác các giao dịch đã commit hoặc đặt lại mọi đối tượng Java |
| `close()` | Kết thúc vòng đời session, đóng các tài nguyên liên quan | Tự chấp nhận giao dịch vì khối mã không ném lỗi |

Luồng cơ bản của một đơn vị công việc MyBatis thuần:

```text
Mở session không auto-commit
    -> Lấy Mapper
    -> Thực hiện tất cả statement của nghiệp vụ
    -> Kiểm tra kết quả
    -> Thành công: commit
    -> Thất bại/hủy bỏ: rollback
    -> Luôn đóng session
```

Commit/rollback bằng API session phù hợp khi MyBatis đang quản lý transaction JDBC tương ứng. Nếu auto-commit bật hoặc transaction được một hệ thống bên ngoài quản lý, quyền quyết định có thể nằm ở nơi khác. Xem [Java API về transaction control](https://mybatis.org/mybatis-3/java-api.html#transaction-control-methods).

## 2. Auto-commit quyết định khả năng gom nhiều statement

Các cách mở session có ý nghĩa khác nhau:

```java
SqlSession session = sqlSessionFactory.openSession(false);
```

```java
SqlSession session = sqlSessionFactory.openSession(true);
```

Với transaction JDBC thông thường, `false` cho phép ứng dụng gom nhiều statement trước khi quyết định commit. `true` dùng auto-commit; một rollback phía sau không thể thu hồi những statement đã hoàn tất và được commit theo cơ chế đó.

`openSession()` mặc định tạo session không auto-commit trong cấu hình MyBatis thông thường, nhưng viết rõ `false` trong ví dụ nghiệp vụ giúp người đọc nhận biết ranh giới mong muốn.

Không bật auto-commit để “khỏi quên commit” cho nghiệp vụ nhiều bước cần nguyên tử. Đó là thay đổi hợp đồng giao dịch, không chỉ là một cách viết gọn hơn.

Các ví dụ tiếp theo giả định database, bảng và transaction manager hỗ trợ giao dịch như dự kiến. Một session Java không thể tự biến một tài nguyên không có khả năng rollback thành tài nguyên giao dịch.

## 3. Ví dụ: trừ tồn kho và tạo reservation phải cùng thành công

Giả sử có hai bảng:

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
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL
);
```

Nghiệp vụ gồm:

1. Trừ tồn kho nếu còn đủ số lượng.
2. Tạo bản ghi giữ hàng.
3. Chỉ chấp nhận thay đổi khi cả hai bước thành công.

Mapper tồn kho:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface InventoryMapper {
    @Update({
        "UPDATE inventory",
        "SET available = available - #{quantity}",
        "WHERE tenant_id = #{tenantId}",
        "  AND sku = #{sku}",
        "  AND available >= #{quantity}"
    })
    int decrease(@Param("tenantId") long tenantId,
                 @Param("sku") String sku,
                 @Param("quantity") int quantity);
}
```

Mapper reservation:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    @Insert({
        "INSERT INTO reservation (id, tenant_id, sku, quantity)",
        "VALUES (#{id}, #{tenantId}, #{sku}, #{quantity})"
    })
    int insert(@Param("id") long id,
               @Param("tenantId") long tenantId,
               @Param("sku") String sku,
               @Param("quantity") int quantity);
}
```

Hai Mapper cần được đăng ký trong cùng cấu hình/factory sử dụng cho nghiệp vụ. Ví dụ dùng định danh reservation do ứng dụng cung cấp và đầu vào số lượng phải dương.

## 4. Mẫu MyBatis thuần: một session, một quyết định commit

```java
package com.example.stock;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class ReservationService {
    private final SqlSessionFactory sqlSessionFactory;

    public ReservationService(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public void reserve(long reservationId, long tenantId,
                        String sku, int quantity) {
        if (reservationId <= 0 || tenantId <= 0
                || sku == null || sku.trim().isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Yêu cầu giữ hàng không hợp lệ");
        }

        try (SqlSession session =
                     sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                InventoryMapper inventory = session.getMapper(InventoryMapper.class);
                ReservationMapper reservations =
                        session.getMapper(ReservationMapper.class);

                int changed = inventory.decrease(tenantId, sku, quantity);
                if (changed != 1) {
                    throw new IllegalStateException("Không đủ tồn kho hoặc SKU không tồn tại");
                }

                int inserted = reservations.insert(
                        reservationId, tenantId, sku, quantity);
                if (inserted != 1) {
                    throw new IllegalStateException("Không tạo được reservation");
                }

                session.commit();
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

Mẫu này thể hiện rõ:

- Cả hai Mapper lấy từ cùng session.
- Dùng `SIMPLE` để kiểm tra số dòng ngay theo cách thực thi thông thường.
- Commit sau khi mọi statement và kiểm tra cần thiết đã thành công.
- Khi lỗi, cố gắng rollback và vẫn giữ nguyên lỗi ban đầu nếu rollback cũng lỗi.
- `try-with-resources` bảo đảm đóng session ở cả nhánh thành công và thất bại.

Trong ví dụ, nếu insert reservation vi phạm khóa chính sau khi tồn kho đã giảm, rollback phải đưa tồn kho về trạng thái trước nghiệp vụ. Không được bắt lỗi insert rồi coi phần giảm tồn kho là đã hoàn tất hợp lệ.

Không cần bắt exception chỉ để biến mọi lỗi thành một giá trị thành công. Nếu muốn chuyển lỗi hạ tầng thành lỗi miền ứng dụng, phải giữ quyết định rollback cùng nguyên nhân phù hợp.

## 5. Vì sao commit từng bước làm hỏng tính nguyên tử?

Mẫu sau chia nghiệp vụ thành hai phần đã bền vững độc lập:

```java
inventory.decrease(tenantId, sku, quantity);
session.commit();

reservations.insert(reservationId, tenantId, sku, quantity);
session.commit();
```

Nếu bước thứ hai thất bại, rollback sau đó không hủy lần giảm tồn kho đã commit ở bước đầu. Session vẫn là cùng một đối tượng Java nhưng giao dịch trước đã kết thúc.

Tương tự, nếu mỗi repository tự mở session và commit riêng, gọi chúng liên tiếp trong một service không tự tạo một giao dịch chung:

```text
Repository tồn kho -> session A -> commit
Repository giữ hàng -> session B -> lỗi
```

Ranh giới nên nằm ở tầng biết đầy đủ nghiệp vụ, thường là service. Nếu xử lý một import lớn theo từng chunk và chấp nhận mỗi chunk là một giao dịch riêng, hãy thiết kế hợp đồng đó rõ ràng; không mô tả toàn bộ import là “tất cả hoặc không có gì”.

## 6. Close là bắt buộc, nhưng không thay cho commit

Mẫu này không chấp nhận giao dịch chỉ vì khối mã chạy hết:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    session.getMapper(ReservationMapper.class)
            .insert(900L, 10L, "SKU-A", 2);
    // Thiếu commit cho nhánh được coi là thành công.
}
```

Trong mô hình JDBC do MyBatis quản lý, đóng session có thay đổi chưa commit thường dẫn đến rollback theo trạng thái giao dịch. Không dựa vào việc `close` sẽ tự lưu thay đổi.

MyBatis có cơ chế rollback khi session kết thúc mà công việc chưa được commit. Viết rollback tường minh khi đã biết nghiệp vụ thất bại vẫn giúp thể hiện ý định và xử lý lỗi trong phạm vi hiện tại. Việc cần bảo đảm ở mọi nhánh là session được đóng.

Với connection pool, đóng session/connection theo hợp đồng thường trả tài nguyên về pool, không nhất thiết đóng kết nối vật lý tới database. Dù vậy, đó vẫn là ranh giới kết thúc quyền sử dụng tài nguyên của mã hiện tại.

Không trả raw Mapper hoặc `Cursor` chưa tiêu thụ ra khỏi một khối session đã đóng. Đối tượng dữ liệu đã nạp đầy đủ có thể tồn tại lâu hơn; proxy hoặc luồng dữ liệu còn phụ thuộc session cần được quản lý khác.

## 7. Rollback chỉ tác động đúng giao dịch chưa commit

Rollback không tự hoàn tác:

- Các giao dịch trước đã commit.
- Một lời gọi HTTP, email hoặc file đã ghi bên ngoài database.
- Field Java đã nhận generated key hoặc đã được ứng dụng sửa trong bộ nhớ.
- Thay đổi trên một datasource khác không cùng giao dịch được quản lý.

Ví dụ `@SelectKey` hoặc generated keys đã gán `row.id`, sau đó nghiệp vụ rollback. Bản ghi có thể không được commit nhưng `row.id` trong Java vẫn còn. Không dùng việc field id khác null làm bằng chứng tạo thành công.

Nếu cần sự kiện chỉ được phát hành sau khi dữ liệu đã được chấp nhận, thiết kế ranh giới sau commit hoặc một cơ chế phù hợp như outbox theo yêu cầu ứng dụng. Không coi transaction database là một công cụ hoàn tác mọi tác dụng phụ.

Một lỗi khi gọi commit, đặc biệt lỗi kết nối, cũng không luôn cho ứng dụng biết chắc database đã chấp nhận hay chưa. Không tự retry toàn bộ thao tác ghi mà bỏ qua khả năng lần trước đã hoàn tất. Cần chính sách nhận diện yêu cầu và đối soát phù hợp nếu ca sử dụng có nguy cơ tạo trùng.

## 8. Khi nào có commit(true) và rollback(true)?

API có các biến thể:

```java
session.commit();
session.commit(true);
session.rollback();
session.rollback(true);
```

MyBatis theo dõi việc session có thay đổi qua các thao tác như `insert`, `update`, `delete` hoặc statement có thuộc tính đánh dấu dữ liệu bị ảnh hưởng phù hợp. Tham số `force` liên quan việc yêu cầu xử lý transaction ngay cả khi cơ chế theo dõi không nhận diện một thay đổi thông thường.

Ví dụ, nếu mã tự chạy JDBC qua connection của session, MyBatis có thể không theo dõi việc ghi theo cùng cách như Mapper. Khi đó cần hiểu trạng thái transaction và biến thể force phù hợp. Tuy nhiên, cách truy cập trực tiếp còn có thể bỏ qua cache hoặc quy tắc mapping; ưu tiên thực hiện ghi qua hợp đồng Mapper khi không có nhu cầu đặc biệt.

`force=true` không có nghĩa:

- Vượt qua transaction manager bên ngoài.
- Thu hồi các statement đã auto-commit.
- Chuyển các session độc lập thành một giao dịch chung.
- Bỏ qua lỗi ràng buộc dữ liệu.

Không thêm `true` vào mọi nơi để “chắc chắn hơn”. Trước hết xác định session có auto-commit không, ai sở hữu transaction và MyBatis có theo dõi đúng các thao tác ghi không.

## 9. Flush batch không đồng nghĩa commit

Với `ExecutorType.BATCH`, một số thao tác ghi được gom lại trước khi gửi thực thi. Có thể chủ động flush:

```java
List<BatchResult> results = session.flushStatements();
```

Flush làm việc với các statement đang xếp batch và cung cấp kết quả để kiểm tra. Nó không phải một ranh giới chấp nhận giao dịch độc lập như commit trong mô hình không auto-commit.

```text
Xếp các lệnh ghi
    -> flush: database thực thi các lệnh phù hợp
    -> kiểm tra kết quả
    -> commit: chấp nhận giao dịch
```

Một lỗi batch có thể xuất hiện khi flush, khi một truy vấn khiến batch được thực thi hoặc khi commit xử lý công việc còn lại. Vì vậy, phạm vi xử lý lỗi phải bao gồm cả các bước này, không chỉ từng lời gọi Mapper lúc xếp lệnh.

Sau flush, nếu giao dịch còn chưa commit và tài nguyên hỗ trợ rollback, các thay đổi vẫn thuộc phạm vi có thể bị hủy. Kiểm tra batch cần dựa trên kết quả batch cùng hành vi driver; không áp dụng trực tiếp số dòng trả ngay từ Mapper như executor `SIMPLE`.

## 10. Với Spring Boot, để transaction manager sở hữu giao dịch

Khi dùng Mapper được MyBatis-Spring quản lý, service không tự gọi commit/rollback/close lên session của framework.

Ví dụ ứng dụng đã cấu hình Mapper, datasource và transaction manager phù hợp:

```java
package com.example.stock;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringReservationService {
    private final InventoryMapper inventory;
    private final ReservationMapper reservations;

    public SpringReservationService(InventoryMapper inventory,
                                    ReservationMapper reservations) {
        this.inventory = inventory;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(long reservationId, long tenantId,
                        String sku, int quantity) {
        if (reservationId <= 0 || tenantId <= 0
                || sku == null || sku.trim().isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Yêu cầu giữ hàng không hợp lệ");
        }
        if (inventory.decrease(tenantId, sku, quantity) != 1) {
            throw new IllegalStateException("Không thể trừ tồn kho");
        }
        if (reservations.insert(reservationId, tenantId, sku, quantity) != 1) {
            throw new IllegalStateException("Không thể tạo reservation");
        }
    }
}
```

Ví dụ giả định lời gọi đi qua cơ chế proxy giao dịch của Spring và các Mapper dùng executor có hợp đồng số dòng như ví dụ. Transaction manager cần quản lý đúng datasource mà factory sử dụng.

Nếu phương thức tham gia một giao dịch bên ngoài, commit có thể chỉ xảy ra khi giao dịch bên ngoài hoàn tất, không nhất thiết ngay khi phương thức này trả về.

MyBatis-Spring không cho gọi thủ công `commit`, `rollback`, `close` trên session do Spring quản lý; các thao tác đó có thể ném `UnsupportedOperationException`. Ngoài một giao dịch Spring, các lời gọi dữ liệu qua tích hợp này được tự động commit theo cơ chế của nó, nên hai lời gọi Mapper liên tiếp không tự bảo đảm nguyên tử. Xem [tài liệu transaction của MyBatis-Spring](https://mybatis.org/spring/transactions.html).

## 11. Lỗi bị nuốt có thể làm thay đổi quyết định rollback

Trong mô hình khai báo của Spring, quy tắc rollback phụ thuộc exception và cấu hình. Mặc định thông thường rollback cho `RuntimeException` và `Error`; checked exception cần quy tắc phù hợp nếu cũng phải hủy giao dịch.

Ví dụ sau dễ làm mất ý định rollback:

```java
@Transactional
public void reserve(...) {
    try {
        // Ghi dữ liệu.
    } catch (RuntimeException e) {
        // Chỉ ghi log rồi trả về bình thường.
    }
}
```

Nếu không có cơ chế đánh dấu rollback và lỗi không được truyền ra, transaction interceptor có thể xem phương thức đã hoàn tất bình thường. Một số lỗi hạ tầng còn có thể đã đánh dấu transaction rollback-only, khiến biểu hiện cuối cùng khác; không nên dựa vào sự tình cờ đó.

Hãy chọn rõ chính sách: truyền exception phù hợp ra ngoài, cấu hình rollback cho exception nghiệp vụ cần thiết hoặc đánh dấu rollback-only bằng cơ chế transaction nếu thật sự phải bắt lỗi. Chi tiết quy tắc được mô tả trong [tài liệu rollback của Spring](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

Không tự mở một raw session trong phương thức `@Transactional` rồi mặc định nó tham gia cùng giao dịch với Mapper đã inject. Quyền quản lý tài nguyên phải nhất quán từ đầu đến cuối.

## 12. Giữ phạm vi session và giao dịch vừa đủ cho nghiệp vụ

Một phạm vi hợp lý thường gồm các statement cần cùng thành công hoặc cùng bị hủy. Không mở transaction trước một thao tác chờ người dùng lâu hoặc giữ session trong singleton để sử dụng qua nhiều request.

Session kéo dài có thể giữ tài nguyên và trạng thái cache cục bộ lâu hơn cần thiết. Commit/rollback và close cũng ảnh hưởng cache trong session; nhưng xóa cache không tương đương commit hay rollback.

Nếu dùng nhiều thread, không chia sẻ raw session để cố giữ một giao dịch. Giao dịch gắn với thread trong Spring thông thường không tự lan sang một task bất đồng bộ. Tác vụ khác cần ranh giới và tài nguyên riêng, hoặc một kiến trúc điều phối được thiết kế rõ cho yêu cầu đó.

Với nhiều datasource, một local transaction manager không tự cung cấp nguyên tử trên tất cả nguồn dữ liệu. Cần xác định chính xác phạm vi tài nguyên và giải pháp phù hợp, thay vì chỉ đặt nhiều Mapper vào cùng một phương thức service.

## 13. Kiểm chứng commit, rollback và close bằng kết nối độc lập

Một kiểm thử chỉ đọc lại trong chính session vừa ghi chưa chứng minh dữ liệu đã commit. Session đó có thể nhìn thấy thay đổi chưa commit hoặc trả dữ liệu từ cache cục bộ.

Nên kiểm tra bằng session/kết nối khác sau khi ranh giới giao dịch đã hoàn tất. Đồng thời, tránh để transaction bao ngoài của framework kiểm thử làm thay đổi thời điểm commit mà không nhận biết.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Trừ tồn kho và tạo reservation thành công | Sau commit, kết nối khác thấy đủ cả hai thay đổi |
| Insert reservation lỗi sau khi trừ tồn kho | Không còn thay đổi tồn kho đã commit từ lần thử đó |
| Không đủ tồn kho | Không tạo reservation |
| Thoát nhánh ghi thành công nhưng quên commit trong fixture thuần | Không coi close là thao tác lưu |
| Rollback sau khi generated key đã được gán | Database và trạng thái đối tượng Java được hiểu riêng |
| Batch flush thành công nhưng nghiệp vụ rollback | Không nhầm flush với commit |
| Lỗi rollback hoặc close | Giữ đủ thông tin lỗi gốc và tài nguyên không bị bỏ quên |
| Service Spring không có transaction chung | Phát hiện các lời gọi độc lập không bảo đảm nguyên tử |
| Transaction Spring có checked exception cần rollback | Quy tắc rollback được cấu hình và kiểm chứng đúng |

Mock Mapper không kiểm chứng được tính nguyên tử giữa hai statement hay việc connection được trả về pool. Các ca này cần chạy với cấu hình session, transaction manager và database phù hợp.

Quy tắc cần giữ là một quyết định commit cho một đơn vị công việc được xác định rõ, rollback khi đơn vị đó không được chấp nhận và luôn đóng tài nguyên do mình mở. Với Spring, chuyển quyền quyết định cho transaction manager và sử dụng Mapper theo cùng mô hình quản lý để các thao tác dữ liệu giữ được hành vi nhất quán.