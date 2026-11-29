# Truyền mã hội thoại qua HTTP, phiên đăng nhập hoặc WebSocket trong Spring AI

## 1. Bài toán: cùng một hội thoại có thể đi qua nhiều kết nối

Giả sử người học dùng một chatbot Spring AI để tìm hiểu `ChatMemoryRepository`. Ở lượt đầu họ hỏi qua API HTTP, vài phút sau trình duyệt khởi động lại, sau đó ứng dụng chuyển sang WebSocket để nhận phản hồi theo thời gian thực. Người học vẫn muốn trợ lý hiểu câu hỏi: “Vậy cách lưu đó có bền vững sau restart không?”.

Mô hình không tự nhận biết hai request hay hai kết nối thuộc cùng cuộc hội thoại. Ứng dụng phải xác định **một mã hội thoại ổn định**, kiểm tra người gọi có quyền sử dụng mã đó và chuyển mã vào Memory Advisor mỗi khi gửi yêu cầu đến `ChatClient`.

Bài thuộc chương **Định danh hội thoại** của module **SPRING_AI_MEMORY_ADVISORS**. Module học cách quản lý ngữ cảnh với `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`, giới hạn cửa sổ, mở rộng bộ nhớ ngữ nghĩa bằng Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

**Đề bài:** truyền mã hội thoại qua **HTTP, phiên đăng nhập hoặc WebSocket**, nhưng vẫn bảo đảm đúng hội thoại và ranh giới phân quyền.

Sau bài này, bạn có thể:

1. Phân biệt `conversationId` với `userId`, `HttpSession.getId()`, WebSocket session ID và `requestId`.
2. Truyền ID qua đường dẫn/body/header HTTP rồi gắn vào `ChatMemory.CONVERSATION_ID`.
3. Biết khi nào có thể lưu ID trong `HttpSession` và những vấn đề khi mở nhiều tab, nhiều thiết bị hoặc đăng xuất.
4. Gắn conversation ID vào **từng STOMP message** qua WebSocket, không dùng connection ID làm khóa mặc định.
5. Kiểm tra quyền truy cập theo user/tenant ở server trước khi đọc/ghi `ChatMemory`.
6. Kiểm thử reconnect, retry, nhiều replica và hai request cùng hội thoại.

## 2. Định danh hội thoại là khóa nghiệp vụ, không phải khóa kết nối

Cần tách những ID trông giống nhau nhưng có vòng đời khác nhau:

| Định danh | Được tạo cho | Thay đổi khi nào? | Có nên dùng trực tiếp làm khóa ChatMemory? |
| --- | --- | --- | --- |
| `userId` | Người dùng đã xác thực | Thường ổn định qua nhiều phiên | Không nếu một người có nhiều cuộc trò chuyện |
| `tenantId` | Tổ chức/khách hàng | Theo tổ chức | Không; trộn hội thoại của mọi người cùng tenant |
| `conversationId`/`threadId` | Một luồng trao đổi cụ thể | Khi tạo/đổi cuộc trò chuyện | Có, sau khi đã xác thực quyền và ánh xạ đúng |
| HTTP session ID | Một phiên web phía server | Có thể đổi khi đăng nhập, hết hạn, logout | Chỉ khi nghiệp vụ cố ý giới hạn một hội thoại cho một phiên; thường không nên |
| WebSocket session ID | Một kết nối WebSocket | Mỗi lần reconnect thường tạo kết nối mới | Không nếu muốn tiếp tục hội thoại sau reconnect |
| `requestId` | Một yêu cầu hoặc một lượt thử | Theo yêu cầu; retry có thể dùng cùng idempotency key | Không; mỗi lần đổi ID sẽ làm mất mạch hội thoại |
| Device/tab ID | Thiết bị hoặc tab | Khi đổi thiết bị/tab | Chỉ khi nghiệp vụ thực sự muốn tách theo tab/thiết bị |

Một người dùng có thể có ba thread độc lập:

```text
user-42
  ├── conversation-A: học JDBC ChatMemoryRepository
  ├── conversation-B: học Vector Store
  └── conversation-C: hỏi về streaming

HTTP request 1 -> conversation-A
HTTP request 2 -> conversation-A
WebSocket mới -> conversation-A
HTTP request 3 -> conversation-B
```

Nếu cả ba thread đều sử dụng `userId` làm khóa bộ nhớ, lịch sử sẽ trộn. Nếu mỗi request dùng `requestId` mới làm khóa, lịch sử không nối tiếp. Nếu dùng WebSocket session ID, khi mất mạng rồi reconnect, chatbot có thể “quên” câu trước.

**Nguyên tắc:** `conversationId` là ID của **tài nguyên hội thoại**, còn HTTP session, WebSocket connection và request là các **phương tiện truy cập** tài nguyên ấy.

## 3. Tầng chung: đưa conversationId vào Spring AI ChatClient

Bất kể ID đến qua HTTP, session hay WebSocket, tầng gọi mô hình nên có một hàm thống nhất:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ChatConversationService {

    private final ChatClient chatClient;

    public ChatConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Caller phải xác thực và kiểm tra quyền trước khi gọi method này.
    public String reply(String memoryConversationId, String question) {
        if (memoryConversationId == null || memoryConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversation ID");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Missing question");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        memoryConversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` là **tên tham số Advisor**. `memoryConversationId` là **giá trị khóa** mà ứng dụng đã xác định. Tham số này không phải nội dung `UserMessage` và không tự thực hiện phân quyền.

Cấu hình `ChatClient` có thể dùng Memory Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryClientConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý học Spring AI. Trả lời tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Ví dụ theo nhóm API `ChatMemory`/`MessageChatMemoryAdvisor` thường dùng trong Spring AI 1.x; hãy đối chiếu API và dependency thực tế của phiên bản dự án. Giả định đã có bean `ChatMemoryRepository` phù hợp và một chat model.

**Quan trọng:** `maxMessages(20)` là giới hạn message, không phải hai mươi lượt hoặc hai mươi token. Dù giữ đúng `conversationId`, thông tin cũ ngoài cửa sổ vẫn có thể không còn trong bộ nhớ.

## 4. Tạo ID hội thoại ở backend trước khi truyền qua mạng

Một thiết kế hợp lý không để client tự tạo một chuỗi bất kỳ rồi coi đó là quyền truy cập. Thông thường ứng dụng có endpoint tạo hội thoại:

```http
POST /api/conversations
Authorization: Bearer <token>
Content-Type: application/json

{}
```

Server xác thực user, tạo ID khó đoán (ví dụ UUID ngẫu nhiên), lưu thông tin sở hữu và trả:

```json
{
  "conversationId": "9f38cb03-7e09-4c7d-a2c0-82990d90970e"
}
```

Ví dụ lớp danh mục nghiệp vụ:

```java
import java.util.UUID;

// Pseudocode ứng dụng: persistence và phân quyền phải được hiện thực.
class ConversationCatalog {

    String createFor(String authenticatedUserId) {
        String id = UUID.randomUUID().toString();

        // Lưu tài nguyên hội thoại với owner đã xác thực, tenant, thời điểm...
        saveConversation(id, authenticatedUserId);
        return id;
    }

    void assertCanWrite(String authenticatedUserId, String conversationId) {
        // Tra cứu quyền từ DB/ACL của ứng dụng; từ chối khi không sở hữu.
        verifyMembership(authenticatedUserId, conversationId);
    }

    void saveConversation(String id, String userId) {
        // Chưa có persistence: fail closed thay vì tạo ID giả.
        throw new UnsupportedOperationException("Implement conversation persistence");
    }

    void verifyMembership(String userId, String id) {
        // Chưa có authorization: không cho phép truy cập mặc định.
        throw new UnsupportedOperationException("Implement conversation authorization");
    }
}
```

Đây là mã **minh họa ranh giới trách nhiệm**, không phải lớp Spring AI có sẵn và không phải một implementation phân quyền hoàn chỉnh. Các hàm chưa triển khai cố ý ném ngoại lệ để **fail closed**; trong production, `saveConversation` phải lưu tài nguyên thật và `verifyMembership` phải truy vấn thực tế, từ chối an toàn khi không có quyền. Không thay chúng bằng thân hàm rỗng.

ID UUID khó đoán giúp giảm khả năng dò đoán, nhưng **không thay thế authorization**. Cần kiểm tra quyền trên mọi đường đọc, ghi, liệt kê và xóa hội thoại. Không dùng email, access token hoặc secret làm conversation ID.

## 5. Cách 1: truyền conversationId qua HTTP request

Với REST API, client thường biết conversation ID sau khi tạo thread hoặc lấy từ danh sách hội thoại được phép xem. Mỗi lượt gửi một HTTP request chứa ID đó.

### 5.1. Đặt ID trong URL path

```http
POST /api/conversations/9f38cb03-7e09-4c7d-a2c0-82990d90970e/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "question": "Nhắc lại điểm khác nhau giữa ChatMemory và Vector Store."
}
```

Ví dụ Spring MVC:

```java
import java.security.Principal;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ChatQuestion(String question) {}
record ChatAnswer(String conversationId, String answer) {}

@RestController
@RequestMapping("/api/conversations")
class ConversationRestController {

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    ConversationRestController(ChatConversationService chat,
                               ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @PostMapping("/{conversationId}/messages")
    ResponseEntity<ChatAnswer> reply(
            @PathVariable String conversationId,
            @RequestBody ChatQuestion body,
            Principal principal) {

        // Security filter phải xác thực principal trước endpoint này.
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }

        conversations.assertCanWrite(principal.getName(), conversationId);
        String answer = chat.reply(conversationId, body.question());

        return ResponseEntity.ok(new ChatAnswer(conversationId, answer));
    }
}
```

Điểm cần đọc kỹ:

- `@PathVariable` chỉ **lấy chuỗi ID từ đường dẫn**.
- `Principal`/Spring Security xác định danh tính được server tin cậy; không đọc `userId` từ body để thay thế.
- `assertCanWrite(...)` phải chặn trước khi `ChatClient` truy xuất lịch sử.
- `chat.reply(...)` gắn ID đó vào `ChatMemory.CONVERSATION_ID` ở **từng lần gọi**.
- `conversationId` trong URL có thể hiện trong access log, monitoring hoặc lịch sử mạng. Vì vậy ID phải là opaque ID không chứa thông tin nhạy cảm và cần giới hạn log.

### 5.2. Đặt ID trong JSON body

Một API có thể chọn:

```http
POST /api/chat/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "conversationId": "9f38cb03-7e09-4c7d-a2c0-82990d90970e",
  "question": "Giải thích lại MessageWindowChatMemory."
}
```

Cách này tiện cho ứng dụng có endpoint duy nhất phục vụ nhiều thread. Tuy nhiên, body vẫn là đầu vào **không đáng tin**; server phải kiểm tra ownership. Việc ID nằm trong body không tự tăng quyền hạn hay tự giải quyết log nhạy cảm.

### 5.3. Đặt ID trong header

```http
POST /api/chat/messages
Authorization: Bearer <token>
X-Conversation-Id: 9f38cb03-7e09-4c7d-a2c0-82990d90970e
Content-Type: application/json

{"question":"Vậy vấn đề retry thì sao?"}
```

Header tiện khi muốn tách metadata điều khiển khỏi body. Trong ứng dụng browser cross-origin, header tự đặt có thể yêu cầu CORS preflight. Một số gateway có thể bỏ header lạ nếu cấu hình sai; phải kiểm tra đường truyền và không nhầm `X-Conversation-Id` là header chuẩn tự được Spring AI đọc. Controller/service vẫn cần lấy nó rồi gọi `.advisors(spec -> spec.param(...))`.

### 5.4. Query parameter và cookie

Có thể truyền ID qua query parameter, nhưng URL/query thường xuất hiện trong access log, analytics và đôi khi referrer; tránh đưa thông tin nhạy cảm vào đó. Cookie có thể dùng để giữ một “thread đang chọn”, nhưng cookie được tự động gửi kèm nhiều request và có rủi ro CSRF khi dùng xác thực dựa trên cookie. Cookie cũng không phù hợp nếu người dùng mở nhiều thread đồng thời trong nhiều tab mà mỗi tab cần một ID khác nhau.

**Tóm lại:** path, body hoặc header chỉ là **định dạng vận chuyển**. Phân quyền vẫn bắt buộc và phải diễn ra trước khi chạm đến memory.

## 6. HTTP là stateless: client phải biết ID ở lượt sau

HTTP request mới không tự mang trạng thái ứng dụng của request trước. Nếu ứng dụng muốn giữ cùng cuộc hội thoại, có một số cách:

1. Trả `conversationId` khi tạo hội thoại, client lưu trong trạng thái UI và gửi lại trong từng request.
2. Trên refresh, client tải danh sách thread được phép xem rồi chọn ID thích hợp.
3. Nếu cần đồng bộ nhiều thiết bị, server lưu danh mục conversation theo user/tenant trong database.
4. Nếu sản phẩm chỉ cho một hội thoại trong một phiên, có thể dùng `HttpSession` để tìm ID mặc định; xem mục tiếp theo.

Không nên tạo UUID mới ở mọi endpoint `/messages` nếu yêu cầu là **tiếp tục** conversation; làm vậy tạo thread rỗng mỗi lần. Ngược lại, không dùng một ID chung `"default"` cho tất cả request.

### Phân biệt conversation ID và request ID

```http
POST /api/conversations/9f38cb03-7e09-4c7d-a2c0-82990d90970e/messages
X-Request-Id: req-2026-001
Content-Type: application/json

{"question":"Nhắc lại thông điệp trước."}
```

`conversationId` giúp chọn **lịch sử**; `requestId` hoặc idempotency key giúp nhận diện **một lần gửi** và xử lý retry. Nếu client timeout rồi gửi lại cùng câu hỏi, chỉ giữ nguyên `conversationId` không tự ngăn ghi câu hỏi/response hai lần.

## 7. Cách 2: dùng phiên đăng nhập hoặc HttpSession

### 7.1. Khi nào HttpSession hữu ích?

Một ứng dụng web truyền thống có thể duy trì `HttpSession` ở phía server, thường thông qua session cookie như `JSESSIONID`. `HttpSession` có thể lưu ID của một cuộc hội thoại đang hoạt động:

```text
Browser --> Cookie session
Server HttpSession:
  ACTIVE_CONVERSATION_ID = "thread-123"
  AUTHENTICATED_USER     = ... (do Spring Security quản lý)

ChatClient dùng "thread-123" làm conversationId
```

Cách này phù hợp với chatbot nhỏ có **một thread đang hoạt động trên mỗi phiên**. Nó không phù hợp nếu cần nhiều thread đồng thời, nhiều tab, nhiều thiết bị hoặc chia sẻ link hội thoại một cách rõ ràng.

### 7.2. Ví dụ lưu ID trong HttpSession

```java
import java.security.Principal;

import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionChatController {

    private static final String KEY = "ACTIVE_CONVERSATION_ID";

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    SessionChatController(ChatConversationService chat,
                          ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @PostMapping("/api/session-chat/messages")
    ResponseEntity<ChatAnswer> reply(
            @RequestBody ChatQuestion body,
            HttpSession session,
            Principal principal) {

        if (principal == null) {
            return ResponseEntity.status(401).build();
        }

        String userId = principal.getName();
        String conversationId = (String) session.getAttribute(KEY);

        if (conversationId == null) {
            conversationId = conversations.createFor(userId);
            session.setAttribute(KEY, conversationId);
        }

        // Không được bỏ bước này kể cả ID nằm trong session server-side.
        conversations.assertCanWrite(userId, conversationId);
        String answer = chat.reply(conversationId, body.question());

        return ResponseEntity.ok(new ChatAnswer(conversationId, answer));
    }
}
```

Mã minh họa **đơn giản hóa** việc tạo thread trong session, giả định `ConversationCatalog` thực sự lưu ownership và chặn truy cập sai. Với hai request đầu tiên đến đồng thời khi session chưa có ID, cả hai có thể tạo hai thread khác nhau; trong production phải có quy trình tạo thread và đồng bộ phù hợp nếu yêu cầu một ID duy nhất.

### 7.3. Đăng nhập, hết hạn session và logout

`HttpSession` không đồng nghĩa với conversation:

- **Session hết hạn:** attribute `ACTIVE_CONVERSATION_ID` mất, nhưng transcript đã lưu trong repository bền vững có thể vẫn còn.
- **Đăng nhập lại:** session ID có thể được đổi để chống session fixation; conversation ID nghiệp vụ có thể giữ nếu người dùng có quyền.
- **Đăng xuất:** nên xóa/đặt lại thông tin session gắn với người dùng theo quy trình xác thực. Không tự xóa mọi lịch sử chỉ vì người dùng logout, trừ khi retention policy yêu cầu.
- **Đổi tài khoản trong cùng trình duyệt:** nếu thread ID cũ còn trong session, phải không cho tài khoản mới tiếp cận thread đó. Phân quyền luôn cần được kiểm tra khi đọc/ghi.

Chỉ xem `HttpSession.getId()` như một ID hội thoại nếu bài toán **thực sự muốn một cuộc trò chuyện gắn cứng với đời phiên** và hiểu rõ mọi hệ quả; cách này thường khiến người dùng không thể tiếp tục cùng thread qua nhiều lần đăng nhập.

### 7.4. Nhiều tab có thể ghi đè “thread hiện tại”

Hai tab dùng chung cookie session:

```text
Tab A: chọn conversation-A -> session.ACTIVE_CONVERSATION_ID = A
Tab B: chọn conversation-B -> session.ACTIVE_CONVERSATION_ID = B
Tab A: gửi câu mới -> server thấy B
```

Đây là lỗi trộn hội thoại nguy hiểm, không phải lỗi `ChatMemory`. Khi UI hỗ trợ nhiều tab và nhiều thread, hãy truyền `conversationId` tường minh **theo từng request**, còn `HttpSession` chủ yếu giúp xác thực/duy trì phiên đăng nhập.

### 7.5. Phân tán HttpSession trên nhiều replica

Nếu ứng dụng có nhiều instance mà dùng session in-memory mỗi JVM, request chuyển sang replica khác có thể mất attribute. Có thể cần Spring Session backed by shared storage hoặc thiết kế stateless authentication tùy hệ thống. Tuy nhiên, ngay cả khi HttpSession đã chia sẻ, `ChatMemoryRepository` cũng phải có mức độ chia sẻ/bền vững phù hợp nếu muốn conversation nối tiếp trên các instance.

**Hai trạng thái độc lập:** nơi lưu **session login** và nơi lưu **chat history** không phải một.

## 8. Cách 3: truyền conversationId qua WebSocket

WebSocket duy trì kết nối lâu dài để gửi/nhận nhiều message mà không phải mở HTTP request mới cho mỗi lượt. Điều này đặc biệt hữu ích với giao diện trò chuyện thời gian thực.

Nhưng **kết nối WebSocket không phải hội thoại**. Một WebSocket có thể mang nhiều conversation và một conversation có thể tiếp tục qua nhiều WebSocket connection.

```text
WebSocket connection WS-1
  -> SEND conversation-A, "Xin chào"
  -> SEND conversation-B, "Hãy giải thích Vector Store"

Mạng bị ngắt -> WS-1 đóng

WebSocket connection WS-2
  -> SEND conversation-A, "Quay lại câu lúc nãy"
```

Nếu memory dùng ID kết nối `WS-1`, lượt cuối sẽ không còn lịch sử. Cần sử dụng **conversation ID nghiệp vụ** đi kèm từng message, hoặc ánh xạ server-side rõ ràng của một kết nối tới một thread khi nghiệp vụ cho phép.

### WebSocket handshake và STOMP message khác nhau

- **HTTP/WebSocket handshake:** thiết lập kết nối, xác thực phiên/token, kiểm tra origin và chính sách kết nối.
- **STOMP SEND frame hoặc WebSocket message:** chứa câu hỏi hiện tại và `conversationId` cần xử lý.
- **WebSocket session ID:** định danh kết nối hiện hành, có thể đổi sau reconnect.
- **Principal:** danh tính mà server đã xác thực, dùng để kiểm tra quyền đối với mỗi conversation ID.

Không dựa vào một trường `userId` do client tự gửi trong payload để xác thực danh tính.

## 9. Ví dụ WebSocket với Spring STOMP và Memory Advisor

Ví dụ này dùng **Spring WebSocket + STOMP**. Đây là một trong các lựa chọn triển khai WebSocket, không phải API WebSocket bắt buộc cho mọi ứng dụng Spring AI.

### 9.1. Cấu hình broker đơn giản cho bài lab

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class ChatWebSocketConfiguration implements WebSocketMessageBrokerConfigurer {

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue");
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
    }

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws-chat")
                .setAllowedOriginPatterns("https://app.example.com");
    }
}
```

`https://app.example.com` là **tên miền minh họa**. Thay bằng origin thực tế được phép. Không đặt `*` cho tất cả origin chỉ để “sửa lỗi kết nối” trên production.

Simple broker trong ví dụ phù hợp cho lab/một ứng dụng đơn giản. Khi chạy nhiều replica, cần đánh giá broker relay, user destination routing và khả năng gửi message qua các instance; simple broker nội bộ mỗi tiến trình không tự biến thành hệ thống phân phối xuyên nhiều node.

### 9.2. Payload có conversationId và requestId

```java
record ChatStompRequest(
        String conversationId,
        String requestId,
        String question
) {}

record ChatStompReply(
        String conversationId,
        String requestId,
        String answer
) {}
```

`conversationId` giúp nối memory; `requestId` giúp client ghép phản hồi và xử lý gửi lại khi kết nối chập chờn. Hai ID có ý nghĩa khác nhau.

### 9.3. Handler xác thực quyền theo từng message

```java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.simp.annotation.SendToUser;
import org.springframework.stereotype.Controller;

@Controller
class ChatStompController {

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    ChatStompController(ChatConversationService chat,
                        ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @MessageMapping("/chat.send")
    @SendToUser(value = "/queue/chat.replies", broadcast = false)
    ChatStompReply send(ChatStompRequest request, Principal principal) {
        if (principal == null) {
            throw new SecurityException("Unauthenticated connection");
        }
        if (request.conversationId() == null
                || request.conversationId().isBlank()) {
            throw new IllegalArgumentException("Missing conversation ID");
        }

        conversations.assertCanWrite(
                principal.getName(), request.conversationId());

        String answer = chat.reply(
                request.conversationId(), request.question());

        return new ChatStompReply(
                request.conversationId(), request.requestId(), answer);
    }
}
```

Một STOMP client gửi đến `/app/chat.send` và nhận phản hồi từ user destination `/user/queue/chat.replies`.

`@SendToUser(broadcast = false)` giúp giới hạn phản hồi của handler về **session đang gửi** thay vì mặc định phát đến tất cả session của cùng một người dùng theo cấu hình của Spring messaging. Đây là lựa chọn phù hợp khi mỗi tab có thể đang trò chuyện trong các thread khác nhau. Ngoài ra, payload phản hồi vẫn mang `conversationId` và `requestId` để UI ghép đúng câu hỏi.

Handler ở ví dụ gọi `chat.reply(...)` đồng bộ. Với lưu lượng WebSocket lớn hoặc model chạy lâu, không nên chặn inbound messaging thread không kiểm soát; cần thiết kế executor, timeout, backpressure/cancellation và phương án phản hồi bất đồng bộ phù hợp.

### 9.4. Những giả định phải kiểm tra trước khi dùng ví dụ

- Principal phải được thiết lập từ **xác thực ở handshake hoặc ở STOMP CONNECT** bằng cơ chế server tin cậy.
- Cấu hình Spring Security cho WebSocket/STOMP phải hạn chế ai được `SEND` vào `/app/chat.send` và ai được `SUBSCRIBE` vào destination liên quan.
- Kiểm tra origin/CORS và chống cross-site WebSocket hijacking phù hợp với cookie-based authentication; origin check không thay thế authentication.
- Nếu xác thực bằng bearer token trong STOMP CONNECT, có thể cần một `ChannelInterceptor` và cấu hình message security; không tự tin rằng HTTP handshake đã xử lý trường hợp này.
- Không nhận `Principal` giả từ payload; Spring phải tạo nó qua cơ chế xác thực.
- Việc trả lỗi ra STOMP destination cần được thiết kế riêng, không phát stack trace hoặc dữ liệu nhạy cảm cho client.

## 10. Reconnect, đổi thiết bị và khôi phục cuộc trò chuyện

WebSocket thường bị ngắt vì Wi-Fi, mạng di động, sleep tab, deploy hoặc proxy timeout. Khi reconnect:

1. Client thiết lập **kết nối mới** và xác thực lại theo chính sách.
2. Client vẫn biết `conversationId` hiện tại từ state/UI hoặc tải lại danh sách thread được phép xem.
3. Trước khi gửi câu mới, server kiểm tra quyền đối với conversation ID đó.
4. Khi gọi ChatClient, server truyền lại cùng ID qua `ChatMemory.CONVERSATION_ID`.
5. Repository bền vững, dùng chung giữa các instance có thể cung cấp history còn trong chính sách memory.

```mermaid
sequenceDiagram
    autonumber
    participant UI as Trình duyệt
    participant W as WebSocket Endpoint
    participant A as Chat Service
    participant M as ChatMemory
    UI->>W: Kết nối WS-1 (đã xác thực)
    UI->>W: SEND conversationId=A, requestId=1
    W->>A: verify ownership; reply(A, question)
    A->>M: get(A), add(A, ...)
    W-->>UI: response A, requestId=1
    Note over UI,W: WS-1 đóng do mất mạng
    UI->>W: Kết nối WS-2 và xác thực lại
    UI->>W: SEND conversationId=A, requestId=2
    W->>A: verify ownership; reply(A, nextQuestion)
    A->>M: get(A) từ repository còn lưu
    W-->>UI: response A, requestId=2
```

Đừng suy rằng reconnect luôn giữ nguyên trạng thái: nếu repository dùng RAM của một instance bị restart, lịch sử có thể mất dù `conversationId` vẫn đúng.

### Vấn đề gửi lại message sau mất mạng

Nếu client gửi `requestId=1` nhưng mất kết nối trước khi nhận response, không rõ server đã gọi model hoặc lưu memory hay chưa. Gửi lại `requestId=1` có thể tạo **hai lượt trùng** nếu không có cơ chế idempotency phía server. Vì vậy:

- Lưu trạng thái request theo `(user, conversationId, requestId)` khi nghiệp vụ cần.
- Phân biệt `RECEIVED`, `PROCESSING`, `COMPLETED`, `FAILED` theo mô hình ứng dụng.
- Nếu đã hoàn tất, gửi lại response đã được phép hiển thị thay vì gọi model lần nữa.
- Không coi việc dùng cùng `conversationId` là đủ để chống duplicate.

Đây là vấn đề ở tầng giao thức/ứng dụng, không được `ChatMemoryRepository` giải quyết tự động.

## 11. HTTP, HttpSession và WebSocket: bảng so sánh

| Cơ chế | Nơi mang conversationId | Ưu điểm | Điểm cần chú ý |
| --- | --- | --- | --- |
| HTTP path | `/conversations/{id}/messages` | REST rõ tài nguyên; dễ debug | ID có thể vào log URL, mọi request phải kiểm tra quyền |
| HTTP JSON body | `{"conversationId":"..."}` | Linh hoạt với một endpoint chat | Body không đáng tin; cần validation/authorization |
| HTTP header | `X-Conversation-Id` | Tách metadata khỏi câu hỏi | CORS preflight, proxy/header forwarding |
| HttpSession | Attribute phía server | Thuận tiện một thread mỗi phiên | Nhiều tab, hết hạn session, session store phân tán |
| Session cookie tự chứa thread ID | Cookie trên trình duyệt | Tự gửi ở request | CSRF, dùng chung giữa tab, cần policy cookie |
| WebSocket/STOMP payload | `conversationId` trong từng `SEND` | Thời gian thực, nhiều thread trên một kết nối | Handshake auth, reconnect, destination security |
| WebSocket connection attribute | Ánh xạ session → thread phía server | Đỡ lặp ID khi chỉ một thread/kết nối | Không nối qua reconnect nếu không khôi phục; khó nhiều thread |

**Khuyến nghị thực hành phổ biến:** quản lý cuộc hội thoại như một **tài nguyên độc lập**, trả ID khi tạo, rồi gửi ID trong mỗi HTTP request hoặc WebSocket message. Dùng phiên đăng nhập để xác thực danh tính, không để session ID quyết định tất cả thread.

## 12. Mẫu kiến trúc thống nhất cho ba loại kết nối

```mermaid
flowchart TD
    H[HTTP request path/body/header] --> I[Identity Resolver]
    S[HttpSession: selected thread] --> I
    W[WebSocket/STOMP message] --> I
    I --> P[Authentication và Conversation Authorization]
    P --> K[Ánh xạ sang memoryConversationId]
    K --> C[ChatConversationService]
    C --> CC[ChatClient với CONVERSATION_ID]
    CC --> A[MessageChatMemoryAdvisor]
    A --> M[ChatMemory]
    M --> R[(ChatMemoryRepository)]
    A --> L[ChatModel]
```

Điểm thiết kế nằm ở **`Identity Resolver` và `Authorization`**:

- Resolver lấy ID từ nguồn hợp lệ tương ứng với transport.
- Authorization kiểm tra user/tenant có quyền đọc hoặc ghi.
- Memory key mapper tạo một khóa nội bộ duy nhất, tách các phạm vi nếu cần.
- `ChatConversationService` không cần biết câu hỏi đến từ HTTP hay WebSocket.
- Cùng cuộc trò chuyện dẫn đến **cùng memory key**, bất kể loại kết nối.

### Namespace nhiều tenant

Trong hệ thống nhiều tenant, hai tổ chức có thể cùng dùng mã thread bên ngoài như `"support-100"`. Không được dùng chuỗi trần đó làm khóa dùng chung trong repository nếu có nguy cơ trùng. Có thể tạo khóa nội bộ theo tổ hợp tenant/thread bằng mã hóa an toàn về cấu trúc hoặc ID toàn cục do backend phát hành.

Ví dụ pseudocode:

```java
String authorizedMemoryId(
        String authenticatedTenantId,
        String publicConversationId) {

    conversationAccess.assertBelongsToTenant(
            authenticatedTenantId, publicConversationId);

    return memoryKeyMapper.toInternalKey(
            authenticatedTenantId, publicConversationId);
}
```

`conversationAccess` và `memoryKeyMapper` là thành phần **ứng dụng tự triển khai**, không phải API sẵn có của Spring AI. Việc đặt namespace không thay thế quyền kiểm tra chủ sở hữu hội thoại bên trong cùng tenant.

## 13. Bảo mật: conversationId không phải mật khẩu

ID hội thoại thường đi qua client; kẻ tấn công có thể sửa giá trị request và thử ID của người khác. Đây là dạng rủi ro truy cập trực tiếp đối tượng không được phép (IDOR/BOLA).

Các kiểm soát tối thiểu:

1. **Xác thực tại server:** xác định danh tính qua cơ chế hợp lệ trước khi sử dụng message.
2. **Phân quyền tại mỗi thao tác:** kiểm tra conversation ID thuộc người/tenant có quyền, cả đọc, ghi, xóa và export.
3. **ID khó đoán và không chứa PII:** UUID/opaque ID tốt hơn chuỗi email/số điện thoại, nhưng không thay thế kiểm tra quyền.
4. **Không tin userId trong payload:** không dùng `userId` do client gửi làm bằng chứng ownership.
5. **Không tin cookie/session đơn thuần là quyền:** kiểm tra current principal và quyền hội thoại khi dùng session attribute.
6. **Bảo vệ WebSocket:** xác thực handshake/CONNECT, quy tắc `SEND`/`SUBSCRIBE`, origin, CSRF phù hợp và cấu hình destination.
7. **Kiểm soát log:** mask/hash ID khi cần, không ghi full prompt/response chứa dữ liệu nhạy cảm vào production logs.
8. **Giới hạn kích thước câu hỏi và tốc độ gửi:** chống abuse, request flood và chi phí token bất thường.
9. **Chính sách retention:** HTTP/session/WebSocket không thay đổi nghĩa vụ bảo vệ transcript đã lưu.

### Đừng đưa conversationId vào UserMessage

```java
// Không phải cách thiết lập bộ nhớ:
chatClient.prompt()
        .user("conversationId=" + conversationId + "; " + question)
        .call();
```

Đây chỉ là **văn bản gửi đến mô hình**. Memory Advisor không phải đọc ID từ đó, và việc lộ metadata nội bộ trong prompt thường không cần thiết.

Cách đúng là:

```java
chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedMemoryId
        ))
        .call();
```

## 14. Bộ nhớ trong nhiều replica và các kho khác

Giữ đúng ID không đủ nếu các instance không dùng chung trạng thái:

```text
Request 1 -> Instance A -> InMemoryChatMemoryRepository của A
Request 2 -> Instance B -> InMemoryChatMemoryRepository của B
```

B không có history do A lưu. Với dịch vụ mở rộng, chọn repository dùng chung có độ bền phù hợp (ví dụ implementation bền vững của `ChatMemoryRepository`), kiểm thử khả năng đọc/ghi từ nhiều instance và định nghĩa thứ tự đồng thời.

| Nơi lưu | Được dùng cho | Có tự được đồng bộ nhờ cùng conversationId? |
| --- | --- | --- |
| HttpSession store | Trạng thái phiên web, đôi khi thread đang chọn | Không nhất thiết |
| ChatMemoryRepository | Message hiện được memory giữ theo conversation ID | Chỉ nếu thực sự cùng kho, đúng key và cập nhật thành công |
| Transcript archive | Bản ghi hội thoại đầy đủ theo chính sách riêng | Không; cần đường ghi riêng |
| Vector Store | Mẩu thông tin truy hồi theo ngữ nghĩa | Không; cần pipeline embedding/retrieval và lọc quyền |
| Request/idempotency store | Trạng thái xử lý từng request | Không; cần cơ chế riêng |

`MessageWindowChatMemory` có thể cắt message cũ ngay khi repository bền vững; một `conversationId` đúng không thể khôi phục nội dung đã bị loại nếu không có archive hoặc bộ nhớ dài hạn khác.

## 15. Hai request cùng conversationId: tính nhất quán và thứ tự

Trên HTTP hay WebSocket, có thể có hai câu hỏi đồng thời:

```text
A: get(thread-42) -> history H
B: get(thread-42) -> history H
A: gọi model -> answer A
B: gọi model -> answer B
B: lưu H + B
A: lưu H + A
```

Cả hai có thể trả lời dựa trên cùng history cũ; thứ tự hoặc trạng thái lưu có thể sai. `ChatMemory.CONVERSATION_ID` giúp xác định **cùng cuộc hội thoại**, nhưng không tự tạo lock, version hay transaction bao trùm cuộc gọi model.

Khi nghiệp vụ cần thứ tự:

- Tuần tự hóa các lượt theo `conversationId` qua queue/actor/lock thích hợp.
- Dùng version hoặc sequence để phát hiện lịch sử thay đổi trước khi ghi.
- Dùng request ID riêng để nhận diện retry và deduplicate.
- Không cho một tab gửi lượt mới khi lượt trước chưa hoàn tất, nếu UX chấp nhận cách đơn giản.
- Với WebSocket streaming, xác định rõ khi nào một lượt hoàn thành hoặc bị cancel trước khi chấp nhận lượt tiếp theo.
- Kiểm thử trường hợp client nhận response nhưng repository ghi lỗi, không giả định “đã hiển thị” đồng nghĩa “đã lưu”.

## 16. HTTP streaming, SSE và WebSocket không phải một

Trong giao diện chat có stream token, thường có ba cách:

| Cách | Gửi câu hỏi | Nhận câu trả lời | ID hội thoại nên đi đâu? |
| --- | --- | --- | --- |
| HTTP đồng bộ | HTTP request | HTTP response một lần | Trong từng request |
| HTTP streaming/SSE | HTTP request | Stream trong HTTP response | Trong request mở stream; giữ ID ổn định cho lượt kế tiếp |
| WebSocket/STOMP | STOMP `SEND` trên kết nối | STOMP message/user destination | Trong từng SEND message hoặc mapping server-side đã xác minh |

SSE giữ luồng dữ liệu phản hồi qua HTTP; nó **không biến HTTP session ID thành conversation ID**. WebSocket giữ kết nối hai chiều; nó **không tự giữ một conversation xuyên reconnect**.

Khi client hủy SSE hoặc WebSocket giữa lúc mô hình trả stream, cần kiểm tra cách Advisor lưu partial hoặc complete response của phiên bản dùng. Không khẳng định mọi token đã gửi chắc chắn có `AssistantMessage` đầy đủ trong `ChatMemory`.

## 17. Kiểm thử ba cơ chế truyền ID

Có thể xây một ma trận kiểm thử cùng ID nhưng dùng những transport khác nhau.

### 17.1. HTTP — hai lượt cùng ID

1. Tạo `conversation-A` cho user A.
2. Gửi câu hỏi thứ nhất qua `POST /api/conversations/A/messages`.
3. Gửi câu hỏi thứ hai qua cùng path.
4. Kiểm tra `ChatMemory.get(A)` có các message tương ứng theo thứ tự và cửa sổ.
5. Gửi ID `conversation-B` của user khác: backend phải từ chối trước khi truy xuất memory.

### 17.2. HttpSession — đăng xuất và nhiều tab

1. Tạo một session và một thread mặc định, gửi hai lượt liên tiếp.
2. Xác nhận cùng conversation ID được tái sử dụng trong session.
3. Đăng xuất, đăng nhập bằng user khác; đảm bảo không truy cập thread cũ.
4. Mở hai tab cùng session, cố chọn hai thread khác nhau; xác minh vì sao chỉ có một `ACTIVE_CONVERSATION_ID` có thể gây race.
5. Restart hoặc scale ứng dụng và kiểm tra session store khác với ChatMemoryRepository.

### 17.3. WebSocket — reconnect và nhiều thread

1. Kết nối WebSocket, xác thực user A, gửi `conversation-A` và `requestId=1`.
2. Nhận phản hồi có đúng `conversationId`/`requestId`.
3. Đóng kết nối, reconnect, gửi tiếp `conversation-A`, `requestId=2`.
4. Kiểm tra history vẫn là A dù WebSocket session ID thay đổi.
5. Gửi `conversation-B` qua cùng kết nối sau khi user được phép chọn B; xác nhận A/B không trộn.
6. Dùng một ID của user khác; xác nhận server từ chối.
7. Thử gửi lại cùng requestId sau mất mạng; xác minh deduplication nếu đã triển khai.

### 17.4. Kiểm tra ranh giới model và memory

Không chỉ dựa vào chất lượng câu trả lời ngôn ngữ tự nhiên. Dùng test model hoặc instrumentation an toàn để xác nhận:

- `ChatMemory.CONVERSATION_ID` nhận đúng memory key.
- Prompt chứa history của đúng conversation.
- Không có message của tenant khác.
- Câu hỏi hiện tại không bị chèn trùng.
- Lượt sau nhìn thấy kết quả lượt trước khi thao tác ghi thành công.
- Khi window cắt message, nội dung cũ không còn được giả định luôn sẵn có.

## 18. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| HTTP lượt nào cũng “mất trí nhớ” | Backend tạo UUID mới mỗi request | Tạo ID một lần cho thread, gửi lại mỗi lượt |
| Một người mở hai tab bị lẫn ngữ cảnh | Dùng một `ACTIVE_CONVERSATION_ID` chung trong session | Truyền ID tường minh theo tab/request |
| Reconnect WebSocket mất lịch sử | Dùng WebSocket session ID làm khóa memory | Dùng conversation ID ổn định và kho dùng chung |
| Mỗi replica nhớ khác nhau | Repository in-memory cục bộ | Kho memory chia sẻ/bền vững |
| Người dùng thấy lịch sử của người khác | Không kiểm tra ownership hoặc dùng key chung | Phân quyền server-side, namespace tenant |
| WebSocket nhận response sang tab khác | Gửi rộng đến mọi session của user | User destination đúng session, ví dụ `broadcast=false` |
| HTTP body chứa ID nhưng Advisor vẫn dùng sai | Không chuyển ID vào `ChatMemory.CONVERSATION_ID` | Lấy ID từ request, authorize rồi truyền `.advisors(...)` |
| Lượt retry làm lịch sử trùng | Không có idempotency key | Quản lý trạng thái `requestId` và deduplicate |
| Đăng xuất rồi vẫn dùng thread cũ | Attribute session không được dọn hoặc thiếu ownership check | Quản lý vòng đời session và phân quyền mỗi request |
| WebSocket CONNECT thành công nhưng không an toàn | Chưa bảo vệ `SEND`/`SUBSCRIBE` hoặc kiểm tra origin | Cấu hình security của handshake, channel và destination |
| Mất câu rất cũ dù đúng ID | Chính sách window/TTL hoặc lỗi lưu | Kiểm tra repository, retention và prompt |
| Rò ID hoặc transcript trong log | Ghi toàn URL/body/full prompt không kiểm soát | Mask/minimize logging và quyền truy cập log |

## 19. Bài tập thực hành tích hợp

**Bài tập 1 — Một thread qua hai transport:** tạo một hội thoại bằng HTTP, gửi hai lượt qua REST, sau đó gửi một lượt qua WebSocket với cùng ID. Quan sát tại repository rằng cả ba lượt cùng thuộc một memory key và các message giữ đúng role/thứ tự.

**Bài tập 2 — Phân tách hai thread cùng user:** tạo hai ID cho user A, gửi câu hỏi ở cả hai và xác minh cùng một `ChatClient` có thể xử lý độc lập vì ID được truyền theo mỗi request.

**Bài tập 3 — Session fixation và đổi người dùng:** tạo thread cho user A trong session, đăng xuất, đăng nhập user B và thử dùng lại ID A. Backend phải từ chối; kiểm tra rằng việc đổi session ID không bị nhầm với quyền sở hữu hội thoại.

**Bài tập 4 — Mất mạng và retry:** gửi một STOMP message rồi ngắt WebSocket trước khi nhận response. Reconnect, gửi lại cùng `requestId`. Thiết kế cơ chế xác định request đã hoàn tất để tránh gọi model/lưu hai lần.

**Bài tập 5 — Multi-instance:** chạy hai instance ứng dụng và repository dùng chung, gửi HTTP vào instance 1 rồi STOMP vào instance 2. Kiểm tra hành vi khi một instance restart và khi hai lượt đến đồng thời cùng conversation ID.

### Câu hỏi tự đánh giá

1. Vì sao `HttpSession.getId()` không phải một lựa chọn tốt để định danh tất cả hội thoại lâu dài?
2. Với một user có ba thread, có thể dùng `userId` duy nhất cho `ChatMemory.CONVERSATION_ID` không?
3. REST path, header và JSON body khác nhau về vận chuyển ID, nhưng giống nhau ở yêu cầu bảo mật nào?
4. Vì sao một ID UUID khó đoán vẫn cần authorization?
5. Khi hai tab dùng chung session, một attribute `ACTIVE_CONVERSATION_ID` có thể gây lỗi gì?
6. Khi WebSocket reconnect, nên giữ nguyên ID nào và chấp nhận ID nào thay đổi?
7. `@SendToUser(broadcast = false)` hỗ trợ vấn đề gì khi một user mở nhiều session?
8. Tại sao WebSocket handshake authentication chưa đủ nếu các message `SEND`/`SUBSCRIBE` không được kiểm soát?
9. Khi HTTP request trả response nhưng client timeout, `conversationId` có giúp chống retry trùng không?
10. Cần gì để nhiều replica cùng thấy lịch sử dù chung `conversationId`?
11. Có thể coi việc stream response hoàn tất trên UI là bằng chứng mọi message đã lưu bền vững không?
12. Nếu người dùng yêu cầu xóa thông tin đã lưu, chỉ xóa attribute của `HttpSession` có đủ không?

## 20. Những nguyên tắc cần ghi nhớ

**Mã hội thoại là định danh nghiệp vụ ổn định qua các lần gửi; HTTP session và WebSocket connection chỉ là kênh giao tiếp.** Một người dùng có thể có nhiều thread, một thread có thể đi qua nhiều HTTP request, nhiều lần đăng nhập hoặc nhiều WebSocket kết nối. Vì vậy, không nên mặc định lấy `userId`, `sessionId` hoặc `requestId` làm `conversationId`.

Trong Spring AI, cách kết nối các lượt là **xác định ID đúng → kiểm tra quyền ở server → truyền ID qua `ChatMemory.CONVERSATION_ID` → để Memory Advisor đọc/ghi `ChatMemory`**. Giữ cùng ID giúp tìm đúng kho lịch sử, nhưng không tự bảo đảm dữ liệu vẫn còn sau restart nếu repository không bền vững, không tự kéo dài cửa sổ memory và không tự bảo vệ khỏi truy cập trái phép.

Với ứng dụng production, cần thiết kế rõ **chủ sở hữu thread, ranh giới tenant, vòng đời session, reconnect, idempotency, thứ tự concurrent requests và nơi lưu history**. Khi các lớp đó thống nhất, chatbot có thể tiếp tục một cuộc hội thoại qua HTTP, phiên đăng nhập và WebSocket mà không đánh mất hoặc trộn lẫn ngữ cảnh.
