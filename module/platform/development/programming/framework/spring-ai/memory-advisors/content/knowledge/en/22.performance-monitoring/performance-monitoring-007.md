# Sử dụng SimpleLoggerAdvisor để chẩn đoán có kiểm soát dữ liệu

> **Chương:** Hiệu năng và giám sát  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; lưu và truy xuất thông điệp, giới hạn cửa sổ, bộ nhớ ngữ nghĩa qua Vector Store, bảo vệ quyền riêng tư, kiểm soát chi phí và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `SimpleLoggerAdvisor` quan sát gì trong `ChatClient`, khi nào ghi log và sự khác biệt giữa `call()` với `stream()`.
2. Cấu hình mức log để chẩn đoán mà **không mặc định lưu prompt, lịch sử người dùng, tài liệu RAG hoặc phản hồi nguyên văn**.
3. Sử dụng `requestToString` và `responseToString` theo danh sách trường được phép (*allowlist*), thay vì serialize toàn bộ request/response.
4. Phân tích `getOrder()` với `MessageChatMemoryAdvisor`, RAG Advisor và `ToolCallingAdvisor`.
5. Phân biệt logging, tracing, metrics, token usage và tính bền vững của memory; biết khi nào cần dùng Micrometer Observability.
6. Chẩn đoán context tăng, latency cao, RAG thiếu nguồn, tool gọi lặp, streaming bị ngắt và lỗi JDBC mà không tạo thêm rủi ro dữ liệu.
7. Thiết kế cách bật chẩn đoán theo môi trường, thời hạn, người vận hành được phép và retention.
8. Viết kiểm thử phát hiện nội dung nhạy cảm lọt vào log hoặc log sai vị trí trong Advisor chain.

**Nguyên tắc:** Tìm câu trả lời cho “bước nào chạy, có bao nhiêu message, mất bao lâu, lỗi ở đâu” trước khi cân nhắc câu hỏi “nội dung thực tế là gì”. Trong đa số trường hợp vận hành, metadata, metrics và trace được kiểm soát là đủ.

**Phiên bản:** Các ví dụ chính dùng Spring AI 2.0.x/2.1.x: `org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor` hỗ trợ `CallAdvisor` và `StreamAdvisor`. Ở Spring AI 2.1, Chat Memory API cũ deprecated theo lộ trình Session Memory; yêu cầu bảo vệ log vẫn như nhau. Hãy kiểm tra dependency/Javadoc đang dùng; không sử dụng `AdvisedRequest` từ milestone cũ.

---

## 2. Vì sao logging cần giới hạn dữ liệu?

Một trợ lý học Java có hiện tượng lượt 1 trả lời nhanh, lượt 15 chậm và đôi khi dựa vào thông tin đã cũ. Câu hỏi vận hành là:

- Memory Advisor có được gọi và đọc được đúng hội thoại không?
- Cửa sổ có bao nhiêu message; RAG có trả thêm tài liệu không?
- Thời gian nằm ở JDBC memory, truy xuất Vector Store hay ChatModel?
- Token input/output có tăng theo số lượt không?
- Một request có nhiều vòng tool hoặc retry không?
- Stream hoàn tất, lỗi, hay bị client hủy?

Cách tiếp cận dễ gặp nhưng **không an toàn** là bật DEBUG và ghi mọi nội dung:

~~~text
request:
  UserMessage("PostgreSQL password=DEMO_SECRET_123 ...")
  MemoryMessage("Thông tin cá nhân ở lượt trước ...")
  RetrievedDocument("Nội dung tài liệu nội bộ ...")

response:
  AssistantMessage("Đây là dữ liệu của người dùng ...")
~~~

Chuỗi trên là dữ liệu giả lập. Một log shipper, dashboard, support engineer, backup hay nhóm có quyền truy cập logging platform có thể nhìn thấy nội dung dù họ không có quyền đọc hội thoại đó ở ứng dụng.

Một bản ghi hạn chế hơn:

~~~text
request: present=true messageCount=12 content=omitted
response: present=true generationCount=1 content=omitted
~~~

Hai dòng chỉ xác nhận số lượng và sự xuất hiện của đối tượng; chúng không chứa prompt, response hay memory. Những chỉ số như độ trễ p95, token usage, vector search latency và trạng thái ghi JDBC cần đo riêng.

### 2.1. Các mục tiêu không đồng nhất

| Mục tiêu | Cần quan sát | Tránh |
| --- | --- | --- |
| Chẩn đoán đúng | Bước chạy, order, trạng thái, token, latency và retry. | Kết luận chỉ từ một log request. |
| Ít dữ liệu | Trường được phép, correlation ID không tiết lộ danh tính. | `Prompt.toString()`, history hay `ChatResponse` nguyên dạng. |
| Vận hành rẻ | Sampling, retention ngắn, metric có cardinality thấp. | Bật DEBUG toàn cục vô thời hạn. |
| Quyền riêng tư | Phân quyền xem log, bảo vệ nơi lưu. | Nhầm không ghi log với không gửi dữ liệu cho model. |

`SimpleLoggerAdvisor` không phải một công cụ APM đầy đủ. Spring AI còn có Micrometer Observability để đo thời gian gọi ChatClient/Advisor/ChatModel/Vector Store/tool, và một số model cung cấp token usage.

---

## 3. SimpleLoggerAdvisor hoạt động thế nào?

### 3.1. Package và cấu trúc API

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor logger = new SimpleLoggerAdvisor();
~~~

Các constructor/method liên quan ở Spring AI 2.0/2.1:

~~~java
SimpleLoggerAdvisor();
SimpleLoggerAdvisor(int order);
SimpleLoggerAdvisor(
    Function<ChatClientRequest, String> requestToString,
    Function<ChatResponse, String> responseToString,
    int order
);
SimpleLoggerAdvisor.builder();
~~~

Đây là chữ ký **rút gọn**. Builder cho phép cấu hình `requestToString`, `responseToString` và `order`. Formatter request nhận `ChatClientRequest`; formatter response nhận **`ChatResponse`**, không phải `ChatClientResponse`. Mặc định order bằng `0`.

### 3.2. Trên đường call()

~~~mermaid
sequenceDiagram
    actor U as API/service
    participant L as SimpleLoggerAdvisor
    participant N as Advisor tiếp theo
    participant M as ChatModel
    U->>L: call()
    L->>L: logRequest nếu DEBUG
    L->>N: nextCall(request)
    N->>M: Gọi model nếu không short-circuit
    M-->>N: ChatResponse
    N-->>L: ChatClientResponse
    L->>L: logResponse nếu DEBUG
    L-->>U: ChatClientResponse
~~~

Logger ghi request, tiếp tục chain và ghi response khi nó quay về. Nếu downstream ném exception trước khi trả kết quả, log response **không nhất thiết xuất hiện**. Không thể suy từ thiếu response log rằng model chưa nhận request.

### 3.3. Trên đường stream()

Với `stream()`, Advisor nhận `Flux<ChatClientResponse>` từ `chain.nextStream(request)` và dùng `ChatClientMessageAggregator` để quan sát phản hồi tổng hợp. **Các chunks vẫn đi tới subscriber**: logger không đợi gom đủ rồi mới hiển thị.

~~~mermaid
flowchart TD
    R["ChatClient.stream()"] --> L["SimpleLoggerAdvisor: log request"]
    L --> N["StreamAdvisorChain.nextStream"]
    N --> C["Flux ChatClientResponse chunks"]
    C --> A["ChatClientMessageAggregator"]
    A --> U["Subscriber nhận chunks"]
    A --> G["Callback log aggregated response"]
~~~

Khi stream lỗi/hủy, callback response có thể không chạy như luồng hoàn tất. Log response từ SimpleLoggerAdvisor **không thay thế** theo dõi `onError`, `cancel`, chunk đầu hay thời gian toàn luồng.

### 3.4. Mức DEBUG điều khiển việc ghi

Để quan sát, tài liệu Spring AI có ví dụ:

~~~properties
# Chỉ nên thử trong môi trường kiểm soát nội dung.
logging.level.org.springframework.ai.chat.client.advisor=DEBUG
~~~

Cấu hình này bật DEBUG cho **cả package**, có thể tạo log từ các class khác. Có thể giới hạn hẹp hơn:

~~~properties
logging.level.org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor=DEBUG
~~~

Tuy nhiên, logger theo tên class vẫn áp dụng cho **mọi instance SimpleLoggerAdvisor** trong process. Nếu một nơi vẫn sử dụng formatter mặc định, bật DEBUG có thể khiến nội dung thô xuất hiện. Cần kiểm kê các instance trước khi bật.

---

## 4. Nguy cơ từ formatter mặc định và formatter tùy biến không đúng

Formatter request mặc định ở nhánh đã kiểm tra dùng biểu diễn của `ChatClientRequest`; formatter response có thể serialize `ChatResponse` thành JSON. Những đối tượng này có nội dung giàu ngữ cảnh, kể cả thông điệp từ ChatMemory, tool output và tài liệu RAG sau các Advisor bổ sung.

Không nên giả định mọi phiên bản serialize cùng một danh sách field. Với mục tiêu bảo mật, chỉ cần biết một field nhạy cảm **có thể** xuất hiện đã đủ để tránh ghi raw.

Ví dụ tài liệu Spring AI dùng formatter tùy biến hiển thị user message và generation. Đoạn sau là **ví dụ không an toàn với dữ liệu thật**:

~~~java
SimpleLoggerAdvisor risky = new SimpleLoggerAdvisor(
        request -> "request=" + request.prompt().getUserMessage(),
        response -> "response=" + response.getResult(),
        0
);
~~~

Custom formatter **không tự động có redaction**. Nếu vẫn gọi `getText()`, `getContents()`, `getResult().getOutput()` hoặc `toString()` trên request/response, rủi ro có thể tương đương log mặc định.

| Trường | Vì sao cần giới hạn? |
| --- | --- |
| Raw prompt/system/user text | Có PII, password, system prompt hoặc thông tin cá nhân. |
| History qua ChatMemory/Session | Có thể bao gồm nhiều lượt cũ không cần cho mục tiêu chẩn đoán. |
| `ChatClientRequest.context()` | Có thể chứa memory key, RAG source, metadata bảo mật. |
| `conversationId` và session ID | Cho phép liên kết nhiều log với một người và hỗ trợ thử đối tượng. |
| `ChatResponse` | Completion, tool call data và metadata có thể nhạy cảm. |
| RAG chunks/Vector Store hits | Có thể là tài liệu nội bộ hoặc memory riêng. |
| Tool arguments/results | ID nghiệp vụ, payload, tài nguyên ngoài. |
| Exception nguyên dạng | Một số lỗi chứa endpoint, payload hoặc thông tin request. |

**Không sử dụng log như kho lưu bản dự phòng của hội thoại.** Kho lịch sử có quyền, retention và khả năng xóa rõ ràng; logging platform không mặc nhiên có cùng chính sách.


---

## 5. Viết formatter an toàn theo allowlist

Một thiết kế ít rủi ro hơn là **không đọc nội dung message để tạo log**. Chỉ lấy số lượng message ở prompt và số generation ở response. Không dùng regex trên chuỗi JSON đã serialize làm lớp an toàn duy nhất: regex khó bao phủ tool payload, cấu trúc lồng nhau, ảnh, file và credential chưa biết định dạng.

### 5.1. Class SafeAiLogFields

~~~java
import java.util.function.Function;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.model.ChatResponse;

public final class SafeAiLogFields {

    private SafeAiLogFields() {
    }

    // Không đọc getText(), context(), metadata hoặc raw Prompt.toString().
    public static final Function<ChatClientRequest, String> REQUEST =
            request -> {
                if (request == null) {
                    return "request=absent content=omitted";
                }
                int count = request.prompt().getInstructions().size();
                return "request=present messageCount=" + count
                        + " content=omitted";
            };

    // Không serialize getResult(), getOutput() hoặc toàn bộ response.
    public static final Function<ChatResponse, String> RESPONSE =
            response -> {
                if (response == null) {
                    return "response=absent content=omitted";
                }
                int count = response.getResults().size();
                return "response=present generationCount=" + count
                        + " content=omitted";
            };
}
~~~

**Tại sao cách này giảm rủi ro?**

1. `request.prompt().getInstructions().size()` đếm các `Message` tại vị trí Advisor nhìn thấy.
2. `response.getResults().size()` đếm generation, không trích nội dung phản hồi.
3. Cả hai formatter chỉ tạo chuỗi từ trường số lượng và literal do ứng dụng kiểm soát.
4. Không log `ChatClientRequest.context()`, `conversationId`, raw metadata, user text hoặc tool result.
5. Không gọi một DLP model/network trong callback logging; kết quả không phụ thuộc thời gian truy cập dịch vụ ngoài.

**Giới hạn:** Số message/generation cũng có thể là thông tin nhạy cảm trong một số môi trường (ví dụ cho phép suy ra mức sử dụng của một người). Hãy đánh giá quyền xem log và chính sách retention. Ngoài ra, số message tại vị trí logger **không** đồng nghĩa số lượt, token hay số message được persist; `MessageWindowChatMemory` có thể thay đổi history theo chính sách riêng.

### 5.2. Đăng ký SimpleLoggerAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor safeLogger =
        new SimpleLoggerAdvisor(
                SafeAiLogFields.REQUEST,
                SafeAiLogFields.RESPONSE,
                0
        );
~~~

Hoặc bằng builder:

~~~java
SimpleLoggerAdvisor safeLogger =
        SimpleLoggerAdvisor.builder()
                .requestToString(SafeAiLogFields.REQUEST)
                .responseToString(SafeAiLogFields.RESPONSE)
                .order(0)
                .build();
~~~

Hai ví dụ tạo formatter ở mức `DEBUG` của `SimpleLoggerAdvisor`; không tự thay log level. Chọn cách nào phù hợp dependency, tránh đăng ký **hai instance** chỉ vì viết cả hai ví dụ.

### 5.3. Dùng trong ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ControlledAiLoggingConfiguration {

    @Bean
    ChatClient controlledChatClient(ChatModel model) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        SimpleLoggerAdvisor.builder()
                                .requestToString(SafeAiLogFields.REQUEST)
                                .responseToString(SafeAiLogFields.RESPONSE)
                                .order(0)
                                .build()
                )
                .build();
    }
}
~~~

Khi bật DEBUG cho class, với `call()` đơn giản:

~~~java
String answer = client.prompt()
        .user("Giải thích tác dụng của ChatMemory.")
        .call()
        .content();
~~~

Log dự kiến ở mức ý nghĩa:

~~~text
DEBUG SimpleLoggerAdvisor - request: request=present messageCount=1 content=omitted
DEBUG SimpleLoggerAdvisor - response: response=present generationCount=1 content=omitted
~~~

Đây là log **minh họa**, không cam kết chính xác dấu thời gian, tiền tố logger hoặc số generation của mọi provider. Trường count có thể lớn hơn nếu system prompt hoặc Memory/RAG Advisor thêm messages trước logger.

### 5.4. Những câu lệnh nên tránh

~~~java
// Nguy cơ rò prompt/history qua toString:
request -> request.toString();

// Nguy cơ rò nội dung user:
request -> request.prompt().getContents();

// Nguy cơ rò completion và tool calls:
response -> response.toString();

// Nguy cơ rò dữ liệu được Advisor truyền:
request -> request.context().toString();
~~~

Nếu mục đích thực sự cần biết “memory đã có bao nhiêu message”, hãy thêm một metric count trong repository/memory service được phân quyền, không mở formatter để log nguyên history.

---

## 6. Chọn vị trí logger trong Advisor chain

### 6.1. Order và chiều phản hồi

Advisor có `getOrder()` nhỏ hơn sẽ thực thi sớm hơn trên chiều request và bao ngoài trên chiều response. Với bảng giả lập:

| Advisor | Order minh họa | Vai trò |
| --- | --- | --- |
| `SimpleLoggerAdvisor` vòng ngoài | `-100` | Quan sát trước các Advisor phía sau. |
| `MemoryAdvisor` | `-50` | Đọc history từ memory/session. |
| `RetrievalAdvisor` | `-20` | Tìm tài liệu RAG. |
| `SimpleLoggerAdvisor` vòng trong | `0` | Quan sát request sau các bước bổ sung. |
| `ChatModelCallAdvisor` | `LOWEST_PRECEDENCE` | Gọi model. |

Các order trong bảng (trừ ý nghĩa `LOWEST_PRECEDENCE`) là **giả lập để giải thích nguyên tắc**, không khẳng định order mặc định Spring AI của từng Advisor.

~~~mermaid
flowchart TD
    U["Request của người dùng"] --> L1["Logger ngoài"]
    L1 --> M["Memory Advisor"]
    M --> R["RAG Advisor"]
    R --> L2["Logger trong"]
    L2 --> C["ChatModel"]
    C --> L2
    L2 --> R
    R --> M
    M --> L1
    L1 --> U
~~~

- Logger **ngoài Memory Advisor** có thể chỉ thấy input chưa được bổ sung history.
- Logger **trong Memory/RAG Advisor** có thể thấy `Prompt` đã giàu ngữ cảnh hơn.
- Nếu formatter chỉ đếm `getInstructions()`, sự khác biệt số lượng có thể giúp suy luận bước bổ sung message.
- Nếu formatter vô tình log raw, logger trong chain có thể tiết lộ **nhiều dữ liệu hơn**: history, RAG passages và tool data.

**Điểm quan trọng:** Order không thay security policy. Hai logger đều phải dùng formatter an toàn. Hơn nữa, số message có thể thay đổi do Advisor chuyển dữ liệu vào một template hoặc context, nên không kết luận RAG/Memory thất bại chỉ vì count không tăng.

### 6.2. Order mặc định và tool loop trong Spring AI 2.1

Tài liệu nhánh 2.1 cho biết:

~~~text
SimpleLoggerAdvisor default order = 0
ToolCallingAdvisor default order = HIGHEST_PRECEDENCE + 300
~~~

Khi tool calling tự động được đăng ký, logger với order 0 **nằm bên trong vòng tool**, nên có thể ghi nhiều lần cho một lượt user nếu model gọi tool nhiều vòng. Đừng suy luận “ba cặp log = ba người dùng gửi yêu cầu”. Cần đo `userTurnId`/`requestId` ở tầng ứng dụng bằng correlation ID an toàn, và đếm model invocations theo observation.

Nếu muốn quan sát mỗi lượt ngoài vòng tool, chọn order nhỏ hơn ToolCallingAdvisor (có thể dùng `Ordered.HIGHEST_PRECEDENCE + 100` ở nhánh phù hợp), **nhưng** phải xem cả các Advisor khác cùng thời điểm và thực sự xác nhận order qua cấu hình/trace. Không hard-code số thứ tự của một Advisor ở phiên bản khác mà không kiểm tra.

### 6.3. Vị trí chẩn đoán tùy giả thuyết

| Câu hỏi | Vị trí hoặc nguồn phù hợp | Giới hạn |
| --- | --- | --- |
| Có request vào ChatClient? | Logger ngoài + request correlation. | Không chứng minh model được gọi. |
| Memory có thêm bao nhiêu message? | Quan sát trước và sau Memory Advisor hoặc metric từ memory. | Logger đơn lẻ chỉ thấy một phía. |
| Retrieval làm prompt to hơn? | RAG observation và tổng token; logger hai vị trí nếu cần. | Message count không luôn tăng khi docs được ghép một message. |
| Tool gọi mấy vòng? | ToolCallingAdvisor/model observations, logger bên trong loop. | Số response logs không luôn bằng số tool calls. |
| Model tốn bao nhiêu token? | Model usage metadata/metrics. | Không suy từ số chunk hoặc số message. |
| JDBC chậm? | Timer quanh repository và database metrics. | Logger ngoài có latency tổng, không tự tách JDBC. |

---

## 7. Bật chẩn đoán ở môi trường phù hợp

### 7.1. Cấu hình mặc định bảo thủ

~~~yaml
# application.yml — mặc định, phù hợp điểm xuất phát cho production.
logging:
  level:
    org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor: INFO

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
~~~

Những thuộc tính `observations` được mô tả trong tài liệu Spring AI; tác dụng của chúng **độc lập** với `SimpleLoggerAdvisor`. `SimpleLoggerAdvisor` có cấu hình log level riêng. Ngay cả khi `log-prompt=false`, một instance dùng formatter mặc định vẫn có thể ghi raw khi bạn bật DEBUG cho class.

### 7.2. Profile chẩn đoán có kiểm soát

~~~yaml
# application-local-ai-debug.yml — chỉ dùng dữ liệu giả lập.
logging:
  level:
    org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor: DEBUG

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
~~~

Profile này **không được** tự động bật chỉ vì khách hàng thêm một query parameter. Nếu cần thao tác bật log trên production, cần quyền vận hành, phê duyệt, scope hẹp, TTL ngắn, audit thay đổi, và bảo đảm không có logger raw nào khác cùng class.

### 7.3. Không tự tạo một nút bật raw log công khai

Không nên triển khai endpoint như:

~~~text
GET /debug/ai?showPrompt=true&conversationId=<user-provided-id>
~~~

Một chức năng như vậy có thể biến công cụ chẩn đoán thành API xuất lịch sử trái quyền. Nếu tổ chức thật sự có chương trình debugging hỗ trợ người dùng, cần xác minh quyền sở hữu/consent, dùng môi trường an toàn, dữ liệu tối thiểu và quy trình kiểm duyệt; ưu tiên metrics và ID tương quan không chứa nội dung.

### 7.4. Sampling và retention

Đặt câu hỏi trước khi tăng log:

1. Cần quan sát 1% request hay mọi request?
2. Có thể chỉ lấy request gặp lỗi không? Nếu lỗi đến từ client, dữ liệu có thể đặc biệt nhạy cảm.
3. Dòng DEBUG tồn tại bao lâu ở local file, log shipper và backend tập trung?
4. Ai có quyền đọc, xuất, chia sẻ log?
5. Nếu người dùng yêu cầu xóa hội thoại, log chứa dữ liệu dẫn xuất sẽ được xử lý theo chính sách nào?
6. Có cảnh báo khi cấu hình log được bật ngoài thời gian phê duyệt không?

`SimpleLoggerAdvisor` không có cơ chế sampling theo tenant/consent tích hợp sẵn chỉ bằng constructor. Nếu cần sampling động, hãy thiết kế lớp logging/observability riêng có ranh giới quyền thay vì ghi raw rồi lọc sau.


---

## 8. Chẩn đoán ChatMemory mà không in lịch sử

### 8.1. Dữ liệu nào đi qua memory?

Với Chat Memory API cũ, một lượt hỏi sử dụng `MessageChatMemoryAdvisor` thường liên quan tới:

~~~mermaid
flowchart TD
    U["UserMessage + conversationId hợp lệ"] --> A["MessageChatMemoryAdvisor"]
    A --> G["ChatMemory.get(conversationId)"]
    G --> R[("ChatMemoryRepository / JDBC / Redis")]
    R --> P["Ghép lịch sử vào Prompt"]
    P --> L["ChatModel"]
    L --> W["Memory Advisor chuẩn bị ghi response"]
    W --> S["ChatMemory.add(...)"]
    S --> R
~~~

Khi chưa có chuyện gì rõ ràng để log, các metric hữu ích là:

- Memory read count, write count và số lỗi theo loại.
- Số message được trả về sau áp dụng window.
- Thời gian `get` / `add`, latency p50/p95/p99 và số timeout.
- Trạng thái conversation có được phân quyền đúng hay không.
- Số lượt có câu hỏi nối tiếp nhưng antecedent bị cắt khỏi cửa sổ.
- Dung lượng lưu trữ, kích thước record và chi phí JDBC/Redis.

**Không cần** ghi từng message ra file DEBUG để đo các mục này. Nếu cần biết vì sao một message bị loại khỏi window, dùng test fixture với dữ liệu giả và cơ chế debug tại repository có kiểm soát.

### 8.2. Ví dụ gắn Memory Advisor và logger an toàn

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build(),
                new SimpleLoggerAdvisor(
                        SafeAiLogFields.REQUEST,
                        SafeAiLogFields.RESPONSE,
                        0
                )
        )
        .build();
~~~

Truyền ID **đã được server xác minh quyền** theo từng request:

~~~java
String answer = client.prompt()
        .user("Tiếp tục ví dụ JDBC ở lượt trước.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedMemoryKey
        ))
        .call()
        .content();
~~~

Đây là API Chat Memory 1.x/2.0. Ở 2.1, sử dụng Session Advisors/`MemoryAdvisor.CONVERSATION_ID` hoặc helper `SessionAdvisors.session(...)` theo cấu hình tương ứng.

**Điểm chốt:** Đừng để custom formatter gọi `request.context().toString()` để “xem đúng conversationId chưa”. Nó có thể chứa toàn bộ map context, kể cả ID, tài liệu truy xuất và dữ liệu của những Advisor khác. Việc có đúng ID phải được kiểm tra tại tầng service/access-control, với dữ liệu test và assertion, không thông qua log raw trên production.

### 8.3. Message count khác token count

`MessageWindowChatMemory.maxMessages(12)` là giới hạn **số message**, không phải số token. Hai history cùng 12 message có thể có kích thước token rất khác nhau, ví dụ:

~~~text
History A: 12 thông điệp mỗi thông điệp 30 từ.
History B: 12 thông điệp gồm 2 file lỗi dài và 3 đoạn code lớn.
~~~

Log an toàn `messageCount=12` ở hai trường hợp này không cho biết mức chi phí như nhau. Muốn giải thích tăng chi phí, dùng usage từ model, đo input token theo provider hoặc estimator được kiểm chuẩn (không mặc định số ký tự = số token).

### 8.4. Những trạng thái memory không được suy từ log

| Log nhìn thấy | Có thể nói | Chưa thể nói |
| --- | --- | --- |
| `request present` | Logger đã thấy request ở vị trí của mình. | User có quyền với conversation, memory đã đọc thành công. |
| `messageCount=8` | Prompt tại điểm logger chứa tám message. | `ChatMemoryRepository` giữ đúng tám message trong DB. |
| `response present` | Logger nhận được response qua chain. | AssistantMessage đã được commit vào JDBC. |
| Không có response log | Có thể stream hủy/lỗi hoặc logging bị tắt. | Model chắc chắn chưa phát nội dung. |
| Hai response logs gần nhau | Có ít nhất hai lần logger quan sát response. | Có đúng hai lượt hỏi của người dùng; tool loop có thể lặp. |
| DEBUG không xuất hiện | Có thể mức log chưa bật hoặc Advisor không đi qua. | Memory chắc chắn không hoạt động. |

### 8.5. Readback và nguồn có thẩm quyền

Nếu câu hỏi cần xác minh “lượt trước đã được nhớ hay chưa”, hãy đọc lại memory repository hoặc Session event log **thông qua service đã phân quyền**. Không cố tái dựng history từ SimpleLoggerAdvisor logs, vì logger có thể được tắt, lấy mẫu, đặt trước memory, hoặc không chạy callback cuối khi stream bị hủy.

---

## 9. RAG, Vector Store và tool calling: vùng dữ liệu cần cảnh giác

### 9.1. Retrieval làm tăng rủi ro log content

Một RAG Advisor có thể thêm kết quả truy xuất vào `Prompt`. Nếu tài liệu là nội bộ hoặc có phân quyền tenant, `request.prompt().toString()` **sau** retrieval có thể ghi nội dung tài liệu đó vào logging platform. Ngay cả khi assistant trả lời an toàn, việc log raw prompt vẫn là sao chép dữ liệu nhạy cảm.

Mô hình:

~~~mermaid
flowchart LR
    M["ChatMemory / Session"] --> P["Prompt"]
    V["Vector Store search đúng quyền"] --> P
    T["Tool results"] --> P
    P --> L["SimpleLoggerAdvisor"]
    L --> A["ChatModel"]
    L -.-> D["Chỉ log metadata allowlist"]
~~~

Giữ filter tenant/conversation/source trên Vector Store ở backend và xác minh quyền của candidate **trước** đưa vào prompt. Logger không phải cơ chế phân quyền; một request trái quyền phải bị chặn sớm hơn.

### 9.2. Thông tin nào có thể log an toàn?

| Chẩn đoán | Dữ liệu gợi ý | Cần kiểm tra |
| --- | --- | --- |
| Retriever có được gọi? | `retrieval.attempted=true` / timer. | Không ghi query gốc nếu chứa PII. |
| Có document nào đạt ngưỡng? | Số lượng candidate hợp lệ. | Số kết quả có thể nhạy cảm trong một hệ cá nhân. |
| Vector latency cao? | `retrieval.durationMs`, outcome. | Tránh gắn raw source ID vào metric labels. |
| Sai collection/filter? | Mã chính sách filter và backend name allowlist. | Không log metadata filter chứa user/email/tenant riêng tư. |
| Candidate stale? | Số document bị loại do version/tombstone. | Không ghi text của document bị loại. |
| Tool loop nhiều lần? | Số model rounds, tên tool từ allowlist. | Tên tool cũng có thể nhạy cảm; không log args/results. |

Nếu yêu cầu audit phải giữ nguồn cụ thể, tạo **kho audit có quyền và retention riêng**. Không dùng `SimpleLoggerAdvisor` debug log làm nơi ghi lại toàn bộ provenance hoặc tool event.

### 9.3. ToolCallingAdvisor thay đổi số lượt logger chạy

Trên Spring AI 2.1, `ToolCallingAdvisor` có order mặc định `HIGHEST_PRECEDENCE + 300`. Với `SimpleLoggerAdvisor` mặc định order `0`, logger thường ở phía trong vòng tool và có thể nhìn các model invocations bổ sung.

~~~text
Request từ user (1)
  -> ToolCallingAdvisor
       -> model call #1 (yêu cầu công cụ)
       -> tool chạy
       -> model call #2 (dựa trên tool result)
       -> model call #3 (nếu còn vòng)
  -> Answer cho user
~~~

Dòng DEBUG có thể xuất hiện ba cặp request/response, nhưng chỉ **một** user turn. Đếm số lần gọi model bằng observation hoặc tool-loop metric theo phiên bản, không bằng grep chuỗi logger đơn thuần.

### 9.4. Không để logger mở rộng quyền truy xuất

Một người vận hành xem log không mặc nhiên có quyền đọc nội dung mà `VectorStore` đã trả cho người dùng khác. Vì vậy:

- Tầng ứng dụng kiểm tra quyền trước retrieval, tool và memory.
- SimpleLoggerAdvisor chỉ ghi dữ liệu allowlist phù hợp quyền của log reader.
- Observability exporter có chính sách riêng: tắt prompt/completion content theo mặc định.
- Các hệ cache/reranker/trace không giữ raw result nếu không có mục đích được phê duyệt.

---

## 10. Streaming: log phản hồi tổng hợp không phải log từng chunk

### 10.1. Ba API cần phân biệt

~~~java
Flux<String> textChunks = client.prompt()
        .user("Giải thích Spring AI streaming.")
        .stream()
        .content();

Flux<ChatResponse> modelChunks = client.prompt()
        .user("Giải thích Spring AI streaming.")
        .stream()
        .chatResponse();

Flux<ChatClientResponse> clientChunks = client.prompt()
        .user("Giải thích Spring AI streaming.")
        .stream()
        .chatClientResponse();
~~~

Các kiểu có trong `org.springframework.ai.chat.model.ChatResponse`, `org.springframework.ai.chat.client.ChatClientResponse` và Reactor `Flux`. **Ba dòng ở trên tạo ba nguồn/đường gọi độc lập nếu cùng được subscribe**; chỉ để minh họa API, không đăng ký tất cả trong một request muốn tính phí một lần.

`SimpleLoggerAdvisor` hoạt động tại tầng `Flux<ChatClientResponse>` và dùng aggregator để quan sát response tổng hợp. Nó **không** là callback từng token hoặc từng `String` text chunk.

### 10.2. Terminal signals

| Tín hiệu/điều kiện | Diễn giải | Có chắc có response log? |
| --- | --- | --- |
| `onNext` | Một chunk đang đi qua. | Không nhất thiết. |
| Finish reason ở generation | Dấu hiệu từ provider/model. | Chưa đủ để kết luận mọi bước thành công. |
| `onComplete` | Flux hoàn tất bình thường. | Tùy aggregator/provider, không hứa mọi trường hợp. |
| `onError` | Flux kết thúc bằng lỗi. | Có thể không có log response. |
| `cancel` | Subscriber dừng nhận. | Có thể không có log response; provider có thể ngừng trễ. |

Nếu muốn đo hủy/lỗi, dùng một custom `StreamAdvisor` có `doOnError` và `doFinally`, hoặc observation riêng, **chỉ ghi metadata an toàn**. Đừng bật raw logging ở mỗi `doOnNext` để “chắc chắn thấy chuyện gì xảy ra”: nó vừa tốn IO vừa nhân bản dữ liệu nhạy cảm.

### 10.3. Khi client ngắt trước khi memory ghi

Một người dùng có thể đóng tab sau khi nhận vài chunks. Model đã có thể sinh nội dung và phát tới UI, nhưng `MessageChatMemoryAdvisor` hoặc Session Advisor có thể chưa ghi phản hồi hoàn chỉnh. Nếu không thấy response log, không nên khẳng định chắc chắn message chưa tồn tại.

Muốn xác minh:

1. Xác định request/turn bằng correlation ID an toàn ở tầng ứng dụng.
2. Kiểm tra `onError`/`cancel`/timeout trong telemetry streaming.
3. Đọc trạng thái commit của memory/session từ repository/event log theo quyền.
4. Nếu cần lưu partial response, ghi trạng thái `INCOMPLETE` trong kho có schema, không giả thành AssistantMessage đầy đủ.
5. Xem retry/idempotency và tool events trước khi kết luận dữ liệu bị “mất”.

### 10.4. Tránh double-subscribe và logging side effects

~~~java
Flux<String> result = client.prompt()
        .user("Câu hỏi thử nghiệm")
        .stream()
        .content();

// Không khuyến nghị: subscription riêng có thể gọi lại upstream.
result.subscribe(chunk -> logger.debug("chunk=" + chunk));
return result;
~~~

Nếu code trên xuất hiện trong controller WebFlux, lần `subscribe()` riêng và framework HTTP có thể tạo hai luồng thực thi, hai lần gọi model hoặc side effect khác. Thay bằng một Publisher duy nhất với operator quan sát thích hợp (không log raw chunk) rồi trả cho framework.

### 10.5. Không dùng collectList().block() chỉ để log

~~~java
// Đáng tránh ở đường cần streaming thực sự.
String all = client.prompt()
        .user("Giải thích đầy đủ...")
        .stream()
        .content()
        .collectList()
        .block()
        .stream()
        .collect(Collectors.joining());
~~~

Nó giữ nhiều đoạn trong memory và đợi đến khi xong, làm mất lợi ích hiển thị dần. Muốn thống kê độ dài hoặc chi phí, dùng metadata/observation hoặc aggregator có giới hạn và chính sách, không log toàn bộ nội dung.

---

## 11. SimpleLoggerAdvisor khác Micrometer Observability ra sao?

### 11.1. Mục đích của từng lớp

| Công cụ | Phù hợp để biết | Không nên mặc định dùng để |
| --- | --- | --- |
| `SimpleLoggerAdvisor` | Request/response có đi qua vị trí Advisor không; tóm tắt fields allowlist. | Lưu raw history, đo histogram p95 hoặc thay audit log. |
| Spring AI ChatClient observation | Thời gian vòng ChatClient, trạng thái và thông tin advisor theo cấu hình. | Expose prompt/completion mặc định. |
| Spring AI Advisor observations | Latency từng Advisor, order và quan hệ span. | Cộng tất cả span lồng nhau thành tổng latency. |
| ChatModel usage/metrics | Token input/output và chi phí tính được theo tariff. | Suy ra số message đã persist. |
| Vector Store observation | Truy vấn/search latency, kết quả theo backend. | Xác minh ACL nếu không kiểm tra nguồn. |
| JDBC metrics/DB tracing | Connection pool, query latency, timeout. | Ghi SQL bindings có dữ liệu nhạy cảm. |
| Custom application metrics | Context size, memory read/write, reject, error, revoke. | Gắn user IDs/keys làm metric labels cao cardinality. |

Theo tài liệu, Spring AI có metric token usage tên `gen_ai.client.token.usage` khi model cung cấp thông tin. Tùy model/provider và đường tool, usage có thể đến trễ, thiếu hoặc không phản ánh tất cả vòng như kỳ vọng. Đừng tự suy ra chi phí chính xác từ số chunk.

### 11.2. Dữ liệu quan sát nội dung bị tắt theo mặc định

Các thuộc tính thường được tài liệu hỗ trợ:

~~~properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false
~~~

Chúng không tự kiểm soát `SimpleLoggerAdvisor` vì Advisor có logger riêng. Đồng thời, log của các tool/custom JDBC/HTTP client có thể là đường khác; cần rà soát toàn bộ ứng dụng và hệ giám sát, không chỉ vài property Spring AI.

### 11.3. Không cộng các span lồng nhau

Giả sử:

~~~text
ChatClient total:            820 ms
  Memory Advisor:            800 ms
    Retrieval Advisor:       710 ms
      Model call:            600 ms
~~~

Các khoảng bên trong **có thể đã nằm trong khoảng bên ngoài**. Không cộng 820 + 800 + 710 + 600 thành latency của một request. Hãy xem cây trace, mốc bắt đầu/kết thúc và các bước chạy song song, hoặc đo riêng “thời gian tự thân” của mỗi đoạn nếu công cụ hỗ trợ.

### 11.4. Phân biệt low-cardinality và high-cardinality

Một metric tag tốt thường là:

~~~text
operation = "memory-read"
outcome   = "success" | "error"
backend   = "jdbc" | "redis"
~~~

Không nên gắn:

~~~text
conversationId = mỗi UUID riêng
userEmail      = email thật
prompt         = toàn bộ câu hỏi
sourceDocument = raw file path nhạy cảm
~~~

Số lượng giá trị riêng biệt quá lớn làm tăng chi phí metrics và nguy cơ lộ danh tính. Những ID correlation cần để debug nên nằm trong trace/log có chính sách kiểm soát riêng, không trở thành dimension của mọi histogram.


---

## 12. Chẩn đoán có phương pháp thay vì bật raw log

Một quy trình điều tra nên bắt đầu bằng **giả thuyết có thể kiểm chứng**, rồi chọn phép đo ít rủi ro nhất. Không bật log prompt/completion chỉ vì chưa biết trường nào thực sự cần.

### 12.1. Lượt thứ mười chậm hơn lượt đầu

**Giả thuyết:** History dài hơn và input tokens tăng.

**Phép đo:** Message count ở điểm logger trước/sau memory; token usage thực tế; latency `ChatMemory.get`, ChatModel; số tài liệu RAG và số vòng tool.

**Cách kiểm chứng:** Dùng conversation thử nghiệm có độ dài đại diện, đo cùng model/cấu hình. Nếu message count không tăng nhưng input tokens tăng, kiểm tra bằng **fixture giả** có file/log dài hoặc RAG chunks; không ghi prompt thật để đoán nguyên nhân.

**Không kết luận:** `messageCount=12` chứng minh chắc chắn Memory Advisor là nguyên nhân; latency còn phụ thuộc DB pool, network/provider, tool hay RAG.

### 12.2. Câu nối tiếp mất ngữ cảnh

**Giả thuyết:** Memory Advisor không chạy, key sai, window cắt lượt cũ hoặc Session compaction bỏ chi tiết.

**Phép đo:** Kết quả kiểm tra quyền; Advisor registration/order; memory read success; số message; trạng thái lookup. Với conversation giả, đọc lại repository/Session log.

**Không làm:** In toàn bộ history thật vào logging platform. Nếu cần xem nội dung, dùng dữ liệu giả lập hoặc audit tool có quyền và retention riêng.

### 12.3. Truy xuất nhầm tài liệu RAG

**Giả thuyết:** Query rewrite sai, index chậm, metadata filter thiếu hoặc nguồn đã lỗi thời.

**Phép đo:** Retrieval attempted, latency, candidate count, filter-policy version, số candidate stale/đã xóa, verified-source count. Dùng test corpus có nhãn để đo Recall@K.

Nếu candidate trái tenant xuất hiện, đây là lỗi **phân quyền/tầng dữ liệu**; không xử lý bằng prompt “đừng trích thông tin tenant khác”.

### 12.4. Một HTTP request tạo nhiều model calls

**Giả thuyết:** ToolCallingAdvisor, retry/validation loop hoặc Flux bị subscribe hai lần.

**Phép đo:** User turns, ChatClient invocations, ChatModel calls, tool executions, retry count và terminal signals. Dùng correlation ID an toàn do server cấp.

Một request có thể sinh nhiều log từ `SimpleLoggerAdvisor` order 0 trong tool loop; không đồng nghĩa nhiều người dùng đã gửi yêu cầu.

### 12.5. Đã thấy phản hồi nhưng lượt sau không nhớ

**Giả thuyết:** Stream cancel, JDBC write lỗi, Session version conflict hoặc memory callback chưa hoàn tất.

**Phép đo:** Complete/error/cancel, memory-write outcome, database readback, commit status, request ID và số retry. Log response của `SimpleLoggerAdvisor` **không chứng minh** AssistantMessage đã được persist.

### 12.6. Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    S["Có lỗi chất lượng/hiệu năng"] --> O{"Đã có metrics/traces an toàn?"}
    O -->|Có| A["Khoanh vùng bước lỗi/chậm"]
    O -->|Chưa| B["Thêm observation + counter metadata"]
    A --> C{"Thiếu dữ liệu gì?"}
    B --> C
    C -->|Điểm Advisor| D["SimpleLoggerAdvisor allowlist"]
    C -->|DB/Vector Store| E["Timer + test readback"]
    C -->|Retry/stream/tool| F["Model/tool/terminal observations"]
    C -->|Cần xem nội dung| G["Fixture giả hoặc audit có quyền"]
    D --> H["Xác minh bằng test"]
    E --> H
    F --> H
    G --> H
    H --> R["Tắt debug, kiểm tra retention"]
~~~

---

## 13. Bảo mật log khi chạy production

### 13.1. Người xem log có thể không được xem memory

Một request có thể mang lịch sử nhiều người, dữ liệu tool, RAG nội bộ và system instructions. Quyền trên những kho này **không tự truyền sang logging platform**. Do đó, tối thiểu hóa dữ liệu **trước khi xuất** và quản lý ai được xem, sao chép, xóa, chia sẻ log.

### 13.2. Allowlist tốt hơn redact sau serialize

~~~text
Không ưu tiên:
  serialize tất cả -> regex thay password/email -> log

Ưu tiên:
  chọn vài trường an toàn -> format số/enum -> log
~~~

Regex không nhận diện mọi secret, media, dữ liệu tool lồng nhau và PII. Nếu bắt buộc giữ một phần nội dung để điều tra, cần data classification/DLP, consent hoặc căn cứ xử lý hợp lệ, quyền truy cập và retention riêng; không coi regex demo là lớp bảo vệ duy nhất.

### 13.3. Correlation ID có kiểm soát

Một ID do server sinh có thể nối các bước:

~~~text
HTTP -> Memory read -> RAG -> ChatModel -> Tool
     -> Memory write -> HTTP response
~~~

Không dùng raw `conversationId`, email hay prompt làm correlation ID. Với metrics, tránh biến requestId/conversationId thành label có cardinality cao. Trace/log chứa ID phải có quyền/retention; correlation ID **không phải** bằng chứng authorization.

Với Reactor/WebFlux, truyền context qua cơ chế được hỗ trợ; không mặc định ThreadLocal MDC đi qua mọi scheduler như servlet đồng bộ.

### 13.4. Retention của các kho khác nhau

| Kho | Dữ liệu | Chính sách |
| --- | --- | --- |
| ChatMemory/Session | Message/event của hội thoại. | Quyền, TTL/cửa sổ, xóa. |
| Vector Store | Embedding, text summary và metadata nguồn. | Provenance, tenant scope, xóa dữ liệu dẫn xuất. |
| Log tập trung | DEBUG, exception và context tùy chọn. | Quyền xem, retention, mã hóa, xóa. |
| Tracing/Metrics | Span/số liệu, có thể chứa ID. | Sampling, tags, retention, giới hạn payload. |

`ChatMemory.clear` không tự xóa log/trace. Bật DEBUG raw có thể tạo một **bản sao khó tìm hoặc xóa** khi người dùng yêu cầu quên. Giảm rủi ro tốt nhất là không ghi dữ liệu đó từ đầu.

### 13.5. Chính sách bật/tắt và đường xuất

1. DEBUG chỉ bật bởi cấu hình có quyền.
2. Không có endpoint công khai `showPrompt=true`.
3. Mọi instance `SimpleLoggerAdvisor` đang chạy đều dùng formatter an toàn.
4. Observability content logging vẫn tắt trừ ngoại lệ được phê duyệt.
5. Log shipper, dashboard, SIEM, backup có quyền/retention phù hợp.
6. Không dump raw exception có payload không rõ.
7. Sau mỗi lần nâng Spring AI, kiểm tra logger name, formatter mặc định và Advisor order.


---

## 14. Khi SimpleLoggerAdvisor không phải lựa chọn tốt nhất

### 14.1. Stream dài và bộ tổng hợp response

Code nguồn của `SimpleLoggerAdvisor.adviseStream` sử dụng `ChatClientMessageAggregator` để tổng hợp response rồi gọi formatter. Nghĩa là dù formatter chỉ xuất “generationCount”, aggregator vẫn có thể giữ nội dung tổng hợp **trong bộ nhớ tạm**. Không đưa nội dung vào file log giúp giảm nguy cơ persistence, nhưng vẫn phải cân nhắc overhead bộ nhớ khi có rất nhiều stream dài.

Với mục đích chỉ đếm chunk, đo elapsed time và biết COMPLETE/ERROR/CANCEL, một `StreamAdvisor` nhẹ **không cần giữ văn bản** thường hợp lý hơn SimpleLoggerAdvisor.

### 14.2. Ví dụ StreamAdvisor đo tín hiệu, không giữ chunk

~~~java
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class SafeStreamSignalsAdvisor implements StreamAdvisor {

    @Override
    public String getName() {
        return "SafeStreamSignalsAdvisor";
    }

    @Override
    public int getOrder() {
        return 10;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain
    ) {
        return chain.nextStream(request)
                .transformDeferred(source -> {
                    long start = System.nanoTime();
                    AtomicLong count = new AtomicLong();

                    return source
                            .doOnNext(chunk -> count.incrementAndGet())
                            .doFinally(signal -> {
                                long elapsedMs =
                                        (System.nanoTime() - start)
                                                / 1_000_000;

                                recordSafeMetric(
                                        signal.name(),
                                        count.get(),
                                        elapsedMs
                                );
                            });
                });
    }

    private void recordSafeMetric(
            String terminalSignal,
            long chunks,
            long durationMs
    ) {
        // Tùy ứng dụng: cập nhật Micrometer counter/timer.
        // Không truyền prompt, ChatResponse, ID riêng vào labels.
    }
}
~~~

Đây là ví dụ cấu trúc: `recordSafeMetric` cần được triển khai thực sự tại ứng dụng. `transformDeferred` tạo state per-subscription, tránh dùng `AtomicLong` chung giữa các hội thoại đồng thời. `doFinally` đo terminal signal và không tích lũy text.

**Giới hạn:** `chunkCount` đếm số phần tử ở đoạn `Flux` này, **không phải** số token; cancellation không bảo đảm provider dừng tính phí tức thì. Khi Model/Tool có nhiều vòng, số chunk không bằng số lần gọi model. Đừng tự `subscribe()` thêm một lần chỉ để đếm.

### 14.3. Timer ở đúng tầng

Muốn biết JDBC memory mất bao lâu, đo `ChatMemoryRepository.findByConversationId` hoặc Session read/write. Muốn biết RAG search chậm, đo `VectorStore.similaritySearch` hoặc retrieval service. Muốn biết token, lấy usage từ model. Một SimpleLoggerAdvisor ngoài chain không thể tự chia toàn bộ latency thành những phần này.

### 14.4. Audit có schema khác DEBUG log

Đối với action như `conversation.delete`, `memory.write.reject` hay `tenant.access.denied`, một **audit event có schema** và quyền/retention riêng phù hợp hơn dòng DEBUG không ổn định theo formatter. Audit cũng phải tối thiểu dữ liệu, không tự đổ toàn bộ transcript vào record.

---

## 15. Kiểm thử an toàn formatter và cấu hình

### 15.1. Dùng các sentinel không nhạy cảm

Tạo ba chuỗi thử nghiệm để kiểm tra không rò ra log:

~~~text
USER_ONLY_SENTINEL_47
ASSISTANT_ONLY_SENTINEL_89
CONTEXT_ONLY_SENTINEL_65
~~~

Đặt chúng vào UserMessage, AssistantMessage và `ChatClientRequest.context()`. Mục tiêu: formatter **không** xuất bất kỳ sentinel nào, kể cả khi code được sửa trong tương lai.

### 15.2. Unit test SafeAiLogFields

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class SafeAiLogFieldsTest {

    @Test
    void requestSummaryDoesNotExposeUserOrContext() {
        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("USER_ONLY_SENTINEL_47")),
                Map.of("secret", "CONTEXT_ONLY_SENTINEL_65")
        );

        String summary = SafeAiLogFields.REQUEST.apply(request);

        assertTrue(summary.contains("messageCount=1"));
        assertFalse(summary.contains("USER_ONLY_SENTINEL_47"));
        assertFalse(summary.contains("CONTEXT_ONLY_SENTINEL_65"));
    }

    @Test
    void responseSummaryDoesNotExposeAssistantText() {
        ChatResponse response = new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("ASSISTANT_ONLY_SENTINEL_89")
                ))
        );

        String summary = SafeAiLogFields.RESPONSE.apply(response);

        assertTrue(summary.contains("generationCount=1"));
        assertFalse(summary.contains("ASSISTANT_ONLY_SENTINEL_89"));
    }

    @Test
    void absentValuesDoNotTriggerRawSerialization() {
        assertEquals(
                "request=absent content=omitted",
                SafeAiLogFields.REQUEST.apply(null)
        );
        assertEquals(
                "response=absent content=omitted",
                SafeAiLogFields.RESPONSE.apply(null)
        );
    }
}
~~~

Test kiểm tra các hàm formatter, không kiểm tra có đúng log level DEBUG hay request/response được ghi đúng theo thời điểm. Nó cũng không kiểm tra log phát sinh từ JDBC, provider SDK, tracing hoặc tool khác.

### 15.3. Integration test với log appender

Khi có fake ChatModel và logging backend thử nghiệm:

1. Cấu hình một `ChatClient` chỉ dùng `SimpleLoggerAdvisor` với `SafeAiLogFields`.
2. Bật DEBUG cho logger class trong phạm vi test.
3. Gửi prompt chứa sentinel user; fake model trả sentinel assistant.
4. Bắt log bằng test appender (ví dụ Logback `ListAppender` nếu dependency sử dụng Logback).
5. Xác minh có các trường `messageCount` / `generationCount` như kỳ vọng.
6. Xác minh toàn bộ log thu được không chứa bất cứ sentinel nào.
7. Chuyển level về INFO và xác nhận không có request/response debug từ class đó.

**Lưu ý:** Đừng assert rằng toàn bộ hệ thống không có log khác khi chỉ kiểm tra appender của `SimpleLoggerAdvisor`. Với sản phẩm thật phải chạy thêm test trên các logger của model provider, tool, RAG, exception handler và observation exporter.

### 15.4. Test order và memory

Với một conversation giả và Memory Advisor:

1. Đặt logger ở ngoài Memory Advisor, ghi count.
2. Trong test riêng, đặt logger trong Memory Advisor, ghi count.
3. Gửi hai lượt liên tiếp và so sánh.
4. Đọc lại memory theo key giả để xác minh câu chuyện thực tế.
5. Không khẳng định count phải tăng đúng N nếu Advisor dùng system prompt hoặc gộp history vào một message.
6. Xác nhận cả hai log không chứa sentinel hoặc raw internal memory key.

### 15.5. Test streaming, error và tool loop

Dùng fake streaming model phát ba chunks rồi một terminal signal, thêm kịch bản lỗi/cancel. Dùng `StepVerifier` từ `reactor-test` để kiểm tra thứ tự các phần tử/terminal signal; với `SafeStreamSignalsAdvisor`, đối chiếu COMPLETE/ERROR/CANCEL cùng số chunks mà Advisor đã nhận.

Với fake tool loop nhiều vòng, ghi số model invocations riêng và so với số user turns. Không assert mỗi chunk là một token, hoặc mỗi request bắt buộc có đúng một response log từ aggregator khi stream bị hủy.


---

## 16. Đo tác động hiệu năng và chi phí của logging

### 16.1. Các đại lượng nên phân biệt

| Đại lượng | Đơn vị | Đo ở đâu? | Sai lầm cần tránh |
| --- | --- | --- | --- |
| Time-to-first-chunk | ms | WebFlux/Stream observation. | Nhầm với tổng thời gian trả lời. |
| End-to-end latency p50/p95/p99 | ms | API và ChatClient observations. | Cộng thời gian span lồng nhau. |
| Memory read/write latency | ms | Repository/SessionService. | Suy từ một dòng DEBUG của Advisor. |
| Retrieval latency | ms | VectorStore/retriever. | Bỏ qua thời gian rerank và nguồn nghiệp vụ. |
| Model input/output tokens | tokens | Provider usage/ChatModel metrics. | Quy đổi số message/chunk thẳng ra token. |
| Model invocation count | lần gọi | Model/Tool observations. | Coi mỗi response log là một user turn. |
| Logging bytes per request | bytes | Test logging pipeline hoặc log shipper. | Bỏ qua encoding/metadata/stack trace. |
| Log capture/export rate | events/s | Logging backend. | Bật DEBUG vô thời hạn làm tăng retention. |
| Memory pressure | heap/GC | JVM metrics, profiler trong môi trường test. | Bỏ qua aggregator của streaming logger. |

Chúng trả lời **những câu hỏi khác nhau**. Một SimpleLoggerAdvisor trả `generationCount=1` không có nghĩa model đã tạo đúng một token; một messageCount nhỏ không có nghĩa prompt token ít; một request thành công không chứng minh JDBC đã persist.

### 16.2. Ước lượng chi phí log lưu trữ

Một công thức sơ bộ để quy hoạch dung lượng:

\[
\text{Dung lượng/ngày} \approx \text{request/giây} \times
\text{log events/request} \times \text{bytes/event} \times 86400
\]

Với tool loop, `events/request` có thể lớn hơn hai. `bytes/event` còn phụ thuộc các trường thời gian, trace IDs, stack traces và encoding. Dùng dữ liệu **giả lập đại diện** đo trước rồi so với số liệu thực tế được tổng hợp, không thu raw prompt để ước tính.

Retention 7 ngày không có nghĩa “dữ liệu không còn bản sao” nếu forward sang SIEM, cold storage hoặc backup có chính sách khác.

### 16.3. Đánh giá overhead bằng A/B

Chạy benchmark có điều kiện giống nhau:

~~~text
A. Không có SimpleLoggerAdvisor.
B. Có SimpleLoggerAdvisor allowlist, DEBUG tắt.
C. Có SimpleLoggerAdvisor allowlist, DEBUG bật.
D. Custom StreamAdvisor chỉ đếm tín hiệu (nếu streaming nhiều).
~~~

Giữ cùng prompt thử nghiệm, model/provider hoặc fake model, concurrency, JVM memory, tốc độ mạng, kích thước response và tỷ lệ tool loop. Đo latency p50/p95/p99, allocations, GC, log throughput và số exception.

Sự khác biệt giữa B và A có thể do logic aggregator trên đường stream dù DEBUG tắt; giữa C và B còn có overhead định dạng/logging appender. Đừng đo một request rồi suy rằng cấu hình production an toàn ở tải cao.

### 16.4. Chọn mức quan sát phù hợp

- **Thường trực:** Metrics/traces ít dữ liệu, không log prompt/completion.
- **Điều tra vận hành:** Logger allowlist ở scope hẹp, DEBUG theo thời hạn, xem correlation/latency.
- **Điều tra lỗi chất lượng có nội dung:** Dùng bộ dữ liệu giả lập hoặc một công cụ audit có sự kiểm soát; không bật raw logging toàn hệ thống.
- **Sau điều tra:** Tắt DEBUG, xác minh nơi lưu đã tuân retention và cập nhật test để lỗi khó tái diễn.

---

## 17. Các bài thực hành theo cấp độ

### Bài A — Bắt đầu với log mặc định trong môi trường giả

Tạo một `ChatClient` thử nghiệm không dùng dữ liệu thật, gắn `new SimpleLoggerAdvisor()` và bật DEBUG **chỉ ở môi trường test**.

1. Gửi một câu hỏi giả lập ngắn.
2. Quan sát rằng log request/response có thể giàu nội dung.
3. Xác định các trường cần cho chẩn đoán và các trường không nên giữ.
4. Tắt DEBUG trước khi chuyển sang các bài dùng Memory Advisor.
5. Giải thích vì sao không tái hiện thao tác này với tài khoản người dùng thật.

**Đạt khi:** Nhận ra logging mặc định là khả năng debug, không phải chính sách an toàn dữ liệu production.

### Bài B — Chuyển sang formatter allowlist

Triển khai `SafeAiLogFields` từ mục 5.

1. Đăng ký formatter bằng constructor hoặc builder.
2. Gửi prompt có sentinel user và fake response có sentinel assistant.
3. Xác minh log chỉ có `messageCount`, `generationCount` và `content=omitted`.
4. Bổ sung context có marker khác, xác minh không xuất hiện.
5. Chuyển mức DEBUG → INFO, so sánh hành vi.
6. Thử sửa formatter thành `request.toString()` trong một test âm tính để thấy test báo vi phạm.

**Đạt khi:** Không có sentinel rò trong logger output và kiểm thử ngăn thay đổi code làm mất an toàn.

### Bài C — Đo tác động của MessageWindowChatMemory

Gắn `MessageChatMemoryAdvisor` với `MessageWindowChatMemory.maxMessages(8)` trên backend test.

1. Tạo conversation ID giả, được test service cho phép.
2. Gửi nhiều lượt có độ dài khác nhau.
3. Đặt logger an toàn ở vị trí trước/sau Memory Advisor trong hai test tách biệt.
4. Ghi message count, input token usage và DB read latency.
5. Kiểm tra window đã cắt thông điệp nào qua repository readback.
6. Giải thích vì sao messageCount không phải tokenCount.

**Đạt khi:** Tìm ra tăng token hoặc mất ngữ cảnh bằng số liệu và fixture, không cần log raw history.

### Bài D — Kiểm tra RAG và tool loop

Tạo Vector Store test với các tài liệu giả lập, có metadata tenant và sourceVersion; thêm một tool callback không có side effect.

1. Gắn RAG Advisor có filter quyền.
2. Gắn logger an toàn mặc định order 0.
3. Đếm số lần model gọi và số lượt user.
4. Thử một tool loop với nhiều vòng model.
5. Di chuyển logger ra ngoài tool loop bằng order phù hợp phiên bản.
6. Kiểm tra source document text và tool arguments không xuất hiện trong log.

**Đạt khi:** Phân biệt được model invocation với user turn, không nới quyền retrieval hoặc ghi payload tool.

### Bài E — Streaming bị hủy

Dùng fake `ChatModel` phát chunks theo độ trễ, gắn `SafeStreamSignalsAdvisor`.

1. Cho luồng hoàn tất, ghi duration và COMPLETE.
2. Hủy sau vài chunks, ghi CANCEL.
3. Cho luồng ném lỗi, ghi ERROR.
4. So sánh với log của `SimpleLoggerAdvisor` có aggregator.
5. Đọc lại memory/session để kiểm tra phản hồi đã persist đến đâu.

**Đạt khi:** Không sử dụng response log để khẳng định memory đã lưu, và không cần giữ từng chunk để đo terminal signal.

### Bài F — Kiểm toán cấu hình production

Trong môi trường thử nghiệm, kiểm kê các nguồn phát log và tracing:

~~~text
SimpleLoggerAdvisor
Spring AI ChatClient / ChatModel observations
Memory repository / JDBC
VectorStore / RAG / reranking
Tool callbacks
Provider SDK HTTP logging
Exception handlers
Logging appender / SIEM / backup
~~~

Với mỗi nguồn, ghi: mức log, dữ liệu xuất ra, quyền đọc, retention, cơ chế tắt và test chống rò. Dùng sentinel để xác minh cấu hình quan sát không tình cờ bật raw content.

**Đạt khi:** Có thể chứng minh cả những đường không thuộc SimpleLoggerAdvisor đều tuân thủ chính sách, thay vì chỉ nhìn một file YAML.

### Bài G — So sánh chi phí và độ trễ

Chạy bốn chế độ A–D ở mục 16 trên prompt giả lập, response ngắn/dài, nhiều request đồng thời và kịch bản tool loop. Đo p95 latency, peak heap, log bytes/event và rate. Chọn cấu hình cho local debug, staging và production.

**Đạt khi:** Đưa ra lựa chọn dựa trên số liệu, quyền riêng tư và nhu cầu vận hành; không chọn raw DEBUG chỉ vì dễ triển khai.

---

## 18. Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả bắt buộc |
| --- | --- |
| DEBUG tắt | Không có request/response DEBUG từ SimpleLoggerAdvisor. |
| DEBUG bật + safe formatter | Chỉ có fields allowlist, không có raw prompt/response. |
| Một instance khác vẫn dùng mặc định | Kiểm thử/configuration review phải phát hiện trước khi bật DEBUG. |
| `ChatClientRequest.context()` chứa secret giả | Formatter không in context hoặc sentinel. |
| UserMessage có sentinel | Không xuất hiện trong formatter hoặc appender test. |
| AssistantMessage có sentinel | Không xuất hiện trong log response. |
| System prompt có dữ liệu nhạy cảm | Không log toàn bộ `Prompt`. |
| Memory chứa nhiều lượt | Count phản ánh vị trí Advisor, không ghi nội dung lượt trước. |
| Message dài nhưng count nhỏ | Giải thích được input tokens vẫn có thể cao. |
| RAG trả tài liệu riêng tư | Raw chunk không được ghi log; filter quyền trước prompt. |
| ToolCall chứa tham số nhạy cảm | Không log raw arguments/results. |
| Tool loop nhiều model rounds | Số log tùy vị trí Advisor, không bị hiểu là nhiều user turns. |
| Stream thành công | Không cần in mỗi chunk; có metrics terminal. |
| Stream lỗi | Không nhầm thiếu response log với thiếu model invocation. |
| Stream cancel | Biết terminal CANCEL; không tuyên bố provider dừng tức thì. |
| Double-subscribe | Phát hiện số model calls/trùng side effect. |
| JDBC memory write lỗi | Log/memory readback cho trạng thái thật, không in message. |
| Không tìm thấy memory key | Kiểm tra authorization và ID, không thử đọc key khác. |
| Cross-tenant RAG | Không có nguồn ngoài quyền đi vào model/log. |
| Observations content defaults | `log-prompt/log-completion` false. |
| Logger class-level DEBUG | Ảnh hưởng mọi SimpleLoggerAdvisor instances được kiểm tra. |
| Metric tags chứa IDs riêng | Review từ chối labels cao cardinality/PII. |
| Nâng dependency Spring AI | Kiểm tra API, default formatters, order và test regression. |
| Retention/deletion | Log/trace không trở thành kho giữ raw history ngoài policy. |

---

## 19. Các sai lầm cần tránh

**“DEBUG chỉ ghi vài dòng vô hại.”** Formatter mặc định có thể serialize request và response giàu nội dung; phải đánh giá dữ liệu thực sự xuất ra.

**“Tôi đã viết custom formatter nên chắc chắn an toàn.”** Nếu formatter gọi `getContents()`, `getUserMessage()` hoặc `toString()`, nó vẫn có thể lộ raw text.

**“Chỉ cần tắt Spring AI observations.log-prompt.”** `SimpleLoggerAdvisor` dùng logger riêng; hai cấu hình độc lập.

**“Bật DEBUG cho class chỉ ảnh hưởng instance an toàn.”** Mức log theo class áp dụng mọi instance dùng logger đó trong process.

**“Đặt logger ở đầu chain sẽ đo đúng thời gian JDBC.”** Nó có thể quan sát tổng thể, không tự phân tách DB/model/search latency.

**“Count message là count token.”** Message có độ dài khác nhau; RAG/tool/system prompt cũng đóng góp token.

**“Một cặp log là một user turn.”** Tool loop và retry có thể làm logger chạy nhiều lần.

**“Stream bị lỗi luôn có log response.”** Aggregator callback phụ thuộc những phần phản hồi thực sự đến; cancel/error có thể thiếu.

**“Formatter an toàn nghĩa là streaming không overhead.”** Aggregator vẫn có thể tổng hợp response tạm trong heap.

**“Log raw trước, dùng regex mask rồi xóa nhanh.”** Raw data có thể đã bị chuyển sang hệ log khác; regex bỏ sót nhiều định dạng.

**“Xóa ChatMemory là xóa log.”** Các kho khác nhau, có retention/xóa riêng.

**“Chỉ log để debug nên không cần phân quyền.”** Người xem log vẫn là một chủ thể cần quyền tương ứng với loại dữ liệu đã được giữ.


---

## 20. Checklist triển khai có kiểm soát dữ liệu

- [ ] Xác định version Spring AI và package `SimpleLoggerAdvisor` chính xác.
- [ ] Chỉ ra mục tiêu chẩn đoán cụ thể trước khi thêm logging.
- [ ] Dùng `requestToString` và `responseToString` theo allowlist.
- [ ] Không gọi `Prompt.toString()`, `ChatResponse.toString()`, raw context hay serializer toàn object.
- [ ] Formatter không log `UserMessage`, `AssistantMessage`, SystemMessage, tool args/results hoặc RAG chunks.
- [ ] Có unit test sentinel cho request, response và context.
- [ ] Có integration test kiểm tra appender/DEBUG đúng với cấu hình chạy thực tế.
- [ ] Kiểm tra tất cả instance cùng class trước khi bật DEBUG.
- [ ] Dùng class-level log level nếu cần, tránh bật DEBUG cả package vô ý.
- [ ] Không có endpoint công khai cho phép người dùng tùy ý bật raw logging.
- [ ] DEBUG ở production, nếu thực sự cần, phải có quyền, scope, TTL và audit thay đổi.
- [ ] `spring.ai.chat.client.observations.log-prompt` và `log-completion` tắt theo mặc định.
- [ ] `spring.ai.chat.observations.log-prompt` và `log-completion` tắt theo mặc định.
- [ ] Không log raw exception/provider payload từ một đường khác.
- [ ] Có phân quyền log viewer, encryption, retention và kiểm soát export/backup.
- [ ] Không đặt email, memory key hoặc conversationId raw vào metric label.
- [ ] Correlation ID do server tạo và không thay thế resource authorization.
- [ ] Hiểu `getOrder()` tác động vị trí logger so với Memory/RAG/ToolCallingAdvisor.
- [ ] Với tool loop, không nhầm model invocation với user turn.
- [ ] Với stream, không coi response aggregator log là bằng chứng complete/cancel/error.
- [ ] Đã cân nhắc overhead heap khi dùng `ChatClientMessageAggregator` ở stream dài.
- [ ] Có metrics riêng cho memory read/write, JDBC, Vector Store và ChatModel.
- [ ] Có dữ liệu giả lập đại diện để kiểm tra lỗi chất lượng mà không dùng lịch sử thật.
- [ ] Sau khi hoàn tất điều tra, tắt DEBUG và kiểm tra việc lưu/xóa dữ liệu theo chính sách.
- [ ] Thay đổi dependency Spring AI hoặc logging backend phải chạy lại bộ test chống rò.

## 21. Câu hỏi tự đánh giá

1. `SimpleLoggerAdvisor` nằm trong package nào, và nó triển khai những loại Advisor nào?
2. Vì sao cần bật DEBUG để thấy log của SimpleLoggerAdvisor?
3. Điều gì có thể nguy hiểm khi dùng `new SimpleLoggerAdvisor()` với dữ liệu hội thoại thật?
4. Hai tham số `requestToString` và `responseToString` nhận những kiểu object nào?
5. Vì sao formatter response không nên gọi `response.getResult().getOutput().getText()`?
6. Một formatter chỉ xuất `messageCount` có chứng minh memory repository đang lưu đúng số message đó không?
7. Đếm message khác đếm token ra sao?
8. Trong đường `stream()`, SimpleLoggerAdvisor làm gì với `ChatClientMessageAggregator`?
9. Nếu stream bị hủy, thiếu log response có đủ chứng minh model không phát token không?
10. Vì sao formatter allowlist giảm rủi ro hơn việc serialize toàn bộ rồi regex redaction?
11. Bật DEBUG theo tên class có giúp chỉ một instance an toàn phát log không?
12. `getOrder()` nhỏ hơn tạo ra vị trí nào trên chiều request và response?
13. Khi nào một logger order 0 ở Spring AI 2.1 có thể chạy nhiều lần cho một user turn?
14. `MessageWindowChatMemory.maxMessages` có làm giảm chi phí token theo một tỷ lệ cố định không?
15. Vì sao không nên log `conversationId` hoặc `tenantId` raw để chứng minh phân quyền?
16. Thông số `spring.ai.chat.client.observations.log-prompt=false` có tự tắt SimpleLoggerAdvisor DEBUG không?
17. Metric/token usage có thể đo ở đâu tốt hơn số chunk?
18. Vì sao không được cộng trực tiếp thời gian các Advisor spans lồng nhau?
19. Khi cần tìm nguyên nhân JDBC chậm, đặt timer ở đâu?
20. Vì sao một test chỉ kiểm tra formatter chưa đủ xác nhận không có rò thông tin trong ứng dụng?
21. Nếu log viewer không có quyền xem conversation, tại sao raw prompt log là vấn đề?
22. Khi người dùng yêu cầu xóa lịch sử, `ChatMemory.clear` có làm sạch cloud logs và tracing không?
23. Một stream có nhiều chunks nhưng không có response log có thể do những nguyên nhân nào?
24. Có thể thay SimpleLoggerAdvisor bằng lớp đo terminal signal không giữ text trong trường hợp nào?

**Gợi ý đối chiếu:** (1) `org.springframework.ai.chat.client.advisor`, Call/Stream; (2) logger kiểm tra DEBUG; (3) formatter mặc định có thể ghi raw; (4) `ChatClientRequest` và `ChatResponse`; (5) đó là completion nhạy cảm; (6) không; (7) độ dài message rất khác nhau; (8) gom phản hồi cho callback log, vẫn forward chunks; (9) không; (10) không bao giờ nhận raw text vào chuỗi log; (11) không, tất cả instance cùng logger; (12) request sớm, response muộn; (13) tool loop/retry; (14) không; (15) ID không phải bằng chứng quyền và có thể định danh; (16) không; (17) ChatModel usage/observations; (18) span chồng lấp; (19) memory repository/DB; (20) còn appender, SDK và logs khác; (21) dữ liệu vượt ranh giới quyền; (22) không; (23) cancel/error/disable/aggregator; (24) stream dài và tải lớn cần metrics nhẹ.

---

## 22. Tài liệu tham khảo chính thức

Đọc đúng nhánh Spring AI/Spring Boot mà ứng dụng đang chạy:

- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): phần Logging và Stream Responses, dùng `SimpleLoggerAdvisor`, truyền formatter, cấu hình log level.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, thứ tự, ChatClient request/response, aggregator.
- [Spring AI — SimpleLoggerAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/SimpleLoggerAdvisor.html): constructor, formatter mặc định, `adviseCall`, `adviseStream`, `getOrder`.
- [Spring AI — SimpleLoggerAdvisor.Builder Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/SimpleLoggerAdvisor.Builder.html): cấu hình request/response formatter và order.
- [Spring AI — Advisors and Memory in ChatClient (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/advisors.html): vị trí SimpleLoggerAdvisor mặc định trong tool loop, Chat Memory deprecated.
- [Spring AI — Writing an Advisor (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `ChatClientMessageAggregator` và custom StreamAdvisor.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): ChatClient/Advisor/ChatModel/Vector Store observations, token usage và các thuộc tính log nội dung.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, Memory Advisor.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): Session event log, active view, compaction và khác biệt với Chat Memory cũ.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks, tool loop và những dữ liệu có thể xuất hiện trong prompt.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): `Flux`, subscription, terminal signals, `transformDeferred` và thread scheduling.
- [Micrometer — Documentation](https://docs.micrometer.io/micrometer/reference/): metric tags, tracing và thiết kế khả năng quan sát.

### Ghi nhớ trọng tâm

**`SimpleLoggerAdvisor` hữu ích để biết ChatClient request/response có đi qua một điểm của Advisor chain, nhưng không nên dùng như trình ghi toàn bộ nội dung hội thoại.** Bật DEBUG có kiểm soát, dùng formatter allowlist chỉ xuất metadata tối thiểu; hiểu order so với Memory/RAG/ToolCallingAdvisor; phân biệt logging với metrics, tracing và trạng thái memory đã commit; cân nhắc aggregator khi stream dài. Các quyền đọc conversation, Vector Store, tool và việc xóa dữ liệu **không tự áp dụng cho log tập trung**. Một hệ thống có khả năng giám sát tốt là hệ thống chẩn đoán được vấn đề **mà không phải sao chép dữ liệu riêng tư của người dùng vào log**.
