# Dữ liệu cũ còn tồn tại sau cập nhật, xóa hoặc thu hồi quyền

Trong ứng dụng **SPRING_AI_RAG**, cập nhật hoặc xóa tài liệu ở hệ thống nguồn không tự động bảo đảm mọi bản sao trong RAG cũng được cập nhật hoặc xóa. Nội dung có thể còn trong vector store, keyword index, cache, bản tóm tắt, chunk cha/con, bản sao object storage hoặc lịch sử hội thoại. Một job ingestion cũ cũng có thể hoàn thành muộn và ghi đè dữ liệu mới. Với trường hợp thu hồi quyền, dữ liệu có thể vẫn còn trong index về mặt lưu trữ nhưng tuyệt đối không được tiếp tục xuất hiện trong kết quả truy xuất của người dùng đã mất quyền.

Cần phân biệt ba mục tiêu: **cập nhật nội dung để truy vấn thấy phiên bản mới**, **xóa dữ liệu để không còn được sử dụng hoặc lưu giữ theo chính sách**, và **thu hồi quyền để chặn truy cập ngay khi quyết định có hiệu lực**. Ba mục tiêu này có thời điểm và cơ chế kiểm soát khác nhau. Không nên chờ tác vụ xóa vật lý hoàn tất rồi mới chặn quyền; cũng không nên coi việc cập nhật vector là đã xử lý hết cache và dữ liệu dẫn xuất.

Bài học này hướng dẫn chẩn đoán dữ liệu cũ sau update/delete/revoke trong toàn bộ vòng đời RAG. Nội dung tập trung vào revision, event ordering, tombstone, idempotency, index generation, cache invalidation, ACL revalidation, xóa dữ liệu dẫn xuất, đối soát và kiểm thử hồi quy. Mục tiêu là bảo đảm request chỉ sử dụng đúng phiên bản và đúng phạm vi quyền, đồng thời có bằng chứng để xác nhận dữ liệu đã được cập nhật hoặc xóa theo yêu cầu.

## 1. Phân biệt ba loại sự cố

Trước khi sửa, xác định người dùng đang gặp loại sự cố nào:

| Loại sự cố | Triệu chứng | Điều cần đạt |
|---|---|---|
| Nội dung cũ sau update | Truy vấn vẫn trả đoạn, số liệu hoặc quy định của revision trước | Chỉ dùng revision hiện hành theo policy |
| Nội dung còn sau delete | Tài liệu đã xóa ở nguồn nhưng vẫn xuất hiện trong retrieval hoặc citation | Không còn được truy xuất; xóa các bản sao theo retention policy |
| Nội dung còn sau revoke | User đã mất quyền nhưng vẫn tìm thấy nội dung | Chặn truy cập ngay theo quyền hiện hành; purge snapshot và cache sau đó |

Một tài liệu có thể đồng thời gặp cả ba trường hợp. Ví dụ, một quy trình được thay phiên bản, bản cũ bị retire và một nhóm người dùng bị loại khỏi ACL. Cần xử lý version visibility, deletion lifecycle và authorization riêng.

### 1.1. Phân biệt “không được phục vụ” với “đã xóa vật lý”

Có hai mốc khác nhau:

- **Logical removal:** ứng dụng đánh dấu resource không còn hợp lệ để truy xuất. Filter, manifest hoặc policy ngăn nó đi vào candidate set.
- **Physical purge:** xóa vector, text chunk, cache, bản sao và dữ liệu dẫn xuất theo phạm vi retention.

Logical removal cần có hiệu lực nhanh để tránh trả nội dung sai hoặc ngoài quyền. Physical purge có thể diễn ra qua workflow bất đồng bộ, nhưng phải có trạng thái, thời hạn và bằng chứng hoàn tất.

Với revoke, quyền truy cập phải bị chặn ngay khi policy mới có hiệu lực, kể cả khi vector cũ chưa được xóa. Với delete, tombstone hoặc manifest phải ngăn dữ liệu xuất hiện trong thời gian chờ purge.

## 2. Vẽ bản đồ mọi bản sao dữ liệu RAG

Một tài liệu thường tồn tại ở nhiều nơi hơn file gốc. Trước khi kết luận đã xóa sạch, lập danh sách các bản sao và dẫn xuất mà pipeline tạo ra.

| Thành phần | Dữ liệu có thể còn lại | Hành động cần kiểm tra |
|---|---|---|
| Hệ thống nguồn | File, revision, ACL | Update/delete/revoke tại nguồn |
| Object storage/staging | File tải tạm, bản chuẩn hóa | Xóa hoặc áp retention |
| Extracted text | Text parser/OCR | Xóa hoặc tái tạo từ revision mới |
| Chunk store | Chunk, parent chunk, child chunk | Xóa theo document/revision |
| Vector store | Embedding và metadata | Delete vector IDs hoặc retire generation |
| Keyword/full-text index | Text và term index | Delete/update cùng revision |
| Summary/enrichment | Summary, entity, generated metadata | Rebuild hoặc purge |
| Reranker/cache | Candidate, score, query result | Invalidate theo resource/scope |
| Answer cache | Câu trả lời có chứa nội dung | Invalidate và authorize lại |
| Conversation/session | Lịch sử có trích dẫn hoặc đoạn văn | Áp dụng retention và quyền truy cập |
| Logs/traces | Prompt, chunk text, citation | Redact, retention, restricted audit |
| Backup/archive | Snapshot hoặc bản lưu | Áp dụng lịch retention và legal hold |

Không phải mọi thành phần đều có cùng yêu cầu xóa. Ví dụ, audit record có thể cần giữ metadata về một quyết định truy cập, trong khi raw document text phải được purge. Cần phân loại dữ liệu và xác định retention policy cho từng loại.

## 3. Xác định revision hiện hành và nguồn có thẩm quyền

Một nguyên nhân phổ biến là pipeline không có khái niệm revision rõ ràng. File cùng tên có thể được cập nhật nhiều lần; job ingestion lại chỉ dùng file name làm định danh nên các phiên bản bị trộn.

Mỗi tài liệu nên có các định danh riêng:

- **document_id:** định danh ổn định của tài liệu logic.
- **source_revision:** revision hoặc version do hệ thống nguồn cấp.
- **content_hash:** hash của nội dung chuẩn hóa.
- **acl_revision:** phiên bản quyền truy cập.
- **ingestion_run_id:** lần xử lý nội dung.
- **chunking_version:** phiên bản quy tắc chia chunk.
- **embedding_model_version:** model tạo vector.
- **index_generation:** thế hệ index chứa dữ liệu.

Không dùng timestamp của worker làm nguồn duy nhất để quyết định phiên bản mới nhất. Đồng hồ máy có thể lệch, event có thể đến trễ và job cũ có thể hoàn tất sau job mới. Ưu tiên revision/sequence có thứ tự do nguồn quản lý cung cấp.

### 3.1. Tách revision nội dung và revision quyền

Nội dung và ACL có thể thay đổi độc lập:

- **source_revision** thay đổi khi nội dung tài liệu đổi.
- **acl_revision** thay đổi khi user/group/visibility thay đổi.
- **lifecycle_state** thay đổi khi tài liệu được publish, retire, delete hoặc restore.

Một tài liệu có thể giữ nguyên nội dung nhưng ACL thay đổi. Không cần re-embed nội dung chỉ vì group membership đổi nếu metadata quyền có thể được cập nhật riêng; tuy nhiên, mọi cache và authorization decision liên quan phải được làm mới.

Ngược lại, nội dung đổi nhưng ACL giữ nguyên thì cần cập nhật chunk và embedding theo quy trình index versioning, đồng thời giữ nguyên ranh giới quyền.

### 3.2. Dùng content hash để phát hiện thay đổi

Hash giúp nhận ra nội dung thực sự thay đổi hay chỉ metadata/tên file thay đổi. Tính hash trên representation được chuẩn hóa theo quy tắc đã xác định, không tùy tiện bỏ qua những trường có ý nghĩa như header, bảng hoặc dấu tiếng Việt.

Hash không thay thế source revision. Hai revision có thể có nội dung giống nhau nhưng khác trạng thái pháp lý hoặc thời điểm hiệu lực. Hãy lưu cả revision và hash.

## 4. Kiểm tra đường đi của update event

Khi nguồn cập nhật tài liệu, sự kiện cần đi qua các thành phần:

1. Nguồn ghi revision mới.
2. Event hoặc change feed được phát.
3. Consumer nhận và xác minh event.
4. Ingestion đọc đúng revision.
5. Parser/chunker tạo dữ liệu dẫn xuất.
6. Embedding được tạo.
7. Vector và keyword index được cập nhật.
8. Index generation hoặc manifest được publish.
9. Cache liên quan được invalidate.
10. Retrieval chỉ nhìn thấy revision được phép.

Một bước báo thành công không chứng minh toàn bộ chuỗi đã hoàn tất. Cần correlation ID và trạng thái theo từng stage.

### 4.1. Phát hiện event bị mất hoặc xử lý một phần

Theo dõi event ID và source revision, thời điểm nguồn phát và consumer nhận, consumer offset/sequence, retry count và dead-letter status, số chunk dự kiến và số chunk hoàn tất, số vector/keyword record đã upsert, trạng thái publish của index generation và cache invalidation result.

Nếu event không đến, dùng polling/reconciliation để phát hiện source revision mới hơn revision đang index. Không dựa hoàn toàn vào webhook nếu nguồn không bảo đảm delivery.

### 4.2. Transactional outbox và change data capture

Nếu ứng dụng kiểm soát hệ thống nguồn, transactional outbox có thể ghi thay đổi tài liệu và event trong cùng transaction. Một publisher đọc outbox rồi gửi event tới hàng đợi. Điều này giảm nguy cơ database commit thành công nhưng event không được phát.

Change data capture (CDC) có thể phát hiện thay đổi từ database log. Tuy nhiên, CDC chỉ cung cấp thay đổi dữ liệu; consumer vẫn cần hiểu semantics của update, delete, ACL và thứ tự revision.

Dù dùng outbox, CDC hay webhook, consumer vẫn phải idempotent và xử lý event đến trễ.

## 5. Xử lý event đến sai thứ tự và job cũ hoàn tất muộn

Giả sử nguồn phát revision 12 rồi revision 13. Job xử lý revision 13 hoàn thành trước, nhưng job revision 12 bị chậm và ghi index sau cùng. Nếu consumer chỉ dùng thao tác upsert không có kiểm tra revision, dữ liệu cũ có thể ghi đè dữ liệu mới.

Quy tắc quan trọng: **chỉ revision hợp lệ mới được publish**.

### 5.1. So sánh revision trước khi ghi và publish

Trước khi ghi dữ liệu dẫn xuất hoặc cập nhật manifest, so sánh revision của job với revision hiện hành đã biết. Nếu job cũ hơn, đánh dấu stale và không publish.

Ví dụ logic:

```java
public boolean mayPublish(
        long incomingRevision,
        long currentRevision) {

    return incomingRevision >= currentRevision;
}
```

Trong hệ thống thật, cần xử lý cả trường hợp revision bằng nhau. Cùng revision và cùng content hash có thể là retry idempotent; cùng revision nhưng content hash khác là xung đột cần điều tra. Không cho phép một job khác nội dung ghi đè im lặng.

### 5.2. Fencing token và lease

Nếu nhiều worker có thể xử lý cùng document, có thể dùng lease kèm fencing token tăng dần. Worker chỉ được publish khi token của nó vẫn là token hiện hành. Worker giữ lease cũ dù chạy tiếp sau khi lease hết hạn cũng không thể ghi đè kết quả mới.

Fencing token cần được kiểm tra tại nơi commit/publish, không chỉ ở đầu job. Nếu chỉ kiểm tra trước khi bắt đầu, một worker có thể mất lease giữa lúc xử lý và lúc ghi index.

### 5.3. Retry phải idempotent

Một event có thể được nhận nhiều lần. Retry cùng một revision không được tạo thêm chunk hoặc vector trùng lặp.

Có thể tạo chunk ID ổn định từ document ID, source revision, chunking version và vị trí/content identity. Upsert hoặc delete theo danh sách ID đã biết. Không tạo ID ngẫu nhiên mỗi lần retry nếu không có cơ chế dọn bản sao.

## 6. Dùng tombstone để ngăn dữ liệu cũ xuất hiện

Tombstone là bản ghi trạng thái cho biết một resource hoặc revision đã bị xóa, retire hoặc vô hiệu hóa. Nó giúp hệ thống biết rằng dữ liệu cũ không được phục vụ, kể cả khi thao tác xóa vật lý chưa hoàn tất.

Một tombstone có thể gồm:

| Trường | Mục đích |
|---|---|
| document_id | Resource bị tác động |
| source_revision | Revision bị xóa/retire |
| lifecycle_state | deleted, retired hoặc revoked |
| event_id | Sự kiện nguồn |
| event_sequence | Thứ tự sự kiện |
| effective_at | Thời điểm có hiệu lực |
| reason_code | Lý do theo policy |
| purge_status | pending, processing, completed, failed |
| retention_until | Mốc retention nếu có |

Tombstone không nên chứa raw document text. Nó là metadata điều khiển lifecycle.

### 6.1. Tombstone phải được kiểm tra ở retrieval

Trong thời gian vector cũ còn tồn tại, retrieval phải loại resource đã tombstone. Có thể dùng lifecycle manifest, metadata filter hoặc authorization service để chặn. Cần bảo đảm check này diễn ra trước khi nội dung đi vào reranker, prompt, cache hoặc model.

Nếu tombstone store không khả dụng, hành vi cho dữ liệu nhạy cảm phải fail-closed. Không giả định thiếu tombstone nghĩa là tài liệu vẫn hợp lệ.

### 6.2. Tombstone không được xóa quá sớm

Nếu xóa tombstone ngay sau khi xóa vector ở primary store, một replica trễ hoặc backup restore có thể làm dữ liệu cũ xuất hiện trở lại. Giữ tombstone đủ lâu để vượt qua cửa sổ retry, replication lag và reconciliation; thời gian cụ thể phụ thuộc hệ thống.

## 7. Cập nhật tài liệu an toàn bằng index generation

Thay chunking, parser hoặc embedding model thường tạo ra nhiều dữ liệu dẫn xuất mới. Ghi đè từng chunk đang phục vụ có thể tạo trạng thái hỗn hợp: một số chunk mới, một số chunk cũ.

Một cách an toàn là xây index generation mới:

1. Xác định source revision hiện hành.
2. Tạo generation mới với chunking/embedding version đã chọn.
3. Parse và chunk toàn bộ phạm vi tài liệu.
4. Tạo embedding và ghi vào generation mới.
5. Kiểm tra count, metadata, ACL và retrieval smoke tests.
6. Kiểm tra generation vẫn tương ứng revision hiện hành.
7. Publish manifest hoặc alias trỏ sang generation mới.
8. Ngừng phục vụ generation cũ.
9. Xóa generation cũ theo retention và rollback policy.

### 7.1. Manifest xác định dữ liệu đang phục vụ

Một manifest tài liệu có thể chứa:

```json
{
  "document_id": "policy-hr-001",
  "source_revision": 13,
  "content_hash": "sha256:...",
  "acl_revision": 8,
  "lifecycle_state": "published",
  "active_index_generation": "gen-2026-11-28-02",
  "chunking_version": "chunker-3",
  "embedding_model_version": "embedding-v2",
  "updated_at": "2026-11-28T10:00:00Z"
}
```

Manifest là điểm tham chiếu để retrieval biết generation nào đang active. Nếu manifest vẫn trỏ generation cũ sau khi job mới hoàn thành, nội dung mới chưa được publish. Nếu manifest trỏ generation mới trước khi dữ liệu sẵn sàng, request có thể gặp index thiếu.

Publish nên là thao tác nguyên tử ở tầng manifest/alias nếu backend hỗ trợ. Nếu không, thiết kế trạng thái building, validated, active, retired và chỉ phục vụ generation ở trạng thái active.

### 7.2. Giữ rollback có giới hạn

Giữ generation cũ trong thời gian rollback có thể hữu ích, nhưng generation cũ phải ở trạng thái không phục vụ mặc định. Không để fallback tự động chuyển về index cũ khi index mới lỗi mà không kiểm tra revision và ACL.

Rollback phải là quyết định có kiểm soát, có audit và chỉ được phép khi nội dung cũ còn hợp lệ về policy.

## 8. Xử lý delete ở mọi tầng

Delete cần xác định phạm vi: xóa một revision, retire phiên bản cũ, xóa toàn bộ document logic hay xóa dữ liệu theo yêu cầu của chủ thể. Mỗi trường hợp có tác động khác nhau.

### 8.1. Delete theo document và revision

Một tài liệu có thể có nhiều chunk. Cần lưu mapping từ document ID và source revision tới toàn bộ chunk/vector IDs, parent-child IDs, summary IDs và các bản ghi liên quan.

Không chỉ tìm chunk bằng cách quét text vì có thể bỏ sót chunk rỗng, summary hoặc nội dung đã biến đổi. Mapping cần được tạo và cập nhật trong ingestion.

### 8.2. Xóa vector store và các index khác

Spring AI cung cấp abstraction VectorStore với thao tác xóa theo danh sách document IDs ở interface. Tuy nhiên, adapter cụ thể có thể có semantics khác về filter, namespace, soft delete và consistency. Phải xác minh hành vi của backend đang dùng.

Ví dụ minh họa:

```java
public void deleteIndexedChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

Đây chỉ là phần xóa vector records. Ứng dụng vẫn cần xóa keyword index, summary, cache, extracted text, object copies và các dữ liệu dẫn xuất khác. Nếu adapter không bảo đảm xóa ngay khỏi mọi replica, lifecycle manifest vẫn phải chặn retrieval cho đến khi purge được xác nhận.

### 8.3. Delete theo filter cần thận trọng

Một số backend hỗ trợ delete theo metadata filter, số khác chỉ hỗ trợ ID list hoặc có giới hạn. Nếu dùng filter theo document ID, cần kiểm tra cú pháp, phạm vi namespace và số record bị ảnh hưởng trước khi chạy.

Với thao tác destructive, ưu tiên lấy danh sách IDs từ mapping đã kiểm chứng, lưu audit record, chạy theo batch giới hạn và xác minh số lượng sau delete. Không dùng filter rộng có thể xóa nhầm tenant hoặc tài liệu khác.

### 8.4. Soft delete và hard delete

Soft delete đánh dấu resource không còn được phục vụ. Hard delete xóa bản ghi hoặc payload vật lý. Soft delete giúp xử lý đồng bộ và audit; hard delete đáp ứng purge theo policy.

Nếu dùng soft delete, retrieval phải luôn lọc lifecycle state và tombstone. Nếu dùng hard delete, vẫn cần tombstone hoặc manifest để xử lý replica trễ, event replay và cache cũ.

## 9. Thu hồi quyền phải chặn truy cập trước khi purge

Thu hồi quyền là sự kiện authorization. Không cần đợi embedding hoặc vector bị xóa mới có thể chặn người dùng.

Một quy trình revoke an toàn:

1. Nguồn quyền ghi ACL revision mới.
2. Policy service áp dụng deny hoặc membership mới.
3. Retrieval sử dụng policy hiện hành để chặn request tiếp theo.
4. Cache theo principal/security scope được invalidate.
5. ACL snapshot trong vector/keyword index được cập nhật.
6. Các bản sao hoặc summary có scope rộng hơn được kiểm tra và rebuild/purge.
7. Audit ghi thời điểm policy có hiệu lực và thời điểm đồng bộ index hoàn tất.

Nếu bước 2 chưa có hiệu lực, không nên báo revoke đã hoàn tất. Nếu index snapshot chưa cập nhật nhưng policy service đã deny, dữ liệu vẫn phải bị chặn ở bước revalidation trước khi dùng evidence.

### 9.1. Thu hồi quyền của user, group và tenant

- User rời group: mọi quyền kế thừa từ group phải được tính lại.
- Group bị xóa: không để ACL tham chiếu group cũ tiếp tục được coi là hợp lệ.
- User chuyển tenant: không tái sử dụng cache hoặc context của tenant cũ.
- Tài liệu chuyển owner: kiểm tra cả quyền cũ và quyền mới.
- Tài liệu chuyển classification: các principal có clearance thấp hơn phải bị chặn ngay.

### 9.2. Cache và câu trả lời đã tạo trước revoke

Cache answer có thể chứa nội dung mà user từng được phép xem. Sau revoke, cache key theo user hoặc scope cũ không đủ để cho phép tái sử dụng. Mỗi cache hit cần kiểm tra policy version hoặc authorization state phù hợp.

Lịch sử hội thoại cũng có thể chứa đoạn trích hoặc câu trả lời trước đó. Cần xác định chính sách sản phẩm: lịch sử được giữ như bản ghi đã trao đổi hay phải ẩn/xóa nội dung khi quyền nguồn bị thu hồi. Dù giữ lịch sử, không được dùng lại nội dung đó làm evidence cho retrieval mới nếu quyền hiện hành không cho phép.

## 10. Invalidate cache theo resource và security scope

Cache có thể tồn tại ở nhiều lớp: query embedding, retrieval result, reranker result, context, answer, CDN/API response và local in-memory cache của từng instance.

Khi document update/delete/revoke, cần xác định cache nào phụ thuộc vào document đó. Invalidate chỉ theo query text là không đủ vì cùng một tài liệu có thể xuất hiện trong nhiều query khác nhau.

Cache key hoặc cache tag nên gắn với tenant/security scope, document IDs và revision liên quan nếu biết, ACL/policy revision, corpus/index generation, query và filter đã chuẩn hóa, prompt/model version nếu cache answer.

### 10.1. Cache tag và dependency mapping

Nếu answer cache lưu danh sách evidence IDs, có thể duy trì reverse mapping từ document ID tới cache entries. Khi tài liệu đổi hoặc bị xóa, invalidate các entry phụ thuộc vào document đó.

Nếu không thể lập dependency mapping đầy đủ, dùng versioned namespace hoặc TTL ngắn kết hợp authorization check mỗi lần đọc. TTL chỉ giới hạn thời gian stale; nó không thay thế revoke enforcement tức thời.

### 10.2. Cache invalidation thất bại

Nếu invalidate cache không thành công:

- Ghi trạng thái pending/failed.
- Retry có giới hạn.
- Revalidate authorization trước khi trả cache hit.
- Không dùng cache entry có policy version cũ cho tài liệu nhạy cảm.
- Phát cảnh báo khi vượt purge/revocation SLA.

Không báo “đã xóa xong” chỉ vì event invalidation đã được gửi.

## 11. Xử lý summary, parent-child và dữ liệu dẫn xuất

Một chunk có thể được tóm tắt, trích xuất entity, tạo keyword, sinh câu hỏi hoặc đưa vào một summary cấp tài liệu. Xóa chunk gốc mà không xóa/rebuild các dữ liệu này vẫn có thể giữ lại nội dung.

Lập dependency graph:

```text
source document -> extracted text -> chunks -> embeddings
               -> summaries/entities -> cached answers
```

Khi một node thay đổi, xác định toàn bộ descendant cần rebuild hoặc purge. Dữ liệu dẫn xuất phải giữ provenance: source document IDs, source revisions, ACL scope và generation.

### 11.1. Summary kết hợp nhiều nguồn

Nếu một summary tổng hợp nhiều tài liệu, xóa một nguồn có thể khiến summary không còn hợp lệ. Không chỉ xóa summary khi mọi nguồn bị xóa; cần đánh giá lại nội dung và quyền của các nguồn còn lại.

Quyền của summary phải không rộng hơn quyền được phép của nội dung nó chứa. Khi một nguồn bị revoke, summary có thể cần rebuild từ các nguồn còn được phép hoặc purge hoàn toàn.

### 11.2. Conversation memory và history

Nếu hệ thống lưu hội thoại hoặc memory có chứa đoạn trích tài liệu, chúng là một loại bản sao riêng. Quyền truy cập vào history phải tuân theo chính sách lưu trữ và quyền của người dùng, đồng thời không được tự động coi history là corpus evidence hợp lệ.

Khi có yêu cầu xóa dữ liệu, xác định rõ phạm vi bao gồm history, cache, log, analytics và backup hay không. Không tuyên bố purge toàn bộ nếu một số bản lưu vẫn thuộc retention/legal hold; cần báo đúng trạng thái theo policy.

## 12. Logging, audit và backup

Log có thể chứa raw prompt, chunk text, citation hoặc câu trả lời. Một quy trình purge chỉ xóa vector store có thể vẫn để nội dung trong log.

Phân loại log:

- Operational metrics: số lượng, latency, status, reason code.
- Security audit: principal, action, resource ID, policy version và decision.
- Debug payload: raw text hoặc prompt nếu thực sự cần, có quyền truy cập và retention riêng.
- Provider telemetry: dữ liệu được gửi tới dịch vụ ngoài theo cấu hình và hợp đồng.

Ưu tiên log ID, hash và reason code thay vì raw content. Nếu debug payload được lưu, cần có retention, encryption, access audit và quy trình xóa phù hợp.

Backup và archive thường có lịch retention riêng. Một yêu cầu purge có thể cần đánh dấu tombstone để khi restore backup, dữ liệu đã xóa không được tái kích hoạt. Sau restore, chạy lại tombstone/reconciliation trước khi mở retrieval traffic.

Legal hold hoặc yêu cầu lưu giữ bắt buộc có thể giới hạn việc hard delete. Khi đó phải tách “không được phục vụ trong RAG” khỏi “đã purge khỏi mọi bản lưu”, ghi rõ phạm vi và thời điểm xử lý.

## 13. Đối soát định kỳ giữa source và index

Event-driven update có thể bỏ sót event. Cần một quy trình reconciliation để so sánh trạng thái nguồn với manifest/index.

Đối soát có thể kiểm tra:

- Source revision mới hơn active revision.
- Source document đã xóa nhưng manifest vẫn published.
- ACL revision mới hơn ACL snapshot.
- Chunk IDs thiếu hoặc thừa so với manifest.
- Vector count không khớp chunk count.
- Index generation không đúng manifest.
- Tombstone chưa hoàn tất purge.
- Cache dependency vẫn tham chiếu document đã retire.
- Summary được tạo từ revision cũ.

### 13.1. Không tự động xóa khi chỉ thấy chênh lệch

Reconciliation cần phân loại drift trước khi sửa. Index có nhiều chunk hơn manifest có thể do generation cũ đang giữ để rollback, không nhất thiết là orphan. Cần phân biệt active, retired, building và pending-delete generation.

Các hành động có thể là reindex, update ACL, retire generation, purge orphan, invalidate cache hoặc tạo cảnh báo cần người xử lý. Mọi hành động destructive phải có dry-run/count và audit.

### 13.2. Báo cáo drift và SLA

Theo dõi update propagation lag, ACL revocation latency, delete purge latency, stale revision count, orphan vector/chunk count, cache invalidation backlog, tombstone pending age và reconciliation failure rate.

Đặt SLA theo mức nhạy cảm. Revoke access thường cần thời gian hiệu lực nhanh hơn purge vật lý khỏi backup. Báo cáo phải phân biệt thời điểm chặn truy cập và thời điểm hoàn tất purge.

## 14. Ví dụ workflow lifecycle trong Spring

Có thể biểu diễn trạng thái tài liệu bằng enum do ứng dụng định nghĩa:

```java
public enum DocumentLifecycleState {
    BUILDING,
    ACTIVE,
    RETIRED,
    DELETED,
    REVOKED
}

public record DocumentIndexManifest(
        String documentId,
        long sourceRevision,
        long aclRevision,
        String contentHash,
        String indexGeneration,
        DocumentLifecycleState state) {
}
```

Workflow update nên publish generation mới sau khi kiểm tra revision:

```java
public void publishRevision(
        String documentId,
        long incomingRevision,
        String generation) {

    DocumentIndexManifest current =
            manifestRepository.find(documentId);

    if (current != null
            && incomingRevision <= current.sourceRevision()) {
        throw new StaleRevisionException(documentId);
    }

    generationValidator.validate(documentId, generation);
    manifestRepository.activate(
            documentId, incomingRevision, generation);
}
```

Đây là ví dụ kiến trúc. Trong production, kiểm tra revision và cập nhật manifest phải là thao tác atomic hoặc có optimistic locking/fencing token. Không chỉ đọc current rồi ghi activate trong hai bước không đồng bộ vì hai worker có thể cùng vượt qua kiểm tra.

Ví dụ purge vector IDs bằng Spring AI:

```java
public void purgeChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

Interface và adapter của Spring AI cần được kiểm tra theo phiên bản đang dùng, đặc biệt semantics delete, batch limit, namespace và consistency. Phương thức này không tự xóa cache, keyword index, summary, object storage hay logs.

### 14.1. Chặn stale revision tại retrieval

Trước khi dùng candidate, so sánh metadata của chunk với active manifest:

- document lifecycle state phải là ACTIVE.
- chunk source revision phải bằng revision được phép phục vụ.
- index generation phải nằm trong manifest active.
- ACL revision phải còn hợp lệ hoặc được policy service xác nhận.
- tenant và principal phải được authorize.

Candidate không đạt điều kiện phải bị loại trước reranking và generation. Nếu không thể xác minh manifest hoặc policy với dữ liệu nhạy cảm, fail-closed.

## 15. Kiểm thử các tình huống race và phục hồi

Các lỗi dữ liệu cũ thường xuất hiện trong concurrency và failure recovery hơn là luồng bình thường.

| Tình huống | Kết quả bắt buộc |
|---|---|
| Revision 12 job hoàn tất sau revision 13 | Revision 12 không được publish |
| Event update được nhận hai lần | Không tạo chunk/vector trùng |
| Delete đến trước event update cũ | Tombstone chặn update cũ hồi sinh document |
| ACL revoke trong lúc retrieval chạy | Revalidation ngăn evidence không còn quyền được dùng |
| Cache invalidate thất bại | Cache hit vẫn phải qua policy/version check |
| Replica index chưa xóa | Tombstone/manifest ngăn retrieval |
| Backup restore chứa tài liệu đã xóa | Reapply tombstone trước khi mở traffic |
| Worker mất lease giữa job | Fencing token chặn publish muộn |
| Summary có nguồn bị revoke | Summary được rebuild hoặc purge |
| Một phần batch delete thất bại | Purge state còn pending, có retry và alert |

### 15.1. Kiểm tra sau mỗi thao tác

Sau update:

- Truy vấn thấy nội dung revision mới.
- Nội dung revision cũ không xuất hiện.
- Citation trỏ đúng revision.
- Chunk count và manifest nhất quán.

Sau delete:

- Resource không xuất hiện trong retrieval.
- Vector/keyword IDs đã xóa hoặc bị tombstone.
- Cache và summary liên quan được xử lý.
- Purge job có trạng thái hoàn tất hoặc lý do còn pending.

Sau revoke:

- Principal bị revoke không thể truy xuất hoặc nhận cache hit chứa nội dung.
- Principal còn quyền vẫn truy cập theo policy.
- ACL snapshot và policy version được làm mới.
- Không có nội dung bị lộ qua reranker, prompt, history hoặc logs ngoài phạm vi được phép.

## 16. Diagnostic ladder khi dữ liệu cũ vẫn xuất hiện

Thực hiện theo thứ tự, dùng một document ID và một principal test cụ thể:

1. Xác nhận nguồn hiện tại: revision, lifecycle state và ACL revision.
2. Xác nhận event update/delete/revoke đã được phát và consumer nhận.
3. Kiểm tra event sequence, retry, dead-letter và job cũ đang chạy.
4. Đọc manifest active để biết revision và generation đang phục vụ.
5. Kiểm tra chunk IDs, source revision và ACL revision trong index.
6. Kiểm tra vector store và keyword index theo mapping đã lưu.
7. Kiểm tra tombstone/lifecycle filter.
8. Kiểm tra authorization hiện hành của principal.
9. Kiểm tra retrieval cache, answer cache và cache dependency.
10. Kiểm tra reranker/context và các summary dẫn xuất.
11. Kiểm tra conversation history, log hoặc trace nếu nội dung chỉ xuất hiện ở đó.
12. Kiểm tra replica lag, backup restore hoặc generation cũ đang active.
13. Chạy reconciliation và xác minh trạng thái purge.

Nếu nội dung chỉ xuất hiện khi dùng một user cụ thể, ưu tiên điều tra ACL, principal cache scope và policy version. Nếu mọi user đều thấy revision cũ, kiểm tra manifest, index alias và event ordering.

## 17. Quan sát và cảnh báo

Các metric cần theo dõi:

| Metric | Ý nghĩa |
|---|---|
| source_to_index_lag | Thời gian từ source revision đến active index |
| stale_revision_hits | Candidate có revision cũ bị phát hiện |
| tombstone_block_count | Kết quả bị chặn bởi tombstone |
| acl_revocation_latency | Thời gian từ revoke đến lúc request bị chặn |
| delete_purge_latency | Thời gian từ delete đến purge hoàn tất |
| orphan_chunk_count | Chunk không còn mapping hợp lệ |
| cache_invalidation_backlog | Cache entry đang chờ invalidation |
| out_of_order_event_count | Event cũ đến sau event mới |
| stale_job_publish_rejected | Job cũ bị chặn publish |
| reconciliation_drift_count | Số sai khác source/manifest/index |

Tạo cảnh báo khi revoke latency hoặc stale revision hit vượt ngưỡng, tombstone pending quá lâu, dead-letter tăng hoặc backup restore chưa được reconciliation. Không dùng raw document text hoặc user/group list làm metric label.

Mỗi thao tác lifecycle cần audit event với document ID, revision, event ID, actor/service identity, action, policy version, thời điểm và kết quả. Audit log không nên chứa raw document content.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ cập nhật file nguồn | Vector và cache vẫn giữ nội dung cũ | Theo dõi toàn bộ data lineage |
| Dùng tên file làm version | Các revision bị trộn | Dùng source revision và content hash |
| Cho job cũ upsert sau job mới | Dữ liệu mới bị ghi đè | Revision check và fencing token |
| Xóa vector nhưng giữ keyword index | Hybrid search vẫn trả nội dung cũ | Purge mọi nhánh retrieval |
| Chờ xóa vật lý mới revoke quyền | User tiếp tục đọc dữ liệu đã mất quyền | Deny ngay qua policy hiện hành |
| Chỉ xóa chunk gốc | Summary/cache/history vẫn chứa nội dung | Theo dependency graph |
| Invalidate cache chỉ theo query | Các query khác vẫn giữ kết quả cũ | Dependency mapping hoặc versioned namespace |
| Xóa tombstone quá sớm | Replica/event replay làm dữ liệu sống lại | Giữ tombstone qua cửa sổ recovery |
| Coi write acknowledgement là searchable | Truy vấn thấy dữ liệu cũ hoặc thiếu | Xác minh index visibility |
| Không đối soát định kỳ | Event bị mất tồn tại lâu | Reconciliation và drift alert |
| Restore backup rồi mở traffic ngay | Tài liệu đã xóa xuất hiện lại | Reapply tombstone trước cutover |
| Báo purge hoàn tất khi chỉ gửi event | Không có bằng chứng xóa | Theo dõi từng stage tới trạng thái completed |

## 19. Quy trình xử lý sự cố theo từng bước

1. Xác định loại sự cố: stale update, deleted content hoặc revoked access.
2. Ghi document ID, source revision, ACL revision, tenant và principal test.
3. Kiểm tra nguồn có thẩm quyền và lifecycle state hiện tại.
4. Theo dõi event, sequence, retry và job đang chạy.
5. Kiểm tra manifest, active index generation và chunk mapping.
6. Chặn ngay retrieval theo tombstone, lifecycle hoặc policy hiện hành.
7. Cập nhật/rebuild chunk và embedding hoặc purge IDs tương ứng.
8. Xóa/refresh keyword index, summaries, cache và dữ liệu dẫn xuất.
9. Xử lý history, logs, backup theo retention và legal hold.
10. Chạy reconciliation để tìm orphan, stale revision và bản sao chưa xử lý.
11. Chạy regression test cho update/delete/revoke và race condition.
12. Chỉ xác nhận hoàn tất khi có bằng chứng theo từng phạm vi cần xử lý.

Nếu sự cố ảnh hưởng dữ liệu nhạy cảm, ưu tiên chặn truy cập trước, sau đó hoàn tất purge và điều tra đường rò rỉ. Không để request tiếp tục dùng stale content chỉ vì workflow xóa đang chờ retry.

## 20. Checklist xác nhận dữ liệu đã được xử lý

**Sau cập nhật**

- [ ] Source revision và content hash mới đã được xác nhận.
- [ ] Event mới đã được consumer xử lý.
- [ ] Job cũ không thể publish sau revision mới.
- [ ] Chunk/embedding mới nằm trong active generation.
- [ ] Revision cũ không còn được retrieval phục vụ.
- [ ] Citation và cache phản ánh đúng revision.

**Sau xóa**

- [ ] Tombstone/lifecycle state ngăn truy xuất ngay.
- [ ] Vector IDs và keyword records đã được xử lý.
- [ ] Chunk, summary, parent-child và object copies đã được kiểm tra.
- [ ] Retrieval/answer cache được invalidate hoặc revalidate.
- [ ] History, logs và backup được xử lý theo retention/legal hold.
- [ ] Purge job có trạng thái và bằng chứng hoàn tất.

**Sau thu hồi quyền**

- [ ] Policy hiện hành đã deny principal/group bị revoke.
- [ ] Request mới không thể lấy nội dung qua retrieval hoặc cache.
- [ ] Revalidation diễn ra trước reranker và generation.
- [ ] ACL snapshot và policy revision được đồng bộ.
- [ ] Summary và dữ liệu dẫn xuất không làm rộng quyền.
- [ ] Có audit timestamp cho thời điểm revoke có hiệu lực.

**Đối soát và vận hành**

- [ ] Có manifest, revision và chunk mapping.
- [ ] Event consumer idempotent và chống out-of-order.
- [ ] Tombstone được giữ qua cửa sổ retry/replication/restore.
- [ ] Reconciliation phát hiện drift và orphan records.
- [ ] Có metric cho update lag, revoke latency và purge latency.
- [ ] Regression test bao gồm race, retry, cache và backup restore.

Dữ liệu cũ sau update, delete hoặc revoke thường tồn tại vì một bản sao hoặc job bất đồng bộ chưa được đồng bộ. Hãy xác định revision và quyền hiện hành từ nguồn có thẩm quyền, dùng manifest và tombstone để chặn dữ liệu không hợp lệ, ngăn job cũ publish, rồi xử lý toàn bộ vector, keyword index, cache và dữ liệu dẫn xuất theo dependency graph. Chỉ khi retrieval đã phục vụ đúng revision, revoke đã có hiệu lực và purge được xác minh theo retention policy thì sự cố mới được xem là xử lý xong trong ứng dụng Spring AI RAG.
