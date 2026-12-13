# Khai báo ngoại lệ bằng `thenThrow` trong Mockito

## 1. Khi nào cần làm phụ thuộc ném ngoại lệ?

Một unit test không chỉ kiểm tra dữ liệu trả về khi mọi thứ thuận lợi. Trong ứng dụng Java, một collaborator như repository, HTTP client hoặc cổng tra cứu tồn kho còn có thể lỗi: database mất kết nối, dịch vụ bên ngoài quá tải, dữ liệu không hợp lệ hoặc thao tác bị từ chối. Muốn kiểm thử cách **đối tượng đang kiểm thử (SUT)** xử lý các trường hợp này mà không cố tình làm hỏng hạ tầng thật, ta cấu hình test double ném ngoại lệ có kiểm soát.

Với phương thức **có giá trị trả về**, Mockito cung cấp `thenThrow(...)` trong chuỗi stubbing:

```java
when(dependency.someMethod(argument))
        .thenThrow(new IllegalStateException("Dependency unavailable"));
```

Điều đó có nghĩa: khi code gọi đúng phương thức với đối số khớp, mock ném `IllegalStateException` thay vì trả một giá trị bình thường. Mockito không thực sự ngắt kết nối mạng hay tác động đến database; lỗi này chỉ tồn tại trong phạm vi test.

Trong bài này, ta sẽ biết cách dùng `thenThrow` với instance hoặc class ngoại lệ, tạo test JUnit Jupiter cho nhánh xử lý lỗi, phân biệt checked/unchecked exception, và hiểu vì sao **phương thức `void` cần `doThrow(...)` thay vì `when(...).thenThrow(...)`**.

## 2. Cú pháp và thời điểm ngoại lệ xuất hiện

Hai dạng thường gặp là:

```java
// Truyền instance ngoại lệ, kiểm soát message/cause.
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("Inventory API timeout"));

// Truyền class ngoại lệ; Mockito tạo đối tượng ngoại lệ khi cần.
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(StockUnavailableException.class);
```

Giả sử `StockGateway.availableUnits(String)` trả về `int` và `StockUnavailableException` là unchecked exception của ứng dụng. Hai cấu hình đều khiến lời gọi khớp ném ngoại lệ, nhưng có khác biệt:

| Cách cấu hình | Điều ta kiểm soát | Nên dùng khi |
| --- | --- | --- |
| `thenThrow(new StockUnavailableException("timeout"))` | Một instance ngoại lệ cụ thể, gồm message và cause nếu constructor hỗ trợ | SUT cần ghi log, ánh xạ thông tin lỗi hoặc test cần kiểm tra thông báo |
| `thenThrow(StockUnavailableException.class)` | Loại ngoại lệ; Mockito tạo instance thay vì dùng một instance được cung cấp | Kịch bản chỉ cần kiểm tra nhánh theo kiểu lỗi |

Với dạng class, không nên dựa vào message hoặc stack trace cụ thể: Mockito có thể tối ưu việc tạo ngoại lệ và không cung cấp stack trace đầy đủ như ngoại lệ được ném trong code thông thường. Nếu test cần kiểm tra một nguyên nhân cụ thể, hãy truyền **instance**.

### Điều cần hiểu về quá trình stubbing

```mermaid
flowchart TD
    A[Test cấu hình when(...).thenThrow(...)] --> B[SUT gọi phương thức trên mock]
    B --> C{Lời gọi khớp stubbing?}
    C -->|Có| D[Mockito ném ngoại lệ đã cấu hình]
    C -->|Không| E[Default answer hoặc stubbing khác]
    D --> F{SUT xử lý ngoại lệ?}
    F -->|Có| G[Trả kết quả nghiệp vụ thay thế]
    F -->|Không| H[Ngoại lệ lan tới caller]
```

`thenThrow(...)` chỉ **sắp đặt hành vi**. Bản thân việc viết câu lệnh stubbing không chứng minh SUT xử lý đúng. Test còn phải thực sự gọi SUT và kiểm tra kết quả, trạng thái hoặc ngoại lệ cuối cùng.

## 3. Ví dụ thực tế: giữ an toàn khi API tồn kho bị lỗi

Giả sử `ReservationService` nhận số lượng tồn từ `StockGateway`; nếu đủ hàng thì ghi đặt trước qua `ReservationStore`. Quy tắc là:

- Số lượng đặt trước phải dương và mã hàng không rỗng.
- Không đủ tồn kho thì trả `OUT_OF_STOCK`, không ghi dữ liệu.
- Khi API tồn kho bị gián đoạn bằng `StockUnavailableException`, trả `RETRY_LATER`, **không lưu đặt trước**.
- Đủ tồn kho thì lưu đúng mã hàng/số lượng và trả `RESERVED`.

Ví dụ dùng Java 17, JUnit Jupiter và Mockito. Từng khai báo `public` được đặt trong file `.java` cùng tên thuộc package `com.example.reservation`.

### 3.1. Hai interface mô tả ranh giới

```java
// StockGateway.java
package com.example.reservation;

public interface StockGateway {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(String sku, int quantity);
}
```

`StockGateway` có giá trị trả về nên thích hợp để ví dụ `when(...).thenThrow(...)`. `ReservationStore.save(...)` là phương thức `void`; ta sẽ dùng nó để đối chiếu với `doThrow(...)` ở phần sau.

### 3.2. Ngoại lệ do ứng dụng định nghĩa

```java
// StockUnavailableException.java
package com.example.reservation;

public final class StockUnavailableException extends RuntimeException {
    public StockUnavailableException() {
        super("Stock service unavailable");
    }

    public StockUnavailableException(String message) {
        super(message);
    }

    public StockUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Ngoại lệ này kế thừa `RuntimeException`: nó là **unchecked exception**, nên interface `StockGateway` không cần khai báo `throws` để Mockito có thể cấu hình ném nó.

### 3.3. Đối tượng đang kiểm thử

```java
// ReservationService.java
package com.example.reservation;

import java.util.Objects;

public final class ReservationService {
    public enum Result {
        RESERVED,
        OUT_OF_STOCK,
        RETRY_LATER
    }

    private final StockGateway stockGateway;
    private final ReservationStore store;

    public ReservationService(StockGateway stockGateway,
                              ReservationStore store) {
        this.stockGateway = Objects.requireNonNull(stockGateway);
        this.store = Objects.requireNonNull(store);
    }

    public Result reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        int available;
        try {
            available = stockGateway.availableUnits(sku);
        } catch (StockUnavailableException ex) {
            return Result.RETRY_LATER;
        }

        if (available < quantity) {
            return Result.OUT_OF_STOCK;
        }

        store.save(sku, quantity);
        return Result.RESERVED;
    }
}
```

Khối `try/catch` chỉ bao quanh lời gọi **tra tồn kho**. Như vậy, lỗi `ReservationStore.save(...)` không bị vô tình chuyển thành `RETRY_LATER`. Đây là một quyết định nghiệp vụ có chủ đích: chỉ lỗi `StockUnavailableException` từ cổng tồn kho mới dẫn tới kết quả thử lại sau.

## 4. Unit test với `thenThrow` và JUnit Jupiter

Đặt test dưới `src/test/java/com/example/reservation/ReservationServiceTest.java`. `MockitoExtension` tạo các field mock trước mỗi test; SUT được khởi tạo tường minh qua constructor:

```java
package com.example.reservation;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(stockGateway, store);
    }

    @Test
    void stockOutageReturnsRetryLaterAndDoesNotSave() {
        when(stockGateway.availableUnits("SKU-9"))
                .thenThrow(new StockUnavailableException("timeout"));

        ReservationService.Result actual = service.reserve("SKU-9", 2);

        assertEquals(ReservationService.Result.RETRY_LATER, actual);
        verifyNoInteractions(store);
    }

    @Test
    void classBasedExceptionStubbingAlsoTriggersRetry() {
        when(stockGateway.availableUnits("SKU-9"))
                .thenThrow(StockUnavailableException.class);

        assertEquals(ReservationService.Result.RETRY_LATER,
                service.reserve("SKU-9", 2));
        verifyNoInteractions(store);
    }

    @Test
    void insufficientStockDoesNotSave() {
        when(stockGateway.availableUnits("SKU-9")).thenReturn(1);

        assertEquals(ReservationService.Result.OUT_OF_STOCK,
                service.reserve("SKU-9", 2));
        verifyNoInteractions(store);
    }

    @Test
    void sufficientStockSavesReservation() {
        when(stockGateway.availableUnits("SKU-9")).thenReturn(5);

        assertEquals(ReservationService.Result.RESERVED,
                service.reserve("SKU-9", 2));
        verify(store).save("SKU-9", 2);
    }

    @Test
    void invalidQuantityFailsBeforeConsultingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-9", 0));
        verifyNoInteractions(stockGateway, store);
    }
}
```

Ở test outage, điều cần xác nhận không phải "Mockito có ném đúng ngoại lệ không", mà là **dịch vụ phản hồi `RETRY_LATER` và không ghi đơn** khi nhận ngoại lệ đó. `verifyNoInteractions(store)` ở đây có giá trị vì quy tắc nghiệp vụ cấm lưu đặt trước khi chưa xác định được tồn kho. Ngược lại, không cần `verifyNoMoreInteractions(...)` cho mọi mock chỉ để kiểm tra các chi tiết triển khai không có trong yêu cầu.

Chạy bằng `./gradlew test`, `.\gradlew.bat test` trên Windows hoặc `mvn test`, tùy công cụ build của dự án; test yêu cầu JUnit Jupiter, `mockito-core`, và `mockito-junit-jupiter` trên test classpath. Các đoạn này được thiết kế để thực hành sau khi cấu hình thư viện; tài liệu không giả định đã chạy test trên máy của người học.

## 5. Nếu SUT không bắt ngoại lệ: dùng `assertThrows`

Không phải lỗi phụ thuộc nào cũng cần được chuyển thành một mã trạng thái. Nếu hợp đồng của SUT là **lan truyền** ngoại lệ để caller xử lý, test phải dùng `assertThrows(...)` bao quanh lời gọi SUT:

```java
// Ví dụ một lớp chỉ chuyển tiếp yêu cầu tra cứu tồn kho.
final class StockQueryService {
    private final StockGateway gateway;

    StockQueryService(StockGateway gateway) {
        this.gateway = gateway;
    }

    int getAvailable(String sku) {
        return gateway.availableUnits(sku);
    }
}

@Test
void propagatesStockOutageToCaller() {
    StockGateway gateway = org.mockito.Mockito.mock(StockGateway.class);
    when(gateway.availableUnits("SKU-9"))
            .thenThrow(new StockUnavailableException("timeout"));

    StockQueryService service = new StockQueryService(gateway);

    StockUnavailableException exception = assertThrows(
            StockUnavailableException.class,
            () -> service.getAvailable("SKU-9"));
    assertEquals("timeout", exception.getMessage());
}
```

Đây là **đoạn bổ sung bên trong một class test** có import `@Test`, `assertThrows`, `assertEquals`, `when` và dùng chung các lớp production đã định nghĩa. `assertThrows` trả về ngoại lệ được bắt, nên ta có thể kiểm tra `message` hoặc `cause` nếu đó là yêu cầu của hợp đồng. Nếu `ReservationService` đã bắt `StockUnavailableException` và trả `RETRY_LATER`, dùng `assertThrows` để đòi ngoại lệ lan ra sẽ là kỳ vọng sai.

## 6. Trả về trước, ném lỗi sau; hoặc phục hồi sau lỗi

Mockito cho phép khai báo **hành vi liên tiếp** cho cùng một lời gọi trên mock:

```java
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("temporary outage"))
        .thenReturn(5);
```

Với cùng đối số `"SKU-9"`, lần gọi đầu ném ngoại lệ; lần gọi thứ hai trả `5`. Nếu gọi thêm, Mockito thường tiếp tục sử dụng hành vi cuối cùng. Điều này có thể dùng để kiểm thử chức năng **thử lại** hoặc một tình huống phục hồi giữa các lần người dùng gửi yêu cầu.

Ví dụ kiểm tra hai yêu cầu đặt trước độc lập:

```java
@Test
void secondAttemptCanSucceedAfterTemporaryFailure() {
    when(stockGateway.availableUnits("SKU-9"))
            .thenThrow(new StockUnavailableException("temporary outage"))
            .thenReturn(5);

    assertEquals(ReservationService.Result.RETRY_LATER,
            service.reserve("SKU-9", 2));
    assertEquals(ReservationService.Result.RESERVED,
            service.reserve("SKU-9", 2));

    verify(store).save("SKU-9", 2);
}
```

Đoạn test này cũng thuộc `ReservationServiceTest` đã định nghĩa. Nó chứng minh lần yêu cầu **thứ hai** thành công; không chứng minh `ReservationService` tự động retry trong một lần `reserve(...)`, vì code production không có vòng lặp retry. Tên và assertion của test phải phản ánh đúng hành vi được kiểm chứng.

## 7. Ngoại lệ checked và unchecked: không cấu hình tùy ý

Java phân biệt `RuntimeException`/`Error` (unchecked) và các checked exception như `IOException`. Mockito tôn trọng các ràng buộc checked exception của phương thức được mock: muốn `thenThrow(new IOException(...))`, phương thức phải cho phép ngoại lệ checked đó theo chữ ký (`throws IOException` hoặc kiểu cha phù hợp).

```java
import java.io.IOException;

interface DocumentGateway {
    String read(String path) throws IOException;
}

DocumentGateway gateway = org.mockito.Mockito.mock(DocumentGateway.class);
when(gateway.read("invoice.txt"))
        .thenThrow(new IOException("file unavailable"));
```

Trong đoạn ví dụ rời này, code cần nằm trong method được phép `throws IOException` (chẳng hạn một test `void test() throws IOException`) hoặc xử lý checked exception tương ứng. Nếu `StockGateway.availableUnits(...)` **không khai báo** `throws IOException`, viết `thenThrow(new IOException(...))` trên phương thức ấy là không hợp lệ theo quy tắc Mockito và có thể gây `MockitoException` trong lúc stubbing, chứ không phải một cách mô phỏng lỗi bình thường.

Muốn biểu diễn lỗi I/O trên interface không khai báo checked exception, có thể để adapter chuyển nó sang một unchecked exception có ý nghĩa với ứng dụng, rồi mock chính unchecked exception đó trong unit test. Không nên đổi kiểu ngoại lệ chỉ để làm test xanh mà không nhất quán với hợp đồng production.

## 8. Phương thức `void`: dùng `doThrow`, không dùng `thenThrow`

Đây là điểm dễ nhầm nhất trong chương **Ngoại lệ và phương thức `void`**. Cú pháp `when(mock.method()).thenThrow(...)` yêu cầu lời gọi `method()` là một biểu thức có giá trị; Java không cho truyền một phương thức `void` vào `when(...)`.

Với `ReservationStore.save(...)` trả `void`, cú pháp đúng là:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Database write failed"))
        .when(store).save("SKU-9", 2);
```

Một test kiểm tra lỗi ghi dữ liệu **không bị nuốt** bởi nhánh bắt ngoại lệ tồn kho:

```java
@Test
void storeFailureIsNotMisreportedAsStockOutage() {
    when(stockGateway.availableUnits("SKU-9")).thenReturn(5);
    doThrow(new IllegalStateException("Database write failed"))
            .when(store).save("SKU-9", 2);

    IllegalStateException ex = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-9", 2));

    assertEquals("Database write failed", ex.getMessage());
}
```

Để đưa đoạn trên vào class test ở mục 4, thêm `import static org.mockito.Mockito.doThrow;`. `doThrow(...).when(mock).voidMethod(...)` là cách viết hợp lệ cho `void`. Còn với `void` không được stub, mock thường **không làm gì**; nếu muốn diễn đạt rõ tính không hành động trong trường hợp đặc biệt có thể dùng `doNothing()`, nhưng với mock thông thường điều đó thường là thừa.

`doThrow(...)` cũng có thể dùng với phương thức có giá trị trả về, đặc biệt khi thao tác trên **spy**. Với spy, `when(spy.realMethod())` có thể gọi phương thức thật ngay lúc thiết lập stubbing; cú pháp `doThrow(...).when(spy).realMethod(...)` giúp tránh lời gọi thật tại thời điểm thiết lập. Chỉ dùng spy khi có lý do rõ ràng, vì nó dễ làm test phụ thuộc vào trạng thái và cách triển khai bên trong đối tượng.

## 9. Argument matcher và ngoại lệ chỉ xảy ra cho trường hợp cần kiểm thử

Không phải lời gọi nào cũng phải ném lỗi. Nếu muốn lỗi chỉ xảy ra ở một mã hàng, nên dùng đối số cụ thể:

```java
when(stockGateway.availableUnits("SKU-9"))
        .thenThrow(new StockUnavailableException("SKU-9 unavailable"));
```

Nếu mọi mã hàng đều lỗi trong kịch bản (và test không quan tâm mã hàng), có thể dùng matcher:

```java
import static org.mockito.ArgumentMatchers.anyString;

when(stockGateway.availableUnits(anyString()))
        .thenThrow(new StockUnavailableException("inventory API unavailable"));
```

`anyString()` khớp các chuỗi không-null; đừng xem nó là cách bỏ qua mọi lỗi truyền `null`. Nếu đối số chính xác là phần của hợp đồng, dùng `eq("SKU-9")` hoặc chính chuỗi `"SKU-9"` giúp test phát hiện SUT chuyển nhầm ID. Khi kết hợp nhiều matcher trong cùng một lời gọi, tuân theo quy tắc Mockito: đã dùng matcher cho một đối số thì những đối số còn lại cũng cần được biểu diễn bằng matcher tương ứng (như `eq(...)`).

Trong chế độ strict stubbing của `MockitoExtension`, cấu hình `"SKU-9"` nhưng SUT gọi `"SKU-8"` có thể dẫn tới cảnh báo sai đối số (`PotentialStubbingProblem`). Đừng dùng matcher rộng chỉ để che lỗi đó. Một test tốt thiết lập đúng tham số thực sự cần thiết cho kịch bản.

## 10. Những lỗi thường gặp khi dùng `thenThrow`

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không vào nhánh `catch` | Mock chưa được SUT dùng, hoặc lời gọi không khớp stub | Truyền đúng mock vào SUT, kiểm tra tham số và đường chạy |
| Test ném ngoại lệ ra ngoài thay vì trả kết quả dự kiến | SUT không bắt loại ngoại lệ đã cấu hình | Kiểm tra hợp đồng xử lý lỗi, `catch` đúng loại và phạm vi `try` |
| Compiler từ chối `when(mock.save(...))` | `save(...)` trả `void` | Chuyển sang `doThrow(...).when(mock).save(...)` |
| `MockitoException` với checked exception | Exception không được khai báo trong chữ ký phương thức được mock | Dùng checked exception hợp lệ hoặc một unchecked exception đúng hợp đồng |
| `UnnecessaryStubbingException` | Đã sắp đặt lỗi nhưng nhánh kiểm thử không gọi dependency | Bỏ stub thừa, không dùng `lenient()` để che vấn đề thường xuyên |
| Test chỉ kiểm tra `verify(...)` mà không kiểm tra xử lý lỗi | Xác minh tương tác nhưng bỏ qua kết quả mà người dùng quan sát | Assert kết quả hoặc ngoại lệ cuối cùng của SUT |
| `thenThrow(...)` được đặt sau khi SUT đã chạy | Stubbing xảy ra quá muộn | Thiết lập mock ở bước Arrange, trước bước Act |
| Test không ổn định do dùng spy | Phương thức thật chạy lúc stubbing hoặc spy giữ trạng thái thật | Cân nhắc mock interface; nếu cần spy, ưu tiên cú pháp `doThrow`/`doReturn` |

### Checklist kiểm thử lỗi theo Arrange – Act – Assert

1. **Arrange:** Xác định lỗi từ phụ thuộc nào, loại ngoại lệ nào, với đối số nào; cấu hình `when(...).thenThrow(...)` hoặc `doThrow(...)` cho `void`.
2. **Act:** Gọi **phương thức nghiệp vụ của SUT**, không chỉ gọi mock trực tiếp để chứng minh Mockito biết ném lỗi.
3. **Assert:** Kiểm tra SUT chuyển lỗi thành kết quả dự phòng, lan truyền ngoại lệ hay dừng side effect theo **hợp đồng nghiệp vụ**.
4. **Chọn lọc tương tác:** Chỉ dùng `verify`, `verifyNoInteractions` hoặc `ArgumentCaptor` khi số lần gọi, dữ liệu gửi đi hoặc việc không có side effect là yêu cầu cần bảo đảm.

## 11. Bài tập thực hành

1. **Ngoại lệ từ cổng tồn kho:** Đổi test outage để dùng `thenThrow(StockUnavailableException.class)` và giải thích vì sao không nên assert message cụ thể của dạng class.
2. **Phục hồi sau lỗi:** Sắp đặt lần gọi đầu ném `StockUnavailableException`, lần thứ hai trả tồn kho `5`. Kiểm tra hai lần gọi `reserve(...)` cho `RETRY_LATER` rồi `RESERVED`; xác định rõ có hay không cơ chế retry tự động.
3. **Ngoại lệ từ thao tác `void`:** Cho `ReservationStore.save(...)` ném `IllegalStateException` bằng `doThrow(...)`. Viết `assertThrows(...)` trên SUT và phân biệt với ngoại lệ tồn kho bị bắt.
4. **Trường hợp không đủ hàng:** Giữ stub `availableUnits("SKU-9")` trả `1` và thử thêm `thenThrow(...)` cho một ID không được dùng. Xác định vì sao strict stubbing có thể báo thiết lập dư thừa.
5. **Checked exception:** Tạo `DocumentGateway.read(...) throws IOException`, cho mock ném `IOException` và kiểm tra `assertThrows`. Sau đó thử thiết kế lại hợp đồng nếu caller không muốn tiếp xúc với checked exception.

**Ghi nhớ:** `thenThrow(...)` là công cụ tạo ngoại lệ **có kiểm soát** từ một phương thức mock có giá trị trả về. Hãy kiểm thử phản ứng của SUT thay vì chỉ kiểm tra cơ chế Mockito. Dùng `doThrow(...)` cho phương thức `void`, bảo đảm loại ngoại lệ phù hợp với chữ ký Java và cấu hình stub đúng đối số. Chỉ xác minh những tương tác thực sự thuộc hợp đồng, để test vẫn đáng tin khi refactor.
