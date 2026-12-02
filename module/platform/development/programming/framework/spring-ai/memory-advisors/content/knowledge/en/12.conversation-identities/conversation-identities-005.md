# Kiểm tra quyền khi tiếp tục, liệt kê hoặc xóa hội thoại

## 1. Mục tiêu bài học

Một trợ lý AI lưu lịch sử theo `conversationId` có thể phục vụ nhiều học viên. Người dùng A có cuộc trò chuyện về Spring Boot với ID `9d48...`; người dùng B có cuộc trò chuyện khác. Nếu ứng dụng cho phép B gửi ID của A rồi lấy lịch sử, tiếp tục chat hoặc xóa chat đó, dữ liệu của A có thể bị lộ hoặc bị thay đổi.

Trong Spring AI, các phương thức `ChatMemory.get(id)`, `ChatMemory.add(id, ...)`, `ChatMemory.clear(id)` và `ChatMemoryRepository.findByConversationId(id)` dùng **ID được cung cấp để chọn lịch sử**. Chúng không phải là hệ thống phân quyền theo tài khoản. Vì vậy, **ứng dụng phải xác minh người dùng hiện tại được phép làm thao tác cụ thể với cuộc trò chuyện đó trước khi truy cập ChatMemory/Repository hoặc gọi ChatClient có Memory Advisor**.

Bài thuộc chương **Định danh hội thoại** của module **SPRING_AI_MEMORY_ADVISORS**. Sau khi học, bạn có thể:

- Phân biệt **định danh hội thoại**, **danh tính người dùng**, **phạm vi tenant** và **quyền truy cập**.
- Xác định quyền cần kiểm tra khi **tiếp tục**, **liệt kê** và **xóa** hội thoại.
- Tránh lỗ hổng truy cập đối tượng trực tiếp không an toàn (IDOR/BOLA) khi client thay đổi conversation ID.
- Tách kho lưu thông điệp `ChatMemoryRepository` khỏi kho metadata/quyền sở hữu do ứng dụng quản lý.
- Viết lớp service đặt kiểm tra quyền trước khi gọi `ChatClient`, `ChatMemory` hoặc repository.
- Đánh giá việc xóa dữ liệu khỏi transcript, cache, bản tóm tắt và Vector Store; xử lý đồng thời, token, chi phí và tính nhất quán.

Các ví dụ chính dùng API `ChatMemory`/`ChatMemoryRepository` và `MessageChatMemoryAdvisor` của Spring AI 1.x. Với Spring AI 2.1+, nhóm API này được đánh dấu deprecated theo hướng chuyển sang **Session Memory**, nhưng nguyên tắc kiểm tra quyền ở tầng ứng dụng vẫn áp dụng.

## 2. Conversation ID trả lời câu hỏi nào?

Hãy xem bốn khái niệm khác nhau:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **User ID** | `user-17` | Ai đang đăng nhập? |
| **Tenant ID** | `school-a` | Người dùng thuộc tổ chức/phạm vi dữ liệu nào? |
| **Conversation ID** | `d7d4c7e7-...` | Đang thao tác với chuỗi hội thoại nào? |
| **Permission** | `READ`, `WRITE`, `DELETE` | Người này được làm gì với hội thoại đó? |

`conversationId` là **khóa để chọn dữ liệu**, không phải bằng chứng sở hữu. Nếu API của bạn chỉ kiểm tra “ID này có tồn tại” rồi cho truy cập, một người biết hoặc đoán được ID của người khác có thể đọc, sửa hay xóa tài nguyên.

Điều này thuộc nhóm lỗi **IDOR** (Insecure Direct Object Reference), thường được mô tả trong API dưới tên **BOLA** (Broken Object Level Authorization).

Ví dụ lỗi:

~~~http
GET /api/conversations/1001/messages
Authorization: Bearer <token-cua-user-B>
~~~

Nếu cuộc trò chuyện `1001` thuộc user A, việc user B thay đường dẫn từ `1002` sang `1001` không được phép giúp B xem nội dung của A.

**ID dạng UUID ngẫu nhiên giúp khó đoán hơn nhưng không thay thế kiểm tra quyền.** ID rò rỉ qua link, log, ảnh chụp hoặc hệ thống bên thứ ba vẫn có thể bị sử dụng nếu server chỉ dựa vào sự bí mật của ID.

## 3. Ba thao tác, ba câu hỏi phân quyền

Một ứng dụng trợ lý có giao diện “Danh sách cuộc trò chuyện” thường cung cấp các hành động sau:

| Thao tác | API ví dụ | Quyền cần xác nhận | Nguy cơ nếu bỏ qua |
|---|---|---|---|
| **Tiếp tục** | `POST /api/conversations/{id}/messages` | Được **ghi/tham gia** cuộc trò chuyện; trạng thái còn hoạt động | Đọc lịch sử A qua Advisor và ghi thêm message vào A |
| **Liệt kê** | `GET /api/conversations` | Chỉ nhìn thấy các cuộc trò chuyện được cấp quyền | Lộ ID, tiêu đề, thời gian, metadata, lịch sử của tài khoản khác |
| **Xóa** | `DELETE /api/conversations/{id}` | Được **xóa** cuộc trò chuyện đó | Xóa dữ liệu của người khác hoặc xóa nhầm tài nguyên tổ chức |

Một chính sách ví dụ cho hệ thống có chia sẻ hội thoại:

| Vai trò đối với một conversation | Xem nội dung | Tiếp tục/ghi | Liệt kê trong danh sách cá nhân | Xóa |
|---|---|---|---|---|
| Chủ sở hữu (owner) | Có | Có | Có | Có |
| Cộng tác viên được cấp quyền ghi | Có | Có | Có nếu chính sách cho phép | Không mặc định |
| Người được cấp quyền xem | Có | Không | Có nếu chính sách cho phép | Không |
| Người cùng tenant nhưng không có quyền | Không | Không | Không | Không |
| Người ở tenant khác | Không | Không | Không | Không |

Đây là **chính sách minh họa**, không phải phân quyền có sẵn của Spring AI. Ứng dụng thực tế có thể có quyền `ADMIN_DELETE`, `SHARE`, `EXPORT` hoặc quy định giữ dữ liệu bắt buộc. Quyền phải xuất phát từ nghiệp vụ và được kiểm tra thống nhất ở các API.

### Xác thực không thay cho phân quyền

- **Xác thực (authentication)**: yêu cầu được gửi bởi một người dùng đã đăng nhập.
- **Phân quyền (authorization)**: người dùng đã đăng nhập có được thực hiện hành động **này** trên cuộc trò chuyện **này** hay không.

Một request có JWT hợp lệ vẫn phải bị từ chối nếu người dùng đó không được phép thao tác với conversation ID đã yêu cầu.

## 4. Kiến trúc đề xuất: tách ownership khỏi ChatMemory

`ChatMemoryRepository` của Spring AI lưu và truy xuất danh sách thông điệp theo conversation ID. Các phương thức cơ bản của API truyền thống gồm:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

Giao diện này **không có đối số `userId` hay `tenantId` để tự xác minh quyền sở hữu**. Vì vậy, nên lưu metadata/quyền truy cập ở một kho riêng do ứng dụng kiểm soát.

Ví dụ cấu trúc bảng quản lý:

~~~text
conversation_registry
  id                  UUID / String (conversation ID)
  tenant_id           String
  owner_user_id       String
  title               String
  status              ACTIVE | DELETING | DELETED
  created_at          Timestamp
  updated_at          Timestamp
  version             Number (tùy chọn cho optimistic locking)

conversation_grant
  conversation_id     String
  tenant_id           String
  user_id             String
  permission          READ | WRITE | DELETE
~~~

Một lần gọi có thể đi theo luồng:

~~~mermaid
flowchart TD
    R["Request từ client<br/>conversationId"] --> AU["Xác thực người gọi"]
    AU --> ID["Actor = userId + tenantId<br/>từ thông tin đã xác thực"]
    ID --> AC{"Kiểm tra quyền và trạng thái<br/>trong conversation_registry"}
    AC -->|Không được phép| DENY["Từ chối; không đọc ChatMemory"]
    AC -->|Được phép| OP["Thực hiện thao tác"]
    OP --> MEM["ChatMemory / ChatMemoryRepository"]
    OP --> CLI["ChatClient + Memory Advisor"]
    MEM --> OUT["Kết quả đã được kiểm soát"]
    CLI --> OUT
~~~

**Quyền phải được kiểm tra trước khi Advisor chạy**, bởi Memory Advisor có thể đã đọc lịch sử từ repository ngay khi xử lý request. Không chờ mô hình trả lời rồi mới xác định người gọi có quyền hay không.

### Những dữ liệu cần tách biệt

`conversation_registry` là nguồn sự thật về owner, tenant, quyền và trạng thái hội thoại. `ChatMemoryRepository` là nguồn thông điệp phục vụ ngữ cảnh. Nếu cần giữ **toàn bộ transcript** cho người dùng hoặc nghiệp vụ, hãy có chính sách lưu trữ riêng: `MessageWindowChatMemory` có thể loại các message cũ theo `maxMessages`.

Ngoài ra, bộ nhớ ngữ nghĩa qua Vector Store phải lưu thông tin owner/tenant và kiểm tra quyền khi truy xuất; không được lấy tài liệu của tenant khác chỉ vì vector tương đồng với câu hỏi.

## 5. Lấy danh tính người gọi từ nguồn đáng tin cậy

Ứng dụng Spring Boot có thể sử dụng Spring Security Resource Server để xác minh JWT. Trong ví dụ dưới, `sub` của token đã được xác minh là `userId` và claim `tenant_id` được hệ thống xác thực phát hành.

~~~java
import org.springframework.security.oauth2.jwt.Jwt;

public record Actor(String tenantId, String userId) {

    public static Actor fromVerifiedJwt(Jwt jwt) {
        if (jwt == null) {
            throw new IllegalArgumentException("Authentication is required");
        }

        String userId = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (userId == null || userId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing verified identity claims");
        }

        return new Actor(tenantId, userId);
    }
}
~~~

**Điều kiện quan trọng:** ví dụ chỉ đúng khi Spring Security đã **xác minh chữ ký, issuer, audience/thời hạn theo cấu hình áp dụng** và ứng dụng tin tưởng nguồn phát hành `tenant_id`. Tên claim có thể khác ở hệ thống của bạn; đừng tự tin tưởng một `tenantId` do client gửi trong body/header.

Ví dụ đầu vào **không đáng tin để quyết định quyền**:

~~~json
{
  "conversationId": "conversation-of-user-A",
  "userId": "user-A",
  "tenantId": "school-A",
  "message": "Tiếp tục cuộc trò chuyện này"
}
~~~

Nếu user B tự điền `userId` và `tenantId` của A, server không được sử dụng hai giá trị đó làm danh tính người gọi. Thông tin người gọi cần lấy từ `Authentication`/principal đã được xác thực.

## 6. Xây lớp phân quyền ở tầng ứng dụng

Để tập trung vào nguyên tắc, ví dụ khai báo một **hợp đồng ứng dụng**; `ConversationDirectory` và `ConversationAccess` dưới đây là các interface bạn tự triển khai bằng JPA/JDBC/nguồn phân quyền phù hợp, **không phải class có sẵn trong Spring AI**.

~~~java
import java.util.List;

public enum Permission {
    READ, WRITE, DELETE
}

public record ConversationSummary(
    String id, String title, String status
) {}

public interface ConversationAccess {

    // Từ chối nếu không có quyền hoặc status không còn ACTIVE.
    void requireActivePermission(
        Actor actor, String conversationId, Permission permission
    );

    // Chỉ trả các cuộc trò chuyện actor được phép xem.
    List<ConversationSummary> listVisible(
        Actor actor, int limit
    );

    // Kiểm tra quyền DELETE và chuyển ACTIVE -> DELETING
    // trong một thao tác DB có điều kiện.
    void markDeletingIfAuthorized(
        Actor actor, String conversationId
    );

    void markDeleted(String conversationId);
}
~~~

Trong Java thực tế, mỗi `public` top-level type ở ví dụ trên cần đặt vào tệp riêng cùng tên; có thể thay bằng các nested type để minh họa trong một tệp. Các lời gọi tới interface là ý tưởng cho tầng nghiệp vụ, chưa phải bộ CRUD hoạt động nếu bạn chưa viết implementation.

Quy tắc quan trọng của implementation:

1. Xác định actor từ nguồn tin cậy.
2. Tìm cuộc trò chuyện bằng `conversationId` **cùng tenant**.
3. Kiểm tra owner hoặc grant dành cho actor và **quyền thao tác yêu cầu**.
4. Kiểm tra trạng thái `ACTIVE`.
5. Chỉ sau đó gọi `ChatMemory`, repository hoặc ChatClient.
6. Với thao tác thay đổi trạng thái, cần kiểm soát concurrent request để tránh quyền đã được kiểm tra nhưng dữ liệu đã bị xóa hoặc thu hồi.

### Truy vấn SQL có kiểm tra owner

Đây là ví dụ cho chính sách **chỉ owner được tiếp tục**; nếu hỗ trợ cộng tác viên, bổ sung kiểm tra grant tương ứng:

~~~sql
SELECT id, tenant_id, owner_user_id, status
FROM conversation_registry
WHERE id = :conversationId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
~~~

Dùng tham số SQL được bind bởi JDBC/JPA; không nối giá trị người dùng trực tiếp vào câu SQL. Truy vấn trên chỉ chứng minh quyền theo **chính sách owner-only** của ví dụ. Với hệ có `conversation_grant`, kiểm tra quyền `READ/WRITE/DELETE` riêng.

## 7. Tiếp tục hội thoại: kiểm tra quyền trước ChatClient

Ở API tiếp tục, client cung cấp conversation ID và tin nhắn; server xác thực actor, kiểm tra `WRITE`, sau đó mới gửi request cho ChatClient với `ChatMemory.CONVERSATION_ID`.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ConversationAccess access;
    private final ChatClient chatClient;
    private final ChatMemory chatMemory;

    public ConversationService(
            ConversationAccess access,
            ChatClient chatClient,
            ChatMemory chatMemory) {
        this.access = access;
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
    }

    public String continueConversation(
            Actor actor, String conversationId, String userText) {

        if (userText == null || userText.isBlank()) {
            throw new IllegalArgumentException("Message must not be blank");
        }

        // Bắt buộc trước mọi thao tác đọc/ghi lịch sử qua Advisor.
        access.requireActivePermission(actor, conversationId, Permission.WRITE);

        return chatClient.prompt()
            .user(userText)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId
            ))
            .call()
            .content();
    }

    public java.util.List<ConversationSummary> listMine(Actor actor) {
        return access.listVisible(actor, 30);
    }

    public void deleteConversation(Actor actor, String conversationId) {
        // Chuyển trạng thái trước: ngăn các lượt mới dùng hội thoại này.
        access.markDeletingIfAuthorized(actor, conversationId);

        // Lệnh này xóa dữ liệu của conversationId khỏi ChatMemory.
        chatMemory.clear(conversationId);

        access.markDeleted(conversationId);
    }
}
~~~

Đoạn `deleteConversation` thể hiện **đường xóa cơ bản**. Trong hệ production, xóa transcript, Vector Store, cache, backup và metadata có thể nằm ở nhiều kho khác nhau; `markDeletingIfAuthorized` nên là thao tác bền vững có thể retry, và quy trình xóa phải xử lý tình huống `clear` hoặc các bước dọn dữ liệu thất bại. Không nên xem ba lệnh trên là một transaction nguyên tử xuyên nhiều kho.

`MessageChatMemoryAdvisor` phải được đăng ký trên chính bean `ChatClient` mà `ConversationService` nhận. Ví dụ cấu hình:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

### Vì sao không gọi ChatClient trước khi kiểm tra quyền?

Nếu gọi `chatClient.prompt().advisors(...).call()` trước, Memory Advisor có thể truy xuất các message riêng tư của cuộc trò chuyện A và đưa chúng vào prompt cho B. Dù controller có kiểm tra `WRITE` sau khi model trả lời rồi từ chối phản hồi, dữ liệu đã được truy xuất và có thể đã bị gửi tới dịch vụ mô hình.

**Đặt kiểm tra quyền tại ranh giới service trước lần gọi Advisor.** Nếu có nhiều đường đi (REST, WebSocket, stream, job, tool), cần bảo đảm tất cả đều qua cơ chế kiểm tra tương ứng.

## 8. Ví dụ controller: ID từ URL, actor từ Security principal

Ví dụ dưới giả định Spring Security đã cấu hình Resource Server và `@AuthenticationPrincipal Jwt` chứa token đã được xác minh:

~~~java
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ConversationService service;

    public ConversationController(ConversationService service) {
        this.service = service;
    }

    public record UserMessageRequest(String message) {}
    public record AnswerResponse(String answer) {}

    @PostMapping("/{id}/messages")
    public AnswerResponse continueChat(
            @PathVariable String id,
            @RequestBody UserMessageRequest request,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = Actor.fromVerifiedJwt(jwt);
        String answer =
            service.continueConversation(actor, id, request.message());
        return new AnswerResponse(answer);
    }

    @GetMapping
    public List<ConversationSummary> list(
            @AuthenticationPrincipal Jwt jwt) {
        return service.listMine(Actor.fromVerifiedJwt(jwt));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        service.deleteConversation(Actor.fromVerifiedJwt(jwt), id);
    }
}
~~~

Controller trên chỉ mô tả luồng thành công. Một ứng dụng đầy đủ cần cấu hình xác thực/authorization ở Spring Security, xử lý ngoại lệ thành HTTP status phù hợp, giới hạn đầu vào, phân trang, kiểm soát timeout và xử lý xóa có thể retry.

Để tránh lộ sự tồn tại của conversation ID, nhiều hệ thống trả cùng mã **404** cho “không tồn tại” và “không có quyền”, tùy chính sách bảo mật. `401` phù hợp cho trường hợp chưa xác thực; `403` có thể dùng khi muốn báo rõ người gọi đã xác thực nhưng không có quyền. Dù chọn kiểu phản hồi nào, **không được trả nội dung hội thoại trước khi kiểm tra quyền**.

## 9. Liệt kê hội thoại: không trả thẳng findConversationIds()

Phương thức `ChatMemoryRepository.findConversationIds()` trả về danh sách các ID mà repository biết. Nó **không nhận user ID hoặc tenant ID làm đối số phân quyền**.

Ví dụ nguy hiểm:

~~~java
@GetMapping("/api/conversations")
public List<String> listAll() {
    // Sai cho endpoint của người dùng thường: lộ ID của nhiều người.
    return chatMemoryRepository.findConversationIds();
}
~~~

Nếu backend dùng chung cho nhiều người dùng, kết quả có thể chứa các ID ngoài phạm vi của caller. Chỉ lọc ở UI là không đủ: response mạng đã chứa dữ liệu không được phép.

### Liệt kê từ kho metadata đã giới hạn theo actor

Ví dụ truy vấn cho danh sách thuộc owner, trong cùng tenant:

~~~sql
SELECT id, title, status, updated_at
FROM conversation_registry
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE'
ORDER BY updated_at DESC, id DESC
LIMIT :pageSize;
~~~

Đối với hệ có chia sẻ quyền, có thể bổ sung grants vào truy vấn; tuy nhiên phải bảo đảm người dùng chỉ thấy các cuộc trò chuyện họ được cấp quyền xem.

**Danh sách cũng là dữ liệu nhạy cảm:** ID, tiêu đề do người dùng đặt, thời điểm trao đổi và tên nhóm có thể tiết lộ thông tin. Chỉ trả DTO được phép hiển thị; không trả thẳng `Message` hay metadata nội bộ.

### Quy tắc phân trang và hiệu năng

- Dùng `pageSize` nhỏ với giới hạn tối đa do server ấn định.
- Dùng keyset/cursor pagination khi dữ liệu nhiều; cố định thứ tự để tránh trùng hoặc bỏ sót.
- Tạo index phù hợp trên `(tenant_id, owner_user_id, status, updated_at)`.
- Lưu ý danh sách có thể thay đổi khi có hội thoại mới, xóa hoặc được chia sẻ.
- Không cần gọi `findByConversationId` cho mọi ID chỉ để tạo một danh sách tiêu đề, trừ khi có lý do nghiệp vụ và đã kiểm tra quyền từng ID.

`findConversationIds()` có thể hữu ích cho tác vụ nội bộ được cấp quyền đặc biệt, nhưng không nên dùng trực tiếp làm API danh sách hội thoại của người dùng.

## 10. Xóa hội thoại: phân quyền và phạm vi dữ liệu

Xóa chat thường có ảnh hưởng lâu dài và có thể kéo theo nhiều nơi lưu:

| Nguồn dữ liệu | Có thể chứa gì? | Cần cân nhắc |
|---|---|---|
| `ChatMemory` / `ChatMemoryRepository` | Message đang được giữ cho Advisor | `chatMemory.clear(id)` hoặc `repository.deleteByConversationId(id)` |
| Kho transcript riêng | Toàn bộ lịch sử UI, tệp đính kèm | Xóa/ẩn theo yêu cầu nghiệp vụ và chính sách retention |
| Bảng metadata và grants | Owner, title, status, quyền chia sẻ | Chặn thao tác mới, thu hồi quyền và đánh dấu trạng thái xóa |
| Vector Store | Embedding và đoạn văn rút từ cuộc trò chuyện | Xóa theo ID nguồn/tenant và mọi collection liên quan |
| Bản tóm tắt, cache, search index | Những thông tin được suy từ lịch sử | Hủy các bản sao và bản ghi có liên quan |
| Log, backup, audit | Bản ghi hoạt động và dữ liệu lưu trước đó | Xử lý theo chính sách bảo quản, thời hạn và yêu cầu pháp lý |

`chatMemory.clear(id)` chỉ xử lý bộ nhớ qua triển khai ChatMemory đó; **nó không tự xóa mọi bản sao** trong các kho transcript hoặc Vector Store. `deleteByConversationId(id)` ở repository truyền thống cũng chỉ xử lý phần lưu trữ của repository.

### Trình tự xóa an toàn

~~~mermaid
flowchart TD
    REQ["DELETE conversationId"] --> AUTH{"Xác thực + kiểm tra DELETE"}
    AUTH -->|Không hợp lệ| DENY["Từ chối trước khi xóa"]
    AUTH -->|Được phép| MARK["Đổi ACTIVE -> DELETING có điều kiện"]
    MARK --> BLOCK["Chặn resume/list mới theo trạng thái"]
    BLOCK --> CLEAN["Xóa ChatMemory và dữ liệu liên quan"]
    CLEAN --> CHECK{"Dọn dữ liệu thành công?"}
    CHECK -->|Có| DONE["Đánh dấu DELETED"]
    CHECK -->|Chưa| RETRY["Giữ DELETING và retry có kiểm soát"]
~~~

**Đổi trạng thái thành `DELETING` trước khi dọn dữ liệu** giúp chặn lượt chat mới trong quá trình xóa. Trạng thái này phải được thực thi ở mọi đường đọc/ghi, không chỉ ẩn nút trên giao diện.

Có thể dùng SQL để thực hiện thao tác đổi trạng thái và kiểm tra quyền trong **một** câu lệnh:

~~~sql
UPDATE conversation_registry
SET status = 'DELETING',
    updated_at = CURRENT_TIMESTAMP
WHERE id = :conversationId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
~~~

Nếu số dòng được cập nhật là **0**, không có conversation ACTIVE thuộc owner ở tenant đã kiểm tra; hãy từ chối yêu cầu hoặc áp dụng semantics idempotent có kiểm soát. Chính sách có collaborator/admin phải bổ sung điều kiện permission phù hợp.

### Tránh xóa khi request tiếp tục đang chạy

Một request có thể đã kiểm tra quyền `WRITE` rồi đang chờ mô hình trả lời đúng lúc một request `DELETE` đến. Nếu không kiểm soát race condition, Advisor có thể ghi message **sau khi** tác vụ xóa đã hoàn tất.

Để giải quyết, có thể dùng lock/lease theo conversation ID, kiểm tra trạng thái ngay trước ghi, hủy tác vụ đang chạy, version check hoặc một hàng đợi xử lý tuần tự theo conversation. Phương án cụ thể phụ thuộc repository và mức nhất quán yêu cầu. Kiểm tra quyền **một lần ở đầu request** là cần thiết nhưng chưa đủ cho tình huống xóa đồng thời.

## 11. Quyền khi sử dụng Advisor và Vector Store

`MessageChatMemoryAdvisor` dùng conversation ID trong advisor context:

~~~java
chatClient.prompt()
    .user("Tiếp tục bài học trước")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .call()
    .content();
~~~

**Giá trị trong Advisor context chỉ xác định lịch sử cần lấy.** Nó không tự kèm người sở hữu đã được xác thực; cũng không tự kiểm tra grant hoặc tenant. Bởi vậy, code phía ngoài phải xác minh `WRITE` hay `READ` trước khi gọi ChatClient.

Nếu ứng dụng có **Vector Store** cho bộ nhớ ngữ nghĩa, cần kiểm tra quyền ở cả hai tầng:

1. Quyền tiếp tục/đọc conversation khi dùng ChatMemory.
2. Quyền truy xuất tài liệu được nhúng từ lịch sử hoặc dữ liệu của tenant/user.

Ví dụ, một bản ghi vector có thể gắn metadata `tenant_id`, `conversation_id` và `owner_user_id`. Bộ lọc truy vấn phải được tạo từ **danh tính đã xác thực và các ID được cấp quyền**, không đơn thuần nhận biểu thức filter do client tự gửi.

**Vector similarity không phải authorization.** Một đoạn văn rất liên quan nhưng thuộc conversation của người khác phải bị loại ngay ở tầng truy xuất; không chờ mô hình tự quyết định có nên sử dụng hay không.

## 12. Kiểm thử phân quyền bằng ma trận tình huống

Hãy dựng hai người dùng A/B, hai tenant X/Y và ba hội thoại:

- `C1` thuộc A ở tenant X.
- `C2` thuộc B ở tenant X.
- `C3` thuộc B ở tenant Y.

Giả sử chỉ owner được WRITE/DELETE và không có grant chia sẻ. Ma trận kiểm thử:

| Actor | Thao tác | ID | Kết quả kỳ vọng |
|---|---|---|---|
| A / X | Tiếp tục | C1 | Cho phép; message chỉ ghi vào C1 |
| A / X | Tiếp tục | C2 | Từ chối trước khi gọi Advisor |
| A / X | Tiếp tục | C3 | Từ chối do khác tenant và owner |
| A / X | Liệt kê | — | Chỉ thấy C1 |
| B / X | Liệt kê | — | Chỉ thấy C2 |
| A / X | Xóa | C2 | Từ chối; dữ liệu C2 giữ nguyên |
| A / X | Xóa | C1 | Cho phép; trạng thái chuyển sang DELETING/DELETED |
| A / X | Tiếp tục | C1 đã xóa | Từ chối; không có message mới |
| B / Y | Tiếp tục | C3 | Cho phép |
| Người chưa đăng nhập | Bất kỳ | C1/C2/C3 | Từ chối do thiếu xác thực |

### Kiểm thử tự động có ý nghĩa

Trong bài tập, dùng service và repository thử nghiệm có lưu dữ liệu độc lập để chứng minh:

1. **Không gọi ChatClient** khi `requireActivePermission` từ chối `WRITE`.
2. **Không gọi `chatMemory.clear`** khi người dùng không có quyền DELETE.
3. **Danh sách không lộ tiêu đề/ID** của conversation khác, kể cả cùng tenant.
4. Thay conversation ID trong URL/body không vượt qua được phân quyền.
5. Khi xóa đã chuyển trạng thái, request mới không được tiếp tục; thử cả hai request chạy đồng thời.
6. Nếu hỗ trợ chia sẻ, quyền READ không tự cấp quyền WRITE hoặc DELETE.

Hạn chế chỉ kiểm tra response HTTP. Với test chống rò rỉ, còn cần xác nhận backend không thực hiện hành động nhạy cảm khi không đủ quyền.

## 13. Các lỗi thường gặp

| Hiện tượng | Lỗi gốc | Cách sửa |
|---|---|---|
| User B đọc được chat của A khi đổi ID | Chỉ kiểm tra ID tồn tại, thiếu kiểm tra owner/tenant | Áp dụng object-level authorization trước `ChatMemory.get`/Advisor |
| Danh sách hiển thị hội thoại của nhiều người | Trả trực tiếp `findConversationIds()` | Truy vấn từ kho metadata đã scope theo user/tenant |
| Người có quyền xem xóa được hội thoại | Dùng một quyền “có truy cập” chung | Tách READ, WRITE, DELETE |
| Xóa rồi vẫn thấy dữ kiện trong RAG | Chỉ xóa ChatMemory, không xóa vector/cache | Quản lý phạm vi xóa trên tất cả kho liên quan |
| Conversation đã xóa vẫn nhận message mới | Race giữa DELETE và request đang chạy | Đặt trạng thái DELETING, chặn ghi mới, xử lý cạnh tranh |
| Dùng ID `default` cho mọi user | Không tách cuộc trò chuyện | Sinh ID riêng, bảo đảm quyền và tenant |
| Quyền trong JWT không khớp dữ liệu hiện tại | Dựa hoàn toàn vào claim ownership đã cũ | Kiểm tra quyền/sở hữu hiện tại trong kho ứng dụng |
| Đã cấm ở giao diện nhưng API vẫn cho truy cập | Chỉ ẩn nút, không enforce server-side | Đặt kiểm tra trong service/data access |
| Dùng filter vector do client truyền | Client có thể bỏ/đổi filter tenant | Tạo filter ở server từ actor đã xác thực |
| Log để lộ conversation ID và nội dung | Ghi log request/prompt nguyên văn | Che/redact ID và tránh log thông tin nhạy cảm |

## 14. Chi phí, quyền riêng tư và tính nhất quán

**Quyền riêng tư:** lịch sử có thể chứa thông tin cá nhân hoặc nghiệp vụ. Mỗi thao tác đọc/ghi/xóa phải có kiểm soát theo actor, tenant, mục đích và quyền được cấp. Khi ghi audit, lưu tối thiểu các dữ liệu cần để điều tra thao tác, hạn chế lưu toàn văn message.

**Chi phí:** kiểm tra quyền thường cần thêm truy vấn tới kho metadata, nhưng đó là một phần bắt buộc của bảo vệ dữ liệu. Tối ưu bằng index và truy vấn đã scope thay vì bỏ bước kiểm tra. Khi Advisor lấy lịch sử hoặc RAG truy xuất nhiều đoạn văn, token và độ trễ của mô hình tăng; kiểm soát `maxMessages`, số tài liệu truy xuất và lượng token thực tế.

**Tính nhất quán:** quyền có thể bị thu hồi, người dùng đổi tenant, cuộc trò chuyện bị xóa hoặc chuyển chủ sở hữu. Các thao tác có thời gian xử lý dài (streaming, tool calling, xóa nhiều kho) cần xem xét trạng thái mới nhất tại những điểm quan trọng. Các thay đổi phải tránh tình huống một nơi đã đánh dấu DELETED nhưng nơi khác vẫn cho phép tiếp tục.

**Giới hạn bộ nhớ:** `MessageWindowChatMemory` giữ số message có giới hạn; repository bền vững không mặc nhiên lưu đầy đủ transcript. Nếu một hội thoại bị xóa, phải xác định liệu có bản tóm tắt/embedding từ phần lịch sử đã bị loại khỏi cửa sổ hay không để xử lý nhất quán.

## 15. Bài tập thực hành

### Bài tập A — Kiểm tra quyền tiếp tục

Tạo hai user A/B cùng tenant, mỗi người một conversation ID. Viết một `ConversationAccess` tối thiểu lưu owner trong database thử nghiệm. Gắn `MessageChatMemoryAdvisor` với `ChatClient`; lần đầu cho A nhắn tin vào C1, sau đó thử để B tiếp tục C1 bằng cách đổi ID.

**Đạt yêu cầu khi:** request B bị từ chối **trước** khi ChatClient/Advisor đọc thông điệp hoặc gọi mô hình. Đọc lại bộ nhớ C1 để xác nhận không có message mới từ B.

### Bài tập B — Danh sách và phân trang

Tạo mười hội thoại cho A và mười hội thoại cho B, cùng một repository ChatMemory. Viết endpoint `GET /api/conversations` trả tối đa năm mục mỗi trang từ kho metadata. Đăng nhập dưới A/B để kiểm tra không thấy tiêu đề và ID của nhau.

**Đạt yêu cầu khi:** dữ liệu trả về đúng phạm vi owner, có thứ tự ổn định và không dùng danh sách global `findConversationIds()` để xuất trực tiếp ra client.

### Bài tập C — Xóa và đua tranh

Cho A xóa C1 đồng thời một request khác đang tiếp tục C1. Đặt trạng thái `DELETING` và bảo đảm không có message mới ghi sau khi xóa hoàn tất. Cố tình làm bước xóa repository thất bại, sau đó thực hiện dọn lại theo trạng thái còn ghi nhận.

**Đạt yêu cầu khi:** không có đường nào tiếp tục hội thoại đã chuyển trạng thái xóa; quá trình retry không cấp lại quyền hoặc xóa nhầm ID khác.

### Bài tập D — Xóa bộ nhớ ngữ nghĩa

Giả sử lịch sử C1 đã sinh các `Document` trong Vector Store. Xóa C1 rồi thử truy vấn có filter tenant/owner: các đoạn rút từ C1 không còn được trả về khi chính sách yêu cầu xóa. Nếu hệ thống có backup hoặc log, mô tả thời hạn và giới hạn xử lý tương ứng.

**Đạt yêu cầu khi:** phân biệt được xóa ChatMemory với xóa transcript và Vector Store, đồng thời nêu rõ quyền truy xuất của actor.

### Câu hỏi tự kiểm tra

1. Vì sao conversation ID được sinh bằng UUID vẫn cần kiểm tra quyền sở hữu?
2. Tại sao `findConversationIds()` không phù hợp làm endpoint danh sách cho mọi người dùng?
3. Cần quyền gì khi tiếp tục, liệt kê và xóa hội thoại?
4. Memory Advisor có tự kiểm tra user/tenant hay không?
5. Làm thế nào để bảo đảm request `DELETE` không xóa dữ liệu của người khác?
6. Vì sao trạng thái `DELETING` hữu ích khi nhiều request chạy đồng thời?
7. Xóa bằng `chatMemory.clear(id)` có xóa luôn embeddings và cache không?
8. Vì sao phân quyền Vector Store phải được thực hiện trước khi tạo prompt cho LLM?

## 16. Định hướng Session Memory và các API mới

Ở Spring AI 2.1.0+, `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` thuộc API truyền thống đang được chuyển dần sang **Session Memory**. Phương thức và kiểu lưu trữ thay đổi, nhưng yêu cầu phân quyền vẫn như cũ:

- Session/conversation ID dùng để chọn dữ liệu, **không phải token ủy quyền**.
- Chỉ đọc, tiếp tục, liệt kê hoặc xóa session sau khi kiểm tra quyền theo actor và tenant.
- Nếu có nhiều kho/session event, cần xác định phạm vi xóa và khả năng khôi phục.
- Với ứng dụng nhiều người dùng, kho metadata chủ sở hữu và grant vẫn có ích ngay cả khi dùng `SessionService` và `SessionRepository`.

Đừng giả định rằng đổi từ ChatMemory sang Session Memory tự động giải quyết IDOR, ownership, quyền DELETE hoặc truy vấn Vector Store.

## 17. Tổng kết

**Trước khi tiếp tục, liệt kê hoặc xóa một cuộc trò chuyện, ứng dụng phải kiểm tra quyền của người gọi đối với đúng conversation ID và tenant.** `ChatMemory`/`ChatMemoryRepository` chỉ quản lý thông điệp theo ID; `MessageChatMemoryAdvisor` chỉ đưa lịch sử vào luồng `ChatClient`. Các lớp này không tự biết người dùng nào được phép xem hoặc xóa cuộc trò chuyện.

Thiết kế an toàn tách **identity** từ hệ thống xác thực, **ownership và grants** từ kho metadata của ứng dụng, và **messages** từ ChatMemoryRepository. Hãy kiểm tra WRITE trước khi gọi Advisor, liệt kê từ truy vấn đã scope theo quyền, kiểm tra DELETE trước khi xóa và kiểm soát trạng thái trong các luồng đồng thời. Nếu sử dụng Vector Store, transcript, cache hoặc summary, chính sách truy cập và xóa phải bao phủ các bản sao đó.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation ID, ChatMemory, repository và lộ trình Session Memory.
- [Spring AI Java API 1.1.4 — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `findConversationIds`, `findByConversationId`, `saveAll`, `deleteByConversationId`.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): triển khai phân quyền ở mức method và tách logic authorize.
- [OWASP — IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): kiểm tra object-level authorization và ID khó đoán chỉ là bảo vệ bổ sung.

