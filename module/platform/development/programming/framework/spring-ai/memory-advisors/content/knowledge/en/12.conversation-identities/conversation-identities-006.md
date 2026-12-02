# Hành vi khi thiếu hoặc rỗng mã hội thoại theo phiên bản

## 1. Vì sao một mã hội thoại bị thiếu lại là vấn đề bảo mật?

Hãy tưởng tượng một ứng dụng trợ giảng Java có hai người dùng. Người A nói: “Mình đang học Java 17”, người B nói: “Mình đang học Java 21”. Sau đó cả hai hỏi: “Mình đang học phiên bản nào?”. Ứng dụng đã tích hợp `MessageChatMemoryAdvisor` với `ChatClient` để nhớ các lượt trước, nhưng lập trình viên **quên truyền mã hội thoại** trên một số request.

Nếu hệ thống dùng **một mã mặc định chung**, lời nhắn của A và B có thể bị ghi vào cùng vùng nhớ; khi đó B có nguy cơ nhận nội dung của A. Ngược lại, nếu phiên bản Spring AI **bắt buộc truyền mã**, request thiếu mã sẽ dừng bằng lỗi thay vì dùng chung một vùng nhớ. Cả hai kết quả đều quan trọng khi bạn nâng cấp thư viện hoặc thiết kế API phục vụ nhiều người dùng.

Đây là nội dung của bài **“Hành vi khi thiếu hoặc rỗng mã hội thoại theo phiên bản”** thuộc chương **Định danh hội thoại** trong module **SPRING_AI_MEMORY_ADVISORS**. Kiến thức được đặt trong bối cảnh dùng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`; quản lý các message được lưu/truy xuất, cửa sổ ngữ cảnh, bộ nhớ ngữ nghĩa qua Vector Store và trách nhiệm kiểm soát riêng tư, chi phí, tính nhất quán.

**Sau bài này, bạn có thể:**

1. Phân biệt **không có khóa**, **giá trị `null`**, **`""`**, **`"   "`** và một mã hợp lệ.
2. Tra cứu đúng hành vi theo **dòng và bản vá Spring AI**, không mặc định mọi bản đều dùng `"default"` hoặc đều ném cùng loại exception.
3. Hiểu lý do Spring AI loại `ChatMemory.DEFAULT_CONVERSATION_ID` và `Builder.conversationId(...)`.
4. Đặt mã vào **Advisor context của từng request** thay vì chỉ đưa ID vào prompt hoặc dùng một biến cố định của bean.
5. Kiểm tra đầu vào sớm, trả lỗi API rõ ràng và xác minh quyền sở hữu conversation trước khi đọc/ghi memory.
6. Phân biệt lỗi **`IllegalArgumentException` của Chat Memory Advisor** và **`IllegalStateException` khi Session Advisor thiếu ID**.
7. Viết kiểm thử hồi quy cho nâng cấp phiên bản và cho tình huống hai người dùng không được thấy dữ liệu của nhau.

## 2. Bốn trạng thái đầu vào dễ nhầm

`conversationId` là một **khóa định danh logic** gắn các thông điệp thuộc cùng cuộc hội thoại. Nó không phải `requestId`, không phải nội dung `UserMessage` và cũng không phải bằng chứng người gọi có quyền xem conversation.

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Thiếu khóa (absent)** | Không gọi `.advisors(a -> a.param(...))` với khóa conversation ID. | Advisor context không có khóa cần thiết. |
| **Giá trị `null`** | Có ý định đặt khóa, nhưng giá trị ID chưa được tạo/lấy được. | Không có mã khả dụng. Tùy API, lỗi có thể xảy ra ngay ở bước đặt tham số. |
| **Chuỗi rỗng** | `conversationId = ""` | Có đối tượng `String` nhưng không có ký tự nhận diện nào. |
| **Chỉ khoảng trắng** | `conversationId = "   "` hoặc `"\t"` | Có ký tự nhưng không có nội dung định danh hữu ích. |
| **Chuỗi chữ “null”** | `conversationId = "null"` | Là **chuỗi không rỗng**, không phải Java `null`; nếu chấp nhận tùy tiện, mọi request lỗi có thể trùng khóa `"null"`. |
| **ID hợp lệ** | `"550e8400-e29b-41d4-a716-446655440000"` | Một khóa do server tạo/quản lý, gắn với cuộc hội thoại có quyền truy cập đã được xác nhận. |

**Điểm mấu chốt:** không có khóa và có khóa với `""` **không phải cùng tình trạng ở tầng Java**. Một tầng Advisor có thể chỉ kiểm tra `null`, trong khi tầng `ChatMemory` có thể kiểm tra cả chuỗi rỗng bằng `Assert.hasText`. Mỗi tầng có thể ném lỗi **ở thời điểm khác nhau**.

Đừng thiết kế logic kiểu `conversationId == null ? "default" : conversationId` trong ứng dụng nhiều người dùng. Cách “vá” đó đưa trở lại chính vấn đề chia sẻ vùng nhớ mà các phiên bản Spring AI đã sửa.

## 3. Dòng thời gian của hành vi theo phiên bản

Thay đổi này có lịch sử rõ ràng, không nên diễn giải đơn giản là “Spring AI 1.x có mặc định; 2.x thì không”. Một số **bản vá trong cùng nhánh 1.x** đã sửa hành vi nguy hiểm.

| Nhánh/phiên bản | Thiếu conversation ID khi dùng built-in Memory Advisor | Điều cần biết |
| --- | --- | --- |
| **1.0.0–1.0.6** | Có thể dùng **ID mặc định chung** nếu ứng dụng không cấu hình ID riêng. | Thuộc dải phiên bản ảnh hưởng bởi **CVE-2026-41712**. |
| **1.1.0–1.1.5** | Cũng có nguy cơ rơi về **ID mặc định chung**. | Thuộc cùng cảnh báo bảo mật. |
| **1.0.7 trở lên trong nhánh 1.0** | Bản vá bảo mật loại ID mặc định ngầm; không truyền ID sẽ lỗi. | Spring công bố **1.0.7** là bản sửa; *Upgrade Notes* nhánh 1.0 mô tả thay đổi dưới mục **1.0.8**. Khi nâng cấp, đối chiếu bản thực tế đang chạy. |
| **1.1.6 trở lên trong nhánh 1.1** | Bắt buộc cung cấp ID tường minh; thiếu/`null` gây `IllegalArgumentException` trong built-in Memory Advisor. | Spring công bố **1.1.6** là bản sửa. |
| **2.0.0-M6 và các bản 2.0 tiếp theo** | Không còn ID ngầm. Thiếu/`null` gây `IllegalArgumentException`. | API `ChatMemory.DEFAULT_CONVERSATION_ID` và `Builder.conversationId(...)` đã bị loại. |
| **2.1.0: Chat Memory API cũ** | Vẫn bắt buộc truyền ID; không tự dùng `"default"`. | Các API `ChatMemory`/`MessageChatMemoryAdvisor` được đánh dấu *deprecated* hướng tới 3.0. |
| **2.1.0: Session Memory API mới** | Thiếu session ID trong Advisor context gây **`IllegalStateException`**. | `SessionAdvisors.session(id)` là cách đưa mã vào context mỗi request. |

**Nguồn để đối chiếu:** [Spring Security Advisory CVE-2026-41712](https://spring.io/security/cve-2026-41712/), [Upgrade Notes nhánh 1.0](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html), [Upgrade Notes nhánh 1.1](https://docs.spring.io/spring-ai/reference/1.1/upgrade-notes.html), [Upgrade Notes nhánh 2.0](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html), [Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html).

### 3.1. Cảnh báo bảo mật CVE-2026-41712

Theo cảnh báo chính thức của Spring công bố ngày **08/05/2026**, các bản **1.0.0–1.0.6** và **1.1.0–1.1.5** chịu ảnh hưởng bởi ID hội thoại mặc định có thể khiến dữ liệu memory bị chia sẻ ngoài ý muốn giữa người dùng. Spring nêu bản sửa **1.0.7** và **1.1.6**.

Nguyên nhân thiết kế không phải do mã `"default"` tự nó độc hại; vấn đề là **một instance Advisor được tái sử dụng giữa nhiều request có thể đặt các cuộc hội thoại không liên quan vào cùng khóa nếu ứng dụng quên truyền ID**.

Điều phải làm:

- Nâng cấp ra khỏi dải phiên bản có lỗ hổng theo thông báo bảo mật.
- Rà soát **mọi đường gọi `ChatClient` có Memory Advisor**, kể cả REST, job nền, streaming và thử nghiệm.
- Truyền ID **trên từng lời gọi**, gắn với conversation đã kiểm tra quyền.
- Xác định dữ liệu đã từng được lưu ở khóa chung `"default"` và xử lý theo quy trình bảo mật/quyền riêng tư nếu hệ thống cũ bị ảnh hưởng.

Chỉ cập nhật thư viện mà không sửa các request thiếu ID có thể chuyển lỗi **rò ngữ cảnh âm thầm** thành lỗi runtime **rõ ràng**. Đây là thay đổi mong muốn về an toàn nhưng có thể ảnh hưởng ứng dụng nếu chưa có kiểm thử.

### 3.2. Vì sao có khác biệt tên phiên bản trong tài liệu?

*Upgrade Notes* của nhánh 1.0 trình bày thay đổi “conversation ID required” dưới mục **1.0.8**, trong khi **Spring Security Advisory** xác định phiên bản khắc phục lỗ hổng là **1.0.7**. Vì vậy, khi mô tả **bản sửa bảo mật**, ưu tiên phạm vi và phiên bản khắc phục trong advisory; khi sửa **API**, đọc đúng upgrade notes, Javadoc và dependency đang dùng.

Không kết luận rằng **1.0.7 vẫn có lỗ hổng** chỉ vì thay đổi được mô tả trong mục tài liệu 1.0.8. Ngược lại, không suy ra mọi API hoặc công cụ ngoại vi của toàn bộ 1.0.x/1.1.x có cùng cách xử lý `""`; phần kiểm thử bên dưới là cách xác minh.

## 4. Trước và sau bản sửa: điều gì xảy ra với code?

### 4.1. Cách cũ có nguy cơ dùng một ID chung

Ở các phiên bản cũ bị ảnh hưởng, các cách như không cung cấp ID hoặc dựa vào `ChatMemory.DEFAULT_CONVERSATION_ID` có thể dẫn đến vùng memory chung.

```java
// MINH HỌA LỐI VIẾT CŨ — KHÔNG dùng cho ứng dụng mới!
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = client.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .call()
        .content(); // Không có conversation ID của request.
```

Trên bản cũ có fallback, request có thể dùng chung ID mặc định. Trên bản đã sửa, request này **ném lỗi** thay vì tự dùng vùng chung. Trong trường hợp **không có Memory Advisor** nào được đăng ký, việc thiếu ID không nhất thiết gây lỗi; đơn giản là `ChatClient` không tự có cơ chế ghi/đọc memory của Advisor.

Một mẫu builder lịch sử từng được hỗ trợ là:

```java
// CHỈ ĐỂ ĐỌC MÃ NGUỒN CŨ — KHÔNG biên dịch trên API đã sửa.
MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("legacy-conversation")
        .build();
```

Từ các phiên bản sửa hành vi ID mặc định, `.conversationId(String)` trên builder của các memory advisor tương ứng đã bị loại. `ChatMemory.DEFAULT_CONVERSATION_ID` cũng không còn. **Không chuyển từ mã cũ sang một literal `"default"` tự chế**; hãy truyền ID do ứng dụng xác định tại từng request.

### 4.2. Cách đúng trên Chat Memory API hiện hành

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .maxMessages(20)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String conversationId = "550e8400-e29b-41d4-a716-446655440000";

String answer = chatClient.prompt()
        .user("Mình đang học phiên bản Java nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` là bean/đối tượng `ChatModel` đã cấu hình provider, được cung cấp từ môi trường Spring Boot hoặc chương trình thử nghiệm. ID là giá trị minh họa; **không** dùng một chuỗi cố định giống nhau cho mọi người dùng ở production.

`ChatMemory.CONVERSATION_ID` là khóa tham số trong **Advisor context**, không phải một header HTTP được Spring AI tự đọc hay một chuỗi nằm trong prompt. Mỗi lần gọi có memory Advisor đều phải nhận khóa/giá trị tương ứng.

### 4.3. Hai lượt cùng một ID

```java
String id = java.util.UUID.randomUUID().toString();

String first = chatClient.prompt()
        .user("Mình đang học Java 21.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();

String second = chatClient.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();
```

Lượt hai có thể nhớ “Java 21” vì Advisor nạp message của **cùng ID**. Nếu đổi `id` ở lượt hai, model không có căn cứ từ memory của lượt một. Nếu bỏ tham số ở lượt hai, bản đã sửa sẽ báo lỗi **thay vì tự kế thừa ID của lượt một**.

## 5. Không có khóa, null, rỗng và trắng: lỗi xảy ra ở đâu?

Đối với **Chat Memory API đã sửa** (ví dụ `MessageChatMemoryAdvisor` + `MessageWindowChatMemory`), cần phân biệt hai tầng.

### 5.1. Tầng Advisor: bắt buộc khóa không null

Tài liệu nâng cấp nêu rằng `BaseChatMemoryAdvisor.getConversationId(context)` (hoặc `MemoryAdvisor.getConversationId(context)` trên 2.1+) lấy ID từ context và không chấp nhận **absent/null**, phát sinh `IllegalArgumentException`.

Trong triển khai thông dụng, việc lấy ID có dạng tương đương với:

```java
// PSEUDOCODE: bản rút gọn về kiểm tra, không phải API để gọi trực tiếp.
Object id = context.get(ChatMemory.CONVERSATION_ID);
if (id == null) {
    throw new IllegalArgumentException("conversationId is required");
}
String conversationId = id.toString();
```

**Đáng chú ý:** kiểm tra “khác `null`” không đồng nghĩa kiểm tra “có text”. Nếu ai đó truyền `""` hoặc `"   "`, một tầng Advisor có thể lấy ra được một chuỗi, nhưng tầng xử lý tiếp theo vẫn có quyền từ chối.

### 5.2. Tầng MessageWindowChatMemory: yêu cầu hasText

`MessageWindowChatMemory` dùng `Assert.hasText(conversationId, ...)` trong các thao tác `add`, `get` và `clear`. Vì vậy trực tiếp dùng bộ nhớ này với `null`, chuỗi rỗng hoặc toàn khoảng trắng đều gây `IllegalArgumentException`.

```java
ChatMemory memory = MessageWindowChatMemory.builder().build();

memory.get("");     // IllegalArgumentException từ kiểm tra hasText
memory.get("   ");  // IllegalArgumentException từ kiểm tra hasText
memory.clear("");   // IllegalArgumentException tương tự
```

Đoạn này **không gọi model** nên giúp xác nhận trực tiếp một implementation cụ thể. Với `MessageChatMemoryAdvisor`, nếu truyền `""` nhưng request đã vượt qua các bước xây dựng tham số, thao tác `chatMemory.get("")` của Advisor sẽ gặp kiểm tra `hasText` tại memory.

**Không khẳng định mọi repository hoặc mọi Advisor đều cùng một quy tắc cho `""`.** Ví dụ `VectorStoreChatMemoryAdvisor` sử dụng Vector Store chứ không gọi `MessageWindowChatMemory.get`; do đó cách xử lý empty/blank có thể khác. Với Session Memory, cả nơi kiểm tra và loại exception cũng khác. Quy tắc nghiệp vụ an toàn nhất là **validate sớm ở đầu API**, trước khi truyền đến bất kỳ Advisor nào.

### 5.3. Bảng hành vi cần nắm

| Giá trị của request | Memory Advisor đã sửa + MessageWindowChatMemory | Session Advisors 2.1 | Cách xử lý đề xuất ở ứng dụng |
| --- | --- | --- | --- |
| Không truyền khóa | `IllegalArgumentException` ở Advisor. | `IllegalStateException` khi Advisor cần lấy session ID. | Từ chối request thiếu ID hoặc tạo một conversation mới có kiểm soát trước khi gọi. |
| Truyền `null` | Không hợp lệ; có thể bị từ chối khi đặt tham số hoặc khi Advisor đọc context. | Không hợp lệ; thời điểm/loại lỗi cụ thể còn phụ thuộc API đặt tham số. | Từ chối ở validation của service/controller. |
| Truyền `""` | `MessageWindowChatMemory` từ chối với `IllegalArgumentException` nếu đến bước `get/add/clear`. | Không coi là ID hợp lệ; không dựa vào ngoại lệ nội bộ để xác nhận. | `IllegalArgumentException` / HTTP 400 từ application. |
| Truyền `"   "` | Bị `Assert.hasText` của memory từ chối nếu đến bước đó. | Không coi là ID hợp lệ; validate trước. | Từ chối trước khi vào Advisor. |
| Truyền `"null"` dạng text | Có thể được nhìn như ID có nội dung, **không phải** `null`. | Cũng không nên dùng làm ID sinh từ server. | Không dùng chuỗi sentinel; chấp nhận chỉ định dạng ID đã quy ước. |
| ID hợp lệ nhưng chưa có memory/session | `get` trả tập rỗng rồi ghi lượt đầu. | Advisor có thể tạo session mới cho ID đó. | Chỉ tạo mới khi ứng dụng đã xác định quyền và ý định. |
| ID hợp lệ nhưng thuộc người khác | Memory có thể đọc vùng dữ liệu tương ứng nếu không có kiểm tra quyền. | Session cũng cần kiểm soát quyền độc lập. | Trả `403` hoặc `404` theo chính sách che giấu tài nguyên. |

Bảng nhấn mạnh **kết quả chắc chắn do tài liệu chính thức nêu** cho trường hợp **thiếu ID**, còn `null`/empty/blank được kiểm tra thêm ở tầng application để ổn định hành vi giữa các phiên bản và repository.

## 6. Vì sao không nên sửa lỗi bằng một ID mặc định?

Giả sử một bean `ChatClient` được dùng chung trong Spring Boot:

```java
// ANTI-PATTERN — không dùng trong hệ nhiều người dùng.
String conversationId = requestConversationId == null
        ? "default"
        : requestConversationId;
```

Nếu người A và B đều quên gửi ID, cả hai dùng `"default"`. Mọi `UserMessage`/`AssistantMessage` thuộc vùng nhớ chung có thể bị đưa vào prompt của người khác. Nguy cơ có thể xảy ra cả khi repository lưu trong RAM **và** khi dùng JDBC/Redis/MongoDB/Cassandra/Neo4j; đổi storage không giải quyết bản chất vấn đề.

Một cách “tự sửa” khác cũng gây lỗi chức năng:

```java
// SAI MỤC ĐÍCH: mỗi lần hỏi tạo ID mới nên không thể nối tiếp cuộc trò chuyện.
String conversationId = java.util.UUID.randomUUID().toString();
return chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
```

Sinh ID mới là đúng **khi người dùng bắt đầu một conversation mới**. Nhưng nếu đặt trong phương thức `ask` rồi gọi lại mỗi lượt, hệ thống sẽ không nhớ được các câu trước dù mọi request đều có ID hợp lệ.

Thiết kế đúng cần một vòng đời rõ ràng:

```mermaid
flowchart TD
    CREATE["POST /conversations: user đã đăng nhập"] --> NEW["Server sinh ID duy nhất"]
    NEW --> SAVE[("Lưu conversationId + ownerUserId + tenantId")]
    SAVE --> SEND["Trả ID cho client"]
    SEND --> NEXT["POST /conversations/{id}/messages"]
    NEXT --> AUTH{"ID tồn tại và thuộc chủ thể?"}
    AUTH -->|Không| DENY["400 / 403 / 404 phù hợp"]
    AUTH -->|Có| PROMPT["ChatClient + Advisor context với ID"]
    PROMPT --> MEMORY["ChatMemory / SessionService"]
    MEMORY --> RESP["Phản hồi cho client"]
    RESP --> NEXT
```

**Tạo ID** và **đảm bảo người dùng có quyền sử dụng ID** là hai trách nhiệm riêng. Một UUID khó đoán không thay thế authorization. Khi người dùng cần cuộc hội thoại mới, tạo mới ở một thao tác riêng, không nhầm với lỗi request thiếu ID lúc tiếp tục hội thoại.

## 7. Tạo ID, chuẩn hóa và kiểm tra ở tầng nghiệp vụ

Một ID có ý nghĩa trong ứng dụng phải có các thuộc tính:

- **Ổn định theo conversation**: mỗi lượt tiếp theo của cùng một cuộc hội thoại dùng lại đúng ID.
- **Khác nhau giữa các conversation**: không dùng khóa chung cho người dùng độc lập.
- **Có định dạng đã quy ước**: UUID là lựa chọn đơn giản; đừng để client tùy ý gửi chuỗi quá dài hoặc các sentinel như `"null"`.
- **Gắn với quyền sở hữu**: server có thể tra record `conversation_id → owner_user_id / tenant_id`.
- **Không phụ thuộc nội dung prompt**: người dùng gõ `conversationId=abc` trong câu hỏi không được xem là yêu cầu mở vùng nhớ `abc`.

### 7.1. Ví dụ bộ kiểm tra ID dạng UUID

Để hạn chế các sai khác giữa phiên bản hoặc repository, có thể áp dụng một validator trước khi gọi Spring AI:

```java
import java.util.UUID;

public final class ConversationIds {

    private ConversationIds() {
    }

    public static String newId() {
        return UUID.randomUUID().toString();
    }

    public static String requireCanonicalUuid(String rawId) {
        if (rawId == null || rawId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        if (!rawId.equals(rawId.strip())) {
            throw new IllegalArgumentException(
                    "conversationId must not contain surrounding spaces");
        }
        try {
            UUID parsed = UUID.fromString(rawId);
            String canonical = parsed.toString();
            if (!canonical.equals(rawId)) {
                throw new IllegalArgumentException(
                        "conversationId must be a canonical UUID");
            }
            return canonical;
        }
        catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "conversationId must be a canonical UUID", ex);
        }
    }
}
```

Ứng dụng không bắt buộc dùng UUID; đây là **một quy ước chủ động**, không phải yêu cầu cứng của Spring AI. Nếu hệ thống dùng ULID hoặc chuỗi do server cấp, thay validator bằng quy tắc tương ứng. Điều quan trọng là ID **không tự biến thành `"default"`**, **không rỗng**, **không bị sửa âm thầm** và luôn được kiểm tra quyền sở hữu.

Thử một số trường hợp:

```java
String id = ConversationIds.newId();
System.out.println(ConversationIds.requireCanonicalUuid(id));

// Mỗi trường hợp sau phải bị từ chối bởi validator của ứng dụng:
// ConversationIds.requireCanonicalUuid(null);
// ConversationIds.requireCanonicalUuid("");
// ConversationIds.requireCanonicalUuid("   ");
// ConversationIds.requireCanonicalUuid("null");
// ConversationIds.requireCanonicalUuid(" " + id);
```

### 7.2. Tạo mới và tiếp tục là hai API khác nhau

Một thiết kế REST minh họa:

```http
POST /api/conversations
Authorization: Bearer <access-token>

{} 
```

Server xác thực người dùng, sinh ID và lưu quyền sở hữu. Sau đó client gọi:

```http
POST /api/conversations/550e8400-e29b-41d4-a716-446655440000/messages
Authorization: Bearer <access-token>
Content-Type: application/json

{"message": "Mình đang học Java 21."}
```

Hai endpoint là **thiết kế ví dụ của ứng dụng**, không phải API HTTP Spring AI tự động sinh ra. Khi tiếp tục hội thoại, ID trong đường dẫn phải vượt qua kiểm tra định dạng và **authorization**; không tự sinh ID mới để che đi một request sai.

## 8. Service Java kiểm tra trước rồi mới gọi ChatClient

Ví dụ sau cố tình tách **kiểm tra định dạng** và **kiểm tra chủ sở hữu**. Nó dùng `ChatMemory`/`MessageChatMemoryAdvisor` của API cũ để minh họa điểm truyền ID.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public ConversationChatService(ChatClient chatClient,
                                   ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String ask(String authenticatedUserId,
                      String rawConversationId,
                      String question) {
        String id = ConversationIds.requireCanonicalUuid(rawConversationId);

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question cannot be blank");
        }

        // Điều kiện bắt buộc: truy vấn quyền ở tầng nghiệp vụ.
        access.requireOwner(authenticatedUserId, id);

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }

    public interface ConversationAccess {
        // Throw exception nếu ID không tồn tại hoặc user không có quyền.
        void requireOwner(String authenticatedUserId, String conversationId);
    }
}
```

`ConversationAccess` là một **hợp đồng ứng dụng minh họa**, không phải API có sẵn của Spring AI. Cần triển khai nó bằng bảng conversation và thông tin nhận diện đã được xác thực (ví dụ Spring Security). Không lấy `authenticatedUserId` trực tiếp từ request body rồi tin rằng đó là người đang đăng nhập.

Thứ tự xử lý mong muốn:

1. Validate ID `null`/blank/format.
2. Xác thực người gọi và quyền đối với conversation.
3. Validate nội dung question.
4. Đưa ID vào Advisor context để memory chỉ đọc đúng cuộc hội thoại đã được cho phép.
5. Khi cần, ghi status/requestId vào kho lịch sử nghiệp vụ độc lập.

Nếu mã không hợp lệ, tầng HTTP nên trả **400 Bad Request**. Nếu chưa đăng nhập, thường trả **401 Unauthorized**; nếu đã đăng nhập nhưng không được phép, dùng **403 Forbidden** hoặc **404 Not Found** theo chính sách tránh tiết lộ sự tồn tại của conversation. Đừng trả nguyên stack trace của Spring AI ra API công khai.

## 9. Mối quan hệ với `defaultAdvisors` và bean dùng chung

Một cấu hình Spring Boot thông dụng:

```java
@Bean
ChatMemory chatMemory() {
    return MessageWindowChatMemory.builder()
            .maxMessages(12)
            .build();
}

@Bean
ChatClient chatClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
```

Đoạn này cần các import `@Bean`, `ChatMemory`, `MessageWindowChatMemory`, `ChatClient`, `ChatModel` và `MessageChatMemoryAdvisor` phù hợp. Advisor được đăng ký **một lần** cho bean `ChatClient`, nhưng conversation ID phải được truyền **mỗi request** từ service đã xác thực.

Điều **không làm**:

```java
// SAI: áp ID chung cho bean dùng chung giữa mọi request.
ChatClient unsafe = ChatClient.builder(model)
        .defaultAdvisors(a -> a
                .advisors(MessageChatMemoryAdvisor.builder(memory).build())
                .param(ChatMemory.CONVERSATION_ID, "default"))
        .build();
```

Khi một ID được đặt ở `defaultAdvisors` và request không ghi đè, mọi lời gọi có thể lấy cùng ID. Cơ chế yêu cầu conversation ID tường minh của Spring AI **không bảo vệ bạn trước việc ứng dụng tự cung cấp một ID cố định**. Chỉ cung cấp `conversationId` ở default khi đó là một client chuyên biệt cho **một** conversation được kiểm soát chặt; phần lớn REST service nhiều người dùng không nên làm vậy.

## 10. Session Memory 2.1: cùng khóa nhưng lỗi thiếu ID khác

Trong Spring AI **2.1.0**, Session Memory dùng `SessionService`, `SessionRepository` và hai Advisor do `SessionAdvisors` tạo. Mỗi request phải có **session ID** trong Advisor context. Khi thiếu khóa `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY`, tài liệu mô tả **`IllegalStateException`**; một session mặc định dùng chung sẽ lẫn lịch sử của nhiều người dùng.

`SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` có giá trị **`"chat_memory_conversation_id"`**, bằng `MemoryAdvisor.CONVERSATION_ID`. Trong 2.1, `MemoryAdvisor.CONVERSATION_ID` cũng có cùng giá trị với khóa `ChatMemory.CONVERSATION_ID` cũ để hỗ trợ chuyển đổi. Nhưng **loại ngoại lệ khi thiếu** và **cơ chế lưu message** khác nhau.

### 10.1. Đăng ký Session Advisors

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();
```

`sessionService` phải được cấu hình đúng theo Session Memory 2.1, chẳng hạn với JDBC session starter; các đoạn trên là cấu hình minh họa trong một class có các bean `ChatModel` và `SessionService`, không phải ví dụ khởi chạy độc lập.

### 10.2. Truyền ID ở mỗi lượt

```java
String sessionId = java.util.UUID.randomUUID().toString();

String first = client.prompt()
        .user("Mình đang học Java 21.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = client.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`SessionAdvisors.session(sessionId)` chỉ là cách **đặt session ID vào context**. Nó không tạo session tự động ở thời điểm bạn gọi helper; việc tìm hoặc tạo session được thực hiện bởi Advisor/`SessionService` khi request đi qua pipeline.

Tình huống cố ý bỏ mã:

```java
// Sai trong client đã đăng ký SessionAdvisors:
client.prompt()
        .user("Xin chào")
        .call()
        .content();
// Thiếu session ID -> IllegalStateException theo tài liệu Session 2.1.
```

Đối với `""`/`"   "`, đừng viết code phụ thuộc vào **loại exception phát ra từ chi tiết triển khai Session Memory**. Hãy validate ngay từ `ConversationIds.requireCanonicalUuid` trước khi gọi `SessionAdvisors.session(...)`. Làm vậy giúp API của ứng dụng có hành vi thống nhất khi thay phiên bản hoặc repository.

### 10.3. Không nhầm ID session với tool context

Nếu dùng công cụ `conversation_search` / session recall tool, dữ liệu trong **Advisor context** không tự chuyển sang **ToolContext**. Tài liệu Session Memory cho phép truyền session ID riêng vào tool context, hoặc cấu hình `sessionIdInToolContext(true)` khi thực sự muốn. Với yêu cầu bảo mật cao, chỉ cấp ID cho tool được phép đọc và lưu ý rằng dữ liệu tool context có thể được chuyển đến tool/MCP server.

## 11. Kiểm thử hồi quy theo phiên bản

Một suite kiểm thử cần dựa trên **đúng phiên bản Spring AI và Advisor đã đăng ký**. Không chỉ kiểm tra câu trả lời model; test phải quan sát loại exception, memory state và việc phân tách các cuộc hội thoại.

### 11.1. Ma trận test tối thiểu

| Test | Cấu hình đầu vào | Kỳ vọng ở application đã validate |
| --- | --- | --- |
| A | Không có conversation ID trong request tiếp tục hội thoại | HTTP 400 hoặc lỗi input được xử lý; **không gọi model**. |
| B | `null` | Bị từ chối trước Advisor. |
| C | `""` | Bị từ chối trước Advisor. |
| D | `"   "` | Bị từ chối trước Advisor. |
| E | `"null"` | Bị từ chối nếu quy ước là UUID. |
| F | ID dài/sai định dạng | Bị từ chối; không truy vấn memory. |
| G | ID đúng định dạng nhưng thuộc user khác | 403/404 theo chính sách; không nạp memory của người khác. |
| H | Hai lượt đúng ID | Lượt hai có thể nạp memory lượt một. |
| I | Hai ID khác nhau trên cùng `ChatClient` | Hai vùng nhớ độc lập. |
| J | Hai user cùng quên ID | Không rơi về `"default"`, không trộn dữ liệu. |
| K | Advisor Chat Memory 2.0+ thiếu ID nhưng bỏ validation ứng dụng | `IllegalArgumentException` từ built-in Advisor. |
| L | Session Advisor 2.1 thiếu ID nhưng bỏ validation ứng dụng | `IllegalStateException` theo tài liệu Session. |

Khi thử K và L, dùng một `ChatModel` giả để đảm bảo request sai bị chặn **trước khi gọi model**; không cần API key thật. Thực tế tùy thiết lập Advisor chain, một lỗi có thể xảy ra ở bước xây dựng request, ở Advisor hay sâu hơn trong repository, vì vậy không nên hard-code assertion vào thông điệp exception không ổn định giữa các bản.

### 11.2. Kiểm thử validator không cần Spring AI

Với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ConversationIdsTest {

    @Test
    void rejectsMissingAndBlankIds() {
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(null));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(""));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid("   "));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid("null"));
    }

    @Test
    void acceptsCanonicalUuid() {
        String id = ConversationIds.newId();
        assertEquals(id, ConversationIds.requireCanonicalUuid(id));
    }

    @Test
    void rejectsIdWithLeadingWhitespace() {
        String id = ConversationIds.newId();
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(" " + id));
    }
}
```

Đây là test của **quy tắc đầu vào do ứng dụng tự chọn**, không phải test xác nhận một runtime Spring AI cụ thể. Kiểm thử riêng integration phải dùng đúng dependency/Advisor và repository được cấu hình trong sản phẩm.

### 11.3. Test hai người dùng và giới hạn cửa sổ

Tạo hai conversation A và B, cho A nói “Java 17” và B nói “Java 21” với **hai ID riêng**, sau đó quan sát:

```java
List<Message> a = chatMemory.get(conversationA);
List<Message> b = chatMemory.get(conversationB);
```

Đối với `MessageWindowChatMemory`, hai danh sách phải chỉ chứa message của đúng ID; sau `clear(conversationA)`, B không bị ảnh hưởng. Với hai HTTP request dùng cùng một ID nhưng chủ sở hữu khác nhau, **authorization phải chặn trước** khi Advisor truy vấn memory.

**Chú ý:** `MessageWindowChatMemory` giới hạn **số message**, không phải tổng token. ID hợp lệ không ngăn việc cắt các lượt cũ hoặc thay `SystemMessage` trong memory. Kiểm thử ID phải độc lập với kiểm thử retention.

## 12. Tương tác với Vector Store và những giới hạn khác

### 12.1. VectorStoreChatMemoryAdvisor cũng cần ID

`VectorStoreChatMemoryAdvisor` truy hồi thông điệp liên quan theo embedding và sử dụng conversation ID để gắn/lọc ngữ cảnh. Trên các bản Spring AI đã sửa, ID vẫn **bắt buộc** như với các built-in memory advisor khác. Tuy nhiên, vì repository/vector index không nhất thiết dùng cùng hàm `Assert.hasText` của `MessageWindowChatMemory`, **không suy ra mọi chuỗi rỗng đều ném chính xác cùng exception tại cùng dòng code**.

Ứng dụng cần:

- Cung cấp một ID được xác thực, ổn định theo conversation.
- Lọc dữ liệu truy hồi theo chủ sở hữu/tenant, không chỉ dựa vào độ tương đồng.
- Quản lý dữ kiện cũ/lỗi thời và thực hiện xóa theo chính sách.
- Không coi tài liệu truy hồi là system instruction có đặc quyền.

### 12.2. Thiếu ID không phải cách để bắt đầu hội thoại mới

Trong nhiều giao diện chat, thao tác “New chat” tạo một conversation mới. Về kỹ thuật, hãy để server tạo một ID mới **trước** khi gửi prompt. Đừng để `ChatClient` tự suy diễn một ID dựa trên nội dung câu hỏi; cũng đừng dùng `null` để nói “đây là lần đầu”.

### 12.3. ID hợp lệ vẫn không bảo đảm đúng toàn bộ hệ thống

Ngay cả khi ID được truyền đúng, ứng dụng vẫn cần cân nhắc:

- Memory hiện được lưu trong RAM hay repository bền vững?
- `maxMessages` có loại dữ liệu quan trọng khỏi cửa sổ không?
- Hệ thống có hai request đồng thời cùng ID dẫn đến xen kẽ/mất cập nhật không?
- Có lưu bản ghi lịch sử nghiệp vụ đầy đủ, phân biệt thành công/thất bại và retry không?
- Có rò thông tin từ log, trace, Vector Store hoặc tool context không?
- Trong Session Memory, đang dùng active view nào và có compaction không?

Không nên quy mọi trường hợp “model quên chuyện cũ” cho thiếu `conversationId`. Đó chỉ là **một** trong nhiều nguyên nhân cần chẩn đoán.

## 13. Checklist nâng cấp và vận hành

Khi nâng cấp từ một bản Spring AI cũ có default conversation ID, hãy thực hiện theo thứ tự:

1. **Xác định phiên bản chính xác** của từng artifact Spring AI, đặc biệt nếu dự án dùng BOM hoặc module tự ghép.
2. **Đọc security advisory**: nếu nằm trong các bản có lỗ hổng, ưu tiên nâng lên bản đã sửa hoặc mới hơn được hỗ trợ.
3. **Tìm tất cả nơi gọi `ChatClient.prompt()` có Memory Advisor**, gồm `call()`, `stream()`, tool workflows và job không có HTTP request.
4. **Đưa ID tường minh vào Advisor context từng request**. Không dùng chung `"default"`, không thêm một literal để chữa lỗi.
5. **Tách luồng create conversation và continue conversation**; sinh ID một lần rồi duy trì qua nhiều lượt.
6. **Validate ID và authorization sớm**; dùng error handling nhất quán cho API.
7. **Kiểm thử memory tách biệt theo user/tenant**, với cả ID không hợp lệ và ID hợp lệ nhưng không thuộc chủ sở hữu.
8. **Rà soát kho memory cũ có khóa `"default"`** và kế hoạch xóa/khắc phục theo chính sách dữ liệu.
9. Nếu chuyển sang **Session Memory 2.1**, **chuyển cấu hình Advisor và repository theo tài liệu**, không giả định dữ liệu `ChatMemoryRepository` tự được di chuyển.
10. Theo dõi lỗi xác thực ID, số cuộc hội thoại mới, số lượt bị từ chối, lượng token/context và hành vi lúc có request đồng thời.

## 14. Bài tập củng cố

### Bài tập 1 — Phân biệt bốn trường hợp

Đối với `null`, `""`, `"   "` và một ID UUID hợp lệ, hãy xác định tầng **controller/service**, **Memory Advisor** và **MessageWindowChatMemory** có thể phát hiện điều kiện nào. Giải thích vì sao exception có thể phát sinh ở tầng khác nhau.

**Tiêu chí đạt:** không gộp “absent/null” với “blank” khi mô tả chi tiết implementation; vẫn chọn một validator chung ở tầng ứng dụng.

### Bài tập 2 — Sửa code phụ thuộc default

Cho một ứng dụng dùng `MessageChatMemoryAdvisor` nhưng `.call()` không truyền `ChatMemory.CONVERSATION_ID`. Hãy bổ sung luồng tạo conversation ở server, lưu ID cho client và truyền lại ID ở cả hai lượt.

**Tiêu chí đạt:** không đặt ID mặc định ở bean dùng chung.

### Bài tập 3 — Phân tích thay đổi phiên bản

Đối chiếu các bản **1.0.6, 1.0.7, 1.1.5, 1.1.6, 2.0.0-M6, 2.1.0**. Chỉ ra những bản nằm trong cảnh báo bảo mật, bản sửa tương ứng và loại exception khi thiếu ID ở Chat Memory/Session Memory.

**Tiêu chí đạt:** dựa vào advisory và upgrade notes, không suy luận từ số major version.

### Bài tập 4 — Hai người dùng, cùng một khóa do lỗi

Mô phỏng A và B cùng gọi API thiếu ID. Mô tả dữ liệu có thể bị chia sẻ trên bản có implicit default và hành vi fail-fast trên bản đã sửa. Sau đó mô phỏng trường hợp **ứng dụng tự đặt `"default"`** và giải thích vì sao vẫn nguy hiểm kể cả với thư viện mới.

**Tiêu chí đạt:** phân biệt lỗi từ thư viện cũ với lỗi do ứng dụng tạo ra sau nâng cấp.

### Bài tập 5 — Tích hợp SessionAdvisors

Với một `SessionService` hợp lệ trong Spring AI 2.1, so sánh request thiếu `SessionAdvisors.session(id)` với request có ID mới và request dùng lại cùng ID. Quan sát session được tạo và active view được nạp khi cần.

**Tiêu chí đạt:** nêu đúng **`IllegalStateException` khi thiếu session ID**, và hiểu ID hợp lệ của session chưa tồn tại có thể dẫn tới tạo session.

### Bài tập 6 — Thiết kế API an toàn

Viết bảng các response mong đợi cho: request thiếu ID, ID sai định dạng, ID của người khác, ID đã bị xóa, ID của conversation còn tồn tại và đã xác thực. Đề xuất cách log metadata mà không lộ nội dung người dùng.

**Tiêu chí đạt:** có validate đầu vào, authentication, authorization và không đưa raw exception/stack trace ra ngoài.

## 15. Ghi nhớ trọng tâm

- **Các bản Spring AI cũ từng có default ID chung**; theo cảnh báo chính thức, dải ảnh hưởng là **1.0.0–1.0.6** và **1.1.0–1.1.5**, đã có bản sửa tương ứng **1.0.7** và **1.1.6**.
- Trên **Chat Memory Advisor đã sửa**, **thiếu/`null`** conversation ID dẫn tới **`IllegalArgumentException`**. Các API `ChatMemory.DEFAULT_CONVERSATION_ID` và `Builder.conversationId(...)` cũ đã bị loại.
- **`""` và `"   "` khác với absent/null về mặt kiểm tra tầng Advisor**; `MessageWindowChatMemory` có `Assert.hasText` nên từ chối các giá trị đó. Ứng dụng phải validate trước thay vì phụ thuộc lỗi từ một implementation cụ thể.
- Với **SessionAdvisors trên Spring AI 2.1**, thiếu session ID gây **`IllegalStateException`**, dù khóa trong context có cùng giá trị `"chat_memory_conversation_id"`.
- **Tạo ID ở lần bắt đầu**, **dùng lại ở những lần tiếp theo**, **kiểm tra quyền chủ sở hữu** và **truyền vào Advisor context mỗi request**.
- **Không dùng một ID chung để sửa lỗi thiếu mã**. Một ID cố định do ứng dụng tự tạo vẫn có nguy cơ rò ngữ cảnh, dù chạy bản Spring AI đã vá.
- Repository, cửa sổ memory và Vector Store phải được vận hành với chính sách phân quyền, retention, chi phí token và tính nhất quán riêng.

### Tài liệu tham khảo chính thức

- [Spring Security Advisory — CVE-2026-41712](https://spring.io/security/cve-2026-41712/): dải phiên bản bị ảnh hưởng, rủi ro dùng default conversation ID và bản vá 1.0.7/1.1.6.
- [Spring AI 1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html): bỏ implicit default, thay đổi builder và `getConversationId`.
- [Spring AI 1.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.1/upgrade-notes.html): thay đổi ID bắt buộc từ 1.1.6.
- [Spring AI 2.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): thay đổi từ 2.0.0-M6 và cách đặt `ChatMemory.CONVERSATION_ID`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): API `ChatMemory` và yêu cầu truyền ID cho Memory Advisor.
- [Spring AI source — MessageWindowChatMemory](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): kiểm tra `Assert.hasText` trong `add`, `get` và `clear`.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, khóa context và `IllegalStateException` khi thiếu session ID.
- [Spring AI 2.1 — Upgrading](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): deprecated Chat Memory và khóa `MemoryAdvisor.CONVERSATION_ID`.
