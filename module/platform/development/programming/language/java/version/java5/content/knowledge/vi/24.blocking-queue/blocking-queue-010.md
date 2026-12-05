# drainTo và xử lý theo lô

## 1. Chuyển nhiều phần tử từ queue trong một thao tác

Một consumer thường lấy từng phần tử bằng `take()` hoặc `poll()`. Cách này phù hợp khi mỗi message cần xử lý độc lập, nhưng với workload có chi phí cố định cho mỗi lần gọi database, ghi file, gửi request hoặc acquire lock, gom nhiều phần tử thành một lô có thể giảm overhead.

`BlockingQueue<E>` cung cấp hai phương thức `drainTo`:

~~~java
int drainTo(Collection<? super E> destination);
int drainTo(Collection<? super E> destination, int maxElements);
~~~

Hai phương thức lấy các phần tử hiện có khỏi queue và chuyển chúng vào collection đích. Phiên bản có `maxElements` giới hạn số phần tử được chuyển trong lần gọi. Giá trị trả về là số phần tử thực sự được chuyển.

`drainTo` là thao tác bulk transfer, không phải một lời gọi chờ đến khi queue có đủ một batch. Nó không đợi queue đầy; nếu tại thời điểm gọi chỉ có ba phần tử, `drainTo(batch, 100)` có thể chỉ chuyển ba phần tử rồi trả về. Muốn chờ phần tử đầu tiên hoặc chờ tối đa một khoảng thời gian để gom batch, consumer cần kết hợp `take()` hoặc `poll(timeout, unit)`.

API này được giới thiệu trong Java 5 cùng `BlockingQueue` và vẫn áp dụng trong Java hiện đại. Bài học tập trung vào hợp đồng chuyển quyền sở hữu, xử lý lỗi và backpressure khi dùng batch.

Sau bài học, bạn có thể:

- Dùng đúng hai overload của `drainTo` và đọc giá trị trả về.
- Phân biệt drain theo lô với `take()`, `poll()` và thao tác chờ đủ batch.
- Chọn batch size theo throughput, latency và giới hạn tài nguyên.
- Hiểu các giới hạn atomicity và exception của collection đích.
- Thiết kế consumer lấy phần tử đầu tiên bằng blocking wait rồi drain phần còn lại.
- Xử lý lỗi batch bằng retry, dead-letter và idempotency.
- Phối hợp batch với bounded queue, nhiều consumer và backpressure.
- Tránh mất message, xử lý trùng hoặc giữ tham chiếu quá lâu khi drain.

## 2. Hành vi và giá trị trả về

`drainTo(destination)` cố gắng chuyển tất cả phần tử hiện có trong queue tại thời điểm thực hiện thao tác. `drainTo(destination, maxElements)` chuyển nhiều nhất `maxElements` phần tử.

~~~java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(10);
List<String> batch = new ArrayList<String>();

queue.offer("A");
queue.offer("B");
queue.offer("C");

int transferred = queue.drainTo(batch, 2);

System.out.println(transferred); // 2
System.out.println(batch);       // [A, B]
System.out.println(queue);       // [C]
~~~

Trong ví dụ, queue là FIFO nên hai phần tử đầu được chuyển. Giá trị trả về là số phần tử đã chuyển, không phải kích thước collection đích sau thao tác.

Một số điểm cần nhớ:

- Phần tử được loại khỏi queue khi chuyển thành công vào collection đích.
- Phần tử được thêm vào collection đích theo cách collection đó định nghĩa.
- `drainTo` không trả về một collection mới; caller cung cấp collection nhận dữ liệu.
- Nếu collection đích đã có dữ liệu, phần tử mới được thêm tiếp vào đó.
- `maxElements` là giới hạn trên, không phải số lượng được bảo đảm.
- Dùng một collection đích riêng cho từng batch để tránh trộn dữ liệu của các lần xử lý.

Với batch size bằng 1, `drainTo(batch, 1)` vẫn hợp lệ, nhưng khi chỉ cần một phần tử thì `take()` hoặc `poll()` thường thể hiện ý định rõ hơn. Với batch size lớn, drainTo có thể giảm chi phí lặp lại lời gọi lấy phần tử.

## 3. drainTo không chờ batch đầy

Đây là khác biệt quan trọng nhất khi thiết kế consumer. `drainTo` chỉ lấy những phần tử có thể chuyển tại thời điểm gọi. Nó không đợi cho đủ số lượng yêu cầu.

~~~java
List<Event> batch = new ArrayList<Event>();
int count = queue.drainTo(batch, 50);

// count có thể là 0, 1, 2, ... hoặc 50.
if (count > 0) {
    process(batch);
}
~~~

Nếu queue đang rỗng, count có thể bằng 0 và consumer không có gì để xử lý. Nếu queue chỉ có bảy phần tử, batch nhận tối đa bảy phần tử dù giới hạn là 50.

| Nhu cầu | API phù hợp |
| --- | --- |
| Chờ vô hạn đến khi có ít nhất một phần tử | `take()` |
| Chờ tối đa một khoảng thời gian để có phần tử đầu tiên | `poll(timeout, unit)` |
| Lấy ngay một phần tử nếu đang có | `poll()` |
| Lấy ngay tối đa N phần tử hiện có | `drainTo(destination, N)` |
| Lấy mọi phần tử hiện có | `drainTo(destination)` |

Nếu hệ thống cần batch có ít nhất một phần tử nhưng không cần chờ đủ N phần tử, mẫu phổ biến là lấy một phần tử bằng `take()` rồi drain thêm phần còn lại. Nếu cần đợi một khoảng ngắn để gom nhiều message hơn, lấy phần tử đầu bằng `poll(timeout, unit)` rồi drain những phần tử đang chờ.

## 4. Mẫu consumer: take một phần tử rồi drain phần còn lại

Mẫu sau đợi đến khi có phần tử đầu tiên. Sau đó nó chuyển thêm tối đa `MAX_BATCH_SIZE - 1` phần tử đang có trong queue. Batch luôn có ít nhất một phần tử, trừ khi thread bị interrupt trước khi take thành công.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;

public final class BatchConsumer<E> implements Runnable {
    private static final int MAX_BATCH_SIZE = 100;

    private final BlockingQueue<E> queue;
    private final BatchProcessor<E> processor;

    public BatchConsumer(
            BlockingQueue<E> queue,
            BatchProcessor<E> processor) {
        this.queue = queue;
        this.processor = processor;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            E first;

            try {
                first = queue.take();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
            }

            List<E> batch = new ArrayList<E>(MAX_BATCH_SIZE);
            batch.add(first);
            queue.drainTo(batch, MAX_BATCH_SIZE - 1);

            try {
                processor.process(batch);
            } catch (Exception e) {
                processor.handleFailure(batch, e);
            }
        }
    }

    public interface BatchProcessor<T> {
        void process(List<T> batch) throws Exception;
        void handleFailure(List<T> batch, Exception cause);
    }
}
~~~

Trình tự:

1. `take()` chờ phần tử đầu tiên và lấy nó khỏi queue.
2. Consumer thêm phần tử đầu vào list batch.
3. `drainTo(batch, MAX_BATCH_SIZE - 1)` lấy thêm những phần tử hiện có, không chờ.
4. Processor xử lý batch đồng bộ.
5. Nếu xử lý thất bại, failure handler áp dụng chính sách retry hoặc dead-letter.
6. Consumer quay lại `take()` để chờ batch tiếp theo.

Giới hạn batch ở đây là 100 phần tử tổng cộng: một phần tử từ take và tối đa 99 phần tử từ drainTo. Không được dùng `drainTo(batch, MAX_BATCH_SIZE)` sau khi đã take nếu muốn giới hạn tổng batch ở đúng 100, vì khi đó batch có thể có 101 phần tử.

Trong ví dụ, processor nhận list batch dùng riêng cho lần xử lý và consumer không tái sử dụng list sau khi gọi. Nếu processor cần lưu list để xử lý bất đồng bộ, hợp đồng cần quy định quyền sở hữu hoặc tạo defensive copy trước khi chuyển list cho thành phần khác.

## 5. Gom batch với thời gian chờ tối đa

Một batch lớn có thể tăng throughput nhưng phải chờ lâu hơn khi traffic thấp. Nếu muốn đợi tối đa một khoảng ngắn để gom message, dùng `poll(timeout, unit)` cho phần tử đầu tiên:

~~~java
Event first = queue.poll(200, TimeUnit.MILLISECONDS);

if (first != null) {
    List<Event> batch = new ArrayList<Event>(MAX_BATCH_SIZE);
    batch.add(first);
    queue.drainTo(batch, MAX_BATCH_SIZE - 1);
    processor.process(batch);
}
~~~

Mẫu này chờ tối đa 200 ms để có phần tử đầu tiên. Khi lấy được phần tử đầu tiên, nó drain phần còn lại ngay. Nó không chờ đủ batch size trong 200 ms; thời gian chờ chỉ dành cho phần tử đầu tiên.

Nếu cần chờ đến khi batch đủ N phần tử hoặc hết deadline, có thể dùng vòng lặp `poll(remaining, unit)` để gom từng phần tử cho đến khi đủ số lượng hoặc hết thời gian. Khi đó cần quản lý deadline bằng `System.nanoTime()` và tính thời gian còn lại sau mỗi lần poll; không nên dùng wall clock để đo khoảng chờ.

~~~java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(200);
List<Event> batch = new ArrayList<Event>(MAX_BATCH_SIZE);

while (batch.size() < MAX_BATCH_SIZE) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0L) {
        break;
    }

    Event event = queue.poll(remaining, TimeUnit.NANOSECONDS);
    if (event == null) {
        break;
    }
    batch.add(event);
}
~~~

Cách này chờ tối đa khoảng 200 ms cho toàn bộ quá trình gom batch, nhưng mỗi phần tử được lấy bằng poll riêng. Có thể kết hợp chiến lược: chờ phần tử đầu tiên theo timeout, rồi drain phần còn lại để giảm số lần queue operation. Chọn theo yêu cầu latency và hiệu năng đã đo.

## 6. Chọn batch size theo throughput và latency

Batch size không nên chọn chỉ vì càng lớn càng ít lần gọi API. Batch quá nhỏ làm overhead cố định chiếm tỷ lệ cao; batch quá lớn làm tăng thời gian chờ, bộ nhớ in-flight và chi phí khi một batch thất bại.

| Batch size | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Nhỏ | Latency thấp, xử lý lỗi theo phạm vi nhỏ | Nhiều lần gọi database/API và nhiều overhead |
| Trung bình | Cân bằng throughput và latency | Cần đo để chọn ngưỡng phù hợp |
| Lớn | Amortize chi phí cố định, tăng throughput với bulk API | Tăng memory, thời gian xử lý batch và phạm vi retry |

Các yếu tố nên cân nhắc:

- Throughput: số message xử lý mỗi giây khi batch thay đổi.
- Latency: thời gian từ enqueue đến lúc xử lý bắt đầu và hoàn tất.
- Payload size: 100 message nhỏ khác 100 message chứa file hoặc JSON lớn.
- Downstream limit: database có giới hạn số bind parameter, kích thước statement hoặc transaction duration.
- Retry blast radius: batch càng lớn, một lỗi có thể khiến nhiều message phải retry cùng lúc.
- Consumer concurrency: nhiều consumer cùng drain có thể cạnh tranh và mỗi consumer giữ một batch riêng.
- Memory budget: queue capacity cộng với các batch đang xử lý quyết định số message và payload được giữ trong heap.

Một giới hạn thực tế thường kết hợp số lượng và dung lượng: không chỉ giới hạn 100 message, mà còn giới hạn tổng byte hoặc thời gian xử lý nếu payload có kích thước biến động mạnh. `drainTo` chỉ giới hạn số phần tử qua maxElements; nó không biết kích thước payload của từng phần tử.

## 7. Queue bounded và backpressure khi xử lý theo lô

`drainTo` lấy phần tử khỏi queue sớm hơn so với thời điểm xử lý xong. Vì vậy queue capacity được giải phóng khi phần tử được chuyển vào batch, chứ không phải khi batch đã được ghi thành công xuống hệ thống đích.

Điều này có hai mặt:

- Producer có thể tiếp tục enqueue khi consumer đang xử lý batch.
- Consumer và các batch đang chạy vẫn giữ dữ liệu trong bộ nhớ; queue size thấp không có nghĩa tổng số message in-flight thấp.

Ví dụ, queue capacity 1.000, có 4 consumer, mỗi consumer drain tối đa 100 phần tử. Ngoài 1.000 phần tử trong queue, có thể có đến khoảng 400 phần tử đang nằm trong các batch xử lý (chưa tính producer và buffer downstream). Nếu batch processing chậm, số lượng dữ liệu đang giữ có thể lớn hơn con số queue size metrics thể hiện.

Với queue bounded, producer có thể dùng:

~~~java
queue.put(event); // Chờ khi queue đầy.
~~~

Hoặc từ chối/chờ có thời hạn:

~~~java
boolean accepted = queue.offer(event, 100, TimeUnit.MILLISECONDS);
if (!accepted) {
    recordOverload(event);
}
~~~

Không nên chuyển mọi phần tử sang một batch lớn rồi để nhiều batch chờ trong executor có queue không giới hạn. Cần giới hạn tổng concurrency và backlog ở toàn pipeline, không chỉ ở BlockingQueue ban đầu.

## 8. Collection đích và giới hạn atomicity

Tham số đích có kiểu `Collection<? super E>`. Hãy dùng collection có thao tác add nhanh, không chặn và không bị thread khác sửa đồng thời trong lúc drain.

~~~java
List<Message> batch = new ArrayList<Message>();
int count = queue.drainTo(batch, 100);
~~~

Không nên drain vào chính queue:

~~~java
queue.drainTo(queue); // IllegalArgumentException
~~~

Hợp đồng API không biến việc chuyển sang collection đích thành một transaction ứng dụng có thể rollback. Nếu thao tác add của collection đích ném exception trong lúc chuyển, phần tử có thể đã nằm trong queue, trong collection đích hoặc không còn ở cả hai; không được giả định trạng thái luôn nguyên vẹn để retry mù quáng.

Ngoài ra, không sửa collection đích từ thread khác trong lúc `drainTo` đang chạy. Hợp đồng của phương thức không xác định hành vi khi collection đích bị sửa đồng thời. Một destination như `ArrayList` cục bộ do một consumer sở hữu giúp tránh các vấn đề này.

Không nên dùng collection đích có `add()` thực hiện I/O, chờ lock dài hoặc có side effect phức tạp. Implementation của queue có thể phải giữ khóa nội bộ trong quá trình chuyển; destination chậm có thể làm các thao tác queue khác bị chặn lâu hơn. Hãy chuyển vào buffer cục bộ nhanh rồi xử lý batch sau khi drain hoàn tất.

## 9. Atomicity và cạnh tranh với producer/consumer

Không nên giả định `drainTo` trên mọi implementation là một snapshot nguyên tử của queue. Hợp đồng `BlockingQueue` cung cấp thao tác bulk transfer và số lượng được chuyển, nhưng chi tiết phối hợp với producer/consumer cạnh tranh phụ thuộc implementation cụ thể.

Một producer có thể enqueue trong lúc consumer drain. Tùy queue implementation và thời điểm thao tác, phần tử mới có thể được lấy trong lần drain hiện tại hoặc còn lại cho lần tiếp theo. Ứng dụng nên dựa vào số lượng thực tế trả về và tiếp tục xử lý các lần sau, không suy luận rằng một lần drain tạo snapshot toàn cục tại một instant.

Tương tự, nhiều consumer có thể gọi drainTo cùng lúc. Mỗi consumer sẽ nhận các phần tử được queue chuyển cho nó; không có cam kết một consumer sẽ lấy đúng batch size nếu các consumer khác đang cạnh tranh.

Nếu thứ tự là yêu cầu nghiệp vụ:

- Chọn implementation queue có thứ tự phù hợp, ví dụ FIFO queue cho thứ tự vào trước ra trước.
- Không giả định mọi BlockingQueue đều FIFO; PriorityBlockingQueue ưu tiên theo comparator và DelayQueue chỉ cho lấy phần tử đã hết delay.
- Nhiều consumer có thể làm thứ tự hoàn tất xử lý khác thứ tự lấy khỏi queue.
- Nếu cần thứ tự xử lý toàn cục, dùng một consumer hoặc phân vùng theo key và tuần tự hóa trong từng partition.
## 10. Xử lý lỗi sau khi drain: queue không còn giữ message

Khi `drainTo` chuyển message thành công, message đã bị loại khỏi queue. Nếu xử lý batch thất bại sau đó, queue không tự đưa message trở lại.

~~~text
BlockingQueue
     |
     | drainTo(batch)
     v
Local batch
     |
     +---- xử lý thành công ----> Hoàn tất
     |
     +---- xử lý thất bại ------> Retry / Dead-letter / Reconcile
~~~

Đây là ranh giới ownership quan trọng. Trước drain, queue giữ message. Sau drain, consumer hoặc batch processor chịu trách nhiệm xử lý nó. Nếu consumer chết sau khi drain nhưng trước khi ghi kết quả, dữ liệu trong queue in-memory có thể mất khi JVM dừng.

Các chiến lược thường dùng:

1. **Retry có giới hạn:** thử lại batch hoặc các phần tử lỗi với backoff, giới hạn số lần.
2. **Dead-letter queue:** chuyển phần tử không xử lý được sang nơi lưu lỗi để điều tra.
3. **Durable source:** đọc từ broker/log có acknowledgment và offset để có thể replay.
4. **Idempotent processing:** cùng message được xử lý lại không tạo side effect trùng.
5. **Transactional boundary:** ghi kết quả và trạng thái xử lý trong cùng transaction khi hệ thống hỗ trợ.

Không nên chỉ gọi `queue.addAll(batch)` trong catch rồi giả định retry an toàn. Queue có thể đầy, thứ tự có thể đổi, phần tử có thể đã tạo side effect một phần và một số phần tử có thể đã thành công. Cần biết batch có xử lý all-or-nothing hay từng phần tử độc lập.

## 11. Xử lý batch all-or-nothing và từng phần tử

Hai mô hình phổ biến có trade-off khác nhau:

| Mô hình | Cách xử lý | Khi lỗi |
| --- | --- | --- |
| All-or-nothing | Một transaction xử lý toàn bộ batch | Rollback cả batch nếu transaction thực sự bao trùm mọi side effect |
| Per-item | Xử lý từng phần tử, ghi nhận kết quả riêng | Retry/dead-letter chỉ phần tử thất bại |
| Chunked | Chia batch thành các chunk nhỏ có transaction riêng | Phạm vi rollback và retry giới hạn theo chunk |

Ví dụ xử lý từng phần tử:

~~~java
for (Event event : batch) {
    try {
        repository.saveIdempotently(event);
        acknowledge(event);
    } catch (RecoverableException e) {
        retryStore.schedule(event, e);
    } catch (PermanentException e) {
        deadLetterStore.store(event, e);
    }
}
~~~

Các phương thức repository, acknowledge và retry trong ví dụ biểu diễn hợp đồng của ứng dụng. Nếu save thành công nhưng việc ghi nhận acknowledgment thất bại, message có thể được chạy lại; idempotency key hoặc unique constraint giúp tránh tạo dữ liệu trùng.

Với transaction database, có thể batch insert/update trong một transaction để giảm round-trip. Nhưng nếu batch rất lớn, transaction giữ lock lâu, tăng undo/log và làm rollback tốn kém. Chọn chunk size theo giới hạn database và thời gian transaction đo được.

Không tuyên bố exactly-once chỉ vì consumer dùng drainTo. Exactly-once là thuộc tính của toàn bộ giao thức nguồn, xử lý và đích; một queue in-memory với batch transfer không tự cung cấp bảo đảm đó.

## 12. Chọn BlockingQueue theo semantics và batch

`drainTo` là phương thức của BlockingQueue, nhưng hành vi thứ tự và thời điểm phần tử có thể lấy phụ thuộc implementation:

| Implementation | Đặc điểm | Lưu ý khi drain |
| --- | --- | --- |
| `ArrayBlockingQueue` | Bounded, FIFO, dùng một mảng cố định | Hữu ích khi cần giới hạn backlog rõ |
| `LinkedBlockingQueue` | FIFO, có thể bounded bằng capacity | Phù hợp producer-consumer; đặt capacity để kiểm soát memory |
| `PriorityBlockingQueue` | Lấy theo priority/comparator, không bounded | Không giả định FIFO; phải kiểm soát số phần tử vì queue không giới hạn |
| `DelayQueue` | Chỉ phần tử đã hết delay mới có thể lấy | drain chỉ lấy phần tử đang available theo semantics của queue |
| `SynchronousQueue` | Không lưu phần tử; handoff trực tiếp | Không có backlog để gom thành batch thông thường |

Với queue FIFO, batch thường giữ thứ tự dequeue. Với queue ưu tiên, thứ tự dựa trên priority. Nếu nghiệp vụ yêu cầu thứ tự theo thời gian tạo, cần đưa sequence/timestamp vào dữ liệu và chọn comparator/partition phù hợp.

Không chọn PriorityBlockingQueue chỉ vì tên có “Blocking”; nó không giới hạn capacity. Nếu producer nhanh hơn consumer, queue có thể tăng bộ nhớ. Dùng bounded queue hoặc cơ chế điều tiết ở producer nếu cần giới hạn tải.

## 13. Nhiều consumer và công bằng

Khi nhiều consumer gọi `drainTo`, mỗi consumer có thể lấy một batch lớn. Điều này tăng throughput tổng thể, nhưng consumer nhanh có thể lấy nhiều phần tử hơn consumer chậm. Fairness của queue (nếu implementation hỗ trợ) chủ yếu liên quan đến thứ tự thread chờ thao tác lấy/chèn; nó không đảm bảo phân phối batch công bằng hoặc thời gian hoàn tất bằng nhau.

Một batch lớn cũng có thể khiến một consumer giữ nhiều message trong khi consumer khác rảnh. Nếu task có chi phí không đồng đều, có thể chọn batch nhỏ hơn, chia batch theo key hoặc dùng worker pool xử lý từng chunk. Nhưng việc gửi chunk sang executor khác cần giới hạn queue và xử lý lỗi rõ ràng.

Nếu thứ tự xử lý theo partition quan trọng, hãy dùng một consumer tuần tự cho mỗi partition thay vì để nhiều consumer lấy tùy ý từ cùng queue. Mỗi partition có thể có queue riêng và một worker xử lý tuần tự, còn các partition khác chạy song song.

## 14. Interrupt và vòng đời consumer

`drainTo` bản thân không chờ phần tử đến và không ném `InterruptedException` chỉ vì thread bị interrupt. Nhưng mẫu consumer thường dùng `take()` hoặc `poll(timeout)` trước khi drain, và các phương thức chờ này có thể ném InterruptedException.

Khi bị interrupt:

- Khôi phục interrupt status nếu bắt exception nhưng không truyền tiếp.
- Dừng vòng lặp theo hợp đồng shutdown của consumer.
- Nếu đã lấy một phần tử bằng take nhưng chưa xử lý batch, xác định rõ ai chịu trách nhiệm với phần tử đó.
- Khi xử lý batch đang chạy, cancellation/interrupt chỉ là yêu cầu; processor cần có điểm dừng hợp tác và cleanup.
- Không bỏ qua exception rồi tiếp tục chờ vô hạn.

Nếu consumer cần shutdown có kiểm soát, thường dùng một lifecycle flag/interrupt và chờ thread kết thúc. Sentinel object cũng có thể được dùng khi queue và kiểu dữ liệu cho phép biểu diễn thông điệp dừng riêng; BlockingQueue không chấp nhận null làm phần tử.

## 15. Ví dụ pipeline producer-consumer có bounded queue

Ví dụ sau dùng queue bounded và producer có timeout khi queue đầy. Consumer lấy một phần tử đầu bằng take rồi drain thêm một lô. Cú pháp giữ tương thích Java 5; phần lưu trữ và xử lý được biểu diễn bằng interface.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public final class EventPipeline {
    private static final int QUEUE_CAPACITY = 500;
    private static final int MAX_BATCH_SIZE = 50;

    private final BlockingQueue<Event> queue =
            new ArrayBlockingQueue<Event>(QUEUE_CAPACITY);

    public boolean publish(Event event) throws InterruptedException {
        return queue.offer(event, 100, TimeUnit.MILLISECONDS);
    }

    public List<Event> nextBatch() throws InterruptedException {
        Event first = queue.take();
        List<Event> batch = new ArrayList<Event>(MAX_BATCH_SIZE);
        batch.add(first);
        queue.drainTo(batch, MAX_BATCH_SIZE - 1);
        return batch;
    }

    public interface Event {
        String id();
    }
}
~~~

Producer biết khi nào queue không nhận được event trong 100 ms và có thể trả overload cho caller, retry có backoff hoặc ghi vào durable source. Consumer nhận tối đa 50 event mỗi lần. Queue bounded ngăn backlog tăng vô hạn trong chính queue, nhưng hệ thống vẫn cần giới hạn số batch đang xử lý và dung lượng downstream.

Trong triển khai đầy đủ, cần có worker loop gọi nextBatch(), xử lý lỗi theo retry/dead-letter, và shutdown rõ ràng. Nếu nextBatch() lấy được event đầu nhưng thread bị dừng trước khi chuyển giao batch cho processor, event đó đã rời queue; quyền sở hữu phải được giữ bởi consumer cho đến khi xử lý hoặc chuyển sang retry store.

## 16. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ drainTo chờ đủ maxElements | Consumer có thể xử lý batch nhỏ hơn dự kiến | Dùng take/poll để chờ phần tử đầu hoặc gom theo deadline |
| Nghĩ drainTo chỉ copy | Phần tử bị loại khỏi queue ngay khi chuyển | Xem đây là chuyển quyền sở hữu |
| Dùng queue làm collection đích | Ném IllegalArgumentException | Dùng buffer riêng |
| Dùng một destination chung cho nhiều consumer | Race và trộn batch | Mỗi consumer sở hữu collection riêng |
| Không đọc số lượng trả về | Xử lý nhầm batch rỗng hoặc batch nhỏ | Kiểm tra count/size trước khi xử lý |
| Drain batch rất lớn | Tăng memory và thời gian xử lý, retry blast radius | Đặt maxElements và đo |
| Coi queue size thấp là không backlog | Message có thể đang nằm trong batch in-flight | Theo dõi queue + in-flight + downstream |
| Xử lý lỗi rồi bỏ batch | Message đã rời queue và có thể mất | Retry, dead-letter hoặc durable acknowledgment |
| Requeue mù quáng cả batch | Có thể xử lý trùng side effect đã thành công | Idempotency và trạng thái theo từng phần tử |
| Giả định mọi BlockingQueue là FIFO | Sai thứ tự nghiệp vụ với queue ưu tiên/delay | Chọn queue theo semantics |
| Sửa collection đích đồng thời | Hành vi drain không xác định | Destination cục bộ, không chia sẻ khi drain |
| Quên interrupt/shutdown | Consumer có thể không kết thúc | Thiết kế lifecycle và xử lý InterruptedException |

## 17. Bài tập thực hành

Một hệ thống nhận Event vào `ArrayBlockingQueue<Event>` có capacity 1.000. Consumer muốn xử lý tối đa 80 event trong một batch. Nếu không có event, consumer phải chờ; khi có event đầu tiên, consumer muốn lấy thêm các event đang có ngay lúc đó.

**Câu hỏi:**

1. Nên gọi `drainTo(batch, 80)` trực tiếp hay lấy event đầu bằng `take()` rồi drain tối đa 79?
2. Vì sao `drainTo(batch, 80)` có thể trả về 0 hoặc ít hơn 80?
3. Nếu processor ném exception sau khi drain, các event có tự trở lại queue không?
4. Nếu queue size giảm sau drain, có thể kết luận toàn pipeline đã giảm backlog không?
5. Nếu hai consumer cùng drain từ một FIFO queue, có thể bảo đảm thứ tự hoàn tất xử lý toàn cục không?
6. Vì sao không nên truyền cùng một ArrayList cho nhiều consumer làm destination?
7. Nếu database chỉ cho phép tối đa 500 bind parameters và mỗi event cần 10 parameters, nên giới hạn batch size tối đa bao nhiêu theo giới hạn này?
8. Nếu cần chờ tối đa 100 ms để gom batch, nên phối hợp API nào?

### Đáp án định hướng

1. Lấy phần tử đầu bằng take rồi drain tối đa 79 để batch có ít nhất một phần tử và không vượt 80.
2. drainTo không chờ đủ; nó chỉ chuyển các phần tử hiện có và trả số lượng thực tế.
3. Không. Event đã bị lấy khỏi queue; consumer phải retry, dead-letter hoặc xử lý theo giao thức durable.
4. Không. Event có thể đang nằm trong batch in-flight hoặc queue downstream; cần đo tổng backlog.
5. Không. Queue có thể dequeue theo FIFO nhưng nhiều consumer xử lý và hoàn tất không theo cùng thứ tự.
6. ArrayList không thread-safe; việc nhiều consumer cùng ghi vào destination gây race và làm lẫn batch.
7. Tối đa 50 event cho giới hạn 500 bind parameters, còn phải xét các parameters cố định khác của statement.
8. Dùng poll(100, TimeUnit.MILLISECONDS) để lấy phần tử đầu, sau đó drainTo thêm các phần tử đang có; nếu cần chờ gom đến đủ batch hoặc hết deadline thì lặp poll với thời gian còn lại.

## 18. Checklist triển khai batch consumer

Trước khi đưa drainTo vào production, hãy kiểm tra:

1. **Queue semantics:** FIFO, priority, delay hay handoff; thứ tự nào được bảo đảm?
2. **Batch bound:** Có giới hạn maxElements và payload bytes không?
3. **Wait policy:** Chờ phần tử đầu bằng take hay poll timeout?
4. **Latency:** Batch được flush khi đủ size, hết thời gian hay có tín hiệu shutdown?
5. **Destination:** Collection đích có riêng cho consumer, nhanh và không bị sửa đồng thời không?
6. **Transfer result:** Có kiểm tra số phần tử thực sự được chuyển không?
7. **Ownership:** Sau drain, thành phần nào chịu trách nhiệm cho message?
8. **Failure handling:** Retry, dead-letter, transaction và idempotency được định nghĩa ra sao?
9. **Backpressure:** Queue bounded, producer có timeout/rejection và in-flight có giới hạn không?
10. **Concurrency:** Số consumer và batch size có khiến memory hoặc downstream quá tải không?
11. **Ordering:** Có yêu cầu thứ tự hoàn tất toàn cục hay theo partition không?
12. **Interrupt/lifecycle:** Consumer có thể dừng và giải phóng batch đang giữ an toàn không?
13. **Observability:** Đo batch size, queue depth, in-flight, processing duration, retry và failure.
14. **Testing:** Test queue rỗng, batch nhỏ, batch đầy, producer cạnh tranh, consumer đồng thời và lỗi processor.

`drainTo` là công cụ hữu ích để chuyển một nhóm phần tử từ BlockingQueue sang buffer xử lý trong một lần gọi. Nó giúp giảm overhead khi downstream có bulk API, nhưng không chờ batch đầy và không tạo transaction cho phần xử lý sau đó. Hãy kết hợp take/poll để kiểm soát thời gian chờ, đặt giới hạn batch và in-flight, dùng destination cục bộ, đồng thời xác định rõ retry, idempotency và backpressure. Khi ownership và failure semantics được thiết kế đúng, batch processing có thể tăng throughput mà vẫn giữ hành vi dễ dự đoán trong Java hiện đại.
