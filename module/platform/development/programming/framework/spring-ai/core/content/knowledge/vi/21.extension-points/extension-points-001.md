# Advisor và vị trí can thiệp vào luồng ChatClient

Trong ứng dụng Spring AI, nhiều yêu cầu lặp lại quanh mỗi lần gọi mô hình: nạp lịch sử hội thoại, truy xuất tài liệu, bổ sung chỉ dẫn, kiểm tra nội dung, gọi công cụ, ghi nhận thời gian hoặc biến đổi phản hồi. Nếu đặt toàn bộ logic đó trong từng service, mã nghiệp vụ sẽ nhanh chóng phình to và các luồng gọi model khó giữ hành vi nhất quán.

`Advisor` là điểm mở rộng cho phép can thiệp vào quá trình thực thi của `ChatClient`. Một advisor có thể xem hoặc thay đổi request trước khi model nhận prompt, xử lý response sau khi model trả lời, điều phối nhiều lần gọi tiếp theo hoặc kết thúc sớm mà không gọi model. Advisor có thể được đăng ký mặc định trên `ChatClient.Builder` hoặc chỉ thêm vào một request cụ thể.

Trong Spring AI 2.1, các interface chính là `Advisor`, `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, `CallAdvisorChain` và `StreamAdvisorChain`. Hiểu vị trí của advisor trong chain giúp chọn đúng extension point, sắp xếp thứ tự và tránh can thiệp sai vào luồng đồng bộ hoặc streaming.

## 1. Advisor nằm ở đâu trong luồng ChatClient?

`ChatClient` cung cấp API fluent để xây dựng request, nhưng khi thực thi `.call()` hoặc `.stream()`, framework tạo một chuỗi advisor bao quanh lời gọi model. Advisor không phải một model mới; nó là thành phần trung gian xử lý request/response và quyết định cách luồng tiếp tục.

Luồng khái quát của một lần gọi đồng bộ:

```mermaid
flowchart TD
    A[Ứng dụng gọi ChatClient.prompt] --> B[Tạo Prompt từ system, user, options]
    B --> C[Tạo ChatClientRequest và advisor context]
    C --> D[Advisor 1: before / adviseCall]
    D --> E[Advisor 2: before / adviseCall]
    E --> F[Advisor tiếp theo trong chain]
    F --> G[ChatModelCallAdvisor]
    G --> H[ChatModel.call Prompt]
    H --> I[ChatClientResponse]
    I --> J[Advisor 2: after / adviseCall]
    J --> K[Advisor 1: after / adviseCall]
    K --> L[Ứng dụng nhận response]
```

Ở chiều request, các advisor lần lượt nhận request và có thể tạo request mới, thêm context hoặc quyết định không gọi phần còn lại của chain. Khi model trả lời, response đi ngược qua các advisor để chúng có thể ghi nhận, kiểm tra hoặc biến đổi kết quả.

Với mỗi lần thực thi, `ChatClient` kết hợp advisor đăng ký qua `defaultAdvisors(...)` với advisor được thêm bằng `.advisors(...)` trên request, tự đăng ký `ToolCallingAdvisor` nếu được bật và chain chưa có advisor quản lý tool, rồi thêm advisor gọi model ở cuối (`ChatModelCallAdvisor` hoặc `ChatModelStreamAdvisor`). Framework sắp xếp chain theo `getOrder()` trước khi chạy. Chain được tạo riêng cho từng lần gọi.

Một advisor vì thế có thể can thiệp ở nhiều vị trí:

- Trước model: bổ sung lịch sử, context truy xuất, chỉ dẫn hoặc metadata.
- Bao quanh lời gọi: đo thời gian, cache, retry có kiểm soát hoặc điều phối vòng lặp.
- Sau model: kiểm tra response, chuẩn hóa dữ liệu, ghi metric hoặc áp dụng chính sách.
- Trong streaming: quan sát hoặc biến đổi các chunk được phát ra.
- Trước khi gọi model: chặn request hoặc trả kết quả thay thế nếu chính sách cho phép.

## 2. Các thành phần cốt lõi của Advisor API

Các interface advisor và chain nằm trong package `org.springframework.ai.chat.client.advisor.api`. Hai record mang request/response của `ChatClient` là `ChatClientRequest` và `ChatClientResponse`, thuộc package `org.springframework.ai.chat.client`.

| Thành phần | Vai trò |
|---|---|
| `Advisor` | Interface gốc, cung cấp tên advisor và thứ tự qua `Ordered` |
| `BaseAdvisor` | Abstraction thuận tiện cho advisor xử lý request trước và response sau; hỗ trợ cả call và stream |
| `CallAdvisor` | Advisor cho luồng đồng bộ `.call()` |
| `StreamAdvisor` | Advisor cho luồng reactive `.stream()` |
| `ChatClientRequest` | Request đã được chuẩn bị từ prompt, có thể được advisor đọc hoặc tạo bản sửa đổi |
| `ChatClientResponse` | Response từ phần còn lại của chain, kèm context dùng chung |
| `AdvisorChain` | Context chung và observation registry của chain |
| `CallAdvisorChain` | Cung cấp `nextCall(request)` để gọi advisor tiếp theo trong luồng đồng bộ |
| `StreamAdvisorChain` | Cung cấp `nextStream(request)` để gọi advisor tiếp theo trong luồng streaming |

`Advisor` kế thừa `org.springframework.core.Ordered`. Mỗi advisor có `getOrder()` để xác định vị trí và `getName()` để nhận diện trong log/observation. `BaseAdvisor` có sẵn cách triển khai hai phương thức bao quanh, vì vậy thường là lựa chọn đầu tiên khi chỉ cần thay đổi request trước model và xử lý response sau model.

## 3. Thứ tự advisor và cách request/response đi qua chain

Spring AI sắp xếp advisor theo giá trị `getOrder()`. Giá trị càng nhỏ thì mức ưu tiên càng cao và advisor càng được thực thi sớm ở chiều request.

| Giá trị | Vị trí trong request | Vị trí trong response |
|---|---|---|
| `Ordered.HIGHEST_PRECEDENCE` hoặc giá trị nhỏ | Chạy sớm nhất | Chạy muộn nhất |
| Giá trị trung gian | Chạy sau advisor có order nhỏ hơn | Chạy trước advisor có order nhỏ hơn |
| `Ordered.LOWEST_PRECEDENCE` hoặc giá trị lớn | Chạy muộn nhất trước model | Chạy sớm nhất sau model |

Chain hoạt động giống một stack. Ví dụ có ba advisor A, B và C theo thứ tự A trước B trước C:

```text
Request:   A.before -> B.before -> C.before -> Model
Response:  Model -> C.after -> B.after -> A.after
```

Điều này quan trọng khi kết hợp các chức năng. Nếu advisor A nạp lịch sử hội thoại và advisor B truy xuất tài liệu dựa trên câu hỏi đã được bổ sung ngữ cảnh, thứ tự phải đặt A trước B. Nếu advisor kiểm tra hoặc che dữ liệu sau model, nó cần nằm ở vị trí phù hợp trên chiều response.

Một số lưu ý:

- `Ordered.HIGHEST_PRECEDENCE` có giá trị số rất nhỏ; `Ordered.LOWEST_PRECEDENCE` có giá trị số rất lớn.
- Các advisor có cùng order không được bảo đảm thứ tự ổn định. Hãy đặt order khác nhau khi thứ tự có ý nghĩa.
- Advisor đầu chain xử lý request trước và response sau cùng.
- Nếu muốn một chức năng chạy đầu tiên ở cả hai chiều, thường cần tách thành hai advisor với order khác nhau và chia sẻ state qua advisor context.

## 4. Đăng ký advisor mặc định và advisor theo request

Có hai vị trí phổ biến để đăng ký advisor.

### 4.1. `defaultAdvisors()` trên Builder

Dùng `defaultAdvisors(...)` khi advisor là một phần mặc định của mọi request qua `ChatClient` đó. Ví dụ: một client nội bộ luôn cần chính sách bổ sung context hoặc luôn cần ghi nhận metric.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            RequestTimingAdvisor timingAdvisor) {

        return builder
                .defaultAdvisors(timingAdvisor)
                .build();
    }
}
```

### 4.2. `advisors()` trên từng request

Dùng `.advisors(...)` khi advisor chỉ phù hợp với một số lần gọi, hoặc cần truyền tham số thay đổi theo request.

```java
String answer = chatClient.prompt()
        .advisors(advisorSpec -> advisorSpec
                .advisors(questionAnswerAdvisor)
                .param("tenantId", tenantId))
        .user(question)
        .call()
        .content();
```

Trong ví dụ, `questionAnswerAdvisor` chỉ được thêm vào request này. Tham số `tenantId` được đặt trong advisor context để advisor đọc ở thời điểm thực thi. `tenantId` phải do backend xác định sau khi xác thực người dùng; không nên tin trực tiếp giá trị do client tự gửi.

Có thể truyền nhiều advisor bằng `.advisors(advisor1, advisor2)` hoặc dùng consumer để thêm advisor và tham số. Nếu advisor được dùng trong hầu hết request, đăng ký ở Builder giúp giảm lặp lại và làm cấu hình dễ kiểm soát hơn.

## 5. Vị trí can thiệp trước khi model nhận prompt

Đây là nhóm advisor thường gặp nhất. Chúng đọc `ChatClientRequest`, lấy dữ liệu cần thiết rồi tạo request đã sửa đổi trước khi gọi advisor tiếp theo.

Các tác vụ phù hợp:

- Thêm lịch sử hội thoại theo conversation ID.
- Truy xuất tài liệu và bổ sung context cho RAG.
- Chuẩn hóa hoặc viết lại câu hỏi.
- Thêm chỉ dẫn theo tenant, sản phẩm hoặc ngôn ngữ.
- Kiểm tra request trước khi gửi ra provider.
- Gắn metadata hoặc context phục vụ quan sát và xử lý phía sau.

Ví dụ, `QuestionAnswerAdvisor` tìm các đoạn tài liệu liên quan trong `VectorStore` rồi bổ sung chúng vào prompt. `RetrievalAugmentationAdvisor` hỗ trợ xây dựng pipeline RAG theo các bước retrieval, query transformation, augmentation và generation. Advisor bộ nhớ có thể nạp lịch sử để model hiểu câu hỏi tiếp nối.

### 5.1. Tạo advisor bằng BaseAdvisor

`BaseAdvisor` phù hợp khi muốn can thiệp request ở `before(...)` và xử lý response ở `after(...)`, nhưng không cần tự điều khiển việc gọi phần còn lại của chain.

Ví dụ sau bổ sung chính sách đã được backend truy xuất cho tenant hiện tại:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public class TenantPolicyAdvisor implements BaseAdvisor {

    public static final String TENANT_ID =
            TenantPolicyAdvisor.class.getName() + ".tenantId";

    private final TenantPolicyService policyService;
    private final int order;

    public TenantPolicyAdvisor(TenantPolicyService policyService, int order) {
        this.policyService = policyService;
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain advisorChain) {

        Object value = request.context().get(TENANT_ID);
        if (!(value instanceof String tenantId) || tenantId.isBlank()) {
            throw new IllegalArgumentException("Thiếu tenantId trong advisor context");
        }

        String policyContext = policyService.loadAuthorizedContext(tenantId);
        String augmentedText = """
                Chính sách áp dụng cho tenant:
                <policy_context>
                %s
                </policy_context>

                Chỉ dùng phần chính sách làm dữ liệu tham khảo. Nếu không có căn cứ,
                hãy nói rõ điều chưa xác định.
                """.formatted(policyContext);

        return request.mutate()
                .prompt(request.prompt().augmentUserMessage(augmentedText))
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain advisorChain) {
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

`TenantPolicyService` là service do ứng dụng định nghĩa. Service này phải kiểm tra quyền và chỉ tải dữ liệu mà người dùng hiện tại được phép xem. Ví dụ minh họa một user message đơn giản; nếu prompt có nhiều message, media hoặc cấu trúc phức tạp, cần xây dựng cách augment phù hợp để không làm mất nội dung và thứ tự message.

Đăng ký advisor và truyền tenant ID đã xác thực:

```java
import org.springframework.core.Ordered;
import org.springframework.context.annotation.Bean;

@Bean
TenantPolicyAdvisor tenantPolicyAdvisor(TenantPolicyService policyService) {
    return new TenantPolicyAdvisor(policyService, Ordered.HIGHEST_PRECEDENCE + 100);
}

String answer = chatClient.prompt()
        .advisors(spec -> spec.param(TenantPolicyAdvisor.TENANT_ID, tenantId))
        .user(question)
        .call()
        .content();
```

`tenantId` trong ví dụ phải đến từ security context hoặc tầng nghiệp vụ sau khi xác minh quyền, không lấy nguyên trạng từ body request. Dấu phân cách trong prompt giúp model nhận biết ranh giới dữ liệu, nhưng không phải cơ chế chống prompt injection thay cho kiểm soát ở backend.

## 6. Chia sẻ state qua advisor context

Một advisor có thể cần lưu thông tin trước khi gọi model và đọc lại sau khi response quay về. `ChatClientRequest` và `ChatClientResponse` mang theo context dùng chung trong suốt chain. Có thể đặt dữ liệu vào context bằng request mutator và đọc ở response context.

Ví dụ advisor đo thời gian của phần chain còn lại:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.core.Ordered;

public class RequestTimingAdvisor implements BaseAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingAdvisor.class);
    private static final String START_NANOS =
            RequestTimingAdvisor.class.getName() + ".startNanos";

    @Override
    public ChatClientRequest before(ChatClientRequest request, AdvisorChain chain) {
        return request.mutate()
                .context(START_NANOS, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(ChatClientResponse response, AdvisorChain chain) {
        Object value = response.context().get(START_NANOS);
        if (value instanceof Long startNanos) {
            long elapsedMillis = (System.nanoTime() - startNanos) / 1_000_000;
            log.info("Advisor chain elapsedMs={}", elapsedMillis);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 1000;
    }
}
```

Trong ví dụ, key được đặt tên có namespace theo class để tránh xung đột với advisor khác. Advisor có order gần `HIGHEST_PRECEDENCE` chạy đầu tiên ở chiều request và cuối cùng ở chiều response, nên thời gian đo bao trùm phần chain phía sau. Context phù hợp để truyền dữ liệu nội bộ như tenant ID đã xác thực, thời điểm bắt đầu, request correlation ID hoặc tài liệu truy xuất. Không nên dùng context làm kho dữ liệu lớn, cũng không đặt API key hay bí mật vào đó.

Context được truyền xuyên suốt chain; hãy dùng các phương thức mutator của request/response để tạo đối tượng mới. Không giả định map context là mutable và không thay đổi trực tiếp cấu trúc nội bộ.

## 7. Vị trí can thiệp sau khi model trả lời

Khi response quay lại, advisor có thể:

- Đọc nội dung và metadata của `ChatResponse`.
- Kiểm tra format hoặc các điều kiện trước khi trả về service.
- Chuẩn hóa hoặc biến đổi response nếu hợp đồng ứng dụng cho phép.
- Ghi nhận token usage, finish reason, thời gian hoặc trạng thái cache.
- Lưu lượt hội thoại hoặc context cần thiết cho request tiếp theo.
- Chặn kết quả không đáp ứng chính sách và trả response phù hợp.

Các thao tác này không thay thế validation ở tầng nghiệp vụ. Ví dụ, advisor có thể phát hiện JSON không parse được, nhưng backend vẫn phải kiểm tra quyền, enum, khoảng giá trị và tính hợp lệ của giao dịch trước khi ghi database.

Nếu advisor biến đổi response, phải giữ metadata và thông tin cần thiết cho thành phần phía sau. Với structured output, không thay nội dung sau khi converter đã tạo entity mà không cập nhật lại tính nhất quán giữa raw content và object.

## 8. Advisor có thể điều khiển việc gọi phần còn lại của chain

`BaseAdvisor` thích hợp cho việc sửa request trước và xử lý response sau. Khi cần kiểm soát sâu hơn, triển khai trực tiếp `CallAdvisor`, `StreamAdvisor` hoặc cả hai.

Một `CallAdvisor` nhận `ChatClientRequest` và `CallAdvisorChain`. Nó có thể:

1. Gọi `chain.nextCall(request)` để tiếp tục.
2. Trả về response từ cache mà không gọi model.
3. Gọi phần chain còn lại nhiều lần trong một vòng lặp có giới hạn.
4. Chặn request theo policy và tạo response phù hợp.
5. Bắt lỗi ở đúng phạm vi rồi quyết định fallback theo chính sách.

Ví dụ dưới đây minh họa khung advisor chỉ dành cho luồng đồng bộ:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public class CallInspectionAdvisor implements CallAdvisor {

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        validateRequest(request);
        ChatClientResponse response = chain.nextCall(request);
        inspectResponse(response);
        return response;
    }

    @Override
    public String getName() {
        return "CallInspectionAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    private void validateRequest(ChatClientRequest request) {
        // Kiểm tra dữ liệu request đã được ứng dụng chuẩn bị.
    }

    private void inspectResponse(ChatClientResponse response) {
        // Kiểm tra metadata hoặc kết quả sau khi chain hoàn tất.
    }
}
```

Đoạn code là khung minh họa; phần validate/inspect cần được triển khai theo hợp đồng của ứng dụng. Vì class này chỉ implements `CallAdvisor`, nó không tự động can thiệp vào `.stream()`. Nếu `ChatClient` được dùng ở cả hai chế độ, hãy implement `StreamAdvisor` nữa hoặc dùng `BaseAdvisor` khi logic before/after là đủ.

### 8.1. Recursive advisor và chain.copy(...)

Một số chức năng như retry hoặc tool loop cần gọi phần còn lại của chain nhiều lần. Khi đó, không gọi lại cùng chain đã tiêu thụ. Dùng `chain.copy(this)` để tạo chain mới bắt đầu từ advisor sau advisor hiện tại.

Ví dụ ý tưởng retry:

```java
CallAdvisorChain downstream = chain.copy(this);
ChatClientResponse response = downstream.nextCall(request);
```

Đây chỉ là phần cốt lõi của cơ chế gọi lại, chưa phải một retry policy hoàn chỉnh. Khi triển khai, cần xác định lỗi nào được retry, số lần tối đa, timeout tổng, backoff, idempotency và cách tránh lặp side effect. Không retry mọi exception hoặc tạo vòng lặp không có điều kiện dừng.

## 9. Streaming advisor khác gì call advisor?

`ChatClient` có hai kiểu thực thi chính:

| Kiểu gọi | Interface | Phương thức chain |
|---|---|---|
| Đồng bộ `.call()` | `CallAdvisor` | `adviseCall(...)` và `nextCall(...)` |
| Streaming `.stream()` | `StreamAdvisor` | `adviseStream(...)` và `nextStream(...)` |

`StreamAdvisor` xử lý `Flux<ChatClientResponse>`. Thay vì nhận một response hoàn chỉnh, advisor có thể quan sát hoặc biến đổi chuỗi response chunk.

Với advisor đơn giản, `BaseAdvisor` cung cấp triển khai mặc định cho cả call và stream. Trong streaming:

- `before(...)` chạy trên scheduler do `getScheduler()` trả về; mặc định là `Schedulers.boundedElastic()`.
- `after(...)` chỉ chạy với chunk mang finish reason, thường là chunk cuối; các chunk khác được chuyển tiếp không đổi.
- Nếu cần xử lý từng chunk, implement `StreamAdvisor` trực tiếp và biến đổi `Flux`.
- Không thực hiện thao tác blocking trên thread phát chunk. Chuyển việc blocking như truy vấn database sang scheduler phù hợp.

Ví dụ khung streaming advisor:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public class StreamInspectionAdvisor implements StreamAdvisor {

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Mono.just(request)
                .publishOn(Schedulers.boundedElastic())
                .map(this::prepare)
                .flatMapMany(chain::nextStream)
                .map(this::inspectChunk);
    }

    @Override
    public String getName() {
        return "StreamInspectionAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    private ChatClientRequest prepare(ChatClientRequest request) {
        return request;
    }

    private ChatClientResponse inspectChunk(ChatClientResponse response) {
        return response;
    }
}
```

Ví dụ chuyển bước chuẩn bị sang `boundedElastic` vì bước đó có thể thực hiện I/O blocking. Phần `inspectChunk` chạy trên luồng response; nếu nó cần I/O blocking, phải chuyển riêng sang scheduler thích hợp và cân nhắc tác động đến backpressure, thứ tự chunk và độ trễ.

## 10. Các advisor tích hợp sẵn trong Spring AI

Spring AI cung cấp nhiều advisor để tránh phải tự xây dựng các mẫu xử lý phổ biến.

| Advisor / nhóm | Vị trí hoặc nhiệm vụ chính | Khi nên dùng |
|---|---|---|
| `SessionMemoryAdvisor` và `SessionTurnAdvisor` qua `SessionAdvisors` | Quản lý hội thoại theo session và dựng ngữ cảnh cho request | Chat nhiều lượt cần lịch sử có cấu trúc |
| `MessageChatMemoryAdvisor` | Đưa message lịch sử vào prompt | Dự án còn dùng API ChatMemory cũ; lưu ý API này deprecated từ Spring AI 2.1 và dự kiến loại bỏ ở 3.0 |
| `QuestionAnswerAdvisor` | Truy vấn `VectorStore` và bổ sung tài liệu theo mô hình Naive RAG | RAG đơn giản, cần tích hợp nhanh |
| `RetrievalAugmentationAdvisor` | Điều phối pipeline RAG theo các building block | RAG cần tùy biến truy vấn, retrieval và augmentation |
| `ReReadingAdvisor` | Bổ sung lại câu hỏi vào prompt theo chiến lược RE2 | Thử nghiệm kỹ thuật tăng khả năng model chú ý câu hỏi |
| `ToolCallingAdvisor` | Điều phối vòng lặp tool calling | Thực thi tool call và gửi kết quả tool trở lại model |
| `SafeGuardAdvisor` | Chặn nội dung theo guardrail đơn giản | Thêm lớp kiểm tra an toàn trước khi trả lời |
| `SimpleLoggerAdvisor` | Ghi nhận request/response | Debug có kiểm soát trong môi trường phù hợp |

`ChatClient` tự đăng ký `ToolCallingAdvisor` nếu auto-registration được bật và chain chưa có advisor sở hữu tool lifecycle. Cơ chế này cho phép tool được thêm ở runtime bởi advisor khác vẫn được thực thi. Nếu tự cung cấp một advisor triển khai marker `ToolAdvisor`, framework có thể nhận biết chain đã quản lý tool calling và không thêm một vòng tool calling thứ hai.

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` và abstraction `ChatMemory` đã deprecated để chuyển sang session memory. Với dự án mới, nên đọc hướng dẫn session memory hiện hành thay vì bắt đầu từ API cũ.

## 11. Chọn vị trí can thiệp theo yêu cầu

Không phải mọi logic đều nên trở thành advisor. Hãy đặt logic ở nơi gần trách nhiệm nhất:

| Nhu cầu | Điểm mở rộng phù hợp | Lý do |
|---|---|---|
| Tạo nội dung system/user theo nghiệp vụ | `ChatClient` prompt/template | Đây là dữ liệu đầu vào cụ thể của request |
| Nạp lịch sử và truy xuất context lặp lại | Advisor bộ nhớ/RAG | Có thể tái sử dụng trên nhiều service và client |
| Đo thời gian quanh model call | `BaseAdvisor` | Cần xử lý trước và sau chain |
| Chặn request trước provider | Advisor có policy gate | Có thể dừng chain trước khi gọi model |
| Cache response và bỏ qua model khi hit | `CallAdvisor`/`StreamAdvisor` | Cần quyết định có gọi phần còn lại của chain hay không |
| Xử lý từng token/chunk | `StreamAdvisor` | Cần làm việc với `Flux` |
| Kiểm tra quyền truy cập database hoặc giao dịch | Service/domain layer | Đây là ranh giới bảo mật và nghiệp vụ của backend |
| Thực thi side effect sau phản hồi | Application workflow/service | Cần transaction, idempotency và authorization rõ ràng |

Advisor có thể giúp tổ chức pipeline, nhưng không nên biến nó thành nơi chứa toàn bộ nghiệp vụ. Những quy tắc ảnh hưởng đến quyền, tiền, dữ liệu hoặc giao dịch vẫn cần được kiểm tra tại service/domain layer trước khi thực hiện side effect.

## 12. Observability và bảo vệ dữ liệu

Spring AI tích hợp advisor vào observability. Mỗi advisor có thể được ghi nhận bằng observation riêng với tên và thứ tự, giúp nhìn thấy thời gian thực thi và vị trí trong chain. Trace có thể thể hiện các advisor như các span lồng nhau.

Các chỉ số hữu ích:

- Thời gian của từng advisor và tổng thời gian chain.
- Advisor nào thường làm tăng latency do truy xuất hoặc I/O.
- Số lần cache hit, tool loop hoặc retry nếu advisor cung cấp metric.
- Tỷ lệ request bị chặn hoặc lỗi tại từng bước.
- Tỷ lệ lỗi call/stream và số lần client hủy stream.

Không log toàn bộ prompt/response theo mặc định trong production. Request có thể chứa dữ liệu cá nhân, tài liệu nội bộ, token hoặc thông tin từ tenant khác. Nếu dùng `SimpleLoggerAdvisor`, hãy chọn trường được phép ghi, che dữ liệu nhạy cảm và giới hạn quyền đọc log. Tên advisor nên ổn định, dễ nhận diện và không chứa dữ liệu người dùng.

## 13. Lỗi thường gặp khi sử dụng Advisor

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Advisor không chạy khi dùng `.stream()` | Chỉ implement `CallAdvisor` | Implement `StreamAdvisor` hoặc dùng `BaseAdvisor` |
| Context không có tham số runtime | Chưa truyền `.advisors(spec -> spec.param(...))` hoặc key không khớp | Kiểm tra key và truyền tham số ở mọi request cần advisor |
| Advisor chạy sai thứ tự | Giá trị order không phù hợp hoặc bị trùng | Đặt order tường minh và kiểm tra chiều response unwind |
| Response bị xử lý nhiều lần | Advisor nằm ngoài một recursive/tool loop | Đặt order theo vị trí muốn chạy một lần hay mỗi vòng |
| Streaming bị chậm hoặc nghẽn | Thực hiện blocking I/O trên thread phát chunk | Dùng scheduler phù hợp và kiểm soát backpressure |
| Retry lặp vô hạn | Không có attempt limit hoặc điều kiện dừng | Đặt giới hạn, timeout tổng và phân loại lỗi retryable |
| Tool được thực thi hai lần | Có hai advisor cùng quản lý tool calling | Dùng `ToolAdvisor` đúng cách hoặc tắt auto-registration có chủ đích |
| Lộ prompt hoặc dữ liệu nhạy cảm trong log | Logger ghi toàn bộ request/response | Tùy chỉnh hàm log, masking và retention |
| Advisor chứa quá nhiều nghiệp vụ | Dùng extension point thay cho service/domain layer | Tách kiểm tra quyền và side effect về service chuyên trách |

## 14. Kiểm thử Advisor

Nên kiểm tra advisor độc lập bằng request/response giả và kiểm thử tích hợp với `ChatClient` bằng `ChatModel` test double khi phù hợp.

Các trường hợp nên có:

- `before(...)` tạo request mới với prompt/context đúng.
- `after(...)` nhận đúng response và trả về kết quả theo hợp đồng.
- Thiếu advisor parameter thì fail rõ ràng, không dùng nhầm tenant mặc định.
- Thứ tự advisor đúng ở cả chiều request và response.
- `.call()` và `.stream()` đều chạy nếu advisor tuyên bố hỗ trợ cả hai.
- Với stream, các chunk được giữ đúng thứ tự và không bị block bởi I/O.
- Advisor chặn request không gọi model nếu đó là hành vi dự kiến.
- Recursive advisor không vượt số vòng đã cấu hình.
- Lỗi từ advisor được ánh xạ rõ và không bị nuốt thành câu trả lời rỗng.
- Log/trace không chứa prompt hoặc dữ liệu nhạy cảm ngoài chính sách.

Không nên chỉ kiểm tra số lần model được gọi. Hãy kiểm tra cả nội dung prompt cuối cùng mà model nhận, thứ tự advisor, response cuối và các side effect liên quan.

## 15. Checklist thiết kế Advisor

- [ ] Đã xác định rõ điểm cần can thiệp: trước model, sau model, quanh chain hay từng stream chunk.
- [ ] Đã chọn `BaseAdvisor`, `CallAdvisor` hay `StreamAdvisor` đúng với luồng thực thi.
- [ ] Đã đăng ký advisor mặc định hoặc theo request đúng phạm vi.
- [ ] Đã đặt `getOrder()` tường minh và hiểu chiều request/response.
- [ ] Đã dùng advisor context cho state nhỏ và key có namespace.
- [ ] Đã kiểm tra mọi runtime parameter và xác thực nguồn dữ liệu.
- [ ] Đã dùng `chain.copy(this)` nếu cần gọi lại phần chain còn lại.
- [ ] Đã đặt giới hạn retry/loop, timeout và idempotency.
- [ ] Đã xử lý blocking I/O đúng scheduler trong streaming.
- [ ] Đã hiểu advisor built-in nào đã được auto-register, đặc biệt ToolCallingAdvisor.
- [ ] Đã chuyển từ MessageChatMemoryAdvisor sang session memory nếu dùng Spring AI 2.1 trở lên.
- [ ] Đã kiểm thử call, stream, thứ tự, lỗi và trường hợp chặn request.
- [ ] Đã cấu hình observability và bảo vệ dữ liệu trong log/trace.

## Tài liệu tham khảo

- [Spring AI Reference – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – BaseAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html)
- [Spring AI Javadoc – ChatClientRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI Javadoc – ChatClientResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI Javadoc – CallAdvisorChain](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/CallAdvisorChain.html)
- [Spring AI Javadoc – StreamAdvisorChain](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisorChain.html)

## Kết luận

Advisor là điểm mở rộng bao quanh luồng thực thi của `ChatClient`. Nó có thể bổ sung hoặc kiểm tra request trước model, xử lý response sau model, điều phối việc gọi tiếp theo hoặc làm việc với từng chunk streaming. Trong Spring AI 2.1, `BaseAdvisor` phù hợp cho logic before/after dùng chung, còn `CallAdvisor` và `StreamAdvisor` dành cho trường hợp cần kiểm soát chain sâu hơn. Hãy chọn đúng vị trí can thiệp, đặt order rõ ràng, truyền state qua advisor context, kiểm soát recursive call và bảo vệ dữ liệu trong observability.
