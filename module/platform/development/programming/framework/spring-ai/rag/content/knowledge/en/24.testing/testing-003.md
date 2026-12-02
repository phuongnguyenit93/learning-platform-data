# Kiểm thử nạp lại, cập nhật và xóa tài liệu không để đoạn cũ

Trong ứng dụng **SPRING_AI_RAG**, mỗi tài liệu nguồn có thể tạo ra nhiều `Document` hoặc chunk trong vector store. Khi tài liệu được nạp lại, nội dung thay đổi, splitter đổi cấu hình hoặc tài liệu bị xóa, toàn bộ chunk cũ phải được xử lý đúng. Nếu chỉ thêm chunk mới mà không dọn chunk cũ, vector store có thể đồng thời chứa nội dung của nhiều revision; retrieval sẽ trả về bằng chứng đã lỗi thời, mâu thuẫn hoặc không còn được phép sử dụng.

Kiểm thử vòng đời dữ liệu cần chứng minh bốn thuộc tính: nạp lại không tạo bản sao ngoài ý muốn; cập nhật thay thế đúng tập chunk; xóa loại bỏ toàn bộ chunk thuộc tài liệu và phạm vi liên quan; retry sau lỗi không làm index rơi vào trạng thái không xác định. Bài này trình bày cách thiết kế ID và metadata, hiểu semantics `VectorStore` trong Spring AI, xây dựng quy trình cập nhật có version, kiểm tra stale chunks và tổ chức integration test trên vector store thực tế.

## 1. Stale chunk xuất hiện như thế nào?

Giả sử tài liệu `RUNBOOK-API-04` ở revision `v1` có tám chunk:

```text
RUNBOOK-API-04 / v1
├── chunk-0000
├── chunk-0001
├── chunk-0002
├── chunk-0003
├── chunk-0004
├── chunk-0005
├── chunk-0006
└── chunk-0007
```

Sau khi biên tập, revision `v2` ngắn hơn và chỉ còn ba chunk. Nếu pipeline chỉ gọi `vectorStore.add(newChunks)` thì các chunk `v1` có thể vẫn còn trong index. Khi người dùng hỏi về quy trình mới, retrieval có thể trả cả chunk `v2` lẫn chunk `v1`; model có thể trộn quy định cũ và mới thành câu trả lời sai.

Một tình huống khác xảy ra khi nội dung không đổi nhưng cấu hình splitter thay đổi. Ví dụ, chunk size tăng từ 400 lên 800 token, khiến tám chunk cũ được gộp thành bốn chunk mới. Nếu pipeline không xóa hoặc retire chunk theo `chunker_version`, cả hai cấu trúc đều có thể được truy xuất.

```mermaid
flowchart TD
    A[Source revision v1] --> B[Splitter v1]
    B --> C[8 chunks v1 trong vector store]
    D[Source revision v2] --> E[Splitter v2]
    E --> F[3 chunks v2]
    F --> G{Có xử lý chunk cũ?}
    G -->|Không| H[Vector store chứa 8 chunk cũ + 3 chunk mới]
    G -->|Có| I[Chỉ revision đang hoạt động được retrieval]
    H --> J[Retrieval có thể trả bằng chứng stale]
    I --> K[Context chỉ dùng dữ liệu hiện hành]
```

Điểm cần kiểm thử không chỉ là “đã ghi được chunk mới”, mà là “tập chunk có thể truy xuất sau mutation đúng bằng tập chunk được mong đợi”.

## 2. Mô hình định danh tài liệu và chunk

Muốn xóa hoặc thay thế đúng dữ liệu, mỗi chunk phải có ID và metadata cho phép truy ngược về tài liệu nguồn, revision và lần xử lý.

### Metadata khuyến nghị

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `tenant_id` | Tenant sở hữu dữ liệu | `tenant-42` |
| `source_document_id` | ID logic của tài liệu nguồn | `RUNBOOK-API-04` |
| `source_revision_id` | Revision nội dung nguồn | `rev-2026-11-28-03` |
| `ingest_run_id` | ID của job ingest | `ingest-8f12` |
| `chunker_version` | Phiên bản splitter/transform pipeline | `token-500-overlap-50-v2` |
| `embedding_profile` | Model và cấu hình embedding | `embed-model-b-v1` |
| `chunk_index` | Thứ tự chunk trong revision | `0`, `1`, `2` |
| `chunk_count` | Tổng chunk của revision | `3` |
| `content_hash` | Hash nội dung chunk đã chuẩn hóa | `sha256:...` |
| `source_ref` | Đường dẫn/tham chiếu tài liệu gốc | `repo://runbooks/payment-api` |
| `index_state` | Trạng thái vòng đời | `STAGING`, `ACTIVE`, `RETIRED` |
| `indexed_at` | Thời điểm ghi vào index | ISO-8601 timestamp |

Các field nhận diện tenant, revision và trạng thái phải được tạo từ backend/catalog. Không tin metadata tùy ý do người upload hoặc nội dung tài liệu tự khai báo để quyết định phạm vi xóa.

### ID ổn định và có revision

Một dạng ID có thể dùng:

```text
{tenant_id}:{source_document_id}:{source_revision_id}:{chunker_version}:{chunk_index}
```

Ví dụ:

```text
tenant-42:RUNBOOK-API-04:rev-v2:token-500-50:0000
tenant-42:RUNBOOK-API-04:rev-v2:token-500-50:0001
tenant-42:RUNBOOK-API-04:rev-v2:token-500-50:0002
```

ID này phân biệt chunk giữa tenant, tài liệu, revision và cấu hình chia nhỏ. Khi chunk count giảm, tập ID cũ có thể được liệt kê đầy đủ từ manifest để xóa. Khi splitter thay đổi, `chunker_version` mới ngăn chunk mới ghi đè nhầm chunk cũ.

Không dùng riêng `chunk_index` làm ID toàn cục vì nhiều tài liệu đều có chunk số 0. Không dùng một ID chỉ dựa trên `source_document_id` nếu một tài liệu có nhiều revision cần tồn tại song song trong lúc cập nhật.

## 3. Các thao tác ghi/xóa của VectorStore trong Spring AI

ETL pipeline của Spring AI gồm `DocumentReader`, `DocumentTransformer` và `DocumentWriter`. `VectorStore` triển khai `DocumentWriter`, vì vậy có thể nhận danh sách Document sau khi reader và transformer xử lý.

```java
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = tokenTextSplitter.transform(sourceDocuments);
vectorStore.write(chunks);
```

Các thao tác quan trọng của `VectorStore`:

| API | Ý nghĩa | Lưu ý khi kiểm thử |
| --- | --- | --- |
| `add(List<Document>)` | Tạo embedding từ text và thêm Document | Hành vi khi ID đã tồn tại phụ thuộc provider; có backend ném lỗi duplicate |
| `upsert(List<EmbeddedDocument>)` | Ghi vector do ứng dụng cung cấp, thay thế theo ID | Có từ Spring AI 2.1.0; chỉ backend opt-in mới hỗ trợ; mặc định có thể ném `UnsupportedOperationException` |
| `delete(List<String>)` | Xóa theo danh sách Document ID | ID không tồn tại được bỏ qua; phù hợp khi manifest giữ chính xác ID |
| `delete(Filter.Expression)` | Xóa theo metadata filter | Hiệu năng và semantics thực tế phụ thuộc vector store adapter |
| `delete(String)` | Xóa bằng filter expression dạng chuỗi | Là convenience API chuyển chuỗi thành expression |

Không được giả định `add` có semantics upsert. Nếu gọi lại cùng batch với ID cũ, backend có thể từ chối, thay thế hoặc xử lý theo quy tắc riêng. `upsert` của Spring AI 2.1.0 có semantics replace-by-ID nhưng nhận `EmbeddedDocument` đã có embedding và implementation mặc định không hỗ trợ; cần kiểm tra adapter cụ thể trước khi dựa vào nó. [Spring AI VectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)

### Tách quyền đọc và quyền ghi

`VectorStoreRetriever` là interface chỉ cung cấp retrieval, còn `VectorStore` có cả thao tác mutation. Service chỉ cần tìm kiếm nên phụ thuộc vào `VectorStoreRetriever`; service ingest/delete mới nhận `VectorStore`. Điều này giúp giảm nguy cơ một thành phần truy vấn vô tình xóa hoặc sửa index.

## 4. Nạp lại cùng một tài liệu phải idempotent

Một job ingest có thể được chạy lại do người dùng upload trùng, message queue redelivery, timeout hoặc worker khởi động lại sau khi ghi một phần batch. Nếu mỗi lần chạy tạo ID ngẫu nhiên và gọi `add`, index có thể tăng số chunk dù nội dung không đổi.

Một quy trình idempotent cần:

1. Tính checksum cho nội dung nguồn đã chuẩn hóa.
2. Xác định `source_revision_id` từ revision/checksum và version của pipeline.
3. Sinh chunk ID có tính xác định từ document, revision, chunker version và vị trí chunk.
4. Lưu manifest gồm expected chunk IDs, count và content hash.
5. Ghi chunk theo cơ chế upsert được backend hỗ trợ, hoặc xóa chính xác staging revision trước khi chạy lại rồi thêm lại.
6. Xác nhận số lượng và metadata sau khi ghi.
7. Chỉ đánh dấu job thành công sau khi kiểm tra hoàn tất.

Nếu dùng `add(List<Document>)`, không được dựa vào ID lặp để tự thay thế bản ghi. Có thể dùng revision staging riêng; khi retry, xóa tất cả chunk của đúng staging revision rồi ghi lại. Nếu backend hỗ trợ upsert, hãy kiểm thử replace-by-ID và hành vi batch failure trên adapter đó.

### Tạo chunk ID xác định

Ví dụ minh họa cách gắn ID và metadata sau khi splitter tạo chunk:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public List<Document> assignStableIds(
        String tenantId,
        String sourceDocumentId,
        String revisionId,
        String chunkerVersion,
        List<Document> splitChunks) {

    List<Document> result = new ArrayList<>();
    int chunkCount = splitChunks.size();

    for (int index = 0; index < chunkCount; index++) {
        Document chunk = splitChunks.get(index);
        String chunkId = "%s:%s:%s:%s:%05d".formatted(
                tenantId, sourceDocumentId, revisionId, chunkerVersion, index);

        Map<String, Object> metadata = new HashMap<>(chunk.getMetadata());
        metadata.put("tenant_id", tenantId);
        metadata.put("source_document_id", sourceDocumentId);
        metadata.put("source_revision_id", revisionId);
        metadata.put("chunker_version", chunkerVersion);
        metadata.put("chunk_index", index);
        metadata.put("chunk_count", chunkCount);
        metadata.put("index_state", "STAGING");

        result.add(new Document(chunkId, chunk.getText(), metadata));
    }

    return result;
}
```

Đây là helper minh họa; cần bảo toàn metadata nguồn như page, section, source reference và content hash. Nếu chunker thay đổi, tăng `chunkerVersion`. Nếu embedding model hoặc vector dimension thay đổi, tạo embedding profile/index generation riêng thay vì trộn vector space trong cùng index.

## 5. Cập nhật tài liệu khi số chunk thay đổi

Ví dụ revision cũ có chunk ID từ `00000` đến `00007`; revision mới chỉ có `00000` đến `00002`. Nếu dùng ID chỉ dựa trên index và chỉ ghi ba chunk mới, năm chunk cuối của revision cũ vẫn tồn tại. Nếu ID có revision, cả hai tập cùng tồn tại cho đến khi revision cũ được retire.

Hãy lưu danh sách chunk ID trong ingest manifest hoặc tạo metadata filter đủ chính xác để xóa toàn bộ revision. Không suy luận danh sách cũ từ `chunk_count` mới.

### Xóa theo danh sách ID

Khi manifest lưu đầy đủ ID của revision cũ:

```java
vectorStore.delete(oldRevisionChunkIds);
```

Đây thường là lựa chọn hiệu quả khi biết chính xác các ID cần xóa. Nếu một số ID đã bị xóa trước đó, API bỏ qua ID không tồn tại; thao tác có thể dùng lại khi retry. Tuy vậy, vẫn phải ghi nhận lỗi backend và xác minh kết quả.

### Xóa theo metadata filter

Khi không muốn tải toàn bộ ID, có thể xóa theo tenant, source document và revision:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public void deleteRevision(
        VectorStore vectorStore,
        String tenantId,
        String sourceDocumentId,
        String revisionId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    Filter.Expression filter = b.and(
            b.eq("tenant_id", tenantId),
            b.and(
                    b.eq("source_document_id", sourceDocumentId),
                    b.eq("source_revision_id", revisionId)
            )
    ).build();

    vectorStore.delete(filter);
}
```

Điều kiện `tenant_id` là bắt buộc khi nhiều tenant dùng chung index. Xóa chỉ theo `source_document_id` có thể xóa nhầm dữ liệu cùng ID logic của tenant khác. Filter field phải được ghi vào mọi chunk khi ingest và được index theo khả năng backend.

Filter-based delete có thể cần scan index hoặc dùng metadata index tùy provider. Với batch lớn, nên chia lô và kiểm tra giới hạn của vector database. [Spring AI — Deleting Documents](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

## 6. Chiến lược cập nhật: xóa trước, ghi sau hay staging revision?

Không có một trình tự duy nhất phù hợp cho mọi yêu cầu availability. Cần lựa chọn có chủ đích:

| Chiến lược | Trình tự | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Delete rồi add | Xóa revision cũ, sau đó ghi revision mới | Đơn giản, không giữ hai revision lâu | Có khoảng trống retrieval; lỗi giữa hai bước khiến tài liệu biến mất |
| Add rồi delete | Ghi revision mới, kiểm tra, sau đó xóa cũ | Tránh khoảng trống nếu truy vấn biết revision active | Có thời gian hai revision cùng tồn tại; cần filter chính xác |
| Staging + active pointer | Ghi revision mới ở trạng thái staging, kiểm tra rồi đổi pointer trong catalog | Có thể chuyển revision sau khi dữ liệu mới đã sẵn sàng | Cần catalog và retrieval filter theo revision active |
| Blue/green index | Dựng index/collection mới, xác minh, chuyển alias hoặc cấu hình active | Phù hợp re-index toàn corpus, chuyển đổi có kiểm soát | Tốn dung lượng và phụ thuộc khả năng atomic switch của backend |

### Staging revision và active pointer

Một quy trình an toàn thường gồm:

1. Tạo revision mới với `index_state = STAGING`.
2. Đọc nguồn, chia chunk, embed và ghi tất cả chunk mới.
3. Kiểm tra expected count, ID, metadata và retrieval smoke test.
4. Trong catalog quan hệ, đổi `active_revision_id` từ revision cũ sang revision mới bằng compare-and-set hoặc transaction.
5. Retrieval chỉ lấy revision được catalog xác nhận đang active.
6. Sau khi chuyển thành công, đánh dấu revision cũ là retired và xóa chunk cũ theo batch.

Không đưa mọi revision `STAGING` vào retrieval. Nếu dùng một index chung, retrieval cần nhận tập active revision IDs từ catalog và lọc theo `tenant_id` + `source_revision_id`. Với knowledge base lớn, danh sách revision có thể quá dài; cân nhắc collection/index riêng theo generation hoặc backend có alias/namespace phù hợp.

### Blue/green cho re-index toàn bộ knowledge base

Khi thay splitter, parser hoặc embedding model cho cả corpus, có thể tạo generation mới:

```text
knowledge-base generation 41  -> active
knowledge-base generation 42  -> building

1. Ghi toàn bộ chunks vào generation 42
2. Kiểm tra số document, chunk count, embedding profile và retrieval tests
3. Chuyển active generation từ 41 sang 42
4. Query mới chỉ dùng generation 42
5. Xóa generation 41 sau thời gian rollback đã định nghĩa
```

Việc đổi alias/active pointer chỉ an toàn nếu backend hoặc catalog hỗ trợ chuyển đổi nguyên tử theo cách ứng dụng đang dùng. Không giả định `VectorStore.add` và `delete` tạo thành một transaction xuyên backend.

## 7. Xóa tài liệu phải loại bỏ toàn bộ revision và dữ liệu dẫn xuất

Khi người dùng xóa tài liệu, chỉ xóa file nguồn hoặc chỉ xóa revision active là chưa đủ. Các revision cũ, chunk trong index khác, summary, cache và bản sao dẫn xuất có thể vẫn còn.

Một quy trình xóa có thể dùng trạng thái:

```text
ACTIVE -> DELETING -> VECTOR_REMOVED -> DERIVATIVES_REMOVED -> DELETED
```

Trước khi xóa vật lý:

- Đánh dấu tài liệu là `DELETING` hoặc tombstone trong catalog để retrieval không chọn thêm nội dung.
- Chặn ingest/update mới cho cùng source ID hoặc kiểm tra version fence.
- Lấy toàn bộ revision và chunk IDs từ manifest.
- Xóa vector theo ID hoặc filter có tenant/source scope.
- Xóa các bản sao trong full-text index, cache, summary store và hệ thống dẫn nguồn nếu có.
- Xử lý bản sao lưu theo retention/deletion policy đã công bố.
- Xác minh không còn chunk nào có thể truy xuất trong phạm vi được phép.
- Chỉ đánh dấu `DELETED` sau khi các bước bắt buộc đã hoàn tất hoặc có trạng thái pending được theo dõi rõ.

Nếu xóa theo yêu cầu quyền riêng tư hoặc retention, phải xác định cả embedding và bản tóm tắt sinh từ tài liệu có nằm trong phạm vi xóa hay không. Embedding là dữ liệu dẫn xuất từ nội dung; không nên coi nó là vô hại chỉ vì không còn dạng văn bản dễ đọc.

### Xóa tất cả revision của một tài liệu

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression allDocumentRevisions = b.and(
        b.eq("tenant_id", tenantId),
        b.eq("source_document_id", sourceDocumentId)
).build();

vectorStore.delete(allDocumentRevisions);
```

Filter trên xóa mọi revision của một tài liệu trong tenant đã chỉ định. Chỉ dùng khi nghiệp vụ thực sự yêu cầu xóa toàn bộ lịch sử vector của tài liệu; nếu chỉ cập nhật revision, phải thêm điều kiện `source_revision_id`.

## 8. Không giả định vector store và catalog có chung transaction

Metadata nguồn và trạng thái active thường nằm trong relational database, trong khi vector nằm trong vector database. Hai hệ thống này thường không tham gia cùng một transaction ACID. Nếu ghi vector thành công nhưng ghi manifest thất bại, hoặc ngược lại, ứng dụng có thể có dữ liệu mồ côi hoặc manifest trỏ đến revision chưa hoàn tất.

Nên dùng ingestion job state machine và outbox/saga:

| Trạng thái | Ý nghĩa | Có được retrieval dùng không? |
| --- | --- | --- |
| `RECEIVED` | Nhận event upload/update/delete | Không |
| `EXTRACTED` | Đã đọc và chuẩn hóa nguồn | Không |
| `CHUNKED` | Đã tạo chunk và manifest | Không |
| `INDEXING` | Đang ghi vector theo batch | Không |
| `VALIDATING` | Đang kiểm tra ID, count và retrieval | Không |
| `ACTIVE` | Catalog đã promote revision/generation | Có |
| `RETIRING` | Revision cũ đang được dọn | Không nếu đã rời active pointer |
| `DELETED` | Đã hoàn tất xóa theo policy | Không |
| `FAILED` | Job lỗi; cần retry hoặc điều tra | Không |

Outbox giúp event cập nhật không bị mất khi transaction catalog commit. Worker xử lý event theo idempotency key, ghi trạng thái từng batch và có thể chạy lại sau crash. Trước khi promote, kiểm tra revision vẫn là phiên bản mới nhất; job cũ không được ghi đè active pointer của job mới hơn.

## 9. Chống race condition khi có nhiều lần cập nhật

Ví dụ hai event đến gần nhau:

1. Job A bắt đầu ingest revision `v2`.
2. Job B bắt đầu ingest revision `v3`.
3. Job B hoàn tất và promote `v3`.
4. Job A hoàn tất muộn và promote `v2`.

Nếu không có version fencing, tài liệu có thể quay về nội dung cũ dù event mới hơn đã xử lý thành công.

Các cách kiểm soát:

- Khóa theo `(tenant_id, source_document_id)` trong giai đoạn promote.
- Lưu source version hoặc monotonic event sequence trong catalog.
- Dùng optimistic locking: chỉ promote nếu active revision vẫn bằng revision mà job dự kiến thay thế.
- Bỏ qua event có source version thấp hơn revision đã active.
- Dùng idempotency key cho mỗi event/job.
- Không cho job `FAILED` hoặc `STAGING` tự chuyển thành `ACTIVE` sau khi hết hạn.

Kiểm thử phải cố ý làm job cũ hoàn tất sau job mới để xác nhận active revision không bị lùi.

## 10. Kiểm thử re-ingestion không tạo bản sao

Với cùng một source revision, cùng parser/splitter và cùng embedding profile, chạy ingest hai lần. Kết quả mong đợi:

- `source_revision_id` và chunk IDs giống nhau.
- Manifest không tăng số chunk ngoài dự kiến.
- Vector store không có hai bản sao logic của cùng chunk.
- Search result không lặp nội dung do ingest trùng.
- Job thứ hai được ghi nhận là no-op hoặc retry an toàn.

Nếu adapter `add` ném duplicate ID, job phải xử lý theo chính sách đã định nghĩa thay vì coi mọi duplicate là lỗi không thể phục hồi. Nếu backend hỗ trợ `upsert`, kiểm thử semantics replace-by-ID và batch partial failure. Nếu không, dùng staging revision và dọn staging trước khi chạy lại.

## 11. Kiểm thử cập nhật khi chunk count giảm hoặc tăng

Đây là ca kiểm thử bắt buộc vì nó phát hiện lỗi stale tail chunks.

| Ca | Revision trước | Revision sau | Kết quả cần xác nhận |
| --- | ---: | ---: | --- |
| Nội dung ngắn lại | 8 chunk | 3 chunk | Không còn chunk 3–7 của revision cũ trong tập active |
| Nội dung dài hơn | 3 chunk | 9 chunk | Đủ 9 chunk mới, không thiếu batch cuối |
| Số chunk bằng nhau, nội dung đổi | 5 chunk | 5 chunk | Tất cả chunk thuộc revision mới; nội dung cũ không còn active |
| Cấu hình splitter đổi | 8 chunk | 4 chunk | Chunker version mới active; chunker version cũ bị retire |
| Parser/OCR đổi | 6 chunk | 7 chunk | Revision pipeline mới được index và kiểm tra provenance |
| Embedding model đổi | 6 vector model A | 6 vector model B | Không trộn embedding space; index/generation mới được chọn đúng |

Đừng chỉ assert `newChunks.size() == expected`. Cần assert trạng thái truy xuất sau update và xác nhận chunk cũ không thể xuất hiện trong query active.

## 12. Kiểm thử xóa theo ID và theo filter

### Delete by ID

Tạo một số Document có ID đã biết, thêm vào vector store, gọi `delete(List<String>)`, sau đó kiểm tra chúng không còn trong kết quả. Thử cả ID tồn tại, ID không tồn tại và danh sách rỗng. Vì API bỏ qua ID không tồn tại, gọi lại cùng danh sách phải không tạo lỗi chỉ vì một ID đã bị xóa trước đó.

### Delete by filter

Tạo dữ liệu có nhiều tenant, source document và revision. Xóa một revision theo filter và xác nhận:

- Revision được chọn không còn trong kết quả.
- Revision khác của cùng tài liệu vẫn còn nếu chỉ xóa một revision.
- Tài liệu khác cùng tenant vẫn còn.
- Tài liệu có cùng source ID logic ở tenant khác vẫn còn.

Filter test nên kiểm tra cả các field metadata bị thiếu hoặc sai kiểu. Một filter chỉ dựa trên `source_document_id` là không đủ an toàn nếu index dùng chung nhiều tenant.

## 13. Xác minh không còn stale chunk sau mutation

`VectorStore` API tập trung vào add, delete và similarity search; nó không cung cấp một API portable để liệt kê toàn bộ bản ghi theo ID cho mọi backend. Vì vậy, cách xác minh nên kết hợp manifest và khả năng kiểm tra native của adapter.

Các lớp xác minh:

1. **Manifest check**: số chunk expected, ID đã ghi, ID đã xóa và active revision phải nhất quán.
2. **Metadata-filter retrieval**: truy vấn với `tenant_id`, `source_document_id` và active `revision_id`; không được trả chunk thuộc revision cũ.
3. **Unique phrase search**: dùng một cụm từ chỉ xuất hiện trong nội dung cũ; sau update/delete, truy vấn cụm đó trong scope active không được trả chunk cũ.
4. **Native count/lookup**: nếu backend hỗ trợ exact count hoặc lookup theo metadata/ID, dùng nó để xác minh số vector còn lại.
5. **Cache check**: đảm bảo cache retrieval/answer không trả context từ revision cũ.

Similarity search là truy vấn gần đúng và có topK/threshold; một lần search không trả kết quả không tự chứng minh toàn bộ chunk đã bị xóa. Với yêu cầu xóa nghiêm ngặt, cần exact lookup/count từ backend hoặc một manifest có thể đối soát với danh sách ID đã ghi.

## 14. Ví dụ integration test với VectorStore

Ví dụ dưới đây kiểm tra thao tác delete theo revision metadata. Các Document được tạo với ID và metadata rõ ràng để test không phụ thuộc ID ngẫu nhiên.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VectorStoreLifecycleIT {

    @Autowired
    private VectorStore vectorStore;

    @Test
    void deletingOldRevisionMustNotRemoveNewRevision() {
        String testId = UUID.randomUUID().toString();
        String sourceDocumentId = "RUNBOOK-04-" + testId;
        String oldChunkId = "tenant-42:" + sourceDocumentId + ":v1:chunk-0000";
        String newChunkId = "tenant-42:" + sourceDocumentId + ":v2:chunk-0000";

        Document oldChunk = new Document(
                oldChunkId,
                "Legacy retry policy uses the old delay of 30 seconds.",
                Map.of(
                        "tenant_id", "tenant-42",
                        "source_document_id", sourceDocumentId,
                        "source_revision_id", "v1",
                        "chunk_index", 0
                ));

        Document newChunk = new Document(
                newChunkId,
                "Current retry policy follows the Retry-After response header.",
                Map.of(
                        "tenant_id", "tenant-42",
                        "source_document_id", sourceDocumentId,
                        "source_revision_id", "v2",
                        "chunk_index", 0
                ));

        this.vectorStore.add(List.of(oldChunk, newChunk));

        var b = new FilterExpressionBuilder();
        var oldRevisionFilter = b.and(
                b.eq("tenant_id", "tenant-42"),
                b.and(
                        b.eq("source_document_id", sourceDocumentId),
                        b.eq("source_revision_id", "v1")
                )
        ).build();

        this.vectorStore.delete(oldRevisionFilter);

        var currentResults = this.vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Current retry policy Retry-After")
                        .topK(10)
                        .filterExpression(b.and(
                                b.eq("tenant_id", "tenant-42"),
                                b.and(
                                        b.eq("source_document_id", sourceDocumentId),
                                        b.eq("source_revision_id", "v2")
                                )
                        ).build())
                        .build());

        assertThat(currentResults)
                .extracting(Document::getId)
                .contains(newChunk.getId());

        var oldResults = this.vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Legacy retry policy old delay 30 seconds")
                        .topK(10)
                        .filterExpression(b.and(
                                b.eq("tenant_id", "tenant-42"),
                                b.and(
                                        b.eq("source_document_id", sourceDocumentId),
                                        b.eq("source_revision_id", "v1")
                                )
                        ).build())
                        .build());

        assertThat(oldResults).isEmpty();

        this.vectorStore.delete(List.of(oldChunkId, newChunkId));
    }
}
```

Test trên dùng Spring context để inject vector store và tạo ID riêng cho từng lượt chạy. Nó minh họa việc xóa revision cũ mà vẫn giữ revision mới; truy vấn kiểm tra là smoke test, không thay thế exact count/lookup hoặc đối soát manifest. Với backend có eventual consistency, hãy đợi theo cơ chế đồng bộ được adapter hỗ trợ trước khi assert trạng thái cuối. Dữ liệu test cần được dọn sau mỗi lần chạy hoặc dùng namespace riêng để tránh ảnh hưởng giữa các test.

## 15. Kiểm thử partial failure và retry

Ghi vector theo batch có thể thất bại sau khi backend đã nhận một phần dữ liệu. Không nên mặc định một exception đồng nghĩa không có chunk nào được ghi.

Hãy mô phỏng các điểm lỗi:

- Reader lỗi giữa tài liệu.
- Splitter lỗi sau khi xử lý một phần batch.
- Embedding provider timeout hoặc trả rate limit.
- `VectorStore.add`/`upsert` lỗi sau một số batch.
- Delete filter lỗi hoặc timeout.
- Catalog update thất bại sau khi vector đã ghi.
- Worker chết sau khi promote nhưng trước khi dọn revision cũ.

Với mỗi điểm lỗi, xác định:

1. Job state cuối cùng được ghi ở đâu?
2. Revision nào đang active?
3. Chunk nào đã được ghi hoặc xóa?
4. Retry có thể chạy lại an toàn không?
5. Có thể đối soát expected IDs với actual IDs không?
6. Có cảnh báo khi stale revision tồn tại quá thời hạn cleanup không?

Nếu backend hỗ trợ upsert replace-by-ID, retry cùng batch có thể an toàn hơn; tuy nhiên, Spring AI `upsert` có thể không được adapter triển khai và batch failure vẫn có thể tạo kết quả một phần. Với `add`, cần chính sách staging cleanup hoặc reconciliation cụ thể.

## 16. Kiểm thử cập nhật đồng thời và event đến sai thứ tự

Tạo test có hai job cùng source document:

| Thời điểm | Job A | Job B | Điều kiện mong đợi |
| --- | --- | --- | --- |
| T1 | Bắt đầu `v2` | — | `v2` ở staging |
| T2 | Đang ghi batch | Bắt đầu `v3` | Cả hai có ingest run riêng |
| T3 | Chưa xong | Ghi xong `v3` | `v3` đủ điều kiện promote |
| T4 | — | Promote `v3` | Active pointer là `v3` |
| T5 | Ghi xong muộn `v2` | — | Job A không được promote revision cũ |

Assertion quan trọng: active revision không bao giờ lùi từ `v3` về `v2`. Có thể dùng source sequence, optimistic locking hoặc compare-and-set trong catalog để đảm bảo điều này.

## 17. Kiểm thử tenant isolation khi xóa

Trong shared vector index, dữ liệu có thể có cùng `source_document_id` ở nhiều tenant. Một filter thiếu `tenant_id` có thể xóa tài liệu của tenant khác.

Test tối thiểu:

1. Tạo `tenant-A/doc-1/v1` và `tenant-B/doc-1/v1`.
2. Xóa `tenant-A/doc-1/v1`.
3. Xác minh tenant A không còn revision đó.
4. Xác minh tenant B vẫn còn tài liệu và retrieval vẫn hoạt động.
5. Thử xóa với tenant ID rỗng hoặc không xác thực; service phải từ chối trước khi gọi vector store.

Không cho client hoặc model cung cấp filter expression tùy ý để xóa. Filter phải được backend tạo từ danh tính và resource scope đã xác thực.

## 18. Kiểm thử cache và các bản sao ngoài vector store

Ngay cả khi vector store đã xóa đúng, RAG vẫn có thể trả dữ liệu cũ từ:

- Cache query embedding hoặc kết quả retrieval.
- Semantic cache lưu câu trả lời theo query tương tự.
- Cache context hoặc cache response ở API gateway/application.
- Summary của tài liệu hoặc mục cha được lưu riêng.
- Full-text index, search engine hoặc knowledge graph.
- Conversation/session history chứa câu trả lời cũ.

Khi promote revision mới hoặc xóa tài liệu, phải phát sự kiện invalidation có scope rõ ràng. Cache key nên chứa knowledge base/document revision hoặc generation; nếu cache key chỉ dựa trên query text, response cũ có thể sống lâu hơn revision nguồn.

Test cache cần xác nhận:

- Sau update, query tương tự không trả context/answer từ revision cũ.
- Sau delete, cache bị invalidated hoặc hết hạn theo policy.
- Event invalidation được retry nếu consumer tạm thời lỗi.
- Cache của tenant khác không bị xóa nhầm khi xử lý cùng document ID logic.

## 19. Bộ kiểm thử vòng đời tài liệu

Một bộ integration test hoàn chỉnh nên có các nhóm sau:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Ingest | Nạp tài liệu lần đầu | Manifest và vector chunk count khớp |
| Re-ingest | Chạy lại cùng source revision | Không tạo duplicate logic |
| Update shrink | 8 chunk thành 3 chunk | Không còn stale tail chunks |
| Update grow | 3 chunk thành 9 chunk | Đủ chunk và metadata mới |
| Update same count | Cùng số chunk nhưng nội dung khác | Active retrieval chỉ thấy nội dung mới |
| Splitter change | Chunker version thay đổi | Revision/generation mới được chọn; cũ được retire |
| Embedding change | Embedding profile thay đổi | Không trộn vector space; index mới được chọn |
| Delete IDs | Xóa danh sách ID đã biết | ID bị xóa không còn truy xuất |
| Delete filter | Xóa một revision bằng metadata | Chỉ đúng tenant/source/revision bị xóa |
| Delete all | Xóa tài liệu và mọi revision | Không còn chunk active hay derived index theo policy |
| Retry | Job lỗi sau batch một phần rồi chạy lại | Trạng thái cuối nhất quán, không duplicate |
| Concurrent update | Job cũ hoàn tất sau job mới | Active revision không lùi |
| Tenant isolation | Hai tenant dùng cùng source ID | Xóa tenant A không ảnh hưởng tenant B |
| Cache | Update/delete sau khi cache có dữ liệu | Cache cũ không được trả lại |
| Recovery | Worker restart khi job ở trạng thái trung gian | Job tiếp tục hoặc reconcile an toàn |

## 20. Chạy test trên vector store adapter thực tế

Unit test với mock `VectorStore` giúp kiểm tra orchestration nhưng không chứng minh backend thật xử lý delete, filter hoặc duplicate ID đúng như kỳ vọng.

Nên có integration test cho adapter đang dùng, ví dụ PGVector, Qdrant, Redis, Elasticsearch, OpenSearch, MongoDB Atlas, Pinecone hoặc backend khác. Test cần xác nhận:

- Schema/index đã được khởi tạo đúng.
- Metadata field dùng trong filter có kiểu dữ liệu phù hợp.
- Delete by ID hoạt động với batch và ID không tồn tại.
- Delete by filter có giới hạn và semantics đúng.
- Upsert có được hỗ trợ hay ném `UnsupportedOperationException`.
- Sau delete, native count/lookup và retrieval đều phản ánh trạng thái mới.
- Batch failure và retry không để lại chunk mồ côi.

Nếu dùng Testcontainers, khởi tạo backend cô lập cho test suite và xóa dữ liệu theo namespace/collection riêng. Không chạy destructive lifecycle test trên index production.

## 21. Quan sát job ingest và phát hiện stale chunks

Ghi lại số liệu theo `tenant_id`, `source_document_id`, `revision_id` và `ingest_run_id` trong log/tracing có kiểm soát. Không dùng các ID có cardinality cao làm metric label nếu hệ thống metrics không chịu được; lưu chi tiết trong log/audit có quyền truy cập.

Metric hữu ích:

- `expected_chunk_count`, `written_chunk_count`, `deleted_chunk_count`.
- Số batch thành công/thất bại và số lần retry.
- Thời gian reader, splitter, embedding, vector write và delete.
- Số revision staging quá thời hạn.
- Số chunk thuộc revision không còn active.
- Thời gian từ event update/delete đến khi retrieval không còn thấy dữ liệu cũ.
- Số lỗi filter/delete/upsert theo adapter.
- Số cache entry được invalidated.

Có thể tạo reconciliation job định kỳ: đọc manifest active, đối chiếu danh sách chunk IDs/metadata với index backend, phát hiện chunk mồ côi và tạo tác vụ cleanup. Reconciliation phải có chế độ dry-run, giới hạn scope, log quyết định và xác nhận tenant/source trước khi xóa.

## 22. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Câu trả lời còn nội dung cũ sau update | Chỉ add chunk mới, không retire revision cũ | Dùng revision ID và xóa/ẩn revision cũ |
| Tài liệu ngắn lại nhưng chunk cuối vẫn xuất hiện | Không xóa các chunk index vượt chunk count mới | Xóa theo manifest ID hoặc revision filter |
| Re-ingest tạo duplicate | ID ngẫu nhiên hoặc dựa vào provider-specific add behavior | Deterministic IDs, upsert được hỗ trợ hoặc staging cleanup |
| Retry báo duplicate ID | `add` không có semantics upsert | Dùng revision staging và xóa staging trước retry; kiểm tra upsert adapter |
| Xóa nhầm tenant | Filter thiếu tenant scope | Bắt buộc `tenant_id` trong delete filter và test isolation |
| Xóa xong vẫn search thấy chunk | Delete async, filter sai, cache cũ hoặc index khác | Kiểm tra native count, manifest, cache và các store dẫn xuất |
| Update làm tài liệu biến mất tạm thời | Delete old trước khi add new | Staging + validation + active pointer hoặc blue/green |
| Job cũ ghi đè revision mới | Event đến sai thứ tự, thiếu version fencing | Optimistic locking/sequence/compare-and-set |
| Manifest báo thành công nhưng thiếu chunk | Batch partial failure không được đối soát | Validate expected count và reconcile IDs |
| Filter delete chậm | Backend scan hoặc metadata chưa được index | Tối ưu index/filter hoặc dùng manifest ID list |
| Upsert không chạy | Adapter không implement `upsert` | Kiểm tra support; dùng API backend hoặc chiến lược delete/add có kiểm soát |

## 23. Quy trình triển khai đề xuất

1. Chuẩn hóa `tenant_id`, `source_document_id`, revision và pipeline version.
2. Sinh chunk ID xác định; lưu manifest với expected count và danh sách ID.
3. Dùng `DocumentReader` và `DocumentTransformer` để tạo chunk; giữ metadata nguồn.
4. Chọn `add`, `upsert` được hỗ trợ hoặc staging revision theo semantics backend.
5. Ghi theo batch và cập nhật trạng thái ingest job/outbox.
6. Kiểm tra count, ID, metadata, content hash và retrieval smoke test.
7. Promote revision/generation bằng active pointer có kiểm soát concurrency.
8. Retire và xóa revision cũ theo ID hoặc filter tenant/source/revision.
9. Với delete, tạo tombstone trước rồi dọn vector và các bản sao dẫn xuất.
10. Invalidate cache và kiểm tra search không còn stale content.
11. Chạy integration test trên vector store adapter thực tế.
12. Chạy reconciliation định kỳ và theo dõi stale chunk metrics.

Kiểm thử nạp lại, cập nhật và xóa tài liệu phải chứng minh trạng thái cuối của index, manifest và retrieval nhất quán. Khi chunk ID có revision, job ingest idempotent, thao tác xóa có scope chính xác và quá trình promote được kiểm soát, hệ thống có thể cập nhật tri thức mà không để các đoạn cũ tiếp tục ảnh hưởng đến câu trả lời RAG.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter` và cách ghi Document vào vector store.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `add`, `upsert`, `delete`, metadata filter và versioning use case.
- [Spring AI 2.1.x API — VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): semantics `add`, `upsert`, delete theo ID và filter.
- [Spring AI 2.1.0 — Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): filter expression, partitioning shared index và xóa theo filter.
- [Spring AI 2.1.x API — VectorStoreRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStoreRetriever.html): interface retrieval chỉ đọc, tách khỏi thao tác mutation.
