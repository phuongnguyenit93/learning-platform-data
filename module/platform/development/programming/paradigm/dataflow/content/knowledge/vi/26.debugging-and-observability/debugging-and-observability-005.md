# Theo dõi watermark, cửa sổ và kích thước trạng thái

> **Ý chính:** Trong pipeline streaming, watermark cho biết tiến độ event time mà hệ thống ước lượng, window xác định phạm vi dữ liệu cần giữ và state lưu thông tin phục vụ các event tiếp theo. Khi watermark đứng yên, late event tăng hoặc state phình to, chỉ nhìn throughput tổng thể thường không đủ để tìm nguyên nhân. Cần quan sát đồng thời tiến độ từng source, backlog, event age, window/pane, số key và window đang hoạt động, timer, state backend và tài nguyên worker. Những tín hiệu này giúp phân biệt source chậm, hot key, trigger sai, allowed lateness quá dài, state không được cleanup hay sink đang nghẽn.

Bài học thuộc chương **Gỡ lỗi và quan sát** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối mô hình dataflow với vận hành pipeline phân tán: source phát event, watermark biểu diễn tiến độ event time, window gom dữ liệu, trigger phát pane và state giữ thông tin theo key/window. Trọng tâm là hiểu các chỉ số cần theo dõi, cách diễn giải quan hệ giữa watermark, backlog và event age, cách ước lượng kích thước state, nhận diện hot key và xây dựng quy trình điều tra khi độ trễ hoặc memory tăng.

## 1. Vì sao phải theo dõi watermark, window và state cùng nhau?

Một pipeline streaming có thể vẫn nhận event đều nhưng kết quả ở sink đã cũ nhiều phút. Một pipeline khác có thể phát kết quả đúng thời điểm nhưng state tăng liên tục và cuối cùng worker hết memory.

Ba khái niệm liên hệ trực tiếp:

- **Watermark:** tiến độ event time mà source/runner ước lượng đã được quan sát.
- **Window:** phạm vi event được nhóm để tính toán và phát kết quả.
- **State:** dữ liệu tạm được giữ theo key/window để phục vụ aggregate, join, deduplication hoặc timer.

~~~mermaid
flowchart LR
    S["Source events"] --> W["Watermark progress"]
    S --> B["Window assignment"]
    W --> T["Trigger / lateness"]
    B --> T
    T --> P["Pane output"]
    B --> ST["Keyed / window state"]
    T --> ST
    ST --> C["Cleanup"]
    P --> K["Sink"]
~~~

Nếu watermark chậm, window có thể giữ state lâu hơn và late pane xuất hiện muộn. Nếu key cardinality tăng, state tăng dù watermark vẫn tiến. Nếu trigger phát quá thường xuyên, sink có thể chậm và backlog tăng. Vì vậy, cần xem những tín hiệu này trong cùng một timeline.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt watermark lag, source backlog và event age.
2. Theo dõi watermark theo source, partition và stage.
3. Hiểu window, pane, trigger và allowed lateness ảnh hưởng state ra sao.
4. Ước lượng state size, active key/window và số timer.
5. Nhận diện hot key, state growth và cleanup bất thường.
6. Dùng Beam Metrics cùng metric native của runner.
7. Thiết kế dashboard, alert và quy trình điều tra.
8. Phân biệt dấu hiệu nghẽn source, processing, state backend và sink.

## 2. Event time, processing time và watermark

Ba mốc thời gian cần được phân biệt khi đọc dashboard:

| Khái niệm | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra theo timestamp của event | Dữ liệu đang mô tả thời điểm nào? |
| **Processing time** | Thời điểm worker thực hiện xử lý | Worker xử lý event lúc nào? |
| **Watermark** | Ước lượng tiến độ event time của source/runner | Hệ thống tin rằng đã tiến tới event time nào? |

Watermark không phải đồng hồ wall-clock và không nhất thiết bằng timestamp của event mới nhất vừa nhận. Một source có thể nhận event timestamp 10:10 nhưng watermark chỉ ở 10:04 vì vẫn có khả năng event cũ hơn sẽ đến.

### 2.1. Watermark lag

Một cách biểu diễn watermark lag gần đúng:

\[
WatermarkLag = WallClockNow - Watermark
\]

Phải bảo đảm các mốc thời gian được so sánh cùng timezone và clock đủ đồng bộ. Đây là chỉ số vận hành để biết watermark đang chậm bao xa so với thời gian hiện tại; nó không chứng minh event bị mất.

Ví dụ:
- Wall clock hiện tại: 10:20.
- Watermark: 10:15.
- Watermark lag: khoảng 5 phút.

Nếu watermark lag tăng liên tục, cần tìm source/partition hoặc stage đang giữ watermark lại.

### 2.2. Event age khác watermark lag

Event age có thể đo:

\[
EventAge = ProcessingTime - EventTimestamp
\]

Event age cho biết một event cụ thể đã cũ bao lâu khi được xử lý. Watermark lag phản ánh tiến độ event time của luồng. Hai chỉ số có thể khác nhau:

- Watermark lag cao nhưng event age của các event mới vẫn thấp: có thể source giữ watermark bảo thủ vì partition im lặng hoặc có event timestamp cũ chưa tới.
- Watermark lag thấp nhưng event age cao: có thể một nhóm event cũ được replay hoặc producer gửi timestamp sai.
- Cả hai cao: có thể source backlog, consumer chậm hoặc upstream bị gián đoạn.

Không dùng event timestamp lớn nhất đã thấy làm watermark thay thế.

## 3. Source backlog và watermark progress

Backlog là dữ liệu đang chờ source đọc hoặc đang chờ được xử lý. Watermark là tín hiệu tiến độ event time. Một nguồn có thể có backlog lớn nhưng watermark vẫn tiến, hoặc backlog nhỏ nhưng watermark bị giữ do partition không phát tiến độ.

Các metric cần xem theo source:
- Input rate và output/read rate.
- Backlog count hoặc backlog bytes.
- Tuổi của message cũ nhất đang chờ.
- Watermark hiện tại.
- Số partition active/idle.
- Offset hoặc sequence đã đọc/commit.
- Error, retry và throttling của source.

~~~mermaid
flowchart TD
    A["Source dashboard"] --> B{"Backlog tăng?"}
    B -->|Có| C{"Read rate thấp?"}
    C -->|Có| D["Kiểm tra source quota, partition, network"]
    C -->|Không| E["Kiểm tra downstream backpressure"]
    B -->|Không| F{"Watermark đứng yên?"}
    F -->|Có| G["Kiểm tra idle partition / timestamp / watermark policy"]
    F -->|Không| H["Kiểm tra stage và sink latency"]
~~~

### 3.1. Nhiều partition và watermark chậm

Trong một số runner/source, watermark downstream bị giới hạn bởi input chậm nhất. Một partition không phát event hoặc không cập nhật watermark có thể giữ tiến độ của cả stage.

Khi điều tra:
1. So sánh watermark từng partition nếu source/runner cung cấp.
2. Tìm partition có backlog hoặc message age bất thường.
3. Kiểm tra partition có thực sự idle hay bị mất kết nối.
4. Xem watermark policy và idle timeout của source.
5. Kiểm tra event timestamp có nằm trong tương lai hoặc quá cũ.
6. Xác minh watermark có tiến lại sau khi partition hoạt động.

Không đánh dấu partition idle chỉ để làm watermark nhảy nhanh nếu partition vẫn có thể phát event cũ. Điều đó có thể làm tăng late data và thay đổi kết quả nghiệp vụ.

## 4. Watermark của nhiều input và stage

Khi một transform phụ thuộc nhiều PCollection, tiến độ của downstream thường bị ràng buộc bởi input chậm nhất theo semantics và cách runner triển khai.

Ví dụ một join nhận:
- Stream giao dịch có watermark 10:18.
- Stream tỷ giá có watermark 10:12.

Watermark downstream có thể chỉ tiến gần mốc 10:12, vì vẫn cần chờ dữ liệu tỷ giá cho event time cũ hơn.

Khi watermark downstream chậm:
- Xem watermark của từng input.
- Xác định input nào đang giữ tiến độ.
- Kiểm tra source backlog, partition idle và timestamp.
- Xem transform có giữ event hoặc timer lâu không.
- Kiểm tra runner stage boundary và shuffle.

Đừng chỉ xem watermark cuối pipeline. Watermark ở source, sau window/group và trước sink có thể cho biết vị trí tiến độ bị giữ lại.

## 5. Window và allowed lateness ảnh hưởng state thế nào?

Window xác định event thuộc nhóm nào. Với keyed aggregation, state thường gắn với key và window. Allowed lateness giữ state sống thêm sau khi watermark vượt cuối window để chấp nhận late event.

Một mô hình gần đúng cho số state cell:

\[
ActiveStateCells \approx ActiveKeys \times ActiveWindowsPerKey
\]

Đây là ước lượng đơn giản; thực tế còn phụ thuộc state descriptor, session merge, timer, side input và cách runner lưu state.

Các yếu tố làm state sống lâu hoặc tăng:
- Window duration dài.
- Allowed lateness lớn.
- Trigger phát nhiều pane và cần giữ accumulator.
- Nhiều key mới xuất hiện.
- Session window liên tục được mở rộng/merge.
- Watermark chậm.
- Cleanup timer không được kích hoạt như dự kiến.

### 5.1. Window duration và số window đang hoạt động

Fixed window 5 phút thường giữ ít window đồng thời hơn fixed window 24 giờ với cùng tốc độ key. Sliding window có thể đưa một event vào nhiều window chồng lấp, làm số state cell tăng theo số window mà event tham gia.

Session window có thể merge khi event mới nối các session gần nhau. Một key có hoạt động liên tục có thể duy trì session lâu hơn kỳ vọng.

### 5.2. Allowed lateness không phải TTL chung

Allowed lateness quy định khoảng chấp nhận event đến muộn tương quan với end-of-window và watermark. Nó không tự giới hạn mọi loại state khác trong pipeline.

State phục vụ deduplication, join hoặc cache có lifecycle riêng. Cần định nghĩa cleanup/TTL theo từng loại state, không giả định thay đổi allowed lateness sẽ dọn mọi dữ liệu.

## 6. Pane và trigger có thể làm state và sink tăng

Một window có thể phát early, on-time và late pane. Nếu trigger quá thường xuyên:
- Sink nhận nhiều output hơn.
- State phải được giữ và cập nhật giữa các lần firing.
- Checkpoint hoặc persistence có thể tăng.
- Downstream có thể bị quá tải.

Accumulating pane thường phát snapshot tích lũy. Discarding pane phát phần mới kể từ lần firing trước. Nếu sink hiểu sai semantics, dữ liệu có thể bị cộng trùng hoặc ghi đè sai.

Theo dõi:
- Số pane mỗi window.
- Early/on-time/late firing count.
- Số late event.
- Output rate so với input rate.
- Sink write latency và duplicate/retraction.
- State retention sau firing.

Nếu số pane tăng đột ngột, xem trigger, processing-time timer và event burst trước khi tăng capacity sink.

## 7. Những chỉ số cần theo dõi

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| Source | Input rate, backlog count/bytes | Tốc độ nhận và dữ liệu chờ |
| Source | Oldest message age | Tuổi dữ liệu chờ lâu nhất |
| Time | Source/stage watermark | Tiến độ event time |
| Time | Watermark lag | Khoảng cách với wall clock |
| Time | Event age p50/p95/p99 | Độ mới của event khi xử lý |
| Window | Active windows, pane count | Số window và số lần phát |
| Late data | Late event / too-late count | Mức event đến muộn |
| State | Active keys, state entries | Quy mô logical state |
| State | Estimated state bytes | Ước lượng dung lượng state |
| State | Pending timers | Timer đang chờ |
| Runtime | Heap, GC, CPU, worker memory | Áp lực tài nguyên |
| State backend | Read/write latency, checkpoint bytes | Chi phí state I/O |
| Sink | Write latency, throughput, retry | Khả năng tiêu thụ output |

Không phải runner nào cũng cung cấp cùng tên metric hoặc cùng độ chi tiết. Dùng Beam Metrics cho metric do ứng dụng định nghĩa và dashboard native của runner cho watermark, backlog, worker, checkpoint và state backend.

## 8. Đo event age bằng Beam Metrics

Beam Metrics có thể ghi counter, distribution và gauge cho logic nghiệp vụ. Ví dụ dưới đây đo event age khi DoFn xử lý event.

~~~java
public class MeasureEventAgeFn extends DoFn<OrderEvent, OrderEvent> {
    private static final Distribution EVENT_AGE_MS =
        Metrics.distribution("orders", "event_age_ms");

    private static final Counter VERY_OLD_EVENTS =
        Metrics.counter("orders", "very_old_events");

    @ProcessElement
    public void process(
        @Element OrderEvent event,
        @Timestamp Instant eventTimestamp,
        OutputReceiver<OrderEvent> output
    ) {
        long ageMs = Math.max(
            0L,
            Instant.now().toEpochMilli() - eventTimestamp.getMillis()
        );

        EVENT_AGE_MS.update(ageMs);

        if (ageMs > 60_000L) {
            VERY_OLD_EVENTS.inc();
        }

        output.output(event);
    }
}
~~~

Metric này đo event age tại thời điểm DoFn xử lý, không phải watermark lag và cũng không phải định nghĩa chính xác event late theo window. Nếu clock của worker lệch hoặc event timestamp sai, giá trị có thể âm hoặc bất thường; ví dụ clamp âm về 0 để tránh metric gây hiểu nhầm, nhưng vẫn nên có metric riêng cho future timestamp.

### 8.1. Metric custom cần tránh cardinality cao

Không tạo một metric name hoặc label riêng cho từng order ID, user ID hay key. Hàng triệu series metric sẽ làm hệ thống monitoring quá tải.

Nên:
- Dùng dimension có tập giá trị hữu hạn như stage, region, event type.
- Dùng Distribution cho latency và kích thước.
- Dùng Counter cho số event/lỗi/drop.
- Dùng Gauge cho snapshot có ý nghĩa rõ.
- Dùng structured log hoặc trace để điều tra một key cụ thể.
- Lấy top-N key từ sampling hoặc diagnostic job thay vì metric label vô hạn.

## 9. Theo dõi watermark bằng công cụ của runner

Beam Metrics không cung cấp một API portable duy nhất để đọc watermark hiện tại của mọi PCollection trên mọi runner. Watermark và backlog thường được hiển thị qua metric native của runner hoặc source connector.

Ví dụ nơi quan sát:
- Google Cloud Dataflow: job graph, system lag, data freshness, backlog và worker metrics theo loại job/connector.
- Apache Flink: Web UI, operator watermark, backpressure, busy/idle time, checkpoint và state backend.
- Apache Spark Structured Streaming: query progress, input rows, processing rate, event-time progress và state operator metrics.
- Prometheus/Grafana: tổng hợp metric exporter hoặc custom metric đã được instrument.

Tên metric và khả năng quan sát thay đổi theo phiên bản và connector. Khi migration, phải xác minh dashboard thực sự hiển thị metric của runner đang chạy.

### 9.1. Source watermark và stage watermark

Nên xem ít nhất:
1. Watermark tại source.
2. Watermark sau transform tốn chi phí.
3. Watermark trước sink hoặc window output.
4. Backlog và processing latency tại cùng thời điểm.

Nếu source watermark đứng yên, điều tra ingest. Nếu source watermark tiến nhưng stage watermark đứng, tìm transform, shuffle hoặc input khác. Nếu stage watermark tiến nhưng sink freshness kém, kiểm tra output buffer và sink.

## 10. Ước lượng kích thước state

State size có thể được nhìn ở hai lớp:

- **Logical state:** số key, số window, số entry, số timer và kích thước dữ liệu nghiệp vụ đang giữ.
- **Physical state:** bytes thực tế trong backend, checkpoint, local cache, serialization overhead, index và metadata.

Không phải Beam runner nào cũng cung cấp metric portable để đọc chính xác bytes state cho từng key/window. Một DoFn cũng không có API chung để liệt kê toàn bộ state của mọi key. Dùng metric native của runner để theo dõi physical state; dùng custom metrics để ước lượng logical state.

Một mô hình gần đúng:

\[
EstimatedStateBytes \approx EntryCount \times AverageSerializedEntryBytes
\]

Nếu state có nhiều cấu trúc:
\[
EstimatedStateBytes \approx \sum_i EntryCount_i \times AverageSerializedBytes_i
\]

Đây là ước lượng, không bao gồm đầy đủ backend index, timer metadata, checkpoint overhead và replication.

### 10.1. Đo logical state

Có thể instrument:
- Số entity/key đang hoạt động theo cửa sổ quan sát.
- Số item thêm/xóa khỏi state.
- Số entry trong accumulator.
- Số timer được tạo và xóa.
- Kích thước payload ước lượng.
- Thời gian state tồn tại.
- Số session đang mở.

Nếu không thể đếm active key chính xác trong distributed execution, dùng sampling hoặc aggregate counter theo partition và ghi rõ sai số. Không dùng static HashSet trong DoFn để giả lập tập key toàn cục.

### 10.2. Đo physical state

Theo runner/backend, xem:
- Total state bytes hoặc checkpoint bytes.
- State read/write latency.
- Number of state entries nếu có.
- RocksDB/local disk usage nếu backend dùng RocksDB.
- Checkpoint duration và failure.
- Restore time.
- Compaction hoặc spill.
- Worker memory và disk pressure.

Không so sánh trực tiếp state bytes giữa hai runner nếu serialization, compression và metadata khác nhau. So sánh xu hướng trong cùng cấu hình hoặc chuẩn hóa theo số event/key.

## 11. Active key, cardinality và hot key

Key cardinality là số lượng key khác nhau được quan sát trong một phạm vi. Với keyed state, mỗi key có thể giữ state qua nhiều window.

Cardinality tăng có thể đến từ:
- User hoặc device mới.
- Key có timestamp hoặc UUID được tạo sai.
- Key không được canonicalize.
- Dedup key có TTL quá dài.
- Join key bị mở rộng ngoài dự kiến.
- Event lỗi tạo key null/default chung hoặc key ngẫu nhiên.

Hot key là key nhận lượng event lớn hơn nhiều key khác. Nó có thể làm một partition/worker xử lý quá tải dù tổng throughput của job không cao.

Theo dõi:
- Key count theo thời gian.
- Top key theo event rate.
- Max/median event count per key.
- State bytes hoặc entry count theo partition.
- Processing time và backlog theo key-group/partition.
- Skew giữa worker.

Không gắn mọi key vào metric label. Dùng sampled log, trace, top-K aggregation hoặc diagnostic side output có giới hạn.

## 12. Phát hiện state không được cleanup

Dấu hiệu:
- Active state entries tăng dù input rate ổn định.
- State bytes không giảm sau khi watermark vượt cleanup horizon.
- Số timer pending tăng liên tục.
- Window cũ vẫn giữ dữ liệu lâu hơn policy.
- Heap/disk/checkpoint tăng qua từng chu kỳ.
- Restart/restore mất nhiều thời gian hơn.

Các nguyên nhân có thể:
- Watermark không tiến.
- Allowed lateness quá dài.
- Global window hoặc session không có lifecycle phù hợp.
- Timer không được xóa.
- Key cardinality tăng.
- State update không ghi đè mà liên tục append.
- Cleanup logic không được gọi theo semantics của runner.
- Side input/cache giữ object ngoài state window.

### 12.1. Phân biệt state retention có chủ đích và leak

State tăng không tự động là leak. Nếu số key active hoặc số window active cũng tăng tương ứng, hệ thống có thể đang xử lý tải lớn hơn.

So sánh:
- Input rate và distinct key rate.
- Active windows và watermark.
- State bytes trên mỗi key/window.
- Timer count.
- State age distribution.
- Tốc độ cleanup.
- Backlog và event age.

Một chỉ số hữu ích là state bytes trên mỗi active key hoặc mỗi triệu event. Nếu chỉ số này tăng liên tục với workload tương đương, cần điều tra logic lưu state hoặc serialization.

## 13. Watermark đứng yên: quy trình điều tra

Khi watermark không tiến:
1. Xác định watermark đứng ở source, stage hay toàn job.
2. So sánh watermark từng partition/input.
3. Kiểm tra source backlog và oldest message age.
4. Kiểm tra partition idle hoặc disconnected.
5. Kiểm tra timestamp tương lai, timestamp sai đơn vị hoặc out-of-order burst.
6. Xem transform đang chạy lâu, blocking hoặc chờ external service.
7. Kiểm tra shuffle, worker saturation và checkpoint.
8. Xem downstream multi-input có một nhánh chậm hơn không.
9. Xác minh watermark policy và idle timeout.
10. Kiểm tra watermark có phục hồi sau khi xử lý nguyên nhân hay không.

Không sửa bằng cách ép watermark tiến nhanh trước khi hiểu hậu quả. Watermark tiến nhanh có thể khiến event hợp lệ bị xem là too late.

## 14. Late event tăng: quy trình điều tra

Khi late event hoặc late pane tăng:
- Kiểm tra event age p95/p99.
- So sánh event time với source watermark.
- Xem producer retry, network delay và broker backlog.
- Kiểm tra partition skew hoặc partition im lặng.
- Xem trigger và allowed lateness.
- Xác minh timestamp assignment và timezone.
- Kiểm tra replay/backfill có giữ timestamp lịch sử không.
- Xem sink có chấp nhận pane update và dedup không.

Late event tăng có thể là dấu hiệu watermark tiến nhanh hơn dữ liệu đến, nhưng cũng có thể do producer phát event cũ hoặc replay. Không tự động tăng allowed lateness: điều đó làm state giữ lâu hơn và có thể tăng memory.

## 15. State size tăng: quy trình điều tra

Khi state bytes hoặc checkpoint tăng:
1. So sánh input rate, distinct key rate và active window count.
2. Kiểm tra state bytes per key/window.
3. Tìm key skew và key bất thường.
4. Kiểm tra allowed lateness và watermark progress.
5. Kiểm tra timer count và cleanup rate.
6. Xem state đang overwrite, append hay giữ lịch sử.
7. Kiểm tra join fan-out và số unmatched record.
8. Kiểm tra session merge và window overlap.
9. Xem coder/serialization có làm payload phình không.
10. Kiểm tra cache, side input và object ngoài state.
11. Kiểm tra checkpoint/compaction/restore.
12. Thử giảm state trong môi trường test và xác minh kết quả nghiệp vụ.

Không xóa state production chỉ để giảm memory khi chưa biết state đó bảo vệ invariant nào. Nếu cần thay đổi TTL hoặc schema state, phải có kế hoạch migration và replay/reconciliation.

## 16. Join và state growth

Join streaming thường giữ record của một phía để ghép với record tương ứng ở phía kia. Nếu một input chậm hoặc không phát matching key, state có thể tích lũy.

Theo dõi:
- Pending unmatched records theo side.
- Join match rate.
- State bytes theo key/window.
- Age của record chờ lâu nhất.
- Late join count.
- TTL/cleanup count.
- Key skew và join fan-out.

Nếu một phía ngừng phát, watermark downstream có thể chậm và state join giữ lâu. Nếu key không bao giờ match, TTL hoặc window bound cần giới hạn thời gian chờ.

Không chọn TTL ngắn đến mức làm mất match hợp lệ. TTL phải dựa trên SLA của hai nguồn và event-time lateness.

## 17. Dashboard nên tổ chức theo câu hỏi

Một dashboard hiệu quả trả lời được các câu hỏi vận hành:

| Panel | Câu hỏi |
| --- | --- |
| Source rate/backlog | Producer có đang vượt tốc độ đọc? |
| Watermark per source/stage | Tiến độ event time bị giữ ở đâu? |
| Watermark lag/event age | Kết quả đang cũ bao lâu? |
| Late/too-late events | Có event đến sau watermark hoặc cleanup không? |
| Active windows/panes | Trigger/window có tạo quá nhiều output? |
| Active keys/state entries | Cardinality và logical state có tăng? |
| State bytes/checkpoint | Physical state có phình? |
| Timers/cleanup | State có được giải phóng? |
| Worker CPU/memory/GC | Worker có bị saturation? |
| Sink latency/backlog | Output có được tiêu thụ kịp? |
| Hot key/skew | Tải có tập trung vào một số key? |

Nên có dashboard tổng quan và dashboard drill-down theo source, stage, key-group/partition và sink. Dùng cùng time range để so sánh metric; tránh dashboard có panel dùng aggregation window khác nhau gây kết luận sai.

## 18. Alert theo xu hướng và kết hợp tín hiệu

Alert chỉ dựa vào một ngưỡng tuyệt đối dễ gây nhiễu. Ví dụ watermark lag 30 giây có thể bình thường với một source, nhưng nghiêm trọng với một pipeline yêu cầu freshness 5 giây.

Một số quy tắc gợi ý:
- Watermark lag vượt SLO trong nhiều cửa sổ liên tiếp.
- Watermark không tiến trong một khoảng thời gian khi input vẫn đến.
- Backlog và oldest message age cùng tăng.
- Late event ratio tăng so với baseline.
- State bytes tăng liên tục trong khi active key/window ổn định.
- Pending timer tăng nhưng cleanup rate gần 0.
- Checkpoint duration hoặc failure tăng.
- Sink latency tăng đồng thời output backlog tăng.
- Worker memory/GC vượt ngưỡng an toàn.
- Một partition hoặc key-group lệch mạnh so với median.

Alert nên có:
- Metric và dimension rõ.
- Ngưỡng, thời gian duy trì và severity.
- Link tới dashboard/runbook.
- Hành động ban đầu và owner.
- Điều kiện tự phục hồi hoặc escalation.

## 19. Ví dụ: instrument event age và late pane

Ví dụ sau ghi event age và số event được xử lý. Event age là tín hiệu freshness; để đếm pane late, có thể thêm một DoFn pane-aware sử dụng PaneInfo theo API của phiên bản Beam đang dùng.

~~~java
public class ObservePaymentsFn extends DoFn<PaymentEvent, PaymentEvent> {
    private static final Counter PROCESSED =
        Metrics.counter("payments", "processed");

    private static final Distribution EVENT_AGE =
        Metrics.distribution("payments", "event_age_ms");

    private static final Counter FUTURE_TIMESTAMP =
        Metrics.counter("payments", "future_timestamp");

    @ProcessElement
    public void process(
        @Element PaymentEvent event,
        @Timestamp Instant eventTimestamp,
        OutputReceiver<PaymentEvent> output
    ) {
        long age = Instant.now().toEpochMilli()
            - eventTimestamp.getMillis();

        if (age < 0) {
            FUTURE_TIMESTAMP.inc();
        } else {
            EVENT_AGE.update(age);
        }

        PROCESSED.inc();
        output.output(event);
    }
}
~~~

Các metric trên không thay thế watermark metric của runner. Chúng giúp đo freshness và chất lượng timestamp ở ranh giới DoFn. Watermark progress, backlog, state backend bytes và checkpoint cần lấy từ runner/source metrics tương ứng.

## 20. Ví dụ: ước lượng logical state theo key

Một aggregate có thể ghi nhận số entry đang hoạt động và kích thước serialized ước lượng mỗi lần state thay đổi. Ví dụ minh họa ý tưởng instrumentation; phần cập nhật metric cần được đồng bộ với logic add/remove state thực tế.

~~~java
private static final Counter ACTIVE_ENTRIES_ADDED =
    Metrics.counter("state", "entries_added");

private static final Distribution ENTRY_BYTES =
    Metrics.distribution("state", "estimated_entry_bytes");

void recordStateInsert(byte[] encodedKey, byte[] encodedValue) {
    ACTIVE_ENTRIES_ADDED.inc();
    ENTRY_BYTES.update(encodedKey.length + encodedValue.length);
}
~~~

Counter added không phải active entry count nếu không có metric giảm khi cleanup. Trong production, cần ghi nhận insert/delete hoặc dùng gauge/snapshot từ nguồn authoritative. Không cộng dồn một counter rồi gọi nó là state size hiện tại.

Đối với distributed state, metric per-key có thể khó tổng hợp chính xác. Hãy chọn một cách đo có giới hạn cardinality và ghi rõ đây là estimate hay exact count.

## 21. Ví dụ tình huống: watermark chậm và state tăng

Một pipeline nhận event thanh toán từ 24 partition:
- Input rate ổn định.
- Backlog tăng ở một partition.
- Watermark toàn stage đứng yên.
- Late pane tăng.
- State bytes tăng.
- Worker memory vẫn chưa đạt giới hạn.

Một cách điều tra hợp lý:
1. Xác định partition backlog cao có oldest message age bất thường.
2. Kiểm tra source read rate, throttling và kết nối.
3. Xem partition có timestamp outlier hoặc event bị replay không.
4. Xác định watermark policy có chờ partition đó hay không.
5. Đo số active window/key đang được giữ vì watermark chưa qua cleanup horizon.
6. Kiểm tra late pane và allowed lateness.
7. Khôi phục source throughput hoặc xử lý partition lỗi.
8. Theo dõi watermark tiến lại, state cleanup và memory giảm theo thời gian.

Không tăng allowed lateness hoặc worker memory ngay từ đầu. Nếu nguyên nhân là một partition bị nghẽn, hai thay đổi đó có thể chỉ làm vấn đề kéo dài và tốn tài nguyên hơn.

## 22. Runbook khi state hoặc watermark bất thường

Khi nhận alert, thu thập:
- Job ID, runner/SDK version và deployment revision.
- Thời điểm bắt đầu bất thường.
- Source/partition và stage liên quan.
- Watermark, backlog, event age và input rate.
- Active window/key, state bytes, timers và checkpoint.
- Worker CPU, heap, GC, disk và network.
- Sink latency, retry và output freshness.
- Thay đổi gần đây ở schema, key, window, trigger hoặc allowed lateness.

Sau đó:
1. Xác định symptom chính: watermark stall, late event, state growth hay sink lag.
2. So sánh với baseline cùng khung thời gian và tải.
3. Tìm stage/partition/key-group lệch.
4. Kiểm tra thay đổi cấu hình và dữ liệu đầu vào.
5. Chọn hành động giảm tải có thể rollback.
6. Không xóa state hoặc bỏ event nếu chưa có phê duyệt nghiệp vụ.
7. Theo dõi recovery qua watermark, backlog, state cleanup và output freshness.
8. Ghi lại root cause và ngưỡng cảnh báo cần điều chỉnh.

## 23. Các sai lầm thường gặp

### 23.1. Đồng nhất watermark với thời gian hiện tại

Watermark là ước lượng tiến độ event time, không phải wall clock.

### 23.2. Dùng event age thay cho watermark lag

Event age đo một event; watermark lag đo tiến độ của luồng.

### 23.3. Chỉ theo dõi watermark cuối pipeline

Không thấy được source hoặc stage nào giữ tiến độ. Cần drill-down theo input và operator.

### 23.4. Tăng allowed lateness khi late event tăng

Điều này giữ state lâu hơn và có thể làm memory tăng. Trước hết cần tìm nguồn gây trễ.

### 23.5. Coi counter cộng dồn là state size hiện tại

Cần insert/delete, snapshot hoặc metric authoritative. Counter tăng mãi không phải active state.

### 23.6. Gắn key ID vào label metric

Cardinality monitoring sẽ bùng nổ. Dùng sampling, logs và top-K analysis.

### 23.7. Giả định runner cung cấp cùng metric

Tên, độ chi tiết và semantics metric phụ thuộc runner, connector và version.

### 23.8. Xóa state để chữa memory pressure

Có thể làm mất invariant, dedup hoặc khả năng join. Phải hiểu ownership và lifecycle trước khi cleanup.

## 24. Quy trình thiết kế observability cho streaming state

1. **Định nghĩa freshness SLO:** output được phép cũ bao lâu.
2. **Định nghĩa watermark target:** theo source/stage phù hợp.
3. **Instrument event age:** đo p50/p95/p99 và timestamp bất thường.
4. **Theo dõi backlog:** count, bytes và oldest message age.
5. **Theo dõi window:** active windows, pane count, late/too-late rate.
6. **Theo dõi state:** active key, entry, estimated bytes và timer.
7. **Theo dõi backend:** checkpoint, state read/write, disk và restore.
8. **Theo dõi skew:** top key/partition và phân phối tải.
9. **Theo dõi sink:** latency, throughput, retry và output age.
10. **Tạo dashboard:** cùng timeline và drill-down rõ.
11. **Đặt alert:** kết hợp nhiều tín hiệu và baseline.
12. **Viết runbook:** symptom, query, bước kiểm tra và rollback.
13. **Kiểm thử overload:** source chậm, late burst, hot key và sink outage.
14. **Đối soát dữ liệu:** completeness, duplicate và replay sau recovery.

## 25. Bài thực hành: điều tra watermark đứng yên và state tăng

Một pipeline tổng hợp doanh thu theo cửa hàng trên fixed window 10 phút, allowed lateness 30 phút. Sau một đợt triển khai:
- Input rate gần như không đổi.
- Watermark lag tăng từ 20 giây lên 8 phút.
- Một source partition có backlog tăng.
- Late event ratio tăng gấp ba.
- State backend bytes tăng 60%.
- Pending timer tăng.
- Sink latency không đổi.

Hãy trả lời:

1. Tín hiệu nào cho thấy vấn đề bắt đầu ở source?
2. Vì sao một partition có thể giữ watermark của stage?
3. State tăng có thể liên quan gì đến watermark và allowed lateness?
4. Cần xem metric nào để xác định state tăng do active key hay do window retention?
5. Pending timer tăng có thể chỉ ra vấn đề gì?
6. Vì sao tăng allowed lateness có thể làm tình hình xấu hơn?
7. Làm thế nào phân biệt hot key với cardinality tăng đều?
8. Metric nào chứng minh source đã phục hồi?
9. Khi nào state bytes nên bắt đầu giảm?
10. Những kiểm tra nào cần làm trước khi xóa hoặc thay đổi state?

<details>
<summary>Gợi ý lời giải</summary>

Backlog tăng ở một partition trong khi input rate toàn hệ thống ổn định cho thấy cần điều tra source partition đó: read rate, oldest message age, throttling, network và timestamp. Nếu watermark downstream phụ thuộc input chậm nhất, partition có watermark không tiến có thể giữ stage watermark. Watermark chậm khiến window cũ và state liên quan còn sống lâu hơn; allowed lateness 30 phút làm khoảng retention lớn hơn.

So sánh active key, active window, state bytes per key/window, timer count và cleanup rate. Cardinality tăng thường làm số key tăng rộng; hot key tạo skew rõ giữa top key/partition và median. Pending timer tăng có thể do nhiều window/key active hoặc timer cleanup không chạy. Không tăng allowed lateness trước khi xử lý source lag. Source phục hồi khi read rate bắt kịp, backlog/oldest age giảm và watermark tiến đều. State bytes có thể giảm sau khi watermark vượt cleanup horizon và cleanup/checkpoint hoàn tất. Trước khi xóa state, xác minh invariant, dedup/join requirement, replay path, snapshot/backup và quy trình reconciliation.

</details>

### Câu hỏi tự kiểm tra

1. **Watermark lag là gì?** Khoảng cách giữa wall clock và watermark, dùng để quan sát tiến độ event time.
2. **Event age khác gì watermark lag?** Event age đo tuổi của một event; watermark lag đo tiến độ của stream.
3. **Vì sao một partition có thể giữ watermark?** Downstream progress có thể bị ràng buộc bởi input chậm nhất.
4. **Allowed lateness ảnh hưởng state ra sao?** Giữ window state lâu hơn để chấp nhận late event.
5. **ActiveStateCells gần đúng phụ thuộc gì?** Active keys và số active windows trên mỗi key.
6. **Beam có API portable để đọc chính xác state bytes mọi runner không?** Không; cần runner-native metrics và estimate ở tầng ứng dụng.
7. **Vì sao không gắn key vào metric label?** Cardinality metric có thể tăng không giới hạn.
8. **State bytes tăng luôn là leak không?** Không; cần so với active key/window, input và lifecycle.
9. **Khi nào watermark stall cần điều tra source?** Khi source backlog, partition lag hoặc timestamp bất thường cùng xuất hiện.
10. **Vì sao không tăng allowed lateness ngay khi late event tăng?** Vì có thể giữ state lâu hơn mà không xử lý nguyên nhân event đến trễ.

## 26. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Watermark** | Ước lượng tiến độ event time |
| **Watermark lag** | Khoảng cách giữa wall clock và watermark |
| **Event age** | Tuổi của event tại thời điểm xử lý |
| **Backlog** | Dữ liệu source chưa được đọc hoặc xử lý |
| **Window** | Phạm vi event được nhóm |
| **Pane** | Một lần trigger phát kết quả của window |
| **Allowed lateness** | Khoảng chấp nhận event muộn sau end-of-window |
| **Active key** | Key hiện có dữ liệu/state cần xử lý |
| **Cardinality** | Số lượng giá trị key khác nhau |
| **Hot key** | Key nhận tải lớn bất thường |
| **State entry** | Một phần tử logic được giữ trong state |
| **State backend** | Hệ thống lưu trữ state của runner |
| **Pending timer** | Timer đã đăng ký nhưng chưa fire |
| **Checkpoint** | Điểm lưu tiến độ và state để recovery |
| **State cleanup** | Giải phóng state hết lifecycle |
| **Freshness SLO** | Mục tiêu độ mới của kết quả |
| **Event-time progress** | Mức tiến triển của xử lý theo event time |

## 27. Kết luận

Watermark, window và state tạo thành một chuỗi phụ thuộc quan trọng trong streaming dataflow. Watermark chậm có thể kéo dài vòng đời window và state; cardinality hoặc hot key tăng có thể làm state phình dù watermark vẫn tiến; trigger và sink chậm có thể tạo backlog và giảm freshness. Chỉ nhìn một metric riêng lẻ thường không đủ để kết luận.

Hãy quan sát watermark theo source và stage, kết hợp backlog và event age; theo dõi active window, pane, late event, key cardinality, state bytes, timer và cleanup; dùng Beam Metrics cho logic ứng dụng cùng metric native của runner cho watermark và state backend. Khi điều tra, tìm nơi tiến độ bị giữ, xác định state tăng vì key, window hay lifecycle, rồi thay đổi có kiểm chứng. Một dashboard và runbook tốt giúp phát hiện sớm saturation, tránh xóa state sai và giữ output đáp ứng freshness cùng completeness SLO.
