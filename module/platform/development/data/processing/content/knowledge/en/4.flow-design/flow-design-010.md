# Chọn xử lý đồng bộ hoặc bất đồng bộ theo yêu cầu

Một pipeline có thể nhận cùng loại dữ liệu và thực hiện cùng các bước **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**, nhưng cách tổ chức thực thi sẽ thay đổi đáng kể khi hệ thống cần trả kết quả ngay cho người gọi, xử lý hàng triệu bản ghi theo lô, hay liên tục nhận sự kiện từ hàng đợi. Quyết định **đồng bộ (synchronous)** hay **bất đồng bộ (asynchronous)** ảnh hưởng trực tiếp đến độ trễ, thông lượng, lượng tài nguyên, thứ tự thực thi, cách xử lý lỗi và khả năng phục hồi.

Bài học thuộc chương **Thiết kế luồng** của module **DATA_PROCESSING**. Người học sử dụng Java Collections và Stream API để xử lý dữ liệu, đồng thời cần nhận biết khi nào nên tổ chức pipeline theo batch, streaming hoặc xử lý phân tán; cách quản lý trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt xử lý đồng bộ, bất đồng bộ, song song, blocking và non-blocking.
2. Chọn mô hình thực thi từ hợp đồng đầu ra, SLA độ trễ, đặc điểm công việc và mức độ phụ thuộc giữa các bước.
3. Giải thích tác động của hàng đợi, giới hạn số tác vụ đồng thời, backpressure, thứ tự và trạng thái theo khóa.
4. Dùng Java 17+ để thực hiện một bước xử lý tuần tự và một bước gửi việc bất đồng bộ có giới hạn tải.
5. Thiết kế cách phản hồi, thử lại, chống xử lý trùng, quan sát và kiểm chứng kết quả của luồng bất đồng bộ.

## 2. Hiểu đúng hai mô hình

**Xử lý đồng bộ**: lời gọi đi theo một luồng điều khiển mà bên gọi chờ thao tác hoàn tất (hoặc thất bại) để biết kết quả và tiếp tục công việc phụ thuộc vào nó. Ví dụ API nhận một yêu cầu tính giá, xác thực dữ liệu rồi trả ngay giá cuối cùng cho người dùng.

**Xử lý bất đồng bộ**: bên gọi khởi tạo công việc, nhận một đối tượng đại diện cho kết quả trong tương lai hoặc xác nhận rằng công việc đã được tiếp nhận; kết quả được xử lý về sau bằng callback, future, sự kiện hoặc một tác vụ tiêu thụ từ hàng đợi. Ví dụ API ghi nhận yêu cầu xuất báo cáo, trả mã `jobId` rồi worker tạo báo cáo sau.

Một thao tác bất đồng bộ có thể **vẫn dùng thread để thực hiện I/O blocking**; bản thân bất đồng bộ không đảm bảo non-blocking ở toàn bộ đường đi. Ngược lại, xử lý đồng bộ vẫn có thể gọi thư viện I/O non-blocking rồi chờ kết quả ở ranh giới cần đáp ứng yêu cầu.

| Khái niệm | Trả lời câu hỏi | Minh họa |
|---|---|---|
| Đồng bộ / bất đồng bộ | Bên gọi phải chờ kết quả ngay hay có thể nhận sau? | `result = process(e)` / `Future<Result>` |
| Blocking / non-blocking | Thread phải đứng chờ tài nguyên hay có thể tiếp tục việc khác? | `HttpClient.send()` / `sendAsync()` |
| Tuần tự / song song | Có bao nhiêu công việc thực thi cùng lúc? | Một worker / nhiều worker |
| Batch / streaming | Dữ liệu được xử lý theo tập hữu hạn hay liên tục theo thời gian? | Tệp cuối ngày / sự kiện liên tục |
| Cục bộ / phân tán | Công việc chạy trên một tiến trình hay nhiều nút? | Java Collections / hệ thống phân tán |

**Điểm cốt lõi:** đây là các trục thiết kế khác nhau. Một batch có thể chạy bất đồng bộ sau khi người dùng yêu cầu; một hệ thống streaming có thể chạy logic chuẩn hóa **đồng bộ bên trong từng worker**; `parallelStream()` là cơ chế xử lý song song trong Java, không tự tạo một hệ thống streaming phân tán, hàng đợi bền vững hay hợp đồng trả kết quả bất đồng bộ cho khách hàng.

### 2.1. Luồng đồng bộ

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant P as Pipeline
    participant D as Dịch vụ tra cứu
    C->>P: process(event)
    P->>P: Validate và normalize
    P->>D: Tra cứu dữ liệu
    D-->>P: Thông tin bổ sung
    P->>P: Transform và aggregate
    P-->>C: Kết quả hoặc lỗi
```

Bên gọi nhận kết quả ngay trong lời gọi, nhưng tổng độ trễ thường gồm **độ trễ của toàn bộ các bước trên đường chờ**. Nếu một dịch vụ phụ trợ chậm, thời gian phản hồi cũng bị kéo dài; nếu lỗi không được xử lý, lỗi truyền về bên gọi.

### 2.2. Luồng bất đồng bộ

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant A as API tiếp nhận
    participant Q as Hàng đợi bền vững
    participant W as Worker
    participant S as Kho kết quả
    C->>A: Submit(job)
    A->>Q: Ghi yêu cầu thành công
    Q-->>A: Xác nhận lưu
    A-->>C: 202 Accepted + jobId
    Q-->>W: Giao công việc
    W->>W: Validate, enrich, aggregate
    W->>S: Lưu kết quả hoặc trạng thái lỗi
    W-->>Q: Xác nhận đã xử lý
    C->>S: Truy vấn trạng thái bằng jobId
    S-->>C: DONE / FAILED / PROCESSING
```

Đây là **một kiến trúc khả dĩ** cho yêu cầu chạy lâu, không phải mọi tác vụ bất đồng bộ đều cần broker. Với công việc ngắn trong một tiến trình, `CompletableFuture` hoặc `ExecutorService` có thể đủ. Với yêu cầu phải sống sót khi tiến trình bị dừng, hàng đợi hoặc kho công việc **bền vững** phù hợp hơn. Trả `202 Accepted` chỉ hợp lý khi yêu cầu **đã được tiếp nhận theo hợp đồng**; nếu báo thành công trước khi lưu và tiến trình chết, công việc có thể biến mất.

## 3. Bắt đầu bằng yêu cầu nghiệp vụ

Không có mô hình luôn tốt hơn mô hình còn lại. Trước khi chọn, hãy trả lời:

1. **Người gọi cần gì ngay?** Kết quả hoàn chỉnh để quyết định bước kế tiếp, hay chỉ cần một mã xác nhận để theo dõi?
2. **Giới hạn thời gian là bao nhiêu?** Ví dụ API có ngân sách phản hồi p95 dưới 300 ms, trong khi tạo báo cáo có thể mất vài phút.
3. **Các bước có thực sự độc lập không?** Một phép `join` phải có dữ liệu hai phía; bước tính thuế cần tổng tiền đã tính; không nên chạy độc lập nếu dữ liệu chưa sẵn.
4. **Tác vụ chủ yếu chờ I/O hay dùng CPU?** Chờ HTTP/DB thường được hưởng lợi từ tổ chức I/O bất đồng bộ có giới hạn; xử lý CPU cần giới hạn theo số lõi và chi phí bộ nhớ.
5. **Có yêu cầu thứ tự, trạng thái hoặc giao dịch không?** Các sự kiện cùng `accountId` đôi khi phải giữ thứ tự, trong khi việc chuẩn hóa các bản ghi độc lập có thể thực thi đồng thời.
6. **Dữ liệu và công việc có thể mất không?** Nếu không, cần cơ chế lưu bền vững, xác nhận hoàn tất, chống trùng, thử lại và khôi phục.
7. **Tải đến có biến động không?** Khi lượng đầu vào đột ngột vượt khả năng xử lý, hệ thống cần hàng đợi có giới hạn, điều tiết hoặc cơ chế từ chối có kiểm soát.

### Bảng chọn nhanh

| Yêu cầu | Lựa chọn thường phù hợp | Lý do và điều cần kiểm tra |
|---|---|---|
| Kiểm tra định dạng, tính toán nhẹ trước khi trả API | Đồng bộ | Kết quả cần ngay, chi phí nhỏ, lỗi trả rõ ràng |
| Tra cứu dữ liệu bắt buộc để hoàn thành phản hồi và I/O nhanh | Đồng bộ ở biên API; có thể dùng I/O async bên trong | Dù nội bộ dùng future, API vẫn phải chờ dữ liệu cuối |
| Xuất báo cáo hàng triệu bản ghi mất vài phút | Bất đồng bộ theo `jobId` | Không giữ kết nối HTTP trong toàn bộ thời gian chạy |
| Ghi nhận sự kiện và xử lý phân tích sau | Bất đồng bộ qua hàng đợi bền vững | Tách nhịp nhận dữ liệu khỏi nhịp xử lý |
| Tổng hợp CPU-bound trên một batch độc lập | Đồng bộ hoặc chia việc song song có giới hạn | Song song tùy CPU/RAM; không nhất thiết là async ở giao diện ngoài |
| Enrichment HTTP trên nhiều bản ghi độc lập | Bất đồng bộ có giới hạn concurrency | Chồng thời gian chờ I/O, phải bảo vệ dịch vụ đích |
| Cập nhật số dư cần giao dịch và kết quả xác nhận chắc chắn | Ranh giới đồng bộ/transaction rõ ràng | Tránh trả “đã ghi nhận thành công” khi trạng thái quan trọng chưa commit |
| Dòng sự kiện cần aggregate theo cửa sổ và khóa | Nhận/điều phối bất đồng bộ, quản lý trạng thái theo khóa | Cần quy tắc thứ tự, event time, watermark và xử lý sự kiện trễ |

Một pipeline hoàn chỉnh thường **kết hợp** hai mô hình: chuẩn hóa và kiểm tra nhanh ngay khi nhận dữ liệu; gửi công việc enrichment hoặc thống kê nặng sang worker; worker thực hiện từng bước phụ thuộc theo thứ tự; cuối cùng ghi kết quả bền vững và thông báo trạng thái.

## 4. Đánh đổi về độ trễ, thông lượng và tài nguyên

**Latency** là thời gian từ khi nhận một yêu cầu đến khi có kết quả mà bên sử dụng cần. **Throughput** là số bản ghi/yêu cầu hoàn thành mỗi giây. Bất đồng bộ có thể tăng throughput khi che giấu thời gian chờ I/O, nhưng không mặc nhiên giảm **thời gian hoàn thành của một bản ghi**: bản ghi ấy vẫn phải chờ các bước bắt buộc và có thể chờ thêm trong hàng đợi.

Giả sử mỗi lần gọi dịch vụ enrichment mất trung bình 200 ms và yêu cầu đến với tốc độ 100 bản ghi/giây:

- Nếu xử lý từng yêu cầu nối tiếp, một worker lý tưởng chỉ đạt khoảng `1 / 0,2 = 5` yêu cầu/giây. Hàng đợi sẽ tăng khi đầu vào duy trì 100 yêu cầu/giây.
- Nếu các lời gọi độc lập và chủ yếu chờ I/O, cho phép nhiều lời gọi đồng thời có thể cải thiện tốc độ hoàn thành. Để duy trì khoảng 100 yêu cầu/giây với 200 ms thời gian trong hệ thống, **số yêu cầu đang xử lý trung bình** xấp xỉ `100 × 0,2 = 20` theo định luật Little (`L = λ × W`) trong điều kiện ổn định.
- Con số 20 chỉ là **ước lượng tải trung bình**, chưa tính phân bố đuôi của độ trễ, retry, giới hạn dịch vụ ngoài, tài nguyên và độ dài hàng đợi. Không dùng trực tiếp nó như một cấu hình tối ưu tuyệt đối.

Khi tốc độ nhận `λ` vượt tốc độ hoàn thành bền vững `μ` trong thời gian dài, backlog tăng không giới hạn nếu không có cơ chế kiểm soát. Một hàng đợi vô hạn chỉ **dời** điểm nghẽn sang RAM, lưu trữ hoặc độ trễ. Cần xác định giới hạn số yêu cầu đang xử lý, sức chứa hàng đợi, thời gian chờ tối đa và hành vi khi đầy.

**Backpressure** là cơ chế cho bên nhận/chạy chậm báo sức chứa hạn chế về bên phát, khiến bên phát chậm lại, tạm dừng, giảm tải hoặc bị từ chối có kiểm soát. Với hệ thống nguồn không thể chậm lại, có thể dùng hàng đợi bền vững có giới hạn thực tế, ưu tiên, loại bỏ có chủ đích theo hợp đồng hoặc mở rộng năng lực xử lý. Việc quyết định mất dữ liệu có được chấp nhận hay không phải đến từ yêu cầu nghiệp vụ.

### Đo đúng chỉ số

| Chỉ số | Dùng để xác nhận |
|---|---|
| p50, p95, p99 end-to-end latency | Yêu cầu hoàn thành nhanh tới đâu, kể cả thời gian chờ trong queue |
| Thời gian xử lý từng bước | Bước chuẩn hóa, join, enrichment hay sink đang chậm |
| Số in-flight và queue depth | Hệ thống có vượt giới hạn đồng thời hay tích tụ backlog |
| Độ tuổi bản ghi cũ nhất / consumer lag | Công việc đang tụt sau thời gian thực bao lâu |
| Input rate và completion rate | Tải vào có đang vượt tốc độ xử lý ổn định |
| Retry, timeout, dead-letter, duplicate | Mức độ lỗi và chi phí vận hành |
| CPU, heap, GC, kết nối HTTP/DB | Tăng concurrency có đang làm cạn tài nguyên |
| Checkpoint duration và state size | Tác động lên streaming có trạng thái |

## 5. Ví dụ Java: đồng bộ và bất đồng bộ có giới hạn tác vụ

Ví dụ Java 17+ dưới đây xử lý các sự kiện giao dịch độc lập. `enrich()` giả lập một lời gọi I/O **blocking** mất 40 ms bằng `Thread.sleep()`; đồng thời thực hiện chuẩn hóa khóa và gán phân khúc khách hàng. Mục đích là minh họa **cách tổ chức lời gọi**, không đo benchmark hay mô phỏng chính xác giao thức HTTP.

Phiên bản đồng bộ duyệt lần lượt qua từng sự kiện. Phiên bản bất đồng bộ gửi công việc vào một thread pool, giới hạn số **in-flight** để tránh đẩy toàn bộ đầu vào lên hàng đợi, và nhận kết quả theo thứ tự hoàn tất. Do kết quả có thể về lệch thứ tự, ví dụ sắp xếp lại theo số thứ tự trước khi đối chiếu.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SyncAsyncDecisionDemo {
    record Event(int sequence, String customerId, long amount) {}
    record EnrichedEvent(
            int sequence, String customerId, long amount, String segment) {}

    // Giả lập I/O chờ: trong hệ thống thật có thể là HTTP/DB.
    static EnrichedEvent enrich(Event event) {
        try {
            Thread.sleep(40);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Enrichment interrupted", ex);
        }
        String key = event.customerId()
                .strip()
                .toUpperCase(Locale.ROOT);
        String segment = event.amount() >= 1_000 ? "VIP" : "STANDARD";
        return new EnrichedEvent(
                event.sequence(), key, event.amount(), segment);
    }

    // Bên gọi chờ mỗi bản ghi xong rồi mới xử lý bản ghi kế tiếp.
    static List<EnrichedEvent> processSync(List<Event> events) {
        List<EnrichedEvent> result = new ArrayList<>();
        for (Event event : events) {
            result.add(enrich(event));
        }
        return result;
    }

    // Gửi việc vào pool, giới hạn lượng đang chạy/chờ trong pool.
    static List<EnrichedEvent> processAsyncBounded(
            List<Event> events, int workers, int maxInFlight)
            throws InterruptedException, ExecutionException {
        if (workers < 1 || maxInFlight < workers) {
            throw new IllegalArgumentException("Invalid concurrency limits");
        }

        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CompletionService<EnrichedEvent> completed =
                new ExecutorCompletionService<>(pool);
        List<EnrichedEvent> result = new ArrayList<>();
        int inFlight = 0;

        try {
            for (Event event : events) {
                if (inFlight >= maxInFlight) {
                    // Chờ một việc xong rồi mới tiếp tục nhận việc mới.
                    result.add(completed.take().get());
                    inFlight--;
                }
                completed.submit(() -> enrich(event));
                inFlight++;
            }
            while (inFlight > 0) {
                result.add(completed.take().get());
                inFlight--;
            }

            // Sắp xếp lại chỉ nhằm so sánh với phiên bản đồng bộ.
            result.sort(Comparator.comparingInt(EnrichedEvent::sequence));
            return result;
        } finally {
            // Khi hoàn tất hoặc gặp lỗi, không để pool sống mãi.
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Event> events = List.of(
                new Event(1, " a ", 1_200),
                new Event(2, "b", 500),
                new Event(3, "a", 300),
                new Event(4, "c", 2_000),
                new Event(5, " B ", 1_600));

        List<EnrichedEvent> sync = processSync(events);
        List<EnrichedEvent> async =
                processAsyncBounded(events, 3, 4);

        if (!sync.equals(async)) {
            throw new IllegalStateException("Results differ");
        }
        System.out.println("Same results: " + async.size() + " events");
    }
}
```

Khi chạy thành công, chương trình in:

```text
Same results: 5 events
```

**Phân tích đoạn mã:**

- `processSync()` dễ đọc, dễ truyền lỗi và giữ nguyên thứ tự đầu vào, nhưng chờ từng lời gọi `enrich()` hoàn tất.
- `processAsyncBounded()` gửi tối đa `maxInFlight` công việc chưa được thu hồi kết quả. Khi đạt giới hạn, `completed.take().get()` buộc bên gửi chờ một kết quả, tạo **backpressure cục bộ**. Pool chỉ có `workers` thread; các tác vụ bổ sung chờ trong hàng đợi của pool với tổng in-flight đã được giới hạn.
- `CompletionService` trả kết quả theo **thứ tự hoàn thành**, có thể khác thứ tự đầu vào. Sắp xếp theo `sequence` là một lựa chọn cho **batch hữu hạn**; một luồng vô hạn không thể giữ mọi kết quả trong RAM để sắp xếp toàn cục.
- Ví dụ dùng `Executors.newFixedThreadPool` với hàng đợi nội bộ không giới hạn về cấu trúc, nhưng vòng gửi đã giới hạn số tác vụ chưa lấy kết quả. Nếu nhiều nơi khác cùng gửi trực tiếp vào pool hoặc bỏ giới hạn này, vấn đề hàng đợi quá dài xuất hiện trở lại.
- `processAsyncBounded()` vẫn chờ cho **cả batch hoàn thành** trước khi trả `List`, vì vậy đây là **thực thi đồng thời ở bên trong một lời gọi tổng thể đồng bộ**. Muốn giao diện ngoài thực sự bất đồng bộ, cần trả `Future`/`jobId` hoặc tổ chức cơ chế nhận kết quả sau.
- `result` giữ toàn bộ dữ liệu đã xử lý, nên ví dụ vẫn dùng bộ nhớ `O(N)` ở đầu ra. Với tập lớn, nên ghi kết quả theo đợt hoặc phát ra sink có kiểm soát, đồng thời giải quyết yêu cầu thứ tự phù hợp.

Không nên gán `Thread.sleep()` trong ví dụ là “I/O non-blocking”. Nếu thư viện hỗ trợ I/O bất đồng bộ thực sự, chẳng hạn `HttpClient.sendAsync()`, có thể nhận `CompletableFuture` và kết hợp các giai đoạn bằng `thenApply`/`thenCompose`. Vẫn phải đặt giới hạn số request, timeout và cơ chế quản lý lỗi; không tạo hàng triệu future cùng lúc rồi mặc định hệ thống sẽ tự cân bằng.

### 5.1. Future và quan hệ phụ thuộc

Hãy phân biệt hai kiểu kết hợp:

```java
// Biến đổi kết quả có sẵn, đồng bộ theo chuỗi callback.
CompletableFuture<String> normalized =
        fetchAsync(customerId).thenApply(String::strip);

// Nếu bước tiếp theo cũng trả Future, dùng thenCompose để nối phụ thuộc.
CompletableFuture<CustomerData> enriched =
        normalized.thenCompose(this::loadCustomerAsync);

// Nếu hai tác vụ độc lập, có thể kết hợp sau khi cả hai hoàn thành.
CompletableFuture<Report> report =
        leftAsync.thenCombine(rightAsync, this::joinResults);
```

Đoạn trên là **mã minh họa API**: `fetchAsync`, `loadCustomerAsync`, `leftAsync`, `rightAsync` và `joinResults` là các hàm/biến giả định của ứng dụng. `thenApply` phù hợp khi bước sau trả giá trị thường; `thenCompose` tránh việc tạo future lồng nhau `Future<Future<T>>`. Những phép cần dữ liệu từ trước vẫn phải chờ **quan hệ phụ thuộc dữ liệu**, kể cả khi sử dụng API bất đồng bộ.

Khi thao tác CPU tốn kém chạy trong callback, nên chỉ định executor phù hợp (ví dụ `thenApplyAsync(..., cpuExecutor)`) và giới hạn năng lực xử lý. Không nên khóa đợi `get()`/`join()` ngay trong chính pool nhỏ đang chịu trách nhiệm hoàn thành các future khác: cách đó có thể gây thiếu thread hoặc deadlock.

## 6. Chia ranh giới đồng bộ và bất đồng bộ trong pipeline

Xét bài toán: một API nhận sự kiện mua hàng, cần chuẩn hóa `customerId`, loại dữ liệu lỗi, tra cứu phân khúc khách hàng qua dịch vụ bên ngoài, sau đó join với dữ liệu sản phẩm và tổng hợp doanh thu theo cửa sổ 5 phút.

```mermaid
flowchart LR
    A[Nhận sự kiện] --> B[Kiểm tra và chuẩn hóa]
    B --> C{Cần trả kết quả ngay?}
    C -->|Có| D[Xử lý theo ngân sách latency]
    C -->|Không| E[Ghi hàng đợi bền vững]
    E --> F[Worker enrichment có giới hạn]
    F --> G[Join dữ liệu sản phẩm]
    G --> H[Tổng hợp theo key và window]
    H --> I[Ghi sink, xác nhận hoàn tất]
    D --> J[Phản hồi cuối cho bên gọi]
```

**Ranh giới gợi ý:**

1. **Tại đầu vào (đồng bộ, ngắn):** kiểm tra định dạng tối thiểu, xác thực nguồn, kiểm soát kích thước và chuẩn hóa phần khóa cần để định tuyến. Bản ghi không hợp lệ được trả lỗi ngay khi hợp đồng đầu vào yêu cầu.
2. **Khi nhận công việc (bất đồng bộ nếu được phép):** lưu sự kiện/yêu cầu bền vững hoặc enqueue theo cơ chế bảo đảm; chỉ xác nhận đã tiếp nhận sau khi thao tác lưu thành công.
3. **Trong worker:** chạy enrichment độc lập với concurrency có giới hạn; với join và tổng hợp, thực hiện từng bước sau khi đã có đủ dữ liệu cần thiết.
4. **Ở cuối pipeline:** ghi kết quả có kiểm soát trùng lặp; cập nhật trạng thái job hoặc phát sự kiện hoàn thành. Xác nhận message sau khi đạt được điểm commit phù hợp.

Khi API cần kết quả giá cuối cùng trong cùng một phản hồi, enrichment và bước join bắt buộc vẫn nằm trên **đường chờ của request**. Có thể tổ chức nhiều lần tra cứu không phụ thuộc bằng I/O async rồi hợp nhất trước khi trả, nhưng không thể chỉ thay lời gọi thành `sendAsync()` để biến yêu cầu phải có kết quả ngay thành tác vụ có thể hoàn tất sau.

Khi API chỉ cần xác nhận **tiếp nhận báo cáo**, hãy tách công việc dài sang worker. Như vậy API không giữ kết nối chờ tính toán, đồng thời người dùng có thể tra trạng thái `PENDING → PROCESSING → COMPLETED/FAILED` dựa trên `jobId`.

## 7. Thứ tự sự kiện, trạng thái và cửa sổ thời gian

Xử lý đồng thời thường làm thay đổi **thứ tự hoàn thành**. Nếu ba sự kiện của cùng `accountId` lần lượt là “tạo tài khoản”, “đổi hạn mức”, “khóa tài khoản”, việc hoàn thành sự kiện “khóa” trước “tạo” có thể phá vỡ logic.

Có ba trường hợp:

- **Sự kiện độc lập:** có thể xử lý song song theo bản ghi rồi gom kết quả bằng khóa hoặc theo quy tắc được định nghĩa.
- **Sự kiện cần bảo toàn thứ tự theo khóa:** partition theo `accountId` và bảo đảm thứ tự trong từng partition/khóa, hoặc dùng executor/actor nối tiếp theo khóa. Những khóa khác vẫn có thể chạy song song.
- **Sự kiện có quan hệ phụ thuộc toàn cục:** cần quy tắc sắp thứ tự, đồng bộ hoặc transactional boundary rõ ràng; không đủ để chỉ “đưa vào queue”.

**Batch** thường là tập hữu hạn nên có thể gom kết quả và sắp xếp sau khi xử lý. **Streaming** phải chọn mô hình bảo đảm tính đúng đắn theo thời gian sự kiện. Với phép tổng hợp theo `(customerId, windowStart)`:

1. Phân định **event time** và **processing time**; hai giá trị có thể khác nhau khi dữ liệu chậm hoặc phát lại.
2. Định nghĩa cửa sổ (ví dụ tumbling 5 phút), watermark và chính sách late event.
3. Bảo đảm update trạng thái theo khóa là an toàn khi có nhiều worker; nếu dùng `HashMap` trong nhiều thread mà không đồng bộ sẽ có race condition.
4. Quản lý TTL, checkpoint và phục hồi trạng thái để tránh tăng bộ nhớ vô hạn và sai kết quả khi khởi động lại.

Một khóa nóng vẫn có thể dồn việc lên một partition dù đã tăng mức xử lý bất đồng bộ. Tối ưu concurrency cần kết hợp **quan sát phân bố khóa**, phân vùng, tổng hợp cục bộ hoặc thiết kế khác đáp ứng ngữ nghĩa phép tính.

## 8. Độ tin cậy: gửi việc thành công khác với xử lý thành công

Trong mô hình đồng bộ, lỗi thường có thể trả ngay trong cùng lời gọi. Trong mô hình bất đồng bộ, cần phân biệt:

| Thời điểm | Ý nghĩa | Ví dụ hành vi |
|---|---|---|
| **Accepted** | Hệ thống đã ghi nhận công việc theo hợp đồng | Trả `202` và `jobId` sau khi lưu bền vững |
| **Running** | Worker đã nhận và đang xử lý | Lưu trạng thái, ghi attempt, theo dõi timeout |
| **Completed** | Kết quả đã được commit vào sink | Cho phép đọc kết quả; xác nhận message đúng điểm |
| **Retryable failure** | Lỗi tạm thời, có thể thử lại trong giới hạn | Timeout HTTP, mạng chập chờn, dịch vụ quá tải |
| **Permanent failure** | Dữ liệu sai/hợp đồng không được đáp ứng | Ghi lý do, đưa vào luồng lỗi hoặc dead-letter |

### 8.1. Retry và timeout

- Đặt **timeout** cho mỗi lời gọi I/O và cho toàn bộ đơn vị công việc; không để tác vụ chờ vô thời hạn.
- Retry với số lần tối đa, exponential backoff và jitter cho lỗi có khả năng hồi phục. Không retry vô hạn khi dịch vụ đích đang quá tải.
- Đừng mặc định lỗi lập trình, dữ liệu không hợp lệ hoặc xung đột nghiệp vụ sẽ tự hết khi thử lại.
- Nếu hết số lần retry, chuyển sang trạng thái lỗi rõ ràng, dead-letter queue hoặc quy trình xử lý thủ công đã định nghĩa.
- Gọi future timeout không đồng nghĩa tác vụ I/O nền đã chắc chắn dừng; phải hiểu khả năng hủy của API cụ thể.

### 8.2. Xử lý trùng và idempotency

Hệ thống dùng hàng đợi với cơ chế **at-least-once** có thể giao lại cùng một message sau khi worker ghi kết quả nhưng chưa kịp xác nhận. Vì vậy, cần thiết kế sink chống trùng, chẳng hạn dùng `eventId` làm khóa idempotency, upsert đúng khóa nghiệp vụ, hoặc lưu dấu đã xử lý cùng giao dịch cập nhật kết quả khi có thể.

Ví dụ nếu một sự kiện `saleId=42` trị giá 100 được giao hai lần, phép `sum(amount)` ngây thơ sẽ cộng 200. Retry chỉ an toàn khi bảo đảm kết quả không bị áp dụng hai lần, hoặc khi nghiệp vụ cho phép trùng và đã có quy tắc xử lý.

Trong các quy trình ghi database rồi phát sự kiện, nên xem xét **transactional outbox** để tránh trạng thái “database đã commit nhưng phát sự kiện thất bại”. Các bảo đảm như exactly-once cần xét **từ nguồn đến sink**, kể cả side effect bên ngoài, không suy ra chỉ từ một cờ cấu hình của consumer.

### 8.3. Backpressure và quá tải

| Tình huống | Phản ứng có kiểm soát |
|---|---|
| Số công việc in-flight đã đạt giới hạn | Chặn nhận thêm trong phạm vi đã cho phép; chờ công việc hoàn tất |
| Hàng đợi đầy | Trả lỗi tạm thời/`429` hoặc `503` theo hợp đồng, có `Retry-After` nếu thích hợp |
| Dịch vụ enrichment trả `429` | Giảm concurrency, tuân thủ giới hạn tần suất và thời gian retry |
| Một partition/key nóng làm lag tăng | Đo tải theo khóa, áp dụng chiến lược chia việc phù hợp tính đúng đắn |
| CPU hoặc heap gần cạn | Giảm concurrency, giới hạn kích thước batch/message và mức giữ đệm |

Không đặt queue lớn chỉ để che dấu một vấn đề hiệu năng dài hạn. Phải đặt ngưỡng thời gian chờ, khả năng thoát tải, tốc độ tiêu thụ và chính sách khi hết dung lượng.

## 9. Những lỗi thiết kế thường gặp

1. **“Bất đồng bộ thì luôn nhanh hơn.”** Lỗi: tác vụ vẫn cần CPU, I/O và có thể chờ lâu trong queue. Hãy đo end-to-end latency và throughput.
2. **“Dùng `parallelStream()` là có pipeline async.”** Lỗi: Stream API hỗ trợ phép biến đổi và xử lý song song trong tiến trình, không cung cấp hàng đợi bền vững hoặc giao thức hoàn thành công việc từ xa.
3. **Tạo future không giới hạn.** Lỗi: in-flight, kết nối, bộ nhớ và queue tăng theo đầu vào. Hãy áp dụng bounded concurrency và backpressure.
4. **Gọi `join()` ngay sau mỗi `supplyAsync()`.** Lỗi: vô tình tuần tự hóa các tác vụ; cần gửi nhiều công việc độc lập trước khi chờ các kết quả tương ứng.
5. **Trả “thành công” ngay sau khi đưa việc vào bộ nhớ tạm.** Lỗi: có thể mất việc khi tiến trình dừng. Hãy xác định điểm chấp nhận bền vững và ngữ nghĩa response.
6. **Chỉ retry mà không chống trùng.** Lỗi: kết quả tổng hợp hoặc side effect bị áp dụng nhiều lần.
7. **Bỏ qua thứ tự theo khóa.** Lỗi: cập nhật trạng thái, window và phép tính phụ thuộc có thể sai dưới concurrency.
8. **Dùng một thread pool cho mọi thứ.** Lỗi: công việc chờ I/O có thể chiếm hết thread của CPU task, hoặc ngược lại; nên đo tải, tách tài nguyên phù hợp và giới hạn từng loại.
9. **Chỉ quan sát độ trễ xử lý, không quan sát thời gian chờ queue.** Lỗi: p95/p99 thực tế tăng nhưng metric worker vẫn đẹp.
10. **Chia pipeline thành nhiều service dù bước nhẹ và luôn phụ thuộc nhau.** Lỗi: tăng hop mạng, trạng thái trung gian và vận hành mà không đem lại lợi ích theo yêu cầu.

## 10. Quy trình ra quyết định có thể áp dụng ngay

```mermaid
flowchart TD
    A[Xác định kết quả và SLA] --> B{Cần kết quả ngay?}
    B -->|Có| C[Giữ ranh giới phản hồi đồng bộ]
    B -->|Không| D{Cần bền vững khi restart?}
    D -->|Có| E[Job hoặc queue bền vững]
    D -->|Không| F[Future hoặc executor cục bộ]
    C --> G{Có tác vụ độc lập?}
    E --> G
    F --> G
    G -->|Có| H[Concurrency có giới hạn]
    G -->|Không| I[Giữ thứ tự phụ thuộc]
    H --> J[Timeout, retry, backpressure]
    I --> J
    J --> K[Kiểm chứng kết quả và đo SLA]
```

Áp dụng tuần tự:

1. **Viết hợp đồng:** người dùng nhận kết quả ngay hay nhận `jobId`? Khi nào hệ thống được phép xác nhận thành công? Deadline, mục tiêu p95, yêu cầu độ bền dữ liệu là gì?
2. **Lập đồ thị phụ thuộc:** bước nào có thể chạy độc lập và bước nào phải chờ kết quả bước trước? Có bắt buộc giữ thứ tự theo khóa không?
3. **Xác định điểm nghẽn:** CPU, I/O, bộ nhớ, khóa nóng, DB pool hay dịch vụ bên ngoài? Chỉ tăng concurrency khi điểm nghẽn cho phép.
4. **Giới hạn tải:** quy định tối đa in-flight, hàng đợi, thời gian chờ, timeout và chính sách quá tải.
5. **Đặt quy tắc lỗi:** retry, idempotency, dead-letter, điểm commit, mức bảo đảm giao/nhận và cách tìm lại kết quả.
6. **Đo và kiểm chứng:** đối chiếu số bản ghi, phép join, tổng hợp theo khóa/cửa sổ và kết quả đầu ra; so p95/p99, throughput, lag, resource ở mức tải bình thường và cao điểm.

## 11. Bài tập vận dụng

**Tình huống A — API tính phí vận chuyển.** Khi người dùng đặt hàng, API phải trả phí vận chuyển trong 300 ms. Bảng quy tắc phí có sẵn trong bộ nhớ, nhưng hệ thống cũng muốn ghi dữ liệu để phân tích hàng ngày. Nên dùng mô hình gì?

*Gợi ý:* tính phí theo quy tắc cục bộ đồng bộ để đáp ứng phản hồi; ghi sự kiện phân tích qua cơ chế bất đồng bộ tin cậy với chính sách giao/nhận phù hợp. Không buộc đường chờ của API phụ thuộc vào báo cáo hàng ngày.

**Tình huống B — Batch làm giàu dữ liệu.** Một batch gồm 50.000 bản ghi phải gọi dịch vụ kiểm tra thông tin cho mỗi bản ghi; dịch vụ có giới hạn 80 request đồng thời và trả `429` nếu quá tải. Thiết kế khả thi là gì?

*Gợi ý:* chia việc có giới hạn concurrency thấp hơn hoặc bằng mức dịch vụ cho phép, giới hạn tốc độ, timeout từng request, retry có backoff và idempotency, lưu tiến độ để resume, đo lag và error rate. Việc chọn con số thực tế phải dựa trên tải đo được, không mặc định 80 luôn là mức phù hợp.

**Tình huống C — Streaming theo tài khoản.** Từng sự kiện thay đổi trạng thái tài khoản phải được áp dụng đúng thứ tự; nhiều tài khoản có thể chạy đồng thời. Có thể xử lý bất đồng bộ không?

*Gợi ý:* có, nếu giữ thứ tự theo `accountId`, chẳng hạn khóa phân vùng hoặc worker nối tiếp theo khóa; đồng thời xử lý các tài khoản độc lập. Định nghĩa rõ cách khôi phục và chống xử lý trùng.

**Tình huống D — Thống kê theo cửa sổ.** Một pipeline ghi doanh thu mỗi 5 phút, nhận sự kiện đến muộn và đôi khi bị phát lại. Bạn sẽ kiểm chứng những gì trước khi tăng số worker?

*Gợi ý:* xác định event time, watermark, late event, dedup, phép tính aggregate, checkpoint/state recovery; đối chiếu tổng doanh thu và số lượng theo `(key, window)` trước/sau thay đổi concurrency; quan sát khóa nóng, lag và kích thước trạng thái.

## 12. Ghi nhớ

Quyết định đồng bộ hay bất đồng bộ bắt đầu từ **khi nào bên sử dụng cần kết quả** và **điểm nào được phép xác nhận công việc thành công**. Đồng bộ phù hợp với bước ngắn, phụ thuộc trực tiếp và cần lỗi rõ ràng trong cùng lời gọi. Bất đồng bộ phù hợp với công việc độc lập, chạy lâu hoặc có lưu lượng biến động, khi có cơ chế nhận kết quả sau và quy tắc bảo đảm dữ liệu.

Trong module **DATA_PROCESSING**, một thiết kế tốt thường pha trộn hai cách: **đồng bộ ở nơi cần kết quả hoặc bảo toàn phụ thuộc, bất đồng bộ ở nơi có thể tách việc**, luôn đi kèm concurrency hữu hạn, backpressure, xử lý lỗi, trạng thái, thứ tự và kiểm chứng chính xác dữ liệu. Chọn theo SLA và số đo thực tế, không theo tên kỹ thuật.
