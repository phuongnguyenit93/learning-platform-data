# Xóa dữ liệu hội thoại khỏi kho vector bằng khả năng của kho lưu trữ

> **Chương:** VectorStoreChatMemoryAdvisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Mục tiêu:** Xóa ký ức ngữ nghĩa được lưu bằng `VectorStoreChatMemoryAdvisor`, kiểm soát đúng phạm vi conversation, quyền riêng tư, chi phí và tính nhất quán.  
> **Nhánh API:** Spring AI **2.0.x**, Java 17+. Kiểm tra khả năng của backend Vector Store thật trước khi triển khai.

## 1. Vì sao xóa hội thoại chưa chắc đã xóa vector?

Trong Spring AI, lịch sử gần đây có thể được quản lý bởi `MessageWindowChatMemory` và một `ChatMemoryRepository`. Trong khi đó, `VectorStoreChatMemoryAdvisor` ghi nội dung USER/ASSISTANT vào **Vector Store** dưới dạng `Document` để tìm lại bằng độ tương đồng ngữ nghĩa.

Nếu người dùng chọn “Xóa hội thoại” và ứng dụng chỉ gọi:

```java
chatMemory.clear(conversationId);
```

thì **chưa xóa** các vector document do `VectorStoreChatMemoryAdvisor` ghi. Đây là hai hệ thống lưu trữ độc lập; việc loại bỏ một message khỏi cửa sổ `maxMessages` cũng không tự xóa embedding đã tạo từ message đó.

| Nguồn dữ liệu | Mục đích | API hoặc quy trình xóa |
| --- | --- | --- |
| `ChatMemoryRepository` | Cửa sổ hội thoại ngắn hạn | `chatMemory.clear(conversationId)` |
| `VectorStore` của `VectorStoreChatMemoryAdvisor` | Ký ức ngữ nghĩa dài hạn | `vectorStore.delete(...)` |
| Chat history / event log riêng | Transcript, audit, trạng thái lượt | API xóa nghiệp vụ của kho này |
| Vector Store khác dùng cho RAG | Tài liệu và knowledge base | Xác định scope/ownership riêng; **không xóa nhầm** |
| Cache, bản sao lưu, log, export | Dữ liệu phái sinh | Retention và quy trình xóa riêng |

Kết quả học tập:

1. Phân biệt **document ID** và **conversation ID**.
2. Dùng `VectorStore.delete(List<String>)` và `delete(Filter.Expression)` đúng trường hợp.
3. Thiết kế xóa theo metadata mà **không quét top-K để đoán toàn bộ dữ liệu**.
4. Bảo đảm người dùng chỉ được xóa conversation của mình.
5. Xử lý backend thiếu khả năng xóa theo filter, yêu cầu đồng thời, retry và kiểm chứng.

## 2. Advisor ghi metadata nào?

Trong mã nguồn Spring AI, `VectorStoreChatMemoryAdvisor` dùng metadata:

- `conversationId`: dùng để giới hạn kết quả `similaritySearch` theo hội thoại.
- `messageType`: phân biệt `USER` và `ASSISTANT`.

Các `Document` thường nhận ID riêng do builder tạo, độc lập với conversation ID. Minh họa một document:

```json
{
  "id": "document-uuid-001",
  "text": "Tôi đang học Spring AI Memory Advisors.",
  "metadata": {
    "conversationId": "tenant7:user42:thread9",
    "messageType": "USER"
  }
}
```

```mermaid
flowchart TD
    U["ChatClient request + conversationId"] --> A["VectorStoreChatMemoryAdvisor"]
    A --> R["similaritySearch<br/>filter conversationId"]
    R --> DB[("Memory VectorStore")]
    A --> W["write USER và ASSISTANT<br/>metadata conversationId, messageType"]
    W --> DB
    X["Yêu cầu xóa"] --> POLICY["Kiểm tra quyền và chặn ghi"]
    POLICY --> D["VectorStore.delete(filter hoặc IDs)"]
    D --> DB
```

**Điểm quan trọng:** Advisor này không cung cấp một phương thức `clear(conversationId)` như `ChatMemory`. Để xóa semantic memory, ứng dụng phải thực hiện trên **`VectorStore` đang được Advisor sử dụng**.

Top-K của `VectorStoreChatMemoryAdvisor` là **giới hạn số ký ức truy hồi mỗi lần**, không phải số document đang tồn tại. Một conversation có thể có hàng nghìn document dù `TOP_K=5`.

## 3. Hai phương thức xóa của VectorStore

Hợp đồng `org.springframework.ai.vectorstore.VectorStore` có các phương thức:

```java
void delete(List<String> idList);
void delete(Filter.Expression filterExpression);
void delete(String filterExpression); // Dạng tiện ích, parse chuỗi thành expression.
```

| Lựa chọn | Tiêu chí | Khi dùng |
| --- | --- | --- |
| `delete(List<String>)` | Chính xác những document ID được truyền | Có danh sách ID **đầy đủ và đã xác minh quyền** |
| `delete(Filter.Expression)` | Metadata được lọc theo biểu thức | Xóa tất cả document có `conversationId` đúng phạm vi |
| `delete(String)` | Metadata qua biểu thức dạng chuỗi | Chỉ khi input đã được kiểm soát và escape đúng |

Các overload trả về **`void`**, không cung cấp số bản ghi bị xóa. Không được khẳng định “đã xóa 30 document” chỉ vì API trả về bình thường. Khả năng xóa theo filter và mức độ nhất quán cuối cùng **phụ thuộc vào backend**.

### 3.1. Xóa document theo ID

```java
import java.util.List;

// Chỉ lấy ID đã được server kiểm tra thuộc hội thoại này.
List<String> ids = List.of(
        "d4b83963-6e4f-4ed8-b17e-213f47001a01",
        "d4b83963-6e4f-4ed8-b17e-213f47001a02");
vectorStore.delete(ids);
```

Không dùng `vectorStore.delete(List.of(conversationId))` để xóa cả cuộc hội thoại: argument là **ID document**, không phải metadata `conversationId`. Nếu hệ thống không có sổ theo dõi ID từ lúc ghi, việc tìm chính xác tất cả document ID rất khó.

### 3.2. Xóa theo metadata conversationId

Nếu backend hỗ trợ filter-delete, cách trực tiếp nhất là:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

String conversationId = "tenant7:user42:thread9";

Filter.Expression onlyConversation =
        new FilterExpressionBuilder()
                .eq("conversationId", conversationId)
                .build();

vectorStore.delete(onlyConversation);
```

Đây là lệnh xóa **mọi document khớp filter** mà backend chọn được, không phải chỉ xóa những kết quả tương đồng top-K. Ưu tiên `FilterExpressionBuilder` thay vì nối chuỗi DSL với input do client cung cấp.

Ví dụ cách viết **tương đương về ý nghĩa**, nhưng không nên ghép trực tiếp chuỗi từ người dùng:

```java
// Chỉ dùng với filter literal tin cậy.
vectorStore.delete("conversationId == 'tenant7:user42:thread9'");
```

### 3.3. Xóa đúng lớp dữ liệu trong kho chung

Nếu Vector Store còn chứa tài liệu RAG hay các loại embedding khác, hai document không liên quan có thể cùng mang metadata `conversationId`. Khi đó việc xóa dựa trên **chỉ một key** có thể quá rộng.

Có thể tách riêng **index/collection dành cho chat semantic memory** (phương án dễ kiểm soát nhất), hoặc gắn thêm metadata loại dữ liệu khi tự quản luồng ingestion:

```java
var b = new FilterExpressionBuilder();
Filter.Expression scope = b.and(
        b.eq("conversationId", conversationId),
        b.eq("recordKind", "CHAT_MEMORY")
).build();
vectorStore.delete(scope);
```

**Không giả định Advisor mặc định gắn `recordKind`.** Mã nguồn Advisor mặc định sử dụng `conversationId` và `messageType`; filter `recordKind` chỉ hoạt động nếu bạn đã chủ động thêm trường đó vào **mọi document** lúc ghi và đã migration dữ liệu cũ.

Nếu dùng chung index mà không kiểm soát schema, cần xác định bằng chứng ownership cho mọi document trước khi cho phép xóa hàng loạt.

## 4. Cô lập tenant và phân quyền trước khi xóa

`conversationId` là khóa lọc, **không phải token xác thực**. Hai tenant dùng chung tên `thread-1` sẽ bị trộn nếu một Vector Store dùng chung và chỉ lọc theo `conversationId`.

```text
Tenant A: conversationId="thread-1"
Tenant B: conversationId="thread-1"
Lệnh delete conversationId=="thread-1"
→ Có nguy cơ xóa ký ức của cả hai tenant.
```

Thiết kế phù hợp:

- Backend tạo conversation ID **duy nhất trong phạm vi toàn kho** (hoặc namespace tách biệt có bảo đảm).
- Lưu ánh xạ giữa ID đó và tenant/user/thread trong nguồn nghiệp vụ có phân quyền.
- Không tin client gửi thẳng `conversationId` để ra lệnh xóa.
- Kiểm tra quyền sở hữu ở API/service trước mọi thao tác đọc, xóa hoặc export.
- Không đưa email, số điện thoại, khóa API vào ID hoặc log.
- Dùng đúng bean `VectorStore` dành cho memory; không dùng nhầm bean cho tài liệu RAG.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Conversation Service
    participant Auth as Access Policy
    participant Store as Memory VectorStore
    User->>API: DELETE /threads/{threadId}/memory
    API->>Auth: Xác thực, requireOwner(threadId)
    Auth-->>API: canonicalConversationId
    API->>API: Ngăn request ghi mới cho thread
    API->>Store: delete(filter conversationId)
    Store-->>API: hoàn tất hoặc lỗi
    API->>API: Xác minh và đồng bộ trạng thái xóa
    API-->>User: Kết quả trạng thái thực tế
```

## 5. Service xóa vector memory theo hội thoại

Ví dụ có một access policy do ứng dụng cung cấp. Các kiểu `UUID` dùng để tránh việc chấp nhận một conversation ID tùy ý từ người dùng. Cần thêm triển khai thật cho `ConversationAccessPolicy`:

```java
package com.example.learning.memory;

import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

interface ConversationAccessPolicy {
    // Kiểm tra quyền của user/tenant đối với thread, trả về ID chuẩn tắc.
    String requireOwnedConversation(
            UUID tenantId, UUID userId, UUID threadId);
}

@Service
public class SemanticMemoryDeletionService {

    private final ConversationAccessPolicy accessPolicy;
    private final VectorStore memoryVectorStore;
    private final ChatMemory recentMemory;

    public SemanticMemoryDeletionService(
            ConversationAccessPolicy accessPolicy,
            VectorStore memoryVectorStore,
            ChatMemory recentMemory) {
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
        this.memoryVectorStore = Objects.requireNonNull(memoryVectorStore);
        this.recentMemory = Objects.requireNonNull(recentMemory);
    }

    public void deleteMemory(
            UUID tenantId, UUID userId, UUID threadId) {
        String id = accessPolicy.requireOwnedConversation(
                tenantId, userId, threadId);
        if (id == null || id.isBlank()) {
            throw new IllegalStateException("Invalid conversation ID");
        }

        Filter.Expression scope = new FilterExpressionBuilder()
                .eq("conversationId", id).build();

        // Phần xóa dữ liệu: service production phải chặn ghi đồng thời
        // và có quy trình xác minh, retry, báo trạng thái xóa một phần.
        memoryVectorStore.delete(scope);
        recentMemory.clear(id);
    }
}
```

Lệnh `recentMemory.clear(id)` chỉ cần khi ứng dụng **thực sự dùng** cả short-term `ChatMemory`. Nếu chỉ có `VectorStoreChatMemoryAdvisor`, bỏ phần `ChatMemory` khỏi service. Với hệ thống nhiều `VectorStore`, cần định danh bean bằng `@Qualifier` hoặc kiến trúc tương đương; nếu xóa nhầm RAG index có thể gây mất dữ liệu không liên quan.

**Hạn chế có chủ đích:** ví dụ chưa tạo distributed lock, transaction xuyên hai backend hay cơ chế xử lý xóa một phần. Nếu xóa vector thành công rồi `ChatMemory.clear` lỗi, **không** được báo tất cả kho đã xóa. Phải có trạng thái xử lý và retry thích hợp (mục 9).

## 6. Vì sao không thể lấy top-K rồi xóa tất cả?

Một cách làm sai nhưng rất dễ xảy ra:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

// Sai nếu mục tiêu là xóa TOÀN BỘ dữ liệu của một conversation.
List<Document> found = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Spring AI")
                .topK(10)
                .filterExpression(
                        new FilterExpressionBuilder()
                                .eq("conversationId", conversationId)
                                .build())
                .build());

vectorStore.delete(
        found.stream().map(Document::getId).toList());
```

Vấn đề nằm ở mục đích của **similarity search**:

1. `topK(10)` chỉ trả tối đa 10 document gần nhất theo truy vấn, không phải toàn bộ những gì đã được index.
2. Similarity threshold có thể loại những document khác chủ đề mà vẫn thuộc cùng conversation.
3. Với hàng trăm lượt hội thoại, một truy vấn ngắn không thể bao phủ mọi message.
4. Kết quả có thể bị giới hạn bởi backend, bộ lọc và quyền truy cập.
5. Không thể kết luận đã xóa hết chỉ vì một lần similarity search không còn kết quả.

**Đúng:** dùng `delete(Filter.Expression)` hỗ trợ server-side/adapter-side khi backend đã kiểm chứng, hoặc lấy **toàn bộ ID bằng API list/scan đáng tin cậy**, có phân trang và kiểm soát scope. Đừng dùng tìm kiếm top-K như một phương pháp liệt kê đầy đủ các bản ghi.

## 7. Backend không hỗ trợ filter-delete thì sao?

Hợp đồng `VectorStore` có phương thức xóa theo filter nhưng **không phải mọi vector database đều thực hiện giống nhau**. Một backend có thể có native delete-by-filter, backend khác phải scan + delete ID, backend khác có hạn chế biểu thức hoặc ném ngoại lệ khi thao tác không được hỗ trợ.

| Khả năng thật của backend | Giải pháp |
| --- | --- |
| Hỗ trợ `delete(Filter.Expression)` với metadata đã index | Ưu tiên xóa theo scope đã xác minh |
| Chỉ xóa theo document ID | Lưu sổ theo dõi ID đầy đủ khi ingestion, rồi xóa IDs theo batch |
| Có API native liệt kê document theo namespace/filter | Liệt kê có phân trang, xác minh ownership, xóa hết bằng API hỗ trợ |
| Chỉ có `VectorStoreRetriever` | Cần một writer/admin service dùng `VectorStore` hoặc native client có quyền xóa |
| Không có khả năng xóa dữ liệu theo hội thoại | Đổi backend, tách collection/namespace hoặc thiết kế lại ingestion |

### 7.1. Ledger ID khi tự quản ingestion

Khi ứng dụng chủ động tạo `Document`, hãy giữ ID và conversation ở một nơi đáng tin cậy:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

Document doc = new Document(
        "Thứ Sáu tôi học Spring AI Memory Advisors.",
        Map.of(
                "conversationId", conversationId,
                "messageType", "USER"));

vectorStore.add(List.of(doc));

// Pseudocode nghiệp vụ: sổ theo dõi ID ở nơi có quyền truy cập.
// documentLedger.record(conversationId, doc.getId());
```

**Đây là quy trình cần được thiết kế có giao dịch/trạng thái**, không đơn giản ghi hai nguồn rồi cho rằng chúng luôn đồng bộ. Nếu thêm vector thành công nhưng ghi ledger thất bại, ID có thể bị thất lạc. Dùng outbox, reconciliation hoặc thiết kế idempotent upsert phù hợp với backend.

Với `VectorStoreChatMemoryAdvisor` mặc định, việc tạo `Document` xảy ra **bên trong Advisor**, nên bên ngoài **không mặc nhiên có danh sách tất cả ID**. Muốn ledger chính xác, cần mở rộng hoặc bao bọc cơ chế ghi có kiểm soát. Không dùng kết quả vector similarity để bù một ledger thiếu dữ liệu.

### 7.2. Xóa theo lô khi có danh sách đầy đủ

Mã Java dưới đây giả định `documentIds` đã được ứng dụng lấy từ ledger có phân quyền và **đủ hết các bản ghi** cần xóa:

```java
import java.util.ArrayList;
import java.util.List;

List<String> documentIds = documentLedger
        .findAllIdsByConversationId(conversationId);

int batchSize = 200; // Mức thử nghiệm, đo theo giới hạn backend.
for (int from = 0; from < documentIds.size(); from += batchSize) {
    int to = Math.min(from + batchSize, documentIds.size());
    vectorStore.delete(new ArrayList<>(
            documentIds.subList(from, to)));
}
```

`documentLedger` ở ví dụ là **service nghiệp vụ giả định**, không thuộc API Spring AI. Với dữ liệu lớn, tránh load toàn bộ ID vào RAM: dùng cursor/page theo `conversationId`, ghi checkpoint theo lô, theo dõi lỗi từng batch và xác nhận kết quả bằng API backend.

Đặc biệt, **không** cho client truyền một danh sách IDs rồi xóa ngay. Server phải ràng buộc ID đó với hội thoại và tenant đã được kiểm tra quyền.

### 7.3. Chi phí của filter-delete

Tùy backend, xóa theo filter có thể yêu cầu tìm kiếm trên metadata index, liệt kê nhiều document, chuyển truy vấn thành native filter hoặc quét toàn bộ tập dữ liệu. Có hệ thống triển khai list-and-delete làm chi phí tỷ lệ với toàn bộ index.

Do đó, một yêu cầu xóa hội thoại chứa 1.000 document không nhất thiết có cùng chi phí trên mọi kho. Đo thời gian xóa, số batch, request rate, tác động đến truy vấn đang chạy, phí thao tác và tải index. Những lệnh xóa lớn nên đưa vào job có theo dõi trạng thái thay vì khóa HTTP vô thời hạn.

## 8. Phân biệt xóa khỏi Vector Store với xóa ChatMemory

Ứng dụng có thể gắn **hai Advisor**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(recentMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore)
                        .defaultTopK(8)
                        .build())
        .build();

String text = client.prompt()
        .user("Bài trước tôi học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Mẫu trên chỉ minh họa hai nguồn memory; việc đặt cùng lúc cần kiểm thử order, dữ liệu trùng và ngân sách token.

| Thao tác | Short-term ChatMemory | Vector memory |
| --- | --- | --- |
| `recentMemory.clear(id)` | Bị xóa trong repository của memory | **Không tự xóa** |
| `memoryVectorStore.delete(filter)` | Không tự xóa | Bị xóa nếu backend thực hiện thành công |
| `MessageWindowChatMemory` eviction | Cửa sổ thay đổi | **Không tự xóa** |
| `TOP_K` giảm từ 8 xuống 2 | Không thay retention của repository | Chỉ giảm số document tìm lại mỗi lần |
| Xóa toàn bộ thread nghiệp vụ | Cần API tương ứng | Cần **thực hiện riêng** |

Một số `ChatMemoryRepository` chỉ giữ memory hiện hành, không phải transcript đầy đủ. Vector Store cũng **không tự là chat history**: có thể chỉ chứa text USER/ASSISTANT, thiếu tool messages, media và thông tin thứ tự. Nếu yêu cầu xóa đầy đủ, cần kiểm kê mọi nơi dữ liệu đã đi qua.

## 9. Race condition: xóa xong lại có dữ liệu

Ngay cả khi `delete(Filter.Expression)` hoạt động đúng, một request đang xử lý có thể **ghi document mới sau khi bạn xóa**:

```text
T1 Request R đang chạy, chuẩn bị trả model
T2 User yêu cầu DELETE thread
T3 Backend xóa toàn bộ vector có conversationId = X
T4 Request R trả ASSISTANT; Advisor.after() ghi lại vector của X
T5 Tìm lại: conversation X lại có dữ liệu!
```

Lỗi không ở biểu thức filter mà ở **thứ tự vận hành**. Với `VectorStoreChatMemoryAdvisor`, Advisor ghi USER trong bước trước lời gọi model và ghi ASSISTANT sau response; vì vậy race có thể xuất hiện ở cả hai điểm.

### 9.1. Trạng thái DELETING / DELETED

Một quy trình production mẫu:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETING: Yêu cầu xóa đã xác thực
    DELETING --> DELETING: Chờ request đang chạy + retry backend
    DELETING --> DELETED: Kiểm chứng toàn bộ scope sạch
    DELETING --> DELETE_FAILED: Xóa lỗi không khắc phục ngay
    DELETE_FAILED --> DELETING: Retry có idempotency
    DELETED --> [*]
```

Trong trạng thái `DELETING` hoặc `DELETED`, API/chat service phải từ chối request cũ có thể truy hồi hoặc ghi lại memory. Có thể điều phối theo conversation ID bằng hàng đợi, phiên bản/epoch, distributed lock hoặc transaction/outbox phù hợp. **Khóa Java `synchronized` chỉ bảo vệ một process**; hệ thống nhiều instance cần bảo đảm phân tán.

Các bước điển hình:

1. Xác thực và kiểm tra quyền xóa.
2. Ghi trạng thái `DELETING` vào nguồn nghiệp vụ có thẩm quyền.
3. Chặn request mới và chờ/hủy các request đang ghi, có cơ chế xử lý kết quả đến muộn.
4. Xóa vector theo filter hoặc ID, xóa các memory source khác.
5. Kiểm chứng theo backend và phân vùng tenant.
6. Chuyển `DELETED`, ghi audit tối thiểu và không khôi phục từ retry cũ.

Việc xóa document ở nhiều kho **không có transaction phân tán tự động**. Nếu một bước thất bại, giữ trạng thái chưa hoàn tất và retry phần còn thiếu, tránh đánh dấu đã xóa toàn bộ.

### 9.2. Độ trễ nhất quán và bộ nhớ đệm

Sau lệnh delete, backend có thể cần thời gian để cập nhật index, replication, cache hoặc compaction. Một truy vấn ngay sau xóa trả rỗng **không chứng minh** mọi replica/bản sao lưu đã xóa vật lý; ngược lại, một replica chưa đồng bộ có thể còn trả document trong khoảng trễ.

Chọn SLO xóa, consistency/read semantics và phép kiểm phù hợp backend. Trong thời gian chờ, **chặn quyền truy hồi của thread đã xóa** ở lớp ứng dụng. Không dựa vào eventual consistency làm lý do tiếp tục phục vụ dữ liệu không còn được phép dùng.

## 10. Verification: làm sao biết đã xóa đúng và đủ?

Do `delete` trả `void`, kiểm chứng không phải một thao tác optional. Có ít nhất hai câu hỏi:

1. **Không còn document nào của A trong scope?**
2. **Document của B có còn nguyên không?**

Một phép smoke test có thể truy hồi bằng cùng metadata filter:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import java.util.List;

Filter.Expression scope = new FilterExpressionBuilder()
        .eq("conversationId", conversationId)
        .build();

List<Document> visible = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Spring AI Memory Advisors")
                .topK(100)
                .similarityThresholdAll()
                .filterExpression(scope)
                .build());

System.out.println("Visible matches after delete: " + visible.size());
```

**Cảnh báo:** `visible.isEmpty()` chỉ là một **smoke check** cho truy vấn cụ thể, không là bằng chứng toàn bộ document đã xóa: top-K, index lag, score và backend có thể che các document còn lại. Verification mạnh hơn nên sử dụng:

- API native **list/count theo metadata** hoặc query có bảo đảm bao quát;
- đối chiếu ledger document ID với backend (nếu đã thiết kế);
- thống kê tombstone/replica/index theo cơ chế vận hành phù hợp;
- test truy hồi sau khi index đã đồng bộ và test **tenant khác không bị ảnh hưởng**;
- audit trạng thái xóa mà **không lưu nguyên text**.

Trước khi công bố `DELETED`, định nghĩa rõ **thế nào là đã hoàn tất**: đã xóa khỏi read path, đã xóa khỏi primary store, đã đồng bộ replica hay đã tới hạn xóa backup. Đây là những mức bảo đảm khác nhau.

## 11. Kiểm thử tích hợp: xóa A nhưng giữ B

Test phải sử dụng **Vector Store backend thật hoặc môi trường test tương đương**. Unit test mock `VectorStore` chỉ kiểm tra rằng code đã gọi `delete`, không chứng minh backend đã xóa đúng.

### 11.1. Chuẩn bị bộ dữ liệu kiểm thử

| Document | `conversationId` | `messageType` | Nội dung |
| --- | --- | --- | --- |
| A-1 | `test-conversation-A` | `USER` | Tôi học Spring AI |
| A-2 | `test-conversation-A` | `ASSISTANT` | Ta học Vector Store |
| B-1 | `test-conversation-B` | `USER` | Tôi học Java Streams |
| B-2 | `test-conversation-B` | `ASSISTANT` | Ta học map và filter |

Nên dùng ID hội thoại ngẫu nhiên cho mỗi lần chạy test để tránh bị nhiễu dữ liệu cũ, đồng thời kiểm tra kho được cấu hình **đúng index/collection**. Trước khi gọi delete, xác nhận cả A và B đều đã được index.

Ví dụ JUnit 5 dưới đây là **integration test skeleton**. Cần một `VectorStore` test bean có `EmbeddingModel` và hỗ trợ xóa theo filter; test giả định phép truy hồi được hỗ trợ bởi backend:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VectorMemoryDeletionIntegrationTest {
    @Autowired VectorStore memoryVectorStore;

    @Test
    void deletesOnlyTheTargetConversation() {
        String a = "test-A-" + UUID.randomUUID();
        String b = "test-B-" + UUID.randomUUID();

        memoryVectorStore.add(List.of(
                new Document("Tôi học Spring AI",
                        Map.of("conversationId", a, "messageType", "USER")),
                new Document("Ta học Vector Store",
                        Map.of("conversationId", a, "messageType", "ASSISTANT")),
                new Document("Tôi học Java Streams",
                        Map.of("conversationId", b, "messageType", "USER")),
                new Document("Ta học map và filter",
                        Map.of("conversationId", b, "messageType", "ASSISTANT"))));

        var filterBuilder = new FilterExpressionBuilder();
        Filter.Expression scopeA =
                filterBuilder.eq("conversationId", a).build();
        Filter.Expression scopeB = new FilterExpressionBuilder()
                .eq("conversationId", b).build();

        // Precondition: cả hai scope đều truy hồi được trước khi xóa.
        assertFalse(search(a, scopeA).isEmpty());
        assertFalse(search(b, scopeB).isEmpty());

        memoryVectorStore.delete(scopeA);

        // Đây là smoke check, KHÔNG đủ làm bằng chứng xóa hoàn toàn.
        assertTrue(search(a, scopeA).isEmpty());
        assertFalse(search(b, scopeB).isEmpty());

        // Cleanup dữ liệu của test, không làm trong production.
        memoryVectorStore.delete(scopeB);
    }

    private List<Document> search(String query, Filter.Expression filter) {
        return memoryVectorStore.similaritySearch(
                SearchRequest.builder()
                        .query(query)
                        .topK(10)
                        .similarityThresholdAll()
                        .filterExpression(filter)
                        .build());
    }
}
```

**Đọc test đúng mức:** nó phát hiện một số sai sót phổ biến như filter nhầm key hoặc xóa cả B. Nhưng để kiểm chứng **toàn bộ** document A đã xóa, bổ sung phép kiểm **native list/count/IDs** do backend hỗ trợ; thêm nhiều document hơn `topK`, nhiều đoạn với nội dung rất khác nhau và test eventual consistency khi cần.

### 11.2. Những ca test không được bỏ sót

| Ca | Kỳ vọng |
| --- | --- |
| Xóa A khi A có 0 document | Không xóa B; xử lý idempotent theo khả năng backend |
| A có nhiều hơn 1.000 document | Không giới hạn xóa ở top-K |
| A và B cùng text nhưng khác conversation ID | Chỉ A bị xóa |
| Hai tenant có cùng thread ID thô | Backend dùng canonical ID riêng; không tác động chéo |
| A có USER và ASSISTANT | Cả hai loại message trong scope bị xóa |
| RAG và memory dùng chung index | Không xóa document RAG không thuộc scope |
| Backend không hỗ trợ filter-delete | Phát hiện lỗi, không báo thành công giả |
| Xóa theo ID với ledger thiếu một ID | Phát hiện quá trình chưa đủ; không báo hoàn tất |
| Xóa xong có request đang chạy ghi lại | Thread ở `DELETING`/`DELETED` không được tái index |
| Vector xóa thành công, short-term clear lỗi | Trạng thái xóa một phần; retry/compensation phù hợp |
| Retry yêu cầu xóa cùng idempotency key | Không tạo công việc xung đột; đạt cùng trạng thái cuối |
| Có cache/index replica và backup | Kiểm tra SLA/retention riêng từng tầng |

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| `chatMemory.clear(id)` xong vẫn tìm thấy ký ức cũ | Vector Store riêng chưa được xóa | Gọi `vectorStore.delete(filter)` trên đúng memory store |
| `delete(List.of(conversationId))` không có tác dụng | Nhầm ID hội thoại với ID document | Dùng metadata filter hoặc document IDs thật |
| Xóa chỉ vài ký ức | Lấy IDs từ `similaritySearch(topK)` | Xóa trực tiếp theo filter hoặc ledger đầy đủ |
| Xóa không đúng hội thoại | ID từ client chưa được xác minh; key có thể trùng | Xác thực, dùng canonical ID và scope backend |
| Xóa nhầm tài liệu knowledge base | Memory và RAG chung index, metadata không phân loại | Tách index hoặc có `recordKind` được quản lý từ lúc ghi |
| Backend ném exception | Delete filter không được hỗ trợ, filter sai schema hoặc lỗi mạng | Kiểm tra backend/driver, fallback ID ledger hoặc adapter có phân trang |
| Không thấy document trong tìm kiếm nhưng vẫn còn dữ liệu | Similarity search không phải list-all | Native count/list/ID verification |
| Xóa xong có document mới | Request đang chạy ghi lại trong `after()` | Gate trạng thái `DELETING`, điều phối theo conversation |
| Xóa chậm khi index lớn | Backend dùng scan-and-delete, metadata chưa index | Benchmark, schema/index, chia batch và job theo dõi |
| Xóa rồi nhưng dữ liệu còn ở backup | Chính sách backup/retention độc lập | Quy trình xóa và thời gian hết hạn backup được công bố rõ |
| Trùng message sau khi retry | Request xóa và ghi dùng chung ID không có idempotency | Dùng request/turn ID, chặn ghi khi delete |

## 13. Quyền riêng tư và vòng đời dữ liệu

**Xóa khỏi đường truy hồi không đồng nghĩa xóa vật lý tất cả bản sao.** Một vector database có thể lưu text gốc, embedding, metadata, index phụ, WAL, replica, snapshot và backup. Nếu hệ thống còn dùng `VectorStoreChatMemoryAdvisor`, việc chỉ đánh dấu document “không truy hồi” ở tầng ứng dụng cũng không chứng minh backend đã xóa.

Chính sách dữ liệu phải định nghĩa:

- Dữ liệu nào được index, trong bao lâu và trên cơ sở quyền sử dụng nào.
- Người dùng có thể yêu cầu xóa **một message**, **một hội thoại** hay **toàn bộ tài khoản**; mỗi phạm vi có cách truy xuất ID khác nhau.
- Xóa phải áp dụng cho văn bản, embedding, metadata và những bản sao có liên quan theo khả năng/kế hoạch retention.
- Cách xử lý backup/snapshot và thời hạn hoàn tất, bao gồm việc dữ liệu đã xóa không tự phục hồi khi restore.
- Audit việc xóa bằng mã request, thời gian, trạng thái, phạm vi đã hash; không tự lưu nội dung cá nhân bị xóa trong log audit.
- Kho vector của hệ thống đa tenant cần mã hóa khi truyền/lưu, kiểm soát quyền backend và cách ly dữ liệu.

Nếu người dùng chỉ muốn “không dùng ký ức này để gợi ý” mà **không** yêu cầu xóa vật lý, có thể thiết kế trạng thái loại khỏi retrieval. Nhưng không được mô tả hành động đó là “đã xóa khỏi Vector Store” nếu dữ liệu vẫn tồn tại.

## 14. Chi phí, đo lường và vận hành

Xóa document không làm mất chi phí embedding đã phát sinh; nó có thể làm giảm kích thước index và chi phí lưu trữ trong tương lai tùy backend. Cần đo:

- **Số document trong scope** trước/sau theo API đáng tin cậy.
- **Độ trễ delete**, số batch, retry và lỗi backend.
- **Mức tải index/replica** khi xóa hàng loạt.
- **Thời gian trễ** cho đến lúc query không còn trả dữ liệu đã xóa.
- **Chi phí read/list/delete** nếu backend tính phí theo request hoặc thao tác.
- **Số lần model/tool/embedding call** bị phát sinh sau khi thread chuyển trạng thái `DELETING` (đây là tín hiệu race/thiết kế lỗi).

Khi phải xóa một số lượng lớn hội thoại, xử lý bằng hàng đợi và worker theo từng conversation, có checkpoint và idempotency. Đừng để một yêu cầu HTTP xóa hàng triệu vector mà không có progress/timeout/failure handling. Tuy nhiên, không trì hoãn việc **chặn truy hồi** đối với dữ liệu đã được yêu cầu xóa chỉ vì tác vụ xóa vật lý cần thời gian.

## 15. Bài tập thực hành: xóa đúng scope

**Tình huống:** Một ứng dụng học Spring AI có hai người dùng A và B cùng sử dụng một `VectorStore`:

```text
Conversation A: 120 document USER/ASSISTANT
Conversation B: 80 document USER/ASSISTANT
RAG shared:    50 document kiến thức, không phải memory hội thoại
TOP_K = 5
```

Người dùng A nhấn “Xóa hội thoại A”. Hãy trả lời:

1. Vì sao chỉ gọi `ChatMemory.clear(A)` chưa đủ nếu ứng dụng có `VectorStoreChatMemoryAdvisor`?
2. Vì sao gọi `vectorStore.delete(List.of(A))` thường sai?
3. Nếu tìm `similaritySearch(query, topK=5)` rồi xóa 5 ID được trả về, còn có thể bỏ sót bao nhiêu document của A? Vì sao?
4. Viết `FilterExpressionBuilder` chỉ chọn `conversationId=A`. Nếu các document RAG cũng có cùng metadata key thì cần thay đổi thiết kế thế nào?
5. Mô tả cách backend xác minh A thuộc user đã đăng nhập; B cố gửi ID của A phải nhận kết quả gì?
6. Giả sử backend không hỗ trợ `delete(Filter.Expression)` nhưng hỗ trợ xóa IDs. Đề xuất cấu trúc ledger và cơ chế phân trang để lấy đủ ID.
7. Một request A đã bắt đầu trước khi xóa, nhưng câu trả lời của model về sau mới đến. Ngăn nó ghi lại dữ liệu bằng cách nào?
8. Thiết kế integration test chứng minh A không còn document nhưng B và tài liệu RAG vẫn còn, kèm một phép kiểm native có bảo đảm bao quát.
9. Giải thích vì sao backend báo xóa thành công chưa đồng nghĩa backup/replica không còn dữ liệu.

**Gợi ý câu 3:** nếu xóa đúng 5 document và cả 5 đều thuộc A, còn **ít nhất 115 document** có thể chưa bị tác động; nếu similarity search trả ít hơn 5 thì còn nhiều hơn. Cũng không nên nhầm top‑K với cơ chế phân trang liệt kê toàn bộ.

## 16. Checklist triển khai và tài liệu đối chiếu

Trước khi mở chức năng xóa semantic memory cho người dùng:

- [ ] Đã xác định chính xác `VectorStore` mà `VectorStoreChatMemoryAdvisor` đang ghi.
- [ ] Đã xác minh tên metadata key `conversationId` và các trường phân loại dữ liệu.
- [ ] Conversation ID duy nhất theo tenant và được backend kiểm tra quyền sở hữu.
- [ ] Chọn đúng xóa theo `Filter.Expression` hoặc danh sách document IDs **đầy đủ**.
- [ ] Đã thử khả năng delete của backend thật; không chỉ dựa vào interface.
- [ ] Không sử dụng `similaritySearch(topK)` để kết luận liệt kê đủ dữ liệu.
- [ ] Không xóa nhầm tài liệu RAG hoặc memory của tenant khác.
- [ ] Có quy trình `DELETING` ngăn request đang chạy ghi lại dữ liệu.
- [ ] Có test lỗi, retry, xóa một phần, eventual consistency và kiểm chứng đúng phạm vi.
- [ ] Có chính sách xóa short-term memory, chat history, caches, replica, backup và vector index.
- [ ] Có log trạng thái xóa tối thiểu, không chứa raw prompt/dữ liệu bí mật.
- [ ] Đã đo chi phí xóa, số document, độ trễ và khả năng mở rộng.

### Nguồn chính thức

- [Spring AI — Vector Databases: `VectorStore.delete` theo IDs và `Filter.Expression`](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — VectorStore Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html)
- [Spring AI — Mã nguồn VectorStoreChatMemoryAdvisor (metadata conversationId/messageType)](https://github.com/spring-projects/spring-ai/blob/main/advisors/spring-ai-vector-store-advisor/src/main/java/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.java)
- [Spring AI — Metadata filters và FilterExpressionBuilder](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#metadata-filters)
- [Spring AI 2.0 — Chat Memory, cách các Advisor ghi/truy hồi](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Chat Memory và Session Memory mới](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Lưu ý phiên bản:** `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống bị đánh dấu deprecated từ Spring AI **2.1.0** để chuyển sang **Session Memory**. `VectorStoreChatMemoryAdvisor` **không bị deprecated** theo tài liệu 2.1; nó vẫn cần chính sách xóa trên `VectorStore`. Khi nâng cấp, đối chiếu lại key context, metadata và khả năng backend với phiên bản đang dùng.

**Kết luận:** Xóa semantic chat memory là một thao tác **trên kho vector**, không phải thay đổi `TOP_K` hoặc gọi `ChatMemory.clear`. Hãy xóa bằng ID đầy đủ hoặc metadata filter được backend hỗ trợ, kiểm tra quyền sở hữu trước thao tác, chặn ghi lại trong lúc xóa, xác minh A đã biến mất mà B vẫn còn, và quản lý vòng đời dữ liệu ở các kho liên quan.


