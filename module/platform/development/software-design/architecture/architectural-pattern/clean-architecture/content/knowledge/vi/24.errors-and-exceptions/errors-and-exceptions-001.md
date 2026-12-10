# Phân biệt lỗi nghiệp vụ dự kiến, lỗi kỹ thuật và lỗi lập trình

Một use case có thể không hoàn thành vì nhiều lý do: khách yêu cầu số lượng vượt tồn kho, database tạm thời không truy cập được, hoặc code gọi một object chưa được khởi tạo. Cả ba đều làm thao tác hiện tại không thành công, nhưng **ý nghĩa, cách biểu diễn và cách phục hồi khác nhau**.

Trong Clean Architecture, cần phân biệt ba nhóm:

- **Lỗi nghiệp vụ dự kiến:** một kết quả hợp lệ của quy trình, được quy tắc nghiệp vụ cho phép xảy ra, chẳng hạn không đủ hàng hoặc đơn đã đóng.
- **Lỗi kỹ thuật:** một thành phần hạ tầng không thể thực hiện hợp đồng, chẳng hạn database timeout, broker mất kết nối hoặc dịch vụ ngoài không phản hồi.
- **Lỗi lập trình:** code vi phạm giả định của chính nó, chẳng hạn null ngoài dự kiến, trạng thái không thể xảy ra hoặc cấu hình thiếu do lỗi triển khai.

Nếu dùng exception cho mọi tình huống, caller khó phân biệt từ chối nghiệp vụ với sự cố hạ tầng. Nếu biến mọi exception thành một result chung, lỗi lập trình có thể bị che giấu và hệ thống tiếp tục trong trạng thái sai. Bài này trình bày cách phân loại theo **ý nghĩa với use case**, đặt trách nhiệm xử lý đúng boundary và giữ chi tiết framework ở adapter.

## 1. Ba nhóm lỗi khác nhau ở đâu?

Xét use case **đặt trước hàng tồn kho**. Một khách yêu cầu đặt 4 sản phẩm:

| Tình huống | Phân loại | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- | --- |
| Số lượng yêu cầu bằng 0 hoặc âm | Đầu vào không hợp lệ, có thể dự kiến | Lệnh không thỏa contract của use case | Trả kết quả validation rõ ràng |
| Không tìm thấy sản phẩm | Kết quả nghiệp vụ dự kiến | Không có sản phẩm phù hợp để đặt | Trả `ProductNotFound` |
| Tồn kho còn 2, khách yêu cầu 4 | Lỗi nghiệp vụ dự kiến | Quy tắc tồn kho từ chối yêu cầu | Trả `InsufficientStock` |
| Sản phẩm đã thay đổi bởi request khác | Xung đột đồng thời dự kiến nếu contract có quy định | Điều kiện version không còn đúng | Trả `VersionConflict` hoặc thử lại có giới hạn |
| Database không kết nối được | Lỗi kỹ thuật | Use case chưa thể xác định kết quả từ kho dữ liệu | Truyền lỗi kỹ thuật tới error boundary |
| Database timeout sau khi gửi COMMIT | Lỗi kỹ thuật, kết quả có thể chưa xác định | Transaction có thể đã commit nhưng client mất ACK | Báo `OutcomeUnknown`, đối soát bằng operation ID |
| Code đọc stock từ object null ngoài dự kiến | Lỗi lập trình | Giả định nội bộ bị vi phạm | Để lỗi nổi lên error boundary, ghi nhận và sửa bug |
| Mapper không xử lý enum mới trong dữ liệu lưu trữ | Lỗi dữ liệu/hạ tầng hoặc lỗi tương thích | Dữ liệu không thể được khôi phục thành domain hợp lệ | Từ chối dữ liệu, điều tra; không tự gán giá trị mặc định |
| Bean bắt buộc chưa được cấu hình | Lỗi cấu hình/triển khai | Ứng dụng không đáp ứng điều kiện khởi chạy | Fail fast khi startup, sửa cấu hình |

**Phân loại dựa trên ý nghĩa và bằng chứng, không dựa riêng vào tên exception.** `IllegalArgumentException` có thể là phản hồi cho input sai từ caller, nhưng cũng có thể là bug nếu use case đã xác thực mà vẫn tạo ra đối số sai. `DataIntegrityViolationException` có thể phản ánh một quy tắc uniqueness mà API muốn trả conflict, hoặc có thể chỉ ra dữ liệu hỏng. Cần biết nguyên nhân và contract trước khi ánh xạ.

### 1.1. Lỗi nghiệp vụ không nhất thiết là exception

Không đủ hàng không phải sự cố bất thường của hệ thống. Đây là một kết quả mà quy trình bán hàng phải dự liệu và xử lý. Caller có thể hiển thị số lượng còn lại, đề nghị giảm số lượng hoặc chọn sản phẩm khác.

### 1.2. Lỗi kỹ thuật không phải lúc nào cũng có thể retry

Database mất kết nối có thể chỉ tạm thời; schema sai hoặc credentials hết hạn có thể kéo dài cho tới khi có người sửa. Timeout ở thời điểm đọc khác timeout sau khi gửi COMMIT. Chính sách retry phải dựa vào **tính tạm thời, trạng thái transaction và tính idempotent của thao tác**.

### 1.3. Lỗi lập trình không được đổi thành kết quả nghiệp vụ

Nếu code truy cập một object null do bug, trả `InsufficientStock` là sai ngữ nghĩa. Caller sẽ tưởng rằng khách yêu cầu quá nhiều hàng trong khi hệ thống thực sự có lỗi. Hãy để lỗi tới boundary xử lý lỗi chung, giữ stack trace cho người vận hành và sửa nguyên nhân.

## 2. Phân biệt lỗi, exception và kết quả nghiệp vụ

Trong bài này, từ **lỗi** dùng theo nghĩa rộng: bất kỳ điều gì khiến mục tiêu của use case không đạt. **Exception** là cơ chế của ngôn ngữ/runtime để báo một tình huống cần chuyển luồng điều khiển. Hai khái niệm không đồng nhất.

Một use case có thể trả kết quả nghiệp vụ bình thường:

```text
ReserveStock
  ├── Reserved
  ├── ProductNotFound
  ├── InvalidQuantity
  ├── InsufficientStock
  └── VersionConflict

Ngoài luồng result:
  ├── StorageUnavailable
  ├── OperationOutcomeUnknown
  └── Programming defect
```

Các nhánh result là **một phần contract công khai** của use case. Những exception kỹ thuật biểu thị use case chưa thể hoàn thành theo contract. Lỗi lập trình không nên trở thành một nhánh business result chỉ để tránh xử lý exception.

### Khi nào dùng result, khi nào dùng exception?

| Tiêu chí | Result / return type | Exception |
| --- | --- | --- |
| Caller cần dự kiến và quyết định theo kết quả | Phù hợp | Có thể làm luồng điều khiển khó đọc |
| Tình huống là một nhánh nghiệp vụ bình thường | Phù hợp | Thường không nên |
| Không thể hoàn thành hợp đồng do hạ tầng lỗi | Có thể dùng typed failure nếu API thiết kế như vậy; exception cũng phổ biến | Phù hợp khi cần unwind call stack |
| Có bug hoặc invariant nội bộ bị vi phạm | Không nên giả thành kết quả bình thường | Để lỗi nổi lên boundary |
| Caller không có hành động hữu ích cho nhánh đó | Không cần thêm result chỉ để liệt kê mọi khả năng | Có thể dùng exception |

Không có luật rằng **mọi** technical failure phải là unchecked exception hoặc mọi business rejection phải là enum. Một thư viện có thể định nghĩa `Result<T, E>` bao gồm lỗi kỹ thuật để caller xử lý tường minh. Điều quan trọng là phân loại ổn định, không làm mất nguyên nhân và không buộc domain biết framework.

## 3. Lỗi nghiệp vụ dự kiến: biểu diễn bằng contract rõ ràng

Ví dụ use case đặt hàng tồn kho có các kết quả:

```java
// application/reservation/ReserveStockResult.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public sealed interface ReserveStockResult {
    record Reserved(UUID reservationId, int remaining)
            implements ReserveStockResult {}

    record InvalidQuantity(int supplied)
            implements ReserveStockResult {}

    record ProductNotFound(UUID productId)
            implements ReserveStockResult {}

    record InsufficientStock(int requested, int available)
            implements ReserveStockResult {}

    record VersionConflict()
            implements ReserveStockResult {}
}
```

Đây là Java 17+ `sealed interface` với các record lồng bên trong. Mỗi kết quả mang đúng dữ liệu caller cần; không trả exception class, SQL code hay HTTP status vào application.

`VersionConflict` được xem là kết quả dự kiến **trong ví dụ này** vì use case công khai khả năng nhiều người cùng thay đổi tồn kho. Nếu xung đột xảy ra do một lỗi hạ tầng không xác định hoặc database corruption, đó không phải `VersionConflict` và cần phân loại riêng.

### 3.1. Domain bảo vệ quy tắc, không biết giao thức

```java
// domain/StockItem.java
package com.example.inventory.domain;

import java.util.Objects;
import java.util.UUID;

public final class StockItem {
    public enum ReservationDecision {
        RESERVED,
        INSUFFICIENT_STOCK
    }

    private final UUID id;
    private long version;
    private int available;

    private StockItem(UUID id, long version, int available) {
        this.id = Objects.requireNonNull(id);
        if (version < 0 || available < 0) {
            throw new IllegalArgumentException("INVALID_STOCK_STATE");
        }
        this.version = version;
        this.available = available;
    }

    public static StockItem rehydrate(
            UUID id, long version, int available) {
        return new StockItem(id, version, available);
    }

    public ReservationDecision reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "QUANTITY_MUST_BE_POSITIVE");
        }
        if (quantity > available) {
            return ReservationDecision.INSUFFICIENT_STOCK;
        }
        available -= quantity;
        return ReservationDecision.RESERVED;
    }

    public UUID id() { return id; }
    public long version() { return version; }
    public int available() { return available; }
}
```

Domain hiểu số lượng và tồn kho. Nó không biết `ResponseEntity`, `HttpStatus`, `SQLException` hay Spring. Khi tồn kho không đủ, method trả một quyết định domain có chủ đích. Khi caller truyền số lượng không hợp lệ, guard bảo vệ invariant của object; use case vẫn phải xác thực đầu vào để biến lỗi từ khách thành result dự kiến trước khi gọi domain.

Trong một hệ thống thật, có thể dùng `Quantity` value object thay `int`; ví dụ giữ kiểu số nguyên để làm rõ cách phân loại, không nhằm thay thế mô hình miền đầy đủ.

### 3.2. Application điều phối và trả result

Output port thuộc application:

```java
// application/reservation/InventoryRepository.java
package com.example.inventory.application.reservation;

import com.example.inventory.domain.StockItem;
import java.util.Optional;
import java.util.UUID;

public interface InventoryRepository {
    Optional<StockItem> findById(UUID productId);

    // Cập nhật tồn kho và tạo reservation trong cùng transaction.
    // SAVED chỉ được trả sau khi commit được xác nhận.
    SaveOutcome saveReservationIfVersionMatches(
            StockItem item, UUID reservationId, long expectedVersion);

    enum SaveOutcome {
        SAVED,
        VERSION_CONFLICT
    }
}
```

Use case:

```java
// application/reservation/ReserveStock.java
package com.example.inventory.application.reservation;

import com.example.inventory.domain.StockItem;
import java.util.Objects;

public final class ReserveStock {
    private final InventoryRepository inventory;
    private final ReservationIdGenerator ids;

    public ReserveStock(
            InventoryRepository inventory,
            ReservationIdGenerator ids) {
        this.inventory = Objects.requireNonNull(inventory);
        this.ids = Objects.requireNonNull(ids);
    }

    public ReserveStockResult execute(ReserveStockCommand command) {
        Objects.requireNonNull(command, "command");
        Objects.requireNonNull(command.productId(), "productId");

        if (command.quantity() <= 0) {
            return new ReserveStockResult.InvalidQuantity(
                    command.quantity());
        }

        var found = inventory.findById(command.productId());
        if (found.isEmpty()) {
            return new ReserveStockResult.ProductNotFound(
                    command.productId());
        }

        StockItem item = found.get();
        long expectedVersion = item.version();
        var decision = item.reserve(command.quantity());

        if (decision == StockItem.ReservationDecision.INSUFFICIENT_STOCK) {
            return new ReserveStockResult.InsufficientStock(
                    command.quantity(), item.available());
        }

        var reservationId = ids.nextId();
        var saved = inventory.saveReservationIfVersionMatches(
                item, reservationId, expectedVersion);

        if (saved == InventoryRepository.SaveOutcome.VERSION_CONFLICT) {
            return new ReserveStockResult.VersionConflict();
        }

        return new ReserveStockResult.Reserved(
                reservationId, item.available());
    }
}
```

Trong ví dụ, `productId` đã được input adapter parse thành UUID trước khi tạo command. Command null hoặc product ID null từ một caller nội bộ là vi phạm contract lập trình; một HTTP path không parse được phải được adapter trả validation response trước khi gọi use case.

Các kiểu command và ID generator thuộc application:

```java
// application/reservation/ReserveStockCommand.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public record ReserveStockCommand(UUID productId, int quantity) {}
```

```java
// application/reservation/ReservationIdGenerator.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public interface ReservationIdGenerator {
    UUID nextId();
}
```

Use case không bắt `Exception` quanh toàn bộ method. Nếu repository ném lỗi kỹ thuật đã được chuẩn hóa theo contract, lỗi đi lên error boundary. Nếu code có bug, lỗi lập trình cũng không bị biến thành một result nghiệp vụ giả.


Code mẫu tập trung vào phân loại outcome và optimistic version check, chưa triển khai idempotency key. Khi client có thể retry sau commit-unknown, command cần mang operation ID ổn định và adapter phải kiểm tra/lưu ID đó nguyên tử cùng reservation để tránh tạo lần đặt hàng thứ hai.

### 3.3. Vì sao không ném exception cho “không đủ hàng”?

Cách này không tốt:

```java
if (quantity > item.available()) {
    throw new RuntimeException("Not enough stock");
}
```

Caller không biết đây là từ chối nghiệp vụ hay bug. Nếu error handler chung map mọi `RuntimeException` thành HTTP 500, khách nhận server error cho một kết quả có thể dự kiến. Nếu handler map mọi exception thành 409, database timeout hoặc `NullPointerException` cũng bị báo sai.

Result có kiểu giúp compiler buộc caller xem xét các nhánh cần thiết và cho phép API/CLI/message adapter chọn cách trình bày riêng.

## 4. Lỗi kỹ thuật: adapter chuyển lỗi hạ tầng sang contract trung lập

Lỗi kỹ thuật xuất hiện khi một adapter không thể thực hiện hợp đồng vì tài nguyên hoặc hệ thống bên ngoài gặp vấn đề:

- Database không truy cập được, connection pool cạn hoặc query timeout.
- Message broker từ chối kết nối hoặc publish thất bại.
- Dịch vụ thanh toán trả lỗi vận hành hoặc timeout.
- File/object storage không khả dụng.
- Dữ liệu lưu trữ không thể giải mã theo schema/domain contract.
- Transaction bị deadlock hoặc serialization failure.

Application không nên import `org.springframework.dao.DataAccessException`, `SQLException`, Kafka client exception hoặc exception của HTTP library. Port có thể định nghĩa exception trung lập theo ý nghĩa:

```java
// application/shared/StorageUnavailable.java
package com.example.inventory.application.shared;

public final class StorageUnavailable extends RuntimeException {
    public StorageUnavailable(Throwable cause) {
        super("INVENTORY_STORAGE_UNAVAILABLE", cause);
    }
}
```

Một lỗi khác cần biểu diễn riêng là commit outcome chưa xác minh:

```java
// application/shared/OperationOutcomeUnknown.java
package com.example.inventory.application.shared;

public final class OperationOutcomeUnknown extends RuntimeException {
    public OperationOutcomeUnknown(Throwable cause) {
        super("OPERATION_OUTCOME_UNKNOWN", cause);
    }
}
```

Tên và mã lỗi thuộc contract của ứng dụng. Nguyên nhân gốc được giữ làm `cause` để log/chẩn đoán ở boundary; không gửi stack trace hoặc thông tin driver cho client.

### 4.1. Adapter dịch exception của framework

Ví dụ persistence adapter dùng Spring Data JPA:

```java
// adapters/persistence/JpaInventoryAdapter.java
package com.example.inventory.adapters.persistence;

import com.example.inventory.application.reservation.InventoryRepository;
import com.example.inventory.application.shared.StorageUnavailable;
import com.example.inventory.domain.StockItem;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public final class JpaInventoryAdapter implements InventoryRepository {
    private final SpringDataInventoryRepository jpa;
    private final InventoryMapper mapper;

    public JpaInventoryAdapter(
            SpringDataInventoryRepository jpa,
            InventoryMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<StockItem> findById(UUID productId) {
        try {
            return jpa.findById(productId).map(mapper::toDomain);
        } catch (DataAccessResourceFailureException |
                 QueryTimeoutException ex) {
            throw new StorageUnavailable(ex);
        }
    }

    // saveReservationIfVersionMatches dùng conditional update và ghi reservation;
    // việc dịch lỗi commit phải được xử lý tại transaction boundary.
}
```

Đây là ví dụ minh họa cho **một số lỗi truy cập tài nguyên và timeout đã được nhận diện**; không nên bắt mọi `DataAccessException` rồi đổi thành `StorageUnavailable`. Lỗi constraint, mapping, query syntax và lỗi lập trình có ý nghĩa khác nhau. Adapter cần phân loại dựa trên exception cụ thể, SQLState/driver code và thao tác đang thực hiện.

Một chi tiết quan trọng: nếu commit do Spring transaction proxy thực hiện **sau khi method adapter đã trả về**, `try/catch` bên trong method không bắt được lỗi commit đó. Transaction decorator/transaction boundary ở vòng ngoài cần chịu trách nhiệm phân loại lỗi khi hoàn tất transaction. Với lỗi mất kết nối quanh COMMIT, có thể cần `OperationOutcomeUnknown`.

### 4.2. Không để framework exception đi qua port

Không nên để application viết:

```java
catch (DataIntegrityViolationException ex) {
    return new ReserveStockResult.InsufficientStock(4, 0);
}
```

`DataIntegrityViolationException` là chi tiết Spring. Hơn nữa, vi phạm constraint có thể là duplicate reservation, schema mismatch hoặc dữ liệu không hợp lệ; nó không tự động có nghĩa là hết hàng.

Adapter chỉ chuyển lỗi thành loại trung lập khi có đủ bằng chứng. Nếu không phân loại chắc chắn, giữ nguyên cause và đưa lỗi tới error boundary thay vì bịa một kết quả nghiệp vụ.

## 5. Lỗi lập trình: giữ nguyên tín hiệu để tìm và sửa bug

Các lỗi lập trình thường gặp:

- Null dereference do code không bảo vệ giả định.
- Gọi method sai thứ tự hoặc dùng object sau khi đã đóng.
- `IllegalStateException` do một nhánh nội bộ không thể xảy ra.
- Mapping enum thiếu case sau khi domain mở rộng.
- Dùng sai đơn vị tiền tệ/thời gian hoặc bỏ qua version.
- Dependency bắt buộc chưa được wiring.
- Vi phạm invariant do code nội bộ tạo state không hợp lệ.

**Không phải mọi `IllegalArgumentException` đều là lỗi lập trình, cũng không phải mọi `IllegalStateException` đều là lỗi nghiệp vụ.** Hãy xem ai tạo đối số/trạng thái, tại boundary nào và contract đã hứa gì.

### 5.1. Phân biệt input sai với bug nội bộ

- HTTP body gửi quantity `-2`: input adapter/use case có thể trả `InvalidQuantity`.
- Một service nội bộ đã tạo `Quantity` hợp lệ nhưng code tự sửa thành `-2`: đây là bug; không nên giả thành khách nhập sai.
- Dữ liệu database chứa `available = -2`: dữ liệu lưu trữ vi phạm invariant; adapter phải từ chối rehydrate và báo lỗi dữ liệu, không trả `InsufficientStock`.
- Domain method được gọi với đối số sai dù use case đã xác thực: cần tìm đường gọi vi phạm contract.

### 5.2. Không bắt rồi bỏ qua lỗi lập trình

Tránh:

```java
try {
    reservation.confirm();
} catch (Exception ignored) {
    // Tiếp tục như thể thao tác thành công.
}
```

Cách này làm mất stack trace và có thể để lại dữ liệu không nhất quán. Cũng không nên:

```java
try {
    return useCase.execute(command);
} catch (Exception ex) {
    return new ReserveStockResult.InsufficientStock(0, 0);
}
```

Một bug hoặc database outage không thể trở thành “không đủ hàng”. Nếu cần xử lý lỗi, hãy bắt **loại lỗi cụ thể** tại nơi có thể khôi phục và có hành động rõ ràng.

### 5.3. `java.lang.Error` không phải business error

Trong Java, `java.lang.Error` thường đại diện tình trạng nghiêm trọng của JVM/runtime như `OutOfMemoryError` hoặc `StackOverflowError`. Không dùng nó để biểu diễn “không đủ hàng” hoặc “không tìm thấy đơn”, và không bắt `Throwable` để tiếp tục xử lý như bình thường. Error boundary ứng dụng thường xử lý `Exception`; các điều kiện JVM nghiêm trọng cần chính sách vận hành riêng.

## 6. Đặt trách nhiệm xử lý lỗi ở đúng lớp

```mermaid
flowchart TD
    HTTP["HTTP / message / CLI input adapter"]
    UC["Application use case"]
    DOM["Domain entity / policy"]
    PORT["Output port"]
    ADAPTER["Persistence / remote adapter"]
    DB[("Database / external service")]
    EH["Input adapter error boundary"]

    HTTP --> UC
    UC --> DOM
    UC --> PORT
    PORT --> ADAPTER
    ADAPTER --> DB
    UC -. "business result" .-> HTTP
    ADAPTER -. "technical exception" .-> EH
    UC -. "unexpected defect" .-> EH
```

### Domain

- Bảo vệ invariant và quyết định nghiệp vụ.
- Trả decision/result khi từ chối là một nhánh nghiệp vụ dự kiến.
- Không biết HTTP status, SQLState, Spring exception hoặc log framework.
- Không tự retry database hoặc gửi thông báo vận hành.

### Application

- Điều phối use case và quyết định kết quả nào là một phần contract.
- Xác định output port cần thiết và các loại lỗi kỹ thuật trung lập mà caller có thể nhận.
- Không chuyển lỗi kỹ thuật thành business result chỉ để tránh exception.
- Không bắt lỗi lập trình chung chung để tiếp tục.

### Output adapter

- Chuyển dữ liệu và giao thức bên ngoài thành kiểu application/domain.
- Phân loại lỗi driver/provider khi có bằng chứng; chuyển sang exception/contract trung lập.
- Không làm rò `SQLException`, Spring Data exception hay SDK exception qua port.
- Không tự gán giá trị mặc định cho dữ liệu hỏng.

### Input adapter và error boundary

- Chuyển result nghiệp vụ sang HTTP response, message acknowledgement hoặc CLI output.
- Chuyển technical/unexpected exception thành phản hồi giao thức an toàn.
- Log/trace ở boundary phù hợp, giữ correlation ID và cause.
- Không tiết lộ SQL, stack trace, credentials hoặc dữ liệu cá nhân cho caller.

### Composition root

- Cấu hình error handler, transaction boundary, retry policy và adapter implementation.
- Không chứa business decision như “đơn này có được xác nhận không”.

## 7. Ánh xạ kết quả sang HTTP mà không đưa HTTP vào application

Một HTTP controller có thể nhận `ReserveStockResult` và chọn status code:

| Kết quả application | HTTP minh họa | Ghi chú |
| --- | --- | --- |
| `Reserved` | 201 Created | Trả reservation resource hoặc identifier |
| `InvalidQuantity` | 400 Bad Request | Input không hợp lệ |
| `ProductNotFound` | 404 Not Found | Theo chính sách bảo mật và API |
| `InsufficientStock` | 409 Conflict hoặc 422 Unprocessable Content | Chọn nhất quán theo semantics API |
| `VersionConflict` | 409 Conflict hoặc 412 Precondition Failed | 412 phù hợp khi dùng conditional request như If-Match |
| `StorageUnavailable` | 503 Service Unavailable | Có thể retry theo hướng dẫn và idempotency |
| `OperationOutcomeUnknown` | 503 hoặc mã trạng thái đã quy ước | Client cần tra cứu operation, không retry mù |
| Programming defect | 500 Internal Server Error | Phản hồi chung, chi tiết chỉ ở log |

HTTP status là **quyết định của input adapter**, không phải giá trị domain. Cùng `InsufficientStock` có thể được message consumer chuyển thành event từ chối hoặc CLI hiển thị thông báo. Nếu việc trả 404 có thể làm lộ sự tồn tại của sản phẩm/đơn mà caller không có quyền xem, adapter phải tuân thủ chính sách authorization và disclosure của hệ thống.

Ví dụ handler ở Spring:

```java
@RestControllerAdvice
public class ApiErrorHandler {
    @ExceptionHandler(StorageUnavailable.class)
    ResponseEntity<ApiError> storageUnavailable(
            StorageUnavailable ex) {
        // Log nguyên nhân ở server, không trả ex.getMessage() cho client.
        return ResponseEntity.status(503)
                .body(new ApiError("DEPENDENCY_UNAVAILABLE"));
    }

    @ExceptionHandler(OperationOutcomeUnknown.class)
    ResponseEntity<ApiError> outcomeUnknown(
            OperationOutcomeUnknown ex) {
        return ResponseEntity.status(503)
                .body(new ApiError("OPERATION_OUTCOME_UNKNOWN"));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(Exception ex) {
        // Ghi stack trace/correlation ID tại đây hoặc error middleware.
        return ResponseEntity.status(500)
                .body(new ApiError("INTERNAL_ERROR"));
    }

    public record ApiError(String code) {}
}
```

Ví dụ chỉ minh họa error boundary; trong ứng dụng thật, logging nên có cấu trúc và tránh ghi trùng ở nhiều tầng. Handler tổng quát là **điểm cuối** cho exception chưa xử lý, không phải lý do để catch `Exception` bên trong từng use case. Không trả stack trace, câu SQL hoặc message chứa dữ liệu nhạy cảm ra ngoài.

## 8. Retry và phục hồi: chỉ làm khi biết loại lỗi

### 8.1. Business rejection không phải retry signal

Nếu khách yêu cầu 4 nhưng chỉ còn 2, gửi lại cùng yêu cầu ngay lập tức không làm tồn kho tăng lên. Trả `InsufficientStock` và để caller quyết định giảm quantity, chọn sản phẩm khác hoặc chờ bổ sung.

Một `VersionConflict` có thể được thử lại **sau khi tải trạng thái mới và đánh giá lại nghiệp vụ**, nếu contract cho phép. Không lặp lại cùng câu lệnh stale version vô hạn.

### 8.2. Technical failure có thể retry nếu transient và an toàn

| Lỗi | Retry? | Điều kiện |
| --- | --- | --- |
| Connection reset trước khi gửi request | Có thể | Giới hạn số lần, backoff, dependency có dấu hiệu phục hồi |
| Deadlock/serialization failure đã xác nhận rollback | Có thể | Retry toàn transaction, không chỉ câu SQL giữa chừng |
| Rate limit từ dịch vụ ngoài | Có thể | Tuân thủ `Retry-After`/policy và giới hạn |
| Credentials sai, schema thiếu | Không retry liên tục | Cần sửa cấu hình/triển khai |
| Business result `InsufficientStock` | Không | Cần thay đổi input hoặc trạng thái nghiệp vụ |
| Commit timeout, không biết DB đã commit chưa | Không retry mù | Đối soát operation ID/idempotency trước |

Retry cần **giới hạn**, exponential backoff có jitter khi phù hợp, timeout tổng và circuit breaker/bulkhead nếu dependency có thể quá tải. Retry lồng ở nhiều tầng có thể nhân số request; nên xác định một owner rõ ràng.

### 8.3. Commit outcome unknown là trường hợp đặc biệt

Nếu client gửi COMMIT rồi mất kết nối trước khi nhận xác nhận, database có thể đã commit. Một lệnh retry mới với reservation ID khác có thể trừ tồn kho lần thứ hai.

Thiết kế phù hợp có thể gồm:

- `operationId`/idempotency key ổn định theo yêu cầu của caller;
- Lưu operation ID và kết quả cùng transaction với thay đổi tồn kho;
- Khi retry, tra cứu operation đã xử lý trước khi tạo reservation mới;
- Có endpoint/query tra cứu trạng thái operation nếu client cần đối soát;
- Phân biệt rõ `NOT_COMMITTED`, `COMMITTED` và `OUTCOME_UNKNOWN` khi có đủ bằng chứng.

**Không khẳng định rollback chỉ vì client nhận timeout.** Cũng không giả định idempotency key tự hoạt động nếu key và tác dụng phụ không được ghi/kiểm tra nguyên tử.

## 9. Transaction và business result cần phối hợp ra sao?

Transaction manager thường rollback khi exception thoát khỏi transaction boundary theo rollback policy đã cấu hình. Một business result được trả bình thường thường **không tự kích hoạt rollback**.

Điều này có hai hệ quả:

1. Nếu use case kiểm tra `InsufficientStock` **trước khi ghi dữ liệu**, trả result bình thường là phù hợp; không có write cần rollback.
2. Nếu use case đã ghi một phần rồi mới trả business rejection, transaction có thể commit các write đó trừ khi code đánh dấu rollback hoặc dùng một contract transaction decision rõ ràng.

Ví dụ sai:

```java
@Transactional
public ReserveStockResult reserve(Command command) {
    auditRepository.recordAttempt(command); // đã ghi
    if (command.quantity() > availableStock()) {
        return new InsufficientStock();
    }
    // Callback kết thúc bình thường có thể commit audit write.
}
```

Nếu audit record phải tồn tại kể cả khi từ chối, đó là một quyết định nghiệp vụ riêng và cần transaction semantics được định nghĩa rõ. Nếu write chỉ là một phần của thao tác cần rollback, phải rollback có chủ đích. Không dựa vào việc “result mang tên lỗi” để suy rằng Spring/JPA tự rollback.

**Nguyên tắc:** result trả về mô tả outcome nghiệp vụ; transaction boundary quyết định commit/rollback theo contract. Hai khái niệm liên quan nhưng không thay thế nhau.

## 10. Kiểm thử ba nhóm lỗi riêng biệt

Kiểm thử cần chứng minh rằng mỗi nhóm được biểu diễn đúng và không bị ánh xạ nhầm.

Các test dưới đây dùng fixture đơn giản: `PRODUCT_ID` là UUID cố định, `fixedIds()` trả một ID xác định, còn fake repository lưu một bản sao `StockItem` trong bộ nhớ. Fake chỉ phục vụ unit test tuần tự; nó không thay thế integration test concurrency với database thật.

```java
private static final UUID PRODUCT_ID =
        UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

private static ReservationIdGenerator fixedIds() {
    return () -> UUID.fromString(
            "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");
}

final class FakeInventoryRepository implements InventoryRepository {
    private StockItem current;
    private final java.util.Set<UUID> reservationIds =
            new java.util.HashSet<>();

    FakeInventoryRepository(StockItem initial) {
        this.current = initial;
    }

    @Override
    public Optional<StockItem> findById(UUID id) {
        if (!current.id().equals(id)) return Optional.empty();
        return Optional.of(StockItem.rehydrate(
                current.id(), current.version(), current.available()));
    }

    @Override
    public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
            StockItem item, UUID reservationId, long expectedVersion) {
        if (!current.id().equals(item.id())
                || current.version() != expectedVersion) {
            return InventoryRepository.SaveOutcome.VERSION_CONFLICT;
        }
        current = StockItem.rehydrate(
                item.id(), expectedVersion + 1, item.available());
        reservationIds.add(reservationId);
        return InventoryRepository.SaveOutcome.SAVED;
    }

    int available(UUID id) {
        if (!current.id().equals(id)) {
            throw new IllegalArgumentException("UNKNOWN_PRODUCT");
        }
        return current.available();
    }
}
```

### 10.1. Use case test cho business outcomes

```java
@Test
void insufficientStockIsAnExpectedResult() {
    var repository = new FakeInventoryRepository(
            StockItem.rehydrate(PRODUCT_ID, 3, 2));

    var useCase = new ReserveStock(repository, fixedIds());

    var result = useCase.execute(
            new ReserveStockCommand(PRODUCT_ID, 4));

    assertEquals(
            new ReserveStockResult.InsufficientStock(4, 2),
            result);
    assertEquals(2, repository.available(PRODUCT_ID));
}
```

Test này xác minh không đủ hàng là result nghiệp vụ và không làm thay đổi tồn kho.

### 10.2. Use case test cho technical failures

```java
@Test
void storageFailureIsNotConvertedToBusinessRejection() {
    InventoryRepository repository = new InventoryRepository() {
        @Override
        public Optional<StockItem> findById(UUID id) {
            throw new StorageUnavailable(
                    new RuntimeException("connection refused"));
        }

        @Override
        public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
                StockItem item, UUID reservationId, long version) {
            throw new AssertionError("must not be called");
        }
    };

    var useCase = new ReserveStock(repository, fixedIds());

    assertThrows(
            StorageUnavailable.class,
            () -> useCase.execute(
                    new ReserveStockCommand(PRODUCT_ID, 1)));
}
```

Use case không giả vờ rằng database outage là `ProductNotFound` hay `InsufficientStock`.

### 10.3. Test lỗi lập trình không bị nuốt

```java
@Test
void programmingDefectIsNotMappedToInsufficientStock() {
    InventoryRepository repository = new InventoryRepository() {
        @Override
        public Optional<StockItem> findById(UUID id) {
            throw new NullPointerException("unexpected internal defect");
        }

        @Override
        public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
                StockItem item, UUID reservationId, long version) {
            throw new AssertionError("must not be called");
        }
    };

    var useCase = new ReserveStock(repository, fixedIds());

    assertThrows(
            NullPointerException.class,
            () -> useCase.execute(
                    new ReserveStockCommand(PRODUCT_ID, 1)));
}
```

Trong test thực tế, có thể dùng Mockito hoặc fake repository; điểm cần giữ là **không bắt lỗi lập trình rồi trả business result**.

### 10.4. Adapter và HTTP boundary tests

| Tầng | Kiểm tra |
| --- | --- |
| Domain | Đủ hàng thì reserve; thiếu hàng trả decision; quantity không hợp lệ bị chặn |
| Application | Mỗi business outcome tạo result đúng; technical exception được truyền lên |
| Persistence adapter | SQL/ORM failure được phân loại đúng; enum/null sai không bị mặc định |
| Transaction boundary | Commit/rollback; lỗi trước COMMIT và commit outcome unknown khác nhau |
| HTTP adapter | Result map đúng status; technical lỗi thành 503; bug thành 500 chung |
| Retry policy | Chỉ retry lỗi transient có thể retry; idempotency ngăn ghi trùng |
| Observability | Có correlation ID, error category và metrics mà không lộ PII/secret |

Không chỉ assert status code. Hãy kiểm tra **tác dụng phụ**: database có bị ghi khi business rejection không, retry có trừ tồn kho hai lần không, và client có nhận chi tiết nội bộ không.

## 11. Logging, metrics và bảo mật thông tin lỗi

Lỗi cần đủ thông tin để vận hành nhưng không được làm lộ dữ liệu.

| Nhóm | Telemetry phù hợp | Tránh |
| --- | --- | --- |
| Business rejection | Counter theo mã outcome, tỷ lệ từ chối, correlation ID khi cần | Stack trace cho mọi trường hợp khách nhập sai |
| Technical failure | Dependency, operation, retryability, duration, cause/SQLState đã lọc | Log token, password, full payload/PII |
| Programming defect | Stack trace, build/version, trace ID, alert theo mức độ | Chuyển thành thông báo nghiệp vụ chung trong log |
| Outcome unknown | Operation ID, transaction boundary, trạng thái đối soát | Ghi chắc chắn “rollback” khi chưa có bằng chứng |

Nên có **một nơi chịu trách nhiệm log exception chưa xử lý** để tránh mỗi tầng log cùng stack trace nhiều lần. Các tầng dưới có thể thêm context bằng cách bọc exception với cause, nhưng cần giữ loại và ngữ nghĩa ban đầu.

Client chỉ nhận mã ổn định và thông tin đủ hành động, ví dụ `DEPENDENCY_UNAVAILABLE` hoặc `INTERNAL_ERROR`. Chi tiết kỹ thuật thuộc log/trace được kiểm soát quyền truy cập. Không đưa stack trace, SQL, tên bảng nhạy cảm, connection string hay dữ liệu cá nhân vào response.

## 12. Những cách xử lý sai thường gặp

| Anti-pattern | Hậu quả | Sửa như thế nào |
| --- | --- | --- |
| Ném exception cho mọi business rejection | Luồng bình thường bị biến thành lỗi hệ thống | Trả result có kiểu cho outcome dự kiến |
| Catch `Exception` trong mọi use case | Che bug và làm sai phân loại | Bắt loại cụ thể ở nơi có hành động phục hồi |
| Map mọi exception thành HTTP 400/409 | Database outage và bug bị báo như input sai | Map result và technical exception riêng |
| Map mọi `DataAccessException` thành “không tìm thấy” | Mất thông tin sự cố, caller hiểu sai | Phân loại adapter theo nguyên nhân/bằng chứng |
| Trả `null` để báo nhiều loại lỗi | Caller không biết lý do | Dùng `Optional` cho có/không có, result cho nhiều outcome |
| Dùng một `ERROR` result chung | Không biết caller có thể làm gì tiếp | Tạo các outcome ổn định, đủ dùng |
| Tự động retry mọi `RuntimeException` | Lặp tác dụng phụ và làm tăng tải | Retry lỗi transient có idempotency, giới hạn |
| Bắt lỗi commit rồi báo rollback | Có thể tạo dữ liệu trùng khi client retry | Biểu diễn outcome unknown và đối soát |
| Gán default khi mapper gặp enum lạ | Dữ liệu hỏng biến thành state hợp lệ giả | Từ chối rehydrate, điều tra/migrate |
| Log exception ở mọi tầng | Stack trace trùng lặp, khó tìm nguyên nhân | Chọn error boundary chịu trách nhiệm log |
| Trả stack trace cho client | Rò thông tin nội bộ | Response mã lỗi chung, trace ID |
| Dùng `java.lang.Error` cho business case | Sai ngữ nghĩa và runtime behavior | Dùng result hoặc exception ứng dụng phù hợp |

## 13. Checklist phân loại trước khi xử lý một lỗi

Khi một operation thất bại, trả lời theo thứ tự:

1. **Đây có phải outcome mà use case dự kiến không?** Nếu có, biểu diễn bằng result có kiểu và xác định caller cần làm gì.
2. **Có vi phạm input contract không?** Nếu có, trả validation outcome tại boundary; không gọi hạ tầng không cần thiết.
3. **Một dependency có thất bại khi thực hiện hợp đồng không?** Nếu có, adapter phân loại technical failure và giữ cause.
4. **Có bằng chứng đây là bug hoặc invariant nội bộ bị vi phạm không?** Nếu có, để exception nổi lên error boundary và điều tra.
5. **Có tác dụng phụ nào đã xảy ra không?** Xác minh transaction, commit/rollback và trạng thái ngoài hệ thống.
6. **Có thể retry an toàn không?** Chỉ retry lỗi transient với giới hạn và idempotency phù hợp.
7. **Caller nên nhận thông tin nào?** Mã lỗi ổn định, không phải stack trace hay chi tiết database.
8. **Ai log/đo lường?** Một boundary chịu trách nhiệm log lỗi chưa xử lý, metrics phân biệt business rejection và system failure.

## 14. Bài tập thực hành

**Bài tập A — Phân loại:** Một yêu cầu đặt hàng trả về các tình huống: quantity âm, không tìm thấy sản phẩm, hết hàng, database timeout, enum trạng thái lạ trong DB và `NullPointerException` trong mapper. Phân loại từng tình huống và nêu nơi xử lý.

**Bài tập B — Thiết kế result:** Mở rộng `ReserveStockResult` cho trường hợp sản phẩm ngừng kinh doanh và version conflict. Quyết định dữ liệu nào cần trả cho caller; tránh đưa HTTP status hoặc SQL error vào result.

**Bài tập C — Exception translation:** Viết adapter chuyển một số lỗi connection/query timeout sang `StorageUnavailable`. Giải thích vì sao không bắt mọi `DataAccessException` và vì sao commit failure có thể phải được xử lý ở transaction boundary.

**Bài tập D — Programming defect:** Một use case đã kiểm tra quantity lớn hơn 0 nhưng domain vẫn nhận quantity âm do một caller khác. Hãy quyết định đây là business result hay programming defect, và thiết kế test để ngăn lỗi bị đổi thành `InsufficientStock`.

**Bài tập E — Retry:** Một database deadlock được xác nhận rollback; một timeout xảy ra sau khi gửi COMMIT; một response 429 từ API đối tác. Trường hợp nào retry được, điều kiện nào phải thỏa, và ai sở hữu retry policy?

**Bài tập F — HTTP mapping:** Map `InvalidQuantity`, `InsufficientStock`, `StorageUnavailable`, `OperationOutcomeUnknown` và lỗi lập trình thành HTTP response. Giải thích vì sao application không nên trả `ResponseEntity`.

**Bài tập G — Transaction:** Một use case ghi audit trước khi phát hiện thiếu hàng rồi trả result bình thường. Phân tích khả năng commit của transaction và đề xuất cách biểu diễn rollback nếu audit write không được phép lưu.

### Câu hỏi tự kiểm tra

1. Vì sao “không đủ hàng” là business outcome chứ không mặc định là technical exception?
2. Khi nào dùng result type và khi nào dùng exception?
3. Vì sao không nên bắt `Exception` rồi trả một result chung?
4. Adapter có trách nhiệm gì khi chuyển lỗi Spring/JPA/SQL sang contract application?
5. `DataIntegrityViolationException` có luôn có nghĩa là business conflict không?
6. Vì sao `NullPointerException` không được đổi thành `ProductNotFound`?
7. Điều gì khác nhau giữa timeout trước request và timeout quanh COMMIT?
8. Khi nào `VersionConflict` là outcome dự kiến?
9. Vì sao business result trả bình thường không tự động rollback transaction?
10. Ai quyết định business result thành HTTP 404/409/422?
11. Khi nào technical failure có thể retry an toàn?
12. Vì sao cần idempotency/operation ID khi commit outcome chưa xác định?
13. Nên log business rejection khác programming defect như thế nào?
14. `java.lang.Error` khác exception ứng dụng ra sao?
15. Những test nào chứng minh ba nhóm lỗi không bị ánh xạ nhầm?

## 15. Kết luận

**Lỗi nghiệp vụ dự kiến, lỗi kỹ thuật và lỗi lập trình cần được phân loại theo ý nghĩa đối với use case.** Business rejection là một kết quả có thể dự kiến và thường nên được biểu diễn bằng result type. Technical failure cho biết adapter hoặc dependency không thực hiện được hợp đồng; hãy giữ nguyên nguyên nhân, dịch lỗi framework sang contract trung lập và chỉ retry khi có thể làm an toàn. Programming defect phải nổi lên error boundary để được ghi nhận và sửa, không được giả thành kết quả nghiệp vụ.

Trong Clean Architecture, domain bảo vệ invariant và quyết định nghiệp vụ; application định nghĩa result/port và điều phối use case; adapter hiểu driver/framework và chuyển lỗi hạ tầng; input adapter ánh xạ kết quả sang giao thức. Khi mỗi loại lỗi được xử lý ở đúng boundary, caller nhận thông tin chính xác, hệ thống phục hồi có kiểm soát và lỗi lập trình không bị che dưới những thông báo nghiệp vụ tưởng như hợp lệ.
