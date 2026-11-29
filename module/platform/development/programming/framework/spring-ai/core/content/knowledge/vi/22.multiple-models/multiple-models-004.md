# Chọn mô hình theo tác vụ, khả năng và ngân sách

Một ứng dụng Spring AI có thể dùng nhiều model cùng lúc. Tác vụ phân loại ngắn thường cần phản hồi nhanh và chi phí thấp; phân tích tài liệu dài cần context window lớn hơn; hỏi đáp dựa trên ảnh cần model có khả năng vision; sinh embedding và sinh ảnh lại cần các abstraction chuyên biệt. Dùng một model cho tất cả tác vụ có thể làm tăng chi phí, độ trễ hoặc khiến một số tính năng không được hỗ trợ.

Chiến lược nhiều model bắt đầu bằng việc mô tả yêu cầu của từng tác vụ, sau đó chọn model đáp ứng capability, chất lượng, giới hạn context, độ trễ, ngân sách và chính sách dữ liệu. Spring AI cung cấp các abstraction như `ChatModel`, `EmbeddingModel`, `ImageModel` và `ModerationModel`; ứng dụng có thể cấu hình nhiều bean/provider rồi định tuyến tới model phù hợp qua service hoặc policy riêng.

Bài học này trình bày cách lập capability matrix, thiết kế routing policy, cấu hình nhiều model trong Spring Boot, xử lý fallback và giới hạn chi phí, cùng cách đánh giá lựa chọn model dựa trên dữ liệu thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao ứng dụng có thể cần nhiều model hoặc nhiều provider.
- Phân biệt loại model và capability của từng model.
- Xây dựng capability matrix theo tác vụ.
- Cân bằng chất lượng, latency, context window, độ ổn định và chi phí.
- Cấu hình nhiều model/`ChatClient` bằng Spring Boot và `@Qualifier`.
- Định tuyến request theo tác vụ và constraint đã được backend xác thực.
- Thiết kế fallback, retry, circuit breaker và quota có giới hạn.
- Theo dõi usage và đánh giá chất lượng theo từng tuyến model.

## 1. Vì sao cần nhiều model?

Các tác vụ trong cùng một ứng dụng có yêu cầu khác nhau. Ví dụ trong hệ thống hỗ trợ khách hàng:

- Phân loại ticket chỉ cần một nhãn và có thể dùng model nhanh, rẻ.
- Tóm tắt lịch sử trao đổi cần context đủ dài và đầu ra ngắn gọn.
- Trả lời câu hỏi có ảnh đính kèm cần model hỗ trợ vision input.
- Tạo câu trả lời có cấu trúc cần model/provider hỗ trợ định dạng đầu ra phù hợp.
- Tìm kiếm ngữ nghĩa cần `EmbeddingModel`, không phải chat model.
- Tạo hình minh họa cần `ImageModel`.
- Kiểm tra nội dung cần `ModerationModel` nếu provider có tích hợp phù hợp.

Nếu mọi request đều đi qua model mạnh nhất, các tác vụ đơn giản có thể tốn chi phí và latency không cần thiết. Nếu mọi request đều đi qua model nhỏ nhất, tác vụ phức tạp có thể giảm chất lượng hoặc không đáp ứng capability.

### Các lý do phổ biến để cấu hình nhiều model

1. **Phân công theo tác vụ**: chọn model nhỏ cho phân loại, model mạnh cho suy luận phức tạp.
2. **Khác biệt capability**: một model hỗ trợ vision hoặc tool calling, model khác chỉ hỗ trợ văn bản.
3. **Ngân sách**: dùng model phù hợp với mức chi phí cho phép của từng tính năng.
4. **Latency**: chọn model nhanh cho tương tác thời gian thực.
5. **Độ sẵn sàng**: có provider dự phòng khi tuyến chính gặp sự cố.
6. **Chính sách dữ liệu**: định tuyến dữ liệu tới provider/region được phép xử lý.
7. **Kiểm soát chất lượng**: so sánh nhiều model trên cùng bộ dữ liệu đánh giá.

Không nên thêm model chỉ để tăng số lượng provider. Mỗi tuyến mới làm tăng cấu hình, credential, kiểm thử, giám sát và chi phí vận hành.

## 2. Phân biệt model type và capability

Trong Spring AI, các abstraction mô tả loại tác vụ chính:

| Abstraction | Tác vụ | Ví dụ ứng dụng |
|---|---|---|
| `ChatModel` | Sinh nội dung hội thoại/văn bản | Hỏi đáp, phân loại, tóm tắt, trích xuất |
| `EmbeddingModel` | Chuyển văn bản thành vector | Semantic search, RAG |
| `ImageModel` | Sinh ảnh | Tạo ảnh sản phẩm hoặc minh họa |
| `ModerationModel` | Đánh giá nội dung theo moderation policy | Kiểm tra input/output |

Một model chat có thể hỗ trợ nhiều capability nhưng không nên suy ra từ tên model. Ví dụ, không phải mọi `ChatModel` đều hỗ trợ ảnh, tool calling, JSON/structured output hoặc streaming. Cần xác minh capability của model, endpoint và adapter đang dùng.

### Capability matrix

Trước khi định tuyến, lập bảng năng lực cho từng candidate. Ví dụ minh họa:

| Capability | Model nhanh | Model phân tích | Model đa phương thức |
|---|---:|---:|---:|
| Text chat | Có | Có | Có |
| Context dài | Hạn chế | Tốt | Trung bình |
| Vision input | Không | Không | Có |
| Tool calling | Theo cấu hình | Có | Theo cấu hình |
| Structured output | Cần xác minh | Có | Cần xác minh |
| Streaming | Có | Có | Theo adapter |
| Latency mục tiêu | Thấp | Cao hơn | Trung bình |
| Chi phí tương đối | Thấp | Cao | Tùy media và model |

Các ô trong bảng là ví dụ cách ghi nhận, không phải thông số của một model cụ thể. Capability có thể thay đổi theo phiên bản model, API endpoint, region, adapter và options.

### Mô tả capability bằng dữ liệu có thể kiểm tra

Có thể biểu diễn capability thành enum trong ứng dụng:

```java
public enum ModelCapability {
    TEXT_CHAT,
    VISION_INPUT,
    TOOL_CALLING,
    STRUCTURED_OUTPUT,
    STREAMING,
    LONG_CONTEXT
}
```

Với các loại model khác nhau, nên dùng capability hoặc profile riêng thay vì cố gắng ép mọi model vào cùng một kiểu `ChatModel`. Ví dụ `ImageModel` và `EmbeddingModel` không phải candidate thay thế cho một tác vụ chat.

## 3. Xác định yêu cầu trước khi chọn model

Mỗi tác vụ nên có một mô tả yêu cầu độc lập với tên provider. Có thể bắt đầu bằng các trường:

| Yêu cầu | Câu hỏi cần trả lời |
|---|---|
| Task type | Đây là phân loại, tóm tắt, hỏi đáp, suy luận hay tác vụ media? |
| Input modality | Văn bản, ảnh, audio hay kết hợp? |
| Output contract | Văn bản, JSON/record, danh sách hay stream? |
| Context | Tổng input dự kiến bao nhiêu token? |
| Quality | Sai sót nào có thể chấp nhận? Có cần evaluator hoặc review không? |
| Latency | Thời gian phản hồi mục tiêu là bao lâu? |
| Budget | Chi phí tối đa cho một request hoặc tenant là bao nhiêu? |
| Data policy | Provider, region và retention nào được phép? |
| Availability | Có cần fallback hay chế độ degraded không? |

Ví dụ:

| Tác vụ | Capability bắt buộc | Ưu tiên |
|---|---|---|
| Phân loại ticket | Text chat, output có cấu trúc | Latency thấp, chi phí thấp, độ chính xác đủ ngưỡng |
| Tóm tắt tài liệu dài | Text chat, context dài | Chất lượng tóm tắt, context và chi phí |
| Hỏi đáp ảnh sản phẩm | Vision input | Độ chính xác quan sát ảnh, latency |
| Trợ lý gọi công cụ | Tool calling | Kiểm soát tool, độ tin cậy, latency |
| Trả lời RAG | Text chat, context phù hợp | Groundedness, context, citation |
| Sinh embedding | Embedding | Chất lượng retrieval, throughput, giá embedding |

Không chọn model bằng một tiêu chí duy nhất. Model rẻ nhất có thể làm tăng chi phí tổng nếu phải retry nhiều, trả lời sai hoặc cần nhân viên sửa kết quả.

## 4. Đánh đổi giữa chất lượng, latency và chi phí

### Chất lượng

Chất lượng phải được đo theo tác vụ. Model tốt ở viết nội dung sáng tạo chưa chắc tốt ở trích xuất số liệu hoặc phân loại nhãn nội bộ. Hãy tạo tập đánh giá đại diện và tiêu chí rõ ràng như accuracy, recall, groundedness, citation correctness hoặc tỷ lệ cần người sửa.

### Latency

Latency không chỉ là thời gian model sinh token. Nó có thể gồm:

- Thời gian kết nối và xác thực provider.
- Thời gian xử lý input/prefill.
- Thời gian tới token đầu tiên.
- Tốc độ sinh output.
- Thời gian tool calling, retrieval hoặc moderation trước/sau generation.
- Thời gian retry hoặc chuyển fallback.

Với giao diện tương tác, time-to-first-token và streaming có thể quan trọng. Với batch summarization, throughput và chi phí mỗi tài liệu có thể quan trọng hơn latency của một request.

### Chi phí

Với model chat tính phí theo token, ước lượng cơ bản:

\[
Cost = \frac{T_{in}}{1{,}000{,}000}P_{in} +
       \frac{T_{out}}{1{,}000{,}000}P_{out}
\]

Trong đó `T_in`, `T_out` là số token được tính phí và `P_in`, `P_out` là giá tương ứng cho một triệu token theo bảng giá hiện hành. Provider có thể tính thêm cached input, reasoning, media, tool hoặc request fee; cần dùng đúng định nghĩa của provider.

Đối với embedding, image generation và moderation, cách tính phí có thể khác chat token. Không dùng công thức chat để ước lượng chi phí cho mọi abstraction.

### Tổng chi phí sở hữu

Khi so sánh hai model, tính cả chi phí gián tiếp:

- Số lần retry và fallback.
- Chi phí embedding, retrieval, moderation hoặc tool calls liên quan.
- Chi phí lưu trữ và truyền dữ liệu media.
- Chi phí review thủ công khi chất lượng thấp.
- Công sức tích hợp, bảo trì và kiểm thử nhiều provider.

## 5. Cấu hình nhiều `ChatModel` trong Spring Boot

Khi cần nhiều model chat, có thể khai báo bean rõ ràng và dùng `@Qualifier` để chọn đúng bean. Ví dụ dưới đây giả định ứng dụng đã cấu hình hai provider/model riêng:

```java
@Configuration
public class ChatModelConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Trả lời ngắn gọn và trực tiếp.")
            .build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(
            @Qualifier("reasoningChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Phân tích cẩn thận, nêu giả định và giới hạn.")
            .build();
    }
}
```

Tên bean `fastChatModel` và `reasoningChatModel` là ví dụ. Chúng phải tồn tại từ auto-configuration hoặc cấu hình provider riêng của ứng dụng. Không tạo qualifier nếu chỉ có một bean tương ứng.

Service inject hai client:

```java
@Service
public class TicketService {
    private final ChatClient fastChatClient;

    public TicketService(
            @Qualifier("fastChatClient") ChatClient fastChatClient) {
        this.fastChatClient = fastChatClient;
    }

    public String classify(String ticketText) {
        return fastChatClient.prompt()
            .user(ticketText)
            .call()
            .content();
    }
}
```

Bean `ChatClient` được build từ model đã cấu hình và có thể tái sử dụng. Prompt, dữ liệu người dùng và request spec phải được tạo riêng cho từng lời gọi; không lưu trạng thái request mutable trong field singleton.

### Cấu hình provider và secret

Mỗi provider có thể có namespace property, endpoint, model ID, API key và timeout riêng. Dùng biến môi trường hoặc secret manager để cấp credential. Không đưa API key vào source code, log hoặc request do client điều khiển.

Nếu cùng một provider có nhiều deployment/model, cấu hình bean riêng với model ID và options tương ứng. Hãy đặt tên bean theo mục đích trong ứng dụng, không dùng tên khó hiểu như `model1` hoặc `model2`.

## 6. Định tuyến theo tác vụ

Không nên để controller tự chọn provider bằng các nhánh `if` rải rác. Tạo một router hoặc policy service để ánh xạ loại tác vụ đã được backend xác định sang client phù hợp.

```java
public enum AiTask {
    TICKET_CLASSIFICATION,
    DOCUMENT_SUMMARY,
    COMPLEX_ANALYSIS
}
```

Ví dụ router tĩnh:

```java
@Service
public class ChatClientRouter {
    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    public ChatClientRouter(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    public ChatClient select(AiTask task) {
        return switch (task) {
            case TICKET_CLASSIFICATION -> fastClient;
            case DOCUMENT_SUMMARY, COMPLEX_ANALYSIS -> reasoningClient;
        };
    }
}
```

Đây là routing tĩnh dễ kiểm thử. Khi số model tăng, có thể chuyển mapping sang configuration properties hoặc registry có kiểm tra lúc khởi động. Dù dùng cách nào, tập model được phép phải được định nghĩa ở backend.

### Định tuyến theo capability và constraint

Với hệ thống lớn hơn, có thể mô tả profile:

```java
public record ModelProfile(
    String id,
    ChatClient client,
    Set<ModelCapability> capabilities,
    int contextLimit,
    int maxOutputTokens,
    boolean enabled
) {}
```

Router có thể lọc candidate theo:

1. Model đang enabled và có health phù hợp.
2. Có đủ capability bắt buộc của tác vụ.
3. Context limit đủ cho input dự kiến và output budget.
4. Data policy cho phép gửi dữ liệu tới provider/region đó.
5. Giá ước lượng nằm trong ngân sách request/tenant.
6. Latency mục tiêu phù hợp với yêu cầu sản phẩm.

Sau khi lọc, policy xếp hạng theo ưu tiên chất lượng, latency hoặc chi phí. Không dùng một điểm tổng duy nhất nếu các constraint bắt buộc chưa được đáp ứng. Ví dụ, model rẻ không thể được chọn nếu nó không hỗ trợ ảnh đầu vào.

## 7. Routing theo độ phức tạp của tác vụ

Một chiến lược phổ biến là phân tầng model:

| Tier | Loại tác vụ | Cách chọn |
|---|---|---|
| Fast/low-cost | Phân loại, chuẩn hóa, câu hỏi ngắn | Model nhanh, context vừa đủ, output ngắn |
| General | Hỏi đáp, tóm tắt thông thường | Cân bằng chất lượng, latency và chi phí |
| Advanced | Suy luận nhiều bước, tài liệu phức tạp | Model có chất lượng/context phù hợp |
| Specialized | Vision, embedding, image generation, moderation | Dùng đúng abstraction và capability chuyên biệt |

Có thể bắt đầu bằng routing dựa trên task type đã biết. Nếu muốn phân loại độ phức tạp bằng một model khác, hãy tính thêm latency và chi phí của bước phân loại đó. Không nên gọi model lớn chỉ để quyết định có cần gọi model lớn hay không nếu bước quyết định làm mất lợi ích.

### Escalation có kiểm soát

Một luồng có thể thử model nhanh trước rồi chuyển sang model mạnh hơn khi:

- Kết quả không đạt schema hoặc validation.
- Confidence/evaluator signal thấp theo cách đã được hiệu chuẩn.
- Retrieval không tìm thấy đủ tài liệu.
- Tác vụ có độ phức tạp vượt tiêu chí đã xác định.

Không dùng việc model tự tuyên bố “tôi không chắc” làm tín hiệu duy nhất. Có thể kết hợp schema validation, rule-based checks, retrieval score và evaluator. Giới hạn số lần escalation để tránh vòng lặp tốn kém.

## 8. Định tuyến theo ngân sách

Ngân sách có thể được đặt ở nhiều cấp:

- **Per request**: chi phí tối đa cho một lần gọi hoặc một tác vụ.
- **Per user/tenant**: quota theo gói dịch vụ hoặc khách hàng.
- **Per feature**: giới hạn cho tính năng sinh ảnh, phân tích hoặc hỏi đáp.
- **Global**: ngân sách vận hành toàn hệ thống.

Trước khi gọi model, ứng dụng có thể ước lượng input tokens, output budget và chi phí dự kiến. Nếu request vượt ngân sách, có thể rút gọn context, giảm output limit, chọn candidate rẻ hơn nhưng vẫn đủ capability hoặc từ chối có giải thích.

Sau response, ghi usage thực tế và cập nhật quota. Nếu provider không trả usage, lưu rõ trạng thái unavailable và dùng estimator riêng có nhãn ước lượng; không ghi số ước lượng như số liệu provider báo.

### Không hạ model chỉ vì giá thấp

Khi ngân sách không đủ, lựa chọn phải vẫn đáp ứng capability và mức chất lượng tối thiểu. Với tác vụ nhạy cảm hoặc có tác động nghiệp vụ, có thể cần dừng và yêu cầu xác nhận/quota thay vì âm thầm dùng model yếu hơn.

## 9. Fallback, retry và circuit breaker

Nhiều model có thể giúp tăng khả năng sẵn sàng, nhưng fallback cần có policy rõ ràng.

### Lỗi nào có thể fallback?

| Loại lỗi | Hành động thường phù hợp |
|---|---|
| Lỗi mạng tạm thời hoặc provider 5xx | Retry có giới hạn hoặc chuyển candidate dự phòng |
| Rate limit | Backoff; chuyển tuyến khác nếu quota và policy cho phép |
| Timeout | Hủy request cũ, cân nhắc fallback nếu còn ngân sách và thời gian |
| API key sai/thiếu quyền | Báo lỗi cấu hình; không retry liên tục |
| Model không tồn tại | Sửa cấu hình; không fallback âm thầm nếu capability khác |
| Input không hợp lệ | Sửa hoặc từ chối request; fallback không giải quyết nguyên nhân |
| Không hỗ trợ vision/tool/structured output | Chọn model khác có capability, không gửi request sai tuyến |

### Fallback phải giữ hợp đồng

Model dự phòng cần đáp ứng capability và output contract tương đương. Nếu tuyến chính trả JSON theo schema nhưng tuyến dự phòng chỉ hỗ trợ text tự do, ứng dụng phải có cách validate/convert an toàn trước khi dùng. Không coi mọi model là thay thế tương đương.

Fallback cũng phải tuân thủ data residency, retention, privacy, moderation và các điều kiện hợp đồng. Không gửi dữ liệu nhạy cảm sang provider dự phòng chỉ vì provider chính đang lỗi.

### Giới hạn retry và fallback

- Chỉ retry lỗi tạm thời.
- Dùng exponential backoff và jitter.
- Đặt tổng deadline cho toàn bộ request, bao gồm retry.
- Giới hạn số candidate được thử.
- Tránh retry đồng thời ở nhiều tầng.
- Dùng circuit breaker để tạm ngừng gọi provider đang lỗi liên tục.
- Dùng bulkhead/concurrency limit để một provider chậm không chiếm hết tài nguyên.

Mỗi lần gọi model có thể phát sinh chi phí, kể cả khi ứng dụng cuối cùng dùng kết quả từ model khác. Ghi lại attempt và usage theo request ID để tính đúng.

## 10. Ví dụ policy chọn model

Một policy có thể nhận task, capability bắt buộc, token estimate và ngân sách:

```java
public record ModelRequestConstraints(
    Set<ModelCapability> requiredCapabilities,
    int estimatedInputTokens,
    int outputTokenBudget,
    BigDecimal maxEstimatedCost,
    boolean sensitiveData
) {}
```

Ví dụ logic chọn candidate ở mức khái quát:

```java
public ModelProfile selectCandidate(
        List<ModelProfile> candidates,
        ModelRequestConstraints constraints) {

    return candidates.stream()
        .filter(ModelProfile::enabled)
        .filter(profile -> profile.capabilities()
            .containsAll(constraints.requiredCapabilities()))
        .filter(profile -> profile.contextLimit()
            >= constraints.estimatedInputTokens()
                + constraints.outputTokenBudget())
        .filter(profile -> isAllowedByDataPolicy(profile, constraints))
        .filter(profile -> estimateCost(profile, constraints)
            .compareTo(constraints.maxEstimatedCost()) <= 0)
        .min(Comparator.comparing(profile ->
            estimateCost(profile, constraints)))
        .orElseThrow(() -> new NoEligibleModelException(
            "No model satisfies the task constraints"));
}
```

`isAllowedByDataPolicy(...)` và `estimateCost(...)` là các hàm ứng dụng cần triển khai dựa trên provider profile và bảng giá được cập nhật. Ví dụ chọn candidate rẻ nhất trong nhóm đủ điều kiện; một sản phẩm có thể xếp hạng latency hoặc chất lượng trước chi phí. Không dùng giá hard-code trong business logic nếu có thể quản lý qua cấu hình/version hóa.

`sensitiveData` cần được đánh giá bằng policy thật, ví dụ provider allowlist, region, retention và loại dữ liệu. Không chỉ dựa vào boolean do client gửi.

## 11. Quản lý nhiều loại model abstraction

Định tuyến nhiều model không chỉ là chọn giữa các chat model. Một luồng AI có thể kết hợp nhiều abstraction:

```mermaid
flowchart TD
    A[Use case] --> B{Loại tác vụ}
    B -->|Hỏi đáp văn bản| C[ChatModel]
    B -->|RAG| D[EmbeddingModel]
    D --> E[VectorStore retrieval]
    E --> C
    B -->|Hỏi đáp ảnh| F[ChatModel có vision]
    B -->|Sinh ảnh| G[ImageModel]
    B -->|Kiểm duyệt| H[ModerationModel]
    C --> I[Kiểm tra output/policy]
    F --> I
    G --> I
    H --> I
```

Ví dụ RAG cần `EmbeddingModel` để index/query và `ChatModel` để sinh câu trả lời. Chọn chat model tốt không bù được embedding model kém hoặc metadata filter sai. Tương tự, image generation và moderation cần API/capability riêng.

### Tách router theo abstraction

Không nên tạo một `UniversalModelRouter` trả về `Object` cho mọi loại model. Có thể dùng các router có kiểu rõ ràng như `ChatModelRouter`, `EmbeddingModelSelector` hoặc `ImageGenerationService`. Điều này giúp compiler và dependency injection thể hiện đúng loại tác vụ.

## 12. Bảo mật và quản trị lựa chọn model

Routing policy là một ranh giới bảo mật và chi phí. Một số nguyên tắc:

- Chỉ backend chọn model/provider từ allowlist.
- Không cho người dùng truyền model ID, endpoint hoặc API key tùy ý.
- Kiểm tra data residency và retention trước khi gửi dữ liệu.
- Phân quyền model theo tenant/gói dịch vụ nếu cần.
- Không chuyển dữ liệu sang fallback provider chưa được phê duyệt.
- Giới hạn token, ảnh, concurrency và số lần gọi.
- Ghi nhận model/profile version cho mỗi request.
- Không log prompt hoặc dữ liệu nhạy cảm mặc định.

Nếu model được chọn có tool calling, quyền gọi tool vẫn phải được kiểm tra ở backend. Capability `TOOL_CALLING` chỉ cho biết model có thể đề xuất tool call; nó không cấp quyền thực thi tool.

## 13. Quan sát model routing

Để biết routing có hiệu quả, cần ghi nhận theo từng task và model:

- Model/provider/profile đã chọn.
- Lý do chọn hoặc lý do loại candidate.
- Input/output usage nếu provider trả về.
- Chi phí ước tính và chi phí thực tế nếu có.
- Latency, time-to-first-token và throughput.
- Tỷ lệ thành công, lỗi, retry, fallback và timeout.
- Chất lượng theo evaluator hoặc kết quả nghiệp vụ.
- Tỷ lệ output validation thất bại và tỷ lệ cần review.

Dùng request ID/trace ID để liên kết các attempt của cùng một tác vụ. Tránh dùng user ID, prompt text hoặc request ID làm nhãn metric có cardinality cao. Có thể lưu định danh trong log/trace có kiểm soát.

### Theo dõi quyết định routing

Ghi lại profile version và policy version giúp giải thích vì sao một request được chuyển tới model cụ thể. Khi thay giá, capability hoặc model version, có thể so sánh kết quả trước/sau và rollback policy nếu chất lượng hoặc chi phí xấu đi.

## 14. Đánh giá và tối ưu chiến lược chọn model

Không nên chọn model chỉ dựa trên benchmark tổng quát hoặc bảng giá. Tạo bộ đánh giá theo từng tác vụ trong sản phẩm:

1. Thu thập input đại diện và dữ liệu đã được phép dùng để đánh giá.
2. Xác định output mong đợi, rubric và lỗi nghiêm trọng.
3. Chạy cùng input trên các candidate có capability tương đương.
4. Đo chất lượng, latency, token usage, chi phí và tỷ lệ lỗi.
5. Đánh giá biến thiên giữa nhiều lần chạy khi output không tất định.
6. Chọn ngưỡng chấp nhận và policy fallback/escalation.
7. Triển khai theo tỷ lệ nhỏ hoặc shadow mode nếu phù hợp.
8. Theo dõi production metrics và đánh giá lại khi model/provider thay đổi.

Với tác vụ có structured output, đo tỷ lệ parse/validation thành công. Với RAG, đo retrieval và groundedness. Với vision, đo khả năng nhận diện theo tập ảnh đại diện. Với tool calling, đo tính đúng của tool selection và arguments, đồng thời xác minh backend authorization.

### Shadow evaluation và canary

Trong shadow mode, có thể gửi một bản sao request đã được phép tới candidate khác để so sánh mà không dùng kết quả đó cho người dùng. Cần cân nhắc chi phí tăng thêm và không nhân đôi dữ liệu nhạy cảm sang provider chưa được duyệt.

Canary routing chuyển một tỷ lệ request nhỏ sang model mới, theo dõi chất lượng/latency/cost rồi tăng dần nếu đạt tiêu chí. Phải có cách quay lại profile trước đó.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng model mạnh nhất cho mọi tác vụ | Chi phí và latency cao | Phân loại task và chọn tier phù hợp |
| Chọn model chỉ theo giá | Chất lượng hoặc capability không đạt | Lọc capability và quality threshold trước |
| Tin model name thể hiện đủ capability | Request có thể không hỗ trợ vision/tool/JSON | Dùng capability matrix đã xác minh |
| Để client truyền model ID tùy ý | Rủi ro chi phí, dữ liệu và quyền truy cập | Backend allowlist và routing policy |
| Fallback sang model không tương đương | Output sai schema hoặc vi phạm data policy | Kiểm tra capability, contract và provider policy |
| Retry mọi lỗi | Tăng tải, latency và chi phí | Retry có điều kiện và deadline tổng |
| Không đo usage theo attempt | Báo cáo thiếu chi phí fallback/retry | Gắn request ID và ghi từng attempt |
| Chọn model theo benchmark chung | Không phản ánh workload thật | Đánh giá bằng tập dữ liệu theo task |
| Gộp Chat/Embedding/Image/Moderation vào một router không kiểu | Khó kiểm soát dependency và capability | Router riêng theo abstraction |

## 16. Quy trình triển khai nhiều model

Khi thêm chiến lược nhiều model vào Spring AI, có thể thực hiện theo thứ tự:

1. Liệt kê task type và output contract của từng tính năng.
2. Xác định capability bắt buộc: text, vision, tool calling, structured output, streaming hoặc model type chuyên biệt.
3. Đặt giới hạn context, latency, chất lượng và ngân sách.
4. Đánh giá candidate trên tập dữ liệu đại diện.
5. Cấu hình từng provider/model thành bean riêng và đặt tên rõ ràng.
6. Dùng `@Qualifier` để inject đúng model/client.
7. Tạo router/policy service chọn candidate từ allowlist backend.
8. Thiết kế retry/fallback với capability, privacy và deadline tương đương.
9. Áp dụng quota, rate limit, circuit breaker và concurrency control.
10. Ghi usage, latency, outcome, model/profile version và lý do routing.
11. Đánh giá định kỳ và triển khai model mới bằng canary/shadow khi phù hợp.

## Kết luận

Chọn model theo tác vụ, khả năng và ngân sách là một quyết định kiến trúc của ứng dụng Spring AI. Hãy mô tả yêu cầu của từng tác vụ, xác minh capability của model/provider, rồi lọc candidate theo context, chất lượng, latency, chi phí và chính sách dữ liệu. Spring Boot có thể cấu hình nhiều bean `ChatModel`/`ChatClient` cùng các abstraction chuyên biệt; `@Qualifier` và router service giúp chọn đúng tuyến.

Fallback chỉ hữu ích khi model dự phòng vẫn đáp ứng hợp đồng, capability và data policy. Hãy giới hạn retry, quota và concurrency, theo dõi từng attempt, đồng thời đánh giá model trên workload thực tế. Một chiến lược nhiều model tốt giúp phân bổ đúng năng lực cho từng tác vụ và kiểm soát chi phí mà vẫn giữ chất lượng đầu ra theo yêu cầu sản phẩm.
