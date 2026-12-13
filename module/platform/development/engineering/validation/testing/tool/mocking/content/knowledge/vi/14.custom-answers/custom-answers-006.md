# Mô phỏng thay đổi trạng thái và tác dụng phụ có kiểm soát

## 1. Vì sao cần Answer tùy biến khi viết unit test?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập phụ thuộc của lớp Java đang kiểm thử. Với một phụ thuộc chỉ cần trả về phản hồi cố định, `thenReturn(...)` là đủ:

~~~java
when(inventory.available("SKU-BOOK")).thenReturn(5);
~~~

Nhưng một phụ thuộc đôi khi có **trạng thái thay đổi theo lời gọi**. Ví dụ kho có 5 quyển sách: giữ 2 quyển thì tồn khả dụng còn 3; sau đó giữ thêm 2 thì còn 1; nếu một bước gửi sự kiện thất bại, dịch vụ có thể phải yêu cầu hoàn trả số hàng đã giữ.

Nếu test chỉ stub `available(...)` luôn trả 5 và `reserve(...)` luôn trả `true`, test không nhìn thấy sự thay đổi trạng thái giữa các lần gọi. Chúng ta có thể sử dụng **Answer tùy biến** của Mockito để mô phỏng một lượng trạng thái nhỏ, xác định và nằm hoàn toàn trong bộ nhớ của test.

- **`thenAnswer(invocation -> ...)`**: khi phương thức mock trả một giá trị, tính câu trả lời tại **thời điểm được gọi**; callback có thể đọc đối số và cập nhật dữ liệu giả lập.
- **`doAnswer(invocation -> ...)`**: cấu hình hành vi khi mock được gọi, đặc biệt hữu ích với phương thức `void`, ví dụ ghi một thông điệp vào danh sách test hoặc tăng bộ đếm.
- **`thenReturn(...)` / `doNothing()`**: thường phù hợp hơn khi test không cần logic tùy biến.
- **Fake có trạng thái**: phù hợp hơn một Answer dài khi phụ thuộc có nhiều phương thức cần phối hợp trên cùng trạng thái.

Mục tiêu của bài thuộc chương **Answer tùy biến** là **mô phỏng thay đổi trạng thái và tác dụng phụ có kiểm soát**, không phải cài lại cả database, broker hay thuật toán nghiệp vụ trong mock.

Sau bài học, bạn sẽ biết cách:

1. Sử dụng `InvocationOnMock` để lấy tham số thực của lời gọi.
2. Tạo trạng thái giả lập bằng `Map` và quan sát nó sau khi gọi service thật.
3. Dùng `thenAnswer` cho phản hồi phụ thuộc trạng thái, và `doAnswer` cho tác dụng phụ `void`.
4. Kiểm tra nhánh thành công, hết hàng, thất bại khi phát sự kiện và lời gọi hoàn tác.
5. Phân biệt phản hồi tùy đầu vào với chuỗi phản hồi theo **lần gọi**.
6. Tránh chia sẻ trạng thái giữa các test, tránh rò rỉ dữ liệu mutable và hạn chế test dễ vỡ khi refactor.
7. Nhận biết ranh giới giữa **unit test với mock/fake** và **integration test của hệ thống thật**.

> Các ví dụ dùng **Java 17+**, **JUnit Jupiter** và **Mockito**. Đây là mô hình kho đơn giản nhằm dạy kỹ thuật test. Nó không phải implementation production của hệ thống giữ hàng, giao dịch, khóa đồng thời hay message broker.

## 2. Hiểu đúng “trạng thái” và “tác dụng phụ” của test double

Một callback trong Answer có thể thực hiện hai việc khác nhau.

**Thay đổi trạng thái giả lập (state transition):** giữ hàng làm giảm số lượng trong một `Map<String, Integer>` do test sở hữu.

~~~java
Map<String, Integer> availableBySku =
    new HashMap<>(Map.of("SKU-BOOK", 5));

// Trong callback của mock:
availableBySku.put("SKU-BOOK", 3);
~~~

**Tác dụng phụ có kiểm soát (controlled side effect):** gọi `publish(...)` trên mock thêm thông điệp vào một danh sách do test sở hữu:

~~~java
List<Reservation> outgoing = new ArrayList<>();

// Trong callback của mock:
outgoing.add(reservation);
~~~

Đây **không phải** thay đổi thật trong kho hay gửi thật tới broker. Mọi dữ liệu chỉ sống trong bộ nhớ của test, theo fixture mà ta thiết lập.

| Điều cần mô phỏng | Trạng thái/ghi nhận trong test | Có chứng minh tích hợp thật không? |
| --- | --- | --- |
| Tồn kho sau giữ hàng | `Map<SKU, Integer>` thay đổi | Không |
| Lệnh phát sự kiện | `List<Reservation>` chứa payload | Không |
| Tác dụng của hoàn trả hàng | Tăng lại số lượng trong map | Không |
| Cổng phụ thuộc ném lỗi | `thenThrow` hoặc `doThrow` | Không |
| Dịch vụ có gọi đúng cổng | `verify(...)` | Chỉ chứng minh invocation tới mock |
| Database đã commit hoặc broker đã nhận event | Cần integration/contract test | Mockito đơn lẻ không đủ |

**Nguyên tắc quan trọng:** chỉ mô phỏng *vừa đủ* để kiểm tra nhánh nghiệp vụ của đối tượng thật. Một test double càng phức tạp, càng có nguy cơ tự chứa bug và che mất bug của production.

## 3. Answer hoạt động tại thời điểm nào?

Với Mockito, đoạn dưới chỉ **đăng ký** callback:

~~~java
when(inventory.available(anyString()))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        return availableBySku.getOrDefault(sku, 0);
    });
~~~

Callback chưa chạy chỉ vì ta viết `when(...)`. Nó chạy khi code thực sự gọi một phương thức **khớp stubbing** của mock, ví dụ `inventory.available("SKU-BOOK")`.

`InvocationOnMock` cung cấp thông tin về lời gọi. Trong các ví dụ chính, ta dùng:

- `invocation.getArgument(0, String.class)`: lấy tham số ở vị trí 0 — tham số đầu tiên.
- `invocation.getArgument(1, Integer.class)`: lấy tham số thứ hai nếu chữ ký là `int` (giá trị được boxed thành `Integer`).
- `invocation.getArguments()`: lấy mảng các đối số nếu có nhu cầu chung hơn.

Với phương thức `void`:

~~~java
doAnswer(invocation -> {
    Reservation reservation =
        invocation.getArgument(0, Reservation.class);
    outgoing.add(reservation);
    return null; // Callback cho phương thức void.
}).when(publisher).publish(any(Reservation.class));
~~~

Khi mock nhận `publish(reservation)`, callback ghi vào `outgoing` rồi trả `null`. Trả `null` ở đây là giá trị của **callback Answer**, không phải một giá trị mà phương thức `void publish(...)` trả cho caller.

### So sánh các cách cấu hình

| Cách cấu hình | Dùng khi nào? | Câu trả lời/hành vi |
| --- | --- | --- |
| `thenReturn(5)` | Giá trị cố định | Các lời gọi khớp cùng nhận 5 |
| `thenReturn(5, 3, 1)` | Cùng lời gọi thay đổi theo lượt | Lượt 1, 2, 3 và sau đó dùng giá trị cuối |
| `thenAnswer(inv -> map.get(...))` | Câu trả lời phụ thuộc đầu vào/trạng thái hiện tại | Đọc map ở mỗi invocation |
| `doNothing().when(mock).voidCall(...)` | Cần chỉ rõ void không làm gì trong tình huống đặc biệt | Với mock thuần thường thừa |
| `doAnswer(inv -> { ...; return null; })` | Muốn ghi một side effect giả cho void | Chạy callback mỗi invocation khớp |
| `doThrow(exception).when(mock).voidCall(...)` | Void phải ném một lỗi xác định | Đơn giản hơn Answer chỉ dùng để ném lỗi |

Đừng nhầm `thenReturn(5, 3, 1)` với một hệ thống tồn kho: chuỗi đó đếm **số lượt gọi**, không biết SKU nào được giữ, có hoàn trả hàng hay không, hoặc code có truy vấn lại nhiều lần hay không.

## 4. Ví dụ xuyên suốt: giữ hàng rồi phát sự kiện

Giả sử hệ thống đặt hàng có một dịch vụ:

1. Kiểm tra yêu cầu giữ hàng.
2. Hỏi kho số lượng khả dụng.
3. Nếu còn đủ, gọi `reserve(sku, quantity)` để yêu cầu giữ.
4. Nếu giữ thành công, tạo thông điệp `Reservation` và gọi `publisher.publish(reservation)`.
5. Nếu publisher báo `PublishFailureException`, yêu cầu kho `release(sku, quantity)` rồi truyền exception ra ngoài.

Hai cổng ngoài được thay bằng mock, còn **`ReservationService` phải là đối tượng thật**.

### 4.1. Domain nhỏ và các cổng phụ thuộc

~~~java
package example.reservation;

record ReservationRequest(
    String requestId,
    String sku,
    int quantity
) {}

record Reservation(
    String reservationId,
    String sku,
    int quantity
) {}

interface InventoryPort {
    int available(String sku);
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface ReservationPublisher {
    void publish(Reservation reservation);
}

final class InsufficientStockException extends RuntimeException {
    InsufficientStockException(String sku) {
        super("Insufficient stock: " + sku);
    }
}

final class ReservationConflictException extends RuntimeException {
    ReservationConflictException(String sku) {
        super("Reservation failed: " + sku);
    }
}

final class PublishFailureException extends RuntimeException {
    PublishFailureException(String message) {
        super(message);
    }
}
~~~

### 4.2. Code thật mà test phải chạy

~~~java
package example.reservation;

final class ReservationService {
    private final InventoryPort inventory;
    private final ReservationPublisher publisher;

    ReservationService(
        InventoryPort inventory,
        ReservationPublisher publisher
    ) {
        this.inventory = inventory;
        this.publisher = publisher;
    }

    Reservation reserveAndPublish(ReservationRequest request) {
        if (request == null
                || request.requestId() == null
                || request.requestId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation request"
            );
        }

        int available = inventory.available(request.sku());
        if (available < request.quantity()) {
            throw new InsufficientStockException(request.sku());
        }

        boolean reserved = inventory.reserve(
            request.sku(), request.quantity()
        );
        if (!reserved) {
            throw new ReservationConflictException(request.sku());
        }

        Reservation reservation = new Reservation(
            "RSV-" + request.requestId(),
            request.sku(),
            request.quantity()
        );

        try {
            publisher.publish(reservation);
        } catch (PublishFailureException ex) {
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        return reservation;
    }
}
~~~

Có hai điểm cố ý trong code:

- `available(...)` và `reserve(...)` là hai lời gọi khác nhau. Trong thực tế, tồn kho có thể đổi giữa lúc đọc và lúc giữ, nên `reserve(...)` vẫn có khả năng trả `false`. Không nên dựa vào phép đọc ban đầu như một transaction hoặc cơ chế khóa thật.
- Ở nhánh publish lỗi, code yêu cầu `release(...)`. Unit test chỉ chứng minh **lệnh hoàn tác** được gọi và fake state thay đổi như thiết lập; không chứng minh bù trừ trên hệ thống phân tán luôn thành công. Để xử lý production cần quy tắc idempotency, lưu bền vững và retry/đối soát phù hợp.

### 4.3. Sơ đồ hai nhánh

~~~mermaid
flowchart TD
    A["reserveAndPublish(request)"] --> V{"Dữ liệu hợp lệ?"}
    V -->|Không| E["Ném IllegalArgumentException"]
    V -->|Có| Q["inventory.available(sku)"]
    Q --> N{"Có đủ hàng?"}
    N -->|Không| NS["Ném InsufficientStockException"]
    N -->|Có| R["inventory.reserve(sku, quantity)"]
    R --> OK{"Reserve thành công?"}
    OK -->|Không| C["Ném ReservationConflictException"]
    OK -->|Có| P["publisher.publish(reservation)"]
    P -->|Thành công| S["Trả Reservation"]
    P -->|PublishFailureException| U["inventory.release(sku, quantity)"]
    U --> X["Truyền ngoại lệ publish"]
~~~

## 5. Chuẩn bị lớp test và fixture độc lập

Các test dùng MockitoExtension để tạo mock, JUnit Jupiter để assert và constructor injection để truyền đúng mock vào service.

~~~java
package example.reservation;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(inventory, publisher);
    }

    // Các phương thức @Test dưới đây được đặt ở lớp này.
}
~~~

Chọn **trạng thái cục bộ trong từng test**, không dùng một `static Map` có thể tích lũy dữ liệu từ test này sang test khác. Với MockitoExtension, mock và lịch sử tương tác cũng được khởi tạo theo từng test.

Khi cần tái sử dụng setup, có thể tạo một helper trong **chính lớp test** để đăng ký Answer, nhưng chỉ nên trừu tượng hóa những thao tác làm test dễ đọc hơn. Tránh ẩn cả loạt stubbing trong helper không rõ trạng thái ban đầu.

## 6. Thực hành thenAnswer: giảm tồn kho khi giữ hàng

Giả lập kho có 5 quyển sách, bằng `Map` được tạo trong test. Callback của `available` đọc lượng tồn hiện tại. Callback của `reserve` đọc SKU và số lượng, từ chối nếu số lượng không hợp lệ hoặc không đủ, và giảm map nếu thành công.

~~~java
@Test
void reserveUpdatesStockAndPublishesEvent() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 5)
    );
    List<Reservation> published = new ArrayList<>();

    // Đọc trạng thái thay đổi theo thời điểm gọi.
    when(inventory.available(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return onHand.getOrDefault(sku, 0);
        });

    // Thay đổi trạng thái giả và trả kết quả boolean.
    when(inventory.reserve(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            int quantity = invocation.getArgument(1, Integer.class);

            int current = onHand.getOrDefault(sku, 0);
            if (quantity <= 0 || current < quantity) {
                return false;
            }

            onHand.put(sku, current - quantity);
            return true;
        });

    // Ghi tác dụng phụ giả khi phương thức void được gọi.
    doAnswer(invocation -> {
        Reservation event =
            invocation.getArgument(0, Reservation.class);
        published.add(event);
        return null;
    }).when(publisher).publish(any(Reservation.class));

    Reservation actual = service.reserveAndPublish(
        new ReservationRequest("ORD-42", "SKU-BOOK", 2)
    );

    Reservation expected = new Reservation(
        "RSV-ORD-42", "SKU-BOOK", 2
    );

    // Kết quả công khai.
    assertEquals(expected, actual);

    // Trạng thái giả đã thay đổi đúng 5 - 2 = 3.
    assertEquals(3, onHand.get("SKU-BOOK").intValue());

    // Tác dụng phụ được ghi lại trong bộ nhớ test.
    assertEquals(List.of(expected), published);

    // Interaction quan trọng vẫn cần được xác minh.
    verify(inventory).available("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 2);
    verify(publisher).publish(expected);
    verify(inventory, never()).release(anyString(), anyInt());
}
~~~

**Cách đọc test:**

- `onHand` là trạng thái của test double, không phải kho sản phẩm thật.
- `thenAnswer` trên `available` **đọc lại map trong từng lời gọi**. Nếu map thay đổi, lời gọi sau thấy giá trị mới.
- `thenAnswer` trên `reserve` vừa cập nhật map, vừa trả `boolean` để service đi đúng nhánh.
- `doAnswer` trên `publisher.publish` thêm một `Reservation` vào danh sách `published`; không hề gửi qua network.
- Các `assertEquals` kiểm tra ba điều: kết quả service, trạng thái giả và nội dung thông điệp.
- `verify` đảm bảo các cổng được gọi đúng tham số. Không cần verify getter hoặc helper nội bộ.

Dữ liệu trong test được dùng theo đúng **hợp đồng mô phỏng**. Không nên viết lại nguyên thuật toán phân bổ kho thật trong callback này nếu điều cần kiểm thử chính là thuật toán tồn kho; lúc đó hãy test implementation thật của kho bằng unit/integration test riêng.

### Vì sao không dùng thenReturn(true) cho reserve?

Nếu chỉ cần test rằng service nhận kết quả `true` và phát event, `thenReturn(true)` **hoàn toàn đủ**. Ở ví dụ này mục tiêu bổ sung là kiểm chứng **trạng thái thay đổi và tác dụng phụ có kiểm soát**; vì vậy callback cập nhật map có chủ đích.

Nếu bạn không assert `onHand` và không cần các lần gọi sau thấy tồn mới, một `thenAnswer` nhiều dòng chỉ là độ phức tạp không cần thiết.

## 7. Hai lần giữ hàng: mô phỏng cùng một trạng thái qua nhiều invocation

Khi giữ hàng liên tiếp trên cùng mock trong **cùng một test**, callback có thể duy trì một nguồn trạng thái duy nhất:

~~~java
@Test
void repeatedReservationsSeeUpdatedStock() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 5)
    );
    List<Reservation> published = new ArrayList<>();

    when(inventory.available(eq("SKU-BOOK")))
        .thenAnswer(invocation ->
            onHand.getOrDefault("SKU-BOOK", 0)
        );

    when(inventory.reserve(eq("SKU-BOOK"), anyInt()))
        .thenAnswer(invocation -> {
            int quantity = invocation.getArgument(1, Integer.class);
            int current = onHand.get("SKU-BOOK");
            if (quantity <= 0 || quantity > current) {
                return false;
            }
            onHand.put("SKU-BOOK", current - quantity);
            return true;
        });

    doAnswer(invocation -> {
        published.add(
            invocation.getArgument(0, Reservation.class)
        );
        return null;
    }).when(publisher).publish(any(Reservation.class));

    Reservation first = service.reserveAndPublish(
        new ReservationRequest("ORD-1", "SKU-BOOK", 2)
    );
    Reservation second = service.reserveAndPublish(
        new ReservationRequest("ORD-2", "SKU-BOOK", 2)
    );

    // Sau hai lượt: 5 -> 3 -> 1.
    assertEquals(1, onHand.get("SKU-BOOK").intValue());
    assertEquals(List.of(first, second), published);

    // Muốn giữ thêm 2 thì nhánh kiểm tra tồn kho sẽ từ chối.
    assertThrows(
        InsufficientStockException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-3", "SKU-BOOK", 2)
        )
    );

    // Lần thứ ba không được reserve/publish.
    verify(inventory, times(2)).reserve("SKU-BOOK", 2);
    verify(publisher, times(2)).publish(any(Reservation.class));
}
~~~

Ở đây, một lần gọi thứ ba đọc lại tồn kho `1` rồi ném `InsufficientStockException` **trước khi** gọi `reserve`. Kết quả khác hẳn stubbing `thenReturn(5, 3, 1)` cho `available`: callback đọc đúng trạng thái map, không phụ thuộc số lượt truy vấn có thay đổi trong quá trình refactor hay không.

**Lưu ý:** dù test dùng hai request ID khác nhau, mô hình đơn giản này **chưa thực hiện idempotency**. Nếu cùng một request ID gửi lại, code `ReservationService` có thể giữ thêm hàng lần nữa. Không coi test trên là bằng chứng hệ thống có khả năng chống xử lý trùng.

## 8. doAnswer với void: ghi nhận tác dụng phụ bên ngoài một cách an toàn

Với phương thức `void`, test không thể viết:

~~~java
// Không biên dịch: publish(...) không trả giá trị.
when(publisher.publish(any(Reservation.class)))
    .thenReturn(...);
~~~

Dùng `doAnswer` để mô phỏng một hành động mà caller không nhận giá trị trả về:

~~~java
List<Reservation> sent = new ArrayList<>();

doAnswer(invocation -> {
    Reservation message =
        invocation.getArgument(0, Reservation.class);
    sent.add(message);
    return null;
}).when(publisher).publish(any(Reservation.class));
~~~

Khi cần quan sát nội dung event, cũng có thể **không dùng Answer** mà sử dụng `ArgumentCaptor` sau Act:

~~~java
ArgumentCaptor<Reservation> captor =
    ArgumentCaptor.forClass(Reservation.class);

verify(publisher).publish(captor.capture());

Reservation published = captor.getValue();
assertEquals("RSV-ORD-42", published.reservationId());
~~~

Hai phương án khác nhau:

| Điều bạn muốn | Công cụ đơn giản hơn |
| --- | --- |
| Chỉ kiểm tra payload đã truyền vào publisher | `verify` + `ArgumentCaptor` hoặc `eq(expected)` |
| Muốn một danh sách test đóng vai trò hộp thư giả qua nhiều lời gọi | `doAnswer` ghi vào `List` |
| Chỉ cần publisher không làm gì | Không stub void trên mock thường |
| Publisher cần ném lỗi cố định | `doThrow(exception)` |
| Publisher phản ứng theo nội dung payload | `doAnswer` với điều kiện ngắn |

**Nguyên tắc tránh thừa:** nếu đã có `ArgumentCaptor` đáp ứng mục tiêu, đừng bổ sung `doAnswer` ghi một bản sao danh sách chỉ để chứng minh đúng cùng một điều. Dùng cả hai khi danh sách trạng thái giả có vai trò trong những bước tiếp theo của kịch bản, không chỉ để làm nhiều assertion hơn.

## 9. Mô phỏng lỗi ở bước phát sự kiện và yêu cầu hoàn tác

Nhánh publish thất bại minh họa một lý do có ích để giả lập **tác dụng phụ đảo ngược**. Khi đã giữ 2 quyển sách nhưng publisher báo lỗi, service phải yêu cầu thả 2 quyển vừa giữ.

- `reserve(...)` giảm trạng thái giả từ 4 xuống 2.
- `publisher.publish(...)` được stub để ném `PublishFailureException`.
- `release(...)` là void, nên `doAnswer` tăng trạng thái giả từ 2 lên 4.
- Test assert exception, tồn kho được khôi phục **trong test double** và không có thông điệp thành công nào được ghi nhận.

~~~java
@Test
void publishFailureTriggersReleaseAndRestoresFakeStock() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 4)
    );

    when(inventory.available("SKU-BOOK"))
        .thenAnswer(invocation ->
            onHand.get("SKU-BOOK")
        );

    when(inventory.reserve(eq("SKU-BOOK"), eq(2)))
        .thenAnswer(invocation -> {
            onHand.put(
                "SKU-BOOK",
                onHand.get("SKU-BOOK") - 2
            );
            return true;
        });

    doAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        int quantity = invocation.getArgument(1, Integer.class);
        onHand.merge(sku, quantity, Integer::sum);
        return null;
    }).when(inventory).release("SKU-BOOK", 2);

    doThrow(new PublishFailureException("broker unavailable"))
        .when(publisher)
        .publish(any(Reservation.class));

    PublishFailureException thrown = assertThrows(
        PublishFailureException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-9", "SKU-BOOK", 2)
        )
    );

    assertEquals("broker unavailable", thrown.getMessage());

    // Fake state đã được khôi phục về 4.
    assertEquals(4, onHand.get("SKU-BOOK").intValue());

    // Những lời gọi quan trọng thực sự xảy ra.
    verify(inventory).reserve("SKU-BOOK", 2);
    verify(publisher).publish(
        new Reservation("RSV-ORD-9", "SKU-BOOK", 2)
    );
    verify(inventory).release("SKU-BOOK", 2);
}
~~~

**Đọc đúng kết quả:** test trên chứng minh `ReservationService` **gọi** release và callback test đã làm tăng map như quy định. Nó **không chứng minh** rằng kho thật được hoàn tác thành công, hoặc broker chắc chắn chưa nhận thông điệp trước khi trả lỗi. Trong hệ thống phân tán, publish có thể thất bại sau khi đã ghi một phần; bù trừ/idempotency cần hợp đồng và test riêng.

### Khi release cũng thất bại thì sao?

Trong implementation hiện tại:

~~~java
catch (PublishFailureException ex) {
    inventory.release(request.sku(), request.quantity());
    throw ex;
}
~~~

Nếu `release(...)` cũng ném một unchecked exception, dòng `throw ex` có thể không chạy: ngoại lệ từ release đi ra ngoài thay thế ngoại lệ publish ban đầu. Đây là **quy tắc điều khiển Java**, không phải lỗi Mockito.

Nếu nghiệp vụ yêu cầu lưu cả hai nguyên nhân, bạn có thể thiết kế cơ chế exception wrapping, `addSuppressed(...)`, ghi nhận đối soát hoặc hàng đợi bù trừ bền vững. Đó là **thiết kế mới** cần test riêng, không nên lén thay đổi trong Answer chỉ để làm happy-path xanh.

### doThrow hay doAnswer để tạo lỗi?

Nếu chỉ muốn lỗi cố định:

~~~java
doThrow(new PublishFailureException("broker unavailable"))
    .when(publisher)
    .publish(any(Reservation.class));
~~~

rõ hơn một callback chỉ làm `throw new PublishFailureException(...)`. Chọn `doAnswer` khi lỗi phải phụ thuộc **tham số hoặc trạng thái**, ví dụ chỉ từ chối thông điệp có `quantity > 3` theo điều kiện giả lập được nêu trong test.

## 10. Answer kết hợp tham số và trạng thái mà không làm test rối

Trong các ví dụ trên, callback đọc cả `sku` và `quantity`:

~~~java
when(inventory.reserve(anyString(), anyInt()))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        int qty = invocation.getArgument(1, Integer.class);
        int current = onHand.getOrDefault(sku, 0);

        if (qty <= 0 || qty > current) {
            return false;
        }
        onHand.put(sku, current - qty);
        return true;
    });
~~~

Đây là một quy tắc có thể đọc được: **nếu không đủ hàng thì từ chối, ngược lại giảm đúng số lượng và thành công**. Nó phù hợp với mục đích mô phỏng một cổng tồn kho đơn giản.

Nhưng nếu callback bắt đầu xử lý hàng trăm dòng: phân vùng kho, thời hạn giữ, khuyến mãi, quota, tiền tệ, giao dịch, đồng bộ hóa, retry và audit, nó đã vượt ra ngoài phạm vi một stub hợp lý.

Một chiến lược kiểm tra độ phức tạp:

1. Có thể giải thích callback trong **một hoặc hai câu** không?
2. Có cần sửa callback mỗi lần thay đổi business rule của hệ thống thật không?
3. Có đang kiểm thử chính logic mà callback viết lại không?
4. Có khả năng test double và implementation cùng mắc một lỗi giống nhau không?
5. Có đang lưu trạng thái qua nhiều phương thức và nhiều kịch bản không?

Nếu câu trả lời cho 2–5 là "có", cân nhắc **fake có trạng thái** hoặc kiểm thử trực tiếp implementation thật.

### Điều kiện khớp stubbing vẫn phải đúng

`thenAnswer` không tự chạy cho mọi lời gọi nếu matcher không khớp:

~~~java
when(inventory.available(eq("SKU-BOOK")))
    .thenAnswer(invocation -> onHand.get("SKU-BOOK"));
~~~

Lời gọi `available("SKU-PEN")` không khớp stub này. Với Mockito mock thông thường, nó có thể nhận giá trị mặc định `0`; dưới strict stubbing có thể có cảnh báo/lỗi lệch đối số tùy ngữ cảnh.

Vì thế, đừng chẩn đoán "callback không chạy" chỉ bằng việc xem `Map`. Kiểm tra lời gọi thực, matcher, mock instance đã inject và nhánh code đi qua.

## 11. Stateful Answer khác gì với fake?

**Mock + Answer** và **fake** đều có thể sử dụng `Map` trong bộ nhớ, nhưng khác nhau ở cách tổ chức và mục tiêu.

Một Answer ngắn phù hợp nếu chỉ cần **một hoặc hai phương thức** của dependency phản hồi dựa trên trạng thái trong **một test**. Nếu cần nhiều thao tác liên kết và một mô hình trạng thái ổn định qua nhiều test, fake thường dễ bảo trì hơn.

Ví dụ fake kho nhỏ:

~~~java
package example.reservation;

import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> onHand = new HashMap<>();

    void seed(String sku, int count) {
        onHand.put(sku, count);
    }

    @Override
    public int available(String sku) {
        return onHand.getOrDefault(sku, 0);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available(sku);
        if (quantity <= 0 || quantity > current) {
            return false;
        }
        onHand.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        onHand.merge(sku, quantity, Integer::sum);
    }
}
~~~

Dùng fake trong một unit test:

~~~java
InMemoryInventory inventory = new InMemoryInventory();
inventory.seed("SKU-BOOK", 5);

ReservationPublisher publisher =
    mock(ReservationPublisher.class);

ReservationService service =
    new ReservationService(inventory, publisher);

Reservation reservation = service.reserveAndPublish(
    new ReservationRequest("ORD-1", "SKU-BOOK", 2)
);

assertEquals(3, inventory.available("SKU-BOOK"));
verify(publisher).publish(reservation);
~~~

**Lợi ích:** fake tự định nghĩa các thao tác nhất quán; test không cần đăng ký nhiều `when/doAnswer`. **Giới hạn:** fake vẫn không chứng minh transaction, đồng thời, khóa tồn kho hay database thật hoạt động đúng.

| Tiêu chí | Mock với `thenAnswer/doAnswer` | Fake `InMemoryInventory` |
| --- | --- | --- |
| Một kịch bản nhỏ, cần tùy biến nhanh | Rất phù hợp | Có thể dư công tạo class |
| Nhiều phương thức chia sẻ trạng thái lâu dài | Dễ phình callback | Thường rõ hơn |
| Muốn `verify(...)` từng lời gọi trên dependency | Tự nhiên với mock | Fake không ghi interaction mặc định |
| Muốn assert trạng thái sau nhiều lệnh | Có thể đọc `Map` của test | Có API quan sát trạng thái rõ hơn |
| Muốn phản ứng lỗi bất thường theo tham số | `thenAnswer/doAnswer` thuận tiện | Có thể cần cấu hình fake |
| Kiểm thử I/O thực, transaction, broker | Không | Cũng không; cần integration test |

Không có loại test double nào luôn tốt nhất. Hãy chọn cái tạo ra **kịch bản ngắn và rõ ràng nhất** để chứng minh hành vi.

## 12. Kiểm tra tác dụng phụ: state assertion và verify bổ sung cho nhau

Giả sử sau khi giữ hàng, test assert:

~~~java
assertEquals(3, onHand.get("SKU-BOOK").intValue());
~~~

Điều này cho biết **callback test đã cập nhật map**. Nó không tự chứng minh rằng service gửi chính xác SKU, quantity hay message ID nếu callback quá rộng hoặc sai.

Ngược lại:

~~~java
verify(inventory).reserve("SKU-BOOK", 2);
~~~

chứng minh lời gọi đã xảy ra với tham số đó, nhưng không cho biết callback đã giảm kho đúng 2.

Khi **cả hai thuộc hợp đồng kịch bản** — lệnh gửi đúng và trạng thái giả phản ánh được lệnh — kết hợp là hợp lý. Nếu test chỉ quan tâm rằng service đã yêu cầu đúng số lượng, một `verify` với stubbing đơn giản có thể đã đủ.

### Dùng ArgumentCaptor hay danh sách Answer?

Khi `publisher.publish(Reservation)` là phương thức void, có hai lựa chọn:

~~~java
// Lựa chọn A: captor sau Act.
ArgumentCaptor<Reservation> cap =
    ArgumentCaptor.forClass(Reservation.class);
verify(publisher).publish(cap.capture());
assertEquals("SKU-BOOK", cap.getValue().sku());
~~~

~~~java
// Lựa chọn B: doAnswer trước Act, ghi vào list.
List<Reservation> outgoing = new ArrayList<>();
doAnswer(inv -> {
    outgoing.add(inv.getArgument(0, Reservation.class));
    return null;
}).when(publisher).publish(any(Reservation.class));
~~~

Nếu chỉ cần kiểm tra payload **sau một lời gọi**, A thường ngắn hơn. Nếu chính danh sách `outgoing` trở thành nguồn trạng thái phục vụ bước tiếp theo trong một kịch bản nhiều tương tác, B có thể có giá trị.

Không cần thêm captor lẫn danh sách chỉ để khẳng định cùng một event đã được gửi một lần — đó là **oververification**.

## 13. Biến mutable, snapshot và rủi ro tham chiếu

Một pitfall quan trọng: `thenAnswer` hay `doAnswer` thường thao tác với **chính đối tượng** được truyền vào. Nếu đó là DTO mutable, lưu reference vào list **không tạo snapshot** tại thời điểm gọi.

Ví dụ:

~~~java
final class MutableNotification {
    String status;

    MutableNotification(String status) {
        this.status = status;
    }
}

interface NotificationSink {
    void send(MutableNotification notification);
}
~~~

Trong một test:

~~~java
NotificationSink sink = mock(NotificationSink.class);
List<MutableNotification> sent = new ArrayList<>();

doAnswer(invocation -> {
    sent.add(
        invocation.getArgument(0, MutableNotification.class)
    );
    return null;
}).when(sink).send(any(MutableNotification.class));

MutableNotification notification =
    new MutableNotification("CREATED");

sink.send(notification);
notification.status = "UPDATED";

// Danh sách có cùng tham chiếu; status giờ là UPDATED.
assertSame(notification, sent.get(0));
assertEquals("UPDATED", sent.get(0).status);
~~~

Điều này **không chứng minh** rằng tại thời điểm `send(...)` status là `UPDATED`. Nó chứng minh reference lưu trong list **đã bị sửa sau đó**.

Nếu test cần kiểm tra trạng thái ngay tại invocation, tạo snapshot bất biến **trong callback**:

~~~java
List<String> statusesAtSend = new ArrayList<>();

doAnswer(invocation -> {
    MutableNotification item =
        invocation.getArgument(0, MutableNotification.class);
    statusesAtSend.add(item.status); // Snapshot String hiện tại.
    return null;
}).when(sink).send(any(MutableNotification.class));
~~~

Trong một test mới, sau khi thiết lập stubbing trên, gọi `sink.send(notification)` với status `CREATED` rồi đổi thành `UPDATED`. `statusesAtSend` vẫn chứa chuỗi `CREATED`. Hãy nhớ thiết lập mới thay thế/điều chỉnh stub cũ theo từng test; đừng xếp chồng nhiều cấu hình trên cùng mock rồi vô tình để stub sau ghi đè hành vi stub trước.

**Khuyến nghị:** ưu tiên `record`/value object bất biến và collection bất biến cho thông điệp được publish. `List.copyOf(...)` chỉ tạo list không thể chỉnh sửa; nó **không deep-copy** các phần tử mutable bên trong.

## 14. Không chia sẻ trạng thái giữa test và không mô phỏng concurrency bằng may rủi

### Mỗi test phải tự tạo một trạng thái riêng

Đúng:

~~~java
@Test
void oneScenario() {
    Map<String, Integer> stock =
        new HashMap<>(Map.of("SKU-BOOK", 5));
    // Cấu hình Answer trong chính test.
}
~~~

Cần tránh khi không có cơ chế reset:

~~~java
static final Map<String, Integer> STOCK =
    new HashMap<>(Map.of("SKU-BOOK", 5));
~~~

Nếu một test giảm map còn 3, test sau có thể khởi đầu ở 3 thay vì 5. Kết quả phụ thuộc **thứ tự chạy test**, dẫn tới flaky test. Tránh giữ danh sách published hoặc bộ đếm static trừ khi test suite quản lý vòng đời có chủ đích và hoàn toàn cô lập.

### Xử lý đa luồng cần cơ chế khác

`HashMap` và `ArrayList` dùng trong các ví dụ đều không an toàn cho ghi đồng thời. Trong test đồng bộ một luồng, chúng đơn giản và phù hợp. Nếu code dưới test dùng thread/async:

- Không suy ra thứ tự hoàn tất callback chỉ từ thứ tự gọi API.
- Dùng giao thức đồng bộ/test hooks có kiểm soát thay vì `Thread.sleep(...)`.
- Cân nhắc fake thread-safe hoặc integration test chuyên biệt cho race condition.
- Đừng coi việc thay bằng `ConcurrentHashMap` là đã mô phỏng đúng transaction/atomicity của kho thật.

Đặc biệt, thao tác `getOrDefault` rồi `put` không phải một phép cập nhật nguyên tử nếu nhiều thread cùng reserve. Hệ thống tồn kho thực cần ràng buộc đồng thời riêng; test này không chứng minh invariant dưới cạnh tranh.

## 15. Nên dùng gì khi muốn mô phỏng retry hoặc thay đổi theo lượt?

Tình huống "gọi lần đầu lỗi, lần hai thành công" có thể dùng **chuỗi stubbing** thay vì một Answer có bộ đếm:

~~~java
when(inventory.reserve("SKU-BOOK", 2))
    .thenReturn(false, true);
~~~

Nhưng **đặt stubbing đó không tự khiến service retry**. Với `ReservationService` trong bài, một lời gọi `reserveAndPublish(...)` chỉ gọi `reserve(...)` tối đa một lần. Nếu cổng trả false, service ném `ReservationConflictException`; nó **không tự gọi lần thứ hai**. Nếu thật sự cần retry, production code phải có quy tắc retry và test phải verify nó.

Khi phản hồi thay đổi theo **SKU và số lượng**, `thenAnswer` dựa vào `InvocationOnMock` phù hợp hơn chuỗi theo lượt. Khi phản hồi chỉ cần cố định cho một bộ đối số, `thenReturn` vẫn ngắn và rõ hơn.

| Yêu cầu | Nên ưu tiên |
| --- | --- |
| Một mã SKU luôn có 5 món trong test | `thenReturn(5)` |
| Một lời gọi lần đầu thất bại, sau đó thành công theo giao thức | `thenReturn(false, true)` |
| Tồn kho thay đổi khi reserve/release | `thenAnswer/doAnswer` hoặc fake |
| Publisher void cần ghi danh sách event | `doAnswer` |
| Publisher void chỉ cần thất bại cố định | `doThrow` |
| Kiểm tra đã gửi event gì | `ArgumentCaptor` hoặc literal `verify` |
| Kho giả cần nhiều hành vi và quy tắc | Fake tự chứa, được test riêng nếu cần |

Chỉ dùng bộ đếm như `AtomicInteger` trong Answer khi **số lần gọi chính là một phần của kịch bản**. Không ép test phụ thuộc số lượt truy vấn cache hoặc đọc trạng thái nếu thứ tự đó không quan trọng với nghiệp vụ.

## 16. Các nhánh biên: không đủ hàng, xung đột và dữ liệu sai

Không phải mọi test đều cần stateful Answer. Với nhánh cần một kết quả cố định, stub tối thiểu thường dễ bảo trì hơn.

### 16.1. Không đủ hàng: không được giữ hoặc phát event

~~~java
@Test
void insufficientStockDoesNotReserveOrPublish() {
    when(inventory.available("SKU-BOOK")).thenReturn(1);

    InsufficientStockException thrown = assertThrows(
        InsufficientStockException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-51", "SKU-BOOK", 2)
        )
    );

    assertEquals("Insufficient stock: SKU-BOOK", thrown.getMessage());

    verify(inventory).available("SKU-BOOK");
    verify(inventory, never()).reserve(anyString(), anyInt());
    verifyNoInteractions(publisher);
}
~~~

Ở test này, dùng `thenAnswer` để làm phức tạp hóa tồn kho là không cần thiết. Chúng ta chỉ cần ép `available` trả 1 rồi kiểm tra **không có tác dụng phụ bị cấm**.

### 16.2. Cổng từ chối giữ hàng dù phép đọc đủ

Mô phỏng race/conflict giữa `available` và `reserve`:

~~~java
@Test
void reserveConflictDoesNotPublish() {
    when(inventory.available("SKU-BOOK")).thenReturn(5);
    when(inventory.reserve("SKU-BOOK", 2)).thenReturn(false);

    assertThrows(
        ReservationConflictException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-52", "SKU-BOOK", 2)
        )
    );

    verify(inventory).reserve("SKU-BOOK", 2);
    verifyNoInteractions(publisher);
}
~~~

Đây là nhánh có ý nghĩa riêng: **đã đọc thấy đủ** không đồng nghĩa **giữ thành công**. Việc sử dụng `thenReturn(false)` giúp tái tạo chính xác tình huống mà không cần callback thay đổi state.

### 16.3. Yêu cầu không hợp lệ: không nên gọi phụ thuộc

~~~java
@Test
void invalidRequestSkipsAllDependencies() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-53", "SKU-BOOK", 0)
        )
    );

    verifyNoInteractions(inventory, publisher);
}
~~~

Không cần stubbing nào. Với `MockitoExtension` và strict stubbing, chuẩn bị một Answer không được dùng có thể bị cảnh báo là **unnecessary stubbing**. Hãy để mỗi test chỉ khai báo các hành vi mà nhánh đó cần.

## 17. Giới hạn của mô phỏng side effect: khi nào phải nâng mức test?

Các callback trên mang giá trị lớn ở cấp độ unit test: tạo điều kiện lỗi một cách xác định, kiểm tra service có yêu cầu update/release/publish đúng và quan sát trạng thái giả sau từng bước.

Nhưng chúng không chứng minh:

- DB thực sự cập nhật thành công hoặc rollback khi lỗi.
- Hai lượt giữ kho đồng thời không vượt quá số lượng tồn.
- Broker thực nhận event, không nhân bản event, và consumer xử lý theo thứ tự mong đợi.
- Lệnh release có thực sự bù trừ được một lời gọi reserve trước đó trên hệ thống khác.
- Idempotency key, transaction hay đối soát hoạt động đúng khi network bị gián đoạn.
- Một listener async hoàn tất side effect trước khi method trả về.

Với các yêu cầu này, cần **test tích hợp/contract/end-to-end** phù hợp và thiết kế độ tin cậy (ví dụ transaction, outbox, khóa/idempotency, retry có giới hạn, đối soát). Không nên dùng `verify(publisher).publish(...)` để tuyên bố message đã được delivered.

### Tách trách nhiệm test

- **Unit test `ReservationService`:** quyết định nhánh, dữ liệu gửi tới port, điều kiện yêu cầu hoàn tác.
- **Unit test `InMemoryInventory` nếu fake phức tạp:** bảo vệ quy tắc cập nhật trạng thái giả, tránh fake tự có bug.
- **Integration test InventoryPort adapter thật:** kiểm tra persistence/transaction/concurrency.
- **Integration test publisher adapter:** kiểm tra serialization, broker và error handling theo hợp đồng.

Chính sự phân tách giúp test vừa nhanh vừa đáng tin, không đẩy toàn bộ hệ thống vào một Mockito Answer khó bảo trì.

## 18. Các lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân có thể | Cách xử lý phù hợp |
| --- | --- | --- |
| Callback không chạy | Matcher không khớp, service dùng mock khác, nhánh chưa tới lời gọi | Kiểm tra invocation thực, constructor injection và điều kiện |
| `NullPointerException` trong `thenAnswer` | Map thiếu key nhưng code unbox null | Dùng `getOrDefault` hoặc dựng fixture đầy đủ |
| `InvalidUseOfMatchersException` | Trộn literal với `anyInt()` trong cùng lời gọi | Dùng `eq(...)` cho literal khi có matcher khác |
| Tồn kho sau test không đúng | Callback reserve/release cập nhật nhầm SKU/số lượng | Assert map, verify đúng đối số và giữ callback đơn giản |
| Test khác bị ảnh hưởng dù chạy độc lập | Shared mutable `static Map/List` không reset | Dựng state riêng mỗi test |
| Void method báo lỗi khi dùng `when(...)` | `when` không nhận lời gọi void | Dùng `doAnswer/doThrow` hoặc không stub |
| Captured event "thay đổi sau khi gửi" | Danh sách giữ cùng reference mutable | Chụp snapshot tại invocation hoặc dùng object bất biến |
| Test kiểm tra retry xanh dù code không retry | Chỉ stub chuỗi trả về, không assert số lần/logic thật | Kiểm tra hành vi retry thực sự diễn ra |
| Test khó hiểu vì nhiều Answer lồng nhau | Test double đang tái cài logic domain | Chuyển sang fake hoặc tách trách nhiệm test |
| Strict stubbing báo thừa | Callback không được dùng trên nhánh lỗi/validation | Bỏ stubbing không cần thiết, tránh lenient mặc định |
| Test đếm hai event nhưng thực tế chỉ một lời gọi | Nhầm số phần tử payload với số lần invoke | Dùng `verify(times(n))`/Captor đúng phạm vi |
| Test tưởng kho thật đã cập nhật | Map giả chỉ tồn tại trong test | Bổ sung integration test adapter thật |
| Test race condition chập chờn | HashMap callback không thread-safe, async chưa hoàn tất | Đồng bộ hóa đúng hoặc thiết kế test concurrency riêng |

### Kiểm tra một callback theo thứ tự ưu tiên

1. **Có invocation khớp không?** Xem tham số và matcher.
2. **Answer đang chạy tại thời điểm mong đợi chưa?** Nó chỉ chạy khi mock được gọi.
3. **Mock nhận đúng state container không?** Tránh dùng map cục bộ khác với map trong assertion.
4. **Phương thức trả giá trị hay void?** Chọn `thenAnswer` hoặc `doAnswer` đúng mục đích.
5. **Exception có bị service bắt không?** Assert kết quả đã xử lý nếu exception không thoát ra ngoài.
6. **Có dùng chung mutable object không?** Cẩn thận các reference sau lời gọi.
7. **Test có đang tái tạo business logic cần được kiểm thử không?** Nếu có, giảm callback hoặc chuyển sang fake/test thật.

## 19. Bài tập thực hành

**Bài A — Answer đọc trạng thái:** Tạo `Map<String,Integer>` có `"SKU-PEN" → 6`. Stub `inventory.available(anyString())` bằng `thenAnswer` trả số lượng đúng theo SKU; với SKU không tồn tại trả 0. Giải thích vì sao kết quả được đọc ở **thời điểm invocation**, không phải thời điểm khai báo.

**Bài B — Answer thay đổi trạng thái:** Stub `inventory.reserve(anyString(), anyInt())` để giảm tồn nếu số lượng dương và không vượt quá tồn hiện có. Từ 6, giữ 2 rồi giữ 3, dự đoán lượng còn lại. Khi giữ tiếp 2, callback trả gì?

**Bài C — void side effect:** Dùng `doAnswer` cho `publisher.publish(...)` để thu thập `Reservation` vào `List`. Viết assertion kiểm tra có đúng một thông điệp với mã `RSV-ORD-60`, SKU `SKU-PEN` và quantity 2. Vì sao không nên dùng `when(publisher.publish(...))`?

**Bài D — hoàn tác:** Bắt đầu tồn kho 4. Cấu hình reserve giảm 2, publisher `doThrow(PublishFailureException)`, release tăng 2 qua `doAnswer`. Assert số tồn cuối là 4, exception tới caller và có đúng một lời gọi release với SKU/số lượng mong đợi.

**Bài E — hai request:** Gọi `reserveAndPublish` hai lần trên cùng fake state, mỗi lần giữ 2 từ tồn ban đầu 5. Lần ba cũng muốn giữ 2. Kết quả nào xảy ra? Khi nào dùng `getAllValues()` hoặc danh sách outgoing để kiểm tra hai thông điệp?

**Bài F — dữ liệu mutable:** Một message mutable được truyền vào `publish` rồi bị đổi trạng thái. Nếu trong `doAnswer` bạn lưu **tham chiếu** vào list, giá trị nào sẽ được nhìn thấy sau mutation? Hãy sửa callback thành lưu bản sao bất biến hoặc snapshot field.

**Bài G — chọn test double:** Một cổng kho có `available/reserve/release/expire/renew/transfer` và nhiều quy tắc trạng thái phụ thuộc nhau. Vì sao một fake class có thể rõ ràng hơn sáu Answer riêng lẻ? Mức test nào bảo vệ triển khai DB thật?

**Bài H — kiểm tra matcher:** Viết stubbing cho `reserve("SKU-PEN", quantity)` mà quantity có thể thay đổi. Sửa đoạn sai `when(inventory.reserve("SKU-PEN", anyInt()))` theo quy tắc Mockito.

**Bài I — lỗi khi callback không chạy:** Test cấu hình `when(inventory.available(eq("SKU-PEN"))).thenAnswer(...)` nhưng service gọi `available("SKU-BOOK")`. Chẩn đoán vì sao Answer không được chạy và không tự động trả trạng thái SKU-PEN.

**Bài J — thiết kế kiểm thử:** Một đồng nghiệp muốn dùng `doAnswer` để mô phỏng transaction, broker retry, cache eviction, đồng bộ đa thread và serialization trong cùng một test service. Hãy đề xuất cách chia thành unit test mock/fake, unit test adapter và integration test phù hợp.

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | `getArgument(0, String.class)` rồi `map.getOrDefault(sku, 0)`, đọc mỗi invocation |
| B | 6 → 4 → 1; giữ thêm 2 trả `false` và giữ nguyên 1 |
| C | `doAnswer(...return null).when(publisher).publish(...)`; list có đúng `Reservation` mong đợi |
| D | Fake state 4 → 2 → 4; `verify(inventory).release("SKU-PEN", 2)` và `assertThrows` |
| E | Hai lần đầu thành công, lần ba ném `InsufficientStockException`; kiểm tra số event/lời gọi theo hợp đồng |
| F | Reference có thể phản ánh trạng thái mới; snapshot ở thời điểm callback chạy |
| G | Fake đóng gói hành vi nhất quán và tránh callback phình to; DB cần integration test |
| H | `when(inventory.reserve(eq("SKU-PEN"), anyInt()))` |
| I | `eq("SKU-PEN")` không khớp SKU-BOOK, nên mock áp dụng default/strict-stubbing behavior |
| J | Unit test service chỉ điều phối; fake test quy tắc nhỏ; adapter/broker/transaction cần test tầng phù hợp |

## 20. Checklist trước khi chốt test

- [ ] Tôi đã xác định **trạng thái nào thuộc test double**, không nhầm với dữ liệu production thật.
- [ ] `thenAnswer` chỉ dùng khi phản hồi phải tính **tại thời điểm invocation**.
- [ ] `doAnswer` dùng khi cần tạo side effect giả ở phương thức void.
- [ ] Tôi dùng `thenReturn/doThrow` khi chỉ cần phản hồi/lỗi cố định.
- [ ] Callback đọc đúng vị trí/kiểu tham số qua `InvocationOnMock`.
- [ ] Matcher đủ chặt để không che sai mã SKU hoặc số lượng.
- [ ] State container là cục bộ cho từng test, không rò rỉ qua test khác.
- [ ] Có assertion trên kết quả service và trạng thái giả khi cả hai thuộc mục tiêu.
- [ ] Có verification tương tác quan trọng nếu cần bảo vệ đúng ranh giới.
- [ ] Không lặp kiểm tra cùng một payload bằng cả captor và list vô cớ.
- [ ] Với object mutable, tôi biết Answer/captor không tự snapshot dữ liệu.
- [ ] Nhánh lỗi có kiểm tra **tác dụng phụ không được phép** và thao tác hoàn tác có chủ đích.
- [ ] Không coi lời gọi release/publish trên mock là bằng chứng bù trừ/delivery thực tế.
- [ ] Không dùng trạng thái map thuần để giả định cập nhật đồng thời an toàn.
- [ ] Khi Answer bắt đầu tái tạo nhiều logic domain, tôi cân nhắc fake hoặc implementation thật.
- [ ] Test không bị phụ thuộc số lượt truy vấn hoặc thứ tự helper nếu đó không phải hợp đồng.
- [ ] Tôi biết yêu cầu nào phải được xác minh bằng integration test.

### Tài liệu tham khảo

- [Mockito — API `Answer`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/Answer.html)
- [Mockito — API `InvocationOnMock`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/invocation/InvocationOnMock.html)
- [Mockito — `when`, `thenAnswer`, `doAnswer`, `doThrow` và `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — `ArgumentMatchers`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** **Answer tùy biến** giúp một mock trả phản hồi hoặc tạo side effect giả dựa trên **tham số và trạng thái tại thời điểm lời gọi**. Dùng `thenAnswer` cho giá trị tính động và `doAnswer` cho hành động `void`; đặt trạng thái trong phạm vi test, assert kết quả và tương tác quan trọng, đồng thời kiểm tra nhánh thất bại/hoàn tác. Khi mô phỏng bắt đầu phức tạp hơn hành vi đang kiểm thử, hãy chọn fake hoặc kiểm thử implementation thật. Mockito giúp kiểm tra cách service điều phối phụ thuộc, chứ không thay thế thử nghiệm transaction và I/O thật.
