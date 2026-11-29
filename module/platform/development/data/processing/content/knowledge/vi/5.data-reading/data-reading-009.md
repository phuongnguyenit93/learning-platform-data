# Kiểm soát tốc độ đọc theo khả năng xử lý phía sau

> **Chương:** Đọc dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán và các vấn đề trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline đọc dữ liệu không nên mặc định lấy càng nhanh càng tốt. Nếu nguồn đọc 1.000 sự kiện/giây nhưng các công đoạn phía sau chỉ xử lý bền vững được 400 sự kiện/giây, dữ liệu chưa xử lý sẽ tích lũy. Hệ quả có thể là tăng RAM, kéo dài độ trễ, tăng thời gian GC, hết kết nối, timeout hoặc mất dữ liệu khi hệ thống gặp lỗi.

**Kiểm soát tốc độ đọc theo khả năng xử lý phía sau** là việc cho nguồn đọc hoặc phát thêm dữ liệu *khi* downstream có đủ năng lực tiếp nhận. Cơ chế trung tâm thường được gọi là **backpressure** (áp lực ngược): tình trạng quá tải ở bước sau được phản hồi ngược về bước trước để làm chậm hoặc tạm dừng việc tạo thêm công việc.

Bài này tập trung vào bước đọc dữ liệu, nhưng việc kiểm soát chỉ hiệu quả khi xét cả đường đi: **read → normalize → filter → transform → group/join → aggregate → sink**. Một bộ đọc nhanh không có giá trị nếu hàng đợi ở công đoạn cuối vẫn tăng vô hạn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết sự khác nhau giữa tốc độ đọc, tốc độ xử lý, độ trễ, số phần tử đang xử lý và dung lượng hàng đợi.
2. Giải thích sự khác nhau giữa **backpressure**, giới hạn tốc độ (**rate limiting**) và giới hạn số yêu cầu đồng thời (**concurrency/in-flight limiting**).
3. Thiết kế bộ đọc theo mô hình pull hoặc push với hàng đợi hữu hạn và quy tắc chờ/tạm dừng rõ ràng.
4. Viết ví dụ Java 17 sử dụng `BlockingQueue` và `Semaphore` để nguồn chỉ đọc thêm khi downstream còn khả năng xử lý.
5. Áp dụng tư duy tương tự cho file/JDBC, HTTP API, message broker, Stream API, batch, streaming và hệ thống phân tán.
6. Chọn cách xử lý khi đầy hàng đợi, hủy tác vụ, lỗi, retry và đo lường để điều chỉnh năng lực hệ thống.

## 2. Tốc độ đọc cần phụ thuộc vào thông lượng bền vững

Gọi:

- **λin:** tốc độ dữ liệu thực sự được nguồn đưa vào pipeline, tính theo bản ghi/giây.
- **μout:** tốc độ xử lý và hoàn tất của downstream, tính theo bản ghi/giây.
- **B:** số bản ghi đang chờ trong buffer/hàng đợi.

Trong một khoảng ngắn không có cơ chế hãm nguồn, backlog xấp xỉ tăng theo:

```text
ΔB / Δt ≈ max(0, λin − μout)
```

Ví dụ: nguồn đọc 800 bản ghi/giây, downstream chỉ hoàn tất 400 bản ghi/giây; backlog tăng khoảng 400 bản ghi mỗi giây. Với hàng đợi chứa tối đa 2.000 bản ghi và ban đầu rỗng, nó có thể đầy sau khoảng 5 giây nếu hai tốc độ được giữ ổn định. Đây là minh họa lý tưởng hóa; thực tế có burst, dữ liệu kích thước khác nhau và năng lực xử lý biến thiên.

Nếu tiếp tục đọc bất chấp giới hạn, hệ thống phải chịu một trong các hậu quả: tăng hàng đợi, bỏ dữ liệu, đẩy tải sang nơi khác hoặc gặp lỗi. Nếu **dừng đọc khi đầy**, tốc độ đưa dữ liệu vào sẽ giảm theo khả năng giải phóng chỗ của downstream. Với nhu cầu liên tục, thông lượng hoàn tất dài hạn bị giới hạn bởi nút thắt thực tế, không phải bởi tốc độ đọc cực đại.

Một chỉ số liên quan khác là **số công việc đang xử lý (in-flight)**, gồm cả đang xếp hàng và đang thực thi. Trong trạng thái tương đối ổn định, định luật Little mô tả:

```text
L = λ × W

L: số công việc trung bình đang có trong hệ thống
λ: thông lượng hoàn tất trung bình (công việc/giây)
W: thời gian một công việc ở trong hệ thống (giây)
```

Chẳng hạn nếu hoàn tất khoảng 200 yêu cầu/giây và mỗi yêu cầu tồn tại trung bình 0,2 giây từ lúc vào đến lúc xong, số yêu cầu in-flight trung bình khoảng 40. Đây là **quan hệ đo lường trong trạng thái ổn định**, không phải công thức tự động xác định kích thước queue tối ưu.

## 3. Phân biệt ba cơ chế điều tiết

| Cơ chế | Câu hỏi được giải quyết | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Backpressure** | Downstream có còn nhận được công việc mới không? | Khi 8 slot đều bận, reader đợi đến khi worker hoàn tất và trả slot | Phải có tín hiệu ngược tới nơi tạo công việc |
| **Rate limiting** | Trong một khoảng thời gian cho phép đọc/phát bao nhiêu? | Chỉ gọi API tối đa 100 request/giây theo quota | Giới hạn cố định có thể vẫn quá cao khi xử lý phía sau chậm |
| **Concurrency limiting** | Có tối đa bao nhiêu công việc đồng thời? | Tối đa 10 request đang chờ phản hồi; các request sau phải đợi | Không tự quy định số request/giây |

Ba cơ chế có thể kết hợp. Ví dụ một hệ thống đọc HTTP API vừa cần tuân thủ quota 100 request/giây của nguồn, vừa giới hạn 10 request in-flight để tránh quá tải network, đồng thời chỉ đưa dữ liệu vào downstream khi hàng đợi xử lý còn chỗ.

**Điểm dễ nhầm:** ngủ cố định 100 ms sau mỗi lần đọc chỉ tạo giới hạn gần 10 lần đọc/giây. Nó không biết downstream đang rảnh hay bận. Khi dữ liệu lớn hơn hoặc bước join/aggregate trở nên chậm, rate limit cố định không tự tạo ra backpressure.

## 4. Hình dạng một pipeline có áp lực ngược

```mermaid
flowchart LR
    S["Nguồn: file, DB, API, broker"] -->|"Chỉ đọc khi có slot"| R["Reader"]
    R -->|"Đưa dữ liệu vào"| Q["Hàng đợi hữu hạn"]
    Q --> W["Normalize / Filter / Join / Aggregate"]
    W --> O["Sink"]
    W -->|"Hoàn tất, trả slot"| P["Ngân sách in-flight"]
    P -->|"Cho phép đọc bản ghi mới"| R
```

Khi downstream chậm, các slot in-flight hết dần. Reader phải chờ, qua đó việc lấy thêm dữ liệu từ nguồn cũng chậm lại. Tùy nguồn, "chờ" có thể là không gọi `readLine` tiếp, không request trang API kế tiếp, không fetch thêm record từ cursor, tạm dừng nhận message hoặc giảm demand đối với publisher.

Trong thực tế cần phân biệt hai vùng bộ nhớ:

1. **Đã lấy từ nguồn nhưng chưa hoàn tất**: dữ liệu đang trong queue, worker, request hoặc bộ nhớ giải mã.
2. **Chưa lấy từ nguồn**: dữ liệu nằm ở file/DB/broker/dịch vụ nguồn, nơi có khả năng lưu giữ và cho đọc tiếp theo cơ chế riêng.

Muốn giới hạn bộ nhớ chính xác, phải tính cả vùng thứ nhất, kể cả các buffer do thư viện tạo ra. Một queue giới hạn 100 phần tử **không đủ** nếu thư viện đọc trước 100.000 phần tử vào bộ đệm riêng trước khi đưa vào queue.

### Pull, push và tín hiệu demand

| Kiểu cung cấp dữ liệu | Nơi thường kiểm soát nhịp đọc | Cách truyền tín hiệu ngược |
| --- | --- | --- |
| **Pull**: consumer yêu cầu phần tử tiếp theo | Consumer hoặc reader điều khiển vòng lặp | Chỉ gọi `next()`/`read()`/`fetch()` khi còn năng lực |
| **Push có hỗ trợ backpressure** | Publisher/subscription | Consumer yêu cầu thêm một số phần tử cụ thể (`request(n)`, credit) |
| **Push không hỗ trợ dừng nguồn** | Bộ tiếp nhận cục bộ | Dùng queue hữu hạn và chính sách overflow; muốn bảo đảm không mất dữ liệu cần nguồn/broker lưu giữ hoặc giao thức flow control phù hợp |

Trong Java, `java.util.concurrent.Flow` biểu diễn mô hình subscription với demand: subscriber gọi `Subscription.request(n)` để yêu cầu thêm tối đa `n` phần tử (tuân theo hợp đồng publisher). Gọi `request(Long.MAX_VALUE)` về bản chất báo demand rất lớn; nếu downstream chưa có khả năng xử lý tương ứng thì không đạt mục tiêu hãm nguồn.

## 5. Ví dụ Java 17: chỉ đọc khi còn slot xử lý

Ví dụ tự chứa dưới đây giả lập một reader đọc 30 bản ghi và một worker xử lý chậm. `Semaphore` giữ ngân sách tối đa **5 bản ghi chưa hoàn tất**; `ArrayBlockingQueue` giữ tối đa 5 bản ghi chờ. Reader phải `acquire()` **trước khi đọc** bản ghi tiếp theo; worker chỉ `release()` sau khi xử lý xong.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BackpressureReadDemo {
    record Row(int id, String payload) {}

    private static final int MAX_IN_FLIGHT = 5;
    private static final Row END = new Row(-1, "__END__");

    static Row readNext(int id) {
        // Thực tế có thể là cursor.next(), file read hoặc lần fetch tiếp.
        return new Row(id, "record-" + id);
    }

    static void process(Row row) throws InterruptedException {
        // Đại diện cho normalize, join, aggregate hoặc ghi sink.
        Thread.sleep(150);
        System.out.println("Processed " + row.id());
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Row> queue = new ArrayBlockingQueue<>(MAX_IN_FLIGHT);
        Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> reader = pool.submit(() -> {
                try {
                    for (int id = 1; id <= 30; id++) {
                        slots.acquire(); // Đợi downstream trả chỗ.
                        boolean enqueued = false;
                        try {
                            Row row = readNext(id);
                            queue.put(row); // Cũng chờ nếu queue đã đầy.
                            enqueued = true;
                        } finally {
                            // Không làm rò slot nếu đọc hoặc enqueue thất bại.
                            if (!enqueued) slots.release();
                        }
                    }
                    queue.put(END); // Một tín hiệu kết thúc cho một worker.
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Reader interrupted", e);
                }
            });

            Future<?> worker = pool.submit(() -> {
                try {
                    while (true) {
                        Row row = queue.take();
                        if (row == END) break;
                        try {
                            process(row);
                        } finally {
                            slots.release(); // Chỉ trả sau khi xử lý xong.
                        }
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Worker interrupted", e);
                }
            });

            reader.get(20, TimeUnit.SECONDS);
            worker.get(20, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow(); // Ngắt nếu task lỗi hoặc quá thời gian.
        }
    }
}
```

**Diễn biến khi chạy:**

1. Reader lấy 5 slot rồi tạo tối đa 5 bản ghi chưa hoàn tất.
2. Khi không còn slot, reader dừng ở `slots.acquire()`; lúc này không gọi `readNext` thêm.
3. Worker lấy bản ghi, xử lý xong mới trả slot. Reader có thể tiếp tục đọc đúng lượng công việc vừa được giải phóng.
4. Danh sách kết quả không tích lũy vô hạn trong bộ nhớ; tốc độ đọc tự bị giới hạn bởi tốc độ xử lý và `MAX_IN_FLIGHT`.

Đoạn mã tập trung vào **happy path** của một producer và một consumer. `END` là tín hiệu hoàn tất riêng cho ví dụ, không phải thiết kế phù hợp cho tất cả hệ thống. Khi triển khai thật cần xử lý hủy, thông báo lỗi của worker cho reader, shutdown có kiểm soát, retry, offset/transaction và cách dừng nguồn khi consumer chết; giới hạn 20 giây chỉ để ví dụ không treo vô thời hạn.

**Vì sao cần cả semaphore và queue?** Với chỉ `queue.put()`, reader có thể đã tạo xong một bản ghi rồi mới bị chặn khi queue đầy. Khi đặt `slots.acquire()` trước `readNext()` và trả slot sau `process()`, ta giới hạn cả các bản ghi nằm trong queue **và** đang xử lý. Với nguồn thật, hàm đọc và thư viện nguồn cũng phải tránh prefetch không kiểm soát.

## 6. Khi queue đầy, nên làm gì?

| Chiến lược | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Chờ/block** (`put`, `acquire`) | Đọc file, cursor, nguồn hỗ trợ đợi hoặc đọc lại | Phải có cơ chế hủy, timeout và tránh deadlock |
| **Pause/resume nguồn** | Message broker, subscription hoặc nguồn có flow control | Phải tiếp tục đáp ứng yêu cầu heartbeat, lease hoặc polling theo hợp đồng nguồn |
| **Từ chối/đáp lỗi rõ ràng** | HTTP ingress có khả năng yêu cầu bên gửi thử lại | Trả mã/phản hồi đúng hợp đồng, có retry/backoff hợp lý |
| **Bỏ/ghép mẫu dữ liệu** | Telemetry, preview, dữ liệu cho phép mất hoặc rút gọn | Không dùng khi đơn hàng, giao dịch hay sự kiện bắt buộc xử lý đủ |
| **Ghi đệm bền vững** | Nguồn không thể tạm dừng nhưng phải giữ dữ liệu | Cần giới hạn lưu trữ, theo dõi dung lượng, khả năng replay và chính sách đầy ổ đĩa |
| **Mở rộng worker/partition** | Downstream có thể chạy song song và nút thắt có thể mở rộng | DB/sink, quota, thứ tự và skew theo khóa vẫn có thể là điểm nghẽn |

Không có chiến lược an toàn cho mọi hệ thống. Với dữ liệu tài chính, ưu tiên bảo toàn dữ liệu và xử lý lại có kiểm soát. Với luồng biểu đồ thời gian thực có thể cho phép bỏ bớt điểm đo, nhưng chính sách đó phải được công bố rõ.

`BlockingQueue.offer(item, timeout, unit)` là lựa chọn khi không thể chờ mãi. Nếu `offer` trả `false`, ứng dụng phải quyết định **bảo lưu, retry, báo lỗi hoặc từ chối**; không được bỏ qua `false` và coi như xử lý thành công.

## 7. Kiểm soát tốc độ đọc ở những nguồn thường gặp

### 7.1. File và dữ liệu batch

Đối với file lớn, cách làm đơn giản là **đọc từng dòng hoặc từng chunk** rồi chuyển qua downstream có giới hạn. Không nên `Files.readAllLines` với file rất lớn nếu chỉ cần xử lý tuần tự.

```java
try (var lines = java.nio.file.Files.lines(path)) {
    lines.map(String::strip)
         .filter(s -> !s.isEmpty())
         .forEach(this::processSynchronously);
}
```

`Files.lines` cho phép xử lý tuần tự theo nhu cầu của Stream, còn `forEach` đồng bộ khiến nguồn không tiếp tục thực hiện phần tử kế tiếp cho đến khi `processSynchronously` trả về. Cần đóng Stream bằng try-with-resources để giải phóng tài nguyên file. Ví dụ giả định `path` và `processSynchronously` được khai báo trong ngữ cảnh sử dụng.

Nếu tách bước đọc và xử lý thành các luồng riêng, hãy thêm queue hữu hạn hoặc ngân sách in-flight như ví dụ trước. Trong batch, một chunk có thể được đánh số và ghi checkpoint sau khi toàn bộ chunk hoàn thành; tránh ghi nhận tiến độ chỉ vì đã đọc vào RAM.

### 7.2. JDBC và đọc theo trang

Đối với database, hãy giới hạn số hàng mỗi đợt bằng phân trang hoặc cursor/fetch-size, đồng thời **không tải trang tiếp theo** cho đến khi downstream có đủ chỗ. Ví dụ về trình tự:

```text
Xin ngân sách cho tối đa N hàng
  -> lấy page/cursor batch
  -> biến đổi và ghi sink
  -> xác nhận xử lý thành công
  -> giải phóng ngân sách
  -> lấy batch tiếp theo
```

`Statement.setFetchSize(...)` chỉ là gợi ý cho driver; cơ chế thực tế khác nhau tùy JDBC driver, chế độ cursor, transaction và database. Do đó phải đo lượng RAM, network và hành vi fetch thật thay vì mặc định fetch-size luôn đảm bảo streaming. Với dữ liệu thay đổi liên tục, phân trang theo offset có thể bị bỏ lặp bản ghi; nên cân nhắc khóa sắp xếp ổn định, keyset pagination hoặc snapshot/transaction phù hợp.

### 7.3. Đọc HTTP API

Ở HTTP API, thường phải áp dụng đồng thời:

- **Giới hạn request/giây** theo quota nhà cung cấp.
- **Giới hạn request đang chạy** bằng semaphore hoặc pool có số worker hữu hạn.
- **Giới hạn số trang đã nhận nhưng chưa xử lý**; chỉ gửi request trang tiếp khi pipeline còn slot.
- **Retry có backoff và jitter** với lỗi tạm thời; tôn trọng `Retry-After` nếu có.

Nếu nhận HTTP 429, việc liên tục retry ngay tức thì làm tình hình xấu hơn. Nếu downstream đã nghẽn, tăng request timeout hoặc tăng số kết nối không giải quyết được nút thắt. Tránh mở luồng mới không giới hạn cho mỗi trang trả về.

### 7.4. Message broker và streaming

Trong streaming, broker thường lưu giữ dữ liệu chưa tiêu thụ, cho phép consumer giảm nhịp nhận. Với hệ thống kiểu Kafka, có thể giới hạn lượng record trả về trong một `poll`, chủ động `pause` các partition đang quá tải và `resume` khi còn ngân sách. Tuy nhiên **pause không đồng nghĩa ngừng mọi hoạt động của consumer**: các yêu cầu poll/heartbeat, thời gian lease và quy tắc rebalance vẫn cần được đáp ứng theo thư viện cụ thể.

Đặc biệt, **offset đã đọc không đồng nghĩa offset đã xử lý thành công**. Chỉ commit hoặc xác nhận dữ liệu tại thời điểm đáp ứng hợp đồng đảm bảo xử lý của hệ thống; nếu commit trước khi sink hoàn tất, lỗi có thể gây mất kết quả. Nếu retry sau lỗi, phải xét khả năng xử lý trùng và tính idempotent của sink. Cần phân biệt cam kết *at-most-once*, *at-least-once* và cơ chế xử lý đúng một lần khi framework và sink hỗ trợ.

Với pipeline xử lý theo **event time**, việc reader chậm làm tăng end-to-end lag nhưng không tự thay đổi timestamp của event. Cửa sổ, watermark, dữ liệu đến trễ và chính sách cập nhật kết quả vẫn phải được thiết kế riêng. Khi xử lý phân tán, cần quan sát backlog theo từng partition/key vì skew có thể khiến một partition quá tải dù mức trung bình toàn hệ thống còn thấp.

## 8. Java Stream API: khi nào có, khi nào không có backpressure?

Java Stream API mô tả chuỗi thao tác trên dữ liệu; một pipeline Stream tuần tự với terminal operation đồng bộ thường tiến từng phần tử theo nhu cầu của các bước sau. Tuy nhiên **Stream API không cung cấp giao thức demand cho hệ thống push bất đồng bộ**.

```java
List<Result> results = input.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .map(this::transform)
    .toList();
```

Mã trên phù hợp khi `input` vừa kích thước bộ nhớ và kết quả có thể lưu thành `List`. Nếu `input` là hàng triệu bản ghi, `toList()` vẫn thu thập tất cả kết quả vào bộ nhớ; bản thân cấu trúc lazy của Stream ở các bước trung gian **không** giới hạn bộ nhớ của terminal operation.

Khi xử lý tập lớn và có sink tương ứng, cân nhắc:

```java
try (var lines = java.nio.file.Files.lines(path)) {
    lines.map(this::parse)
         .map(this::normalize)
         .filter(this::isValid)
         .forEach(this::writeToSinkSynchronously);
}
```

Giả định `parse`, `normalize`, `isValid` và `writeToSinkSynchronously` là các phương thức đồng bộ được khai báo sẵn, không tích lũy dữ liệu bên trong. Nếu sink ghi bất đồng bộ và `writeToSinkSynchronously` thực chất chỉ enqueue không giới hạn, thì vòng lặp trông đồng bộ vẫn có thể tạo backlog vô hạn.

**Cẩn trọng với `parallelStream()`:** nó tăng mức song song CPU theo cơ chế của Stream nhưng không phải bộ điều tiết I/O, số request API hoặc số record in-flight. Không nên dùng `parallelStream().forEach` để tự đẩy việc vào một executor/queue vô hạn. Với nguồn ngoài và sink chậm, dùng executor giới hạn số worker và hàng đợi hữu hạn, hoặc thư viện reactive có hỗ trợ demand và lifecycle rõ ràng.

## 9. Thiết kế demand trong Java Flow hoặc reactive pipeline

Khi dùng `Flow.Publisher` / `Flow.Subscriber` hoặc một reactive library tuân thủ backpressure, subscriber yêu cầu thêm dữ liệu tùy khả năng xử lý:

```text
Subscriber đăng ký:
    request(1)

Khi nhận phần tử:
    xử lý (hoặc chờ xử lý bất đồng bộ hoàn tất)
    xác nhận trạng thái liên quan, nếu có
    request(1) tiếp

Khi lỗi:
    hủy subscription hoặc chuyển trạng thái lỗi theo hợp đồng
```

Mẫu này minh họa demand theo từng đơn vị, dễ lập luận về giới hạn in-flight. Trong hệ thống thực có thể request theo lô để giảm overhead và cải thiện throughput, ví dụ yêu cầu thêm khi số phần tử đã xử lý làm vùng đệm giảm dưới ngưỡng thấp.

Những điểm phải chú ý:

- `request(n)` biểu thị số phần tử yêu cầu thêm theo hợp đồng publisher, **không** tự bảo đảm phần tử được persist hoặc xử lý thành công.
- Khi `onNext` chuyển việc sang executor bất đồng bộ, không được coi là hoàn tất ngay sau khi submit; demand tiếp theo phải cân đối với số việc **đã hoàn tất** hoặc ngân sách in-flight còn lại.
- Subscription cần được hủy khi không thể tiếp tục và bộ xử lý phải có cơ chế giải phóng tài nguyên.
- Các operator buffering/prefetch có thể giữ nhiều phần tử hơn mức demand trực tiếp ở một chỗ; phải xem chính sách buffer của toàn pipeline.

## 10. Tính toán năng lực và kích thước buffer

Không có một kích thước queue đúng cho mọi hệ thống. Hãy dựa trên khối lượng công việc, giới hạn RAM, độ trễ chấp nhận được và mức biến động downstream.

### 10.1. Số worker xử lý

Nếu mỗi worker xử lý **tuần tự** trung bình 50 bản ghi/giây và công việc có thể chia đều, 4 worker có thông lượng lý tưởng khoảng 200 bản ghi/giây. Nếu giới hạn ở DB/sink chỉ 120 bản ghi/giây, tăng worker lên 8 không giúp đạt 400 bản ghi/giây; còn có thể tăng contention và timeout.

Tốc độ hoàn tất thực tế cần đo ở **đầu ra thành công**, không tính các bản ghi mới đưa vào queue.

### 10.2. Kích thước queue

Queue đủ lớn có thể hấp thụ burst ngắn, nhưng không chữa được chênh lệch thông lượng kéo dài. Nếu nguồn vượt downstream 300 bản ghi/giây trong 2 giây, backlog phát sinh khoảng 600 bản ghi; một queue cỡ 600 chỗ có thể chứa đợt tăng này **nếu đủ bộ nhớ và không có backlog ban đầu**. Nếu quá tải kéo dài mãi, mọi queue hữu hạn đều sẽ đầy.

Vì record có kích thước khác nhau, giới hạn **số lượng phần tử** không phải lúc nào cũng là giới hạn bộ nhớ. Với payload rất lớn, cân nhắc ngân sách theo byte hoặc chia theo kích thước record.

### 10.3. Độ trễ

Độ trễ của một sự kiện bao gồm thời gian chờ trong queue, thời gian xử lý và thời gian downstream/sink hoàn tất. Queue lớn có thể che giấu nghẽn trong thời gian ngắn nhưng làm tăng thời gian chờ. Khi cần SLO về độ trễ, ưu tiên các cơ chế phản hồi tải sớm thay vì chỉ tăng `queueCapacity`.

## 11. Quan sát để điều khiển tốc độ đọc

Các metric tối thiểu cần theo dõi:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Tốc độ nguồn đọc (records/s, bytes/s) | Lượng dữ liệu thực đưa vào pipeline | Tăng nhưng tốc độ hoàn tất không tăng |
| Tốc độ hoàn tất thành công | Năng lực downstream thực tế | Giảm kéo dài dù đầu vào vẫn lớn |
| Queue depth và mức sử dụng capacity | Backlog đang ở đâu | Gần đầy liên tục |
| In-flight, worker busy, thời gian chờ slot | Downstream có phát tín hiệu hãm được không | Reader chờ slot lâu, worker luôn bận |
| End-to-end latency (p50, p95, p99) | Thời gian hoàn tất từ lúc nhận | Đuôi latency tăng mạnh |
| Source lag, event-time lag | Khoảng cách với tiến độ của nguồn | Lag tăng dù queue cục bộ đã bị giới hạn |
| Số lỗi, retry, 429, timeout, reject | Tải thực đang vượt hợp đồng nguồn/sink | Nhiều retry gây vòng lặp khuếch đại tải |
| Heap, GC pause, kích thước payload | Chi phí bộ nhớ | GC tăng hoặc OOM dù queue count còn thấp |

**Đọc đồ thị đúng cách:** queue depth gần 0 không luôn có nghĩa pipeline khỏe; reader có thể đang lỗi hoặc không có dữ liệu. Ngược lại, queue luôn đầy cho biết downstream đang là nút thắt **hoặc** cơ chế đọc/giới hạn đầu vào chưa phù hợp. Xem đồng thời throughput, latency, lag và lỗi để kết luận.

Khi muốn điều chỉnh tự động, có thể dùng cơ chế tăng/giảm số worker hoặc ngân sách in-flight theo các metric. Cần đặt ngưỡng trên/dưới, khoảng thời gian quan sát và độ trễ hồi phục để tránh dao động liên tục khi tải thay đổi.

## 12. Xử lý lỗi và đảm bảo kết quả trong pipeline có backpressure

Backpressure giải quyết **tốc độ**, không tự giải quyết **tính đúng đắn**. Một thiết kế hoàn chỉnh cần phân biệt ít nhất bốn trạng thái:

```text
Chưa đọc -> Đã đọc -> Đang xử lý -> Hoàn tất tại sink
                       \-> Lỗi -> Retry / Dead-letter / Dừng nguồn
```

Những quyết định phải được ghi rõ trong hợp đồng:

1. **Khi worker lỗi:** nguồn ngừng đọc thêm ra sao, các slot đang giữ được giải phóng thế nào, dữ liệu đang chờ sẽ xử lý lại từ đâu?
2. **Khi hủy pipeline:** đánh thức reader đang `put`/`acquire` bằng interrupt/cancel hoặc cơ chế đóng; không để luồng chờ vĩnh viễn.
3. **Khi retry:** mỗi lần thử lại có dùng cùng ngân sách in-flight không, có giới hạn số lần thử và backoff không? Retry vô hạn không được phép làm vô hạn backlog.
4. **Khi ghi sink:** chỉ xác nhận hoàn tất/commit offset khi thỏa điều kiện ghi thành công của nghiệp vụ. Cần idempotency key hoặc giao dịch phù hợp nếu có thể xử lý lại.
5. **Khi nhiều worker:** xác định có cần giữ thứ tự theo khóa, theo partition hay toàn cục; không giả định nhiều worker bảo toàn thứ tự hoàn tất.
6. **Khi restart:** checkpoint phải đủ để xác định bản ghi nào cần phát lại và bản ghi nào đã được xác nhận.

Với mô hình phân tán, việc pause ở một node có thể chuyển áp lực sang broker hoặc node upstream. Cần xác nhận tầng nhận tải đó **cũng có giới hạn và chính sách lưu giữ**; nếu chỉ đẩy backlog lên tầng khác thì giới hạn bộ nhớ cục bộ chưa đủ để khẳng định toàn hệ thống ổn định.

## 13. Tình huống thiết kế: đọc giao dịch, join và tổng hợp theo cửa sổ

Xét hệ thống đọc giao dịch từ message broker, chuẩn hóa `customerId`, join với dữ liệu khách hàng, tổng hợp doanh số theo cửa sổ thời gian 5 phút và ghi kết quả ra DB.

Giả sử nguồn có thể cấp 1.200 event/giây nhưng bước join với DB và ghi sink chỉ hoàn tất khoảng 500 event/giây lúc tải cao. Thiết kế hợp lý có thể gồm:

```mermaid
flowchart TB
    B["Broker giữ sự kiện chưa tiêu thụ"] --> R["Reader theo partition"]
    R -->|"Có demand / slot"| Q["Queue hữu hạn"]
    Q --> N["Chuẩn hóa, lọc"]
    N --> J["Join + Window Aggregate"]
    J --> DB["DB sink"]
    DB -->|"Xác nhận hoàn tất"| ACK["Commit/checkpoint theo hợp đồng"]
    J -->|"Trả slot sau khi hoàn tất"| R
    Q -.->|"Gần đầy: pause partition"| B
    Q -.->|"Hạ ngưỡng: resume"| R
```

Kịch bản cần đánh giá:

- **Tải ổn định:** reader theo năng lực của worker, queue dao động ở mức thấp hoặc trung bình, lag không tăng kéo dài.
- **DB chậm 30 giây:** queue và in-flight đạt giới hạn, reader giảm/pause, dữ liệu còn lại được giữ ở broker theo chính sách lưu giữ của broker.
- **DB phục hồi:** reader resume có kiểm soát; tránh đồng thời tăng tất cả worker làm DB nghẽn lại.
- **Một partition nhiều dữ liệu hơn:** phân tích lag theo partition/key thay vì chỉ nhìn trung bình; vẫn đảm bảo thứ tự theo key nếu nghiệp vụ yêu cầu.
- **Worker chết trước commit:** bản ghi chưa xác nhận có thể được đọc lại; aggregate/sink cần tránh nhân đôi kết quả hoặc phải có cơ chế cập nhật idempotent.

Không có một ngưỡng pause/resume cố định cho mọi hệ thống. Có thể bắt đầu với queue capacity dựa trên ngân sách RAM và SLO, thiết lập ngưỡng pause cao hơn ngưỡng resume, rồi điều chỉnh bằng quan sát tải thật.

## 14. Bài tập thực hành

**Bài 1 — Giới hạn đọc:** sửa `BackpressureReadDemo` để có 3 worker nhưng vẫn giữ tổng in-flight tối đa 12. Đảm bảo có tín hiệu kết thúc phù hợp cho cả 3 worker và mỗi bản ghi chỉ được xử lý một lần trong lần chạy thành công. Thử mô phỏng xử lý 50 ms, 200 ms và 1 giây, quan sát mức chờ của reader.

**Bài 2 — Tăng tải:** một API cho tối đa 100 request/giây. Mỗi request trả 20 bản ghi; downstream chỉ xử lý được 1.000 bản ghi/giây. Thiết kế giới hạn request/giây **và** cơ chế ngăn các trang trả về làm đầy RAM. Giải thích vì sao chỉ đặt rate limit 100 request/giây chưa đủ.

**Bài 3 — Độ tin cậy:** với một consumer kiểu Kafka, mô tả trình tự `poll → enqueue → process → sink → commit` và phản ứng khi worker lỗi ở từng đoạn. Giải thích tại sao không thể coi offset đã enqueue là hoàn tất, đồng thời cho biết cách tránh duplicate ở sink.

**Bài 4 — Đo kiểm:** đo các metric: queue depth, in-flight, read rate, completion rate, p95 latency, retry count, source lag. Cố tình làm chậm sink trong 10 giây và trả lời: có buffer nào tăng vô hạn không, reader có dừng được không, throughput có phục hồi sau sự cố không?

### Tiêu chí tự đánh giá

- Mọi buffer giữa các công đoạn đều có giới hạn hoặc chính sách tràn rõ ràng.
- Reader không tiếp tục lấy dữ liệu ngoài ngân sách in-flight đã định.
- Tốc độ đọc tăng/giảm theo năng lực downstream, đồng thời tôn trọng quota của nguồn.
- Chính sách pause, cancel, retry, commit/checkpoint và duplicate được mô tả chính xác.
- Các metric giúp phân biệt nguồn ít dữ liệu, downstream nghẽn và pipeline lỗi.
- Không có khẳng định sai rằng `Stream.toList`, `parallelStream` hoặc queue hữu hạn **tự động** bảo đảm toàn pipeline có backpressure.

## Kết luận

Trong `DATA_PROCESSING`, điều tiết tốc độ đọc là một phần của **hợp đồng giữa các công đoạn**. Đọc nhanh chỉ có ích khi pipeline phía sau xử lý kịp và sink ghi hoàn tất. Hãy đặt giới hạn in-flight và queue hữu hạn, ưu tiên phát tín hiệu demand tới nguồn, lựa chọn chính sách tràn phù hợp với yêu cầu dữ liệu, sau đó kiểm chứng bằng throughput, latency, lag và số lỗi. Với batch, streaming hay xử lý phân tán, nguyên tắc giống nhau: **nguồn chỉ tạo thêm công việc tương ứng với năng lực mà toàn tuyến xử lý thực sự có thể tiếp nhận**.
