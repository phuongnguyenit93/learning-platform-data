# Phân biệt thời gian đến phần đầu tiên với tổng thời gian xử lý

Khi một ứng dụng Spring Boot dùng streaming để hiển thị câu trả lời dần dần, hai chỉ số quan trọng cần đo là **thời gian đến nội dung đầu tiên** (Time to First Token/Time to First Content, TTFT) và **tổng thời gian xử lý** (total latency). TTFT cho biết người dùng phải chờ bao lâu trước khi nhìn thấy phần trả lời đầu tiên. Tổng thời gian cho biết bao lâu thì toàn bộ luồng hoàn tất. Một request có TTFT thấp vẫn có thể mất nhiều thời gian để sinh xong; ngược lại, request có tổng thời gian tương đối ngắn vẫn có thể tạo cảm giác chậm nếu phần đầu tiên đến muộn.

Trong Spring AI, phương thức streaming thường trả về một luồng phản hồi như Reactor `Flux`. Ứng dụng có thể đo thời điểm nhận chunk đầu tiên và thời điểm luồng kết thúc, sau đó đối chiếu với thời gian người dùng thực sự nhận dữ liệu qua HTTP/SSE. Cần xác định rõ ranh giới đo vì thời gian ở tầng model, tầng ứng dụng và tầng trình duyệt không giống nhau.

## 1. Hai câu hỏi hiệu năng khác nhau

Hãy xem một trợ lý AI đang tạo câu trả lời dài. Nếu hệ thống bắt đầu gửi nội dung sau 700 ms nhưng mất thêm 6 giây để hoàn tất, người dùng có thể đọc ngay phần đầu trong lúc chờ phần còn lại. Nếu hệ thống mất 5 giây mới gửi nội dung đầu tiên rồi hoàn tất sau 5,5 giây, tổng thời gian ngắn hơn nhưng trải nghiệm chờ ban đầu lại kém hơn.

| Chỉ số | Câu hỏi được trả lời | Mốc kết thúc |
|---|---|---|
| TTFT | Bao lâu mới có nội dung đầu tiên? | Chunk đầu tiên có nội dung hiển thị |
| Total latency | Bao lâu thì request/stream hoàn tất? | Sự kiện complete hoặc kết thúc response |
| Inter-chunk latency | Khoảng cách giữa các phần nội dung liên tiếp là bao lâu? | Hai chunk liên tiếp |
| Output throughput | Sau khi bắt đầu sinh, model tạo nội dung nhanh đến mức nào? | Số token chia cho thời gian sinh tương ứng |

TTFT tập trung vào độ trễ ban đầu. Total latency phản ánh thời gian hoàn tất. Inter-chunk latency và throughput giúp giải thích điều gì xảy ra ở giữa hai mốc đó.

## 2. Định nghĩa mốc thời gian

Để so sánh các lần chạy, phải thống nhất thời điểm bắt đầu và kết thúc. Với một lời gọi streaming trong ứng dụng, có thể định nghĩa:

- **t0 – Request start:** thời điểm backend nhận request hoặc bắt đầu xử lý use case.
- **t1 – Model call start:** thời điểm ứng dụng đã chuẩn bị prompt/ngữ cảnh và bắt đầu gọi provider.
- **t2 – First content:** thời điểm ứng dụng nhận chunk đầu tiên có nội dung văn bản.
- **t3 – Stream complete:** thời điểm luồng kết thúc bình thường sau chunk cuối.
- **t4 – Client complete:** thời điểm trình duyệt nhận sự kiện kết thúc hoặc xác định response đã hoàn tất.

Từ đó có các khoảng đo:

\[
\text{TTFT}_{model}=t_2-t_1
\]

\[
\text{TTFT}_{end-to-end}=t_{\text{client-first-content}}-t_{\text{client-submit}}
\]

\[
\text{Total}_{server}=t_3-t_0
\]

\[
\text{Total}_{end-to-end}=t_4-t_{\text{client-submit}}
\]

Nếu chỉ đo từ t1, thời gian truy vấn dữ liệu và chuẩn bị prompt trước khi gọi model không nằm trong TTFT. Nếu đo từ t0, các bước đó được tính vào trải nghiệm của request. Cả hai cách đều hữu ích, nhưng cần đặt tên rõ ràng để không so sánh hai metric có ranh giới khác nhau.

~~~mermaid
flowchart LR
    A["t0: nhận request"] --> B["Truy xuất dữ liệu / tạo prompt"]
    B --> C["t1: gọi model"]
    C --> D["t2: chunk đầu tiên có nội dung"]
    D --> E["Các chunk tiếp theo"]
    E --> F["t3: stream hoàn tất"]
    F --> G["t4: client nhận kết thúc"]
~~~

TTFT không nhất thiết bằng thời gian model bắt đầu tạo token bên trong runtime. Đây là thời gian đo ở một ranh giới quan sát được. Nó có thể bao gồm hàng đợi của provider, xử lý prompt (prefill), bước giải mã đầu tiên, mạng và chuyển đổi của adapter trước khi ứng dụng nhận chunk.

## 3. Phân biệt TTFT, TTFB và thời gian đến token

Các thuật ngữ dễ bị nhầm:

| Thuật ngữ | Định nghĩa thực tế | Lưu ý |
|---|---|---|
| TTFB (Time to First Byte) | Thời gian từ khi bắt đầu request HTTP đến byte phản hồi đầu tiên | Có thể xảy ra trước khi model phát nội dung |
| TTFT (Time to First Token) | Thời gian đến token/nội dung đầu tiên của model theo ranh giới đo đã chọn | Trong ứng dụng, thường đo chunk đầu tiên có nội dung |
| First content latency | Thời gian đến phần nội dung đầu tiên mà client có thể hiển thị | Phụ thuộc flush, proxy, mạng và client |
| Total latency | Thời gian đến khi toàn bộ request hoặc stream kết thúc | Phải nêu rõ đo ở server hay client |

Ví dụ, server có thể gửi HTTP headers hoặc một SSE comment để giữ kết nối trước khi model trả nội dung. TTFB khi đó đã xảy ra, nhưng người dùng vẫn chưa nhìn thấy câu trả lời. Một chunk đầu tiên cũng có thể chỉ chứa metadata hoặc chuỗi rỗng. Khi đo TTFT hướng đến trải nghiệm người dùng, nên chọn **chunk đầu tiên có nội dung thực sự hiển thị**, không đếm heartbeat, header hay chunk rỗng.

Trong một số hệ thống, mỗi chunk không tương ứng với đúng một token. Adapter có thể gom nhiều token thành một chunk hoặc chia nội dung theo cách riêng. Vì vậy, tên “TTFT” thường được dùng theo nghĩa vận hành là thời gian đến phần nội dung đầu tiên; nếu cần đo chính xác token đầu tiên ở runtime, phải dùng telemetry của chính model server.

## 4. Điều gì ảnh hưởng đến TTFT?

TTFT phụ thuộc nhiều giai đoạn trước khi người dùng thấy nội dung:

1. **Xử lý tại ứng dụng:** xác thực, truy xuất dữ liệu, RAG, ghép lịch sử hội thoại và render prompt.
2. **Mạng và gateway:** DNS, TLS, proxy, kết nối tới provider và độ trễ mạng.
3. **Hàng đợi provider:** request chờ tài nguyên hoặc GPU trước khi được xử lý.
4. **Prompt prefill:** model đọc và xử lý prompt đầu vào. Prompt dài thường làm giai đoạn này lâu hơn.
5. **Token đầu tiên:** model thực hiện bước giải mã ban đầu và adapter/provider gửi phần nội dung đầu tiên về ứng dụng.
6. **Buffering:** server, reverse proxy hoặc gateway có thể giữ chunk trước khi chuyển tiếp.

Nếu TTFT tăng, hãy đo từng giai đoạn để tìm nguyên nhân. Không nên kết luận ngay model chậm: RAG truy vấn lâu, prompt quá dài hoặc proxy buffering cũng có thể làm phần đầu tiên đến muộn.

## 5. Điều gì ảnh hưởng đến tổng thời gian?

Total latency bao gồm TTFT và khoảng thời gian cần để sinh phần còn lại. Các yếu tố thường gặp:

- **Độ dài đầu ra:** càng nhiều token cần sinh thì thời gian hoàn tất thường càng tăng.
- **Tốc độ sinh của model:** phụ thuộc model, phần cứng, batching, tải hệ thống và cấu hình runtime.
- **Inter-token latency:** khoảng cách giữa các token/chunk có thể không đều.
- **Tool calling:** nếu model yêu cầu tool, ứng dụng phải thực thi tool, gửi kết quả lại và có thể gọi model thêm một lượt.
- **Backpressure và client chậm:** consumer đọc dữ liệu chậm có thể làm thay đổi thời gian hoàn tất của pipeline.
- **Mạng và truyền tải:** chunk bị buffer, kết nối không ổn định hoặc client xử lý chậm có thể kéo dài thời gian người dùng nhận đủ nội dung.

Với tác vụ không streaming, người dùng thường chỉ nhận response sau khi hoàn tất, nên total latency là chỉ số trải nghiệm chính. Với streaming, TTFT và total latency cần được xem cùng nhau.

## 6. Đo TTFT và total latency bằng Reactor Flux

Trong Spring AI 1.x, `ChatModel.stream(Prompt)` có thể trả về `Flux<ChatResponse>`. Ứng dụng cũng có thể dùng `ChatClient.stream().content()` để nhận các phần nội dung dạng `Flux<String>`.

Ví dụ dưới đây đo thời điểm ứng dụng nhận chunk văn bản đầu tiên và thời điểm luồng kết thúc. Dùng `System.nanoTime()` để đo khoảng thời gian vì đây là đồng hồ đơn điệu phù hợp cho duration; không dùng `System.currentTimeMillis()` để trừ thời gian hiệu năng.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private final ChatClient chatClient;

    public StreamingAnswerService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstContentSeen = new AtomicBoolean(false);

            return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isBlank())
                .doOnNext(chunk -> {
                    if (firstContentSeen.compareAndSet(false, true)) {
                        long ttftNanos = System.nanoTime() - startedAt;
                        long ttftMs = Duration.ofNanos(ttftNanos).toMillis();
                        // Ghi metric TTFT ở ranh giới ứng dụng.
                        System.out.println("ttft_ms=" + ttftMs);
                    }
                })
                .doFinally(signalType -> {
                    long totalNanos = System.nanoTime() - startedAt;
                    long totalMs = Duration.ofNanos(totalNanos).toMillis();
                    // Ghi total duration cùng trạng thái ON_COMPLETE/ON_ERROR/CANCEL.
                    System.out.println(
                        "stream_total_ms=" + totalMs
                        + ", signal=" + signalType);
                });
        });
    }
}
~~~

Một số điểm quan trọng:

- `Flux.defer(...)` tạo mốc thời gian và cờ `firstContentSeen` riêng cho mỗi lần subscribe. Nếu đặt chúng bên ngoài `defer`, nhiều request có thể dùng chung trạng thái và metric bị sai.
- `doOnNext(...)` chỉ ghi TTFT một lần, khi có chunk văn bản không rỗng đầu tiên.
- `doFinally(...)` chạy khi luồng hoàn tất, lỗi hoặc bị hủy. Cần ghi kèm signal để phân biệt một stream thành công với một stream bị client hủy.
- Thời gian ở ví dụ là từ lúc Flux được subscribe đến khi nhận nội dung đầu tiên ở tầng ứng dụng. Nó không bao gồm thời gian controller chuẩn bị request trước khi Flux được subscribe.
- `doFinally` đo vòng đời subscription tại vị trí operator. Nó không tự chứng minh byte cuối đã được trình duyệt render.

Ví dụ dùng `System.out.println` chỉ để minh họa. Ứng dụng thật nên dùng Micrometer hoặc hệ thống metrics/logging có nhãn phù hợp, không ghi nội dung prompt hay chunk chứa dữ liệu nhạy cảm.

## 7. Đo trực tiếp ở ChatModel

Nếu muốn đo sát ranh giới gọi model hơn, có thể bọc `ChatModel.stream(prompt)`:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class MeasuredChatModelCall {

    private final ChatModel chatModel;

    public MeasuredChatModelCall(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            long modelCallStartedAt = System.nanoTime();
            AtomicBoolean firstResponseSeen = new AtomicBoolean(false);

            return chatModel.stream(prompt)
                .doOnNext(response -> {
                    if (firstResponseSeen.compareAndSet(false, true)) {
                        long elapsed = System.nanoTime() - modelCallStartedAt;
                        long millis = Duration.ofNanos(elapsed).toMillis();
                        // Ghi thời gian đến ChatResponse đầu tiên.
                    }
                })
                .doFinally(signal -> {
                    long elapsed = System.nanoTime() - modelCallStartedAt;
                    long millis = Duration.ofNanos(elapsed).toMillis();
                    // Ghi thời gian từ lúc gọi model đến khi Flux kết thúc.
                });
        });
    }
}
~~~

Ví dụ này đo **response đầu tiên** ở abstraction ChatModel. Nếu response đầu tiên không có text hoặc chỉ có metadata, nó chưa chắc là TTFT có nội dung. Muốn đo first content latency, cần kiểm tra output message và chỉ đánh dấu khi nhận text không rỗng. Đồng thời, nếu muốn biết thời gian đến token đầu tiên bên trong model server, cần dùng metric do provider/runtime cung cấp; `ChatModel.stream` chỉ cho biết thời điểm adapter phát response tới ứng dụng.

## 8. Đưa streaming ra HTTP và đo ở client

Nếu controller trả về `Flux`, có thể sử dụng Server-Sent Events (SSE) để gửi từng phần nội dung đến trình duyệt:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingController {

    private final StreamingAnswerService answerService;

    public StreamingController(StreamingAnswerService answerService) {
        this.answerService = answerService;
    }

    @GetMapping(value = "/api/ai/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(@RequestParam String question) {
        return answerService.stream(question)
            .map(chunk -> ServerSentEvent.builder(chunk).event("content").build());
    }
}
~~~

Đây là ví dụ tối giản. API thực tế nên dùng POST nếu câu hỏi dài hoặc chứa dữ liệu nhạy cảm, xác thực người dùng, giới hạn kích thước input và không để dữ liệu cá nhân xuất hiện trong URL. Cần xử lý client disconnect, timeout và lỗi giữa luồng. Hạ tầng reverse proxy cũng phải được cấu hình để không buffer response streaming ngoài ý muốn.

Đo ở backend cho biết khi nào ứng dụng nhận chunk từ Spring AI. Đo ở trình duyệt cho biết khi nào người dùng thật sự nhận được nội dung. Hai thời điểm có thể khác nhau vì server flush, proxy, mạng, SSE parser và cách UI render.

Phía client nên dùng một đồng hồ đơn điệu như `performance.now()` để ghi:

- Thời điểm người dùng gửi câu hỏi.
- Thời điểm nhận SSE event `content` đầu tiên có dữ liệu.
- Thời điểm nhận event kết thúc hoặc stream đóng bình thường.

Không lấy timestamp server trừ timestamp browser vì hai máy có thể lệch đồng hồ. Hãy tính duration độc lập ở mỗi phía, rồi gửi các giá trị duration cùng correlation ID để đối chiếu.

## 9. Inter-chunk latency và tốc độ sinh

Chỉ đo TTFT và total latency vẫn chưa đủ để giải thích chất lượng streaming. Ví dụ, hai request cùng TTFT 500 ms và total 5 giây nhưng một request phát đều đặn, request còn lại có khoảng dừng 2 giây ở giữa. Người dùng sẽ cảm nhận hai luồng rất khác nhau.

**Inter-chunk latency** là thời gian giữa hai chunk có nội dung liên tiếp:

\[
\Delta_i=t_i-t_{i-1}
\]

Có thể theo dõi trung vị và percentile của khoảng cách chunk, số lần ngắt quãng dài và thời gian im lặng lớn nhất. Vì chunk không nhất thiết là một token, hãy gọi metric là inter-chunk latency nếu chưa có bộ đếm token chính xác.

**Output throughput** thường được biểu diễn bằng số token đầu ra trên giây. Một cách ước lượng:

\[
\text{Output tokens/s}=
\frac{\text{Số token đầu ra}}{\text{Thời gian sinh sau nội dung đầu tiên}}
\]

Nếu provider trả usage token đáng tin cậy, có thể dùng số token đầu ra đó. Nếu không, việc đếm token tại ứng dụng cần tokenizer phù hợp với model; đếm ký tự hoặc chunk không tương đương đếm token. Khi đo throughput, cần nói rõ khoảng thời gian bắt đầu/kết thúc và cách tính token.

## 10. Phân tích một request chậm

Giả sử hệ thống ghi nhận:

| Giai đoạn | Thời gian |
|---|---:|
| Nhận request đến khi prompt sẵn sàng | 420 ms |
| Gọi provider đến chunk đầu tiên ở backend | 1.180 ms |
| Từ chunk đầu tiên đến khi model stream hoàn tất | 4.600 ms |
| Từ backend phát chunk cuối đến client nhận kết thúc | 160 ms |

Trong ví dụ này:

- TTFT tính từ lúc gọi provider là 1.180 ms.
- TTFT tính từ lúc nhận request ở backend xấp xỉ 1.600 ms.
- Thời gian model stream ở tầng backend xấp xỉ 5.780 ms.
- Total end-to-end từ lúc nhận request đến client kết thúc xấp xỉ 6.360 ms, chưa tính thời gian người dùng soạn câu hỏi.

Các số liệu chỉ minh họa cách cộng các khoảng đo. Khi triển khai, hãy xác định các khoảng không chồng lặp và dùng cùng ranh giới giữa các lần đo.

Nếu TTFT cao nhưng thời gian sinh sau chunk đầu thấp, hãy điều tra prompt prefill, hàng đợi provider, RAG và mạng. Nếu TTFT tốt nhưng total latency cao, hãy kiểm tra độ dài output, tốc độ sinh, tool calls, backpressure và buffering. Nếu backend có metric tốt nhưng trình duyệt nhận chậm, kiểm tra proxy, flush và mạng giữa server với client.

## 11. Dùng percentile thay vì chỉ nhìn trung bình

Thời gian AI thường biến động theo độ dài prompt, độ dài câu trả lời, model, tải provider và trạng thái mạng. Một giá trị trung bình có thể che giấu những request rất chậm.

Nên theo dõi:

- **p50:** trải nghiệm của request ở giữa phân phối.
- **p90/p95:** phần đuôi phản ánh các request chậm thường gặp.
- **p99:** các trường hợp chậm hiếm nhưng có thể ảnh hưởng lớn đến người dùng.
- Tỷ lệ timeout, error, cancel và stream không có nội dung.

Phân nhóm theo provider, model, use case, độ dài prompt, độ dài output và loại luồng (streaming/non-streaming). Tránh tạo metric label có cardinality cao như user ID, request ID hoặc toàn bộ prompt; dùng correlation ID trong trace/log thay vì làm label cho time series.

## 12. Những lỗi đo lường thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đếm chunk đầu tiên dù nội dung rỗng | TTFT thấp giả tạo | Chỉ ghi nhận chunk có nội dung hiển thị |
| Dùng TTFB thay cho TTFT | Đo header/heartbeat thay vì nội dung model | Định nghĩa riêng HTTP TTFB và first content |
| Đo từ model call nhưng gọi là end-to-end | Bỏ qua RAG, prompt build và xử lý backend | Đặt tên metric theo đúng mốc bắt đầu |
| Dùng `currentTimeMillis()` để đo duration | Có thể bị ảnh hưởng bởi thay đổi đồng hồ hệ thống | Dùng `System.nanoTime()` ở JVM |
| Coi mỗi chunk là một token | Throughput sai khi adapter gom hoặc chia chunk | Dùng usage/tokenizer phù hợp hoặc ghi inter-chunk |
| Không phân biệt complete, error và cancel | Stream bị hủy bị tính như thành công | Ghi terminal signal cùng duration |
| Đo chỉ một request | Bỏ qua biến thiên tải và tail latency | Chạy nhiều lần và báo percentile |
| So sánh hai provider với prompt khác nhau | Kết luận không công bằng | Giữ input, prompt và điều kiện thử nghiệm tương đương |

## 13. Quy trình benchmark streaming

Để so sánh model hoặc provider, hãy chuẩn bị một quy trình có kiểm soát:

1. Chọn tập câu hỏi đại diện, gồm prompt ngắn/dài và output ngắn/dài.
2. Giữ nguyên nội dung prompt, dữ liệu truy xuất và giới hạn output giữa các lần thử.
3. Ghi TTFT tại tầng backend và client nếu cần đánh giá trải nghiệm thực tế.
4. Ghi total latency, inter-chunk latency, output token count và trạng thái kết thúc.
5. Chạy đủ số lần để tính p50, p95, p99; tách kết quả theo model và loại tác vụ.
6. Ghi lại model ID, cấu hình, thời điểm, phiên bản prompt và tải thử nghiệm.
7. So sánh chất lượng đầu ra cùng với tốc độ; model nhanh nhưng không đáp ứng chất lượng không phải lựa chọn tốt.

Không nên chạy benchmark gây tải lớn trên production nếu chưa có kế hoạch và giới hạn phù hợp. Dùng môi trường staging hoặc cửa sổ thử nghiệm được kiểm soát, đồng thời lưu ý quota và chi phí của provider.

## 14. Nguyên tắc cải thiện

- Nếu TTFT cao, xem xét rút gọn prompt, tối ưu truy xuất, giảm số lượt gọi trước model và kiểm tra hàng đợi/network.
- Nếu total latency cao, xem xét giới hạn độ dài output, chọn model phù hợp, giảm vòng tool call không cần thiết và đo tốc độ sinh.
- Nếu chunk đến không đều, kiểm tra provider, buffering, backpressure và đường truyền SSE.
- Nếu metric backend tốt nhưng người dùng vẫn chờ, đo tại client và kiểm tra reverse proxy, flush, mạng và render UI.
- Nếu cần độ tin cậy, không đánh đổi chất lượng đầu ra chỉ để giảm latency; đánh giá đồng thời chất lượng, chi phí và tốc độ.

TTFT và total latency mô tả hai phần khác nhau của trải nghiệm streaming. TTFT cho biết khi nào người dùng bắt đầu thấy nội dung; total latency cho biết khi nào toàn bộ câu trả lời hoàn tất. Khi đo thêm inter-chunk latency, throughput và các mốc ở cả backend lẫn client, đội ngũ có thể xác định đúng nút thắt và cải thiện streaming trong ứng dụng Spring AI dựa trên số liệu thay vì cảm giác.
