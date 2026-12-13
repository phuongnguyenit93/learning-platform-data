# Phân biệt lời gọi được khai báo hành vi với lời gọi được kiểm chứng

## 1. Hai thao tác thường xuất hiện cạnh nhau nhưng không có cùng nhiệm vụ

Trong unit test Java với Mockito, ta thường gặp hai câu lệnh:

```java
when(stockLookup.availableUnits("SKU-7")).thenReturn(5);
verify(stockLookup).availableUnits("SKU-7");
```

Nhìn qua, cả hai đều nhắc tới `availableUnits("SKU-7")`. Nhưng **dòng thứ nhất khai báo một phản hồi giả lập (stubbing)**, còn **dòng thứ hai kiểm chứng một lời gọi đã thực sự xảy ra (interaction verification)**. Chúng trả lời hai câu hỏi hoàn toàn khác:

- **Stubbing:** “Nếu đối tượng đang kiểm thử gọi collaborator như thế này, nó sẽ nhận dữ liệu hoặc lỗi gì?”
- **Verification:** “Trong khi thực thi hành vi nghiệp vụ, collaborator có thật sự được gọi như kỳ vọng không?”

Đây là nội dung trọng tâm của chương **Kiểm chứng tương tác**. Hiểu ranh giới này giúp biết khi nào dùng `when(...).thenReturn(...)`, `verify(...)`, `times(...)`, `never()` hoặc `ArgumentCaptor` mà không biến test thành một bản sao dễ vỡ của cấu trúc code nội bộ.

Trong bài, ta dùng một tình huống đặt trước hàng hóa: `ReservationService` phải tra tồn kho qua `StockLookup` trước khi yêu cầu `ReservationStore` lưu đơn. Các ví dụ dùng **Java 17, JUnit Jupiter 5 và Mockito 5**; không cần database hoặc API thật.

## 2. So sánh stubbing và verification

| Khía cạnh | Khai báo hành vi (stubbing) | Kiểm chứng lời gọi (verification) |
| --- | --- | --- |
| Mục đích | Điều khiển **đầu vào gián tiếp** mà SUT sẽ nhận | Kiểm tra **tương tác thực tế** của SUT với collaborator |
| API phổ biến | `when(...).thenReturn(...)`, `thenThrow(...)`, `doReturn(...)` | `verify(...)`, `times(...)`, `never()`, `verifyNoInteractions(...)` |
| Vị trí thường gặp | **Arrange**, trước khi gọi SUT | **Assert**, sau khi gọi SUT |
| Nếu SUT không gọi phương thức đã stub | Không có phản hồi nào được tiêu thụ; strict stubs có thể cảnh báo stub dư | `verify(...)` yêu cầu lời gọi đó sẽ **thất bại** |
| Nếu SUT gọi phương thức nhưng không được stub | Mock dùng *default answer* (ví dụ `0` cho `int`) | `verify(...)` vẫn có thể xác nhận lời gọi đã diễn ra |
| Điều được chứng minh | Điều kiện test đã được thiết lập cho lời gọi **khớp** | Lời gọi phù hợp đã thực sự xảy ra với số lần/đối số yêu cầu |
| Điều **không** được chứng minh | Không tự chứng minh SUT gọi phương thức hay trả kết quả đúng | Không cấu hình giá trị trả về, không tự chứng minh kết quả nghiệp vụ đúng |

Hai thao tác có thể dùng chung trong một test nếu hợp đồng đòi cả **đầu vào phụ thuộc** và **tác động có thể quan sát**. Nhưng không bắt buộc cứ có `when` là phải có `verify` tương ứng.

### 2.1. Sơ đồ luồng test

```mermaid
flowchart TD
    A["Arrange: khi tra SKU-7, mock trả 5"] --> B["Act: gọi SUT.reserve(SKU-7, 2)"]
    B --> C["SUT gọi StockLookup.availableUnits"]
    C --> D["Mockito cung cấp giá trị theo stub"]
    D --> E["SUT quyết định và gọi ReservationStore.save"]
    E --> F["Assert: kiểm tra trạng thái trả về"]
    F --> G["Verify: kiểm tra lời gọi save thực tế"]
```

Lúc viết `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)`, Mockito có xử lý lời gọi mock để **đăng ký stub**. Nhưng thao tác thiết lập đó không phải là việc **SUT đã tra kho**. Khi xác minh lời gọi nghiệp vụ, Mockito phân biệt thao tác stubbing với các invocation thực tế cần kiểm chứng; không được xem dòng `when(...)` là một bằng chứng `verify` đã thành công.

## 3. Xác định hợp đồng nghiệp vụ trước khi chọn `verify`

Giả sử hệ thống có các quy tắc sau:

1. Mã hàng không được rỗng và số lượng đặt phải dương.
2. Nếu tồn kho nhỏ hơn số lượng yêu cầu, trả `OUT_OF_STOCK` và **không lưu**.
3. Nếu tồn kho đủ, tạo một yêu cầu lưu với **đúng mã hàng và số lượng**, rồi trả `RESERVED`.
4. Đầu vào không hợp lệ phải bị từ chối trước khi truy vấn tồn kho hay ghi dữ liệu.

Khi lập test case, ta phân biệt:

| Kịch bản | Giá trị cần stub | Kết quả cần assert | Tương tác cần kiểm chứng |
| --- | --- | --- | --- |
| Tồn kho 5, yêu cầu 2 | `availableUnits("SKU-7") → 5` | `RESERVED` | Lưu đúng một `Reservation("SKU-7", 2)` |
| Tồn kho 1, yêu cầu 2 | `availableUnits("SKU-7") → 1` | `OUT_OF_STOCK` | Không gọi kho lưu |
| Số lượng 0 | **Không cần stub** | Ném `IllegalArgumentException` | Không gọi tra kho hoặc lưu đơn |

Vì `ReservationStore.save(...)` là **side effect** không trả dữ liệu, ta cần kiểm chứng lời gọi của nó để bảo đảm việc lưu đơn. Với `StockLookup.availableUnits(...)`, ta chủ yếu cần dữ liệu để SUT ra quyết định; nếu số lần tra kho **không nằm trong hợp đồng**, không nhất thiết phải `verify` phương thức đó.

## 4. Tạo các thành phần production trong Java

Đặt ba interface/record/class dưới package `com.example.reservation`, mỗi khai báo `public` trong file Java tương ứng ở `src/main/java/com/example/reservation/`.

### 4.1. Hợp đồng phụ thuộc

```java
// StockLookup.java
package com.example.reservation;

public interface StockLookup {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(Reservation reservation);
}
```

```java
// Reservation.java
package com.example.reservation;

public record Reservation(String sku, int quantity) {}
```

`StockLookup` là nguồn **đầu vào gián tiếp**; `ReservationStore` là ranh giới **tác động ra ngoài**. `Reservation` là record Java nên mặc định có `equals/hashCode` theo giá trị, tiện cho việc xác minh dữ liệu nghiệp vụ.

### 4.2. Đối tượng đang kiểm thử (SUT)

```java
// ReservationService.java
package com.example.reservation;

import java.util.Objects;

public final class ReservationService {
    public enum Result {
        RESERVED,
        OUT_OF_STOCK
    }

    private final StockLookup stockLookup;
    private final ReservationStore store;

    public ReservationService(StockLookup stockLookup,
                              ReservationStore store) {
        this.stockLookup = Objects.requireNonNull(stockLookup, "stockLookup");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Result reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        if (stockLookup.availableUnits(sku) < quantity) {
            return Result.OUT_OF_STOCK;
        }

        store.save(new Reservation(sku, quantity));
        return Result.RESERVED;
    }
}
```

Constructor injection cho phép test thay thế hai thành phần hạ tầng bằng Mockito mock mà vẫn thực thi **logic thật** của `ReservationService`. Không mock chính SUT: nếu ta stub phương thức `reserve(...)` thì unit test chỉ kiểm tra lại Mockito, không kiểm tra nghiệp vụ đặt hàng.

## 5. Bài test hoàn chỉnh: stub dữ liệu, verify side effect

Tạo `src/test/java/com/example/reservation/ReservationServiceTest.java` trong dự án đã cài JUnit Jupiter và `mockito-junit-jupiter`:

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
    @Mock StockLookup stockLookup;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(stockLookup, store);
    }

    @Test
    void savesReservationWhenEnoughStockIsAvailable() {
        // Arrange: cấu hình kết quả của phụ thuộc tra kho.
        when(stockLookup.availableUnits("SKU-7")).thenReturn(5);

        // Act: thực thi logic thật của SUT.
        ReservationService.Result actual = service.reserve("SKU-7", 2);

        // Assert: hai khía cạnh quan sát được theo hợp đồng.
        assertEquals(ReservationService.Result.RESERVED, actual);
        verify(store).save(new Reservation("SKU-7", 2));
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        when(stockLookup.availableUnits("SKU-7")).thenReturn(1);

        ReservationService.Result actual = service.reserve("SKU-7", 2);

        assertEquals(ReservationService.Result.OUT_OF_STOCK, actual);
        verifyNoInteractions(store);
    }

    @Test
    void invalidQuantityDoesNotUseDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-7", 0));

        verifyNoInteractions(stockLookup, store);
    }
}
```

Điểm quan trọng trong test thành công:

- `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)` **khai báo** tồn kho là 5 để SUT có thể đi vào nhánh thành công. Dòng này **không xác nhận** SUT đã đọc tồn kho.
- `assertEquals(RESERVED, actual)` kiểm tra **kết quả** phương thức cho caller.
- `verify(store).save(new Reservation("SKU-7", 2))` kiểm tra **tác động ghi dữ liệu** đã xảy ra **đúng một lần** với giá trị phù hợp. Mockito dùng `Reservation.equals(...)` để so sánh đối số.

Nếu quên `when(...)` trong test thành công, giá trị mặc định của mock cho `int` thường là `0`; SUT trả `OUT_OF_STOCK` và assertion thất bại. Nếu chỉ khai báo `when(...)` nhưng không gọi `service.reserve(...)`, test không hề chứng minh một hành vi nào.

Các ví dụ chạy bằng `./gradlew test` (hoặc `.\gradlew.bat test` trên Windows) hay `mvn test` khi dự án đã cấu hình runner JUnit Platform. Bài này không thay thế cấu hình build của dự án.

## 6. Lỗi tư duy thứ nhất: stub không chứng minh đã có lời gọi

Xét một đoạn test **sai mục đích**, chỉ ghi:

```java
@Test
void misleadingStubOnlyTest() {
    StockLookup stock = org.mockito.Mockito.mock(StockLookup.class);

    when(stock.availableUnits("SKU-7")).thenReturn(5);

    // Không có lời gọi SUT, không có assertion.
}
```

Ở một test dùng mock tạo thủ công như trên, đoạn code có thể kết thúc mà không xác thực điều gì. Trong test có `MockitoExtension` và strict stubbing, câu `when(...)` không được dùng còn có thể bị báo `UnnecessaryStubbingException`. **Cảnh báo stub không dùng không biến stub thành một lời chứng minh nghiệp vụ**: nó chỉ giúp phát hiện setup có khả năng thừa hoặc sai.

Nếu sau khi stub ta thêm:

```java
verify(stock).availableUnits("SKU-7");
```

mà không gọi SUT trước đó, `verify` phải thất bại: không có invocation nghiệp vụ nào để xác minh. Dòng `when(...)` ở Arrange không được coi như SUT đã gọi mock.

## 7. Lỗi tư duy thứ hai: verify không bảo đảm phản hồi hay kết quả đúng

Một mock **không có stub** vẫn ghi nhận invocation. Ví dụ dưới đây chủ ý minh họa **test yếu**, không nên giữ như test nghiệp vụ thật:

```java
@Test
void weakTestChecksOnlyThatStockWasConsulted() {
    StockLookup stock = org.mockito.Mockito.mock(StockLookup.class);
    ReservationStore store = org.mockito.Mockito.mock(ReservationStore.class);
    ReservationService service = new ReservationService(stock, store);

    service.reserve("SKU-7", 2);

    verify(stock).availableUnits("SKU-7"); // Pass.
}
```

`verify(stock)` thành công vì SUT thực sự đã gọi tra kho. Tuy nhiên, do chưa stub phương thức trả `int`, Mockito trả mặc định `0` và SUT đi vào nhánh `OUT_OF_STOCK`. Test trên **không chứng minh đã đặt hàng thành công**, dù kết quả hiển thị xanh.

Để kiểm tra kịch bản thành công, ta cần **stub tồn kho phù hợp**, gọi SUT và **assert kết quả hoặc side effect theo hợp đồng**. `verify` không thể thay thế một assertion về trạng thái `RESERVED` hoặc yêu cầu lưu đơn.

## 8. Các mức kiểm chứng lời gọi trong Mockito

Sau khi SUT đã chạy, `verify(...)` có nhiều chế độ, nhưng chỉ nên sử dụng những chế độ phản ánh yêu cầu thực tế:

| Mã Mockito | Ý nghĩa | Khi nào nên dùng |
| --- | --- | --- |
| `verify(store).save(reservation)` | Lời gọi với đối số phù hợp xảy ra **đúng một lần** (mặc định `times(1)`) | Một đơn hợp lệ chỉ được lưu một lần |
| `verify(store, times(2)).save(reservation)` | Đúng hai lần | Quy tắc nghiệp vụ yêu cầu hai lần, không phải chỉ do code hiện tại có hai bước |
| `verify(store, never()).save(any())` | Không có lời gọi `save` nào với đối số khớp `any()` | Muốn cấm lưu trong kịch bản lỗi (lưu ý `any()` khớp cả null ở Mockito hiện đại) |
| `verify(stockLookup, atLeastOnce()).availableUnits("SKU-7")` | Một hoặc nhiều lời gọi | Chỉ khi số lần cụ thể không quan trọng nhưng bắt buộc phải tra kho |
| `verifyNoInteractions(store)` | Không có invocation nào trên mock `store` | Hành vi lỗi phải tránh mọi side effect từ store |
| `verifyNoMoreInteractions(store)` | Không còn invocation chưa được xác minh trên mock | Chỉ khi hợp đồng yêu cầu kiểm soát mọi tương tác còn lại |

Với `verify(mock).method(...)`, mặc định đã là `times(1)`, nên không cần viết `times(1)` nếu không cải thiện độ rõ ràng. `never()` tương đương `times(0)` cho lời gọi được chỉ định.

Đoạn mã minh họa thêm (đặt trong class test có import tương ứng):

```java
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.ArgumentMatchers.any;

// Khi đã thực thi SUT:
verify(store, times(1)).save(new Reservation("SKU-7", 2));
verify(stockLookup, atLeastOnce()).availableUnits("SKU-7");

// Trường hợp không đủ tồn kho, dùng một trong hai dạng:
verify(store, never()).save(any());
// Hoặc chặt hơn: cấm tất cả lời gọi tới store.
verifyNoInteractions(store);
```

Đây là **các lựa chọn cho từng kịch bản**, không phải danh sách lệnh được chạy nối tiếp trong một test. Nếu muốn `verify(..., never())` với `Reservation` cụ thể, ghi rõ đối số đó; nếu muốn chứng minh **không có bất kỳ lần lưu nào**, `verifyNoInteractions(store)` thường thể hiện ý định trực tiếp hơn.

## 9. Matchers trong stubbing và trong verification

Cả `when(...)` và `verify(...)` đều dùng được `ArgumentMatchers`, nhưng không vì thế mà chúng cùng chức năng:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

// Arrange: mọi SKU không-null đều được giả lập có 5 đơn vị.
when(stockLookup.availableUnits(anyString())).thenReturn(5);

// Act: SUT nhận SKU-7.
service.reserve("SKU-7", 2);

// Assert: chỉ kiểm tra lời gọi tra đúng mã SKU-7 nếu hợp đồng cần.
verify(stockLookup).availableUnits(eq("SKU-7"));
```

Matcher trong **stubbing** quyết định **lời gọi nào nhận phản hồi giả**; matcher trong **verification** quyết định **lời gọi nào được xem là phù hợp với kỳ vọng**. `anyString()` quá rộng có thể che sai ID nếu ID quan trọng, nên dùng `"SKU-7"` ngay trong stub khi muốn cấu hình chính xác cho tình huống.

Khi phương thức có nhiều tham số, không trộn matcher với giá trị literal trong **cùng một lời gọi Mockito**:

```java
// Sai nếu đã dùng matcher cho một tham số:
verify(gateway).send("SKU-7", anyString());

// Đúng:
verify(gateway).send(eq("SKU-7"), anyString());
```

Đoạn này chỉ minh họa quy tắc, giả sử có collaborator `gateway` với phương thức `send(String, String)`. Nếu thực hiện sai, Mockito có thể ném `InvalidUseOfMatchersException`. Không lưu giá trị trả về của matcher vào biến rồi dùng bên ngoài `when`/`verify`.

## 10. Dùng `ArgumentCaptor` khi phải kiểm tra dữ liệu được gửi đi

Trong `ReservationService`, đối số của `save(...)` là một record có `equals` theo giá trị. Vì vậy, cách ngắn nhất vẫn là:

```java
verify(store).save(new Reservation("SKU-7", 2));
```

Nếu request phức tạp hơn, cần nhiều assertion dễ chẩn đoán, có thể dùng `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;

when(stockLookup.availableUnits("SKU-7")).thenReturn(5);
service.reserve("SKU-7", 2);

ArgumentCaptor<Reservation> captor =
        ArgumentCaptor.forClass(Reservation.class);
verify(store).save(captor.capture());

Reservation saved = captor.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
```

Đoạn này là **một cách viết thay thế** phần assertion trong một test có sẵn `stockLookup`, `store` và `service`; không phải file Java độc lập. `capture()` xuất hiện trong lời gọi `verify(...)`, nên captor ghi nhận **đối số của invocation đã xảy ra**. Nó không tự khiến `save(...)` được gọi. Nếu SUT không gọi `save(...)`, verification thất bại.

Đừng dùng captor hoặc kiểm tra từng trường nhỏ nếu chỉ cần so sánh `Reservation` bằng giá trị là đã đủ: càng nhiều kiểm chứng không cần thiết thì việc bảo trì test càng khó.

## 11. `verifyNoInteractions`, `verifyNoMoreInteractions` và strict stubbing

Ba khái niệm này dễ bị nhầm lẫn:

### 11.1. Không có tương tác nào

```java
verifyNoInteractions(stockLookup, store);
```

Lệnh này chứng minh các mock **chưa nhận invocation nghiệp vụ nào**. Nó phù hợp với nhánh từ chối dữ liệu đầu vào trước khi truy cập phụ thuộc.

### 11.2. Không còn tương tác **chưa xác minh**

```java
verify(store).save(new Reservation("SKU-7", 2));
verifyNoMoreInteractions(store);
```

Khác với `verifyNoInteractions`, cách này **cho phép** những lời gọi đã được xác minh và chỉ phản đối những lời gọi *chưa được kiểm chứng*. Ví dụ nếu SUT gọi thêm `store.flush()` thì câu lệnh thứ hai có thể thất bại, ngay cả khi hợp đồng nghiệp vụ không quan tâm `flush()`. Vì vậy, không thêm `verifyNoMoreInteractions(...)` theo thói quen.

### 11.3. Strict stubbing không phải verification

`MockitoExtension` thường dùng chế độ `STRICT_STUBS`:

- Nếu một stub không hề được sử dụng, Mockito có thể báo `UnnecessaryStubbingException`.
- Nếu lời gọi không khớp đối số đã stub, Mockito có thể báo `PotentialStubbingProblem` trong một số tình huống.
- Trong chế độ `STRICT_STUBS`, **invocation dùng một stub hợp lệ được xem là đã xác minh** cho mục đích `verifyNoMoreInteractions(...)`; với cấu hình strictness khác, tương tác stubbed có thể vẫn bị tính là chưa xác minh.

Những tiện ích đó giúp phát hiện setup sai, **không thay thế assertion về kết quả nghiệp vụ**. Đặc biệt, việc mock báo “stub đã được dùng” không có nghĩa SUT đã lưu đơn hoặc tính đúng số lượng. Một test xanh vẫn cần kiểm tra output/side effect quan trọng. Tránh chuyển toàn bộ test sang `lenient()` chỉ để che những stub thừa; tốt hơn là xóa setup không dùng và chỉ khai báo dữ liệu cần thiết cho từng test.

## 12. Kiểm chứng thứ tự: khi nào `InOrder` là hợp đồng?

Mockito có `InOrder` để kiểm tra thứ tự invocation giữa các mock:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(stockLookup, store);
order.verify(stockLookup).availableUnits("SKU-7");
order.verify(store).save(new Reservation("SKU-7", 2));
```

Đoạn minh họa giả định SUT đã chạy một lần ở nhánh đủ hàng; nếu dữ liệu không được stub cho đủ hàng, `save` sẽ không xảy ra. Chỉ yêu cầu **đọc tồn kho trước khi lưu** nếu điều đó là điều kiện nghiệp vụ hoặc an toàn bắt buộc. Nếu service được refactor sang cơ chế đọc và chuẩn bị song song nhưng kết quả đúng và không phá vỡ hợp đồng, kiểm chứng thứ tự quá chặt có thể khiến test thất bại vô ích.

Nhiều trường hợp chỉ cần assert `RESERVED` và `verify(store).save(...)`, không cần `InOrder`. **Test tương tác vừa đủ** là test thể hiện đúng ràng buộc mà người dùng hoặc hệ thống bên ngoài thực sự trông đợi.

## 13. Các lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Có `when(...).thenReturn(...)` nhưng test không kiểm tra gì | Chỉ sắp đặt phản hồi, chưa chạy/assert SUT | Bổ sung Act và assertion nghiệp vụ |
| `verify(mock).method(...)` thất bại dù đã stub | Stub không tạo invocation nghiệp vụ | Gọi SUT trước verify, kiểm tra đường chạy |
| `verify(...)` pass nhưng kết quả nghiệp vụ sai | Chỉ xác minh lời gọi, chưa kiểm tra output | Thêm `assertEquals`/`assertThrows` hoặc kiểm tra side effect |
| `verify(..., times(1))` thất bại vì gọi hai lần | SUT gọi lặp hoặc test ràng buộc số lần quá chặt | Xác định số lần có thuộc hợp đồng hay không |
| `verifyNoInteractions(store)` thất bại | SUT vẫn có lời gọi tới store | Kiểm tra nhánh và quy tắc side effect |
| `verifyNoMoreInteractions(...)` gây test đỏ khi refactor | Test kiểm soát cả chi tiết phụ không quan trọng | Chỉ verify các hành vi quan trọng |
| `UnnecessaryStubbingException` | Dữ liệu stub không tham gia kịch bản | Xóa stub thừa, không lạm dụng `lenient()` |
| `PotentialStubbingProblem` | Stub đối số A nhưng SUT gọi B | Kiểm tra ID/matcher và đúng luồng nghiệp vụ |
| `ArgumentCaptor.getValue()` không có dữ liệu | Không có lời gọi được capture thành công | Dùng captor trong `verify` sau Act |
| Xác minh nhầm đối tượng | SUT dùng dependency khác instance được test verify | Truyền đúng mock vào constructor của SUT |

## 14. Bài tập thực hành

1. **Stub nhưng không verify:** Viết test chỉ cấu hình `when(stockLookup.availableUnits("SKU-7")).thenReturn(5)` và không gọi SUT. Giải thích vì sao test chưa chứng minh nghiệp vụ; quan sát cảnh báo strict stubs nếu dùng `MockitoExtension`.
2. **Verify nhưng không stub:** Gọi `reserve("SKU-7", 2)` trên mock `StockLookup` chưa có stub rồi `verify(stockLookup).availableUnits("SKU-7")`. Test có thể xanh nhưng kết quả là gì? Thêm assertion phù hợp để phát hiện sai.
3. **Cấm side effect:** Với tồn kho chỉ có 1 đơn vị, kiểm tra SUT trả `OUT_OF_STOCK` và `verifyNoInteractions(store)`. Hãy cố ý sửa SUT để lưu cả khi thiếu hàng; test phải thất bại.
4. **Đúng số lần:** Giả sử hợp đồng cấm ghi trùng một đơn. Hãy thêm lỗi gọi `store.save(...)` hai lần ở nhánh đủ hàng, rồi xem `verify(store).save(...)` phát hiện như thế nào.
5. **ArgumentCaptor:** Thay verify dùng record equality bằng một captor, assert `sku` và `quantity` riêng. Đổi số lượng lưu trong SUT để tạo test đỏ.
6. **Tránh test dễ vỡ:** Có một `verifyNoMoreInteractions(stockLookup, store)` chỉ để giữ mọi lời gọi y nguyên. Hãy xác định điều gì thực sự thuộc hợp đồng và bỏ những kiểm chứng còn lại.

### Checklist trước khi kết thúc

- [ ] Tôi phân biệt được **cấu hình phản hồi** với **xác minh invocation đã xảy ra**.
- [ ] Tôi luôn chạy SUT thật trước khi verify.
- [ ] Tôi assert kết quả nghiệp vụ, không chỉ kiểm tra mock được gọi.
- [ ] Tôi chỉ xác minh side effect hoặc số lần/thứ tự gọi khi hợp đồng đòi hỏi.
- [ ] Tôi hiểu `verify(mock).method()` mặc định là chính xác một lần.
- [ ] Tôi chọn `verifyNoInteractions` hay `verifyNoMoreInteractions` theo đúng ý nghĩa.
- [ ] Tôi không nhầm strict stubbing với một assertion nghiệp vụ.
- [ ] Tôi dùng `ArgumentCaptor` khi cần kiểm tra dữ liệu gửi đi mà so sánh trực tiếp không đủ rõ.

**Ghi nhớ:** `when(...).thenReturn(...)` mô tả **collaborator sẽ trả gì khi được gọi**, còn `verify(...)` kiểm tra **collaborator đã được gọi như thế nào** trong hành vi vừa chạy. Hai kỹ thuật bổ trợ nhau nhưng không thay thế nhau; quan trọng nhất vẫn là assert kết quả và tác động theo hợp đồng nghiệp vụ. Một unit test tốt vừa cô lập phụ thuộc bằng test double, vừa chỉ xác minh **đủ** tương tác cần thiết để không dễ vỡ khi refactor.
