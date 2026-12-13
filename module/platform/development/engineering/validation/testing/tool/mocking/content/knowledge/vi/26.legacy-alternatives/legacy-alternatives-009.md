# Tiêu chí lựa chọn công cụ theo thiết kế, khả năng bảo trì và môi trường

Khi cần cô lập phụ thuộc trong unit test Java, câu hỏi đầu tiên không nên là “Mockito hay EasyMock tốt hơn?” mà là **“Hợp đồng nào cần kiểm chứng, phụ thuộc nào phải thay thế và môi trường chạy test có những giới hạn gì?”**. Một test có thể dùng mock rất thành thạo nhưng vẫn không phát hiện lỗi nghiệp vụ, bởi nó chỉ verify những lời gọi nội bộ. Ngược lại, một fake đơn giản có thể đủ để kiểm tra kết quả qua nhiều tình huống mà không cần framework mocking.

Trong các dự án mới, Mockito thường phù hợp cho nhiều unit test Java. Tuy nhiên, dự án legacy có thể đã sử dụng EasyMock, PowerMock, JMockit, một bộ fake riêng hoặc các test chạy qua Spring context. Chuyển công cụ chỉ vì một cú pháp trông ngắn hơn có thể làm tăng chi phí bảo trì và rủi ro tương thích. Bài này đề xuất cách ra quyết định dựa trên **thiết kế code, khả năng bảo trì, yêu cầu bằng chứng kiểm thử và môi trường thực thi**.

> Nguyên tắc chính: **Chọn ranh giới test trước, chọn loại test double sau, rồi mới chọn thư viện.** Công cụ là phương tiện giúp kiểm tra hợp đồng, không phải mục tiêu của bài test.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt câu hỏi lựa chọn **mức kiểm thử**, **loại test double** và **framework mocking**.
2. Đánh giá một công cụ bằng các tiêu chí thiết kế, độ rõ của assertion, coupling, chi phí bảo trì và giới hạn môi trường.
3. Chọn giữa mock, stub, fake, spy, adapter thật, HTTP stub và môi trường tích hợp cho đúng ranh giới.
4. So sánh Mockito, EasyMock và một số công cụ legacy mà không xem số dòng code là thước đo duy nhất.
5. Xác định khi nào static/constructor mocking chỉ là phương án tạm, còn dependency injection là hướng bền vững.
6. Nhận biết rủi ro tương thích với JUnit 4/5, Spring, Java runtime, instrumentation, CI và native image.
7. Viết unit test Java 17/JUnit Jupiter với Mockito, rồi viết lại một kịch bản bằng fake hoặc EasyMock.
8. Sử dụng ma trận quyết định có trọng số nhưng không biến điểm số chủ quan thành “sự thật kỹ thuật”.
9. Lập kế hoạch thay thế công cụ legacy theo từng bước, giữ lại hành vi nghiệp vụ đang được bảo vệ.
10. Tạo một quyết định kiểm thử có thể giải thích, kiểm chứng và cập nhật khi kiến trúc hoặc môi trường thay đổi.

## 2. Ba quyết định phải tách riêng

Những quyết định sau thường bị gộp nhầm:

| Quyết định | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Mức kiểm thử** | Muốn chứng minh điều gì? | Logic service, HTTP contract, SQL thật, luồng end-to-end |
| **Test double** | Phụ thuộc nào phải được thay và cần loại hành vi nào? | Stub trả giá trị, mock verify tương tác, fake có state |
| **Công cụ** | Dùng kỹ thuật/thư viện nào để triển khai? | Mockito, EasyMock, fake Java, HTTP stub server, Testcontainers |

Ví dụ, service kiểm tra mã khách hàng và cộng phí không cần database thật để xác minh phép tính. Khi đó có thể sử dụng Mockito hoặc một stub viết bằng lambda. Nhưng nếu cần chứng minh câu SQL, transaction hoặc migration hoạt động, mock repository **không đáp ứng được câu hỏi**; cần một bài integration test với database phù hợp.

Một phép so sánh “Mockito hay Testcontainers?” vì vậy thường **không cùng tầng**: Mockito giúp giả lập collaborator, còn Testcontainers hỗ trợ môi trường phụ thuộc thật được chạy trong container. Hai công cụ có thể **bổ sung**, không nhất thiết cạnh tranh.

## 3. Phân biệt các loại test double trước khi chọn thư viện

| Loại | Mục đích | Minh họa | Rủi ro nếu chọn sai |
| --- | --- | --- | --- |
| Dummy | Lấp chỗ tham số không dùng | Object chỉ truyền qua constructor | Bị gọi ngoài dự kiến và gây lỗi |
| Stub | Trả phản hồi đã định nghĩa | `when(port.find("A")).thenReturn(...)` | Cho dữ liệu quá thuận lợi, không phát hiện mapping sai |
| Fake | Có implementation rút gọn nhưng có state | Repository lưu trong `Map` | Semantics khác database thật |
| Mock | Đặt kỳ vọng về lời gọi/tác dụng phụ | `verify(mail).send(...)` | Test khóa thứ tự và chi tiết nội bộ |
| Spy | Phần lớn chạy method thật, một số lời gọi có thể stub | `spy(realObject)` | Side effect thật xảy ra khi không ngờ tới |

Trong Mockito, **một mock object cũng có thể làm stub** khi được cấu hình `thenReturn(...)`. Tên gọi “mock” và “stub” mô tả vai trò kiểm thử, không bắt buộc luôn là hai kiểu Java khác nhau.

Test tốt thường kết hợp:

- **Đối tượng nghiệp vụ thật** làm *System Under Test* (SUT).
- **Một hoặc vài test double** ở ranh giới I/O.
- **Assertion trên kết quả**, sau đó verify tương tác có ý nghĩa.

Nếu mọi đối tượng trong bài test đều là mock, rất có thể test chưa thực sự chạy logic cần bảo vệ.

## 4. Bắt đầu từ thiết kế: ranh giới phụ thuộc có rõ không?

Giả sử một service gọi API cũ:

```java
long rate = LegacyWarehouseSdk.reserve(sku, quantity);
```

Vì service biết trực tiếp static API của SDK, test có thể cần static mocking. Nhưng nếu tách:

```java
interface InventoryPort {
    java.util.Optional<String> reserve(
            String sku, int quantity, String requestId);
}
```

và inject `InventoryPort` qua constructor, test có thể chọn Mockito, EasyMock, stub lambda hoặc fake mà **không phụ thuộc vào cách SDK hoạt động**.

```mermaid
flowchart LR
    T["JUnit test"] --> S["ReservationService thật"]
    S --> P["InventoryPort"]
    P -. "Unit test" .-> M["Mockito mock hoặc fake"]
    P -. "Production" .-> A["LegacyInventoryAdapter"]
    A --> SDK["SDK / HTTP / Database"]
```

**Kết luận từ thiết kế:** thay một phụ thuộc ở **port cấp cao** làm test bền hơn việc giả lập một chuỗi `client.session().warehouse().reserve(...)`. Deep stubs hoặc construction mocking có thể giảm boilerplate, nhưng **không tự cải thiện ranh giới kiến trúc**.

## 5. Bộ tiêu chí lựa chọn công cụ

| Tiêu chí | Câu hỏi đánh giá | Tín hiệu tốt |
| --- | --- | --- |
| **Thiết kế** | Có inject được dependency không? | SUT nhận port/interface rõ ràng |
| **Độ tin cậy** | Test phát hiện loại bug gì? | Assert output, lỗi, tác dụng phụ quan trọng |
| **Coupling** | Test biết bao nhiêu chi tiết nội bộ? | Không phụ thuộc tên helper/thứ tự tùy ý |
| **Bảo trì** | Một refactor vô hại sửa bao nhiêu test? | Ít fixture lặp, thông báo lỗi dễ hiểu |
| **Tương thích** | Java/JUnit/Spring/mock maker đang dùng là gì? | Công cụ được kiểm thử trên đúng stack |
| **Môi trường** | CI có JVM agent, Docker, network, quyền attach không? | Test chạy được trên runner thật |
| **Tốc độ** | Bài test có cần khởi động context/container không? | Chỉ tốn tài nguyên cho bằng chứng cần thiết |
| **Cô lập** | Có state, thread, clock, filesystem hoặc network thật? | Tài nguyên đóng đúng lúc, test chạy độc lập |
| **Khả năng chẩn đoán** | Khi fail có biết đầu vào/kỳ vọng nào sai? | Assertion cụ thể, không có matcher quá rộng |
| **Rủi ro tổ chức** | Nhóm có duy trì công cụ lâu dài được không? | Có chủ sở hữu, tài liệu, kế hoạch nâng cấp |

Các tiêu chí có thể xung đột. Một fake có state dễ đọc trong test nhiều bước nhưng cần công duy trì; một Mockito mock nhanh để dựng nhưng nhiều `verify(...)` có thể dễ vỡ. Một HTTP stub server chậm hơn mock interface nhưng cho bằng chứng mạnh hơn về serialization và HTTP mapping.

## 6. Sơ đồ quyết định theo mục tiêu kiểm thử

```mermaid
flowchart TD
    A["Cần chứng minh điều gì?"] --> B{"Có cần giao thức hoặc hạ tầng thật?"}
    B -- "Có: HTTP/SQL/transaction" --> C["Contract hoặc integration test"]
    C --> D{"Có thể chạy hạ tầng trong CI?"}
    D -- "Có" --> E["HTTP stub / container / sandbox phù hợp"]
    D -- "Không" --> F["Tách suite, thiết kế test thay thế và ghi rõ khoảng trống"]
    B -- "Không: logic nghiệp vụ" --> G{"SUT có dependency injection?"}
    G -- "Có" --> H{"Cần kiểm tra tương tác hay state?"}
    H -- "Tương tác có ý nghĩa" --> I["Mockito / EasyMock mock"]
    H -- "Hành vi có state, nhiều bước" --> J["Fake hoặc stub thủ công"]
    G -- "Không: static/new cứng" --> K{"Có quyền refactor?"}
    K -- "Có" --> L["Thêm port/adapter/factory rồi test"]
    K -- "Chưa" --> M["Scoped static/construction mock tạm, test characterization"]
```

Sơ đồ là **một công cụ đặt câu hỏi**, không phải bộ luật. Ví dụ, có những test adapter dùng mock HTTP và các test hệ thống dùng container cùng tồn tại. Quan trọng là mỗi test nói rõ **bằng chứng mà nó cung cấp và không cung cấp**.

## 7. Ma trận công cụ theo phạm vi và rủi ro

| Công cụ/kỹ thuật | Phù hợp nhất | Điểm mạnh | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Mockito** | Unit test Java có DI | Stubbing, matcher, verify, captor; dùng tốt với JUnit Jupiter | Strictness, phiên bản mock maker, Java agent khi cần instrumentation |
| **EasyMock** | Dự án có sẵn record/replay hoặc test kỳ vọng rõ | Kỳ vọng lời gọi và số lần được ghi tường minh | Chi phí học vòng đời record/replay/verify; migration |
| **Stub Java/lambda** | Port nhỏ, phản hồi đơn giản | Không thêm framework; dễ hiểu | Khó ghi lịch sử tương tác phức tạp |
| **Fake in-memory** | Nhiều thao tác có state | Test chuỗi nghiệp vụ tự nhiên, ít stubbing rời | Phải bảo trì semantics và thread safety |
| **Spy** | Một số mã legacy khó tách | Gọi hành vi thật ngoại trừ lời gọi được stub | Side effect, state thực, test phụ thuộc method nội bộ |
| **Scoped static/construction mocking** | Chặn static hoặc `new` trong mã chưa sửa được | Có thể tạo characterization test nhanh | Phụ thuộc instrumentation/thread scope, khuyến khích giữ coupling |
| **PowerMock/JMockit và công cụ instrumentation legacy** | Một số suite cũ có yêu cầu riêng | Có thể hỗ trợ các kỹ thuật khó với test seam hiện hữu | Phải xác minh khả năng chạy với đúng JDK/JUnit/mock maker/module |
| **HTTP stub server** như WireMock/MockWebServer | Adapter HTTP, request/response mapping | Kiểm tra URL, header, body và status | Không chứng minh dịch vụ thật xử lý như stub |
| **Testcontainers** | Integration test database/message broker | Kiểm tra gần hạ tầng production hơn mock | Runtime container, CI permissions, tốc độ và image |
| **Spring TestContext / slice** | Bean wiring, MVC, config | Kiểm tra integration của framework và bean | Context cache, tốc độ, annotation đúng phiên bản |

Đây không phải bảng xếp hạng công cụ tốt/xấu. Mỗi hàng **trả lời một loại câu hỏi khác nhau**. Đừng dùng Testcontainers chỉ để assert một phép cộng; cũng đừng dùng Mockito repository mock để tuyên bố transaction thật đã commit.

## 8. Ví dụ Java 17: dùng đúng ranh giới giúp đổi công cụ dễ dàng

Ta xây service giữ hàng đơn giản. Logic này có ba kết quả quan trọng: đầu vào sai, không đủ hàng, và giữ hàng thành công kèm event.

### 8.1. Model và các port

```java
import java.util.Optional;

record ReservationRequest(
        String sku,
        int quantity,
        String requestId) {
}

record ReservationReceipt(
        String requestId,
        String reservationCode,
        boolean reserved) {
}

interface InventoryPort {
    Optional<String> reserve(
            String sku, int quantity, String requestId);
}

interface ReservationEvents {
    void created(String requestId, String reservationCode);
}
```

`InventoryPort` có thể được triển khai bằng HTTP SDK, repository thực hoặc fake. `ReservationEvents` là ranh giới phát event. Trong unit test, cả hai không được tự gọi hạ tầng bên ngoài.

### 8.2. System Under Test thật

```java
import java.util.Objects;
import java.util.Optional;

final class ReservationService {
    private final InventoryPort inventory;
    private final ReservationEvents events;

    ReservationService(
            InventoryPort inventory,
            ReservationEvents events) {
        this.inventory = Objects.requireNonNull(inventory);
        this.events = Objects.requireNonNull(events);
    }

    ReservationReceipt reserve(ReservationRequest request) {
        if (request == null
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0
                || request.requestId() == null
                || request.requestId().isBlank()) {
            throw new IllegalArgumentException(
                    "Yêu cầu giữ hàng không hợp lệ");
        }

        Optional<String> code = inventory.reserve(
                request.sku(),
                request.quantity(),
                request.requestId());

        if (code == null) {
            throw new IllegalStateException(
                    "InventoryPort phải trả Optional không-null");
        }

        if (code.isEmpty()) {
            return new ReservationReceipt(
                    request.requestId(), null, false);
        }

        String reservationCode = code.orElseThrow();
        if (reservationCode.isBlank()) {
            throw new IllegalStateException(
                    "Mã giữ hàng không hợp lệ");
        }

        events.created(request.requestId(), reservationCode);

        return new ReservationReceipt(
                request.requestId(), reservationCode, true);
    }
}
```

**Hợp đồng minh họa:**

1. Đầu vào không hợp lệ phải bị chặn **trước khi gọi bất kỳ port nào**.
2. Port trả `Optional.empty()` nghĩa là không giữ được hàng; không phát event thành công.
3. Port trả mã hợp lệ thì service phát đúng event và trả `reserved = true`.
4. Port trả `null` thay `Optional` hoặc mã rỗng là lỗi hợp đồng, không bị chuyển thành “hết hàng”.
5. Nếu port ném exception, service hiện tại để lỗi lan ra; không phát event thành công.

**Giới hạn:** code này chưa thực hiện giữ hàng thực sự, chống tranh chấp kho hoặc idempotency ở database. Không nên suy ra một mock trả mã `"R-77"` là bằng chứng tồn kho đã được khóa an toàn. Những điều đó thuộc contract/integration và thiết kế hệ thống riêng.

## 9. Lựa chọn A — Mockito cho unit test về kết quả và tương tác

Ví dụ sử dụng `MockitoExtension` với JUnit Jupiter. Service được tạo **thật** qua constructor; hai port là mock.

```java
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReservationServiceMockitoTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEvents events;

    ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(inventory, events);
    }

    @Test
    void duHangThiPhatEventVaTraReceipt() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.of("R-77"));

        ReservationReceipt result = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", "R-77", true),
                result);
        verify(inventory).reserve("SKU-1", 2, "op-1");
        verify(events).created("op-1", "R-77");
    }

    @Test
    void hetHangThiKhongPhatEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.empty());

        ReservationReceipt result = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", null, false),
                result);
        verifyNoInteractions(events);
    }

    @Test
    void soLuongSaiThiKhongChamDependency() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 0, "op-1")));

        verifyNoInteractions(inventory, events);
    }

    @Test
    void inventoryTraMaRongThiKhongPhatEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenReturn(Optional.of(""));

        assertThrows(IllegalStateException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 2, "op-1")));

        verifyNoInteractions(events);
    }

    @Test
    void inventoryBiLoiThiKhongPhatEvent() {
        when(inventory.reserve("SKU-1", 2, "op-1"))
                .thenThrow(new IllegalStateException("Warehouse down"));

        assertThrows(IllegalStateException.class,
                () -> service.reserve(
                        new ReservationRequest("SKU-1", 2, "op-1")));

        verifyNoInteractions(events);
    }
}
```

### Vì sao Mockito phù hợp ở đây?

- Có **hai port** cần cô lập và một tác dụng phụ cần verify.
- Mỗi test chỉ cần một phản hồi cụ thể, không cần fake duy trì state.
- Test assert **receipt thật**, không chỉ verify method được gọi.
- `MockitoExtension` cung cấp lifecycle nhất quán với JUnit Jupiter.
- SUT nhận interface nên không cần mock static, constructor hay deep stubs.

**Không cần thêm `verifyNoMoreInteractions(...)` vào mọi test.** Chỉ kiểm tra điều kiện cấm thực sự quan trọng như “không phát event khi hết hàng”. Việc khóa mọi lời gọi nội bộ sẽ khiến test dễ vỡ khi thêm metric hoặc logic phụ không làm đổi hợp đồng.

## 10. Lựa chọn B — Stub thủ công bằng lambda: đủ dùng khi port nhỏ

`InventoryPort` và `ReservationEvents` đều có một abstract method, nên có thể dùng lambda:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

InventoryPort inventory = (sku, quantity, requestId) ->
        Optional.of("R-77");

AtomicReference<String> event = new AtomicReference<>();
ReservationEvents events = (requestId, code) ->
        event.set(requestId + ":" + code);

ReservationService service =
        new ReservationService(inventory, events);

ReservationReceipt actual = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-1"));

assertEquals(
        new ReservationReceipt("op-1", "R-77", true),
        actual);
assertEquals("op-1:R-77", event.get());
```

Đoạn này dùng static import `assertEquals` của JUnit 5; có thể đặt trực tiếp vào một `@Test`. Không cần Mockito/EasyMock để chứng minh logic chính.

**Ưu điểm:** ngắn, tự chứa, không phụ thuộc framework mocking và dễ hiểu với một port đơn giản.

**Hạn chế:** lambda đầu tiên trả `"R-77"` cho **mọi SKU/số lượng**, nên không kiểm tra input gửi tới inventory. Khi hợp đồng cần bảo vệ số lượng hoặc request ID, hãy đưa điều kiện vào stub:

```java
InventoryPort checkedInventory = (sku, quantity, requestId) -> {
    assertEquals("SKU-1", sku);
    assertEquals(2, quantity);
    assertEquals("op-1", requestId);
    return Optional.of("R-77");
};
```

Nếu port có nhiều method hoặc test cần xác minh số lần/thứ tự gọi phức tạp, Mockito hoặc fake sẽ rõ ràng hơn một lambda chứa nhiều state và assertion.

## 11. Lựa chọn C — Fake có state cho kịch bản nhiều thao tác

Một fake có thể phù hợp khi test cần đặt tồn kho ban đầu, thực hiện nhiều lượt giữ hàng và kiểm tra stock còn lại. Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> stock = new HashMap<>();

    void setStock(String sku, int units) {
        if (units < 0) throw new IllegalArgumentException();
        stock.put(sku, units);
    }

    int remaining(String sku) {
        return stock.getOrDefault(sku, 0);
    }

    @Override
    public Optional<String> reserve(
            String sku, int quantity, String requestId) {
        int available = remaining(sku);
        if (available < quantity) {
            return Optional.empty();
        }

        stock.put(sku, available - quantity);
        return Optional.of("R-" + requestId);
    }
}
```

Một test với fake:

```java
import java.util.ArrayList;
import java.util.List;

InMemoryInventory inventory = new InMemoryInventory();
inventory.setStock("SKU-1", 3);

List<String> eventsSent = new ArrayList<>();
ReservationEvents events =
        (requestId, code) -> eventsSent.add(requestId + ":" + code);

ReservationService service =
        new ReservationService(inventory, events);

ReservationReceipt first = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-1"));
ReservationReceipt second = service.reserve(
        new ReservationRequest("SKU-1", 2, "op-2"));

assertTrue(first.reserved());
assertFalse(second.reserved());
assertEquals(1, inventory.remaining("SKU-1"));
assertEquals(List.of("op-1:R-op-1"), eventsSent);
```

Đoạn test cần import các assertion tĩnh của JUnit như `assertTrue`, `assertFalse` và `assertEquals`. Với use case nhiều bước, fake cho phép diễn đạt trạng thái của hệ thống gọn hơn nhiều stubbing theo thứ tự.

### Giới hạn quan trọng của fake này

- `HashMap` không thread-safe; fake chỉ dùng trong test tuần tự hoặc phải bổ sung đồng bộ.
- Fake **không** triển khai idempotency: cùng `requestId` gọi lặp có thể trừ stock hai lần.
- Fake không có transaction, lock database, rollback hay cơ chế retry.
- Không thể dùng việc fake pass để khẳng định adapter thật dùng SQL/HTTP có cùng semantics.

**Chọn fake khi state giúp test rõ hơn**, không phải vì fake tự động “giống production” hơn mock.

## 12. Lựa chọn D — EasyMock khi dự án đã có record/replay rõ ràng

EasyMock phù hợp nếu suite hiện tại đã dùng các kỳ vọng theo pha **record → replay → verify** và nhóm bảo trì quen thuộc với nó.

Cùng một kịch bản thành công:

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class ReservationServiceEasyMockTest {
    @Test
    void duHangThiPhatEvent() {
        InventoryPort inventory = mock(InventoryPort.class);
        ReservationEvents events = mock(ReservationEvents.class);

        // RECORD lời gọi trả giá trị.
        expect(inventory.reserve("SKU-1", 2, "op-1"))
                .andReturn(Optional.of("R-77"));

        // RECORD lời gọi void; không bọc bằng expect(...).
        events.created("op-1", "R-77");

        // REPLAY trước khi gọi SUT thật.
        replay(inventory, events);

        ReservationService service =
                new ReservationService(inventory, events);
        ReservationReceipt actual = service.reserve(
                new ReservationRequest("SKU-1", 2, "op-1"));

        assertEquals(
                new ReservationReceipt("op-1", "R-77", true),
                actual);
        verify(inventory, events);
    }
}
```

Đừng trộn static imports `org.easymock.EasyMock.*` và `org.mockito.Mockito.*` trong cùng test: nhiều method cùng tên như `mock`, `verify`, `eq` có thể gây nhầm lẫn. Hai đoạn ví dụ ở mục 9 và mục 12 là **hai cách độc lập** để test cùng SUT.

### Chuyển từ EasyMock sang Mockito có bắt buộc không?

**Không.** Nếu suite ổn định, người bảo trì hiểu các expectation và phiên bản EasyMock tương thích stack, việc migration toàn bộ chỉ để thay phong cách có thể mang lại ít giá trị hơn sửa test giòn hoặc nâng chất lượng assertion.

Migration đáng cân nhắc khi:

- Dự án đã chuẩn hóa Mockito và chỉ còn một nhóm test EasyMock ít người hiểu.
- Cần giảm chi phí onboarding và maintenance do hỗn hợp framework.
- Có chướng ngại cụ thể về phiên bản, tooling hoặc tích hợp JUnit.
- Đang refactor một module nên có thể thay luôn test double theo **ranh giới mới**.

Đánh giá migration bằng **giá trị bảo vệ nghiệp vụ** chứ không đơn giản bằng tổng số test được viết lại.

## 13. Lựa chọn E — Test adapter HTTP bằng HTTP stub, không mock cả giao thức

Giả sử production adapter gọi:

```text
POST /inventory/reservations
Content-Type: application/json
Idempotency-Key: op-1

{"sku":"SKU-1","quantity":2}
```

Một unit test với Mockito `InventoryPort` có thể bảo vệ `ReservationService` truyền đúng tham số, nhưng **không kiểm tra** adapter:

- Tạo đúng URL, HTTP method và JSON field chưa?
- Gửi header idempotency đúng chưa?
- Xử lý status 409/429/503 như hợp đồng chưa?
- Parse phản hồi thiếu field ra sao?
- Ánh xạ timeout thành lỗi chưa rõ kết quả có đúng không?

Khi đó dùng một **HTTP stub server** (chẳng hạn WireMock hoặc MockWebServer) ở phía adapter:

```mermaid
flowchart LR
    T["Adapter test"] --> A["InventoryHttpAdapter thật"]
    A --> HTTP["HTTP client thật"]
    HTTP --> S["HTTP stub server local"]
    S --> R["Phản hồi JSON/status test cấu hình"]
```

HTTP stub giúp kiểm tra **định dạng request/response và cách xử lý status** mà không cần kết nối dịch vụ production. Nó vẫn **không chứng minh** nhà cung cấp thật thực hiện đúng hợp đồng; các tình huống quan trọng cần contract/integration test riêng.

### Khi nào Mockito vẫn là lựa chọn đúng?

Nếu đang test **logic trong `ReservationService`**, Mockito trên `InventoryPort` nhanh và rõ hơn mở HTTP server. Nếu đang test **`InventoryHttpAdapter`**, mock `InventoryPort` chẳng có ý nghĩa vì chính adapter là SUT; hãy kiểm tra lớp HTTP giao tiếp thật với một endpoint có kiểm soát.

Không dùng HTTP stub chỉ để mô phỏng một phép cộng hoặc method không liên quan đến serialization/giao thức.

## 14. Lựa chọn F — Integration test với database/broker

Nếu muốn biết repository:

- Thực thi câu SQL đúng không.
- Có transaction isolation phù hợp không.
- Có ràng buộc unique key và rollback đúng không.
- Migrate schema có chạy được không.
- Mapping kiểu thời gian và tiền tệ có chính xác không.

thì một `@Mock Repository` không thể trả lời. Cần **adapter/repository thật** và hệ phụ thuộc đủ tương đồng với môi trường mục tiêu.

Testcontainers là một trong các cách tổ chức dependency test bằng container. Ví dụ, integration test với PostgreSQL test container có thể phát hiện một số lỗi SQL mà H2 in-memory hoặc mock repository không phát hiện.

**Điều kiện môi trường phải kiểm tra trước:**

1. CI runner có container runtime tương thích không?
2. Có quyền kéo image, truy cập registry hoặc dùng image cache được duyệt không?
3. Có chính sách bảo mật cho container, network và secret không?
4. Tổng thời gian khởi động container có phù hợp suite không?
5. Dữ liệu được reset/cô lập giữa các test như thế nào?
6. Kết quả có tái hiện được khi CI chạy song song không?

Không coi “test dùng container” là bảo đảm tương đương production tuyệt đối; version, cấu hình, topology và transaction boundary vẫn có thể khác. Nhưng nó cung cấp **bằng chứng mạnh hơn** mock về hành vi của adapter và công nghệ lưu trữ thật.

## 15. Spring test: phân biệt mock trong fixture và mock bean trong context

Trong một unit test:

```java
@ExtendWith(MockitoExtension.class)
class ServiceTest {
    @Mock InventoryPort inventory;

    @Test
    void example() {
        ReservationEvents events = mock(ReservationEvents.class);
        ReservationService service =
                new ReservationService(inventory, events);
        // Gọi service thật và assert.
    }
}
```

Trong một Spring context test, service thường được Spring tạo và inject bean. `@Mock InventoryPort inventory` trong test fixture **không tự thay** bean mà Spring đã inject.

Ở các phiên bản Spring hỗ trợ API mới:

```java
// Spring Framework 6.2+:
@MockitoBean InventoryPort inventory;
```

Trong nhiều dự án Spring Boot 3.x cũ, annotation tương ứng là `@MockBean`. **Spring Boot 3.4** đánh dấu `@MockBean`/`@SpyBean` là deprecated; **Boot 4.0** loại bỏ các annotation Boot cũ và sử dụng `@MockitoBean`/`@MockitoSpyBean` từ Spring Framework.

Đây là minh họa **hai phiên bản khác nhau**, không đặt chúng cạnh nhau trong cùng lớp test. Khi migration, phải kiểm tra imports, semantics tìm bean/override và phiên bản Spring thực tế; không chỉ đổi tên annotation. Test service thuần không cần tải Spring context nếu không kiểm tra cấu hình/bean wiring.

## 16. Mã legacy static và constructor: dùng công cụ hay sửa thiết kế?

Một class cũ có thể tự gọi static SDK hoặc tạo client trong method:

```java
final class LegacyCheckoutService {
    void checkout(String orderId) {
        String token = LegacySdk.currentToken();
        LegacyClient client = new LegacyClient(token);
        client.send(orderId);
    }
}
```

Đây là **minh họa tên SDK giả định**, không phải API Java đã tồn tại. Code khó unit test vì test không được inject dependency ngoài. Có ba chiến lược:

| Tình huống | Hướng đi | Đánh đổi |
| --- | --- | --- |
| Được sửa production | Trích `AuthPort` và `CheckoutClientPort`/factory, inject qua constructor | Cần refactor nhưng giảm coupling lâu dài |
| Chưa sửa được, cần characterization test | Scoped static/constructor mocking nếu Mockito/JDK phù hợp | Có test nhanh nhưng giữ phụ thuộc vào triển khai |
| Có contract với hệ thống ngoài | Test adapter bằng HTTP stub/integration | Bảo vệ protocol; cần setup hạ tầng |

### Một ví dụ static mock được giới hạn scope

```java
final class LegacyTaxApi {
    static long taxPercent(String region) {
        throw new UnsupportedOperationException(
                "Chỉ minh họa adapter legacy");
    }
}

final class LegacyTaxCalculator {
    long taxMinor(String region, long amountMinor) {
        return Math.multiplyExact(
                amountMinor, LegacyTaxApi.taxPercent(region)) / 100;
    }
}
```

Test với Mockito khi môi trường hỗ trợ static mocking:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyTaxCalculatorTest {
    @Test
    void tinhThueVoiStaticSdkDuocMock() {
        try (MockedStatic<LegacyTaxApi> api =
                     Mockito.mockStatic(LegacyTaxApi.class)) {

            api.when(() -> LegacyTaxApi.taxPercent("VN"))
                    .thenReturn(10L);

            assertEquals(
                    100L,
                    new LegacyTaxCalculator()
                            .taxMinor("VN", 1_000L));
            api.verify(() -> LegacyTaxApi.taxPercent("VN"));
        }
    }
}
```

`try-with-resources` đóng phạm vi mock. **Scoped static mocking của Mockito gắn với thread**, nên không tự giả định mock này có hiệu lực khi production chạy lời gọi static ở worker thread khác.

Nếu có thể refactor, tốt hơn là:

```java
interface TaxRatePort {
    long taxPercent(String region);
}

final class TaxCalculator {
    private final TaxRatePort rates;

    TaxCalculator(TaxRatePort rates) {
        this.rates = java.util.Objects.requireNonNull(rates);
    }

    long taxMinor(String region, long amountMinor) {
        return Math.multiplyExact(
                amountMinor, rates.taxPercent(region)) / 100;
    }
}
```

Giờ test có thể stub `TaxRatePort` bằng Mockito hoặc lambda; SDK static chỉ còn nằm trong adapter. **Kết quả nghiệp vụ giữ nguyên, nhưng test không phải biết static method tên gì**.

## 17. PowerMock, JMockit và các công cụ instrumentation legacy

Một dự án nhiều năm tuổi có thể dùng PowerMock hoặc JMockit để mock static, final, constructor hoặc hành vi khó thay bằng các seam thông thường. Không nên đánh giá những công cụ ấy chỉ bằng câu “cũ nên phải xóa”.

**Các câu hỏi cần trả lời trước khi giữ hoặc thay:**

1. Có bao nhiêu test thật sự phụ thuộc vào khả năng mà Mockito/DI chưa đáp ứng?
2. Công cụ đang hoạt động trên **đúng JDK, JUnit runner và mock maker** của dự án không?
3. Có yêu cầu `-javaagent`, attach API, custom classloader hoặc mở module không?
4. Stack có dùng JaCoCo, Spring AOP, Byte Buddy, JPMS hoặc native image gây tương tác đặc biệt không?
5. Suite có chạy ổn định trên CI và máy developer, hay chỉ trên một JDK đã bị giữ cố định?
6. Nếu bỏ công cụ, có thể giữ nguyên mức độ bảo vệ nghiệp vụ bằng port/adapter và test mới không?

**Không khẳng định chung rằng một công cụ legacy “chạy được” hoặc “không chạy được” trên mọi Java hiện đại.** Tính tương thích phụ thuộc **phiên bản chính xác** của framework và môi trường build. Trước khi chọn, hãy chạy một proof-of-concept nhỏ trên cùng stack với CI.

Không nên thêm nhiều công cụ instrumentation vào một test chỉ để “phòng trường hợp” cần mock static. Độ phức tạp classloader/agent có thể cao hơn chi phí tạo một interface nhỏ.

## 18. Java runtime và mock maker ảnh hưởng lựa chọn ra sao?

Khả năng mock final class/static/constructor phụ thuộc công cụ và **mock maker** được bật. Mockito sử dụng Byte Buddy/instrumentation cho một số khả năng nâng cao; cách cài đặt và mặc định thay đổi giữa các phiên bản. Ví dụ **Mockito 5** dùng inline mock maker làm mặc định trong các cấu hình thông dụng, nhưng bạn vẫn phải kiểm tra đúng dependency và runtime dự án.

Các tình huống cần chứng minh bằng test thực tế:

| Môi trường | Rủi ro/điểm kiểm tra |
| --- | --- |
| Java 17 + JUnit Jupiter | Mockito/EasyMock version có hỗ trợ Java 17 và engine đang chạy không? |
| Java 21+ | Dynamic agent loading có cảnh báo/hạn chế mới; kiểm tra yêu cầu instrumentation chính thức |
| JPMS `module-info.java` | Package có bị module encapsulation chặn reflective access không? |
| CI bị cấm attach agent | Static/final inline mocking có khởi tạo được không? |
| JaCoCo hoặc nhiều agent | Instrumentation có xung đột hoặc thay class transformation không? |
| Native image / AOT | Runtime bytecode generation/attach có thể không phù hợp; cần strategy khác |
| Virtual threads hoặc worker thread | Scoped mock có áp dụng đúng thread không? Mock có được sử dụng sau khi scope đóng không? |

**Java 21** có thay đổi và cảnh báo liên quan dynamic agent loading (trong đó có JEP 451), nhưng các hành vi cụ thể có thể khác theo JDK/vendor/flags. Không nên mặc định “thêm một VM flag là giải quyết mọi phiên bản”. Hãy đọc tài liệu Mockito/Byte Buddy/JDK của **phiên bản đang triển khai**, ưu tiên cấu hình agent được hỗ trợ chính thức khi thực sự cần.

Nếu môi trường khóa chặt việc instrumentation, **tạo port và stub/fake bằng Java thuần** thường giảm đáng kể phụ thuộc vào kỹ thuật mock nâng cao.

## 19. Môi trường CI: bài test có thật sự chạy ở nơi cần chạy không?

Trong việc lựa chọn, **“chạy xanh trên laptop” chưa đủ**. Runner CI có thể khác:

- JDK version/vendor và cờ JVM.
- Quyền thực thi process, attach agent hoặc chạy container.
- OS và filesystem case sensitivity.
- Network access, proxy và DNS.
- Múi giờ, locale, thời gian hệ thống.
- CPU contention, chạy test song song và chính sách timeout.
- Quyền truy cập secret; khả năng tải dependency/image từ registry.

Một test tốt cần **độc lập hoặc kiểm soát được** những khác biệt này.

Ví dụ:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);
```

Inject `Clock` thay vì gọi `Instant.now()` trực tiếp giúp test xử lý thời gian ổn định hơn. Đoạn này cần imports `java.time.Clock`, `Instant` và `ZoneOffset`.

Nếu service có async code, inject `Executor` hoặc dùng `Future.get(timeout)`; đừng tăng `Thread.sleep(...)` đến khi CI tình cờ xanh. Nếu test dùng container, xác minh runtime/container permissions thực tế; đừng chỉ dựa vào cấu hình laptop của một developer.

## 20. Độ ổn định: phân biệt flaky test với regression thật

Một bài test đỏ không nhất thiết do mock framework có bug. Những nguyên nhân phổ biến:

| Vấn đề | Dấu hiệu | Sửa theo nguyên nhân |
| --- | --- | --- |
| Verify quá sớm | Thỉnh thoảng “Wanted but not invoked” | Chờ future/latch/completion signal |
| State chia sẻ | Chạy riêng xanh, chạy suite đỏ | Fixture mỗi test, fake reset/khởi tạo mới |
| Dùng static mock sai thread | Test thread stub nhưng worker gọi method thật | DI hoặc scoped mock đúng thread |
| Strict stubbing báo dư | `UnnecessaryStubbingException` | Đưa stubbing vào test thực sự dùng |
| Gọi real method trên spy | HTTP/file I/O bất ngờ | Mock port hoặc `doReturn` khi cần |
| Thời gian/múi giờ | Chỉ đỏ lúc chuyển ngày/DST | Inject `Clock`, dùng giá trị thời gian cụ thể |
| Container khởi tạo chậm | Timeout ở CI | Tách integration suite và timeout đúng mức |
| HTTP stub chưa sẵn sàng | Connection refused | Startup readiness signal, không sleep đoán |
| Test order phụ thuộc nhau | Thứ tự chạy khác gây lỗi | Cô lập state, tránh fixture static mutable |

**Mục tiêu không phải “làm tất cả test xanh” bằng `lenient`, `any()` hoặc tăng timeout.** Mục tiêu là làm test **đỏ vì bug có ý nghĩa**, xanh khi hành vi đúng và không phụ thuộc điều kiện ngẫu nhiên.

## 21. Chi phí bảo trì: cái gì khiến một suite trở nên đắt?

Một test có thể chạy 10 ms nhưng tốn hàng giờ sửa khi refactor. Hãy xem tổng chi phí:

```text
Tổng chi phí =
  Chi phí viết ban đầu
  + Chi phí sửa sau refactor
  + Chi phí debug false positive/false negative
  + Thời gian chạy CI
  + Chi phí nâng JDK/framework
  + Chi phí vận hành dependency test
```

Những dấu hiệu **coupling cao**:

- Stub `client.a().b().c().d()` ở nhiều test service.
- Verify mọi getter, logger call hoặc thứ tự các lời gọi không có quan hệ nghiệp vụ.
- Mock chính service rồi assert method của mock.
- Chạy Spring context cho phép tính thuần.
- Dùng `niceMock`/`lenient`/`any()` rộng để che test hỏng.
- Một nâng cấp JDK yêu cầu thêm nhiều agent hoặc mở module mà suite không có người hiểu.
- Chia sẻ cùng mock, fake hoặc static state giữa các test song song.

**Giảm coupling** thường mang lại lợi ích lớn hơn đổi Mockito sang một DSL mocking khác.

## 22. Ma trận chấm điểm có trọng số: công cụ hỗ trợ thảo luận

Nếu nhóm cần một quyết định có thể giải thích, hãy đánh giá theo **use case cụ thể**. Ví dụ thang điểm:

| Điểm | Ý nghĩa |
| --- | --- |
| 0 | Không đáp ứng tiêu chí hoặc có blocker |
| 1 | Có thể dùng nhưng nhiều rủi ro/công phụ |
| 2 | Đáp ứng với một số điều kiện |
| 3 | Đáp ứng tốt trên stack đang xét |

Các tiêu chí và trọng số minh họa:

| Tiêu chí | Trọng số |
| --- | ---: |
| Đúng mức bằng chứng cần kiểm tra | 30% |
| Dễ bảo trì khi refactor | 25% |
| Tương thích với Java/JUnit/CI | 20% |
| Tốc độ và độ ổn định | 15% |
| Kỹ năng/chi phí vận hành nhóm | 10% |

Với một **unit test service có DI, một phản hồi và một event**, nhóm có thể ghi điểm giả định:

| Phương án | Bằng chứng (30) | Bảo trì (25) | Tương thích (20) | Ổn định (15) | Nhóm (10) | Điểm có trọng số / 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mockito mock | 3 | 3 | 3 | 3 | 3 | 3,00 |
| Fake in-memory | 3 | 2 | 3 | 3 | 2 | 2,65 |
| EasyMock khi nhóm chưa quen | 3 | 2 | 3 | 3 | 1 | 2,55 |
| HTTP stub server cho logic đơn giản | 2 | 2 | 2 | 2 | 2 | 2,00 |

<small>**Các điểm số là giả định phục vụ phương pháp**, không phải benchmark hoặc kết luận phổ quát về các thư viện.</small>

Công thức:

```text
Điểm = Σ (điểm tiêu chí trên thang 0..3 × trọng số)
```

Ví dụ điểm fake: `3×0,30 + 2×0,25 + 3×0,20 + 3×0,15 + 2×0,10 = 2,65`.

**Quan trọng:** Nếu một công cụ **không đáp ứng yêu cầu bắt buộc** (ví dụ CI không chạy được container), hãy loại nó khỏi lựa chọn thực thi **trước khi chấm điểm**. Không dùng điểm cao ở tiêu chí khác để bù cho blocker về bảo mật hoặc khả năng chạy.

Nếu đổi use case thành **kiểm thử JSON/HTTP status của adapter**, HTTP stub có thể dẫn đầu vì độ phù hợp bằng chứng đổi từ 2 lên 3, còn Mockito mock interface không thể kiểm tra wire format. Ma trận là **khuôn thảo luận**, phải cập nhật khi có số đo thực.

## 23. Ba trường hợp điển hình và phương án phù hợp

### Trường hợp A — Service thật có constructor injection

**Bài toán:** tính phí, kiểm tra tồn kho, quyết định gửi notification.

**Phương án:** Mockito hoặc stub lambda; fake nếu có nhiều state.

**Vì sao:** cần chạy logic thật, điều khiển phản hồi dependency, assert kết quả và một vài tác dụng phụ quan trọng. Không cần Spring context, HTTP server hoặc JVM agent riêng cho trường hợp cơ bản.

### Trường hợp B — Legacy service gọi static SDK

**Bài toán:** chưa được sửa production, có code phức tạp cần characterization test trước refactor.

**Phương án ngắn hạn:** scoped static/construction mocking **nếu stack hỗ trợ**; không để lệnh mock tồn tại ngoài scope test.

**Phương án dài hạn:** tạo adapter và port, inject vào service, giữ lại test behavior; xóa dần static mocking khi không còn cần.

**Vì sao:** một test ở đúng ranh giới port sẽ ổn định hơn khi SDK đổi cách khởi tạo client.

### Trường hợp C — Repository/database có yêu cầu transaction

**Bài toán:** kiểm tra unique constraint, rollback hoặc SQL mapping.

**Phương án:** integration test với DB thật hoặc môi trường có semantics đủ gần; container có thể phù hợp nếu CI hỗ trợ.

**Vì sao:** fake `Map` hoặc Mockito repository chỉ kiểm tra ứng xử của service trước các kết quả giả định; chúng không thực thi SQL hoặc transaction.

### Trường hợp D — Adapter HTTP và mã trạng thái

**Bài toán:** parse JSON, header auth, idempotency key, retry/timeout.

**Phương án:** HTTP stub server ở test adapter, thêm contract/sandbox test với dịch vụ thật khi thích hợp.

**Vì sao:** Mockito có thể bảo vệ request DTO ở mức port, nhưng không đảm bảo HTTP client gửi đúng byte/header trên wire.

## 24. Migration từ công cụ legacy: ưu tiên thay ranh giới, không viết lại ồ ạt

Một lộ trình thực dụng:

1. **Khoanh vùng test legacy** có giá trị bảo vệ nghiệp vụ cao: nhận diện kết quả, lỗi, tác dụng phụ được assert.
2. **Ghi lại stack đang chạy**: Java, JUnit, mocking library, agent, Spring, JaCoCo, CI image.
3. **Chạy baseline** và phân biệt test đỏ sẵn, flaky test, test không còn ý nghĩa.
4. **Đặt seam nhỏ** quanh static SDK, constructor hoặc global state (port/factory/adapter).
5. **Viết một test behavior tương đương** ở ranh giới mới bằng Mockito, fake hoặc stub.
6. **So sánh bằng chứng**, không chỉ tổng test: test mới có bắt được bug đã được test cũ bảo vệ không?
7. **Refactor production theo bước nhỏ** để service nhận dependency rõ ràng.
8. **Chuyển test dần**, tránh trộn nhiều mock framework trong một lớp test.
9. **Giữ test adapter/integration riêng** cho cấu trúc SDK/HTTP/DB có thể thay đổi.
10. **Loại bỏ dependency/agent legacy** chỉ sau khi xác minh không còn test hoặc build configuration cần nó.

```mermaid
flowchart LR
    A["Test legacy đang chạy"] --> B["Chọn hành vi cốt lõi cần bảo vệ"]
    B --> C["Tạo seam qua port/adapter"]
    C --> D["Viết test mới ở ranh giới"]
    D --> E["Refactor SUT từng bước"]
    E --> F["So sánh behavior và kiểm tra CI"]
    F --> G["Dọn test/dependency legacy không còn cần"]
```

**Không đổi toàn bộ suite trong một commit chỉ để làm đồng nhất cú pháp**, đặc biệt nếu tool cũ còn có các hành vi classloader/agent mà mock mới không thay thế hoàn toàn. Ưu tiên tính quan sát được và đường lui rõ ràng.

## 25. Khả năng debug và thông báo lỗi là tiêu chí quan trọng

Hai kiểu test có thể bắt cùng một lỗi nhưng khác mức dễ chẩn đoán:

```java
// Rộng: có thể chỉ biết đã có một lời gọi.
verify(inventory).reserve(anyString(), anyInt(), anyString());
```

```java
// Cụ thể: phát hiện sai SKU, quantity hoặc requestId.
verify(inventory).reserve("SKU-1", 2, "op-1");
```

Nếu mục tiêu là đảm bảo port nhận đúng dữ liệu, cách thứ hai có giá trị hơn. Nhưng nếu một test khác đã assert output và việc gọi đúng requestId không thuộc hợp đồng của test hiện tại, verification quá nhiều có thể làm suite rườm rà.

Với DTO lớn, `ArgumentCaptor` của Mockito hoặc `Capture` của EasyMock giúp assert các trường rõ ràng **sau khi SUT chạy**, thay vì một matcher custom dài có thông báo lỗi khó hiểu.

**Một test dễ debug nên trả lời được:**

- Đầu vào là gì?
- Dependency nào được stub và vì sao?
- SUT trả gì hoặc ném lỗi nào?
- Tác dụng phụ nào phải/cấm xảy ra?
- Đã chờ đủ điểm đồng bộ trước khi verify chưa?

Khi không trả lời được, việc thay framework thường không giải quyết tận gốc.

## 26. Bảo mật và tính tuân thủ của môi trường test

Việc chọn công cụ còn chịu các giới hạn mà bảng tính năng không thể hiện:

- **Không gửi dữ liệu nhạy cảm thật** đến dịch vụ ngoài chỉ để test một nhánh.
- Mock token/secret nhưng không ghi chúng vào log khi verification fail.
- Tránh test phụ thuộc network production, tài khoản cloud cá nhân hoặc payment sandbox không được quản lý.
- Nếu cần tải container image, phải phù hợp chính sách registry, license, kiểm tra image và nguồn cung ứng.
- Instrumentation/agent và việc mở module phải tuân thủ chính sách chạy code của tổ chức.
- Dữ liệu test của mỗi suite phải tách biệt để không xóa/đổi dữ liệu ngoài ý muốn.

**Dễ cài không đồng nghĩa an toàn để chạy.** Một công cụ cần quyền cao hoặc network mở rộng có thể không phù hợp cho unit test chạy trên mọi pull request. Hãy đưa constraint này vào quyết định từ đầu.

## 27. Cách kiểm chứng một công cụ trước khi chuẩn hóa cho nhóm

Trước khi ghi vào hướng dẫn nội bộ “mọi test dùng X”, hãy tạo một **proof-of-concept nhỏ** cùng stack:

| Kiểm tra | Kết quả cần ghi lại |
| --- | --- |
| Mock interface đơn giản | Assert output và interaction thành công |
| Mock final/static nếu có nhu cầu thật | Có chạy trên JDK/CI không, cần agent gì? |
| Test exception và strictness | Thông báo lỗi có giúp debug không? |
| JUnit Jupiter lifecycle | Mock được tạo/reset/đóng đúng điểm không? |
| Spring bean override nếu dùng context | Annotation/bean selection đúng phiên bản không? |
| Chạy song song | Có rò rỉ global/static state hoặc race không? |
| CI sạch | Cài dependency/container/image được không? |
| Chạy lại nhiều lượt | Có flaky test hay timeout bất thường không? |
| Nâng cấp minor version mẫu | Cần đổi config nhiều không? |

Những kết quả này là **bằng chứng tại môi trường của nhóm**, tốt hơn so sánh cảm tính bằng ví dụ blog. Nếu một chức năng yêu cầu agent hoặc native access không được CI cho phép, ghi rõ blocker và chọn seam/adapter hoặc test architecture phù hợp.

## 28. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Phương án tốt hơn |
| --- | --- | --- |
| Chọn tool rồi ép mọi test dùng nó | Sai mức kiểm thử | Chọn hợp đồng và ranh giới trước |
| Mock chính SUT | Không chạy business logic | Tạo SUT thật |
| Deep stub mọi chuỗi SDK trong test service | Coupling với cấu trúc SDK | Adapter + port cấp 1 |
| Dùng spy thật cho HTTP/DB | Có thể chạm hạ tầng ngoài | Mock port hoặc HTTP stub/integration có kiểm soát |
| `verifyNoMoreInteractions` ở mọi bài | Khóa implementation vô hại | Verify tác dụng phụ theo hợp đồng |
| `any()` cho mọi tham số | Che lỗi truyền sai dữ liệu | Matcher cụ thể hoặc captor |
| Coi fake Map là database | Bỏ sót SQL/transaction/constraint | Contract/integration test |
| Khởi động full Spring cho mọi phép tính | Chậm và dễ ảnh hưởng cấu hình | Unit test thuần với DI |
| Giữ JUnit4/PowerMock mãi không đánh giá | Rủi ro nâng JDK và kỹ thuật instrumentation | Proof-of-concept, migration dần |
| Đổi toàn bộ EasyMock sang Mockito chỉ vì phong cách | Chi phí lớn, ít bằng chứng mới | Ưu tiên chất lượng test và thống nhất có kế hoạch |
| Dùng `Thread.sleep` để “đợi mock” | Flaky trên CI | Future/latch/condition |
| Chạy test integration trên endpoint production | Rủi ro dữ liệu/bảo mật | Sandbox hoặc hạ tầng test cô lập |
| Tắt strictness hàng loạt khi test đỏ | Che fixture dư và mismatch | Sửa stubbing theo kịch bản |
| Không dọn static mock, thread, server, container | Test sau bị ảnh hưởng | Scope/try-with-resources/cleanup |
| Coi “unit test xanh” là “PSP/DB thật đúng” | Overclaim bằng chứng | Tách các lớp test theo trách nhiệm |

## 29. Bài tập thực hành: chọn công cụ theo bằng chứng

### Phần A — Chẩn đoán ranh giới

Cho một service:

```java
final class OrderSummaryService {
    private final PricingPort prices;
    private final OrderRepository orders;

    OrderSummaryService(
            PricingPort prices,
            OrderRepository orders) {
        this.prices = prices;
        this.orders = orders;
    }

    // Phần business logic được bổ sung trong bài tập.
}
```

Hãy đề xuất hai bộ test:

1. **Unit test service:** mock/stub `PricingPort` và `OrderRepository`, assert tổng tiền và nhánh lỗi.
2. **Integration test repository:** dùng repository/database thật phù hợp để kiểm tra unique constraint và transaction.

Nêu rõ vì sao hai test cung cấp **bằng chứng khác nhau**, và vì sao chúng không phải đối thủ cạnh tranh.

### Phần B — So sánh ba cách test `ReservationService`

1. Viết lại happy path ở mục 9 bằng **lambda stub** cho `InventoryPort`.
2. Viết lại bằng **EasyMock** theo `record → replay → verify`.
3. Dùng **fake `InMemoryInventory`** để kiểm tra hai lần giữ hàng liên tiếp.
4. Trong mỗi cách, giải thích test có phát hiện việc service truyền sai `requestId` hoặc `quantity` không.
5. Thêm test inventory trả `Optional.empty()` và assert **không phát event thành công**.
6. Thêm một test input invalid và kiểm tra **không gọi port** nếu dùng mock.

### Phần C — Mã legacy và môi trường

Một module Java 17 dùng JUnit 4, PowerMock và static SDK. Nhóm muốn chuyển sang Java 21, JUnit Jupiter và chạy CI với quyền giới hạn.

1. Liệt kê thông tin **phải xác minh** trước khi khẳng định PowerMock hoặc Mockito inline phù hợp.
2. Đề xuất một `SdkPort` và adapter để tách static SDK khỏi service.
3. Viết một characterization test cho behavior đang có, **không chỉ verify tên static method**.
4. Chuyển dần một kịch bản sang test service thật với Mockito.
5. Ghi rõ test nào phải giữ ở cấp adapter/contract.
6. Nêu cách kiểm tra CI với agent restrictions, JaCoCo và JPMS.

### Phần D — Ma trận lựa chọn

Với mỗi tình huống sau, chọn **mức test + loại test double + công cụ**:

| Tình huống | Gợi ý hướng suy nghĩ |
| --- | --- |
| Tính phí từ một port thuần | Unit + stub/Mockito |
| Gửi event theo thứ tự nghiệp vụ | Unit + mock và verify đúng thứ tự cần thiết |
| Repository thực có SQL phức tạp | Integration với DB tương thích |
| HTTP adapter có retry và JSON schema | Adapter test + HTTP stub |
| SDK legacy static không sửa được ngay | Scoped static mock tạm; thiết kế seam |
| Nhiều thao tác inventory có state | Fake có state, thêm integration test nếu cần |
| Spring controller cần assert HTTP status | MVC slice, mock service bean đúng version |
| Worker bất đồng bộ gọi external gateway | Inject port/executor, completion signal có timeout |

Sau khi chọn, dùng điểm 0–3 ở mục 22 nhưng **ghi giả định và blocker thực**. Hãy giải thích vì sao một phương án được chọn thay vì chỉ nêu tên thư viện.

### Câu hỏi tự kiểm tra

- Vì sao không so sánh Mockito và Testcontainers như hai thư viện cùng mục đích?
- Khi nào một fake làm test rõ ràng hơn stubbing hàng chục lời gọi?
- Vì sao deep stubs không tự sửa thiết kế có chuỗi SDK nhiều tầng?
- Vì sao static mocking nên có scope và chú ý thread?
- Một mock repository chứng minh được gì về SQL/transaction thật?
- Khi nào cần giữ EasyMock thay vì migration ngay sang Mockito?
- Điều gì khiến một test đỏ khi refactor vô hại?
- Vì sao lựa chọn tool phải xem xét quyền chạy agent/container trong CI?
- Thế nào là bằng chứng đủ mạnh để xóa dependency mocking legacy?
- Vì sao blocker bảo mật hoặc môi trường không được bù trừ bằng điểm số khác?

## 30. Checklist ra quyết định cho một module Java

Trước khi chốt công cụ, hãy kiểm tra:

1. **Mục tiêu kiểm thử:** câu hỏi chính là business logic, interaction, HTTP contract hay SQL?
2. **SUT thật:** test có chạy implementation cần bảo vệ không?
3. **Dependency seam:** SUT có inject được port hay tạo dependency ngầm?
4. **Dữ liệu:** có thể dùng record/DTO thật thay cho mock data object không?
5. **Test double:** stub, fake, mock hay spy phục vụ đúng mục tiêu?
6. **Kết quả:** có assertion cụ thể trước khi chỉ verify tương tác?
7. **Tương tác:** chỉ kiểm chứng những side effect/thứ tự có ý nghĩa?
8. **Độ sâu:** test service có đang biết quá sâu về API SDK không?
9. **Tương thích:** JDK, JUnit, Spring và mocking version đã xác minh thực tế?
10. **Instrumentation:** cần agent, attach API hoặc `--add-opens` không?
11. **Hạ tầng:** CI có runtime container/network, image registry và quyền phù hợp?
12. **Tốc độ:** context/container có thực sự cần ở mức test này?
13. **Cô lập:** resource, state, thread và clock được quản lý đúng vòng đời?
14. **Chẩn đoán:** lỗi test có chỉ ra giá trị/hợp đồng sai rõ ràng?
15. **Bảo trì:** refactor không đổi behavior có phải sửa hàng loạt test không?
16. **Người sở hữu:** nhóm có kỹ năng và thời gian duy trì công cụ?
17. **Migration:** nếu đang dùng công cụ legacy, có kế hoạch từng bước và rollback?
18. **Khoảng trống:** những gì mock không chứng minh đã có test khác chịu trách nhiệm?

Nếu một công cụ chỉ khiến phần **Arrange ngắn hơn** nhưng tăng coupling, yêu cầu quyền instrumentation khó đáp ứng hoặc làm test không phản ánh hợp đồng, đó không phải lựa chọn tốt chỉ vì cú pháp đẹp.

## 31. Tổng kết

**Lựa chọn công cụ mocking phải bắt đầu từ thiết kế và loại bằng chứng cần kiểm thử.** Mockito phù hợp cho nhiều unit test Java có dependency injection; EasyMock vẫn có giá trị trong suite record/replay ổn định; stub Java và fake in-memory đơn giản đôi khi dễ bảo trì hơn cả hai. HTTP stub server và Testcontainers phục vụ các mức kiểm thử khác, không thể bị thay thế hoàn toàn bằng việc mock interface.

Với mã legacy, scoped static/constructor mocking hoặc công cụ instrumentation cũ có thể giúp xây characterization test trong ngắn hạn, nhưng **adapter, port và constructor injection** thường giúp test nghiệp vụ bền vững hơn. Khi thay đổi Java/JUnit/Spring, hãy xác minh tương thích trên **môi trường CI thật**, nhất là các yêu cầu về agent, module, container và thread scope.

Thước đo cuối cùng không phải số mock hay số dòng `when(...)`, mà là: **test có phát hiện lỗi nghiệp vụ đúng lúc, ít đỏ vì refactor vô hại, chạy ổn định trong môi trường triển khai và được nhóm bảo trì lâu dài hay không?**
