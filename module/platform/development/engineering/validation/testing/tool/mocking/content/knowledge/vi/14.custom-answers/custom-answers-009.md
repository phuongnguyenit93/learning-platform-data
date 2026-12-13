# Khi nào nên thay `Answer` phức tạp bằng fake

> **Answer tùy biến — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito cho phép dùng `thenAnswer(...)` và `doAnswer(...)` để mock trả dữ liệu hoặc thực hiện phản hồi động dựa trên các tham số của lời gọi. Cách này rất hữu ích cho unit test Java, nhưng khi callback bắt đầu chứa `Map` lưu trạng thái, nhiều nhánh điều kiện, quy tắc cập nhật và logic phối hợp giữa nhiều phương thức, phần stubbing có thể biến thành **một hệ thống giả thu nhỏ** nằm ngay trong test. Bài này giúp quyết định **khi nào nên giữ một `Answer` đơn giản, khi nào nên chuyển sang fake có triển khai rõ ràng**, và cách kết hợp fake với mock, matcher, `verify` và `ArgumentCaptor` để kiểm tra hành vi vừa đủ mà không làm test dễ vỡ khi refactor.

## 1. Phân biệt bài toán trước khi chọn công cụ

Trong kiểm thử, ta thay phụ thuộc của **SUT (System Under Test)** bằng một *test double* để không cần kết nối hệ thống thật. Những khái niệm thường gặp:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Stub** | Cung cấp phản hồi đã định trước, để điều khiển đường đi của SUT. | `when(prices.priceOf("BOOK")).thenReturn(...)`. |
| **Mock** | Cho phép xác nhận tương tác ở một ranh giới cần thiết. | `verify(events).reserved(...)`. |
| **Fake** | Là một triển khai đơn giản nhưng có hoạt động thực của interface, thường lưu trạng thái trong bộ nhớ. | `InMemoryInventoryStore` dùng `Map`. |
| **Spy** | Bọc một đối tượng thật, mặc định có thể chạy phương thức thật và theo dõi lời gọi. | `spy(new ArrayList<>())`. |
| **Answer** | Là **cách xác định phản hồi cho một stubbing của Mockito**, không tự nó là một loại test double độc lập. | `thenAnswer(inv -> ...)`. |

Một đối tượng tạo bằng `Mockito.mock(...)` có thể vừa đóng vai trò stub khi trả dữ liệu, vừa đóng vai trò mock theo nghĩa kiểm tra tương tác. Nếu sử dụng nhiều `Answer` để mô phỏng toàn bộ repository trong bộ nhớ, xét về **vai trò kiểm thử**, bạn đang xây dựng hành vi *fake-like* bên trong một mock Mockito. Khi hành vi đó trở nên lớn, chuyển thành **lớp fake tường minh** thường dễ hiểu và bảo trì hơn.

**Không có quy tắc “Answer luôn xấu, fake luôn tốt”.** Lựa chọn phù hợp phụ thuộc vào loại hành vi cần giả lập, mức độ trạng thái, số phương thức tương tác và yêu cầu của test.

## 2. `Answer` giải quyết vấn đề gì?

Mockito chọn một stubbing khi lời gọi mock và đối số khớp, rồi dùng phản hồi của stub đó. Với giá trị cố định, `thenReturn(...)` là đủ:

```java
when(prices.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

Khi phản hồi phụ thuộc **tham số của chính lời gọi**, `thenAnswer` cho phép đọc đối số tại runtime:

```java
when(prices.priceOf(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return sku.startsWith("PROMO-")
                    ? new BigDecimal("80.00")
                    : new BigDecimal("100.00");
        });
```

Trong đoạn trên:

1. `anyString()` là **argument matcher** để chọn lời gọi có tham số `String` không `null`.
2. `Answer` đọc SKU từ `InvocationOnMock` khi mock được gọi.
3. Callback trả `BigDecimal` thích hợp cho phương thức `priceOf(String)`.
4. SUT nhận giá và tiếp tục tính toán như khi làm việc với một phụ thuộc thật.

Đây là một `Answer` **ngắn, không lưu trạng thái, không có tác dụng phụ và rất dễ dự đoán**. Chưa có lý do rõ ràng để tạo một lớp fake riêng chỉ nhằm thay thế nó.

### `thenAnswer` và `doAnswer`

| API | Dùng khi | Ví dụ |
| --- | --- | --- |
| `when(mock.method(...)).thenReturn(value)` | Phản hồi cố định. | Đơn giá `125.00` cho SKU `BOOK`. |
| `when(mock.method(...)).thenAnswer(inv -> ...)` | Phản hồi của phương thức **có giá trị trả về** phải dựa vào invocation. | Tra giá theo tiền tố SKU. |
| `doAnswer(inv -> ...).when(mock).voidMethod(...)` | Mô phỏng phản hồi của phương thức `void`. | Gọi callback hoặc cập nhật dữ liệu test. |
| `doThrow(...).when(mock).voidMethod(...)` | Phương thức `void` cần mô phỏng lỗi cố định. | Cổng gửi sự kiện thất bại. |
| `doReturn(value).when(spy).method(...)` | Muốn tránh gọi phương thức thật trên spy trong lúc stub. | Cô lập một lời gọi cũ có tác dụng phụ. |

Với phương thức `void`, callback của `doAnswer` thường `return null` sau khi thực hiện phần phản hồi cần thiết. Một mock `void` chưa stub vốn mặc định không thực hiện tác dụng phụ thật; không cần `doNothing` cho mọi trường hợp.

## 3. Dấu hiệu `Answer` đang trở thành một fake ẩn

Ví dụ ta kiểm thử dịch vụ giữ hàng. Phụ thuộc có hai phương thức:

```java
interface InventoryStore {
    OptionalInt available(String sku);
    void setAvailable(String sku, int remaining);
}
```

Một cách dựng test bằng mock là:

```java
InventoryStore store = mock(InventoryStore.class);
Map<String, Integer> stock = new HashMap<>(Map.of("BOOK", 5));

when(store.available(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            Integer remaining = stock.get(sku);
            return remaining == null
                    ? OptionalInt.empty()
                    : OptionalInt.of(remaining);
        });

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    int remaining = invocation.getArgument(1, Integer.class);
    stock.put(sku, remaining);
    return null;
}).when(store).setAvailable(anyString(), anyInt());
```

Snippet này cần `java.util.Map`, `java.util.HashMap`, `java.util.OptionalInt` và các static import Mockito thích hợp (`mock`, `when`, `doAnswer`, `anyString`, `anyInt`). Nó **có thể hợp lệ về kỹ thuật**, nhưng test giờ phải hiểu:

- Một `Map` lưu state ngoài mock.
- Một `thenAnswer` tra state.
- Một `doAnswer` ghi state.
- Quan hệ giữa hai stubbing để mô phỏng một kho dữ liệu.
- Điều xảy ra nếu SUT gọi một method không có stub hoặc gửi tham số khác matcher.

Khi thêm `delete`, `findAll`, rollback, error injection và dữ liệu mặc định, số callback và điều kiện có thể tăng nhanh. **Phần Arrange không còn là vài dòng chuẩn bị; nó đã trở thành một cách triển khai `InventoryStore`.**

### Năm dấu hiệu nên cân nhắc tách fake

1. **Phản hồi phụ thuộc lịch sử nhiều lần gọi**: đọc lần sau phải thấy dữ liệu từ lần ghi trước, không chỉ phụ thuộc đối số hiện tại.
2. **Nhiều method chia sẻ state**: `save`, `find`, `delete` cần cùng nhìn một `Map` hoặc danh sách.
3. **Nhiều test lặp lại cùng một bộ `Answer`** và đều phải sửa khi thay đổi cấu trúc dữ liệu test.
4. **Setup khó đọc hơn hành vi SUT**: người đọc mất nhiều thời gian hiểu callback hơn hiểu điều test đang chứng minh.
5. **Cần quan sát trạng thái cuối**: kiểm tra `available("BOOK") == 3` có ý nghĩa hơn việc verify từng lần gọi `setAvailable(...)`.

Đây là **dấu hiệu thiết kế**, không phải luật về số dòng. Một `Answer` 15 dòng rất đơn giản có thể ổn; một `Answer` 5 dòng âm thầm chia sẻ state global vẫn có thể nguy hiểm.

## 4. Hướng thay thế: một fake có trách nhiệm hẹp

Thay vì mô phỏng repository bằng nhiều stubbing, tạo một lớp nhỏ triển khai đúng interface:

```java
final class InMemoryInventoryStore implements InventoryStore {
    private final Map<String, Integer> balances;

    InMemoryInventoryStore(Map<String, Integer> initialStock) {
        this.balances = new HashMap<>(initialStock);
    }

    @Override
    public OptionalInt available(String sku) {
        Integer remaining = balances.get(sku);
        return remaining == null
                ? OptionalInt.empty()
                : OptionalInt.of(remaining);
    }

    @Override
    public void setAvailable(String sku, int remaining) {
        balances.put(sku, remaining);
    }
}
```

Ý nghĩa của fake này **không phải tái hiện mọi thứ mà database thật làm**. Nó chỉ mô phỏng **hợp đồng tối thiểu của cổng lưu trữ**: đọc số lượng khả dụng và ghi số lượng mới vào vùng nhớ test.

Ưu điểm:

- Logic `Map` nằm **một chỗ**, tách khỏi phần Arrange–Act–Assert của test.
- Khi SUT cập nhật tồn kho, test có thể đọc lại trạng thái fake bằng API của interface.
- Không cần `when(...)` cho mọi tổ hợp SKU; dữ liệu được tạo bằng một `Map` đầu vào.
- Một fake có thể phục vụ nhiều test, nhưng **mỗi test nên tạo một instance riêng** để không rò state.
- Khi thêm một thao tác lưu trữ hợp lệ, lớp fake có một vị trí rõ ràng để cập nhật, thay vì chồng thêm stubbing vào nhiều test.

**Giới hạn:** nếu fake phải tái hiện locking, transaction isolation, constraint hoặc ngữ nghĩa truy vấn SQL phức tạp, `HashMap` không bảo đảm giống database thật. Fake là công cụ cho unit test; những đặc tính quan trọng của database cần được xác nhận thêm bằng integration test hoặc contract test.

## 5. Ví dụ hoàn chỉnh JUnit 5: SUT thật + fake lưu trữ + mock hiệu ứng

Ví dụ Java 17+ sau dùng:

- `ReservationService`: **SUT thật**, chịu trách nhiệm xác thực, tính số lượng còn lại và phát sự kiện sau khi lưu.
- `InventoryStore`: fake trong bộ nhớ, chỉ chịu trách nhiệm lưu và đọc số lượng.
- `ReservationEvents`: Mockito mock, để kiểm tra hiệu ứng gửi sự kiện có diễn ra đúng không.

Đặc biệt, fake **không quyết định** “có được giữ hàng hay không”, vì đó là logic nghiệp vụ của `ReservationService`. Tránh đặt cùng một quy tắc kiểm tra thiếu hàng vào cả fake lẫn SUT.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.HashMap;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    interface InventoryStore {
        OptionalInt available(String sku);
        void setAvailable(String sku, int remaining);
    }

    interface ReservationEvents {
        void reserved(String orderId, String sku, int quantity);
    }

    record ReservationReceipt(
            String orderId, String sku, int remaining) { }

    static final class ReservationService {
        private final InventoryStore inventory;
        private final ReservationEvents events;

        ReservationService(InventoryStore inventory,
                           ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        ReservationReceipt reserve(
                String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid reservation");
            }

            OptionalInt current = inventory.available(sku);
            if (current.isEmpty()) {
                throw new IllegalArgumentException("unknown SKU");
            }
            if (current.getAsInt() < quantity) {
                throw new IllegalStateException("insufficient stock");
            }

            int remaining = current.getAsInt() - quantity;
            inventory.setAvailable(sku, remaining);
            events.reserved(orderId, sku, quantity);

            return new ReservationReceipt(orderId, sku, remaining);
        }
    }

    static final class InMemoryInventoryStore implements InventoryStore {
        private final Map<String, Integer> stock;

        InMemoryInventoryStore(Map<String, Integer> initialStock) {
            // Sao chép đầu vào: test không thể sửa fake từ map gốc.
            stock = new HashMap<>(initialStock);
        }

        @Override
        public OptionalInt available(String sku) {
            Integer quantity = stock.get(sku);
            return quantity == null
                    ? OptionalInt.empty()
                    : OptionalInt.of(quantity);
        }

        @Override
        public void setAvailable(String sku, int remaining) {
            stock.put(sku, remaining);
        }
    }

    @Mock ReservationEvents events;

    private InMemoryInventoryStore inventory;
    private ReservationService sut;

    @BeforeEach
    void setUp() {
        // Mỗi test bắt đầu với một fake có state riêng.
        inventory = new InMemoryInventoryStore(
                Map.of("BOOK", 5, "PEN", 3));
        sut = new ReservationService(inventory, events);
    }

    @Test
    void giu_hai_cuon_sach_thanh_cong() {
        // Act.
        ReservationReceipt receipt =
                sut.reserve("ORD-71", "BOOK", 2);

        // Assert đầu ra và trạng thái nghiệp vụ trước.
        assertEquals("ORD-71", receipt.orderId());
        assertEquals("BOOK", receipt.sku());
        assertEquals(3, receipt.remaining());
        assertEquals(3, inventory.available("BOOK").orElseThrow());

        // Verify một hiệu ứng qua cổng sự kiện.
        verify(events).reserved("ORD-71", "BOOK", 2);
    }

    @Test
    void thieu_hang_khong_duoc_ghi_giam_hay_phat_su_kien() {
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.reserve("ORD-72", "BOOK", 9)
        );

        assertEquals("insufficient stock", error.getMessage());
        assertEquals(5, inventory.available("BOOK").orElseThrow());
        verifyNoInteractions(events);
    }

    @Test
    void sku_khong_ton_tai_khong_tao_ban_ghi_moi() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.reserve("ORD-73", "MISSING", 1)
        );

        assertEquals("unknown SKU", error.getMessage());
        assertEquals(false, inventory.available("MISSING").isPresent());
        verifyNoInteractions(events);
    }

    @Test
    void hai_lan_giu_hang_doc_duoc_state_da_cap_nhat() {
        ReservationReceipt first =
                sut.reserve("ORD-74", "BOOK", 2);
        ReservationReceipt second =
                sut.reserve("ORD-75", "BOOK", 2);

        assertEquals(3, first.remaining());
        assertEquals(1, second.remaining());
        assertEquals(1, inventory.available("BOOK").orElseThrow());

        // Số lần phát sự kiện có ý nghĩa khi SUT xử lý hai đơn.
        verify(events, times(1)).reserved("ORD-74", "BOOK", 2);
        verify(events, times(1)).reserved("ORD-75", "BOOK", 2);
    }
}
```

Trong test này, `@Mock` và `MockitoExtension` quản lý mock `events` theo từng lần chạy, còn fake `inventory` được tạo mới ở `@BeforeEach`. Không cần bất kỳ `when(...).thenAnswer(...)` hay `doAnswer(...)` nào để làm cho repository hoạt động; logic đọc/ghi thuộc về fake, logic giữ hàng thuộc SUT.

### Vì sao vẫn sử dụng Mockito mock cho `ReservationEvents`?

Vì kiểm tra sự kiện là một **tương tác qua ranh giới có hiệu ứng bên ngoài**: đơn được giữ thành công thì phát sự kiện; đơn không hợp lệ thì không phát sự kiện. Với interface `void`, mock chưa stub mặc định không chạy tác dụng phụ, nhưng vẫn ghi nhận invocation cho `verify` hoặc `verifyNoInteractions`.

Nếu thay luôn `ReservationEvents` bằng một fake chứa danh sách sự kiện, test cũng có thể assert danh sách đó. Tuy nhiên, khi chỉ cần kiểm tra một lời gọi đơn giản với đối số cụ thể, mock + `verify` thường ngắn hơn. **Chọn kết hợp các test double theo trách nhiệm của từng phụ thuộc**, không ép tất cả dùng chung một kỹ thuật.

## 6. Trước và sau khi tách fake: test thay đổi thế nào?

Với `Answer` lưu state, Arrange có thể trải qua nhiều bước:

```text
Tạo mock InventoryStore
  → Tạo Map ngoài mock
  → Stub available() bằng thenAnswer đọc Map
  → Stub setAvailable() bằng doAnswer ghi Map
  → Khởi tạo SUT
  → Chạy SUT
  → Assert Map / verify event
```

Với fake:

```text
Tạo InMemoryInventoryStore(Map.of(...))
  → Khởi tạo SUT
  → Chạy SUT
  → Assert kết quả + trạng thái fake
  → Verify event quan trọng
```

```mermaid
flowchart TD
    A{Phụ thuộc cần giả lập gì?}
    A -->|Một phản hồi cố định| B[thenReturn]
    A -->|Phản hồi ngắn theo đối số| C[thenAnswer]
    A -->|Callback / lỗi void ngắn| D[doAnswer hoặc doThrow]
    A -->|Đọc ghi state qua nhiều phương thức| E[Fake tường minh]
    E --> F[Test assert state của fake]
    B --> G[Test gọi SUT thật]
    C --> G
    D --> G
    F --> G
    G --> H[Chỉ verify hiệu ứng nghiệp vụ cần thiết]
```

Sự thay đổi quan trọng không chỉ là ít dòng setup hơn. **Mô hình suy nghĩ trở nên rõ ràng**: fake đại diện cho một vùng lưu trữ có state, còn test miêu tả hành vi nghiệp vụ mong đợi.

## 7. Khi nào nên **giữ** `Answer`?

Chuyển hết mọi `Answer` thành fake là một hình thức trừu tượng hóa quá mức. Các tình huống sau thường hợp lý để giữ callback:

### 7.1. Phản hồi đơn giản là hàm của đối số

```java
when(calculator.square(anyInt()))
        .thenAnswer(invocation -> {
            int n = invocation.getArgument(0, Integer.class);
            return n * n;
        });
```

Nếu callback đủ ngắn, thuần và chính xác theo hợp đồng của phụ thuộc, việc tạo `FakeSquareCalculator` chỉ để trả một giá trị có thể làm bài test dài hơn. Tuy nhiên, nếu **SUT đang kiểm thử đúng phép tính bình phương**, đừng dùng callback sao chép thuật toán đó để làm expected result: test có thể không phát hiện lỗi chung. `Answer` ở đây là phương thức của **phụ thuộc**, không phải của logic cần kiểm thử.

### 7.2. Mô phỏng callback đồng bộ ngắn gọn

Giả sử một API thử gửi lệnh và gọi callback khi nhận ACK:

```java
interface AckClient {
    void send(String id, java.util.function.Consumer<String> callback);
}

AckClient client = mock(AckClient.class);

doAnswer(invocation -> {
    java.util.function.Consumer<String> callback =
            invocation.getArgument(1);
    callback.accept("ACK");
    return null;
}).when(client).send(eq("ORD-71"), any());
```

Ví dụ cần các static import `Mockito.mock`, `Mockito.doAnswer`, `ArgumentMatchers.eq` và `ArgumentMatchers.any`. Callback chỉ mô phỏng **một phản hồi ACK đồng bộ** và không duy trì state phức tạp, nên `doAnswer` rất phù hợp.

Đây không phải mô phỏng chính xác hệ thống async thật; nếu production callback từ thread khác, test cần kiểm tra thêm giao thức bất đồng bộ và thời điểm hoàn thành. Tránh `Thread.sleep(...)` để đoán kết quả.

### 7.3. Mô phỏng một lỗi có điều kiện

```java
doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    if (recipient.endsWith("@blocked.example")) {
        throw new IllegalStateException("recipient blocked");
    }
    return null;
}).when(notifications).send(anyString());
```

Nếu test cần một failure mode nhỏ dựa vào tham số, `doAnswer` tránh việc xây cả fake email service. Nếu lỗi là cố định cho một trường hợp cụ thể, `doThrow(...)` còn đơn giản hơn.

### 7.4. Mô tả một chuỗi phản hồi ngắn, không phải hệ thống lưu trữ

```java
when(statusClient.poll("job-1"))
        .thenReturn("PENDING", "RUNNING", "DONE");
```

Khi sự thay đổi theo số lần gọi là yêu cầu retry/polling, consecutive stubbing thậm chí **không cần `Answer`**. Nếu một state machine thực sự phức tạp và tái sử dụng nhiều nơi, fake có thể hợp lý hơn.

### 7.5. Phản hồi động một lần dùng, không lặp ở test khác

Nếu một `Answer` ngắn chỉ phục vụ một test và ý định rõ ràng, tách lớp riêng có thể tạo thêm nơi phải đọc. Không nên refactor chỉ dựa vào số callback xuất hiện trong file test.

## 8. Một `Answer` có state có phải luôn sai không?

Không. Trạng thái nhỏ gắn với **một tương tác duy nhất** vẫn có thể là lựa chọn hợp lý. Ví dụ cần ghi dữ liệu snapshot khi mock nhận một request mutable:

```java
List<String> capturedOrderIds = new ArrayList<>();

doAnswer(invocation -> {
    MutableRequest request =
            invocation.getArgument(0, MutableRequest.class);
    capturedOrderIds.add(request.orderId());
    return null;
}).when(gateway).send(any(MutableRequest.class));
```

Danh sách được khởi tạo **local trong test**; `MutableRequest` và `gateway` là kiểu phụ thuộc ứng dụng minh họa. Nếu SUT có thể sửa request sau khi gửi, `ArgumentCaptor` chỉ giữ tham chiếu đến object, không tạo snapshot bất biến; `doAnswer` có thể lấy ngay field cần quan sát tại thời điểm invocation. Đó là một tình huống dùng `Answer` có chủ đích.

Tuy nhiên, nếu callback phải hỗ trợ cả `send`, `cancel`, `query`, giữ nhiều danh sách và kiểm tra transition, đã đến lúc cân nhắc fake chuyên dụng có trạng thái rõ ràng.

**Ranh giới quan trọng:** trạng thái của một `Answer` để quan sát **một hiệu ứng nhỏ** khác với trạng thái phải mô phỏng **toàn bộ hành vi của một phụ thuộc**.

## 9. Đừng chuyển logic nghiệp vụ vào fake

Một lỗi ngược chiều xảy ra khi tách `Answer` phức tạp thành fake rồi nhét luôn nghiệp vụ vào fake:

```java
// Anti-pattern: fake lưu trữ tự quyết định được giữ hàng hay không.
@Override
public void setAvailable(String sku, int remaining) {
    if (remaining < 0) {
        throw new IllegalStateException("insufficient stock");
    }
    stock.put(sku, remaining);
}
```

Nếu yêu cầu cần kiểm thử là “**ReservationService phải ngăn giữ quá số lượng khả dụng**”, thì giả lập fake tự ném lỗi khi số lượng âm có thể vô tình che việc SUT thiếu validation.

Trong ví dụ ở mục 5, fake `setAvailable` chỉ ghi vào `Map`. **SUT** kiểm tra `current.getAsInt() < quantity` trước khi ghi. Test `thieu_hang_khong_duoc_ghi_giam_hay_phat_su_kien` sẽ bắt được hành vi sai bằng assertion số lượng còn nguyên và verification không phát sự kiện.

Khi thiết kế fake, hãy phân biệt:

- **Hợp đồng hạ tầng mà fake cần mô phỏng:** đọc, ghi, tìm theo khóa; xử lý không tìm thấy theo quy ước interface.
- **Quy tắc nghiệp vụ thuộc SUT:** đặt hàng tối thiểu, tính tổng, điều kiện thanh toán, trạng thái chuyển tiếp.
- **Ngữ nghĩa phức tạp của hạ tầng thật:** transaction isolation, concurrency, constraint database, timeout mạng; nên được kiểm chứng thêm ở tầng integration/contract phù hợp.

Fake càng cố sao chép toàn bộ hệ thống thật, càng dễ trở thành một hệ thống thứ hai cần được bảo trì mà vẫn không bảo đảm hành vi giống thực tế.

## 10. Kết hợp fake và mock: assert trạng thái trước, verify hiệu ứng sau

Một cách viết test kháng refactor là **dựa trên kết quả và trạng thái quan sát được**. Ví dụ sau khi giữ hàng thành công:

```java
ReservationReceipt receipt =
        sut.reserve("ORD-71", "BOOK", 2);

assertEquals(3, receipt.remaining());
assertEquals(3, inventory.available("BOOK").orElseThrow());

verify(events).reserved("ORD-71", "BOOK", 2);
```

Ta không cần thêm:

```java
// Thường không cần nếu thay đổi cách lưu trữ vẫn đúng:
verify(inventoryMock).available("BOOK");
verify(inventoryMock).setAvailable("BOOK", 3);
verifyNoMoreInteractions(inventoryMock);
```

Những dòng trên là ví dụ **thiết kế khác dùng Mockito mock** cho repository, không phải code có thể áp dụng trực tiếp trên fake `inventory` ở ví dụ chính. Chúng khóa vào số lần/phương thức truy xuất, dễ gãy khi SUT hợp lệ thay cache, batching hay cách lưu dữ liệu.

Lưu ý cũng có ngoại lệ: nếu **số lần gọi tới một hệ thống bị tính phí** hoặc **không được ghi nếu đầu vào sai** là yêu cầu thực sự, verification những hiệu ứng đó vẫn có giá trị. Lựa chọn không nằm ở “mock hay fake” một cách máy móc, mà ở **điều hợp đồng cần bảo vệ**.

### Khi cần đọc request gửi sang cổng thanh toán

Nếu một cổng nhận DTO và test cần xem nhiều field:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(payment).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-71", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

Đây là biến thể interface `PaymentPort.charge(PaymentRequest)`, khác cổng `ReservationEvents` ở mục 5. `ArgumentCaptor` dùng để **thu đối số ở bước verification**, không phải công cụ thay thế fake lưu trữ. Với một điều kiện ngắn, `argThat(...)` có thể gọn hơn.

## 11. Error injection: lúc nào mock hữu ích hơn fake?

Fake in-memory trong mục 5 chỉ mô phỏng **lưu trữ bình thường**. Nếu muốn kiểm tra hệ thống xử lý lỗi I/O xảy ra khi cập nhật tồn kho, có thể dùng Mockito mock với một stub ném lỗi:

```java
InventoryStore store = mock(InventoryStore.class);
ReservationEvents events = mock(ReservationEvents.class);
ReservationService sut = new ReservationService(store, events);

when(store.available("BOOK")).thenReturn(OptionalInt.of(5));

doThrow(new IllegalStateException("storage unavailable"))
        .when(store).setAvailable("BOOK", 3);

IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> sut.reserve("ORD-76", "BOOK", 2)
);

assertEquals("storage unavailable", error.getMessage());
verifyNoInteractions(events);
```

Ví dụ này minh họa **một test độc lập** tạo SUT mới và mock riêng, cần import `Mockito.mock`, `Mockito.when`, `Mockito.doThrow`, `Mockito.verifyNoInteractions` và JUnit assertions. Nó cho thấy **không nên ép fake hỗ trợ mọi loại lỗi hạ tầng** chỉ để tránh mock.

Một nguyên tắc thực dụng:

- **Fake** kiểm tra những luồng mà trạng thái đọc/ghi đơn giản là quan trọng.
- **Mockito mock + `thenReturn`/`doThrow`** kiểm tra các trường hợp lỗi cụ thể.
- **`Answer` ngắn** kiểm tra phản hồi động hoặc callback khó biểu diễn bằng hằng số.
- **Integration test** kiểm chứng việc triển khai thật tuân thủ giao thức hạ tầng.

Những kỹ thuật này **bổ sung** cho nhau. Một test suite tốt không cần “chọn một và bỏ hết các kỹ thuật còn lại”.

## 12. Chi phí và giới hạn của fake

Chuyển sang fake có lợi khi giảm sự rối rắm ở nhiều test, nhưng cũng có chi phí:

| Khía cạnh | `Answer` ngắn trong test | Fake tường minh |
| --- | --- | --- |
| Chi phí khởi tạo | Rất thấp nếu chỉ một callback. | Cần một lớp/implementation và dữ liệu khởi tạo. |
| Dễ thấy điều kiện của một test | Rõ khi logic rất nhỏ. | Cần mở định nghĩa fake nếu hành vi không hiển nhiên. |
| Phối hợp nhiều phương thức có state | Nhanh rối nếu nhiều `thenAnswer`/`doAnswer`. | Thường dễ theo dõi bằng các field và method thật. |
| Tái sử dụng giữa các test | Có thể lặp setup hoặc tạo helper phức tạp. | Dễ tạo instance mới với state riêng. |
| Kiểm tra trạng thái cuối | Thường cần giữ state ngoài mock. | Có thể assert qua API của fake. |
| Tính giống triển khai thật | Chỉ mô tả phản hồi được stub. | Vẫn chỉ là mô phỏng; không bảo đảm transaction/SQL/concurrency. |
| Dễ bị sai lệch so với production | Callback có thể sao chép logic hoặc thiếu case. | Fake cũng có thể khác hạ tầng thật nếu phát triển quá mức. |
| Thread safety | Không tự bảo đảm. | `HashMap` fake mẫu cũng **không** thread-safe. |

**Mỗi test phải sở hữu instance mutable của chính nó.** Đừng biến fake thành singleton hoặc `static` dùng chung giữa toàn suite. Trạng thái global và test chạy song song dễ gây lỗi phụ thuộc thứ tự. Với code bất đồng bộ, cần quy tắc đồng bộ rõ ràng trước khi assert state; không dùng `Thread.sleep(...)` đoán mò.

### Fake có cần “đầy đủ như production” không?

Không. Fake cần đủ hợp đồng cho những test sử dụng nó. Nhưng nếu **bỏ qua một hành vi cốt yếu** của interface khiến test pass dù production không thể hoạt động như vậy, đó là lúc cần bổ sung contract/integration test, sửa fake hoặc đổi cách tách dependency.

Ví dụ: fake repository bỏ qua ràng buộc khóa duy nhất trong khi code nghiệp vụ dựa vào database để chặn trùng ID. Unit test trên fake có thể đánh lừa người viết. Khi unique constraint là điều kiện quan trọng, nên kiểm chứng tại tầng có database thật hoặc một hợp đồng kiểm thử cụ thể, không khẳng định `HashMap` fake đủ chứng minh.

## 13. Một lộ trình refactor nhỏ từ `Answer` sang fake

Nếu hiện có test dùng nhiều `Answer` trên cùng repository mock, có thể chuyển từng bước:

1. **Tìm state chung:** xác định những biến `Map`, `List`, counter hoặc flag đang bị callback đọc và ghi.
2. **Xác định hợp đồng của interface:** chỉ những method mà SUT thực sự phụ thuộc, ví dụ `available` và `setAvailable`.
3. **Đưa state và thao tác đọc/ghi tối thiểu vào một lớp fake**, không đưa validation hoặc thuật toán của SUT vào fake.
4. **Tạo fake mới ở từng test**, nạp dữ liệu bằng constructor hoặc phương thức thiết lập rõ ràng.
5. **Giữ SUT thật** và inject fake thay cho mock repository; các cổng hiệu ứng khác vẫn có thể là Mockito mock.
6. **Chuyển verification nội bộ sang assertion trạng thái** khi hợp đồng là kết quả đọc/ghi, nhưng giữ verification cho tác dụng phụ quan trọng.
7. **Chạy lại các kịch bản thành công, lỗi đầu vào và nhiều bước liên tiếp** để bảo đảm fake phản ánh nhu cầu test; quy trình Content QA/chạy test thực tế được xử lý ở giai đoạn kiểm chứng thích hợp.

Đặc biệt, **không thay hàng loạt** mọi `Answer` trong một lần nếu chỉ vài callback thực sự gây rối. Chuyển phần stateful chung trước sẽ cho thấy ngay lợi ích của việc tách trách nhiệm.

## 14. Các anti-pattern thường gặp

### 14.1. Callback thực hiện luôn nghiệp vụ của SUT

```java
// Không nên để mock repository tự tính remaining của đơn hàng
// thay cho ReservationService rồi assert lại chính giá trị đó.
```

Nếu test double chứa logic đang cần kiểm thử, test có thể pass dù SUT không làm đúng. Fake lưu trữ nên đơn giản, không phải một bản sao của SUT.

### 14.2. Một fake dùng chung cho mọi test

```java
// Không nên:
static final InMemoryInventoryStore SHARED =
        new InMemoryInventoryStore(Map.of("BOOK", 5));
```

Các test ghi chung state có thể gây lỗi khó lặp lại. Chọn instance mới trong `@BeforeEach` hoặc local cho từng `@Test`.

### 14.3. Chuyển một callback hai dòng thành cả hệ thống abstraction

```java
when(prices.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

Đây là stub rõ ràng. Tạo cả `FakePriceCatalogFactory` và nhiều lớp helper chỉ để trả một giá cố định thường không đem lại lợi ích.

### 14.4. `Answer` làm I/O thật hoặc ngủ để chờ

```java
// Tránh tạo phản hồi bằng truy cập network, database thật,
// Thread.sleep(...) hoặc phụ thuộc clock hệ thống trong Answer.
```

Test unit cần nhanh và ổn định. Khi cần kiểm thử hạ tầng thật, tách sang integration test. Khi cần thời gian, inject `Clock`; khi cần bất đồng bộ, dùng executor/test scheduler có thể điều khiển được.

### 14.5. Dùng matcher rộng khiến mất thông tin

```java
verify(events).reserved(anyString(), anyString(), anyInt());
```

Dòng trên chỉ chứng minh đã phát một sự kiện với ba tham số có kiểu phù hợp, chưa chứng minh đúng đơn, SKU và số lượng. Với tác dụng phụ nghiệp vụ, ưu tiên `verify(events).reserved("ORD-71", "BOOK", 2)` hoặc `eq(...)`/`ArgumentCaptor` khi cần.

### 14.6. Fake quá “thật” và không được kiểm chứng hợp đồng

Nếu fake thêm cache, retry, transaction, lock và xử lý exception phức tạp, nó trở thành code riêng cần test và đồng bộ với production. Giữ fake nhỏ hoặc sử dụng môi trường integration khi cần xác minh ngữ nghĩa thật.

## 15. Checklist chọn `Answer` hay fake

Trước khi sửa test, hãy tự hỏi:

- **Phản hồi có phụ thuộc chỉ vào đối số của một invocation?** Nếu có và logic ngắn, `thenAnswer` thường đủ.
- **Nhiều phương thức có dùng chung state không?** Nếu có, fake tường minh có thể đơn giản hơn.
- **Test có cần kiểm tra kết quả cuối cùng của một kho dữ liệu?** Fake cho phép assert trạng thái thay vì verify mọi lệnh đọc/ghi.
- **Một bộ stubbing có lặp lại ở nhiều test?** Nếu có, fake có thể giảm lặp mà vẫn giữ test độc lập.
- **Callback đang sao chép logic thuộc SUT?** Hãy sửa ranh giới phụ thuộc; chỉ đưa hành vi hạ tầng tối thiểu vào fake.
- **Chỉ muốn mô phỏng một lỗi, callback hoặc chuỗi phản hồi ngắn?** Dùng `doThrow`/`doAnswer`/consecutive stubbing trước.
- **Có kiểm tra ngữ nghĩa SQL, transaction hoặc concurrency không?** Fake một mình chưa đủ; cần integration/contract test.
- **Nếu refactor SUT mà kết quả và hiệu ứng vẫn đúng, test có nên tiếp tục pass?** Nếu có, tránh verify mọi lời gọi nội bộ và ưu tiên assertion kết quả/state.

## 16. Câu hỏi tự kiểm tra

**1. Một mock `PriceCatalog` dùng `thenAnswer` trả `80.00` cho SKU bắt đầu bằng `PROMO-`, không lưu state. Có nhất thiết phải chuyển thành fake không?**  
Không. `Answer` ngắn, thuần và dễ hiểu có thể phù hợp; việc thêm lớp fake chỉ để thay callback nhỏ có thể tạo abstraction thừa.

**2. Một test tạo `Map`, stub `find` bằng `thenAnswer` đọc Map và `save` bằng `doAnswer` ghi Map. Khi nhiều test đều dùng setup này, nên cân nhắc điều gì?**  
Tách fake repository có state rõ ràng. Test chỉ nạp dữ liệu, gọi SUT thật và assert trạng thái fake.

**3. Fake có nên tự kiểm tra `quantity <= available` nếu đang kiểm thử chính quy tắc đó trong `ReservationService` không?**  
Không nên để fake “giải quyết hộ” phần logic nghiệp vụ cần kiểm thử. Fake chỉ lưu và đọc theo hợp đồng hạ tầng tối thiểu.

**4. Unit test cần cổng `void` ném lỗi khi nhận một request cụ thể. Có cần fake riêng không?**  
Không nhất thiết. `doThrow` cho lỗi cố định hoặc `doAnswer` cho lỗi có điều kiện thường đủ rõ.

**5. Khi fake đã lưu tồn kho, có cần `verify(store).setAvailable(...)` để chứng minh thành công không?**  
Không mặc định. Assert giá trị tồn kho sau lời gọi SUT thường phù hợp hơn; chỉ verify số lần hoặc trình tự lưu khi chúng là yêu cầu thật.

**6. Có thể dùng `ArgumentCaptor` thay fake để mô phỏng state đọc/ghi nhiều bước không?**  
Không. Captor thu đối số được truyền trong verification; nó không tự triển khai các method đọc/ghi hoặc duy trì logic repository.

**7. Fake `HashMap` có chứng minh đúng tính nguyên tử khi nhiều thread cùng giữ hàng không?**  
Không. `HashMap` không bảo đảm thread safety hay ngữ nghĩa transaction; cần các test ở tầng phù hợp và thiết kế đồng bộ rõ ràng.

**8. Muốn kiểm tra request mutable tại đúng thời điểm gửi, captor có snapshot nội dung tự động không?**  
Không. Captor giữ reference; một `doAnswer` nhỏ để chép field quan trọng lúc invocation hoặc dùng DTO bất biến có thể phù hợp hơn.

**9. Điều gì quan trọng nhất khi lựa chọn `Answer` so với fake?**  
**Trách nhiệm mô phỏng:** phản hồi đơn giản theo lời gọi thì Answer; một phụ thuộc cần duy trì state nhất quán qua nhiều thao tác thì fake. Trong cả hai trường hợp, SUT vẫn phải là code thật và test phải assert hành vi nghiệp vụ.

**Kết luận:** Hãy dùng `Answer` cho **phản hồi ngắn, động theo invocation**, đặc biệt là callback và một số failure mode. Khi các `Answer` bắt đầu hợp tác để triển khai **một kho trạng thái hoặc giao thức nhiều phương thức**, một **fake nhỏ, tường minh, tạo mới theo từng test** thường giúp code dễ đọc và bền hơn. Kết hợp fake để assert trạng thái, mock để verify hiệu ứng ngoài biên, matcher/captor để kiểm tra đúng dữ liệu; đừng để test double thay thế logic thực sự cần kiểm thử.
