# Đo thời gian phản hồi đầu tiên và thời gian hoàn tất

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot có thể gọi mô hình qua `ChatModel` hoặc `ChatClient` theo kiểu đồng bộ hay streaming. Để đánh giá trải nghiệm và năng lực xử lý, chỉ đo tổng thời gian request là chưa đủ. Với streaming, người dùng quan tâm khi nào nội dung đầu tiên xuất hiện; đội vận hành còn cần biết khi nào toàn bộ luồng kết thúc, kết thúc do lỗi hay bị hủy.

Hai chỉ số quan trọng là **time to first chunk** (thời gian từ lúc bắt đầu gọi đến khi ứng dụng nhận chunk nội dung đầu tiên) và **time to completion** (thời gian từ lúc bắt đầu đến khi luồng hoàn tất bình thường). Nhiều tài liệu gọi chỉ số đầu là time to first token (TTFT), nhưng `Flux<String>` của Spring AI phát các chunk có kích thước phụ thuộc adapter/provider; một chunk không nhất thiết tương ứng chính xác với một token. Vì vậy, cần đặt tên metric đúng với điểm mà ứng dụng thực sự quan sát được.

Sau bài học, người học có thể:

- Phân biệt thời gian phản hồi đầu tiên, thời gian hoàn tất model stream và thời gian HTTP end-to-end.
- Hiểu vì sao `ChatClient.call()` đo được tổng latency nhưng không cung cấp TTFT.
- Đo chunk đầu tiên và trạng thái kết thúc của `Flux` bằng đồng hồ đơn điệu.
- Phân biệt complete, error và cancel khi tính latency.
- Đo ở các lớp controller, provider và client để xác định độ trễ thực tế.
- Ghi nhận histogram, percentile và các dimension hiệu năng có cardinality thấp.
- Phân tích nguyên nhân TTFT cao hoặc thời gian hoàn tất kéo dài.
- Kiểm thử phép đo bằng publisher giả lập mà không phụ thuộc model thật.

## 1. Những mốc thời gian cần phân biệt

Một request AI đi qua nhiều giai đoạn: client gửi request, ứng dụng nhận và xác thực, ứng dụng có thể chờ limiter/queue, gọi provider, nhận chunk, truyền dữ liệu qua HTTP và cuối cùng client nhận hết response. Nếu chỉ ghi một con số, rất khó biết độ trễ xuất hiện ở đâu.

| Mốc | Ý nghĩa | Nơi đo thường phù hợp |
|---|---|---|
| Request received | Ứng dụng bắt đầu xử lý HTTP request. | Filter/interceptor hoặc controller. |
| Model call started | Bắt đầu gọi `ChatClient`/provider. | Application service hoặc provider adapter. |
| First chunk received | Ứng dụng nhận chunk nội dung đầu tiên từ publisher. | `doOnNext` trên `Flux<String>`. |
| Model stream completed | Publisher kết thúc bình thường sau khi phát hết nội dung. | `doOnComplete` hoặc `doFinally(ON_COMPLETE)`. |
| HTTP response completed | Server đã hoàn tất ghi response. | Web server/HTTP instrumentation. |
| First event observed by client | Client thực sự nhận event/chunk đầu tiên. | Browser/mobile/HTTP client. |

Các mốc này tạo ra những chỉ số khác nhau:

- **Application TTFC:** thời gian từ lúc bắt đầu gọi model đến chunk nội dung đầu tiên mà ứng dụng nhận được.
- **End-to-end TTFC:** thời gian từ lúc client gửi request đến khi client thực sự nhận được event/chunk đầu tiên.
- **Model stream duration:** thời gian từ lúc bắt đầu gọi model đến khi publisher hoàn tất bình thường.
- **HTTP total latency:** thời gian từ lúc request đến ứng dụng đến khi response HTTP được gửi xong.

Không dùng lẫn các metric này. `doOnNext` đo được thời điểm chunk đến ứng dụng; nó không chứng minh chunk đã được flush qua proxy và hiển thị trên trình duyệt. Nếu cần đo trải nghiệm người dùng, phải có phép đo ở phía client.

## 2. Định nghĩa time to first token và time to first chunk

Trong hệ thống model, TTFT thường chỉ khoảng thời gian từ lúc request được gửi đến khi token đầu tiên được phát ra. Tuy nhiên, abstraction streaming của ứng dụng có thể gom nhiều token thành một chunk, hoặc provider có thể gửi event metadata trước khi gửi text. Vì vậy, cần xác định chính xác sự kiện nào được tính là “đầu tiên”.

Với `Flux<String>` từ `ChatClient.stream().content()`, định nghĩa thực tế và có thể kiểm tra là:

\[
TTFC = t_{first\_nonempty\_chunk} - t_{model\_call\_started}
\]

Nếu adapter cung cấp token delta thực sự và ứng dụng quan sát được từng token, có thể đặt tên metric TTFT. Nếu adapter phát chunk văn bản, hãy dùng TTFC hoặc `time_to_first_content_chunk` để tránh tuyên bố độ chính xác vượt quá dữ liệu có sẵn.

Chunk đầu tiên nên được định nghĩa nhất quán. Ví dụ, chỉ tính chunk có nội dung (`chunk != null && !chunk.isEmpty()`), bỏ qua event metadata hoặc heartbeat nếu pipeline có thể phát chúng. Không dùng `isBlank()` nếu khoảng trắng là một phần hợp lệ của stream và metric được định nghĩa là chunk văn bản đầu tiên.

## 3. Thời gian hoàn tất có nhiều phạm vi

Với streaming, có ít nhất hai thời điểm hoàn tất:

- **Model stream completion:** publisher kết thúc bình thường sau khi model đã phát hết nội dung mà integration cung cấp.
- **HTTP/client completion:** server hoặc client hoàn tất việc truyền/đọc response.

Hai thời điểm có thể khác nhau vì còn serialization, buffer, flush, network và tốc độ tiêu thụ của client. Nếu publisher lỗi hoặc subscriber hủy, đó không phải một lần hoàn tất thành công. Cần ghi outcome riêng để percentile completion không bị trộn với timeout hoặc cancellation.

Với endpoint đồng bộ dùng `ChatClient.call()`, ứng dụng chỉ nhận nội dung khi lời gọi hoàn tất. Có thể đo tổng thời gian của lời gọi, nhưng không đo được thời điểm token/chunk đầu tiên từ API này. Muốn đo TTFC, cần dùng streaming API hoặc instrumentation ở tầng provider có cung cấp sự kiện đầu tiên.

## 4. Dùng đồng hồ đơn điệu để đo duration

Đo thời lượng bằng `System.nanoTime()`, không lấy hiệu hai giá trị `System.currentTimeMillis()`. `nanoTime()` là đồng hồ đơn điệu phù hợp để tính khoảng thời gian; giá trị của nó không phải timestamp ngày giờ và không nên ghi như thời điểm lịch.

```java
long startedAt = System.nanoTime();

String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();

long durationNanos = System.nanoTime() - startedAt;
long durationMillis = durationNanos / 1_000_000;
```

Đoạn mã trên đo thời gian của lời gọi đồng bộ từ lúc ngay trước `call()` đến khi nội dung được trả về. Nó không đo thời gian HTTP từ lúc client bắt đầu gửi request, cũng không đo TTFC. Nếu muốn đo end-to-end trong ứng dụng, hãy bắt đầu đồng hồ ở filter/controller và dừng ở điểm response hoàn tất phù hợp.

## 5. Đo tổng latency cho ChatClient.call()

Với tác vụ đồng bộ, có thể đo thời gian gọi model trong application service:

```java
import java.time.Duration;

public interface AiLatencyRecorder {
    void recordSynchronousCompletion(String requestId, Duration elapsed);
    void recordSynchronousFailure(String requestId, Duration elapsed, String failureKind);
    void recordFirstChunk(String requestId, Duration elapsed);
    void recordStreamCompleted(String requestId, Duration elapsed);
    void recordEmptyStream(String requestId, Duration elapsed);
    void recordStreamFailed(String requestId, Duration elapsed);
    void recordStreamCancelled(String requestId, Duration elapsed);
}
```

Đây là hợp đồng quan sát do ứng dụng định nghĩa. `failureKind` nên là nhóm lỗi có số lượng giá trị hữu hạn như `timeout`, `rate_limited` hoặc `provider_error`, không phải thông điệp exception nguyên văn.

```java
import java.time.Duration;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TimedAssistantService {

    private final ChatClient chatClient;
    private final AiLatencyRecorder latencyRecorder;

    public TimedAssistantService(
            ChatClient chatClient,
            AiLatencyRecorder latencyRecorder) {
        this.chatClient = chatClient;
        this.latencyRecorder = latencyRecorder;
    }

    public String answer(String requestId, String question) {
        long startedAt = System.nanoTime();
        try {
            String answer = chatClient.prompt()
                .user(question)
                .call()
                .content();

            Duration elapsed = Duration.ofNanos(System.nanoTime() - startedAt);
            latencyRecorder.recordSynchronousCompletion(requestId, elapsed);
            return answer;
        }
        catch (RuntimeException exception) {
            Duration elapsed = Duration.ofNanos(System.nanoTime() - startedAt);
            latencyRecorder.recordSynchronousFailure(
                requestId, elapsed, classifyFailure(exception)
            );
            throw exception;
        }
    }
}
```

`AiLatencyRecorder` là interface do ứng dụng định nghĩa. Đoạn mã ghi riêng thành công và thất bại để không xem mọi lần gọi đều là completion thành công. Trong ứng dụng thực tế, không nên truyền toàn bộ exception hoặc nội dung prompt vào metric; recorder chỉ nên lấy nhóm lỗi đã chuẩn hóa.

`classifyFailure(exception)` trong ví dụ là hàm nội bộ của ứng dụng, ánh xạ exception sang một nhóm lỗi hữu hạn. Không dùng message của exception làm nhãn metric vì message có thể chứa dữ liệu thay đổi theo request hoặc thông tin nhạy cảm.

Nếu service còn thực hiện validation, moderation hoặc truy vấn dữ liệu trước/sau model, hãy đo riêng các giai đoạn. Tổng thời gian service có thể dài hơn thời gian provider call; việc có cả hai metric giúp nhận diện phần thời gian ngoài model.

## 6. Đo chunk đầu tiên và thời gian hoàn tất với Flux

Để đo thời điểm ứng dụng nhận chunk đầu tiên, cần bắt đầu đồng hồ khi subscription thực sự bắt đầu. `Flux.defer(...)` tạo mốc thời gian cho mỗi subscription, tránh dùng chung timestamp giữa nhiều subscriber.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Service
public class StreamingAssistantService {

    private final ChatClient chatClient;
    private final AiLatencyRecorder latencyRecorder;

    public StreamingAssistantService(
            ChatClient chatClient,
            AiLatencyRecorder latencyRecorder) {
        this.chatClient = chatClient;
        this.latencyRecorder = latencyRecorder;
    }

    public Flux<String> stream(String requestId, String question) {
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstChunkSeen = new AtomicBoolean(false);

            return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()
                            && firstChunkSeen.compareAndSet(false, true)) {
                        Duration ttfc = Duration.ofNanos(
                            System.nanoTime() - startedAt
                        );
                        latencyRecorder.recordFirstChunk(requestId, ttfc);
                    }
                })
                .doFinally(signal -> {
                    Duration elapsed = Duration.ofNanos(
                        System.nanoTime() - startedAt
                    );

                    if (signal == SignalType.ON_COMPLETE) {
                        if (firstChunkSeen.get()) {
                            latencyRecorder.recordStreamCompleted(requestId, elapsed);
                        }
                        else {
                            latencyRecorder.recordEmptyStream(requestId, elapsed);
                        }
                    }
                    else if (signal == SignalType.ON_ERROR) {
                        latencyRecorder.recordStreamFailed(requestId, elapsed);
                    }
                    else if (signal == SignalType.CANCEL) {
                        latencyRecorder.recordStreamCancelled(requestId, elapsed);
                    }
                });
        });
    }
}
```

`AiLatencyRecorder` đại diện cho bộ ghi metric/log của ứng dụng. Các phương thức trong interface cần được triển khai theo hệ thống quan sát đang dùng. Ví dụ này đo chunk đầu tiên không rỗng và thời lượng đến khi publisher kết thúc. `doFinally` phân biệt `ON_COMPLETE`, `ON_ERROR` và `CANCEL`; không ghi cancellation thành completion thành công.

Nếu publisher hoàn tất mà không phát chunk, ứng dụng ghi nhận empty stream và không có TTFC. Nếu stream lỗi trước chunk đầu, ghi lỗi nhưng không tự gán TTFC bằng 0. Mỗi subscription có timestamp và `AtomicBoolean` riêng, nên mỗi lần retry hoặc subscriber mới cần có attempt ID riêng để tránh gộp các lần gọi.

## 7. Đo end-to-end ở phía client

Đo tại application service chưa phản ánh đầy đủ thời gian người dùng cảm nhận. Ví dụ, ứng dụng có thể nhận chunk đầu sau 800 ms, nhưng reverse proxy đang buffer response nên browser chỉ nhận được dữ liệu sau 2 giây.

Với SSE hoặc streaming HTTP, có thể đo ở client:

1. Ghi thời điểm ngay trước khi gửi request.
2. Ghi thời điểm response headers đến.
3. Ghi thời điểm event/chunk nội dung đầu tiên được đọc.
4. Ghi thời điểm nhận event complete hoặc stream đóng.
5. Phân biệt kết thúc bình thường, lỗi HTTP và client abort.

Ở browser, dùng `performance.now()` để đo duration đơn điệu. Nếu đọc `fetch()` response body, chỉ tính chunk nội dung đầu tiên sau khi parse framing của giao thức; một chunk mạng có thể chứa nhiều SSE event hoặc chỉ một phần của event. Đừng đồng nhất ranh giới chunk TCP với ranh giới chunk model.

Nếu API dùng SSE, có thể phát event `chunk`, `complete` và `error` riêng. Client chỉ nên đánh dấu hoàn tất khi nhận event complete hoặc khi giao thức xác nhận kết thúc bình thường. Mất kết nối mà chưa có event complete cần được xem là trạng thái gián đoạn.

## 8. Phân biệt các khoảng đo trong một request

Một hệ thống có thể ghi nhiều timer cho cùng một request:

| Metric | Công thức | Dùng để phân tích |
|---|---|---|
| `ai.request.duration` | HTTP response complete − request received | Thời gian tổng mà ứng dụng xử lý request. |
| `ai.model.call.duration` | Model call complete − model call started | Thời gian provider call đồng bộ. |
| `ai.stream.time_to_first_chunk` | First non-empty chunk − model call started | Thời gian chờ nội dung đầu tiên ở application boundary. |
| `ai.stream.duration` | Stream complete − model call started | Thời gian hoàn tất stream bình thường. |
| `ai.http.time_to_first_event` | First event observed by client − request sent | Trải nghiệm nhận nội dung đầu tiên của client. |
| `ai.http.response.duration` | Client finished reading − request sent | Thời gian client nhận hết response. |

Tên metric cần ghi rõ phạm vi. Không đặt tên `ttft` cho một timer bắt đầu sau khi đã thực hiện authentication hoặc queue nếu đội vận hành hiểu TTFT là từ lúc request được gửi. Có thể lưu cả thời gian end-to-end và thời gian provider để phân tách phần chờ trước model.

## 9. Ghi nhận retry và từng attempt

Một logical request có thể tạo nhiều provider attempts do retry, fallback hoặc nhiều vòng tool calling. Nếu chỉ ghi một thời gian tổng, khó biết attempt nào chậm hoặc gây lỗi.

Nên lưu tối thiểu:

- `requestId`: định danh logical request ở cấp ứng dụng.
- `attemptId` hoặc số thứ tự attempt: phân biệt từng lần gọi provider.
- Provider/model thực tế của attempt.
- Thời điểm bắt đầu, TTFC (nếu streaming), duration và outcome.
- Lý do retry/fallback và khoảng backoff.
- Token usage/chi phí của từng attempt nếu có.

TTFC của attempt thứ hai không được nối vào attempt thứ nhất. Khi tổng hợp latency cho người dùng, có thể đo từ request đầu đến chunk đầu tiên thực sự được hiển thị; đồng thời giữ metric từng attempt để chẩn đoán. Nếu một attempt đã phát một phần nội dung rồi lỗi, lần retry là một lần sinh mới và cần được đánh dấu riêng.

Với tool calling, thời gian tổng có thể bao gồm nhiều model calls và thời gian thực thi tool. Nên đo từng span: model attempt, tool execution, model follow-up và tổng logical request. Đừng cộng thời gian các span song song như thể chúng luôn tuần tự.

## 10. Percentile có ý nghĩa hơn chỉ số trung bình

Latency thường có phân phối lệch: phần lớn request nhanh nhưng một số request chậm do prompt dài, provider queue, model load hoặc mạng. Giá trị trung bình có thể che khuất tail latency.

Các percentile thường dùng:

- **p50:** một nửa request hoàn tất không quá thời gian này; đại diện mức điển hình.
- **p90:** 90% request có thời gian bằng hoặc thấp hơn.
- **p95:** hữu ích để theo dõi phần lớn trải nghiệm chậm hơn bình thường.
- **p99:** cho thấy tail latency và các trường hợp chậm hiếm nhưng đáng chú ý.

Ví dụ bảng dashboard:

| Chỉ số | p50 | p95 | p99 |
|---|---:|---:|---:|
| TTFC streaming | 0,9 s | 2,8 s | 5,4 s |
| Model stream duration | 4,2 s | 12,0 s | 24,0 s |
| HTTP end-to-end | 1,3 s | 3,6 s | 6,8 s |

Các số trên chỉ là dữ liệu minh họa cách trình bày, không phải benchmark của Spring AI hay provider cụ thể. Cần tính percentile trên cửa sổ đủ dữ liệu và tách theo model, tính năng, modality và outcome để tránh so sánh các nhóm request khác nhau.

## 11. Dùng Micrometer để ghi Timer

Trong Spring Boot, Micrometer cung cấp `Timer` để ghi thời lượng và xuất dữ liệu đến hệ thống metrics được cấu hình. Có thể tạo recorder:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class MicrometerAiLatencyRecorder implements AiLatencyRecorder {

    private final MeterRegistry registry;

    public MicrometerAiLatencyRecorder(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void recordSynchronousCompletion(String requestId, Duration elapsed) {
        timer("ai.model.call.duration", "outcome", "complete")
            .record(elapsed);
    }

    @Override
    public void recordSynchronousFailure(
            String requestId, Duration elapsed, String failureKind) {
        timer("ai.model.call.duration", "outcome", "error")
            .record(elapsed);
        Counter.builder("ai.model.call.failures")
            .tag("kind", failureKind)
            .register(registry)
            .increment();
    }

    @Override
    public void recordFirstChunk(String requestId, Duration elapsed) {
        timer("ai.stream.time_to_first_chunk", "outcome", "first_chunk")
            .record(elapsed);
    }

    @Override
    public void recordStreamCompleted(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "complete")
            .record(elapsed);
    }

    @Override
    public void recordStreamFailed(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "error")
            .record(elapsed);
    }

    @Override
    public void recordStreamCancelled(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "cancelled")
            .record(elapsed);
    }

    @Override
    public void recordEmptyStream(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "empty")
            .record(elapsed);
    }

    private Timer timer(String name, String key, String value) {
        return Timer.builder(name)
            .tag(key, value)
            .publishPercentileHistogram()
            .register(registry);
    }

}
```

`requestId` không được dùng làm metric tag vì mỗi request có một giá trị riêng, làm tăng cardinality. Nếu cần truy vết một request cụ thể, đặt ID trong log hoặc trace có kiểm soát.

Trong production, nên tạo timer với các tag có số lượng giá trị hữu hạn như `provider`, `model_family`, `feature`, `mode` và `outcome`. Chỉ thêm model tag nếu tập model được quản lý và không chứa deployment ID ngẫu nhiên. Có thể cấu hình histogram/percentile theo backend metrics và retention của tổ chức.

## 12. Những yếu tố ảnh hưởng đến TTFC

TTFC cao có thể xuất phát từ nhiều giai đoạn trước khi chunk đầu tiên đến:

- Prompt/context quá dài làm tăng thời gian xử lý input hoặc prefill.
- Provider queue hoặc model đang tải cao.
- Kết nối mới cần DNS, TCP/TLS handshake hoặc thiết lập HTTP session.
- Ứng dụng chờ rate limiter, semaphore hoặc hàng đợi nội bộ.
- Tool call xảy ra trước khi model phát nội dung người dùng có thể nhìn thấy.
- Provider hoặc adapter buffer một lượng nội dung trước khi phát chunk.
- Gateway/proxy buffer response trước khi client nhận được dữ liệu.

Để xác định nguyên nhân, đo riêng thời gian trước provider, thời gian đến chunk đầu ở application boundary và thời gian đến event đầu ở client. Nếu ứng dụng nhận chunk nhanh nhưng browser chậm, kiểm tra proxy buffering, compression, flush và giao thức. Nếu provider call bắt đầu muộn, kiểm tra limiter, queue và xử lý trước model.

## 13. Những yếu tố ảnh hưởng đến thời gian hoàn tất

Thời gian hoàn tất thường tăng theo:

- Số token đầu ra cần sinh.
- Tốc độ sinh token của model và tải provider.
- Số vòng tool call hoặc model follow-up.
- Độ trễ của các dịch vụ mà tool gọi.
- Kích thước và tốc độ truyền media/context.
- Buffer/backpressure khi client đọc chậm.
- Retry hoặc fallback.

Nếu TTFC tốt nhưng completion duration cao, model có thể bắt đầu trả lời nhanh nhưng sinh phần còn lại chậm, output quá dài hoặc phải gọi nhiều tool. Nếu cả TTFC và completion đều cao, cần xem prompt/context, provider queue, kết nối và tải model. Nếu completion ở application nhanh nhưng HTTP completion chậm, xem serialization, mạng và client consumption.

## 14. Đo công bằng khi so sánh model hoặc provider

Không so sánh hai provider bằng một vài request có prompt và output khác nhau. Một phép benchmark có ý nghĩa cần giữ các điều kiện tương đương:

- Cùng tập prompt và kích thước context gần tương đương.
- Cùng giới hạn output token và kiểu tác vụ.
- Cùng modality, số lượng ảnh/trang hoặc thời lượng audio/video.
- Cùng chế độ streaming hoặc đồng bộ.
- Ghi rõ model/version, region, endpoint và model options.
- Phân biệt request warm connection với cold connection.
- Chạy đủ mẫu và báo p50/p95/p99 cùng tỷ lệ lỗi.
- Ghi token usage và chi phí cùng latency.

Không loại bỏ các request chậm hoặc lỗi khỏi báo cáo mà không nêu rõ quy tắc lọc. Một model có TTFC thấp nhưng tỷ lệ timeout cao không nhất thiết đem lại trải nghiệm tốt hơn. Cần nhìn latency, reliability, chất lượng đầu ra và chi phí cùng nhau.

## 15. Kiểm thử phép đo latency

Có thể kiểm thử logic Reactor bằng `StepVerifier` và publisher giả lập, không cần gọi provider thật. Ví dụ kiểm tra thời điểm chunk đầu và completion có thể dùng một recorder giả để lưu duration được ghi nhận:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamLatencyMeasurementTest {

    @Test
    void observesFirstChunkAndNormalCompletion() {
        FakeAiLatencyRecorder recorder = new FakeAiLatencyRecorder();

        Flux<String> stream = Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstChunkSeen = new AtomicBoolean();
            return Flux.just("Hello", " world")
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()
                            && firstChunkSeen.compareAndSet(false, true)) {
                        recorder.recordFirstChunk(
                            "test-request",
                            Duration.ofNanos(System.nanoTime() - startedAt)
                        );
                    }
                })
                .doOnComplete(() -> recorder.recordStreamCompleted("test-request",
                    Duration.ofNanos(System.nanoTime() - startedAt)
                ));
        });

        StepVerifier.create(stream)
            .expectNext("Hello", " world")
            .verifyComplete();

        assertNotNull(recorder.firstChunkDuration());
        assertNotNull(recorder.completionDuration());
    }
}
```

`FakeAiLatencyRecorder` là test double do dự án định nghĩa; ví dụ minh họa vị trí đặt phép đo. Với test production-quality, nên tách operator đo latency thành hàm dùng chung rồi kiểm tra riêng các trường hợp complete, error trước chunk đầu, error sau chunk đầu, empty stream và cancel. Không khẳng định thời gian cụ thể bằng một số mili giây cố định trong unit test vì scheduler và máy chạy test có thể khác nhau.

Với `StepVerifier.withVirtualTime`, có thể kiểm thử logic timeout của publisher dùng scheduler hỗ trợ virtual time. Nhưng `System.nanoTime()` không tự tiến theo virtual scheduler; nếu cần test duration chính xác, inject một `LongSupplier`/clock đơn điệu giả lập hoặc tách hàm tính duration khỏi operator. Integration test mới đo latency mạng/provider thật.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Gọi `.call()` nhưng không có TTFC | API đồng bộ chỉ trả nội dung sau khi hoàn tất. | Dùng streaming API hoặc chỉ báo total call duration. |
| Metric TTFT thấp hơn thời gian người dùng thấy | Đo chunk tại ứng dụng, trong khi proxy/client còn buffer. | Đo first event ở client và kiểm tra flush/buffering. |
| Completion duration ghi cả cancel là thành công | Không phân biệt signal cuối. | Tách `ON_COMPLETE`, `ON_ERROR`, `CANCEL`. |
| TTFC bằng 0 khi stream lỗi sớm | Gán giá trị mặc định khi không có chunk. | Để TTFC absent và ghi outcome lỗi riêng. |
| Retry làm latency trông nhanh bất thường | Chỉ đo attempt cuối hoặc bỏ thời gian backoff. | Ghi từng attempt và end-to-end logical request. |
| Dashboard chỉ có trung bình | Dùng gauge/average thay vì histogram. | Dùng Timer histogram và theo dõi p50/p95/p99. |
| Metric backend quá nhiều series | Dùng request ID, user ID hoặc prompt làm tag. | Chỉ dùng tag cardinality thấp; ID chi tiết đặt trong trace/log. |
| So sánh model không công bằng | Prompt, output limit, modality hoặc warm/cold connection khác nhau. | Chuẩn hóa workload và báo cả latency, lỗi, usage, chất lượng. |

## 17. Checklist đo thời gian phản hồi

- [ ] Định nghĩa rõ mốc bắt đầu và kết thúc của từng metric.
- [ ] Phân biệt TTFT với TTFC theo khả năng quan sát thực tế của adapter.
- [ ] Không dùng `ChatClient.call()` để suy ra thời điểm chunk đầu tiên.
- [ ] Dùng `System.nanoTime()` để đo duration.
- [ ] Bắt đầu timer streaming tại thời điểm subscription thực sự bắt đầu.
- [ ] Đo first non-empty content chunk và chỉ ghi một lần cho mỗi attempt.
- [ ] Phân biệt complete, error, cancel và empty stream.
- [ ] Đo riêng provider call, application request và client-observed latency.
- [ ] Ghi nhận từng attempt, retry, fallback và tool span.
- [ ] Dùng histogram/percentile p50, p95, p99 thay vì chỉ xem trung bình.
- [ ] Tag metrics có cardinality thấp; không dùng prompt hoặc request ID làm tag.
- [ ] Benchmark với workload, model options và điều kiện kết nối tương đương.
- [ ] Kiểm thử complete/error/cancel/empty stream bằng publisher giả lập.
- [ ] Đối chiếu metric với token usage, output length, lỗi và chi phí.

Đo thời gian phản hồi đầu tiên cho biết người dùng phải chờ bao lâu trước khi thấy nội dung; thời gian hoàn tất cho biết toàn bộ luồng cần bao lâu để kết thúc. Trong Spring AI, hãy đo TTFC trên stream ở đúng ranh giới ứng dụng, đo completion theo signal thực tế và bổ sung phép đo phía client khi cần phản ánh trải nghiệm end-to-end. Khi phân biệt rõ các mốc, outcome và từng attempt, đội phát triển có thể tìm đúng nguyên nhân độ trễ và so sánh model/provider công bằng hơn.
