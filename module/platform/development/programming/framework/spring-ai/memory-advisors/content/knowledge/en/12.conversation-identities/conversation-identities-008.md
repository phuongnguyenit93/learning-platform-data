# Quản lý vòng đời hội thoại khi đăng xuất hoặc hết thời hạn lưu

> **Chương:** Định danh hội thoại  
> **Phạm vi:** Spring AI Memory Advisors — tổ chức vòng đời của một `conversationId` được `ChatMemory`, `ChatMemoryRepository` và memory Advisor sử dụng trong `ChatClient`; quyết định khi nào được tiếp tục, đóng, hết hạn, xóa và xử lý các bản sao dữ liệu liên quan. Nội dung cũng xem xét bộ nhớ ngữ nghĩa trong `VectorStore`, quyền riêng tư, chi phí và tính nhất quán.

## Mục tiêu học tập

Khi người dùng nhấn **Đăng xuất**, ứng dụng có cần xóa mọi message đã lưu không? Nếu cuộc hội thoại không hoạt động sau 30 ngày, chuyện gì xảy ra với `ChatMemoryRepository`, tài liệu được đưa vào `VectorStore` và file ảnh người dùng tải lên? Nếu một lời gọi LLM còn đang chạy trong lúc hội thoại bị xóa, nó có thể ghi lại dữ liệu vừa xóa không?

Không có một câu trả lời mặc định đúng cho tất cả sản phẩm. Bài này giúp bạn xây dựng **chính sách vòng đời có thể giải thích, thực thi và kiểm thử**:

1. Phân biệt **phiên xác thực**, **người dùng**, **cuộc hội thoại** và **lượt xử lý**.
2. Quyết định tác động của đăng xuất đối với hội thoại của tài khoản và cuộc hội thoại khách/ẩn danh.
3. Thiết kế trạng thái `ACTIVE`, `CLOSED`, `DELETING`, `DELETED` và điều kiện chuyển trạng thái phù hợp.
4. Phân biệt thời hạn không hoạt động, TTL của backend, chính sách retention và yêu cầu xóa chủ động.
5. Tích hợp kiểm tra quyền và trạng thái conversation trước khi dùng memory Advisor.
6. Thiết kế xóa theo nhiều kho, xử lý lỗi một phần và ngăn request đang chạy làm tái xuất hiện memory.
7. Xây kiểm thử cho logout, hết hạn, retry, đồng thời, restart, vector memory và xóa dữ liệu.

## 1. Bốn loại định danh không được trộn lẫn

Một ứng dụng hội thoại thường có ít nhất bốn loại định danh:

| Định danh | Đại diện cho | Vòng đời thông thường | Có dùng trực tiếp làm conversation ID không? |
| --- | --- | --- | --- |
| `userId` | Một danh tính người dùng đã xác thực | Có thể tồn tại qua nhiều lần đăng nhập | **Không nên** dùng thay cho từng conversation |
| `sessionId` | Một phiên đăng nhập hoặc phiên trình duyệt | Kết thúc khi đăng xuất/hết hạn session | Không nên đồng nhất với một cuộc hội thoại bền vững |
| `conversationId` | Một mạch hội thoại cụ thể | Có thể tồn tại qua nhiều session hoặc bị xóa theo chính sách | **Có**, là khóa chọn history của `ChatMemory` |
| `turnId` / `requestId` | Một lần xử lý logic hoặc request | Ngắn, dùng để theo dõi và chống retry trùng | Không; có thể liên kết với một conversation |

**Ví dụ:** người dùng A có hai cuộc hội thoại: “Học Spring AI” và “Soạn email”. A đăng nhập trên điện thoại, sau đó trên laptop. Một `userId` tương ứng nhiều `sessionId`; cả hai session có thể được phép truy cập hai `conversationId` nếu sản phẩm cho phép.

Nếu dùng `userId` làm `conversationId` duy nhất, hai chủ đề có thể bị trộn thành một history. Nếu dùng `sessionId` làm `conversationId` cho cuộc trò chuyện cần lưu dài hạn, người dùng đăng nhập lại có thể không tìm thấy mạch hội thoại cũ. Hãy xác định **phạm vi cuộc hội thoại theo mục tiêu sản phẩm**, rồi cấp ID riêng, khó đoán và có bản ghi quyền sở hữu.

### 1.1. Conversation ID là khóa, không phải bằng chứng được truy cập

Khi gọi memory Advisor, một mẫu thường dùng là:

```java
String answer = chatClient.prompt()
    .user("Hãy tiếp tục ví dụ Java từ lượt trước.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Đoạn code truyền ID để Advisor chọn history. **Nó không tự xác minh** người đang gọi có quyền với `conversationId` đó. Backend phải kiểm tra danh tính đã xác thực, quyền sở hữu/ủy quyền và trạng thái cuộc hội thoại **trước khi** truy xuất memory hay chạy model.

Không đặt một giá trị `ChatMemory.CONVERSATION_ID` chung cho mọi người dùng. Không tin `userId` hoặc `tenantId` mà client tự đưa vào metadata để quyết định quyền.

## 2. Đăng xuất không đồng nghĩa xóa toàn bộ hội thoại

Đăng xuất chủ yếu kết thúc hoặc vô hiệu hóa **phiên xác thực**. Xóa hội thoại là một quyết định về **vòng đời dữ liệu**. Hai việc có thể diễn ra cùng nhau nhưng cần được quy định rõ.

| Trường hợp | Đăng xuất nên ảnh hưởng gì? | Điều không nên mặc định |
| --- | --- | --- |
| Tài khoản có lịch sử được lưu để dùng lại | Kết thúc session và thu hồi quyền truy cập phiên đó; hội thoại có thể tiếp tục tồn tại | Xóa toàn bộ history chỉ vì logout |
| Chế độ khách dùng hội thoại tạm theo session | Kết thúc session; có thể đánh dấu hội thoại cần xóa, theo cam kết với người dùng | Tiếp tục truy cập lịch sử khách từ một session mới không có quyền |
| Chế độ riêng tư/không lưu | Xóa dữ liệu tác nghiệp được phép xóa khi phiên kết thúc, theo chính sách đã công bố | Coi việc hết cookie là đã xóa memory trong database |
| Người dùng chọn **Xóa hội thoại** | Khởi tạo quy trình xóa đúng cuộc hội thoại được chọn | Xóa tất cả conversation khác của tài khoản |
| Người dùng chọn **Xóa tài khoản** | Khởi tạo quy trình xử lý mọi dữ liệu thuộc phạm vi yêu cầu và nghĩa vụ liên quan | Chỉ xóa `ChatMemory` của ID hiện tại là đủ |

**Nguyên tắc sản phẩm:** đăng xuất, đóng tab, kết thúc session, hết hạn inactivity và yêu cầu xóa dữ liệu là những **sự kiện khác nhau**. Đừng gộp thành một callback `clear()` cho mọi tình huống mà không xét mục đích lưu và kỳ vọng của người dùng.

### 2.1. Kịch bản A — Hội thoại gắn với tài khoản

Người dùng đang học Spring AI trên máy A, đăng xuất rồi đăng nhập trên máy B. Nếu sản phẩm cam kết tiếp tục lịch sử, hội thoại còn trong kho theo `conversationId` và phải được backend cấp quyền sau khi A xác thực lại.

Luồng đúng:

```text
Đăng nhập A -> có session S1 -> mở conversation C42
Gửi các lượt -> memory của C42 được cập nhật
Đăng xuất -> S1 không còn hợp lệ
Đăng nhập A trên thiết bị khác -> session S2 mới
Kiểm tra S2 thuộc A và A có quyền với C42 -> được tiếp tục C42
```

Điều cần tránh là để session S1 đã đăng xuất tiếp tục dùng API vì server chỉ kiểm tra `conversationId` mà không kiểm tra phiên/danh tính.

### 2.2. Kịch bản B — Hội thoại của khách

Một trang cho khách chat không cần đăng nhập. Hội thoại khách có thể tồn tại theo cookie/session hoặc token truy cập giới hạn quyền. Nếu người dùng bấm **Kết thúc phiên**, ứng dụng có thể đóng và xóa memory của phiên ấy, miễn là đó là chính sách của sản phẩm.

Với khách ẩn danh, không có `userId` bền vững để xác định chủ sở hữu. Ứng dụng phải có một **cơ chế ràng buộc phiên với conversation**, chứ không cho client đưa một ID tùy ý rồi đọc history. Nếu người dùng mất phiên, cơ chế phục hồi cần được thiết kế riêng; không được tự cấp quyền bằng việc “đoán đúng ID”.

### 2.3. Kịch bản C — Chỉ đóng UI

Đóng tab hoặc mất mạng không nhất thiết là đăng xuất. Nếu sản phẩm lưu hội thoại, history có thể vẫn còn. Nếu sản phẩm dùng hội thoại tạm, có thể dựa trên **inactivity timeout** thay vì một sự kiện đóng tab vốn không đáng tin cậy. Không lấy sự kiện JavaScript của trình duyệt làm nguồn duy nhất quyết định xóa dữ liệu.

## 3. Mô hình trạng thái vòng đời hội thoại

Một cuộc hội thoại nên có bản ghi nghiệp vụ riêng ở tầng ứng dụng. Ví dụ:

| Trạng thái | Ý nghĩa | Hành động được phép |
| --- | --- | --- |
| `ACTIVE` | Được phép đọc và thêm lượt mới nếu đã xác minh quyền | Đọc history, dùng memory Advisor, ghi lượt mới |
| `CLOSED` | Đã kết thúc tương tác, nhưng chưa nhất thiết bị xóa | Có thể đọc theo quyền; không nhận lượt mới trừ khi có hành động mở lại |
| `DELETING` | Đã nhận yêu cầu xóa, đang xử lý các kho liên quan | Chặn mọi lượt mới và truy xuất thông thường; tiến hành cleanup/retry |
| `DELETED` | Đã hoàn thành phạm vi xóa theo chính sách và xác nhận | Không cho đọc/ghi history; giữ tối thiểu dấu vết cần thiết nếu hợp pháp |

Các trạng thái trên là **thiết kế minh họa của ứng dụng**, không phải enum có sẵn của Spring AI.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo conversation và cấp quyền
    ACTIVE --> CLOSED: Kết thúc hoặc hết hoạt động
    CLOSED --> ACTIVE: Mở lại nếu chính sách cho phép
    ACTIVE --> DELETING: Yêu cầu xóa / retention hết hạn
    CLOSED --> DELETING: Yêu cầu xóa / retention hết hạn
    DELETING --> DELETED: Hoàn tất cleanup cần thiết
    DELETING --> DELETING: Retry bước cleanup thất bại
    DELETED --> [*]
```

**Tại sao cần `DELETING`?** Việc xóa có thể bao gồm nhiều kho khác nhau: message JDBC/NoSQL, transcript nghiệp vụ, media, embedding và cache. Một `clear()` thành công không chứng minh mọi hệ thống đã xóa. Trạng thái trung gian cho phép chặn lượt mới và retry phần cleanup còn thiếu.

### 3.1. Bảng chuyển trạng thái

| Sự kiện | Từ trạng thái | Sang trạng thái | Điều kiện |
| --- | --- | --- | --- |
| Gửi câu hỏi | `ACTIVE` | `ACTIVE` | Người gọi có quyền, phiên còn hợp lệ, lượt được chấp nhận |
| Đóng hội thoại | `ACTIVE` | `CLOSED` | Chủ sở hữu hoặc quy tắc nghiệp vụ cho phép |
| Mở lại | `CLOSED` | `ACTIVE` | Chưa hết hạn/xóa và chính sách cho phép |
| Hết hạn lưu | `ACTIVE/CLOSED` | `DELETING` | Đã đến thời điểm xóa theo retention |
| Yêu cầu xóa | `ACTIVE/CLOSED` | `DELETING` | Chủ thể có quyền yêu cầu xóa |
| Cleanup thành công | `DELETING` | `DELETED` | Từng nguồn thuộc phạm vi đã được xử lý/xác nhận |
| Gửi câu hỏi | `DELETING/DELETED` | Không đổi | Từ chối; không tạo message mới |

Không cho một tác vụ chạy chậm **tự chuyển `DELETING` về `ACTIVE`**. Nếu muốn khôi phục một hội thoại đã đóng, cần thao tác được kiểm soát với quyền và chính sách phù hợp; không được tự khôi phục từ một request retry.

## 4. Tách thời hạn phiên, inactivity, TTL và retention

Các mốc thời gian sau dễ bị nhầm:

| Cơ chế | Nó đo gì? | Khi hết hạn thường dẫn tới gì? |
| --- | --- | --- |
| **Authentication session timeout** | Thời gian phiên xác thực không còn hợp lệ | Cần xác thực lại; không nhất thiết xóa conversation |
| **Inactivity timeout của conversation** | Thời gian kể từ tương tác cuối được xác nhận | Đóng/khóa hội thoại hoặc kích hoạt quy trình theo policy |
| **TTL của backend** | Thời gian sống của key/document/record theo cơ chế kho dữ liệu | Dữ liệu có thể tự hết hạn; không có nghĩa các bản sao khác đã xóa |
| **Retention deadline** | Thời điểm cuối cùng dữ liệu được phép/cần lưu theo chính sách | Kích hoạt xóa hoặc chuyển trạng thái theo nghĩa vụ được xác định |
| **Memory window** | Số lượng message gần nhất cần giữ | Cắt bớt message; **không phải một đồng hồ thời gian** |

Ví dụ một sản phẩm có các quyết định độc lập:

```text
Phiên đăng nhập: hết hạn sau 30 phút không hoạt động.
Conversation: có thể mở lại trong vòng 14 ngày.
Memory window: tối đa 12 message gần nhất.
Xóa lịch sử: theo yêu cầu hoặc khi hết thời hạn lưu đã công bố.
Media/embedding: có chính sách xóa đồng bộ với conversation.
```

Các thời lượng này **chỉ là ví dụ thiết kế**, không phải mặc định Spring AI hay khuyến nghị pháp lý. Sản phẩm cần quy định dựa trên mục đích sử dụng, cam kết với người dùng và luật/chính sách áp dụng.

### 4.1. Sliding expiration và absolute expiration

- **Sliding expiration:** gia hạn thời điểm hết hoạt động khi có tương tác hợp lệ; phù hợp với phiên đang dùng, nhưng có thể kéo dài lưu trữ vô hạn nếu không có giới hạn khác.
- **Absolute expiration:** giới hạn tối đa tính từ thời điểm tạo hoặc thời điểm đã quy định; hoạt động mới không tự gia hạn.

Một chính sách có thể kết hợp hai giới hạn:

```text
expiresAt = min(lastActivityAt + inactivityLimit, createdAt + absoluteLimit)
```

Đây là công thức nghiệp vụ minh họa. Cần phân biệt `lastActivityAt` được tính từ **request nhận** hay **lượt xử lý đã hoàn tất**; lựa chọn ảnh hưởng tới expiry khi model chạy lâu hoặc request lỗi.

**Cảnh báo:** không dùng đồng hồ từ trình duyệt để xác định retention. Nên sử dụng thời gian do backend kiểm soát, lưu dưới một quy ước nhất quán (thường là UTC) và kiểm thử khác biệt múi giờ/clock skew.

### 4.2. Xóa do TTL không đồng nghĩa xóa đúng phạm vi

Redis có thể hết hạn key; một NoSQL store khác có thể TTL các document; JDBC thường cần cơ chế cleanup theo ứng dụng/job. Nhưng `ChatMemoryRepository` có thể chỉ là **một nguồn dữ liệu**.

Nếu TTL xóa message mà vector index vẫn còn embedding của chúng, truy xuất ngữ nghĩa có thể tiếp tục trả dữ liệu cũ. Nếu object store còn ảnh, dữ liệu gốc vẫn tồn tại. Do vậy, cần có **nguồn sự thật về trạng thái xóa** ở tầng ứng dụng để điều phối và xác minh các kho.

## 5. Chọn chính sách khi đăng xuất bằng bảng quyết định

Trước khi viết callback logout, hãy quyết định hành vi sản phẩm:

| Câu hỏi | Ví dụ câu trả lời | Hệ quả kỹ thuật |
| --- | --- | --- |
| Hội thoại gắn với tài khoản hay phiên khách? | Tài khoản | Không xóa message theo mọi lần logout; kiểm tra quyền khi đăng nhập lại |
| Người dùng có thể tiếp tục trên thiết bị khác không? | Có | `conversationId` độc lập với `sessionId` |
| Có chế độ riêng tư không lưu lâu dài không? | Có | Tạo namespace và policy riêng, dọn sau khi kết thúc phiên |
| Logout có xóa history không? | Chỉ với cuộc trò chuyện khách tạm | Chỉ xóa các conversation thuộc phiên đó, không toàn bộ tài khoản |
| Thời hạn retention là bao lâu? | Do sản phẩm công bố | Lưu `expiresAt`/chính sách ở metadata nghiệp vụ, triển khai sweeper |
| Có media, vector memory hoặc audit không? | Có | Cần quy trình cleanup nhiều nguồn, không chỉ `ChatMemory.clear` |
| Có nghĩa vụ giữ tối thiểu một số bản ghi không? | Tùy loại dữ liệu và luật áp dụng | Tách dữ liệu không thể xóa ngay theo nghĩa vụ, quản lý quyền và thời hạn riêng |

**Điểm an toàn:** người dùng phải được biết hệ thống thực sự làm gì. Nếu UI nói “Đăng xuất” nhưng sản phẩm vẫn giữ lịch sử để lần đăng nhập sau mở lại, đây có thể là hành vi đúng. Ngược lại, UI nói “Xóa vĩnh viễn” nhưng backend chỉ xóa cookie là không đúng kỳ vọng.

## 6. Lưu owner và trạng thái ở tầng ứng dụng

`ChatMemoryRepository` được thiết kế để lưu message hội thoại. Không nên giả định nó có sẵn bảng quyền, trạng thái business, deadline retention hoặc cơ chế xóa xuyên nhiều kho.

Một record tự thiết kế có thể như sau:

```java
import java.time.Instant;

// DTO nghiệp vụ minh họa, KHÔNG phải class có sẵn của Spring AI.
record ConversationRecord(
    String conversationId,
    String tenantId,
    String ownerUserId,
    String guestSessionId,
    String status,
    Instant createdAt,
    Instant lastActivityAt,
    Instant expiresAt
) {}
```

Thiết kế thực tế cần xác định:

- `ownerUserId` cho tài khoản đã xác thực; `guestSessionId` chỉ dùng nếu sản phẩm có hội thoại khách.
- `tenantId` hoặc namespace cho môi trường multi-tenant; định danh này phải được backend kiểm chứng.
- `status` phải có trạng thái chuyển hợp lệ, không để client tự sửa.
- `expiresAt` phải được tính theo chính sách và thời gian phía server.
- Có thể cần `version` để dùng optimistic locking hoặc một định danh `deletionJobId` để retry cleanup an toàn.

**Không đưa toàn bộ record này vào prompt.** Các trường về owner, session, retention và trạng thái xóa là dữ liệu điều phối/phân quyền, không phải thông tin cần cho mô hình biết để trả lời.

### 6.1. Truy cập memory luôn phải qua bước kiểm tra

```mermaid
flowchart TD
    R["Request: question + conversationId"] --> S["Backend: xác thực danh tính"]
    S --> A{"Có quyền với conversationId?"}
    A -->|Không| F["Từ chối truy cập"]
    A -->|Có| E{"ACTIVE và chưa hết hạn?"}
    E -->|Không| G["Không dùng history: đóng hoặc khởi tạo xóa"]
    E -->|Có| L["ChatClient + Memory Advisor"]
    L <--> M["ChatMemory"]
    M <--> DB[("ChatMemoryRepository")]
    L --> O["Trả lời / cập nhật lượt theo chính sách"]
```

Kiểm tra ở backend trước khi gọi Advisor ngăn người dùng cung cấp ID khác để đọc memory. Tuy nhiên, **chỉ kiểm tra lúc bắt đầu chưa đủ để ngăn mọi race**: nếu hội thoại chuyển sang `DELETING` trong khi model xử lý, vẫn phải ngăn phần ghi cuối hoặc có quy trình xử lý dữ liệu mới sinh đúng trạng thái.

## 7. Ví dụ Java: kiểm tra quyền trước khi dùng Memory Advisor

Ví dụ cấu hình `ChatMemory` và `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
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
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
            MessageChatMemoryAdvisor.builder(memory).build()
        ).build();
    }
}
```

Ví dụ giả định đã có bean `ChatMemoryRepository` phù hợp. Repository có thể dùng RAM để học hoặc backend bền vững để phục hồi qua restart; khả năng persistence và API builder phụ thuộc phiên bản Spring AI và starter được cấu hình.

Một service nên yêu cầu **danh tính đã xác thực** và kiểm tra trạng thái:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationChatService {
    private final ChatClient chatClient;
    private final ConversationRegistry registry;

    ConversationChatService(ChatClient chatClient,
                            ConversationRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    String ask(String authenticatedUserId,
               String conversationId,
               String question) {
        registry.requireWritableByOwner(
            authenticatedUserId, conversationId);

        return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Contract do ứng dụng thiết kế, KHÔNG phải interface Spring AI.
interface ConversationRegistry {
    void requireWritableByOwner(String userId, String conversationId);
}
```

`requireWritableByOwner(...)` phải xác minh owner/tenant, trạng thái `ACTIVE` và deadline theo bản ghi đáng tin cậy. `authenticatedUserId` không nên là tham số client tùy ý; controller lấy nó từ danh tính do server đã xác thực. Với hội thoại khách, phải có cơ chế cấp quyền riêng dựa trên phiên/token đã được server ràng buộc với conversation.

**Ranh giới của ví dụ:** service kiểm tra trước khi gọi model, nhưng chưa tự xử lý tình huống xóa xảy ra *trong lúc* model đang chạy. Phần xử lý đồng thời được trình bày ở mục 10.

## 8. Xóa một hội thoại có kiểm soát

`ChatMemory.clear(conversationId)` là thao tác xóa memory theo ID. Nó hữu ích, nhưng **chỉ phản ánh phạm vi của memory/repository**. Ứng dụng có thể còn:

| Nơi chứa dữ liệu | Nội dung | Cleanup tương ứng |
| --- | --- | --- |
| `ChatMemoryRepository` | Message còn nằm trong memory | `ChatMemory.clear(id)` |
| Kho transcript nghiệp vụ | Các lượt lưu riêng để tra cứu/audit | Xóa hoặc xử lý theo retention/quy định áp dụng |
| `VectorStore` | Embedding, text/chunk và metadata theo hội thoại | Xóa theo định danh/metadata đã quản lý và quyền phù hợp |
| Object storage | Ảnh, audio, video, file đã upload | Xóa object hoặc thu hồi quyền và áp dụng vòng đời dữ liệu |
| Cache/Redis | Các bản sao context/session tạm | Vô hiệu hóa hoặc xóa key tương ứng |
| Log/trace/backup | Dấu vết vận hành hoặc bản sao | Giảm dữ liệu từ đầu; áp dụng retention và quy trình xử lý theo khả năng hệ thống |

Nếu có nghĩa vụ bảo quản một số dữ liệu theo chính sách hoặc pháp luật, phải quản lý mục đích, quyền truy cập và thời hạn riêng, tránh hứa “xóa ngay tất cả” trong khi vẫn có bản sao bắt buộc giữ.

### 8.1. Quy trình xóa theo trạng thái

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Backend
    participant Registry as Conversation Registry
    participant Memory as ChatMemory
    participant Other as Vector/Media/Transcript

    U->>App: Yêu cầu xóa conversation C42
    App->>Registry: Xác thực owner + chuyển ACTIVE/CLOSED -> DELETING
    Registry-->>App: Đã nhận xóa
    App->>Memory: clear(C42)
    App->>Other: Xóa dữ liệu liên quan theo chính sách
    alt Tất cả bước cần thiết hoàn tất
        App->>Registry: Đánh dấu DELETED
    else Có bước thất bại
        App->>Registry: Giữ DELETING, ghi trạng thái cần retry
    end
    App-->>U: Trả trạng thái xử lý phù hợp
```

Đây là luồng logic. Tùy mức độ nhạy cảm và khả năng hạ tầng, việc xóa có thể không hoàn tất trong một HTTP request. API cần phản ánh chính xác trạng thái **đã nhận yêu cầu xóa** so với **đã hoàn tất toàn bộ bước xóa**.

### 8.2. Ví dụ Java cho thao tác xóa

```java
import java.time.Clock;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationDeletionService {
    private final ConversationDeletionRegistry registry;
    private final ChatMemory chatMemory;
    private final ExternalConversationData externalData;
    private final Clock clock;

    ConversationDeletionService(ConversationDeletionRegistry registry,
                                ChatMemory chatMemory,
                                ExternalConversationData externalData,
                                Clock clock) {
        this.registry = registry;
        this.chatMemory = chatMemory;
        this.externalData = externalData;
        this.clock = clock;
    }

    void requestDeletion(String authenticatedUserId, String conversationId) {
        // Tầng registry phải kiểm tra quyền và chuyển trạng thái nguyên tử.
        boolean claimed = registry.claimDeletionForOwner(
            authenticatedUserId, conversationId, clock.instant());

        if (!claimed) {
            // Registry phải phân biệt không có quyền, đã xóa,
            // và yêu cầu đã được tiếp nhận để trả trạng thái phù hợp.
            return;
        }

        // Ví dụ đơn giản: quy trình chạy tuần tự, không phải distributed TX.
        // Nếu bước nào lỗi, giữ DELETING để retry có kiểm soát.
        chatMemory.clear(conversationId);
        externalData.deleteAssociatedData(conversationId);
        registry.markDeleted(conversationId, clock.instant());
    }
}

// Các contract dưới đây do ỨNG DỤNG thiết kế, không phải Spring AI API.
interface ConversationDeletionRegistry {
    boolean claimDeletionForOwner(
        String ownerId, String conversationId, java.time.Instant now);
    void markDeleted(String conversationId, java.time.Instant now);
}

interface ExternalConversationData {
    void deleteAssociatedData(String conversationId);
}
```

Hãy đọc ví dụ như **skeleton để thấy trách nhiệm**, không phải dịch vụ xóa production hoàn chỉnh:

- `claimDeletionForOwner(...)` cần là chuyển trạng thái có điều kiện và phân quyền thật, không phải chỉ `SELECT` rồi `UPDATE` thiếu kiểm soát.
- `deleteAssociatedData(...)` cần quản lý từng kho liên quan, có thể theo dạng bước idempotent và trạng thái riêng.
- Nếu quy trình lỗi giữa chừng, hệ thống phải có đường tiếp tục từ `DELETING`; không chỉ gọi lại `requestDeletion(...)` rồi trả về vì `claimed=false`.
- Không gắn một `@Transactional` JDBC và coi như nó bao phủ `ChatMemory`, vector store, object storage hay lời gọi model ở ngoài transaction đó.
- Nếu dùng job/queue xử lý xóa, cần outbox hoặc cơ chế giao việc bền vững để trạng thái `DELETING` không bị bỏ quên khi ứng dụng restart.

## 9. Xử lý sự kiện logout trong ứng dụng Spring Security

Đối với ứng dụng có tài khoản bền vững, **logout handler thường không gọi `chatMemory.clear` cho mọi conversation**. Nó tập trung kết thúc session/token và thu hồi quyền phiên; những conversation còn được phép giữ tiếp tục tồn tại theo retention.

Với **hội thoại khách tạm** có chính sách xóa khi logout, có thể nối một handler vào luồng logout để **đánh dấu/xếp lịch xóa các conversation do phiên khách sở hữu**:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.logout.LogoutHandler;

// Ví dụ tích hợp Spring Security, dùng contract của ứng dụng.
final class GuestConversationLogoutHandler implements LogoutHandler {
    private final GuestConversationLifecycle lifecycle;

    GuestConversationLogoutHandler(GuestConversationLifecycle lifecycle) {
        this.lifecycle = lifecycle;
    }

    @Override
    public void logout(HttpServletRequest request,
                       HttpServletResponse response,
                       Authentication authentication) {
        var session = request.getSession(false);
        if (session != null) {
            // Lifecycle chỉ thao tác với ID đã được backend gắn cho phiên.
            lifecycle.closeGuestConversationsForSession(session.getId());
        }
    }
}

// Contract do ứng dụng định nghĩa, không phải Spring Security API.
interface GuestConversationLifecycle {
    void closeGuestConversationsForSession(String serverSessionId);
}
```

Trong Spring Security, đăng ký handler theo cách hỗ trợ của phiên bản sử dụng, ví dụ cấu hình `http.logout(logout -> logout.addLogoutHandler(handler))`. Đoạn trên giả định phiên HTTP là khóa để backend tìm các hội thoại khách đã ràng buộc, **không dùng một conversation ID do client gửi vào request logout**.

Lưu ý triển khai:

1. Luồng logout phải thực sự thu hồi/vô hiệu hóa phiên theo cấu hình bảo mật; handler trên không thay thế toàn bộ chức năng logout của Spring Security.
2. Handler nên đánh dấu hoặc enqueue cleanup bền vững thay vì giữ HTTP request chờ xóa nhiều kho từ xa.
3. Nếu sử dụng JWT, SSO hoặc session phân tán, khái niệm logout và thu hồi token có thể khác HTTP session; áp dụng đúng cơ chế authentication đang dùng.
4. Kết thúc phiên đăng nhập của **một thiết bị** không nhất thiết được phép xóa conversation đang hoạt động ở **thiết bị khác**.
5. Không gọi một handler dọn sạch memory theo tài khoản nếu chính sách giữ hội thoại sau logout.

## 10. Race condition: xóa xong rồi history lại xuất hiện

Đây là lỗi quan trọng của hệ thống dùng memory Advisor. Xét hai thao tác chạy song song:

```text
T1 - Request chat:
  1. Kiểm tra C42 là ACTIVE.
  2. Advisor đọc ChatMemory(C42).
  3. Model đang xử lý trong vài giây.

T2 - Xóa hội thoại:
  4. Chuyển C42 sang DELETING.
  5. ChatMemory.clear(C42) thành công.
  6. Xóa media / vector liên quan.

T1 tiếp tục:
  7. Model trả lời.
  8. Advisor ghi U/A mới vào ChatMemory(C42).

Kết quả: C42 đã bị yêu cầu xóa nhưng lại có message mới.
```

Đây là **race giữa trạng thái nghiệp vụ và đường ghi memory**. Chỉ kiểm tra quyền/trạng thái ở đầu request không ngăn được bước 8. `ChatMemoryRepository` đơn thuần không biết hội thoại đã `DELETING` nếu bạn không thiết kế sự phối hợp.

### 10.1. Hướng xử lý

Tùy cam kết sản phẩm và topology:

- **Tuần tự hóa theo conversation:** mọi lượt chat và xóa cùng đi qua cơ chế đồng bộ/key-based queue phù hợp, để quá trình xóa không chen vào lúc một lượt đang commit.
- **Chặn ghi theo trạng thái:** kiểm tra state/version ở điểm commit và đảm bảo dữ liệu không thể được ghi khi `DELETING/DELETED`. Với Advisor có đường ghi tự động, phải dùng hook/policy hoặc wrapper thiết kế phù hợp; không mặc định một check ở controller là đủ.
- **Hủy/từ chối lượt đang chạy:** khi bắt đầu xóa, dừng chấp nhận request mới và xác định xử lý thế nào với request đang thực thi.
- **Cleanup sau các lượt còn chạy:** đợi/drain in-flight requests, khóa phạm vi ID hoặc tổ chức bước xóa cuối có cơ chế đối soát để không còn bản ghi mới.
- **Tombstone và kiểm tra khi đọc:** đánh dấu deleted ở registry để API không đọc/hiển thị dữ liệu còn sót, nhưng vẫn phải xóa dữ liệu vật lý đúng chính sách, không coi việc ẩn là đã xóa.

Nếu ứng dụng chạy nhiều instance, khóa trong một JVM không đủ; cần cơ chế hoạt động xuyên instance và xử lý trường hợp process chết giữa chừng.

### 10.2. Retry của API xóa

Yêu cầu xóa có thể đến hai lần do client timeout. Một API tốt cần idempotent ở mức nghiệp vụ:

- Lần đầu: chuyển `ACTIVE` sang `DELETING`, tạo công việc cleanup.
- Lần tiếp theo: trả trạng thái đã được tiếp nhận hoặc đang xử lý, **không tạo xóa lặp gây hỏng dữ liệu khác**.
- Sau khi hoàn tất: báo đã hoàn tất đúng phạm vi.
- Nếu một bước cleanup lỗi: tiếp tục từ trạng thái chưa hoàn tất, không “bỏ qua vì đã DELETING”.

Các kho dữ liệu thường có hành vi riêng khi xóa đối tượng không còn tồn tại; phải thiết kế retry sao cho xóa lặp không gây rủi ro.

## 11. Hết thời hạn lưu: không chỉ cần một cron xóa

Một triển khai retention nghiêm túc cần hai đường:

1. **Đường truy cập trực tiếp (read/write path):** trước khi đọc/ghi, từ chối conversation đã hết hạn dù job dọn dẹp chưa chạy.
2. **Đường cleanup (sweeper/worker):** định kỳ phát hiện conversation đến hạn, chuyển trạng thái và xóa dữ liệu theo chính sách.

Tại sao cần cả hai? Scheduler có thể chạy chậm, tạm dừng, mất kết nối hoặc restart. Nếu chỉ dựa vào job, một hội thoại hết hạn vẫn có thể được đọc trong khoảng giữa deadline và lần quét tiếp theo.

```mermaid
flowchart TD
    REQ["Request tới conversation C42"] --> CHECK{"Backend: còn hạn, đúng chủ sở hữu, ACTIVE?"}
    CHECK -->|Có| CHAT["Dùng ChatClient + Advisor"]
    CHECK -->|Không| DENY["Từ chối/đóng theo policy"]
    SCHED["Retention sweeper"] --> FIND["Tìm conversation đã hết hạn"]
    FIND --> MARK["Claim trạng thái DELETING có điều kiện"]
    MARK --> CLEAN["Cleanup memory, media, vector, cache, transcript"]
    CLEAN --> DONE{"Các bước cần thiết hoàn tất?"}
    DONE -->|Có| DELETED["Đánh dấu DELETED"]
    DONE -->|Không| RETRY["Ghi lỗi và retry an toàn"]
    RETRY --> CLEAN
```

### 11.1. Dữ liệu cần theo dõi

| Trường nghiệp vụ | Công dụng |
| --- | --- |
| `createdAt` | Điểm bắt đầu của absolute expiration nếu có |
| `lastActivityAt` | Tính inactivity deadline nếu policy dùng |
| `expiresAt` | Thời điểm hội thoại không còn được tiếp tục/đọc theo chính sách |
| `retentionPolicyId` / version | Biết chính sách nào đã được áp dụng |
| `status` | Chặn truy cập và điều phối cleanup |
| `deletionRequestedAt` | Theo dõi yêu cầu xóa và thời điểm cần xử lý |
| `cleanupProgress` | Tránh bỏ sót các kho khi có lỗi một phần |

Các tên trường này là gợi ý cho **metadata nghiệp vụ của ứng dụng**. Spring AI `ChatMemoryRepository` không được mặc định cung cấp các cột hay API tương ứng.

### 11.2. Tuyệt đối không dùng maxMessages làm retention

`MessageWindowChatMemory.maxMessages(12)` chỉ giới hạn số message của chính sách memory. Nó không bảo đảm dữ liệu hết hạn sau 12 ngày và cũng không đảm bảo repository giữ toàn bộ lịch sử khác. Cần thiết kế retention riêng, kể cả khi sử dụng database có TTL.

## 12. Khi có Vector Store và dữ liệu đa phương thức

Một cuộc hội thoại có thể tạo ra thêm các bản ghi không nằm trong memory repository:

```text
conversation C42
  ├── ChatMemoryRepository: user/assistant messages
  ├── VectorStore: ghi chú hoặc đoạn thông tin được embedding
  ├── Object store: ảnh, file âm thanh và tài liệu tải lên
  ├── Transcript/audit: bản ghi nghiệp vụ được phép lưu
  └── Cache/session: tham chiếu hoặc summary tạm
```

**Vector memory:** nếu ứng dụng lưu sở thích của người dùng vào `VectorStore`, cần mang theo owner/tenant và provenance để xóa/cập nhật chính xác. Xóa một conversation không nhất thiết có nghĩa xóa **mọi** sở thích của tài khoản; hãy xác định ký ức nào chỉ thuộc C42 và ký ức nào đã được người dùng đồng ý giữ độc lập.

**Media:** một `UserMessage` có ảnh có thể chỉ lưu metadata hoặc tham chiếu. `ChatMemory.clear(C42)` không chứng minh byte ảnh trong object store đã bị xóa. Quy trình phải kiểm tra quyền sở hữu object và không xóa nhầm file còn được các đối tượng hợp lệ khác tham chiếu.

**Tool events:** một tool call có thể tạo tác dụng phụ (ví dụ gửi email hay tạo đơn hàng). Xóa conversation không có nghĩa tự động hoàn tác hành động nghiệp vụ đã xảy ra. Các dữ liệu cần giữ theo nghĩa vụ pháp lý hoặc quy trình vận hành phải được quản trị riêng, với quyền truy cập và thời hạn phù hợp.

### 12.1. Chặn rò rỉ trước khi xóa vật lý hoàn tất

Khi trạng thái `DELETING` được xác nhận:

- Ngừng cấp lịch sử cho các lời gọi LLM mới.
- Ngừng trả kết quả truy xuất vector thuộc conversation đã bị yêu cầu xóa.
- Thu hồi quyền truy cập media, URL đã ký nếu có thể và kết nối session không hợp lệ.
- Thực hiện cleanup vật lý theo từng hệ thống và theo dõi tiến độ.

Ẩn dữ liệu khỏi API là biện pháp bảo vệ trong quá trình xóa; nó **không thay thế** việc xóa khỏi các kho theo chính sách.

## 13. Quyền riêng tư, chi phí và vận hành

### 13.1. Quyền riêng tư

Lịch sử hội thoại có thể chứa dữ liệu cá nhân, thông tin nội bộ, mã truy cập hoặc tệp nhạy cảm. Một chính sách đúng cần:

1. Chỉ lưu dữ liệu có mục đích rõ ràng và thời hạn phù hợp.
2. Kiểm tra quyền ở backend trước mọi thao tác `get/add/clear` hoặc sử dụng Advisor.
3. Có cơ chế xóa cả các bản sao liên quan theo phạm vi hợp lệ.
4. Che hoặc hạn chế prompt/history trong log và trace; không tạo bản sao nhạy cảm chỉ để debug.
5. Dùng dữ liệu ít nhạy cảm nhất khi kiểm thử; không dùng conversation thật để thử xóa/đồng thời.
6. Phân biệt “xóa một cuộc hội thoại”, “xóa mọi dữ liệu của tài khoản” và “đăng xuất”; mỗi thao tác có phạm vi riêng.

### 13.2. Chi phí

- **Giữ quá lâu** tăng chi phí database, index, object storage, backup và diện tích rủi ro.
- **Giữ quá ít** làm người dùng mất ngữ cảnh cần thiết, có thể phải hỏi lại và tăng lượt gọi model.
- **Cửa sổ dài** làm tăng token khi memory Advisor chèn history vào prompt; không liên quan trực tiếp đến hạn retention.
- **Cleanup nhiều kho** có chi phí vận hành, băng thông và truy vấn; nên xử lý theo batch, giới hạn tải và có theo dõi.
- **Embeddings và bản trích xuất** cũng cần chính sách vòng đời; xóa message gốc mà còn vector index là chi phí và rủi ro không cần thiết.

Mục tiêu không phải luôn xóa sớm nhất hay lưu lâu nhất, mà là **đúng cam kết với người dùng, nhu cầu nghiệp vụ và các giới hạn áp dụng**.

### 13.3. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số conversation `ACTIVE/CLOSED/DELETING` | Theo dõi backlog và sức khỏe quy trình |
| Thời gian từ deadline/yêu cầu xóa đến khi hoàn tất | Kiểm tra SLO về retention/xóa |
| Số tác vụ cleanup lỗi và số lần retry | Phát hiện kho không đồng bộ |
| Số lần truy cập bị chặn vì hết hạn/sai quyền | Kiểm soát ranh giới dữ liệu |
| Số message còn sau thao tác `clear` trong test | Xác minh memory layer |
| Dung lượng/tỷ lệ tăng của media và vector index | Kiểm soát chi phí và bản sao tồn dư |
| Số lượt in-flight tại thời điểm xóa | Đánh giá nguy cơ ghi lại sau cleanup |

Ưu tiên metric không chứa nội dung nhạy cảm; nếu ghi ID để tracing, áp dụng cơ chế bảo vệ và thời hạn phù hợp.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Logout khiến người dùng mất mọi lịch sử đã lưu | Đồng nhất session với conversation hoặc gọi `clear` bừa bãi | Tách chính sách logout khỏi retention của conversation |
| Đăng nhập lại nhưng chat không nhớ | Dùng session ID làm conversation ID hoặc repository chỉ lưu RAM | Dùng ID hội thoại bền vững theo owner; kiểm tra repository |
| Người dùng B đọc được history A | Backend không kiểm tra owner/tenant, dùng ID chung | ACL trước Advisor và memory; kiểm thử truy cập chéo |
| Hội thoại hết hạn vẫn truy cập được | Chỉ có cron cleanup, chưa chặn read/write path | Kiểm tra `expiresAt` và status ở mỗi request |
| `clear` thành công nhưng dữ liệu vẫn xuất hiện trong RAG | Vector index chưa được xóa/thu hồi quyền | Đồng bộ cleanup và filter truy xuất |
| Xóa ảnh mà vẫn còn URL có thể truy cập | Object lifecycle/quyền truy cập chưa xử lý | Thu hồi quyền và xóa object theo policy |
| Xóa xong lại xuất hiện message | Request LLM đang chạy ghi sau `clear` | Ngăn ghi bằng state/version, phối hợp in-flight và cleanup |
| Hai request xóa tạo lỗi hoặc xóa nhầm | Không có idempotency, trạng thái delete thiếu bảo vệ | Claim DELETING nguyên tử, retry các bước idempotent |
| Conversation bị “đóng” nhưng vẫn có lượt mới | Chỉ đổi trạng thái UI, server không kiểm tra | Bảo vệ `ACTIVE` ở backend và đường commit |
| TTL xóa dữ liệu sớm hơn cam kết | TTL backend không khớp retention | Tách timeout, TTL, retention và kiểm thử failover |
| Hết thời hạn nhưng backup còn tồn tại | Quy trình backup/restore có retention riêng | Công bố và vận hành vòng đời bản sao đúng yêu cầu |
| Xóa một conversation làm mất sở thích dùng chung | Không phân định ký ức theo nguồn/owner | Gắn provenance và phạm vi xóa cho vector memory |

## 15. Năm bài thực hành

### Bài A — Phân biệt session và conversation

Tạo tài khoản A có hai cuộc hội thoại C1/C2. A đăng nhập ở S1, gửi một số lượt vào C1, đăng xuất rồi đăng nhập bằng S2. Kiểm tra S1 không được tiếp tục gọi API, S2 vẫn được truy cập C1/C2 theo policy. Sau đó tạo tài khoản B cố dùng C1 để đọc history.

**Đạt khi:** quyền phiên đăng nhập tách khỏi vòng đời hội thoại và B bị từ chối trước khi truy xuất memory.

### Bài B — Chính sách khách và logout

Tạo một conversation khách gắn với session backend. Khi logout, đánh dấu conversation là `CLOSED` hoặc `DELETING` theo policy đã định. Thử mở lại bằng session mới không có quyền.

**Đạt khi:** không có đường rò rỉ history từ một phiên khách đã kết thúc; quy trình cleanup có thể chạy tiếp khi hệ thống restart.

### Bài C — Inactivity và retention

Giả lập đồng hồ bằng `Clock` được tiêm vào service. Tạo `createdAt`, `lastActivityAt`, `expiresAt` cho hai conversation: một còn hạn và một đã quá hạn. Tắt scheduler rồi thử đọc/ghi trực tiếp bằng API.

**Đạt khi:** conversation đã hết hạn bị chặn ngay cả khi cleanup job chưa chạy. Bật job, kiểm tra nó chuyển trạng thái và xóa dữ liệu theo đúng phạm vi.

### Bài D — Race giữa chat và xóa

Trong môi trường kiểm thử, dùng một fake ChatModel có thể chờ để giữ T1 đang xử lý; cho T2 yêu cầu xóa conversation cùng ID. Sau khi T2 bắt đầu xóa, cho T1 hoàn tất và kiểm tra `ChatMemory.get(id)` cùng trạng thái trong registry.

**Đạt khi:** không có message mới được phép xuất hiện sau khi quy trình xóa đã hoàn tất, và mọi request mới với ID đã xóa đều bị chặn. Nếu hệ thống chưa đảm bảo, trình bày cơ chế khóa/phiên bản hoặc drain in-flight để sửa.

### Bài E — Xóa xuyên memory, vector và media

Tạo conversation có message, một embedding có nguồn từ C1 và một ảnh mẫu trong object store. Yêu cầu xóa C1 rồi giả lập lỗi ở bước xóa vector. Kiểm tra C1 vẫn `DELETING`, bị chặn truy cập, tác vụ cleanup có thể retry và cuối cùng mới chuyển `DELETED`.

**Đạt khi:** có thể xác minh trạng thái ở từng kho, xử lý lỗi một phần và không xóa nhầm nội dung thuộc conversation khác.

## 16. Câu hỏi ôn tập

1. Vì sao `userId`, `sessionId` và `conversationId` không nên là cùng một giá trị?
2. Trong trường hợp nào logout nên giữ lại hội thoại và trong trường hợp nào cần khởi tạo xóa?
3. Vì sao conversation ID khó đoán vẫn chưa phải một cơ chế phân quyền?
4. `CLOSED` khác `DELETING` ở đâu, và vì sao không nên cho phép lượt chat mới ở `DELETING`?
5. Session timeout, inactivity timeout, TTL, retention và `maxMessages` khác nhau như thế nào?
6. Vì sao scheduler chưa chạy không được phép trở thành lý do để đọc conversation đã hết hạn?
7. `ChatMemory.clear(id)` đã đủ để xóa ảnh và ký ức trong `VectorStore` chưa?
8. Làm sao một request LLM đang chạy có thể tái tạo message sau khi `clear`?
9. Khi xóa nhiều kho và một bước lỗi, trạng thái nào giúp retry mà không mở lại quyền truy cập?
10. Với logout trên một thiết bị, tại sao không nhất thiết phải xóa conversation vẫn dùng được ở thiết bị khác?
11. Vì sao việc xóa một conversation không nhất thiết phải xóa mọi sở thích lâu dài của người dùng?
12. Cần kiểm tra gì khi chuyển repository từ RAM sang JDBC/NoSQL để giữ lịch sử sau restart?
13. Làm thế nào đo thời gian hoàn tất yêu cầu xóa mà không đưa nội dung chat nhạy cảm vào log?

**Ghi nhớ:** **đăng xuất là sự kiện xác thực**, còn **đóng, hết hạn và xóa hội thoại là chính sách vòng đời dữ liệu**. Với Spring AI, `conversationId` chọn history cho `ChatMemory` và Advisor, nhưng quyền truy cập và trạng thái của nó phải do backend kiểm soát. Hãy tách session khỏi conversation, từ chối truy xuất ngay khi hết hạn/đang xóa, xử lý request đang chạy, dùng quy trình xóa có thể retry qua `ChatMemoryRepository`, `VectorStore` và media store, đồng thời thực thi retention và đo chi phí theo đúng cam kết của sản phẩm.
