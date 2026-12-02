# Thiết kế conversationId cho người dùng có nhiều cuộc hội thoại

> **Chương:** Định danh hội thoại  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Thiết kế và quản lý `conversationId` khi một người dùng có nhiều cuộc trò chuyện trong Spring AI, kết hợp `ChatMemory`, `ChatMemoryRepository`, Memory Advisor, `ChatClient`, lưu trữ bền vững, Vector Store và cơ chế kiểm soát quyền truy cập.

## 1. Bài toán cần giải quyết

Một người dùng của nền tảng học lập trình có thể đồng thời mở nhiều cuộc trò chuyện với trợ lý AI:

- **Hội thoại A:** “Giải thích ChatMemory và cách giữ lịch sử.”
- **Hội thoại B:** “Tôi đang học thiết kế REST API bằng Spring Boot.”
- **Hội thoại C:** “Hãy phân tích đoạn mã Java này.”

Khi quay lại A và hỏi “Ở lượt trước chúng ta nói về gì?”, ứng dụng phải dùng **lịch sử của A**, không ghép nội dung từ B hoặc C. Nếu người dùng đăng nhập từ thiết bị khác, họ vẫn cần mở đúng hội thoại A. Nếu người dùng khác đoán được ID của A, hệ thống phải từ chối truy cập.

Điều này đòi hỏi một cách thiết kế `conversationId` trả lời được bốn câu hỏi:

1. **Nhận diện:** ID nào biểu diễn một cuộc hội thoại cụ thể?
2. **Quyền sở hữu:** Ai được đọc, gửi tin nhắn, đổi tên hoặc xóa hội thoại đó?
3. **Vòng đời:** Khi nào tạo ID mới, khi nào tái sử dụng ID cũ và làm sao khôi phục sau restart?
4. **Định tuyến bộ nhớ:** ID nào được đưa vào `ChatMemory`/Memory Advisor để tìm đúng lịch sử?

`conversationId` không phải là “trí nhớ” của mô hình. Nó là **khóa định tuyến** để ứng dụng tìm và cập nhật phần ngữ cảnh được lưu cho một cuộc trò chuyện.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `userId`, `tenantId`, `conversationId` và khóa lưu nội bộ của bộ nhớ.
- Thiết kế quan hệ **một người dùng có nhiều hội thoại** mà không nhầm lẫn giữa các cuộc trò chuyện.
- Tạo ID ổn định, khó đoán, không chứa dữ liệu cá nhân; lưu ánh xạ quyền sở hữu ở tầng ứng dụng.
- Truyền ID vào `ChatClient` bằng `MemoryAdvisor.CONVERSATION_ID` và hiểu cách Memory Advisor gọi `ChatMemory`.
- Tổ chức API tạo hội thoại, gửi tin nhắn, liệt kê hội thoại, mở lại và xóa.
- Xử lý các trường hợp nhiều tab, nhiều thiết bị, nhiều tenant, nhiều ChatClient và nhiều yêu cầu đồng thời.
- Phân biệt định danh hội thoại với lưu trữ bền vững, cửa sổ ngữ cảnh và truy xuất ngữ nghĩa.

## 2. Bốn loại định danh dễ nhầm

| Định danh | Trả lời câu hỏi | Ví dụ minh họa | Ai quản lý? |
| --- | --- | --- | --- |
| **userId** | Người đang thao tác là ai? | `user-482` | Hệ thống xác thực/người dùng. |
| **tenantId** | Dữ liệu thuộc tổ chức hoặc không gian nào? | `tenant-7` | Hệ thống quản lý tenant. |
| **conversationId** | Đây là cuộc hội thoại cụ thể nào? | UUID của hội thoại A | Hệ thống quản lý hội thoại. |
| **memoryKey** | Kho ChatMemory lưu hội thoại này dưới khóa nào? | `t:<tenant-uuid>:c:<conversation-uuid>` | Backend, sau khi kiểm tra quyền. |

**Một userId không nên mặc nhiên là một conversationId.** Nếu lấy `userId` làm khóa cho tất cả lịch sử của người đó, các cuộc trò chuyện A/B/C sẽ bị trộn lại.

**Một conversationId không phải là bằng chứng sở hữu.** Chuỗi ID được gửi từ trình duyệt chỉ là dữ liệu đầu vào; backend vẫn phải kiểm tra ai có quyền dùng nó.

**Một memoryKey có thể giống conversationId**, nếu ID đã đủ duy nhất trên toàn hệ thống và kho bộ nhớ được phân vùng đúng cách. Trong hệ thống nhiều tenant, tạo khóa có namespace là cách bổ sung bảo vệ chống va chạm và tránh nhầm phạm vi. Tính phân quyền vẫn cần lớp riêng.

### 2.1. Ví dụ ánh xạ

~~~text
Tenant T1
└── Người dùng U1
    ├── Hội thoại C1: "Học ChatMemory"
    │   └── memoryKey: t:T1:c:C1
    ├── Hội thoại C2: "Học Spring Security"
    │   └── memoryKey: t:T1:c:C2
    └── Hội thoại C3: "Ôn Java 21"
        └── memoryKey: t:T1:c:C3

Tenant T1
└── Người dùng U2
    └── Hội thoại C4: "Vector Store"
        └── memoryKey: t:T1:c:C4

Tenant T2
└── Người dùng U1 (có thể trùng tên/id cục bộ)
    └── Hội thoại C5
        └── memoryKey: t:T2:c:C5
~~~

Khi U1 trong T1 mở C2, backend chỉ truy xuất `t:T1:c:C2`. Việc người dùng khác biết chuỗi `C2` không cho phép họ đọc dữ liệu C2.

## 3. ChatMemory hiểu conversationId như thế nào?

Với API Chat Memory của Spring AI, những phương thức quan trọng có dạng:

~~~java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
~~~

Đoạn trên minh họa chữ ký để học; sử dụng interface thực tế do thư viện Spring AI cung cấp.

Ở tầng repository, phương thức đọc và ghi theo cùng khóa:

~~~java
List<Message> history =
        chatMemoryRepository.findByConversationId(memoryKey);

chatMemoryRepository.saveAll(memoryKey, replacementMessages);
~~~

Điểm cốt lõi:

- `get(id)` đọc phần lịch sử mà `ChatMemory` hiện quản lý cho `id`.
- `add(id, ...)` thêm thông điệp theo chính sách bộ nhớ; với `MessageWindowChatMemory`, message cũ có thể bị loại khỏi cửa sổ.
- `clear(id)` xóa ngữ cảnh được quản lý theo ID.
- `ChatMemoryRepository` là nơi lưu dữ liệu; bản in-memory không giữ dữ liệu qua restart, còn JDBC có thể giữ nếu database bền vững.
- API này **không tự biết user hay tenant sở hữu ID nào**. Nó dựa vào khóa mà ứng dụng cung cấp.

Trong những phiên bản Spring AI hiện hành sử dụng Memory Advisor, ứng dụng phải cung cấp một conversation ID cho mỗi lần gọi; **không tồn tại một conversation ID mặc định an toàn để dùng chung cho mọi người**.

### 3.1. Luồng ID qua ChatClient

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant API as API đã xác thực
    participant Catalog as Bảng/conversation service
    participant Client as ChatClient
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel

    User->>API: POST /conversations/C2/messages
    API->>Catalog: Kiểm tra owner + tenant + C2
    Catalog-->>API: memoryKey của C2
    API->>Client: prompt + MemoryAdvisor.CONVERSATION_ID
    Client->>Advisor: Yêu cầu với context chứa memoryKey
    Advisor->>Memory: get(memoryKey)
    Memory->>Repo: Đọc các message của memoryKey
    Repo-->>Memory: Lịch sử được lưu
    Memory-->>Advisor: Message gần nhất
    Advisor->>LLM: Prompt với lịch sử được chọn
    LLM-->>Advisor: Phản hồi
    Advisor->>Memory: Cập nhật message theo chính sách
    Memory->>Repo: Ghi dữ liệu hội thoại
    Advisor-->>Client: Kết quả
    Client-->>API: Nội dung trả lời
    API-->>User: Phản hồi
~~~

Trong sơ đồ, bước **kiểm tra quyền xảy ra trước khi Advisor được phép lấy lịch sử**. Đặt quyền kiểm tra sau khi mô hình đã gọi là quá muộn.

## 4. Một người dùng có nhiều hội thoại: mô hình dữ liệu

Nên có **bảng metadata hội thoại** tách khỏi bảng lưu message của Spring AI. Bảng metadata phục vụ danh sách, tiêu đề, trạng thái, quyền và lựa chọn hội thoại. Repository của Spring AI phục vụ phần bộ nhớ đưa vào prompt.

Ví dụ với PostgreSQL, schema nghiệp vụ tối giản:

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    memory_key VARCHAR(200) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status IN ('ACTIVE', 'ARCHIVED'))
);

CREATE INDEX idx_conversation_owner
    ON app_conversation (tenant_id, owner_user_id, updated_at DESC);
~~~

Đây là **bảng do ứng dụng tự tạo**, không phải schema mặc định của `JdbcChatMemoryRepository`. Hệ thống thực tế cần migration, index và transaction phù hợp. Có thể bổ sung `deleted_at`, `last_message_at`, quyền nhóm và phiên bản để hỗ trợ các yêu cầu phức tạp.

Ví dụ dữ liệu:

| id (rút gọn) | tenant_id | owner_user_id | title | memory_key |
| --- | --- | --- | --- | --- |
| C1 | T1 | U1 | Học ChatMemory | `t:T1:c:C1` |
| C2 | T1 | U1 | Luyện Spring Security | `t:T1:c:C2` |
| C3 | T1 | U2 | Vector Store | `t:T1:c:C3` |
| C4 | T2 | U1 | Java Streams | `t:T2:c:C4` |

Để liệt kê lịch sử của U1 trong T1, truy vấn:

~~~sql
SELECT id, title, status, updated_at
FROM app_conversation
WHERE tenant_id = :tenant_id
  AND owner_user_id = :owner_user_id
  AND status = 'ACTIVE'
ORDER BY updated_at DESC;
~~~

**Không liệt kê cuộc hội thoại bằng `ChatMemoryRepository.findConversationIds()` rồi trả thẳng tất cả ID cho frontend.** API repository thường không mang đủ thông tin về quyền sở hữu; danh sách hội thoại phải được lọc từ nguồn metadata đã xác thực hoặc một lớp truy vấn có phân quyền tương đương.

### 4.1. Vì sao không gộp toàn bộ message vào bảng metadata?

Danh sách hội thoại có thể chỉ cần tiêu đề, thời gian cập nhật và trạng thái. Bộ nhớ LLM cần message với vai trò và nội dung. Hai nhóm dữ liệu có mục đích, khối lượng và chính sách retention khác nhau:

- **Metadata hội thoại** thường phải tồn tại để người dùng tìm, mở và quản lý cuộc trò chuyện.
- **ChatMemory** có thể chỉ giữ cửa sổ gần nhất, không nhất thiết là toàn bộ lịch sử.
- **Lịch sử hiển thị trên UI** nếu cần đầy đủ qua nhiều năm nên có kho lưu dài hạn độc lập hoặc cơ chế session/event log phù hợp.

Tránh dùng `ChatMemoryRepository` làm kho quyền truy cập của hệ thống.

## 5. Thiết kế ID: tính duy nhất, ổn định và khó đoán

Một conversation ID tốt nên:

1. **Duy nhất** trong phạm vi mà hệ thống sử dụng, với ràng buộc dữ liệu và xử lý va chạm.
2. **Ổn định** qua các lượt của cùng cuộc hội thoại và các lần mở từ thiết bị khác.
3. **Khó đoán**, để giảm khả năng dò tìm; tuy nhiên không xem nó là mật khẩu.
4. **Không chứa thông tin nhạy cảm**, chẳng hạn email, số điện thoại, tên đầy đủ hoặc nội dung người dùng hỏi.
5. **Dễ xác thực định dạng** và chuẩn hóa, để tránh cùng một ID có nhiều dạng chuỗi.
6. **Tách khỏi thứ tự/độ dài lịch sử**, vì số message của hội thoại thay đổi liên tục.

Một lựa chọn đơn giản với Java:

~~~java
import java.util.UUID;

UUID publicId = UUID.randomUUID();  // UUID phiên bản 4
String conversationId = publicId.toString();
~~~

`UUID.randomUUID()` tạo ID ngẫu nhiên phù hợp cho minh họa và nhiều ứng dụng thực tế. Đặt `PRIMARY KEY`/ràng buộc duy nhất ở database để bảo vệ tính toàn vẹn; nếu hiếm khi trùng ID, tạo lại trong giới hạn hợp lý. Không thiết kế ID bằng phép tăng số trực tiếp rồi tin rằng người dùng không thể đoán hội thoại của nhau.

### 5.1. Không dùng userId làm khóa hội thoại

Sai:

~~~java
String conversationId = authenticatedUserId.toString();
~~~

Nếu người dùng có ba cuộc hội thoại, chúng sẽ cùng một khóa; ngữ cảnh bị trộn.

Đúng về nguyên tắc:

~~~java
UUID newConversationId = UUID.randomUUID();
// Lưu owner/tenant + id vào catalog.
// Mỗi hội thoại có một UUID riêng, độc lập với userId.
~~~

### 5.2. Không tạo ID mới ở mỗi tin nhắn

Sai:

~~~java
public String ask(String question) {
    String id = UUID.randomUUID().toString();
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    MemoryAdvisor.CONVERSATION_ID, id))
            .call()
            .content();
}
~~~

Mỗi lần hỏi đều nhận một ID mới, nên Memory Advisor không tìm lại được lịch sử của lần trước.

Đúng: **tạo ID khi tạo hội thoại**, lưu ID trong catalog, sau đó truyền **cùng ID đã xác thực** ở tất cả lượt thuộc hội thoại ấy.

### 5.3. Có nên đưa tenantId vào conversationId?

Có hai mô hình phổ biến:

| Mô hình | Ví dụ | Cần chú ý |
| --- | --- | --- |
| UUID toàn cục làm cả public ID và memory key | `6eb...-` | Phân quyền vẫn phải được kiểm tra; database lưu owner/tenant riêng. |
| UUID công khai và memory key nội bộ có namespace | Public: C42; nội bộ: `t:T1:c:C42` | Tránh va chạm giữa tenant, nhưng không thay thế phân quyền. |

Trong bài thực hành, ta chọn **public ID là UUID** và **memoryKey do backend sinh từ tenantId đã xác thực + public ID**. Người dùng chỉ cần biết public ID. Metadata và memoryKey nội bộ không phải dữ liệu để client tự sửa.

Nếu tenant ID cũng có thể thay đổi (chuyển hội thoại sang tổ chức khác), cần định nghĩa quy trình di chuyển dữ liệu hoặc giữ key bất biến. Không cập nhật prefix tùy ý rồi làm mất liên hệ với message cũ.

## 6. Vòng đời một conversationId

~~~mermaid
stateDiagram-v2
    [*] --> Created: Người dùng tạo hội thoại mới
    Created --> Active: Lưu metadata và cấp ID
    Active --> Active: Gửi nhiều lượt với cùng ID
    Active --> Archived: Người dùng lưu trữ
    Archived --> Active: Mở lại nếu chính sách cho phép
    Active --> Deleted: Yêu cầu xóa
    Archived --> Deleted: Yêu cầu xóa
    Deleted --> [*]
~~~

Chi tiết từng trạng thái:

| Sự kiện | Nên làm gì với ID? | Điều cần lưu ý |
| --- | --- | --- |
| **Tạo hội thoại** | Cấp ID mới, lưu metadata và owner/tenant. | Không cần có message đầu tiên mới tạo ID. |
| **Gửi tin nhắn** | Dùng lại ID của đúng hội thoại. | Xác thực quyền ghi trước khi gọi Advisor. |
| **Mở từ tab/thiết bị khác** | Dùng lại ID sau khi xác thực tài khoản. | Tránh sinh ID mới chỉ vì đổi thiết bị. |
| **Đổi tiêu đề** | Giữ nguyên ID. | Metadata có thể thay đổi, memoryKey không nhất thiết đổi. |
| **Lưu trữ (archive)** | Giữ ID, thay trạng thái hiển thị/quyền ghi theo chính sách. | Archive không tự đồng nghĩa với xóa memory. |
| **Xóa** | Chặn mọi truy cập ID và xử lý xóa dữ liệu liên quan. | Tính đến database, backup, Vector Store, event log và cache. |
| **Tạo hội thoại mới sau khi xóa** | Cấp ID hoàn toàn mới. | Không tái sử dụng khóa cũ. |

**Không coi việc đóng tab hoặc logout là sự kiện phải xóa hội thoại.** Một ứng dụng chat có thể duy trì hội thoại bền vững và hiển thị lại trong danh sách. Cách giữ hay xóa do chính sách sản phẩm và quyền riêng tư quyết định.

## 7. Ví dụ kiến trúc Java: tạo ID và dùng lại đúng hội thoại

Dưới đây là một thiết kế Spring Boot tách rõ:

- **Catalog nghiệp vụ:** biết ID nào thuộc user/tenant nào.
- **ChatClient:** hỏi mô hình và sử dụng Memory Advisor.
- **ConversationService:** cấp ID một lần và kiểm tra quyền trước mỗi lượt.

Các interface `ConversationCatalog`, record `AuthenticatedActor` và `ConversationRecord` là **mã nghiệp vụ minh họa**, không phải lớp có sẵn của Spring AI.

### 7.1. Kiểu dữ liệu nghiệp vụ

~~~java
import java.util.Optional;
import java.util.UUID;

public record AuthenticatedActor(UUID tenantId, UUID userId) {
}

public record ConversationRecord(
        UUID id,
        UUID tenantId,
        UUID ownerUserId,
        String memoryKey,
        String title,
        boolean archived) {
}

public interface ConversationCatalog {

    void insert(ConversationRecord conversation);

    // Triển khai bằng query có điều kiện tenant + owner + id.
    Optional<ConversationRecord> findOwned(
            UUID tenantId, UUID userId, UUID conversationId);
}
~~~

Với nhóm/chia sẻ nhiều người, thay điều kiện `ownerUserId` duy nhất bằng kiểm tra membership/role. Một cuộc trò chuyện có thể có nhiều người được đọc nhưng chỉ một số người có quyền gửi message. **Không suy quyền từ việc người dùng biết ID.**

### 7.2. Tạo khóa bộ nhớ nội bộ một cách nhất quán

~~~java
import java.util.UUID;

public final class MemoryKeys {

    private MemoryKeys() {
    }

    public static String forConversation(
            UUID trustedTenantId, UUID conversationId) {

        return "t:" + trustedTenantId
                + ":c:" + conversationId;
    }
}
~~~

Hàm nhận `trustedTenantId` từ thông tin xác thực phía server, không lấy tenant từ một query string tùy ý. `UUID` được chuẩn hóa thành chuỗi nhất quán. Trong ứng dụng thật, lưu `memoryKey` vào metadata để quan hệ với dữ liệu đã ghi không bị thay đổi nếu cấu trúc key được nâng cấp.

### 7.3. Cấu hình ChatMemory và ChatClient

Ví dụ dùng bộ nhớ RAM cho bài thực hành. Muốn sống qua restart, thay bằng repository JDBC/bền vững tương thích, tránh tự tạo bean RAM khi đã có starter tự cấu hình JDBC.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CourseChatConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem(
                        "Bạn là gia sư Spring AI, trả lời bằng tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }
}
~~~

Một bean `ChatClient` có thể phục vụ nhiều cuộc hội thoại. Trên mỗi request, **Memory Advisor được cung cấp memoryKey của cuộc hội thoại cụ thể**, vì vậy không cần tạo một bean ChatClient riêng cho mỗi ID.

### 7.4. Service tạo và tiếp tục hội thoại

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ConversationCatalog catalog;
    private final ChatClient chatClient;

    public ConversationService(
            ConversationCatalog catalog, ChatClient chatClient) {
        this.catalog = catalog;
        this.chatClient = chatClient;
    }

    public UUID create(
            AuthenticatedActor actor, String title) {

        UUID id = UUID.randomUUID();

        ConversationRecord record = new ConversationRecord(
                id,
                actor.tenantId(),
                actor.userId(),
                MemoryKeys.forConversation(actor.tenantId(), id),
                title,
                false);

        // Triển khai thực tế cần constraint UNIQUE và transaction.
        catalog.insert(record);
        return id;
    }

    public String ask(
            AuthenticatedActor actor,
            UUID requestedConversationId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Question must not be blank");
        }

        ConversationRecord conversation = catalog.findOwned(
                        actor.tenantId(),
                        actor.userId(),
                        requestedConversationId)
                .orElseThrow(
                        () -> new IllegalArgumentException(
                                "Conversation not found or not accessible"));

        if (conversation.archived()) {
            throw new IllegalStateException(
                    "Archived conversation is read-only");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        conversation.memoryKey()))
                .call()
                .content();
    }
}
~~~

**Những điểm quan trọng của service:**

1. `create(...)` chỉ cấp một ID cho **một** hội thoại, rồi lưu thông tin sở hữu vào catalog.
2. `ask(...)` dùng ID đã có; nó không gọi `UUID.randomUUID()` cho mỗi tin nhắn.
3. `findOwned(...)` kiểm tra **tenant, user và ID** trước khi truy cập Memory Advisor.
4. `conversation.memoryKey()` là khóa nội bộ đã lưu, không phải chuỗi do frontend tự ghép.
5. Cùng ChatClient xử lý C1, C2, C3 nhưng lịch sử được phân chia theo memoryKey.
6. `title` và `archived` là metadata nghiệp vụ; chúng không tự xuất hiện trong prompt.
7. Đoạn này tập trung vào luồng ID. Với ứng dụng production cần xử lý giới hạn đầu vào, authorization exception chuẩn, logging, transaction, timeout và concurrency.

> **Lưu ý:** `AuthenticatedActor` phải được tạo từ security principal đã xác thực ở server; không cho client tự truyền một `userId` tùy ý vào service và coi đó là bằng chứng quyền truy cập.

### 7.5. Từ HTTP API tới service

Một thiết kế endpoint phổ biến:

| Endpoint | Mục đích | Quyền cần kiểm tra |
| --- | --- | --- |
| `POST /api/conversations` | Tạo hội thoại, trả ID mới. | Người dùng đăng nhập có quyền tạo hội thoại trong tenant. |
| `GET /api/conversations` | Liệt kê hội thoại của người dùng. | Chỉ trả các hội thoại được phép đọc. |
| `GET /api/conversations/{id}` | Lấy metadata của một hội thoại. | Quyền đọc đối với ID. |
| `POST /api/conversations/{id}/messages` | Gửi câu hỏi, tiếp tục hội thoại. | Quyền ghi đối với ID trước khi gọi ChatClient. |
| `GET /api/conversations/{id}/messages` | Xem lịch sử được phép hiển thị. | Quyền đọc; lọc nội dung/role phù hợp. |
| `PATCH /api/conversations/{id}` | Đổi tên hoặc archive. | Quyền sửa metadata. |
| `DELETE /api/conversations/{id}` | Xóa hội thoại. | Quyền xóa; phối hợp xóa các kho liên quan. |

Ví dụ một vòng làm việc:

~~~http
POST /api/conversations
Content-Type: application/json

{"title":"Tìm hiểu ChatMemory"}
~~~

Phản hồi ứng dụng:

~~~json
{
  "id": "9eaa7b88-cd7d-4c5b-ae99-b7f586cd393d",
  "title": "Tìm hiểu ChatMemory"
}
~~~

Sau đó gửi tin nhắn bằng **chính ID vừa nhận**:

~~~http
POST /api/conversations/9eaa7b88-cd7d-4c5b-ae99-b7f586cd393d/messages
Content-Type: application/json

{"text":"Hãy giải thích ChatMemory.get"}
~~~

Để tạo một hội thoại khác, gọi lại `POST /api/conversations` và nhận một ID khác. Khi người dùng quay về trang hội thoại cũ, giao diện sử dụng ID đã lưu trong catalog; không tự tạo ID mới chỉ vì component UI được mount lại.

Các ví dụ HTTP chỉ minh họa contract, không phải endpoint Spring AI có sẵn. Controller, xác thực, mapping lỗi và DTO do ứng dụng xây dựng.

## 8. Ba cấp kiểm tra quyền truy cập

Có ID khó đoán giúp giảm việc thử đoán ID, nhưng **UUID không phải authorization token**. Một ID có thể lộ qua URL, browser history, log, ảnh chụp màn hình hoặc liên kết chia sẻ.

Cần xác thực ở ít nhất các lớp sau:

### 8.1. Xác thực danh tính

Backend nhận user/tenant từ cơ chế đăng nhập đáng tin cậy, ví dụ security principal. **Không lấy owner từ JSON request do client tự điền** để quyết định quyền.

### 8.2. Kiểm tra quyền trên bản ghi hội thoại

Phải xác minh hội thoại thuộc tenant và người dùng, hoặc user có membership/role được cấp.

Ví dụ query có điều kiện:

~~~sql
SELECT id, memory_key, status
FROM app_conversation
WHERE id = :requested_id
  AND tenant_id = :authenticated_tenant_id
  AND owner_user_id = :authenticated_user_id;
~~~

Nếu không tìm thấy, API từ chối **trước khi** gọi `ChatMemory.get`, `clear` hoặc ChatClient có Memory Advisor. Có thể dùng `404` thay cho `403` theo chính sách nhằm giảm khả năng xác nhận ID của người khác có tồn tại, nhưng cần áp dụng nhất quán.

### 8.3. Cách ly ở tầng lưu trữ/truy xuất

Dù dùng `memoryKey` có namespace, vẫn cần quản lý quyền trên kho lưu trữ, đặc biệt khi service có thể gọi repository trực tiếp. Nếu ứng dụng dùng row-level security, role DB và các ràng buộc lưu trữ khác, chúng là lớp bảo vệ bổ sung, không thay logic kiểm tra quyền trước khi đọc.

### 8.4. Không để Advisor đọc trước khi được phép

Một lỗi nguy hiểm:

~~~text
Nhận conversationId từ người dùng
    -> gọi Memory Advisor để lấy lịch sử
    -> rồi mới kiểm tra ai sở hữu hội thoại
~~~

Đúng:

~~~text
Xác thực user/tenant
    -> tra catalog và kiểm tra quyền trên conversationId
    -> lấy memoryKey đã xác thực
    -> gọi ChatClient + Memory Advisor
~~~

Nếu có Advisor truy xuất Vector Store, phải áp dụng bộ lọc quyền tương đương cho tài liệu ngữ nghĩa. Việc tìm thấy một vector có độ tương đồng cao không cho phép lộ nội dung của người dùng khác.

## 9. Nhiều tab, nhiều thiết bị và đa phiên đăng nhập

### 9.1. Hai tab mở hai hội thoại khác nhau

~~~text
Tab A: /conversations/C1 --> memoryKey C1
Tab B: /conversations/C2 --> memoryKey C2
~~~

Cả hai có thể dùng cùng tài khoản và cùng ChatClient bean, nhưng request phải mang đúng ID tương ứng của tab. **Không lưu một biến toàn cục `currentConversationId` trong bean singleton** để quyết định tất cả request, vì tab A/B hoặc người dùng khác có thể ghi đè lẫn nhau.

Cũng cần tránh lưu một conversation ID “mặc định” cho toàn bộ trình duyệt nếu giao diện cho phép mở nhiều thread; định tuyến theo ID thuộc route hoặc state rõ ràng của từng tab.

### 9.2. Hai tab mở cùng một hội thoại

~~~text
Tab A: /conversations/C1
Tab B: /conversations/C1
~~~

Đây là **cùng hội thoại**, vì thế hai tab có thể thấy chung lịch sử sau khi đồng bộ. Tuy nhiên, nếu cả hai gửi yêu cầu đồng thời, bài toán không còn chỉ là định danh. Nó trở thành bài toán **thứ tự cập nhật** và **tính nhất quán**.

### 9.3. Đổi thiết bị hoặc đăng nhập lại

Hội thoại gắn với tài khoản/tenant và được ghi trong database có thể được liệt kê lại sau khi người dùng đăng nhập trên thiết bị khác. Khả năng này không dựa vào biến JavaScript trong trình duyệt cũ.

Cần kết hợp:

- Catalog hội thoại được lưu bền vững.
- Kho message cũng được lưu bền vững nếu cần khôi phục nội dung.
- Cùng một mapping từ public ID sang memoryKey ở mọi instance.
- Chính sách truy cập nhất quán và đồng bộ trạng thái nếu nhiều thiết bị cùng thao tác.

**InMemoryChatMemoryRepository** chỉ giữ dữ liệu trong tiến trình. Nó vẫn có thể cho cảm giác nhớ lịch sử khi ứng dụng đang chạy, nhưng không bảo đảm khi restart hoặc khi request chuyển sang một instance khác.

## 10. Khóa hội thoại trong kiến trúc nhiều ChatClient

Một người dùng có thể sử dụng hai trợ lý: **QUICK** trả lời nhanh và **DEEP** phân tích kỹ. Có hai chính sách:

| Chính sách | Conversation ID | Bộ nhớ | Hành vi |
| --- | --- | --- | --- |
| **Chia sẻ hội thoại** | Cùng public ID / cùng memoryKey | Cùng ChatMemory và cửa sổ nhất quán | Đổi trợ lý vẫn thấy phần lịch sử được giữ. |
| **Tách theo vai trò** | Có thể cùng public ID, nhưng scoped memoryKey riêng | Repository hoặc namespace riêng | QUICK không mặc nhiên đọc lịch sử DEEP và ngược lại. |

Nếu chia sẻ cùng repository và cùng key nhưng hai `MessageWindowChatMemory` dùng `maxMessages` khác nhau, client có cửa sổ nhỏ có thể ghi đè snapshot đã rút gọn, làm client kia mất phần lịch sử mong muốn.

**Cách thiết kế an toàn hơn:**

- Muốn tiếp tục cùng hội thoại: thống nhất một bộ nhớ, một chính sách cửa sổ, cùng memoryKey.
- Muốn dữ liệu tách biệt: dùng repository riêng hoặc key có namespace theo chức năng, và xác định rõ hành vi chuyển ngữ cảnh khi user đổi trợ lý.
- Muốn nhiều cửa sổ khác nhau trên cùng một lịch sử đầy đủ: giữ kho sự kiện/lịch sử không bị cắt, xây view ở tầng prompt hoặc xem xét Session Memory thay vì để hai chính sách eviction ghi đè lẫn nhau.

### 10.1. Đặt tên khóa theo chức năng khi cần cách ly

~~~java
String quickKey =
        "quick:" + trustedTenantId + ":" + conversationId;

String deepKey =
        "deep:" + trustedTenantId + ":" + conversationId;
~~~

Đó là **hai không gian bộ nhớ khác nhau**. Việc dùng cùng public ID ở UI có thể giúp tổ chức hai chế độ, nhưng ứng dụng phải mô tả rõ với người dùng khả năng ghi nhớ qua các chế độ.

## 11. Khôi phục sau restart: ID ổn định vẫn chưa đủ

Để cuộc hội thoại được nhớ sau khi ứng dụng khởi động lại cần đủ hai vế:

1. **Nhớ ID:** catalog và quyền sở hữu hội thoại vẫn tồn tại.
2. **Nhớ message:** ChatMemoryRepository hoặc kho lịch sử vẫn giữ những message cần thiết.

~~~mermaid
flowchart LR
    U["User đăng nhập lại"] --> C["Catalog tìm các conversationId"]
    C --> V["Xác minh quyền và memoryKey"]
    V --> R[("JDBC / repository bền vững")]
    R --> H["Lịch sử còn được lưu"]
    H --> A["Memory Advisor bổ sung prompt"]
    A --> L["ChatModel"]
~~~

**Một số trường hợp gây hiểu lầm:**

- Catalog còn C1, nhưng repository dùng RAM nên `get(C1)` rỗng sau restart.
- Repository JDBC còn message, nhưng frontend tạo C2 thay vì dùng lại C1; ứng dụng mở hội thoại mới.
- Cùng C1 nhưng backend kết nối sang database/schema khác.
- `MessageWindowChatMemory` đã loại bỏ phần lịch sử cũ trước khi restart.
- User đã bị thu hồi quyền với C1 nên phải bị từ chối truy xuất, dù dữ liệu vẫn tồn tại.

Với ứng dụng cần lịch sử đầy đủ để xem lại toàn bộ tin nhắn, hãy lưu thêm kho lịch sử nghiệp vụ hoặc session/event log thay vì coi cửa sổ ChatMemory là bản ghi vĩnh viễn.

## 12. Tính nhất quán khi nhiều request dùng cùng ID

Giả sử hai tab cùng gửi tin nhắn tới C1. Nếu ChatMemory dùng mô hình đọc → nối message → `saveAll` danh sách mới, có thể xảy ra **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Tab A / Request A
    participant R as ChatMemoryRepository
    participant B as Tab B / Request B
    A->>R: Đọc lịch sử [U1, A1]
    R-->>A: [U1, A1]
    B->>R: Đọc lịch sử [U1, A1]
    R-->>B: [U1, A1]
    Note over A: Tạo [U1, A1, U2, A2]
    Note over B: Tạo [U1, A1, U3, A3]
    A->>R: saveAll([U1, A1, U2, A2])
    B->>R: saveAll([U1, A1, U3, A3])
    Note over R: Snapshot cuối có thể mất U2/A2
~~~

Việc dùng **cùng conversationId là đúng về định danh**, nhưng vẫn cần quy tắc xử lý đồng thời nếu sản phẩm yêu cầu thứ tự hội thoại không bị mất.

Các giải pháp tùy nhu cầu:

1. **Tuần tự hóa lượt ghi theo memoryKey** ở backend. Trong hệ nhiều instance, cần hàng đợi hoặc lock phối hợp toàn hệ thống.
2. **Optimistic locking/version** ở kho lưu trữ; yêu cầu mới chỉ được ghi nếu snapshot gốc chưa đổi.
3. **Event log append-only** làm nguồn chuẩn; prompt được dựng từ view của log.
4. **Idempotency key** cho mỗi lượt gửi, để retry không tạo bản ghi trùng hoặc thực thi lại tool action ngoài ý muốn.
5. Định nghĩa chính sách khi hai tab nhắn đồng thời: xếp hàng, từ chối xung đột hoặc phân nhánh hội thoại theo chủ đích.

Không giải quyết việc ghi đồng thời bằng cách **tạo conversationId mới cho mỗi request**, vì như vậy sẽ mất mạch hội thoại. Đây là vấn đề về transaction/order, không phải cấp phát ID.

## 13. Vector Store: định danh, tìm kiếm ngữ nghĩa và bộ lọc quyền

Khi kết hợp bộ nhớ ngữ nghĩa, ứng dụng có thể muốn tìm các chi tiết liên quan từ những lượt trò chuyện cũ, vượt ngoài cửa sổ `MessageWindowChatMemory`.

Một document lưu trong Vector Store có thể mang metadata:

~~~json
{
  "tenant_id": "tenant-7",
  "owner_user_id": "user-482",
  "conversation_id": "C1",
  "created_at": "2026-11-28T07:00:00Z",
  "source": "conversation-memory"
}
~~~

Các giá trị trên chỉ minh họa; hệ thống thực tế nên dùng ID chuẩn hóa và chính sách metadata tương ứng với Vector Store/provider.

**Ba phạm vi truy xuất khác nhau:**

| Nhu cầu | Bộ lọc hợp lý |
| --- | --- |
| Chỉ nhớ nội dung trong C1 | Tenant + quyền user + conversation C1. |
| Nhớ sở thích chung của người dùng qua các hội thoại | Tenant + user + loại ghi nhớ được cho phép dùng liên hội thoại. |
| Tìm tài liệu kiến thức của cả tổ chức | Tenant + ACL của tài liệu; không tự coi mọi tài liệu là riêng của user. |

Không phải mọi ứng dụng đều cần chia sẻ bộ nhớ ngữ nghĩa qua nhiều cuộc trò chuyện. Nếu cho phép nhớ xuyên hội thoại, **phải có chính sách sản phẩm và quyền riêng tư rõ ràng**. Việc C1 và C2 có cùng userId không tự quyết định dữ liệu cá nhân từ C1 được đưa vào prompt C2.

**Quan trọng:** `VectorStoreChatMemoryAdvisor` hoặc retriever chỉ bổ sung ngữ cảnh nếu ứng dụng cấu hình chúng. Một `conversationId` nằm trong context không tự động lọc tài liệu vector theo quyền; Advisor/retriever phải áp dụng filter đúng nguồn tin cậy.

Vector Store tìm theo độ tương đồng, có thể bỏ sót kết quả, đưa thông tin cũ hoặc xung đột với trạng thái hiện hành. Không dùng truy xuất ngữ nghĩa làm nguồn chuẩn cho quyền sở hữu, trạng thái tài khoản hay dữ liệu cần cập nhật tuyệt đối chính xác.

## 14. Xóa, lưu trữ và thời hạn giữ dữ liệu

Khi người dùng xóa C1, chỉ gọi `chatMemory.clear(memoryKey)` có thể chưa xóa tất cả dữ liệu liên quan.

Cần xem xét:

- **Catalog:** ẩn hoặc xóa bản ghi C1 theo chính sách.
- **ChatMemoryRepository:** xóa phần lịch sử được lưu cho memoryKey.
- **Kho lịch sử hiển thị:** xóa các bản ghi tin nhắn dài hạn nếu có.
- **Vector Store:** xóa các vector/embedding phát sinh từ hội thoại khi cần.
- **Cache, file, log và backup:** áp dụng chính sách retention/xóa theo khả năng kỹ thuật và quy định.
- **Các phiên đang xử lý:** không cho request cũ ghi lại message sau khi C1 bị xóa; cần đồng bộ trạng thái hoặc kiểm tra phiên bản trước khi commit.

### 14.1. Thứ tự thao tác và lỗi giữa chừng

Xóa catalog và xóa repository có thể thuộc hai hệ lưu trữ khác nhau. Nếu một bước thất bại, cần cơ chế retry, outbox hoặc workflow đảm bảo eventual consistency theo chính sách, đặc biệt khi có Vector Store.

Một chiến lược là **đánh dấu hội thoại đang xóa**, chặn mọi lượt mới, sau đó xóa dữ liệu ở các kho liên quan và ghi nhận kết quả. Khi hoàn tất, không tái sử dụng ID đã xóa cho một hội thoại khác.

### 14.2. Archive không đồng nghĩa delete

Archive thường chỉ đổi trạng thái hiển thị hoặc quyền ghi. Nếu sản phẩm cho phép “khôi phục từ lưu trữ”, nên giữ ID và ánh xạ memoryKey. Nếu chính sách retention buộc xóa message sau một thời hạn, cần thông báo rõ việc khôi phục lại hội thoại có thể không còn đủ ngữ cảnh.

## 15. Kiểm thử thiết kế conversationId

Có hai nhóm kiểm thử độc lập:

- **Kiểm thử định danh và phân quyền** ở catalog/service.
- **Kiểm thử phân vùng dữ liệu** ở ChatMemory/Repository.

### 15.1. Kiểm thử memory isolation không cần LLM

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIdentityMemoryTest {

    @Test
    void oneUserCanHaveSeveralIndependentConversations() {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String conversationA = "tenant-1:conversation-A";
        String conversationB = "tenant-1:conversation-B";

        memory.add(
                conversationA,
                List.of(new UserMessage(
                        "Tôi đang học ChatMemory")));

        memory.add(
                conversationB,
                List.of(new UserMessage(
                        "Tôi đang học Spring Security")));

        assertEquals(1, memory.get(conversationA).size());
        assertEquals(1, memory.get(conversationB).size());

        assertEquals(
                "Tôi đang học ChatMemory",
                memory.get(conversationA).get(0).getText());

        assertEquals(
                "Tôi đang học Spring Security",
                memory.get(conversationB).get(0).getText());

        assertTrue(
                memory.get("tenant-1:conversation-C").isEmpty());
    }
}
~~~

Test này chứng minh **khóa khác nhau trả về lịch sử khác nhau** với một ChatMemory. Nó **không chứng minh quyền truy cập**, vì test gọi trực tiếp API bộ nhớ mà không qua catalog.

### 15.2. Kiểm thử phân quyền ở service

Dùng một catalog giả hoặc repository nghiệp vụ kiểm thử có các bản ghi:

~~~text
T1 / U1 / C1 -> memoryKey t:T1:c:C1
T1 / U1 / C2 -> memoryKey t:T1:c:C2
T1 / U2 / C3 -> memoryKey t:T1:c:C3
T2 / U1 / C4 -> memoryKey t:T2:c:C4
~~~

Kịch bản cần xác minh:

| Người gọi | ID yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| T1/U1 | C1 | Được phép nếu trạng thái ACTIVE. |
| T1/U1 | C2 | Được phép; độc lập với C1. |
| T1/U1 | C3 | Bị từ chối trước khi gọi ChatClient. |
| T1/U1 | C4 | Bị từ chối vì sai tenant. |
| T2/U1 | C4 | Được phép theo quyền thuộc T2. |
| T1/U1 | ID không tồn tại | Không tìm thấy, không tạo memory mới ngầm định. |

Trong kiểm thử service, có thể dùng **mock ChatClient hoặc một cổng gọi AI** và xác nhận khi truy cập không hợp lệ thì không xảy ra lời gọi mô hình hoặc Memory Advisor. Đây là kiểm thử khác với kiểm tra ChatMemory in-memory ở trên.

### 15.3. Kiểm thử vòng đời

1. Tạo C1, ghi một lượt, mở lại C1 và kiểm tra tiếp nối đúng bộ nhớ.
2. Tạo C2 cho cùng user, xác minh C2 không chứa C1.
3. Khởi động lại ứng dụng với JDBC, lấy C1 từ catalog và đọc đúng lịch sử còn được lưu.
4. Mở C1 ở hai tab, gửi đồng thời và xác minh chính sách tránh lost update.
5. Archive C1, kiểm tra quyền đọc/ghi theo chính sách.
6. Xóa C1, xác nhận không truy xuất lại được và không tái sử dụng ID.
7. Kiểm tra tenant khác không thể đọc C1 dù biết ID.
8. Nếu có Vector Store, kiểm tra ACL và dữ liệu cũ bị xử lý theo chính sách.

## 16. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Hai cuộc trò chuyện của một user bị trộn lịch sử | Lấy userId làm conversationId. | Mỗi cuộc trò chuyện một ID, ánh xạ owner riêng. |
| Bot quên ngay câu trước | Tạo UUID mới cho mỗi tin nhắn hoặc mỗi request. | Tạo ID khi tạo hội thoại, dùng lại ở mọi lượt. |
| Người dùng khác đọc được hội thoại | Đưa ID client gửi thẳng vào Memory Advisor mà không kiểm tra quyền. | Kiểm tra tenant/owner/membership trước khi truy xuất. |
| Sau logout/login không tìm lại hội thoại | Chỉ lưu ID trong RAM/local state tạm, không có catalog bền vững. | Lưu metadata hội thoại theo tài khoản, xác thực lại khi mở. |
| Mở đúng ID nhưng lịch sử rỗng sau restart | Repository chỉ lưu trong RAM hoặc DB/schema bị đổi. | Dùng repository bền vững, kiểm tra datasource và ID. |
| Mở C1 nhưng thấy nội dung C2 | Frontend dùng một biến currentConversationId toàn cục khi có nhiều tab. | Định tuyến ID theo route/request cụ thể. |
| `get(id)` vẫn rỗng dù ID đúng | Chưa gắn Memory Advisor, chưa ghi dữ liệu, đã clear hoặc cửa sổ cắt bớt. | Kiểm tra ChatMemory/Repository và trạng thái dữ liệu. |
| Chuyển từ QUICK sang DEEP thì bot quên | Hai ChatClient dùng memoryKey/repository khác nhau. | Quyết định chính sách chia sẻ ngữ cảnh rồi định tuyến nhất quán. |
| Hội thoại bị mất lượt khi hai tab nhắn đồng thời | Read–modify–saveAll gây lost update. | Tuần tự hóa theo ID, versioning hoặc append-only log. |
| Dữ liệu của user khác xuất hiện trong RAG | Truy vấn Vector Store không lọc tenant/ACL. | Áp dụng filter từ nguồn quyền đã xác minh. |
| Xóa C1 nhưng mô hình vẫn truy xuất chi tiết cũ | Vector Store hoặc kho lịch sử khác chưa xóa. | Đồng bộ chính sách xóa trên các kho. |
| Memory Advisor báo thiếu ID | Không truyền `MemoryAdvisor.CONVERSATION_ID` trên từng request. | Luôn truyền khóa đã xác thực qua `.advisors(a -> a.param(...))`. |

### 16.1. Thứ tự chẩn đoán hợp lý

~~~text
[1] User đã được xác thực chưa?
[2] conversationId nào được gửi lên API?
[3] Catalog có hội thoại đó, thuộc đúng tenant/user không?
[4] memoryKey sau phân quyền là gì?
[5] ChatClient/Memory Advisor có nhận memoryKey đó không?
[6] ChatMemoryRepository có message theo key không?
[7] Chính sách cửa sổ có giữ phần lịch sử cần dùng không?
[8] Prompt thực tế có được bổ sung ngữ cảnh không?
[9] Có xung đột đồng thời, retry hoặc dữ liệu từ Vector Store không?
~~~

Khi debug production, không log toàn bộ prompt và message. Chỉ ghi các số đo, loại lỗi và ID tương quan đã được làm mờ theo chính sách. Bản thân conversation ID không nên được xem là bí mật đủ để phân quyền.

## 17. Chi phí, hiệu năng và quyền riêng tư

### 17.1. Chi phí mô hình

Mỗi hội thoại có thể dài dần theo thời gian. `conversationId` giúp **chọn đúng lịch sử**, nhưng không quyết định số message hay token được gửi. `MessageWindowChatMemory.maxMessages(20)` giới hạn theo số message, không phải 20 token hay 20 lượt trao đổi.

Để kiểm soát chi phí cần đo:

| Thành phần | Chỉ số gợi ý |
| --- | --- |
| Lịch sử ChatMemory | Số message và kích thước nội dung được chọn. |
| ChatModel | Token đầu vào/đầu ra, độ trễ, tỷ lệ lỗi. |
| ChatMemoryRepository | Số lần đọc/ghi, latency, kích thước dữ liệu lưu. |
| Vector Store | Truy vấn embedding, topK, kết quả trùng/lỗi thời. |
| Nhiều cuộc hội thoại | Số lượng thread/người dùng và retention. |
| Đồng thời | Số xung đột/ghi lặp theo cùng conversation ID. |

Lưu nhiều hội thoại trong catalog không có nghĩa phải gửi tất cả hội thoại đó vào prompt mỗi lần. Thông thường chỉ lấy đúng **hội thoại hiện hành**, và chỉ mở rộng sang bộ nhớ ngữ nghĩa liên hội thoại khi có chính sách rõ ràng.

### 17.2. Quyền riêng tư

Cần tránh đưa email, số điện thoại hoặc dữ liệu bí mật vào ID vì ID thường xuất hiện trong route, log và telemetry. Metadata hội thoại, message, vector và backup cần có thời hạn giữ và chính sách xóa.

Nếu ứng dụng có chức năng chia sẻ hội thoại, cần mô hình **phân quyền dựa trên membership/role**, ghi nhận ai có quyền và khi nào quyền được thu hồi. Không biến thao tác chia sẻ thành việc gửi một conversation ID qua URL rồi xem người có link luôn được phép truy cập, trừ khi đã thiết kế rõ cơ chế share token có scope và thời hạn độc lập.

## 18. Lưu ý nâng cấp: Session Memory

Tài liệu Spring AI 2.1.0 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` **deprecated**, có lộ trình loại bỏ ở 3.0.0; hướng mới là **Session Memory**.

Trong Session Memory, hội thoại được lưu theo log sự kiện và prompt được tạo từ view của log. Cách thiết kế **định danh ổn định** và **kiểm tra quyền sở hữu** vẫn còn nguyên giá trị:

| Thiết kế nghiệp vụ | Chat Memory | Session Memory |
| --- | --- | --- |
| ID công khai của cuộc hội thoại | `conversationId` do ứng dụng quản lý | ID vẫn do ứng dụng quản lý. |
| Khóa truyền cho Advisor | `MemoryAdvisor.CONVERSATION_ID` / `ChatMemory.CONVERSATION_ID` ở API tương ứng | `MemoryAdvisor.CONVERSATION_ID` hoặc helper session tương ứng. |
| Dữ liệu lưu theo ID | `ChatMemoryRepository` | `SessionRepository`. |
| Lấy ngữ cảnh hiện hành | `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` theo contract mới. |
| Bảo vệ user/tenant | Logic catalog/authorization của ứng dụng | Vẫn bắt buộc. |

Vì repository/session mới có thể dùng schema và vòng đời lưu trữ khác, **đổi dependency không tự di chuyển dữ liệu hội thoại cũ**. Nếu cần giữ lịch sử, lập kế hoạch migration dữ liệu và ánh xạ ID được kiểm thử, không chỉ sửa tên key trong source code.

Đối với module đang học, bạn cần hiểu hợp đồng `ChatMemory` cùng Memory Advisor hiện hữu; khi phát triển ứng dụng mới hãy đối chiếu hướng Session Memory và chính sách phiên bản mà dự án sử dụng.

## 19. Bài tập thực hành tổng hợp

**Bối cảnh:** xây dựng chức năng “Lịch sử hội thoại” cho trợ lý học Spring AI với một tài khoản có thể tạo nhiều cuộc trò chuyện.

### Yêu cầu

1. Thiết kế bảng `app_conversation` gồm public ID, tenant ID, owner ID, memoryKey, title và status.
2. Tạo `POST /api/conversations`; mỗi lần tạo trả UUID mới, nhưng cùng hội thoại luôn giữ nguyên ID qua các lượt.
3. Tạo hai hội thoại A và B cho một người dùng. Ở A gửi “Tôi học ChatMemory”, ở B gửi “Tôi học JDBC”.
4. Dùng `ChatMemory.get` hoặc kiểm tra repository để chứng minh lịch sử A/B không bị trộn.
5. Xây `POST /api/conversations/{id}/messages` kiểm tra user/tenant trước khi chuyển memoryKey vào ChatClient.
6. Tạo người dùng thứ hai, thử truy cập A bằng ID biết trước và chứng minh bị từ chối **trước** khi truy xuất memory.
7. Mở cùng A ở hai tab; gửi hai request song song và trình bày hoặc triển khai giải pháp đảm bảo thứ tự ghi.
8. Đổi từ in-memory sang JDBC có lưu trữ bền vững, restart và mở lại A bằng cùng ID để xác minh tiếp nối.
9. Thử thay đổi `maxMessages`, xác định giới hạn cửa sổ không phải giới hạn token.
10. Tùy chọn: thêm Vector Store, kiểm tra điều kiện lọc tenant/user/conversation và chính sách dùng bộ nhớ liên hội thoại.
11. Thiết kế thao tác archive và delete; giải thích dữ liệu nào cần xóa ngoài ChatMemoryRepository.

### Tiêu chí hoàn thành

- Mỗi hội thoại có một **ID duy nhất và ổn định**; user có thể sở hữu nhiều ID.
- User/tenant được xác minh **trước** khi Memory Advisor hoặc repository đọc lịch sử.
- Một ChatClient có thể xử lý nhiều hội thoại nhờ tham số `CONVERSATION_ID` theo request.
- Có thể mở lại đúng hội thoại từ thiết bị khác bằng metadata và repository bền vững.
- Hiểu rõ các giới hạn về cửa sổ, chi phí token, lưu trữ dài hạn, truy xuất ngữ nghĩa và request đồng thời.

## 20. Câu hỏi tự kiểm tra

**1. Dùng userId làm conversationId có phù hợp khi một user có nhiều cuộc trò chuyện không?**

Không. Mọi thread của user sẽ dùng cùng khóa, gây trộn lịch sử. Mỗi cuộc trò chuyện cần ID riêng và được ánh xạ với userId trong catalog.

**2. Vì sao UUID chưa đủ để bảo mật hội thoại?**

UUID chỉ là định danh khó đoán, có thể bị lộ. Backend vẫn phải kiểm tra người gọi có quyền đọc/ghi ID đó trong tenant hiện hành.

**3. Tại sao tạo UUID mới cho mỗi request khiến bot “quên” câu trước?**

Vì Memory Advisor lấy lịch sử theo khóa. ID mới dẫn tới một không gian bộ nhớ mới, khác với các lượt trước.

**4. Một user có C1 và C2, ChatClient có phải tạo hai bean riêng không?**

Không. Một bean ChatClient có thể phục vụ nhiều cuộc hội thoại. Chọn hội thoại bằng tham số conversation ID được truyền theo từng lời gọi.

**5. Lưu conversationId trong database rồi thì đã bảo đảm khôi phục lịch sử sau restart chưa?**

Chưa. Kho message cũng phải được lưu bền vững và ứng dụng phải kết nối lại đúng repository/schema. Nếu in-memory repository mất dữ liệu thì catalog chỉ còn metadata.

**6. `MemoryAdvisor.CONVERSATION_ID` có tự động giới hạn quyền đọc dữ liệu không?**

Không. Nó chỉ là khóa định tuyến bộ nhớ. Phân quyền do backend và chính sách storage/retrieval đảm nhiệm.

**7. Hai tab cùng dùng C1 có sai không?**

Không. Đó là cùng một cuộc hội thoại. Tuy nhiên, các lượt nhắn đồng thời cần chính sách thứ tự hoặc xử lý xung đột để tránh lost update.

**8. Vì sao maxMessages=20 không có nghĩa là 20 lượt chat hoặc 20 token?**

Vì đơn vị của cửa sổ là **message**; một lượt có thể gồm nhiều message và một message có thể có nhiều token.

**9. Khi cần nhớ chi tiết từ C1 trong C2, có nên truy vấn toàn bộ hội thoại của user không?**

Không mặc định. Cần chính sách rõ về bộ nhớ liên hội thoại, lọc quyền, giảm trùng và giới hạn ngữ cảnh. Vector Store hỗ trợ tìm theo nghĩa nhưng không đảm bảo luôn đúng và mới nhất.

**10. Xóa hội thoại có đồng nghĩa xóa tất cả dữ liệu liên quan không?**

Không nếu dữ liệu còn ở Vector Store, kho lịch sử đầy đủ, backup hay log. Cần kế hoạch xóa trên tất cả nguồn liên quan theo chính sách.

**11. Định danh hội thoại thay đổi thế nào khi chuyển sang Session Memory?**

Khái niệm ID ổn định và quyền sở hữu không thay đổi. API Advisor/repository/session có thể đổi; cần kiểm tra migration và cách ánh xạ dữ liệu cũ.

## 21. Ghi nhớ cốt lõi

**`conversationId` định danh một cuộc hội thoại, không định danh người dùng.** Một người dùng có thể có nhiều ID; mọi lượt của cùng hội thoại phải dùng lại ID đó. Backend quản lý ánh xạ ID với owner/tenant, kiểm tra quyền trước khi đọc bộ nhớ, sau đó truyền memoryKey đã xác thực vào Memory Advisor của ChatClient.

Khi thiết kế cho nhiều người dùng, nhiều tab hoặc nhiều ChatClient, hãy tách rõ **identity**, **authorization**, **storage** và **context selection**. Cùng một ID không bảo đảm dữ liệu bền vững, không tạo quyền truy cập, không ngăn ghi đồng thời, cũng không tự tìm lại thông tin đã bị loại khỏi cửa sổ. Những trách nhiệm đó thuộc về catalog, repository, chính sách bộ nhớ, hạ tầng và logic ứng dụng.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository, cửa sổ message, Conversation ID và Memory Advisor.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): cách truyền `MemoryAdvisor.CONVERSATION_ID` qua `ChatClient`.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): tham số Advisor theo yêu cầu, các cách cấu hình ChatClient.
- [Spring AI — Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): thay đổi API và lộ trình Session Memory.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): cách chuyển memory API và giữ ngữ cảnh theo session.
