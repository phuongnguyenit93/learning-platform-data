# Bắt đầu hội thoại mới, tiếp tục hội thoại cũ và đặt lại bộ nhớ

Trong một ứng dụng chatbot, ba thao tác **“Chat mới”**, **“Tiếp tục cuộc trò chuyện”** và **“Xóa bộ nhớ”** có vẻ là chức năng giao diện. Nhưng với Spring AI, chúng quyết định **định danh nào sẽ được dùng để đọc, thêm hoặc xóa thông điệp** trong `ChatMemory` và `ChatMemoryRepository`. Chọn sai định danh có thể khiến trợ lý quên ngữ cảnh, trộn lịch sử hai cuộc hội thoại hoặc làm lộ thông tin người dùng khác.

Bài học thuộc chương **Định danh hội thoại** của module **SPRING_AI_MEMORY_ADVISORS**. Ta sẽ quản lý vòng đời `conversationId`, truyền ID qua `MessageChatMemoryAdvisor` gắn với `ChatClient`, thực hiện `ChatMemory.clear` khi đặt lại bộ nhớ, so sánh cách làm với `Session Memory` của Spring AI 2.1, và mở rộng sang bộ nhớ ngữ nghĩa (`VectorStore`), quyền riêng tư, chi phí và tính nhất quán.

**Sau bài này, bạn có thể:**

- Tạo một định danh hội thoại mới an toàn và duy nhất cho mỗi cuộc hội thoại.
- Tiếp tục đúng lịch sử bằng cách sử dụng lại ID đã được server xác thực quyền sở hữu.
- Phân biệt **tạo hội thoại mới**, **xóa bộ nhớ của ID cũ**, **xóa lịch sử nghiệp vụ** và **xóa dữ liệu dài hạn**.
- Tránh các lỗi về nhiều tab, nhiều thiết bị, request song song, retry và bộ nhớ phục hồi ngoài ý muốn.
- Biết sự khác nhau giữa `ChatMemory.clear(id)` và `SessionService.delete(id)` khi nâng lên Spring AI 2.1.

> **Phạm vi phiên bản:** ví dụ chính sử dụng `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` trong các dự án Spring AI 1.x/2.0 hoặc 2.1 vẫn còn dùng API cũ. Từ **Spring AI 2.1.0**, nhóm API Chat Memory đã **deprecated**, dự kiến loại bỏ trong 3.0.0; tài liệu Spring AI khuyến nghị **Session Memory** cho dự án mới. Phần cuối trình bày cả cách tạo, tìm lại và xóa session theo API thay thế.

## 1. Conversation ID là gì và không phải là gì?

Trong `ChatMemory`, mỗi thao tác được khóa theo một chuỗi `conversationId`:

| Lời gọi | Ý nghĩa |
| --- | --- |
| `memory.add(id, message)` | Thêm một thông điệp vào bộ nhớ của `id`. |
| `memory.add(id, messages)` | Thêm danh sách message vào bộ nhớ của `id`. |
| `memory.get(id)` | Lấy những thông điệp **hiện còn** trong bộ nhớ của `id`. |
| `memory.clear(id)` | Xóa bộ nhớ gắn với `id` trong repository tương ứng. |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Cho memory Advisor biết phải dùng `id` nào ở request hiện tại. |

`conversationId` là **khóa phân vùng ngữ cảnh**, không phải câu lệnh ngôn ngữ tự nhiên cho LLM. Câu “đây là cuộc trò chuyện 123” do người dùng gõ trong `UserMessage` **không** thay thế được việc truyền ID qua Advisor context.

`conversationId` cũng **không phải bằng chứng xác thực**: biết một ID không có nghĩa là được quyền đọc lịch sử của nó. Việc xác thực và kiểm tra chủ sở hữu phải xảy ra **trước** khi gọi ChatClient hay ChatMemory.

### Phân biệt bốn định danh thường gặp

| Định danh | Nó xác định cái gì? | Có thể dùng lại như `conversationId`? |
| --- | --- | --- |
| `userId` / principal | Danh tính một tài khoản đã đăng nhập. | **Không nên** dùng đơn độc nếu người dùng có nhiều hội thoại. |
| `tenantId` | Phạm vi tổ chức/khách hàng trong ứng dụng nhiều tenant. | Không. Cần xác định cả user và hội thoại. |
| `httpSessionId` | Một phiên đăng nhập/web session. | Chỉ khi nghiệp vụ thật sự muốn một cuộc hội thoại cho mỗi HTTP session; thường không phù hợp cho nhiều tab/thiết bị. |
| `conversationId` | Một luồng trao đổi liên tục và kho nhớ của nó. | Đây là khóa trực tiếp cho Chat Memory. |

Ví dụ một người dùng có hai chủ đề:

```text
tenant-A / user-42
 ├─ conversation-7   → học MessageChatMemoryAdvisor
 └─ conversation-8   → hỏi về Vector Store

tenant-A / user-99
 └─ conversation-9   → chủ đề riêng của người khác
```

Nếu cố tình dùng cùng `conversationId = user-42` cho hai chủ đề, hai chuỗi thông điệp bị trộn chung dù đều thuộc một người. Nếu dùng một hằng như `"default"` cho mọi người dùng, nguy cơ rò rỉ nghiêm trọng hơn.

### Quy tắc chọn ID

Ưu tiên tạo ID **ở backend** bằng giá trị khó đoán, ví dụ `UUID.randomUUID().toString()`, và lưu bản ghi ánh xạ `(tenantId, userId, conversationId)` trong database nghiệp vụ. UUID giúp giảm nguy cơ đụng ID nhưng **không tự bảo vệ dữ liệu**: ứng dụng vẫn phải kiểm tra quyền trước mọi thao tác.

Một số schema lưu trữ có giới hạn độ dài ID (chẳng hạn bảng `SPRING_AI_CHAT_MEMORY` của JDBC thường dùng `VARCHAR(36)`). Nếu muốn dùng chuỗi ghép dài `tenant:user:conversation`, phải rà soát schema, index và giới hạn độ dài tương ứng. Thường dễ hơn khi dùng UUID ngắn gọn làm ID bộ nhớ và giữ tenant/owner ở bảng quyền truy cập riêng.

## 2. Ba hành động, ba ngữ nghĩa khác nhau

| Hành động từ giao diện | Hành vi cấp định danh | Hành vi cấp bộ nhớ |
| --- | --- | --- |
| **Chat mới** | Server tạo `conversationId` **mới**; liên kết với người dùng hiện tại. | Kho memory của ID mới bắt đầu rỗng. **Không xóa** dữ liệu của ID cũ. |
| **Tiếp tục chat cũ** | Chọn lại **đúng ID cũ** sau khi kiểm tra quyền và trạng thái. | Advisor gọi `get(id)` và bổ sung lịch sử còn trong cửa sổ. |
| **Đặt lại memory cùng ID** | Giữ `id` và gọi `clear(id)`. | Bộ nhớ của ID đó bị xóa trong ChatMemoryRepository; các request kế tiếp cùng ID có thể xây lịch sử mới. |
| **Bắt đầu lại hoàn toàn và khóa ID cũ** | Đóng/vô hiệu hóa ID cũ; tạo ID khác. | Có thể `clear(oldId)` theo chính sách; request đến ID cũ bị từ chối, tránh sinh lại history. |
| **Xóa dữ liệu theo yêu cầu quyền riêng tư** | Xác định toàn bộ các bản ghi/dịch vụ liên quan đến user và hội thoại. | Xóa ở các kho phải xóa: chat memory, lịch sử đầy đủ, embedding, cache, dữ liệu sao lưu theo chính sách. |

**Mấu chốt:** **Chat mới ≠ xóa chat cũ**, còn **`ChatMemory.clear` ≠ xóa toàn bộ dữ liệu đã phát sinh từ cuộc trò chuyện**. Một hệ thống có thể dùng ID mới nhưng vẫn cho phép tiếp tục ID cũ từ danh sách hội thoại, hoặc xóa memory cũ mà bản ghi nghiệp vụ/audit vẫn còn.

Ví dụ trạng thái khi người dùng bấm “Chat mới”:

```text
Trước:
  activeConversationId = C1
  memory[C1] = [U1, A1, U2, A2]

Sau:
  activeConversationId = C2   (mới tạo)
  memory[C2] = []
  memory[C1] = [U1, A1, U2, A2]   (không tự biến mất)
```

Và khi người dùng chọn lại C1, họ có thể tiếp tục đúng lịch sử còn lưu ở đó. Nếu sản phẩm không cho phép quay lại C1, backend phải có chính sách đóng/xóa rõ ràng, không chỉ ẩn tab trên frontend.

## 3. Vòng đời hội thoại từ backend đến ChatClient

Một luồng có kiểm soát gồm **tạo ID → lưu chủ sở hữu → kiểm tra quyền → gọi ChatClient → lưu memory → tiếp tục hoặc đặt lại**.

```mermaid
flowchart TD
    S["Người dùng đã xác thực"] --> N{"Thao tác"}
    N -- "Chat mới" --> C["Tạo UUID mới ở backend"]
    C --> O["Lưu owner/tenant và trạng thái ACTIVE"]
    O --> K["Trả conversationId cho client"]
    N -- "Tiếp tục" --> Q["Nhận conversationId đã chọn"]
    K --> Q
    Q --> A["Kiểm tra quyền và trạng thái của conversation"]
    A --> M["ChatClient + MessageChatMemoryAdvisor"]
    M --> R[("ChatMemoryRepository[id]")]
    R --> M
    N -- "Đặt lại" --> D["Kiểm tra quyền + ngăn request đang ghi"]
    D --> E{"Chiến lược reset"}
    E -- "Giữ ID" --> F["memory.clear(id)"]
    E -- "Không dùng ID cũ nữa" --> X["Đóng ID cũ, tạo ID mới"]
    F --> Q
    X --> K
```

Đây là **sơ đồ kiến trúc đề xuất**, không phải workflow được Spring AI tự sinh ra khi thêm dependency. Spring AI quản lý message memory; **ứng dụng** phải tự xây conversation registry, danh sách chat, trạng thái và phân quyền.

### Một bảng ánh xạ conversation ở tầng nghiệp vụ

Có thể tổ chức bảng metadata (minh họa SQL, không phải schema Spring AI có sẵn):

```sql
CREATE TABLE app_conversations (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL,
    owner_user_id   VARCHAR(64) NOT NULL,
    status          VARCHAR(12) NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    closed_at       TIMESTAMP NULL,
    CHECK (status IN ('ACTIVE', 'CLOSED', 'DELETED'))
);

CREATE INDEX app_conversations_owner_idx
    ON app_conversations (tenant_id, owner_user_id, updated_at);
```

Bảng trên quản lý **danh tính và vòng đời**, trong khi `ChatMemoryRepository` tiếp tục lưu các message theo `conversationId`. Phương án này giúp thiết kế chính sách khác nhau cho việc hiển thị danh sách, phân quyền, archive và xóa bộ nhớ. Nếu sử dụng NoSQL, nguyên tắc owner/status vẫn tương tự, chỉ khác cách biểu diễn dữ liệu.

## 4. Cấu hình ChatMemory và MessageChatMemoryAdvisor

Đối với ví dụ `ChatMemory`, ta tạo một bean dùng chung để các request có cùng ID gặp cùng repository. Không tạo một `InMemoryChatMemoryRepository` mới trong mỗi method xử lý HTTP request, vì như vậy dữ liệu sẽ mất ở request kế tiếp.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient conversationClient(ChatClient.Builder builder,
                                  ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Giả sử ứng dụng đã có dependency Spring AI phù hợp và đã cấu hình bean `ChatMemoryRepository`. Ví dụ local có thể dùng `InMemoryChatMemoryRepository`; staging/production thường cần JDBC, MongoDB hoặc backend lưu bền đã được chọn, kèm các yêu cầu backup, retention, ACL và schema tương ứng.

**Quan trọng:** `MessageWindowChatMemory.maxMessages(12)` giữ tối đa khoảng 12 **đối tượng Message** theo chính sách cửa sổ, không phải 12 lượt hay 12 token. Nếu một conversation có 100 lượt, `ChatMemory.get(id)` thường **không** trả lại 100 lượt đó. Việc tiếp tục chat cũ chỉ có thể dựa vào những message mà memory còn giữ, trừ khi ứng dụng có kho history/tóm tắt bổ sung.

## 5. Bắt đầu hội thoại mới: cấp ID, không lấy từ user input

Trường hợp người dùng bấm “New conversation”, backend nên tạo ID trước rồi gắn vào một bản ghi thuộc đúng user/tenant. Chỉ sau khi bản ghi đã tồn tại mới chấp nhận lưu chat vào ID đó.

Ví dụ Java minh họa cách làm ở tầng dịch vụ:

```java
import java.util.UUID;

// ConversationRegistry là interface CỦA ỨNG DỤNG; Spring AI không cung cấp sẵn.
public interface ConversationRegistry {
    void create(String tenantId, String ownerId, String conversationId);
    void requireActiveOwned(String tenantId, String ownerId,
                            String conversationId);
    void close(String tenantId, String ownerId, String conversationId);
}

public final class ConversationLifecycleService {
    private final ConversationRegistry registry;

    public ConversationLifecycleService(ConversationRegistry registry) {
        this.registry = registry;
    }

    public String startNew(String tenantId, String ownerId) {
        String conversationId = UUID.randomUUID().toString();
        registry.create(tenantId, ownerId, conversationId);
        return conversationId;
    }
}
```

**Ghi chú code:** đây là phác thảo hai type; khi đưa vào dự án Java cần đặt chúng trong các tệp `.java` riêng hoặc điều chỉnh phạm vi truy cập cho đúng quy tắc Java. `ConversationRegistry` là abstraction do ứng dụng tự viết, có thể dùng Spring Data JDBC/JPA/NoSQL để triển khai; `ChatMemoryRepository` không tự quản lý chủ sở hữu.

### Tại sao không nhận ID tùy ý từ frontend cho chat mới?

Nếu controller dùng nguyên `request.getConversationId()` để tạo chat mới mà không kiểm tra, người dùng có thể cố tình chọn ID thuộc người khác hoặc chọn một ID đã đóng. Ngay cả khi ID được tạo ở client bằng UUID, server vẫn cần kiểm tra uniqueness, quyền và trạng thái.

Một quy trình gọn:

1. Xác thực user và tenant ở middleware/security layer.
2. Tạo ID trên server và ghi mapping ownership vào registry.
3. Trả ID cho client để dùng ở các lượt sau.
4. Mỗi lần gửi câu hỏi, client gửi ID **như một khóa tra cứu**, không phải chứng minh quyền.
5. Backend kiểm tra quyền với registry rồi mới dùng ID để truy xuất memory.

Không gắn cùng một conversation ID cho mọi browser tab nếu sản phẩm muốn mỗi tab là một cuộc hội thoại độc lập. Ngược lại, nếu chủ động cho nhiều tab cùng xem một hội thoại, phải thiết kế đồng bộ và thứ tự cập nhật.

## 6. Gửi lượt đầu và tiếp tục hội thoại bằng cùng conversationId

Khi có `ChatClient` đăng ký `MessageChatMemoryAdvisor`, cách tương tác đơn giản là truyền `conversationId` qua Advisor context **cho mọi lời gọi**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class ConversationChatService {

    private final ChatClient client;
    private final ConversationRegistry registry;

    public ConversationChatService(ChatClient client,
                                   ConversationRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public String ask(String tenantId, String ownerId,
                      String requestedConversationId, String userText) {

        // Đọc/kiểm tra metadata nghiệp vụ trước khi memory Advisor được chạy.
        registry.requireActiveOwned(
                tenantId, ownerId, requestedConversationId);

        return client.prompt()
                .user(userText)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        requestedConversationId))
                .call()
                .content();
    }
}
```

Giả định `client` dùng bean `MessageChatMemoryAdvisor` ở phần trước. Luồng của Advisor thường là:

- Lấy ID từ context.
- `chatMemory.get(id)` để đưa lịch sử còn hoạt động vào prompt.
- Gọi model theo request hiện tại.
- Lưu message người dùng và phản hồi trợ lý mới theo cơ chế của Advisor.

**Không gọi `chatMemory.add(id, new UserMessage(userText))` thêm một lần trong controller** nếu Advisor đã phụ trách chính lượt đó, vì có thể sinh message trùng. Nếu tự sử dụng `ChatModel` trực tiếp thay vì `ChatClient` Advisor, ứng dụng mới cần điều khiển thao tác `add/get` thủ công.

### Ví dụ hai lượt

```java
String id = lifecycleService.startNew("tenant-A", "user-42");

// Lượt 1: memory mới chưa có lịch sử.
String a1 = chatService.ask(
        "tenant-A", "user-42", id,
        "Tôi đang học Spring AI ChatMemory.");

// Lượt 2: cùng ID => lấy lại lịch sử của lượt 1.
String a2 = chatService.ask(
        "tenant-A", "user-42", id,
        "Cho ví dụ Java cho chủ đề vừa nói.");
```

Nếu tạo một `id2 = lifecycleService.startNew(...)` rồi hỏi tương tự, đó là **conversation khác**, không mặc nhiên biết “chủ đề vừa nói”. Nếu muốn dùng bộ nhớ dài hạn xuyên conversation, cần cơ chế truy xuất dữ kiện có kiểm soát (ví dụ Vector Store) thay vì cố tình dùng chung một ID.

### Có cần cấp ID mỗi request không?

**Không** đối với cùng một conversation. ID được tạo một lần lúc bắt đầu chat, sau đó **được truyền lại** ở mỗi lời gọi tiếp theo. Tuy nhiên, việc truyền lại không có nghĩa server bỏ qua bước kiểm tra owner/status: mỗi lần yêu cầu có thể đến từ token khác, thiết bị khác hoặc một client bị sửa.

Theo tài liệu Spring AI hiện hành, memory Advisor yêu cầu một conversation ID tường minh. Bỏ `ChatMemory.CONVERSATION_ID` hoặc truyền `null` sẽ làm Advisor báo lỗi. `DEFAULT_CONVERSATION_ID` và việc cố định ID trên advisor builder không còn được hỗ trợ trong các phiên bản mới.

## 7. Tiếp tục một cuộc hội thoại cũ sau restart

Khả năng “tiếp tục” phụ thuộc **nơi lưu**:

| Backend / chính sách | Sau khi ứng dụng restart | Những gì có thể còn |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Dữ liệu trong RAM bị mất. | Metadata của conversation (nếu lưu riêng) có thể còn, nhưng `get(id)` rỗng. |
| JDBC/MongoDB/Redis/Neo4j/Cassandra có persistence | Có thể đọc lại dữ liệu nếu repository kết nối đúng kho. | **Các message còn trong memory window**, không nhất thiết toàn bộ lịch sử. |
| Kho lưu có TTL hết hạn | Message có thể đã bị backend xóa. | ID vẫn tồn tại ở registry nhưng lịch sử nhớ không còn. |
| Kho history nghiệp vụ riêng | Tùy chiến lược lưu trữ/retention. | Có thể có transcript đầy đủ, cần chủ động dựng lại context cho model khi phù hợp. |
| Session Memory 2.1 với repository bền vững | Session event log có thể còn qua restart. | Có thể lấy active view và lịch sử event theo thiết kế session. |

**Có conversation ID cũ không bảo đảm LLM còn đủ ngữ cảnh.** Một UI có thể hiển thị 100 lời trao đổi từ kho history nghiệp vụ, trong khi memory Advisor chỉ có 12 message cuối. Nếu muốn chatbot hiểu các phần quan trọng của lịch sử dài, ứng dụng có thể tóm tắt, chọn đoạn liên quan hoặc dùng bộ nhớ ngữ nghĩa có truy xuất theo quyền.

Đừng tái tạo `InMemoryChatMemoryRepository` cho mỗi request và kỳ vọng request sau nhớ được; repository phải được sống đủ lâu hoặc có backend dùng chung. Khi triển khai nhiều node, một repository in-memory riêng cho mỗi node không chia sẻ history; request đi sang node khác có thể “quên” nội dung dù ID chính xác.

## 8. Đặt lại bộ nhớ với ChatMemory.clear(id)

Khi sản phẩm có hành động **“Xóa bộ nhớ cuộc hội thoại này”**, `ChatMemory` hỗ trợ:

```java
import org.springframework.ai.chat.memory.ChatMemory;

public final class ConversationMemoryResetService {

    private final ChatMemory memory;
    private final ConversationRegistry registry;

    public ConversationMemoryResetService(ChatMemory memory,
                                          ConversationRegistry registry) {
        this.memory = memory;
        this.registry = registry;
    }

    public void resetMemory(String tenantId, String ownerId,
                            String conversationId) {
        registry.requireActiveOwned(tenantId, ownerId, conversationId);
        memory.clear(conversationId);
    }
}
```

`memory.clear(conversationId)` xóa những message đang được quản lý bởi memory repository của ID đó. Sau khi thao tác hoàn tất (và không có request khác đang ghi), `memory.get(conversationId)` dự kiến rỗng. Request mới với **cùng ID** sẽ bắt đầu tạo lại memory từ lượt mới.

```text
Trước clear:
  id = C1
  memory.get(C1) → [U1, A1, U2, A2]

Sau clear:
  id = C1
  memory.get(C1) → []

Sau khi hỏi thêm U3 bằng ChatClient + memory Advisor:
  id = C1
  memory.get(C1) → [U3, A3]    (minh họa một lượt hoàn tất)
```

### Khi nào giữ ID, khi nào cấp ID mới?

- **Giữ ID rồi clear:** phù hợp nếu nghiệp vụ coi đó là **cùng một cuộc hội thoại** nhưng đã làm sạch phần ngữ cảnh model đang dùng. UI/history và metadata có thể vẫn gắn với ID cũ; phải ghi rõ với người dùng những dữ liệu còn lại.
- **Cấp ID mới:** phù hợp cho nút **“Cuộc trò chuyện mới”**, tách chủ đề và tránh đè bộ nhớ của hội thoại cũ. Mặc định **không xóa** C1.
- **Đóng ID cũ, xóa memory, tạo ID mới:** phù hợp khi người dùng chọn **“Bắt đầu lại hoàn toàn”** và sản phẩm không muốn cho request đến ID cũ ghi thêm. Cần đồng bộ cả registry và memory.
- **Xóa dữ liệu cá nhân:** phải đi xa hơn `clear`, xử lý toàn bộ các kho có bản sao liên quan.

### clear không xóa những gì?

`clear` không tự:

1. Xóa bảng metadata quản lý conversation của ứng dụng.
2. Xóa một kho **chat history đầy đủ** do ứng dụng lưu riêng.
3. Xóa dữ kiện dài hạn/embedding đã ghi vào `VectorStore` hoặc một semantic-memory pipeline.
4. Xóa HTTP session, cookie đăng nhập, file tải về, cache bên ngoài hoặc kết quả đã hiển thị trên client.
5. Xóa log, trace, snapshot, backup hoặc dữ liệu lưu tại model provider theo chính sách riêng của họ.
6. Thu hồi quyền truy cập tới conversation nếu registry vẫn đánh dấu `ACTIVE`.

Do vậy, đừng đặt tên nút là “Xóa vĩnh viễn mọi dữ liệu của tôi” nếu backend chỉ gọi `ChatMemory.clear`.

## 9. Đặt lại không bị “hồi sinh” bởi request đang chạy

Đây là lỗi tinh vi trong hệ thống thực tế. Giả sử một lời gọi ChatClient đang xử lý; người dùng bấm reset trong lúc model chưa trả lời:

```mermaid
sequenceDiagram
    participant UI as Client
    participant API as Backend
    participant LLM as Model
    participant Mem as ChatMemoryRepository
    UI->>API: Gửi U2 với conversation C1
    API->>LLM: Prompt có history C1
    UI->>API: Reset C1
    API->>Mem: clear(C1)
    Mem-->>API: Đã xóa
    LLM-->>API: Assistant A2 trả muộn
    API->>Mem: Advisor ghi lại A2/U2 vào C1
    Note over Mem: Memory có thể lại chứa dữ liệu cũ!
```

`ChatMemory.clear` **không mặc nhiên hủy** request model còn đang chạy, và không bảo đảm ngăn Advisor ghi thêm sau khi clear. Ngay cả khi clear hoàn tất thành công, lịch sử có thể xuất hiện lại nếu một request đã bắt đầu trước đó ghi sau.

Các cách xử lý theo độ phức tạp:

1. **Đơn giản nhất:** khi cần reset mạnh, **đóng ID cũ** trong registry và tạo **ID mới**. Server từ chối mọi request mới đến ID cũ. Không dùng lại ID cũ cho cuộc hội thoại mới.
2. **Yêu cầu tính nhất quán cao:** quản lý phiên bản/generation của conversation, mutex/queue hoặc trạng thái in-flight theo ID; khi reset, chặn ghi kết quả thuộc generation cũ, hủy hoặc để kết thúc các lượt đang chạy theo quy tắc rõ ràng.
3. **Reset cùng ID:** phải điều phối `clear` với tất cả request đang xử lý cho ID đó. Khóa chỉ quanh lời gọi `clear` là chưa đủ nếu Advisor có thể ghi lại sau khi khóa đã nhả.

**Phân biệt ngăn request mới và ngăn late write:** chỉ đánh dấu C1 `CLOSED` trong registry **không đủ** để ngăn một Advisor đã được phép chạy trước đó hoàn tất ghi vào repository. Muốn “không hồi sinh” thực sự, phải kiểm soát điểm commit/ghi hoặc tách namespace bộ nhớ theo generation/ID mới rồi dọn dữ liệu ID cũ theo chính sách. Đó là một bài toán điều phối ứng dụng, không có một flag đơn giản trong `ChatMemory.clear` giải quyết toàn bộ.

Nếu một model response cũ vẫn trả về sau reset, frontend nên có cơ chế request/generation ID để **không hiển thị nó như lời đáp của cuộc hội thoại mới**.

## 10. Thiết kế API HTTP và UX rõ ràng

Một REST API minh họa (không phải endpoint Spring AI cung cấp sẵn):

| Endpoint | Hành vi | Bắt buộc kiểm tra |
| --- | --- | --- |
| `POST /api/conversations` | Tạo ID mới, lưu owner, trả metadata. | User/tenant đã xác thực, quota tạo hội thoại. |
| `GET /api/conversations` | Liệt kê hội thoại thuộc người dùng. | Phân quyền tenant/user, phân trang. |
| `POST /api/conversations/{id}/messages` | Tiếp tục gửi tin nhắn vào ID cũ. | ID còn `ACTIVE` và thuộc user; giới hạn nội dung, rate limit. |
| `POST /api/conversations/{id}/reset-memory` | `ChatMemory.clear(id)` nếu sản phẩm cho reset cùng ID. | Quyền, xử lý in-flight, mô tả phạm vi xóa. |
| `POST /api/conversations/{id}/restart` | Đóng ID cũ, tạo ID mới, chuyển client sang ID mới. | Quyền, trạng thái, race condition, chính sách xóa dữ liệu cũ. |
| `DELETE /api/conversations/{id}` | Xóa/đóng một hội thoại theo chính sách nghiệp vụ. | Quyền, audit cần thiết, dọn mọi kho dữ liệu liên quan. |

Tùy yêu cầu sản phẩm, API có thể dùng tên khác, nhưng **ý nghĩa phải nhất quán**. Đặc biệt `DELETE` không nên chỉ xóa bản ghi registry rồi để memory thực tế còn truy cập được.

Một response tạo hội thoại có thể là:

```json
{
  "conversationId": "8f0a3b8c-73d5-43ec-900c-9cf3abfa2339",
  "status": "ACTIVE"
}
```

Frontend giữ ID trong trạng thái của cửa sổ/chat hiện tại; khi người dùng chọn một conversation khác, thay ID. Lưu ID trong URL hoặc local storage là lựa chọn UX, **không cấp quyền truy cập** cho người không sở hữu nó. Nếu ID có trong URL, cân nhắc rò rỉ qua referrer, analytics và log web; không đưa nội dung hội thoại nhạy cảm vào URL.

### Đặt tên nút cho đúng phạm vi xóa

| Tên nút | Kỳ vọng hợp lý | Backend nên làm |
| --- | --- | --- |
| “Chat mới” | Mở cuộc hội thoại trống, có thể quay lại hội thoại cũ. | Tạo ID mới; **không clear ID cũ**. |
| “Đặt lại ngữ cảnh AI” | Model không dùng lại lời trao đổi cũ cho hội thoại hiện tại. | Clear memory của ID, phối hợp request đang chạy hoặc chuyển generation. |
| “Xóa cuộc trò chuyện” | Hội thoại không còn truy cập từ tài khoản; xử lý dữ liệu theo chính sách. | Đóng/revoke ID và dọn memory, history, các kho liên quan. |
| “Xóa tất cả dữ liệu cá nhân” | Yêu cầu privacy trên nhiều phạm vi, có thể cần quy trình pháp lý. | Workflow erasure có kiểm chứng, không chỉ `ChatMemory.clear`. |

## 11. Phân biệt Chat Memory, chat history và bộ nhớ ngữ nghĩa

`MessageWindowChatMemory` chỉ giữ một cửa sổ message nhằm phục vụ ngữ cảnh **gần đây**. Spring AI nhấn mạnh `ChatMemory` khác với **chat history** — toàn bộ lịch sử hội thoại dùng để hiển thị hoặc kiểm toán.

Một hệ thống hoàn chỉnh có thể có ba kho độc lập:

```mermaid
flowchart LR
    UI["Chat UI"] --> B["Conversation Service / ACL"]
    B --> CM["ChatMemory (window)"]
    B --> CH["Chat History (business store)"]
    B --> VS["Semantic Memory / VectorStore"]
    CM --> L["ChatClient + Memory Advisor"]
    VS --> L
    CH --> UI
```

| Kho | Khóa liên kết | Sử dụng khi tiếp tục | Khi reset/xóa |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | `conversationId`. | Lấy những message còn trong cửa sổ; Advisor đưa vào prompt. | `ChatMemory.clear(id)` xóa phần bộ nhớ hiện tại. |
| Kho lịch sử nghiệp vụ | `tenantId` + `userId` + `conversationId` và message ID. | Hiển thị transcript; có thể phục hồi/tóm tắt theo chính sách. | Phải có thao tác xóa hoặc ẩn/retention riêng. |
| `VectorStore` / long-term memory | User/tenant, nguồn, document ID, metadata. | Truy xuất facts/sở thích liên phiên bằng semantic search. | Xóa theo document/source/user và cập nhật embedding/index riêng. |

**Bắt đầu hội thoại mới** không nhất thiết đồng nghĩa quên các sở thích đã được xác nhận trước đó. Nếu trợ lý dùng long-term memory để nhớ “người dùng thích ví dụ Java”, nó vẫn có thể truy xuất dữ kiện này trong chat mới **nếu người dùng đã cho phép**. Phải giải thích rõ sự khác biệt giữa “cuộc hội thoại mới” và “không sử dụng dữ liệu cá nhân đã ghi nhớ”.

**RAG không dùng `conversationId` làm cơ chế phân quyền duy nhất.** Nếu dữ liệu semantic được dùng chung giữa các hội thoại, query `VectorStore` cần metadata/ACL filter theo tenant, user hoặc tài liệu đã được cấp quyền; filter phải xuất phát từ danh tính đã xác thực, không từ prompt mà LLM tự diễn giải.

## 12. Quyền riêng tư, chi phí và tính nhất quán

### 12.1. Quyền sở hữu trước mọi thao tác

Ở mức tối thiểu, ứng dụng phải bảo đảm:

- Chỉ user đã đăng nhập mới thấy danh sách conversation của họ.
- Trước `ask`, `get`, `clear` hoặc `delete`, server kiểm tra `tenantId`, `ownerUserId`, `status`.
- ID bị đóng, bị xóa hoặc thuộc người khác không được tái sử dụng trong request mới.
- Những truy vấn history/Vector Store có cùng phân quyền; không chỉ bảo vệ ChatMemory.
- Backend không gửi tin nhắn từ conversation của user B vào prompt dành cho user A.

Trong REST API công khai, có thể dùng 404 để tránh tiết lộ một ID có tồn tại nhưng không thuộc quyền; quy tắc cụ thể tùy thiết kế bảo mật. **Không đưa raw exception và toàn bộ nội dung memory vào response lỗi hoặc log.**

### 12.2. Chi phí và quota

Mỗi lần tiếp tục cùng ID, `MessageChatMemoryAdvisor` có thể thêm những message cũ vào prompt, làm tăng số token và độ trễ. Tạo chat mới thường có context ngắn hơn nhưng không tự miễn các giới hạn khác như system prompt, RAG hay tool output.

`maxMessages` là giới hạn số **đối tượng message**, không phải token. Một lượt rất dài vẫn có thể vượt context window của model. Đối với conversation hoạt động lâu, cân nhắc tóm tắt, compaction, giới hạn chiều dài đầu vào và quota số conversation đồng thời.

Quản lý ID còn giúp áp dụng rate limit theo user/conversation, giới hạn số lượt đang chạy và phát hiện vòng retry bất thường.

### 12.3. Tính nhất quán khi nhiều tab và nhiều node

`ChatMemory.add` thường bao gồm đọc lịch sử, ghép message, cắt cửa sổ và lưu lại. Hai request đồng thời cho **cùng ID** có nguy cơ ghi đè hoặc đảo thứ tự nếu tầng lưu không có cơ chế đồng bộ phù hợp.

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| Hai tab cùng gửi câu hỏi đến C1. | Lượt bị đảo hoặc một phần cập nhật biến mất. | Queue/serialize theo conversation; optimistic versioning hoặc transaction khi phù hợp. |
| Reset diễn ra khi model chưa trả lời. | Dữ liệu cũ bị ghi lại vào memory sau clear. | Đóng ID cũ, ID/generation mới; kiểm soát in-flight và commit. |
| Hệ thống chạy nhiều instance với RAM riêng. | Request chuyển node làm memory rỗng. | Chọn repository lưu bền/chia sẻ, kiểm thử restart và chuyển node. |
| Client retry sau timeout. | Cùng một lời user có thể bị ghi hai lần. | Idempotency key theo request/message; phân biệt request đã xử lý. |
| Backend xóa memory nhưng cache vẫn còn. | Người dùng thấy hoặc mô hình dùng dữ liệu lỗi thời. | Đồng bộ invalidation/cache, tránh lộ nội dung stale. |

**ID ổn định chỉ giải quyết việc định danh**; nó không tự giải quyết concurrency, ordering hay idempotency. Những chính sách này thuộc kiến trúc ứng dụng và khả năng repository.

## 13. Session Memory 2.1: bắt đầu, tiếp tục và xóa session

Spring AI **2.1.0** giới thiệu `SessionService` và `SessionAdvisors` thay thế hướng `ChatMemory` cũ. `SessionRepository` giữ **event log append-only**, còn prompt dùng một *active view* của log; compaction thay view nhưng không xóa sự kiện gốc.

### 13.1. Sử dụng SessionAdvisors trong ChatClient

Ví dụ theo hướng Session Memory, giả định ứng dụng đã cấu hình `SessionService` với repository thích hợp:

```java
ChatClient sessionClient = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

String answer = sessionClient.prompt()
        .user("Tôi muốn học Spring AI Session Memory.")
        .advisors(SessionAdvisors.session(ownedSessionId))
        .call()
        .content();
```

`ownedSessionId` phải thuộc người dùng đã được server xác thực. Theo tài liệu 2.1, **nếu session ID chưa tồn tại, lần sử dụng đầu có thể tạo session mới tự động**; request vẫn luôn phải truyền ID, không có ID mặc định để tránh ghép cuộc hội thoại của nhiều người.

### 13.2. Tạo và kiểm tra session qua SessionService

Khi muốn tạo session **tường minh** trước lời chat đầu tiên và gắn metadata chủ sở hữu:

```java
import java.time.Duration;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.Session;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.SessionAttributes;

// sessionService là bean do ứng dụng cấu hình.
// API sẽ sinh id ngẫu nhiên khi không khai báo id.
Session session = sessionService.create(
        CreateSessionRequest.builder()
                .timeToLive(Duration.ofDays(7))
                .metadata(SessionAttributes.PRINCIPAL_NAME, authenticatedUserId)
                .build()
);

String newSessionId = session.id();
```

**Đối chiếu dependency và accessor** với artifact Spring AI trong build thực tế: `SessionAttributes.PRINCIPAL_NAME` thuộc `org.springframework.ai.session.SessionAttributes`, **khác với** annotation `@SessionAttributes` của Spring MVC và không phải class từ Spring Session. `Session.id()` trả về định danh. Đoạn code minh họa đúng hướng dùng `CreateSessionRequest` nhưng không thay thế quy trình kiểm thử compile trong dự án.

Một session có thể được tìm lại bằng `sessionService.findById(id)`. Danh sách session của một principal có thể được lấy bằng `findByMetadata` với key principal đã index, nhưng **việc lấy danh sách không thay thế check quyền** trên từng thao tác. Với nghiệp vụ nhiều tenant, còn cần một registry/ACL ở phía ứng dụng như khi dùng ChatMemory.

### 13.3. Xóa session và phân biệt với xóa active view

`SessionService.delete(id)` xóa **session và các event của nó** trong repository session. Đây là thao tác mạnh hơn việc chỉ loại lượt cũ khỏi prompt bằng compaction:

```java
// Chỉ chạy sau khi đã kiểm tra user hiện tại sở hữu session này.
sessionService.delete(ownedSessionId);
```

**Không nhầm** `getActiveMessages(id)` với `getMessages(id)`:

| Session API | Ý nghĩa |
| --- | --- |
| `getActiveMessages(id)` | Các message thuộc view hiện được dùng làm ngữ cảnh cho model. |
| `getMessages(id)` | Các message trong toàn bộ event log, gồm phần đã nằm ngoài active view. |
| `compact(id, ...)` | Tạo boundary mới cho view; không xóa các event cũ. |
| `delete(id)` | Xóa session và event log khỏi repository. |
| `deleteExpiredSessions(before)` | Xóa những session đã hết hạn trước mốc thời gian được truyền; cần job gọi, không tự chạy chỉ vì có TTL. |

**Quan trọng:** nếu `SessionAdvisors` tự tạo session theo ID khi lần gọi chưa tìm thấy, xóa session rồi tiếp tục gọi ChatClient với **ID cũ** có thể dẫn đến session được tạo lại. Giống ChatMemory, cần đóng/revoke ID ở tầng ứng dụng và từ chối sử dụng lại nếu sản phẩm yêu cầu xóa vĩnh viễn hoặc restart hoàn toàn.

### 13.4. Session ID và TTL

Một `Session` có thể chứa `id`, `createdAt`, `expiresAt` và metadata. Service tạo session thường áp dụng thời hạn mặc định khi request không cấp TTL. Không đồng nhất `expiresAt` với việc dữ liệu đã bị xóa ngay: tài liệu Spring AI nêu `deleteExpiredSessions(...)` phải được gọi bởi một job/scheduler thích hợp.

Nếu cuộc hội thoại đã hết hạn theo chính sách ứng dụng, không nên cho client tiếp tục chỉ vì còn giữ được ID; server phải kiểm tra thời hạn/trạng thái và yêu cầu tạo session mới khi cần.

### Bảng ánh xạ nâng cấp

| Cách làm Chat Memory cũ | Cách làm Session Memory 2.1 |
| --- | --- |
| Cấp ID ở ứng dụng, truyền `ChatMemory.CONVERSATION_ID`. | Cấp/tìm session; truyền `SessionAdvisors.session(id)` hoặc context `MemoryAdvisor.CONVERSATION_ID`. |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` (phần dùng cho prompt). |
| `chatMemory.add(id, message)` | `sessionService.appendMessage(id, message)` sau khi session tồn tại. |
| `chatMemory.clear(id)` | `sessionService.delete(id)` nếu muốn xóa session/event log. |
| `MessageWindowChatMemory.maxMessages` | Event filter/window/compaction theo lượt hoặc token. |
| `ChatMemoryRepository` (có thể là JDBC/NoSQL). | `SessionRepository` (JDBC tích hợp ở 2.1; các lựa chọn khác tùy version). |

**Không thể giả định** bảng/schema của `ChatMemoryRepository` được `SessionRepository` tự đọc. Khi nâng cấp ứng dụng có dữ liệu cần giữ, cần kế hoạch migration, quyền và lịch sử mới. Ngoài ra, `VectorStoreChatMemoryAdvisor` vẫn có vòng đời riêng, không bị thay thế chỉ bằng việc đổi sang Session Memory.

## 14. Bài thực hành: tạo, tiếp tục, reset và kiểm thử quyền

### Chuẩn bị

Tạo ứng dụng demo với `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và một repository thử nghiệm. Dùng dữ liệu giả; nếu không muốn gọi dịch vụ AI trả phí, có thể dùng mock/fake `ChatModel` để kiểm tra prompt và số lần gọi. Các bài thử thao tác `ChatMemory.get/clear` không cần API key.

### Tình huống A: chat mới và tiếp tục

1. Đăng nhập giả lập là `tenant-A/user-42`. Tạo `C1` bằng UUID ở backend, ghi mapping owner.
2. Gọi hai lượt cùng ID C1, xác nhận lượt sau nhìn thấy ngữ cảnh của lượt trước.
3. Tạo `C2` mới cũng thuộc user-42. Gọi câu hỏi ở C2 và xác nhận không có message từ C1 trong memory của C2.
4. Chọn lại C1 từ danh sách, gửi thêm lượt và kiểm tra memory vẫn đọc đúng ID C1.
5. Tạo `C3` thuộc user-99; giả lập user-42 cố truy cập C3 và kiểm tra tầng registry từ chối **trước ChatClient**.

### Tình huống B: xóa memory và bắt đầu lại

1. Đọc `memory.get(C1)` để biết số message hiện tại.
2. Gọi `memory.clear(C1)` sau khi kiểm tra owner; xác minh `memory.get(C1)` rỗng khi không có request nào đang ghi.
3. Gửi một yêu cầu mới với ID C1; xác minh chỉ những thông điệp mới xuất hiện.
4. Tạo `C4` mới, đóng C1 và thử gửi với C1; backend phải từ chối nếu chính sách “restart” không cho dùng lại.
5. Xác nhận `memory.get(C2)` không bị ảnh hưởng bởi thao tác clear C1.

### Tình huống C: độ bền và tranh chấp

1. Chạy với repository in-memory, lưu hai lượt rồi restart. Ghi nhận memory rỗng sau restart.
2. Chuyển sang JDBC hoặc NoSQL thử nghiệm; lưu, restart, đọc lại. Giải thích sự khác biệt giữa persistence và memory window.
3. Thêm đủ nhiều lượt để vượt `maxMessages`; quan sát việc đọc lại có thể chỉ còn một phần lịch sử.
4. Cho một request chậm đang gọi model, đồng thời thực hiện reset; kiểm tra liệu response cũ có thể ghi lại. Thiết kế phương án đóng ID cũ/cấp ID mới và chống late write.
5. Cho hai request đồng thời cùng ID; kiểm tra thứ tự, dữ liệu trùng và cơ chế khóa/phiên bản.
6. Thử một retry có cùng idempotency key; ứng dụng không được tạo hai lượt khi chỉ cần một.

### Tình huống D: Session Memory 2.1

1. Sử dụng `SessionService` và `InMemorySessionRepository` hoặc `JdbcSessionRepository` đúng dependency.
2. Tạo session bằng `CreateSessionRequest` có owner metadata.
3. Gọi hai lượt với `SessionAdvisors.session(sessionId)`, quan sát `getActiveMessages`.
4. Nếu có compaction, đối chiếu `getActiveMessages` và `getMessages`.
5. Sau `sessionService.delete(id)`, xác minh session/event log không còn trong repository; kiểm tra quy tắc từ chối **tái dùng ID cũ** tại tầng nghiệp vụ.

### Ma trận kết quả kỳ vọng

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Tạo ID mới | ID mới duy nhất và được ghi owner/status trước khi chat. |
| Tiếp tục ID cũ | Lịch sử đúng conversation còn trong repository được đưa vào prompt. |
| Chat mới | Không trộn lịch sử ID cũ vào ID mới. |
| Reset memory | `get(id)` rỗng khi không có in-flight writes; đúng phạm vi xóa. |
| Restart | Hành vi đúng với loại repository (RAM hay bền vững). |
| Phân quyền | User/tenant khác không thể lấy, tiếp tục, reset hoặc xóa chat không thuộc quyền. |
| Đồng thời | Có chiến lược tránh lost update, stale write và duplicate retry. |
| Session 2.1 | Biết phân biệt active view với event log và xóa session. |
| Bảo mật | Không ghi secret/transcript nhạy cảm vào log; có chính sách retention và erasure. |

## 15. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| Chat mới vẫn nhớ câu chuyện cũ | Dùng lại `conversationId` cũ hoặc dùng long-term memory ngoài ý muốn. | In ID đã rút gọn trong log an toàn; kiểm tra quy trình cấp ID và pipeline Vector Store. |
| Tiếp tục chat cũ nhưng model “quên” | ID khác, repository in-memory đã restart, TTL hết hạn, cửa sổ cắt lượt cũ. | Xác nhận ID, bean repository, `get(id)`, `maxMessages` và backend TTL. |
| Cả hai người dùng thấy cùng history | Dùng ID mặc định/chung hoặc không kiểm tra quyền sở hữu. | Kiểm tra registry/ACL và test hai user/tenant. |
| `IllegalArgumentException` ở memory Advisor | Không truyền `ChatMemory.CONVERSATION_ID` hoặc giá trị `null`. | Cấp ID hợp lệ qua `.advisors(a -> a.param(...))` ở mọi lượt. |
| Sau `clear` vẫn thấy message cũ | Một request đang chạy đã ghi lại sau clear, hoặc đọc nhầm kho history khác. | Kiểm tra in-flight requests, cache, sequence thời gian và nguồn dữ liệu đang hiển thị. |
| Không thể tiếp tục sau deploy nhiều node | Node mới có kho RAM khác với node cũ. | Chọn repository dùng chung; kiểm thử multi-instance. |
| Bấm “Xóa hội thoại” nhưng embedding vẫn tìm được | Chỉ xóa ChatMemory, chưa xử lý dữ liệu trong VectorStore. | Theo dõi document IDs/nguồn, xóa embedding và các bản sao liên quan. |
| Request hai tab ghi sai thứ tự | Concurrent writes cùng ID mà không điều phối. | Áp dụng queue/version/transaction; kiểm thử tải đồng thời. |
| Chat bị ghi trùng hai lần | Controller và memory Advisor cùng gọi `add`, hoặc retry thiếu idempotency. | Dùng một cơ chế ghi và request idempotency key. |
| Xóa session 2.1 rồi lại thấy session | Client tiếp tục sử dụng ID cũ; Session Advisor tạo session mới. | Đóng/revoke ID ở registry, cấp ID khác, kiểm soát request cũ. |
| UI cho xem toàn history nhưng model chỉ nhớ ít | `ChatMemory` là cửa sổ, còn UI đọc kho history. | Phân biệt nguồn dữ liệu và thiết kế summary/semantic retrieval có chọn lọc. |

## 16. Câu hỏi tự kiểm tra

1. Tại sao không nên dùng `userId` làm `conversationId` nếu người dùng có nhiều chủ đề?
2. Nút “Chat mới” có nên gọi `chatMemory.clear(oldId)` theo mặc định không? Giải thích.
3. Để tiếp tục hội thoại cũ, cùng một ID đã đủ chưa? Còn những điều kiện nào?
4. Sự khác biệt giữa `ChatMemory.clear(id)` và xóa dữ liệu cá nhân ở mọi kho là gì?
5. Vì sao cần kiểm tra quyền sở hữu conversation trước khi gọi memory Advisor?
6. Khi một request AI kết thúc **sau** thao tác clear, có rủi ro nào và xử lý ra sao?
7. Chat ID cũ còn hợp lệ nhưng bộ nhớ rỗng sau restart: có thể do những nguyên nhân gì?
8. Tại sao UI có đủ transcript nhưng model chỉ thấy các lượt gần đây?
9. Khi dùng Vector Store để nhớ sở thích xuyên hội thoại, “Chat mới” có xóa các sở thích ấy không?
10. Trong Session Memory 2.1, `getActiveMessages` khác `getMessages` như thế nào? `delete(id)` có thể khiến ID được tạo lại trong trường hợp nào?

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): working with conversation IDs, `add`, `get`, `clear`, cửa sổ và repository.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` và truyền `conversationId` ở từng lời gọi.
- [Spring AI 2.1 — Chat Memory Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): vai trò của memory advisor và ngữ cảnh.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): cách dùng `SessionAdvisors.session(id)` và cơ chế tạo session lần đầu.
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionService.create/findById/delete`, metadata chủ sở hữu, TTL và active view.
- [Spring AI — Migrating to Session Memory (nhánh tài liệu 2.1-SNAPSHOT)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): ánh xạ `ChatMemory.get/add/clear` sang SessionService và lưu ý migration; kiểm tra lại theo bản ổn định sử dụng trong dự án.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API Chat Memory deprecated và yêu cầu conversation ID.

