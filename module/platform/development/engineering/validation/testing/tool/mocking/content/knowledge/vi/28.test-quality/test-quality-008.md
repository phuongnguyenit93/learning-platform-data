# Tên test diễn đạt điều kiện, hành động và kết quả

## 1. Tên test là thông báo chẩn đoán đầu tiên

Khi một test thất bại trong CI, người đọc thường nhìn vào **tên test trước**, sau đó mới mở stack trace và code. Một tên như `testReserve1` không cho biết dữ liệu nào gây lỗi, service đã làm gì hoặc kết quả mong đợi là gì. Một tên như `reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent` đã cho người đọc biết ngay kịch bản đang được kiểm tra.

Tên test tốt nên trả lời được ba câu hỏi:

1. **Điều kiện (Condition):** trạng thái hoặc dữ liệu đầu vào nào đang được thiết lập?
2. **Hành động (Action):** hành vi công khai nào được thực hiện?
3. **Kết quả (Expected result):** người gọi quan sát được kết quả gì?

~~~text
                 TÊN TEST
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
   ĐIỀU KIỆN     HÀNH ĐỘNG    KẾT QUẢ
   stock < qty   reserve()   trả empty,
                             không phát event
        \           |           /
         \          |          /
          +---------+---------+
                    |
                    v
    reserve_whenStockIsInsufficient_returnsEmpty
    WithoutPublishingEvent
~~~

Trong ví dụ trên, test mô tả một kịch bản nghiệp vụ cụ thể: **khi tồn kho không đủ, hành động giữ hàng trả về kết quả rỗng và không phát sự kiện thành công**.

Trong chương **Chất lượng bài kiểm thử** của module thực hành test double và Mockito, bài này tập trung vào việc đặt tên test dễ đọc, dễ tìm và hữu ích khi chẩn đoán. Một tên test rõ ràng giúp người đọc hiểu **hợp đồng đang được bảo vệ**, đồng thời tránh gắn bài kiểm thử vào chi tiết implementation có thể thay đổi khi refactor.

## 2. Một cấu trúc tên dễ áp dụng

Một quy ước phổ biến cho Java là:

~~~text
<methodUnderTest>_when<condition>_<expectedOutcome>
~~~

Ví dụ:

| Phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Hành động | `reserve` | Method công khai đang được kiểm thử. |
| Điều kiện | `whenStockIsInsufficient` | Tồn kho nhỏ hơn số lượng yêu cầu. |
| Kết quả | `returnsEmptyWithoutPublishingEvent` | Không tạo reservation và không phát sự kiện. |

Ghép lại:

~~~java
void reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent()
~~~

Tên có thể dài hơn tên production method, vì nhiệm vụ của nó là **mô tả kịch bản kiểm thử**. Tuy vậy, không cần đưa mọi biến, mọi bước setup và mọi assertion vào tên.

### Một vài biến thể hợp lệ

| Quy ước | Ví dụ | Điểm mạnh |
| --- | --- | --- |
| Method – condition – result | `reserve_whenStockIsInsufficient_returnsEmpty` | Nhìn rõ hành động, điều kiện và kết quả theo thứ tự. |
| Should – behavior – when condition | `shouldReturnEmpty_whenStockIsInsufficient` | Đọc gần ngôn ngữ tự nhiên. |
| Given – when – then | `givenInsufficientStock_whenReserving_thenReturnsEmpty` | Nhấn mạnh cấu trúc BDD. |
| Condition – action – result | `insufficientStock_reserve_returnsEmpty` | Ngắn, phù hợp một số quy ước dự án. |

Không có một cấu trúc duy nhất bắt buộc cho mọi codebase. **Chọn một quy ước và dùng nhất quán** trong cùng module/dự án. Đừng trộn tùy tiện:

~~~java
void testReserve1() {}
void shouldReserve() {}
void reserve_whenStockIsInsufficient_returnsEmpty() {}
void givenStock_whenReserve_thenOk() {}
~~~

Khi các tên test theo những kiểu không liên quan, người đọc phải học lại cách đặt tên mỗi lần chuyển class.

## 3. Ba thành phần phải cụ thể như thế nào?

### 3.1. Điều kiện: nói điều gì khác biệt trong kịch bản

Điều kiện tốt thường chỉ ra dữ liệu hoặc trạng thái làm thay đổi nhánh nghiệp vụ:

- `whenStockIsInsufficient`
- `whenRequestedQuantityIsZero`
- `whenCustomerIsNotEligible`
- `whenPaymentGatewayTimesOut`
- `whenProductDoesNotExist`

Điều kiện yếu hoặc mơ hồ:

- `whenInvalid`
- `whenError`
- `whenSomethingHappens`
- `whenDataIsWrong`

Ví dụ `whenInvalid` không cho biết input sai ở đâu: mã sản phẩm rỗng, số lượng âm, hay trạng thái đơn hàng không hợp lệ? Một test thất bại sẽ khó định vị hơn.

**Chỉ đưa điều kiện quan trọng vào tên.** Không cần mô tả mọi giá trị fixture:

~~~java
// Quá chi tiết, dễ biến tên test thành bản sao của setup:
void reserve_whenSkuIsSKU123AndQuantityIs2AndStockIs1_returnsEmpty()
~~~

Tên tốt hơn:

~~~java
void reserve_whenStockIsInsufficient_returnsEmpty()
~~~

Giá trị cụ thể vẫn được thể hiện trong Arrange và failure message.

### 3.2. Hành động: nêu API hoặc thao tác đang được kiểm tra

Tên nên giúp người đọc biết service/API nào đang được thực hiện:

~~~java
reserve_whenStockIsSufficient_returnsReservation()
cancel_whenReservationExists_marksItCancelled()
publish_whenEventIsValid_sendsEvent()
~~~

Nếu test chỉ kiểm tra một class/method, tên method under test thường đủ để thể hiện action. Nếu test có nhiều bước nghiệp vụ, có thể dùng cụm từ mô tả thao tác chính thay vì liệt kê toàn bộ helper nội bộ.

Không nên đặt tên dựa trên method private:

~~~java
// Dễ vỡ khi refactor:
void buildReservationKey_whenSkuHasSpaces_trimsBeforeConcatenating()
~~~

Nếu hợp đồng cần bảo vệ là service giữ hàng nhận SKU có khoảng trắng rồi xử lý đúng, tên hướng tới public behavior sẽ bền hơn:

~~~java
void reserve_whenSkuContainsOuterSpaces_usesNormalizedSku()
~~~

### 3.3. Kết quả: nói điều người gọi có thể quan sát

Kết quả tốt là kết quả cụ thể, có thể kiểm chứng:

- `returnsEmpty`
- `returnsReservation`
- `throwsIllegalArgumentException`
- `publishesReservationEvent`
- `doesNotPublishEvent`
- `preservesExistingBalance`

Kết quả yếu:

- `works`
- `success`
- `correct`
- `doesTheRightThing`
- `passes`

Tên `reserve_whenStockIsSufficient_works` không cho biết service trả reservation, lưu dữ liệu hay phát event. Hãy nêu kết quả quan trọng thay cho từ “works”.

## 4. Tên test nên nói về hợp đồng, không nói về implementation

Một test tốt bảo vệ hành vi có ý nghĩa với người gọi. Nó không cần mô tả mọi lệnh mà service đang thực thi.

| Tên dễ vỡ | Tên bám vào hành vi | Vì sao tên thứ hai bền hơn |
| --- | --- | --- |
| `reserve_callsRepositoryFindOnceAndThenSaveOnce` | `reserve_whenStockIsSufficient_returnsReservation` | Nêu kết quả nghiệp vụ; implementation có thể thay đổi cách đọc/lưu. |
| `reserve_usesHashMapCache` | `reserve_whenSkuWasPreviouslyLoaded_usesAvailableStock` | Không khóa vào cấu trúc dữ liệu. |
| `reserve_invokesPrivateValidateMethod` | `reserve_whenQuantityIsZero_throwsIllegalArgumentException` | Mô tả quy tắc input công khai. |
| `reserve_createsExactlyOneHelperObject` | `reserve_whenStockIsSufficient_publishesReservation` | Không yêu cầu số lượng object nội bộ nếu không phải hợp đồng. |
| `reserve_callsPublisherAfterSaveMethod` | `reserve_whenStockIsSufficient_persistsBeforePublishing` | Nêu thứ tự nếu thứ tự đó có ý nghĩa nghiệp vụ. |

### Khi nào tên được phép nhắc đến tương tác?

Với module test double và Mockito, có những tương tác **là một phần hợp đồng**:

- Không phát thông báo khi thanh toán thất bại.
- Không ghi dữ liệu khi input không hợp lệ.
- Lưu reservation trước khi công bố sự kiện nếu hệ thống yêu cầu thứ tự đó.

Trong các trường hợp này, tên có thể nói rõ:

~~~java
reserve_whenStockIsInsufficient_doesNotPublishEvent()
save_whenValidationFails_doesNotCallRepository()
pay_whenGatewayDeclines_doesNotEmitPaymentSucceededEvent()
~~~

Nhưng tránh biến tên thành danh sách mọi lời gọi Mockito:

~~~java
// Quá lệ thuộc implementation:
reserve_callsFind_thenCallsSave_thenCallsMapper_thenCallsPublisher()
~~~

Nếu refactor thêm mapper hoặc thay repository bằng một port khác mà hợp đồng không đổi, test không nên cần đổi tên chỉ vì chuỗi nội bộ đã thay đổi.

## 5. Ví dụ JUnit 5 và Mockito: tên test diễn đạt điều kiện, hành động, kết quả

Ta kiểm thử một service giữ hàng. Service nhận một SKU và số lượng; nếu dữ liệu hợp lệ và tồn kho đủ, service lưu reservation, phát sự kiện và trả reservation. Nếu tồn kho không đủ, service trả `Optional.empty()` và không phát sự kiện.

Các dependency:

- `InventoryPort`: truy vấn tồn kho và lưu reservation.
- `ReservationEvents`: phát sự kiện nghiệp vụ.
- `ReservationService`: logic thật cần kiểm thử.

### 5.1. Dependency Maven minh họa

Với Java 17, JUnit Jupiter và Mockito:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các phiên bản trên là ví dụ được ghim cho bài học, **không phải khẳng định phiên bản mới nhất**. Dự án cần JUnit Platform/Surefire tương thích. Ví dụ không cần Spring hoặc database thật.

### 5.2. File test tự chứa

Tạo `src/test/java/demo/ReservationServiceTest.java`:

~~~java
package demo;

import java.util.Optional;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    record Reservation(String sku, int quantity) {}
    record ReservationCreated(String sku, int quantity) {}

    interface InventoryPort {
        int available(String sku);
        void save(Reservation reservation);
    }

    interface ReservationEvents {
        void publish(ReservationCreated event);
    }

    static final class ReservationService {
        private final InventoryPort inventory;
        private final ReservationEvents events;

        ReservationService(
                InventoryPort inventory,
                ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        Optional<Reservation> reserve(String sku, int quantity) {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "SKU hoặc số lượng không hợp lệ");
            }

            int available = inventory.available(sku);
            if (available < quantity) {
                return Optional.empty();
            }

            Reservation reservation =
                new Reservation(sku, quantity);
            inventory.save(reservation);
            events.publish(
                new ReservationCreated(sku, quantity));

            return Optional.of(reservation);
        }
    }

    @Mock
    InventoryPort inventory;

    @Mock
    ReservationEvents events;

    @InjectMocks
    ReservationService service;

    @Test
    void reserve_whenStockCoversQuantity_returnsReservationAndPublishesEvent() {
        // Arrange
        when(inventory.available("SKU-1")).thenReturn(5);
        ArgumentCaptor<ReservationCreated> eventCaptor =
            ArgumentCaptor.forClass(ReservationCreated.class);

        // Act
        Optional<Reservation> result =
            service.reserve("SKU-1", 2);

        // Assert
        assertEquals(
            Optional.of(new Reservation("SKU-1", 2)),
            result);
        verify(inventory).available("SKU-1");
        verify(inventory).save(
            new Reservation("SKU-1", 2));
        verify(events).publish(eventCaptor.capture());

        assertEquals(
            new ReservationCreated("SKU-1", 2),
            eventCaptor.getValue());
    }

    @Test
    void reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent() {
        // Arrange
        when(inventory.available("SKU-2")).thenReturn(1);

        // Act
        Optional<Reservation> result =
            service.reserve("SKU-2", 3);

        // Assert
        assertTrue(result.isEmpty());
        verify(inventory).available("SKU-2");
        verify(inventory, never()).save(any());
        verifyNoInteractions(events);
    }

    @Test
    void reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies() {
        // Act + Assert
        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("SKU-3", 0));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("   ", 1));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent() {
        IllegalStateException failure =
            new IllegalStateException("inventory unavailable");
        when(inventory.available("SKU-4"))
            .thenThrow(failure);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-4", 1));

        assertSame(failure, actual);
        verify(inventory).available("SKU-4");
        verifyNoInteractions(events);
    }

    @ParameterizedTest(
        name = "[{index}] quantity={0}, stock={1} -> reserved={2}")
    @CsvSource({
        "1, 1, true",
        "2, 5, true",
        "5, 4, false"
    })
    void reserve_whenStockAndQuantityVary_returnsExpectedOutcome(
            int quantity, int stock, boolean expectedReserved) {
        when(inventory.available("SKU-P")).thenReturn(stock);

        Optional<Reservation> result =
            service.reserve("SKU-P", quantity);

        assertEquals(expectedReserved, result.isPresent());
        if (expectedReserved) {
            verify(inventory).save(
                new Reservation("SKU-P", quantity));
            verify(events).publish(
                new ReservationCreated("SKU-P", quantity));
        } else {
            verify(inventory, never()).save(any());
            verifyNoInteractions(events);
        }
    }
}
~~~

Ví dụ có **sáu phương thức test**, trong đó một phương thức `@ParameterizedTest` chạy ba bộ dữ liệu. Tên của từng test theo cấu trúc:

~~~text
reserve
  _whenStockCoversQuantity
  _returnsReservationAndPublishesEvent
~~~

Các tên khác cũng nói rõ điều kiện và kết quả:

- `reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent`
- `reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies`
- `reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies`
- `reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent`
- `reserve_whenStockAndQuantityVary_returnsExpectedOutcome`

Có thể chạy trong dự án Maven đã cấu hình Surefire/JUnit Platform:

~~~powershell
mvn -Dtest=ReservationServiceTest test
~~~

Kết quả **dự kiến** là `8 test executions, 0 failures, 0 errors` (năm test thường và ba lần chạy tham số). Đây là dự kiến theo ví dụ, **không phải kết quả build đã thực thi** trong workspace.

## 6. Đọc tên test như một câu mô tả kịch bản

### 6.1. Test thành công

`reserve_whenStockCoversQuantity_returnsReservationAndPublishesEvent`:

- **Hành động:** `reserve`.
- **Điều kiện:** `StockCoversQuantity` — tồn kho đủ số lượng.
- **Kết quả:** `returnsReservationAndPublishesEvent` — trả reservation và phát sự kiện.

Khi test thất bại, tên đã giúp khoanh vùng lỗi vào nhánh thành công. Người đọc tiếp tục xem assertion để biết chính xác field nào sai.

### 6.2. Test tồn kho không đủ

`reserve_whenStockIsInsufficient_returnsEmptyWithoutSavingOrPublishingEvent` mô tả:

- **Điều kiện:** tồn kho thấp hơn số lượng yêu cầu.
- **Hành động:** gọi `reserve`.
- **Kết quả:** trả rỗng, không lưu và không phát sự kiện.

Tên này không chỉ nói “returns false” hay “fails”; nó thể hiện **đây là kết quả bình thường của nghiệp vụ**, không phải exception.

### 6.3. Test input không hợp lệ

Hai test:

~~~java
reserve_whenQuantityIsZero_throwsIllegalArgumentExceptionWithoutCallingDependencies()
reserve_whenSkuIsBlank_throwsIllegalArgumentExceptionWithoutCallingDependencies()
~~~

được tách riêng vì chúng mô tả **hai điều kiện khác nhau**. Nếu gộp thành `reserve_whenInputIsInvalid_throwsException`, khi test fail người đọc phải mở code để biết trường hợp nào đã thất bại.

Khi nhiều trường hợp cùng một quy tắc có thể dùng `@ParameterizedTest`, nhưng tên/display name cần cho biết dữ liệu nào đang chạy. Không phải cứ hai test có cùng kết quả là bắt buộc gộp.

### 6.4. Test lỗi dependency

`reserve_whenInventoryLookupFails_propagatesFailureWithoutPublishingEvent` cho biết:

- **Điều kiện:** thao tác truy vấn tồn kho thất bại.
- **Hành động:** gọi `reserve`.
- **Kết quả:** lỗi được truyền ra và không phát sự kiện thành công.

Tên không nói `whenMockitoThenThrow` hay `whenRepositoryMockFails`, vì Mockito chỉ là công cụ dàn dựng. Điều kiện nên mô tả **sự kiện ở ranh giới nghiệp vụ**, không phải cú pháp test double.

## 7. Given – When – Then và tên test

Given–When–Then là một cách tổ chức nội dung test:

~~~java
@Test
void reserve_whenStockIsInsufficient_returnsEmpty() {
    // Given: tồn kho thấp hơn yêu cầu.
    when(inventory.available("SKU-2")).thenReturn(1);

    // When: người gọi yêu cầu giữ ba sản phẩm.
    Optional<Reservation> result =
        service.reserve("SKU-2", 3);

    // Then: không tạo reservation.
    assertTrue(result.isEmpty());
    verify(inventory, never()).save(any());
}
~~~

Ba phần có vai trò riêng:

| Phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Given** | Điều kiện ban đầu là gì? | `available("SKU-2")` trả 1. |
| **When** | Hành động nào được thực hiện? | `service.reserve("SKU-2", 3)`. |
| **Then** | Kết quả quan sát được là gì? | Kết quả rỗng, không lưu. |

Tên test có thể phản ánh cả ba:

~~~java
givenInsufficientStock_whenReserving_thenReturnsEmpty()
~~~

Hoặc dùng cấu trúc `method_whenCondition_expectedResult` như ví dụ chính. **Không cần vừa viết tên cực dài vừa thêm comment Given/When/Then lặp lại toàn bộ câu chữ**. Comment nên bổ sung dữ liệu hoặc giải thích điều kiện khó hiểu, không phải dịch nguyên văn tên method.

## 8. Tên test với JUnit Jupiter: Java identifier và display name

Tên method Java thường phải tuân thủ identifier và không có dấu cách. JUnit Jupiter cho phép hiển thị tên dễ đọc bằng `@DisplayName`:

~~~java
@Test
@DisplayName(
    "Khi tồn kho không đủ, giữ hàng trả kết quả rỗng")
void reserve_whenStockIsInsufficient_returnsEmpty() {
    // ...
}
~~~

Trong ví dụ trên:

- `reserve_whenStockIsInsufficient_returnsEmpty` là tên method trong source code, stack trace và IDE.
- Chuỗi `@DisplayName` là nhãn thân thiện có thể xuất hiện trong báo cáo JUnit.

Một lựa chọn khác:

~~~java
@DisplayNameGeneration(
    DisplayNameGenerator.ReplaceUnderscores.class)
class ReservationServiceTest {

    @Test
    void reserve_whenStockIsInsufficient_returnsEmpty() {
        // ...
    }
}
~~~

JUnit sẽ chuyển dấu gạch dưới trong tên thành khoảng trắng cho display name. Cần import `org.junit.jupiter.api.DisplayNameGeneration` và `org.junit.jupiter.api.DisplayNameGenerator`.

**Lưu ý:** `@DisplayName` có thể ghi đè tên được tạo tự động. Hãy cân nhắc cả tên method và display name; nếu hai phần mâu thuẫn hoặc lặp quá nhiều, người đọc sẽ khó hiểu hơn.

### Dùng tiếng Việt hay tiếng Anh?

Tên test là tài liệu kỹ thuật nằm cạnh code. Nên theo ngôn ngữ dự án:

- Nếu API, domain model và các test khác dùng tiếng Anh, dùng tiếng Anh nhất quán thường dễ tìm kiếm và review.
- Nếu đội ngũ dùng tiếng Việt cho domain term, có thể dùng `@DisplayName` tiếng Việt trong khi identifier vẫn theo quy ước codebase.
- Tránh trộn tiếng Anh, tiếng Việt và viết tắt tùy tiện trong cùng một tên.
- Không dịch những tên API Java/Mockito thành từ tự đặt khiến người đọc không tìm được symbol thật.

Ví dụ:

~~~java
@DisplayName(
    "Khi tồn kho không đủ, giữ hàng không phát sự kiện")
void reserve_whenStockIsInsufficient_doesNotPublishEvent() {
    // ...
}
~~~

## 9. Đặt tên cho test tham số và test nhiều tình huống

Một `@ParameterizedTest` có thể chạy nhiều dữ liệu. Tên method cần mô tả **quy tắc chung**, còn display name của từng invocation cần chỉ ra **dữ liệu cụ thể**:

~~~java
@ParameterizedTest(
    name = "[{index}] quantity={0}, stock={1} -> reserved={2}")
@CsvSource({
    "1, 1, true",
    "2, 5, true",
    "5, 4, false"
})
void reserve_whenStockAndQuantityVary_returnsExpectedOutcome(
        int quantity, int stock, boolean expected) {
    // ...
}
~~~

Method name `reserve_whenStockAndQuantityVary_returnsExpectedOutcome` mô tả quy tắc chung. Display name giúp nhận ra lần chạy nào dùng `quantity=5` và `stock=4`.

Nếu tên invocation chỉ là `[1]`, `[2]`, `[3]`, người đọc phải mở source để biết dữ liệu gây lỗi. Hãy thêm giá trị có ý nghĩa, nhưng đừng nhồi toàn bộ fixture vào display name.

### Khi nào nên dùng nhiều test riêng?

Nên tách test nếu:

- Mỗi điều kiện đại diện một quy tắc nghiệp vụ khác nhau.
- Kết quả mong đợi khác nhau đáng kể.
- Mỗi trường hợp cần setup/verify khác nhau.
- Khi một case fail, người đọc cần biết chính xác case đó mà không phải suy luận từ chỉ số.

Nên dùng parameterized test nếu:

- Cùng một quy tắc được áp dụng cho nhiều bộ dữ liệu.
- Setup và assertion giống nhau.
- Chỉ thay đổi giá trị đầu vào và kết quả tương ứng.

Không gộp test chỉ để giảm số dòng. **Khả năng chẩn đoán và ý nghĩa kịch bản quan trọng hơn số lượng method.**

## 10. Tên test cho exception và tương tác Mockito

### 10.1. Exception: nêu điều kiện gây lỗi và loại kết quả

Tên:

~~~java
reserve_whenQuantityIsZero_throwsIllegalArgumentException()
~~~

cho biết:

- Input có số lượng bằng 0.
- Hành động là giữ hàng.
- Kết quả là `IllegalArgumentException`.

Nếu exception có ý nghĩa cụ thể với người gọi, dùng đúng loại exception. Không nên đặt `throwsException` chung chung khi test thực sự bảo vệ loại lỗi.

### 10.2. Tương tác: nêu tác động được phép hoặc bị cấm

Tên:

~~~java
reserve_whenStockIsInsufficient_doesNotPublishEvent()
~~~

cho biết sự kiện không được phát khi thiếu tồn. Mockito assertion có thể là:

~~~java
verifyNoInteractions(events);
~~~

Hoặc:

~~~java
verify(events, never()).publish(any());
~~~

Chọn cách verify phù hợp với hợp đồng. `verifyNoInteractions(events)` mạnh hơn vì cấm **mọi tương tác** trên mock; `never().publish(any())` chỉ cấm method publish. Đừng chọn tên nói “không có tương tác” rồi chỉ verify một method nếu collaborator có các tương tác khác vẫn được phép.

### 10.3. Thứ tự: chỉ nêu nếu thứ tự là một yêu cầu

~~~java
reserve_whenStockIsSufficient_persistsBeforePublishingEvent()
~~~

Tên này hợp lý nếu hợp đồng yêu cầu lưu reservation trước khi phát event. Khi đó `InOrder` có thể thể hiện điều kiện:

~~~java
InOrder order = inOrder(inventory, events);
order.verify(inventory).save(
    new Reservation("SKU-1", 2));
order.verify(events).publish(
    new ReservationCreated("SKU-1", 2));
~~~

Nếu thứ tự gọi các collaborator không quan trọng với người gọi và có thể thay đổi hợp lệ khi refactor, đừng đưa nó vào tên hoặc assertion.

## 11. Các tên test yếu thường gặp và cách cải thiện

| Tên yếu | Vấn đề | Tên rõ hơn |
| --- | --- | --- |
| `test1` | Không có điều kiện, hành động hay kết quả. | `reserve_whenStockIsSufficient_returnsReservation` |
| `testSuccess` | “Success” không cho biết kịch bản nào. | `reserve_whenStockCoversQuantity_returnsReservation` |
| `testInvalidInput` | Không biết input nào không hợp lệ và kết quả gì. | `reserve_whenQuantityIsZero_throwsIllegalArgumentException` |
| `testException` | Không biết exception phát sinh ở đâu. | `reserve_whenInventoryLookupFails_propagatesFailure` |
| `shouldWork` | Kết quả không thể quan sát. | `reserve_whenStockIsInsufficient_returnsEmpty` |
| `repositoryIsCalled` | Không biết method, điều kiện và ý nghĩa nghiệp vụ. | `reserve_whenStockIsSufficient_persistsReservation` |
| `verifyPublishNever` | Tên mô tả assertion Mockito, thiếu hành động/điều kiện. | `reserve_whenStockIsInsufficient_doesNotPublishEvent` |
| `testReserveWithSkuAQuantity2Stock1` | Chép fixture vào tên, khó bảo trì. | `reserve_whenStockIsInsufficient_returnsEmpty` |
| `reserve_callsFindThenSaveThenPublish` | Gắn chặt thứ tự implementation. | `reserve_whenStockIsSufficient_persistsReservationAndPublishesEvent` |
| `reserve_usesInventoryMock` | Nêu công cụ test, không nêu behavior. | `reserve_whenStockIsSufficient_returnsReservation` |
| `reserve_whenError_returnsFalse` | “Error” mơ hồ; false có thể là business result hoặc fallback. | `reserve_whenInventoryLookupFails_propagatesFailure` |
| `reserve_whenStockIsInsufficient_shouldReturnEmptyAndNotSaveAndNotPublishAndNotSendEmail` | Quá nhiều chi tiết; có thể trộn nhiều collaborator/behavior. | Tách thành test riêng nếu mỗi tác động là một hợp đồng độc lập. |

### Đừng đặt tên theo thứ tự thực thi

~~~java
void step1_loadInventory() {}
void step2_reserveProduct() {}
void step3_publishEvent() {}
~~~

JUnit không bảo đảm các test method chạy theo thứ tự khai báo nếu không cấu hình. Một test không nên là “bước tiếp theo” của test khác. Mỗi test phải tự chuẩn bị điều kiện và có thể chạy độc lập.

## 12. Tên test và mức độ chi tiết phù hợp

Một tên test tốt **đủ cụ thể để phân biệt kịch bản, đủ ngắn để đọc nhanh**. Không có số từ bắt buộc. Có thể cân nhắc:

| Trường hợp | Độ chi tiết nên có |
| --- | --- |
| Quy tắc đơn giản, một nhánh | Method + condition + result ngắn. |
| Nhiều điều kiện cùng ảnh hưởng kết quả | Nêu điều kiện phân biệt quan trọng nhất; dữ liệu còn lại ở setup. |
| Exception | Nêu điều kiện gây lỗi và loại exception. |
| Side effect bị cấm | Nêu rõ side effect quan trọng không xảy ra. |
| Parameterized test | Tên method mô tả quy tắc; display name mô tả bộ dữ liệu. |
| Workflow nhiều bước | Nêu hành động nghiệp vụ tổng quát và kết quả cuối; dùng Given/When/Then trong thân test. |

Nếu tên vượt quá một dòng, hãy xem lại:

1. Có đang đưa mọi fixture value vào identifier không?
2. Có đang liệt kê nhiều tương tác vốn không phải hợp đồng không?
3. Có thể diễn đạt kết quả bằng một cụm ngắn hơn không?
4. Có đang lặp tên class hoặc method trong cả `@DisplayName` lẫn identifier không?

Không cắt bớt đến mức mất thông tin. Ví dụ `reserve_whenInvalid_returnsError` ngắn nhưng quá mơ hồ. `reserve_whenQuantityIsNegative_throwsIllegalArgumentException` dài hơn nhưng có giá trị chẩn đoán.

## 13. Tên test trong dự án lớn: tổ chức theo class và domain

Tên class thường cho biết **đối tượng hoặc đơn vị hành vi đang được kiểm tra**:

~~~java
class ReservationServiceTest {}
class PaymentPolicyTest {}
class InventoryAdapterTest {}
~~~

Tên method không cần lặp tên class:

~~~java
class ReservationServiceTest {
    @Test
    void reserve_whenStockIsInsufficient_returnsEmpty() {}
}
~~~

Nếu dùng:

~~~java
void reservationService_reserve_whenStockIsInsufficient_returnsEmpty() {}
~~~

thì `reservationService` có thể thừa vì đã có trong class. Tuy nhiên, trong một số báo cáo test phẳng hoặc hệ thống test đa ngôn ngữ, lặp một phần tên có thể có ích. Hãy theo chuẩn repo.

### `@Nested` để nhóm kịch bản

JUnit Jupiter hỗ trợ nhóm test:

~~~java
@Nested
class WhenStockIsInsufficient {

    @Test
    void reserve_returnsEmptyAndDoesNotPublishEvent() {
        // ...
    }
}
~~~

Trong nhóm này, điều kiện đã được thể hiện ở tên lớp nested. Method có thể ngắn hơn vì ngữ cảnh được cung cấp bởi cấu trúc:

~~~text
ReservationServiceTest
  └── WhenStockIsInsufficient
        └── reserve_returnsEmptyAndDoesNotPublishEvent
~~~

Không cần lặp `whenStockIsInsufficient` ở cả nested class và method nếu báo cáo test đã thể hiện đầy đủ hierarchy. Nhưng hãy bảo đảm khi method được đọc riêng trong log, ngữ cảnh vẫn có thể tìm thấy.

### Không để nested hierarchy quá sâu

Nhóm nested 3–4 tầng có thể khiến tên đầy đủ rất dài và khó tìm. Chỉ tạo nhóm theo **nhóm điều kiện hoặc quy tắc nghiệp vụ** thực sự có ý nghĩa, không tạo class nested cho mọi giá trị input.

## 14. Tên test có thể là tài liệu sống, nhưng không thay thế nội dung test

Tên:

~~~java
reserve_whenStockIsInsufficient_returnsEmptyWithoutPublishingEvent()
~~~

cho người đọc một giả định ban đầu. Nhưng thân test vẫn cần thể hiện:

~~~java
when(inventory.available("SKU-2")).thenReturn(1);

Optional<Reservation> result =
    service.reserve("SKU-2", 3);

assertTrue(result.isEmpty());
verifyNoInteractions(events);
~~~

Nếu tên nói “without publishing event” nhưng thân test không có assertion nào về events, tên có thể **hứa nhiều hơn test thực sự kiểm tra**. Khi đổi tên, hãy kiểm tra lại Arrange–Act–Assert có hỗ trợ chính xác thông điệp đó.

Ngược lại, đừng cố nhét toàn bộ assertion vào tên. Tên không phải tài liệu đặc tả đầy đủ; nó là **chỉ dẫn nhanh tới kịch bản**.

### Tên phải đổi khi hợp đồng đổi

Nếu quy tắc nghiệp vụ đổi từ “thiếu tồn trả empty” thành “thiếu tồn ném StockUnavailableException”, tên test cũng phải đổi:

~~~java
reserve_whenStockIsInsufficient_throwsStockUnavailableException()
~~~

Tên test cũ khi ấy không còn phản ánh behavior. Một tên test lỗi thời có thể khiến reviewer hiểu sai hệ thống ngay cả khi assertion đã được cập nhật.

## 15. Bài luyện tập

Dùng `ReservationServiceTest` và thực hành:

1. **Đặt tên từ requirement:** với yêu cầu “khi tồn kho đủ, trả reservation và phát event”, viết tên test theo cấu trúc hành động–điều kiện–kết quả.
2. **Sửa tên mơ hồ:** đổi `testFailure` thành tên nói rõ điều kiện và exception được mong đợi.
3. **Tách điều kiện:** phân biệt test số lượng bằng 0 với SKU rỗng. Viết hai tên riêng và giải thích vì sao chúng giúp định vị lỗi nhanh hơn.
4. **Không khóa implementation:** đổi `reserve_callsRepositoryFindThenSave` thành tên hướng tới kết quả nghiệp vụ.
5. **Tương tác có ý nghĩa:** đặt tên cho test xác nhận không phát event khi tồn kho thiếu. Xác định vì sao đây là hợp đồng quan trọng.
6. **Thứ tự có điều kiện:** nếu yêu cầu lưu reservation trước khi phát event, đặt tên có chữ `persistsBeforePublishing` và dùng `InOrder`. Nếu thứ tự không phải hợp đồng, viết lại tên bỏ chi tiết đó.
7. **Parameterized test:** tạo ba bộ dữ liệu quantity/stock; viết method name cho quy tắc chung và display name hiển thị từng bộ giá trị.
8. **Given–When–Then:** viết lại một tên theo `given..._when..._then...`, rồi so sánh với `method_whenCondition_result`. Chọn một quy ước nhất quán.
9. **Display name:** thêm `@DisplayName` tiếng Việt cho một test, giữ identifier theo convention tiếng Anh của codebase.
10. **Nested class:** nhóm các test thiếu tồn vào `WhenStockIsInsufficient`; rút gọn method name nhưng vẫn giữ kết quả quan trọng.
11. **Tên hứa quá mức:** đặt một tên có cụm `withoutPublishingEvent` nhưng bỏ assertion event; nhận diện vì sao tên và test body không khớp, rồi sửa.
12. **Review một class thật:** đọc danh sách test method, đánh dấu tên không trả lời được condition/action/result và đề xuất tên mới.

### Checklist review tên test

- **Hành động:** người đọc biết method/API nghiệp vụ nào đang được kiểm tra chưa?
- **Điều kiện:** tên có nêu nhánh dữ liệu hoặc trạng thái quan trọng không?
- **Kết quả:** có thể dự đoán assertion chính từ tên không?
- **Cụ thể:** từ như `invalid`, `error`, `success` có được làm rõ không?
- **Hợp đồng:** tên nói về hành vi người gọi quan sát hay chi tiết helper/mock nội bộ?
- **Chính xác:** body thực sự assert tất cả điều tên hứa không?
- **Nhất quán:** có theo một convention trong class/module không?
- **Dễ tìm:** tên có từ khóa domain đủ rõ để IDE/CI search không?
- **Vừa đủ:** có đang nhồi fixture values và toàn bộ call sequence vào identifier không?
- **Parameterized:** display name có giúp phân biệt invocation thất bại không?
- **Độc lập:** tên có vô tình mô tả “bước 1/bước 2” phụ thuộc test khác không?
- **Refactor:** nếu thay cấu trúc nội bộ nhưng giữ hành vi, tên có còn đúng không?

**Tiêu chí hoàn thành:** người học tự đặt được tên test diễn đạt **điều kiện – hành động – kết quả**, biết dùng nhất quán convention như `method_whenCondition_expectedResult` hoặc Given–When–Then, đặt display name cho JUnit Jupiter và parameterized test, đồng thời loại bỏ tên mơ hồ hoặc khóa vào implementation.

**Ghi nhớ:** một tên test tốt cho người đọc biết **khi nào, hành động gì và kết quả nào được mong đợi**. Hãy viết tên như một câu mô tả kịch bản nghiệp vụ; để phần Arrange–Act–Assert cung cấp bằng chứng cụ thể. Tên rõ ràng giúp CI report dễ đọc, lỗi dễ định vị và test vẫn có ý nghĩa khi implementation được refactor.
