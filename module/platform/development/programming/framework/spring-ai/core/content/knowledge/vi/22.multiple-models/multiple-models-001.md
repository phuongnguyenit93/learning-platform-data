# Khi nào cần nhiều ChatModel trong cùng ứng dụng

Một ứng dụng Spring Boot có thể cần nhiều chat model vì các tác vụ có yêu cầu khác nhau về chất lượng, tốc độ, chi phí, khả năng đa phương thức hoặc nơi xử lý dữ liệu. Ví dụ, model nhỏ và nhanh có thể phù hợp để phân loại ticket; model mạnh hơn có thể xử lý phân tích dài; model chạy nội bộ có thể dùng cho dữ liệu không được phép gửi ra ngoài. Spring AI cho phép ứng dụng làm việc với nhiều implementation `ChatModel`, sau đó tạo `ChatClient` riêng hoặc định tuyến request đến model phù hợp.

Không phải cứ có nhiều chức năng AI là phải có nhiều model. Một `ChatModel` có thể phục vụ nhiều prompt và nhiều `ChatClient` với system instruction/options khác nhau. Chỉ thêm model khi có yêu cầu rõ ràng mà một model duy nhất không đáp ứng tốt về capability, chất lượng, hiệu năng, chi phí, độ tin cậy hoặc chính sách dữ liệu.

## 1. ChatModel và ChatClient trong kiến trúc nhiều model

`ChatModel` là abstraction thực hiện lời gọi đến một chat model/provider và trả về `ChatResponse`. `ChatClient` là API fluent giúp xây dựng prompt, cấu hình options/advisors và gọi một `ChatModel` cụ thể.

Một `ChatClient` được tạo từ một `ChatModel` sẽ sử dụng model đó làm backend. Tạo nhiều `ChatClient` từ cùng một `ChatModel` giúp tách prompt, default system message hoặc advisor theo tác vụ; việc này không tự tạo thêm model mới. Muốn dùng hai model/provider khác nhau, ứng dụng cần hai bean `ChatModel` khác nhau và gắn đúng client với từng bean.

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Task router]
    B --> C[Fast ChatClient]
    B --> D[Reasoning ChatClient]
    B --> E[Vision ChatClient]
    C --> F[Fast ChatModel]
    D --> G[Reasoning ChatModel]
    E --> H[Vision ChatModel]
    F --> I[Provider A]
    G --> J[Provider B]
    H --> K[Provider C]
```

Sơ đồ là một kiến trúc minh họa. Các model có thể đến từ nhiều provider, nhiều deployment của cùng provider hoặc nhiều model ID trong cùng một hệ thống. Capability thực tế phụ thuộc model, endpoint, region và phiên bản starter, không chỉ phụ thuộc tên provider.

## 2. Khi nào một ChatModel là đủ?

Một model duy nhất thường đủ nếu các tác vụ có yêu cầu gần nhau và model đó đáp ứng được:

- Chất lượng đầu ra đạt ngưỡng cho các tác vụ chính.
- Độ trễ và throughput đáp ứng tải dự kiến.
- Chi phí nằm trong ngân sách.
- Context window và giới hạn output phù hợp.
- Provider hỗ trợ các capability cần dùng như streaming, structured output, tool calling hoặc image input.
- Chính sách dữ liệu cho phép gửi nội dung đến endpoint đó.

Nếu khác biệt giữa tác vụ chỉ nằm ở prompt hoặc định dạng output, có thể tạo nhiều `ChatClient` từ cùng `ChatModel`. Ví dụ một client tóm tắt, một client phân loại và một client giải thích có thể dùng chung backend model nhưng có system instruction, advisor và output contract riêng.

## 3. Những lý do phổ biến để dùng nhiều ChatModel

### 3.1. Chia tác vụ theo mức độ phức tạp

Tác vụ đơn giản như phân loại, trích xuất trường hoặc chuẩn hóa câu có thể dùng model nhanh và tiết kiệm. Tác vụ cần tổng hợp nhiều tài liệu, xử lý yêu cầu dài hoặc phân tích nhiều bước có thể cần model mạnh hơn.

Không nên gửi mọi request đến model đắt nhất nếu chất lượng tăng thêm không mang lại giá trị tương xứng. Hãy xác định nhóm tác vụ và tiêu chí chất lượng trước khi phân tuyến.

### 3.2. Capability khác nhau

Một model có thể hỗ trợ image input, tool calling hoặc structured output theo schema; model khác có thể chỉ hỗ trợ text chat. Nếu ứng dụng có tác vụ phân tích ảnh, tác vụ chat văn bản và tác vụ cần gọi tool, có thể chọn model theo capability thực tế.

Đừng suy luận capability từ provider chung. Kiểm tra model ID, endpoint và API version. Một provider có thể có model text-only và model đa phương thức với giới hạn khác nhau.

### 3.3. Cân bằng chi phí và độ trễ

Model nhỏ có thể rẻ và phản hồi nhanh hơn, trong khi model lớn có thể tạo kết quả tốt hơn cho một số tác vụ. Có thể dùng model nhỏ cho bước sàng lọc, rồi chỉ chuyển những trường hợp khó đến model mạnh hơn.

Đo cả chi phí theo request, token usage, độ trễ chunk đầu tiên và thời gian hoàn tất. Không chỉ so sánh giá niêm yết; prompt dài, output dài, retry và tool calls cũng ảnh hưởng tổng chi phí.

### 3.4. Yêu cầu về bảo mật và nơi xử lý dữ liệu

Một số dữ liệu có thể được gửi đến dịch vụ cloud đã phê duyệt; dữ liệu khác có thể cần xử lý bằng model nội bộ hoặc deployment riêng. Dùng nhiều model giúp tách luồng theo phân loại dữ liệu, nhưng backend phải thực thi policy trước khi chọn model.

Không cho model tự quyết định dữ liệu có thể rời khỏi hệ thống. Kiểm tra quyền, tenant, vùng xử lý và cấu hình provider trong service/router.

### 3.5. Dự phòng khi provider gặp sự cố

Một model/provider dự phòng có thể giúp duy trì dịch vụ khi model chính lỗi hoặc bị giới hạn quota. Fallback cần được thiết kế rõ ràng: model dự phòng phải đáp ứng capability tối thiểu, policy dữ liệu và output contract của tác vụ.

Fallback không phải lúc nào cũng an toàn. Nếu model chính lỗi vì request không hợp lệ, moderation block hoặc dữ liệu vượt giới hạn, chuyển sang provider khác thường không giải quyết được nguyên nhân. Chỉ fallback cho nhóm lỗi tạm thời phù hợp như timeout hoặc một số lỗi dịch vụ.

## 4. Nhiều ChatClient không đồng nghĩa nhiều ChatModel

Ví dụ một model dùng cho hai tác vụ:

```java
@Configuration
class SingleModelClientsConfiguration {

    @Bean("summaryClient")
    ChatClient summaryClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("Tóm tắt ngắn gọn, giữ nguyên dữ kiện quan trọng.")
                .build();
    }

    @Bean("classificationClient")
    ChatClient classificationClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("Phân loại nội dung theo đúng taxonomy được cung cấp.")
                .build();
    }
}
```

Hai client có prompt mặc định khác nhau nhưng cùng nhận một bean `ChatModel`. Cách này hữu ích khi cần tách cấu hình theo tác vụ mà không cần thêm provider/model.

Nếu chỉ thay đổi model ID trong request options, hành vi phụ thuộc provider và cách adapter hỗ trợ lựa chọn model. Cách đó không tương đương với việc cấu hình nhiều `ChatModel` độc lập, nhất là khi các model nằm ở provider khác nhau hoặc có credential, endpoint và capability riêng.

## 5. Đăng ký nhiều ChatModel bean

Khi cần nhiều backend model, hãy tạo bean `ChatModel` riêng và đặt tên rõ ràng. Mỗi bean được cấu hình với provider/model/options tương ứng. Sau đó tạo `ChatClient` từ đúng model.

Ví dụ minh họa tầng client:

```java
@Configuration
class MultiChatModelClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(
            @Qualifier("reasoningChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

`fastChatModel` và `reasoningChatModel` là hai bean `ChatModel` mà ứng dụng cần cấu hình từ provider starter hoặc khởi tạo bằng provider-specific API. Đoạn code tập trung vào cách gắn model với client; nó không giả định một constructor/provider-specific builder chung cho mọi implementation.

Trong một số phiên bản/cấu hình Spring AI, auto-configuration có thể tự tạo một model mặc định khi có starter tương ứng. Khi thêm nhiều provider hoặc tự khai báo bean, cần kiểm tra điều kiện auto-configuration và tránh vô tình tạo hai bean không có qualifier rõ ràng. Cách khởi tạo `ChatModel` cụ thể phụ thuộc provider và phiên bản dependency.

### 5.1. Dùng Qualifier khi inject

Khi Spring context có nhiều bean cùng kiểu `ChatModel`, injection chỉ bằng kiểu có thể gây lỗi do không xác định được bean phù hợp. Dùng `@Qualifier` để chọn đúng bean:

```java
@Service
class AnalysisService {
    private final ChatModel reasoningModel;

    AnalysisService(@Qualifier("reasoningChatModel") ChatModel reasoningModel) {
        this.reasoningModel = reasoningModel;
    }
}
```

`@Primary` có thể đánh dấu một bean mặc định cho những điểm injection không chỉ định qualifier. Nó không phải cơ chế định tuyến và không thay thế việc chọn model rõ ràng ở các tác vụ cần model khác.

### 5.2. Tách cấu hình theo model

Mỗi model có thể cần model ID, endpoint, credential, timeout và options riêng. Dùng cấu hình có namespace rõ ràng hoặc property class riêng để tránh nhầm lẫn. Secret phải lấy từ environment/secret manager; không commit API key vào source hoặc file cấu hình.

Không tái sử dụng một `ChatOptions` object cho các model nếu provider-specific fields hoặc semantics khác nhau. Hãy xác định option nào là generic và option nào phụ thuộc implementation.

## 6. Định tuyến tác vụ đến ChatModel phù hợp

Không nên để controller tự chọn bean theo chuỗi tùy ý. Tạo một service/router trung tâm, nhận loại tác vụ đã được backend xác định và chọn client tương ứng.

```java
public enum AiTask {
    CLASSIFICATION,
    LONG_FORM_ANALYSIS
}

@Service
class AiTaskRouter {
    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    AiTaskRouter(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    String execute(AiTask task, String input) {
        return switch (task) {
            case CLASSIFICATION -> fastClient.prompt()
                    .user(input)
                    .call()
                    .content();
            case LONG_FORM_ANALYSIS -> reasoningClient.prompt()
                    .user(input)
                    .call()
                    .content();
        };
    }
}
```

Đây là ví dụ định tuyến theo loại tác vụ do ứng dụng xác định. Nếu người dùng được chọn chế độ, hãy ánh xạ lựa chọn vào enum/allowlist và kiểm tra quyền, quota trước khi gọi. Không nhận trực tiếp tên bean, endpoint hoặc tên model tùy ý từ request.

### 6.1. Định tuyến theo capability

Có thể mô hình hóa yêu cầu tác vụ bằng capability như text, vision, tool calling, structured output hoặc streaming. Router kiểm tra capability đã khai báo của model rồi chọn một model phù hợp. Capability registry cần được cấu hình và kiểm chứng; không nên suy ra rằng model hỗ trợ mọi tính năng chỉ vì provider hỗ trợ tính năng đó ở một model khác.

### 6.2. Định tuyến theo policy dữ liệu

Trước khi chọn model, phân loại dữ liệu theo policy: public, internal, confidential hoặc restricted theo taxonomy của ứng dụng. Mỗi loại dữ liệu chỉ được phép đi đến các model/deployment đã được phê duyệt. Router cần nhận thông tin phân loại đáng tin cậy từ backend, không yêu cầu model tự đánh giá quyền gửi dữ liệu.

## 7. Fallback và dự phòng có kiểm soát

Có thể tạo một luồng gọi model chính, sau đó fallback đến model dự phòng khi lỗi tạm thời:

```java
String answerWithFallback(String input) {
    try {
        return primaryClient.prompt()
                .user(input)
                .call()
                .content();
    } catch (TransientAiException ex) {
        return fallbackClient.prompt()
                .user(input)
                .call()
                .content();
    }
}
```

`TransientAiException` là exception minh họa do ứng dụng định nghĩa để biểu diễn nhóm lỗi có thể retry/fallback; Spring AI/provider có thể ném các loại exception khác nhau. Cần phân loại exception thực tế trước khi ánh xạ vào nhóm này.

Không fallback cho mọi exception. Những trường hợp sau thường cần dừng và xử lý riêng:

- Input không hợp lệ hoặc vượt giới hạn.
- Authentication/authorization thất bại.
- Moderation từ chối nội dung.
- Output không đạt validation nghiệp vụ.
- Capability cần thiết không tồn tại ở model dự phòng.

Fallback có thể làm thay đổi chất lượng, format hoặc cách model diễn giải prompt. Cần kiểm tra model dự phòng bằng cùng bộ đánh giá và xác minh nó có thể đáp ứng output contract. Với tool calling hoặc side effect, dùng idempotency và không thực hiện hành động hai lần chỉ vì lời gọi model timeout.

## 8. Circuit breaker, timeout và giới hạn tải

Khi có nhiều model, mỗi provider có thể có giới hạn quota, latency và trạng thái sức khỏe khác nhau. Có thể dùng timeout, retry có giới hạn, circuit breaker và bulkhead theo model/provider.

- **Timeout:** giới hạn thời gian chờ cho từng tác vụ.
- **Retry:** chỉ retry lỗi tạm thời, dùng backoff và giới hạn số lần.
- **Circuit breaker:** tạm ngừng gọi backend đang lỗi liên tục để tránh khuếch đại sự cố.
- **Bulkhead/concurrency limit:** giới hạn số request đồng thời cho từng provider.
- **Fallback:** chọn backend dự phòng khi policy cho phép.

Không cấu hình một timeout/retry giống nhau cho mọi model nếu đặc tính khác nhau. Model tạo ảnh, model reasoning dài và model phân loại ngắn có profile thời gian khác nhau. Theo dõi lỗi và latency theo model để điều chỉnh.

## 9. So sánh model bằng dữ liệu đánh giá

Trước khi thêm model, hãy xác định lý do và đo lường lợi ích. Một bảng đánh giá có thể gồm:

| Tiêu chí | Cách đo |
|---|---|
| Chất lượng | Rubric hoặc bộ dữ liệu có nhãn theo từng tác vụ |
| Độ trễ | Thời gian đến response/chunk đầu tiên và tổng thời gian |
| Chi phí | Token usage, giá provider, retry và chi phí phụ trợ |
| Reliability | Tỷ lệ thành công, timeout, rate limit và lỗi parse |
| Capability | Structured output, vision, tools, streaming theo model cụ thể |
| Bảo mật/dữ liệu | Region, retention, encryption và policy đã phê duyệt |
| Vận hành | Quota, giới hạn concurrency, SLA và khả năng fallback |

Không chọn model chỉ vì một ví dụ trả lời tốt. Dùng tập input đại diện, đánh giá nhiều lần nếu đầu ra không tất định và so sánh theo từng loại tác vụ. Khi đổi model version hoặc provider, chạy lại regression evaluation.

## 10. Giữ hợp đồng đầu ra ổn định giữa các model

Hai model có thể diễn đạt khác nhau hoặc hỗ trợ structured output khác nhau. Nếu nhiều model cùng phục vụ một API nghiệp vụ, service nên chuẩn hóa kết quả về DTO/schema của ứng dụng.

Ví dụ, mọi model phân loại ticket đều cần trả `TicketClassification` có category, urgency và summary. Sau khi nhận kết quả, backend validate enum, trường bắt buộc, độ dài và quy tắc nghiệp vụ. Nếu model dự phòng không thể tạo đúng schema, nó không phải fallback hợp lệ cho tác vụ đó.

Đừng để controller hoặc client phụ thuộc vào provider-specific metadata nếu không cần. Tách metadata dùng cho observability khỏi response nghiệp vụ công khai.

## 11. Advisor, memory và tool calling trong kiến trúc nhiều model

Mỗi `ChatClient` có thể có default advisor, system message và options khác nhau. Khi nhiều client dùng các model khác nhau, cần xác định rõ:

- Advisor nào áp dụng cho tác vụ nào.
- Memory/conversation ID có được dùng chung hay phải tách riêng.
- Tool callback nào được phép với từng model.
- Tool có tương thích với provider/model đó không.
- Structured output converter có hoạt động nhất quán không.
- Streaming và metadata được xử lý thế nào.

Không chia sẻ memory giữa hai luồng chỉ vì chúng cùng thuộc một user. Nếu hai tác vụ cần chung lịch sử, hãy dùng cùng conversation store với quyền truy cập và schema rõ ràng; nếu khác mục đích, tách conversation hoặc context để tránh trộn dữ liệu.

Với tool calling, model chỉ đề xuất lời gọi; backend vẫn xác thực tham số, quyền và side effect. Không cấp quyền rộng hơn cho model chỉ vì nó là model mạnh hơn hoặc dự phòng.

## 12. Observability cho nhiều ChatModel

Mỗi request nên truy vết được model/provider thực tế đã dùng. Các trường hữu ích:

- Task type và route/policy version.
- Bean/model/provider ID.
- Prompt version và option profile.
- Latency, time to first token và tổng thời gian.
- Usage/token/cost khi provider trả metadata.
- Retry, fallback, circuit breaker và lỗi cuối cùng.
- Kết quả validation hoặc structured output parsing.

Không log prompt/response chứa dữ liệu nhạy cảm nếu không cần. Tránh dùng conversation ID hoặc user ID duy nhất làm metric label có cardinality cao. Khi fallback xảy ra, ghi nhận cả model chính đã thất bại và model dự phòng đã tạo kết quả, nhưng không để lộ credential hoặc endpoint riêng tư.

## 13. Kiểm thử cấu hình và định tuyến

Nên có các nhóm kiểm thử:

1. **Spring context test:** xác minh các bean `ChatModel` và `ChatClient` được tạo, qualifier trỏ đúng model.
2. **Router unit test:** từng task chọn đúng client; input không hợp lệ bị từ chối trước khi gọi model.
3. **Options/config test:** model ID, provider options và profile được bind đúng.
4. **Capability test:** model được chọn hỗ trợ các tính năng mà tác vụ yêu cầu.
5. **Fallback test:** chỉ lỗi tạm thời phù hợp mới kích hoạt fallback; lỗi policy/validation không chuyển model.
6. **Contract test:** các model trả kết quả có thể ánh xạ và validate theo DTO chung.
7. **Integration test:** gọi provider thật có kiểm soát để xác minh endpoint, credential và metadata.
8. **Evaluation test:** so sánh chất lượng, latency và chi phí theo bộ dữ liệu đại diện.

Unit test có thể mock `ChatModel`/`ChatClient` và không cần API key hoặc mạng. Integration test nên chạy trong profile riêng với quota giới hạn. Không gọi mọi provider trong mỗi lần build mặc định.

## 14. Bảo mật và kiểm soát chi phí

Nhiều model làm tăng số credential, endpoint, quota và chính sách dữ liệu cần quản lý. Hãy:

- Lưu credential trong secret manager hoặc environment.
- Tách quyền theo provider/deployment nếu có thể.
- Dùng allowlist model và route do backend quản lý.
- Kiểm tra tenant, loại dữ liệu và region trước khi chọn model.
- Giới hạn token, thời gian, concurrency và số lần fallback.
- Đặt ngân sách theo user/tenant/task.
- Không cho client gửi provider URL hoặc option tùy ý.
- Theo dõi model nào nhận dữ liệu nào và lưu audit metadata cần thiết.

Nếu model chính và model dự phòng có chính sách lưu trữ khác nhau, fallback có thể làm dữ liệu đi đến nơi không được phép. Router phải kiểm tra policy trước khi chuyển backend, kể cả khi fallback chỉ nhằm tăng độ sẵn sàng.

## 15. Bài thực hành: định tuyến hai ChatModel theo tác vụ

Xây dựng service Spring Boot có hai model:

1. Cấu hình `fastChatModel` cho tác vụ phân loại ngắn.
2. Cấu hình `reasoningChatModel` cho tác vụ phân tích dài.
3. Tạo `fastChatClient` và `reasoningChatClient` bằng đúng bean model qua `@Qualifier`.
4. Tạo enum `AiTask` và service router ánh xạ task sang client.
5. Với `CLASSIFICATION`, yêu cầu output theo DTO có enum category.
6. Với `LONG_FORM_ANALYSIS`, dùng prompt và giới hạn output phù hợp.
7. Thêm validation để không cho request chọn model ID hoặc endpoint tùy ý.
8. Mô phỏng timeout của model chính và chỉ fallback với lỗi tạm thời được cho phép.
9. Ghi nhận model/provider, latency, usage và route trong log/metric đã làm sạch.
10. Chạy bộ đánh giá chung để so sánh chất lượng, chi phí và độ trễ của hai model.

Bài thực hành hoàn thành khi mỗi tác vụ được định tuyến đến đúng model, các bean không bị nhầm lẫn, output giữ hợp đồng nghiệp vụ và fallback tuân thủ capability cùng policy dữ liệu.

## 16. Checklist tự đánh giá

- [ ] Tôi giải thích được khi nào một `ChatModel` là đủ và khi nào cần nhiều model.
- [ ] Tôi phân biệt nhiều `ChatClient` dùng chung một model với nhiều `ChatModel` độc lập.
- [ ] Tôi xác định lý do dùng nhiều model bằng capability, chất lượng, latency, chi phí hoặc policy dữ liệu.
- [ ] Tôi đăng ký và inject nhiều bean bằng tên/`@Qualifier` rõ ràng.
- [ ] Tôi hiểu `@Primary` chỉ chọn bean mặc định, không thực hiện routing.
- [ ] Tôi tạo `ChatClient` gắn với đúng `ChatModel`.
- [ ] Tôi định tuyến theo task/capability/policy ở backend, không theo tên model tùy ý từ client.
- [ ] Tôi thiết kế fallback có điều kiện và không retry lỗi policy hoặc validation.
- [ ] Tôi giữ output contract ổn định và validate kết quả của mọi model.
- [ ] Tôi kiểm tra advisor, memory, tool calling và structured output theo từng model.
- [ ] Tôi quan sát model/provider thực tế, chi phí, latency, retry và fallback.
- [ ] Tôi có test cấu hình, routing, fallback, contract và evaluation.

Khi hoàn thành checklist, người học có thể quyết định có cần nhiều `ChatModel` hay không, cấu hình nhiều backend trong Spring Boot, định tuyến tác vụ có kiểm soát và vận hành chúng theo tiêu chí chất lượng, chi phí, độ tin cậy cùng chính sách dữ liệu.
