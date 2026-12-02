# Thử lại toàn giao dịch khi xung đột có thể phục hồi

Một số xung đột đồng thời có thể được giải quyết bằng cách chạy lại công việc: deadlock, serialization failure hoặc một kiểm tra version cho biết dữ liệu đã thay đổi trước khi cập nhật. Nhưng thao tác cần thử lại thường là **toàn bộ giao dịch**, gồm đọc dữ liệu, đánh giá điều kiện và ghi thay đổi, chứ không chỉ câu SQL cuối cùng bị lỗi.

Vòng retry phải nằm ngoài ranh giới transaction của mỗi lần thử. Khi một attempt thất bại, transaction đó cần được kết thúc và tài nguyên được giải phóng trước khi attempt mới bắt đầu. Việc bắt lỗi rồi lặp lại trong cùng session/transaction có thể tiếp tục dùng trạng thái đã hỏng hoặc dữ liệu đã cũ.

## 1. Phân biệt lỗi có thể thử lại và lỗi nghiệp vụ

| Loại thất bại | Cách xử lý thường phù hợp |
|---|---|
| Deadlock mà DB hủy một transaction | Có thể retry toàn transaction với giới hạn |
| Serialization failure | Có thể retry toàn transaction theo semantics của DB |
| Optimistic conflict của một phép tính có thể đánh giá lại | Có thể đọc lại và retry nếu nghiệp vụ cho phép |
| Không đủ tồn kho theo trạng thái mới | Trả lỗi nghiệp vụ; không retry mù |
| Dữ liệu không hợp lệ, SQL sai, thiếu quyền | Sửa đầu vào/cấu hình/mã; retry không giải quyết |
| Unique key đã thuộc một yêu cầu khác | Xử lý conflict/idempotency theo hợp đồng |
| Mất kết nối quanh commit, kết quả chưa rõ | Đối chiếu hoặc dùng idempotency; không tự coi là chắc chắn rollback |

Không bắt mọi `RuntimeException`, `DataAccessException` hoặc lỗi có tên “transient” rồi chạy lại vô điều kiện. Cần phân loại dựa trên cơ chế DB/driver và ý nghĩa nghiệp vụ.

Một lỗi optimistic khi người dùng gửi một phiên bản form cũ có thể phải trả conflict để họ xem lại, thay vì tự ghi đè sau khi đọc version mới. Khả năng retry là một quyết định nghiệp vụ, không chỉ là đặc điểm kỹ thuật của exception.

## 2. Vì sao phải đọc lại dữ liệu?

Ví dụ một giao dịch muốn giữ 3 sản phẩm:

```text
Attempt 1:
  Đọc tồn kho = 5, version = 10
  Giao dịch khác thay đổi tồn kho
  UPDATE ... WHERE version = 10 -> không cập nhật
```

Nếu chỉ lặp lại cùng UPDATE với version 10, điều kiện vẫn cũ. Nếu thay version nhưng giữ nguyên mọi quyết định đã tính, ứng dụng có thể bỏ qua sự thay đổi nghiệp vụ.

Attempt mới cần:

```text
Transaction mới
  -> đọc tồn kho/version mới
  -> kiểm tra còn đủ 3 không
  -> tính quyết định phù hợp
  -> cập nhật có kiểm soát
  -> commit
```

Nếu tồn kho mới chỉ còn 1, kết quả đúng là thất bại nghiệp vụ, không phải tiếp tục retry cho đến khi được phép trừ âm.

## 3. Mẫu sai: vòng retry nằm trong @Transactional

```java
@Transactional
public void reserve(Command command) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            executeBusinessSteps(command);
            return;
        } catch (RuntimeException ex) {
            if (!isRetryable(ex)) {
                throw ex;
            }
        }
    }
}
```

Các lần lặp trong thân phương thức này thường vẫn ở cùng transaction do proxy ngoài tạo. Sau lỗi:

- DB có thể yêu cầu rollback trước khi cho chạy tiếp.
- Transaction có thể đã rollback-only.
- Local cache hoặc trạng thái executor có thể không phù hợp để tái sử dụng.
- Những thay đổi trước câu lệnh lỗi có thể vẫn đang thuộc transaction cũ.

Ngay cả khi một DB cho tiếp tục sau một loại lỗi cụ thể, đây không phải cấu trúc retry transaction dùng chung đúng đắn.

## 4. Cấu trúc phù hợp: coordinator ngoài, worker transaction bên trong

```mermaid
flowchart TD
    C[Coordinator không có transaction] --> A[Bắt đầu attempt qua bean worker]
    A --> T[Transaction mới]
    T --> R[Đọc, kiểm tra, ghi]
    R --> Q{Hoàn tất thành công?}
    Q -->|Có| S[Commit và trả thành công]
    Q -->|Không| B[Rollback và giải phóng tài nguyên]
    B --> E{Lỗi được phép retry và còn ngân sách?}
    E -->|Không| F[Trả thất bại]
    E -->|Có| W[Chờ backoff ngoài transaction]
    W --> A
```

Worker phải được gọi qua bean proxy Spring. Gọi `this.executeOnce()` trong cùng một bean không tự tạo ranh giới transaction mới trong mô hình proxy thông thường.

Phần catch của coordinator phải bao phủ cả lời gọi proxy, vì lỗi có thể xuất hiện khi commit sau khi thân worker đã trả về.

## 5. Một mapper optimistic phù hợp với ví dụ retry

Schema giả định có:

```text
stock(
  product_id: khóa chính,
  available_quantity: số lượng không âm,
  version: số phiên bản không null
)
```

Mapper:

```java
public interface StockMapper {
    StockRow findForAttempt(
        @org.apache.ibatis.annotations.Param("productId") long productId
    );

    int decreaseWithVersion(
        @org.apache.ibatis.annotations.Param("productId") long productId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity,
        @org.apache.ibatis.annotations.Param("expectedVersion") long version
    );
}
```

XML:

```xml
<mapper namespace="com.example.stock.StockMapper">
    <resultMap id="stockMap" type="com.example.stock.StockRow">
        <id property="productId" column="product_id"/>
        <result property="availableQuantity" column="available_quantity"/>
        <result property="version" column="version"/>
    </resultMap>

    <select id="findForAttempt" resultMap="stockMap" useCache="false">
        SELECT product_id, available_quantity, version
        FROM stock
        WHERE product_id = #{productId}
    </select>

    <update id="decreaseWithVersion">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity},
            version = version + 1
        WHERE product_id = #{productId}
          AND version = #{expectedVersion}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`StockRow` có accessor phù hợp cho các thuộc tính trên. Statement đọc không dùng cache cấp hai để attempt mới đọc dữ liệu theo transaction của chính nó. Session mới cũng tránh mang local cache của attempt trước sang.

Ví dụ giả định executor thực thi DML ngay, chẳng hạn SIMPLE. Với BATCH, giá trị trả về từ phương thức update chưa chắc là số dòng ảnh hưởng cuối cùng; cần thiết kế điểm flush và phát hiện lỗi khác.

## 6. Worker thực thi đúng một attempt

Command có thể dùng record bất biến trong Java hỗ trợ record:

```java
public record ReserveCommand(long productId, int quantity) {
}
```

Exception phân loại conflict kỹ thuật của ví dụ:

```java
public class RetryableStockConflict extends RuntimeException {
    public RetryableStockConflict(long productId) {
        super("Tồn kho thay đổi trong lúc xử lý sản phẩm " + productId);
    }
}
```

Worker:

```java
@org.springframework.stereotype.Service
public class StockAttemptService {
    private final StockMapper mapper;

    public StockAttemptService(StockMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void reserveOnce(ReserveCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("quantity phải lớn hơn 0");
        }

        StockRow current = mapper.findForAttempt(command.productId());
        if (current == null) {
            throw new IllegalStateException("Không có hàng tồn kho");
        }
        if (current.getAvailableQuantity() < command.quantity()) {
            throw new IllegalStateException("Không đủ tồn kho");
        }

        int changed = mapper.decreaseWithVersion(
            command.productId(), command.quantity(), current.getVersion()
        );
        if (changed != 1) {
            throw new RetryableStockConflict(command.productId());
        }
    }
}
```

Trong ví dụ, conflict sau bước đọc có thể được thử lại để đánh giá điều kiện từ đầu. Nếu attempt sau nhận biết không đủ tồn kho, nó trả lỗi nghiệp vụ và không thuộc nhóm retry.

Worker không chứa vòng lặp và không tự gọi `commit()`/`rollback()` trên `SqlSessionTemplate`. Exception truyền ra để Spring hoàn tất transaction trước khi coordinator quyết định lần tiếp theo.

## 7. Phân loại lỗi theo một chính sách cụ thể

Không có một danh sách SQLState chung đủ cho mọi DB và mọi loại nghiệp vụ. Ví dụ dưới đây chỉ minh họa một chính sách cho PostgreSQL cùng conflict ứng dụng đã định nghĩa:

```java
@org.springframework.stereotype.Component
public class RetryClassifier {
    public boolean isRetryable(Throwable failure) {
        var pending = new java.util.ArrayDeque<Throwable>();
        java.util.Set<Throwable> seen = java.util.Collections.newSetFromMap(
            new java.util.IdentityHashMap<Throwable, Boolean>()
        );
        pending.add(failure);

        while (!pending.isEmpty()) {
            Throwable current = pending.removeFirst();
            if (!seen.add(current)) {
                continue;
            }
            if (current instanceof RetryableStockConflict) {
                return true;
            }
            if (current instanceof java.sql.SQLException sql) {
                String state = sql.getSQLState();
                if ("40001".equals(state) || "40P01".equals(state)) {
                    return true;
                }
                if (sql.getNextException() != null) {
                    pending.add(sql.getNextException());
                }
            }
            if (current.getCause() != null) {
                pending.add(current.getCause());
            }
        }
        return false;
    }
}
```

Với PostgreSQL, các mã trong ví dụ biểu đạt serialization failure và deadlock. Việc xem chuỗi nguyên nhân/exception JDBC giúp không phụ thuộc hoàn toàn tên exception ngoài cùng sau khi MyBatis-Spring dịch lỗi.

Đây là chính sách hẹp, không tự retry mọi lỗi mạng, timeout hoặc integrity violation. Dự án dùng DB khác cần một bộ phân loại phù hợp và kiểm thử bằng các lỗi thật của driver mục tiêu.

## 8. Coordinator đặt vòng lặp ngoài transaction

```java
@org.springframework.stereotype.Service
public class StockRetryService {
    private static final int MAX_ATTEMPTS = 3;

    private final StockAttemptService worker;
    private final RetryClassifier classifier;

    public StockRetryService(StockAttemptService worker,
                             RetryClassifier classifier) {
        this.worker = worker;
        this.classifier = classifier;
    }

    public void reserve(ReserveCommand command) {
        if (org.springframework.transaction.support
                .TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                "Retry coordinator phải được gọi ngoài transaction đang hoạt động"
            );
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                worker.reserveOnce(command);
                return;
            } catch (RuntimeException ex) {
                if (!classifier.isRetryable(ex) || attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                backoff(attempt);
            }
        }
    }

    private void backoff(int failedAttempt) {
        long upperBoundMillis = Math.min(
            500L, 50L * (1L << (failedAttempt - 1))
        );
        long delayMillis = java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(upperBoundMillis + 1);
        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Tác vụ retry đã bị hủy", ex);
        }
    }
}
```

Ba attempt nghĩa là một lần đầu và tối đa hai lần thử lại. Hằng số và backoff chỉ là ví dụ có giới hạn nhỏ; cần chọn theo yêu cầu latency/tải của hệ thống.

Coordinator không có transaction bao ngoài và kiểm tra hợp đồng này ngay đầu phương thức. Mỗi lời gọi worker qua proxy dùng `REQUIRED` sẽ tạo transaction riêng khi chưa có transaction, và hoàn tất trước khi trả về hoặc ném lỗi.

Khoảng chờ backoff diễn ra sau khi attempt đã thất bại qua proxy, không nằm trong một transaction đang giữ khóa.

## 9. Vì sao không chỉ đặt REQUIRES_NEW ở mọi chỗ?

`REQUIRES_NEW` có thể buộc mỗi lần gọi worker chạy transaction độc lập, nhưng nếu coordinator được gọi giữa một transaction nghiệp vụ lớn hơn, commit bên trong sẽ không rollback theo transaction ngoài.

Điều đó có thể phá hợp đồng “toàn bộ ca sử dụng thành công hoặc thất bại cùng nhau”. Transaction ngoài cũng có thể còn giữ connection/khóa trong lúc transaction trong cần tài nguyên.

Ví dụ trên từ chối ambient transaction để cấu trúc dễ đánh giá. Nếu kiến trúc cần retry một ca sử dụng lớn, hãy đưa **toàn bộ ca sử dụng đó** vào worker transaction và đặt coordinator bên ngoài nó, thay vì tách một câu lệnh ra để commit độc lập.

`TransactionTemplate` cũng là một cách biểu đạt từng attempt. Nhưng nếu template tham gia một transaction đã tồn tại, vòng lặp ngoài callback vẫn chưa chắc tạo transaction mới. Phải kiểm soát cả propagation và đường gọi bên ngoài.

## 10. Nếu dùng annotation retry, kiểm tra thứ tự interceptor

Một thư viện retry có thể rút gọn vòng lặp, nhưng yêu cầu cấu trúc vẫn giữ nguyên:

```text
Retry advice
    -> Transaction advice
        -> Thân một attempt
```

Mỗi lần retry phải đi qua cơ chế tạo/hoàn tất transaction mới. Nếu transaction advice bao ngoài retry advice, các lần thử có thể mắc lại trong một transaction chung.

Không suy ra thứ tự chỉ từ vị trí annotation trên source. Cần kiểm tra cấu hình advice, proxy và thử nghiệm lỗi thực tế. Tách coordinator và worker thành hai bean thường làm ranh giới dễ nhìn và ít phụ thuộc suy đoán hơn.

Self-invocation cũng có thể làm cả retry hoặc transaction annotation không được áp dụng như kỳ vọng trong mô hình proxy.

## 11. Không mang trạng thái thất bại sang attempt sau

Mỗi attempt cần dùng trạng thái mới:

- Đọc lại dữ liệu cần cho quyết định.
- Dùng session/transaction mới.
- Không giữ version cũ trong một entity đã bị sửa.
- Không tái sử dụng hàng đợi BATCH chưa được hoàn tất.
- Không cộng dồn các thay đổi vào một command mutable qua từng lần lặp.

Command có thể giữ ý định bất biến, như “giữ 3 sản phẩm”, còn dữ liệu DB để thực hiện ý định phải được đọc trong attempt hiện tại.

Nếu có một mã yêu cầu hoặc idempotency key, thường cần giữ ổn định qua các lần thử của cùng một yêu cầu. Tạo mã mới mỗi attempt có thể làm mất khả năng nhận diện cùng một công việc khi xảy ra lỗi quanh commit.

## 12. Retry không hoàn tác tác dụng phụ ngoài transaction

Trong worker:

```java
mapper.update(...);
externalClient.send(...);
// Sau đó transaction gặp serialization failure hoặc deadlock.
```

Rollback JDBC không thu hồi lời gọi bên ngoài. Retry toàn worker có thể gửi lại thông điệp hoặc lặp tác dụng phụ.

Các chiến lược cần xem xét theo yêu cầu:

- Chỉ để thao tác giao dịch có thể phát lại bên trong worker.
- Ghi một outbox record cùng transaction để xử lý sau.
- Dùng idempotency key mà bên nhận thực sự hỗ trợ.
- Công bố kết quả sau khi ranh giới commit cần thiết đã hoàn tất.

Không hứa exactly-once chỉ vì mỗi attempt có transaction. Ranh giới JDBC không bao trùm mọi hệ thống bên ngoài.

## 13. Kết quả commit chưa rõ cần một chính sách khác

Deadlock/serialization failure được xác định là transaction không thể hoàn tất có thể phù hợp để chạy lại. Nhưng lỗi mất kết nối sau khi DB đã nhận commit có thể làm bên gọi không biết dữ liệu đã lưu hay chưa.

Nếu tự động chạy lại một thao tác không idempotent, có thể tạo hiệu ứng lặp. Cần dùng khóa yêu cầu, constraint, đối chiếu trạng thái hoặc cơ chế của nghiệp vụ để xác định kết quả.

Do đó, không gom mọi lỗi `SQLException` hoặc mọi lỗi connection vào cùng nhóm retry của ví dụ. Chính sách phân loại nên nói rõ bằng chứng nào cho phép coi attempt trước đã bị hủy hoặc có thể phát lại an toàn.

## 14. Giới hạn tổng ngân sách và tránh khuếch đại tải

Ngoài số attempt, hệ thống có thể cần giới hạn thời gian tổng, gồm:

```text
Thời gian chờ connection
+ thời gian thực thi transaction
+ thời gian chờ khóa
+ backoff giữa các lần
```

Nếu mỗi attempt có timeout dài, ba attempt có thể vượt rất xa deadline mà bên gọi chấp nhận. Khi hết ngân sách hoặc bị hủy, không bắt đầu attempt mới.

Backoff có jitter giúp các request cạnh tranh không lặp lại cùng lúc, nhưng không tạo thêm năng lực xử lý cho DB. Khi có overload kéo dài, retry có thể làm tải nặng hơn.

Tránh nhiều tầng cùng retry mà không phối hợp. Ba lần ở client kết hợp ba lần ở service có thể tạo nhiều giao dịch hơn người vận hành dự kiến.

## 15. Kiểm thử cả cấu trúc transaction và chính sách lỗi

Các test nên phân biệt:

| Ca | Kỳ vọng |
|---|---|
| Attempt đầu conflict, attempt sau thành công | Đọc lại dữ liệu và hoàn tất bằng transaction mới |
| Không đủ tồn kho | Không retry vì đây là kết quả nghiệp vụ |
| Lỗi không nằm trong classifier | Truyền lỗi ngay |
| Conflict liên tục | Dừng đúng số attempt/ngân sách |
| Bị interrupt trong backoff | Giữ trạng thái interrupt và hủy tác vụ |
| Lỗi khi commit qua proxy | Coordinator quan sát được và áp dụng chính sách phù hợp |
| Coordinator bị gọi trong transaction ngoài | Từ chối hoặc xử lý đúng hợp đồng kiến trúc đã chọn |
| Tác dụng phụ được phát lại | Không tạo trùng ngoài chính sách |

Unit test có thể kiểm tra classifier, số lần gọi worker và quyết định dừng mà không cần chờ thật; phần chờ có thể được trừu tượng hóa khi dự án cần test sâu. Kiểm thử tích hợp cần tạo xung đột thật trên DB mục tiêu để xác nhận exception, rollback và session mới.

Không chỉ assert worker được gọi nhiều lần. Cần chứng minh dữ liệu của attempt thất bại không còn, dữ liệu được đọc lại và trạng thái cuối đáp ứng bất biến.

Thử lại giao dịch là một công cụ phục hồi có điều kiện. Nó hiệu quả khi mỗi attempt là một đơn vị độc lập đã được hoàn tất, lỗi được phân loại hẹp, ý định nghiệp vụ có thể đánh giá lại và mọi tác dụng phụ đều có hợp đồng phát lại rõ ràng.