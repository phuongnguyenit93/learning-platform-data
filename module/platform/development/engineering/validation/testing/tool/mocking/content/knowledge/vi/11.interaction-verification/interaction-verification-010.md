# Kết hợp assertion kết quả và verification trong cùng một kịch bản

Trong unit test Java, **assertion kết quả** và **verification tương tác** trả lời hai câu hỏi khác nhau:

- **Assertion:** Sau khi chạy logic thật của đơn vị được kiểm thử (*system under test* — SUT), kết quả trả về, ngoại lệ hoặc trạng thái quan sát được có đúng yêu cầu không?
- **Verification:** SUT có yêu cầu cộng tác viên thực hiện đúng tác động nghiệp vụ cần thiết — hoặc **không** thực hiện tác động bị cấm — hay không?

Khi một service vừa trả kết quả vừa phát sinh tác động ngoài, chỉ kiểm tra một phía có thể để lọt lỗi. Ví dụ, hàm đặt hàng trả `CONFIRMED` nhưng quên lưu đơn vẫn có thể vượt qua test chỉ assert kết quả. Ngược lại, service gọi `save(...)` đúng nhưng trả `OUT_OF_STOCK` cũng có thể vượt qua test chỉ verify việc lưu.

Bài học thuộc chương **Kiểm chứng tương tác** của module thực hành test double và Mockito trên Java. Mục tiêu là phối hợp JUnit 5 assertion với `Mockito.verify(...)`, `ArgumentCaptor` và các verification phủ định **trong cùng một kịch bản**, nhưng chỉ kiểm tra những tương tác thực sự thuộc hợp đồng để test không dễ vỡ khi refactor.

## 1. Khi nào cần cả assertion lẫn verification?

Một unit test tốt bắt đầu từ **hành vi cần chứng minh**, không bắt đầu từ danh sách các phương thức cần verify. Với một service có cả kết quả trả về lẫn cổng I/O, có thể tách yêu cầu thành hai loại:

| Câu hỏi | Kỹ thuật phù hợp | Ví dụ |
| --- | --- | --- |
| Service quyết định đúng nhánh? | `assertEquals`, `assertTrue`, `assertFalse` | Đủ hàng thì trả `CONFIRMED`. |
| Service phát hiện input sai? | `assertThrows` | Số lượng bằng 0 bị từ chối. |
| Service tạo dữ liệu gửi đi đúng? | `verify(...)` và có thể `ArgumentCaptor` | Lưu đơn chứa SKU đã chuẩn hóa. |
| Service không tạo tác động bị cấm? | `never()` hoặc `verifyNoInteractions(...)` | Hết hàng thì không lưu đơn và không gửi xác nhận. |
| Service xử lý lỗi của cộng tác viên đúng? | `assertThrows` hoặc assert kết quả xử lý lỗi, kết hợp verify | Lưu đơn lỗi thì không gửi thông báo. |
| Adapter thật ghi database hoặc gọi HTTP đúng? | Integration/contract test | Kiểm tra transaction, request và response thực. |

**Hai lớp bằng chứng bổ sung cho nhau:** assertion kiểm chứng điều caller quan sát được; verification kiểm chứng tác động SUT yêu cầu từ cộng tác viên. Không phải bài test nào cũng cần cả hai: phép tính thuần thường chỉ cần assertion; một adapter chỉ có method `void` có thể cần xác minh tác động.

~~~mermaid
flowchart TD
    A["Arrange: dữ liệu thật + mock các cổng I/O"] --> B["Act: gọi SUT thật"]
    B --> C["Assert: kết quả / ngoại lệ"]
    B --> D["Verify: tác động nghiệp vụ"]
    C --> E["Đánh giá cùng một kịch bản"]
    D --> E
    E --> F["Tránh verify chi tiết nội bộ không thuộc hợp đồng"]
~~~

**Phạm vi cô lập:** Mockito thay những phụ thuộc trực tiếp có tác động ngoài, không thay thuật toán cần kiểm thử. Bản thân SUT phải là đối tượng thật; nếu mock luôn SUT rồi stub kết quả, bài test không còn kiểm chứng logic của nó.

## 2. Ví dụ xuyên suốt: đặt hàng, giữ tồn kho, lưu đơn, gửi xác nhận

Giả sử một `OrderPlacementService` thực hiện các bước sau:

1. Kiểm tra mã đơn, SKU và số lượng.
2. Chuẩn hóa SKU thành chữ hoa, rồi yêu cầu giữ tồn kho.
3. Nếu hết hàng, trả `OUT_OF_STOCK` và không lưu/gửi xác nhận.
4. Nếu giữ hàng thành công, lưu đơn đã chuẩn hóa, gửi xác nhận rồi trả `CONFIRMED`.

Các cổng là interface, được truyền vào qua constructor:

~~~java
// Các kiểu minh họa có thể nằm trong cùng package.
// Trong dự án thật, đặt mỗi public top-level type vào file cùng tên.
import java.util.Locale;
import java.util.Objects;

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface OrderStore {
    void save(SavedOrder order);
}

interface ConfirmationSender {
    void send(String orderId);
}

record PlaceOrderCommand(String orderId, String sku, int quantity) {}

record SavedOrder(String orderId, String sku, int quantity) {}

enum PlacementStatus {
    CONFIRMED,
    OUT_OF_STOCK
}

record PlacementResult(PlacementStatus status, String orderId) {}

final class OrderPlacementService {
    private final InventoryGateway inventory;
    private final OrderStore store;
    private final ConfirmationSender sender;

    OrderPlacementService(
            InventoryGateway inventory,
            OrderStore store,
            ConfirmationSender sender) {
        this.inventory = Objects.requireNonNull(inventory);
        this.store = Objects.requireNonNull(store);
        this.sender = Objects.requireNonNull(sender);
    }

    PlacementResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null || command.orderId().isBlank()
                || command.sku() == null || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        String normalizedSku =
            command.sku().trim().toUpperCase(Locale.ROOT);

        if (!inventory.reserve(normalizedSku, command.quantity())) {
            return new PlacementResult(
                PlacementStatus.OUT_OF_STOCK, command.orderId()
            );
        }

        store.save(new SavedOrder(
            command.orderId(), normalizedSku, command.quantity()
        ));
        sender.send(command.orderId());

        return new PlacementResult(
            PlacementStatus.CONFIRMED, command.orderId()
        );
    }
}
~~~

SUT là `OrderPlacementService` thật. `InventoryGateway`, `OrderStore` và `ConfirmationSender` là các phụ thuộc trực tiếp được Mockito thay thế. HTTP client, database hoặc message broker ở phía sau triển khai production **không chạy** trong unit test này.

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["OrderPlacementService<br/>SUT thật"]
    S --> I["InventoryGateway<br/>Mockito mock"]
    S --> R["OrderStore<br/>Mockito mock"]
    S --> N["ConfirmationSender<br/>Mockito mock"]
    I -. "production" .-> A["Inventory API"]
    R -. "production" .-> B["Database"]
    N -. "production" .-> C["Email / messaging"]
~~~

Ở đây `SavedOrder` là `record` nên có `equals` theo giá trị; điều này khiến assertion trên dữ liệu lưu đơn dễ đọc. Không cần mock các kiểu dữ liệu như `PlaceOrderCommand`, `SavedOrder` hoặc `PlacementResult`.

## 3. Kịch bản thành công: assert kết quả rồi verify tác động

Ta dùng `MockitoExtension` để khởi tạo mock trong JUnit Jupiter. Test dưới vừa chứng minh kết quả công khai là `CONFIRMED`, vừa kiểm tra có lệnh lưu đơn đúng dữ liệu và gửi xác nhận đúng người nhận.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceSuccessTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    private OrderPlacementService service;

    @BeforeEach
    void setUp() {
        service = new OrderPlacementService(
            inventory, store, sender
        );
    }

    @Test
    void duHangThiTraConfirmedLuuDungDonVaGuiXacNhan() {
        // Arrange: chỉ mô phỏng phản hồi từ cổng tồn kho.
        when(inventory.reserve("SKU-7", 2)).thenReturn(true);
        PlaceOrderCommand command =
            new PlaceOrderCommand("ORD-17", " sku-7 ", 2);

        // Act: chạy logic thật của service.
        PlacementResult actual = service.place(command);

        // Assert kết quả mà caller nhận được.
        assertEquals(
            new PlacementResult(PlacementStatus.CONFIRMED, "ORD-17"),
            actual
        );

        // Verify tác động và assert dữ liệu được chuyển đi.
        ArgumentCaptor<SavedOrder> savedOrder =
            ArgumentCaptor.forClass(SavedOrder.class);

        verify(store).save(savedOrder.capture());
        assertEquals(
            new SavedOrder("ORD-17", "SKU-7", 2),
            savedOrder.getValue()
        );
        verify(sender).send("ORD-17");
    }
}
~~~

Tại sao không chỉ viết `assertEquals(CONFIRMED, actual.status())`?

- Nếu service trả `CONFIRMED` nhưng quên gọi `store.save(...)`, assertion trên status vẫn có thể pass. `verify(store).save(...)` giúp phát hiện lỗi thiếu tác động.
- Nếu service lưu đơn với SKU chưa chuẩn hóa, assertion trên kết quả vẫn có thể pass. `ArgumentCaptor` cho phép kiểm tra `SavedOrder` thực tế đã chuyển sang cổng lưu trữ.
- Nếu service lưu đúng đơn nhưng không gửi xác nhận, `verify(sender).send("ORD-17")` sẽ phát hiện.

Ngược lại, nếu **chỉ** verify `save` và `send`, test có thể không phát hiện service trả nhầm status. Kết hợp hai cách là hợp lý vì cả kết quả và tác động đều thuộc yêu cầu của kịch bản này.

### Khi nào không cần `ArgumentCaptor`?

Nếu đối tượng mong đợi được xác định sẵn và có `equals` theo giá trị, có thể viết ngắn hơn:

~~~java
verify(store).save(new SavedOrder("ORD-17", "SKU-7", 2));
~~~

Đây là **lựa chọn thay thế**, không cần viết thêm ngay sau test đã dùng captor. Dùng `ArgumentCaptor` khi SUT tự tạo dữ liệu hoặc cần kiểm tra nhiều trường mà matcher trực tiếp khó đọc; dùng so sánh trực tiếp khi một đối tượng kỳ vọng đơn giản đã diễn đạt đủ.

## 4. Kịch bản thất bại: assert nhánh trả về và verify không có tác động

Nếu tồn kho từ chối, kết quả phải là `OUT_OF_STOCK`; đồng thời service **không được** yêu cầu lưu đơn hay gửi xác nhận.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceRejectedTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void hetHangThiKhongLuuVaKhongGuiXacNhan() {
        // Arrange
        when(inventory.reserve("SKU-8", 1)).thenReturn(false);
        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        // Act
        PlacementResult actual = service.place(
            new PlaceOrderCommand("ORD-18", "SKU-8", 1)
        );

        // Assert kết quả
        assertEquals(
            new PlacementResult(
                PlacementStatus.OUT_OF_STOCK, "ORD-18"
            ),
            actual
        );

        // Verify không phát sinh tác động bị cấm
        verifyNoInteractions(store, sender);
    }
}
~~~

Ở đây `verifyNoInteractions(store, sender)` phù hợp vì hợp đồng ví dụ quy định **không có bất kỳ thao tác nào** lên hai cổng đó trong nhánh hết hàng. Nó không cấm lời gọi `inventory.reserve(...)`: việc kiểm tra tồn kho chính là phần cần diễn ra.

Với một cộng tác viên có nhiều phương thức mà nghiệp vụ chỉ cấm **một hành động cụ thể**, có thể dùng xác minh hẹp hơn:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Ví dụ lựa chọn thay thế khi chỉ cấm thao tác save:
verify(store, never()).save(any(SavedOrder.class));
~~~

`never()` yêu cầu không có lời gọi **khớp method và matcher đó**. `verifyNoInteractions(store)` mạnh hơn: yêu cầu mock không có lời gọi nào. Chọn mức đúng với hợp đồng; nếu cổng trong tương lai có thao tác đọc/log hợp lệ, `verifyNoInteractions` có thể trở nên quá chặt.

**Lưu ý:** `any(SavedOrder.class)` chỉ khớp các `SavedOrder` không null. Nếu hợp đồng cần cấm cả `save(null)`, nên dùng `any()` mang kiểu phù hợp hoặc `verifyNoInteractions(store)` khi thực sự không cho phép bất kỳ lời gọi nào.

## 5. Kịch bản dữ liệu sai: assertion ngoại lệ và verification không gọi phụ thuộc

Một kịch bản cũng có thể kết hợp `assertThrows(...)` với xác minh tương tác. Ví dụ service phải từ chối số lượng 0 **trước khi** đụng đến bất kỳ cổng I/O nào:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceValidationTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void soLuongKhongHopLeThiNemLoiVaKhongGoiCongTacVien() {
        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(
                new PlaceOrderCommand("ORD-19", "SKU-9", 0)
            )
        );

        verifyNoInteractions(inventory, store, sender);
    }
}
~~~

Ở đây `assertThrows` chứng minh input sai dẫn đến ngoại lệ đúng loại; `verifyNoInteractions` chứng minh việc kiểm tra diễn ra **trước mọi tác động ngoài**. Nếu yêu cầu của service cho phép ghi nhật ký lỗi qua một cộng tác viên, phải thu hẹp verification để không cấm tương tác hợp lệ.

Với lỗi đầu vào, đừng cấu hình trước những stub `when(...)` mà service không được phép dùng. Chúng làm bài test khó đọc và có thể bị MockitoExtension báo `UnnecessaryStubbingException` ở chế độ strict stubbing.

## 6. Kịch bản cộng tác viên lỗi: assert exception và kiểm chứng không gửi xác nhận

Một dạng kết hợp hữu ích khác là **assertion đường lỗi** và **verification tác động bị cấm** sau lỗi. Giả sử chính sách của service ví dụ là: nếu lưu đơn thất bại, lỗi lan đến caller và không gửi thông báo xác nhận.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPlacementServiceStorageFailureTest {
    @Mock InventoryGateway inventory;
    @Mock OrderStore store;
    @Mock ConfirmationSender sender;

    @Test
    void luuDonLoiThiKhongGuiXacNhan() {
        when(inventory.reserve("SKU-9", 1)).thenReturn(true);
        doThrow(new IllegalStateException("Storage unavailable"))
            .when(store).save(any(SavedOrder.class));

        OrderPlacementService service =
            new OrderPlacementService(inventory, store, sender);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.place(
                new PlaceOrderCommand("ORD-20", "SKU-9", 1)
            )
        );

        assertEquals("Storage unavailable", error.getMessage());
        verifyNoInteractions(sender);
    }
}
~~~

Vì `OrderStore.save(...)` là method `void`, không thể dùng `when(store.save(...)).thenThrow(...)`. `doThrow(...).when(store).save(...)` là cú pháp đúng để cấu hình lỗi. Test trên mô phỏng trường hợp lệnh lưu bị lỗi và đảm bảo service **không gửi xác nhận sau đó**.

Trong code production, lỗi lưu có thể đòi hỏi rollback, retry hoặc trả một mã trạng thái khác. Ví dụ này chỉ kiểm chứng **chính sách được định nghĩa ở service mẫu**. Test mock không chứng minh transaction database thật hoạt động đúng; việc đó thuộc integration test.

## 7. Phối hợp `ArgumentCaptor` với assertion một cách tiết chế

`ArgumentCaptor<T>` giúp đọc đối số thực sự mà SUT chuyển cho mock:

~~~java
ArgumentCaptor<SavedOrder> captor =
    ArgumentCaptor.forClass(SavedOrder.class);

verify(store).save(captor.capture());

SavedOrder actualSaved = captor.getValue();
assertEquals("ORD-17", actualSaved.orderId());
assertEquals("SKU-7", actualSaved.sku());
assertEquals(2, actualSaved.quantity());
~~~

Đoạn trên là **một cách thay thế** cho assertion so sánh `new SavedOrder(...)` trong test thành công. Chỉ nên chọn một phong cách phù hợp với điều cần chứng minh.

Một số lưu ý:

- `captor.capture()` đăng ký matcher phục vụ việc thu đối số trong **verification**; nó không tự sinh một `SavedOrder` để làm dữ liệu test.
- `getValue()` chỉ có ý nghĩa sau khi verification thành công và đã capture lời gọi.
- Nếu có nhiều lời gọi cần phân tích, có thể dùng `getAllValues()` và xác minh số lần theo hợp đồng.
- Nếu chỉ kiểm tra một đối số đơn giản đã biết, `verify(sender).send("ORD-17")` thường rõ hơn captor.
- Nếu cần xác minh điều kiện thay vì đọc toàn bộ đối tượng, `argThat(...)` có thể ngắn, nhưng một predicate dài và khó hiểu thường không tốt hơn captor + assertion.

Điều cốt lõi là xác định **thuộc tính nào có ý nghĩa nghiệp vụ**. Đừng capture rồi assert mọi field kỹ thuật không liên quan đến yêu cầu chỉ để làm test “chi tiết”.

## 8. Tránh verification trùng lặp hoặc quá chặt

Mockito cho phép nhiều kiểu xác minh, nhưng không phải kiểu nào cũng nên xuất hiện trong mọi test.

| Kỹ thuật | Khi nên dùng | Rủi ro khi lạm dụng |
| --- | --- | --- |
| `verify(mock).method(...)` | Tác động của method là một phần hợp đồng. | Test phụ thuộc vào cách cài đặt nếu method chỉ là bước trung gian. |
| `verify(mock, never()).method(...)` | Một hành động cụ thể bị cấm. | Matcher quá hẹp có thể bỏ lọt lời gọi khác đối số. |
| `verifyNoInteractions(mock)` | Toàn bộ cổng phải không bị sử dụng trong kịch bản. | Cấm cả tương tác bổ sung vô hại/hợp lệ khi mở rộng. |
| `verify(mock, times(n))` | Số lần thực thi là quy tắc nghiệp vụ. | Dễ vỡ nếu chỉ muốn xác nhận có tác động. |
| `InOrder` | Thứ tự gọi là yêu cầu nghiệp vụ, ví dụ phải lưu trước khi phát sự kiện. | Buộc test theo thứ tự triển khai dù không có cam kết. |
| `verifyNoMoreInteractions(...)` | Chỉ khi hợp đồng yêu cầu giới hạn toàn bộ các lời gọi còn lại. | Làm test gãy vì logging, metric hoặc tương tác phụ hợp lệ. |

### `verifyNoMoreInteractions` không phải “huy hiệu chất lượng”

Ví dụ:

~~~java
verify(store).save(new SavedOrder("ORD-17", "SKU-7", 2));
verify(sender).send("ORD-17");
// Không tự động thêm verifyNoMoreInteractions(store, sender).
~~~

Nếu service bổ sung một tương tác hợp lệ khác (ví dụ cập nhật metric), `verifyNoMoreInteractions` có thể làm test thất bại dù kết quả và hợp đồng nghiệp vụ vẫn đúng. Hãy dùng nó khi **không có lời gọi nào khác** thực sự là điều cần chứng minh.

### Không kiểm tra thứ tự nếu kết quả không phụ thuộc thứ tự

Trong ví dụ, thứ tự `store.save(...)` rồi `sender.send(...)` là chính sách service hiện tại. Nếu hệ thống yêu cầu tuyệt đối không thông báo trước khi lưu thành công, ta có thể viết **một test riêng** cho quy tắc thứ tự đó bằng `InOrder`:

~~~java
import static org.mockito.Mockito.inOrder;
import org.mockito.InOrder;

// Đặt các dòng này trong test đã chạy nhánh thành công.
InOrder inOrder = inOrder(store, sender);
inOrder.verify(store).save(
    new SavedOrder("ORD-17", "SKU-7", 2)
);
inOrder.verify(sender).send("ORD-17");
~~~

Chỉ dùng khi thứ tự chính là một cam kết quan trọng. Không nhất thiết kiểm tra thêm thứ tự giữa `inventory.reserve(...)` và từng phép biến đổi dữ liệu nếu test đã bảo vệ đúng kết quả và tác động cần thiết.

## 9. Assertion kết quả hay verify tương tác: cách lựa chọn

Có thể theo quy trình bốn bước cho mỗi kịch bản:

1. **Phát biểu hành vi công khai:** “Khi còn hàng thì trả `CONFIRMED`; khi hết hàng thì trả `OUT_OF_STOCK`.”
2. **Tìm tác động được yêu cầu/cấm:** “Thành công phải lưu đơn và gửi xác nhận; hết hàng không được lưu/gửi.”
3. **Dùng assertion để bảo vệ kết quả, verification cho tác động:** Nếu lưu dữ liệu do SUT tạo, thêm captor hoặc so sánh trực tiếp.
4. **Xóa verification không cần thiết:** Nếu bỏ một `verify` mà test vẫn bảo vệ đầy đủ hợp đồng, `verify` đó có thể là chi tiết triển khai.

Bảng quyết định cho ví dụ:

| Kịch bản | Assertion nên có | Verification có giá trị |
| --- | --- | --- |
| Có hàng | `PlacementResult(CONFIRMED, id)` | `save(...)` với dữ liệu đúng; `send(id)`. |
| Hết hàng | `PlacementResult(OUT_OF_STOCK, id)` | Không lưu, không gửi. |
| Số lượng không hợp lệ | `assertThrows(IllegalArgumentException.class)` | Không gọi các cổng I/O. |
| Lưu đơn thất bại | `assertThrows(IllegalStateException.class)` | Không gửi xác nhận. |

Không cần verify riêng mọi lần gọi `reserve(...)` trong tất cả các test. Việc stub `reserve("SKU-7", 2)` kết hợp kết quả và tác động đúng thường đã đủ chỉ ra service sử dụng phản hồi như mong đợi. Nếu **đúng SKU và số lượng gửi sang tồn kho** là một hợp đồng quan trọng cần bảo vệ độc lập, có thể thêm `verify(inventory).reserve("SKU-7", 2)` trong test phù hợp — nhưng tránh lặp lại một cách máy móc.

### Nếu dùng fake thay Mockito thì sao?

Một `InMemoryOrderStore` có thể giữ danh sách đơn đã lưu. Khi đó test có thể **assert trạng thái của fake** thay cho `verify(store).save(...)`. Hai cách là hai chiến lược quan sát kết quả ngoài của SUT:

- Mockito mock: ghi nhận lời gọi và đối số để verify.
- Fake có trạng thái: tạo bản triển khai đơn giản, rồi assert dữ liệu cuối.

Đừng dùng đồng thời fake + hàng loạt verification chỉ vì muốn “kiểm tra hai lần”. Chọn cách diễn đạt ngắn gọn, chính xác và phù hợp ranh giới của bài test.

## 10. BDD: Given – When – Then vẫn kết hợp được cả hai cách kiểm tra

Nếu nhóm dùng BDDMockito, ý tưởng không đổi. **Given** stub hành vi cộng tác viên, **When** gọi SUT thật, **Then** vừa assertion vừa xác minh những tác động cần thiết:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

// Đoạn này nằm trong test có field mock inventory, store, sender.
given(inventory.reserve("SKU-7", 2)).willReturn(true);

OrderPlacementService service =
    new OrderPlacementService(inventory, store, sender);

PlacementResult result = service.place(
    new PlaceOrderCommand("ORD-17", "SKU-7", 2)
);

assertEquals(
    new PlacementResult(PlacementStatus.CONFIRMED, "ORD-17"),
    result
);
then(store).should().save(
    new SavedOrder("ORD-17", "SKU-7", 2)
);
then(sender).should().send("ORD-17");
~~~

`then(mock).should()` là hình thức BDD tương ứng với `verify(mock)`. Nó không thay `assertEquals` của JUnit, và không bắt buộc mọi bài test phải có verification. Khi đọc test, cần phân biệt phần **Then về kết quả SUT** với phần **Then về tác động trên cộng tác viên**.

## 11. Các lỗi và ngộ nhận thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Test pass nhưng service không lưu đơn | Chỉ assert `CONFIRMED` | Thêm verification hoặc assert trạng thái fake nếu lưu là hợp đồng. |
| Service trả kết quả sai nhưng test vẫn pass | Chỉ verify `save`/`send` | Thêm assertion kết quả trả về. |
| `Wanted but not invoked` | SUT không đi vào nhánh, gọi mock khác hoặc không tạo tác động như kỳ vọng | Kiểm tra stub, dữ liệu đầu vào và mock đã inject vào SUT. |
| `Arguments are different` | Đối số thực tế khác `verify(...)` | So dữ liệu nghiệp vụ; dùng captor nếu SUT tự biến đổi đối số. |
| `UnnecessaryStubbingException` | Stub trong setup không được kịch bản sử dụng | Chỉ stub những lời gọi test thực sự dùng, đặt sát Arrange. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal cùng lời gọi hoặc đặt matcher ngoài Mockito | Dùng `eq(...)` cho các đối số literal khi có matcher; không dùng matcher làm dữ liệu. |
| Test quá dễ vỡ khi refactor | `verifyNoMoreInteractions`, `times(n)`, `InOrder` cho chi tiết nội bộ | Xóa xác minh không thuộc hợp đồng; ưu tiên kết quả và tác động nghiệp vụ. |
| Test pass nhưng HTTP/SQL thật sai | Mock thay thế adapter thật | Bổ sung integration/contract test cho adapter, không tăng verify vô hạn. |

**Nhớ phân biệt stubbing và verification:**

~~~java
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
~~~

Dòng trên **không khẳng định** `reserve(...)` đã được gọi; nó chỉ quy định giá trị trả về nếu lời gọi khớp xảy ra. Chỉ sau khi gọi `service.place(...)`, test mới có cơ sở assert đầu ra và verify hành vi.

## 12. Bài tập thực hành và checklist

Một `SubscriptionService` nhận `PaymentPort`, `SubscriptionStore` và `WelcomeNotifier`. Khi thanh toán thành công, service trả `ACTIVE`, lưu gói đăng ký với ngày kích hoạt và gửi thông báo chào mừng. Khi thanh toán thất bại, trả `PAYMENT_FAILED` và không được lưu hoặc gửi thông báo.

**Yêu cầu bài tập:**

1. Viết kịch bản thành công bằng **Arrange – Act – Assert**, trong đó `PaymentPort` được stub trả thành công. Dùng assertion để kiểm tra `ACTIVE`.
2. Dùng `verify(store).save(...)` hoặc `ArgumentCaptor` để kiểm tra ngày kích hoạt và dữ liệu đăng ký đã gửi đi. Nếu ngày cần ổn định, truyền `Clock.fixed(...)` hoặc nguồn thời gian kiểm soát được vào SUT thay vì dùng `LocalDate.now()` trực tiếp.
3. Xác minh `WelcomeNotifier` nhận đúng mã đăng ký **khi thành công**.
4. Viết kịch bản thanh toán thất bại: assert `PAYMENT_FAILED` và verify không có thao tác lưu/gửi.
5. Giải thích vì sao không cần kiểm tra thứ tự mọi lời gọi hoặc `verifyNoMoreInteractions(...)` nếu không có yêu cầu rõ ràng.

**Gợi ý cách phân chia bằng chứng:**

| Kịch bản | Assertion | Verification |
| --- | --- | --- |
| Thanh toán thành công | Kết quả `ACTIVE` | Lưu đúng đăng ký, gửi thông báo. |
| Thanh toán thất bại | Kết quả `PAYMENT_FAILED` | Không lưu, không gửi. |
| Ngày kích hoạt không đúng | Kiểm tra giá trị ngày từ kết quả/fake nếu có | Hoặc capture dữ liệu gửi vào `store.save(...)`. |

**Checklist trước khi hoàn tất một test:**

- Test có gọi **SUT thật** sau bước stub, thay vì chỉ gọi mock?
- Assertion có bảo vệ kết quả công khai mà caller quan tâm?
- Mỗi verification có bảo vệ một tác động nghiệp vụ được yêu cầu hoặc bị cấm?
- Nếu SUT tạo dữ liệu, test có kiểm tra đúng giá trị qua captor, so sánh trực tiếp hoặc fake?
- Verification phủ định có đúng phạm vi: cấm một method hay cấm toàn bộ tương tác?
- Có tránh matcher quá rộng khiến lời gọi sai đối số vẫn được chấp nhận?
- Có tránh verify quá nhiều lần gọi nội bộ, số lần hoặc thứ tự không thuộc hợp đồng?
- Test có cô lập I/O bên ngoài và dành integration test cho adapter thật khi cần?

**Ghi nhớ:** Trong cùng một kịch bản, **assertion** cho biết SUT đã *trả lời/biểu hiện* đúng như thế nào; **verification** cho biết SUT đã *yêu cầu cộng tác viên làm hoặc không làm* đúng điều gì. Chỉ kết hợp chúng khi cả hai phía đều là một phần của hành vi cần chứng minh. Việc giữ những kiểm tra này tập trung, có chủ đích sẽ giúp unit test Mockito vừa đáng tin cậy vừa ít vỡ khi refactor.

