# Kiểm thử chạy lại không làm tăng sai số lượng hoặc tác dụng phụ

## 1. Vì sao phải kiểm thử khả năng chạy lại?

Trong pipeline xử lý dữ liệu, một bản ghi có thể được xử lý nhiều lần dù nghiệp vụ chỉ phát sinh một lần: job batch bị khởi động lại, consumer nhận lại message sau khi mất kết nối, tác vụ phân tán được retry, hoặc checkpoint/offset chưa kịp xác nhận. Nếu mỗi lần chạy đều cộng thêm vào bộ đếm, cộng dồn số lượng hoặc gọi dịch vụ bên ngoài, dữ liệu sẽ bị **đếm trùng** và hệ thống có thể gửi thông báo, ghi sổ hoặc kích hoạt hành động lặp lại.

Bài học thuộc chương **Kiểm thử** của module **DATA_PROCESSING**: thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời hiểu batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và cách kiểm chứng kết quả. Trọng tâm ở đây là tạo được **bằng chứng bằng kiểm thử** rằng việc xử lý lại cùng đầu vào không làm tăng sai số lượng hay tác dụng phụ.

Sau bài này, người học cần có thể:

- Phân biệt số bản ghi đầu vào, số sự kiện nghiệp vụ duy nhất, tổng số lượng nghiệp vụ và số lần phát sinh tác dụng phụ.
- Định nghĩa được khóa nhận diện sự kiện, quy tắc xử lý trùng và các bất biến khi replay.
- Viết kiểm thử Java cho chạy lặp lại, đảo thứ tự, trùng lặp trong batch và dữ liệu có cùng ID nhưng khác nội dung.
- Xác định các lỗ hổng khi retry sau lỗi, khởi động lại tiến trình, xử lý đồng thời hoặc gọi hệ thống bên ngoài.

## 2. Định nghĩa đúng điều cần bảo toàn

**Tính lũy đẳng (idempotency)** có nghĩa là áp dụng cùng một thao tác hợp lệ nhiều lần phải cho kết quả nghiệp vụ tương đương với áp dụng một lần. Với trạng thái xử lý `S` và lô đầu vào `B`, ta mong muốn:

~~~text
process(process(S, B), B) == process(S, B)
~~~

Dấu `==` ở đây là **tương đương về trạng thái và tác dụng phụ quan sát được**, không nhất thiết giống thời gian chạy, số lượt đọc message hay số dòng log chẩn đoán.

Ví dụ đầu vào đã chuẩn hóa:

| eventId | sku | quantity | Ghi chú |
| --- | --- | ---: | --- |
| E01 | A | 2 | Sự kiện thứ nhất |
| E02 | A | 3 | Sự kiện thứ hai |
| E03 | B | 1 | Sự kiện thứ ba |
| E02 | A | 3 | Bản phát lại của E02 |

Kết quả đúng sau một lần chạy và sau mọi lần replay của cùng lô:

| Chỉ tiêu nghiệp vụ | Giá trị đúng | Điều cần kiểm tra |
| --- | ---: | --- |
| Số dòng đầu vào đọc được ở một lượt | 4 | Có thể tiếp tục tăng theo số lượt retry; chỉ là chỉ số vận hành |
| Số sự kiện duy nhất đã chấp nhận | 3 | Không tăng sau replay |
| Tổng số lượng SKU A | 5 | Không được thành 10, 15… |
| Tổng số lượng SKU B | 1 | Không được tăng từ 1 lên 2… |
| Số yêu cầu thông báo được tạo | 3 | Không tạo thêm khi xử lý lại cùng ID |

Điểm dễ nhầm: **số lần xử lý vật lý** có thể tăng khi retry; điều cần bảo vệ là **số lượng nghiệp vụ** và **tác dụng phụ nghiệp vụ**. Một metric `messages_consumed_total` tăng trong lần replay không phải lỗi lũy đẳng; một metric `orders_accepted_total` hoặc bảng tổng hợp nghiệp vụ bị cộng lần thứ hai mới là lỗi.

### Khóa nhận diện sự kiện phải ổn định

Thông thường khóa dedup là `(nguồn, tenant, eventId)` hoặc một định danh tương đương do producer cấp, có cùng giá trị khi gửi lại. Không tự dùng vị trí trong list, thời điểm nhận hoặc UUID mới tạo ở consumer: những giá trị này thay đổi giữa các lần retry.

Khóa định danh **sự kiện**, không chỉ định danh đối tượng. Hai giao dịch mua cùng một SKU là hai sự kiện hợp lệ; dùng `sku` làm khóa sẽ làm mất dữ liệu thật. Ngược lại, hai bản ghi có cùng `eventId` nhưng nội dung nghiệp vụ khác nhau là **xung đột dữ liệu**, cần phát hiện và xử lý có chủ đích. Trước khi so khóa hoặc so payload, cần có hợp đồng chuẩn hóa nhất quán: định dạng ID, khoảng trắng, kiểu số, phiên bản schema, timezone và đơn vị đo.

## 3. Những kiểu cài đặt dễ làm sai số lượng

Giả sử luồng xử lý cộng ngay mỗi dòng vào tổng hiện có:

~~~java
for (OrderEvent event : batch) {
    totals.merge(event.sku(), event.quantity(), Integer::sum);
    sendNotification(event.eventId());
}
~~~

Nếu chạy lại, tổng vẫn bị cộng và thông báo vẫn gửi vì code không nhận diện các sự kiện từng chấp nhận. Đưa đoạn cộng dồn vào `Stream.forEach` không làm thay đổi bản chất lỗi.

Một sai lầm khác là chỉ loại trùng **trong một lượt xử lý**:

~~~java
List<OrderEvent> uniqueInThisRun = batch.stream()
        .distinct()
        .toList();
~~~

`distinct()` dựa trên `equals/hashCode` của đối tượng và không nhớ những bản ghi đã xử lý ở lần chạy trước. Ngay cả khi loại trùng đúng trong một batch, nó vẫn không bảo đảm lũy đẳng xuyên lần chạy, xuyên tiến trình hoặc trên nhiều worker.

Tương tự, `containsKey(id)` rồi `put(id, event)` là hai thao tác riêng biệt có thể bị race khi có nhiều luồng. Trong môi trường phân tán, một ràng buộc duy nhất trên kho trạng thái (ví dụ `UNIQUE (tenant_id, event_id)`), transaction và giao thức đồng bộ phù hợp cần bảo đảm rằng chỉ một bản ghi giành quyền chấp nhận sự kiện.

## 4. Một ví dụ kiểm thử bằng Java 17 và JUnit 5

Ví dụ sau dùng `Map` để ghi nhớ sự kiện đã chấp nhận và dùng Java Stream API để **tính lại tổng từ tập sự kiện duy nhất**. Danh sách `effectLog` mô phỏng yêu cầu thông báo phát sinh sau khi một sự kiện được chấp nhận; nhờ vậy có thể đếm tác dụng phụ mà không gửi email hay gọi API thật trong unit test.

Để giữ phạm vi rõ ràng, `Processor` bên dưới chỉ chạy **một luồng trong bộ nhớ**; đây là mô hình phục vụ kiểm thử quy tắc nghiệp vụ, chưa phải giải pháp đảm bảo chính xác khi crash hoặc có nhiều tiến trình.

~~~java
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReplaySafetyTest {

    record OrderEvent(String eventId, String sku, int quantity) {}

    static final class Processor {
        private final Map<String, OrderEvent> accepted = new HashMap<>();
        private final List<String> effectLog = new ArrayList<>();

        void process(Collection<OrderEvent> events) {
            for (OrderEvent event : events) {
                if (event == null
                        || event.eventId() == null || event.eventId().isBlank()
                        || event.sku() == null || event.sku().isBlank()
                        || event.quantity() <= 0) {
                    throw new IllegalArgumentException("Invalid event");
                }

                OrderEvent previous =
                        accepted.putIfAbsent(event.eventId(), event);

                if (previous == null) {
                    // Chỉ tạo yêu cầu tác dụng phụ ở lần chấp nhận đầu tiên.
                    effectLog.add("notify:" + event.eventId());
                } else if (!previous.equals(event)) {
                    throw new IllegalStateException(
                            "Conflicting payload for " + event.eventId());
                }
            }
        }

        int uniqueEvents() {
            return accepted.size();
        }

        Map<String, Integer> totalsBySku() {
            return accepted.values().stream()
                    .collect(Collectors.groupingBy(
                            OrderEvent::sku,
                            TreeMap::new,
                            Collectors.summingInt(OrderEvent::quantity)));
        }

        List<String> effects() {
            return List.copyOf(effectLog);
        }
    }

    @Test
    void replayAndReorderingDoNotIncreaseTotalsOrEffects() {
        OrderEvent e1 = new OrderEvent("E01", "A", 2);
        OrderEvent e2 = new OrderEvent("E02", "A", 3);
        OrderEvent e3 = new OrderEvent("E03", "B", 1);

        Processor processor = new Processor();
        List<OrderEvent> batch = List.of(e1, e2, e3, e2);

        processor.process(batch);
        assertEquals(3, processor.uniqueEvents());
        assertEquals(Map.of("A", 5, "B", 1), processor.totalsBySku());
        assertEquals(3, processor.effects().size());

        Map<String, Integer> firstTotals = processor.totalsBySku();
        List<String> firstEffects = processor.effects();

        processor.process(batch);                   // Retry nguyên lô.
        processor.process(List.of(e3, e2, e1, e2)); // Retry đảo thứ tự.

        assertEquals(3, processor.uniqueEvents());
        assertEquals(firstTotals, processor.totalsBySku());
        assertEquals(firstEffects, processor.effects());
    }

    @Test
    void aGenuinelyNewEventChangesTotalsExactlyOnce() {
        Processor processor = new Processor();
        OrderEvent e1 = new OrderEvent("E01", "A", 2);
        OrderEvent e2 = new OrderEvent("E02", "A", 4);

        processor.process(List.of(e1));
        processor.process(List.of(e1, e2, e2));
        processor.process(List.of(e2));

        assertEquals(2, processor.uniqueEvents());
        assertEquals(Map.of("A", 6), processor.totalsBySku());
        assertEquals(List.of("notify:E01", "notify:E02"), processor.effects());
    }

    @Test
    void sameIdWithDifferentPayloadIsReportedAsConflict() {
        Processor processor = new Processor();
        processor.process(List.of(new OrderEvent("E01", "A", 2)));

        assertThrows(IllegalStateException.class, () ->
                processor.process(List.of(new OrderEvent("E01", "A", 99))));

        assertEquals(Map.of("A", 2), processor.totalsBySku());
        assertEquals(1, processor.effects().size());
    }
}
~~~

Điều kiểm thử xác nhận:

1. Lô đầu tiên chứa bốn dòng nhưng chỉ có ba sự kiện được chấp nhận.
2. Chạy lặp nguyên lô và đổi thứ tự không làm thay đổi tập tổng hợp hay danh sách yêu cầu thông báo.
3. Một sự kiện **mới thực sự** vẫn làm tăng tổng đúng một lần.
4. Tái sử dụng ID với payload mâu thuẫn phát sinh lỗi rõ ràng thay vì âm thầm ghi đè hoặc cộng thêm.

Trong mã ví dụ, `accepted.putIfAbsent` chỉ mang ý nghĩa loại trùng trong trạng thái `HashMap` của một tiến trình. Nếu tạo `new Processor()` rồi chạy lại, trạng thái đã mất và các yêu cầu thông báo sẽ được tạo lại. Vì vậy, unit test trên **cùng instance** chưa chứng minh được an toàn qua restart.

## 5. Thiết kế kiểm thử theo các lớp lỗi

Nên bắt đầu bằng một tập dữ liệu có thể tính tay kết quả mong đợi, cố định ID, payload và thứ tự dự kiến. Chụp trạng thái đầu ra sau lần xử lý thứ nhất, sau đó cho replay và so sánh **toàn bộ chỉ tiêu nghiệp vụ**, không chỉ HTTP status hoặc việc job kết thúc thành công.

| Tình huống | Cách gây ra trong test | Bất biến cần giữ |
| --- | --- | --- |
| Chạy lại nguyên batch | Gọi xử lý lô B hai hoặc nhiều lần | Tập ID được chấp nhận, tổng số lượng và số tác dụng phụ giữ nguyên |
| Dữ liệu trùng trong cùng batch | Chèn lặp `eventId` ngay ở đầu vào | Một ID chỉ đóng góp một lần |
| Đảo thứ tự và chia lô khác nhau | Chia B thành nhiều chunk hoặc hoán vị | Tổng hợp cuối cùng tương đương nếu phép tổng hợp không phụ thuộc thứ tự |
| Cùng ID, payload khác | Giữ ID, đổi `quantity` hoặc `sku` | Báo xung đột, không cộng dồn âm thầm |
| Sự kiện mới sau replay | Thêm ID chưa thấy | Chỉ tăng phần đóng góp của ID mới |
| Crash trước commit | Dừng trước khi ghi nhận sự kiện thành công | Retry có thể xử lý lần đầu, không mất dữ liệu |
| Crash sau commit, trước ACK/offset | Ghi thành công rồi phát lại message | Không ghi thêm nghiệp vụ hoặc phát sinh tác dụng phụ mới |
| Crash sau khi gửi ra ngoài, trước ACK gửi | Giả lập timeout với kết quả gửi không xác định | Không có hành động nghiệp vụ trùng ở đích nhận |
| Hai worker cùng xử lý một ID | Barrier để cùng thực hiện race | Chỉ một lần chấp nhận nhờ cơ chế lưu trữ nguyên tử |
| Khởi động lại/khôi phục checkpoint | Tạo instance mới và nạp lại trạng thái bền vững | Kết quả sau replay tương đương trước restart |
| Dedup hết hạn ở stream | Replay sự kiện sau TTL hoặc trong late-event window | Hành vi phù hợp với chính sách lưu ID và độ trễ cam kết |

Riêng các phép biến đổi phụ thuộc thứ tự như lấy “bản đầu tiên”, phép toán số thực không kết hợp hoàn toàn, hoặc window có quy tắc late arrival có thể không tạo kết quả byte-for-byte giống nhau khi đổi thứ tự. Cần cố định hợp đồng sắp xếp, phiên bản dữ liệu, kiểu số và quy tắc đóng cửa sổ trước khi khẳng định tính tương đương.

### Gây lỗi ở đúng ranh giới nghiệp vụ

Với pipeline có lưu trạng thái, dùng test double hoặc fault injection để dừng tại ba vị trí: **trước ghi trạng thái**, **sau ghi trạng thái nhưng trước xác nhận message**, **sau khi yêu cầu tác dụng phụ được gửi nhưng trước khi ghi nhận kết quả gửi**. Sau mỗi lần giả lập crash, khởi động lại từ trạng thái đã commit, phát lại đầu vào và kiểm tra kho dữ liệu cuối cùng lẫn lịch sử tác dụng phụ ở hệ thống nhận.

Một test chỉ xác nhận `process()` không ném exception không đủ. Lỗi đếm đôi thường vẫn trả thành công.

## 6. Bảo đảm khi có database, message broker và hệ thống ngoài

Một thiết kế khả thi cho batch hoặc consumer là lưu mỗi sự kiện đã chuẩn hóa vào bảng có khóa duy nhất `(tenant_id, event_id)`. Bảng này trở thành nguồn dữ liệu sự kiện đã chấp nhận; báo cáo hoặc tổng số lượng được tính từ chính tập duy nhất đó, hoặc được cập nhật nguyên tử trong **cùng transaction** với việc chấp nhận ID.

~~~text
Nhận message có eventId
        |
        v
Chuẩn hóa + xác thực payload
        |
        v
Transaction: INSERT eventId nếu chưa tồn tại
        |
        +-- Đã tồn tại, payload giống -> Bỏ qua nghiệp vụ, ACK hợp lệ
        |
        +-- Đã tồn tại, payload khác -> Báo conflict/quarantine
        |
        +-- Insert thành công -> Tạo bản ghi outbox trong cùng transaction
                                     |
                                     v
                               Commit transaction
                                     |
                                     v
                         ACK/commit offset sau commit
~~~

**Tác dụng phụ** gồm gửi email, gọi cổng thanh toán, trừ tồn kho, ghi sổ, phát event sang hệ thống khác. Nếu gửi trực tiếp trước khi transaction commit, crash có thể khiến bên ngoài đã thực hiện nhưng database chưa ghi nhận; replay sẽ gửi lại. Nếu ghi dấu “đã gửi” trước lúc thực sự gửi, crash có thể làm mất tác dụng phụ. Do đó cần tách rõ hai vấn đề:

- **Chấp nhận sự kiện đúng một lần về nghiệp vụ**: dùng khóa duy nhất và transaction để không ghi cộng dồn hai lần.
- **Phát yêu cầu ra ngoài an toàn khi thử lại**: ghi bản ghi outbox cùng transaction; worker phát outbox có thể retry, còn bên nhận cần nhận `idempotencyKey` ổn định và tự dedup trong thời gian cam kết. Outbox một mình không bảo đảm đối tác chỉ thực hiện một lần.

Trong streaming, checkpoint, watermark, retention của state store và việc commit offset đều ảnh hưởng khả năng replay. “Exactly-once” của một framework thường chỉ áp dụng trong **ranh giới** các source, state và sink mà framework kiểm soát; không thể tự suy ra rằng email hay API ngoài cũng có hiệu lực exactly-once. Tương tự, retry ở broker thường tạo cách giao hàng **at-least-once**; ứng dụng cần chủ động làm cho kết quả nghiệp vụ lũy đẳng.

Với batch tải lại toàn bộ dữ liệu, một chiến lược khác là tính **snapshot mới** từ nguồn chuẩn hóa rồi ghi đè hoặc upsert theo khóa nghiệp vụ thay vì `UPDATE total = total + delta` trên mỗi lượt chạy. Cần kiểm tra rằng snapshot có cùng phiên bản đầu vào, không bị thiếu dữ liệu và việc thay thế diễn ra nguyên tử theo ranh giới yêu cầu.

## 7. Bất biến và quan sát kiểm thử

Để kiểm thử có sức phát hiện lỗi, đưa các khẳng định sau vào bộ regression phù hợp:

- **Tập ID duy nhất**: `acceptedIds(after replay) = acceptedIds(after first pass)`.
- **Tổng hợp**: `totalsByKey(after replay) = totalsByKey(after first pass)` đối với cùng dữ liệu nguồn và quy tắc cửa sổ.
- **Tác dụng phụ nghiệp vụ**: số hành động được hệ thống đích **thực hiện** theo từng `idempotencyKey` không vượt quá một; số lần thử gửi có thể lớn hơn một.
- **Không nuốt sự kiện mới**: thêm ID mới làm thay đổi kết quả đúng phần dữ liệu mới; dedup không được chặn sự kiện hợp lệ.
- **Xung đột định danh**: cùng ID nhưng payload khác phải được ghi nhận qua lỗi, hàng cách ly hoặc quy tắc version đã công bố.
- **Khôi phục**: replay sau restart từ checkpoint/DB nhất quán với trạng thái đã commit.

Có thể mở rộng kiểm thử dựa trên thuộc tính (property-based testing): sinh một tập sự kiện hợp lệ, nhân bản ngẫu nhiên các phần tử, chia thành chunk và xáo thứ tự, rồi so đầu ra nghiệp vụ với tập sự kiện duy nhất ban đầu. Khi có cửa sổ thời gian, sinh thêm trường hợp out-of-order, late events, ranh giới watermark và ID được phát lại sau khi trạng thái dedup hết hạn.

Metric và log hỗ trợ chẩn đoán: `input_read_total`, `duplicate_dropped_total`, `accepted_unique_total`, `payload_conflict_total`, `outbox_pending`, `effect_attempt_total`, `effect_success_unique_total`. Đặt tên và ý nghĩa metric rõ ràng để không nhầm số lần thử với số nghiệp vụ thành công. Trong test tích hợp, truy vấn bảng nguồn sự kiện, bảng tổng hợp, outbox và dữ liệu ở đích để đối chiếu; không dựa duy nhất vào metric tự tăng của tiến trình.

## 8. Quy trình áp dụng vào pipeline dữ liệu

1. **Chọn đơn vị nghiệp vụ** cần đếm (sự kiện, đơn hàng, dòng đơn hàng hay số lượng sản phẩm) và khóa định danh ổn định qua retry.
2. **Xây dựng oracle** từ một bộ dữ liệu nhỏ có bản ghi trùng, bản ghi mới và ID xung đột; ghi rõ kết quả mong đợi theo từng khóa tổng hợp.
3. **Kiểm thử lần đầu** để xác nhận normalize/filter/join/group/aggregate sinh đúng số lượng, kể cả dữ liệu bị loại hợp lệ.
4. **Chạy lại** nguyên batch, replay một phần, đảo thứ tự và mô phỏng redelivery; so trạng thái trước/sau theo các bất biến.
5. **Gây lỗi và restart** ở các ranh giới transaction, checkpoint, ACK và gửi tác dụng phụ; kiểm tra kết quả sau hồi phục.
6. **Kiểm thử đồng thời và tích hợp** với lưu trữ thật, broker hoặc mô phỏng hành vi giao hàng lại, kiểm tra ràng buộc unique, outbox và khả năng dedup của bên nhận.
7. **Theo dõi regression** với cùng tập fixture, cộng thêm biến thể window/TTL, tải cao và thay đổi schema khi pipeline phát triển.

### Câu hỏi tự kiểm tra

- Khi replay làm `messages_consumed_total` tăng nhưng tổng số đơn hàng không đổi, đó có phải lỗi không? Vì sao?
- Vì sao `stream().distinct()` trên batch hiện tại không đủ bảo vệ một consumer bị restart?
- Nếu cùng một `eventId` có `quantity` khác trước, nên xử lý thế nào để không che giấu sai lệch dữ liệu?
- Outbox bảo đảm điều gì và tại sao bên nhận vẫn cần `idempotencyKey`?
- Cần thêm kiểm thử nào để chuyển từ ví dụ `HashMap` một tiến trình sang pipeline có nhiều worker và lưu trạng thái bền vững?

**Tiêu chí đạt bài:** Người học viết được kiểm thử chứng minh replay không làm tăng số lượng nghiệp vụ hay số hành động ở đích, đồng thời chỉ ra rõ ranh giới bảo đảm của ví dụ trong bộ nhớ và của giải pháp triển khai thực tế.
