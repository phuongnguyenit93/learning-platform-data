# Giữ thứ tự đầu ra khi tác vụ hoàn thành không theo thứ tự

Trong một pipeline dataflow, nhiều tác vụ độc lập có thể chạy đồng thời để tăng thông lượng. Tuy nhiên, tác vụ được đưa vào trước chưa chắc hoàn thành trước: một bản ghi cần gọi dịch vụ mạng có thể mất vài giây, trong khi bản ghi kế tiếp chỉ cần phép tính trong bộ nhớ. Nếu phát kết quả ngay khi từng tác vụ hoàn tất, thứ tự đầu ra có thể khác thứ tự đầu vào.

Bài thuộc chương **Lập lịch** của module **DATAFLOW_PROGRAMMING**. Nội dung trình bày cách tách **thứ tự thực thi**, **thứ tự hoàn thành** và **thứ tự phát kết quả**; gắn sequence number; dùng bộ đệm sắp xếp lại (*resequencing buffer*); xử lý head-of-line blocking; giới hạn số tác vụ đang chạy; và giữ thứ tự khi có lỗi, timeout hoặc retry. Các ví dụ sử dụng Java 17, `CompletableFuture`, `ExecutorCompletionService` và Reactive Streams.

## 1. Vì sao kết quả có thể đảo thứ tự?

Giả sử nguồn phát bốn bản ghi theo thứ tự 0, 1, 2, 3. Mỗi bản ghi được xử lý độc lập:

~~~mermaid
flowchart LR
    I["Input: 0, 1, 2, 3"] --> D{"Dispatch"}
    D --> A["Task 0: 600 ms"]
    D --> B["Task 1: 100 ms"]
    D --> C["Task 2: 200 ms"]
    D --> E["Task 3: 50 ms"]
    A --> O["Output"]
    B --> O
    C --> O
    E --> O
~~~

Nếu scheduler phát ngay khi task hoàn tất, thứ tự có thể là 3, 1, 2, 0. Thời gian ở đây chỉ minh họa; trong thực tế độ trễ phụ thuộc CPU, I/O, queue, retry và tải hệ thống.

| Sequence đầu vào | Thời gian xử lý ví dụ | Thứ tự hoàn thành |
| ---: | ---: | ---: |
| 0 | 600 ms | 4 |
| 1 | 100 ms | 2 |
| 2 | 200 ms | 3 |
| 3 | 50 ms | 1 |

**Song song hóa làm thay đổi thứ tự hoàn tất**, dù không thay đổi quan hệ dữ liệu hoặc kết quả riêng của từng task. Đây là hành vi bình thường của hệ thống đồng thời.

### 1.1. Ba thứ tự khác nhau

- **Input order:** thứ tự bản ghi được nguồn chấp nhận hoặc gán sequence.
- **Completion order:** thứ tự task kết thúc thành công/thất bại.
- **Emission/commit order:** thứ tự kết quả được phát tới downstream hoặc ghi vào sink.

Một pipeline có thể chạy theo completion order nhưng vẫn phát theo input order bằng cách giữ các kết quả đã xong trong buffer cho tới khi tới lượt.

### 1.2. Có phải lúc nào cũng cần giữ thứ tự?

Không. Chỉ áp dụng ordered output khi hợp đồng yêu cầu, ví dụ:
- Tạo file hoặc báo cáo mà dòng phải theo thứ tự nguồn.
- Cập nhật trạng thái của cùng một thực thể theo version tăng dần.
- Phát lại log hoặc sự kiện cần thứ tự xác định.
- Xử lý chuỗi phép biến đổi mà bước sau phụ thuộc kết quả trước.
- Ghi dữ liệu tuần tự vào một giao thức hoặc sink không chấp nhận đảo thứ tự.

Nếu mỗi bản ghi độc lập và downstream không phụ thuộc thứ tự, phát theo completion order thường giảm độ trễ và tránh buffer không cần thiết.

## 2. Xác định chính xác thứ tự cần bảo toàn

Trước khi chọn thuật toán, cần trả lời: “Đầu ra phải theo thứ tự nào?”

### 2.1. Thứ tự tiếp nhận

Sequence được cấp khi event đi qua ranh giới đầu vào. Ví dụ source nhận A, B, C thì gán 0, 1, 2. Dù task B hoàn thành trước A, sink vẫn phải nhận A rồi B.

### 2.2. Thứ tự nghiệp vụ hoặc event time

Có hệ thống cần sắp theo thời điểm xảy ra sự kiện, không phải thời điểm nhận. Khi đó cần timestamp, watermark hoặc quy tắc xử lý event đến muộn. Sequence tại ingress không tự đảm bảo thứ tự event time.

Ví dụ:
- Event X xảy ra lúc 10:00:05 nhưng tới lúc 10:00:20.
- Event Y xảy ra lúc 10:00:10 nhưng tới lúc 10:00:12.

Thứ tự tiếp nhận là Y rồi X; thứ tự event time là X rồi Y. Phải chọn một hợp đồng rõ ràng.

### 2.3. Thứ tự toàn cục, theo partition hay theo khóa?

| Phạm vi | Bảo đảm | Chi phí và giới hạn |
| --- | --- | --- |
| Toàn cục | Mọi kết quả theo một thứ tự duy nhất | Có thể tạo nút thắt và head-of-line blocking trên toàn hệ thống |
| Theo partition | Giữ thứ tự trong từng partition | Các partition khác nhau có thể hoàn tất/phát độc lập |
| Theo entity key | Giữ thứ tự cho cùng `customerId` hoặc `orderId` | Cần phân vùng ổn định theo key |
| Theo workflow | Giữ thứ tự trong một request hoặc DAG | Workflow khác nhau vẫn chạy song song |

Nhiều hệ thống chỉ cần giữ thứ tự **trong cùng một partition hoặc cùng một khóa**. Ví dụ, các giao dịch của tài khoản A phải theo thứ tự, nhưng không cần khóa tài khoản B chờ A.

Bảo toàn thứ tự toàn cục là lựa chọn đắt hơn và cần được yêu cầu rõ ràng.

## 3. Gắn sequence number tại ranh giới đầu vào

Cách phổ biến nhất là cấp một số thứ tự tăng dần cho mỗi bản ghi trước khi dispatch:

~~~text
source:
    seq = 0
    for each input:
        emit(Envelope(seq, input))
        seq = seq + 1
~~~

Mỗi task mang theo sequence của bản ghi gốc:

~~~mermaid
flowchart LR
    S["Source"] --> E["Envelope(seq, payload)"]
    E --> D["Scheduler"]
    D --> A["Task(seq=0)"]
    D --> B["Task(seq=1)"]
    D --> C["Task(seq=2)"]
    A --> R["Result(seq, value)"]
    B --> R
    C --> R
~~~

Khi task hoàn tất, nó trả cả sequence và kết quả. Resequencer dùng sequence để xác định kết quả nào được phát tiếp theo.

### 3.1. Sequence phải được gắn ở đâu?

Nên cấp sequence ở điểm mà hệ thống định nghĩa thứ tự cần giữ:
- Trước khi phân phối task cho worker.
- Sau khi xác định thứ tự của batch hoặc partition.
- Trước các bước bất đồng bộ có thể hoàn tất lệch nhau.

Không nên gán sequence khi task hoàn tất, vì lúc đó thứ tự đã bị đảo. Cũng không nên dùng timestamp độ phân giải thấp làm sequence nếu có thể trùng hoặc đồng hồ không đồng bộ.

### 3.2. Sequence trong hệ phân tán

Một biến đếm trong RAM chỉ đủ cho một producer đơn lẻ trong một vòng đời. Nếu có nhiều producer hoặc restart:
- Có thể dùng offset/position do broker cấp.
- Có thể dùng cặp `(partitionId, offset)`.
- Có thể cấp sequence theo khóa trong một store có tính nguyên tử.
- Cần lưu sequence cùng event khi retry/replay.

Không nên tạo một bộ đếm toàn cục qua nhiều worker nếu chưa xác định cách đồng bộ, tính duy nhất và chi phí tranh chấp.

## 4. Resequencing buffer: giữ kết quả đến đúng lượt

Resequencer lưu các kết quả đã hoàn tất nhưng chưa tới lượt phát. Nó duy trì `nextExpected`, tức sequence nhỏ nhất chưa được phát.

Ví dụ:
- `nextExpected = 0`.
- Task 2 hoàn tất trước: lưu kết quả 2, chưa phát.
- Task 1 hoàn tất: lưu kết quả 1, chưa phát.
- Task 0 hoàn tất: phát 0, sau đó 1 và 2 vì chúng đã sẵn sàng.
- Task 3 hoàn tất: phát 3.

~~~mermaid
flowchart TD
    A["Completion(seq=2)"] --> B["Pending map: {2}"]
    C["Completion(seq=1)"] --> D["Pending map: {1,2}"]
    E["Completion(seq=0)"] --> F["Emit 0"]
    F --> G["Emit 1"]
    G --> H["Emit 2"]
    H --> I["nextExpected = 3"]
~~~

### 4.1. Thuật toán cơ bản

~~~text
nextExpected = 0
pending = map<sequence, result>

onComplete(sequence, result):
    if sequence < nextExpected:
        xử lý kết quả trùng hoặc đến muộn theo policy
        return

    if pending already contains sequence:
        xử lý duplicate theo policy
        return

    pending[sequence] = result

    while pending contains nextExpected:
        emit(pending.remove(nextExpected))
        nextExpected = nextExpected + 1
~~~

Thuật toán chỉ phát một dãy liên tục bắt đầu từ `nextExpected`. Một kết quả đến trước nhưng có sequence lớn hơn sẽ được giữ lại.

### 4.2. Vì sao phải kiểm tra duplicate và stale result?

Trong hệ thống retry hoặc phân tán, cùng một task có thể hoàn tất nhiều lần:
- Worker cũ gửi kết quả sau khi task đã được retry.
- Broker phát lại event.
- Callback được gọi lại do lỗi ở ranh giới ack.
- Một attempt cũ hoàn tất sau attempt mới.

Nếu không kiểm tra identity/attempt, buffer có thể ghi đè kết quả đúng bằng kết quả cũ. Nên gắn thêm `taskId`, `attemptId` hoặc `version`; chỉ chấp nhận kết quả thuộc attempt được công nhận.

### 4.3. Độ phức tạp

Nếu dùng hash map:
- Tra cứu và thêm kết quả thường có chi phí trung bình O(1).
- Phát mỗi kết quả đúng một lần, tổng chi phí duyệt các kết quả là O(N).
- Bộ nhớ phụ thuộc số kết quả đã xong nhưng đang chờ sequence trước đó.

Nếu dùng cây có thứ tự (`TreeMap`), việc lấy phần tử nhỏ nhất thuận tiện, nhưng vẫn cần kiểm tra đúng `nextExpected`; không được phát sequence nhỏ nhất hiện có nếu nó còn lớn hơn sequence đang chờ.

## 5. Head-of-line blocking: cái giá của việc giữ thứ tự

Giả sử task 0 bị chậm 5 giây, còn task 1 đến 100 hoàn tất trong vài trăm mili giây. Resequencer không thể phát 1..100 trước 0 nếu hợp đồng yêu cầu thứ tự toàn cục.

~~~mermaid
flowchart LR
    A["Task 0: chậm"] --> P["Pending buffer: 1..100"]
    B["Task 1..100: đã xong"] --> P
    P -->|"chờ sequence 0"| O["Ordered output"]
~~~

Đây là **head-of-line blocking (HOL)**: phần tử đầu hàng đợi chậm làm các phần tử phía sau phải chờ, dù chúng đã sẵn sàng.

Hệ quả:
- Tăng độ trễ đầu ra.
- Tăng kích thước buffer.
- Giảm throughput hiệu dụng nếu buffer hoặc cửa sổ in-flight bị đầy.
- Một task lỗi hoặc mất kết quả có thể chặn toàn bộ dãy phía sau.
- Một partition chậm có thể ảnh hưởng mọi event nếu dùng thứ tự toàn cục.

Giữ thứ tự là một bảo đảm về ngữ nghĩa; không có thuật toán resequencing nào vừa bảo đảm thứ tự tuyệt đối vừa bỏ qua vô hạn thời gian chờ một sequence bị thiếu.

## 6. Giới hạn bộ đệm bằng sliding window

Nếu dispatch toàn bộ một triệu task, task đầu tiên có thể chậm trong khi hàng trăm nghìn kết quả phía sau chờ trong memory. Cần giới hạn khoảng cách giữa sequence đã gửi và sequence kế tiếp cần phát.

Đặt:
- `nextToEmit`: sequence nhỏ nhất chưa phát.
- `nextToSubmit`: sequence tiếp theo chưa dispatch.
- `W`: kích thước cửa sổ tối đa.

Chỉ dispatch khi:

\[
nextToSubmit < nextToEmit + W
\]

Khi `nextToEmit` tăng, scheduler mới mở thêm slot cho các task phía sau.

~~~mermaid
flowchart TD
    A["Window W = 4"] --> B["Dispatch 0,1,2,3"]
    B --> C{"Kết quả nào hoàn tất?"}
    C -->|"1,2,3 xong; 0 còn chậm"| D["Giữ 1,2,3 trong buffer"]
    D --> E["Không dispatch 4 vì window chưa trượt"]
    C -->|"0 xong"| F["Emit 0,1,2,3"]
    F --> G["Window trượt: dispatch 4,5,6,7"]
~~~

Cách này giới hạn tổng số task đang chạy và kết quả đang chờ theo cửa sổ. Với window W, số sequence đã dispatch nhưng chưa được phát không vượt W nếu mỗi sequence đại diện một task và không có fan-out tạo thêm nhiều kết quả ngoài hợp đồng.

### 6.1. Chọn window bao nhiêu?

Window lớn:
- Tăng cơ hội giữ worker bận khi task có độ trễ biến động.
- Có thể tăng throughput.
- Tốn nhiều memory hơn và cho phép nhiều kết quả chờ sau một task chậm.

Window nhỏ:
- Giới hạn memory và lượng công việc đang chờ.
- Dễ kiểm soát backpressure.
- Có thể giảm throughput khi task đầu bị chậm và worker còn capacity nhưng không được cấp thêm task ngoài window.

Nên dựa vào kích thước payload, độ trễ p95/p99, số worker, tốc độ nguồn và memory budget. Không có một giá trị window đúng cho mọi pipeline.

### 6.2. Window theo partition

Nếu có P partition độc lập, mỗi partition có `nextExpected` và window riêng. Điều này tránh một sequence chậm ở partition A chặn kết quả của partition B. Đổi lại, sink chỉ nhận thứ tự theo từng partition, không có một thứ tự toàn cục.

## 7. Ví dụ Java 17: giữ thứ tự với CompletableFuture trong batch

Nếu toàn bộ danh sách đầu vào đã có sẵn, cách đơn giản là giữ future trong đúng thứ tự input, chờ tất cả hoàn tất rồi đọc kết quả theo danh sách đó.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class OrderedFutureBatch {
    static String transform(String value) {
        try {
            long delay = switch (value) {
                case "A" -> 600;
                case "B" -> 100;
                case "C" -> 200;
                default -> 50;
            };
            Thread.sleep(delay);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", e);
        }
        return value.toLowerCase();
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<String> input = List.of("A", "B", "C", "D");

            List<CompletableFuture<String>> futures = input.stream()
                .map(value -> CompletableFuture.supplyAsync(
                    () -> transform(value), pool
                ))
                .toList();

            CompletableFuture<Void> all = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture<?>[0])
            );

            List<String> orderedOutput = all
                .orTimeout(5, TimeUnit.SECONDS)
                .thenApply(ignored -> futures.stream()
                    .map(CompletableFuture::join)
                    .toList())
                .join();

            System.out.println(orderedOutput);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Kết quả:

~~~text
[a, b, c, d]
~~~

Các task có thể hoàn tất theo thứ tự D, B, C, A, nhưng danh sách `futures` vẫn giữ vị trí ban đầu. `allOf` chờ tất cả future hoàn tất; sau đó `join` theo thứ tự danh sách tạo ra output A, B, C, D.

**Ưu điểm:** code ngắn, dễ hiểu và phù hợp với batch hữu hạn.

**Giới hạn:** tất cả future được tạo ngay, kết quả chỉ được phát sau khi mọi task hoàn tất, và lỗi của một future làm aggregate thất bại. Với stream lớn hoặc vô hạn, không nên giữ toàn bộ future/kết quả trong memory; cần sliding window và resequencer.

## 8. Ví dụ Java 17: CompletionService và resequencing window

`ExecutorCompletionService` trả kết quả theo completion order. Ta có thể tận dụng điều đó để nhận task hoàn tất nhanh, lưu vào `TreeMap`, nhưng chỉ phát khi sequence tiếp theo đã sẵn sàng.

Ví dụ sau giữ tối đa `WINDOW` sequence đã dispatch nhưng chưa phát. Khi sequence đầu còn chậm, các kết quả sau được giữ trong buffer và scheduler không mở rộng cửa sổ vô hạn.

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class OrderedCompletionWindow {
    record Outcome(long sequence, String value, String error) {}

    static Outcome process(long sequence, String input) {
        try {
            long delay = switch ((int) (sequence % 4)) {
                case 0 -> 600;
                case 1 -> 100;
                case 2 -> 200;
                default -> 50;
            };
            Thread.sleep(delay);
            return new Outcome(sequence, input.toLowerCase(), null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Outcome(sequence, null, "interrupted");
        } catch (RuntimeException e) {
            return new Outcome(sequence, null, e.getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> input = List.of("A", "B", "C", "D", "E", "F", "G");
        final int WINDOW = 4;

        ExecutorService pool = Executors.newFixedThreadPool(WINDOW);
        ExecutorCompletionService<Outcome> completed =
            new ExecutorCompletionService<>(pool);

        Map<Long, Outcome> pending = new TreeMap<>();
        long nextToSubmit = 0;
        long nextToEmit = 0;

        try {
            while (nextToEmit < input.size()) {
                // Chỉ dispatch trong cửa sổ bắt đầu tại nextToEmit.
                while (nextToSubmit < input.size()
                        && nextToSubmit < nextToEmit + WINDOW) {
                    final long sequence = nextToSubmit;
                    final String value = input.get((int) sequence);

                    Callable<Outcome> task =
                        () -> process(sequence, value);

                    completed.submit(task);
                    nextToSubmit++;
                }

                // Nhận task tiếp theo hoàn tất, không giả định thứ tự.
                Future<Outcome> future = completed.take();
                Outcome outcome = future.get();
                pending.put(outcome.sequence(), outcome);

                // Chỉ phát dãy liên tục bắt đầu từ nextToEmit.
                while (pending.containsKey(nextToEmit)) {
                    Outcome ready = pending.remove(nextToEmit);

                    if (ready.error() != null) {
                        // Failure marker chiếm vị trí sequence này.
                        System.out.println(
                            "FAILED seq=" + ready.sequence()
                                + " reason=" + ready.error()
                        );
                    } else {
                        System.out.println(
                            "OUTPUT seq=" + ready.sequence()
                                + " value=" + ready.value()
                        );
                    }
                    nextToEmit++;
                }
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Output theo thứ tự sequence:

~~~text
OUTPUT seq=0 value=a
OUTPUT seq=1 value=b
OUTPUT seq=2 value=c
OUTPUT seq=3 value=d
OUTPUT seq=4 value=e
OUTPUT seq=5 value=f
OUTPUT seq=6 value=g
~~~

Task được nhận qua `CompletionService` theo completion order, nhưng resequencer chỉ phát kết quả liên tục từ `nextToEmit`. Khi sequence 0 chậm, kết quả 1, 2, 3 có thể đã hoàn tất nhưng nằm trong `pending`; cửa sổ không trượt cho tới khi 0 được phát.

### 8.1. Vì sao code dùng failure marker?

Nếu task sequence 2 lỗi và không tạo kết quả, `nextToEmit` sẽ dừng ở 2; mọi kết quả 3, 4, 5 phía sau phải chờ vô hạn. Ví dụ chuyển lỗi thành một `Outcome` có sequence tương ứng để thể hiện **vị trí đó đã được giải quyết**.

Đây chỉ là một policy. Hệ thống thực có thể:
- Retry sequence 2 cho tới khi thành công hoặc hết số lần thử.
- Phát một record lỗi/tombstone có schema rõ ràng.
- Hủy workflow và không phát các kết quả sau.
- Bỏ qua sequence 2 theo chính sách nghiệp vụ, đồng thời ghi nhận lỗ hổng thứ tự.

Không được âm thầm bỏ sequence lỗi rồi tăng `nextToEmit` nếu downstream yêu cầu dữ liệu đầy đủ.

### 8.2. Những giới hạn của ví dụ

- Đây là batch hữu hạn, chạy trong một JVM.
- `WINDOW` giới hạn số sequence đã submit mà chưa được phát; buffer `pending` vì vậy cũng bị giới hạn theo cửa sổ.
- Code dùng `shutdownNow()` trong `finally`; ứng dụng thực nên quyết định graceful shutdown, timeout và cancellation phù hợp.
- Nếu task ném lỗi ngoài `process` mà làm `Future.get()` ném `ExecutionException`, ví dụ cần chuyển lỗi đó thành failure marker hoặc fail workflow. Trong production nên bọc mọi task bằng một lớp `Outcome` không để exception thoát ngoài.
- Sink được gọi tuần tự trong vòng lặp phát; nếu sink chậm, chính resequencer sẽ bị chậm. Có thể tách sink writer thành stage riêng nhưng phải giữ quy tắc thứ tự ở ranh giới commit.
- Nếu một task tạo nhiều output, cần sequence phụ như `(inputSequence, outputIndex)` hoặc một contract khác để sắp đúng các phần tử con.

## 9. Giữ thứ tự khi xử lý stream với Reactive Streams

Reactive Streams đảm bảo tín hiệu của một subscription được tuần tự hóa theo quy tắc giao thức. Tuy nhiên, điều đó **không tự giữ thứ tự kết quả** khi mỗi `onNext` tạo một task bất đồng bộ độc lập.

Ví dụ:
1. Subscriber nhận A rồi tạo future A.
2. Subscriber nhận B rồi tạo future B.
3. Future B hoàn tất trước A.
4. Nếu callback của B phát ngay vào sink, output sẽ là B rồi A.

Cần một operator resequencing sau bước async:

~~~mermaid
flowchart LR
    P["Publisher: A, B, C"] --> S["Assign sequence"]
    S --> M["Async map / task pool"]
    M --> R["Resequencer"]
    R --> O["Ordered downstream"]
~~~

### 9.1. Pseudocode cho resequencer trong stream

~~~text
onNext(input):
    seq = assignSequence(input)
    submit async task(seq, input)

onTaskComplete(seq, result):
    enqueue Completion(seq, result) to serialized coordinator

coordinator:
    pending[seq] = result

    while pending contains nextExpected:
        if downstreamDemand > 0:
            emit pending.remove(nextExpected)
            nextExpected += 1
        else:
            wait for downstream demand

    request more upstream only when:
        inFlight + pending < configuredWindow
~~~

Coordinator cần tuần tự hóa cập nhật `pending` và `nextExpected`; nếu nhiều callback cùng sửa map và phát output đồng thời, chính resequencer lại tạo ra race condition.

### 9.2. Demand phải được kết hợp với thứ tự

Nếu downstream chưa có demand, resequencer không thể phát kết quả dù task đã xong. Khi buffer đầy, upstream phải bị tạm dừng hoặc hệ thống cần lưu kết quả vào nơi bền vững.

Một giới hạn đơn giản:

\[
inFlight + buffered \leq W
\]

Trong đó W là ngân sách sequence chưa được phát. Khi `nextExpected` tăng, slot mới được mở cho upstream.

Java `Flow` cung cấp `request(n)` để downstream báo nhu cầu nhận phần tử; nhưng ứng dụng phải tự nối demand với số task async đang chạy và số kết quả đang chờ. `Flow` không tự cung cấp một ordered asynchronous map hoặc resequencer.

### 9.3. Hủy và lỗi stream

Nếu downstream gọi `cancel()`:
- Ngừng nhận input mới.
- Không dispatch thêm task.
- Hủy task đang chạy nếu có thể.
- Dọn buffer và giải phóng slot.
- Không phát callback muộn sau khi subscription đã bị hủy.

Nếu một task lỗi, cần phân biệt lỗi của một record và lỗi terminal của stream. Có thể phát `Result<T>` gồm success/failure theo sequence để stream tiếp tục; `onError` thường kết thúc subscription nên không nên dùng cho mọi lỗi nghiệp vụ đơn lẻ nếu contract yêu cầu tiếp tục.

## 10. Retry và timeout: sequence bị thiếu thì làm gì?

Một resequencer có thể bị chặn bởi một sequence không bao giờ hoàn tất. Đây là điểm phải định nghĩa trong hợp đồng.

Giả sử:
- Sequence 10 đang gọi API ngoài và timeout.
- Sequence 11, 12, 13 đã hoàn tất.
- `nextExpected = 10`.

Dù 11–13 đã sẵn sàng, chúng vẫn phải chờ 10 nếu cần giữ thứ tự tuyệt đối.

Các chính sách thường gặp:

| Chính sách | Cách xử lý sequence lỗi | Tác động |
| --- | --- | --- |
| Retry | Giữ vị trí và thử lại | Có thể kéo dài HOL, nhưng không tạo lỗ hổng |
| Failure marker | Phát kết quả lỗi đúng vị trí | Giữ thứ tự và thể hiện lỗi rõ |
| Skip có ghi nhận | Đánh dấu sequence đã bỏ qua | Cho phép tiến lên nhưng output có lỗ hổng |
| Fail-fast | Dừng workflow/partition | Bảo đảm không phát kết quả sau một chuỗi không hoàn chỉnh |
| Timeout + dead-letter | Cách ly bản ghi và phát trạng thái theo contract | Cần cơ chế đối soát hoặc replay |

**Timeout không tự quyết định được thứ tự.** Nó chỉ cho biết đã hết thời gian chờ; hệ thống vẫn phải chọn retry, marker, skip hay fail.

### 10.1. Retry không được thay đổi sequence

Nếu sequence 10 retry ba lần, cả ba attempt vẫn thuộc cùng một vị trí logic 10. Không cấp sequence mới cho từng attempt nếu mục tiêu là tái tạo thứ tự input. Dùng:
- `sequence = 10`
- `taskId = input-10`
- `attemptId = input-10/attempt-3`

Chỉ một attempt được chấp nhận để hoàn tất vị trí 10. Kết quả từ attempt cũ đến muộn phải bị loại hoặc xử lý theo version/lease.

### 10.2. Đến muộn sau khi đã phát

Nếu sequence 10 đã bị skip và `nextExpected` tăng tới 14, kết quả retry cũ của 10 đến sau. Không thể chèn nó vào giữa output đã phát mà không có cơ chế correction.

Có thể:
- Bỏ kết quả cũ và ghi log stale attempt.
- Phát một correction event riêng có tham chiếu sequence 10.
- Dùng sink hỗ trợ upsert/retraction thay vì append-only.
- Không skip nếu yêu cầu đầu ra tuyệt đối phải hoàn chỉnh.

## 11. Thứ tự và fan-out/fan-in

Một input có thể tạo nhiều task con. Cần xác định thứ tự ở cấp nào:

- Giữ thứ tự **các input cha**.
- Giữ thứ tự **các output con trong cùng một cha**.
- Giữ thứ tự toàn bộ output sau khi làm phẳng các child.
- Chỉ cần ghép các child theo khóa, không cần thứ tự.

Ví dụ input 0 tạo child 0a, 0b; input 1 tạo child 1a, 1b. Nếu thứ tự đầu ra là thứ tự cha rồi thứ tự child:

\[
0a,\;0b,\;1a,\;1b
\]

Cần sequence ghép như `(parentSequence, childIndex)`. Sắp chỉ theo `parentSequence` chưa đủ nếu hai child cùng cha hoàn tất lệch nhau.

Nếu child có thể được phát hiện động sau một thời gian, cần biết **parent đã đóng expansion chưa**. Resequencer không thể kết luận parent 0 đã hoàn tất nếu vẫn có khả năng tạo thêm child 0c.

### 11.1. Một số chiến lược

| Chiến lược | Khi phù hợp |
| --- | --- |
| Sequence phẳng tăng dần | Mỗi input tạo đúng một output |
| `(parentSeq, childSeq)` | Một input tạo nhiều output và cần giữ thứ tự nội bộ |
| Buffer theo parent rồi phát cả nhóm | Downstream cần nhóm output của một input liên tục |
| Chỉ giữ thứ tự theo key | Các thực thể độc lập có thể xử lý song song |
| Merge theo event time + watermark | Thứ tự dựa trên thời điểm sự kiện |

Đừng áp dụng một bộ đếm toàn cục nếu chỉ cần thứ tự trong từng key; điều đó tạo tranh chấp và HOL không cần thiết.

## 12. Thứ tự đầu ra trong môi trường phân tán

Khi task chạy trên nhiều worker, thời gian hoàn tất có thể thay đổi theo network, tải, retry và vị trí dữ liệu. Resequencer có thể đặt ở:
- Coordinator trung tâm.
- Một partition owner.
- Sink có khả năng lưu pending theo sequence.
- Một stream processor giữ keyed state.

### 12.1. Partition và offset

Nếu dùng broker phân vùng, mỗi partition thường có thứ tự riêng. Một record có thể được định danh bằng:

~~~text
(topic, partition, offset)
~~~

Đầu ra giữ thứ tự theo partition bằng cách chỉ commit offset theo thứ tự phù hợp. Hai partition có thể xử lý song song và không nhất thiết có thứ tự toàn cục giữa chúng.

### 12.2. Commit order khác completion order

Worker hoàn thành task không đồng nghĩa kết quả đã được commit vào sink. Một hệ thống có thể:
1. Nhận task theo sequence.
2. Xử lý song song.
3. Đưa kết quả vào resequencer.
4. Commit kết quả theo thứ tự.
5. Chỉ xác nhận offset/ack theo ranh giới commit được bảo đảm.

Nếu ack input ngay khi task hoàn tất nhưng trước khi kết quả được lưu bền vững theo thứ tự, crash có thể làm mất hoặc lặp kết quả.

### 12.3. Khôi phục sau crash

Để phục hồi resequencer:
- Lưu `nextExpected`.
- Lưu các kết quả pending hoặc có khả năng tái tạo chúng từ log.
- Lưu sequence/offset đã dispatch và đã commit.
- Gắn attempt/version để loại kết quả cũ.
- Đảm bảo state và sink commit có ranh giới nhất quán.

Nếu chỉ lưu `nextExpected` mà không lưu pending, các kết quả đã hoàn tất nhưng chưa phát có thể mất khi worker crash. Có thể chấp nhận nếu task được replay an toàn; nếu không, cần lưu bền vững pending state.

## 13. Đo lường và kiểm thử thứ tự

### 13.1. Metrics nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| `tasks_in_flight` | Số task đã dispatch nhưng chưa hoàn tất |
| `resequencer_buffer_size` | Số kết quả đang chờ sequence trước |
| `next_expected_lag` | Khoảng cách giữa sequence đã dispatch và sequence cần phát |
| `oldest_gap_age` | Thời gian sequence kế tiếp bị thiếu |
| `completion_to_emission_latency` | Thời gian từ task hoàn tất đến lúc phát |
| `head_of_line_wait_seconds` | Thời gian kết quả phải chờ vì sequence trước |
| `ordered_output_rate` | Tốc độ phát kết quả theo thứ tự |
| `retry_total` | Số attempt retry |
| `stale_completion_total` | Số kết quả attempt cũ/đến muộn bị loại |

Tránh dùng sequence hoặc task ID làm label metric có cardinality cao; hãy đưa chúng vào log hoặc trace.

### 13.2. Các kiểm thử cần có

- Task hoàn tất đúng thứ tự.
- Task hoàn tất đảo ngược hoàn toàn.
- Một task đầu dãy chậm hơn nhiều task phía sau.
- Hai task có cùng thời gian hoàn tất.
- Một task lỗi, retry thành công.
- Task timeout và được thay bằng failure marker.
- Kết quả duplicate từ cùng attempt.
- Kết quả stale từ attempt cũ đến muộn.
- Downstream demand bằng 0 trong khi buffer đầy.
- Hủy workflow khi còn task đang chạy.
- Worker crash khi pending buffer có dữ liệu.
- Hai partition có thứ tự riêng nhưng hoàn tất xen kẽ.

Bất biến cơ bản:

\[
seq(output_i) < seq(output_{i+1})
\]

Với mỗi partition hoặc key, kiểm tra riêng phạm vi thứ tự được cam kết. Nếu dùng skip, kiểm tra dãy có thể có khoảng trống nhưng không được đảo thứ tự.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Phát kết quả ngay trong callback hoàn tất | Output đảo thứ tự | Resequencer theo sequence |
| Gán sequence khi task kết thúc | Sequence phản ánh completion order | Gán tại ingress trước dispatch |
| Phát phần tử nhỏ nhất đang có trong map | Có thể bỏ qua sequence còn thiếu | Chỉ phát đúng `nextExpected` |
| Dispatch toàn bộ task cùng lúc | Buffer và queue có thể tăng lớn | Sliding window và bounded queue |
| Chờ mọi task của batch rồi mới phát | Tăng latency và memory cho stream lớn | Resequencing theo cửa sổ |
| Không định nghĩa task lỗi | Một sequence thiếu chặn mọi kết quả sau | Retry, failure marker, skip hoặc fail-fast |
| Dùng timestamp thay sequence không kiểm soát | Trùng timestamp hoặc clock skew | Sequence/offset ổn định |
| Giữ thứ tự toàn cục dù chỉ cần theo key | HOL và tranh chấp không cần thiết | Partitioned/keyed ordering |
| Ack trước khi commit theo thứ tự | Có thể mất/lặp dữ liệu sau crash | Xác nhận ở ranh giới commit |
| Không loại stale attempt | Kết quả cũ ghi đè kết quả retry mới | Task/attempt ID và version |
| Quên thứ tự child trong fan-out | Kết quả trong cùng parent bị đảo | Child index hoặc group buffer |
| Coi Flow tự bảo đảm thứ tự async | Callback task vẫn hoàn tất lệch nhau | Thêm coordinator/resequencer |

## 15. Bài tập tự luyện

**Bài 1 — Tính thứ tự hoàn thành.**

Bốn task có thời gian lần lượt 500 ms, 100 ms, 300 ms và 50 ms, được dispatch cùng lúc theo sequence 0–3. Nếu phát theo completion order, thứ tự có thể là gì? Nếu dùng resequencer thì output là gì?

*Gợi ý:* Completion order: 3, 1, 2, 0. Ordered output: 0, 1, 2, 3.

**Bài 2 — Buffer cần giữ.**

Sequence 0 chưa xong; sequence 1 đến 5 đã hoàn tất. Resequencer cần giữ bao nhiêu kết quả trước khi có thể phát?

*Gợi ý:* Giữ 5 kết quả (1–5); không phát kết quả nào nếu yêu cầu thứ tự tuyệt đối và 0 chưa có kết quả.

**Bài 3 — Sliding window.**

`nextToEmit=10`, `WINDOW=4`. Những sequence nào được phép dispatch nếu chưa được gửi?

*Gợi ý:* 10, 11, 12, 13. Sequence 14 chỉ được dispatch sau khi cửa sổ trượt, tức `nextToEmit` tăng ít nhất lên 11.

**Bài 4 — Xử lý lỗi.**

Sequence 20 lỗi vĩnh viễn; 21 và 22 đã hoàn tất. Nêu ba cách để hệ thống có thể tiến lên mà không âm thầm phá hợp đồng.

*Gợi ý:* Retry có giới hạn rồi failure marker; fail-fast workflow; hoặc skip có ghi nhận và phát trạng thái lỗ hổng theo policy.

**Bài 5 — Thứ tự theo key.**

Hai tài khoản A và B có các event A1, B1, A2, B2. Nghiệp vụ chỉ yêu cầu event của cùng tài khoản theo thứ tự. Có cần một resequencer toàn cục không?

*Gợi ý:* Không. Có thể dùng sequence riêng cho mỗi key/partition, cho phép A và B tiến triển độc lập.

**Bài 6 — CompletableFuture.**

Một danh sách future được tạo theo input order. Sau `CompletableFuture.allOf(...)`, vì sao đọc `join()` theo danh sách vẫn giữ thứ tự input?

*Gợi ý:* Danh sách future giữ vị trí tạo ban đầu; `allOf` chỉ chờ hoàn tất, không sắp xếp lại danh sách theo completion order.

**Bài 7 — Flow và demand.**

Downstream chưa yêu cầu thêm phần tử, nhưng các task async đã hoàn tất. Resequencer nên làm gì?

*Gợi ý:* Giữ kết quả trong buffer có giới hạn, không phát vượt demand, tạm dừng upstream khi tới giới hạn và tiếp tục khi downstream yêu cầu thêm.

## Kết luận

Muốn **giữ thứ tự đầu ra khi tác vụ hoàn thành không theo thứ tự**, hãy gắn sequence tại ranh giới đầu vào, cho phép task chạy song song và dùng resequencer chỉ phát kết quả khi sequence kế tiếp đã sẵn sàng. Phạm vi thứ tự cần được xác định trước: toàn cục, theo partition, theo key hay theo workflow.

Resequencing tạo ra head-of-line blocking và nhu cầu lưu kết quả chờ. Vì vậy cần sliding window, bounded buffer, backpressure và chính sách rõ cho retry, timeout, lỗi, duplicate và cancellation. `CompletableFuture` có thể giữ vị trí future để ghép batch theo input order; `ExecutorCompletionService` hoặc Reactive Streams có thể xử lý completion bất đồng bộ rồi đưa kết quả qua resequencer. Trong môi trường phân tán, phải lưu sequence, attempt và trạng thái commit nhất quán để khôi phục mà không đảo, mất hoặc phát trùng dữ liệu.
