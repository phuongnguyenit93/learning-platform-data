# Điểm mở rộng

## Phân biệt Advisor với lớp dịch vụ nghiệp vụ

Trong ứng dụng Spring AI, một lời gọi mô hình thường cần nhiều bước dùng chung: bổ sung ngữ cảnh, truy xuất tài liệu, quản lý phiên hội thoại, kiểm tra an toàn, ghi nhận thời gian và xử lý response. Spring AI cung cấp **Advisor** để bao quanh lời gọi `ChatClient` và tổ chức các bước đó thành một chuỗi có thứ tự.

Lớp dịch vụ nghiệp vụ (application/domain service) giải quyết một mục tiêu của sản phẩm: tra cứu đơn hàng, tạo bản tóm tắt hồ sơ, phân loại yêu cầu hỗ trợ hoặc đề xuất bước tiếp theo. Service điều phối repository, quyền truy cập, quy tắc nghiệp vụ và các lời gọi AI cần thiết. Advisor xử lý một mối quan tâm tái sử dụng quanh lần gọi AI, còn service quyết định khi nào và vì sao cần gọi AI trong quy trình.

```mermaid
flowchart TD
    A[HTTP Controller / Message Handler] --> B[Business Application Service]
    B --> C[Validate input and authorize]
    C --> D[Load domain data / apply business rules]
    D --> E[ChatClient request]
    E --> F[Advisor chain]
    F --> G[Session / RAG / Guardrail / Observability]
    G --> H[ChatModel]
    H --> G
    G --> E
    E --> I[Business Service validates and uses AI result]
    I --> J[DTO / Domain result]
```

### 1. Advisor là gì?

Advisor là thành phần tham gia vào vòng đời của một request `ChatClient`. Nó có thể xem request trước khi gửi đến model, bổ sung hoặc biến đổi prompt, chuyển tiếp đến advisor kế tiếp, đọc response sau khi model trả về, hoặc chặn request và tự tạo response phù hợp.

Spring AI tổ chức các advisor thành một **advisor chain**. Mỗi advisor tập trung vào một mối quan tâm có thể tái sử dụng ở nhiều lời gọi AI. Ví dụ:

- Bổ sung lịch sử hội thoại từ session.
- Truy xuất tài liệu liên quan và thêm vào ngữ cảnh (RAG).
- Kiểm tra hoặc lọc nội dung trước/sau khi gọi model.
- Ghi nhận thời gian, tên advisor và trạng thái xử lý.
- Áp dụng một chiến lược biến đổi prompt dùng chung.
- Điều phối vòng lặp tool calling.

Advisor thường được đăng ký trên `ChatClient.Builder` bằng `defaultAdvisors(...)`, hoặc được bổ sung cho một request bằng `.advisors(...)`. Các advisor mặc định phù hợp với những bước cần chạy trên mọi lời gọi qua client đó; advisor theo request phù hợp khi một use-case cần thêm hành vi riêng.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(sessionAdvisor, retrievalAdvisor, timingAdvisor)
    .build();

String answer = chatClient.prompt()
    .user(question)
    .advisors(advisors -> advisors.param("sessionId", sessionId))
    .call()
    .content();
```

Đoạn code minh họa việc đăng ký advisor dùng chung và truyền tham số lúc gọi. Tên tham số cụ thể phải theo hợp đồng của advisor đang sử dụng; không dùng một session ID cố định cho tất cả người dùng.

### 2. Lớp dịch vụ nghiệp vụ là gì?

Service nghiệp vụ biểu diễn một hành động hoặc quy trình của ứng dụng. Nó biết các khái niệm miền như khách hàng, đơn hàng, hóa đơn, quyền truy cập, trạng thái xử lý và điều kiện hoàn tất. Service thường gọi nhiều thành phần theo một trình tự có ý nghĩa nghiệp vụ:

1. Kiểm tra input và quyền của người gọi.
2. Tải dữ liệu cần thiết từ repository hoặc service khác.
3. Áp dụng quy tắc nghiệp vụ và xác định dữ liệu được phép đưa vào prompt.
4. Gọi `ChatClient` nếu tác vụ cần khả năng của model.
5. Kiểm tra kết quả AI theo hợp đồng và dữ liệu có thẩm quyền.
6. Lưu thay đổi hoặc trả kết quả cho tầng gọi.

Service không nên phụ thuộc vào chi tiết thứ tự của các advisor để thực thi quy tắc cốt lõi. Ví dụ, việc người dùng có quyền xem đơn hàng phải được xác minh bởi ứng dụng trước khi gửi thông tin đơn hàng vào prompt. Một `SafeGuardAdvisor` có thể hỗ trợ kiểm soát nội dung model, nhưng không thay thế authorization trên dữ liệu thật.

### 3. So sánh trách nhiệm

| Tiêu chí | Advisor | Business service |
| --- | --- | --- |
| Phạm vi | Quanh một lời gọi `ChatClient` | Một use-case hoặc quy trình nghiệp vụ |
| Câu hỏi chính | Request/response AI cần được xử lý chung như thế nào? | Người dùng đang thực hiện hành động nghiệp vụ nào? |
| Dữ liệu | Prompt, response, advisor context và metadata của lần gọi | Entity, repository, quyền, trạng thái và quy tắc domain |
| Tái sử dụng | Qua nhiều request/client có cùng concern | Qua nhiều controller, job hoặc entry point của cùng use-case |
| Thứ tự | Được điều khiển bởi `getOrder()` trong chain | Được điều khiển bởi luồng nghiệp vụ trong service |
| Gọi model | Thường tiếp tục chain để model được gọi; một số advisor có thể chặn hoặc gọi lại | Quyết định có cần gọi model hay không và sử dụng kết quả ra sao |
| Kiểm thử | Chain, biến đổi request/response, order, call/stream | Quy tắc nghiệp vụ, quyền, persistence và kết quả use-case |
| Ví dụ | Session memory, RAG, logging, guardrail | Tạo báo cáo, tra cứu đơn hàng, duyệt yêu cầu hoàn tiền |

Một advisor có thể gọi service hoặc một component hỗ trợ, nhưng không nên trở thành nơi chứa toàn bộ use-case. Ngược lại, service có thể cấu hình tham số advisor cho một lần gọi mà không cần tự triển khai lại logic của advisor.

### 4. Một request đi qua Advisor chain như thế nào?

Với một lần gọi `ChatClient`, Spring AI tạo `ChatClientRequest` từ prompt và tạo ngữ cảnh advisor cho lần gọi. Các advisor được sắp theo thứ tự; mỗi advisor xử lý request rồi gọi phần tiếp theo trong chain. Advisor cuối do framework cung cấp gửi request đến `ChatModel`.

Khi model trả kết quả, response đi ngược qua chain dưới dạng `ChatClientResponse`. Mỗi advisor có thể quan sát hoặc biến đổi response trước khi trả lại cho tầng gọi. Vì vậy, advisor có thể thực hiện cả công việc trước và sau model call.

```mermaid
sequenceDiagram
    participant S as Business Service
    participant C as ChatClient
    participant A1 as Advisor A
    participant A2 as Advisor B
    participant M as ChatModel

    S->>C: prompt().call()
    C->>A1: ChatClientRequest
    Note over A1: Kiểm tra / bổ sung context
    A1->>A2: nextCall(request)
    Note over A2: RAG / guardrail / metrics
    A2->>M: Request đã chuẩn bị
    M-->>A2: ChatResponse
    A2-->>A1: ChatClientResponse
    Note over A1: Xử lý response
    A1-->>C: ChatClientResponse
    C-->>S: Kết quả
```

Một advisor có thể không gọi advisor kế tiếp. Ví dụ, guardrail có thể chặn request và tạo response từ chối. Advisor cũng có thể gọi phần còn lại của chain nhiều lần, như vòng lặp tool calling hoặc retry có kiểm soát. Vì vậy, không nên giả định mỗi advisor hoặc model chỉ chạy đúng một lần trong mọi use-case.

Các advisor đứng sau một advisor đệ quy có thể chạy lại ở mỗi vòng lặp. Ví dụ, trong tool calling, phần chain phía sau `ToolCallingAdvisor` có thể được thực thi cho từng vòng model/tool. Khi đo latency, usage hoặc ghi log, hãy phân biệt thời gian của toàn bộ use-case với số lần model call thực tế.

### 5. Thứ tự Advisor và chiều xử lý response

Thứ tự được xác định bởi `getOrder()` theo hợp đồng `Ordered` của Spring:

- Giá trị order thấp hơn được chạy trước khi request đi xuống chain.
- Advisor đầu tiên xử lý request đầu tiên và xử lý response cuối cùng.
- Advisor cuối cùng xử lý request sau cùng và xử lý response đầu tiên.
- Nếu hai advisor có cùng order, thứ tự tương đối không được bảo đảm.

Ví dụ: advisor A có order `0`, advisor B có order `100`. Request đi A → B → model; response quay lại model → B → A. Hãy chọn order dựa trên dữ liệu mà advisor cần đọc và kết quả mà advisor cần quan sát.

Không dùng order như một cơ chế bảo mật duy nhất. Nếu dữ liệu không được phép gửi tới model, phải loại bỏ hoặc từ chối ở service/authorization layer trước khi tạo request. Advisor có thể thêm lớp bảo vệ cho luồng AI, nhưng không nên là nơi duy nhất enforce quyền truy cập hệ thống.

### 6. Ví dụ Advisor tập trung vào đo thời gian

Một concern dùng chung là đo thời gian advisor chain xử lý request. Advisor sau đây chỉ ghi nhận thời gian và lỗi, không ghi nội dung prompt hoặc response để tránh lộ dữ liệu:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class TimingAdvisor implements CallAdvisor {

    private static final Logger log = LoggerFactory.getLogger(TimingAdvisor.class);

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long startedAt = System.nanoTime();
        try {
            return chain.nextCall(request);
        }
        finally {
            long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
            log.info("advisor={} elapsedMs={}", getName(), elapsedMs);
        }
    }

    @Override
    public String getName() {
        return "timing-advisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }
}
```

Advisor này đo thời gian của phần chain nằm phía sau nó, bao gồm các advisor chạy sau và model call. Nếu muốn đo riêng thời gian của model hoặc từng concern, đặt các advisor đo lường ở những vị trí phù hợp và dùng trace/correlation ID chung.

`CallAdvisor` chỉ áp dụng cho `.call()`. Nếu `ChatClient` còn dùng `.stream()`, cần triển khai thêm `StreamAdvisor` với `adviseStream(...)` và xử lý `Flux<ChatClientResponse>` phù hợp. Không thể giả định một advisor chỉ triển khai call sẽ tự quan sát streaming.

### 7. Đăng ký Advisor trên ChatClient

Advisor dùng chung có thể được đăng ký lúc tạo client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, TimingAdvisor timingAdvisor) {
        return builder
            .defaultAdvisors(timingAdvisor)
            .build();
    }
}
```

Nếu cần advisor cho một request riêng, dùng `.advisors(...)` ở request spec:

```java
String answer = chatClient.prompt()
    .user(question)
    .advisors(advisors -> advisors.advisors(requestOnlyAdvisor))
    .call()
    .content();
```

Giữ cấu hình dùng chung ở builder giúp các lời gọi qua client có hành vi nhất quán. Advisor theo request phù hợp với một tính năng chỉ xuất hiện trong một use-case. Tham số runtime như conversation ID, tenant context hoặc retrieval filter nên được truyền bằng API parameter/context đã được advisor định nghĩa, không lưu vào field mutable của một advisor singleton.

### 8. Service nghiệp vụ điều phối AI như thế nào?

Ví dụ một use-case hỗ trợ khách hàng cần giải thích trạng thái đơn hàng. Service phải kiểm tra quyền đọc đơn hàng, tải dữ liệu có thẩm quyền, sau đó dùng `ChatClient` để diễn đạt thông tin theo cách dễ hiểu.

```java
@Service
public class OrderExplanationService {

    private final OrderRepository orderRepository;
    private final OrderAuthorization orderAuthorization;
    private final ChatClient chatClient;

    public OrderExplanationService(
            OrderRepository orderRepository,
            OrderAuthorization orderAuthorization,
            ChatClient chatClient) {
        this.orderRepository = orderRepository;
        this.orderAuthorization = orderAuthorization;
        this.chatClient = chatClient;
    }

    public String explain(UUID orderId, UserId currentUser) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        orderAuthorization.requireCanRead(currentUser, order);

        OrderFacts facts = OrderFacts.from(order);

        return chatClient.prompt()
            .system("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Chỉ diễn đạt thông tin được cung cấp.
                Không tự suy đoán thời gian giao hàng hoặc trạng thái đơn.
                """)
            .user(user -> user.text("""
                Giải thích trạng thái đơn hàng cho khách hàng.
                Mã đơn: {orderId}
                Trạng thái: {status}
                Cập nhật gần nhất: {lastUpdate}
                """)
                .param("orderId", facts.orderId())
                .param("status", facts.status())
                .param("lastUpdate", facts.lastUpdate()))
            .call()
            .content();
    }
}
```

`OrderRepository`, `OrderAuthorization`, `OrderFacts`, `UserId` và `OrderNotFoundException` là kiểu minh họa thuộc ứng dụng. Service kiểm soát dữ liệu nào được phép gửi đi và khi nào model được gọi. Advisor đo thời gian hoặc thêm chính sách RAG/guardrail có thể bao quanh lời gọi này, nhưng không quyết định người dùng có quyền xem đơn hàng.

Không nên giữ một database transaction mở trong suốt thời gian chờ model nếu không cần. Hãy tải và kiểm tra dữ liệu trong phạm vi transaction ngắn, sau đó gọi provider ngoài transaction; nếu cần ghi kết quả, mở transaction riêng và xác minh lại điều kiện cập nhật.

### 9. Ví dụ Advisor và service phối hợp

Một cách tổ chức dễ bảo trì:

```text
OrderExplanationService
  ├─ kiểm tra quyền đọc Order
  ├─ tải OrderFacts
  └─ gọi ChatClient
       ├─ TimingAdvisor
       ├─ SessionAdvisor
       ├─ RetrievalAdvisor (nếu use-case cần tri thức ngoài)
       ├─ SafeGuardAdvisor
       └─ ChatModel
```

Service quyết định use-case cần dữ liệu đơn hàng nào, có cần tra cứu tài liệu hay không và kết quả sẽ được trả hoặc lưu ra sao. Advisor thực hiện các concern AI đã được cấu hình cho client. Không thêm `RetrievalAdvisor` vào mọi lời gọi chỉ vì ứng dụng có vector store; chỉ use-case cần tri thức truy xuất mới nên bật retrieval phù hợp.

### 10. Các Advisor có sẵn trong Spring AI

Spring AI cung cấp nhiều advisor cho những pattern thường gặp. Một số ví dụ trong Spring AI 2.1.0:

| Advisor / nhóm | Trách nhiệm | Service vẫn phải làm gì? |
| --- | --- | --- |
| `SessionAdvisors` | Đưa ngữ cảnh hội thoại của session vào prompt và quản lý lượt theo cấu hình | Xác thực chủ sở hữu session, chọn session ID từ server, áp dụng retention và quyền truy cập |
| `QuestionAnswerAdvisor` | Thực hiện RAG cơ bản bằng cách truy xuất từ `VectorStore` và bổ sung context | Chọn nguồn tri thức được phép, kiểm soát tenant/filter, xác minh hành động nghiệp vụ |
| `RetrievalAugmentationAdvisor` | Điều phối pipeline RAG theo các building block | Xác định use-case cần retrieval và chính sách nguồn dữ liệu |
| `ReReadingAdvisor` | Bổ sung prompt theo chiến lược đọc lại câu hỏi | Quyết định tác vụ nào cần chiến lược này và đánh giá chất lượng |
| `ToolCallingAdvisor` | Điều phối vòng gọi tool và đưa tool result trở lại model | Cung cấp tool có giới hạn, kiểm tra quyền và áp dụng quy tắc domain trong tool/service |
| `SafeGuardAdvisor` | Chặn hoặc từ chối nội dung theo chính sách guardrail | Enforce authorization, kiểm tra dữ liệu và quy tắc pháp lý/nghiệp vụ |
| `StructuredOutputValidationAdvisor` | Kiểm tra structured output và có thể yêu cầu model sửa dữ liệu không đạt schema | Validate quy tắc nghiệp vụ, đối chiếu nguồn dữ liệu và quyết định có lưu hay không |

Từ Spring AI 2.1.0, `ChatMemory` và `MessageChatMemoryAdvisor` đã deprecated để chuyển sang Session Memory. Với code mới, ưu tiên `SessionAdvisors` và tài liệu Session Memory của đúng release thay vì bắt đầu bằng API memory cũ.

`ToolCallingAdvisor` được `ChatClient` tự đăng ký trong cấu hình mặc định, trừ khi bị tắt hoặc đã có một `ToolAdvisor` phù hợp. Không đăng ký trùng một tool calling advisor. Dù model yêu cầu gọi tool, phần triển khai tool vẫn phải kiểm tra tham số, danh tính người gọi, quyền và trạng thái domain trước khi thực hiện.

`SafeGuardAdvisor` tích hợp sẵn là một lớp lọc từ nhạy cảm đơn giản. Nó hữu ích như ví dụ về advisor có thể chặn request, nhưng không phải hệ thống moderation toàn diện và không thay thế kiểm soát quyền, kiểm tra dữ liệu hoặc quy trình đánh giá rủi ro của sản phẩm.

### 11. Khi nào logic nên nằm trong Advisor?

Hãy cân nhắc Advisor khi logic có hầu hết các đặc điểm sau:

- Áp dụng quanh request/response của `ChatClient`.
- Có thể tái sử dụng ở nhiều service hoặc nhiều lời gọi AI.
- Không phụ thuộc sâu vào một quy trình nghiệp vụ cụ thể.
- Có thể mô tả như một bước xử lý request, response hoặc stream.
- Có cấu hình rõ ràng và có thể kiểm thử độc lập.

Ví dụ: thêm correlation metadata, đo thời gian, chuẩn hóa một phần prompt, truy xuất context dùng chung, kiểm tra nội dung AI hoặc quản lý session context.

Nếu logic cần biết “đơn hàng nào được hoàn tiền”, “khách hàng nào đủ điều kiện”, “hạn mức nào còn lại” hoặc “có cần ghi một giao dịch hay không”, đó là logic nghiệp vụ. Đặt nó trong service/domain layer và để Advisor chỉ cung cấp context hoặc guardrail hỗ trợ.

### 12. Khi nào không nên đưa logic vào Advisor?

Tránh dùng Advisor làm nơi chứa:

- Quy tắc nghiệp vụ quyết định trạng thái entity hoặc quyền lợi khách hàng.
- Quy trình transaction nhiều bước hoặc cập nhật nhiều aggregate.
- Authorization duy nhất cho repository, object storage hoặc API bên ngoài.
- Logic điều phối workflow không gắn với một lần gọi `ChatClient`.
- Logic controller như HTTP status, request binding hoặc response DTO.
- Trạng thái mutable dùng chung giữa nhiều request trong một singleton advisor.

Một Advisor có thể gọi component khác để thực hiện một concern, nhưng nếu nó điều phối nhiều repository, transaction và domain event, nó đã trở thành service nghiệp vụ bị đặt sai tầng. Khi đó hãy chuyển quy trình về service và giữ advisor tập trung vào request/response AI.

### 13. Advisor chỉ bao quanh ChatClient

Advisor chain được thực thi cho lời gọi `ChatClient`. Nếu code gọi trực tiếp `ChatModel.call(prompt)` hoặc gọi API provider bằng SDK riêng, advisor đã đăng ký trên `ChatClient` không tự chạy. Vì vậy:

- Dùng `ChatClient` khi muốn tận dụng Advisor chain và các tính năng cấp client.
- Nếu service dùng `ChatModel` trực tiếp, gọi riêng các component cần thiết hoặc tạo abstraction dùng chung phù hợp.
- Không giả định mọi request đến provider đều được guardrail, logging hoặc retrieval advisor xử lý.
- Kiểm tra tất cả đường gọi model khi đánh giá bảo mật và observability.

Đây là điểm quan trọng khi ứng dụng có cả `ChatClient`, `ChatModel` được inject trực tiếp và các integration gọi provider bên ngoài.

### 14. Advisor cho call và streaming

Spring AI tách interface theo hai kiểu thực thi:

| Interface | Phương thức | Dùng cho |
| --- | --- | --- |
| `CallAdvisor` | `adviseCall(ChatClientRequest, CallAdvisorChain)` | `.call()` với response hoàn chỉnh |
| `StreamAdvisor` | `adviseStream(ChatClientRequest, StreamAdvisorChain)` | `.stream()` với `Flux<ChatClientResponse>` |

Nếu advisor chỉ quan sát hoặc biến đổi response hoàn chỉnh, triển khai call advisor là đủ cho các request đồng bộ. Nếu client hỗ trợ streaming, hãy triển khai stream advisor tương ứng. Với stream, không gom toàn bộ response về bộ nhớ chỉ để xử lý một thao tác có thể thực hiện theo từng phần; nếu cần tổng hợp để ghi log cuối stream, dùng utility phù hợp và chú ý dữ liệu nhạy cảm.

Một số advisor có thể cần giữ state giữa request và response. Dùng advisor context được truyền trong request/response chain cho trạng thái theo lần gọi; không dùng field mutable trong singleton để lưu prompt hoặc user ID của request hiện tại.

### 15. Xử lý lỗi đúng tầng

Phân loại lỗi theo nơi chịu trách nhiệm:

| Loại lỗi | Nơi xử lý chính | Ví dụ |
| --- | --- | --- |
| Input không hợp lệ | Controller / validation layer | Thiếu order ID hoặc câu hỏi rỗng |
| Không có quyền | Security / business service | Người dùng đọc đơn hàng của tenant khác |
| Quy tắc domain vi phạm | Domain/application service | Đơn hàng đã hủy nên không thể yêu cầu thay đổi địa chỉ |
| Lỗi kỹ thuật quanh model call | Advisor hoặc AI gateway | Ghi metrics, thêm context, chuyển đổi lỗi provider theo chính sách |
| Model từ chối hoặc output sai schema | Guardrail/validation advisor và service | Phản hồi bị lọc hoặc DTO không đạt schema |
| Không thể hoàn tất use-case | Application service / controller | Trả lỗi nghiệp vụ hoặc trạng thái xử lý phù hợp |

Advisor có thể chặn request và tạo response từ chối. Nếu nó làm vậy, cần dùng cấu trúc refusal phù hợp để `ChatClient` và các advisor khác nhận diện đây là từ chối, không nhầm thành câu trả lời bình thường. Service vẫn phải quyết định cách chuyển trạng thái này thành kết quả use-case.

Không retry vô hạn trong advisor. Retry có thể lặp lại tool call, phát sinh chi phí hoặc nhân đôi tác động nếu downstream có side effect. Chỉ retry lỗi tạm thời, giới hạn số lần và bảo đảm tính idempotent khi cần.

### 16. Kiểm thử Advisor và service riêng biệt

Kiểm thử hai thành phần theo hợp đồng riêng của chúng:

| Test | Nội dung nên xác minh |
| --- | --- |
| Advisor unit test | Request được xử lý đúng, chain được gọi đúng số lần, response/error được xử lý, order đúng |
| Stream advisor test | Chunk được chuyển tiếp đúng thứ tự, lỗi và cancellation được xử lý |
| Advisor chain integration test | Các advisor chạy theo order, context và parameter đến đúng advisor |
| Service unit test | Authorization, domain rule, dữ liệu truyền vào ChatClient và cách xử lý output |
| Service integration test | Repository, transaction boundary và kết quả use-case |
| End-to-end test | Request thật đi qua controller, service, advisor chain và provider test/stub |

Với service, nên kiểm tra rằng không có lời gọi model nếu authorization thất bại hoặc dữ liệu đầu vào không đạt điều kiện. Với advisor, kiểm tra cả trường hợp chain thành công, phát exception và trả response từ chối. Có thể mock `CallAdvisorChain` để xác minh advisor gọi `nextCall(...)` đúng một lần đối với advisor đo thời gian đơn giản.

Không nên dùng một test tích hợp provider thật để kiểm tra mọi quy tắc domain. Tách test deterministic của service khỏi test có đầu ra LLM không tất định; ở integration test AI, kiểm tra cấu trúc, trạng thái, metadata và tiêu chí chấp nhận thay vì so sánh nguyên văn toàn bộ câu trả lời.

### 17. Các lỗi thiết kế thường gặp

| Thiết kế chưa phù hợp | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Đặt kiểm tra quyền đơn hàng trong Advisor | Đường gọi không qua client hoặc service khác có thể bỏ qua kiểm tra | Authorization trong service/security layer trước khi tạo prompt |
| Đặt toàn bộ workflow vào một Advisor | Advisor khó tái sử dụng và khó kiểm thử theo use-case | Tách workflow vào application service |
| Đưa RAG vào mọi request mặc định | Tăng latency/token và thêm dữ liệu không liên quan | Chỉ bật retrieval cho use-case cần nguồn tri thức |
| Lưu user/session ID trong field của Advisor singleton | Request đồng thời có thể dùng nhầm context | Truyền tham số theo từng request và advisor context |
| Chỉ triển khai `CallAdvisor` nhưng dùng streaming | Concern không chạy cho `.stream()` | Triển khai `StreamAdvisor` và kiểm thử stream |
| Dựa vào Advisor để bảo vệ mọi lời gọi model | Gọi `ChatModel` trực tiếp có thể bỏ qua chain | Kiểm tra mọi đường gọi model và enforce quyền ở tầng ứng dụng |
| Retry model call không giới hạn | Chi phí tăng và có thể lặp side effect | Giới hạn retry, phân loại lỗi và bảo đảm idempotency |

### 18. Checklist quyết định vị trí đặt logic

- [ ] Logic có áp dụng quanh nhiều lời gọi `ChatClient` không? Nếu có, cân nhắc Advisor.
- [ ] Logic có biểu diễn một use-case hoặc quy tắc domain không? Đặt trong service/domain layer.
- [ ] Logic có cần truy cập repository hoặc cập nhật trạng thái nghiệp vụ không? Service điều phối.
- [ ] Logic có chỉ xử lý prompt, response, context hoặc stream không? Có thể là Advisor.
- [ ] Logic bảo mật có được enforce trước khi dữ liệu đi vào prompt không?
- [ ] Đã xác định call, stream hay cả hai?
- [ ] Đã xác định advisor order và dữ liệu cần chia sẻ qua context chưa?
- [ ] Đã tránh trạng thái mutable dùng chung giữa các request chưa?
- [ ] Các đường gọi `ChatModel` trực tiếp đã được kiểm tra vì chúng không chạy qua ChatClient advisor chain?
- [ ] Advisor và service có unit test riêng cùng integration test phù hợp không?

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1.0 — Writing an Advisor](https://docs.spring.io/spring-ai/reference/api/advisors/custom.html)

### Tóm tắt

Advisor là extension point bao quanh lời gọi `ChatClient`, phù hợp với concern AI dùng chung như session context, retrieval, guardrail, logging và xử lý response. Business service điều phối use-case, kiểm tra quyền, tải dữ liệu, áp dụng domain rule và quyết định cách sử dụng kết quả model. Advisor chain có thứ tự riêng, request đi xuôi và response đi ngược; call và streaming dùng các interface tương ứng. Giữ ranh giới này giúp advisor tái sử dụng được, service vẫn thể hiện rõ quy trình nghiệp vụ và các quy tắc quan trọng không phụ thuộc vào việc một lời gọi có đi qua advisor chain hay không.
