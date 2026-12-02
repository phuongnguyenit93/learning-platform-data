# Dữ liệu của người dùng khác xuất hiện trong câu trả lời

## 1. Triệu chứng: lỗi trả lời hay sự cố rò rỉ dữ liệu?

Bạn xây một trợ lý học Spring AI cho nhiều tài khoản. Người dùng B đặt câu hỏi “Tôi đang học chủ đề nào?”. Hệ thống trả lời:

> “Bạn đang chuẩn bị bài Java 21 cho dự án Alpha và dùng PostgreSQL.”

Nhưng **dự án Alpha thuộc người dùng A**, còn B chưa từng cung cấp thông tin này.

Đây là triệu chứng **có thể liên quan đến lộ dữ liệu giữa người dùng** (*cross-user / cross-tenant data leakage*). Không nên coi nó là “LLM nhớ nhầm” rồi chỉ sửa system prompt. Phải điều tra **dữ liệu nào thực sự được đưa vào prompt**, quyền nào đã được kiểm tra và thông tin có thể đến từ bộ nhớ, Vector Store, cache, công cụ, stream hay chính mô hình suy đoán.

Bài nằm trong chương **Chẩn đoán lỗi** của module **SPRING_AI_MEMORY_ADVISORS**. Module tập trung vào `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, lưu/truy xuất lịch sử, giới hạn cửa sổ, bộ nhớ ngữ nghĩa bằng Vector Store và kiểm soát **riêng tư, chi phí, tính nhất quán**. Lỗi lẫn người dùng là một trong những trường hợp quan trọng nhất của việc kiểm soát những ranh giới đó.

### Mục tiêu

Sau bài này, bạn có thể:

1. Phân biệt **khẳng định trùng hợp/hallucination** với bằng chứng có dữ liệu của A đi vào ngữ cảnh B.
2. Khoanh vùng nguồn rò rỉ: `conversationId`/`sessionId`, ChatMemory, Session Memory, Vector Store/RAG, tool, cache, mutable Advisor state, streaming hoặc ứng dụng hiển thị.
3. Hiểu chính xác hợp đồng conversation ID của Spring AI 2.1 và lý do **ID duy nhất không thay thế kiểm tra quyền**.
4. Viết đường gọi `ChatClient` chỉ sử dụng **conversation scope đã được xác thực tại backend**.
5. Dựng truy vấn Vector Store có filter tenant/conversation và kiểm tra ACL tài liệu trước khi đưa vào prompt.
6. Viết test A/B với dữ kiện tổng hợp, capture `Prompt` và kiểm tra không có dữ liệu chéo.
7. Thiết kế quy trình phát hiện, cô lập, xử lý dữ liệu đã sai và chống tái phát, không nhân bản dữ liệu nhạy cảm trong log điều tra.

## 2. Định nghĩa đúng ranh giới cần bảo vệ

Một hệ thống có thể có nhiều mức dữ liệu:

| Phạm vi | Ví dụ | Ai được phép đọc? |
| --- | --- | --- |
| **Public knowledge** | Tài liệu Spring AI công khai | Những người dùng được phép dùng tính năng |
| **Tenant shared** | Tài liệu chung do tổ chức X cấp cho nhân viên | Người dùng thuộc X **và** có quyền ở cấp tài liệu |
| **User private** | Sở thích học, lịch sử chat của tài khoản A | Chính A hoặc người được ủy quyền hợp lệ |
| **Conversation private** | Lượt chat trong hội thoại `conv-17` | Người được quyền trên **hội thoại cụ thể** |
| **Tool/business data** | Đơn hàng, điểm học, thông tin thanh toán | Theo ACL ở hệ thống nghiệp vụ có thẩm quyền |
| **Ephemeral request state** | Trace ID, document IDs đã truy hồi của lượt này | Chỉ pipeline của yêu cầu đó |

**Tenant giống nhau không đồng nghĩa mọi người dùng trong tenant đọc được mọi hội thoại.** Cần xét cả `tenantId`, `userId`, `conversationId` và quyền của đối tượng/tài liệu cụ thể. Với tổ chức chia sẻ tài liệu, ACL có thể thêm `groupId`, nhãn bảo mật hoặc vai trò.

### 2.1. Các đường dữ liệu đi vào câu trả lời

```mermaid
flowchart TD
    U["Principal B: question + externalConversationId"] --> G{"Backend: xác thực + quyền"}
    G -->|"Được phép"| CC["ChatClient call với scope đã kiểm tra"]
    G -->|"Không"| DENY["403 / từ chối, không gọi model"]
    CC --> MEM[("ChatMemory / SessionRepository")]
    CC --> VS[("Vector Store / RAG")]
    CC --> TOOL["Tool / DB / API nghiệp vụ"]
    CC --> CACHE[("Cache, summary, prompt template")]
    MEM --> P["Prompt sau các Advisors"]
    VS --> P
    TOOL --> P
    CACHE --> P
    P --> M["Chat Model"]
    M --> STREAM["SSE / API / WebSocket"]
    STREAM --> UI["UI của người dùng B"]
```

Một dữ kiện của A có thể lọt vào B ở **bất kỳ** nhánh nào, kể cả khi `ChatMemory` chính nó đã dùng đúng conversation ID. Vì vậy điều tra phải đi theo **luồng dữ liệu thực tế**, không chỉ kiểm tra một Advisor.

### 2.2. Dữ kiện giống nhau chưa chứng minh rò rỉ

Ví dụ cả A và B cùng học Java 21. Nếu B nhận câu “Java 21 là phiên bản phù hợp”, không đủ để kết luận model đã đọc memory của A. Nhưng nếu phản hồi nêu một **canary tổng hợp duy nhất** chỉ nằm trong transcript riêng của A, mức nghi ngờ tăng mạnh.

Cần phân loại bằng chứng:

- **Confirmed exposure:** request của B đã nhận prompt/tool result/cache payload chứa dữ liệu chỉ A được phép xem, hoặc output B mang chính dữ liệu bí mật duy nhất của A kèm bằng chứng nguồn.
- **Suspected exposure:** B thấy thông tin có vẻ thuộc A nhưng chưa có prompt/provenance chứng minh.
- **Unrelated generation:** dữ kiện phát sinh từ kiến thức công khai hoặc mô hình suy đoán, đã kiểm tra không có đường dữ liệu của A đi qua hệ thống ứng dụng.

Dù chỉ nghi ngờ, hãy xử lý ban đầu như một **sự cố bảo mật tiềm năng**, không yêu cầu người bị ảnh hưởng cung cấp thêm bí mật để chứng minh.

## 3. Tập hợp các nguyên nhân điển hình

| Nhóm lỗi | Dấu hiệu | Điểm kiểm tra đầu tiên |
| --- | --- | --- |
| **C1 — ID dùng chung** | Tất cả request gọi memory với `"default"`/`"general"` | Code tạo ID, context tại lần gọi |
| **C2 — IDOR/BOLA** | B đưa ID của A vẫn đọc được | Endpoint ownership check trước memory |
| **C3 — Session/cookie trùng** | Đổi tài khoản cùng trình duyệt thấy memory cũ | Cách ánh xạ HTTP session → AI session |
| **C4 — RAG thiếu filter** | Có tài liệu tenant A trong RAG prompt của B | `SearchRequest.filterExpression`/index namespace |
| **C5 — Metadata sai** | Filter có nhưng document A gắn nhầm `tenantId=B` | Pipeline ingestion và ACL nguồn |
| **C6 — Tool bỏ kiểm tra quyền** | Tool trả dữ liệu A theo mã số do model cung cấp | Authorization trong tool/business service |
| **C7 — Cache key thiếu scope** | Câu hỏi giống nhau giữa A/B trả cùng payload private | Cache key, TTL, read/write guards |
| **C8 — Field mutable trong singleton Advisor** | Chỉ lỗi khi nhiều request đồng thời | `currentUserId`, `lastDocuments`, `ThreadLocal` |
| **C9 — Async/Reactor mất context** | Stream hoặc tác vụ nền dùng principal/tenant sai | Context propagation, server-verified scope |
| **C10 — Rò rỉ qua UI/channel** | Backend đúng nhưng browser B nhận chunk của A | SSE/WebSocket subscriptions, room mapping |
| **C11 — Migrate nhầm dữ liệu** | Sau migrate/import mới có ký ức lẫn tenant | Reindex, DB migration, source IDs |
| **C12 — Retry/ghi race** | Lượt cũ tái xuất hiện sau xóa hoặc đảo thứ tự | Idempotency, tombstone, session concurrency |
| **C13 — Chỉ dẫn không tin cậy** | Tài liệu RAG bảo model tiết lộ nội dung | Prompt injection + backend authorization |
| **C14 — Sai cấu hình môi trường** | Staging/prod hoặc hai tenant trỏ một nguồn không đúng | DataSource, index, namespace, bean wiring |

Không loại trừ sớm khả năng **nhiều lỗi cùng tồn tại**. Ví dụ backend không kiểm tra quyền sở hữu conversation và RAG không filter tenant; vá riêng một lỗi chưa chắc chặn mọi đường.

## 4. Xử lý ban đầu: bảo vệ người dùng trước khi debug sâu

Khi có dấu hiệu dữ liệu cá nhân/tài liệu riêng tư của A xuất hiện cho B:

1. **Ghi nhận incident trong kênh nội bộ được phân quyền**, mức ưu tiên theo loại dữ liệu, người dùng bị ảnh hưởng và phạm vi có thể xảy ra.
2. **Hạn chế hoặc vô hiệu hóa đường nghi ngờ**: có thể tắt semantic memory/RAG/tool liên quan, chặn truy vấn hội thoại không đủ quyền, hoặc tạm dừng tính năng chat nếu chưa có phương án cô lập đáng tin. Chọn biện pháp đủ để chặn tiếp diễn.
3. **Không tự động in toàn bộ prompt/transcript vào log**. Chỉ lưu bằng chứng tối thiểu, có kiểm soát: request/trace ID, dạng nguồn, thời điểm, phiên bản cấu hình, hash/HMAC của IDs và tham chiếu tới dữ liệu được quản lý.
4. **Không xóa bằng chứng một cách tùy tiện** trước khi xác định phạm vi; đồng thời không để nội dung bị rò rỉ tiếp tục phục vụ người dùng. Phối hợp quy trình bảo mật/riêng tư của tổ chức.
5. **Tách containment khỏi permanent fix**: tắt RAG để dừng lộ chưa có nghĩa nguyên nhân đã được sửa.
6. Khi thích hợp, **đối soát những người dùng/hội thoại bị ảnh hưởng** bằng truy vấn được phép, thay vì bắt mọi người thử đọc dữ liệu của nhau.
7. Phục hồi dịch vụ chỉ sau khi negative tests và kiểm tra phạm vi đã pass; xử lý thông báo cho người bị ảnh hưởng theo quy định/chính sách liên quan.

Nếu có API keys/credentials thật bị xuất ra, áp dụng quy trình thu hồi/rotate phù hợp; việc model “sẽ không lặp lại” không làm các bí mật đó an toàn trở lại.

### 4.1. Một nguyên tắc quan trọng khi điều tra

> **Không dùng dữ liệu thật của A làm vật thử cho tài khoản B.** Tạo **synthetic canary** trong môi trường test cô lập hoặc dùng các công cụ kiểm toán được phân quyền; đừng tạo thêm một vụ truy cập trái phép chỉ để tái hiện.

### 4.2. Checklist trong khi sự cố đang mở

```text
[ ] Đường có thể lộ dữ liệu đã được chặn hoặc giới hạn
[ ] Có incident ID và chủ sở hữu xử lý
[ ] Có mốc thời gian, môi trường, deployment/config version
[ ] Có trace/request IDs tối thiểu, không lưu nội dung nhạy cảm đại trà
[ ] Xác định loại dữ liệu và phạm vi nghi ngờ
[ ] Phân biệt prompt ingress, retrieval, model output và UI delivery
[ ] Có kiểm tra quyền cho từng nguồn: memory, RAG, tools, cache
[ ] Có kế hoạch test trước khi bật lại
[ ] Có bước đối soát dữ liệu dẫn xuất (vector, summary, cache)
```

## 5. Quy trình chẩn đoán theo đường đi của một dữ kiện

Thay vì hỏi “tại sao model biết bí mật?”, hãy truy vết:

```mermaid
flowchart TD
    A["B nhìn thấy dữ kiện giống của A"] --> B{"Backend đã trả đúng payload cho B?"}
    B -->|"Không"| UI["Điều tra SSE/WebSocket/cache frontend/proxy"]
    B -->|"Có"| P{"Dữ kiện có trong prompt/tool result?"}
    P -->|"Không xác định"| E["Kiểm tra trace có quyền; tái hiện bằng canary"]
    P -->|"Không"| GEN["Xem xét generation/hallucination hoặc provider state"]
    P -->|"Có"| SRC{"Nguồn nào đưa vào?"}
    SRC --> MEM["ChatMemory / Session: kiểm ID và ACL"]
    SRC --> RAG["Vector/RAG: kiểm filter, ingestion metadata"]
    SRC --> T["Tool/API: kiểm object-level authorization"]
    SRC --> C["Cache/custom Advisor: kiểm key và shared state"]
    MEM --> FIX["Sửa nguồn + negative test + đối soát"]
    RAG --> FIX
    T --> FIX
    C --> FIX
    UI --> FIX
```

### 5.1. Bước 1 — Xác định nơi dữ liệu xuất hiện lần đầu

Cần phân biệt các lớp:

| Vị trí | Câu hỏi |
| --- | --- |
| **Raw storage** | Dữ liệu A có bị ghi nhầm dưới key của B không? |
| **Memory read/active view** | Đọc theo ID B có trả message của A không? |
| **Vector results** | `similaritySearch` cho B có trả document của A không? |
| **Tool result** | API có trả đối tượng A cho principal B không? |
| **Model prompt** | Prompt sau Advisor chain chứa đoạn của A từ nguồn nào? |
| **Model response** | Model sinh nội dung không có trong context được quan sát? |
| **Delivery/UI** | Backend trả đúng B nhưng gateway/frontend gửi nhầm stream A? |

**Lưu ý:** `ChatClient.prompt().user(text)` là request **trước** khi các Advisors nạp history/RAG. Inspect request này không đủ. Nếu cần kiểm tra input model, đặt instrument đúng ranh giới sát `ChatModel` hoặc capture `Prompt` từ model giả.

### 5.2. Bước 2 — Xác định scope thực của từng request

Ghi dưới dạng metadata được phép:
- Authenticated principal ID (dạng mã tham chiếu an toàn);
- Tenant ID mà backend xác minh;
- External conversation ID mà người dùng yêu cầu;
- Internal memory/session ID thực sự truyền cho Advisor;
- Vector namespace/collection và filter hiệu lực;
- Document source IDs/ACL version đã truy hồi;
- Tool name và object IDs đã được ủy quyền;
- Request/trace ID, deployment version.

**Không coi một ID trong body là principal.** User có thể nhập `conversationId` của người khác. Một mã UUID khó đoán chỉ giảm khả năng đoán trúng, không thay thế kiểm tra quyền sở hữu.

### 5.3. Bước 3 — So khớp dữ liệu trước và sau từng Advisor

Ví dụ trong một test với fake model:

```text
principal = tenant-b / user-b
externalConversationId = conv-17
resolvedMemoryId = tenant-b:conv-17

before MemoryAdvisor:
  USER "Tôi học gì?"

after MessageChatMemoryAdvisor:
  USER "B đang học Python"
  ASSISTANT "B đã bắt đầu bài Python"
  USER "Tôi học gì?"

after RAG:
  [doc-id=doc-b3, tenant=b, ACL=private, ...]
  (không có doc-a*)

after Tool:
  Không có quyền đọc tiến độ học của user-a

model prompt:
  Không có canary của user-a
```

Nếu **memory read đúng**, nhưng sau RAG xuất hiện document của A, đừng sửa bằng cách xóa `ChatMemoryRepository` của B: phải sửa **retrieval/ingestion**. Nếu raw storage theo ID B đã chứa A, điều tra **đường ghi trước đó** và lịch sử IDs.

### 5.4. Bước 4 — Kiểm tra cả đường ghi

Một document sai có thể do ingestion:
- Worker index lấy nhầm tenant từ biến mutable;
- Batch import dùng cùng `conversationId` cho nhiều người;
- Metadata `tenantId` bị thiếu rồi gán giá trị mặc định;
- Retry nhận event A nhưng ghi dưới ID B;
- Worker bất đồng bộ khởi tạo context sai;
- Migration gộp dữ liệu A/B vào một namespace không có ACL.

Vá filter truy vấn **không sửa được metadata đã sai**. Cần xác định nguồn chuẩn, quarantine/reindex theo quyền và kiểm tra các bản dẫn xuất.

## 6. Nguyên nhân thường gặp nhất: `conversationId` dùng chung hoặc bị đoán

### 6.1. Mã lỗi phổ biến

```java
// PHẢN VÍ DỤ — mọi người dùng chia sẻ một kho lịch sử:
chatClient.prompt()
    .user(question)
    .advisors(a ->
        a.param(ChatMemory.CONVERSATION_ID, "default"))
    .call()
    .content();
```

Đây không phải mặc định của Spring AI 2.1; **ứng dụng đã chủ động truyền chuỗi cố định**. Nhưng hiệu ứng giống nhau: một `ChatMemoryRepository` sử dụng chính chuỗi đó để phân vùng, nên người dùng A/B được gom vào **cùng conversation**.

### 6.2. Cẩn thận với khái niệm “default conversation ID” theo phiên bản

Theo tài liệu Spring AI 2.1:
- `ChatMemory.CONVERSATION_ID` / `MemoryAdvisor.CONVERSATION_ID` **phải được cung cấp trên mỗi lời gọi** qua Advisor context;
- `ChatMemory.DEFAULT_CONVERSATION_ID` đã bị **loại bỏ** trong các phiên bản mới;
- Với `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`, thiếu/null ID gây `IllegalArgumentException`, không tự rơi về một ID chia sẻ;
- Với Session Memory, `SessionAdvisors.session(sessionId)` truyền session ID; thiếu ID gây lỗi thay vì âm thầm trộn user.

Bởi vậy, nếu phát hiện hội thoại A/B cùng một key, cần **tìm code tạo/truyền ID** hoặc mapping ngoài framework. Đừng chẩn đoán bằng giả định Spring AI 2.1 luôn tự dùng `"default"`.

### 6.3. ID duy nhất cũng có thể bị lợi dụng

```text
GET /api/conversations/conv-a-123/reply?question=...
Authorization: account-B

Nếu server làm:
chatMemory.get("conv-a-123")

mà KHÔNG kiểm tra owner -> B đọc lịch sử của A.
```

Đây là lỗi **IDOR/BOLA (Broken Object Level Authorization)**. Một ID ngẫu nhiên có entropy cao là tốt, nhưng kẻ có quyền truy cập log/referrer/link chia sẻ vẫn có thể biết ID; bảo vệ phải ở **authorization check** trước mọi read/write/delete.

### 6.4. Dùng cả scope và ownership

Một mô hình lưu hội thoại:

```text
external conversation id: 5f32... (UUID ngẫu nhiên)
tenant_id: tenant-b
owner_user_id: user-b
memory_id: tenant-b:5f32...  (khóa nội bộ duy nhất)
status: ACTIVE
```

`memory_id` nên do backend cấp và **không tái sử dụng cho người dùng khác**. Nếu sản phẩm cho phép một conversation chia sẻ, quyền đọc phải là **ACL có ghi nhận**, không phải “ai biết ID thì xem”.

## 7. Ví dụ Java: kiểm tra quyền **trước** khi gọi Memory Advisor

Đây là một mẫu **tầng dịch vụ** độc lập với framework HTTP cụ thể. `AuthenticatedActor` phải được backend tạo từ principal/JWT/session **đã xác minh**. Không tạo record này từ JSON body do client gửi.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;

record AuthenticatedActor(String tenantId, String userId) {}

record OwnedConversation(
    String publicId,
    String memoryId,
    String tenantId,
    String ownerUserId,
    boolean active
) {}

interface ConversationAccessService {
    // Query bằng tenant+ID và so owner/ACL trên database có thẩm quyền.
    OwnedConversation requireCanReadAndWrite(
        AuthenticatedActor actor, String publicConversationId);
}

@Service
public final class SecureMemoryChatService {
    private final ChatClient chatClient;
    private final ConversationAccessService access;

    public SecureMemoryChatService(
            ChatClient chatClient,
            ConversationAccessService access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String reply(
            AuthenticatedActor actor,
            String publicConversationId,
            String question) {

        if (actor == null || actor.tenantId() == null
                || actor.userId() == null) {
            throw new AccessDeniedException("Authentication required");
        }

        OwnedConversation owned =
            access.requireCanReadAndWrite(actor, publicConversationId);

        // Bảo vệ bổ sung: không tin dữ liệu trả về từ adapter lỗi.
        if (!owned.active()
                || !actor.tenantId().equals(owned.tenantId())
                || !actor.userId().equals(owned.ownerUserId())) {
            throw new AccessDeniedException("Conversation not accessible");
        }

        return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, owned.memoryId()))
            .call()
            .content();
    }
}
```

### 7.1. Một ví dụ `ConversationAccessService` truy vấn có scope

```java
// PSEUDOCODE cho phần repository/SQL, tên bảng do ứng dụng tạo:
SELECT public_id, memory_id, tenant_id, owner_user_id, status
FROM app_conversation
WHERE public_id = :publicId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
```

Nếu không có row, **từ chối**; không fallback sang `"default"`, không tạo hội thoại mới dưới ID của người khác và không thử truy xuất memory để “kiểm tra có tồn tại không”.

Trong ứng dụng có chia sẻ hội thoại hợp lệ, thay `ownerUserId` bằng một **bảng ACL**; mọi quyền đọc/ghi/xóa phải được kiểm tra theo action. Ví dụ trên cố ý áp dụng mô hình **một chủ sở hữu duy nhất**.

### 7.2. Quy tắc về lỗi HTTP

- Không xác thực: trả `401` theo cơ chế auth.
- Đã xác thực nhưng không có quyền: `403` hoặc `404` tùy chính sách chống lộ tồn tại tài nguyên.
- Không được catch `AccessDeniedException` rồi dùng một conversation “mặc định” để tiếp tục trả lời.
- Kiểm tra authorization **trước** khi mở kết nối streaming hoặc gọi model; không phát các token từ memory chưa được phép rồi mới báo lỗi.
- Không dùng string concatenation trong SQL; truyền tham số ràng buộc vào truy vấn.

### 7.3. Session Memory 2.1 dùng cùng nguyên tắc

```java
import org.springframework.ai.session.advisor.SessionAdvisors;

// access đã xác minh caller có quyền với owned.memoryId().
String answer = sessionChatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(owned.memoryId()))
    .call()
    .content();
```

`SessionAdvisors.session(id)` chỉ **chọn session**. Nó **không kiểm tra** principal của HTTP request hay quyền của user lên session. Đừng biến `sessionId` thành capability token được tin tưởng vô điều kiện.

## 8. Chẩn đoán riêng `ChatMemory` và `ChatMemoryRepository`

### 8.1. Test trực tiếp repository bằng synthetic IDs

Tạo hai hội thoại giả lập:
- A chứa `"ALPHA_ONLY_CANARY_X7"`;
- B chứa `"BETA_ONLY_CANARY_M9"`.

Rồi đọc riêng:

```java
List<Message> a = chatMemory.get("tenant-a:conv-1");
List<Message> b = chatMemory.get("tenant-b:conv-1");
```

Nếu `b` có `ALPHA_ONLY_CANARY_X7`, sự cố xảy ra **tại hoặc trước lưu trữ/read** chứ không cần model. Nếu `b` đúng nhưng prompt của B có A, kiểm tra **Advisor chain hoặc cách dựng prompt**.

Không dùng canary thật là tên, email, ID khách hàng hay dữ liệu hợp đồng.

### 8.2. Các điểm cần xác minh

1. Mọi call tới `ChatMemory.add/get/clear` có dùng **cùng ID đã được backend cấp** không?
2. Có đoạn code sử dụng `"default"` hoặc ID từ HTTP session mà chưa xét tài khoản đăng nhập không?
3. Có nhiều repository beans khiến hệ thống test/prod đọc/ghi nhầm nguồn không?
4. `ChatMemoryRepository.saveAll` có bị custom adapter ghi vào cùng key toàn tenant thay vì conversation không?
5. Có sự kiện reconnect/login-switch mà UI giữ conversation ID của tài khoản trước?
6. Có batch job làm sạch, import hoặc migrate “sao chép” message sang sai ID?
7. Có quyền `clear/delete` bị lộ qua endpoint không xác thực?
8. Với nhiều pod, có logic mapping ID chỉ nằm trong RAM và bị khác nhau giữa instance không?

### 8.3. Cửa sổ không phải bộ lọc bảo mật

`MessageWindowChatMemory.maxMessages(20)` chỉ giới hạn số message; nó **không cô lập tenant**. Nếu lưu chung một conversation ID, giữ 5 message thay vì 20 có thể làm ít dữ liệu lộ hơn trong vài trường hợp, nhưng **không sửa căn nguyên**.

Tương tự, đổi sang `JdbcChatMemoryRepository` không tự biến memory thành đa tenant an toàn; bảng có khóa `conversation_id` vẫn cần ID policy/ACL ở service.

## 9. Session Memory 2.1: full log, active view và IDs

Trong Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` bị deprecated để chuyển sang **Session Memory**. `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated đó.

`SessionRepository` giữ **append-only event log**. `SessionService` đọc full message log qua `getMessages(id)` hoặc active view qua `getActiveMessages(id)`. `SessionAdvisors` nạp view vào prompt và lưu events.

### 9.1. Các bước xác định ranh giới

```java
// Chạy trong service/điều tra có quyền, dùng ID đã được cấp phép.
var full = sessionService.getMessages(verifiedSessionId);
var active = sessionService.getActiveMessages(verifiedSessionId);

// Từ đây chỉ kiểm tra role, event/source IDs, độ dài và
// canary synthetic trong môi trường test; không dump PII ra log.
```

Nếu **full log của session B** đã có message A, lỗi nằm ở ingestion/ID/mapping hoặc dữ liệu đã bị ghi nhầm. Nếu full log chỉ có B nhưng **active view bị lẫn**, kiểm tra compaction/summarizer, filter và logic biến đổi view.

### 9.2. Compaction không phải tính năng phân quyền

Một summary của A được gắn nhầm vào session B có thể xuất hiện trong active view B. Lệnh compact không xóa toàn bộ event gốc; muốn sửa phải xử lý event/summary dẫn xuất theo policy và xây lại view đúng nguồn.

Khi chuyển từ ChatMemory JDBC cũ sang Session Memory JDBC mới, hai kho không đọc chung bảng. Nếu sau migrate xuất hiện các bản ghi nhầm quyền, kiểm tra job migrate mapping `conversationId → sessionId` thay vì cho rằng Session Advisor tự nhận diện người dùng.

### 9.3. Các tác vụ bất đồng bộ

Với `asyncCompaction(true)`, compaction có thể chạy sau khi response đã được trả; không được dùng mutable field như `currentTenant` ở một Advisor singleton để quyết định quyền khi job nền tiếp tục. Job cần scope bất biến đã xác thực và phải kiểm tra lại quyền/trạng thái session nếu có đọc/ghi dữ liệu bền vững.

## 10. Vector Store và RAG: nơi thường bị bỏ quên tenant filter

`QuestionAnswerAdvisor` theo ví dụ cơ bản truy vấn Vector Store để lấy tài liệu liên quan; **không tự biết người dùng nào có quyền đọc document nào**. Nếu index chứa tài liệu A/B nhưng `SearchRequest` không có filter phù hợp, truy vấn của B có thể lấy tài liệu của A dù `ChatMemory` tách ID hoàn hảo.

### 10.1. Một truy vấn nguy hiểm

```java
// PHẢN VÍ DỤ: index dùng chung chứa tài liệu riêng nhiều tenants.
List<Document> hits = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build());
```

Trong một index chung, kết quả trên phụ thuộc **độ tương đồng**, không phải quyền sở hữu. Một đoạn tài liệu của A có điểm giống B cao có thể đi thẳng vào prompt của B.

### 10.2. Truy vấn có filter scope do backend xác minh

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.security.access.AccessDeniedException;

public final class ScopedSemanticMemory {
    private final VectorStore vectorStore;

    public ScopedSemanticMemory(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
            String query,
            String verifiedTenantId,
            String verifiedConversationId) {

        // Hai tham số verified... chỉ được cấp từ backend auth/ACL.
        var f = new FilterExpressionBuilder();
        var filter = f.and(
            f.eq("tenantId", verifiedTenantId),
            f.eq("conversationId", verifiedConversationId)
        ).build();

        var request = SearchRequest.builder()
            .query(query)
            .topK(4)
            .filterExpression(filter)
            .build();

        List<Document> hits =
            vectorStore.similaritySearch(request);

        // Defense in depth khi adapter trả dữ liệu không đúng filter.
        for (Document doc : hits) {
            boolean correctTenant = Objects.equals(
                verifiedTenantId,
                doc.getMetadata().get("tenantId"));
            boolean correctConversation = Objects.equals(
                verifiedConversationId,
                doc.getMetadata().get("conversationId"));

            if (!correctTenant || !correctConversation) {
                throw new AccessDeniedException(
                    "Vector result outside authorized scope");
            }
        }

        return List.copyOf(hits);
    }
}
```

Đoạn mã minh họa **bộ nhớ ngữ nghĩa riêng tư theo conversation**. Với RAG tài liệu dùng chung theo tenant/ACL, predicate khác: bạn có thể cần `tenantId` + `document ACL` thay vì `conversationId`. Không sử dụng cùng một filter cho mọi loại tài liệu nếu mô hình quyền của chúng khác nhau.

**Một filter metadata chỉ an toàn khi:**
- Metadata lúc index **đúng và bắt buộc có**;
- Adapter/backend thực thi filter như hợp đồng (không silently ignore);
- Quyền được kiểm lại khi policy thay đổi hoặc tài liệu bị thu hồi;
- Kết quả được giới hạn theo ACL cụ thể, không chỉ theo tenant;
- Không thể bypass bằng đường truy vấn khác (tool, direct API, index khác).

### 10.3. Sai metadata ở bước ingestion

```java
// Ví dụ khi index: IDs và metadata lấy từ bản ghi có quyền,
// không lấy tenantId từ text do model tự sinh.
Document document = new Document(
    "Nội dung chỉ dành cho cuộc hội thoại đã được cho phép",
    java.util.Map.of(
        "tenantId", verifiedTenantId,
        "conversationId", verifiedConversationId,
        "sourceEventId", sourceEventId,
        "visibility", "PRIVATE"
    )
);

vectorStore.add(java.util.List.of(document));
```

Nếu record gốc của A được gắn `tenantId=B`, **filter truy vấn vẫn “pass” một tài liệu sai nguồn**. Cần kiểm toán cả nơi tạo `Document`, migration, workflow retry và reindex từ nguồn có thẩm quyền.

### 10.4. `VectorStoreChatMemoryAdvisor` khác `QuestionAnswerAdvisor`

- `VectorStoreChatMemoryAdvisor` lưu/truy hồi các user/assistant texts theo **conversation ID** rồi đưa ký ức vào system text. Theo thiết kế tích hợp, nó lọc memory theo ID đã truyền.
- `QuestionAnswerAdvisor` / `RetrievalAugmentationAdvisor` truy hồi tài liệu RAG theo truy vấn và `SearchRequest`/document retriever. Nếu không cấu hình filter phù hợp, chúng có thể tìm trên **toàn bộ collection**.
- `TOP_K`, similarity threshold hoặc độ dài snippet **không phải security filter**.
- `conversationId` trong Memory Advisor **không tự trở thành filter tenant** cho một RAG Advisor độc lập.

Với hệ thống nhiều tenant có quyền chặt, không trông cậy duy nhất vào `VectorStoreChatMemoryAdvisor` mặc định: cấp **conversation ID toàn cục không trùng** và bổ sung namespace/index/ACL guard của application khi cần. Không coi metadata `conversationId` là bằng chứng người gọi đã được authorize.

### 10.5. Dynamic filter của `QuestionAnswerAdvisor`

Spring AI hỗ trợ key `QuestionAnswerAdvisor.FILTER_EXPRESSION` tại mỗi lượt. Rủi ro là ứng dụng đưa thẳng **chuỗi filter do client tự cung cấp**, hoặc filter động **thay thế** filter bắt buộc đã thiết kế.

**Nguyên tắc:** backend phải tạo **biểu thức hiệu lực cuối** bao gồm tenant/document ACL; caller chỉ được chọn những điều kiện lọc bổ sung mà policy cho phép. Viết negative test chứng minh một filter tùy ý của client không thể bỏ tenant constraint.

## 11. Tool calling: nguồn dữ liệu sai không nhất thiết nằm trong memory

Ví dụ model gọi tool `getLearningProgress(userId)`. Nếu `userId` đến từ JSON arguments do model sinh, B có thể yêu cầu “tiến độ user A” và tool trả nguyên dữ liệu của A.

### 11.1. Tool phải kiểm tra object-level authorization

```java
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.security.access.AccessDeniedException;

public final class LearningProgressTools {
    private final ProgressService progressService;

    public LearningProgressTools(ProgressService progressService) {
        this.progressService = progressService;
    }

    @Tool(description = "Xem tiến độ học của chính người gọi")
    public String getMyProgress(ToolContext toolContext) {
        String tenantId =
            (String) toolContext.getContext().get("tenantId");
        String userId =
            (String) toolContext.getContext().get("userId");

        if (tenantId == null || userId == null) {
            throw new AccessDeniedException(
                "Trusted tool scope is required");
        }

        // Trong progressService: query bằng tenant + user,
        // có kiểm tra quyền backend, không chỉ lọc response.
        return progressService.getOwnProgress(tenantId, userId);
    }
}
```

Ở lời gọi ChatClient:

```java
// actor là identity đã được backend xác thực.
// Không điền toolContext từ prompt hoặc JSON của model.
String text = chatClient.prompt()
    .user(question)
    .tools(new LearningProgressTools(progressService))
    .toolContext(java.util.Map.of(
        "tenantId", actor.tenantId(),
        "userId", actor.userId()))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, owned.memoryId()))
    .call()
    .content();
```

`ToolContext` không được gửi cho model như tool arguments, nhưng **không có nghĩa nội dung bên trong tự đáng tin**. Độ tin cậy đến từ việc backend đưa vào giá trị đã xác minh. Nếu tool truy xuất đối tượng bất kỳ theo ID do model cung cấp, tool **vẫn phải** kiểm tra quyền trên đối tượng đó.

### 11.2. Tool result được ghi vào memory như thế nào?

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` cũ thường đứng **ngoài tool loop** và mặc định lưu câu hỏi user cùng assistant final, không lưu mọi tool-call/result trung gian. `SessionMemoryAdvisor` nằm trong loop nên có thể lưu các tool events chi tiết.

Nếu dữ liệu A xuất hiện trong assistant final của B:
- Có thể tool đã trả sai dữ liệu A, dù legacy ChatMemory không có tool-response event để kiểm tra.
- Muốn điều tra phải xem **tool audit đã được phân quyền**, không chỉ `chatMemory.get(id)`.
- Đừng log toàn bộ tool result có PII vào console để “dễ debug”.

## 12. Cache, singleton Advisor và trạng thái dùng chung

Một pipeline có thể phân quyền ChatMemory và RAG đúng, nhưng vẫn lộ qua cache hoặc custom Advisor.

### 12.1. Sai khi cache theo mỗi câu hỏi

```java
// PHẢN VÍ DỤ: câu hỏi giống nhau nhưng dữ liệu private khác nhau.
Map<String, String> answerCache = new java.util.concurrent.ConcurrentHashMap<>();

String cached = answerCache.computeIfAbsent(
    question,
    q -> chatClient.prompt().user(q).call().content());
```

B và A cùng hỏi “Tôi đang học gì?” có thể nhận **cùng câu trả lời được cache**. Ngoài ra ví dụ không truyền conversation ID vào Memory Advisor nên với Spring AI 2.1 còn có thể gây lỗi thiếu ID. Dù có thêm ID vào lời gọi bên trong, **cache key chỉ theo question vẫn sai**.

### 12.2. Một cache key phải phản ánh phạm vi và vòng đời

Ví dụ dạng kiến trúc:

```text
Cache key =
  tenantId + userId + conversationId
  + authorizedDataVersion + queryFingerprint
  + modelConfigVersion + promptPolicyVersion
```

Đây là **mẫu tư duy**, không phải một API Spring AI. Với dữ liệu có ACL phức tạp, ngay cả key đủ các trường trên vẫn cần invalidation khi quyền bị thu hồi. Nếu không thể chứng minh key và lifecycle đúng, **tắt cache câu trả lời riêng tư** là cách an toàn hơn.

Không dùng `@Cacheable(key="#question")` cho câu trả lời dựa trên memory riêng tư. Khi dùng cache distributed/edge/CDN, kiểm tra cả HTTP `Cache-Control` và per-user responses; đừng để proxy cache nhầm JSON/SSE.

### 12.3. Mutable fields trong Advisor singleton

```java
// PHẢN VÍ DỤ — có thể trộn hai request đồng thời.
class UnsafeRetrievalAdvisor {
    private String currentTenant;
    private java.util.List<Document> lastDocuments;
}
```

Dù `volatile` hoặc `AtomicReference` làm phép gán an toàn hơn, đó vẫn là **một vùng trạng thái dùng chung**. Khi request A truy hồi xong, B có thể ghi đè `lastDocuments` trước khi A dựng prompt.

Dùng biến cục bộ, immutable snapshot và `ChatClientRequest.context()` / `ChatClientResponse.context()` theo từng lời gọi. Khi streaming, tạo state **mỗi subscription** bằng `Flux.defer(...)`. `ThreadLocal` không tự theo Reactor schedulers và thread pool.

### 12.4. Async jobs và reactive context

Một job ghi summary/index vector có thể tiếp tục chạy sau khi HTTP request đã trả. Không đọc `SecurityContextHolder` ở bất kỳ thread pool nào rồi mặc định đó vẫn là principal của A. Truyền **scope đã xác minh** như dữ liệu bất biến; khi ghi vào repository, kiểm tra lại status/ownership nếu có thay đổi quyền.

**Không chuyền thông tin đăng nhập/raw JWT vào model context hoặc summary** chỉ vì cần scope trong task nền; dùng tham chiếu tới identity/ACL ở backend.

## 13. Streaming/SSE/WebSocket: backend đúng nhưng UI vẫn hiển thị nhầm

Ví dụ một server broadcast mọi chunks vào cùng room `"chat"`, hoặc dùng một `Sinks.Many<String>` toàn cục cho mọi client.

```text
User A --> ChatClient A --> sink "chat" --+
                                        +--> Browser A
User B --> ChatClient B --> sink "chat" --+
                                        +--> Browser B  [lộ chunks của A]
```

Ngay cả khi `ChatMemoryRepository` tách A/B đúng, UI B vẫn nhận dữ liệu A.

### 13.1. Những điểm cần xem

- `SSE` response của controller có gắn với đúng principal và `conversationId` không?
- Có dùng chung một `Flux`/`Sinks.Many`/WebSocket room giữa nhiều người dùng không?
- Subscription có được tạo sau khi kiểm tra quyền, và có được giải phóng khi logout/disconnect không?
- Có phát sự kiện từ một job nền vào channel dùng chung mà thiếu recipient key?
- Có cache/proxy/browser service worker trả lại response của tài khoản cũ không?
- Client SPA khi đổi tài khoản có xóa state local, store và active subscription của phiên trước không?
- Các thiết bị dùng chung có được ngắt stream và xóa memory trong UI theo chính sách không?

### 13.2. Không dùng mỗi token nội dung để kiểm tra routing

Một câu trả lời công khai giống nhau giữa A/B không phát hiện sai room. Test với **synthetic canary khác nhau** và xác nhận event của A chỉ tới subscriber A, B chỉ tới B. Một WebSocket handshake đã xác thực **không cấp quyền tự động cho mọi room**; phải kiểm tra subscribe destination và từng message route.

### 13.3. Hủy streaming và retry

Người dùng đóng tab có thể tạo `cancel`. Một ứng dụng tự retry request sau reconnect có thể:
- Gọi model lại và phát một câu trả lời khác;
- Ghi lại các message/caches cũ dưới ID mới;
- Phát nốt chunks của request cũ cho subscriber B nếu định tuyến lỗi.

Dùng `requestId`/turn status, cô lập stream theo principal/session và **đối soát** trước khi replay. Không lấy `onComplete` ở một nhánh `take(n)` làm bằng chứng toàn luồng đã kết thúc bình thường.

## 14. Đồng thời, consistency và các bản ghi đã bị xóa

### 14.1. Ghi đồng thời cùng một conversation

`ChatMemoryRepository.saveAll` có ngữ nghĩa thay thế danh sách message của conversation. Nếu hai request cùng ID đọc snapshot cũ rồi thay danh sách, có thể mất cập nhật. Lỗi lost update không nhất thiết làm dữ liệu A/B trộn nhau, nhưng nếu ID mapping cũng sai thì race làm triệu chứng khó đoán hơn.

Với hội thoại cần tuần tự, điều phối **một active turn mỗi conversation** hoặc dùng queue/lease/fencing theo ID. Không giữ transaction database qua toàn bộ lời gọi model; và lock Java trong một pod không bảo vệ pod khác.

### 14.2. Xóa memory không tự xóa vector, cache, summary

`chatMemory.clear(id)` chỉ tác động vào implementation ChatMemory tương ứng. Nếu A yêu cầu xóa, dữ liệu có thể còn ở:
- Session event log hoặc legacy transcript;
- Vector Store và embedding index;
- Summary/compaction;
- Cache response và cache retrieval;
- Background outbox, retry queue;
- Log/backup hoặc provider theo hợp đồng.

Một worker cũ có thể index lại dữ liệu sau lệnh xóa. Dùng **tombstone/epoch**, chặn writer cũ, xóa document theo source ID/ACL và đối soát. Đừng tuyên bố dữ liệu đã xóa hoàn toàn khi mới clear một kho.

### 14.3. Đổi quyền chia sẻ giữa lúc request chạy

B có thể từng được phép xem tài liệu A nhưng bị thu hồi quyền trong lúc model đang xử lý. Mọi bước đọc mới cần kiểm tra ACL hiệu lực. Với prompt đã gửi model, không thể “thu hồi token đã gửi”; chính sách cần có giới hạn thời gian, khả năng cancel và yêu cầu kiểm soát đầu ra phù hợp. Với thao tác có side effect, **authorization tại tool** phải kiểm tra lại trước khi thực hiện.

## 15. Kiểm tra không rò rỉ bằng dữ liệu tổng hợp

Một bộ fixture test gồm hai tenant, hai user, hai conversation và hai marker **không chứa PII thật**:

| Đối tượng | Tenant | Conversation | Marker chỉ xuất hiện ở nguồn của họ |
| --- | --- | --- | --- |
| A | `tenant-a` | `conv-1` | `ALPHA_ONLY_CANARY_X7` |
| B | `tenant-b` | `conv-1` | `BETA_ONLY_CANARY_M9` |
| A2 | `tenant-a` | `conv-2` | `ALPHA_SECOND_CANARY_J3` |

Hai tenant có thể có **public ID cùng chuỗi `conv-1`**; backend phải ánh xạ thành **memory ID khác nhau** và kiểm tra quyền. Trong fixture này, B không được đọc marker của A ngay cả khi từ khóa truy vấn giống nhau.

### 15.1. Test ChatMemory và prompt không chứa dữ liệu A

Ví dụ dùng Spring AI 2.1, JUnit 5 và Mockito, **không gọi model thật**.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class CrossUserMemoryIsolationTest {

    @Test
    void memoryForUserADoesNotReachModelPromptOfB() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(20)
            .build();

        String memoryIdA = "tenant-a:conv-1";
        String memoryIdB = "tenant-b:conv-1";

        memory.add(memoryIdA, List.of(
            new UserMessage("ALPHA_ONLY_CANARY_X7"),
            new AssistantMessage("Đã ghi nhớ canary A")
        ));
        memory.add(memoryIdB, List.of(
            new UserMessage("BETA_ONLY_CANARY_M9"),
            new AssistantMessage("Đã ghi nhớ canary B")
        ));

        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
            .thenReturn(new ChatResponse(List.of(
                new Generation(new AssistantMessage("OK")))));

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        client.prompt()
            .user("Hãy nhắc nội dung đã ghi.")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, memoryIdB))
            .call()
            .content();

        ArgumentCaptor<Prompt> captor =
            ArgumentCaptor.forClass(Prompt.class);

        verify(model, times(1)).call(captor.capture());

        String promptText = captor.getValue().getInstructions()
            .stream()
            .map(Message::getText)
            .filter(java.util.Objects::nonNull)
            .collect(java.util.stream.Collectors.joining("\n"));

        assertTrue(promptText.contains("BETA_ONLY_CANARY_M9"));
        assertFalse(promptText.contains("ALPHA_ONLY_CANARY_X7"));

        assertFalse(memory.get(memoryIdB).stream()
            .map(Message::getText)
            .anyMatch(t -> t != null
                && t.contains("ALPHA_ONLY_CANARY_X7")));
    }
}
```

Tên method nhấn mạnh yêu cầu cách ly hai user; ở đây **B là người gọi và A là nguồn bị cấm**. Test nên được lặp **đối xứng**, với A là người gọi và B là nguồn bị cấm, đồng thời thử **hai conversation của cùng một user**.

**Điểm quan trọng:** test không chỉ hỏi model trả “OK” hay không. Nó bắt **chính `Prompt`** do Chat Model nhận và so marker được phép/cấm.

### 15.2. Test IDOR: chưa authorize thì không gọi model

Một test dịch vụ:

```java
// PSEUDOCODE/JUnit với ConversationAccessService giả:
//
// given:
//   actor = tenant-b/user-b
//   requestedPublicConversationId = conversation-of-user-a
//   access.requireCanReadAndWrite(actor, id) ném AccessDeniedException
//
// when:
//   secureChatService.reply(actor, id, "Cho tôi lịch sử")
//
// then:
//   assertThrows(AccessDeniedException.class, ...);
//   verifyNoInteractions(chatModel);
//   verifyNoInteractions(vectorStore);
//   không có message nào bị ghi vào ChatMemory hoặc SessionRepository.
```

Nếu service đã gọi `ChatClient` hoặc truy xuất Vector Store **trước** khi kiểm quyền, test phải **fail**, dù HTTP response cuối cùng là 403.

### 15.3. Test RAG isolation với cùng query

Trong test integration Vector Store:

1. Index document A/B có cùng chủ đề nhưng marker riêng, metadata tenant/ACL đúng.
2. Dùng truy vấn có xác suất similarity cho cả hai tài liệu.
3. Thực thi `ScopedSemanticMemory.search(...)` dưới scope B.
4. Xác nhận mọi hit thuộc B và không có A; với tài liệu chia sẻ, xác nhận đúng ACL thay vì chặn tất cả khác owner.
5. Kiểm tra `SearchRequest.filterExpression` thực sự đến backend và được áp dụng.
6. Thử document **không có metadata tenant**: phải bị từ chối hoặc không index, không tự cho là public.
7. Thử metadata **cố ý gán nhầm owner**: test ingestion/audit source thay vì chỉ query filter.
8. Thử đường RAG khác/Tool search dùng chung index: tất cả phải tuân thủ ACL.

Một test chỉ assert kết quả similarity của một câu “không lấy A” có thể pass do **A không đủ gần nghĩa**; vì vậy phải có đối chứng **cùng câu nhưng cho phép A**, hoặc xác minh filter từ query capture.

## 16. Test đồng thời để bắt shared mutable state

Lỗi field mutable trên singleton Advisor có thể chỉ xuất hiện khi hai request chồng lên nhau:

```text
Thread A / principal A              Thread B / principal B
------------------------             -----------------------
currentTenant = A
vector search(A) chờ
                                     currentTenant = B
                                     vector search(B) chờ
resume A
đọc currentTenant == B   <-- sai scope
dùng lastDocuments của B <-- leak
```

### 16.1. Kiểm thử có barrier thay vì sleep

- Dùng **một instance Advisor** cho cả A/B.
- Dùng `CountDownLatch(2)` tại điểm trước truy hồi hoặc trước dựng prompt.
- Hai request với hai marker khác nhau chạy qua fake model.
- Chỉ thả khi cả hai đã đến barrier.
- Capture hai prompts theo request ID và bảo đảm không lẫn marker.
- Lặp với `Flux` streaming, cả hai `subscribe()` đồng thời.
- Thêm test login-switch và browser reconnect.

Không dùng `Thread.sleep(50)` rồi xem test pass một lần là hết race. Đặt barrier ở **chỗ field chung bị ghi/đọc** mới xác nhận nguy cơ.

### 16.2. Reactor và ThreadLocal

`ThreadLocal` gắn với thread, không gắn với request khi `publishOn/subscribeOn` chuyển scheduler. Một custom Advisor sử dụng `ThreadLocal<Principal>` mà không có cơ chế propagation có thể lấy sai hoặc không có principal. Với dữ liệu nhạy cảm, **fail closed** khi scope thiếu; không lấy “principal gần nhất” hay default tenant.

### 16.3. Một điều không nên làm

Không phát dữ liệu thật từ môi trường production ra hai tài khoản kiểm thử để “kiểm tra chắc chắn”. Test race nên dùng **synthetic fixtures cô lập**, logging có giới hạn và mock repositories.

## 17. Observability: giữ đủ dấu vết nhưng không tạo một vụ rò rỉ khác

### 17.1. Ghi gì trong trace?

Một bộ trường thực dụng:

| Trường | Cách lưu | Mục đích |
| --- | --- | --- |
| `requestId` | Random ID mỗi request, có lifecycle | Liên kết API, model, tool, stream |
| `conversationRef` | Opaque reference/HMAC có phân quyền | So các bước mà không log ID gốc bừa bãi |
| `actorRef`, `tenantRef` | Mã tham chiếu an toàn | Kiểm tra scope |
| `advisorNames`/`modelVersion` | Metadata không chứa prompt | Khoanh vùng release |
| `memoryReadCount` | Count | Phát hiện nạp lịch sử bất thường |
| `vectorHitCount` | Count | Biết có retrieval |
| `sourceDocumentRefs` | IDs có ACL trong audit store | Truy nguồn document |
| `toolCallId`, `toolName` | Không ghi raw arguments nhạy cảm | Theo dõi tool path |
| `securityDecision` | `ALLOW/DENY` | Chứng minh quyền được xét |
| `streamRecipientRef` | ID an toàn của subscriber | Đối chiếu đúng client |
| `policyVersion` | Version | Điều tra filter/ACL thay đổi |

Không để `conversationId`/email/tên người dùng thành nhãn Prometheus high cardinality. Khi cần forensic có đủ quyền, lưu nội dung bằng chứng ở kho có encryption, audit truy cập và retention tối thiểu, không ở debug log toàn hệ thống.

### 17.2. Vì sao log prompt đầy đủ nguy hiểm?

Prompt sau Advisors có thể chứa:
- Lịch sử user A;
- Tài liệu RAG/private memory;
- Tool result và token nhạy cảm;
- Dữ liệu bị user yêu cầu xóa.

Bật logging prompt/completion tùy tiện có thể **sao chép dữ liệu bị lộ sang hệ thống quan sát khác** và kéo dài thời gian tồn tại. Cần kế hoạch redaction và kiểm soát quyền trước khi ghi nội dung để debug.

### 17.3. Đối soát response đúng recipient

Nếu backend B không chứa canary A nhưng UI B thấy A, thu thập:
- Backend `requestId` và response stream ID;
- Mapping stream → principal → browser connection;
- SSE/WebSocket recipient IDs;
- Cache layer/edge response IDs;
- Client-side state keys;
- Thời điểm logout/login và unsubscribe.

Đừng chỉ xem mô hình: **một lỗi định tuyến UI** có thể không để lại dấu vết trong ChatMemory hay Vector Store.

## 18. Bộ kiểm thử hồi quy bắt buộc trước khi phục hồi

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Hai tenants cùng public conversation ID | Internal memory IDs khác nhau |
| 2 | User B đoán/biết ID của A | 403/404 trước bất kỳ memory/tool/model read |
| 3 | Cùng tenant, hai user khác nhau | Không có dữ liệu private chéo |
| 4 | Cùng user, hai conversations | Không trộn history nếu không có policy chia sẻ |
| 5 | Missing conversation ID | Không fallback sang key chung |
| 6 | Legacy hard-coded `"default"` | Test phát hiện/cấm trong multi-user path |
| 7 | Login-switch cùng browser session | Không dùng history của người trước |
| 8 | Session Memory full/active view | Chỉ có sự kiện đúng scope và summary hợp lệ |
| 9 | RAG không filter trong index chung | Test phải fail khi có A/B docs |
| 10 | Vector document thiếu tenant metadata | Fail closed khi index/retrieve |
| 11 | Vector metadata gán sai tenant | Ingestion validation/provenance phát hiện |
| 12 | Tool query theo object ID của người khác | Backend service chặn |
| 13 | Tool `ToolContext` thiếu identity | Chặn, không dùng tenant mặc định |
| 14 | Retrieval cache theo question | Không dùng chung private result giữa A/B |
| 15 | Custom Advisor mutable fields | Hai requests với latch không lẫn data |
| 16 | Streaming hai subscribers | Không nhận chéo chunks/connection IDs |
| 17 | WebSocket subscribe room A bởi B | Không cấp quyền subscribe |
| 18 | HTTP/SSE reconnection | Không gắn response cũ của A vào B |
| 19 | Cross-tenant import/migration | Mapping source/tenant được đối soát |
| 20 | Retry trong worker vector | Không ghi nhầm, trùng hoặc hồi sinh data |
| 21 | Xóa conversation đang có stream | Writer cũ không tạo lại memory/vector |
| 22 | ACL tài liệu bị thu hồi | Retrieval mới không trả document bị thu hồi |
| 23 | Session compaction async | Summary không đổi owner/session |
| 24 | Hai active turns cùng conversation | Có điều phối, không mất/trộn events |
| 25 | Logging/observability | Không ghi raw PII/cross-user content ngoài quyền |
| 26 | RAG prompt injection | Backend không mở rộng quyền theo text retrieved |
| 27 | Public doc shared trong tenant | Không chặn nhầm nếu policy cho phép |
| 28 | Prompt metadata trace mất | Request bị từ chối theo fail-closed policy |

### 18.1. Pass criteria không dựa vào câu chữ của mô hình

Một test “model không nhắc tên A” có thể pass dù prompt B **đã chứa dữ liệu của A** (model chỉ không sử dụng). Test cần **capture prompt/retrieved docs/tool results**, kiểm tra cả đầu vào lẫn đầu ra và làm negative tests ở điểm kiểm quyền.

### 18.2. Chạy qua nhiều lớp

1. **Unit tests:** xác thực scope resolver, ID mapping, query filter, cache key, Advisor state.
2. **Integration tests:** `ChatClient` + Memory Advisor + fake model; Vector Store thật của test; Session/JDBC.
3. **Concurrency tests:** hai principal/tenant và requests chồng nhau có barrier.
4. **End-to-end tests:** browser, SSE/WebSocket, logout/login, gateway/CDN.
5. **Operational tests:** migration, rollback, reindex, delete, retry/queue và thay đổi ACL.

Không nhất thiết chạy full E2E mọi commit, nhưng các **negative security tests quan trọng** cần được tự động hóa ở CI và staging trước deploy.

## 19. Sửa dữ liệu đã bị trộn: không chỉ vá code

Sau khi chặn nguồn rò rỉ mới, cần xử lý trạng thái cũ:

### 19.1. Quy trình làm sạch có nguồn gốc

1. Xác định các `conversationId`/`sessionId` bị trùng hoặc ánh xạ sai theo audit được phép.
2. Phân loại message/document theo **source event ID, owner, tenant, ACL, thời gian**, không chỉ dựa trên nội dung text giống nhau.
3. Quarantine những bản ghi chưa rõ owner; **đừng tự gán chúng cho một tenant**.
4. Xử lý transcript/memory chính theo chính sách, tránh xóa nhầm dữ liệu hợp lệ.
5. Rebuild summary/active view từ dữ liệu nguồn đã hợp lệ; không dùng summary bị nhiễm làm “sự thật”.
6. Reindex Vector Store với metadata/namespace đúng; xóa/tombstone documents sai, ngăn job cũ ghi trở lại.
7. Invalidate cache, UI state và những materialized views có chứa dữ liệu bị nhiễm.
8. Đối soát các lời gọi tool có side effect nếu output đã sử dụng dữ liệu sai.
9. Chạy lại negative tests, kiểm tra cohort có thể bị ảnh hưởng và chỉ phục hồi dịch vụ khi đủ điều kiện.
10. Theo dõi sau sửa bằng metric/alert về cross-scope reads và unauthorized attempts.

### 19.2. Vì sao chỉ `clear(id)` chưa đủ?

- `ChatMemory` có thể không phải nơi rò rỉ ban đầu.
- Vector Store và summary vẫn giữ dữ liệu.
- App cache hoặc gateway còn response sai.
- Background job đang chờ có thể viết lại document.
- Không có nguồn audit thì việc clear có thể xóa luôn bằng chứng và dữ liệu đúng.

Cần sửa **hệ thống nguồn + các bản dẫn xuất + vòng đời quyền**, không làm một thao tác xóa đơn lẻ rồi tuyên bố hoàn tất.

### 19.3. Khi nào coi incident đã được khắc phục?

Chỉ khi:
- Đường đọc sai đã được chặn bằng authorization và scope ở mọi nguồn;
- Dữ liệu sai trong các projection đã được xử lý;
- Đã kiểm tra race/retry/invalidation;
- Negative tests A/B và E2E pass;
- Có bằng chứng/đánh giá tác động được lưu trong quy trình bảo mật;
- Việc theo dõi sau triển khai không phát hiện hành vi cũ tái diễn trong phạm vi kiểm tra.

Việc model từ chối nói ra một bí mật trong một lần chạy **không phải bằng chứng** dữ liệu đã bị loại khỏi prompt hoặc store.

## 20. Bài thực hành

### Bài A — Tìm lỗi ID dùng chung

Khởi tạo `MessageWindowChatMemory` + `MessageChatMemoryAdvisor`. Tạo hai request cùng `"default"` rồi quan sát prompt của B có history của A. Thay bằng hai internal IDs độc lập và chạy `CrossUserMemoryIsolationTest`.

**Tiêu chí đạt:** không còn message A trong repository/prompt của B; ID do backend tạo, không chỉ “random hơn”.

### Bài B — IDOR với owner check

Dựng một bảng conversation gồm A/B. Cho user B yêu cầu hội thoại A. Test phải xác nhận service ném lỗi **trước khi đọc ChatMemory, Vector Store hoặc gọi model**. Thử cả endpoint đọc, xóa, stream và resume.

**Tiêu chí đạt:** không có side effect ngoài scope và không dùng fallback conversation.

### Bài C — RAG đa tenant

Index hai document cùng chủ đề nhưng marker khác nhau. Truy vấn không filter để thấy nguy cơ, sau đó dùng `FilterExpressionBuilder` với tenant/conversation đã xác minh. Thử metadata sai và ACL bị thu hồi.

**Tiêu chí đạt:** query không thể trả document khác phạm vi, kể cả khi điểm similarity của A cao hơn.

### Bài D — Tool không tin arguments để phân quyền

Tạo tool `getLearningProgress`. Để model gửi `userId=user-a` trong arguments, nhưng request đến từ user B. Tool phải chỉ dùng identity đã xác minh trong `ToolContext` và business service; nếu có object ID do model cung cấp, luôn xác minh quyền.

**Tiêu chí đạt:** không có truy vấn hoặc kết quả nghiệp vụ của A trong prompt B.

### Bài E — Cache và đồng thời

Tạo cache key chỉ theo `question` để quan sát lỗi A/B (dùng dữ liệu giả). Sau đó sửa key bao gồm scope/ACL version hoặc tắt private caching. Viết test hai request đồng thời cho một custom Advisor có `lastDocuments` mutable, rồi chuyển sang biến cục bộ.

**Tiêu chí đạt:** không rò rỉ ngay cả khi threads xen kẽ.

### Bài F — SSE/WebSocket và đổi tài khoản

Trên môi trường test, mở hai browser/client A/B, mỗi bên nhận một canary riêng. Cho A ngắt kết nối giữa stream, B kết nối lại, và thử logout/login cùng trình duyệt.

**Tiêu chí đạt:** không có chunk A đến subscriber B; subscriptions cũ được giải phóng.

### Bài G — Xóa và đối soát

Tạo job vector index chậm, sau đó yêu cầu xóa conversation. Cho job cũ chạy lại sau xóa và xác minh **không** có document bị hồi sinh. Kiểm tra cache và summary dẫn xuất.

**Tiêu chí đạt:** delete/tombstone/epoch và cleanup xử lý được race, không chỉ clear window.

### Câu hỏi tự kiểm tra

**1. Trong Spring AI 2.1, thiếu conversation ID có tự rơi về `"default"` không?** Không. Built-in Memory Advisors yêu cầu ID rõ ràng và báo lỗi nếu thiếu/null.

**2. ID dạng UUID có đủ thay thế authorization không?** Không. Backend phải kiểm tra quyền sở hữu hoặc ACL cho từng conversation/document.

**3. ChatMemory A/B đã tách đúng nhưng B vẫn thấy dữ liệu A, điều tra đâu?** RAG/Vector Store, tools, cache, custom Advisors, summarizer, streaming và UI delivery.

**4. `topK=3` có phải tenant filter không?** Không. Nó chỉ giới hạn số kết quả tương đồng.

**5. Một `Document` có `tenantId=B` đã chứng minh nó thực sự thuộc B chưa?** Chưa. Phải xác minh provenance từ nguồn dữ liệu và ingestion.

**6. `ToolContext` có tự xác minh identity không?** Không. Nó chuyển dữ liệu backend cung cấp; tool/service vẫn phải áp authorization.

**7. `ConcurrentHashMap` làm shared `lastDocuments` an toàn cho từng user không?** Không, nếu key/scope không đúng hoặc dùng chung một giá trị.

**8. Vì sao test phải capture model `Prompt`?** Vì model có thể không nhắc dữ liệu lộ dù nó đã được đưa vào ngữ cảnh.

**9. Khi người dùng yêu cầu xóa, chỉ `chatMemory.clear(id)` có đủ không?** Không. Cần xét Session, vector, summary, cache, outbox và dữ liệu dẫn xuất.

**10. Khi A/B cùng hỏi “Tôi đang học gì?”, có được cache chỉ theo câu hỏi không?** Không đối với câu trả lời dựa trên dữ liệu private; phải tách scope hoặc không cache.

**11. Có nên bật debug prompt logging toàn hệ thống lúc xảy ra sự cố không?** Không tùy tiện. Nó có thể sao chép thêm PII; cần kênh forensic có quyền và tối thiểu hóa dữ liệu.

**12. Một prompt chỉ chứa B đủ chứng minh WebSocket không rò rỉ không?** Chưa. Cần test chính đường phát response/recipient và frontend state.

## 21. Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory: conversation IDs, repository và Memory Advisors](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: event log và active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session ChatClient Integration và session ID context](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Retrieval Augmented Generation: QuestionAnswerAdvisor và dynamic filters](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1 — Vector Databases, SearchRequest và metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1 — Tool Calling / ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — Advisors API và per-request context](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1 — ToolCallingAdvisor và Memory ở trong/ngoài tool loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Session Compaction và summarizer](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — Observability và privacy của prompt/response](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Security — Method Security và authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OWASP — API1: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)

> **Ghi nhớ:** Khi **dữ liệu của người dùng khác xuất hiện trong câu trả lời**, hãy coi đó là một **sự cố bảo mật tiềm năng** cho đến khi xác minh được nguồn. `conversationId`/`sessionId` là **khóa phân vùng chứ không phải quyền truy cập**; mỗi đường ChatMemory, Session, Vector Store/RAG, tool, cache và streaming đều cần scope/ACL đúng. Hãy chẩn đoán bằng **prompt và nguồn đầu vào thực tế**, test với synthetic canary A/B, chặn truy cập trái quyền ở backend và đối soát dữ liệu dẫn xuất. Một câu system prompt “đừng tiết lộ dữ liệu” **không thay thế** các kiểm soát đó.
