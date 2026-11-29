# Xác minh xóa đồng bộ ở kho lịch sử, bộ nhớ và kho vector

> **Chương:** Bảo mật dữ liệu  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Quản lý ngữ cảnh hội thoại Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` và `ChatClient`; kiểm soát quyền riêng tư, chi phí, tính nhất quán khi xóa thông tin ở nhiều nơi.  
> **Nhánh API trong ví dụ:** Spring AI **2.0.x**, Java **17+**, Spring Boot. Các interface `ChatHistoryStore` và `DeletionLedger` trong bài là **thiết kế nghiệp vụ minh họa**, không phải API tích hợp sẵn của Spring AI. Xem mục 19 về Spring AI 2.1.x.

## 1. Tình huống: UI đã xóa thread nhưng trợ lý vẫn nhớ

Ứng dụng trợ giảng Java có một cuộc hội thoại dài. Người dùng chọn **“Xóa hội thoại này và không sử dụng lại nội dung của nó”**. Backend xóa những message hiển thị trên giao diện, đồng thời gọi:

```java
chatMemory.clear(conversationId);
```

Trang web hiện trống. Tuy nhiên, ở cuộc hội thoại mới, trợ lý vẫn nhắc lại một sở thích học tập từ thread đã xóa. Nguyên nhân có thể là dữ liệu đã được sao chép sang **Vector Store**, cache retrieval, transcript/event log hoặc một job index chạy trễ. Xóa giao diện hay xóa một nguồn **không tự đồng bộ** việc xóa đến các nguồn khác.

Các lớp dữ liệu liên quan có trách nhiệm khác nhau:

| Nguồn | Nội dung thường chứa | Phục vụ nhu cầu nào? | Xóa bằng gì? |
| --- | --- | --- | --- |
| **Chat history / event store** | Toàn bộ lượt USER/ASSISTANT, tool events, thứ tự, trạng thái | Transcript, audit sản phẩm, replay | API nghiệp vụ hoặc transaction của history DB |
| **ChatMemoryRepository** | Snapshot thông điệp hiện đang làm ngữ cảnh | `MessageWindowChatMemory` / `MessageChatMemoryAdvisor` | `ChatMemory.clear(conversationId)` hoặc repository `deleteByConversationId` |
| **Memory VectorStore** | `Document`, embedding, text và metadata | `VectorStoreChatMemoryAdvisor` truy hồi ký ức tương đồng | `VectorStore.delete(Filter.Expression)` hoặc `delete(ids)` |
| **Cache/index phụ** | Snapshot prompt, semantic search cache, materialized view | Giảm độ trễ và chi phí | API invalidate/delete riêng |
| **Log, replica, backup, export** | Bản sao, metadata, thông tin chẩn đoán | Vận hành, sự cố, backup | Quy trình retention và xóa theo chính sách |

**Mục tiêu bài học:** thiết kế và **xác minh** một yêu cầu xóa có phạm vi chính xác, không bỏ sót kho lịch sử/memory/vector, không xóa nhầm tenant khác, không để request cũ ghi lại, xử lý lỗi từng phần và nói rõ mức bảo đảm đã đạt.

Trong tiêu đề này, **“xóa đồng bộ”** được hiểu là **phối hợp nhất quán trạng thái xóa giữa các kho**. Không có nghĩa mọi backend đều có transaction chung hoặc mọi bản sao vật lý biến mất ngay khi HTTP request trả về.

## 2. Vì sao phải phân biệt chat history và chat memory?

Spring AI mô tả:

- **Chat memory:** những thông điệp hệ thống giữ để mô hình hiểu ngữ cảnh. `MessageWindowChatMemory` có thể loại những lượt cũ khi vượt `maxMessages`.
- **Chat history:** bản ghi **đầy đủ hơn** các sự kiện hội thoại, dùng để hiển thị, tìm kiếm, audit hoặc khôi phục.
- **Semantic memory:** các ký ức được đưa vào `VectorStore`, chọn lại bằng độ tương đồng ngữ nghĩa thay vì thứ tự thời gian.

`ChatMemory` **không phải là toàn bộ chat history**. Vì thế khi thấy `chatMemory.get(id).isEmpty()`, ta chỉ biết *cửa sổ memory* không còn message được trả về; điều đó không chứng minh transcript/event log hoặc embeddings đã hết.

```mermaid
flowchart LR
    U["Một lượt hội thoại"] --> H[("History DB<br/>đầy đủ")]
    U --> M["MessageChatMemoryAdvisor"]
    M --> R[("ChatMemoryRepository<br/>snapshot")]
    U --> V["VectorStoreChatMemoryAdvisor"]
    V --> VS[("VectorStore<br/>embedding + metadata")]
    H --> UI["Trang lịch sử"]
    R --> PROMPT["Context gần đây"]
    VS --> PROMPT
    PROMPT --> AI["ChatClient / Model"]
    DELETE["Xóa thread"] -. "Phải xử lý từng nguồn" .-> H
    DELETE -.-> R
    DELETE -.-> VS
```

Một hệ thống không nhất thiết có cả ba kho. Trước khi thiết kế xóa, hãy lập **data inventory** theo kiến trúc thực tế: những nơi nào được ghi, những projection nào phát sinh, ai làm chủ, khóa định danh nào dùng để tìm lại?

### 2.1. Đừng coi ChatMemoryRepository là lịch sử đầy đủ

`ChatMemoryRepository.saveAll(conversationId, messages)` trên Spring AI 2.0.x có ngữ nghĩa **thay thế toàn bộ snapshot**. `MessageWindowChatMemory` cắt lượt cũ rồi gọi `saveAll` với danh sách mới. Bản ghi bị eviction có thể không còn trong repository, nhưng vẫn còn trong history DB hoặc Vector Store.

Vì vậy không thể dùng số message hiện có trong `ChatMemoryRepository` để ước tính toàn bộ dữ liệu của một conversation từng được lưu ở mọi backend.

## 3. Định nghĩa “đã xóa” bằng các bảo đảm có thể kiểm chứng

Chia thành **các mức kết quả** để tránh báo thành công quá sớm:

| Mức | Điều kiện | Có thể tuyên bố gì? |
| --- | --- | --- |
| **Chặn sử dụng (access suppression)** | Thread chuyển `DELETING`, read/write path từ chối | “Nội dung đang được ngăn sử dụng và xử lý xóa” |
| **Kho chính đã xử lý** | History và memory delete thành công theo backend | “Các kho chính đã nhận và thực hiện thao tác xóa” *với phạm vi kiểm chứng rõ* |
| **Read path đã sạch** | Kiểm tra có thẩm quyền cho history, memory và vector đều đạt | “Dữ liệu của thread không còn khả dụng qua các đường truy hồi đã kiểm chứng” |
| **Replica/cache đã đồng bộ** | Kiểm tra phù hợp consistency model từng backend | “Các bản sao vận hành trong phạm vi đã nêu đã đồng bộ xóa” |
| **Backup/retention đã hoàn tất** | Đến hạn hủy backup/export hoặc quy trình xóa phù hợp | “Các bản lưu trữ thuộc phạm vi chính sách đã được xử lý” |

Không gộp các mức trên thành một cờ `deleted=true` khi hệ thống không biết nó đại diện cho mức nào. `VectorStore.delete(...)` và `ChatMemory.clear(...)` trả `void`; không cho biết tổng số document đã xóa hay tình trạng replica/backup.

**Một câu hỏi bắt buộc trước khi triển khai:** tiêu chí hoàn tất của sản phẩm là **không còn truy hồi được**, **đã xóa khỏi primary store**, hay **bao gồm cả bản sao/backup**? Quy định rõ yêu cầu bảo mật và cách xác minh cho từng mức.

## 4. Bản đồ dữ liệu và định danh phải có trước khi xóa

Ví dụ user có một thread:

```text
tenantId       = tenant-17
userId         = learner-52
threadId       = 73339f5c-3ed6-4c27-9141-0a44e9e84d07
conversationId = 4df9f6b2-9cf1-485e-a0d6-18aa4c9b8426
deletionId     = d6c2eb2a-89e1-4c0a-8670-6399dd4e8bdd
```

| ID | Vai trò | Cấp/kiểm tra tại đâu? |
| --- | --- | --- |
| `tenantId`, `userId` | Chủ thể được phân quyền | Authentication/authorization service |
| `threadId` | Đường dẫn UI/API người dùng thao tác | Bảng ownership của ứng dụng |
| `conversationId` | Key chuẩn tắc để đọc/xóa memory và vector | Server tra từ thread đã được phép truy cập |
| `deletionId` | Một yêu cầu xóa logic và các lần retry của nó | Deletion ledger (idempotent operation) |
| `eventId`/`documentId` | ID của message/event/vector | Các kho tương ứng hoặc ingestion ledger |

**Không cho client truyền `conversationId` tùy ý rồi chạy delete**. Người dùng B có thể biết ID của người A; biết ID không có nghĩa có quyền xóa. Server phải kiểm tra owner của `threadId`, sau đó lấy **canonical conversation ID**.

### 4.1. Conversation ID phải không gây trùng xuyên tenant

`ChatMemory` và `VectorStoreChatMemoryAdvisor` sử dụng `conversationId` làm khóa scope. Nếu tenant A và B đều dùng `"thread-1"` trong cùng memory/vector store, việc delete-by-conversation có thể trúng cả hai.

Lựa chọn an toàn hơn:

1. Cấp ID opaque **duy nhất trên toàn kho** cho mỗi thread và lưu ánh xạ ownership ở backend.
2. Hoặc chia vật lý collection/index/namespace theo tenant và kiểm tra quy tắc phân vùng.
3. Khi tự quản vector ingestion, thêm metadata `tenantId` và `recordKind` nhất quán để lọc cả loại tài liệu.

**Quan trọng:** `VectorStoreChatMemoryAdvisor` mặc định gắn `conversationId` và `messageType`; không nên giả định nó **tự gắn** `tenantId`/`recordKind`. Filter vào các trường bổ sung chỉ đúng nếu bạn đã chủ động gắn chúng lúc index hoặc đã migration dữ liệu cũ.

### 4.2. Kho nào là nguồn có thẩm quyền?

Khuyến nghị lấy **bảng thread/ownership + lịch sử chuẩn tắc** làm nơi quyết định thread có tồn tại, chủ sở hữu là ai và trạng thái xóa. `ChatMemoryRepository` và `VectorStore` đóng vai trò **read model / projection** phục vụ prompt.

Nếu history đã đánh dấu xóa nhưng vector index vẫn chậm cập nhật, hệ thống **không được tiếp tục truy hồi chỉ vì VectorStore còn document**. Áp dụng trạng thái thread tại read path trước khi gọi Advisor.

## 5. Xây quy trình xóa phối hợp, không dựa vào transaction tưởng tượng

`ChatMemoryRepository`, history SQL và Vector Store có thể chạy trên **ba backend** không chia sẻ transaction. Một lệnh `@Transactional` trong Spring thường chỉ điều khiển resource/transaction manager tương ứng, **không tự rollback được vector API** sau khi history SQL commit.

Nên chọn cơ chế **durable deletion workflow** (saga/job có trạng thái, retry idempotent):

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Conversation API
    participant Auth as Ownership service
    participant L as Deletion ledger
    participant H as Chat history DB
    participant M as ChatMemory
    participant V as VectorStore
    participant Check as Verifier
    User->>API: DELETE thread (deletionId)
    API->>Auth: requireOwner(threadId)
    Auth-->>API: canonicalConversationId
    API->>L: chuyển ACTIVE -> DELETING
    Note over API,L: Chặn request/ghi/read mới
    API->>H: delete/anonymize theo chính sách
    H-->>API: kết quả hoặc lỗi
    API->>M: clear(conversationId)
    M-->>API: kết quả hoặc lỗi
    API->>V: delete(filter conversationId)
    V-->>API: kết quả hoặc lỗi
    API->>Check: kiểm chứng ba kho + cache
    Check-->>API: PASS/PENDING/FAIL
    API->>L: chỉ đánh dấu DELETED khi đạt policy
    API-->>User: trạng thái thực, không báo thành công giả
```

**Tách hai giai đoạn:**

- **Admission/gating:** nhanh chóng chặn việc sử dụng/ghi mới (đưa trạng thái thread thành `DELETING`) và lưu deletion ID để retry nhận lại cùng công việc.
- **Deletion + verification:** xóa từng backend, ghi checkpoint và kiểm chứng; có thể làm đồng bộ nếu nhanh hoặc chạy job nếu lớn/chậm. Dù dùng background worker, việc chặn read/write phải có hiệu lực trước.

Không có một thứ tự xóa history/memory/vector nào tự giải quyết được race condition nếu bạn **không chặn writer trước**. Giữa các bước, giữ trạng thái `DELETING` để thread không được sử dụng.

## 6. Trạng thái deletion có thể kiểm toán nhưng không giữ nội dung đã xóa

Ví dụ trạng thái nghiệp vụ:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETING: yêu cầu hợp lệ
    DELETING --> VERIFYING: các thao tác xóa đã gửi
    VERIFYING --> DELETED: tất cả phép kiểm bắt buộc PASS
    VERIFYING --> PARTIAL: backend lỗi / kiểm chưa đạt
    PARTIAL --> DELETING: retry / reconciliation
    DELETED --> [*]
```

Một record ledger minh họa (không phải schema Spring AI):

```sql
CREATE TABLE conversation_deletion_job (
    deletion_id       UUID PRIMARY KEY,
    tenant_id         VARCHAR(128) NOT NULL,
    conversation_id   VARCHAR(256) NOT NULL,
    state             VARCHAR(24) NOT NULL,
    history_state     VARCHAR(24) NOT NULL,
    memory_state      VARCHAR(24) NOT NULL,
    vector_state      VARCHAR(24) NOT NULL,
    verifier_version  VARCHAR(32) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Đảm bảo cùng conversation không có nhiều job xóa đang tranh chấp:
-- tạo unique/index hoặc state gate phù hợp trong bảng thread.
```

Ở production, schema cần khóa ngoại/ownership, các state được kiểm soát, unique constraint cho admission, concurrency/version (fencing), retention và quyền truy cập. **Không lưu raw message, question hoặc embedding vào deletion job**, vì như vậy chính ledger lại trở thành nơi làm dữ liệu cần xóa còn tồn tại.

Quy tắc cập nhật:

- `history_state`, `memory_state`, `vector_state` chỉ chuyển `VERIFIED` khi có **bằng chứng kiểm tra** phù hợp mức bảo đảm, không chỉ khi lời gọi `delete` trả về.
- Nếu một bước lỗi, giữ trạng thái `PARTIAL/DELETING`; retry những bước cần thiết, không phục hồi dữ liệu cũ.
- Không chuyển `DELETED` khi còn source trong danh sách bắt buộc chưa được kiểm hoặc còn writer chưa được chặn.
- Ledger có thể giữ metadata tối thiểu phục vụ audit, nhưng phải có chính sách retention/xóa phù hợp quyền riêng tư.

## 7. Xóa và xác minh trong kho chat history

History DB nên lưu **toàn bộ sự kiện hội thoại** với owner và `conversationId`. Đó là một kho do ứng dụng quản lý, không phải `ChatMemoryRepository` mặc định của Spring AI.

Giả sử bảng:

```sql
-- Schema minh họa: tên bảng/cột của hệ thống nghiệp vụ, không phải Spring AI.
CREATE TABLE app_chat_event (
    tenant_id          VARCHAR(128) NOT NULL,
    conversation_id    VARCHAR(256) NOT NULL,
    event_id           UUID NOT NULL,
    sequence_no        BIGINT NOT NULL,
    event_type         VARCHAR(40) NOT NULL,
    encrypted_payload  BYTEA NOT NULL,
    PRIMARY KEY (tenant_id, conversation_id, event_id),
    UNIQUE (tenant_id, conversation_id, sequence_no)
);

CREATE INDEX idx_event_conversation
    ON app_chat_event (tenant_id, conversation_id);
```

Khi xóa một thread, mọi thao tác SQL phải có **điều kiện scope đầy đủ**:

```sql
BEGIN;

-- Ownership/trạng thái DELETING đã được kiểm tra ở service.
DELETE FROM app_chat_event
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;

COMMIT;
```

Nếu dùng bảng chứa cả thread metadata, các bảng tool-event, attachment hoặc media phải thuộc cùng **data inventory**. Không dựa vào một lệnh delete trên `app_chat_event` để khẳng định mọi bảng phụ đã sạch.

### 7.1. Phép kiểm mạnh ở history DB

```sql
SELECT COUNT(*) AS remaining
FROM app_chat_event
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;
```

Kết quả `remaining = 0` trên primary sau commit chứng minh **không còn hàng matching scope trong bảng này tại snapshot đọc**. Để bảo đảm nó **tiếp tục bằng 0**, cần chặn write mới hoặc cơ chế version/fencing. Nếu có replica, truy vấn trên primary không tự chứng minh replica/cache đã đồng bộ.

Đừng dùng UI “không còn message” làm bằng chứng DB sạch: UI có thể chỉ ẩn thread, giới hạn phân trang, hoặc đọc từ cache mới bị invalidate.

### 7.2. Hard delete, soft delete và cryptographic erasure

| Chính sách | Ý nghĩa | Cần nói rõ điều gì? |
| --- | --- | --- |
| **Hard delete** | Xóa row/payload khỏi primary data store | Replica, WAL, snapshot và backup có vòng đời riêng |
| **Soft delete** | Đánh dấu `deleted_at`/`is_deleted`, chặn read | Payload vẫn còn trong DB; không được gọi là “xóa vật lý” |
| **Cryptographic erasure** | Hủy khóa mã hóa riêng của phạm vi dữ liệu | Chỉ có ý nghĩa nếu khóa độc lập, không còn bản sao khóa/plaintext |
| **Anonymization** | Loại danh tính theo quy trình đủ mạnh | Chỉ coi dữ liệu không còn nhận dạng được nếu đáp ứng thực tế và yêu cầu pháp lý |

Đừng chọn hard delete hay retention theo một hướng chung cho mọi dữ liệu: có thể có nghĩa vụ bảo quản tối thiểu, legal hold hoặc yêu cầu pháp lý khác. Cần chính sách có thẩm quyền và thông báo rõ những phần được giữ, căn cứ và thời hạn; không lấy soft delete làm bằng chứng đã xóa khỏi hệ thống.

## 8. Xóa và xác minh ChatMemoryRepository

Spring AI 2.0.x cung cấp:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

// 1. API ChatMemory (đúng abstraction được ChatClient sử dụng).
chatMemory.clear(conversationId);
List<Message> active = chatMemory.get(conversationId);

// 2. Nếu cần thao tác trực tiếp repository được cấu hình:
chatMemoryRepository.deleteByConversationId(conversationId);
List<Message> stored =
        chatMemoryRepository.findByConversationId(conversationId);
```

`ChatMemory.clear(id)` thường ủy quyền xóa tới repository bên dưới; **không cần gọi cả hai trong cùng workflow nếu chúng trỏ cùng storage**. Hai cách được trình bày nhằm phân biệt abstraction, không phải yêu cầu gọi xóa hai lần. Nếu ứng dụng có **nhiều repository/memory** khác nhau, phải xác định những store nào thực sự đã được Advisor sử dụng.

### 8.1. Phép kiểm có ý nghĩa

Với một `MessageWindowChatMemory` và repository tương ứng:

```java
chatMemory.clear(conversationId);

if (!chatMemory.get(conversationId).isEmpty()) {
    throw new IllegalStateException(
            "Conversation still has active chat memory");
}

// Nếu sở hữu đúng ChatMemoryRepository đang dùng:
if (!chatMemoryRepository.findByConversationId(conversationId).isEmpty()) {
    throw new IllegalStateException(
            "Conversation still has persisted memory messages");
}
```

Nếu backend có eventual consistency, phép đọc ngay sau xóa có thể cần retry/backoff có giới hạn. Cũng cần xác minh **cả hai phương thức đang truy cập đúng repository/cluster và cùng namespace**; nếu ứng dụng có nhiều bean hoặc nhiều instance dùng RAM cục bộ, kiểm tra một instance chưa chứng minh những instance khác đã sạch.

`ChatMemoryRepository.findConversationIds()` không nên bị lộ ra cho client để “xác minh”: nó có thể liệt kê các ID thuộc tenant khác, và một số backend có giới hạn kết quả hoặc định nghĩa khác nhau cho snapshot rỗng. Đọc bằng **đúng conversation ID đã được xác thực** là phép kiểm phù hợp hơn.

### 8.2. Xóa khỏi memory không phải xóa khỏi history

`MessageWindowChatMemory` có thể đã eviction những lượt cũ; hiện tại repository chỉ còn:

```text
USER:      "Tôi học Spring AI."
ASSISTANT: "Chúng ta tiếp tục về memory."
```

Trong history DB còn 500 event cũ. `chatMemory.clear(id)` trả memory về `[]`, nhưng không xóa 500 event đó. Ngược lại, xóa history DB mà không `clear(id)` có thể để lại vài message cuối trong `ChatMemoryRepository` và đưa chúng vào prompt của lần gọi sau.

## 9. Xóa và xác minh VectorStoreChatMemoryAdvisor

`VectorStoreChatMemoryAdvisor` lưu message trong `VectorStore` để truy hồi bằng similarity. Đối với thiết kế Spring AI 2.0.x, các document memory được phân vùng theo metadata `conversationId`; metadata `messageType` giúp phân biệt role. Chúng không phải một danh sách `Message` theo thứ tự như `ChatMemoryRepository`.

`VectorStore` cung cấp những phương thức xóa:

```java
// org.springframework.ai.vectorstore.VectorStore
void delete(List<String> documentIds);
void delete(Filter.Expression expression);
void delete(String filterDsl);
```

- `delete(List<String>)` nhận **ID của document vector**, **không** nhận conversation ID.
- `delete(Filter.Expression)` xóa theo metadata filter nếu backend/adapter hỗ trợ đúng.
- `delete(String)` tiện dụng nhưng cần tránh ghép DSL với input chưa kiểm soát.

### 9.1. Xóa mọi vector của một conversation

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

// canonicalConversationId đã được service kiểm tra ownership.
Filter.Expression scope = new FilterExpressionBuilder()
        .eq("conversationId", canonicalConversationId)
        .build();

memoryVectorStore.delete(scope);
```

**Điều kiện quan trọng:** `memoryVectorStore` phải là **chính index/collection** mà `VectorStoreChatMemoryAdvisor` ghi. Nếu một `VectorStore` khác chứa RAG documents, không được dùng nhầm bean hoặc xóa rộng theo một key không có phân vùng dữ liệu.

Khi dùng chung collection giữa memory và RAG, có thể thiết kế filter:

```java
var b = new FilterExpressionBuilder();
Filter.Expression exactMemoryScope = b.and(
        b.eq("conversationId", canonicalConversationId),
        b.eq("recordKind", "CHAT_MEMORY")
).build();
memoryVectorStore.delete(exactMemoryScope);
```

Nhưng `recordKind` **chỉ tồn tại nếu pipeline ingestion của bạn đã gắn trường đó cho tất cả document**. `VectorStoreChatMemoryAdvisor` mặc định không tự tạo khóa ứng dụng này. Nếu dữ liệu cũ thiếu nhãn, filter sẽ bỏ sót; phải có phương án migration/reconciliation có kiểm soát.

### 9.2. Vì sao similaritySearch(topK) không chứng minh xóa đủ?

Đây là **anti-pattern**:

```java
var hits = memoryVectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Spring AI")
                .topK(10)
                .filterExpression(scope)
                .build());

memoryVectorStore.delete(
        hits.stream().map(Document::getId).toList());
```

Giả sử conversation có 250 vector documents. `topK(10)` chỉ tìm tối đa 10 **gần nghĩa nhất với “Spring AI”**. Nó không có nghĩa là liệt kê đủ 250 IDs. Nếu delete đúng 10, **ít nhất 240 document có thể vẫn còn**. Một truy vấn sau đó cho `hits.isEmpty()` chỉ chứng minh không có hit trong query hiện tại, **không** chứng minh mọi vector đã mất.

**Muốn xóa/kiểm đầy đủ:** dùng khả năng **delete-by-filter** nếu backend hỗ trợ, hoặc một **ledger document IDs đầy đủ**, hoặc API native list/count theo metadata với phân trang. Không dùng similarity để liệt kê tất cả.

### 9.3. Khi backend không hỗ trợ delete-by-filter

Một số backend cung cấp native filter delete, số khác cần quét/list ID và xóa theo batch; cũng có backend không hỗ trợ đủ loại biểu thức. Chọn cách phù hợp:

| Khả năng backend | Cách xóa có thể kiểm chứng |
| --- | --- |
| Native delete theo metadata | Gọi `delete(Filter.Expression)`; xác nhận scope/schema và backend semantics |
| Xóa chỉ theo document ID | Giữ ledger `(tenantId, conversationId, documentId)` đầy đủ từ lúc index, xóa batch |
| Có API list/scan theo namespace | Liệt kê **tất cả** IDs có pagination, rồi delete theo batch |
| Không thể enumerate hoặc xóa theo scope chính xác | Đổi cách phân vùng/collection hoặc adapter; **không tuyên bố đã xóa hoàn tất** |

Ledger là **thành phần ứng dụng tự thiết kế**, không tự tồn tại nếu dùng Advisor mặc định. Nếu Advisor tạo ID document bên trong, cần wrapper/ingestion hook hoặc backend hỗ trợ list IDs; không thể suy “đã biết tất cả ID” chỉ từ `VectorStore.similaritySearch()`.

### 9.4. Xác minh vector: yêu cầu API có tính bao quát

`VectorStore` portable API tập trung vào similarity search và delete; **không có phương thức chuẩn đảm bảo liệt kê/count toàn bộ theo metadata giống SQL COUNT** cho mọi backend. Vì vậy thiết kế một **verifier backend-specific**, với hợp đồng:

```text
verifyAbsent(tenantId, conversationId)
    -> ABSENT | PRESENT | INCONCLUSIVE
```

Interface Java `VectorScopeVerifier` cùng enum `VerificationResult` cụ thể được khai báo trong ví dụ ở **mục 10.1**.

- `ABSENT`: backend đã kiểm đủ scope theo mức consistency đã định và không còn document matching.
- `PRESENT`: có ít nhất một document vẫn còn.
- `INCONCLUSIVE`: không đọc đủ, index chưa đồng bộ, API không hỗ trợ list/count đầy đủ hoặc backend lỗi.

**Không quy `INCONCLUSIVE` thành `ABSENT`**. Nếu verifier chưa được triển khai cho backend, hệ thống chỉ có thể báo lệnh delete đã được gửi/acknowledged, chưa có bằng chứng xóa toàn bộ. Dùng SDK native/document ledger hoặc quản lý namespace riêng để tạo phép kiểm đáng tin cậy.

## 10. Java: service phối hợp xóa ba kho

Ví dụ dưới đây kết hợp API **Spring AI thật** (`ChatMemory.clear` và `VectorStore.delete`) với các **port ứng dụng** cho history, ownership, gating và verification. Nó cố ý **không giả vờ** Spring AI có sẵn giao dịch xuyên ba kho.

### 10.1. Các port của hệ thống nghiệp vụ

```java
package com.example.learning.privacy;

import java.util.UUID;

// Identity phải do backend authentication cấp, không xây từ input tùy ý.
record VerifiedIdentity(String tenantId, String userId) {}

record DeletionScope(
        String tenantId, String conversationId, UUID threadId) {}

interface DeletionGate {
    // Atomically: require ownership + chuyển ACTIVE -> DELETING,
    // hoặc trả lại scope của cùng deletionId đã ghi trước đó.
    DeletionScope begin(
            VerifiedIdentity identity, UUID threadId, UUID deletionId);

    // Chặn request mới và đợi mọi writer/stream cũ ra khỏi vùng ghi.
    // Phải có fencing/version trên commit ở hệ nhiều instance.
    void awaitWritersQuiescent(DeletionScope scope);

    // Chỉ cho phép sau khi toàn bộ kiểm tra đạt.
    void markDeleted(DeletionScope scope, UUID deletionId);

    // Khi xóa/verify lỗi, thread tiếp tục bị cấm truy hồi/ghi.
    void markPendingRetry(
            DeletionScope scope, UUID deletionId, String reasonCode);
}

interface HistoryStore {
    // Xóa events + tool/attachment refs thuộc scope theo chính sách.
    void deleteConversation(DeletionScope scope);

    // Trả số bản ghi còn lại trên nguồn có thẩm quyền.
    long countRemaining(DeletionScope scope);
}

interface VectorScopeVerifier {
    VerificationResult verifyAbsent(
            String tenantId, String conversationId);
}

enum VerificationResult { ABSENT, PRESENT, INCONCLUSIVE }
enum DeletionOutcome { VERIFIED_DELETED, PENDING_RETRY }

record DeletionReceipt(UUID deletionId, DeletionOutcome outcome) {}
```

`DeletionGate` phải có **triển khai thật** trong database/queue: đánh dấu `DELETING` trước khi bất kỳ bước xóa nào chạy; ngăn chat/read/retry mới và xử lý các request đã bắt đầu. Việc gọi một interface có tên `awaitWritersQuiescent` **không tự đem lại bảo đảm** nếu implementation chỉ ngủ một khoảng thời gian hoặc chỉ dùng `synchronized` trên một JVM.

### 10.2. Workflow thực hiện và xác minh

```java
package com.example.learning.privacy;

import java.util.Objects;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class CoordinatedConversationDeletionService {

    private final DeletionGate gate;
    private final HistoryStore history;
    private final ChatMemory chatMemory;
    private final VectorStore memoryVectorStore;
    private final VectorScopeVerifier vectorVerifier;

    public CoordinatedConversationDeletionService(
            DeletionGate gate,
            HistoryStore history,
            ChatMemory chatMemory,
            VectorStore memoryVectorStore,
            VectorScopeVerifier vectorVerifier) {
        this.gate = Objects.requireNonNull(gate);
        this.history = Objects.requireNonNull(history);
        this.chatMemory = Objects.requireNonNull(chatMemory);
        this.memoryVectorStore = Objects.requireNonNull(memoryVectorStore);
        this.vectorVerifier = Objects.requireNonNull(vectorVerifier);
    }

    public DeletionReceipt delete(
            VerifiedIdentity identity, UUID threadId, UUID deletionId) {
        if (identity == null || threadId == null || deletionId == null) {
            throw new IllegalArgumentException("Missing deletion scope");
        }

        // Gate xử lý authentication/ownership/idempotency bằng DB.
        // Nếu job đã DELETED, implementation phải có logic replay receipt.
        DeletionScope scope = gate.begin(identity, threadId, deletionId);

        try {
            // Không được để writer cũ tiếp tục ghi sau thời điểm xóa.
            gate.awaitWritersQuiescent(scope);

            // Xóa ở từng store; đều cần idempotent theo cùng scope.
            history.deleteConversation(scope);
            chatMemory.clear(scope.conversationId());

            Filter.Expression filter = new FilterExpressionBuilder()
                    .eq("conversationId", scope.conversationId())
                    .build();
            memoryVectorStore.delete(filter);

            boolean historyAbsent =
                    history.countRemaining(scope) == 0L;
            boolean memoryAbsent =
                    chatMemory.get(scope.conversationId()).isEmpty();
            VerificationResult vectorAbsent =
                    vectorVerifier.verifyAbsent(
                            scope.tenantId(), scope.conversationId());

            if (historyAbsent && memoryAbsent
                    && vectorAbsent == VerificationResult.ABSENT) {
                gate.markDeleted(scope, deletionId);
                return new DeletionReceipt(
                        deletionId, DeletionOutcome.VERIFIED_DELETED);
            }

            gate.markPendingRetry(scope, deletionId,
                    "VERIFICATION_INCOMPLETE");
            return new DeletionReceipt(
                    deletionId, DeletionOutcome.PENDING_RETRY);
        }
        catch (RuntimeException ex) {
            // Không log ex.getMessage() khi có thể chứa dữ liệu nhạy cảm.
            // Việc ghi trạng thái retry cũng phải có handling nếu DB hỏng.
            gate.markPendingRetry(scope, deletionId,
                    "DELETION_STEP_FAILURE");
            return new DeletionReceipt(
                    deletionId, DeletionOutcome.PENDING_RETRY);
        }
    }
}
```

**Ý nghĩa quan trọng:**

- `chatMemory.clear(...)` là API của Spring AI, còn `history.deleteConversation(...)` và `gate.*` là port do ứng dụng triển khai.
- `memoryVectorStore.delete(filter)` yêu cầu backend hỗ trợ delete-by-filter. Nếu không hỗ trợ, thay bằng adapter xóa **tất cả** document IDs của scope.
- `vectorVerifier.verifyAbsent` phải **đủ bao quát**; nếu chỉ dùng similarity top-K thì contract `ABSENT` là sai.
- Chỉ khi ba phép kiểm cùng đạt **và gate ngăn mọi writer cũ** mới có thể chuyển thread sang `VERIFIED_DELETED` trong phạm vi được định nghĩa.
- `delete` được thiết kế **idempotent** cho các bước vật lý; `DeletionGate.begin` cũng phải xử lý retry cùng `deletionId` mà không tạo job hoặc mở quyền truy hồi mới.
- `markPendingRetry` không được mở lại thread cho người dùng; giữ cơ chế **suppression** cho đến khi đạt mức xóa mong đợi.

**Giới hạn của ví dụ:** code trên minh họa **đường đi và điều kiện chấp nhận**, chưa thể tự chạy nếu không có `DeletionGate`, `HistoryStore` và `VectorScopeVerifier` thật. Nó chưa quản lý cache/backup/attachments ngoài history port, không tự có distributed lock hoặc transaction phân tán. Production nên phân nhỏ các step thành job có checkpoint để tránh xóa lại tất cả dữ liệu không cần thiết khi một backend trục trặc.

### 10.3. Nhận diện kết quả đã xóa và xử lý retry

Nếu client gửi lại **cùng `deletionId`** sau khi job hoàn tất, gate có thể trả **receipt đã lưu** mà không thực hiện lại tác vụ. Hai deletion ID khác nhau nhắm tới cùng conversation cần được **gộp theo một owner job hoặc trả trạng thái tương ứng**, không để hai worker xóa/verify xen kẽ mà không có fencing.

Phân biệt:

- `deletionId`: định danh **một yêu cầu xóa logic** để replay/trace.
- `conversationId`: phạm vi dữ liệu cần xóa.
- `requestId` của chat turn: định danh lượt hỏi, dùng để chặn retry cũ ghi lại.

Không dùng một deletion ID chung cho mọi cuộc hội thoại của user. Không báo `VERIFIED_DELETED` nếu gate đã trả ra một scope từ trước nhưng chính trạng thái hoàn tất chưa được xác minh.

## 11. Chặn “hồi sinh” dữ liệu sau khi xóa

Ngay cả khi bạn xóa đúng cả ba kho, vẫn có thể xảy ra:

```text
T1  ChatClient request R đã bắt đầu cho conversation X
T2  Người dùng yêu cầu xóa X
T3  History + memory + vector được xóa
T4  Model trả lời R; Advisor.after() ghi lại ASSISTANT vào memory
T5  Job embedding chạy trễ đưa message cũ của X vào Vector Store
T6  X bắt đầu xuất hiện trong semantic search
```

Đây là **race condition** giữa deletion và những writer đã bắt đầu trước đó. Không thể chữa chỉ bằng cách gọi delete thêm một lần bất kỳ hoặc cho rằng `@Transactional` của history DB tự khóa được Vector Store.

### 11.1. Yêu cầu tại read path và write path

| Điểm xử lý | Trước khi tiếp tục cần kiểm tra gì? |
| --- | --- |
| API nhận request mới | Thread còn `ACTIVE` và identity có quyền truy cập |
| `ChatClient` trước memory Advisor | Canonical conversation ID hợp lệ, chưa `DELETING` |
| Model/stream đang chạy | Có cancellation/turn state nếu chủ thể yêu cầu xóa |
| Commit USER/ASSISTANT vào history | Thread version/fencing token còn hợp lệ |
| `ChatMemoryRepository.saveAll` | Writer đã được điều phối theo thread; không ghi nếu epoch cũ |
| Vector ingestion worker/outbox consumer | Event còn được phép index; thread chưa xóa, event chưa bị revoke |
| Semantic retrieval | Không trả document của thread đang `DELETING/DELETED` |
| Retry của chat turn | Không tạo lại message nếu thread đã xóa |

**Điểm tinh tế:** `MessageChatMemoryAdvisor` truyền thống có thể ghi USER trong `before()` và ASSISTANT trong `after()`. Chỉ kiểm tra trạng thái `ACTIVE` **trước khi gọi ChatClient** là chưa đủ khi response được tạo sau lệnh xóa. Nếu cần bảo đảm mạnh, bọc repository bằng một lớp áp dụng gate/version cho mọi thao tác ghi, hoặc dùng kiến trúc canonical turn log/projection có kiểm soát.

### 11.2. Lease và fencing để loại bỏ writer cũ

Ví dụ thread có `deletion_epoch=7`. Một request R giữ `epoch=7` khi bắt đầu. Khi deletion bắt đầu, bảng thread chuyển `DELETING` và tăng epoch thành 8. Mọi commit của R với epoch 7 phải bị **từ chối ở storage boundary**.

```sql
-- Pseudocode: chấp nhận write chỉ nếu đúng epoch và còn ACTIVE.
UPDATE conversation_thread
SET last_write_at = now()
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
  AND deletion_epoch = :expectedEpoch
  AND state = 'ACTIVE'
RETURNING conversation_id;
```

Nếu `RETURNING` không có hàng, writer không được lưu history hoặc phát outbox event mới. Tuy nhiên, một câu `UPDATE` riêng rẽ **trước** khi gọi `ChatMemoryRepository.saveAll` **không đủ** chống race giữa check và save ở hai store. Cần cùng transaction cho canonical write hoặc một gate/lease bảo vệ toàn bộ đoạn ghi có hiệu lực đến lúc commit.

Với Vector Store ngoài DB, không có atomic transaction chung; projector nên kiểm tra epoch/tombstone ở lúc tạo và trước lúc ghi, có idempotent ID, và nếu write lọt qua race cần reconciliation/delete lại theo event ID. Đừng tuyên bố epoch ở SQL tự động làm vector index atomic.

### 11.3. Xử lý request streaming bị hủy

Khi UI đóng SSE hoặc hủy `Flux`, model/provider có thể đã phát một phần kết quả. Cancellation không đồng nghĩa tất cả side effect đã rollback. Với thread đang xóa:

1. Đánh dấu conversation `DELETING` trước khi hủy stream.
2. Chặn mọi lượt mới, nhận diện những in-flight request theo `requestId`.
3. Cancel/đợi worker cũ theo policy; xác định **quiescence** trước khi verify.
4. Chặn callback/Advisor write muộn.
5. Reconcile projection từ outbox/queue nếu có event phát sau thời điểm xóa.

Không ghi từng stream chunk vào memory như những `AssistantMessage` độc lập. Nếu ứng dụng có durable SSE event buffer để hỗ trợ reconnect, buffer đó cũng phải thuộc data inventory và có đường xóa.

## 12. Xóa từng bước nhưng xác minh như một hợp đồng

Một workflow có nhiều kho cần **bằng chứng theo từng nguồn**:

| Nguồn | Lệnh xóa | Bằng chứng mức read path | Điều bằng chứng **không** khẳng định |
| --- | --- | --- | --- |
| History DB | `DELETE WHERE tenant_id AND conversation_id` | `COUNT(*)=0` trên nguồn có thẩm quyền | Replica, backup và bảng phụ đã sạch |
| ChatMemory | `chatMemory.clear(id)` | `chatMemory.get(id).isEmpty()`, hoặc repo trả `[]` | Vector/historical messages đã mất |
| Memory VectorStore | `delete(Filter.Expression)` hoặc IDs | Native **list/count đủ bao quát** thấy 0 theo đúng scope | Backup/index replica khác đã vật lý xóa |
| Cache retrieval/prompt | API invalidation | Cache lookup phù hợp trả miss/không phục vụ thread xóa | Persisted DB/index đã xóa |
| Outbox/queue | Tombstone, revoke hoặc discard event | Không còn event hợp lệ có thể tái index thread | Worker đã xử lý trước đó không ghi muộn |
| Attachments/media | Delete theo event/document ownership | Native object listing/metadata index đúng phạm vi | CDN/browser cache hết ngay |
| Backups/snapshots | Retention/erase theo provider | Bằng chứng hết hạn/erase tại thời điểm xác định | Không còn bất kỳ bản sao ngoài phạm vi kiểm toán |

### 12.1. Hai vế đều bắt buộc: xóa A, giữ B

Giả sử:

```text
Tenant A / conversation A : 80 history events, 10 window messages, 150 vector docs
Tenant B / conversation B : 40 history events,  8 window messages,  90 vector docs
```

Yêu cầu xóa A chỉ đạt khi:

- **A:** history count 0, active memory 0, vector count 0 theo phép kiểm đủ phạm vi.
- **B:** history/memory/vector vẫn giữ dữ liệu mong đợi (ít nhất chứng minh không bị xóa ngoài scope).
- **No resurrection:** sau request đang chạy, retry và outbox replay, A vẫn không thể được truy hồi/ghi trở lại.
- **Security:** B không được đoán hoặc gửi ID của A để xóa hoặc đọc.

Không chỉ kiểm A: một lệnh SQL `DELETE FROM history` thiếu `WHERE` cũng khiến A bằng 0 nhưng **vô tình xóa B**. Test phải chứng minh tính **chọn lọc** của thao tác.

### 12.2. Không lấy độ chính xác quá mức từ một phép kiểm

Phép kiểm ngay sau xóa trên một replica có thể đọc stale data; một phép search rỗng có thể do score threshold chứ không phải xóa thành công. Với yêu cầu bảo mật cao, định nghĩa:

- **Verification source:** primary DB, native vector admin API, đúng index/namespace.
- **Consistency level:** read-after-write, quorum hay eventual; deadline/hạn chấp nhận.
- **Snapshot/version:** ngăn writer làm thay đổi dữ liệu giữa lúc kiểm.
- **Coverage:** bao gồm cả loại message, tool, attachment, metadata, bản sao liên quan.
- **Evidence:** mã job, thời điểm, kết quả count/status và backend version, không phải raw content.

Nếu verification chưa chắc chắn, ghi `INCONCLUSIVE/PENDING_RETRY` và chặn truy hồi thay vì báo thành công.

## 13. Kiểm thử workflow xóa có kiểm soát

**Mục tiêu test** không phải chỉ chứng minh “đã gọi `delete`” mà là:

1. Service không chạy xóa nếu user không sở hữu thread.
2. Mọi backend nhận **đúng conversation scope**.
3. Một backend trả `PRESENT` hoặc `INCONCLUSIVE` khiến job **chưa** `DELETED`.
4. Khi cả ba nguồn báo sạch theo contract, job được đánh dấu hoàn tất.
5. Xóa một lần hay retry không làm mất dữ liệu của conversation khác.
6. Request đang chạy không được ghi lại sau khi xóa.

### 13.1. Unit test: không báo thành công khi Vector Store chưa được xác minh

JUnit 5 + Mockito dưới đây kiểm tra **orchestration**, không giả là test vector backend thật. Các kiểu `DeletionGate`, `HistoryStore`, `VectorScopeVerifier` là port ở mục 10.

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;

class CoordinatedConversationDeletionServiceTest {

    @Test
    void keepsDeletionPendingWhenVectorVerificationInconclusive() {
        DeletionGate gate = mock(DeletionGate.class);
        HistoryStore history = mock(HistoryStore.class);
        ChatMemory memory = mock(ChatMemory.class);
        VectorStore vector = mock(VectorStore.class);
        VectorScopeVerifier verifier = mock(VectorScopeVerifier.class);

        VerifiedIdentity actor = new VerifiedIdentity("tenant-A", "user-A");
        UUID threadId = UUID.randomUUID();
        UUID deletionId = UUID.randomUUID();
        DeletionScope scope = new DeletionScope(
                "tenant-A", "conv-A", threadId);

        when(gate.begin(actor, threadId, deletionId))
                .thenReturn(scope);
        when(history.countRemaining(scope)).thenReturn(0L);
        when(memory.get("conv-A")).thenReturn(List.of());
        when(verifier.verifyAbsent("tenant-A", "conv-A"))
                .thenReturn(VerificationResult.INCONCLUSIVE);

        var service = new CoordinatedConversationDeletionService(
                gate, history, memory, vector, verifier);

        DeletionReceipt result = service.delete(
                actor, threadId, deletionId);

        assertEquals(
                DeletionOutcome.PENDING_RETRY, result.outcome());
        verify(history).deleteConversation(scope);
        verify(memory).clear("conv-A");
        verify(vector).delete(any(Filter.Expression.class));
        verify(gate, never()).markDeleted(any(), any());
        verify(gate).markPendingRetry(
                scope, deletionId, "VERIFICATION_INCOMPLETE");
    }

    @Test
    void recordsCompletionOnlyAfterAllSourcesVerifyAbsent() {
        DeletionGate gate = mock(DeletionGate.class);
        HistoryStore history = mock(HistoryStore.class);
        ChatMemory memory = mock(ChatMemory.class);
        VectorStore vector = mock(VectorStore.class);
        VectorScopeVerifier verifier = mock(VectorScopeVerifier.class);

        VerifiedIdentity actor = new VerifiedIdentity("tenant-A", "user-A");
        UUID threadId = UUID.randomUUID();
        UUID deletionId = UUID.randomUUID();
        DeletionScope scope = new DeletionScope(
                "tenant-A", "conv-A", threadId);

        when(gate.begin(actor, threadId, deletionId))
                .thenReturn(scope);
        when(history.countRemaining(scope)).thenReturn(0L);
        when(memory.get("conv-A")).thenReturn(List.of());
        when(verifier.verifyAbsent("tenant-A", "conv-A"))
                .thenReturn(VerificationResult.ABSENT);

        var service = new CoordinatedConversationDeletionService(
                gate, history, memory, vector, verifier);
        DeletionReceipt receipt = service.delete(
                actor, threadId, deletionId);

        assertEquals(
                DeletionOutcome.VERIFIED_DELETED, receipt.outcome());
        verify(gate).markDeleted(scope, deletionId);
        verify(gate, never()).markPendingRetry(
                any(), any(), any());
    }
}
```

**Giới hạn:** `verify(vector).delete(any(Filter.Expression.class))` chỉ chứng minh ứng dụng gọi phương thức với **một filter**, không chứng minh filter đó chọn đúng conversation hay backend thực sự xóa document. Khi cần kiểm tra filter, bổ sung test adapter/DB với dữ liệu A và B đã seed; không dựa vào mock để xác nhận dữ liệu vật lý đã mất.

### 13.2. Test quyền: người B không xóa được thread A

Một bài test quan trọng:

```java
@Test
void unauthorizedUserNeverReachesDataStores() {
    VerifiedIdentity actorB = new VerifiedIdentity(
            "tenant-B", "user-B");
    UUID threadA = UUID.randomUUID();
    UUID deletionId = UUID.randomUUID();

    DeletionGate gate = mock(DeletionGate.class);
    HistoryStore history = mock(HistoryStore.class);
    ChatMemory memory = mock(ChatMemory.class);
    VectorStore vector = mock(VectorStore.class);
    VectorScopeVerifier verifier = mock(VectorScopeVerifier.class);

    when(gate.begin(actorB, threadA, deletionId))
            .thenThrow(new SecurityException("Access denied"));

    var service = new CoordinatedConversationDeletionService(
            gate, history, memory, vector, verifier);

    assertThrows(SecurityException.class,
            () -> service.delete(actorB, threadA, deletionId));
    verifyNoInteractions(history, memory, vector, verifier);
}
```

Test cần được đặt trong class JUnit có import `@Test`, assertions, Mockito và các kiểu port ở mục 10. **Không gửi thông tin sở hữu thread A qua exception message cho client**: trả `403` hoặc `404` theo chính sách API để không làm lộ sự tồn tại của hội thoại.

### 13.3. Integration test bắt buộc với backend thật

Seed hai conversation A và B vào **cả ba nguồn**, cùng một trường dữ liệu semantic dễ gây trùng, sau đó chỉ xóa A:

| Test fixture | History DB | ChatMemory | VectorStore |
| --- | ---: | ---: | ---: |
| A (`tenant-A`) | 120 events | 12 messages | 140 vector documents |
| B (`tenant-B`) | 60 events | 8 messages | 70 vector documents |
| RAG shared | 0 | 0 | 25 tri thức, **không** phải chat memory |

Kết quả mong đợi:

| Nguồn | A sau xóa | B sau xóa | RAG sau xóa |
| --- | --- | --- | --- |
| History | `COUNT(*)=0` | 60 events nguyên vẹn | Không áp dụng |
| ChatMemory | `get(A).isEmpty()` | 8 messages đúng role/thứ tự | Không áp dụng |
| Vector | Native count/list đầy đủ = 0 | 70 docs còn | 25 docs còn |
| Read/Write gate | A không đọc hoặc ghi lại | B tiếp tục hoạt động | RAG không mất |

Chạy test qua **hai instance** và backend/index thật hoặc Testcontainers tương đương. Kiểm tra việc xóa document dù `topK` nhỏ hơn tổng số vector (ví dụ `topK=5`, A có 140 docs), không chỉ một truy vấn similarity.

### 13.4. Kiểm thử lỗi từng bước và recovery

| Lỗi mô phỏng | Trạng thái mong đợi | Hành động tiếp |
| --- | --- | --- |
| Xác thực/ownership thất bại | Không admission; không đụng kho nào | Trả lỗi bảo mật phù hợp |
| History DB không trả lời | `PARTIAL/DELETING` | Retry lịch sử; tiếp tục chặn đọc |
| Memory clear thành công, VectorStore timeout | `PARTIAL/DELETING` | Reconcile vector, không khôi phục memory |
| Vector delete ACK nhưng verifier `PRESENT` | Chưa hoàn tất | Kiểm tra index/filter, retry hoặc sửa adapter |
| Vector verifier `INCONCLUSIVE` | Chưa hoàn tất | Native verify hoặc giữ chờ, không báo sạch |
| App crash trước khi ghi checkpoint | Job còn trên ledger | Resume idempotent từ trạng thái bền vững |
| Job xóa trùng được nhận đồng thời | Một job/owner thực hiện; retry thấy trạng thái | Unique/lease/fencing trong deletion ledger |
| In-flight ChatClient ghi sau xóa | Test **phải thất bại** nếu dữ liệu hồi sinh | Chặn write bằng epoch, drain/reconcile |
| Outbox event cũ được replay | Không được re-index A | Check tombstone/epoch và event dedup |
| Xóa A làm B không còn vector | **Lỗi nghiêm trọng** | Kiểm tra ID/namespace/filter, chặn rollout |
| Replica còn document sau ACK | Cần theo SLO consistency | Verify theo policy hoặc giữ trạng thái pending |
| Restore backup mang lại thread A | Không được phục vụ dữ liệu đã xóa | Replay deletion tombstones sau restore |

Không được thay test integration bằng unit test mock. `VectorStore.delete` có thể được mock trả `void` thành công trong khi production backend không hỗ trợ filter, hoặc một RAG index khác vẫn giữ text.

## 14. Backup, replica, cache, object storage và dữ liệu dẫn xuất

Phạm vi xóa phải tính tới **những dữ liệu có thể dẫn đến việc tái tạo lại hội thoại**, không chỉ hàng DB trực tiếp:

- **Replica/read replica:** kiểm chứng replication lag hoặc read barrier của backend; kết quả primary không tự bằng kết quả mọi replica.
- **Backup và WAL/snapshot:** xác định retention, lịch hết hạn, khả năng cryptographic erasure và nghĩa vụ không phục hồi lại nội dung đã xóa từ backup.
- **Object storage:** voice recording, hình ảnh, PDF, file người dùng đính kèm hoặc output của tool; dùng ledger/object IDs để tìm và xóa theo conversation.
- **Search index:** Elasticsearch, Redis search, full-text cache, materialized view hoặc semantic cache có thể đang giữ text/payload.
- **Embedding và metadata:** vector database có thể giữ cả vector, raw text, các bản sao index; một document có thể tồn tại trên nhiều namespace.
- **Audit/observability:** raw prompt, response, stack traces, agent context, tool arguments có thể lọt vào log, trace hoặc replay buffer.
- **Third-party provider:** nếu nội dung đã được gửi tới model/embedding/tool provider, yêu cầu xóa và retention của nhà cung cấp phụ thuộc hợp đồng, API và chính sách riêng; việc xóa trong hệ thống của bạn **không tự xóa dữ liệu do bên ngoài nắm giữ**.

Để quản trị, nên có **data lineage**:

```text
conversationId -> history event IDs
              -> ChatMemoryRepository key
              -> vector document IDs / namespace
              -> attachment object keys
              -> cache keys + outbox events
              -> provider request references (nếu có và được phép)
```

Lineage không nên chứa raw content hoặc secrets. Nếu dữ liệu đi qua nhiều nhà cung cấp, lưu các **reference cần thiết** để điều tra/đối soát nhưng áp dụng phân quyền, TTL và masking với chính những reference đó.

### 14.1. Restore cần tái áp dụng trạng thái xóa

Một bài toán thường bị quên:

```text
Ngày 1: backup chụp lịch sử A và vector index.
Ngày 2: người dùng yêu cầu xóa A; tất cả kho live đã xác minh sạch.
Ngày 3: hệ thống restore từ backup ngày 1.
Hậu quả nếu không replay deletion ledger: A xuất hiện trở lại.
```

Quy trình restore an toàn nên:

1. Không cho read path hoạt động với dữ liệu vừa khôi phục trước khi áp dụng các ràng buộc xóa.
2. Có bản ghi deletion tombstone/epoch được bảo vệ khỏi bị rollback cùng backup cũ.
3. Replay/hủy những event và vector document thuộc conversation đã xóa.
4. Chạy lại phép kiểm đầy đủ trước khi mở phục vụ.
5. Có test restore định kỳ với dữ liệu giả; không dùng dữ liệu cá nhân thật làm fixture.

Tombstone cần metadata tối thiểu đủ thực thi xóa, không giữ raw nội dung đã được yêu cầu xóa. Retention của tombstone phải cân bằng yêu cầu riêng tư và thời hạn phục hồi từ các backup cũ.

## 15. Quyền riêng tư và luật: nói đúng mức bảo đảm

Đây là bài về thiết kế kỹ thuật, không phải kết luận pháp lý áp dụng cho mọi quốc gia. Khi nhận một yêu cầu xóa dữ liệu cá nhân, ứng dụng cần phối hợp với chính sách và yêu cầu pháp lý có hiệu lực tại nơi vận hành:

1. **Xác định chủ thể và quyền:** xác thực người yêu cầu, phân biệt quyền xóa một thread với quyền xóa tài khoản hoặc tổ chức.
2. **Xác định scope:** thread, user, tenant, các lần sao chép/ghi nhớ, dữ liệu đã gửi bên thứ ba.
3. **Hạn chế sử dụng ngay:** dữ liệu `DELETING` không được cung cấp lại qua search, ChatClient, tool hoặc cache.
4. **Xóa hoặc xử lý theo chính sách:** hard delete, anonymize hay giữ tối thiểu theo nghĩa vụ cụ thể; không che giấu dữ liệu vẫn được giữ.
5. **Kiểm tra độc lập:** bằng chứng ở từng store, phép kiểm chéo tenant và chống tái xuất hiện.
6. **Thông báo chính xác:** phân biệt “đã tiếp nhận”, “đã xóa khỏi các kho online được nêu”, và “các bản sao lưu sẽ hết hạn theo lịch”.
7. **Audit tối thiểu:** mã yêu cầu, quyền người thực hiện, trạng thái, mã lỗi, mốc thời gian và bằng chứng kỹ thuật, hạn chế lưu nội dung.

**Không nên hứa “mọi dữ liệu đã biến mất vĩnh viễn khỏi tất cả hệ thống”** nếu còn backup/provider ngoài, hoặc chưa có phép kiểm chứng minh điều đó. Cũng không nên dùng một kết quả similarity search rỗng làm lời cam kết với người dùng.

## 16. Chi phí và chiến lược xử lý số lượng lớn

Xóa một cuộc hội thoại ít message có thể nhanh; xóa một tài khoản với hàng triệu vector documents, các object attachments và bản sao phân tán có thể tốn thời gian/chi phí đáng kể.

| Chỉ số nên đo | Ý nghĩa | Lưu ý về dữ liệu |
| --- | --- | --- |
| `deletion_jobs_total` | Số yêu cầu xóa theo trạng thái | Không gắn user ID làm metric label công khai |
| `history_remaining_count` | Số event còn lại theo phép kiểm có thẩm quyền | Chỉ lưu count, không raw text |
| `memory_remaining_count` | Số active memory messages còn | Khác số history events |
| `vector_remaining_count` | Số document còn theo native count/list | Không thay bằng số similarity hits |
| `delete_latency_ms` từng backend | Phát hiện thao tác chậm | Phân biệt queue wait và thực thi |
| `verification_latency_ms` và mức consistency | Biết thời gian xác minh | Ghi `INCONCLUSIVE` đúng nghĩa |
| `partial_deletion_total` | Cảnh báo xóa chưa đầy đủ | Trigger retry/escalation |
| `resurrection_detected_total` | Số lần writer cũ tái tạo dữ liệu | Đây là cảnh báo bảo mật |
| `unexpected_scope_change_total` | Phép xóa ảnh hưởng conversation khác | Cần điều tra ngay |
| `retry_attempts_total` | Backoff/circuit breaker/chi phí backend | Retry phải idempotent |

Chiến lược vận hành:

- Dùng **batch và pagination** nếu backend chỉ hỗ trợ delete-by-IDs; không load toàn bộ IDs vào RAM.
- Chia request thành **job có checkpoint**; một backend lỗi không buộc ứng dụng ghi lại dữ liệu cũ vào nguồn đã xóa.
- Với backend có rate limit, dùng retry có giới hạn và backoff/jitter.
- Theo dõi CPU/index compaction và giới hạn số job lớn chạy đồng thời.
- Dùng trạng thái `DELETING` để chặn **đọc/ghi** ngay, kể cả khi xóa vật lý đang chờ job.
- Khi một xóa vướng hạn mức/quyền DB, cần báo lỗi rõ ràng và xử lý sự cố theo kênh vận hành, không sửa metadata để giả kết quả `DELETED`.

## 17. Bài tập tình huống: xác minh A được xóa, B được giữ

**Tình huống:** Ứng dụng luyện Spring AI có hai học viên thuộc hai tenant độc lập, cùng sử dụng một bộ `ChatClient` và một Vector Store phục vụ semantic memory. Mỗi cuộc hội thoại có history DB, cửa sổ `MessageWindowChatMemory` và các vector documents.

```text
Tenant A / conversation A
  history DB:           250 events
  ChatMemoryRepository:  12 messages (maxMessages=12)
  Memory VectorStore:   310 documents

Tenant B / conversation B
  history DB:            75 events
  ChatMemoryRepository:   8 messages
  Memory VectorStore:    95 documents

Shared RAG index:        40 knowledge documents
Vector memory TOP_K = 5
```

Học viên A yêu cầu xóa **conversation A**. Có một stream A đang chạy, một outbox event chờ embedding và backup của ngày hôm trước.

### 17.1. Nhiệm vụ của người học

1. Vẽ sơ đồ dòng dữ liệu của một câu hỏi từ `ChatClient` tới history DB, `ChatMemoryRepository` và `VectorStore`. Xác định API xóa cho từng nguồn.
2. Giải thích vì sao gọi `chatMemory.clear(A)` và kiểm tra `get(A).isEmpty()` chưa đủ.
3. Nếu chỉ dùng `similaritySearch(topK=5)` để lấy IDs rồi xóa, sau một lượt có thể còn **ít nhất bao nhiêu** vector documents của A?
4. Viết một filter Java `FilterExpressionBuilder` chọn toàn bộ vector memory của A. Giải thích điều kiện để thêm `tenantId` hoặc `recordKind` vào filter.
5. Viết SQL xóa events của A và SQL `COUNT(*)` để kiểm chứng, có điều kiện tenant và conversation.
6. Thiết kế một deletion ledger với trạng thái `DELETING/VERIFYING/PARTIAL/DELETED`. Xác định khi nào được trả `VERIFIED_DELETED`.
7. Trả lời câu hỏi “Nếu VectorStore.delete không ném lỗi, liệu có thể đánh dấu DELETED chưa?”. Đưa ra một phép kiểm có thẩm quyền của backend.
8. B đang dùng chung hạ tầng: thêm assertions nào để chứng minh B và 40 RAG documents không bị xóa?
9. Mô tả cách xử lý stream A đang chạy sao cho nó không ghi lại USER/ASSISTANT sau khi job xóa.
10. Outbox đang có event từ A: vì sao chỉ xóa vector ngay lúc đó có thể bị **hồi sinh**? Thiết kế tombstone/version hoặc quy tắc drop event.
11. Xác định các mức bảo đảm mà ứng dụng có thể công bố khi primary sạch nhưng backup ngày hôm trước vẫn còn.
12. Nếu job bị crash sau khi xóa history và memory nhưng trước khi xóa vector, retry nên làm gì và không nên làm gì?
13. Đề xuất ít nhất ba metrics hữu ích mà không lưu nguyên câu hỏi/answer.
14. Lập kế hoạch integration test xác nhận phép xóa toàn bộ 310 vector docs **dù `TOP_K=5`**, không xóa 95 docs B và không đụng kho RAG.
15. Giải thích vì sao endpoint `DELETE /threads/{threadId}` không được tự động tin `conversationId` do client gửi.

### 17.2. Đối chiếu đáp án trọng tâm

| Câu | Ý chính |
| --- | --- |
| 2 | `ChatMemory.clear` chỉ xóa memory ngữ cảnh, không bao phủ history và vector |
| 3 | Nếu xóa đúng 5 trong 310 documents, còn **ít nhất 305** docs có thể chưa bị tác động; số còn lại có thể lớn hơn nếu không đủ hits |
| 4 | Dùng `.eq("conversationId", canonicalA)` trên **memory VectorStore**; thêm metadata khác chỉ khi đã có ở mọi document |
| 5 | `DELETE ... WHERE tenant_id=:t AND conversation_id=:c`, sau đó `COUNT(*)=0` theo cùng scope |
| 6–7 | Không đạt `DELETED` nếu vector verifier `PRESENT`/`INCONCLUSIVE` hoặc còn writer |
| 8 | Có **test B vẫn còn đủ** ở history/memory/vector, không chỉ test A đã rỗng |
| 9–10 | Chuyển `DELETING`, chặn read/write, đợi/cancel writer có fencing, replay outbox phải kiểm tombstone |
| 11 | Phân biệt online read-path sạch với backup retention chưa hết; chỉ công bố mức đã kiểm |
| 12 | Resume idempotent, không khôi phục dữ liệu đã xóa; tiếp tục chặn truy hồi |
| 15 | Cần authentication, ownership và canonical ID từ backend; UUID không phải quyền |

**Bài nâng cao:** cố tình tạo race giữa `vectorStore.delete(filter)` và một outbox projector. Kiểm tra sau khi projector xử lý xong rằng native count vẫn bằng 0. Nếu xuất hiện vector mới, hệ thống chưa đủ bảo vệ dù từng lệnh xóa riêng lẻ đều trả thành công.

## 18. Checklist triển khai chức năng xóa hội thoại

- [ ] Có data inventory gồm history, memory, vector, cache, outbox, tool/media, log, backup, provider liên quan.
- [ ] Phân biệt `ChatMemory` với chat history và semantic memory; không coi một API clear là xóa toàn hệ thống.
- [ ] API xác thực chủ thể, kiểm tra ownership và lấy `conversationId` chuẩn tắc từ backend.
- [ ] ID hội thoại không trùng giữa tenant trong cùng scope vật lý; không dùng `"default"` cho mọi user.
- [ ] Có `deletionId`/job ID ổn định để retry một yêu cầu xóa an toàn.
- [ ] Chuyển thread sang `DELETING` **trước** khi xóa; ngăn read/write mới.
- [ ] Có giải pháp cho in-flight ChatClient/stream và các writer chạy trên nhiều instance.
- [ ] History delete theo **tenant + conversation** với transaction và phép kiểm count.
- [ ] `ChatMemory.clear(id)` áp dụng trên **đúng repository** mà Advisor dùng; đọc lại rỗng.
- [ ] Vector delete theo metadata filter được backend hỗ trợ hoặc IDs **đầy đủ**.
- [ ] Không dùng `similaritySearch(topK)` làm phép liệt kê/kiểm chứng toàn bộ vector.
- [ ] Có vector verifier dùng native list/count/ledger với mức consistency xác định.
- [ ] Không xóa nhầm RAG documents hoặc memory của user/tenant khác.
- [ ] Có test A sạch, B còn và job không báo success khi backend inconclusive.
- [ ] Có retry, checkpoint và error handling cho những bước xóa một phần.
- [ ] Không cho outbox/embedding worker tái index dữ liệu thread đã xóa.
- [ ] Có retention cho cache, logs, attachment, replica/backup và policy provider.
- [ ] Restore từ backup phải replay deletion tombstones và kiểm chứng trước khi phục vụ.
- [ ] Receipt phân biệt “đang xóa”, “read path sạch” và “backup đã hết hạn”; không quá hứa hẹn.
- [ ] Metrics/trace dùng metadata tối thiểu; không log raw content hoặc PII từ conversation.
- [ ] Khi nâng Spring AI, kiểm tra lại lớp memory/session và adapter xóa tương ứng.

## 19. Tài liệu chính thức và lưu ý phiên bản

### 19.1. Nguồn Spring AI

- [Spring AI 2.0 — Chat Memory: Memory khác chat history, ChatClient Advisors](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0.1 — Javadoc ChatMemory: get/clear](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemory.html)
- [Spring AI 2.0.1 — Javadoc ChatMemoryRepository: findByConversationId, deleteByConversationId](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0.1 — Javadoc MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Vector Databases: xóa theo document IDs, Filter.Expression và DSL](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.0.1 — Javadoc VectorStore](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI — Chat Memory hiện hành và hướng dẫn Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes, thay đổi từ 2.0 sang 2.1](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

### 19.2. Nguồn hỗ trợ thiết kế transaction và kiểm chứng

- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — DELETE statement](https://www.postgresql.org/docs/current/sql-delete.html)
- [PostgreSQL — SELECT và COUNT](https://www.postgresql.org/docs/current/functions-aggregate.html)

### 19.3. Lưu ý Spring AI 2.1.x

Từ Spring AI **2.1.0**, các API `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống đã được đánh dấu **deprecated** để chuyển sang **Session Memory**; `VectorStoreChatMemoryAdvisor` không bị deprecated theo hướng dẫn Spring AI. Session Memory sử dụng các event có cấu trúc, giúp biểu diễn hội thoại và tool events đầy đủ hơn, nhưng việc xóa vẫn phải phối hợp với **history/sessions, vector projections, cache và backup** đúng kiến trúc triển khai.

Vì vậy, khi nâng cấp phải **kiểm kê lại các nguồn thực tế** thay vì chỉ thay `chatMemory.clear(id)` bằng một lệnh khác rồi bỏ qua vector index. Việc xóa/session API cụ thể cần đối chiếu phiên bản Spring AI và backend đang chạy.

**Kết luận:** Xác minh xóa đồng bộ không dừng ở một lời gọi `clear` hoặc `delete`. Một workflow đáng tin cậy phải **xác thực đúng chủ sở hữu**, **chặn mọi đường đọc/ghi và request muộn**, **xóa từng nguồn history–memory–vector**, **xác minh bằng phép kiểm có thẩm quyền với đúng scope**, **giữ nguyên dữ liệu tenant khác**, và **nói đúng mức hoàn tất** đối với replica, backup và nhà cung cấp bên ngoài. Khi chưa kiểm đủ, trạng thái phải là **đang xóa/chưa xác minh**, không phải “đã xóa hoàn toàn”.




