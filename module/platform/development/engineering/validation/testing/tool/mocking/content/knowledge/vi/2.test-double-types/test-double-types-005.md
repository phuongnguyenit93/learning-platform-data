# Mock: khai báo kỳ vọng và kiểm chứng tương tác

Trong một số unit test, kết quả trả về chưa đủ để chứng minh hành vi đúng. Một service có thể trả về `void`, gửi lệnh tới cổng thanh toán, phát sự kiện, ghi audit log hoặc yêu cầu một hệ thống khác thực hiện tác vụ. Khi đó, điều cần kiểm tra là **đơn vị đã cộng tác với dependency đúng cách hay chưa**.

Một **mock** là test double ghi nhận các lời gọi để bài kiểm thử có thể xác minh những tương tác đã xảy ra. Với Mockito trong Java, ta thường tạo mock trước, chạy mã thật cần kiểm thử, rồi dùng `verify(...)` để kiểm tra lời gọi, đối số và số lần gọi. Cách làm này giúp bảo vệ những cam kết tương tác thực sự thuộc về nghiệp vụ, đồng thời tránh buộc test phụ thuộc vào mọi chi tiết triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khi nào cần kiểm thử tương tác thay vì chỉ kiểm tra giá trị trả về hoặc trạng thái.
- Hiểu “kỳ vọng” trong kiểm thử mock và cách Mockito biểu đạt kỳ vọng bằng `verify(...)` sau khi thực thi.
- Xác minh lời gọi, đối số, số lần gọi và trường hợp một tương tác không được phép xảy ra.
- Dùng `InOrder` khi thứ tự tương tác là một phần của hợp đồng nghiệp vụ.
- Nhận diện các phép verify quá chặt khiến test dễ hỏng khi refactor.

## 2. Vì sao cần kiểm chứng tương tác?

Hãy xét `ShipmentService`: sau khi nhận yêu cầu giao một đơn hàng hợp lệ, service phải gửi yêu cầu tới đơn vị vận chuyển. Chỉ sau khi gửi thành công, service mới phát sự kiện `ShipmentCreated` cho các thành phần khác.

Kết quả của phương thức `ship(...)` là `void`. Nếu test chỉ gọi phương thức mà không có assertion, nó không chứng minh được yêu cầu giao hàng đã được gửi. Mock cho phép thay cổng vận chuyển và bộ phát sự kiện bằng các đối tượng có thể ghi nhận lời gọi.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as ShipmentService thật
    participant D as DeliveryGateway mock
    participant E as EventPublisher mock
    T->>S: ship(order)
    S->>D: dispatch(request)
    D-->>S: hoàn tất
    S->>E: publish(ShipmentCreated)
    E-->>S: hoàn tất
    T->>D: verify dispatch(request)
    T->>E: verify publish(event)
```

Mock đặc biệt hữu ích khi tương tác là tác dụng phụ hoặc nghĩa vụ của đơn vị: gửi đúng lệnh, không gửi lệnh khi dữ liệu không hợp lệ, hoặc chỉ phát sự kiện sau khi một thao tác trước đó thành công.

| Tình huống | Vì sao cần verify |
| --- | --- |
| Phương thức trả về `void` nhưng phải gửi lệnh tới hệ thống khác | Không có giá trị trả về để xác nhận lệnh đã được gửi |
| Một nhánh lỗi phải ngăn việc trừ tiền hoặc xóa dữ liệu | Cần bảo đảm tác dụng phụ nguy hiểm không xảy ra |
| Service phát domain event sau khi lưu thành công | Việc phát sự kiện là một phần giao kèo của luồng nghiệp vụ |
| Một thao tác chỉ được thực hiện đúng một lần | Gọi lặp có thể gây tính tiền, gửi thông báo hoặc tạo dữ liệu trùng |

Không phải mọi lời gọi đều cần verify. Một phương thức trợ giúp nội bộ được gọi hay không thường không phải cam kết với bên ngoài. Hãy xác minh những tương tác có ý nghĩa đối với người dùng hoặc hệ thống cộng tác.

## 3. Kỳ vọng trong mock và cách Mockito thực hiện

Trong mô hình kiểm thử dựa trên tương tác, bài test mô tả những trao đổi mong đợi giữa đơn vị đang kiểm thử và các collaborator. Chẳng hạn: “khi đơn hàng hợp lệ được giao, cổng vận chuyển nhận đúng yêu cầu một lần”. Nếu tương tác khác kỳ vọng, test thất bại.

Có nhiều thư viện biểu đạt kỳ vọng theo cách khai báo trước khi chạy hành động. Mockito thường dùng phong cách **Arrange – Act – Assert/Verify**:

1. **Arrange:** tạo mock và stub phản hồi nếu service cần dữ liệu từ dependency.
2. **Act:** gọi phương thức trên đối tượng thật đang được kiểm thử.
3. **Assert/Verify:** kiểm tra kết quả, ngoại lệ và các tương tác quan trọng bằng `verify(...)`.

Ví dụ, `when(inventory.hasStock(...)).thenReturn(true)` cấu hình mock trả lời một lời gọi. Đây là **stubbing**. Còn `verify(payment).charge(...)` kiểm tra lời gọi đã xảy ra. Đây là **verification**. Hai thao tác phục vụ hai mục đích khác nhau, dù cùng sử dụng một mock.

```mermaid
flowchart TD
    A[Arrange: tạo mock và stub cần thiết] --> B[Act: gọi service thật]
    B --> C[Assert: kiểm tra đầu ra hoặc ngoại lệ]
    C --> D[Verify: kiểm tra tương tác có ý nghĩa]
```

Mockito không bắt buộc phải khai báo mọi kỳ vọng trước khi gọi service. `verify(...)` đọc lại lịch sử tương tác sau khi hành động đã chạy và đối chiếu với điều test yêu cầu.

## 4. Ví dụ với Java, JUnit 5 và Mockito

### 4.1. Mã nghiệp vụ

Ví dụ sử dụng Java 17+ với `record`. `ShipmentService` phụ thuộc vào hai interface: `DeliveryGateway` gửi yêu cầu giao hàng và `EventPublisher` phát sự kiện. Constructor injection giúp test truyền mock vào service, trong khi phần logic của service vẫn là mã thật.

```java
import java.util.List;

record Order(String id, String address, List<String> items) {}
record DeliveryRequest(String orderId, String address) {}
record ShipmentCreated(String orderId) {}

interface DeliveryGateway {
    void dispatch(DeliveryRequest request);
}

interface EventPublisher {
    void publish(ShipmentCreated event);
}

final class ShipmentService {
    private final DeliveryGateway delivery;
    private final EventPublisher events;

    ShipmentService(DeliveryGateway delivery, EventPublisher events) {
        this.delivery = delivery;
        this.events = events;
    }

    void ship(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Đơn hàng không có sản phẩm");
        }

        DeliveryRequest request =
            new DeliveryRequest(order.id(), order.address());
        delivery.dispatch(request);

        events.publish(new ShipmentCreated(order.id()));
    }
}
```

Service kiểm tra đơn hàng trước, gửi yêu cầu vận chuyển, rồi phát sự kiện. Nếu `dispatch(...)` ném ngoại lệ, luồng sẽ dừng và sự kiện không được phát. Đây là hai hành vi mà test có thể xác minh.

### 4.2. Xác minh tương tác thành công

Giả sử dự án đã khai báo JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter` trong test dependencies.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class ShipmentServiceTest {
    @Mock
    DeliveryGateway delivery;

    @Mock
    EventPublisher events;

    ShipmentService service;

    @BeforeEach
    void setUp() {
        service = new ShipmentService(delivery, events);
    }

    @Test
    void guiYeuCauGiaoHangVaPhatSuKien() {
        Order order = new Order(
            "O-42", "12 Nguyen Hue, Quan 1", List.of("BOOK-1")
        );

        service.ship(order);

        verify(delivery).dispatch(
            new DeliveryRequest("O-42", "12 Nguyen Hue, Quan 1")
        );
        verify(events).publish(new ShipmentCreated("O-42"));
    }

    @Test
    void donHangRongKhongGoiDependency() {
        Order order = new Order("O-43", "12 Nguyen Hue", List.of());

        assertThrows(IllegalArgumentException.class, () -> service.ship(order));

        verifyNoInteractions(delivery, events);
    }
}
```

Lệnh `verify(delivery).dispatch(expectedRequest)` mặc định yêu cầu lời gọi phù hợp xảy ra **đúng một lần**. Đối số được so sánh theo `equals`; vì `DeliveryRequest` là record nên Java tự cung cấp phép so sánh theo giá trị các thành phần. Test cũng xác minh sự kiện mang đúng mã đơn hàng.

### 4.3. Xác minh tương tác không xảy ra khi dependency thất bại

Với phương thức trả về `void`, có thể dùng `doThrow(...)` để mô phỏng lỗi từ mock. Khi đó, test xác nhận lỗi được truyền ra và sự kiện không được phát.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@Test
void khongPhatSuKienNeuGuiYeuCauVanChuyenThatBai() {
    Order order = new Order("O-44", "12 Nguyen Hue", List.of("BOOK-1"));
    doThrow(new DeliveryUnavailableException())
        .when(delivery)
        .dispatch(any(DeliveryRequest.class));

    assertThrows(DeliveryUnavailableException.class, () -> service.ship(order));

    verify(delivery).dispatch(any(DeliveryRequest.class));
    verify(events, never()).publish(any(ShipmentCreated.class));
}
```

Trong ví dụ này, `DeliveryUnavailableException` là một runtime exception do ứng dụng định nghĩa. `any(DeliveryRequest.class)` cho phép stub hoặc verify một yêu cầu bất kỳ thuộc kiểu đó. Khi đối số cụ thể là điều cần bảo vệ, hãy verify bằng giá trị cụ thể như bài test trước.

## 5. Các cách verify thường gặp

Mockito cung cấp nhiều cách kiểm tra số lần và sự tồn tại của lời gọi:

| Cú pháp | Ý nghĩa | Ví dụ phù hợp |
| --- | --- | --- |
| `verify(mock).send(value)` | Lời gọi xảy ra đúng một lần (mặc định) | Gửi một yêu cầu cho mỗi đơn hàng |
| `verify(mock, times(2)).send(value)` | Lời gọi xảy ra đúng số lần chỉ định | Một hợp đồng yêu cầu gửi hai bản tin riêng biệt |
| `verify(mock, never()).delete(id)` | Lời gọi không xảy ra | Không xóa dữ liệu khi xác thực thất bại |
| `verify(mock, atLeastOnce()).record(event)` | Xảy ra ít nhất một lần | Chỉ dùng khi số lần cụ thể không phải cam kết |
| `verify(mock, atMost(2)).retry()` | Không vượt quá số lần chỉ định | Giới hạn số lần thử lại là quy tắc nghiệp vụ |
| `verifyNoInteractions(mock)` | Không có tương tác nào với mock | Dữ liệu đầu vào không hợp lệ phải bị chặn sớm |

Ví dụ dùng `times(...)`:

```java
verify(notificationGateway, times(2)).send(any(Notification.class));
```

Chỉ khẳng định số lần gọi khi con số đó có ý nghĩa. Nếu yêu cầu chỉ nói “gửi thông báo”, kiểm tra đúng một lần có thể là hợp lý vì gửi lặp gây tác dụng phụ. Nhưng nếu một collaborator có thể được gọi nội bộ nhiều lần mà kết quả nghiệp vụ vẫn giống nhau, verify số lần cụ thể sẽ ràng buộc test vào cách triển khai.

### Kiểm tra thứ tự với `InOrder`

Đôi khi thứ tự là một phần của giao kèo: ví dụ, phải gửi yêu cầu vận chuyển thành công trước rồi mới phát `ShipmentCreated`. Có thể dùng `InOrder`:

```java
InOrder order = inOrder(delivery, events);

order.verify(delivery).dispatch(expectedRequest);
order.verify(events).publish(expectedEvent);
```

`InOrder` kiểm tra thứ tự tương đối của các lời gọi được khai báo trong đối tượng kiểm tra. Không nên dùng nó chỉ để đóng đinh thứ tự nội bộ tình cờ. Nếu hai lời gọi độc lập và nghiệp vụ không quan tâm thứ tự, kiểm tra từng tương tác riêng sẽ giúp test linh hoạt hơn.

## 6. Đối số và matcher trong verification

Thông thường, Mockito so sánh đối số với giá trị mong đợi bằng `equals`. Cách này rất rõ khi đối số là kiểu giá trị hoặc record. Nếu một số trường không quan trọng với kịch bản, có thể dùng argument matcher:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(delivery).dispatch(any(DeliveryRequest.class));
verify(events).publish(eq(new ShipmentCreated("O-42")));
```

Khi dùng matcher trong một lời gọi, tất cả tham số của lời gọi ấy phải được biểu đạt bằng matcher. Ví dụ:

```java
verify(audit).record(eq("O-42"), any(String.class));
```

Không nên dùng matcher rộng cho mọi đối số. `any()` có thể làm test vẫn xanh dù service truyền nhầm mã đơn hàng hoặc sai dữ liệu quan trọng. Hãy giữ đối số cụ thể ở những chỗ phản ánh hợp đồng cần kiểm tra. Khi cần kiểm tra cấu trúc object phức tạp được truyền đi, `ArgumentCaptor` là lựa chọn phù hợp; nội dung chuyên sâu về captor có thể được học riêng.

## 7. Verify vừa đủ để test bền vững

Mock rất hữu ích, nhưng test có thể trở nên mong manh nếu xác minh mọi lời gọi mà service thực hiện. Ví dụ, test thường không cần biết service gọi helper nào, đọc getter bao nhiêu lần, hay chia một thao tác thành mấy bước nội bộ.

| Cách viết dễ gây brittle test | Cách viết bền hơn |
| --- | --- |
| Verify tất cả lời gọi trên mọi mock sau mỗi test | Verify các tương tác tạo ra tác dụng phụ hoặc cam kết nghiệp vụ |
| Luôn kiểm tra thứ tự mọi lời gọi | Chỉ dùng `InOrder` khi thứ tự có ý nghĩa |
| Dùng `verifyNoMoreInteractions(...)` như assertion mặc định | Chỉ dùng khi thật sự cần cấm mọi tương tác bổ sung |
| Kiểm tra đối số bằng matcher quá rộng | Kiểm tra cụ thể các giá trị quan trọng |
| Verify chi tiết một collaborator nội bộ | Ưu tiên assert kết quả quan sát được của service |

`verifyNoMoreInteractions(...)` thường làm test dễ vỡ vì một lời gọi phụ được thêm vào để logging, metrics hoặc tối ưu có thể khiến test thất bại dù hành vi nghiệp vụ không đổi. Chỉ dùng nó khi yêu cầu thực sự là collaborator không được nhận thêm bất kỳ lời gọi nào.

Một cách tự kiểm tra hữu ích là hỏi: **nếu đổi cách triển khai bên trong nhưng giữ nguyên hành vi bên ngoài, assertion này có còn đúng và còn cần thiết không?** Nếu câu trả lời là không, có thể test đang xác minh chi tiết thay vì hợp đồng.

## 8. Lỗi thường gặp khi dùng mock

- **Chỉ verify mà không kiểm tra kết quả hoặc lỗi:** test có thể chứng minh lời gọi đã xảy ra nhưng bỏ qua việc service trả dữ liệu sai. Hãy assert đầu ra khi có đầu ra quan sát được.
- **Nhầm stubbing với verification:** `when(...).thenReturn(...)` cấu hình phản hồi; nó không chứng minh service đã gọi phương thức. Dùng `verify(...)` cho mục đích đó.
- **Mock chính class đang kiểm thử:** logic cần bảo vệ có thể không chạy. Hãy tạo instance thật của service và mock các collaborator.
- **Verify getter hoặc helper không thuộc hợp đồng:** test phụ thuộc cấu trúc nội bộ và khó refactor.
- **Dùng `atLeastOnce()` để che số lần gọi bất thường:** nếu gửi lặp là bug, hãy kiểm tra đúng một lần.
- **Dùng `verifyNoInteractions(...)` quá rộng:** đôi khi một dependency được phép nhận lời gọi chuẩn bị hoặc metric; chỉ kiểm tra không tương tác khi điều đó thật sự là yêu cầu.

## 9. Quy trình viết một interaction test

1. Xác định tác dụng phụ hoặc giao tiếp nào là nghĩa vụ nghiệp vụ của service.
2. Tạo mock cho đúng collaborator nằm ở ranh giới ấy.
3. Stub phản hồi chỉ khi service cần phản hồi để đi tiếp hoặc xử lý lỗi.
4. Gọi phương thức trên service thật với dữ liệu của kịch bản.
5. Assert kết quả hoặc ngoại lệ có thể quan sát.
6. Verify lời gọi, đối số, số lần và thứ tự — chỉ ở mức hợp đồng cần bảo vệ.
7. Đọc lại test và thử hình dung một refactor nội bộ. Nếu refactor không đổi hành vi nhưng làm test đỏ, xem lại assertion.

Mock giúp kiểm thử những cam kết tương tác mà assertion trên giá trị trả về không thể hiện được. Với Mockito, `verify(...)`, các chế độ đếm lời gọi, matcher và `InOrder` cung cấp cách kiểm tra rõ ràng. Một interaction test tốt tập trung vào tác dụng phụ và giao kèo nghiệp vụ, kết hợp assertion đầu ra khi thích hợp, và để chi tiết triển khai được tự do thay đổi khi refactor.
