# Lọc hoặc che dữ liệu nhạy cảm trước khi lưu và ghi log

## 1. Mục tiêu bài học và bối cảnh

Giả sử một trợ lý học Java có `ChatClient` và `MessageChatMemoryAdvisor`. Người dùng vô tình gửi lời nhắn: “Hãy giải thích Spring Security. Email giả của tôi là student@example.invalid; token thử nghiệm là Bearer DEMO_TOKEN_123.”

Một lời nhắn có thể đi qua nhiều nơi: HTTP request, lịch sử `ChatMemoryRepository`, prompt gửi đến mô hình, kết quả công cụ, Vector Store, logs, traces, cache và backup. Nếu một bản sao vẫn chứa dữ liệu nhạy cảm thì việc che chuỗi ở giao diện không giải quyết được rủi ro.

Bài thuộc chương **Bảo mật dữ liệu** của module **SPRING_AI_MEMORY_ADVISORS**. Đề bài trực tiếp là **lọc hoặc che dữ liệu nhạy cảm trước khi lưu và ghi log**, gắn với quản lý ngữ cảnh hội thoại thông qua `ChatMemory`, `ChatMemoryRepository`, Advisor, `ChatClient` và bộ nhớ ngữ nghĩa từ Vector Store.

Sau bài, bạn có thể:

1. Phân loại PII, credential, bí mật nghiệp vụ và thông tin không cần thiết.
2. Phân biệt redaction, masking, tokenization, encryption và giảm dữ liệu.
3. Xác định **ba ranh giới độc lập**: trước model, trước storage và trước logging/tracing.
4. Viết bộ lọc Java minh họa cho email/credential dạng văn bản.
5. Kiểm soát `ChatMemoryRepository.saveAll(...)` để assistant output cũng được xét trước khi lưu.
6. Cấu hình Spring AI Observability an toàn và log các sự kiện hữu ích mà không có raw prompt/completion.
7. Bảo vệ tool outputs, tài liệu RAG, metadata và streaming.
8. Kiểm tra quyền theo conversation ID, retention, xóa dữ liệu và kiểm thử false positive/false negative.

> **Phiên bản:** Ví dụ chính dùng API Chat Memory truyền thống của Spring AI 1.x/2.1.x. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu deprecated, hướng chuyển sang **Session Memory**. `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated đó. Nguyên tắc bảo mật không phụ thuộc lựa chọn hệ memory.

## 2. Bản đồ nơi dữ liệu có thể bị sao chép

~~~mermaid
flowchart TD
    U["User/client"] --> API["Spring Boot API"]
    API --> POLICY["Authentication + authorization + data policy"]
    POLICY --> CHAT["ChatClient + Advisors"]
    CHAT --> MOD["ChatModel/provider"]
    CHAT --> MEMORY["ChatMemory / Session Memory"]
    MEMORY --> REPO[("Repository / DB")]
    CHAT --> TOOLS["Tools"]
    CHAT --> RAG["Vector Store / RAG"]
    API --> LOG["Access/Application Logs"]
    CHAT --> TRACE["Metrics/Traces/Error Reporting"]
    TOOLS --> TRACE
    MOD --> TRACE
    REPO --> BACKUP["Backup / Replication"]
    TRACE --> LOG
~~~

| Điểm xử lý | Có thể chứa | Rủi ro cần kiểm soát |
|---|---|---|
| Request | Body, query string, Authorization header | Proxy hoặc filter ghi log thông tin gốc |
| `ChatClient` và Advisors | User/system prompt, history, completion | Prompt được gửi tới provider hoặc bị log |
| `ChatMemoryRepository` | User/assistant messages và metadata | Dữ liệu được lưu dài hơn cần thiết |
| Session event log | Sự kiện hội thoại, tool calls/responses | Context view đã che nhưng event gốc còn raw |
| Tool calling | Arguments, JSON result, exception | Secret/PII bị trả lại cho mô hình |
| Vector Store | Chunk, metadata, embedding, query results | Nhúng dữ liệu nhạy cảm hoặc truy vấn chéo tenant |
| Logs/traces/APM | Exception, prompt nếu bật, span attributes | Tập trung dữ liệu riêng tư vào hệ thống telemetry |
| Cache/backup/export | Bản sao lịch sử cũ | Yêu cầu xóa không được áp dụng đầy đủ |

**Điểm quan trọng:** dữ liệu nhạy cảm không chỉ có trong `UserMessage.getText()`. Nó có thể nằm ở `AssistantMessage`, `SystemMessage`, tool call arguments, metadata, ảnh/âm thanh, URL, tên tệp và stack trace.

## 3. Phân loại dữ liệu và lựa chọn cách xử lý

| Loại | Ví dụ giả lập | Hành động gợi ý |
|---|---|---|
| Credential | Password, API key, Bearer token, cookie | Không gửi model/log; loại bỏ hoặc từ chối |
| PII trực tiếp | Email, điện thoại, địa chỉ, giấy tờ | Redact/tokenize theo mục đích |
| PII gián tiếp | Lịch trình hiếm, vị trí, chức danh, tổ hợp đặc điểm | Đánh giá tái nhận dạng; regex không đủ |
| Tài chính/sức khỏe | Số tài khoản, tình trạng y tế | Chính sách chặt hơn về quyền, thời hạn và xử lý |
| Bí mật tổ chức | Tài liệu khách hàng, mã nội bộ, URL có khóa | Kiểm tra quyền nguồn; minimization |
| Nội dung kỹ thuật | Java API, version, mã lỗi | Tránh che nhầm dẫn đến trả lời sai |
| Dữ liệu công khai hợp lệ | Tài liệu lập trình đã cho phép dùng | Lưu/truy xuất theo thời hạn phù hợp |

Các kỹ thuật thường gặp:

- **Data minimization:** không thu thập hoặc không chuyển trường không cần thiết; nên ưu tiên trước mọi thuật toán.
- **Redaction:** loại bỏ giá trị, chẳng hạn thay email bằng `[EMAIL_REDACTED]`.
- **Masking:** giữ một phần được phép; có thể vẫn cho phép nhận diện.
- **Tokenization/pseudonymization:** dùng token đại diện và lưu ánh xạ ở một kho an toàn, có thể truy ngược; không phải ẩn danh tuyệt đối.
- **Encryption:** bảo vệ dữ liệu khi lưu/truyền, nhưng văn bản khi giải mã vẫn là dữ liệu nhạy cảm; không thay thế lọc trước logging/model.
- **Anonymization:** giảm khả năng tái nhận dạng theo tiêu chuẩn phù hợp; không tự đạt được chỉ nhờ thay email bằng ID ổn định.

Ví dụ:

~~~text
RAW (toàn bộ là dữ liệu giả):
Email: student@example.invalid
Authorization: Bearer DEMO_TOKEN_123

SAFE:
Email: [EMAIL_REDACTED]
Authorization: [CREDENTIAL_REDACTED]
~~~

Không dùng dữ liệu người thật trong test, demo hoặc ví dụ tài liệu. Đối với credential thực bị chia sẻ nhầm, ngoài việc chặn lưu/log, còn phải có quy trình thu hồi hoặc xoay vòng khóa theo chính sách an toàn.

## 4. Ba ranh giới bắt buộc phân biệt

Một hệ thống thường cần đồng thời:

1. **Trước khi gọi model/Advisor:** lọc dữ liệu user, RAG và tool mà mô hình **không được phép nhận**.
2. **Trước khi ghi storage:** kiểm tra nội dung mà memory/session/vector/transcript thực sự lưu, gồm phản hồi assistant.
3. **Trước khi ghi log/traces:** không log raw prompt/completion, request body, tool payload hoặc thông tin định danh không cần thiết.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant S as Chat Service
    participant P as SensitiveDataPolicy
    participant C as ChatClient + MemoryAdvisor
    participant R as Guarded Repository
    participant L as Logs/Metrics
    participant M as ChatModel
    U->>S: Raw user input
    S->>S: Authentication + authorization
    S->>P: Check/sanitize input
    P-->>S: Safe text
    S->>L: Event + counts, no raw text
    S->>C: Safe text + authorized conversationId
    C->>M: Prompt đúng chính sách
    M-->>C: Assistant response
    C->>R: saveAll(messages)
    R->>P: Validate/sanitize before storage
    P-->>R: Accepted messages / reject
    R-->>C: Storage outcome
    C-->>S: Response
    S->>L: Result status + usage counts
    S-->>U: Response theo chính sách
~~~

Nếu chỉ lọc **trước ChatClient**, assistant có thể tái tạo dữ liệu nhạy cảm từ lịch sử hoặc tool. Nếu chỉ lọc **trước repository**, prompt có thể đã được gửi tới provider. Nếu chỉ che **trước log**, database và Vector Store vẫn có thể giữ bản gốc.

Các lớp kiểm soát phải có cùng chính sách phân loại nhưng phục vụ những điểm chặn khác nhau.

## 5. Java: bộ lọc văn bản để học nguyên lý

Đây là bộ lọc nhỏ cho **email và một vài mẫu credential có nhãn**, không phải bộ DLP sản phẩm. Nó minh họa cách dùng `Pattern`; bạn cần kiểm thử và bổ sung detector có ngữ cảnh cho dữ liệu thật.

~~~java
import java.util.regex.Pattern;

public final class SensitiveTextMasker {

    private static final Pattern EMAIL = Pattern.compile(
        "(?i)(?<![\\w.%+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}(?!\\w)"
    );

    private static final Pattern BEARER = Pattern.compile(
        "(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]+"
    );

    private static final Pattern ASSIGNMENT = Pattern.compile(
        "(?i)\\b(?:api[_ -]?key|access[_ -]?token|password|secret)"
        + "\\s*[:=]\\s*[^\\s,;]+"
    );

    public String mask(String text) {
        if (text == null || text.isEmpty()) {
            return text;
        }

        String safe = BEARER.matcher(text)
            .replaceAll("[CREDENTIAL_REDACTED]");

        safe = ASSIGNMENT.matcher(safe)
            .replaceAll("[CREDENTIAL_REDACTED]");

        return EMAIL.matcher(safe)
            .replaceAll("[EMAIL_REDACTED]");
    }
}
~~~

Ví dụ:

~~~java
SensitiveTextMasker masker = new SensitiveTextMasker();

String safe = masker.mask(
    "student@example.invalid Authorization: Bearer DEMO_TOKEN_123"
);

System.out.println(safe);
// [EMAIL_REDACTED] Authorization: [CREDENTIAL_REDACTED]
~~~

**Không log `text` hoặc raw user request trong ứng dụng thật.** `System.out.println` ở đây chỉ minh họa với dữ liệu giả.

### 5.1. Các giới hạn bảo mật của regex

- Không phát hiện mọi password, token không có nhãn hoặc dữ liệu đã được encode/chia nhỏ.
- Không đọc dữ liệu trong media, attachment, JSON lồng nhau hoặc metadata.
- Không nhận biết tất cả số điện thoại, số giấy tờ hay tổ hợp dữ liệu định danh.
- Có thể che nhầm email ví dụ trong mã nguồn hoặc token ngôn ngữ lập trình.
- Regex phức tạp với đầu vào rất dài có thể gây tốn CPU; cần giới hạn kích thước.
- Detector dùng LLM ngoài hệ thống cũng có thể làm lộ văn bản đang quét; cần đánh giá nơi chạy detector.
- Không thể đảm bảo data minimization chỉ bằng việc che email rồi để các chi tiết khác nguyên vẹn.

Trong sản phẩm, kết hợp allowlist field, policy theo mục đích, secret detector, PII detector được kiểm thử, kiểm tra ngữ cảnh và quyết định **từ chối** khi không thể xử lý an toàn.

## 6. Lọc tại ingress trước khi ChatClient chạy

Ví dụ service dành cho user text, với `ConversationAccess` và `Actor` là những kiểu **do ứng dụng định nghĩa**, không phải lớp Spring AI:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public final class SafeChatService {

    private static final Logger log =
        LoggerFactory.getLogger(SafeChatService.class);

    private final ChatClient chatClient;
    private final SensitiveTextMasker masker;
    private final ConversationAccess access;

    public SafeChatService(ChatClient chatClient,
                           SensitiveTextMasker masker,
                           ConversationAccess access) {
        this.chatClient = chatClient;
        this.masker = masker;
        this.access = access;
    }

    public String reply(Actor actor, String id, String input) {
        access.requireWriteAndActive(actor, id);

        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Empty message");
        }

        String safeInput = masker.mask(input);

        // Chỉ ghi nhận số liệu; không ghi input hoặc safeInput.
        log.info("chat_request_received inputChars={} redacted={}",
            safeInput.length(), !safeInput.equals(input));

        return chatClient.prompt()
            .user(safeInput)
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();
    }
}
~~~

Những type nghiệp vụ giả định:

~~~java
public record Actor(String tenantId, String userId) {}

public interface ConversationAccess {
    void requireWriteAndActive(Actor actor, String conversationId);
}
~~~

Các `public` top-level type trong ví dụ cần đặt ở tệp Java riêng nếu triển khai thật. Bean `SensitiveTextMasker` cũng cần được đăng ký vào Spring context. `ConversationAccess` phải xác minh actor từ Security principal đã được xác thực, không tin `tenantId` do client tự khai.

Khi dùng `MessageChatMemoryAdvisor`, ChatClient phải được cấu hình gắn Advisor và `ChatMemory.CONVERSATION_ID` vào mỗi request. **Che user input không có nghĩa câu trả lời assistant hoặc tool output đã an toàn để lưu.** Thực hiện bước kiểm soát ở storage tiếp theo.

## 7. Lọc hoặc từ chối trước ChatMemoryRepository.saveAll

Giao diện repository truyền thống trong Spring AI có các phương thức:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

Một Memory Advisor có thể ghi câu trả lời assistant **trước khi** service nhận được chuỗi kết quả từ `.call().content()`. Do đó gọi `masker.mask(answer)` trong controller sau khi `call()` hoàn tất có thể là **quá muộn** để ngăn lưu bản raw.

Một lựa chọn là đặt **decorator** ngay trước repository thực tế.

### 7.1. Decorator chỉ xử lý USER/ASSISTANT text-only

Ví dụ dưới đây cố ý **từ chối** metadata, media, tool calls và message type chưa hỗ trợ. Nó nhằm dạy nguyên tắc fail-closed, không phải một implementation đủ cho mọi model và mọi repository.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class MaskingChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final SensitiveTextMasker masker;

    public MaskingChatMemoryRepository(
            ChatMemoryRepository delegate,
            SensitiveTextMasker masker) {
        this.delegate = delegate;
        this.masker = masker;
    }

    @Override
    public List<String> findConversationIds() {
        return delegate.findConversationIds();
    }

    @Override
    public List<Message> findByConversationId(String id) {
        return delegate.findByConversationId(id);
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        List<Message> safe = messages.stream()
            .map(this::sanitizeTextOnly)
            .toList();

        delegate.saveAll(id, safe);
    }

    private Message sanitizeTextOnly(Message message) {
        if (!message.getMetadata().isEmpty()) {
            throw new IllegalArgumentException(
                "Metadata requires approved sanitization");
        }

        if (message instanceof UserMessage user) {
            if (!user.getMedia().isEmpty()) {
                throw new IllegalArgumentException(
                    "Media needs a separate DLP pipeline");
            }

            return user.mutate()
                .text(masker.mask(user.getText()))
                .build();
        }

        if (message instanceof AssistantMessage assistant) {
            if (assistant.hasToolCalls()
                    || !assistant.getMedia().isEmpty()) {
                throw new IllegalArgumentException(
                    "Tool/media content is unsupported");
            }

            return assistant.mutate()
                .content(masker.mask(assistant.getText()))
                .build();
        }

        // SystemMessage/ToolResponseMessage phải có policy riêng.
        throw new IllegalArgumentException(
            "Unsupported message type");
    }

    @Override
    public void deleteByConversationId(String id) {
        delegate.deleteByConversationId(id);
    }
}
~~~

Đặc biệt chú ý:

- `getMetadata()` có thể chứa timestamp hoặc metadata nghiệp vụ hợp lệ. Wrapper demo này **từ chối mọi metadata**; nếu repository tạo timestamp lúc đọc, lần lưu lại có thể bị từ chối. Production cần allowlist theo từng key/type và bảo vệ cả giá trị lồng nhau.
- System message, tool message, image/audio phải đi qua policy chuyên biệt; đừng sửa lỗi bằng cách cho mọi type chưa nhận biết đi qua nguyên trạng.
- Việc đổi text cần giữ role và những thông tin kỹ thuật cần thiết. Không tự hủy tool-call IDs hoặc ranh giới tool call/response.
- Wrapper ở đây không làm sạch **dữ liệu raw đã được lưu trước đó** và không tự ngăn các service khác dùng repository gốc.
- Nếu sanitizer phát hiện dữ liệu không thể xử lý, **không được ghi nguyên bản chỉ để hoàn thành request**.

### 7.2. Gắn repository bảo vệ vào ChatMemory

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository safeRepository =
    new MaskingChatMemoryRepository(sourceRepository, masker);

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(safeRepository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build()
    )
    .build();
~~~

`sourceRepository`, `masker` và `chatModel` là các đối tượng đã được cấu hình ở ứng dụng. Cần kiểm tra dependency injection: nếu một ChatClient khác vẫn dùng bean repository chưa bảo vệ, nó có thể ghi dữ liệu raw.

### 7.3. Khi che trước lưu làm mất thông tin cần thiết

Nếu người dùng hỏi “Tôi đã đăng ký bằng email nào?” mà memory chỉ giữ `[EMAIL_REDACTED]`, mô hình sẽ **không thể tự biết email thật**. Khi nghiệp vụ hợp lệ cần email, hãy lấy từ hệ thống tài khoản đã được xác thực và phân quyền, không cố giữ nguyên PII trong ChatMemory để model nhớ.

Nếu bắt buộc liên kết dữ liệu qua nhiều lượt, cân nhắc mã tham chiếu có kho ánh xạ an toàn; không tự đưa plaintext trở lại prompt nếu mô hình không cần biết.

## 8. Logging: mặc định không ghi nội dung chat

### 8.1. Mẫu logging nguy hiểm

~~~java
// Không nên dùng trong ứng dụng có dữ liệu nhạy cảm:
log.info("request={}", request);
log.debug("prompt={}", prompt);
log.info("assistant={}", response);
log.debug("toolResult={}", toolResult);
log.warn("chat failed: " + exception.getMessage());
log.info("conversationId={}", conversationId);
~~~

Dù dùng placeholder SLF4J `{}`, raw object hoặc `toString()` có thể lộ message/metadata. Exception message và stack trace cũng có thể chứa prompt hoặc dữ liệu nội bộ.

Thay bằng event chỉ chứa số liệu và mã lỗi:

~~~java
log.info("chat_finished operation={} status={} inputChars={}",
    "reply", "success", safeInput.length());

log.warn("chat_failed operation={} errorCode={}",
    "reply", "MODEL_UNAVAILABLE");
~~~

Không log full nội dung, kể cả **sau khi mask**, trừ khi quy trình gỡ lỗi đã được phê duyệt và kiểm soát; detector vẫn có false negatives, còn các chi tiết gián tiếp có thể nhận diện người.

### 8.2. An toàn logging không chỉ là code Java

Cần rà soát:

- HTTP request/response logging và access log của reverse proxy.
- Tracing/APM agent thu span attributes hoặc lỗi.
- JDBC/ORM SQL và bind-parameter logging.
- HTTP client log của model provider.
- Tool execution logs, job processing, queue, cache.
- Crash report, error reporting và snapshot.
- Giao diện quản trị log và quyền export/download.

**Log nên phục vụ quan sát vận hành mà không trở thành bản sao đầy đủ của lịch sử chat.**

## 9. Spring AI Observability: không bật prompt/response logging tùy tiện

Spring AI ghi nhận metrics/traces cho ChatClient, ChatModel, tools và Vector Store. Dữ liệu prompt/completion/tool content có thể rất nhạy cảm; theo tài liệu chính thức, những tùy chọn xuất nội dung này **mặc định tắt**.

Ví dụ cấu hình rõ ràng:

~~~yaml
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
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

Phân biệt các property:

| Property | Tác dụng |
|---|---|
| `spring.ai.chat.client.observations.log-prompt` | Log prompt ở tầng ChatClient |
| `spring.ai.chat.client.observations.log-completion` | Log completion ở tầng ChatClient |
| `spring.ai.chat.observations.log-prompt` | Log prompt ở tầng ChatModel |
| `spring.ai.chat.observations.log-completion` | Log completion ở tầng ChatModel |
| `spring.ai.chat.observations.include-error-logging` | Cho phép thêm error logging trong observation |
| `spring.ai.tools.observations.include-content` | Xuất nội dung arguments/results của tool |
| `spring.ai.vectorstore.observations.log-query-response` | Log nội dung vector search response |

Một số version cũ từng dùng `include-prompt`/`include-completion`, đã được đổi tên. Đảm bảo property đúng với dependency đang chạy; một property viết sai hoặc thuộc phiên bản cũ có thể bị bỏ qua.

**Cấu hình này không tự vô hiệu hóa log của gateway, custom Advisors, tools, JDBC, APM hay ứng dụng.** Các trường trace như conversation ID, query content, query filter và tool metadata cũng có thể nhạy cảm; cần policy cho exporter.

### 9.1. Metrics nên giữ gì?

| Trường gợi ý | Mục đích | Ghi chú |
|---|---|---|
| `operation` | chat/retrieve/tool | Low cardinality |
| `status` | success/failure/cancel | Không gắn raw exception message |
| `error_code` | Loại lỗi chuẩn hóa | Không chứa prompt |
| `elapsed_ms` | Độ trễ | Dùng số |
| `prompt_tokens/completion_tokens` | Chi phí | Theo provider/usage metadata |
| `message_count` | Độ lớn memory | Không log text |
| `redaction_count` | Mức xuất hiện dữ liệu cần che | Chỉ số tổng hợp, không tag định danh |
| `storage_rejected_total` | Lưu trữ bị policy từ chối | Điều tra mà không log secret |

Không dùng userId hoặc conversation ID raw làm metric labels; số lượng nhãn sẽ tăng mạnh và có thể lộ hoạt động người dùng.

## 10. Tool calling và RAG: giảm dữ liệu trước khi model nhìn thấy

`MessageChatMemoryAdvisor` mặc định ở ngoài vòng tool calling trong Spring AI 2.1, nên thường chỉ lưu user message và final assistant message, không lưu toàn bộ tool response trung gian. Nhưng **tool result vẫn có thể được gửi tới model trong lượt hiện tại** và xuất hiện ở tool logs.

### 10.1. Thiết kế DTO tool đã được phân quyền

~~~java
import org.springframework.ai.tool.annotation.Tool;

public final class StudentTools {

    public record SafeStudent(
        String pseudonym, String course, String progress
    ) {}

    private final AuthorizedStudentService students;

    public StudentTools(AuthorizedStudentService students) {
        this.students = students;
    }

    @Tool(description =
        "Trả tiến độ học được phép xem, không trả định danh riêng")
    public SafeStudent getProgress(String studentRef) {
        var student = students.requireVisible(studentRef);
        return new SafeStudent(
            student.pseudonym(),
            student.course(),
            student.progressSummary()
        );
    }
}
~~~

`AuthorizedStudentService` là interface/service do ứng dụng tự tạo, có trách nhiệm lấy actor từ Security context và kiểm tra quyền. Không cho model tự quyết định tenant bằng tham số tool; `studentRef` chỉ là khóa tra cứu.

`progressSummary()` là văn bản tự do nên vẫn phải kiểm tra dữ liệu nhạy cảm. DTO an toàn là **allowlist field và policy trên giá trị**, không chỉ việc đổi tên class.

### 10.2. Lọc trước khi tạo embedding

Nếu dữ liệu chat hoặc tài liệu RAG đã đi vào `vectorStore.add(...)`, văn bản có thể đã được gửi sang `EmbeddingModel` và lưu thành `Document`/embedding.

~~~text
Nguồn dữ liệu
   |
   v
Classify + verify access + minimize
   |
   v
Redact text AND metadata
   |
   v
Chunk + sourceId + safe tenant metadata
   |
   v
EmbeddingModel -> VectorStore
   |
   v
Similarity search + authorization filter
   |
   v
Allowed evidence for prompt
~~~

Embedding **không phải encryption hay anonymization**. Không coi việc che email **sau retrieval** là đủ khi bản gốc đã được index và lưu. Nếu một nguồn không được phép dùng, loại khỏi tập truy xuất ngay từ metadata filter/authorization trước khi đưa dữ liệu vào prompt.

## 11. Metadata, media, JSON và các message type khác

Không nên chỉ lọc `UserMessage.getText()` vì các đường dữ liệu khác gồm:

- `UserMessage.getMedia()`: ảnh, âm thanh, attachment.
- `AssistantMessage.getToolCalls()`: arguments dạng JSON, có thể chứa token hoặc số định danh.
- `ToolResponseMessage`: dữ liệu do ứng dụng/tool trả về và stack trace.
- `SystemMessage`: có thể chứa nội dung được ghép từ dữ liệu nghiệp vụ.
- `Message.getMetadata()`: timestamp, user/tenant ID, file path, URL, header, thuộc tính khác.
- Custom Advisor context: map chứa dữ liệu ứng dụng truyền qua chain.

Sai:

~~~java
String sanitized = masker.mask(message.toString());
repository.saveAll(id, List.of(message)); // Vẫn lưu nguyên object gốc!
~~~

Nguyên tắc đúng:

~~~text
Message
 -> Phân loại kiểu Message
 -> Duyệt những trường có thể chứa dữ liệu
 -> Áp policy cho text/metadata/media/tool arguments
 -> Tạo đối tượng mới giữ đúng role và cấu trúc hợp lệ
 -> Kiểm tra lại toàn bộ đối tượng
 -> Mới ghi vào repository
~~~

Với JSON, nên parse thành DTO/structure, dùng allowlist field trước khi serialize, thay vì áp regex mù trên toàn chuỗi. Nếu chưa hỗ trợ một kiểu dữ liệu, **fail closed** và chuyển qua pipeline được phê duyệt; đừng mặc định cho qua.

## 12. Streaming: không che từng chunk rồi nghĩ là an toàn

Một email có thể được model gửi qua các chunk khác nhau:

~~~text
chunk 1: "student"
chunk 2: "@example"
chunk 3: ".invalid"
~~~

Nếu chạy `masker.mask(chunk)` cho từng chunk độc lập, không chunk nào chứa email hoàn chỉnh, vì vậy các ký tự vẫn có thể lọt vào SSE hoặc log.

### 12.1. Hai yêu cầu khác nhau

**Khi mục tiêu là log an toàn:** đừng log **bất kỳ nội dung chunk nào**. Chỉ ghi số chunk, độ trễ, token usage (nếu được cung cấp) và trạng thái nguồn.

~~~java
Flux<String> safeToObserve = client.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnNext(chunk -> incrementChunkCounter())
    .doOnError(error -> incrementErrorCounter())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`incrementChunkCounter`, `incrementErrorCounter` và `recordTerminalSignal` là callback metrics **do ứng dụng tự định nghĩa**, phải không chặn luồng và không ghi raw response.

**Khi phải che trước khi gửi cho client:** cần bộ phát hiện có state theo subscription, giữ buffer/look-behind đủ dài và chấp nhận độ trễ để nhận diện mẫu qua ranh giới chunk. Nếu không thể bảo đảm phát hiện an toàn, chọn cách **kiểm tra output hoàn chỉnh trước khi phát**, thay vì streaming raw content.

Dù lựa chọn nào, tránh `collectList()` không giới hạn trên stream dài chỉ để gộp chuỗi, vì có thể tăng RAM và phá trải nghiệm streaming. Kiểm tra backpressure, timeout, giới hạn kích thước buffer và hành vi khi cancel.

### 12.2. Lỗi/cancel không làm dữ liệu đã phát biến mất

Khi HTTP đã phát vài chunk rồi disconnect, provider có thể vẫn chạy, tool có thể đã thực thi và Memory Advisor có thể đã ghi một phần trạng thái. `onComplete`, `onError` và `cancel` là các kết quả khác nhau; **không đồng nhất stream bị hủy với rollback**.

Không lưu mỗi chunk như một `AssistantMessage` hoàn chỉnh trong ChatMemory. Nếu cần bản nháp cho UI, lưu ở kho riêng với trạng thái `PARTIAL/FAILED/CANCELLED`, kiểm soát quyền và TTL.

## 13. Tokenization và kho ánh xạ riêng

Một số nghiệp vụ cần duy trì quan hệ giữa nhiều lượt nhưng không cần đưa danh tính thật cho LLM.

~~~text
Dữ liệu thật: "Phân tích kế hoạch học của student@example.invalid."
Prompt đã giảm dữ liệu: "Phân tích kế hoạch học của learner-ref-A17."
Kho ánh xạ riêng: learner-ref-A17 -> hồ sơ đã phân quyền.
~~~

Quy trình nên gồm:

1. Tạo mã đại diện khó đoán, gắn phạm vi tenant, mục đích và thời hạn.
2. Lưu ánh xạ trong vault/kho đã mã hóa, có kiểm tra quyền và audit truy cập.
3. Chỉ đưa mã tham chiếu vào prompt và memory khi được phép.
4. Khi cần tra ngược, xác thực actor và kiểm tra lại quyền tại thời điểm truy vấn.
5. Xóa hoặc vô hiệu hóa ánh xạ theo retention và yêu cầu nghiệp vụ.
6. Đánh giá khả năng tái nhận dạng từ những chi tiết khác còn lại trong prompt.

Không gọi phép băm SHA-256 thuần email là “ẩn danh”: email có không gian giá trị đoán được, nên dễ bị dò qua từ điển. HMAC, salt theo phạm vi và token ngẫu nhiên có các thuộc tính khác nhau; lựa chọn phải dựa trên threat model và yêu cầu cần tra ngược hay không.

**Che dữ liệu khác với xóa quyền truy cập.** Dù dùng token, ứng dụng vẫn phải phân quyền tài nguyên và không được dùng các token đó như mật khẩu hoặc chứng cứ sở hữu.

## 14. Phân quyền, retention và quyền xóa

`ChatMemory` và `ChatMemoryRepository` chọn lịch sử theo `conversationId`; chúng không tự xác minh người gửi ID đó có quyền sở hữu. Trước mỗi lần tiếp tục, liệt kê hoặc xóa cần kiểm tra actor và tenant trong lớp ứng dụng.

~~~text
Security principal đã xác thực
        |
        v
Actor(userId, tenantId)
        |
        v
Kiểm tra owner / grant / trạng thái conversation
        |
        v
Sanitize -> ChatClient/Memory Advisor -> Guarded Storage
~~~

Những điểm cần lưu ý:

- Không dùng chung `conversationId = "default"` cho mọi tài khoản.
- `findConversationIds()` của repository không phải API liệt kê đã phân quyền cho một user.
- `chatMemory.clear(id)` hoặc `deleteByConversationId(id)` chỉ xóa phạm vi lưu trữ tương ứng, không tự xóa transcript, summary, cache hay Vector Store.
- Nếu dùng Session Memory, event log cũng có thể chứa bản raw; window/compaction đã che không chứng minh log gốc đã sạch.
- Khi DELETE đang diễn ra, các stream cũ có thể ghi lại sau xóa nếu không điều phối concurrency. Dùng trạng thái `DELETING` và cơ chế chặn ghi phù hợp.
- Cần định nghĩa backup retention, thời hạn lưu log và quy trình khôi phục dữ liệu đã bị xóa theo chính sách.

### 14.1. Lập bảng phạm vi xóa

| Kho | Cần làm gì? | Rủi ro |
|---|---|---|
| ChatMemoryRepository | Xóa message của ID đã xác minh quyền | Có thể tồn tại bản sao ở kho khác |
| SessionRepository | Xử lý session events theo chính sách | Xóa context view không đồng nghĩa xóa event |
| Transcript database | Xóa/ẩn/xóa định kỳ theo retention | Bản UI có thể giữ thông điệp cũ |
| Vector Store | Xóa Document/embedding theo source ID hoặc conversation ID | Embedding cũ có thể vẫn được truy xuất |
| Cache, summary | Vô hiệu hóa/xóa bản sao | Dữ kiện đã che một phần vẫn có thể nhạy cảm |
| Logs/APM | Retention, redaction và hạn chế quyền xem | Log cũ có thể chứa dữ liệu trước khi bật policy |
| Backups | Chu kỳ hết hạn và quy tắc restore | Khôi phục backup có thể khôi phục dữ liệu đã xóa |
| Token vault | Xóa/thu hồi ánh xạ khi cần | Còn khả năng tái nhận dạng |

Không đưa thông tin nhạy cảm vào ticket vận hành khi xử lý yêu cầu xóa. Chỉ dùng mã công việc, trạng thái và thời điểm xử lý đã được phép.

## 15. Chi phí, tính nhất quán và chất lượng sau khi che

### 15.1. Tính đúng chức năng

Masking có thể làm mất dữ kiện mà model cần. Ví dụ người dùng hỏi email đã đăng ký trong tài khoản: nếu memory chỉ lưu `[EMAIL_REDACTED]`, model **không thể biết email thật**.

Đó là hành vi có chủ đích, không phải lỗi Spring AI. Khi cần, ứng dụng phải hỏi dịch vụ tài khoản đã xác thực/ủy quyền, thay vì biến LLM memory thành nguồn sự thật về danh tính.

### 15.2. Chi phí

Đánh giá cả chi phí của detector lẫn lợi ích giảm lưu trữ và số token:

- Tần suất dữ liệu phải che, số trường bị từ chối.
- Độ trễ phân loại và lượng CPU/API cho DLP.
- Token history được gửi qua ChatClient; token RAG/embedding.
- Kích thước log, Vector Store, transcript và backup.
- Mức độ trả lời sai do dữ liệu bị che nhầm.
- Mức độ rò rỉ còn phát hiện trong các bài kiểm thử canary.

Không dùng số chunk hay số ký tự làm phép đo token chính xác; nếu provider hỗ trợ, theo dõi usage thực tế.

### 15.3. Tính nhất quán

Nếu một service lọc theo policy phiên bản cũ, service khác lọc theo bản mới, lịch sử có thể chứa hai cách diễn đạt không nhất quán. Để tránh:

1. Quản lý policy version có thể theo dõi mà không để lộ nội dung.
2. Dùng cổng xử lý thống nhất cho nhiều service.
3. Khi cần, tuần tự hóa request cùng conversation ID để tránh lost update.
4. Kiểm tra dữ liệu trước khi migrate repository hoặc Session Memory.
5. Rà soát việc các bản ghi **đã lưu trước khi bật policy** còn chứa raw data.
6. Với dữ kiện cá nhân có thời điểm hiệu lực, không coi bản cũ và bản mới là nguồn sự thật ngang nhau.

## 16. Kiểm thử lọc và logging bằng dữ liệu giả

Ma trận kiểm thử tối thiểu:

| Tình huống | Kỳ vọng |
|---|---|
| `student@example.invalid` | Thay bằng `[EMAIL_REDACTED]` |
| `Bearer DEMO_TOKEN_123` | Thay bằng `[CREDENTIAL_REDACTED]` |
| `password=DEMO_ONLY` | Thay bằng `[CREDENTIAL_REDACTED]` |
| `Spring AI 2.1.0` | Giữ nguyên phiên bản kỹ thuật |
| Message có metadata chứa email | Decorator demo từ chối |
| Message chứa tool calls/media | Decorator demo từ chối; dùng pipeline chuyên biệt |
| Assistant trả email giả lập | Kiểm tra trước lưu tại repository |
| Tool trả JSON có field `apiKey` | Tool chỉ trả DTO đã allowlist |
| Document RAG chứa email | Lọc trước embedding và kiểm tra truy xuất |
| Email bị chia thành nhiều stream chunks | Không có raw chunk trong log |
| User A gửi ID hội thoại của B | Bị từ chối trước khi đọc memory |
| Chat bị xóa trong lúc đang streaming | Không có stale writer ghi lại memory sau xóa |
| Log/trace exporter có canary secret | Không có canary trong đầu ra telemetry |

### 16.1. JUnit cho bộ lọc

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SensitiveTextMaskerTest {

    private final SensitiveTextMasker masker =
        new SensitiveTextMasker();

    @Test
    void masksEmailAndCredential() {
        String safe = masker.mask(
            "student@example.invalid Bearer DEMO_TOKEN_123"
        );

        assertFalse(safe.contains("student@example.invalid"));
        assertFalse(safe.contains("DEMO_TOKEN_123"));
        assertTrue(safe.contains("[EMAIL_REDACTED]"));
        assertTrue(safe.contains("[CREDENTIAL_REDACTED]"));
    }

    @Test
    void doesNotDestroyTechnicalVersion() {
        assertEquals("Spring AI 2.1.0",
            masker.mask("Spring AI 2.1.0"));
    }
}
~~~

### 16.2. JUnit cho điểm lưu

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class MaskingChatMemoryRepositoryTest {

    @Test
    void writesOnlyMaskedUserText() {
        var storage = new MaskingChatMemoryRepository(
            new InMemoryChatMemoryRepository(),
            new SensitiveTextMasker()
        );

        String id = "demo-001";

        storage.saveAll(id, List.of(
            new UserMessage("Contact student@example.invalid")
        ));

        String stored = storage.findByConversationId(id)
            .get(0).getText();

        assertFalse(stored.contains("student@example.invalid"));
        assertTrue(stored.contains("[EMAIL_REDACTED]"));
    }
}
~~~

Test này **chỉ chứng minh trường hợp USER text-only, metadata rỗng**. Nó không chứng minh mọi loại `Message`, media, tool, session event hoặc output assistant đều an toàn.

### 16.3. Kiểm thử end-to-end

Dùng fake ChatModel/EmbeddingModel để không gửi dữ liệu tới provider thật:

- Kiểm tra raw input không xuất hiện trong memory, vector, access log, tracing exporter và error reporting.
- Kiểm tra assistant output có canary secret giả được lọc trước khi lưu.
- Thử input JSON lồng nhau, ký tự Unicode, secret không có nhãn và kích thước rất lớn.
- Tạo false positive như email mẫu nằm trong Java code; đánh giá sự suy giảm chất lượng trả lời.
- Thử concurrency, retry, streaming cancel và quyền truy cập chéo tenant.
- Kiểm tra lỗi lưu trữ không log raw message trong exception.
- Test hoàn toàn bằng **dữ liệu giả**, không sao chép bí mật khách hàng vào môi trường thử nghiệm.

## 17. Những lỗi triển khai thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Controller đã mask mà DB vẫn chứa email | Assistant output/tool/đường ghi khác đi qua repository | Bảo vệ ở điểm ghi và mọi nguồn nội dung |
| Logs sạch nhưng trace chứa raw prompt | Observability/APM còn bật xuất nội dung | Tắt các property và rà soát exporter |
| Regex test pass nhưng vẫn lộ số giấy tờ | Detector thiếu loại dữ liệu và ngữ cảnh | DLP/allowlist, test false negatives |
| Email bị lộ khi streaming | Che từng chunk độc lập | Không log chunk; nếu cần che output dùng detector có state |
| Tool DTO vẫn có dữ liệu nhạy cảm | Field văn bản tự do chưa được xét | Kiểm tra cả giá trị DTO, không chỉ tên field |
| Vector Store còn embedding của dữ liệu cũ | Lọc sau embedding hoặc chỉ xóa ChatMemory | Redact trước ingest, xử lý xóa theo source |
| Chỉ log dữ liệu masked nhưng vẫn nhận diện được | PII gián tiếp hoặc detector bỏ sót | Data minimization, hạn chế log content |
| Dùng email hash làm ID và gọi là anonymized | Hash dò được bằng từ điển và liên kết các nguồn | Token/vault/retention phù hợp |
| Không lưu được message có metadata | Wrapper demo chỉ hỗ trợ text-only | Xây allowlist metadata chuyên biệt, không bypass |
| Lượt sau quên email | Memory đã cố tình lưu placeholder | Lấy dữ liệu từ account service có quyền |
| Conversation khác xuất hiện trong RAG | Thiếu kiểm tra actor/tenant trước retrieval | Enforce quyền ở server và filter vector |
| Xóa chat nhưng câu trả lời cũ quay lại | Stream đang ghi, thiếu điều phối DELETE | DELETING + chặn commit và xử lý retry |
| Log kích thước tăng vô hạn | Ghi cả JSON response/tool | Sử dụng event schema, giới hạn payload/retention |
| Sửa policy nhưng dữ liệu cũ vẫn raw | Không rà soát kho đã có | Kế hoạch migrate/redact/delete dữ liệu cũ |

## 18. Bài tập thực hành

### Bài A — Sanitize trước ChatClient

Dùng `SafeChatService` với một fake ChatModel. Gửi email giả và credential thử nghiệm. Kiểm tra nội dung model **thực nhận** không chứa giá trị raw; log chỉ có số ký tự/trạng thái.

**Tiêu chí đạt:** phân biệt dữ liệu trong prompt, repository và log.

### Bài B — Chặn dữ liệu assistant trước lưu

Đặt `MaskingChatMemoryRepository` dưới `MessageWindowChatMemory`, gắn `MessageChatMemoryAdvisor` vào `ChatClient`, để fake model trả email giả. Đọc lại repository. Thử message có metadata để thấy cổng demo từ chối.

**Tiêu chí đạt:** không có bản raw ở cả user và assistant text-only; không bypass khi gặp kiểu unsupported.

### Bài C — Kiểm toán Spring AI Observability

Trong môi trường test, gửi canary `TEST_SECRET_MARKER_001` và dữ liệu `Bearer DEMO_TOKEN_123`. Kiểm tra ChatClient logs, ChatModel logs, tool logs, HTTP access logs, traces và error reporting.

**Tiêu chí đạt:** không có dữ liệu canary tại các nơi chính sách cấm; biết thuộc tính nào kiểm soát phần logging của Spring AI và phần nào nằm ngoài framework.

### Bài D — Tool và RAG

Xây tool có dữ liệu giả `email`, `apiKey` và `progress`, chỉ trả field đã được phép. Nạp một `Document` có email giả qua pipeline ingestion đã lọc trước embedding.

**Tiêu chí đạt:** không có secret trong tool result/embedding input; truy vấn RAG không vượt phạm vi user/tenant.

### Bài E — Streaming và quyền xóa

Fake streaming sinh email qua nhiều chunk, có request bị cancel. Bảo đảm log không ghi raw chunk và DELETE đang thực thi không cho phép stream ghi lại dữ liệu đã xóa.

**Tiêu chí đạt:** phân biệt log-safe streaming với việc bảo đảm output-safe streaming; nêu được chính sách đối với partial reply.

### Bài F — Thiết kế token vault

Dùng identifier giả thay bằng `learner-ref-A17` ở prompt. Vẽ luồng kiểm tra quyền khi tra lại danh tính, TTL, key management và xóa ánh xạ. So sánh với cách hash email trực tiếp.

**Tiêu chí đạt:** nêu rõ vì sao pseudonymization không phải anonymization và vì sao account data không cần nằm trong ChatMemory.

### Câu hỏi tự kiểm tra

1. Vì sao một regex ở controller không bảo vệ toàn bộ nội dung assistant được lưu?
2. Che trước khi gửi model khác che trước repository ở đâu?
3. `ChatMemoryRepository.saveAll(...)` thường được gọi từ lớp nào khi dùng Memory Advisor?
4. Vì sao logging một object `Message` bằng `toString()` có rủi ro?
5. Redaction, tokenization và encryption khác nhau ra sao?
6. Vì sao token có ánh xạ ngược vẫn là dữ liệu cần bảo vệ?
7. Các Spring AI observation properties nào liên quan prompt/completion và tool result?
8. Vì sao tắt Spring AI logging chưa đủ khi dùng reverse proxy/APM?
9. Một email chia thành ba chunk có được mask nếu xử lý riêng từng chunk không?
10. Loại dữ liệu nhạy cảm nào có thể nằm trong metadata và media?
11. Vì sao embedding không đồng nghĩa dữ liệu đã ẩn danh?
12. Khi dùng Vector Store có cần authorization theo tenant trước retrieval không?
13. Tại sao không nên tự động đưa raw tool response vào memory?
14. Làm gì khi policy làm model quên thông tin định danh hợp lệ?
15. Khi xóa hội thoại, những hệ thống nào ngoài ChatMemory cần được xem xét?
16. Làm thế nào kiểm chứng không có secret trong log mà không dùng dữ liệu thật?

## 19. Tổng kết

**Lọc hoặc che dữ liệu nhạy cảm trước khi lưu và ghi log** là một yêu cầu xuyên suốt vòng đời của cuộc trò chuyện, không phải một phép `String.replace(...)` duy nhất.

- **Ingress:** xác thực, kiểm tra quyền, loại dữ liệu không cần thiết trước khi gọi `ChatClient` hoặc đưa vào prompt.
- **Storage:** bảo vệ `ChatMemoryRepository`, Session Memory, transcript và Vector Store tại điểm ghi; xét cả assistant, tool, metadata và media.
- **Logging:** mặc định không lưu nội dung prompt/completion, rà soát Spring AI Observability, công cụ, HTTP, APM và lỗi hệ thống.
- **Lifecycle:** phân quyền theo conversation/tenant, retention, kiểm tra bản sao, xóa an toàn và xử lý dữ liệu đã lưu từ trước.

Trong **SPRING_AI_MEMORY_ADVISORS**, `MessageChatMemoryAdvisor` và `MessageWindowChatMemory` giải quyết quản lý ngữ cảnh; chúng không tự là DLP, không xác thực chủ sở hữu `conversationId` và không thể bảo đảm mọi bản sao đã được xóa. Hãy ưu tiên **ít dữ liệu nhất vẫn đủ cho tác vụ**, giữ các giá trị cần độ chính xác ở hệ thống nguồn đã phân quyền, và làm cho logs hữu ích mà không trở thành bản sao bí mật của lịch sử chat.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, các Advisor và hướng Session Memory.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): logging prompt/completion, tool arguments/result và Vector Store response.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, dữ liệu công cụ và thứ tự Memory Advisor.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): các Advisor và context trong ChatClient.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): gắn Advisor, truyền conversation ID và gọi model.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filters, Document và embedding.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): object-level authorization trong ứng dụng.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên ghi log, validation, redaction và bảo vệ log.
- [OWASP Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): kiểm tra quyền với từng conversation ID.



