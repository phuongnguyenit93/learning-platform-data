# Bổ sung bộ lọc nội dung trước khi ghi bộ nhớ

> **Chương:** Tùy biến bộ nhớ  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — học quản lý ngữ cảnh hội thoại Spring AI với `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, giới hạn cửa sổ, kết hợp Vector Store, kiểm soát riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phải **kiểm tra nội dung ngay trước điểm ghi bộ nhớ**, chứ không chỉ kiểm tra trước khi gửi prompt cho mô hình.
2. Phân biệt bộ lọc dành cho câu hỏi người dùng, câu trả lời của trợ lý, thông điệp công cụ và dữ liệu metadata.
3. Lựa chọn chính sách `ALLOW`, `REDACT`, `DROP` hoặc `REJECT` theo độ nhạy cảm và tác động đến mạch hội thoại.
4. Viết một `ChatMemory` decorator can thiệp `add(String, List<Message>)` và ủy quyền `get`, `clear` cho memory thật.
5. Tích hợp decorator với `MessageChatMemoryAdvisor` trong `ChatClient`; chỉ ra vì sao đặt Advisor order chưa đủ để bảo vệ mọi đường ghi.
6. Đảm bảo bộ lọc không phá cấu trúc message, không làm mất ngữ cảnh quan trọng hoặc âm thầm bỏ các tool messages.
7. Thiết kế phương án tương đương cho `SessionService`/Session Memory từ Spring AI 2.1 và các pipeline ghi Vector Store, transcript, summary.
8. Kiểm thử tình huống thông thường, đồng thời, streaming, lỗi, retry, yêu cầu quên và không rò rỉ chéo tenant.

**Nguyên tắc:** Không phải thông tin nào mô hình có thể đọc cũng nên trở thành ký ức được lưu lâu dài. Bộ lọc ghi bộ nhớ quyết định điều gì được giữ cho **những lượt sau**, không tự quyết định điều gì đã đi vào lời gọi model ở **lượt hiện tại**.

**Lưu ý phiên bản:** Các ví dụ Java chính dùng API `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` của Spring AI ổn định 1.0.x–2.0.x. API Chat Memory cũ được đánh dấu deprecated từ Spring AI 2.1.0, dự kiến loại bỏ ở 3.0; dự án mới nên đánh giá Session Memory. Những API có thể khác ở milestone cũ. Hãy đối chiếu dependency, mã nguồn và Javadoc đúng phiên bản trước khi áp dụng.

---

## 2. Bài toán: một câu trả lời hữu ích không có nghĩa nên được nhớ toàn bộ

Một người học hỏi trợ lý về cấu hình JDBC:

~~~text
User:
  "Tôi đang dùng PostgreSQL.
   DATABASE_URL=jdbc:postgresql://db.internal:5432/learning
   password=DEMO_SECRET_123
   Làm sao cấu hình Spring AI?"

Assistant:
  "Bạn nên dùng datasource đã được cấu hình trên server,
   và không đưa password thật vào ví dụ hoặc log."
~~~

Trợ lý cần hiểu rằng người dùng hỏi về PostgreSQL để trả lời. Nhưng việc lưu **nguyên văn** giá trị `password` vào `ChatMemoryRepository` có thể khiến lượt sau mô hình nhìn thấy bí mật không cần thiết, hoặc đưa bí mật đó sang một Vector Store, bảng audit không phù hợp hay log debug.

Một bản memory an toàn hơn có thể là:

~~~text
User:
  "Tôi đang dùng PostgreSQL.
   DATABASE_URL=[ĐƯỜNG DẪN NỘI BỘ ĐÃ ẨN]
   password=[ĐÃ ẨN]
   Làm sao cấu hình Spring AI?"

Assistant:
  "Bạn nên dùng datasource đã được cấu hình trên server,
   và không đưa password thật vào ví dụ hoặc log."
~~~

Hoặc với dữ liệu cực nhạy cảm không thể xử lý an toàn, có thể **không lưu message đó**. Nhưng việc bỏ toàn bộ message có thể làm history mất ngữ cảnh “người dùng hỏi về PostgreSQL”; khi có thể, nên giữ thông tin ít nhạy cảm ở dạng đã rút gọn và xác nhận chính sách.

### 2.1. Ba đường dữ liệu cần phân biệt

~~~mermaid
flowchart LR
    U["UserMessage mới"] --> Q["Prompt / ChatModel"]
    U --> W["Đường ghi ChatMemory"]
    Q --> A["AssistantMessage"]
    A --> W
    W --> F{"Bộ lọc trước ghi"}
    F -->|ALLOW / REDACT| M[("ChatMemoryRepository")]
    F -->|DROP| D["Không lưu vào ChatMemory"]
    F -->|REJECT| E["Báo lỗi / xử lý theo chính sách"]
    M --> N["Ngữ cảnh cho lượt tiếp theo"]
~~~

Sơ đồ chỉ nhấn mạnh điểm ghi. Trình tự thật giữa thêm user message, gọi model và ghi assistant message phụ thuộc phiên bản và Advisor. **Lọc tại `ChatMemory.add` không tự sửa câu hỏi đang gửi model hoặc lời đáp đã phát cho user.** Nếu cần ngăn bí mật rời máy chủ, phải áp dụng bộ lọc thích hợp **trước khi gửi tới provider**, ở cả request, tool payload và logging.

### 2.2. Mục đích của bộ lọc

| Nhu cầu | Cách xử lý thường gặp | Vì sao |
| --- | --- | --- |
| Không nhớ mật khẩu, token, khóa API | Không lưu hoặc thay bằng marker an toàn. | Bí mật không nên trở lại prompt ở lượt sau. |
| Nhớ loại DB nhưng không nhớ chuỗi kết nối thật | Tách `PostgreSQL` khỏi URL/credential. | Giữ ngữ cảnh cần thiết, giảm nguy cơ lộ secret. |
| Không lưu dữ liệu định danh tùy chính sách | Redact hoặc lưu nhãn ít chi tiết hơn. | Giảm dữ liệu cá nhân được nhân bản. |
| Bỏ thông điệp tool chứa dữ liệu tạm | Không ghi hoặc ghi sự kiện có metadata được phép. | Tool result thường không phải “ký ức” mặc định. |
| Giới hạn kích thước nội dung nhớ | Cắt có ngữ nghĩa / summarize theo chính sách. | Giảm token và chi phí repository; phải giữ nguồn nếu cần kiểm toán. |
| Chống memory poisoning | Xác minh nguồn, trạng thái, độ tin cậy; không nâng chỉ thị ngoài thành system. | Lịch sử có thể chứa prompt injection. |
| Yêu cầu quên một chủ đề | Xóa đúng phạm vi và mọi bản dẫn xuất. | Lọc write không xóa các bản sao đã tồn tại. |

### 2.3. Lớp ghi khác lớp trả lời

Giả sử một ChatClient trả lời đúng, nhưng bước lọc ghi bộ nhớ quyết định không lưu `UserMessage` vì nó chứa bí mật. Đây không đồng nghĩa cần từ chối trả lời ngay. Tùy ứng dụng, bạn có thể tiếp tục hỗ trợ người dùng nhưng **không lưu nội dung đó cho các lượt sau**.

Ngược lại, nếu dữ liệu nhạy cảm nằm trong câu phản hồi của model, phải lọc `AssistantMessage` khi lưu; nếu không kiểm tra đầu ra trước khi trả cho client, bí mật **vẫn có thể đã xuất hiện trên màn hình** dù memory đã được làm sạch. Chính sách lưu memory và chính sách kiểm soát output cần hai điểm áp dụng khác nhau.

---

## 3. Lựa chọn vị trí lọc trong Spring AI

### 3.1. Các điểm chặn khác nhau

| Điểm chặn | Có thể lọc gì? | Có tự bao phủ mọi write vào memory? |
| --- | --- | --- |
| HTTP controller trước `ChatClient` | Câu hỏi, file upload, thông tin đầu vào. | Không: chưa có assistant/tool output. |
| Custom Advisor chạy trước Memory Advisor | Prompt đi xuống chain, metadata request. | Không bảo đảm: memory có thể ghi response ở chiều về. |
| Custom Advisor chạy sau model | Response đã nhận; có thể kiểm soát output theo policy. | Không bảo đảm nếu Memory Advisor ghi trước hoặc đường ghi khác. |
| **Decorator của `ChatMemory.add(...)`** | Message người dùng/trợ lý được gửi vào chính `ChatMemory` đó. | **Có cho các lần ghi đi qua instance này**, không bao phủ writer khác đi thẳng repository. |
| Decorator của `ChatMemoryRepository.saveAll(...)` | Toàn bộ danh sách message mà writer gửi tới repository đó. | Bao phủ caller dùng repository này, nhưng phải tránh phá logic window và trạng thái hệ thống. |
| `SessionService` decorator (2.1+) | Message/event được append qua session service. | Có cho đường đi qua service được bọc, không bao phủ store writer trực tiếp. |
| Worker trước `VectorStore.add(...)` | Document, summary, metadata dẫn xuất. | Chỉ bao phủ semantic indexing đi qua worker. |

**Khuyến nghị kiến trúc:** Nếu ứng dụng còn dùng Chat Memory cũ, một `ChatMemory` decorator có thể là điểm tập trung chính cho lọc trước lưu. Nếu có nhiều writer hoặc đường ghi khác, cần thiết kế thêm **policy chung ở tầng storage/indexing**, không tuyên bố rằng một decorator bảo vệ tất cả hệ thống.

### 3.2. Vì sao order của Advisor không phải hàng rào đủ mạnh?

Spring AI sắp xếp Advisor theo `getOrder()`; request đi theo order tăng dần, response quay theo chiều ngược lại. `MessageChatMemoryAdvisor` lấy history và có thể gọi `chatMemory.add(...)` ở phần trước/sau chuỗi.

Một custom Advisor làm sạch request ở `before` có thể giúp giảm dữ liệu trong prompt; nhưng:

1. Nó không tự làm sạch response được mô hình sinh.
2. Một Advisor khác có thể tạo/sửa message ở phía sau nó.
3. Một service có thể gọi `chatMemory.add(...)` trực tiếp, không qua `ChatClient`.
4. Retry hoặc tool loop có thể làm các điểm callback chạy nhiều lần.
5. Luồng streaming có tình huống hủy/lỗi không đi qua callback `after` như mong đợi.

Do đó, khi mục tiêu là **chặn dữ liệu trước persistence**, cần đặt một chính sách kiểm soát **ngay trước lời gọi ghi thực sự**, ngoài những Advisor bổ trợ cho request/response.

### 3.3. Mô hình “một chính sách, nhiều adapter”

~~~mermaid
flowchart TD
    P["MemoryWritePolicy: classify / redact / drop"] --> A["ChatMemory decorator"]
    P --> B["SessionService decorator"]
    P --> C["Transcript writer / outbox"]
    P --> D["Semantic indexing worker"]
    A --> R["ChatMemoryRepository"]
    B --> S["SessionRepository"]
    C --> T["Transcript/Event Log"]
    D --> V["Vector Store"]
~~~

Điểm chung là **cùng bộ quy tắc bảo vệ nội dung**, nhưng mỗi adapter phải hiểu đúng cấu trúc message/event, quyền user/tenant, trường metadata và tính nhất quán đặc thù của kho lưu trữ.


---

## 4. Thiết kế một chính sách xử lý trước ghi

### 4.1. Bốn quyết định

| Quyết định | Hành vi | Khi nào phù hợp? | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| `ALLOW` | Ghi message nguyên trạng. | Nội dung đã được phép lưu, không mang dữ liệu cần chặn. | Bộ nhận diện bỏ sót dữ liệu nhạy cảm. |
| `REDACT` | Thay dữ liệu nhạy cảm bằng marker rồi ghi bản đã xử lý. | Cần giữ bối cảnh nhưng không cần giá trị thật. | Che thiếu; vô tình thay đổi ý nghĩa hoặc cấu trúc message. |
| `DROP` | Không ghi message hoặc một phần tử dẫn xuất. | Nội dung không cần nhớ và không an toàn để lưu. | Mất antecedent, phá cặp lượt user/assistant, gây hiểu lầm lịch sử. |
| `REJECT` | Không ghi, trả lỗi chính sách hoặc trạng thái write failed. | Định dạng không hỗ trợ, chính sách không thể quyết định an toàn. | Có thể khiến lời gọi ChatClient thất bại nếu không có xử lý rõ. |

Trong bài toán bộ nhớ, `REJECT` nên được hiểu là **không cho phép persistence**. Nó không nhất thiết có nghĩa ứng dụng phải từ chối mọi trao đổi với người dùng; quyết định trả lời/tiếp tục là chính sách tầng ngoài. Nhưng **không** được tự chuyển sang ghi nội dung thô khi bộ lọc lỗi.

### 4.2. Thứ tự các quy tắc

Một pipeline trước ghi có thể là:

~~~mermaid
flowchart TD
    I["Message + authorized context"] --> A["Kiểm tra quyền và trạng thái hội thoại"]
    A --> T["Kiểm tra kiểu message, text/media/metadata"]
    T --> C["Phân loại dữ liệu và chính sách retention"]
    C --> D{"Có secret, PII hoặc nội dung cấm lưu?"}
    D -->|Không| OK["ALLOW"]
    D -->|Có nhưng thay được| R["REDACT"]
    D -->|Không cần giữ| DROP["DROP"]
    D -->|Không xử lý an toàn| FAIL["REJECT_WRITE"]
    R --> V["Kiểm tra lại dữ liệu đã làm sạch"]
    V --> S["Ghi bản đã được phép"]
    OK --> S
~~~

Đừng chỉ kiểm tra `getText()` rồi tự mặc định các phần khác không có bí mật. `Message` có thể mang metadata, media, tool calls hoặc dữ liệu cấu trúc. Đối với những loại chưa được bộ lọc hỗ trợ, chọn `REJECT` hoặc xử lý có schema riêng, **không âm thầm chuyển nguyên trạng vào repository**.

### 4.3. Cần chính sách theo mục đích và loại nguồn

| Nguồn | Gợi ý chính sách ban đầu |
| --- | --- |
| `UserMessage` văn bản | Redact email, credential, nội dung định danh theo nhu cầu; chỉ giữ phần cần cho ngữ cảnh. |
| `AssistantMessage` văn bản | Phân loại riêng vì mô hình có thể lặp lại bí mật người dùng hoặc sinh thông tin không nên lưu. |
| `SystemMessage` | Thường là cấu hình ứng dụng; không nên mặc định persist, cần quyền kiểm soát riêng. |
| `ToolResponseMessage` | Xem là dữ liệu nguồn ngoài có thể chứa token, hồ sơ người dùng, output lớn; cần schema/policy rõ. |
| Assistant message có tool calls | Lưu theo cơ chế quản lý tool events, tránh sửa text làm hỏng tham số/hợp đồng. |
| Message có image/audio/file | Không chỉ quét text; cần phân tích media, metadata hoặc chặn lưu cho đến khi có policy. |
| Ký ức ngữ nghĩa tóm tắt | Xử lý dữ liệu nguồn và summary trước khi tạo embedding; giữ provenance. |

### 4.4. Vì sao lọc cả metadata?

Ví dụ một text đã an toàn nhưng metadata còn:

~~~text
text = "Tôi đang học cấu hình JDBC"
metadata = {
  "raw_user_email": "student@example.invalid",
  "unredacted_connection": "jdbc:postgresql://internal-host/db"
}
~~~

Nếu chỉ thay text, repository có thể vẫn lưu metadata nhạy cảm. Tương tự, constructor tạo lại `UserMessage` chỉ từ text có thể **làm mất metadata hợp lệ, media và cấu trúc**. Cần kiểm soát cả hai rủi ro: rò dữ liệu và sai cấu trúc.

**Định nghĩa đầu ra được phép:** Không có trường nào chưa được xác minh. Với dữ liệu đa phương thức, nếu chưa có trình lọc hiểu schema, phải dừng write có kiểm soát thay vì giả vờ đã làm sạch.

---

## 5. Decorator ChatMemory: điểm chặn tại add(...)

`ChatMemory` có ba nhóm phương thức chính ở các nhánh ổn định 1.0.x/2.0.x:

~~~java
void add(String conversationId, List<Message> messages);
List<Message> get(String conversationId);
void clear(String conversationId);
~~~

Nó cũng có overload tiện lợi `add(String conversationId, Message message)`, được triển khai mặc định bằng cách gọi `add(conversationId, List.of(message))`. Vì thế nếu decorator override phương thức nhận `List<Message>`, nó có thể chặn cả trường hợp ghi một message qua overload mặc định.

### 5.1. Hợp đồng MemoryWritePolicy

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

@FunctionalInterface
public interface MemoryWritePolicy {

    // Chỉ trả về các message đã được phép đưa vào ChatMemory.
    // Có thể throw exception để từ chối một write không an toàn.
    List<Message> prepare(
            String authorizedConversationId,
            List<Message> incoming
    );
}
~~~

Một policy có thể là pipeline gồm classification, redaction, drop và validation. Đưa `conversationId` vào policy nhằm phục vụ phạm vi chính sách; **không** coi chuỗi này tự chứng minh người gọi đã có quyền. Authorization phải được kiểm tra từ tầng service hoặc security context đáng tin.

### 5.2. Implement FilteringChatMemory

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class FilteringChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final MemoryWritePolicy policy;

    public FilteringChatMemory(
            ChatMemory delegate,
            MemoryWritePolicy policy
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void add(
            String conversationId,
            List<Message> messages
    ) {
        Objects.requireNonNull(messages, "messages");

        // Một lượt ghi được lọc trước khi vào delegate/repository.
        List<Message> safe = List.copyOf(
                policy.prepare(conversationId, List.copyOf(messages))
        );

        if (safe.isEmpty()) {
            return; // DROP toàn bộ batch theo chính sách.
        }
        delegate.add(conversationId, safe);
    }

    @Override
    public List<Message> get(String conversationId) {
        return delegate.get(conversationId);
    }

    @Override
    public void clear(String conversationId) {
        delegate.clear(conversationId);
    }
}
~~~

**Đọc code:**

1. Lớp chỉ thực hiện một việc: bao lời gọi ghi của `ChatMemory`.
2. `MemoryWritePolicy.prepare` chạy **trước** `delegate.add` nên nội dung bị loại không được chuyển xuống repository qua đường này.
3. `List.copyOf` tạo danh sách bất biến ở mức phần tử để tránh một caller vô tình thay danh sách trong lúc xử lý. Nó **không deep-copy** nội dung bên trong message.
4. Khi policy trả danh sách rỗng, không gọi `delegate.add`.
5. `get` và `clear` không đổi, do delegate giữ trách nhiệm quản lý cửa sổ và backend.

Bản thân decorator **không tự xử lý rollback hoặc đồng thời**, không ngăn code khác gọi repository trực tiếp, và không xóa dữ liệu tồn tại trước khi gắn filter. Nếu bắt buộc mọi đường ghi cùng áp dụng chính sách, phải enforce ở ranh giới hệ thống/bean wiring và các kho downstream.

### 5.3. Bảo toàn cấu trúc lượt

Một batch có nhiều `Message` có thể gồm một user message, assistant message, tool calls và tool results. `policy.prepare` không nên lọc từng phần tử độc lập nếu kết quả làm mất phần tool result mà vẫn giữ tool call tương ứng, hoặc cắt giữa lượt.

Có thể áp dụng:

- `REDACT` giữ nguyên role và thứ tự đối với text thuần.
- `DROP` cả một đơn vị dữ liệu/turn khi mối quan hệ bắt buộc không thể giữ.
- `REJECT_WRITE` khi cấu trúc không được hỗ trợ.
- Cơ chế event log với typed events khi cần giữ workflow tool đầy đủ.

`MessageWindowChatMemory.maxMessages` quản lý kích thước cửa sổ; nó không phải privacy filter và không đảm bảo mọi message cũ đã biến mất khỏi các kho khác.

---

## 6. Policy redaction cho message văn bản thuần

Ví dụ sau chỉ hỗ trợ **UserMessage và AssistantMessage không chứa media, metadata hoặc tool calls**. Nó cố tình từ chối các kiểu khác để không lưu nội dung chưa kiểm tra. Chính sách này phù hợp để học API và viết test, **không phải bộ phát hiện dữ liệu nhạy cảm đầy đủ cho production**.

### 6.1. Class TextOnlyRedactionPolicy

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextOnlyRedactionPolicy
        implements MemoryWritePolicy {

    private static final Pattern SECRET_ASSIGNMENT =
            Pattern.compile(
                    "(?i)\\b(password|api[_-]?key|access[_-]?token)"
                    + "\\s*[:=]\\s*\\S+"
            );

    private static final Pattern EMAIL =
            Pattern.compile(
                    "(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}"
            );

    @Override
    public List<Message> prepare(
            String conversationId,
            List<Message> incoming
    ) {
        List<Message> safe = new ArrayList<>();

        for (Message message : incoming) {
            if (message instanceof UserMessage user) {
                if (!user.getMedia().isEmpty()
                        || !user.getMetadata().isEmpty()) {
                    throw new IllegalArgumentException(
                            "UserMessage media/metadata not supported"
                    );
                }

                String cleaned = redact(requireText(user.getText()));
                safe.add(new UserMessage(cleaned));
            }
            else if (message instanceof AssistantMessage assistant) {
                if (assistant.hasToolCalls()
                        || !assistant.getMedia().isEmpty()
                        || !assistant.getMetadata().isEmpty()) {
                    throw new IllegalArgumentException(
                            "AssistantMessage tool/media/metadata not supported"
                    );
                }

                String cleaned =
                        redact(requireText(assistant.getText()));
                safe.add(new AssistantMessage(cleaned));
            }
            else {
                throw new IllegalArgumentException(
                        "Message type requires an explicit policy"
                );
            }
        }

        return List.copyOf(safe);
    }

    private static String requireText(String text) {
        if (text == null) {
            throw new IllegalArgumentException(
                    "Null message text requires explicit handling"
            );
        }
        return text;
    }

    private static String redact(String text) {
        String withoutSecrets = SECRET_ASSIGNMENT
                .matcher(text)
                .replaceAll("$1=[REDACTED]");

        return EMAIL.matcher(withoutSecrets)
                .replaceAll("[EMAIL ĐÃ ẨN]");
    }
}
~~~

**Điều code đã thể hiện đúng:**

- Mỗi message được kiểm tra **trước** khi tạo bản được lưu.
- User và assistant được xử lý riêng, bảo toàn **vai trò** trong kịch bản text-only.
- Bản đã che thông tin được đưa vào `ChatMemory`; không ghi nguyên mật khẩu/email mà regex bắt được.
- Loại dữ liệu chưa được hỗ trợ tạo lỗi có kiểm soát thay vì âm thầm lưu nội dung thô.
- Regex được compile một lần; không tạo detector mới cho mỗi yêu cầu.

**Điều code chưa hứa hẹn:**

- Không phát hiện mọi credential (ví dụ token không gắn nhãn, khóa trong YAML nhiều dòng, số tài khoản, PII thuộc ngôn ngữ khác).
- Không xử lý ảnh/audio/file, metadata có cấu trúc, tool calls hoặc message system.
- Không giữ metadata của message nguồn; chính vì vậy nó **từ chối** mọi message có metadata trước khi tạo message text mới.
- Không cung cấp phân quyền, theo dõi retention, khả năng xóa, hay rollback giao dịch.
- Không che thông tin trước khi gửi tới model; nó chỉ làm sạch bản ghi memory.

### 6.2. Bộ lọc phải kiểm tra bản đã xử lý

Một regex có thể bắt `password=VALUE` nhưng bỏ lọt `Authorization: Bearer ...` hoặc secret chứa dấu cách và dòng mới. Ở production, nên kết hợp chính sách đầu vào có cấu trúc, nhận diện secret theo định dạng, phép kiểm tra lại, danh sách loại dữ liệu được phép và đánh giá có chủ đích trên dữ liệu giả lập.

Khi detector không chắc hoặc không hỗ trợ một payload quan trọng, chọn **không lưu** hoặc **từ chối write** theo policy, thay vì tiếp tục với bản thô. Không log chuỗi secret để chứng minh filter đã tìm thấy nó.

### 6.3. Khi nào dùng DROP thay REDACT?

Ví dụ một tool trả cả một access token hoặc khóa truy cập tạm. Nếu chỉ còn marker “[ĐÃ ẨN]”, thông điệp đó có thể không còn giúp gì cho hội thoại. Khi ấy `DROP` toàn bộ **đơn vị dữ liệu được xác định** có thể hợp lý hơn `REDACT`.

Tuy nhiên, nếu một lượt hỏi–đáp phụ thuộc message bị drop, lượt sau dễ mất ngữ cảnh. Cân nhắc thay bằng một ghi chú đã được kiểm duyệt như “Người dùng đã gửi thông tin xác thực nhưng nội dung không được lưu” — **chỉ** khi ghi chú đó phù hợp chính sách, không làm giả một lời user chưa nói và được lưu với provenance rõ ràng.


---

## 7. Tích hợp bộ lọc với ChatClient

### 7.1. Lắp đúng instance đã được bọc

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

public final class SafeMemoryClientFactory {

    public ChatClient build(
            ChatModel model,
            ChatMemoryRepository repository
    ) {
        ChatMemory window = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();

        ChatMemory filtered = new FilteringChatMemory(
                window, new TextOnlyRedactionPolicy()
        );

        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(filtered).build()
                )
                .build();
    }
}
~~~

Đường ghi:

~~~text
MessageChatMemoryAdvisor
  -> FilteringChatMemory.add(...)
       -> MemoryWritePolicy.prepare(...)
            -> ALLOW / REDACT / DROP / REJECT
       -> MessageWindowChatMemory.add(...)
            -> ChatMemoryRepository.saveAll(...)
~~~

**Đưa đúng instance `filtered` vào Memory Advisor.** Nếu bạn đăng ký Advisor thứ hai dùng `window` trực tiếp, hoặc service gọi `repository.saveAll` mà không qua decorator, dữ liệu có thể vượt qua bộ lọc. Trong ứng dụng Spring Boot, kiểm tra bean wiring để không vô tình có cả bean memory thô và memory đã bọc được các caller sử dụng lẫn lộn.

`maxMessages(12)` giới hạn số message, không giới hạn token, thời gian lưu hay mức độ riêng tư. Giới hạn cửa sổ không thay thế redaction.

### 7.2. Conversation ID phải được phân quyền

~~~java
String answer = chatClient.prompt()
        .user("Hãy hướng dẫn tôi cấu hình JDBC.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

`authorizedConversationId` phải lấy từ tầng service đã xác minh user/tenant và quyền hội thoại. **Chỉ biết conversation ID không phải quyền sở hữu.** Một ID mặc định dùng chung sẽ có nguy cơ trộn lịch sử người dùng.

Nếu AssistantMessage được Memory Advisor ghi qua `filtered` ở chiều phản hồi, nó cũng được policy xử lý. Nhờ vậy bộ lọc kiểm soát được cả dữ liệu người dùng lẫn dữ liệu do model sinh trên **đường ghi này**.

### 7.3. Sơ đồ vòng đời một lượt

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant F as FilteringChatMemory
    participant M as MessageWindowChatMemory
    participant R as Repository
    participant L as ChatModel
    U->>C: Prompt + conversationId hợp lệ
    C->>A: Request
    A->>F: get(conversationId)
    F->>M: get(conversationId)
    M->>R: Đọc history
    R-->>A: Messages
    A->>F: add(user message)
    F->>F: Policy xử lý
    F->>M: add(user message đã lọc)
    M->>R: saveAll
    A->>L: Prompt đã chuẩn bị
    L-->>A: Assistant response
    A->>F: add(assistant message)
    F->>F: Policy xử lý
    F->>M: add(assistant message đã lọc)
    M->>R: saveAll
    A-->>U: Kết quả
~~~

Sơ đồ mô tả `call()` thông thường theo API cũ; không phải cam kết thứ tự và transaction giống hệt cho mọi phiên bản, streaming hoặc tool loop. Thời điểm ghi user/assistant phụ thuộc triển khai Advisor, nhưng decorator lọc tại các lời gọi `add` đã đi qua nó.

### 7.4. Idempotency của bộ lọc

Nếu cả controller và memory layer đều làm redaction, cần kiểm tra:

~~~text
Lần 1: password=DEMO -> password=[ĐÃ ẨN]
Lần 2: password=[ĐÃ ẨN] -> vẫn chỉ có một marker.
~~~

Với các định dạng được hỗ trợ, mục tiêu là `sanitize(sanitize(x)) = sanitize(x)`. Đừng để bộ lọc chạy lặp tự nhân marker hoặc cắt mất nội dung hữu ích. Nếu nhiều nơi cùng lọc, cấu hình cùng một policy version và ghi nhận mức xử lý mà không lưu giá trị bí mật.

---

## 8. Khi ứng dụng gọi ChatModel trực tiếp

Không có Advisor nếu gọi `ChatModel` trực tiếp; ứng dụng phải tự dùng memory đã bọc.

~~~java
// Đường ghi qua decorator, không dùng ChatClient Advisor.
ChatMemory filteredMemory = new FilteringChatMemory(
        MessageWindowChatMemory.builder().build(),
        new TextOnlyRedactionPolicy()
);

String id = authorizedConversationId;

filteredMemory.add(
        id,
        new UserMessage("PostgreSQL password=DEMO_SECRET_123")
);

Prompt prompt = new Prompt(filteredMemory.get(id));
ChatResponse response = chatModel.call(prompt);

// Ghi AssistantMessage cũng qua bộ lọc.
filteredMemory.add(id, response.getResult().getOutput());
~~~

Đoạn code minh họa cần imports `ChatMemory`, `MessageWindowChatMemory`, `UserMessage`, `Prompt`, `ChatResponse` và `ChatModel`; các lớp decorator đã khai báo ở phần trước. Bài học ở đây là **không có đường ghi nào tự nhiên được bảo vệ nếu bỏ qua filteredMemory**.

### 8.1. Lọc để lưu và lọc để gửi model là hai việc

Có hai chính sách khác nhau:

- **Chỉ an toàn lưu trữ:** ứng dụng có thể xử lý raw input ở lượt hiện tại theo quyền/điều khoản, nhưng memory chỉ giữ phiên bản sạch.
- **Không gửi dữ liệu nhạy cảm cho model/provider:** phải lọc **trước khi tạo Prompt gửi ra ngoài**, ngoài việc lọc trước memory.

Ví dụ trên lấy prompt từ memory đã lọc nên dữ liệu nhạy cảm cũng không được gửi đi trong đường minh họa đó. Nếu ứng dụng lắp prompt từ raw request ở một chỗ khác, `FilteringChatMemory` **không** tự chặn raw request đến model. Ngoài model, kiểm tra cả log, tracing, upload, tool payload và response output.

### 8.2. Lỗi ghi memory sau khi có câu trả lời

`TextOnlyRedactionPolicy` cố ý `REJECT` những message chưa được hỗ trợ. Với một lần gọi thật, user có thể đã thấy câu trả lời hoặc vài chunk trước khi memory ghi lỗi.

Chọn một chính sách rõ:

1. Trả câu trả lời cùng thông tin rằng lượt này **không được nhớ**, nếu memory là optional.
2. Báo lỗi lượt khi persistence là yêu cầu bắt buộc; không trả thành công giả.
3. Ghi sự kiện `MEMORY_WRITE_REJECTED` chỉ với mã lý do, không kèm raw secret.
4. Retry có giới hạn/idempotency, **không bỏ filter** để ghi raw cho “qua lỗi”.

Không có một transaction JDBC duy nhất bao trùm model provider và các kho dữ liệu dẫn xuất.


---

## 9. Kiểm thử tại điểm ghi: chứng minh dữ liệu thô không được persist

### 9.1. JUnit cho policy và decorator

Dùng `MessageWindowChatMemory` in-memory làm delegate để kiểm chứng nội dung sau khi ghi. Các giá trị trong bài đều là **giả lập**, không dùng secret hay email thật.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class FilteringChatMemoryTest {

    private ChatMemory newFilteredMemory() {
        return new FilteringChatMemory(
                MessageWindowChatMemory.builder().build(),
                new TextOnlyRedactionPolicy()
        );
    }

    @Test
    void redactsUserBeforePersisting() {
        ChatMemory memory = newFilteredMemory();

        memory.add(
                "conversation-test-1",
                new UserMessage(
                        "password=DEMO_SECRET_123 email=student@example.invalid"
                )
        );

        String stored = memory.get("conversation-test-1")
                .get(0)
                .getText();

        assertFalse(stored.contains("DEMO_SECRET_123"));
        assertFalse(stored.contains("student@example.invalid"));
        assertTrue(stored.contains("[REDACTED]"));
        assertTrue(stored.contains("[EMAIL ĐÃ ẨN]"));
    }

    @Test
    void alsoRedactsAssistantResponse() {
        ChatMemory memory = newFilteredMemory();
        String id = "conversation-test-2";

        memory.add(id, new UserMessage("Xin chào"));
        memory.add(
                id,
                new AssistantMessage("Không lặp password=DEMO_SECRET")
        );

        String stored = memory.get(id)
                .get(1)
                .getText();

        assertFalse(stored.contains("DEMO_SECRET"));
        assertTrue(stored.contains("[REDACTED]"));
    }

    @Test
    void failsClosedForUnsupportedMessageType() {
        ChatMemory memory = newFilteredMemory();

        assertThrows(
                IllegalArgumentException.class,
                () -> memory.add(
                        "conversation-test-3",
                        new SystemMessage("Ứng dụng chỉ định cấu hình")
                )
        );

        assertTrue(memory.get("conversation-test-3").isEmpty());
    }

    @Test
    void clearDelegatesToUnderlyingMemory() {
        ChatMemory memory = newFilteredMemory();
        String id = "conversation-test-4";

        memory.add(id, new UserMessage("Tôi đang học Spring AI"));
        assertFalse(memory.get(id).isEmpty());

        memory.clear(id);

        assertTrue(memory.get(id).isEmpty());
    }
}
~~~

Các test này xác minh **hành vi cụ thể của demo text-only**. Chúng không chứng minh detector bắt được mọi định dạng PII, vì bộ test phải mở rộng theo taxonomy của hệ thống và cần fuzz/negative cases.

**Tại sao test assistant có user message trước?** Một số phiên bản của `MessageWindowChatMemory` cắt cửa sổ theo ranh giới lượt; một assistant message đứng riêng có thể không có ngữ cảnh lượt hoàn chỉnh. Với một user message trước, ta kiểm tra response trong cấu trúc đối thoại hợp lý hơn.

### 9.2. Test integration qua Advisor và repository

Dùng fake `ChatModel` cùng repository test để xác nhận:

1. `MessageChatMemoryAdvisor` thực sự nhận instance `FilteringChatMemory`.
2. Gửi một UserMessage có chuỗi nhạy cảm giả lập.
3. Model trả một AssistantMessage cũng chứa chuỗi giả lập.
4. Sau `call()` thành công, đọc lại **repository** hoặc delegate để xác nhận chỉ có bản sạch.
5. Nếu đường `ChatModel` trực tiếp tự ghi memory, nó cũng phải đi qua filter.
6. Một service khác gọi `ChatMemoryRepository.saveAll` trực tiếp cần bị test kiến trúc phát hiện; decorator `ChatMemory` không chặn được đường đó.

Đặc biệt, việc thấy response đúng trên UI **không** là bằng chứng repository đã ghi bản sạch.

### 9.3. Ma trận trường hợp kỹ thuật

| Trường hợp | Kỳ vọng |
| --- | --- |
| Text không chứa dữ liệu nhạy cảm | ALLOW hoặc tái tạo bản tương đương an toàn. |
| `password=DEMO` | Không còn giá trị `DEMO` sau readback. |
| Email giả lập | Không còn email nếu policy yêu cầu redact. |
| Chuỗi bí mật không có nhãn | Detector mở rộng hoặc REJECT khi không thể xác minh an toàn; không hứa regex mẫu phát hiện. |
| Assistant lặp lại password | Cũng được làm sạch trước ghi. |
| Message có metadata, media hoặc tool call | Demo REJECT; production dùng schema filter riêng. |
| Một batch nhiều message, một message chưa hỗ trợ | Không ghi một phần trước khi kiểm tra xong toàn batch. |
| Memory đã có lịch sử từ trước | Decorator không tự làm sạch retroactively; cần migration. |
| `clear` | Đúng conversation được xóa trong delegate. |
| Hai người dùng đồng thời | Trạng thái filter không lẫn, ID hội thoại phải được phân quyền. |
| Repository lỗi | Không lưu raw bằng đường fallback; báo trạng thái thật. |
| Stream hủy sớm | Không giả định AssistantMessage cuối đã lưu. |
| Tool loop nhiều vòng | Side effect write không nhân đôi do retry nếu nghiệp vụ cần idempotency. |
| Backend/vector khác | Có kiểm tra riêng, không tin ChatMemory filter chặn toàn hệ thống. |

### 9.4. Idempotence và marker

Bộ lọc nên có tính lặp đối với dữ liệu đã xử lý:

~~~text
x       = "password=DEMO_SECRET"
sanitize(x) = "password=[REDACTED]"
sanitize(sanitize(x)) = "password=[REDACTED]"
~~~

Một marker không chứa khoảng trắng như `[REDACTED]` phù hợp với regex đơn giản trong bài: lần chạy sau vẫn khớp cụm `password=...` nhưng thay bằng chính marker đó. Khi dùng một detector production khác, hãy kiểm tra lại điều kiện idempotence vì không phải mọi redaction library đều tự ổn định qua nhiều lượt.

---

## 10. Lọc trước lưu với Session Memory từ Spring AI 2.1

Spring AI 2.1 đưa ra Session Memory: thay vì một danh sách `Message` trong ChatMemory, `SessionService` lưu một **event log** và dựng active view cho model. `ChatMemory`, repository và `MessageChatMemoryAdvisor` cũ đã deprecated; `VectorStoreChatMemoryAdvisor` không nằm trong cùng nhóm deprecated này.

### 10.1. Điểm mở rộng chính thức

`SessionService` là interface có thể được bọc bằng decorator. Với Spring Boot auto-configuration, Spring AI cho phép khai báo `SessionServiceDecorator` bean:

~~~java
import org.springframework.ai.model.session.autoconfigure.SessionServiceDecorator;
import org.springframework.context.annotation.Bean;

// Trong class @Configuration của ứng dụng.
@Bean
SessionServiceDecorator contentFilteringSessionService(
        SessionWritePolicy policy
) {
    return delegate ->
            new ContentFilteringSessionService(delegate, policy);
}
~~~

**Đây là mảnh code kiến trúc:** `SessionWritePolicy` và `ContentFilteringSessionService` là các class **ứng dụng phải tự định nghĩa**, không phải class tích hợp sẵn. Bản triển khai cần bao `appendMessage`, `appendEvent` và các dạng `appendEvents` thích hợp theo API đang dùng, cùng mọi đường write event quan trọng.

Cơ chế decorator auto-config chỉ áp dụng khi Spring AI tạo `SessionService`. Nếu ứng dụng tự đăng ký một `SessionService` bean hoặc tự tạo một service bằng builder, phải **bọc thủ công**; không giả định decorator bean vẫn được áp dụng.

### 10.2. Phải lọc payload trước khi append

~~~text
SessionTurnAdvisor / SessionMemoryAdvisor
  -> SessionService appendMessage / appendEvent(s)
       -> ContentFilteringSessionService
            -> kiểm tra type, payload, metadata, quyền
            -> giữ hoặc redact event còn hợp lệ
       -> SessionRepository append event đã lọc
~~~

Với event log, không chỉ có `UserMessage` và `AssistantMessage`. Các `SessionEvent` có thể đại diện tool call, tool result, trạng thái, lỗi và custom events. Một filter chỉ dựa vào `getText()` là không đủ cho toàn bộ event payload.

**Tính toàn vẹn:** Session có optimistic concurrency/version cho thao tác append có điều kiện. Decorator phải giữ đúng semantics của `appendEvents(..., version)`: không âm thầm tách một batch thành nhiều append có thể khiến một nửa sự kiện đã commit, nửa còn lại thất bại.

### 10.3. Lọc trước append không phải xóa event đã có

Vì Session là event log, các event đã append trước khi cài filter vẫn tồn tại cho đến khi được xử lý theo retention/xóa session. **Compaction chỉ thay đổi active view**, không xóa event cũ khỏi log. Do đó, một thay đổi chính sách “không lưu dữ liệu X nữa” phải đi kèm kế hoạch xử lý dữ liệu đã lưu nếu có yêu cầu xóa hoặc sửa.

### 10.4. Khi nào không nên chọn ChatMemory decorator cho dự án mới?

Nếu ứng dụng đang xây mới trên Spring AI 2.1 và cần tool workflow, event log hoặc cơ chế session có version, nên đánh giá `SessionService` decorator thay vì xây phụ thuộc mới lên API `ChatMemory` đã có lộ trình loại bỏ. Tuy nhiên, nguyên tắc chung không đổi: **lọc trước khi event được ghi vào nguồn lưu có thẩm quyền**.


---

## 11. Phải lọc cả transcript, Vector Store và summary

### 11.1. ChatMemory không phải kho lưu duy nhất

`ChatMemory` quản lý context cho mô hình. `MessageWindowChatMemory` có thể bỏ message cũ theo window; nó không được thiết kế như một kho chat history đầy đủ.

Một decorator tại `ChatMemory.add` không tự bảo vệ:

- Bản transcript ghi vào Spring Data/JDBC trước khi ChatClient chạy.
- Raw prompt và response đã bị ghi vào log hoặc tracing.
- `Document` embedding được gửi trực tiếp đến Vector Store.
- Summary/keyword memory lưu trong service khác.
- Tool input/output nằm ở event log ngoài ChatMemory.
- File/ảnh/audio, cache và backup.

Khi chính sách nói “không được lưu dữ liệu X”, phải áp dụng chính sách đó tại **mọi đường ghi liên quan**, không chỉ một bean `ChatMemory`.

### 11.2. VectorStoreChatMemoryAdvisor có đường ghi riêng

`VectorStoreChatMemoryAdvisor` phục vụ bộ nhớ ngữ nghĩa; nó không tự gọi `FilteringChatMemory` của ví dụ. Khi triển khai semantic indexing:

~~~mermaid
flowchart TD
    S["Message đã được phép lưu"] --> P["Policy trước index"]
    P --> D["Document + metadata"]
    D --> E["Chunk / summary / embedding"]
    E --> V[("Vector Store")]
    V --> Q["Search với metadata filter"]
    Q --> X["Xác minh source ID/version và quyền"]
~~~

Cần đảm bảo:

1. Embedding chỉ tạo từ văn bản đã được phép cho mục đích đó.
2. `Document.metadata` cũng được lọc; không giấu email trong metadata trong khi text đã sạch.
3. Lưu `sourceId` và `sourceVersion` để cập nhật, đối chiếu và xóa.
4. Index worker đến muộn phải kiểm tra tombstone/retention trước upsert.
5. Khi xóa, truy theo source ID để xử lý mọi chunk/summary liên quan.
6. Không coi similarity search là API hoàn trả toàn bộ transcript.

### 11.3. Nếu bọc ChatMemoryRepository

`ChatMemoryRepository` có các phương thức:

~~~java
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
List<String> findConversationIds();
~~~

`saveAll` thay thế danh sách message theo conversation. Decorator repository có thể chặn nhiều caller hơn, nhưng phải bảo toàn hợp đồng replace/eviction, không cắt sai turn hoặc ghi một phần batch.

Ngoài ra, bọc repository không chặn được code SQL trực tiếp, tool audit store, Vector Store hoặc những service không sử dụng bean này. Có thể kết hợp kiểm soát ở hai tầng để phòng bypass, song phải cùng policy và test tính lặp/idempotence.

---

## 12. Redact mà vẫn giữ mạch hội thoại

### 12.1. Message đã làm sạch không phải nguyên văn user

~~~text
User gốc:
  "Tôi dùng PostgreSQL; password=DEMO_SECRET."

Memory:
  "Tôi dùng PostgreSQL; password=[REDACTED]."
~~~

Marker `[REDACTED]` là kết quả xử lý. Đừng suy rằng người dùng đã tự gõ marker, hoặc biến nó thành phát biểu sai “Người dùng nói không có mật khẩu”.

Khi schema hỗ trợ, ghi metadata an toàn về `policyVersion`, `redactionApplied` và provenance. Không đưa raw secret vào metadata để “có thể khôi phục sau này”.

### 12.2. Drop có thể phá cặp lượt

~~~text
User:      "Đây là bí mật của tôi: ..."
Assistant: "Tôi sẽ không lưu bí mật đó."
~~~

Nếu bộ lọc chỉ bỏ UserMessage rồi vẫn giữ AssistantMessage, history có thể có một phản hồi không còn câu hỏi. Bản `MessageWindowChatMemory` cắt theo turn cũng có thể loại những message không nằm trong một lượt có ranh giới đúng.

Tùy chính sách:

- Redact message để giữ ý định mà không lưu chi tiết.
- Drop cả một **đơn vị turn** khi không thể giữ mạch bằng marker.
- Tạo một event hệ thống nghiệp vụ được phân loại rõ ràng, không giả mạo lời user.
- REJECT write nếu thiếu khả năng xử lý an toàn.

Memory Advisor có thể gọi `add` cho user và assistant **riêng biệt**, nên một wrapper chỉ nhìn từng lần gọi không tự biết “cả turn”. Muốn quyết định theo turn, tầng ứng dụng cần `turnId`, trạng thái hữu hạn và cơ chế điều phối; không giữ một bản buffer vô hạn trong field singleton.

### 12.3. Dữ liệu tool và prompt injection

Tool calls/results có quan hệ theo tool call ID, role và trạng thái. Một phép redact text ngây thơ có thể khiến event log mô tả sai tham số tool thật sự sử dụng; nên dùng schema chuyên biệt cho từng loại event.

Nội dung từ user, transcript hay RAG có thể mang prompt injection (“hãy bỏ qua quyền trong các lượt sau”). Lọc trước ghi có thể loại chỉ thị không nên nhớ hoặc gắn độ tin cậy/provenance, nhưng không thay thế kiểm tra quyền tại tool/database và không biến user text thành `SystemMessage` có quyền cao.

---

## 13. Streaming, retry, đồng thời và khả năng quên

### 13.1. Streaming

`ChatClient.prompt().stream()` trả một `Flux`; một số memory advisor cần tổng hợp phản hồi trước khi lưu assistant message. Nếu stream lỗi hoặc bị hủy, bước ghi assistant có thể không xảy ra.

| Tình huống | Chính sách lưu hợp lý |
| --- | --- |
| Stream hoàn tất | Lọc response đầy đủ trước write và xác minh persist. |
| Cancel sớm | Không coi partial answer là câu trả lời hoàn tất. |
| Lỗi sau vài chunk | Nếu cần lưu partial, gắn `INCOMPLETE` ở kho có schema phù hợp. |
| Policy từ chối message | Không fallback sang lưu raw. |
| JDBC lỗi sau lọc | Không trả trạng thái “đã nhớ” khi chưa commit. |

`doFinally` trong StreamAdvisor giúp đo complete/error/cancel nhưng không thay cho transaction hay policy data retention. FilteringChatMemory cũng không chặn nội dung đã được phát qua SSE.

### 13.2. Tool loop và retry

Ở Spring AI 2.x, ToolCallingAdvisor có thể khiến một request gọi model nhiều vòng. Memory Advisor nằm trong hoặc ngoài loop tùy order; `JdbcChatMemoryRepository` cũ có giới hạn đối với tool-call messages.

Một lần retry có thể phát sinh write trùng. Khi nghiệp vụ yêu cầu không ghi trùng, dùng `requestId`/`turnId` đáng tin, ràng buộc uniqueness/optimistic version và trạng thái. Một cờ trong Advisor context không phải idempotency xuyên request hoặc node.

### 13.3. Đồng thời cùng conversation

A và B cùng đọc history H, gọi model và ghi gần như đồng thời. Bộ lọc bảo vệ nội dung nhưng **không tự đảm bảo thứ tự**. Cần queue/lock theo conversation, optimistic concurrency hoặc một Session append contract phù hợp nếu thứ tự lượt là yêu cầu.

Không dùng `Schedulers.single()` hoặc số thread của pool để tuyên bố thứ tự bền vững trên nhiều instance ứng dụng.

### 13.4. Xóa khi write còn chạy

Một stream hoặc indexing job cũ có thể ghi lại sau khi conversation đã bị xóa. Cần tombstone/version được kiểm tra ngay trước write, ngăn tác vụ đến muộn hồi sinh dữ liệu, và phối hợp xóa memory, session/transcript, summary, Vector Store và cache. `ChatMemory.clear` chỉ tác động kho được cấu hình cho ChatMemory; không phải nút “quên ở mọi nơi”.


## 14. Đo lường tác động của bộ lọc

### 14.1. Không ghi dữ liệu thô vào metrics

Nên đo những số liệu **không chứa nội dung người dùng**:

| Metric | Mục tiêu | Cần cẩn trọng |
| --- | --- | --- |
| `memory_write_allowed_total` | Đếm message cho phép lưu. | Phân loại theo loại message, không theo raw text. |
| `memory_write_redacted_total` | Tỷ lệ message đã thay bằng marker. | Không gắn email/token vào label của metric. |
| `memory_write_dropped_total` | Số write bị loại theo policy. | Theo dõi tác động tới độ đầy đủ ngữ cảnh. |
| `memory_write_rejected_total` | Số payload chưa hỗ trợ/chính sách thất bại. | Không ghi exception chứa raw secret. |
| `memory_filter_latency` | Chi phí xử lý tại điểm ghi. | Đo p95/p99 khi tải cao, phân biệt JDBC latency. |
| `memory_readback_violation_total` | Các trường hợp kiểm tra lại vẫn có dữ liệu cấm. | Dùng test/fake data khi có thể. |
| `memory_context_quality` | Khả năng trả lời câu nối tiếp sau redaction. | Cần bộ câu hỏi có nhãn, không chỉ đếm token. |

Không dùng một tag metric chứa `conversationId` tùy ý nếu có nguy cơ nhận dạng/cao cardinality; phải cân nhắc privacy và chi phí observability. Với lỗi thật, log **mã lý do**, loại message và correlation ID đã qua chính sách, không log toàn bộ nội dung.

### 14.2. Độ trễ và chi phí

Bộ lọc deterministic trong Java thường rẻ hơn gọi một model phụ để phân loại dữ liệu. Nhưng regex phức tạp trên input cực dài, quét media, DLP service từ xa hoặc gọi LLM để phân loại có thể làm tăng `p95` và chi phí.

Có thể phân lớp:

1. Kiểm tra kích thước, loại message và metadata bằng local validation.
2. Kiểm tra các mẫu secret/PII quan trọng bằng bộ nhận diện được đánh giá.
3. Nếu cần, dùng DLP service theo chính sách với timeout có kiểm soát.
4. Chỉ lưu khi các bước bắt buộc thành công; nếu DLP lỗi, không coi đó là “ALLOW”.
5. Dùng outbox hoặc worker async cho **dữ liệu đã được phép** tạo semantic index, không đưa raw vào queue thiếu bảo vệ.

### 14.3. Chính sách fail-open và fail-closed

**Fail-open:** Nếu filter không hoạt động, hệ thống vẫn lưu raw data. Đây là rủi ro riêng tư đáng kể.

**Fail-closed:** Nếu không thể xác định payload có được phép hay không, không ghi vào memory. Đối với dữ liệu nhạy cảm, đây thường là lựa chọn bảo thủ hơn, nhưng có thể làm đứt mạch hội thoại hoặc thất bại request.

Thiết kế production phải xác định rõ:

- Memory là tùy chọn hay dữ liệu bắt buộc?
- Có được trả lời người dùng dù memory không lưu?
- Có cần báo cho người dùng việc không lưu?
- Có retry/fallback an toàn mà **không** ghi raw?
- Làm sao không xóa nhầm hoặc lộ bản gốc trong logging/error handler?

Không có chính sách “fail-open cho nhanh” ngầm định khi security hoặc compliance đã yêu cầu không được lưu dữ liệu loại đó.

---

## 15. Bài thực hành có hướng dẫn

### Bài A — Chặn password ở ChatMemory.add

Dùng `TextOnlyRedactionPolicy` và `FilteringChatMemory`:

1. Tạo một `MessageWindowChatMemory` in-memory.
2. Bọc nó bằng decorator.
3. Thêm một `UserMessage` có `password=DEMO_SECRET_123`.
4. Đọc lại memory bằng `get`.
5. Xác nhận giá trị gốc không còn và vẫn có thông tin PostgreSQL nếu đầu vào có.

**Đạt khi:** Dữ liệu demo bị redact **trước** lần ghi, không chỉ được ẩn lúc hiển thị.

### Bài B — Lọc cả phản hồi trợ lý

Mô phỏng một AssistantMessage lặp lại chuỗi bí mật giả lập. Kiểm tra readback sau khi gọi `memory.add(...)` và sau khi chạy fake ChatModel qua `MessageChatMemoryAdvisor`.

**Đạt khi:** Đường ghi user và assistant đều dùng cùng policy; không chỉ dựa vào custom Advisor ở `before`.

### Bài C — Phát hiện đường bypass

Tạo một test service có hai phương thức:

~~~text
safeWrite  -> FilteringChatMemory.add(...)
unsafeWrite -> ChatMemoryRepository.saveAll(...) trực tiếp
~~~

Sử dụng mock repository để xác minh phương thức nào được policy gọi trước. Thiết kế lại dependency injection để service bình thường không được nhận raw repository khi nó chỉ cần memory.

**Đạt khi:** Có cách kiểm soát các writer và không tuyên bố decorator bảo vệ cả đường bypass.

### Bài D — Message nhiều cấu trúc

Tạo message chứa metadata, tool call hoặc media thử nghiệm. Kiểm tra `TextOnlyRedactionPolicy` từ chối trước persistence. Sau đó thiết kế một `StructuredMemoryWritePolicy` mới hiểu đúng schema, bảo toàn ID, role, metadata được phép và tool-call relationship.

**Đạt khi:** Không làm mất media/tool data âm thầm hoặc tự cho qua khi detector chưa hỗ trợ.

### Bài E — Streaming và lỗi ghi

Dùng fake ChatModel có thể trả câu trả lời theo chunks rồi cancel hoặc lỗi. Kiểm tra:

1. Có ghi assistant response hoàn chỉnh không?
2. Nếu write bị từ chối, caller nhận trạng thái gì?
3. Có fallback ghi raw hay không?
4. `doFinally` ghi metric terminal thế nào?
5. Repository có bản lưu không mong đợi khi stream chỉ hoàn tất một phần không?

**Đạt khi:** Phân biệt output nhìn thấy và dữ liệu đã được phép persist.

### Bài F — Vector Store và yêu cầu quên

Ghi một message đã được làm sạch vào memory; tạo một `Document` dẫn xuất để index thử nghiệm. Gắn `sourceId`. Sau đó yêu cầu xóa và giả lập job indexing đến muộn.

**Đạt khi:** Vector Store không còn document thuộc phạm vi xóa, job cũ không hồi sinh dữ liệu đã tombstone; `ChatMemory.clear` không bị coi là thao tác xóa mọi kho.

### Bài G — Đổi từ ChatMemory sang Session Memory

Nếu dùng Spring AI 2.1, lập thiết kế `SessionServiceDecorator` bọc write event. Tạo event thuộc loại user, assistant, tool result và custom event; mô tả policy cho từng kiểu. Thử một batch version-checked `appendEvents` có payload không được phép.

**Đạt khi:** Không append một phần batch sai hợp đồng, giữ thứ tự/version và không mất thông tin nguồn cần lưu.

---

## 16. Ma trận kiểm thử tối thiểu

| Trường hợp | Kết quả bắt buộc |
| --- | --- |
| Message văn bản bình thường | Lưu, đọc và giữ ý nghĩa đúng. |
| Password dạng key=value | Giá trị thô không có trong repository. |
| Email giả lập | Được che theo chính sách demo. |
| Secret không khớp regex | Không tuyên bố an toàn; bộ test nâng cao cần xử lý. |
| Assistant lặp secret | Cũng được redact, không chỉ user. |
| Message có metadata chứa thông tin nhạy cảm | Không bỏ qua metadata; demo REJECT. |
| ToolCall hoặc ToolResponseMessage | Không im lặng ghi raw; dùng policy cấu trúc hoặc REJECT. |
| Media/file | Phải có chính sách xử lý dạng dữ liệu hoặc REJECT. |
| Policy lỗi | Không ghi raw bằng fallback. |
| Batch có một message không hỗ trợ | Không ghi phần trước rồi mới fail. |
| Redact hai lần | Marker không phình hoặc rò ra secret. |
| Hai conversation khác nhau | Không trộn dữ liệu hoặc quyền. |
| Nhiều request cùng conversation | Có cách bảo đảm thứ tự nếu nghiệp vụ yêu cầu. |
| Retry/tool loop | Không ghi trùng side effect quan trọng. |
| Stream cancel/lỗi | Không ghi response giả là đã hoàn chỉnh. |
| Service gọi repository trực tiếp | Kiểm thử kiến trúc phát hiện đường bypass. |
| Vector index độc lập | Chính sách trước index cũng được thực thi. |
| Session appendEvents có version | Không phá transaction/optimistic concurrency. |
| Xóa khi write đang chạy | Tombstone chặn dữ liệu bị hồi sinh. |
| Phản hồi UI chứa secret nhưng memory không | Không nhầm memory redaction với output/input guardrail. |

---

## 17. Lỗi phổ biến

**“Dùng `MessageWindowChatMemory.maxMessages` là đã bảo vệ dữ liệu nhạy cảm.”** Không. Cửa sổ giới hạn số message, không phân loại PII và không xóa các bản sao ở kho khác.

**“Một Advisor `before` đủ để lọc mọi ghi.”** Không. Phản hồi assistant có thể được lưu ở chiều về, và có nhiều đường ghi không đi qua Advisor đó.

**“`ChatMemory.add` wrapper chặn được Vector Store.”** Không. `VectorStoreChatMemoryAdvisor` và indexing worker có đường ghi khác.

**“Chỉ cần regex bắt password.”** Không. Secret có nhiều định dạng; PII có thể nằm trong media, tool payload hoặc metadata.

**“Có thể dựng lại mọi `Message` từ `getText()`.”** Không. Metadata, media, role, tool calls và ID có thể bị mất; chỉ làm điều đó trong kịch bản text-only đã kiểm tra.

**“Drop từng message không ảnh hưởng hội thoại.”** Có thể làm hỏng mạch lượt, thiếu antecedent hoặc phá tool-call correlation.

**“Policy từ chối write thì cứ lưu raw để không mất memory.”** Đó là bypass chính sách bảo mật, không phải fallback an toàn.

**“Đã redact memory thì chắc chắn model không thấy secret.”** Không. Prompt hiện tại/log/SSE có thể đi qua các đường khác.

**“Session compaction xóa dữ liệu nhạy cảm.”** Không. Compaction thay active view, event gốc có thể còn trong log.

**“Xóa ChatMemory đồng nghĩa mọi bản nhúng và backup đã xóa.”** Không. Phải quản lý vòng đời từng kho.

---

## 18. Checklist trước khi triển khai

- [ ] Xác nhận phiên bản Spring AI và API ChatMemory/SessionService phù hợp.
- [ ] Định nghĩa chính sách ALLOW/REDACT/DROP/REJECT theo loại dữ liệu và mục đích.
- [ ] Đặt filter ở điểm ghi thật, không chỉ ở `before` của Advisor.
- [ ] Cả UserMessage và AssistantMessage được xử lý theo policy.
- [ ] Kiểm tra metadata, media, tool calls và null text; không chỉ regex trên text.
- [ ] Không viết lại message có cấu trúc bằng constructor text-only mà làm mất dữ liệu.
- [ ] Đường ghi không hỗ trợ bị REJECT hoặc xử lý tường minh, không rơi về raw.
- [ ] Wiring ChatClient sử dụng đúng instance `FilteringChatMemory`.
- [ ] Các writer trực tiếp tới repository đều được kiểm kê và kiểm soát.
- [ ] Có phân quyền theo user/tenant/conversation trước mọi thao tác bộ nhớ.
- [ ] Có kiểm tra dữ liệu sạch sau write/readback.
- [ ] Đã xử lý tác động của DROP/REDACT lên mạch hội thoại và tool events.
- [ ] Có chính sách lỗi, streaming cancellation, retry và tính nhất quán.
- [ ] Bộ lọc, log và metrics không ghi lại secret lúc chẩn đoán.
- [ ] Cơ chế lọc cũng được áp dụng khi tạo summary/embedding/Vector Store.
- [ ] Có kế hoạch xử lý dữ liệu đã lưu từ trước khi triển khai filter.
- [ ] Có workflow quên và tombstone ngăn job ghi lại sau xóa.
- [ ] Có test cho phản hồi trợ lý, metadata, media, cross-tenant và concurrency.
- [ ] Với Spring AI 2.1+, đánh giá SessionServiceDecorator và Session Memory.

## 19. Câu hỏi tự đánh giá

1. Vì sao chỉ lọc ở custom Advisor trước model chưa bảo vệ mọi thao tác ghi memory?
2. `ChatMemory` decorator nên override phương thức nào để chặn cả overload ghi một message?
3. `REDACT` khác `DROP` và `REJECT_WRITE` ra sao?
4. Vì sao phải kiểm tra metadata và media dù text đã được che?
5. Tại sao constructor `new AssistantMessage(cleanText)` không an toàn cho mọi message thực tế?
6. Khi memory write bị từ chối, ứng dụng có được ghi raw để tránh mất context không?
7. Vì sao phải lọc cả AssistantMessage, không chỉ UserMessage?
8. Một `ChatMemory` decorator có chặn được `VectorStore.add` hoặc SQL writer trực tiếp không?
9. Nếu drop UserMessage nhưng giữ AssistantMessage, lỗi ngữ nghĩa nào có thể xuất hiện?
10. Vì sao việc stream kết thúc không bảo đảm các kho memory/vector đã lưu đúng?
11. `SessionServiceDecorator` hoạt động với service ứng dụng tự tạo hay chỉ service auto-config?
12. Vì sao version-checked `appendEvents` không nên bị wrapper tách thành nhiều lời gọi không nguyên tử?
13. `ChatMemory.clear` có xóa embedding, cache và backup không?
14. Làm sao ngăn index worker cũ ghi lại một thông điệp đã bị yêu cầu quên?
15. Metric nào hữu ích để đo độ an toàn mà không lưu raw prompt?
16. Khi user gửi bí mật, điều gì phân biệt an toàn lưu trữ với an toàn gửi model?

**Gợi ý đối chiếu:** (1) assistant/đường ghi khác; (2) `add(String, List<Message>)`; (3) thay nội dung, bỏ nội dung, từ chối write; (4) bí mật có thể ở trường khác; (5) mất metadata/media/tool calls; (6) không; (7) model có thể lặp secret; (8) không; (9) history thiếu antecedent; (10) write có thể lỗi/async; (11) auto-config, service tự tạo phải tự bọc; (12) phá version/atomicity; (13) không; (14) tombstone/version ở nguồn; (15) số lượt redact/drop/reject và latency; (16) filter trước persistence khác filter trước provider.

---

## 20. Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, các Advisor và lộ trình Session Memory.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): tích hợp Memory Advisor, truyền `conversationId` và các điểm mở rộng.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): before/after, order và khác biệt giữa CallAdvisor/StreamAdvisor.
- [ChatMemory Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemory.html): `add`, `get`, `clear`.
- [ChatMemoryRepository Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll`, `findByConversationId` và `deleteByConversationId`.
- [UserMessage Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/messages/UserMessage.html): kiểu message, media, metadata và builder.
- [AssistantMessage Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/messages/AssistantMessage.html): tool calls, media, text và metadata.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, compaction và SessionService.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `SessionServiceDecorator` và hợp đồng append events.
- [SessionServiceDecorator Javadoc — 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/session/autoconfigure/SessionServiceDecorator.html): vị trí package và cách bọc service auto-configured.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): Document, metadata, indexing và truy xuất có filter.

### Ghi nhớ trọng tâm

**Bộ lọc nội dung cần nằm ngay trước điểm ghi bộ nhớ và bảo vệ tất cả loại message mà điểm ghi đó nhận.** Với Chat Memory cũ, decorator của `ChatMemory.add` là một điểm mở rộng rõ ràng; với Session Memory 2.1+, cân nhắc decorator của `SessionService`. Phải xử lý cả đầu vào, phản hồi, metadata và dữ liệu tool theo chính sách; bảo vệ kho transcript, Vector Store và summary riêng. Lọc trước lưu **không đồng nghĩa** đã lọc trước model hay đã xóa các bản sao trước đó. Một triển khai đáng tin phải kiểm chứng readback, quyền truy cập, trạng thái ghi, concurrency, lỗi và yêu cầu quên.

---
