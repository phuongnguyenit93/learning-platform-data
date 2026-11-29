# Theo dõi watermark, dữ liệu tồn và trạng thái chưa hoàn tất

## 1. Vì sao ba tín hiệu này quan trọng?

Trong module **DATA_PROCESSING**, người học thiết kế pipeline đi qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, sử dụng Java Collections, Stream API hoặc các engine batch, streaming và xử lý phân tán. Một job có thể vẫn đang chạy, CPU không cao và không phát sinh exception, nhưng kết quả tổng hợp lại đến muộn vì một nguồn chưa đẩy tiến độ thời gian sự kiện, hàng đợi đang lớn dần hoặc state vẫn chờ dữ liệu để hoàn tất.

Để vận hành pipeline đáng tin cậy, cần quan sát đồng thời:

1. **Watermark:** hệ thống tin rằng đã tiến đến mốc *event time* nào và còn chờ sự kiện cũ đến mức nào.
2. **Dữ liệu tồn (backlog):** lượng công việc đã xuất hiện nhưng chưa xử lý xong tại nguồn, hàng đợi, toán tử hoặc sink.
3. **Trạng thái chưa hoàn tất (pending/in-flight state):** dữ liệu, cửa sổ, join, tác vụ bất đồng bộ hay transaction vẫn chờ điều kiện tiếp theo trước khi hoàn thành.

Ba tín hiệu có liên hệ nhưng không thể thay thế nhau. Watermark đứng yên **không đủ chứng minh** pipeline nghẽn; backlog bằng 0 **không đủ chứng minh** mọi window đã phát kết quả; state còn mở **không nhất thiết là lỗi**, vì có thể đang chờ watermark hoặc bản ghi phía còn lại của join.

Mục tiêu của bài học:

- Diễn giải watermark, processing time, event time, backlog và các loại pending state.
- Xác định chỉ số phù hợp với pipeline batch, streaming và phân tán.
- Kết hợp throughput, lag, watermark, state, checkpoint và sink để tìm đúng nút nghẽn.
- Thiết kế dashboard, cảnh báo và quy trình xử lý sự cố có thể kiểm chứng.
- Viết phép đo và test Java có điều khiển thời gian, hạn chế kết luận sai do đồng hồ hoặc phân vùng idle.

## 2. Phân biệt các loại thời gian và tiến độ

Giả sử bản ghi có nội dung giao dịch xảy ra lúc 10:00:05, được đưa vào broker lúc 10:00:08 và được xử lý lúc 10:00:21:

| Khái niệm | Trong ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Event time** | 10:00:05 | Gom dữ liệu theo thời điểm nghiệp vụ thực sự xảy ra |
| **Ingestion time** | 10:00:08 | Quan sát độ trễ trước khi đi vào nguồn/broker |
| **Processing time** | 10:00:21 | Đo tốc độ xử lý thực tế của worker |
| **Watermark** | Ví dụ 10:00:00 | Tín hiệu tiến độ event time để quyết định timer/window |
| **Wall-clock time** | Thời gian hệ thống hiện tại | Đo thời gian chờ, tuổi dữ liệu tồn, tuổi checkpoint |

Watermark là một ước lượng hoặc cam kết tiến độ do nguồn/toán tử phát ra theo chiến lược event time. Trong nhiều engine, khi watermark đi qua mốc kết thúc của cửa sổ, hệ thống có thể kích hoạt tính toán và dọn trạng thái theo chính sách. Watermark **không bảo đảm tuyệt đối rằng không bao giờ có sự kiện cũ đến sau**: dữ liệu đến muộn vẫn có thể xuất hiện do phân vùng, mạng, replay hoặc nguồn gửi sai thời gian.

### Watermark của nhiều phân vùng

Với hai partition có watermark riêng:

~~~text
Partition P0: ... -> 10:00:40 ---\
                                 +--> Window operator: 10:00:10
Partition P1: ... -> 10:00:10 ---/
~~~

Trong nhiều pipeline event-time song song, watermark tại một toán tử nhận nhiều input được giới hạn bởi watermark **nhỏ nhất của các input đang hoạt động**. Do đó một partition chậm có thể giữ cả toán tử ở mốc cũ. Một số framework có cơ chế đánh dấu nguồn *idle* để loại partition không có dữ liệu khỏi phép tính min; chi tiết phải theo chính engine đang dùng.

Ví dụ, cửa sổ [10:00:00, 10:00:30) có thể tiếp tục mở nếu watermark hiệu lực mới đến 10:00:10. Khi P1 được xác định idle đúng cách, watermark hiệu lực có thể tiến đến 10:00:40, cửa sổ được phép kích hoạt. Tuy nhiên, nếu P1 đột ngột gửi bản ghi cũ sau khi bị coi idle, bản ghi đó có thể trở thành dữ liệu muộn. **Đánh dấu idle sai để ép watermark chạy nhanh có nguy cơ đánh mất kết quả hợp lệ.**

> Không dùng thời gian hiện tại làm watermark một cách tùy tiện. Cần xác định rõ tính tăng đơn điệu, độ trễ tối đa được chấp nhận, chính sách idle và xử lý late data.

## 3. Dữ liệu tồn (backlog) khác độ trễ thế nào?

**Backlog** là lượng công việc đã sẵn sàng ở một ranh giới nhưng chưa được tiêu thụ hoặc hoàn tất theo định nghĩa phép đo. Trong pipeline phân tán, backlog có thể xuất hiện ở nhiều nơi:

- **Nguồn:** thông điệp còn trong Kafka/topic, stream, database change log hoặc file chưa quét.
- **Hàng đợi nội bộ:** bản ghi đang chờ một toán tử được cấp CPU, chờ giải mã, chờ dispatch hoặc vượt qua network shuffle.
- **Sink:** batch chưa flush, request còn chờ xác nhận, transaction chưa commit, queue retry.
- **Tác vụ đặc thù:** các truy vấn join/lookup bất đồng bộ chưa trả kết quả hoặc task đang bị backpressure.

Không có một con số backlog duy nhất phản ánh mọi lớp. Chẳng hạn source lag bằng 0 nhưng sink còn hàng nghìn request đang chờ ACK, hoặc nguồn tăng log end nhanh hơn consumer làm backlog tăng trong khi các operator bên trong vẫn chưa đầy queue.

Với một partition log có **end offset exclusive** và **next processed offset** được định nghĩa thống nhất:

\[
\text{sourceBacklogRecords} = \max(0, \text{endOffset} - \text{nextProcessedOffset})
\]

Ví dụ end offset là 24.000 và tiến độ đã xử lý đến vị trí đọc kế tiếp 22.500 thì backlog của partition đó là 1.500 record. Với nguồn khác như file hoặc hệ thống phát sự kiện không có offset, có thể đo số file/byte chưa xử lý hoặc tuổi bản ghi cũ nhất, miễn đơn vị và ý nghĩa được công bố.

**Cẩn thận với offset:** offset đã *fetch*, đã *process*, đã *commit* và offset được checkpoint có thể khác nhau. Metric dùng offset commit thường phản ánh tiến độ khôi phục, không nhất thiết trùng thời điểm bản ghi đã xử lý trong RAM. Không trừ hai loại offset khác ngữ nghĩa rồi coi là chỉ số chính xác.

### Backlog records, backlog age và throughput

Để đánh giá áp lực vận hành, đo thêm:

| Chỉ số | Ý nghĩa | Khi nào có thể gây hiểu lầm? |
| --- | --- | --- |
| Backlog records/bytes | Số lượng hoặc dung lượng còn chờ | Record có kích thước và chi phí xử lý khác nhau |
| Oldest backlog age | Tuổi của công việc cũ nhất còn đợi | Có thể tăng dù số record nhỏ, ví dụ poison message |
| Input rate | Số event/giây đi vào ranh giới | Nguồn burst có thể làm tăng backlog tạm thời |
| Processed/output rate | Số event hoặc kết quả/giây hoàn tất | Lọc hoặc gom nhóm làm output nhỏ hơn input một cách bình thường |
| Retry rate | Số lần phải thử xử lý lại | Có thể cao vì sink timeout mà CPU vẫn thấp |
| Queue fill ratio | Tỷ lệ sức chứa hàng đợi đã sử dụng | Hàng đợi lớn chưa chắc đồng nghĩa dữ liệu lâu không được xử lý |
| Backpressure/busy time | Mức worker bị cản vì downstream chậm | Không phải engine nào cũng cung cấp cùng một chỉ số |

Ước lượng thời gian giải phóng backlog chỉ có ý nghĩa nếu tốc độ rút backlog **lớn hơn tốc độ dữ liệu mới đến** và tương đối ổn định:

\[
\text{drainRate} = \text{processedRate} - \text{incomingRate}
\]
\[
\text{estimatedDrainSeconds} \approx
\frac{\text{backlogRecords}}{\text{drainRate}}
\qquad \text{khi drainRate} > 0
\]

Nếu incoming 2.000 record/s và xử lý 1.500 record/s, backlog sẽ tiếp tục tăng. Khi có event kích thước không đều, batch lớn, retry hoặc sink có transaction, đây chỉ là **ước lượng gần đúng**; nên dùng xu hướng nhiều khoảng thời gian và số liệu thực tế.

## 4. Trạng thái chưa hoàn tất gồm những loại nào?

Một pipeline stateful có nhiều kiểu “chưa xong”, mỗi kiểu có nguyên nhân và thời điểm kết thúc riêng.

| Loại trạng thái | Dữ liệu lưu giữ | Điều kiện kết thúc thường gặp | Quan sát bổ sung |
| --- | --- | --- | --- |
| **Window đang mở** | Aggregate theo key và khoảng event time | Watermark đến mốc kích hoạt, quy tắc allowed lateness/cleanup | Số window mở, cửa sổ cũ nhất, timer chờ |
| **Join chưa khớp** | Bản ghi một bên chờ bản ghi bên còn lại | Có đối tác khớp, timeout hoặc chính sách hết hạn | Số bản ghi chờ theo bên, tuổi bản ghi lâu nhất |
| **Async lookup đang chạy** | ID/request, future, callback | Lookup trả kết quả, timeout hoặc hủy | In-flight requests, latency, timeout và lỗi |
| **Buffer/shuffle** | Dữ liệu đang chờ xử lý hoặc gửi | Downstream có khả năng nhận | Queue length, queue age, backpressure |
| **Retry/DLQ** | Payload và metadata thử lại | Retry thành công, hết hạn hoặc chuyển xử lý ngoại lệ | Số attempt, tuổi retry, DLQ count |
| **Checkpoint đang thực hiện** | Snapshot và metadata của toán tử | Checkpoint hoàn tất hoặc thất bại | Thời lượng, thời điểm cuối thành công, checkpoint lỗi |
| **Sink chưa commit** | Batch/transaction hoặc request chờ ACK | ACK/commit, abort hoặc timeout | Pending commit count/age, commit latency |

**Window state đang mở** có thể hoàn toàn bình thường ngay cả khi source backlog bằng 0: cửa sổ vẫn cần watermark vượt thời điểm kết thúc. **Join đang chờ** có thể xuất phát từ dữ liệu bên kia bị trễ dù watermark chung vẫn tiến. **Checkpoint đang chạy** là hoạt động lưu trạng thái để khôi phục, khác với việc state nghiệp vụ của window chưa hoàn tất.

Cần tách hai ý niệm:

- **Event-time completeness:** đã đủ tín hiệu thời gian để xử lý/tối đa hóa độ hoàn chỉnh của kết quả theo quy tắc.
- **Delivery/commit completeness:** kết quả đã được sink xác nhận hoặc transaction commit.

Một window đã được đóng và tính ra tổng nhưng sink chưa ACK thì event-time processing có thể hoàn tất, còn delivery chưa hoàn tất. Nếu báo dashboard “pending = 0” chỉ từ số window mở, vận hành sẽ bỏ sót hàng đợi sink.

### Cửa sổ và dữ liệu đến muộn

Với tumbling window 1 phút [10:00, 10:01), một hệ thống có thể phát kết quả lần đầu khi watermark chạm/đi qua 10:01; một số framework cho phép cập nhật kết quả trong khoảng **allowed lateness** sau đó rồi mới xóa state. Vì thế cần phân biệt:

1. Cửa sổ chưa phát kết quả lần đầu.
2. Cửa sổ đã phát kết quả nhưng còn giữ state để chấp nhận late event.
3. Cửa sổ đã hết hạn và state được cleanup.

Tên metric “open windows” phải nói rõ đo trạng thái nào. Một cửa sổ còn giữ state vì allowed lateness không nên bị coi là stalled window nếu đúng thiết kế. Tương tự, state TTL có thể chịu ảnh hưởng của processing time, event time hoặc cơ chế cleanup của engine.

## 5. Bộ chỉ số tối thiểu để giám sát

Bảng dưới là **đề xuất semantic metric độc lập framework**. Tên cụ thể trong Prometheus, JMX, OpenTelemetry, Flink, Spark Structured Streaming hay Kafka Streams có thể khác.

| Nhóm | Metric đề xuất | Cách hiểu/đơn vị |
| --- | --- | --- |
| Watermark | `processing_watermark_seconds` | Giá trị watermark hiệu lực dạng epoch seconds, theo operator/input |
| Watermark | `processing_partition_watermark_seconds` | Watermark riêng từng partition/task; dùng phát hiện nhánh chậm |
| Watermark | `processing_watermark_progress_seconds_per_minute` | Mức event time tiến được trong một phút đồng hồ |
| Nguồn | `processing_source_backlog_records` | Số record chưa được xử lý theo ngữ nghĩa offset đã thống nhất |
| Nguồn | `processing_source_oldest_backlog_age_seconds` | Tuổi record cũ nhất đang chờ, nếu nguồn đo được |
| Luồng | `processing_input_records_total` / `processing_processed_records_total` | Counter sự kiện nhận/xử lý; xem bằng rate trên cửa sổ đủ dài |
| Backpressure | `processing_queue_items` / `processing_queue_capacity_items` | Số item đang đợi và giới hạn queue |
| Trạng thái | `processing_window_open_count` | Số window đang chờ kích hoạt lần đầu |
| Trạng thái | `processing_join_pending_records` | Bản ghi chờ match/timeout theo input |
| Bất đồng bộ | `processing_async_inflight_requests` | Request chưa hoàn tất |
| Sink | `processing_sink_pending_commits` | Số commit/batch chưa được xác nhận |
| Đúng đắn | `processing_late_events_total` | Counter late event theo chính sách ứng dụng |
| Checkpoint | `processing_checkpoint_last_success_seconds` | Unix time của checkpoint thành công gần nhất |
| Checkpoint | `processing_checkpoint_failures_total` | Counter checkpoint thất bại |

**Metric là phép đo, không phải trạng thái chính thức của engine.** Ví dụ, việc ghi độ lớn queue vào một gauge không tự đồng bộ nó với offset checkpoint hoặc transaction; test instrumentation và cập nhật counter/gauge đúng thời điểm là bắt buộc.

### Công thức tham khảo

Nếu nguồn xử lý gần thời gian thực, có thể tính:

\[
\text{watermarkWallLag} =
\text{nowEpochSeconds} - \text{watermarkEpochSeconds}
\]

Chỉ số này hữu ích để phát hiện chậm của pipeline realtime, **nhưng không phải độ trễ xử lý chính xác của từng event**. Khi replay dữ liệu lịch sử hoặc backfill, watermark ở quá khứ là bình thường. Nếu nguồn có event time ở tương lai do clock skew, phép trừ còn có thể ra số âm. Phải ghi rõ mode vận hành của job.

Một số phép tính khác:

\[
\text{watermarkSkew} = \max(\text{activeInputWatermarks})
 - \min(\text{activeInputWatermarks})
\]

\[
\text{lateEventRatio} =
\frac{\Delta\text{lateEvents}}{\Delta\text{inputEvents}}
\quad \text{khi mẫu số} > 0
\]

Watermark skew giúp xác định một nhánh giữ tiến độ; late event ratio hỗ trợ phát hiện source timestamp sai, idleness quá mạnh hoặc thay đổi cấu hình allowed lateness. Khi input bằng 0, tỷ lệ không xác định; không tự gán lỗi hoặc coi bằng 100%.

### Độ chi tiết của nhãn metric

Các label nên phản ánh thành phần vận hành ổn định: `pipeline`, `operator`, `source`, `partition` (khi số lượng có kiểm soát), `environment`, `deployment_version`. Tránh label theo `customerId`, `eventId`, request ID hoặc timestamp riêng từng sự kiện vì sẽ tạo cardinality cực lớn và có thể rò rỉ thông tin cá nhân vào hệ thống metrics.

Ghi metric thời gian theo một đơn vị thống nhất (giây hoặc mili giây) và thể hiện rõ trong tên. Cẩn thận khi tổng hợp: watermark theo nhiều partition thường xét **minimum**, không cộng; backlog có thể cộng theo partition nếu các partition không trùng nhau; throughput dùng rate của counter.

## 6. Đọc một tình huống có nhiều partition

Giả sử pipeline đọc hai partition và tổng hợp bằng cửa sổ 30 giây:

| Tín hiệu lúc 12:01:00 | P0 | P1 |
| --- | ---: | ---: |
| Watermark | 12:00:40 | 12:00:10 |
| Source backlog | 0 | 15.000 record |
| Processed rate | 800 record/s | 150 record/s |
| Queue đang chờ | 4 | 9.000 item |

Nếu cả P0 và P1 đang hoạt động, watermark đầu vào hiệu lực có thể chỉ là **12:00:10**. Cửa sổ [12:00:00, 12:00:30) vẫn chưa đủ điều kiện phát kết quả theo watermark. Có ít nhất hai vấn đề cần điều tra: P1 có backlog lớn và throughput thấp; đồng thời P1 giữ watermark ở quá khứ.

Không kết luận ngay rằng watermark sai. Hãy kiểm tra theo thứ tự:

1. P1 đang nhận event cũ thật hay chỉ không phát watermark mới?
2. Consumer P1 có bị backpressure từ shuffle, aggregation hoặc sink không?
3. Tốc độ nguồn vào P1 có tăng đột biến không, có lỗi đọc/deserialize/retry không?
4. Có skew phân vùng, hot key hoặc worker được phân bổ tài nguyên thấp không?
5. Trạng thái window đang mở là do watermark chưa đến hay do timer/sink chưa hoàn thành?

Nếu P1 **thực sự idle** và framework loại đúng P1 ra khỏi watermark min, watermark hiệu lực có thể tăng theo P0. Nhưng ở ví dụ này P1 vẫn tồn 15.000 record; coi partition đó là idle chỉ vì tạm thời không phát bản ghi mới có thể đẩy sự kiện hợp lệ thành late data. Cần phân biệt nguồn không còn dữ liệu với nguồn bị nghẽn.

## 7. Instrumentation Java 17 cho tiến độ watermark và window state

Ví dụ thuần Java sau minh họa cách lưu watermark theo partition, đánh dấu idle có chủ đích, giám sát window chưa đóng và đếm late event. Đây là **mô hình học tập có điều khiển**, không phải implementation checkpoint hoặc engine streaming hoàn chỉnh.

Quy ước:

- Window 30 giây: khoảng dạng [start, end).
- Khi `windowEnd <= globalWatermark`, window đủ điều kiện đóng lần đầu.
- Partition phải được đăng ký; watermark riêng partition và watermark toàn cục không được giảm.
- Không lấy watermark từ wall clock; bên gọi cung cấp watermark theo chính sách nguồn.
- Dữ liệu ngoài window đã đóng tính là late; mô hình này không hỗ trợ allowed lateness, sink transaction hoặc khôi phục state.

~~~java
import java.util.*;

public final class WatermarkWindowMonitor {
    private static final long WINDOW_SECONDS = 30L;

    public record Event(String partition, long eventTimeSeconds, String key) {}

    public record Snapshot(
            long globalWatermarkSeconds,
            int activePartitions,
            int openWindows,
            long pendingEvents,
            long lateEvents,
            long eventsInClosedWindows) {}

    private final Map<String, Long> partitionWm = new HashMap<>();
    private final Set<String> idle = new HashSet<>();
    private final TreeMap<Long, Map<String, Long>> open = new TreeMap<>();
    private long globalWm = Long.MIN_VALUE;
    private long lateEvents;
    private long eventsInClosedWindows;

    public void registerPartition(String partition) {
        Objects.requireNonNull(partition);
        if (partitionWm.putIfAbsent(partition, Long.MIN_VALUE) != null) {
            throw new IllegalArgumentException("Duplicate partition");
        }
    }

    public void advancePartitionWatermark(String partition, long candidate) {
        requireKnown(partition);
        partitionWm.merge(partition, candidate, Math::max);
        idle.remove(partition); // Nhận lại tín hiệu: partition đang active.
        recalculateGlobal();
    }

    public void setIdle(String partition, boolean isIdle) {
        requireKnown(partition);
        if (isIdle) {
            idle.add(partition);
        } else {
            idle.remove(partition);
        }
        recalculateGlobal();
    }

    public void onEvent(Event event) {
        requireKnown(event.partition());
        Objects.requireNonNull(event.key());
        long end = Math.addExact(
                Math.multiplyExact(
                        Math.floorDiv(event.eventTimeSeconds(), WINDOW_SECONDS),
                        WINDOW_SECONDS),
                WINDOW_SECONDS);

        if (end <= globalWm) {
            lateEvents++;
            return;
        }
        open.computeIfAbsent(end, ignored -> new HashMap<>())
                .merge(event.key(), 1L, Long::sum);
    }

    private void recalculateGlobal() {
        OptionalLong minActive = partitionWm.entrySet().stream()
                .filter(entry -> !idle.contains(entry.getKey()))
                .mapToLong(Map.Entry::getValue)
                .min();

        if (minActive.isEmpty() || minActive.getAsLong() <= globalWm) {
            return; // Không lùi watermark, kể cả khi partition hoạt động lại.
        }
        globalWm = minActive.getAsLong();
        while (!open.isEmpty() && open.firstKey() <= globalWm) {
            Map<String, Long> closed = open.pollFirstEntry().getValue();
            eventsInClosedWindows += closed.values().stream()
                    .mapToLong(Long::longValue).sum();
        }
    }

    private void requireKnown(String partition) {
        if (!partitionWm.containsKey(partition)) {
            throw new IllegalArgumentException("Unknown partition");
        }
    }

    public Snapshot snapshot() {
        long pending = open.values().stream()
                .flatMap(map -> map.values().stream())
                .mapToLong(Long::longValue).sum();
        return new Snapshot(
                globalWm,
                partitionWm.size() - idle.size(),
                open.size(),
                pending,
                lateEvents,
                eventsInClosedWindows);
    }
}
~~~

Test JUnit 5 minh họa partition bị chậm/idle làm thay đổi khả năng đóng window và sự kiện muộn sau khi nguồn hoạt động lại:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class WatermarkWindowMonitorTest {
    @Test
    void slowPartitionKeepsWindowOpenAndLateEventsAreVisible() {
        WatermarkWindowMonitor monitor = new WatermarkWindowMonitor();
        monitor.registerPartition("p0");
        monitor.registerPartition("p1");

        monitor.onEvent(new WatermarkWindowMonitor.Event("p0", 5, "A"));
        monitor.onEvent(new WatermarkWindowMonitor.Event("p1", 16, "A"));
        monitor.advancePartitionWatermark("p0", 45);
        monitor.advancePartitionWatermark("p1", 10);

        assertEquals(10, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(1, monitor.snapshot().openWindows());
        assertEquals(2, monitor.snapshot().pendingEvents());

        monitor.setIdle("p1", true);
        assertEquals(45, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(0, monitor.snapshot().openWindows());
        assertEquals(2, monitor.snapshot().eventsInClosedWindows());

        monitor.advancePartitionWatermark("p1", 10); // P1 active lại.
        monitor.onEvent(new WatermarkWindowMonitor.Event("p1", 17, "A"));
        assertEquals(45, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(1, monitor.snapshot().lateEvents());
    }
}
~~~

Ở mô hình này, `pendingEvents` chỉ đếm event đang nằm trong **window chưa đóng**. Nó không đo backlog nguồn, request async hay sink pending commit. `eventsInClosedWindows` chỉ đếm các event đã thuộc window được kích hoạt; **chưa có sink thật để xác nhận đã giao kết quả**. Những giới hạn đó cần được thể hiện rõ ở dashboard; nếu gọi tổng này là “đã giao thành công” sẽ sai.

Trong một hệ thống thực tế, cần lấy thông tin trực tiếp từ engine (watermark/partition status, state size, timers, checkpoint) và hệ thống ngoài (broker offsets, sink ACK). Không gọi `setIdle` thủ công chỉ để làm metrics đẹp; cơ chế idle phải dựa trên chính sách nguồn và được kiểm chứng với late events.

## 8. Thiết kế dashboard và cảnh báo

Một dashboard nên thể hiện đường đi từ nguyên nhân đến kết quả, tránh chỉ một chỉ số “job healthy”:

| Vùng dashboard | Câu hỏi cần trả lời | Chỉ số |
| --- | --- | --- |
| **Input/Source** | Nguồn đang tạo nhiều dữ liệu hơn ta xử lý? | Ingress rate, backlog records/bytes, oldest backlog age, lỗi nguồn |
| **Event time** | Mốc thời gian sự kiện đang tiến? Partition nào giữ min? | Watermark toàn cục, watermark từng partition, idle status, late events |
| **Operators/State** | Điều gì đang chờ xử lý hoặc kích hoạt? | Queue, busy/backpressure, open window count/age, join pending, async in-flight |
| **Reliability/Sink** | Kết quả đã commit và có thể khôi phục? | Pending sink ACK, commit latency, retry, checkpoint duration/failures |

Với hệ thống metrics lưu epoch seconds, các biểu thức **PromQL tham khảo** dưới đây chỉ dùng khi bạn đã instrument đúng metric tương ứng:

~~~promql
# Backlog nguồn theo pipeline (mỗi partition chỉ xuất hiện một lần)
sum by (pipeline) (processing_source_backlog_records)

# Tốc độ xử lý trung bình 5 phút
sum by (pipeline) (rate(processing_processed_records_total[5m]))

# Tuổi checkpoint thành công gần nhất
time() - max by (pipeline) (processing_checkpoint_last_success_seconds)

# Độ lệch tường giờ - watermark của job realtime,
# chỉ chọn nhãn thuộc operator cuối cần quan sát.
time() - processing_watermark_seconds{operator="window_aggregate"}
~~~

Không dùng phép tính cuối để đánh giá job backfill: watermark có thể lùi xa wall clock theo chủ đích. Khi job không có checkpoint vì đã hoàn tất hoặc checkpoint không bật, tuổi checkpoint không phải chỉ số lỗi tự động. Cảnh báo phải biết **mode**, lịch chạy và chính sách mong đợi.

### Cảnh báo có ngữ cảnh

Nên dùng kết hợp tín hiệu và khoảng thời gian duy trì, ví dụ:

- **Backlog tích tụ:** backlog tăng liên tục, oldest backlog age tăng, tốc độ xử lý thấp hơn tốc độ đầu vào trong 10 phút; cảnh báo phụ thuộc SLO, lượng burst bình thường và lịch backfill.
- **Watermark không tiến:** watermark đứng yên quá ngưỡng **trong lúc nguồn đang có sự kiện cần xử lý**, không phải do mọi nguồn đã hết dữ liệu; kèm partition giữ min và tuổi sự kiện.
- **State chờ bất thường:** số join pending/window chưa phát tăng, tuổi bản ghi lâu nhất vượt timeout hoặc SLA, hoặc watermark đã qua mốc kích hoạt mà output/sink vẫn chưa hoàn tất.
- **Sink/Checkpoint bất ổn:** số commit chưa ACK hoặc retry tăng, checkpoint thất bại nhiều lần, tuổi checkpoint thành công vượt tiêu chí khôi phục của hệ thống.
- **Late event tăng bất thường:** tỷ lệ late tăng sau thay đổi partitioning/idleness/watermark strategy, cần kiểm tra clock và nguồn chứ không tự tăng ngưỡng bỏ dữ liệu.

Mốc 10 phút ở đây chỉ là ví dụ. Ngưỡng đúng phải được chốt từ latency SLO, chu kỳ cửa sổ, lưu lượng nền, allowed lateness và khả năng khôi phục. Với job chạy mỗi giờ, cảnh báo “không có event suốt 5 phút” có thể hoàn toàn sai.

### Tránh metric gây rò rỉ dữ liệu

Không gắn ID khách hàng, nội dung bản ghi hoặc mã giao dịch chi tiết vào label. Log hỗ trợ điều tra nên ghi pipeline/task/partition, thời điểm, loại lỗi và ID truy vết đã được xử lý theo chính sách. Kết quả sample payload cần được làm sạch, giới hạn quyền và retention. State metrics có thể tiết lộ hoạt động nhạy cảm nếu gắn label quá chi tiết.

## 9. Quy trình điều tra khi kết quả đến muộn

Khi người dùng báo “cửa sổ 10 phút trước vẫn chưa ra kết quả”, tiến hành theo trình tự có thể quan sát:

1. **Chọn mốc cần kiểm tra:** xác định job, operator, key hoặc partition nếu phù hợp, khoảng event time và thời điểm kết quả phải sẵn sàng theo hợp đồng.
2. **Xác nhận output đã có ở đâu:** kết quả đã tính nhưng chưa commit ở sink, hay window chưa kích hoạt? Kiểm tra pending commit, timer và trạng thái phát kết quả.
3. **So sánh watermark với window end:** nếu watermark chưa qua ngưỡng cần thiết, tìm partition giữ min. Nếu đã qua, xem timer, state, allowed lateness, lỗi toán tử và sink.
4. **So sánh backlog nguồn/hàng đợi:** backlog có tăng, tuổi dữ liệu có tăng, throughput vào/ra biến đổi ra sao? Xác định ranh giới nghẽn đầu tiên.
5. **Kiểm tra backpressure và lỗi:** nhìn queue fill, worker busy, hot key, garbage collection, CPU, memory, IO, network, retry, timeout và quota của sink.
6. **Xác nhận idleness và late event:** nguồn thật sự hết dữ liệu hay đang bị nghẽn? Có mất tín hiệu watermark vì một partition chết/không thông báo idle không?
7. **Kiểm tra checkpoint/restart:** gần đây có restore từ checkpoint cũ, rescale hoặc đổi state serializer? Sau replay, event time có đang đi lại qua đoạn lịch sử không?
8. **Khắc phục và chứng minh:** sau thay đổi cấu hình/tài nguyên/retry/sink, theo dõi backlog giảm, watermark tiến, trạng thái chờ kết thúc và output được ACK. Đối chiếu đúng số lượng/tổng hợp để không đánh đổi tính đúng đắn lấy latency.

### Ma trận chẩn đoán nhanh

| Backlog | Watermark | Pending state | Giả thuyết ưu tiên |
| --- | --- | --- | --- |
| Tăng | Chậm hoặc đứng | Window mở tăng | Nguồn/operator không theo kịp hoặc một partition bị nghẽn |
| Thấp | Đứng | Window chờ timer | Thiếu watermark cuối, partition idle chưa được nhận biết hoặc nguồn có event time cũ |
| Thấp | Tiến đều | Join pending tăng | Thiếu dữ liệu phía join, timeout chưa chạy hoặc điều kiện join không khớp |
| Thấp | Đã qua window end | Sink pending tăng | Sink chậm, retry/ACK/transaction, không nhất thiết là lỗi watermark |
| Cao | Tiến đều | State ổn định | Có thể backlog nằm ở nhánh khác hoặc output chưa đến hạn; kiểm tra đơn vị metric |
| Thấp | Tiến nhanh bất thường | Late events tăng | Timestamp/watermark policy hoặc idle timeout quá sớm |

Đây là **giả thuyết**, không phải kết luận tự động. Một job có nhiều toán tử và nguồn nên phải xem metric cùng operator, partition, thời gian và phiên bản triển khai.

## 10. Các tình huống batch, streaming và phân tán

### Batch

Batch truyền thống có thể không dùng watermark vì đầu vào hữu hạn và thường biết khi nào một stage kết thúc. Các tín hiệu tương ứng là số file/partition chưa xử lý, byte chưa đọc, task đang chạy, job/chunk chưa commit và thời gian tồn của công việc. Nếu batch được cài đặt qua engine có event-time windows, watermark có thể vẫn hiện diện; không áp dụng mặc định rằng mọi batch đều không có watermark.

Với Java Collections và Stream API thông thường, `groupingBy` và `collect` xử lý tập dữ liệu hữu hạn, không tự sinh watermark, checkpoint hay metric pending. Muốn quan sát, ứng dụng phải tự xác định ranh giới tiến độ và cập nhật metrics/counters, hoặc dùng nền tảng xử lý có hỗ trợ sẵn.

### Streaming

Streaming không có điểm kết thúc tự nhiên. Cần phân biệt “chưa có dữ liệu mới” với “ngừng xử lý dữ liệu đã có”; theo dõi late event và cửa sổ chưa kết thúc. Đối với nguồn hữu hạn chạy trên streaming engine, cần cơ chế *end of input/final watermark* hoặc xử lý kết thúc tương ứng để flush các window cuối, theo hợp đồng engine.

### Distributed và thay đổi mức song song

Một toán tử có thể có nhiều task/subtask, mỗi task nhiều partition. Watermark hiệu lực có thể chịu ảnh hưởng của input chậm nhất đang active, trong khi backlog cần tổng hợp đúng phân vùng và tránh đếm trùng sau rescale. Khi reassign partition, metric mới và cũ có thể xuất hiện cùng lúc; dashboard phải xử lý vòng đời label, tiến độ offset và restart.

Hot key có thể làm một worker có state/queue lớn dù backlog toàn pipeline không cao. Cần xem phân phối theo partition/task, histogram/p95 nếu có, bên cạnh tổng. Khi tăng parallelism mà key phân bố lệch, thêm worker chưa chắc giải quyết nút nghẽn.

## 11. Kiểm thử tính đúng đắn của quan sát

Không chỉ test thuật toán xử lý; **instrumentation sai có thể dẫn đến quyết định vận hành sai**. Dữ liệu kiểm thử cần có event time và processing time điều khiển được, tránh sleep và chờ thời gian thực.

| Kịch bản kiểm thử | Kỳ vọng đo được |
| --- | --- |
| Hai partition tiến không đều | Global watermark theo chính sách input chậm nhất còn active |
| Partition không phát dữ liệu thật sự và được đánh dấu idle | Tiến độ watermark không bị giữ vô hạn bởi partition đó |
| Partition đang nghẽn nhưng bị đánh dấu idle sớm | Late event tăng; test phát hiện vi phạm chính sách đúng đắn |
| Event đến sát biên window | Window được phát/giữ theo quy tắc [start, end) và watermark |
| Late event sau watermark | Counter late và side output/drop/update đúng cấu hình |
| Join một phía bị trễ | Pending join count/age tăng; timeout hoạt động đúng |
| Sink timeout và retry | Pending commit/ACK, retry, success/failure thể hiện đúng; không gọi output đã commit sớm |
| Checkpoint bị lỗi | Metric thất bại, tuổi checkpoint thành công và trạng thái recovery chính xác |
| Rescale/restart | Metric partition không đếm đôi; state/window/timer được khôi phục nhất quán |
| Backfill dữ liệu lịch sử | Không cảnh báo sai vì watermark cách xa wall clock |

Với unit test metric counter, kiểm tra tăng đúng một lần cho một **sự kiện logic** hoặc một lần thử **theo định nghĩa đã đặt**. Ví dụ `lateEventsTotal` phải nói rõ đếm event bị coi late ở lần xử lý hiện tại hay số event logic duy nhất sau deduplication; replay có thể làm counter khác nếu không xác định quy ước.

Ở integration test, có thể chèn lỗi có kiểm soát và đối chiếu **metric + output nghiệp vụ**: backlog cuối về mức kỳ vọng, watermark tiến qua mốc cần thiết, join/window state hoàn tất và sink không tạo thêm bản ghi ngoài cam kết. Metric không thay thế kiểm chứng kết quả.

## 12. Checklist vận hành

Trước khi đưa pipeline vào production, xác nhận:

- [ ] Có định nghĩa rõ event time, xử lý watermark, allowed lateness và phát hiện idle.
- [ ] Dashboard phân biệt source backlog, queue nội bộ, sink pending và state nghiệp vụ.
- [ ] Watermark được thể hiện ở đúng operator và theo partition/task; có khả năng xem input giữ min.
- [ ] Các metric có đơn vị, ý nghĩa offset và hành vi khi restart/rescale được mô tả.
- [ ] Có biểu đồ ingress/processed rate, backlog age, backpressure, retry và checkpoint.
- [ ] Có metric đếm window mở, join pending, async in-flight, commit pending khi pipeline dùng các chức năng đó.
- [ ] Cảnh báo dựa trên SLO và mode realtime/backfill/batch; xử lý trạng thái mọi nguồn đều idle.
- [ ] Các nhãn metric và log tránh thông tin nhạy cảm hoặc cardinality cao.
- [ ] Có test event đến muộn, partition chậm/idle, sink chậm, restart và rescale.
- [ ] Runbook nêu cách chứng minh pipeline đã phục hồi cả **tiến độ** lẫn **đầu ra đúng**.

## 13. Câu hỏi tự kiểm tra

1. Tại sao watermark toàn cục 12:00:10 dù một partition đã đạt 12:00:40? Thay đổi nào khiến watermark có thể tiến lên, và rủi ro nếu dùng idle sai là gì?
2. Một source có backlog = 0 nhưng một cửa sổ vẫn chưa có kết quả. Bạn sẽ kiểm tra những tín hiệu nào trước?
3. Nếu source processed rate lớn nhưng sink pending commit tăng liên tục, chỉ tăng số consumer có giải quyết vấn đề không? Vì sao?
4. Khi replay một ngày dữ liệu cũ trong 15 phút, chỉ số `now - watermark` có phản ánh pipeline đang lỗi không?
5. Sự khác nhau giữa window còn giữ state để chấp nhận late event và window chưa từng phát kết quả là gì?
6. Vì sao khi alert về backlog cần theo dõi cả tuổi bản ghi cũ nhất thay vì chỉ tổng số bản ghi?

Ba tín hiệu **watermark, dữ liệu tồn và trạng thái chưa hoàn tất** chỉ thực sự có ích khi được gắn với một ranh giới xử lý cụ thể và một cam kết kết quả rõ ràng. Theo dõi đồng thời tiến độ event time, lượng công việc đang chờ, trạng thái window/join/async và tiến độ sink/checkpoint giúp đội vận hành nhận biết hệ thống đang chậm ở đâu, tránh đánh dấu dữ liệu hợp lệ là muộn và kiểm chứng pipeline tiếp tục sinh kết quả đúng sau sự cố.
