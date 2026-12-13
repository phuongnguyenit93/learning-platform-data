# `getAllValues` để kiểm tra dữ liệu của nhiều lần gọi

Khi một service gọi cùng một cộng tác viên nhiều lần, chỉ kiểm tra lời gọi cuối cùng có thể bỏ sót dữ liệu sai ở những lần trước. Mockito cung cấp `ArgumentCaptor<T>` để thu đối số đã được truyền cho mock; trong đó **`getAllValues()` trả về danh sách các giá trị đã capture**, phù hợp để kiểm tra toàn bộ chuỗi dữ liệu mà đơn vị được kiểm thử (*system under test* — SUT) đã gửi đi.

Chẳng hạn, một service xử lý ba yêu cầu giữ hàng, chấp nhận hai yêu cầu và từ chối một yêu cầu. Ta muốn biết: service có phát đúng **hai sự kiện** không, nội dung của từng sự kiện có chính xác không, và thứ tự phát sự kiện có tuân theo hợp đồng không? `getAllValues()` giúp trả lời những câu hỏi đó sau khi đã xác minh tương tác.

Bài học thuộc chương **Thu thập tham số** của module thực hành Mockito trong unit test Java. Trọng tâm là kết hợp `verify(..., times(n))`, `captor.capture()` và `getAllValues()`; phân biệt với `getValue()`, xử lý nhiều đối số, hiểu các giới hạn với varargs/đối tượng mutable và tránh xác minh quá mức khiến test dễ vỡ khi refactor.

## 1. Vấn đề: một mock được gọi nhiều lần

Giả sử một `ReservationBatchService` gửi sự kiện tới `ReservationEventSink` sau mỗi lần giữ hàng thành công:

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["ReservationBatchService<br/>SUT thật"]
    S --> I["InventoryPort<br/>Mockito mock"]
    S --> E["ReservationEventSink<br/>Mockito mock"]
    E -. "production" .-> M["Message broker / outbox"]
    I -. "production" .-> A["Inventory API"]
    E --> C["ArgumentCaptor<br/>thu từng ReservationEvent"]
    C --> L["getAllValues()<br/>List&lt;ReservationEvent&gt;"]
~~~

Nếu service gọi:

~~~java
sink.publish(new ReservationEvent("O-1", "SKU-A", 2));
sink.publish(new ReservationEvent("O-3", "SKU-C", 3));
~~~

ta có thể dùng một captor để thu **cả hai** đối số `ReservationEvent` trong một lần verification:

~~~java
ArgumentCaptor<ReservationEvent> events =
    ArgumentCaptor.forClass(ReservationEvent.class);

verify(sink, times(2)).publish(events.capture());

List<ReservationEvent> published = events.getAllValues();
~~~

`published` chứa dữ liệu từ hai lời gọi khớp, theo thứ tự được capture trong ngữ cảnh verification này. Các dòng trên minh họa cú pháp; chúng phải chạy **sau khi** SUT thực sự gọi `sink.publish(...)`. Mockito không tự ghi message broker thật, và captor không chứng minh hạ tầng ngoài JVM đã nhận sự kiện.

## 2. `getValue()` và `getAllValues()` khác nhau thế nào?

| API | Nội dung trả về | Khi nên dùng |
| --- | --- | --- |
| `captor.capture()` | Đăng ký việc thu đối số trong lời gọi Mockito. | Đặt **bên trong** `verify(mock).method(captor.capture())`. |
| `captor.getValue()` | Giá trị **cuối cùng** được capture. | Khi xác minh một lời gọi, hoặc chủ đích chỉ quan tâm đối số cuối. |
| `captor.getAllValues()` | `List<T>` chứa **toàn bộ** giá trị được captor ghi nhận. | Khi method đã được gọi nhiều lần và cần kiểm tra cả chuỗi đối số. |

Ví dụ giả định captor đã thu lần lượt ba chuỗi `"A"`, `"B"`, `"C"`:

~~~java
String last = captor.getValue();           // "C"
List<String> all = captor.getAllValues();  // ["A", "B", "C"]
~~~

Đây là minh họa kết quả **sau khi capture**, không phải code tự chạy với captor chưa được khởi tạo. `getValue()` không trả lần gọi đầu hoặc một đại diện ngẫu nhiên; với nhiều giá trị, nó trả **giá trị cuối đã capture**. Nếu chưa có giá trị nào được capture, gọi `getValue()` không có dữ liệu hợp lệ để trả và Mockito có thể ném exception.

**Nguyên tắc quan trọng:** `capture()` đăng ký một matcher của Mockito, không tạo dữ liệu kiểm thử. Không được gọi `captor.capture()` để lấy một đối tượng rồi đưa vào SUT hoặc đưa vào `assertEquals` như expected value. Hãy lấy dữ liệu bằng `getAllValues()` **sau verification**.

## 3. Service mẫu: nhận ba yêu cầu và phát hai sự kiện

Ta sử dụng Java 17+ với `record` để các đối tượng dữ liệu bất biến và có `equals` theo giá trị. Các kiểu bên dưới là ví dụ thuộc cùng package; trong dự án thật có thể tách file theo quy ước Java.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface ReservationEventSink {
    void publish(ReservationEvent event);
}

record ReservationLine(String orderId, String sku, int quantity) {}

record ReservationEvent(String orderId, String sku, int quantity) {}

record BatchResult(int accepted, int rejected) {}

final class ReservationBatchService {
    private final InventoryPort inventory;
    private final ReservationEventSink sink;

    ReservationBatchService(InventoryPort inventory, ReservationEventSink sink) {
        this.inventory = Objects.requireNonNull(inventory);
        this.sink = Objects.requireNonNull(sink);
    }

    BatchResult process(List<ReservationLine> lines) {
        Objects.requireNonNull(lines, "lines");
        int accepted = 0;
        int rejected = 0;

        // Hợp đồng minh họa: xử lý theo thứ tự của danh sách đầu vào.
        for (ReservationLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException("Số lượng phải dương");
            }

            String sku = Objects.requireNonNull(line.sku(), "sku")
                .trim()
                .toUpperCase(Locale.ROOT);

            if (sku.isEmpty()) {
                throw new IllegalArgumentException("SKU không hợp lệ");
            }

            if (inventory.reserve(sku, line.quantity())) {
                sink.publish(
                    new ReservationEvent(line.orderId(), sku, line.quantity())
                );
                accepted++;
            } else {
                rejected++;
            }
        }

        return new BatchResult(accepted, rejected);
    }
}
~~~

Với dữ liệu đầu vào theo thứ tự `O-1`, `O-2`, `O-3`:

- `O-1` có đủ hàng, service phát sự kiện cho `SKU-A`.
- `O-2` hết hàng, service không phát sự kiện.
- `O-3` có đủ hàng, service phát sự kiện cho `SKU-C`.

**Kết quả công khai** phải là `BatchResult(2, 1)`. **Tác động nghiệp vụ** phải là hai lời gọi `sink.publish(...)` mang đúng dữ liệu cho `O-1` và `O-3`, theo thứ tự các yêu cầu được xử lý trong ví dụ.

## 4. Bài test hoàn chỉnh với `times(2)` và `getAllValues()`

Ví dụ dùng **JUnit Jupiter (JUnit 5)** và Mockito. `MockitoExtension` khởi tạo hai mock trước mỗi test. SUT được tạo trực tiếp bằng constructor để rõ mock nào được truyền vào.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationBatchServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEventSink sink;

    @Test
    void nhieuYeuCauThiThuDuHaiSuKienDungThuTu() {
        // Arrange: dữ liệu đầu vào thật, không phải matcher.
        List<ReservationLine> lines = List.of(
            new ReservationLine("O-1", " sku-a ", 2),
            new ReservationLine("O-2", "SKU-B", 1),
            new ReservationLine("O-3", "sku-c", 3)
        );

        when(inventory.reserve("SKU-A", 2)).thenReturn(true);
        when(inventory.reserve("SKU-B", 1)).thenReturn(false);
        when(inventory.reserve("SKU-C", 3)).thenReturn(true);

        ReservationBatchService service =
            new ReservationBatchService(inventory, sink);

        // Act: gọi logic thật của SUT.
        BatchResult result = service.process(lines);

        // Assert: đầu ra công khai của batch.
        assertEquals(new BatchResult(2, 1), result);

        // Verify: đúng hai sự kiện được chuyển đến cổng phát.
        ArgumentCaptor<ReservationEvent> captor =
            ArgumentCaptor.forClass(ReservationEvent.class);
        verify(sink, times(2)).publish(captor.capture());

        // Assert toàn bộ dữ liệu đã chuyển qua ranh giới này.
        assertIterableEquals(
            List.of(
                new ReservationEvent("O-1", "SKU-A", 2),
                new ReservationEvent("O-3", "SKU-C", 3)
            ),
            captor.getAllValues()
        );
    }
}
~~~

Tại sao kiểm tra cả hai phía?

1. `assertEquals(new BatchResult(2, 1), result)` chứng minh service trả **số lượng thành công/thất bại đúng**.
2. `verify(sink, times(2)).publish(captor.capture())` chứng minh có **đúng hai lời gọi publish** và yêu cầu Mockito thu từng đối số.
3. `assertIterableEquals(expected, captor.getAllValues())` chứng minh **cả hai payload** đúng, không chỉ payload cuối.
4. `record` cho phép so sánh các event theo giá trị; `assertIterableEquals` giữ ý nghĩa **thứ tự** vì hợp đồng ví dụ quy định phát theo thứ tự đầu vào.

Trong kịch bản này, ta không cần thêm `verify(inventory).reserve(...)` cho từng dòng: stubbing cộng kết quả/các sự kiện đã thể hiện hành vi chính. Nếu **đúng thứ tự gọi giữ hàng** cũng là hợp đồng riêng, hãy kiểm thử nó trong kịch bản phù hợp; đừng xác minh chỉ vì Mockito cho phép.

### Khi `times(n)` là điều kiện có ý nghĩa

`times(2)` phù hợp vì kết quả batch chấp nhận đúng hai yêu cầu và mỗi yêu cầu được chấp nhận phải phát một sự kiện. Nó không chỉ là chi tiết vòng lặp; nó là một phần của **quy tắc một sự kiện cho mỗi yêu cầu thành công**.

Nếu số lần không cố định và không phải hợp đồng, có thể dùng verification phù hợp hơn, chẳng hạn `atLeastOnce()`, rồi kiểm tra dữ liệu thu được theo yêu cầu. Tuy nhiên, đừng nới lỏng số lần nếu làm thế có thể bỏ lọt các sự kiện trùng lặp ngoài dự kiến.

## 5. Kiểm tra toàn bộ danh sách sau khi capture

Có nhiều cách kiểm tra danh sách `getAllValues()`; lựa chọn phụ thuộc vào tính chất nghiệp vụ cần bảo vệ.

### So sánh toàn bộ khi thứ tự quan trọng

~~~java
List<ReservationEvent> actualEvents = captor.getAllValues();

assertIterableEquals(
    List.of(
        new ReservationEvent("O-1", "SKU-A", 2),
        new ReservationEvent("O-3", "SKU-C", 3)
    ),
    actualEvents
);
~~~

Vì đây là `List` có thứ tự, cách so sánh này sẽ thất bại nếu sự kiện bị đảo chỗ. Đó là điều mong muốn **chỉ khi** service cam kết xử lý/phát theo thứ tự.

### Kiểm tra thuộc tính riêng của từng phần tử

Nếu chỉ muốn chẩn đoán một vài trường:

~~~java
List<ReservationEvent> events = captor.getAllValues();

assertEquals(2, events.size());
assertEquals("O-1", events.get(0).orderId());
assertEquals("SKU-A", events.get(0).sku());
assertEquals(3, events.get(1).quantity());
~~~

Cách này hữu ích khi object có nhiều thuộc tính, nhưng có thể dài và khiến test bỏ sót một số phần tử. Nếu model là `record` nhỏ, so sánh toàn bộ danh sách như ở test chính thường rõ nghĩa hơn.

### Khi thứ tự không phải hợp đồng

Với service chạy song song, không nên mặc định thứ tự event được bảo đảm. Có thể so sánh **tập hợp đa phần tử** (*multiset*): các phần tử và **số lần xuất hiện** phải giống nhau, nhưng thứ tự không quan trọng.

Một cách dùng JUnit mà không cần thêm thư viện assertion là đếm tần suất:

~~~java
import static java.util.stream.Collectors.counting;
import static java.util.stream.Collectors.groupingBy;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import java.util.function.Function;

// Đặt trong test sau verification và capture thành công.
List<ReservationEvent> expected = List.of(
    new ReservationEvent("O-1", "SKU-A", 2),
    new ReservationEvent("O-3", "SKU-C", 3)
);

Map<ReservationEvent, Long> expectedCounts =
    expected.stream().collect(
        groupingBy(Function.identity(), counting())
    );

Map<ReservationEvent, Long> actualCounts =
    captor.getAllValues().stream().collect(
        groupingBy(Function.identity(), counting())
    );

assertEquals(expectedCounts, actualCounts);
~~~

**Không chỉ so sánh `Set`** nếu event trùng lặp có ý nghĩa: `Set` sẽ làm mất số lần xuất hiện và có thể bỏ lọt việc phát hai event giống nhau thay vì một. Với AssertJ (nếu dự án đã dùng), `containsExactlyInAnyOrder(...)` là một cách diễn đạt gọn hơn; đây là công cụ assertion, không phải tính năng riêng của Mockito.

## 6. `@Captor` giúp giảm mã khởi tạo lặp lại

Thay vì tự viết `ArgumentCaptor.forClass(...)` trong mỗi test, Mockito hỗ trợ annotation `@Captor`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationBatchWithCaptorAnnotationTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEventSink sink;

    @Captor ArgumentCaptor<ReservationEvent> events;

    @Test
    void layDuocDanhSachSuKienDaPhat() {
        when(inventory.reserve("SKU-X", 1)).thenReturn(true);
        when(inventory.reserve("SKU-Y", 2)).thenReturn(true);

        ReservationBatchService service =
            new ReservationBatchService(inventory, sink);

        BatchResult result = service.process(List.of(
            new ReservationLine("O-X", "SKU-X", 1),
            new ReservationLine("O-Y", "SKU-Y", 2)
        ));

        assertEquals(new BatchResult(2, 0), result);

        verify(sink, times(2)).publish(events.capture());
        assertEquals(
            List.of(
                new ReservationEvent("O-X", "SKU-X", 1),
                new ReservationEvent("O-Y", "SKU-Y", 2)
            ),
            events.getAllValues()
        );
    }
}
~~~

`@Captor` **không tự thu đối số**: vẫn phải truyền `events.capture()` vào lời gọi được verify. `MockitoExtension` khởi tạo field `@Captor` cùng các field `@Mock`. Nếu không dùng extension hoặc cách khởi tạo annotation tương ứng, field có thể vẫn là `null`.

**Khi nào chọn?** Với một bài test đơn lẻ, `forClass(...)` ngay trong test cho thấy captor thuộc kịch bản nào. Nếu cả test class thường xuyên dùng captor cùng kiểu, `@Captor` có thể giảm lặp. Dù dùng cách nào, hãy tránh chia sẻ captor có lịch sử ghi nhận giữa các kịch bản độc lập.

## 7. Một method có nhiều tham số: dùng hai captor hoặc một record

Giả sử cổng thông báo nhận hai tham số riêng:

~~~java
interface NotificationPort {
    void send(String recipientId, String templateCode);
}
~~~

SUT lần lượt gọi:

~~~java
notifier.send("C-1", "WELCOME");
notifier.send("C-2", "REMINDER");
~~~

Sau khi chạy SUT thật, có thể thu từng vị trí đối số bằng **hai captor độc lập**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import org.mockito.ArgumentCaptor;

// Đặt trong test sau khi notifier đã nhận hai lời gọi.
ArgumentCaptor<String> recipients =
    ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> templates =
    ArgumentCaptor.forClass(String.class);

verify(notifier, times(2)).send(
    recipients.capture(),
    templates.capture()
);

assertEquals(
    List.of("C-1", "C-2"),
    recipients.getAllValues()
);
assertEquals(
    List.of("WELCOME", "REMINDER"),
    templates.getAllValues()
);
~~~

Mỗi danh sách chứa dữ liệu từ **một vị trí tham số** của các lời gọi khớp. Với cùng một verification và hai lời gọi bình thường, phần tử chỉ số `i` trong danh sách người nhận tương ứng với phần tử chỉ số `i` trong danh sách template.

Nếu các trường phải luôn được xử lý như một **đơn vị nghiệp vụ**, API nhận một record `Notification(recipientId, templateCode)` có thể làm cả production lẫn unit test dễ đọc hơn: chỉ cần một captor `ArgumentCaptor<Notification>`. Tuy vậy, không nên thay đổi chữ ký production chỉ để giảm một dòng test.

**Tránh dùng chung một captor cho hai vị trí chỉ vì chúng đều là `String`.** Điều đó sẽ trộn hai loại dữ liệu vào một danh sách, làm mất ý nghĩa “danh sách người nhận” và “danh sách template”.

## 8. `getAllValues()` với nhiều verification và phương thức varargs

### Một captor được dùng qua nhiều verification

Một captor có thể tiếp tục ghi nhận các giá trị trong nhiều verification. `getAllValues()` sẽ trả về **những gì captor đó đã ghi**, không tự giới hạn về một method hoặc một kịch bản nghiệp vụ.

Vì vậy:

- Ưu tiên tạo **captor mới cho từng mục tiêu kiểm tra**.
- Khi muốn thu toàn bộ các lần gọi tới cùng một method, thường dùng **một lần** `verify(mock, times(n)).method(captor.capture())`.
- Không dùng lại captor cho những lần verify không liên quan rồi coi `getAllValues()` là một bản ghi lịch sử tổng quát của mọi lời gọi trên mock.
- Không giả định vị trí các phần tử đại diện cho thứ tự thời gian toàn cục nếu dữ liệu được gom qua nhiều verification riêng biệt.

`getAllValues()` là danh sách **đối số được capture**, không phải API truy vấn toàn bộ lịch sử mock. Cơ chế verification quyết định lời gọi nào được xem xét và giá trị nào được thu.

### Phương thức varargs

Xét method có tham số biến độ dài:

~~~java
interface TagPublisher {
    void publish(String... tags);
}
~~~

Với varargs, tài liệu Mockito mô tả `getAllValues()` là cách lấy **các giá trị được capture từ nhiều lời gọi**, bao gồm trường hợp các phần tử varargs được tổng hợp vào một danh sách. Vì vậy, đừng mặc định `getAllValues()` luôn giữ nguyên ranh giới `["A", "B"]` của lần gọi thứ nhất và `["C"]` của lần gọi thứ hai.

Việc capture từng phần tử hay toàn bộ mảng varargs còn phụ thuộc kiểu captor và API/phiên bản Mockito. Nếu test cần bảo vệ **các nhóm tham số theo từng lần gọi**, hãy lựa chọn captor có kiểu phù hợp hoặc thiết kế API nhận một đối tượng request/record rõ nghĩa, rồi kiểm tra dựa trên hợp đồng cụ thể. Đừng áp dụng một đoạn captor varargs viết cho phiên bản Mockito khác mà chưa kiểm chứng ngữ nghĩa.

## 9. Hai bẫy đặc biệt: đối tượng mutable và thứ tự không xác định

### Captor giữ tham chiếu, không chụp ảnh trạng thái

Giả sử một service tái sử dụng **cùng một đối tượng mutable** `event`:

~~~java
// Minh họa rủi ro:
// event.setStatus("FIRST");
// sink.publish(event);
// event.setStatus("SECOND");
// sink.publish(event);
~~~

Captor có thể thu **cùng một tham chiếu** ở hai lần gọi. Khi sau đó kiểm tra `getAllValues()`, cả hai phần tử đều có thể phản ánh **trạng thái mới nhất** của object, không phản ánh lần lượt `FIRST` rồi `SECOND` như một snapshot.

Vì thế:

- Ưu tiên truyền immutable object (ví dụ `record`) tại ranh giới phát sự kiện.
- Không dựa vào captor để “đóng băng” nội dung mutable tại thời điểm mock nhận lời gọi.
- Nếu hợp đồng đòi hỏi snapshot dữ liệu tại lúc gửi, hãy thiết kế/copy dữ liệu một cách rõ ràng và kiểm thử ở mức phù hợp.

### Đừng ép thứ tự của hệ thống bất đồng bộ

Trong test đồng bộ của `ReservationBatchService`, thứ tự input được bảo đảm bởi vòng lặp. Với dịch vụ bất đồng bộ hoặc nhiều thread, thứ tự lời gọi có thể phụ thuộc scheduling.

Khi thứ tự không thuộc hợp đồng, `assertIterableEquals(...)` có thể gây test *flaky*. Hãy kiểm tra tập dữ liệu đúng và số lần xuất hiện, thay vì suy luận rằng event thứ nhất luôn đến từ task thứ nhất. Nếu cần thứ tự tuyệt đối theo yêu cầu, hãy thiết kế cơ chế bảo đảm thứ tự và có test riêng cho cơ chế đó.

## 10. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể gặp | Cách xử lý |
| --- | --- | --- |
| `getAllValues()` rỗng | Chưa capture, gọi quá sớm hoặc verification không chạy. | Gọi SUT thật trước; dùng `verify(...).method(captor.capture())` rồi mới đọc danh sách. |
| `getValue()` chỉ trả event cuối | API này chỉ trả giá trị cuối đã capture. | Dùng `getAllValues()` để kiểm tra toàn bộ các lần gọi. |
| `Wanted 2 times but was 1 time` | SUT phát thiếu event hoặc điều kiện test không như dự kiến. | Kiểm tra kịch bản, stubbing và quy tắc “một event cho mỗi yêu cầu thành công”. |
| `Wanted 2 times but was 3 times` | SUT phát thừa hoặc lặp event. | Đừng thay bằng `atLeast(2)` nếu phát trùng là lỗi nghiệp vụ. |
| `ArgumentCaptor.capture()` bị dùng làm dữ liệu | `capture()` là matcher, không phải bộ tạo object. | Đặt `capture()` trong verification; dùng dữ liệu thật khi gọi SUT. |
| Nội dung event của các lần gọi đều giống trạng thái cuối | Captor giữ tham chiếu tới object mutable đã bị sửa. | Dùng immutable payload hoặc bảo đảm copy dữ liệu đúng thời điểm. |
| Thứ tự assertion thỉnh thoảng sai | Service phát bất đồng bộ và không có cam kết thứ tự. | So sánh không phụ thuộc thứ tự và vẫn bảo toàn số lần xuất hiện. |
| `@Captor` là `null` | Chưa bật `MockitoExtension` hoặc khởi tạo annotation. | Cấu hình extension hoặc dùng `ArgumentCaptor.forClass(...)`. |
| Test gãy khi refactor dù hành vi đúng | Verify số lần/thứ tự không thuộc hợp đồng. | Thu hẹp verification vào tác động và payload nghiệp vụ. |
| Test pass nhưng message broker/database thật lỗi | Mockito chỉ ghi nhận lời gọi lên mock. | Viết integration/contract test cho adapter và hạ tầng thật. |

### `ArgumentCaptor` hay `argThat` / `eq`?

Ba cách đều có chỗ dùng:

~~~java
// 1. Đối tượng kỳ vọng đã biết, equals phù hợp:
verify(sink).publish(
    new ReservationEvent("O-1", "SKU-A", 2)
);

// 2. Chỉ một điều kiện ngắn cần kiểm tra:
verify(sink).publish(
    org.mockito.ArgumentMatchers.argThat(
        event -> event != null && event.quantity() > 0
    )
);

// 3. Nhiều lần gọi, cần xem toàn bộ payload:
verify(sink, times(2)).publish(captor.capture());
List<ReservationEvent> events = captor.getAllValues();
~~~

Đây là **ba cách kiểm chứng thay thế**, không phải ba dòng bắt buộc chạy trong cùng bài test. Nếu chỉ có một lời gọi và một giá trị kỳ vọng, `verify(mock).method(expected)` thường ngắn và rõ hơn captor. Dùng `getAllValues()` khi **bản thân tập hợp nhiều đối số** là điều cần chứng minh.

## 11. Bài tập: kiểm tra nhiều lần phát thông báo

Một `ReminderService` duyệt danh sách hóa đơn quá hạn và gọi:

~~~java
interface ReminderGateway {
    void send(Reminder reminder);
}

record Reminder(String invoiceId, String customerId, int overdueDays) {}
~~~

Giả sử service đã gửi thông báo cho ba hóa đơn quá hạn, nhưng bỏ qua hóa đơn chưa đến hạn.

**Yêu cầu thực hành:**

1. Tạo `ArgumentCaptor<Reminder>` cho `ReminderGateway.send(...)`.
2. Dùng `verify(gateway, times(3))` cùng `captor.capture()` để thu đối số.
3. Dùng `getAllValues()` xác nhận mỗi `invoiceId`, `customerId` và `overdueDays` đúng với yêu cầu.
4. Nếu service không cam kết thứ tự, thay assertion thứ tự bằng so sánh đa tập có bảo toàn số lần xuất hiện.
5. Giải thích vì sao `captor.getValue()` không đủ và vì sao không nên dùng `capture()` để tạo object `Reminder` đầu vào.

**Khung mã tham khảo**, dùng sau khi SUT thật đã gọi mock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Reminder> captor =
    ArgumentCaptor.forClass(Reminder.class);

verify(gateway, times(3)).send(captor.capture());

List<Reminder> actual = captor.getAllValues();
assertEquals(3, actual.size());

// Viết thêm assertion với ba đối tượng Reminder kỳ vọng
// theo hợp đồng về thứ tự của ReminderService.
~~~

Đoạn này là **khung minh họa đặt trong một phương thức test** đã khởi tạo và thực thi `ReminderService` cùng mock `gateway`. Các tên hóa đơn và khách hàng cụ thể nên đến từ dữ liệu test của kịch bản, không lấy từ matcher của Mockito.

## 12. Checklist áp dụng `getAllValues()` đúng mục tiêu

1. **SUT thật:** Test đã chạy logic thực của service, không chỉ gọi trực tiếp mock để kiểm tra Mockito?
2. **Đúng mock:** Đối tượng được `verify` có chính là cộng tác viên SUT nhận qua constructor?
3. **Đúng method:** `capture()` nằm trong lời gọi method được verify, không nằm trong input/fixture/assertion?
4. **Đủ lần gọi:** `times(n)` có thể hiện quy tắc nghiệp vụ, hay chỉ là số vòng lặp của implementation?
5. **Đúng dữ liệu:** `getAllValues()` được đọc **sau verification**, rồi so sánh từng payload cần thiết?
6. **Đúng thứ tự:** Nếu assert thứ tự, hợp đồng có thực sự cam kết thứ tự đó?
7. **Đúng số lần xuất hiện:** Nếu bỏ qua thứ tự, có vẫn phát hiện event bị lặp hoặc bị thiếu?
8. **Đúng tính bất biến:** Payload có bị sửa sau khi mock nhận, khiến captor không phản ánh trạng thái lúc gọi?
9. **Không trộn mục tiêu:** Có dùng captor riêng cho từng vị trí tham số hoặc mỗi mục tiêu verification độc lập?
10. **Không kiểm tra dư:** Có thể dùng `verify(expected)` trực tiếp thay captor nếu chỉ quan tâm một lời gọi?
11. **Đúng ranh giới kiểm thử:** Test unit này có xác nhận yêu cầu gửi đi, còn adapter thật có bài kiểm thử tích hợp khi cần?

**Ghi nhớ:** `ArgumentCaptor.getAllValues()` cho phép kiểm tra **toàn bộ dữ liệu từ nhiều lời gọi đã được capture**, thay vì chỉ quan sát lần cuối qua `getValue()`. Hãy dùng `verify(..., times(n)).method(captor.capture())` sau khi chạy SUT, rồi so sánh danh sách với dữ liệu kỳ vọng theo đúng hợp đồng về nội dung, số lượng và thứ tự. Captor giúp quan sát tác động trên mock; còn chất lượng unit test đến từ việc chọn **đúng tương tác cần bảo vệ**, tránh tạo bài test dễ vỡ khi refactor.

