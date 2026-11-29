# Định tuyến bằng quy tắc ứng dụng có thể kiểm soát

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao ứng dụng Spring AI cần định tuyến request đến nhiều model.
- Xây dựng quy tắc chọn model dựa trên loại tác vụ, độ nhạy dữ liệu và capability.
- Đăng ký nhiều `ChatModel` và chọn model bằng policy do ứng dụng quản lý.
- Phân biệt định tuyến request với load balancing và fallback khi lỗi.
- Thiết kế fallback không vi phạm giới hạn dữ liệu, chi phí hoặc tính năng.
- Kiểm thử, quan sát và version hóa quyết định định tuyến.

## 1. Vì sao cần định tuyến nhiều model?

Một ứng dụng Spring AI có thể sử dụng nhiều model cho các nhu cầu khác nhau. Model nhỏ thường phù hợp với phân loại hoặc câu hỏi ngắn có chi phí thấp; model mạnh hơn có thể phù hợp với phân tích nhiều bước; model triển khai riêng có thể cần thiết khi dữ liệu không được phép rời khỏi môi trường nội bộ.

Nếu mọi request đều gọi cùng một model, ứng dụng có thể trả chi phí cao cho tác vụ đơn giản, không đáp ứng yêu cầu độ trễ hoặc gửi dữ liệu đến một môi trường không được phép. Định tuyến cho phép ứng dụng chọn model dựa trên quy tắc nghiệp vụ rõ ràng.

Các tín hiệu định tuyến thường gặp:

- **Loại tác vụ:** trả lời ngắn, tóm tắt, phân loại, phân tích phức tạp hoặc trích xuất dữ liệu.
- **Độ nhạy dữ liệu:** công khai, nội bộ hoặc mật theo phân loại của hệ thống.
- **Capability:** streaming, structured output, tool calling, vision hoặc ngôn ngữ cần hỗ trợ.
- **Yêu cầu vận hành:** độ trễ tối đa, ngân sách, vùng triển khai và trạng thái sẵn sàng.
- **Chính sách người dùng/tenant:** model được phép sử dụng theo hợp đồng và cấu hình tổ chức.

Quyết định chọn model nên được thực hiện ở tầng ứng dụng dựa trên thông tin đáng tin cậy. Không giao quyền tự chọn model, endpoint hoặc provider cho nội dung prompt do người dùng gửi.

## 2. Phân biệt routing, load balancing và fallback

Ba khái niệm này liên quan nhưng giải quyết những vấn đề khác nhau:

| Cơ chế | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Routing | Request này nên dùng model nào? | Tác vụ phân loại dùng model nhanh; dữ liệu mật dùng model nội bộ. |
| Load balancing | Trong nhóm instance tương đương, request được phân phối đến instance nào? | Chia request giữa ba replica của cùng một dịch vụ model. |
| Fallback | Model đã chọn gặp lỗi thì có thể chuyển sang lựa chọn nào? | Provider chính timeout, ứng dụng thử model dự phòng đã được policy cho phép. |

Routing dựa trên yêu cầu và policy. Load balancing phân phối tải giữa các đích tương đương. Fallback là chiến lược phục hồi sau lỗi. Một ứng dụng có thể kết hợp cả ba, nhưng cần giữ nguyên các ràng buộc về dữ liệu và capability khi chuyển đích.

Không nên gọi mọi lần đổi model là fallback. Nếu ứng dụng chọn model khác ngay từ đầu dựa trên loại tác vụ, đó là routing. Nếu chỉ chuyển model sau lỗi tạm thời, đó là fallback.

## 3. Kiến trúc định tuyến ở tầng ứng dụng

Một kiến trúc dễ kiểm soát có các thành phần:

1. **Request context:** thông tin tác vụ, tenant, độ nhạy dữ liệu và capability được server xác định.
2. **Model registry:** danh sách các model đã được cấu hình và phê duyệt.
3. **Routing policy:** quy tắc chọn model phù hợp với request context.
4. **Model adapter:** gọi `ChatModel` hoặc `ChatClient` đã chọn.
5. **Observability:** ghi nhận policy version, model thực tế, thời gian và kết quả.

```mermaid
flowchart TD
    A[Request từ API] --> B[Xác thực và phân loại dữ liệu]
    B --> C[Tạo request context đáng tin cậy]
    C --> D[Routing policy]
    E[Model registry và capability] --> D
    D --> F{Có model phù hợp?}
    F -- Không --> G[Từ chối hoặc chuyển xử lý thủ công]
    F -- Có --> H[Chọn ChatModel]
    H --> I[Gọi model]
    I --> J{Lỗi tạm thời?}
    J -- Có --> K[Đánh giá fallback theo policy]
    K --> I
    J -- Không --> L[Chuẩn hóa ChatResponse]
    L --> M[Ghi metrics và trả kết quả]
```

Registry mô tả những model ứng dụng có thể dùng. Policy quyết định model nào phù hợp. Việc tách hai phần giúp thay đổi thứ tự ưu tiên mà không phải sửa logic nghiệp vụ ở mọi service.

## 4. Xác định request context từ nguồn đáng tin cậy

Request context không nên chỉ là các field do client tự khai báo. Một số thông tin phải được suy ra hoặc xác minh từ server:

- Người dùng đã xác thực và tenant hiện tại.
- Phân loại dữ liệu từ schema, nguồn dữ liệu hoặc policy nghiệp vụ.
- Tác vụ do endpoint hoặc workflow xác định.
- Capability bắt buộc từ hợp đồng đầu ra của tác vụ.
- Ngân sách và quota được cấp cho tenant.

Ví dụ các kiểu dữ liệu nội bộ:

```java
public enum TaskKind {
    SHORT_ANSWER,
    SUMMARIZATION,
    CLASSIFICATION,
    COMPLEX_ANALYSIS
}

public enum DataSensitivity {
    PUBLIC,
    INTERNAL,
    CONFIDENTIAL
}

public record RoutingContext(
        TaskKind task,
        DataSensitivity dataSensitivity,
        boolean requiresStructuredOutput,
        boolean requiresStreaming,
        String tenantId) {
}
```

Các kiểu trên do ứng dụng định nghĩa. `tenantId` phải đến từ security context hoặc thông tin server đã xác minh; không tin một giá trị tùy ý trong request body. Tương tự, `dataSensitivity` nên được xác định từ nguồn dữ liệu hoặc quy tắc nghiệp vụ, không để người dùng tự hạ mức phân loại để chọn model rẻ hơn.

## 5. Mô tả capability của từng model

Trước khi chọn model, ứng dụng cần biết model đó hỗ trợ tác vụ và dữ liệu nào. Có thể mô tả bằng một profile:

```java
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;

public record ModelProfile(
        String id,
        ChatModel chatModel,
        Set<TaskKind> supportedTasks,
        Set<DataSensitivity> allowedData,
        boolean supportsStructuredOutput,
        boolean supportsStreaming,
        int priority) {

    public ModelProfile {
        supportedTasks = Set.copyOf(supportedTasks);
        allowedData = Set.copyOf(allowedData);
    }

    public boolean supports(RoutingContext context) {
        return supportedTasks.contains(context.task())
                && allowedData.contains(context.dataSensitivity())
                && (!context.requiresStructuredOutput() || supportsStructuredOutput)
                && (!context.requiresStreaming() || supportsStreaming);
    }
}
```

`priority` là thứ tự ưu tiên do ứng dụng định nghĩa trong nhóm model đã đủ điều kiện; giá trị nhỏ hơn được ưu tiên trong ví dụ dưới đây. Đây không phải điểm chất lượng do model tự sinh. Có thể mở rộng profile với vùng dữ liệu, giới hạn context, model ID, provider, ngân sách, thời gian phản hồi hoặc khả năng vision/audio.

Không khai báo capability chỉ dựa trên tên model. Cần xác minh theo endpoint, phiên bản API và adapter Spring AI đang dùng. Nếu capability chưa được kiểm chứng, hãy coi là chưa hỗ trợ đối với yêu cầu bắt buộc.

## 6. Đăng ký nhiều ChatModel

Ứng dụng có thể đăng ký nhiều bean `ChatModel`, mỗi bean gắn với cấu hình provider/model riêng. Tên bean trong ví dụ là tên do ứng dụng đặt; chúng không phải tên bean mặc định của Spring AI.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelRegistryConfiguration {

    @Bean
    ModelRegistry modelRegistry(
            @Qualifier("fastChatModel") ChatModel fast,
            @Qualifier("reasoningChatModel") ChatModel reasoning,
            @Qualifier("privateChatModel") ChatModel privateModel) {

        return new ModelRegistry(fast, reasoning, privateModel);
    }
}
```

Trong cấu hình thực tế, `fastChatModel`, `reasoningChatModel` và `privateChatModel` phải được tạo từ provider starter hoặc factory tương ứng. Cách tạo bean phụ thuộc provider và phiên bản Spring AI. Một số auto-configuration chỉ tạo một bean mặc định khi điều kiện phù hợp; khi dùng nhiều provider, cần kiểm tra điều kiện auto-configuration, đặt tên bean rõ ràng và tránh để các bean cạnh tranh cùng một tên.

Ví dụ registry đơn giản:

```java
import java.util.Map;
import org.springframework.ai.chat.model.ChatModel;

public record ModelRegistry(Map<String, ChatModel> models) {

    public ModelRegistry(ChatModel fast, ChatModel reasoning, ChatModel privateModel) {
        this(Map.of(
                "fast", fast,
                "reasoning", reasoning,
                "private", privateModel));
    }

    public ChatModel getRequired(String modelId) {
        ChatModel model = models.get(modelId);
        if (model == null) {
            throw new IllegalArgumentException("Model route không được đăng ký: " + modelId);
        }
        return model;
    }
}
```

Registry giữ các model đã được cấu hình. Không nhận model ID trực tiếp từ người dùng rồi gọi `getRequired` mà không qua routing policy và allowlist.

## 7. Xây dựng routing policy có thể kiểm soát

Policy có thể dùng task, sensitivity và capability để lọc model đủ điều kiện, sau đó chọn model có priority nhỏ nhất (được ưu tiên cao nhất) theo cấu hình:

```java
import java.util.Comparator;
import java.util.List;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class ModelRouter {

    private final List<ModelProfile> profiles;

    public ModelRouter(List<ModelProfile> profiles) {
        this.profiles = List.copyOf(profiles);
    }

    public ModelProfile select(RoutingContext context) {
        return profiles.stream()
                .filter(profile -> profile.supports(context))
                .min(Comparator.comparingInt(ModelProfile::priority)
                        .thenComparing(ModelProfile::id))
                .orElseThrow(() -> new IllegalStateException(
                        "Không có model đáp ứng routing policy cho request"));
    }

    public ChatResponse call(Prompt prompt, RoutingContext context) {
        ChatModel model = select(context).chatModel();
        return model.call(prompt);
    }
}
```

Đây là một policy xác định: cùng profile registry và cùng request context sẽ chọn cùng một model. Nếu không có model phù hợp, router từ chối rõ ràng thay vì âm thầm chọn một model không đáp ứng ràng buộc.

Trong hệ thống thật, cần validate registry lúc khởi động: ID không trùng, model không null, priority rõ ràng và capability profile có nguồn xác nhận. Nếu hai profile cùng priority và cùng đủ điều kiện, nên có quy tắc tie-break ổn định hoặc báo lỗi cấu hình để tránh kết quả phụ thuộc thứ tự danh sách.

Có thể tạo router từ các bean model đã đăng ký bằng một cấu hình riêng:

```java
import java.util.List;
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelRouterConfiguration {

    @Bean
    ModelRouter modelRouter(
            @Qualifier("fastChatModel") ChatModel fast,
            @Qualifier("reasoningChatModel") ChatModel reasoning,
            @Qualifier("privateChatModel") ChatModel privateModel) {

        return new ModelRouter(List.of(
                new ModelProfile("fast", fast,
                        Set.of(TaskKind.SHORT_ANSWER, TaskKind.SUMMARIZATION,
                                TaskKind.CLASSIFICATION),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                        false, true, 10),
                new ModelProfile("reasoning", reasoning,
                        Set.of(TaskKind.COMPLEX_ANALYSIS, TaskKind.SUMMARIZATION),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                        true, true, 20),
                new ModelProfile("private", privateModel,
                        Set.of(TaskKind.SHORT_ANSWER, TaskKind.SUMMARIZATION,
                                TaskKind.CLASSIFICATION, TaskKind.COMPLEX_ANALYSIS),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL,
                                DataSensitivity.CONFIDENTIAL),
                        true, true, 30)));
    }
}
```

Đoạn cấu hình minh họa cho thấy profile gắn capability và giới hạn dữ liệu với từng bean. Các capability trong ví dụ phải được thay bằng kết quả xác minh thực tế của model. Nếu đã dùng `ModelRegistry`, có thể xây `ModelProfile` từ registry thay vì inject bean lần thứ hai.

## 8. Ví dụ quy tắc chọn model

Giả sử ứng dụng có ba profile:

| Model route | Tác vụ | Dữ liệu được phép | Capability | Priority |
| --- | --- | --- | --- | ---: |
| `fast` | Trả lời ngắn, tóm tắt, phân loại | Public, Internal | Text, streaming | 10 |
| `reasoning` | Phân tích phức tạp, tóm tắt | Public, Internal | Structured output, streaming | 20 |
| `private` | Các tác vụ đã phê duyệt với dữ liệu mật | Public, Internal, Confidential | Theo profile triển khai nội bộ | 30 |

Bảng trên là ví dụ policy, không phải đánh giá capability của model cụ thể. Với dữ liệu `CONFIDENTIAL`, chỉ profile `private` được phép tham gia lựa chọn. Dù model `fast` có priority thấp hơn, nó vẫn bị loại vì không đủ quyền xử lý dữ liệu.

Một số quy tắc có thể diễn đạt như sau:

- Nếu dữ liệu là `CONFIDENTIAL`, chỉ chọn model trong môi trường được phê duyệt cho dữ liệu mật.
- Nếu tác vụ là `COMPLEX_ANALYSIS`, ưu tiên profile hỗ trợ phân tích và có context window phù hợp.
- Nếu cần structured output, loại model không hỗ trợ schema hoặc chế độ output bắt buộc.
- Nếu cần streaming, chỉ chọn model và endpoint đã kiểm tra khả năng stream.
- Nếu request vượt ngân sách hoặc quota, từ chối hoặc xếp hàng theo policy thay vì tự chọn một model ngoài allowlist.

Các ràng buộc về dữ liệu và capability phải được áp dụng trước khi xét giá hoặc priority. Giá rẻ không thể làm một model trở nên phù hợp nếu model không được phép nhận dữ liệu hoặc không thể đáp ứng hợp đồng đầu ra.

## 9. Cấu hình policy trong application.yml

Có thể lưu route table trong cấu hình ứng dụng để điều chỉnh ưu tiên mà không thay đổi service. Ví dụ dưới đây là schema do ứng dụng tự định nghĩa:

```yaml
app:
  ai-routing:
    policy-version: "routing-v1"
    routes:
      short-answer:
        candidates: [fast, reasoning]
      summarization:
        candidates: [fast, reasoning]
      complex-analysis:
        candidates: [reasoning]
      confidential:
        candidates: [private]
    fallback:
      enabled: true
      retryable-statuses: [429, 502, 503, 504]
      max-attempts: 2
```

`app.ai-routing` không phải property namespace chuẩn của Spring AI; đây là cấu hình riêng của ứng dụng. Có thể bind bằng `@ConfigurationProperties`, validate lúc khởi động và giữ policy version để truy vết.

Không cho phép cấu hình production bị ghi đè tùy ý bởi request của client. Thay đổi route table nên đi qua quy trình review, kiểm thử và phát hành cấu hình.

## 10. Fallback khi model gặp lỗi

Fallback chỉ nên xảy ra khi lỗi có thể phục hồi và model dự phòng vẫn đáp ứng tất cả ràng buộc ban đầu.

Lỗi có thể cân nhắc retry hoặc fallback:

- Một số lỗi rate limit, nếu provider cho phép thử lại sau khoảng thời gian.
- Một số lỗi gateway hoặc máy chủ tạm thời.
- Timeout hoặc lỗi kết nối có thể phục hồi, theo giới hạn tổng thời gian.

Lỗi không nên retry mù quáng:

- Request không hợp lệ hoặc options không được hỗ trợ.
- API key sai, thiếu quyền hoặc model không tồn tại.
- Dữ liệu vượt giới hạn cố định.
- Policy không cho phép gửi dữ liệu đến model dự phòng.

Trước khi chuyển sang model khác, phải giữ nguyên:

- Phân loại dữ liệu và giới hạn vùng xử lý.
- Quyền truy cập, tenant và chính sách lưu trữ.
- Capability bắt buộc như JSON schema, tool calling hoặc streaming.
- Hợp đồng đầu ra và giới hạn an toàn.
- Ngân sách, quota và thời gian tối đa của request.

Nếu không có model dự phòng đáp ứng các ràng buộc, trả lỗi hoặc chuyển sang xử lý thủ công. Không hạ mức bảo vệ dữ liệu để giữ cho request thành công.

## 11. Retry, circuit breaker và giới hạn đồng thời

Trong hệ thống nhiều model, lỗi của một provider không nên làm toàn bộ ứng dụng bị treo hoặc retry không giới hạn.

- **Retry:** chỉ áp dụng cho lỗi tạm thời, có số lần tối đa, exponential backoff và jitter.
- **Circuit breaker:** tạm ngừng gửi request đến đích đang lỗi liên tục để tránh làm tăng tải.
- **Bulkhead/concurrency limit:** giới hạn số request đồng thời theo provider hoặc model để một đích không chiếm hết tài nguyên.
- **Timeout:** đặt thời gian kết nối, đọc và tổng thời gian nghiệp vụ.
- **Rate limit:** tôn trọng quota và `Retry-After` nếu provider trả.

Không retry đồng thời ở nhiều tầng mà không tính tổng số lần thử. Ví dụ HTTP client retry hai lần, service retry hai lần và gateway retry hai lần có thể tạo nhiều request hơn dự kiến.

Với request có side effect qua tool, phải thiết kế idempotency trước khi retry hoặc fallback. Model có thể đã trả tool call trước khi kết nối bị ngắt; ứng dụng cần xác định tool đã thực thi hay chưa trước khi gửi lại.

## 12. Định tuyến bằng ChatModel hay ChatClient?

Có thể chọn model ở mức `ChatModel` rồi gọi `call(Prompt)`, như ví dụ router ở trên. Cách này phù hợp khi muốn một lớp routing thấp, dùng chung `Prompt` và nhận `ChatResponse`.

Nếu mỗi route cần cấu hình `ChatClient` riêng, có thể tạo một client cho từng `ChatModel` và lưu chúng trong registry. Mỗi client có thể có system instruction, advisor hoặc default options riêng. Cần bảo đảm những khác biệt này không làm thay đổi hợp đồng nghiệp vụ ngoài dự kiến.

Không nên tạo client mới cho từng request nếu việc tạo client có thể thực hiện một lần lúc khởi động. Hãy dùng registry bất biến và tái sử dụng các client đã cấu hình. Dữ liệu request như conversation ID hoặc context phải được truyền ở cấp request, không lưu trong field dùng chung.

## 13. Observability cho quyết định routing

Khi nhiều model cùng tham gia, chỉ ghi thời gian tổng thể là chưa đủ. Nên theo dõi:

- Routing policy version và route rule đã khớp.
- Model ID, provider và endpoint đã chọn.
- Lý do loại các candidate không phù hợp ở dạng mã an toàn.
- Thời gian đến chunk đầu tiên và tổng thời gian response nếu có streaming.
- Token usage, chi phí ước tính và giới hạn quota nếu provider cung cấp.
- Tỷ lệ lỗi, retry, fallback và circuit breaker state.
- Chất lượng đầu ra theo task và model qua evaluation set.

Không ghi API key, authorization header hoặc nội dung prompt nhạy cảm vào log. Dùng correlation ID để liên kết các lần thử của cùng request. Nếu fallback xảy ra, ghi nhận cả model ban đầu, model thực tế đã xử lý và nguyên nhân chuyển đổi.

Metrics nên có cardinality được kiểm soát. Không dùng user ID hoặc prompt text làm label metric; những giá trị có độ đa dạng cao có thể làm hệ thống monitoring quá tải.

## 14. Kiểm thử routing policy

Routing policy là logic xác định, vì vậy có thể kiểm thử bằng unit test mà không gọi model thật.

Các trường hợp quan trọng:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tác vụ đơn giản, dữ liệu public | Chọn route nhanh theo priority. |
| Tác vụ phân tích phức tạp | Chọn model hỗ trợ task đó. |
| Dữ liệu confidential | Chỉ chọn model được phép xử lý confidential. |
| Yêu cầu structured output | Loại candidate không hỗ trợ structured output. |
| Yêu cầu streaming | Loại candidate chưa xác minh hỗ trợ streaming. |
| Không có candidate phù hợp | Từ chối rõ ràng, không tự chọn model bất kỳ. |
| Hai candidate cùng priority | Tie-break ổn định hoặc báo lỗi cấu hình. |
| Model chính lỗi tạm thời | Chỉ fallback sang candidate còn đáp ứng policy. |
| Model trả lỗi validation | Không retry vô hạn hoặc chuyển sang model ngoài policy. |

Ví dụ unit test cho quy tắc chọn model:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;

class ModelRouterTest {

    @Test
    void choosesOnlyRouteAllowedForConfidentialData() {
        ChatModel fast = mock(ChatModel.class);
        ChatModel privateModel = mock(ChatModel.class);

        ModelProfile fastProfile = new ModelProfile(
                "fast", fast,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                true, true, 1);

        ModelProfile privateProfile = new ModelProfile(
                "private", privateModel,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL,
                        DataSensitivity.CONFIDENTIAL),
                true, true, 10);

        ModelRouter router = new ModelRouter(List.of(fastProfile, privateProfile));
        RoutingContext context = new RoutingContext(
                TaskKind.SHORT_ANSWER, DataSensitivity.CONFIDENTIAL,
                false, false, "tenant-a");

        assertEquals("private", router.select(context).id());
    }

    @Test
    void rejectsWhenNoModelSupportsRequiredCapability() {
        ChatModel fast = mock(ChatModel.class);
        ModelProfile profile = new ModelProfile(
                "fast", fast,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC),
                false, false, 1);

        ModelRouter router = new ModelRouter(List.of(profile));
        RoutingContext context = new RoutingContext(
                TaskKind.SHORT_ANSWER, DataSensitivity.PUBLIC,
                true, false, "tenant-a");

        assertThrows(IllegalStateException.class, () -> router.select(context));
    }
}
```

Mockito mock được dùng để tránh phụ thuộc vào chi tiết phương thức của interface `ChatModel` ở từng phiên bản. Test này chỉ xác minh routing; không kiểm thử chất lượng model.

Integration test nên xác minh bean provider được inject đúng, request được gửi đến route đã chọn và options phù hợp với model. Evaluation test riêng đánh giá chất lượng đầu ra của từng model trên cùng bộ dữ liệu đại diện.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn model theo chuỗi do client gửi | Client có thể truy cập model không được phép hoặc làm tăng chi phí. | Dùng task và context do server xác định, sau đó tra allowlist. |
| Chỉ xét giá | Model rẻ có thể không đáp ứng dữ liệu, capability hoặc chất lượng. | Áp dụng ràng buộc trước, tối ưu chi phí trong tập candidate hợp lệ. |
| Fallback sang bất kỳ provider nào | Có thể gửi dữ liệu mật ra ngoài hoặc mất structured output. | Dùng cùng bộ lọc policy cho cả route chính và fallback. |
| Không ghi model thực tế | Khó điều tra chất lượng và chi phí sau fallback. | Ghi route, model, provider và policy version. |
| Thay đổi registry theo request | Request đồng thời có thể ảnh hưởng lẫn nhau. | Dùng registry bất biến, cấu hình lúc khởi động hoặc reload nguyên tử. |
| Không kiểm thử capability | Model được chọn có thể không hỗ trợ streaming/tools/schema. | Duy trì capability profile và test theo model/version. |
| Retry mọi lỗi | Tăng tải và chi phí, không sửa được lỗi validation hoặc auth. | Phân loại lỗi và retry có giới hạn. |

## 16. Ghi nhớ

Định tuyến nhiều model là quyết định của ứng dụng dựa trên task, độ nhạy dữ liệu, capability và yêu cầu vận hành. Hãy xây dựng request context từ nguồn server đáng tin cậy, đăng ký các `ChatModel` đã được phê duyệt, mô tả capability theo profile và chọn model bằng policy xác định.

Fallback chỉ được phép khi model dự phòng vẫn đáp ứng mọi ràng buộc ban đầu. Kết hợp retry có giới hạn, circuit breaker, concurrency limit và observability để kiểm soát chi phí cũng như độ sẵn sàng. Khi không có model phù hợp, từ chối rõ ràng hoặc chuyển xử lý thủ công thay vì âm thầm nới lỏng chính sách.

## Câu hỏi tự kiểm tra

1. Routing khác load balancing và fallback ở mục tiêu nào?
2. Vì sao request context phải được tạo từ thông tin server đáng tin cậy?
3. Model profile nên mô tả những capability và giới hạn nào?
4. Vì sao phải lọc theo độ nhạy dữ liệu và capability trước khi xét priority hoặc chi phí?
5. Điều kiện nào cần giữ nguyên khi fallback sang model khác?
6. Những thông tin nào nên được ghi nhận để quan sát quyết định routing mà không làm lộ dữ liệu nhạy cảm?
