# Chính sách lưu giữ, xóa dữ liệu và phạm vi bản sao lưu trong Spring AI Memory

## 1. Tình huống: đã xóa cuộc hội thoại nhưng câu trả lời cũ vẫn xuất hiện

Một trợ lý học Spring AI dùng `MessageChatMemoryAdvisor` để ghi các lượt hỏi–đáp vào `ChatMemoryRepository`. Khi người dùng chọn **Xóa cuộc hội thoại**, ứng dụng gọi:

```java
chatMemory.clear(conversationId);
```

Giao diện hiển thị “Đã xóa”. Vài ngày sau, người dùng hỏi câu tương tự và chatbot lại nhắc một quyết định cũ. Nhóm kỹ thuật phát hiện:

- `ChatMemoryRepository` đã được xóa đúng.
- `VectorStore` vẫn lưu những mẩu ký ức được tạo từ hội thoại cũ.
- Một bản tóm tắt cuộc trò chuyện vẫn còn trong cache.
- Nhật ký debug và bản snapshot database vẫn chứa nội dung.
- Một bản khôi phục từ backup có thể tái tạo dữ liệu đã bị xóa khỏi hệ thống đang chạy.

**Xóa lịch sử khỏi bộ nhớ làm việc không đồng nghĩa xóa mọi bản sao dữ liệu.** Muốn xây chức năng xóa đáng tin cậy, phải biết dữ liệu đã đi tới những đâu, chính sách giữ trong bao lâu và cách ngăn bản sao cũ tái xuất hiện.

Bài thuộc chương **Bảo mật dữ liệu**, đề mục **“Chính sách lưu giữ, xóa dữ liệu và phạm vi bản sao lưu”**, trong module **SPRING_AI_MEMORY_ADVISORS**. Module học quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository`, Advisor gắn với `ChatClient`; thực hành lưu và truy xuất thông điệp, giới hạn cửa sổ ngữ cảnh, kết hợp bộ nhớ ngữ nghĩa với Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

**Mục tiêu:** thiết kế vòng đời dữ liệu hội thoại **từ lúc thu thập đến khi hết hạn, xóa và phục hồi từ backup**, thay vì chỉ viết một endpoint gọi `clear`.

### Sau bài học, bạn có thể

1. Phân biệt **retention**, **eviction**, **logical deletion**, **physical deletion**, **backup expiration** và **cryptographic erasure**.
2. Lập bản đồ những bản sao của message, embedding, summary, cache, log, event và backup.
3. Xác định phạm vi `ChatMemory.clear(...)`, `ChatMemoryRepository`, `VectorStore.delete(...)` và Session Memory.
4. Viết chính sách lưu giữ khác nhau cho lịch sử gần đây, transcript, semantic memory, lỗi và nhật ký.
5. Thiết kế luồng xóa có xác thực, chống ghi tái xuất, idempotency, kiểm chứng và trạng thái tiến trình.
6. Xử lý snapshot, replica, WAL, immutable backup, khóa mã hóa và khôi phục sau sự cố.
7. Phân biệt **xóa khỏi hệ thống đang phục vụ** với **xóa hoàn toàn khỏi mọi môi trường sao lưu**.
8. Kiểm thử đa tenant, retry, đang streaming, tool gọi bên ngoài và dữ liệu sinh ra từ hội thoại.

## 2. Sáu khái niệm nền tảng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Retention** | Khoảng thời gian hoặc điều kiện được phép giữ dữ liệu | Lưu bản ghi thao tác trong thời hạn theo policy |
| **Window eviction** | Loại dữ liệu khỏi cửa sổ/bộ nhớ làm việc | `MessageWindowChatMemory` loại lượt cũ khi vượt `maxMessages` |
| **Logical deletion** | Đánh dấu không còn truy cập/không còn hoạt động | `deletedAt` hoặc tombstone, filter mọi truy vấn |
| **Physical deletion** | Xóa record/object/index entry khỏi kho đang hoạt động theo khả năng backend | Xóa document ID trong Vector Store |
| **Backup expiration** | Bản snapshot/bản sao dự phòng hết vòng đời và được loại bỏ theo backup policy | Snapshot cũ hết thời hạn lưu |
| **Cryptographic erasure** | Làm dữ liệu mã hóa không thể giải mã bằng cách hủy khóa phù hợp | Hủy khóa riêng của một phạm vi sau khi kiểm chứng không còn bản khóa nào |

Các khái niệm này **không tương đương**.

Ví dụ, xóa row của database không có nghĩa nội dung đã bị ghi đè vật lý trên mọi block thiết bị, WAL và snapshot. Tương tự, việc TTL hết hạn không đảm bảo mọi replica hoặc search index ngừng hiển thị ngay tức thì. Các khẳng định về mức xóa phải gắn với **hợp đồng backend, thời gian đồng bộ và kết quả xác minh**.

### Ba câu hỏi trước mọi yêu cầu xóa

1. **Xóa cái gì?** Một message, một conversation, toàn dữ liệu của user, dữ liệu dự án chia sẻ hay một loại ký ức cụ thể?
2. **Xóa ở đâu?** Những kho chính, cache, index, bản sao, backup và nhà cung cấp liên quan nào đã nhận dữ liệu?
3. **Khi nào được xác nhận xong?** Đã chặn truy cập? Đã xóa active stores? Đã hết hạn backup? Có loại trừ theo quy định hay không?

Tránh trả một trạng thái “đã xóa hoàn toàn” khi hệ thống mới thực hiện bước thứ nhất.

## 3. Dòng dữ liệu từ ChatClient tới các bản sao

```mermaid
flowchart TD
    U[UserMessage] --> C[ChatClient và Advisor chain]
    C --> H[ChatMemory / ChatMemoryRepository]
    C --> L[ChatModel / provider]
    L --> A[AssistantMessage]
    A --> H
    H -. "Sự kiện hoặc phép trích xuất riêng" .-> T[(Transcript / session event store)]
    H -. "Dữ liệu được phép nhớ dài hạn" .-> E[EmbeddingModel]
    E --> V[(Vector Store)]
    H -. "Summary / compaction" .-> S[(Summary store)]
    C --> LOG[(Logs / traces / metrics)]
    H --> B1[(DB backups / WAL / replicas)]
    T --> B2[(Archive backups)]
    V --> B3[(Vector snapshots / indexes)]
    S --> B4[(Cache / backup)]
    C -. "Cache và queue" .-> Q[(Cache / outbox / DLQ)]
    L -. "Theo hợp đồng dịch vụ" .-> P[(Dữ liệu do model provider xử lý)]
```

**Sơ đồ là mô hình kiến trúc tham khảo**, không ngụ ý Spring AI tự tạo transcript, semantic memory, summary hoặc backup. Những nhánh này chỉ tồn tại khi ứng dụng hoặc nền tảng vận hành đã cấu hình chúng.

Điểm nguy hiểm là một bản sao thường **không được tạo cùng lúc**. Ví dụ một worker tạo embedding sau vài phút; nếu người dùng yêu cầu xóa giữa hai thời điểm đó, worker đang chạy có thể tái tạo ký ức trừ khi có **deletion fence/tombstone**.

## 4. ChatMemory, ChatMemoryRepository và MessageWindowChatMemory giữ gì?

Ở API `ChatMemory` legacy, các thao tác cốt lõi gồm:

```java
chatMemory.add(conversationId, messages);
List<Message> history = chatMemory.get(conversationId);
chatMemory.clear(conversationId);
```

`ChatMemoryRepository` chịu trách nhiệm lưu/truy xuất danh sách message theo conversation ID. Các method dùng trong implementation thông dụng:

```java
repository.findByConversationId(conversationId);
repository.saveAll(conversationId, selectedMessages);
repository.deleteByConversationId(conversationId);
```

**`ChatMemory.clear(conversationId)`** xóa trạng thái memory của conversation trong phạm vi backend mà `ChatMemory` sử dụng. Nó không phải một lệnh “xóa mọi dữ liệu của người dùng trong toàn hệ sinh thái”.

### `MessageWindowChatMemory` và hiệu ứng eviction

`MessageWindowChatMemory` giữ một số message hữu hạn (mặc định 20 theo tài liệu chính thức), bảo toàn `SystemMessage` theo chính sách và có thể loại các lượt cũ khi vượt giới hạn. Nhưng:

- Giới hạn theo **số message**, không phải thời hạn lưu theo ngày.
- Message bị evict có thể đã được copy sang transcript, Vector Store hoặc log.
- Cắt bớt history **không xóa** bản snapshot đã chụp trước đó.
- Khi `saveAll` ghi danh sách đã cắt, repository không còn phục vụ phần cũ nhưng không trở thành công cụ bảo đảm xóa mọi bản sao vật lý.

**Eviction phục vụ ngữ cảnh/chi phí, còn retention phục vụ quản trị dữ liệu.** Không dùng `maxMessages(10)` làm câu trả lời cho chính sách “xóa mọi dữ liệu sau 30 ngày”.

## 5. Spring AI theo phiên bản: ChatMemory legacy và Session Memory

Tài liệu Spring AI 2.1 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là **deprecated từ 2.1.0** và hướng đến Session Memory ở phiên bản mới. `VectorStoreChatMemoryAdvisor` không nằm trong nhóm deprecated đó.

| Chủ đề | ChatMemory legacy | Session Memory |
| --- | --- | --- |
| Mô hình dữ liệu | Danh sách message theo conversation ID | Log `SessionEvent` cùng view đang hoạt động |
| Đọc ngữ cảnh | `chatMemory.get(id)` | Session service/view, ví dụ `getActiveMessages` |
| Xóa theo ID | `chatMemory.clear(id)` | API `SessionService.delete(id)` theo version |
| Cửa sổ hội thoại | `MessageWindowChatMemory` có thể evict khỏi trạng thái lưu | Compaction có thể giữ log và thay view |
| Nguồn transcript đầy đủ | Không tự bảo đảm nếu repository bị ghi thay thế | Append-only event log có thể giữ sự kiện cũ |
| Xóa mọi bản sao | Không tự có | Không tự có |

**Điểm cần nhớ về Session Memory:** compaction ẩn bớt event khỏi view đưa vào model nhưng không nhất thiết loại event khỏi log nguồn. Vì vậy ngay cả khi model “quên” phần cũ, bản ghi vẫn có thể nằm trong session repository.

Không áp dụng một cách máy móc tên method của bản 2.1 lên bản 1.x hoặc một release khác; đọc BOM và Javadoc đúng phiên bản.

## 6. Vector Store có dữ liệu dẫn xuất, không chỉ “một vector vô danh”

Một entry semantic memory thường gồm:

```text
documentId: "mem-opaque-001"
text: "Người dùng chọn PostgreSQL vì cần lưu lịch sử sau restart"
embedding: [0.03, -0.14, ...]
metadata:
  tenantId: "tenant-A"
  userId: "user-1"
  conversationId: "thread-9"
  sourceMessageId: "msg-123"
  memoryKind: "confirmed_decision"
  embeddingVersion: "embedding-v2"
  createdAt: "timestamp"
```

Đây là schema **do ứng dụng minh họa**, không phải các metadata được Spring AI bắt buộc sinh. Vector Store có thể lưu văn bản nguồn, vector, metadata, index ANN và bản sao theo cách riêng.

### Xóa ký ức theo document ID

Spring AI `VectorStore` cung cấp thao tác:

```java
import java.util.List;
import org.springframework.ai.vectorstore.VectorStore;

void deleteKnownDocuments(VectorStore vectorStore, List<String> documentIds) {
    if (!documentIds.isEmpty()) {
        vectorStore.delete(documentIds);
    }
}
```

`delete(List<String>)` nhắm đến các ID được chỉ định. Khi bạn có **bảng ánh xạ message/turn → vector document IDs**, cách xóa này thường rõ phạm vi hơn là tạo một truy vấn similarity để “đoán” document nào có liên quan.

### Xóa theo metadata filter

Các implementation hỗ trợ có thể dùng biểu thức filter:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder builder = new FilterExpressionBuilder();
Filter.Expression scopeFilter = builder.and(
        builder.eq("tenantId", "tenant-A"),
        builder.eq("conversationId", "thread-9")
).build();

vectorStore.delete(scopeFilter);
```

**Đây là mẫu minh họa API filter**; cú pháp builder và khả năng delete theo filter cần kiểm tra đúng Spring AI version và Vector Store backend. Điều kiện tenant/conversation phải được lấy từ **ngữ cảnh server đã xác thực**, không ghép ID chưa được kiểm chứng từ request user vào một chuỗi filter.

### Một phép tìm similarity rỗng không chứng minh đã xóa hết

`similaritySearch(...)` có thể trả rỗng vì:

- `topK`, threshold, query embedding hoặc ANN recall;
- Metadata filter sai;
- Index cập nhật bất đồng bộ;
- Document chưa có embedding tương thích;
- Query không gần vector còn tồn tại.

Do đó **không sử dụng riêng một kết quả semantic search rỗng làm chứng cứ xóa**. Ưu tiên xác minh theo ID, filter ở backend, count/audit hoặc API kiểm tra tồn tại của kho tương ứng.

## 7. Bản đồ phạm vi dữ liệu cần xóa

Trước khi viết endpoint, hãy lập **data inventory**:

| Nơi lưu | Dữ liệu có thể tồn tại | Xóa/tác động bắt buộc kiểm tra |
| --- | --- | --- |
| `ChatMemoryRepository` | Message còn trong window | `clear(id)` / `deleteByConversationId` |
| Session repository | Event/message, metadata và view | Xóa session theo API thực tế |
| Canonical transcript | Toàn hội thoại, trạng thái lượt | Xóa hoặc ẩn theo retention/legal basis |
| Vector Store | Text, embedding, metadata, ANN index | Delete IDs/filter; xác minh replica/index |
| Summary/compaction store | Dữ liệu dẫn xuất chứa quyết định/thông tin cá nhân | Xóa summary, invalidate view |
| Cache trong ứng dụng | Prompt, response, memory views, embeddings | Invalidate đúng keys và TTL |
| Redis/session caches | Key, TTL, session metadata | Xóa keys và cache replicas |
| Outbox/queue/DLQ | Event chứa payload hoặc reference tới dữ liệu | Chặn tái phát, làm sạch/expire có kiểm soát |
| Analytics/search index | Event hoặc bản sao truy vấn | Chạy pipeline deletion riêng |
| Logs/traces/APM | Prompt, response, ID, lỗi, token | Retention/redaction và ticket xử lý |
| Export/download | File người dùng tải từ ứng dụng | Xóa bản sao **do dịch vụ quản lý** |
| Primary DB replicas | Row/sequence/WAL | Theo dõi replication lag và cleanup |
| Snapshots/object backups | Bản sao của kho tại thời điểm cũ | Chính sách vòng đời, restore quarantine |
| Embedding/chat model provider | Dữ liệu request gửi đến dịch vụ ngoài | Kiểm tra hợp đồng xử lý, retention và quyền yêu cầu xóa |
| Support/incident tickets | Nội dung hội thoại đính kèm | Cơ chế xóa theo chính sách hỗ trợ |

Không nên tự khẳng định có thể xóa file đã được người dùng tải về máy cá nhân hoặc bản sao nằm ngoài quyền kiểm soát của tổ chức. Phạm vi phải được mô tả trung thực.

## 8. Retention policy phải có đơn vị, mục đích và điểm bắt đầu

Một policy “giữ 30 ngày” chưa đủ. Cần biết **giữ cái gì**, **tính từ lúc nào**, **ai được phép kéo dài** và **sự kiện nào kích hoạt xóa**.

Ví dụ ma trận **minh họa, không phải mức thời hạn theo pháp luật**:

| Loại dữ liệu | Mục đích | Mốc retention tham khảo | Khi hết hạn |
| --- | --- | --- | --- |
| Memory ngắn hạn | Ngữ cảnh model | Theo số message/lượt và vòng đời conversation | Evict khỏi window; có thể vẫn giữ transcript theo policy khác |
| Transcript đang hoạt động | Cho người dùng xem lại | Đến ngày xóa hoặc mốc hết hạn tính từ lần tương tác | Xóa/ẩn và chặn truy cập |
| Conversation đã đóng | Hỗ trợ truy xuất trong một khoảng thời gian | Theo `closedAt + retentionDuration` | Đưa vào deletion workflow |
| Semantic memory | Nhắc quyết định/sở thích được phép nhớ | Đến khi người dùng đổi/xóa hoặc hết hạn dữ kiện | Xóa document và vector liên quan |
| Summary | Tăng hiệu quả prompt | Không lâu hơn nguồn được phép theo policy | Xóa/invalidate khi nguồn bị xóa |
| Cache | Tăng tốc request | TTL ngắn, phụ thuộc loại dữ liệu | Invalidate và kiểm tra cache khác |
| Security log | Điều tra và phát hiện tấn công | Theo chính sách bảo mật/lý do hợp lệ | Redact/expire theo kế hoạch |
| Backup | Khôi phục vận hành | Chu kỳ snapshot + retention policy | Snapshot hết hạn rồi được purge theo nền tảng |
| Turn ledger | Idempotency/troubleshooting | Theo thời hạn nghĩa vụ cụ thể | Giữ metadata tối thiểu hoặc xóa đúng phạm vi |

Đừng lấy các con số mẫu trong giáo trình làm lời khuyên pháp lý. Yêu cầu thực tế phụ thuộc loại dữ liệu, tổ chức, khu vực pháp lý, hợp đồng, quyền người dùng và những ngoại lệ hợp lệ.

### Mốc tính thời gian

Có thể tính:

```text
expiresAt = createdAt + retentionPeriod
expiresAt = closedAt  + retentionPeriod
expiresAt = lastActivityAt + inactivityPeriod
expiresAt = explicitUserConsentExpiresAt
```

Chọn **một quy tắc rõ cho từng nhóm**, vì `lastActivityAt` có thể bị thay đổi khi model tự gửi tin hoặc một background job chạm record. Không để hệ thống tự gia hạn retention vô hạn khi không có căn cứ.

Timestamp nên được lưu ở dạng chuẩn (ví dụ `Instant`), có định nghĩa timezone để hiển thị, và xử lý clock skew ở các node.

## 9. Retention không chỉ là TTL của Redis

Tài liệu Spring AI có repository Redis hỗ trợ `timeToLive(...)` và một số property cấu hình TTL theo backend/version. Đây là một công cụ hữu ích:

```java
// Mã tham khảo theo API repository Redis của phiên bản hỗ trợ:
// RedisChatMemoryRepository.builder()
//     .jedisClient(jedisClient)
//     .timeToLive(Duration.ofHours(24))
//     .build();
```

Nhưng TTL của Redis thường chỉ chi phối **key do repository đó quản lý**:

- Không tự xóa Vector Store, archive, logs, backup của Redis.
- Không bảo đảm key được dọn tức thì đúng giây hết hạn dưới mọi cơ chế eviction.
- Không xử lý thông tin đã được copy ra ngoài trước khi TTL hết.
- Không phân biệt các loại dữ liệu cần thời hạn khác nhau nếu bạn dùng chung một key/collection.
- Có thể được reset khi key được ghi lại tùy implementation.

**TTL là một cơ chế thực thi retention cục bộ, không phải toàn bộ chương trình quản trị dữ liệu.**

## 10. Phân loại xóa theo mục đích nghiệp vụ

Nên có các kiểu yêu cầu riêng:

| Yêu cầu người dùng | Phạm vi có thể mong muốn | Lưu ý |
| --- | --- | --- |
| “Xóa cuộc trò chuyện này” | Message, transcript, semantic memory có nguồn từ conversation đó | Có memory được chia sẻ hợp lệ từ nguồn khác không? |
| “Quên sở thích này” | Fact/summary/embedding tương ứng trên các conversation được phép | Không xóa mọi cuộc trò chuyện vô cớ |
| “Xóa tài khoản và dữ liệu” | Dữ liệu thuộc user trên nhiều hệ/kho | Cần điều phối đa dịch vụ và ngoại lệ retention |
| “Xóa file đã gửi” | Object/file, extracted text, chunks và embeddings từ file | Source-to-derived mapping phải tồn tại |
| “Xóa memory khỏi prompt” | Chặn sử dụng trong model nhưng chưa chắc xóa archive | Phải nói rõ đây là ẩn/tắt memory, không phải xóa toàn bộ |
| “Hủy phiên đăng nhập” | Session token, cache và hoạt động truy cập | Không đồng nghĩa xóa transcript theo mặc định |

Một API xóa phải công bố **đúng phạm vi**. Nếu thực tế chỉ xóa memory ngắn hạn, đặt tên `clearWorkingMemory` hoặc mô tả tương đương, không gọi nó là “Delete my data permanently”.

## 11. Xác thực và phân quyền phải đứng trước thao tác xóa

Xóa là thao tác có quyền cao. Một người dùng đoán được `conversationId` của người khác không được quyền xóa lịch sử của họ.

```text
Client -> POST /conversations/{id}/delete
       -> Authenticate principal
       -> Resolve tenant/account scope
       -> Authorize delete on conversation
       -> Record deletion request
       -> Apply deletion fence
       -> Delete each authorized store
       -> Verify and update status
```

### Những sai lầm cần tránh

- Dùng `conversationId` tự khai làm bằng chứng sở hữu.
- Chỉ kiểm tra quyền đọc trong `ChatClient` nhưng quên endpoint delete/export.
- Xóa vector theo một bộ lọc chỉ có `conversationId` khi ID có thể trùng giữa tenant.
- Cho phép admin ứng dụng xóa toàn bộ dữ liệu tenant khác chỉ vì role tên “admin” mà chưa kiểm tra scope.
- Log toàn bộ nội dung conversation trong deletion audit trail.
- Trả thông báo có/không tồn tại conversation của người khác, tạo kênh lộ dữ liệu.

Ưu tiên resolve một **ConversationScope** được server tin cậy: tenant, owner, conversation ID nội bộ, policy và các quyền hợp lệ.

## 12. Deletion fence: chặn dữ liệu bị tạo lại sau khi yêu cầu xóa

Giả sử luồng xử lý:

```text
t0  User yêu cầu xóa conversation C
t1  Delete worker xóa ChatMemory của C
t2  Worker embedding cũ vẫn đang chạy
t3  Worker embedding ghi lại mẩu memory của C
t4  Endpoint báo đã xóa, nhưng Vector Store lại có dữ liệu
```

Đây là lỗi **resurrection**: dữ liệu đã xóa bị một tác vụ cũ tái tạo.

### Giải pháp: tombstone/deletion fence bền vững

```text
Conversation C: state = DELETING
  -> API chặn request mới có thể ghi history
  -> Scheduler/worker không được ingest document cho C
  -> Queue consumer kiểm tra tombstone trước khi ghi
  -> Hủy hoặc drain các tác vụ đang xử lý
  -> Xóa các active stores
  -> Kiểm tra lại và xác nhận
  -> State = ACTIVE_STORES_VERIFIED
```

Fence phải có **phạm vi phân tán** nếu ứng dụng có nhiều replica; một biến boolean trong JVM không bảo vệ những worker ở máy khác.

### Race ngay giữa check và write

Chỉ làm `if (!deleted) vectorStore.add(...)` cũng chưa đủ: deletion có thể xảy ra sau check nhưng trước write. Với yêu cầu chặt chẽ, cần cơ chế serialization/version, lease, transactional outbox hoặc kiểm tra tombstone tại điểm commit dưới một giao thức nhất quán.

**Tombstone nên có vòng đời riêng:** nếu bạn xóa tombstone quá sớm trong khi queue cũ/backup cũ có thể replay event, dữ liệu vẫn có thể tái xuất hiện.

## 13. Thiết kế một deletion ledger để báo tiến độ trung thực

Thay vì chỉ gọi hai API rồi trả “xong”, ứng dụng có thể quản lý trạng thái:

```text
DeletionRequest:
  tenantId
  conversationId
  requestId
  actorId / authorization evidence
  requestedAt
  state
  activeStoreChecks
  backupExpiryHorizon
  lastErrorCode
  retryCount
  completedAt
```

Một bộ trạng thái ví dụ:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `REQUESTED` | Đã xác nhận có yêu cầu hợp lệ |
| `FENCED` | Đã chặn ghi mới và tái ingest trong phạm vi |
| `ACTIVE_DELETION_RUNNING` | Đang xóa ở ChatMemory, transcript, vector, cache... |
| `ACTIVE_DELETION_FAILED` | Ít nhất một kho chính chưa xóa/kiểm chứng thành công |
| `ACTIVE_STORES_VERIFIED` | Dữ liệu không còn khả dụng trong các kho active đã kiểm chứng |
| `BACKUP_RETENTION_PENDING` | Có bản sao backup còn trong thời hạn theo chính sách |
| `BACKUP_SCOPE_EXPIRED` | Đã kiểm tra các backup thuộc phạm vi đã hết hạn/xử lý |
| `EXCEPTION_REVIEW` | Có yêu cầu giữ lại hợp lệ hoặc vướng mắc cần xem xét |
| `CLOSED` | Đóng workflow với bằng chứng và phạm vi được công bố |

Đây là **schema ứng dụng tự xây**, không phải enum có sẵn của Spring AI.

### Không đánh đồng hoàn thành active deletion với backup purge

Một hệ thống có thể xác nhận “đã không còn phục vụ dữ liệu trên hệ thống đang hoạt động” trong khi immutable backup cũ vẫn còn theo lịch. Người dùng và bộ phận tuân thủ phải được thông báo **đúng phạm vi và mốc thời gian**, không nhận một cam kết tuyệt đối thiếu cơ sở.

## 14. Ví dụ Java: điều phối xóa theo conversation

Mẫu sau minh họa **ranh giới trách nhiệm** trong một service sử dụng `ChatMemory` và `VectorStore` thực, còn authorization, ledger, map ID và verifier là **interface do ứng dụng phải triển khai**.

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

record ConversationScope(String tenantId, String conversationId) {}

record DeleteCommand(
        String authenticatedActorId,
        ConversationScope scope,
        String idempotencyKey) {}

interface DeletionAuthorizer {
    void requirePermission(DeleteCommand command);
}

interface DeletionLedger {
    void beginOrResume(DeleteCommand command);
    void markActiveVerified(DeleteCommand command);
    void markRetryableFailure(DeleteCommand command, String errorType);
}

interface WriteFence {
    void blockFutureWrites(ConversationScope scope);
}

interface VectorDocumentCatalog {
    List<String> listDocumentIds(ConversationScope scope);
    void deleteMappings(ConversationScope scope);
}

interface TranscriptStore {
    void deleteConversation(ConversationScope scope);
}

interface DeletionVerifier {
    // Phải kiểm tra những active stores thuộc phạm vi; lỗi thì ném exception.
    void verifyActiveAbsence(ConversationScope scope,
                             List<String> vectorIds);
}

public final class ConversationDeletionCoordinator {

    private final ChatMemory memory;
    private final VectorStore vectorStore;
    private final DeletionAuthorizer authorizer;
    private final DeletionLedger ledger;
    private final WriteFence fence;
    private final VectorDocumentCatalog catalog;
    private final TranscriptStore transcript;
    private final DeletionVerifier verifier;

    public ConversationDeletionCoordinator(
            ChatMemory memory, VectorStore vectorStore,
            DeletionAuthorizer authorizer, DeletionLedger ledger,
            WriteFence fence, VectorDocumentCatalog catalog,
            TranscriptStore transcript, DeletionVerifier verifier) {
        this.memory = Objects.requireNonNull(memory);
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.authorizer = Objects.requireNonNull(authorizer);
        this.ledger = Objects.requireNonNull(ledger);
        this.fence = Objects.requireNonNull(fence);
        this.catalog = Objects.requireNonNull(catalog);
        this.transcript = Objects.requireNonNull(transcript);
        this.verifier = Objects.requireNonNull(verifier);
    }

    public void delete(DeleteCommand command) {
        Objects.requireNonNull(command);
        authorizer.requirePermission(command);

        // Phải bền vững/idempotent, được các replica/worker cùng tôn trọng.
        ledger.beginOrResume(command);
        fence.blockFutureWrites(command.scope());

        try {
            ConversationScope scope = command.scope();
            List<String> documentIds = List.copyOf(
                    catalog.listDocumentIds(scope));

            // Mỗi API chỉ xóa dữ liệu của backend tương ứng.
            memory.clear(scope.conversationId());
            if (!documentIds.isEmpty()) {
                vectorStore.delete(documentIds);
            }
            transcript.deleteConversation(scope);

            // Verify không được là method rỗng hoặc search topK tùy ý.
            verifier.verifyActiveAbsence(scope, documentIds);

            // Chỉ xóa mapping khi đã xác minh, hoặc giữ tombstone
            // có quyền truy cập tối thiểu cho retry/reconciliation.
            catalog.deleteMappings(scope);

            ledger.markActiveVerified(command);
            // Không gắn trạng thái "mọi backup đã bị xóa" tại đây!
        }
        catch (RuntimeException ex) {
            try {
                ledger.markRetryableFailure(
                        command, ex.getClass().getSimpleName());
            }
            catch (RuntimeException ledgerError) {
                ex.addSuppressed(ledgerError);
            }
            throw ex;
        }
    }
}
```

### Giới hạn và điều kiện của đoạn mã

1. **Không có distributed transaction** bao trùm hai repository và Vector Store; một phần có thể thành công trước khi phần khác thất bại.
2. `ConversationScope.conversationId` phải là key nội bộ phân tách tenant/user thực sự. Nếu backend dùng key không unique toàn cục, phải dùng namespace/key đầy đủ theo thiết kế.
3. `DeletionAuthorizer`, `WriteFence`, `DeletionVerifier`, `TranscriptStore` và ledger **không được để implementation rỗng**: nếu chúng không bảo đảm được hợp đồng, phải fail closed.
4. `VectorDocumentCatalog` phải lưu mọi ID của memory chunks, embedding versions và index liên quan. Nếu catalog thiếu, xóa theo danh sách ID sẽ không đầy đủ.
5. `markActiveVerified` chỉ phản ánh **các active stores đã có verifier tương ứng**; code chưa bao gồm cache, summary, queue, analytics và provider. Muốn dùng status này, phải mở rộng danh sách nguồn cho đúng sơ đồ hệ thống.
6. Không trả `CLOSED` ngay sau method; backup và retention có vòng đời riêng.
7. Việc xóa mapping cần cân nhắc: có thể cần giữ metadata tối thiểu (tombstone) cho retry và để ngăn dữ liệu tái tạo.

**Không chép nguyên đoạn coordinator vào production rồi cho rằng đã tuân thủ mọi yêu cầu xóa.** Nó minh họa cấu trúc, không thay cho quản lý quyền, migration, backup runbook và integration test.

## 15. Vì sao cần bảng ánh xạ nguồn → dữ liệu dẫn xuất?

Khi một user xóa `messageId=msg-42`, ứng dụng phải biết mọi bản sao liên quan:

```text
msg-42
  -> transcript event evt-9
  -> summary sum-13
  -> vector documents mem-1, mem-2, mem-3
  -> vector index embedding-v1
  -> vector index embedding-v2
  -> cache keys cache-A, cache-B
  -> analytics event ref ...
```

Nếu chỉ tìm các vector gần câu gốc bằng similarity search, có thể bỏ sót:

- Summary diễn đạt lại khác hẳn câu gốc.
- Một embedding version cũ.
- Memory được tạo từ hai message và không còn text nguyên văn.
- Mẩu đã chuyển sang tenant namespace khác theo workflow chia sẻ hợp lệ.
- Một document chưa được indexing hoặc đã bị gắn sai metadata.

### Quản lý lineage

Dữ liệu dẫn xuất nên mang metadata cho phép xác định **nguồn, phạm vi sở hữu và phiên bản**:

```text
sourceType
sourceId / sourceMessageIds
tenantId
ownerUserId
conversationId
derivationKind
embeddingVersion
createdAt
expiresAt
deletionStatus
```

Không phải mọi metadata đều nên đưa thẳng vào Vector Store; một **data lineage catalog** riêng có thể an toàn và phù hợp hơn. Catalog phải có ACL, retention và cơ chế xóa của chính nó.

## 16. Xóa data chia sẻ: không xóa bừa dữ liệu của người khác

Một trường hợp khó: conversation A của user X tạo summary S, sau đó S trở thành tài liệu dùng chung của một workspace với quyền hợp lệ.

Khi user X yêu cầu xóa hội thoại, có hai vấn đề:

1. Dữ liệu S có chứa thông tin cá nhân của X và thuộc phạm vi cần xóa hay không?
2. S có nghĩa vụ giữ lại, quyền sở hữu chung hay dữ kiện doanh nghiệp không thể tùy tiện phá hủy không?

Không có câu trả lời kỹ thuật đơn giản kiểu “xóa tất cả document có `sourceUserId=X`” cho mọi trường hợp. Cần **chính sách phân loại dữ liệu, pháp lý và quyền sở hữu** được áp dụng trước; đôi khi cần redact nội dung, tách dữ kiện không cá nhân hoặc xử lý ngoại lệ một cách có kiểm soát.

**Nguyên tắc an toàn:** không xóa dữ liệu trái quyền của tenant khác và cũng không giữ thông tin cá nhân trái chính sách chỉ vì nó được copy vào tài liệu chia sẻ.

## 17. Bản sao lưu gồm những loại gì?

“Backup” không chỉ là một file nén database. Hãy kiểm kê:

| Loại | Có thể chứa gì? | Câu hỏi xóa |
| --- | --- | --- |
| Full snapshot database | Row memory/transcript cũ tại mốc snapshot | Được giữ bao lâu, có immutable không? |
| Incremental/differential backup | Thay đổi kể từ snapshot gốc | Cần những bản nào để restore? |
| Write-ahead log / binlog | INSERT/UPDATE/DELETE trước và sau thay đổi | Retention và backup WAL ra sao? |
| Read replica | Dữ liệu được sao chép gần real time | Lag và trạng thái delete replication? |
| Vector index snapshot | Embedding, text, metadata và graph/index | Mọi collection/version có nằm trong snapshot? |
| Object storage versioning | Nhiều version của file/summary | Delete marker có che, không xóa version cũ? |
| Offline/off-site backup | Bản sao ngoài hệ chính | Ai sở hữu, access và retention thế nào? |
| Immutable/WORM backup | Snapshot không thể sửa trong hạn bảo vệ | Có thể hết hạn theo lịch nhưng không scrub từng record ngay |
| Disaster recovery image | Ảnh môi trường/volume đã sao | Khôi phục có vô tình đưa memory cũ lên không? |
| Temporary export | CSV/JSON hoặc data dump cho hỗ trợ | Có được coi là backup và được theo dõi không? |

### Backup scope phải được xác định bằng dữ liệu thực

Ví dụ một snapshot của PostgreSQL có thể chứa ChatMemory repository và transcript, nhưng **không chứa** vector database ở cluster khác. Một job backup MinIO/S3 có thể chỉ sao file upload, không sao deletion ledger. Đừng dùng nhãn “full backup” để ngầm giả định đã sao mọi kho của cả ứng dụng.

## 18. Vì sao immutable backup tạo bài toán đặc biệt?

Bản sao lưu immutable có mục tiêu chống ransomware hoặc sửa/xóa ngoài ý muốn. Một số nền tảng không cho xóa riêng một record hoặc hủy snapshot trước khi hết thời hạn khóa.

Điều đó tạo hai mục tiêu đồng thời:

- **Privacy deletion:** không còn phục vụ và xử lý dữ liệu đã yêu cầu xóa khi không có lý do giữ hợp lệ.
- **Recovery integrity:** giữ bản backup không thể bị thay đổi tùy tiện trong thời hạn đã quy định.

Giải pháp kỹ thuật/vận hành thường là **xóa khỏi active stores sớm**, hạn chế truy cập backup, thiết lập thời hạn sao lưu tối thiểu phù hợp mục đích và **bảo đảm mọi restore đều áp lại deletion** trước khi mở quyền truy cập.

Không hứa “đã xóa vĩnh viễn khỏi toàn bộ backup ngay lập tức” nếu nền tảng không hỗ trợ điều đó. Cần có chính sách, giải trình và cách kiểm chứng với bộ phận pháp lý/bảo mật.

### Backup không phải một kho tra cứu thường nhật

Giữ backup theo chính sách hợp lệ không có nghĩa được dùng nó làm nguồn để trả lời chatbot hoặc đào tạo lại model sau khi dữ liệu đã xóa khỏi active stores. Backup cần hạn chế quyền truy cập và mục đích sử dụng, không được dùng để lách deletion fence.

## 19. Khôi phục backup mà không “hồi sinh” dữ liệu đã xóa

Một quy trình restore an toàn:

```mermaid
flowchart TD
    B[Chọn backup hợp lệ] --> Q[Restore trong vùng cô lập]
    Q --> N[Chặn traffic và ingestion]
    N --> D[Đọc deletion ledger và tombstones]
    D --> R[Replay deletion requests sau mốc backup]
    R --> V[Kiểm tra ChatMemory / transcript / vectors / caches]
    V --> G{Đã đủ điều kiện bảo mật?}
    G -->|Chưa| X[Tiếp tục khắc phục, không đưa lên phục vụ]
    G -->|Đã| U[Rebuild index / reconnect services]
    U --> A[Cho phép traffic trở lại]
```

### Ví dụ thời gian

```text
Ngày 01: Snapshot S1 chứa conversation C.
Ngày 03: User xóa C; active stores xác nhận đã xóa.
Ngày 05: Hệ thống bị hỏng và phục hồi từ S1.

Nếu mở dịch vụ ngay:
  C được phục hồi từ snapshot -> VI PHẠM mục tiêu xóa.

Nếu restore vào vùng cô lập:
  Apply tombstone của C -> xóa C trong restored stores
  Verify -> mới cho phép người dùng truy cập.
```

### Deletion ledger phải tồn tại qua thảm họa

Nếu bạn đặt deletion ledger **chỉ trong chính DB được restore từ snapshot cũ**, ledger có thể bị quay ngược về trước ngày xóa. Cần một **kho thông tin xóa độc lập/được bảo vệ theo chính sách phù hợp** để replay các yêu cầu sau mốc backup. Đồng thời bản thân ledger phải lưu **metadata tối thiểu**, không chứa lại toàn bộ thông tin đã yêu cầu xóa.

## 20. Crypto-shredding: khi nào hữu ích và giới hạn gì?

**Cryptographic erasure** dựa vào mã hóa dữ liệu bằng một khóa có phạm vi xác định và tiêu hủy mọi bản có khả năng giải mã của khóa đó.

```text
Conversation C -> DEK_C
Data ciphertext_C stored in primary + backups
Delete request -> destroy DEK_C and all recoverable copies
=> ciphertext_C không thể giải mã bằng khóa đó
```

DEK là *data encryption key*. Thiết kế có thể dùng khóa riêng theo user/conversation hoặc envelope encryption với key hierarchy.

### Điều kiện bắt buộc

- Key thực sự **riêng cho phạm vi muốn xóa**; nếu nhiều tenant dùng cùng key, không thể hủy key đó để xóa một tenant mà không ảnh hưởng người khác.
- Không còn bản khóa trong KMS backups, HSM replicas, cache hoặc bản export có quyền giải mã.
- Dữ liệu không còn bản plaintext ở index, log, cache, snapshot hoặc nhà cung cấp khác.
- Hệ thống phải chứng minh việc hủy khóa theo chính sách và giới hạn của nền tảng.
- Phải xem xét nghĩa vụ giữ bằng chứng/khóa với backup/DR và mọi ngoại lệ được phép.

**Không phải cứ database được mã hóa at rest là xóa được từng user bằng hủy khóa.** Nếu dùng một khóa chung cho toàn database, hủy khóa sẽ ảnh hưởng tất cả dữ liệu; giữ khóa thì bản backup vẫn có thể giải mã nội dung user.

Crypto-shredding là một **biện pháp bổ sung có điều kiện**, không thay thế việc xóa các bản plaintext và kiểm soát provider.

## 21. Trạng thái xóa và thiết kế UI/API

Một API nên phản ánh tiến độ:

```json
{
  "requestId": "delete-req-001",
  "scope": "conversation",
  "status": "ACTIVE_STORES_VERIFIED",
  "activeAccess": "DISABLED",
  "backups": "RETENTION_PENDING",
  "message": "Dữ liệu đã bị chặn truy cập trên các kho hoạt động thuộc phạm vi; bản sao lưu còn tuân theo chu kỳ lưu giữ."
}
```

Đây là **định dạng minh họa do ứng dụng tự thiết kế**, không phải response chuẩn Spring AI.

### Những status không nên dùng mơ hồ

- `SUCCESS` khi mới nhận yêu cầu, chưa chạy deletion.
- `FULLY_ERASED` khi vẫn có bản snapshot còn trong thời hạn.
- `FAILED` khi một vài active stores đã xóa nhưng một backend chậm chưa xác nhận — cần status partial/retry để tránh hiểu sai.
- `NOT_FOUND` cho ID không được phép xem, nếu làm lộ sự tồn tại conversation của người khác.

Một số hệ thống nên trả `202 Accepted` với request ID cho deletion bất đồng bộ và có endpoint xem trạng thái; đó là lựa chọn API, không phải mặc định của ChatClient.

## 22. Quy trình xóa phải idempotent và có thể tiếp tục

Một deletion job có thể bị hủy ở bất kỳ điểm nào:

```text
Step 1: fence OK
Step 2: ChatMemory.clear OK
Step 3: VectorStore.delete TIMEOUT
Step 4: transcript delete chưa chạy
```

Khi retry:

1. Không bỏ fence.
2. Đọc ledger và scope đã phê duyệt.
3. Kiểm tra lại document IDs đã xác nhận trước đó.
4. Gọi delete theo ID nếu backend hỗ trợ idempotent delete; document đã mất không phải lỗi nghiệp vụ mới.
5. Tiếp tục các nguồn còn thiếu; lỗi phải được ghi nhận và không đổi status thành verified.
6. Sau khi verifier độc lập xác nhận, mới cập nhật active scope.
7. Duy trì tombstone đủ lâu để chống replay.

**Thao tác xóa có thể được thiết kế “at least once, idempotent effect”.** Không cần hứa mọi lời gọi tới từng backend được thực hiện đúng một lần — khi mạng mất ACK, số lần thực hiện có thể không biết chắc.

### Rủi ro khi liệt kê ID trước rồi xóa

Nếu một worker ghi vector mới sau khi catalog đã được đọc, danh sách ID ban đầu sẽ thiếu document mới. Vì vậy **fence/serialization phải có hiệu lực trước snapshot phạm vi xóa**, và verifier cần phát hiện record phát sinh muộn.

## 23. Legal hold, ngoại lệ và giới hạn cam kết

Có trường hợp hệ thống phải giữ một số dữ liệu theo nghĩa vụ hợp lệ dù có yêu cầu xóa. Nhưng không nên áp dụng “legal hold” rộng hoặc vô thời hạn chỉ để tránh thực hiện deletion.

Một policy vận hành nên quy định:

- Ai được tạo/duyệt ngoại lệ và dựa trên cơ sở gì?
- Phạm vi dữ liệu và thời hạn giữ lại chính xác là gì?
- Dữ liệu giữ lại có bị **cách ly khỏi ChatClient/Vector Store retrieval** không?
- Ai có quyền truy cập, với audit và kiểm tra định kỳ?
- Khi ngoại lệ kết thúc, deletion workflow tiếp tục ra sao?
- UI phản ánh điều gì mà không tiết lộ dữ liệu nhạy cảm?

Các yêu cầu pháp lý khác nhau theo quốc gia, loại dữ liệu, ngành và hoàn cảnh. Phần này là **hướng dẫn kiến trúc/kiểm soát kỹ thuật, không phải tư vấn pháp lý**. Thời hạn/ngoại lệ cần được đơn vị có thẩm quyền của tổ chức xác nhận.

## 24. Model và embedding providers nằm ngoài database của ứng dụng

Khi gọi ChatModel hoặc EmbeddingModel qua API bên ngoài, ứng dụng có thể truyền:

- Nội dung user/assistant trong prompt.
- Message lịch sử hoặc summary.
- Dữ liệu RAG được thêm vào system/user context.
- Text gửi đi để tạo embedding.
- Tool results, file hoặc media theo tính năng sử dụng.

Xóa bản ghi trong database ứng dụng **không chứng minh** dữ liệu đã bị xóa khỏi mọi hệ thống của provider.

### Những mục phải kiểm tra trong hợp đồng provider

1. Dữ liệu có được giữ để xử lý sự cố/abuse monitoring không, trong thời hạn nào?
2. Có tùy chọn retention, data residency hoặc không dùng dữ liệu huấn luyện không?
3. Có API/process xóa dữ liệu liên quan đến request nào không?
4. Provider sử dụng subprocessor và hệ thống backup ra sao?
5. Bản ghi usage/telemetry có chứa nội dung prompt không?
6. Có phân biệt nội dung chatbot với embedding request không?
7. Hệ thống có thể tránh gửi dữ liệu quá nhạy cảm bằng masking hoặc model nội bộ không?

Không tự khẳng định chính sách của một nhà cung cấp cụ thể khi chưa kiểm tra tài liệu/hợp đồng hiện hành. **Lập data flow map từ đầu** giúp biết liệu một yêu cầu xóa cần workflow với provider hay không.

## 25. Quản lý cache, queue và log: những bản sao dễ bị bỏ quên

### Cache

Một cache key có thể chứa prompt/response/memory:

```text
cache-key:
  tenantId + conversationId + normalizedPrompt + modelVersion

cache-value:
  response text + retrieved memory IDs
```

Nếu conversation bị xóa nhưng cache còn response cũ, request sau có thể lấy dữ liệu cũ mà không truy cập ChatMemory. Cần invalidate theo scope, không chỉ theo exact prompt key. Với cache phân tán, quan sát replication và TTL.

### Queue / outbox / DLQ

Một event `MemoryCreated` có thể đang nằm trong queue khi request xóa đến. Consumer phải đọc deletion fence trước khi ingest; nếu cần, đánh dấu event obsolete. Nếu event chứa plaintext, chính queue, DLQ và audit trail cũng có retention policy riêng.

### Logs / tracing

Tránh `log.info("prompt={}", prompt)` hoặc lưu `ChatClientRequest.toString()` trong log production mà không kiểm soát. Những bản ghi đã tạo cần được quản lý retention, quyền, redaction và quá trình xóa phù hợp với loại dữ liệu.

**Không thể giải quyết mọi bản sao chỉ bằng cách cắt log level hôm nay**: logs lịch sử, APM exports và file support có thể vẫn còn.

## 26. Thiết kế hai tầng kiểm chứng deletion

### Tầng 1: kiểm chứng hành vi API và active stores

- `ChatMemory.get(id)` trả rỗng sau `clear` nếu repository thành công và không có request ghi mới.
- Canonical transcript không trả message theo scope đã xóa.
- Vector Store không còn document IDs liên quan trong các collection/version cần kiểm tra.
- Summary/cache không còn phục vụ dữ liệu đó.
- Queue/worker không tái ingest từ event cũ.
- Search/analytics indexes không còn expose dữ liệu.
- Endpoint user A không thể đọc hoặc xóa dữ liệu user B.

### Tầng 2: kiểm chứng persistence và restore

- Backup inventory chỉ rõ snapshot nào có thể chứa dữ liệu.
- Backup retention lifecycle được cấu hình và giám sát.
- Restore test đưa môi trường vào **quarantine** và replay deletion ledger.
- Sau restore, verifier xác nhận không còn trả dữ liệu đã xóa.
- Bản sao out-of-region/offline và object versions cũng được kiểm kê.
- Có bằng chứng về mốc backup hết hạn hoặc ngoại lệ được phê duyệt.

**Không kiểm chứng chỉ bằng một truy vấn similarity search** vì ANN có thể bỏ sót. Với một backend cung cấp query theo ID/count, nên dùng API trực tiếp để xác nhận không còn record thuộc phạm vi; với dữ liệu tạo từ nguồn khác, dùng lineage catalog để kiểm tra coverage.

## 27. Testing: không dùng dữ liệu thật để thử tính năng xóa

Một ma trận test gợi ý:

| Test | Thiết lập | Kết quả cần chứng minh |
| --- | --- | --- |
| T1 | Memory của hai conversation cùng tenant | Chỉ conversation mục tiêu bị clear |
| T2 | Cùng conversation ID thô ở hai tenant giả định | Khóa nội bộ/namespace tách, không cross-delete |
| T3 | Một memory có 3 vector document | Cả ba ID bị xóa đúng |
| T4 | Embedding-v1 và embedding-v2 song song | Xóa ở mọi version có nguồn từ conversation |
| T5 | Summary từ hai message | Xóa/điều chỉnh summary theo lineage |
| T6 | Cache đã chứa câu trả lời | Cache không phát lại dữ liệu sau deletion |
| T7 | Worker embedding chạy trước xóa, ghi sau | Fence chặn resurrection |
| T8 | Delete Vector Store timeout | Ledger giữ retryable failure, không báo complete |
| T9 | Delete đã thành công nhưng ACK mất | Retry idempotent, không ảnh hưởng dữ liệu khác |
| T10 | Client gửi lại request ID | Không tạo workflow xóa xung đột |
| T11 | User khác cố xóa ID không thuộc quyền | Từ chối trước khi động tới store |
| T12 | Xóa khi stream đang chạy | Luồng ghi mới bị ngăn/điều phối theo policy |
| T13 | Tool tạo bản sao file ngoài memory | Mapping và workflow xử lý nơi đó |
| T14 | Restore từ snapshot trước lúc xóa | Replay tombstone trước khi phục vụ |
| T15 | Immutable backup chưa hết hạn | API nói rõ còn backup retention pending |
| T16 | Backup hết vòng đời | Quan sát snapshot deletion và bằng chứng |
| T17 | Legal hold được phê duyệt | Dữ liệu được cách ly, workflow không tuyên bố xóa hoàn toàn |
| T18 | Provider đã nhận prompt | Xác nhận phạm vi cam kết của provider, không đoán |
| T19 | In-memory cache/node restart | Không tái phục hồi memory đã xóa từ nguồn khác |
| T20 | User yêu cầu xóa account | Mọi conversation, files, embeddings và derived stores thuộc scope |

### Test controller + service

Kiểm tra rằng deletion endpoint **không nhận arbitrary tenantId từ client**, chỉ nhận scope do server resolve sau xác thực. Quan sát bằng spy/mock rằng nếu `authorizer.requirePermission` ném exception, các lệnh `chatMemory.clear` và `vectorStore.delete` **không chạy**.

### Test backend thật

Dùng database/vector backend test với các fixture vô hại. Không suy ra khả năng xóa vật lý/replica chỉ từ mock. Đối với backup, thử restore trong môi trường cô lập không có kết nối dữ liệu production.

## 28. Quan sát và SLO về xóa dữ liệu

Có thể thu thập metrics:

```text
deletion.requests.total
deletion.active.success
deletion.active.failure
deletion.active.duration
deletion.vector.pending
deletion.queue.replay.blocked
deletion.backup.pending.count
deletion.restore.replay.success
deletion.verification.failed
deletion.outstanding.age
```

Các tên trên chỉ là **ví dụ ứng dụng tự đặt**.

Một SLA/SLO thực tế cần định nghĩa rõ:

- Thời gian tối đa vô hiệu hóa quyền truy cập sau yêu cầu.
- Thời gian mục tiêu hoàn thành active deletion.
- Thời hạn hết retention cho backup theo chính sách.
- Cách theo dõi các yêu cầu quá hạn hoặc một kho không phản hồi.
- Ai duyệt trường hợp ngoại lệ và cách thông báo.
- Bằng chứng nào dùng để xác nhận từng mốc.

Không hiển thị dữ liệu người dùng hoặc ID có thể bị khai thác trong dashboard công khai. Có thể dùng request ID đã mask/opaque ID và metadata tối thiểu.

## 29. Chi phí và độ phức tạp của deletion

Xóa dữ liệu cũng có chi phí:

| Hạng mục | Đánh đổi |
| --- | --- |
| Lưu lineage IDs | Thêm metadata và catalog, đổi lại có thể xóa chính xác |
| Chia vector collection theo tenant | Cách ly tốt hơn nhưng có thể tăng số index |
| Xóa theo ID | Chính xác khi catalog đầy đủ |
| Xóa bằng filter | Linh hoạt nhưng phụ thuộc backend/index metadata |
| Compaction / rebuild index | Có thể tốn CPU/I/O, không luôn diễn ra ngay |
| Backup retention ngắn | Giảm thời gian dữ liệu nằm trong snapshot, có thể ảnh hưởng RPO/RTO |
| Backup immutable | Chống phá hoại tốt, khó scrub record trong thời hạn |
| Per-scope encryption keys | Hỗ trợ crypto-erasure có điều kiện, vận hành KMS phức tạp |
| Restore quarantine | Tăng thời gian phục hồi nhưng tránh hồi sinh dữ liệu |
| Audit ledger | Tăng vận hành nhưng có bằng chứng và retry/reconcile |

**Tối ưu chi phí không có nghĩa bỏ deletion.** Cần đưa các cơ chế xóa/recovery vào thiết kế ngay khi triển khai memory, thay vì đợi đến khi có yêu cầu từ người dùng mới tìm cách truy ngược các bản sao.

## 30. Trường hợp mẫu: xóa hội thoại đã có semantic memory và backup

Giả sử:

```text
User U có conversation C.
ChatMemoryRepository: 12 messages của C.
TranscriptStore: 30 lượt đầy đủ.
VectorStore:
  index-v1: 5 documents nguồn từ C.
  index-v2: 8 documents nguồn từ C.
SummaryStore: 2 summaries của C.
Cache: 3 keys.
Backups: S1, S2 chứa dữ liệu trước deletion.
```

### Quy trình

**Giai đoạn A — tiếp nhận**

1. User U xác thực và được cho phép xóa C.
2. Ledger ghi request D và phạm vi nguồn dữ liệu.
3. Fence chặn ghi mới cho C, kể cả worker semantic memory.

**Giai đoạn B — active deletion**

4. Tra lineage để lấy ID của cả index-v1 và index-v2.
5. `chatMemory.clear(C)`.
6. Xóa transcript và summaries theo quy tắc đã được phê duyệt.
7. `vectorStore.delete(ids)` tại từng backend/index liên quan.
8. Invalidate ba cache keys, ngừng replay queue/outbox cũ.
9. Verifier xác nhận không còn dữ liệu phục vụ theo C.

**Giai đoạn C — backup và khôi phục**

10. Ledger ghi `ACTIVE_STORES_VERIFIED` và `BACKUP_RETENTION_PENDING` nếu S1/S2 còn.
11. Backup S1/S2 được bảo vệ, không dùng vào hoạt động thông thường.
12. Nếu cần restore từ S1/S2, phục hồi vào vùng cô lập, replay D rồi verify.
13. Khi S1/S2 hết hạn theo chính sách và mọi ngoại lệ được xử lý, cập nhật trạng thái backup tương ứng.

**Kết quả nên thông báo:** “Dữ liệu thuộc phạm vi C đã được xóa/ngừng phục vụ trên các kho hoạt động đã kiểm chứng; bản backup thuộc chính sách giữ riêng và sẽ không được khôi phục để phục vụ nếu chưa áp lại deletion.” Không cam kết những điều chưa xác nhận về provider hoặc bản sao ngoài quyền kiểm soát.

## 31. Bài thực hành: xây chức năng xóa có kiểm chứng

### Bước 1 — định nghĩa chính sách

Viết một bảng thời hạn retention cho: working memory, transcript, semantic memory, summary, error logs và backup. Với mỗi loại, ghi rõ mốc bắt đầu, quyền truy cập và điều kiện xóa. **Không tự sao chép con số minh họa thành thời hạn áp dụng pháp lý.**

### Bước 2 — lập sơ đồ data lineage

Tạo conversation test có bốn message, một summary và ba vector documents. Gắn `sourceMessageId`, `conversationId`, `tenantId`, `embeddingVersion`, rồi lập catalog ánh xạ.

### Bước 3 — gọi ChatMemory.clear

Chạy `chatMemory.clear(testConversationId)` và kiểm tra `get` trả rỗng. Kiểm tra Vector Store vẫn có document để thấy giới hạn của clear.

### Bước 4 — xóa Vector Store

Dùng `vectorStore.delete(ids)` với ba ID đã ghi. Xác minh bằng API theo ID/backend test; không chỉ dùng semantic similarity result rỗng.

### Bước 5 — thử quyền

Một user test khác thử xóa conversation của owner ban đầu. Kỳ vọng authorizer chặn và **không có bất kỳ write/delete backend nào**.

### Bước 6 — giả lập worker tái ingest

Giữ một event chờ tạo embedding, gọi delete/fence trước, rồi cho consumer chạy. Kỳ vọng consumer không tạo lại document.

### Bước 7 — thử lỗi giữa workflow

Cho xóa vector bị timeout sau khi ChatMemory đã clear. Đảm bảo ledger ghi partial failure, retry không xóa dữ liệu thuộc tenant khác và không báo đã xóa hoàn toàn.

### Bước 8 — backup và restore rehearsal

Tạo snapshot của **dữ liệu test**, sau đó xóa và xác minh active stores. Restore snapshot vào môi trường cô lập; replay tombstone rồi mới cho truy cập. Kiểm tra data bị xóa không còn phục vụ sau restore.

### Bước 9 — kiểm tra cache/log

Tạo một cached response từ conversation test; sau delete, cache miss hoặc trả trạng thái đã xóa. Xem logs test để chắc chắn full prompt không bị ghi vô ý.

### Bước 10 — viết báo cáo bằng chứng

Ghi request ID, scope, thời điểm, active stores đã xác minh, backup còn trong retention, exception và kết quả restore test. Không đính kèm toàn bộ nội dung cần xóa vào báo cáo.

## 32. Câu hỏi tự đánh giá

1. `ChatMemory.clear(conversationId)` xóa những gì và không tự xóa những gì?
2. Vì sao `maxMessages` không phải retention theo thời gian?
3. Sự khác nhau giữa window eviction, logical deletion và physical deletion là gì?
4. Vì sao một kết quả `similaritySearch` rỗng không chứng minh mọi vector đã xóa?
5. Lợi ích của `VectorStore.delete(List<String>)` khi có document lineage là gì?
6. Vì sao metadata `conversationId` cần đi cùng tenant/user scope trong môi trường nhiều người dùng?
7. Nếu summary được sinh từ nhiều message, cần theo dõi nguồn như thế nào để xóa đúng?
8. “Xóa hội thoại” và “xóa mọi dữ liệu của tài khoản” khác nhau ra sao?
9. Vì sao quyền xóa cần được kiểm tra trước repository hoặc Vector Store?
10. Tại sao cần một deletion fence trước khi xóa các active stores?
11. Race giữa worker check tombstone và ghi vector có thể xảy ra như thế nào?
12. Deletion ledger cần giữ những trạng thái nào để phân biệt active deletion và backup expiry?
13. Vì sao immutable backup có thể không hỗ trợ xóa riêng một record?
14. Khi khôi phục từ snapshot trước ngày xóa, phải làm gì trước khi mở lại truy cập?
15. Nếu deletion ledger nằm trong chính snapshot cũ, có thể xảy ra vấn đề gì?
16. Crypto-shredding có thể xóa riêng dữ liệu user khi dùng một khóa mã hóa chung của cả database không?
17. Có thể hủy khóa DEK để “xóa” dữ liệu khi vẫn còn plaintext trong logs không?
18. Redis TTL tự xóa những kho nào và không xóa những kho nào?
19. Vì sao một queue event có thể làm hồi sinh semantic memory sau khi xóa?
20. Xóa conversation trong Session Memory khác compaction ở điểm nào?
21. Vì sao một DB transaction không bao trùm xóa vector ở backend khác?
22. Khi `vectorStore.delete` timeout, có nên báo tất cả kho đã xóa thành công không?
23. Provider embedding/chat bên ngoài cần được đưa vào data inventory thế nào?
24. Nếu backup còn trong retention, API nên mô tả trạng thái xóa ra sao?
25. Những bằng chứng nào cần thu thập để xác minh xóa active data và ngăn restore hồi sinh dữ liệu?

## 33. Checklist trước khi đưa chức năng xóa vào production

| Câu hỏi | Điều kiện kiểm tra |
| --- | --- |
| Đã lập data inventory đủ chưa? | Có message, transcript, vector, cache, log, queue, backup và provider nếu áp dụng |
| Scope xóa có rõ chưa? | User/tenant/conversation/record và quyền sở hữu |
| Có authorizer chạy trước mọi delete không? | Không cho xóa chéo tenant |
| Có lineage từ nguồn đến dẫn xuất không? | Có map message → summary/vector/index version |
| Có deletion fence bền vững không? | Worker không tái tạo dữ liệu |
| Có idempotency và request ID không? | Retry sau lỗi không làm sai phạm vi |
| Có phân biệt trạng thái active/backup không? | Không báo “fully erased” quá sớm |
| Verifier có kiểm tra bằng ID/backend không? | Không chỉ dựa vào ANN topK |
| Có kiểm tra lỗi một phần không? | Không nuốt exception hoặc đánh dấu complete giả |
| Đã bao phủ embedding-v1/v2 chưa? | Không sót index cũ |
| Đã xử lý queue/DLQ và cache chưa? | Không replay hoặc cache hit dữ liệu cũ |
| Backup inventory và retention có rõ không? | Biết snapshot/region/immutable scope |
| Restore có quarantine + replay tombstone không? | Không phục hồi dữ liệu đã xóa rồi mở dịch vụ |
| Crypto-erasure được hiểu đúng không? | Không khẳng định quá khả năng keys/backup |
| Có quy định legal hold/ngoại lệ không? | Được phê duyệt, tách khỏi hoạt động thông thường |
| Provider policies đã được đối chiếu chưa? | Không hứa xóa ngoài phạm vi kiểm soát |
| Đã test đa tenant và crash/retry chưa? | Không lộ hoặc hồi sinh dữ liệu |
| Logging có tối thiểu không? | Ledger và metrics không lưu thêm PII không cần |
| Có bản runbook cho operator không? | Có người chịu trách nhiệm và bằng chứng |
| API/UX có công bố đúng phạm vi không? | Phân biệt REQUESTED, VERIFIED, BACKUP_PENDING |

## 34. Kết luận

**Bảo mật dữ liệu hội thoại không kết thúc ở `ChatMemory.clear(...)`.** Trong Spring AI, `ChatMemoryRepository` và `MessageWindowChatMemory` quản lý trạng thái memory ngắn hạn; `VectorStore` quản lý những mẩu ký ức ngữ nghĩa; transcript, summary, cache, queue, logs, Session Memory và backup có vòng đời riêng. Một thao tác xóa đúng phải được thiết kế theo **toàn bộ những nơi dữ liệu được lưu và dẫn xuất**, không chỉ theo class mà ChatClient đang gọi.

Để có chính sách lưu giữ và xóa có thể kiểm chứng, hãy kết hợp **data inventory, phân quyền trước khi xóa, lineage, deletion ledger, fence ngăn tái ingest, xóa theo document ID, kiểm tra active stores, retention cho backup và restore có replay tombstone**. Với immutable backup, **không giả định có thể xóa vật lý từng record ngay lập tức**; phải mô tả rõ thời hạn còn lại, bảo vệ backup và không đưa dữ liệu đã xóa trở lại môi trường phục vụ.

Điều đáng tin nhất không phải một nút “Delete” hoạt động trong giao diện, mà là một lời cam kết **đúng phạm vi, đúng điều kiện, có bằng chứng kiểm chứng và vẫn đúng sau khi hệ thống thất bại hoặc phải khôi phục**.

## Tài liệu chính thức để đối chiếu

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, conversation IDs, Redis TTL và hướng Session Memory.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore.delete(List<String>)`, delete theo filter, metadata grouping và giới hạn backend.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only session event log, active view và compaction khác xóa source.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Message/VectorStore Memory Advisors và việc truyền conversation ID.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes và deprecation memory legacy.
- [NIST SP 800-88 Rev. 2 – Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final): thuật ngữ và phương pháp vệ sinh/xử lý dữ liệu lưu trữ.
- [NIST SP 800-57 Part 1 – Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): nguyên tắc quản lý vòng đời khóa mã hóa.

*Các mốc retention, schema ledger và đoạn mã coordinator trong bài là ví dụ kiến trúc; không cấu thành tư vấn pháp lý hoặc bảo đảm xóa trên mọi hệ thống. Trước production, cần xác minh API Spring AI/backend, chính sách tổ chức, hợp đồng provider và thực hiện integration/restore tests. Content QA học thuật sâu thuộc STEP 6 của quy trình.*
