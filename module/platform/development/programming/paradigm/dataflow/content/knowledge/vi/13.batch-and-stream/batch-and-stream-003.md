# Xử lý từng bản ghi và theo lô nhỏ (micro-batch)

## Mục tiêu bài học

Trong **Dataflow Programming**, dữ liệu có thể được xử lý ngay khi từng bản ghi đến hoặc được gom thành những lô nhỏ rồi xử lý cùng nhau. Hai cách tổ chức này thường được gọi là **record-at-a-time** và **micro-batch**.

Record-at-a-time đưa từng event qua pipeline ngay khi có thể, phù hợp với ứng dụng cần độ trễ thấp và phản hồi liên tục. Micro-batch gom nhiều event trong một khoảng thời gian ngắn hoặc tới khi đạt số lượng định trước, sau đó xử lý chúng như một nhóm. Cách thứ hai thường tận dụng tốt thao tác theo lô, vectorization và I/O hiệu quả hơn, nhưng thêm thời gian chờ gom dữ liệu.

Sau bài học, người học có thể:

- Phân biệt xử lý từng bản ghi, micro-batch và batch processing truyền thống.
- Phân tích đánh đổi giữa latency, throughput, chi phí điều phối và bộ nhớ.
- Chọn trigger theo kích thước lô, thời gian hoặc kết hợp cả hai.
- Phân biệt processing-time micro-batch với event-time window.
- Thiết kế checkpoint, retry, idempotency và xử lý lỗi ở cấp bản ghi hoặc cấp lô.
- Kết hợp micro-batch với backpressure và bounded buffering.
- Hiện thực một micro-batch worker bằng Java 17 và đánh giá các giới hạn của ví dụ.

## 1. Hai cách xử lý dữ liệu liên tục

Giả sử source phát các sự kiện đơn hàng:

~~~mermaid
flowchart LR
    S["Source"] --> D["Deserialize"]
    D --> V["Validate"]
    V --> E["Enrich"]
    E --> K["Sink"]
~~~

Ở chế độ **record-at-a-time**, mỗi event đi qua các bước ngay sau khi đến:

~~~text
event-1 -> validate -> enrich -> write
event-2 -> validate -> enrich -> write
event-3 -> validate -> enrich -> write
~~~

Ở chế độ **micro-batch**, source hoặc một stage gom một nhóm event trước:

~~~text
Batch 1: [event-1, event-2, event-3, event-4]
          -> validate batch
          -> enrich batch
          -> write batch

Batch 2: [event-5, event-6, event-7, event-8]
          -> validate batch
          -> enrich batch
          -> write batch
~~~

Micro-batch vẫn là xử lý dữ liệu dạng stream theo thời gian: các lô tiếp tục được tạo khi dữ liệu mới đến. Nó không đồng nghĩa với batch processing truyền thống vốn thường chạy trên một tập dữ liệu hữu hạn đã được chuẩn bị trước.

### Record-at-a-time

Một event có thể được xử lý độc lập ngay khi đủ dữ liệu và tài nguyên:

~~~java
for (OrderEvent event : incomingEvents) {
    ValidatedOrder order = validate(event);
    sink.write(order);
}
~~~

Đây là ví dụ tuần tự đơn giản. Một hệ thống record-at-a-time vẫn có thể xử lý nhiều event đồng thời hoặc bất đồng bộ; điểm phân biệt là mỗi event được đưa vào logic xử lý riêng, không phải chờ gom thành lô trước khi bước xử lý bắt đầu.

### Micro-batch

Một stage thu thập các event và phát một lô khi đạt điều kiện:

~~~text
flush khi:
  batch.size >= maxBatchSize
  HOẶC thời gian chờ từ event đầu tiên >= maxBatchAge
~~~

Hai điều kiện này thường được kết hợp. Giới hạn kích thước giúp kiểm soát bộ nhớ và kích thước thao tác sink; giới hạn thời gian giúp tránh chờ quá lâu khi lưu lượng thấp.

## 2. So sánh record-at-a-time và micro-batch

| Tiêu chí | Record-at-a-time | Micro-batch |
|---|---|---|
| Đơn vị xử lý | Một event | Một nhóm event |
| Thời điểm xử lý | Khi event và dependency sẵn sàng | Khi lô đạt trigger |
| Latency | Thường thấp hơn | Có thêm thời gian gom lô |
| Throughput | Tùy overhead trên mỗi event | Có thể cao hơn nhờ amortize overhead |
| I/O | Nhiều thao tác nhỏ nếu không gom ở sink | Có thể dùng bulk insert/API batch |
| Bộ nhớ | Ít dữ liệu phải gom trước một bước | Cần giữ các event trong batch và buffer |
| Lỗi | Dễ cô lập theo event | Cần xác định lỗi một phần hay cả lô |
| Retry | Retry event hoặc operation riêng | Có thể retry cả batch hoặc phần thất bại |
| Thứ tự | Có thể giữ thứ tự từng event | Phải xác định thứ tự trong lô và giữa các lô |
| Phù hợp | Cảnh báo, tương tác, cập nhật cần nhanh | ETL, ghi dữ liệu hàng loạt, xử lý theo vector |

Không có phương pháp nào luôn tốt hơn. Một pipeline có thể xử lý từng event ở đầu vào, gom thành micro-batch ở bước ghi database, rồi tiếp tục phát kết quả từng event ở đầu ra.

### Vì sao micro-batch có thể tăng throughput?

Giả sử mỗi lần gọi sink có chi phí cố định 4 ms và chi phí cho mỗi record là 0,2 ms:

~~~text
Record-at-a-time:
  100 lần gọi × (4 ms + 0,2 ms)
  = 420 ms

Micro-batch 20 record:
  5 lần gọi × (4 ms + 20 × 0,2 ms)
  = 40 ms
~~~

Đây là mô hình minh họa đơn giản. Trong hệ thống thực, thời gian truyền mạng, transaction, lock, serialization, giới hạn API và khả năng song song có thể làm kết quả khác. Lợi ích xuất hiện khi thao tác batch giảm được chi phí cố định trên mỗi record.

### Vì sao micro-batch có thể tăng latency?

Event đầu tiên trong một lô có thể phải đợi những event tiếp theo tới. Nếu lô có kích thước 100 nhưng source chỉ phát 10 event/giây, trigger chỉ theo size có thể khiến event đầu tiên đợi khoảng 10 giây để đủ lô. Trigger theo thời gian giúp giới hạn thời gian gom, đổi lại có thể tạo những lô nhỏ hơn.

## 3. Chọn trigger: theo kích thước, thời gian hoặc kết hợp

Ba kiểu trigger phổ biến:

| Trigger | Điều kiện phát lô | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Count-based** | Đủ N record | Kích thước lô dễ dự đoán | Lưu lượng thấp có thể phải đợi lâu |
| **Time-based** | Đến chu kỳ T | Có nhịp xử lý định kỳ | Kích thước lô thay đổi theo tải |
| **Hybrid** | Đủ N record hoặc quá T | Cân bằng throughput và thời gian gom | Cần quản lý timer/deadline và flush cuối |

Ví dụ hybrid:

~~~text
maxBatchSize = 500 records
maxBatchAge  = 200 milliseconds

Nếu đủ 500 record trước:
  flush ngay.

Nếu chưa đủ 500 record nhưng batch đã chờ 200 ms:
  flush batch hiện tại.
~~~

### Thời gian gom và latency end-to-end

Thời gian maxBatchAge chỉ giới hạn **thời gian gom** theo trigger đã chọn. Nó không bảo đảm latency đầu-cuối bằng hoặc nhỏ hơn đúng giá trị đó. Sau khi flush, event còn phải chờ worker, network, sink, retry và các dependency khác.

~~~text
end_to_end_latency =
    batching_wait
  + queue_wait
  + processing_time
  + sink_commit_time
  + downstream_wait
~~~

Để đáp ứng SLA, cần đo từng thành phần thay vì chỉ chỉnh batch interval.

### Kích thước lô và bộ nhớ

Nếu kích thước trung bình mỗi record là S byte và batch có tối đa N record:

\[
batchPayload \approx N \times S
\]

Ví dụ 500 record, mỗi record trung bình 4 KiB:

~~~text
500 × 4 KiB = 2.000 KiB ≈ 1,95 MiB
~~~

Đây chỉ là payload. Cần cộng object overhead, collection backing array, bản sao khi serialize, buffer network và các batch đang in-flight. Nếu payload có kích thước biến thiên, giới hạn theo count có thể chưa đủ; cân nhắc giới hạn byte.

## 4. Micro-batch khác event-time window

Đây là hai cách gom dữ liệu có liên quan nhưng trả lời những câu hỏi khác nhau.

**Micro-batch trigger theo processing time hoặc số lượng** quyết định khi nào runtime lấy phần dữ liệu đang chờ để xử lý. Nó thường dựa trên đồng hồ của hệ thống xử lý hoặc ngưỡng count.

**Event-time window** nhóm event theo timestamp nghiệp vụ bên trong event, ví dụ tất cả sự kiện có event time từ 10:00 đến trước 10:05.

~~~mermaid
flowchart TD
    E["Events có eventTime"] --> W["Gán event-time window"]
    W --> M["Micro-batch trigger theo processing time"]
    M --> P["Xử lý các event/window state sẵn có"]
    P --> K["Sink / checkpoint"]
~~~

Một micro-batch có thể chứa event thuộc nhiều event-time window. Ngược lại, một event-time window có thể nhận dữ liệu qua nhiều micro-batch nếu event đến muộn hoặc trigger chạy nhiều lần trước khi window được chốt.

### Ví dụ

Giả sử hệ thống xử lý mỗi 1 giây một micro-batch:

| Event | Event time | Processing time khi đến |
|---|---|---|
| e1 | 10:00:10 | 10:00:11 |
| e2 | 10:00:45 | 10:00:11 |
| e3 | 10:00:50 | 10:00:12 |
| e4 | 09:59:58 | 10:00:12 |

Nếu event-time window là 10:00–10:01:

- e1, e2, e3 thuộc window 10:00–10:01.
- e4 thuộc window trước đó dù nó đến trong micro-batch hiện tại.

Nếu chỉ nhóm theo thời điểm đến, e4 có thể bị gán sai cửa sổ nghiệp vụ. Do đó, không dùng processing-time batch boundary thay cho event-time semantics.

### Watermark và dữ liệu đến muộn

Với event-time window, hệ thống có thể dùng **watermark** để ước lượng thời điểm mà phần lớn dữ liệu trước một mốc event time đã đến. Watermark hỗ trợ quyết định khi nào phát kết quả window, nhưng không chứng minh rằng không còn event muộn.

Chính sách cho late event cần được mô tả rõ:

- Cập nhật kết quả window đã phát.
- Phát correction/retraction.
- Chuyển event muộn sang nhánh riêng.
- Bỏ qua sau allowed lateness và ghi metric/audit.

Micro-batch trigger tự nó không quyết định chính sách event-time này.

## 5. Kiến trúc micro-batch trong dataflow

Một graph có thể tổ chức như sau:

~~~mermaid
flowchart LR
    S["Source"] --> Q["Bounded input queue"]
    Q --> A["Batch accumulator"]
    A --> T["Batch transform"]
    T --> V["Validate results"]
    V --> K["Bulk sink"]
    K --> C["Checkpoint / commit"]
~~~

Các bước:

1. **Source** đọc dữ liệu từ file, broker, socket hoặc API.
2. **Bounded input queue** giữ dữ liệu chờ gom lô, với giới hạn tài nguyên.
3. **Batch accumulator** thu thập event tới khi đạt count hoặc time trigger.
4. **Batch transform** thực hiện thao tác có thể tối ưu theo nhóm.
5. **Validate results** xác định kết quả thành công, bị từ chối hoặc lỗi kỹ thuật.
6. **Bulk sink** ghi nhiều kết quả bằng một thao tác hoặc transaction phù hợp.
7. **Checkpoint/commit** ghi nhận ranh giới đã xử lý theo contract của source và sink.

Các stage có thể chạy trên worker khác nhau. Khi batch transform chậm, input queue cần backpressure để source giảm tốc hoặc một policy overflow được xác định.

### Không phải mọi bước đều cần cùng batch size

Ví dụ:

- Deserialize có thể xử lý từng event để phát hiện dữ liệu lỗi sớm.
- Enrichment có thể gom ID để gọi API bulk.
- Validation có thể xử lý từng record trong một batch để cô lập lỗi.
- Database sink có thể ghi theo batch 200 record.
- Alerting có thể phát ngay khi gặp một lỗi nghiêm trọng.

Batch boundary nên đặt ở nơi có lợi ích rõ ràng, chẳng hạn giảm số round trip hoặc tận dụng vectorized operation. Gom toàn bộ pipeline vào một batch lớn có thể làm tăng latency và khiến lỗi khó cô lập.

## 6. Xử lý lỗi ở cấp record và cấp batch

Khi một lô có 100 record, lỗi có thể xuất hiện ở nhiều phạm vi:

| Loại lỗi | Ví dụ | Cách xử lý cần cân nhắc |
|---|---|---|
| Record-level validation | Một record thiếu customerId | Đưa riêng record vào rejected/error output |
| Record-level business rejection | Đơn vượt hạn mức | Trả kết quả nghiệp vụ bị từ chối |
| Batch-level transient failure | Bulk API timeout | Retry theo batch hoặc chia nhỏ batch |
| Batch-level schema/config error | Sai schema table | Dừng/reject batch và cảnh báo |
| Partial write | 70/100 record đã commit, 30 record lỗi | Cần xác định commit semantics và đối soát |
| Process crash | Crash giữa sink write và checkpoint | Có thể replay; cần idempotency/transaction |

### Ba chiến lược xử lý

**Fail batch:** nếu một record hoặc một thao tác làm batch thất bại, cả lô được đánh dấu thất bại. Cách này dễ hiểu nếu sink hỗ trợ transaction nguyên tử; nếu không, có thể đã có side effect một phần.

**Partial success:** ghi nhận thành công/thất bại cho từng record. Cần kết quả chi tiết và cơ chế ACK/commit tương ứng; không được đánh dấu toàn bộ batch hoàn tất chỉ vì một phần đã thành công.

**Split and retry:** nếu batch lỗi do một số record hoặc kích thước request, chia batch thành những phần nhỏ hơn để cô lập lỗi. Cần giới hạn số lần chia/retry và tránh tạo tải lặp vô hạn.

### Ví dụ chia batch khi bulk write lỗi

~~~text
Batch [1..8] -> write thất bại

Chia:
  [1..4] -> thành công
  [5..8] -> thất bại

Chia tiếp:
  [5..6] -> thành công
  [7..8] -> một record lỗi

Kết quả:
  accepted: các record đã commit
  rejected: record lỗi đã xác định
  pending/failed: phần chưa có kết quả cuối
~~~

Đây là chiến lược minh họa, không phù hợp với mọi lỗi. Nếu nguyên nhân là database ngừng hoạt động, chia batch không làm dịch vụ khỏe lại; retry budget và circuit breaker có thể phù hợp hơn.

## 7. Retry, idempotency và checkpoint

Micro-batch thường tạo một ranh giới thuận tiện để checkpoint, nhưng **batch boundary không tự tạo exactly-once processing**.

Ví dụ:

~~~text
1. Source đọc offset 100..199
2. Sink ghi batch thành công
3. Worker crash trước khi commit source offset
4. Runtime chạy lại batch 100..199
~~~

Nếu sink ghi lại không có idempotency, dữ liệu có thể bị nhân đôi.

### Những khái niệm cần tách biệt

- **At-most-once:** có thể mất event nếu xác nhận/offset tiến trước khi dữ liệu được lưu bền.
- **At-least-once:** event có thể được xử lý lại khi chưa xác nhận; sink cần chịu duplicate hoặc deduplicate.
- **Exactly-once effect:** kết quả quan sát được như mỗi event có hiệu lực một lần; cần phối hợp checkpoint, transaction và sink/source phù hợp.

### Một số cách bảo vệ

- Gắn eventId hoặc khóa idempotency ổn định cho từng record.
- Dùng upsert/unique constraint hoặc transactional write theo contract.
- Ghi source offset và sink output trong một transaction nếu hệ thống hỗ trợ.
- Dùng transactional outbox hoặc commit protocol khi có nhiều hệ thống.
- Lưu batch ID, partition và offset range để đối soát/replay.
- Chỉ ACK/commit source sau khi sink đạt điều kiện bền vững đã định nghĩa.

Một batch có thể chứa record từ nhiều partition. Khi đó checkpoint cần giữ tiến độ theo từng partition/offset; không được dùng một offset chung nếu nó làm bỏ qua record chưa được commit ở partition khác.

### Retry toàn batch hay từng record?

| Cách retry | Khi phù hợp | Rủi ro |
|---|---|---|
| Retry toàn batch | Lỗi tạm thời và sink idempotent/transactional | Ghi lại các record đã thành công nếu partial commit |
| Retry record lỗi | Kết quả từng record được xác định rõ | Nhiều request nhỏ và phức tạp đối soát |
| Retry phần batch chưa commit | Sink cung cấp trạng thái commit chi tiết | Cần theo dõi chính xác subset |
| Replay từ checkpoint | Cần khôi phục sau crash | Có thể xử lý lặp nếu sink không idempotent |

## 8. Backpressure và giới hạn batch

Micro-batch có thể giảm overhead nhưng cũng có thể giữ một lượng lớn dữ liệu trước khi flush. Cần giới hạn:

- Số record tối đa trong batch.
- Số byte tối đa của batch.
- Thời gian tối đa một batch chờ trước khi flush.
- Số batch đang xử lý đồng thời.
- Số batch đang chờ sink.
- Retry queue và dữ liệu đang chờ commit.

~~~mermaid
flowchart LR
    S["Source"] --> Q["Bounded queue"]
    Q --> A["Batch builder"]
    A --> W["Batch workers"]
    W --> K["Sink"]
    K -.->|"demand / available capacity"| W
    W -.->|"queue đầy: backpressure"| Q
    Q -.->|"giảm tốc hoặc chờ"| S
~~~

### Tính backlog khi sink chậm

Nếu source đưa vào λ record/giây và sink hoàn tất μ record/giây:

\[
\Delta backlog \approx \max(0,\lambda-\mu)\times t
\]

Ví dụ source 2.000 record/giây, sink 1.500 record/giây trong 30 giây:

~~~text
backlog growth = (2.000 - 1.500) × 30
               = 15.000 record
~~~

Batch size 500 không làm backlog biến mất. Nó chỉ quyết định cách nhóm 15.000 record đó thành các đơn vị xử lý. Cần demand, bounded queue, tăng năng lực sink hoặc một policy quá tải khác để kiểm soát.

### Số batch đang chạy đồng thời

Nếu mỗi batch có tối đa B record và có W worker xử lý đồng thời, lượng record có thể nằm trong batch đang chạy gần:

\[
inFlightRecords \leq B \times W
\]

Đây là giới hạn đơn giản cho batch đang chạy; chưa gồm input queue, output buffer, retry và bản sao payload. Nếu batch size hoặc payload thay đổi, cần thêm byte budget.

## 9. Java 17: xây dựng micro-batch theo count và thời gian

Ví dụ sau dùng ArrayBlockingQueue để giới hạn đầu vào. Worker gom tối đa 4 record hoặc flush khi batch đầu tiên đã chờ 250 ms. Tín hiệu Stop giúp flush phần batch cuối trước khi kết thúc.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class MicroBatchDemo {
    private sealed interface Message permits Data, Stop {}
    private record Data(long id, String payload) implements Message {}
    private enum Stop implements Message { INSTANCE }

    private static final int QUEUE_CAPACITY = 8;
    private static final int MAX_BATCH_SIZE = 4;
    private static final long MAX_BATCH_AGE_MS = 250;

    private static void flush(List<Data> batch) {
        if (batch.isEmpty()) {
            return;
        }

        // Minh họa một thao tác bulk sink.
        List<Long> ids = batch.stream().map(Data::id).toList();
        System.out.println("Flush " + batch.size() + " records: " + ids);
        batch.clear();
    }

    private static void consume(BlockingQueue<Message> queue) {
        List<Data> batch = new ArrayList<>(MAX_BATCH_SIZE);
        long deadlineNanos = 0;

        try {
            while (true) {
                long waitNanos = batch.isEmpty()
                    ? TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_AGE_MS)
                    : Math.max(0, deadlineNanos - System.nanoTime());

                Message message = queue.poll(waitNanos, TimeUnit.NANOSECONDS);

                if (message == null) {
                    // Hết thời gian gom lô; flush nếu đang có dữ liệu.
                    flush(batch);
                    deadlineNanos = 0;
                    continue;
                }

                if (message == Stop.INSTANCE) {
                    flush(batch); // Flush phần lô cuối chưa đủ size.
                    break;
                }

                Data data = (Data) message;
                if (batch.isEmpty()) {
                    deadlineNanos = System.nanoTime()
                        + TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_AGE_MS);
                }

                batch.add(data);
                if (batch.size() >= MAX_BATCH_SIZE) {
                    flush(batch);
                    deadlineNanos = 0;
                }
            }
        } catch (InterruptedException ex) {
            // Ví dụ chọn flush phần đang giữ trước khi thoát.
            flush(batch);
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);

        Thread worker = new Thread(() -> consume(queue), "batch-worker");
        worker.start();

        // put() sẽ chờ nếu queue đầu vào đầy: backpressure ở producer.
        for (int id = 1; id <= 10; id++) {
            queue.put(new Data(id, "order-" + id));
        }

        queue.put(Stop.INSTANCE);
        worker.join();
    }
}
~~~

Chạy với Java 17:

~~~text
javac MicroBatchDemo.java
java MicroBatchDemo
~~~

Kết quả sẽ có các lô không vượt quá 4 record; phần lô cuối được flush khi nhận Stop hoặc khi hết thời gian chờ. Kích thước từng lô phụ thuộc tốc độ producer và thời điểm worker poll, nên không nên kỳ vọng mọi lần chạy có cùng ranh giới batch.

### Ví dụ đang mô phỏng điều gì?

- ArrayBlockingQueue(8) giới hạn backlog ở đầu vào.
- put() làm producer chờ khi queue đầy.
- MAX_BATCH_SIZE giới hạn số record trong một lô.
- MAX_BATCH_AGE_MS giới hạn thời gian gom tính từ record đầu tiên của lô.
- poll(timeout) cho phép worker flush lô chưa đủ size khi deadline tới.
- Stop bảo đảm phần batch cuối được xử lý trước khi worker kết thúc.

flush() trong ví dụ chỉ in ID ra console, không ghi dữ liệu bền vững. Trong production, cần định nghĩa commit/ACK, xử lý lỗi bulk sink, retry và idempotency. Nếu flush() thất bại, không được đơn giản clear() batch rồi coi như đã xử lý.

## 10. Đo lường hiệu quả và chọn batch size

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| records_in_total | Tổng record source đã nhận |
| records_processed_total | Tổng record đã xử lý thành công |
| batch_size | Số record mỗi lô |
| batch_bytes | Kích thước payload mỗi lô |
| batch_wait_seconds | Thời gian gom trước khi flush |
| batch_processing_seconds | Thời gian xử lý một lô |
| sink_commit_seconds | Thời gian commit sink |
| queue_depth | Số record đang chờ |
| in_flight_batches | Số batch đang chạy |
| retry_total | Số lần retry |
| partial_failure_total | Số lô có record thành công và thất bại |
| oldest_pending_age | Tuổi record chờ lâu nhất |

### Cách điều chỉnh

1. Bắt đầu với batch size và interval vừa phải theo memory budget và SLA.
2. Đo throughput, p95/p99 latency, batch size thực tế và queue depth.
3. Tăng batch size từng bước để xem sink có tận dụng bulk operation tốt hơn không.
4. Theo dõi thời gian gom và latency của record đầu tiên trong mỗi batch.
5. Giới hạn số batch in-flight và tổng byte đang giữ.
6. Kiểm thử tải thấp, tải trung bình, burst và sink chậm.
7. Chọn điểm cân bằng theo SLA và chi phí, không chỉ tối đa throughput.

### Đường cong đánh đổi

~~~text
Batch size nhỏ:
  ít thời gian gom, nhiều lần gọi sink,
  overhead trên mỗi record cao hơn.

Batch size lớn:
  ít lần gọi sink, có thể tăng throughput,
  nhưng tốn bộ nhớ và event đầu lô phải chờ lâu hơn.
~~~

Batch size tối ưu phụ thuộc vào sink, payload, transaction limit, network latency, concurrency và phân phối tốc độ đến. Không nên lấy một giá trị chung cho mọi pipeline.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ flush theo batch size | Tải thấp có thể chờ vô hạn | Kết hợp max age/time trigger |
| Chỉ flush theo timer, không giới hạn size | Burst tạo batch quá lớn | Đặt max batch size và byte limit |
| Nghĩ micro-batch tự tạo backpressure | Queue vẫn có thể tăng vô hạn | Bounded queue và demand/credit |
| Coi batch là transaction nguyên tử | Sink có thể commit một phần | Xác định partial failure và commit boundary |
| Retry toàn batch sau partial commit | Duplicate các record đã ghi | Idempotency hoặc retry đúng subset |
| ACK source trước sink commit | Crash có thể làm mất dữ liệu | Chốt checkpoint sau điều kiện bền vững |
| Dùng processing time thay event time | Event muộn bị gán sai window | Giữ event timestamp và watermark policy |
| Tăng batch size chỉ để tăng throughput | Latency và memory tăng ngoài dự kiến | Đo p95/p99 và byte in-flight |
| Không flush batch cuối khi shutdown | Mất phần record chưa đủ batch | Graceful shutdown và final flush |
| Không giới hạn batch concurrency | Nhiều batch lớn cùng giữ memory | Giới hạn worker và in-flight batches |

## 12. Bài tập vận dụng

### Bài 1 — Tính backlog

Source phát 2.400 record/giây, sink xử lý 1.800 record/giây. Nếu chênh lệch tốc độ giữ nguyên trong 25 giây, backlog tăng bao nhiêu record?

**Gợi ý:** (2.400 - 1.800) × 25 = 15.000 record.

### Bài 2 — Chọn trigger

Source phát trung bình 20 record/giây, batch size tối đa 500 record. Nếu chỉ dùng count trigger, event đầu tiên có thể phải chờ khoảng bao lâu trong điều kiện tốc độ đều? Hãy đề xuất max batch age nếu SLA yêu cầu thời gian gom dưới 300 ms.

**Gợi ý:** cần khoảng 25 giây để đủ 500 record; count-only không phù hợp SLA. Dùng hybrid trigger với max age không quá 300 ms, sau đó đo end-to-end latency thực tế.

### Bài 3 — Ước lượng bộ nhớ

Batch tối đa 250 record, payload trung bình 12 KiB, có 6 batch worker. Ước lượng payload đang nằm trong các batch đang chạy nếu tất cả đều đầy. Nêu những vùng nhớ khác chưa được tính.

**Gợi ý:** 250 × 12 KiB × 6 = 18.000 KiB ≈ 17,6 MiB, chưa gồm input queue, object overhead, serialization copies và retry buffer.

### Bài 4 — Event time và micro-batch time

Một event có event time 09:59:58 nhưng tới hệ thống lúc 10:00:12, trong khi micro-batch chạy mỗi giây. Nếu window nghiệp vụ là 10:00–10:05, event thuộc window nào? Nêu chính sách cần có nếu window trước đã phát kết quả.

### Bài 5 — Partial failure

Bulk sink nhận 100 record, commit 80 record rồi timeout. Bạn sẽ xác định 20 record còn lại thế nào, retry ra sao và dùng khóa nào để tránh ghi trùng 80 record đã commit?

**Gợi ý:** cần trạng thái commit chi tiết hoặc idempotency key theo eventId; nếu không xác định được subset đã commit, retry toàn batch chỉ an toàn khi sink hỗ trợ transaction/idempotent write.

### Bài 6 — Thiết kế pipeline hỗn hợp

Thiết kế pipeline đọc event từng bản ghi, gom ID khách hàng thành micro-batch để gọi API bulk, validate từng kết quả rồi ghi database theo batch. Hãy chỉ ra vị trí đặt buffer, batch size, max age, concurrency limit và checkpoint.

### Checklist trước khi triển khai

- Bước nào cần xử lý từng record để giảm latency, bước nào có lợi khi gom lô?
- Batch trigger theo count, time hay hybrid?
- Có giới hạn cả số record, byte và thời gian gom không?
- Batch size có phù hợp với giới hạn transaction/API/sink không?
- Processing time có bị nhầm với event time/window không?
- Lỗi validation có thể cô lập theo record không?
- Sink có thể partial commit; retry toàn batch có tạo duplicate không?
- Checkpoint/ACK được ghi sau ranh giới commit nào?
- Queue, prefetch và số batch in-flight có bị giới hạn không?
- Shutdown có flush lô cuối và bảo toàn trạng thái đang xử lý không?
- Metrics có tách batch wait, queue wait, processing và commit latency không?

Record-at-a-time phù hợp khi từng event cần được xử lý sớm và độc lập. Micro-batch phù hợp khi gom nhóm giúp giảm overhead hoặc tận dụng thao tác bulk, với điều kiện thời gian gom và bộ nhớ được giới hạn. Một dataflow thực tế có thể phối hợp cả hai: xử lý sớm nơi cần latency thấp, gom lô ở ranh giới có lợi về throughput, rồi bảo toàn checkpoint và idempotency để phục hồi chính xác khi có lỗi.
