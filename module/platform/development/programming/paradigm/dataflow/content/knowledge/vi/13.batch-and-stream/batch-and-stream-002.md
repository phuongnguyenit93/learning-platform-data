# Xử lý theo lô (batch) và xử lý dòng dữ liệu (streaming)

> **Ý chính:** Xử lý theo lô gom một tập dữ liệu rồi xử lý tập đó như một đơn vị công việc; xử lý dòng dữ liệu xử lý từng sự kiện khi chúng đến và duy trì pipeline hoạt động liên tục. Batch thường thuận lợi cho quét dữ liệu lớn, tổng hợp định kỳ và tái xử lý; streaming phù hợp với phản ứng nhanh, trạng thái cập nhật liên tục và dữ liệu đến không ngừng. Nhiều hệ thống kết hợp cả hai bằng **micro-batch** hoặc kiến trúc lai.

Bài học thuộc chương **Lô và luồng** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối hai cách xử lý với đồ thị phụ thuộc dữ liệu, pipeline, lập lịch, ghép luồng, backpressure, xử lý phân tán và hiện thực bằng Java `CompletableFuture` hoặc Reactive Streams. Trọng tâm là chọn đúng đơn vị xử lý, hiểu tác động đến latency/throughput, thời gian, trạng thái, khả năng phục hồi và tính nhất quán của kết quả.

## 1. Một bài toán, hai cách tổ chức xử lý

Giả sử hệ thống nhận dữ liệu giao dịch và cần tính tổng doanh thu theo cửa hàng.

**Cách batch:** cuối mỗi giờ, hệ thống đọc toàn bộ giao dịch trong giờ đó, kiểm tra dữ liệu, nhóm theo cửa hàng rồi tính tổng.

~~~text
Tập giao dịch của 10:00–11:00
          |
          v
   Validate toàn tập
          |
          v
   Group by store
          |
          v
   Tính tổng doanh thu
          |
          v
   Ghi báo cáo giờ
~~~

**Cách streaming:** mỗi giao dịch được xử lý khi đến. Hệ thống cập nhật trạng thái tổng doanh thu của cửa hàng và phát kết quả mới liên tục.

~~~text
Transaction stream
   |       |       |
   v       v       v
Validate -> Enrich -> Update store state
                           |
                           v
                    Revenue updates
~~~

Hai cách có thể tạo ra cùng một kết quả tổng hợp nếu cùng quy tắc dữ liệu và cùng phạm vi thời gian. Khác biệt nằm ở **khi nào kết quả được tạo**, **dữ liệu nào đang được giữ**, và **cách hệ thống phục hồi khi một bước lỗi**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích batch, streaming và micro-batch.
2. So sánh chúng theo latency, throughput, bộ nhớ, độ phức tạp và khả năng phục hồi.
3. Chọn kích thước batch, cửa sổ thời gian và chiến lược state phù hợp.
4. Phân biệt event time, processing time, watermark và sự kiện đến muộn.
5. Hiểu checkpoint, replay, idempotency và giới hạn của cam kết exactly-once.
6. Viết ví dụ batch bằng `CompletableFuture` và streaming/micro-batch bằng Project Reactor.

## 2. Batch, streaming và micro-batch

### 2.1. Batch processing

Batch processing gom một tập bản ghi hữu hạn rồi xử lý theo các bước. Tập dữ liệu có thể được xác định bằng:

- Một file hoặc một nhóm file.
- Một khoảng thời gian, ví dụ giao dịch của ngày hôm trước.
- Một partition hoặc một tập khóa.
- Một lần chạy được đánh số bằng batch ID.
- Một truy vấn snapshot từ cơ sở dữ liệu.

Đặc điểm thường gặp:

- Có điểm bắt đầu và điểm kết thúc rõ.
- Có thể đọc, sắp xếp, nhóm, join hoặc tổng hợp toàn tập.
- Có thể chạy lại cùng input để tái tạo kết quả nếu nguồn và logic được cố định.
- Thường chấp nhận độ trễ từ lúc dữ liệu đến đến lúc batch hoàn tất.
- Dễ tính tổng số bản ghi và chia công việc thành partition.

Batch không nhất thiết phải giữ toàn bộ dữ liệu trong RAM. Có thể đọc theo trang, streaming qua file hoặc dùng external sort và distributed shuffle. Tính chất cốt lõi là **phạm vi công việc được xác định thành một tập/batch**, không phải bắt buộc tải mọi dữ liệu vào bộ nhớ.

### 2.2. Stream processing

Streaming xử lý dữ liệu như một chuỗi sự kiện đến theo thời gian. Nguồn có thể liên tục, không có điểm kết thúc tự nhiên:

- Click, log và telemetry.
- Giao dịch thanh toán.
- Sự kiện thiết bị IoT.
- Thay đổi trạng thái đơn hàng.
- Dữ liệu thị trường hoặc cảm biến.

Đặc điểm thường gặp:

- Kết quả được cập nhật khi sự kiện đến.
- Pipeline có thể chạy liên tục trong thời gian dài.
- Trạng thái tổng hợp cần được giữ qua nhiều sự kiện.
- Phải xử lý dữ liệu trễ, trùng, sai thứ tự và lỗi nguồn.
- Cần kiểm soát lượng dữ liệu đang chờ khi upstream nhanh hơn downstream.

Streaming không có nghĩa mọi sự kiện đều được xử lý ngay lập tức. Scheduler, queue, window, network và backpressure vẫn có thể tạo độ trễ.

### 2.3. Micro-batch

Micro-batch chia luồng liên tục thành các nhóm nhỏ theo số lượng hoặc thời gian, rồi xử lý mỗi nhóm như một batch:

~~~text
Event stream:
e1 e2 e3 e4 e5 e6 e7 e8 e9 ...

Micro-batch size = 3:
[e1 e2 e3] -> xử lý
[e4 e5 e6] -> xử lý
[e7 e8 e9] -> xử lý
~~~

Có thể tạo batch khi đủ 500 sự kiện hoặc khi đã chờ 1 giây, tùy điều kiện nào đến trước. Micro-batch giảm overhead so với xử lý từng sự kiện và vẫn tạo kết quả thường xuyên hơn batch lớn.

Đánh đổi là mỗi sự kiện có thể phải chờ để batch đầy hoặc hết thời gian flush. Nếu hệ thống cần phản ứng trong vài mili giây, micro-batch lớn có thể không phù hợp.

## 3. So sánh theo yêu cầu hệ thống

| Tiêu chí | Batch | Streaming | Micro-batch |
| --- | --- | --- | --- |
| Đơn vị xử lý | Tập hữu hạn | Từng sự kiện/record | Nhóm nhỏ từ luồng |
| Độ trễ | Thường cao hơn, tùy lịch chạy | Có thể thấp, nhưng phụ thuộc queue và xử lý | Thường nằm giữa hai cách |
| Throughput | Cao khi tận dụng scan, vectorization, batch I/O | Tốt cho xử lý liên tục; overhead theo event có thể cao | Tăng hiệu quả bằng cách gom thao tác |
| Bộ nhớ | Có thể lớn nếu materialize toàn tập; có thể xử lý theo partition | Cần giới hạn queue và state dài hạn | Giới hạn theo kích thước batch và concurrency |
| Phân tích toàn tập | Thuận lợi | Cần state/window hoặc lưu trữ lịch sử | Có thể tổng hợp từng nhóm |
| Phục hồi | Chạy lại batch/partition | Checkpoint, offset, replay và state recovery | Phục hồi theo batch/checkpoint |
| Dữ liệu đến muộn | Có thể đưa vào lần chạy sau hoặc backfill | Cần watermark/window và chính sách late event | Phụ thuộc cách xác định cửa sổ và batch |
| Ví dụ | Báo cáo cuối ngày, ETL | Cảnh báo gian lận, telemetry | Đồng bộ sự kiện mỗi vài giây |

Không có mô hình nào tốt nhất cho mọi bài toán. Hãy bắt đầu từ yêu cầu nghiệp vụ: kết quả cần nhanh đến mức nào, có cần giữ mọi sự kiện, có cần tổng hợp toàn tập, và hệ thống có thể chịu được độ trễ bao nhiêu.

## 4. Latency, throughput và kích thước batch

Batch lớn thường giảm chi phí cố định trên mỗi record. Ví dụ ghi 1.000 bản ghi trong một lần gọi database thường ít overhead hơn 1.000 lần gọi riêng. Nhưng batch lớn có thể:

- Chờ lâu hơn để thu thập đủ dữ liệu.
- Tăng memory và thời gian xử lý mỗi batch.
- Làm một batch lỗi ảnh hưởng nhiều record hơn.
- Tăng thời gian retry và độ trễ kết quả đầu tiên.

Batch nhỏ giảm thời gian chờ và giới hạn lượng dữ liệu mỗi lần xử lý, nhưng tăng số lần gọi, số lần commit và chi phí điều phối.

### 4.1. Ví dụ thời gian gom batch

Giả sử nguồn đến đều 200 record/giây và batch size là 1.000 record. Thời gian lý tưởng để gom đủ batch là:

\[
T_{\text{fill}} = \frac{1000}{200} = 5\ \text{giây}.
\]

Record đầu tiên có thể phải chờ gần 5 giây, record cuối cùng gần như không phải chờ gom batch. Độ trễ trung bình do gom batch trong trường hợp đến đều xấp xỉ một nửa thời gian này, chưa tính thời gian xử lý và commit.

Nếu batch có thêm timeout 1 giây, batch có thể được flush sớm khi chưa đủ 1.000 record. Đây là cách đặt giới hạn cho độ trễ gom dữ liệu.

### 4.2. Throughput không chỉ phụ thuộc batch size

Một batch lớn có thể tăng throughput đến một điểm, sau đó giảm do:

- Memory pressure và garbage collection.
- Transaction kéo dài hoặc lock lâu.
- Payload quá lớn làm network chậm.
- Một record chậm giữ cả batch.
- Retry cả batch gây lặp nhiều công việc.
- Downstream không đủ năng lực tiếp nhận kết quả.

Nên đo throughput và latency ở nhiều batch size, với cả workload trung bình và burst. Chọn điểm cân bằng theo SLA thay vì mặc định batch càng lớn càng tốt.

## 5. Đồ thị dataflow cho batch và streaming

Cùng một đồ thị xử lý có thể được thực thi theo các chế độ khác nhau:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> G["Group / Aggregate"]
    G --> W["Sink"]
    B["Batch scheduler"] -. "kích hoạt theo tập" .-> V
    R["Stream runtime"] -. "kích hoạt theo event" .-> V
~~~

Các actor có thể giống nhau, nhưng runtime quyết định cách cấp dữ liệu và kích hoạt:

- Batch scheduler có thể đợi partition sẵn sàng, sau đó chạy một lượt.
- Stream runtime có thể kích hoạt actor khi token đến và demand cho phép.
- Micro-batch runtime có thể gom token theo count/time rồi kích hoạt xử lý theo nhóm.

Một số actor phù hợp với cả ba chế độ, ví dụ validate hoặc transform thuần. Actor khác phụ thuộc ngữ cảnh: tổng hợp toàn tập dễ làm trong batch; tổng hợp liên tục cần state và quy tắc cập nhật khi nhận sự kiện mới.

### 5.1. Batch có thể dùng pipeline streaming bên trong

Đọc file theo từng chunk, transform rồi ghi ra file mới vẫn là một batch job nếu toàn bộ file là một đơn vị công việc hữu hạn. Việc dùng API stream hoặc iterator không tự biến bài toán thành stream processing liên tục.

Ngược lại, một streaming job có thể buffer các sự kiện thành nhóm để ghi database. Nó vẫn là streaming pipeline vì nguồn và vòng đời xử lý liên tục, dù một bước dùng batch I/O.

## 6. Window trong stream processing

Luồng vô hạn không thể tổng hợp “toàn bộ từ đầu đến cuối” nếu không có điểm kết thúc. Thay vào đó, ta thường tính kết quả trên **window**.

### 6.1. Tumbling window

Window cố định, không chồng lấn:

~~~text
Time:
0        10       20       30 seconds
|--------|--------|--------|
 Window 1 Window 2 Window 3
~~~

Ví dụ tổng doanh thu mỗi 10 phút. Mỗi sự kiện thuộc một window theo timestamp đã chọn.

### 6.2. Sliding window

Window trượt, có thể chồng lấn:

~~~text
Time:
0        5        10       15       20
|----------------|
         |----------------|
                  |----------------|
~~~

Ví dụ tính số lỗi trong 10 phút gần nhất, cập nhật mỗi 5 phút. Một sự kiện có thể tham gia nhiều window.

### 6.3. Session window

Window theo khoảng hoạt động, đóng khi không có sự kiện trong một thời gian gap đã định:

~~~text
Events:  x x x       x x          x x x x
         | Session A | Session B | Session C |
~~~

Ví dụ nhóm hành vi người dùng thành phiên, kết thúc sau 30 phút không có hoạt động. Session window cần xử lý việc một sự kiện đến muộn có thể nối hai nhóm tưởng như đã tách.

### 6.4. Chọn window theo câu hỏi nghiệp vụ

| Nhu cầu | Window thường phù hợp |
| --- | --- |
| Tổng doanh thu theo từng phút độc lập | Tumbling |
| Số lỗi trong 10 phút gần nhất, cập nhật mỗi phút | Sliding |
| Gom hoạt động thành phiên người dùng | Session |
| Tổng hợp từ đầu ngày đến hiện tại | Window theo lịch hoặc state có thời điểm reset |

Window phải có giới hạn state và chính sách khi kết thúc. Nếu giữ mọi window và mọi khóa mãi mãi, streaming job vẫn có thể hết bộ nhớ dù từng sự kiện được xử lý nhanh.

## 7. Event time, processing time và ingestion time

Một sự kiện có thể mang nhiều mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra tại nguồn.
- **Ingestion time:** thời điểm hệ thống nhận sự kiện.
- **Processing time:** thời điểm operator xử lý sự kiện.

Ví dụ thiết bị tạo sự kiện lúc 10:00:00 nhưng mất mạng và gửi đến hệ thống lúc 10:00:20. Event time là 10:00:00; ingestion time gần 10:00:20; processing time có thể là 10:00:21.

Nếu tính doanh thu theo processing time, giao dịch gửi muộn sẽ được tính vào phút nhận được. Nếu tính theo event time, nó có thể thuộc window trước đó.

Chọn mốc thời gian theo ý nghĩa nghiệp vụ:

- Dashboard vận hành có thể quan tâm processing time để biết hệ thống hiện đang xử lý đến đâu.
- Báo cáo hoạt động thường cần event time để phản ánh lúc sự việc xảy ra.
- Giám sát độ trễ cần so sánh event time với ingestion/processing time, có xét đồng hồ nguồn.

Không nên trộn các loại timestamp mà không ghi rõ ý nghĩa.

## 8. Watermark và sự kiện đến muộn

Trong stream processing, watermark là tín hiệu ước lượng tiến độ event time: runtime cho biết nó tin rằng sự kiện có timestamp nhỏ hơn một mốc nào đó phần lớn đã đến.

Ví dụ watermark 10:05 có thể được dùng để quyết định window 10:00–10:05 đã đủ điều kiện phát kết quả hoặc đóng state theo chính sách. Watermark **không phải bằng chứng tuyệt đối** rằng sẽ không còn sự kiện cũ đến muộn.

Khi một sự kiện đến sau watermark, hệ thống có thể:

- Drop sự kiện theo chính sách.
- Ghi vào side output để xử lý riêng.
- Cập nhật kết quả cũ nếu engine cho phép late update.
- Chạy backfill/batch correction.
- Giữ window mở thêm một khoảng allowed lateness.

Cần chọn chính sách dựa trên độ trễ mạng, độ lệch đồng hồ, yêu cầu chính xác và chi phí giữ state.

### 8.1. Ví dụ window và late event

Giả sử tổng hợp giao dịch theo cửa sổ 10:00–10:05. Một giao dịch có event time 10:03 nhưng đến lúc 10:07.

- Nếu window đã đóng và không nhận late event, giao dịch bị bỏ khỏi kết quả realtime.
- Nếu cho phép late update 5 phút, kết quả window có thể được cập nhật lại.
- Nếu cần báo cáo cuối cùng chính xác, có thể lưu sự kiện và chạy batch reconciliation sau đó.

Realtime result và final corrected result có thể là hai sản phẩm khác nhau; cần nói rõ downstream nhận loại nào.

## 9. State, checkpoint và phục hồi

Streaming thường phải giữ trạng thái qua nhiều sự kiện, ví dụ tổng doanh thu theo cửa hàng hoặc số lỗi trong một window.

Checkpoint lưu trạng thái cần thiết để job có thể tiếp tục sau sự cố. Tùy runtime, checkpoint có thể bao gồm:

- State của operator.
- Vị trí đọc của nguồn (offset/sequence).
- Metadata của window và watermark.
- Thông tin cần thiết để phối hợp với sink.

Khi phục hồi, runtime khôi phục state và tiếp tục đọc từ vị trí phù hợp. Nếu không phối hợp offset và side effect, sự kiện có thể được xử lý lại.

### 9.1. Replay và idempotency

Replay là đọc lại sự kiện đã lưu để khôi phục, sửa logic hoặc tái tạo kết quả. Replay hữu ích nhưng có thể tạo side effect trùng nếu sink không idempotent.

Một số cách bảo vệ:

- Dùng event ID hoặc idempotency key để nhận diện thao tác đã xử lý.
- Ghi kết quả và offset trong cùng một transaction khi hệ thống hỗ trợ.
- Dùng upsert theo khóa/version thay vì append mù.
- Thiết kế retry an toàn và có thể quan sát.
- Tách side effect không thể lặp khỏi bước tính toán thuần.

**Exactly-once là thuộc tính end-to-end của cách phối hợp nguồn, runtime, state và sink.** Một engine có checkpoint/exactly-once processing không tự động bảo đảm email, HTTP call hoặc mọi database bên ngoài chỉ xảy ra đúng một lần nếu sink không hỗ trợ transaction/idempotency tương ứng.

## 10. Backpressure và tốc độ downstream

Trong streaming, nguồn có thể phát nhanh hơn consumer. Nếu không kiểm soát, queue tăng, latency tăng và bộ nhớ có thể cạn.

Backpressure cho phép downstream thể hiện demand để upstream điều tiết. Trong Reactive Streams, `Subscription.request(n)` biểu thị số phần tử được phép gửi thêm, không phải tốc độ n phần tử/giây.

Nếu nguồn push-only không thể tạm dừng, adapter cần chính sách rõ:

- Buffer hữu hạn.
- Drop hoặc sampling khi nghiệp vụ cho phép.
- Durable queue.
- Reject/admission control.
- Spill-to-disk.
- Cảnh báo khi queue vượt ngưỡng.

Batching trong streaming cũng ảnh hưởng demand: gom 1.000 sự kiện trước khi xử lý có thể tăng hiệu quả I/O nhưng làm tăng latency và số phần tử đang được giữ.

## 11. Chọn batch, streaming hay micro-batch?

Dùng các câu hỏi sau:

| Câu hỏi | Gợi ý |
| --- | --- |
| Dữ liệu có phạm vi hữu hạn và cần hoàn tất một lần? | Batch |
| Cần phản ứng gần thời gian thực khi sự kiện đến? | Streaming |
| Muốn giảm overhead nhưng vẫn cập nhật thường xuyên? | Micro-batch |
| Cần sort/join toàn tập hoặc backfill lịch sử? | Batch hoặc batch side-input |
| Cần state cập nhật liên tục theo khóa/window? | Streaming |
| Dịch vụ downstream chỉ hiệu quả khi ghi theo nhóm? | Streaming kết hợp micro-batch sink |
| Có yêu cầu deadline rất thấp? | Streaming event-by-event hoặc batch cực nhỏ; đo latency thực tế |
| Có workload lớn định kỳ và có thể chạy lại? | Batch partitioned job |

### 11.1. Kiến trúc lai

Một kiến trúc phổ biến:

~~~mermaid
flowchart LR
    E["Event source"] --> R["Streaming validation"]
    R --> S["Realtime state / alert"]
    E --> L["Durable event log"]
    L --> B["Batch backfill / reconciliation"]
    B --> C["Corrected warehouse"]
    S --> C
~~~

- Streaming phát cảnh báo và cập nhật dashboard nhanh.
- Event log lưu dữ liệu để replay.
- Batch job tính lại lịch sử, sửa kết quả đến muộn hoặc thay đổi logic.
- Warehouse nhận cả kết quả realtime và kết quả đã hiệu chỉnh theo hợp đồng rõ.

Kiến trúc lai giúp cân bằng độ trễ và khả năng tái xử lý, nhưng tăng độ phức tạp: cần định danh kết quả, tránh ghi trùng, quản lý version và xác định nguồn nào là kết quả cuối cùng.

## 12. Java: batch hữu hạn với CompletableFuture

Ví dụ Java 17 chia input thành các batch, xử lý song song một số phần của mỗi batch rồi đợi hoàn tất trước khi chuyển batch tiếp theo. Cách này giới hạn số task được submit cùng lúc.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class BatchWithCompletableFuture {
    record Event(long id) {}
    record Result(long id) {}

    static Result process(Event event) {
        return new Result(event.id());
    }

    public static void main(String[] args) throws InterruptedException {
        List<Event> input = new ArrayList<>();
        for (long i = 0; i < 1_000; i++) {
            input.add(new Event(i));
        }

        int batchSize = 100;
        int parallelism = 8;
        ExecutorService executor =
            Executors.newFixedThreadPool(parallelism);
        List<Result> output = new ArrayList<>();

        try {
            for (int start = 0; start < input.size(); start += batchSize) {
                int end = Math.min(start + batchSize, input.size());
                List<Event> batch = input.subList(start, end);
                List<CompletableFuture<List<Result>>> tasks =
                    new ArrayList<>();

                int partSize = Math.max(
                    1, (batch.size() + parallelism - 1) / parallelism);

                for (int offset = 0; offset < batch.size(); offset += partSize) {
                    int from = offset;
                    int to = Math.min(from + partSize, batch.size());
                    List<Event> part =
                        List.copyOf(batch.subList(from, to));

                    tasks.add(CompletableFuture.supplyAsync(
                        () -> part.stream()
                            .map(BatchWithCompletableFuture::process)
                            .toList(),
                        executor
                    ));
                }

                CompletableFuture.allOf(
                    tasks.toArray(CompletableFuture[]::new)
                ).join();

                for (CompletableFuture<List<Result>> task : tasks) {
                    output.addAll(task.join());
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.println("Processed: " + output.size());
    }
}
~~~

Điểm cần chú ý:

- Mỗi batch có tối đa 100 event.
- Mỗi batch được chia thành tối đa 8 phần xử lý song song.
- Chương trình đợi batch hiện tại hoàn tất trước khi submit batch tiếp theo.
- `allOf` tạo điểm đồng bộ giữa các task trong cùng batch.
- Ví dụ giữ toàn bộ input và output trong RAM để dễ đọc; với dữ liệu rất lớn, nên đọc/ghi theo partition và commit kết quả từng batch.

Nếu một task lỗi, `join()` có thể ném `CompletionException`; production code cần xác định retry, ghi nhận lỗi từng record hay dừng cả batch. Không nên âm thầm bỏ qua lỗi nếu batch phải bảo đảm đầy đủ dữ liệu.

## 13. Project Reactor: streaming kết hợp micro-batch

Reactor có thể buffer sự kiện theo số lượng hoặc thời gian rồi xử lý từng nhóm:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

record Event(long id) {}
record Result(long id) {}

Flux<Event> source = obtainEvents();

Flux<Result> results = source
    .bufferTimeout(100, Duration.ofSeconds(1))
    .filter(batch -> !batch.isEmpty())
    .flatMap(
        batch -> Mono.fromCallable(() -> processBatch(batch))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(Flux::fromIterable),
        4
    );
~~~

`obtainEvents()` và `processBatch()` là các hàm do ứng dụng định nghĩa. `bufferTimeout(100, 1 giây)` phát batch khi đủ 100 phần tử hoặc hết thời gian chờ. `flatMap` giới hạn tối đa 4 inner Publisher hoạt động đồng thời qua toán tử này.

Một số điểm cần lưu ý:

- `boundedElastic` phù hợp hơn cho tác vụ blocking; với phép tính CPU thuần, hãy chọn scheduler phù hợp như `parallel`.
- `flatMap` có thể phát kết quả các batch theo thứ tự hoàn tất, không nhất thiết theo thứ tự nguồn.
- Nếu cần giữ thứ tự batch, cân nhắc `flatMapSequential` hoặc `concatMap`, với đánh đổi về buffer, concurrency và latency.
- Concurrency 4 không có nghĩa toàn pipeline chỉ giữ tối đa 4 event; còn có batch đang gom, prefetch, queue và state khác.
- Cần xác định điều gì xảy ra khi `processBatch` lỗi: fail toàn luồng, retry có giới hạn, hay tách lỗi từng record.

### 13.1. Xử lý từng sự kiện thay vì gom batch

Nếu cần phản hồi từng event, có thể xử lý trực tiếp:

~~~java
Flux<Result> results = source.flatMap(
    event -> processAsync(event),
    32
);
~~~

Cách này giảm thời gian chờ gom batch nhưng tăng số lần gọi/điều phối và có thể xen kẽ thứ tự. `processAsync` phải trả về Publisher phù hợp và bản thân nguồn/adapter cần tôn trọng demand hoặc có chính sách buffer hữu hạn.

## 14. Kiểm thử và quan sát batch/stream

Không nên chỉ đo thời gian chạy tổng thể. Các chỉ số cần theo dõi:

| Chỉ số | Batch | Streaming |
| --- | --- | --- |
| Throughput | Records/s hoặc records/batch | Events/s theo source và operator |
| Latency | Thời gian hoàn tất batch | Event-to-result latency |
| Batch size | Số record và kích thước byte | Số event mỗi micro-batch/window |
| Queue/backlog | Partition chờ, task pending | Queue depth, lag và demand |
| State size | Dữ liệu tạm và shuffle | State theo key/window |
| Failure | Batch/partition lỗi, retry | Event lỗi, late event, retry |
| Recovery | Restart/re-run batch | Checkpoint, offset, replay duration |
| Resource | CPU, RAM, disk, network | CPU, RAM, state store, queue, network |

Các kịch bản nên kiểm thử:

1. Batch rỗng, batch nhỏ và batch lớn nhất được hỗ trợ.
2. Một record lỗi ở đầu, giữa và cuối batch.
3. Consumer chậm hơn nguồn trong thời gian dài.
4. Burst lớn và nguồn tạm dừng.
5. Sự kiện trùng, đến muộn và sai thứ tự.
6. Restart khi đang xử lý batch hoặc đang có window mở.
7. Replay cùng input để kiểm tra idempotency.
8. Thay đổi batch size, timeout, concurrency và prefetch.
9. State tăng theo số khóa hoặc window không được giải phóng.

## 15. Bài thực hành: chọn mô hình cho hệ thống giao dịch

Một nền tảng nhận 2.000 giao dịch/giây. Yêu cầu:

- Cảnh báo giao dịch đáng ngờ trong vòng 2 giây.
- Báo cáo doanh thu theo cửa hàng mỗi giờ.
- Có thể tính lại báo cáo khi phát hiện giao dịch đến muộn.
- Database ghi kết quả hiệu quả hơn khi gom 200 bản ghi mỗi lần.
- Không được mất giao dịch khi dịch vụ báo cáo tạm thời ngừng hoạt động.

Hãy thiết kế:

1. Phần nào nên dùng streaming?
2. Phần nào nên dùng batch?
3. Nên dùng micro-batch ở đâu và chọn điều kiện flush nào?
4. Cần lưu những gì để replay hoặc tính lại báo cáo?
5. Làm thế nào xử lý late event mà không làm sai báo cáo cuối cùng?
6. Chính sách nào bảo vệ dữ liệu khi database tạm thời không phục vụ?
7. Chỉ số nào giúp biết cảnh báo đang chậm hoặc batch đang bị tồn?

<details>
<summary>Gợi ý lời giải</summary>

- Dùng streaming để đánh giá rủi ro và phát cảnh báo trong thời hạn 2 giây.
- Ghi giao dịch vào durable event log để không mất dữ liệu và có thể replay.
- Dùng streaming state/window để tạo số liệu doanh thu gần realtime nếu cần.
- Dùng batch mỗi giờ để tạo báo cáo chính thức và reconciliation; late event được đưa vào lần tính lại hoặc correction batch.
- Dùng micro-batch ở sink database, ví dụ flush khi đủ 200 bản ghi hoặc hết một timeout ngắn để không chờ vô hạn khi tải thấp.
- Khi database lỗi, giữ dữ liệu trong durable queue/log và giới hạn backlog; không dùng buffer RAM vô hạn.
- Theo dõi event-to-alert latency, source lag, queue depth, batch size, commit latency, retry/error và thời gian phục hồi backlog.

Hợp đồng cần phân biệt số liệu realtime tạm thời với báo cáo đã đối soát cuối cùng.

</details>

### Câu hỏi tự kiểm tra

1. **Batch có bắt buộc giữ toàn bộ input trong RAM không?** Không; có thể xử lý theo partition, page hoặc chunk.
2. **Streaming có luôn phát kết quả ngay khi event đến không?** Không; queue, scheduler, window và backpressure đều có thể tạo trễ.
3. **Micro-batch được flush theo cách nào?** Theo số lượng, thời gian hoặc điều kiện nào đến trước.
4. **Event time khác processing time ở đâu?** Event time là lúc sự kiện xảy ra; processing time là lúc operator xử lý nó.
5. **Watermark bảo đảm không còn late event không?** Không; đó là ước lượng tiến độ event time theo chính sách runtime.
6. **Checkpoint tự bảo đảm mọi side effect exactly-once không?** Không; sink cần transaction hoặc idempotency phù hợp.
7. **Vì sao streaming vẫn cần batch?** Batch thuận lợi cho backfill, reconciliation, báo cáo toàn tập và tái xử lý lịch sử.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Batch processing** | Xử lý một tập dữ liệu hữu hạn như đơn vị công việc |
| **Stream processing** | Xử lý chuỗi sự kiện khi chúng đến |
| **Micro-batch** | Gom luồng thành nhóm nhỏ theo số lượng hoặc thời gian |
| **Window** | Phạm vi sự kiện dùng để tổng hợp trong streaming |
| **Tumbling window** | Window cố định, không chồng lấn |
| **Sliding window** | Window trượt và có thể chồng lấn |
| **Session window** | Window nhóm hoạt động theo khoảng im lặng |
| **Event time** | Thời điểm sự kiện xảy ra |
| **Processing time** | Thời điểm operator xử lý sự kiện |
| **Watermark** | Ước lượng tiến độ event time |
| **Late event** | Sự kiện đến sau mốc xử lý/window dự kiến |
| **Checkpoint** | Điểm lưu state và tiến độ để phục hồi |
| **Replay** | Đọc lại sự kiện đã lưu |
| **Idempotency** | Thực hiện lại thao tác mà không tạo thêm tác động ngoài ý muốn |
| **Backpressure** | Điều tiết lượng dữ liệu gửi theo demand |

## 17. Kết luận

Batch xử lý một tập dữ liệu hữu hạn và thuận lợi cho quét, tổng hợp, backfill hoặc tái xử lý. Streaming xử lý sự kiện liên tục, phù hợp với cảnh báo và trạng thái cập nhật nhanh nhưng cần quản lý window, event time, late event, state, checkpoint và backpressure. Micro-batch kết hợp hai cách bằng cách gom sự kiện trong nhóm nhỏ để giảm overhead với một mức độ trễ có thể kiểm soát.

Lựa chọn đúng không chỉ dựa vào công nghệ mà còn dựa vào hợp đồng nghiệp vụ: kết quả cần nhanh đến đâu, dữ liệu có được phép mất không, late event được xử lý thế nào, trạng thái được giữ bao lâu và sink phục hồi ra sao. Nhiều hệ thống thực tế dùng kiến trúc lai: streaming cho phản ứng nhanh, durable log để replay, micro-batch cho I/O hiệu quả và batch để đối soát kết quả cuối cùng.
