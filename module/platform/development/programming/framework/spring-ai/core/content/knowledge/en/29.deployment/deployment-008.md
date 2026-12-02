# Kiểm tra chất lượng, chi phí và lỗi sau triển khai

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Xác định các chỉ số cần theo dõi sau khi đưa tính năng Spring AI lên staging hoặc production.
- Đánh giá chất lượng đầu ra bằng bộ dữ liệu chuẩn, kiểm tra nghiệp vụ và tín hiệu từ người dùng.
- Theo dõi token usage, chi phí model, chi phí retry và chi phí theo tenant hoặc tác vụ.
- Đo latency, throughput, availability, timeout, rate limit và lỗi provider.
- Thu thập quan sát bằng Spring Boot Actuator, Micrometer và metadata từ `ChatResponse`.
- So sánh release mới với baseline bằng canary và tiêu chí promote/rollback.
- Thiết lập cảnh báo có ngưỡng, tránh alert noise và bảo vệ dữ liệu nhạy cảm trong telemetry.
- Xây dựng runbook để điều tra sự cố chất lượng, chi phí hoặc độ tin cậy sau triển khai.

## Vì sao phải kiểm tra sau triển khai?

Một ứng dụng có thể build thành công, khởi động được và vượt qua integration test nhưng vẫn hoạt động kém khi có traffic thực tế. Model có thể trả lời sai với cách diễn đạt của người dùng thật, provider có thể tăng latency theo giờ cao điểm, token usage có thể cao hơn dự kiến hoặc retry có thể làm chi phí tăng nhanh.

Với Spring AI, kết quả phụ thuộc nhiều thành phần: provider/model, prompt, model options, tool definitions, dữ liệu RAG, output schema và logic hậu xử lý. Một thay đổi nhỏ ở bất kỳ thành phần nào cũng có thể ảnh hưởng chất lượng hoặc chi phí.

Kiểm tra sau triển khai cần trả lời ba nhóm câu hỏi:

- **Chất lượng:** tính năng có giải quyết đúng nhiệm vụ, tuân thủ chính sách và tạo output có thể sử dụng không?
- **Chi phí:** mỗi tác vụ tốn bao nhiêu, phần nào tạo chi phí và mức sử dụng có nằm trong ngân sách không?
- **Độ tin cậy:** request có hoàn thành đúng hạn không, lỗi đến từ ứng dụng hay provider, và hệ thống phục hồi ra sao?

Không nên chỉ theo dõi uptime của ứng dụng. Một endpoint có thể trả HTTP 200 trong khi model liên tục tạo nội dung sai, thiếu căn cứ hoặc không đúng schema. Ngược lại, một số request có thể thất bại do input không hợp lệ mà không phản ánh provider đang gặp sự cố. Cần đo cả tín hiệu kỹ thuật và kết quả nghiệp vụ.

## Xây dựng bộ chỉ số vận hành

Một bộ chỉ số ban đầu có thể chia thành bốn nhóm:

| Nhóm | Chỉ số tiêu biểu | Câu hỏi cần trả lời |
|---|---|---|
| Chất lượng | Task success, groundedness, schema validity, refusal correctness, user feedback. | Model có tạo kết quả hữu ích và an toàn không? |
| Chi phí | Input/output tokens, cost per request, cost per successful task, retry cost. | Tác vụ nào tốn kém và chi phí có tăng bất thường không? |
| Hiệu năng | Latency p50/p95/p99, time to first token, throughput, queue time. | Người dùng phải chờ bao lâu và hệ thống chịu được tải nào? |
| Độ tin cậy | Error rate, timeout, rate limit, retry, fallback, cancellation. | Request thất bại ở đâu và hệ thống phục hồi thế nào? |

Các metric nên có chiều phân tích phù hợp như task, provider, model, release và môi trường. Tránh đưa prompt, user ID thô, conversation ID hoặc nội dung tài liệu vào metric labels vì gây rò rỉ dữ liệu và cardinality rất cao.

## Định nghĩa SLI và SLO cho tính năng AI

SLI (Service Level Indicator) là chỉ số đo trải nghiệm hoặc độ tin cậy. SLO (Service Level Objective) là mục tiêu đặt ra cho chỉ số đó trong một cửa sổ thời gian.

Ví dụ, một tính năng hỗ trợ khách hàng có thể định nghĩa:

- Tỷ lệ request hợp lệ nhận được phản hồi hoàn chỉnh trong 10 giây.
- Tỷ lệ lỗi do hệ thống/provider dưới một ngưỡng trong 7 ngày.
- Tỷ lệ structured output vượt qua validation.
- Tỷ lệ câu trả lời có nguồn hỗ trợ trong bộ đánh giá hoặc quy trình review.
- Chi phí trung vị và p95 trên mỗi tác vụ thành công.

Các con số mục tiêu phải dựa trên nhu cầu sản phẩm và dữ liệu đo thực tế. Không chọn một SLO latency chung cho mọi tác vụ: chat ngắn, xử lý tài liệu dài và speech generation có đặc tính khác nhau.

Phân biệt lỗi do người dùng với lỗi dịch vụ. Ví dụ, request bị từ chối vì thiếu trường bắt buộc có thể được tính vào input validation metric, nhưng không nên tự động tính là provider availability failure.

## Đánh giá chất lượng đầu ra

### Dùng evaluation dataset có phiên bản

Trước khi phát hành, chuẩn bị một tập dữ liệu đánh giá đại diện cho nhiệm vụ. Mỗi mẫu nên có:

- Input đã được phép sử dụng cho đánh giá.
- Ngữ cảnh hoặc tài liệu tham chiếu nếu là RAG.
- Kết quả kỳ vọng, tiêu chí chấp nhận hoặc rubric đánh giá.
- Nhãn trường hợp biên: thiếu dữ liệu, mơ hồ, prompt injection, ngôn ngữ khác hoặc input lỗi.
- Version của dataset, prompt, model profile và output schema.

Không chỉ chọn các ví dụ dễ. Tập đánh giá nên phản ánh cách người dùng thật đặt câu hỏi, cách họ viết sai chính tả, dùng từ rút gọn, trộn ngôn ngữ hoặc cung cấp thông tin thiếu.

### Chọn metric theo loại tác vụ

| Tác vụ | Cách đánh giá phù hợp |
|---|---|
| Phân loại | Accuracy, precision, recall, F1 và confusion matrix. |
| Trích xuất dữ liệu | Tỷ lệ parse hợp lệ, exact match hoặc field-level precision/recall. |
| Tóm tắt | Độ bao phủ ý chính, tính đúng sự thật, không thêm thông tin không có nguồn. |
| RAG question answering | Retrieval recall@k, groundedness, citation correctness và answer relevance. |
| Structured output | Schema validity, business validation và tỷ lệ field hợp lệ. |
| Tool calling | Tool selection accuracy, argument validity, authorization result và side-effect correctness. |
| Speech/transcription | Word error rate hoặc metric phù hợp, cùng kiểm tra tên riêng và thuật ngữ. |

Một metric duy nhất hiếm khi đủ. Ví dụ, output JSON parse được chưa chắc các giá trị bên trong đúng; câu trả lời có citation chưa chắc citation thực sự hỗ trợ kết luận.

### Kiểm tra thủ công và model-based grading

Human review cần thiết cho các tác vụ có rủi ro cao hoặc tiêu chí khó tự động hóa. Có thể dùng grader hoặc LLM-as-a-judge để sàng lọc số lượng lớn, nhưng cần:

- Xây rubric rõ và cố định giữa các release.
- Kiểm tra độ đồng thuận của grader với người đánh giá.
- Đánh giá sai lệch theo ngôn ngữ, chủ đề và nhóm input.
- Không dùng cùng một model làm nguồn chân lý duy nhất cho chính nó.
- Lưu mẫu để review lại khi metric tự động thay đổi bất thường.

Không coi điểm judge là bằng chứng tuyệt đối. Dùng nhiều tín hiệu và kiểm tra thủ công trên mẫu có chiến lược.

## Theo dõi chất lượng online

Offline evaluation không thể bao phủ mọi input production. Sau triển khai, cần kết hợp các tín hiệu online:

- Tỷ lệ người dùng chấp nhận câu trả lời mà không cần sửa.
- Tỷ lệ yêu cầu tạo lại, hỏi lại hoặc chuyển sang nhân viên hỗ trợ.
- Tỷ lệ output structured bị validation từ chối.
- Tỷ lệ RAG không tìm được nguồn phù hợp.
- Tỷ lệ phản hồi bị đánh dấu sai, không hữu ích hoặc vi phạm chính sách.
- Tỷ lệ tool call bị backend từ chối do quyền hoặc tham số không hợp lệ.
- Kết quả kiểm tra mẫu định kỳ bằng người đánh giá.

Feedback người dùng có thể thiên lệch: người dùng thường chỉ phản hồi khi có vấn đề hoặc khi họ rất hài lòng. Hãy xem feedback là một tín hiệu, không phải mẫu đại diện hoàn hảo.

Không yêu cầu người dùng cung cấp dữ liệu nhạy cảm trong feedback. Nếu lưu câu trả lời hoặc prompt để review, cần mục đích, quyền truy cập và retention rõ ràng.

## Theo dõi model, prompt và release

Mọi metric cần có khả năng liên kết với release đã tạo ra request. Nên ghi metadata:

- `releaseId` của AI release.
- Provider và model ID; model revision/deployment nếu provider cung cấp.
- Prompt version và digest.
- Options profile/version.
- Toolset và output schema version.
- Retrieval/index version nếu dùng RAG.
- Environment và route (primary/fallback/canary).

Không ghi toàn bộ prompt hoặc dữ liệu người dùng vào metric label. Có thể gắn release ID vào trace/span hoặc log có phân quyền. Một request nên chốt release ngay khi bắt đầu để các bước trong cùng workflow không vô tình dùng cấu hình khác nhau.

## Đo token usage và chi phí

### Lấy usage từ ChatResponse

Với các adapter cung cấp usage metadata, Spring AI cho phép đọc thông tin usage từ `ChatResponse`:

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

String answer = response.getResult().getOutput().getText();
var metadata = response.getMetadata();
var usage = metadata.getUsage();

if (usage != null) {
    Integer inputTokens = usage.getPromptTokens();
    Integer outputTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}
```

Đây là cách truy cập phổ biến trong các phiên bản Spring AI có `ChatResponseMetadata` và `Usage`; kiểu số, nullability và mức độ hỗ trợ phụ thuộc phiên bản/adapter. Một số provider không trả đủ usage hoặc có cách tính riêng. Không thay giá trị thiếu bằng 0 mà không ghi nhận rằng metadata không có.

Với streaming, usage có thể chỉ xuất hiện ở chunk cuối hoặc không được adapter/provider cung cấp theo cùng cách với response hoàn chỉnh. Hãy kiểm tra contract của provider và tránh cộng usage lặp nếu metadata cuối được phát lại trong nhiều event.

### Ước tính chi phí

Nếu bảng giá quy định đơn giá theo một triệu token, có thể ước tính:

\[
Cost = \frac{InputTokens \times InputRate + OutputTokens \times OutputRate}{1{,}000{,}000}
\]

Trong đó `InputRate` và `OutputRate` là đơn giá theo triệu token của model và thời điểm tính. Công thức thực tế có thể cần bổ sung cached input tokens, reasoning tokens, image/audio units, batch discount, region hoặc các loại phí khác theo provider.

Không hardcode giá vào code nghiệp vụ. Quản lý bảng giá theo version và ngày hiệu lực để có thể đối soát chi phí lịch sử. Giá niêm yết có thể thay đổi; chi phí ước tính từ token usage không thay thế hóa đơn provider.

### Đo chi phí theo đơn vị nghiệp vụ

Chi phí trên mỗi request không đủ để so sánh các workflow khác nhau. Nên theo dõi:

- Cost per request.
- Cost per successful task.
- Cost per document/page/audio minute đã xử lý.
- Cost theo tenant hoặc product feature.
- Chi phí do retry/fallback.
- Tỷ lệ request vượt budget hoặc token limit.

Ví dụ, model A có thể rẻ hơn trên mỗi request nhưng cần nhiều lần gọi hơn hoặc có tỷ lệ output bị validation lỗi cao hơn. Chi phí trên mỗi tác vụ hoàn tất thường phản ánh hiệu quả tốt hơn.

## Quản lý ngân sách và giới hạn chi phí

Đặt giới hạn theo nhiều tầng:

- Max input/output tokens cho mỗi request.
- Giới hạn số lần model call trong một workflow.
- Giới hạn retry và số provider fallback.
- Quota theo user/tenant và task.
- Ngân sách theo ngày/tháng hoặc theo release.
- Giới hạn concurrency để tránh burst usage.
- Ngưỡng cảnh báo khi chi phí dự kiến vượt baseline.

Khi gần đạt budget, hệ thống có thể giảm độ dài context, chọn model profile rẻ hơn nếu policy cho phép, chuyển tác vụ dài sang job nền hoặc từ chối request mới với thông báo phù hợp. Không tự động hạ model trong một workflow nếu điều đó làm mất capability bắt buộc hoặc vi phạm chính sách dữ liệu.

Đối với tác vụ nhiều bước, ghi nhận usage của từng model call. Tổng usage của job là tổng các attempt thực sự đã gửi, kể cả attempt timeout có thể đã được provider xử lý. Không chỉ tính token của response cuối cùng.

## Theo dõi latency và throughput

Đo latency theo từng giai đoạn:

\[
T_{total}=T_{queue}+T_{preprocess}+T_{provider}+T_{postprocess}+T_{delivery}
\]

Các chỉ số nên có:

- **Queue time:** thời gian chờ trước khi worker xử lý.
- **Time to first token (TTFT):** thời gian đến chunk đầu tiên nếu dùng streaming.
- **Provider latency:** thời gian gọi provider.
- **End-to-end latency:** từ lúc nhận request đến khi có kết quả hoàn chỉnh.
- **Throughput:** số request hoặc task hoàn tất trên một đơn vị thời gian.
- **Concurrency:** số request/job đang chạy đồng thời.
- **Cancellation rate:** tỷ lệ request bị hủy trước khi hoàn tất.

Theo dõi p50, p95 và p99 thay vì chỉ nhìn average. Một số request rất chậm có thể bị che khuất trong giá trị trung bình. Tách metric theo task và model profile vì một tác vụ tóm tắt tài liệu dài không thể so sánh trực tiếp với chat ngắn.

Với streaming, TTFT quan trọng với trải nghiệm ban đầu nhưng không thể thay thế total latency. Một stream có thể bắt đầu nhanh rồi bị treo hoặc mất nhiều thời gian để hoàn tất.

## Phân loại lỗi sau triển khai

Không gom mọi lỗi thành một `ai_error_total`. Phân loại theo nguồn và khả năng phục hồi:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Input validation | Payload rỗng, file sai định dạng, vượt giới hạn. | Trả lỗi 4xx phù hợp; không retry provider. |
| Authentication/authorization | API key sai, user không có quyền. | Sửa credentials hoặc quyền; không retry mù. |
| Rate limit/quota | Provider trả 429 hoặc quota exceeded. | Theo dõi quota, backoff và giới hạn concurrency. |
| Provider/server | Lỗi 5xx hoặc service unavailable. | Retry/failover có giới hạn theo policy. |
| Network/timeout | DNS, TLS, connection reset hoặc request timeout. | Phân biệt kết quả không xác định với lỗi chắc chắn thất bại. |
| Capability mismatch | Model không hỗ trợ tool, modality hoặc response format. | Chọn route phù hợp hoặc trả lỗi cấu hình. |
| Output validation | JSON sai schema hoặc field nghiệp vụ không hợp lệ. | Ghi nhận chất lượng; không tự coi là provider outage. |
| Business failure | Dữ liệu không đủ, operation bị từ chối. | Trả trạng thái nghiệp vụ rõ ràng. |
| Cancellation | Client hoặc user yêu cầu hủy. | Ghi nhận cancellation, không tính như provider failure. |

Ghi lại provider error code và exception category đã chuẩn hóa. Tránh chỉ phân loại theo message string vì nội dung thông báo có thể thay đổi.

## Retry, fallback và chi phí sau sự cố

Retry và failover có thể cải thiện availability nhưng làm tăng chi phí và latency. Sau triển khai, theo dõi:

- Số attempt trên mỗi request/job.
- Tỷ lệ retry theo loại lỗi.
- Tỷ lệ fallback theo provider/model.
- Chi phí ước tính của các attempt bị timeout hoặc mất response.
- Tỷ lệ request thành công sau retry.
- Số request bị dừng do hết deadline hoặc budget.

Timeout sau khi gửi request không chứng minh provider chưa xử lý. Nếu provider không hỗ trợ tra cứu hoặc idempotency cho generation, attempt có thể đã bị tính phí dù ứng dụng không nhận response. Ghi nhận trạng thái `UNKNOWN` khi cần và không retry vô hạn.

Nếu fallback rate tăng đột ngột, điều tra provider chính, quota, DNS, network hoặc cấu hình timeout. Không chỉ tăng số lần retry vì có thể tạo retry storm.

## Tích hợp quan sát bằng Spring Boot Actuator và Micrometer

Spring Boot Actuator cung cấp endpoint vận hành; Micrometer cung cấp abstraction metric để xuất dữ liệu sang hệ thống monitoring.

Các dependency thường dùng gồm Actuator và registry phù hợp với nền tảng quan sát của tổ chức. Ví dụ cấu hình:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Tên endpoint và cách expose phụ thuộc dependency registry. Không expose endpoint metrics hoặc health details công khai nếu chưa có authentication/network controls. Với Prometheus, cần thêm registry tương ứng và cấu hình scrape ở hệ thống monitoring.

### Tạo metric ứng dụng

Ví dụ dùng `MeterRegistry` để ghi nhận số request và thời gian xử lý:

```java
@Component
public class AiRequestMetrics {

    private final Counter completed;
    private final Counter failed;
    private final Timer latency;

    public AiRequestMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("app.ai.requests")
            .tag("outcome", "success")
            .register(registry);
        this.failed = Counter.builder("app.ai.requests")
            .tag("outcome", "failure")
            .register(registry);
        this.latency = Timer.builder("app.ai.request.duration")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void recordSuccess() {
        completed.increment();
    }

    public void recordFailure() {
        failed.increment();
    }

    public Timer latency() {
        return latency;
    }
}
```

Đây là ví dụ metric tối giản. Trong production, nên dùng tag có cardinality thấp như task, provider, model profile, release channel và outcome. Không tag theo prompt, request ID, conversation ID hoặc user ID thô. Dùng Timer.Sample hoặc `Timer.record(...)` quanh đoạn xử lý để đo thời gian thực tế; bảo đảm ghi metric trong cả nhánh thành công, lỗi và cancellation.

### Spring AI observations

Spring AI tích hợp observation cho một số abstraction như `ChatClient` và model tùy phiên bản/adapter. Khi cấu hình observation và tracing đúng cách, ứng dụng có thể thu thập thông tin về operation, model, usage và latency.

Kiểm tra tài liệu của release Spring AI đang dùng để biết observation convention và property hỗ trợ. Không tự giả định mọi provider trả đủ token usage hoặc mọi nội dung prompt đều được ghi vào trace. Tránh bật tùy chọn include prompt/response trong production nếu dữ liệu có thể chứa thông tin cá nhân, bí mật hoặc nội dung nội bộ.

Nên dùng observation để liên kết các span theo luồng:

```text
HTTP request
  └─ AI application operation
       ├─ retrieval
       ├─ ChatClient / ChatModel call
       ├─ output validation
       └─ result persistence
```

Nhờ trace ID, có thể phân biệt thời gian retrieval, provider call và post-processing mà không cần ghi toàn bộ nội dung người dùng.

## Thiết kế dashboard

Một dashboard vận hành hữu ích nên có các khu vực:

### Chất lượng

- Tỷ lệ task success và output validation.
- Feedback tiêu cực, regenerate và human handoff.
- Retrieval no-result và groundedness sample.
- Kết quả evaluation theo release.

### Chi phí

- Input/output tokens theo provider/model.
- Chi phí ước tính theo task và tenant đã giả danh hóa.
- Cost per successful task.
- Retry/fallback usage và budget consumption.

### Hiệu năng

- Request rate và active concurrency.
- Latency p50/p95/p99.
- TTFT và total duration cho streaming.
- Queue depth và queue wait cho job nền.

### Độ tin cậy

- Error rate theo nhóm.
- Timeout, 429, 5xx và authentication failure.
- Retry/fallback rate.
- Circuit breaker state và cancellation.

Cho phép lọc theo environment, task, provider, model profile và release. Không tạo dashboard hiển thị nội dung prompt hoặc response cho mọi người vận hành nếu không có quyền phù hợp.

## Canary và so sánh với baseline

Khi triển khai model hoặc prompt mới, giữ lại baseline để so sánh. Canary nên được theo dõi ít nhất các nhóm:

- Chất lượng task và schema validity.
- p95/p99 latency.
- Cost per successful task.
- Error, timeout và retry rate.
- Feedback người dùng và tỷ lệ chuyển nhân viên.

Không promote chỉ vì latency giảm nếu chất lượng hoặc groundedness giảm. Cũng không rollback chỉ vì một vài output khác biệt ngẫu nhiên; dùng tập mẫu đủ lớn, tiêu chí đã định nghĩa và khoảng thời gian quan sát phù hợp.

Có thể đặt guardrail trước khi rollout:

- Không tăng đáng kể lỗi output schema.
- Không giảm chất lượng dưới ngưỡng chấp nhận.
- Không vượt ngân sách chi phí.
- Không tăng p95 latency vượt giới hạn sản phẩm.
- Không xuất hiện lỗi quyền truy cập hoặc rò rỉ dữ liệu.

Các ngưỡng phải được hiệu chỉnh theo use case. Bất kỳ dấu hiệu cross-tenant leakage hoặc lộ secret nào cũng cần xử lý như sự cố bảo mật, không chờ đủ mẫu thống kê.

## Alerting có hành động rõ ràng

Alert nên gắn với tác động và hướng xử lý, không chỉ thông báo một metric tăng nhẹ.

Ví dụ alert:

| Điều kiện | Ý nghĩa | Hành động đầu tiên |
|---|---|---|
| Provider 5xx tăng nhanh | Provider hoặc network có thể gặp sự cố. | Kiểm tra provider status, network và fallback policy. |
| 429 tăng liên tục | Quota hoặc concurrency vượt mức. | Kiểm tra quota, request rate và retry behavior. |
| Cost per task vượt budget | Prompt/context quá dài, model profile hoặc retry thay đổi. | Phân tích usage theo task và release. |
| Output validation giảm | Prompt/model/schema không còn tương thích. | Tạm dừng rollout và kiểm tra sample lỗi. |
| p95 latency vượt SLO | Provider chậm, queue dài hoặc preprocessing nghẽn. | Tách thời gian theo stage và kiểm tra concurrency. |
| Fallback rate tăng | Primary provider hoặc route không ổn định. | Kiểm tra circuit breaker, lỗi primary và tải fallback. |
| Cross-tenant access được phát hiện | Có nguy cơ rò rỉ dữ liệu. | Chặn đường truy cập liên quan và kích hoạt quy trình incident. |

Kết hợp rate và duration. Một lỗi đơn lẻ có thể không đáng báo động; một tỷ lệ lỗi cao kéo dài mới cần paging. Với sự cố bảo mật hoặc chi phí vượt ngưỡng nghiêm trọng, dùng cảnh báo tức thời theo chính sách tổ chức.

## Quy trình điều tra sau triển khai

Khi một metric bất thường, hãy thực hiện theo trình tự:

1. Xác định thời điểm bắt đầu và release/model/prompt vừa thay đổi.
2. Xác định phạm vi ảnh hưởng: task, tenant, provider, region hoặc loại input.
3. Kiểm tra request rate, concurrency, queue depth và latency theo stage.
4. Phân loại lỗi: validation, auth, rate limit, provider, network, output hay business.
5. Kiểm tra usage/token và retry/fallback để tìm nguyên nhân tăng chi phí.
6. Lấy một mẫu request đã được phép review, dùng request ID/trace ID để truy vết.
7. So sánh output với baseline và evaluation dataset.
8. Quyết định giảm traffic, tắt feature flag, chuyển route hoặc rollback release.
9. Ghi lại tác động, nguyên nhân, biện pháp khắc phục và việc cần làm tiếp.

Không bắt đầu bằng cách bật log toàn bộ prompt/response trên production. Dùng metadata và trace trước; chỉ xem nội dung khi có quyền, mục đích và quy trình bảo vệ dữ liệu phù hợp.

## Runbook cho các sự cố thường gặp

### Chi phí tăng đột ngột

- So sánh input/output tokens theo task, model và release.
- Kiểm tra prompt/context có dài hơn không, RAG có trả quá nhiều chunk không.
- Kiểm tra retry, fallback và job chạy trùng.
- Xem model profile hoặc bảng giá có thay đổi không.
- Áp dụng token limit, quota hoặc giảm concurrency nếu cần.

### Chất lượng câu trả lời giảm

- So sánh prompt digest, model revision và options với baseline.
- Kiểm tra retrieval top-k, index freshness, chunking và ACL filter.
- Lấy mẫu output đã được phép review và phân loại lỗi.
- Chạy lại evaluation dataset trên release hiện tại và release trước.
- Canary rollback hoặc chuyển active release nếu vượt guardrail.

### Timeout hoặc rate limit tăng

- Tách queue time khỏi provider latency.
- Kiểm tra concurrency, request rate, quota và `Retry-After`.
- Xem circuit breaker/fallback có hoạt động đúng không.
- Kiểm tra retry storm và tổng deadline.
- Giảm tải hoặc chuyển provider theo policy đã phê duyệt.

### Structured output lỗi

- Kiểm tra schema version, prompt version và response format.
- Theo dõi finish reason và token limit; output có thể bị cắt khi chạm giới hạn.
- Xem lỗi parse và field validation theo nhóm.
- Không đưa output sai schema vào side effect.
- Rollback prompt/schema/model nếu lỗi xuất hiện sau release mới.

## Bảo vệ dữ liệu trong telemetry

Prompt, transcript, tài liệu RAG, output và tool arguments có thể chứa dữ liệu nhạy cảm. Quan sát hệ thống không được trở thành một kênh rò rỉ mới.

Nguyên tắc:

- Không log API key, authorization header, token hoặc signed URL.
- Không ghi prompt/response đầy đủ mặc định.
- Dùng ID giả danh hóa cho tenant/user nếu cần phân tích.
- Không đặt nội dung người dùng làm metric label.
- Phân quyền dashboard, trace viewer và log search.
- Đặt retention theo loại dữ liệu và mục đích vận hành.
- Audit việc truy cập mẫu dữ liệu nhạy cảm.
- Mask hoặc redact dữ liệu trước khi gửi telemetry ra hệ thống ngoài.

Nếu cần lưu sample output để đánh giá, dùng dataset có quyền sử dụng, loại bỏ thông tin không cần thiết và đặt thời hạn xóa. Không dùng log production làm training/evaluation dataset mặc định.

## Kiểm thử khả năng quan sát

Trước khi phát hành, kiểm tra:

1. Thành công và thất bại đều tạo metric đúng.
2. Latency được ghi cả khi exception hoặc cancellation.
3. Usage metadata được đọc khi adapter cung cấp và đánh dấu thiếu khi không có.
4. Retry và fallback được tính thành attempt riêng.
5. Release ID, provider và model profile có thể truy vết qua log/trace.
6. Metric labels không chứa user ID thô hoặc nội dung prompt.
7. Actuator endpoints được bảo vệ và chỉ expose theo môi trường.
8. Dashboard phân biệt task và provider.
9. Alert có runbook và người nhận phù hợp.
10. Canary có baseline và tiêu chí rollback rõ ràng.

Có thể dùng mock provider để phát response có usage, response thiếu usage, timeout, 429 và 5xx. Test instrumentation không cần gọi model thật trong mọi lần build.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dashboard chỉ có HTTP status | Chưa đo chất lượng và usage ở tầng AI. | Thêm task outcome, schema validity, tokens và provider metadata. |
| Chi phí thực tế cao hơn dashboard | Bỏ qua retry/timeout hoặc usage không đầy đủ. | Ghi từng attempt và đối soát với provider billing. |
| Average latency tốt nhưng người dùng vẫn thấy chậm | Tail latency p95/p99 cao. | Theo dõi percentile và tách stage. |
| Model mới có nhiều response hợp lệ nhưng chất lượng thấp | Chỉ đo schema parse, không đo correctness/groundedness. | Bổ sung evaluation theo task và review mẫu. |
| Alert quá nhiều | Ngưỡng thiếu cửa sổ thời gian hoặc không phân biệt lỗi input. | Dùng rate, duration, severity và phân loại lỗi. |
| Trace chứa prompt nhạy cảm | Bật include prompt/response hoặc log body. | Tắt nội dung, redact và giới hạn quyền truy cập. |
| Không xác định release gây lỗi | Thiếu model/prompt/options version metadata. | Gắn release ID và model profile vào mỗi request. |
| Canary không phát hiện hồi quy | Mẫu nhỏ hoặc không có baseline đại diện. | Dùng evaluation dataset và ngưỡng promote/rollback. |

## Checklist sau triển khai

- [ ] Có SLI/SLO riêng cho từng loại tác vụ AI.
- [ ] Có evaluation dataset và baseline được version hóa.
- [ ] Theo dõi chất lượng, groundedness và schema validity.
- [ ] Ghi model/provider, prompt version và release ID.
- [ ] Đọc usage metadata khi có và đánh dấu trường hợp thiếu.
- [ ] Tính cost per request và cost per successful task.
- [ ] Theo dõi retry/fallback như các attempt riêng.
- [ ] Đo latency p50/p95/p99, TTFT và queue time khi phù hợp.
- [ ] Phân loại lỗi input, auth, quota, provider, network và output.
- [ ] Có dashboard, alert và runbook.
- [ ] Canary có guardrail và phương án rollback.
- [ ] Actuator, metrics và tracing được bảo vệ.
- [ ] Không log prompt, response hoặc secret nhạy cảm mặc định.
- [ ] Có test cho instrumentation và các tình huống lỗi provider.

## Ghi nhớ

- Theo dõi sau triển khai phải bao gồm chất lượng, chi phí, hiệu năng và độ tin cậy; uptime đơn thuần không đủ.
- Dùng evaluation dataset có phiên bản và metric phù hợp với từng tác vụ; kết hợp tự động, human review và tín hiệu người dùng.
- Đọc token usage từ `ChatResponse` khi adapter cung cấp, nhưng không giả định mọi provider trả đầy đủ metadata.
- Tính cost theo model, loại token và bảng giá có version; đối soát với billing thực tế.
- Đo latency theo stage và percentile, không chỉ average.
- Phân loại lỗi để không retry lỗi input hoặc authentication như lỗi provider tạm thời.
- Ghi retry/fallback riêng vì chúng ảnh hưởng latency và chi phí.
- Dùng Actuator, Micrometer và Spring AI observations theo phiên bản; bảo vệ endpoint và telemetry.
- Canary cần baseline và guardrail về chất lượng, cost, latency, reliability và bảo mật.
- Không để prompt, response, secret hoặc dữ liệu cá nhân bị lộ qua log, trace, metric hay dashboard.
