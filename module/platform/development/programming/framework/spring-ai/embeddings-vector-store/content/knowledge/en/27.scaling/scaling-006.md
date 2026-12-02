# Đổi kho vector bằng kiểm thử hợp đồng và kế hoạch chuyển dữ liệu

Khi hệ thống Spring AI phát triển, nhóm vận hành có thể cần chuyển vector store sang một backend khác để đáp ứng quy mô, chi phí, độ trễ, khả năng lọc metadata, tính sẵn sàng hoặc yêu cầu triển khai. Việc thay một bean VectorStore trong cấu hình thường không đủ. Hai backend có thể khác nhau về cách lưu ID, upsert, xóa, filter, metric, score, consistency, batch limit và hành vi khi lỗi.

Kiểm thử hợp đồng (contract testing) định nghĩa những hành vi bắt buộc của kho vector, rồi chạy cùng một bộ kiểm thử trên backend nguồn và backend đích. Kế hoạch chuyển dữ liệu (data migration plan) bảo đảm mọi document/chunk hợp lệ được chuyển sang đích, đồng bộ thay đổi phát sinh trong lúc chuyển và có thể quay lại khi cutover gặp lỗi.

Bài này tập trung vào việc thay backend vector store trong khi giữ nguyên embedding generation. Nếu đồng thời đổi embedding model, dimension hoặc preprocessing, đó là một migration embedding generation riêng và phải phối hợp hai kế hoạch.

## 1. Phân biệt đổi vector store và đổi embedding model

Một pipeline retrieval có ít nhất ba thành phần:

1. **Embedding contract:** model, revision, dimension, preprocessing, normalization và metric.
2. **Storage contract:** cách ghi, định danh, lưu metadata, filter, xóa và truy vấn vector.
3. **Application contract:** hành vi mà nghiệp vụ nhìn thấy, như top K, tenant isolation, thứ tự kết quả và latency.

Khi chỉ đổi vector store, mục tiêu thường là giữ nguyên embedding contract và thay storage backend. Nếu hai backend hỗ trợ cùng dimension, metric và định dạng vector, có thể chuyển vector hiện có mà không gọi lại embedding model. Cách này giảm chi phí và thời gian.

Tuy nhiên, không phải lúc nào cũng có thể sao chép vector trực tiếp:

- Backend đích không hỗ trợ dimension hiện tại hoặc giới hạn dimension khác.
- Backend đích chỉ hỗ trợ một số metric/index type.
- Schema metadata không biểu diễn được kiểu dữ liệu hoặc cấu trúc hiện tại.
- ID, namespace, collection hoặc partition key cần ánh xạ lại.
- Vector encoding hoặc normalization khác yêu cầu chuyển đổi.
- Chính sách bảo mật hoặc retention yêu cầu làm sạch dữ liệu trước khi ghi đích.

Nếu cần gọi model mới, đổi dimension, thay chunking hoặc thay preprocessing, phải tạo embedding generation mới. Không trộn hai loại thay đổi vào một lần cutover mà không có manifest và validation riêng.

## 2. Vì sao cần kiểm thử hợp đồng?

VectorStore trong Spring AI cung cấp abstraction chung để thêm document và tìm kiếm tương đồng. Abstraction giúp ứng dụng giảm phụ thuộc vào API của từng provider, nhưng không thể tự làm cho mọi backend có semantics hoàn toàn giống nhau.

Ví dụ cùng một thao tác:

- Backend A có thể upsert khi ID đã tồn tại.
- Backend B có thể tạo bản ghi mới hoặc từ chối ID trùng.
- Backend C có thể xóa bất đồng bộ và vẫn trả kết quả cũ trong một khoảng thời gian.
- Một backend có thể áp dụng filter trước ANN; backend khác có thể lọc sau khi lấy candidate.
- Hai backend có thể trả score theo quy ước khác nhau dù cùng dùng cosine distance.

Nếu chỉ kiểm tra ứng dụng khởi động và một query trả về kết quả, các khác biệt này dễ lọt qua. Contract test biến kỳ vọng thành kiểm thử lặp lại được.

### 2.1. Các lớp hợp đồng

| Hợp đồng | Điều cần xác định |
|---|---|
| Write | Add, upsert, duplicate ID, batch size, metadata |
| Read | topK, filter, similarity threshold, thứ tự và score |
| Delete | Xóa theo ID, document, tenant; thời điểm có hiệu lực |
| Identity | ID ổn định, namespace/collection và mapping |
| Vector | Dimension, metric, normalization và precision |
| Filter | Kiểu metadata, toán tử, null, nested field và ACL |
| Consistency | Read-after-write, eventual consistency, visibility delay |
| Failure | Timeout, rate limit, retry, partial batch và lỗi không retry |
| Scale | Throughput, concurrency, payload limit, index build |
| Security | Tenant isolation, authentication, authorization và encryption |

Contract nên mô tả hành vi ứng dụng cần, không chỉ liệt kê API provider có. Ví dụ “xóa document phải khiến query của tenant đó không còn trả chunk đã xóa sau thời hạn visibility tối đa” là một yêu cầu có thể kiểm tra; “backend hỗ trợ delete API” chưa đủ.

## 3. Xác định contract chuẩn cho ứng dụng

Trước khi chọn backend đích, viết ra một contract trung lập với provider. Đây là chuẩn mà adapter nguồn và adapter đích đều phải đáp ứng.

### 3.1. Hợp đồng ghi dữ liệu

Xác định:

- Mỗi chunk có ID ổn định qua retry và re-ingestion.
- Add cùng ID được xem là upsert, no-op hay lỗi.
- Khi content thay đổi, vector và metadata cũ được thay thế theo quy tắc nào.
- Một batch có thể chứa tối đa bao nhiêu document/vector.
- Batch có tính nguyên tử hay có thể thành công một phần.
- Lỗi một item có làm hỏng cả batch không.
- Metadata có được merge hay replace hoàn toàn khi upsert.

Không giả định VectorStore.add() luôn có semantics upsert giống nhau trên mọi adapter. Nếu nghiệp vụ yêu cầu upsert, cần kiểm thử hành vi của adapter cụ thể hoặc xây lớp ghi có bảo đảm idempotency.

### 3.2. Hợp đồng tìm kiếm

Xác định:

- Query text được embed bằng model nào.
- Metric và normalization nào được dùng.
- topK là giới hạn tối đa hay cam kết số kết quả.
- similarityThreshold có cùng semantics giữa các adapter không.
- Filter được thực thi ở database/vector engine hay ở ứng dụng.
- Kết quả có được sắp theo độ tương đồng hay không.
- Cách xử lý tie tại ranh giới K.
- Khi corpus nhỏ hơn K hoặc không có kết quả phù hợp thì trả gì.

Không so sánh trực tiếp raw score giữa hai provider nếu chưa xác minh quy ước. Có backend trả similarity, backend trả distance hoặc biến đổi score về thang đo riêng. Với đánh giá migration, ưu tiên so sánh ID/rank và relevance labels; nếu score quan trọng với ứng dụng, phải hiệu chỉnh và kiểm thử riêng.

### 3.3. Hợp đồng filter và metadata

Liệt kê metadata key được phép và kiểu dữ liệu:

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| tenantId | string | Phạm vi tenant |
| documentType | string | Loại tài liệu |
| status | string | Trạng thái hiệu lực |
| createdAt | timestamp/string chuẩn hóa | Thời điểm tạo |
| sourceId | string | ID nguồn nội bộ |
| classification | string | Nhãn phân loại |

Với mỗi key, xác định:

- Có bắt buộc hay không.
- Có thể null hay không.
- Có được dùng trong filter không.
- Có cần index metadata không.
- Có cần partition/namespace riêng không.
- Giá trị được chuẩn hóa theo timezone, case và format nào.

Filter expression trong Spring AI có thể được adapter chuyển đổi sang DSL riêng. Không giả định mọi toán tử hoặc nested field đều được hỗ trợ giống nhau. Tạo bộ filter contract cho equality, conjunction, disjunction, range và trường hợp thiếu metadata theo đúng phạm vi ứng dụng thực sự sử dụng.

### 3.4. Hợp đồng xóa và retention

Xác định xóa theo:

- Chunk ID.
- Document ID.
- Tenant hoặc namespace.
- Trạng thái tombstone.
- Yêu cầu privacy/deletion.

Phải biết delete có đồng bộ hay eventual. Nếu backend cần thời gian để xóa khỏi index, quy định visibility SLA và kiểm tra bằng query sau khi xóa. Khi xóa document, phải xử lý mọi chunk, cache, replica và generation đang được giữ trong migration window.

## 4. Lập inventory trước khi chuyển

Không bắt đầu copy dữ liệu khi chưa biết corpus có gì và dữ liệu được tổ chức ra sao.

### 4.1. Inventory dữ liệu

Thu thập:

- Số collection/index/namespace.
- Tổng document và chunk.
- Số vector, dimension và metric.
- Số tenant và phân bố vector theo tenant.
- Kích thước metadata và các key đang dùng.
- Số vector null/invalid nếu backend cho phép.
- Tỷ lệ document thiếu metadata bắt buộc.
- Số document bị xóa hoặc tombstone.
- Tần suất cập nhật và xóa.
- Kích thước index, storage và tốc độ tăng trưởng.

Đối chiếu số liệu ở nhiều tầng: nguồn tài liệu, bảng chunk, vector store và số bản ghi có thể truy vấn. Chỉ so sánh row count có thể bỏ sót trường hợp một document có nhiều chunk hoặc một backend lưu nhiều record cho cùng logical ID.

### 4.2. Inventory hành vi đang được ứng dụng sử dụng

Ghi nhận các luồng thực tế:

- Ingestion batch và cập nhật đơn lẻ.
- Similarity search theo query text.
- Search có metadata filter.
- Search theo tenant/ACL.
- Delete/re-ingest.
- Job re-index và retry.
- Luồng debug/admin hoặc export.

Không chỉ dựa vào API mà code gọi trực tiếp. Hãy ghi nhận filter expression, topK, threshold, metadata keys và các assumptions mà service đang dựa vào.

### 4.3. Tạo migration manifest

Một manifest giúp ghi lại mapping và trạng thái:

| Trường | Ví dụ |
|---|---|
| migration_id | vectorstore-move-2026-11 |
| source_backend | pgvector-v1 |
| target_backend | vector-db-b |
| embedding_generation | embed-v3 |
| dimensions | 1536 |
| metric | cosine |
| collection_mapping | knowledge → knowledge-v2 |
| metadata_mapping_version | metadata-v2 |
| snapshot_watermark | source-log-position |
| status | BACKFILLING |
| started_at | timestamp |

Không lưu API key, password hoặc connection string có credential trong manifest. Quản lý secret qua secret manager và tham chiếu bằng tên cấu hình an toàn.

## 5. Đánh giá tương thích giữa source và target

Trước khi viết migration worker, lập bảng mapping:

| Thành phần | Source | Target | Cần xử lý |
|---|---|---|---|
| Dimension | 1536 | 1536 | Giữ nguyên, kiểm tra giới hạn |
| Metric | Cosine | Cosine | Xác minh operator/score semantics |
| Logical ID | UUID | String ID | Chuyển đổi có thể đảo ngược |
| Namespace | Schema/table | Collection | Mapping tenant/corpus |
| Metadata | JSONB | Typed fields | Chuẩn hóa kiểu và null |
| Filter | SQL expression | Provider DSL | Contract test từng toán tử |
| Delete | SQL delete | API delete | Đo visibility delay |
| Consistency | Transactional | Eventual | Retry/reconciliation |
| Batch | JDBC batch | API batch limit | Chunk batch theo giới hạn |

### 5.1. Dimension và metric

Target phải hỗ trợ dimension hiện tại. Nếu backend đích có giới hạn thấp hơn, không thể cắt vector tùy tiện rồi coi đó là migration storage. Cắt dimension là thay đổi embedding representation và cần đánh giá/re-embed theo contract của model.

Metric cần giữ đúng semantics. Ví dụ cosine distance, L2 distance và inner product tạo thứ tự láng giềng khác nhau trong nhiều trường hợp. Cấu hình index/operator class ở target phải khớp metric mong muốn.

### 5.2. Metadata mapping

Các khác biệt phổ biến:

- JSONB source sang typed fields ở target.
- Timestamp source có timezone sang string hoặc epoch.
- Number source sang string do target không giữ kiểu.
- Nested metadata bị flatten.
- Null, missing và empty string có semantics khác nhau.
- Một số key bị reserved hoặc không được phép dùng làm filter.

Tạo mapping version và kiểm thử round-trip trên tập dữ liệu mẫu. Không âm thầm chuyển mọi metadata thành string nếu ứng dụng cần so sánh số hoặc thời gian.

### 5.3. ID và namespace

Logical document/chunk ID nên được giữ ổn định. Nếu target yêu cầu ID khác định dạng:

- Tạo mapping source ID → target ID.
- Giữ mapping bền vững và có unique constraint.
- Đảm bảo retry không tạo duplicate.
- Xác định cách xóa đúng record ở target.
- Không nhúng tenant/email/secret vào ID nếu không cần.

Namespace/collection phải phản ánh đúng ranh giới dữ liệu. Nếu source dùng schema/tenant column còn target dùng collection, phải kiểm thử rằng truy vấn không thể vượt tenant boundary.

## 6. Thiết kế contract test dùng chung

Một bộ contract test nên chạy được trên cả adapter nguồn và adapter đích. Mỗi backend cung cấp fixture riêng, còn các assertion về hành vi giữ nguyên.

### 6.1. Tạo dữ liệu kiểm thử xác định

Dùng tập document tổng hợp có nội dung và metadata dễ phân biệt:

| ID | Nội dung | tenantId | documentType |
|---|---|---|---|
| doc-a-1 | Hướng dẫn vận hành PostgreSQL | tenant-a | runbook |
| doc-a-2 | Cách xử lý lỗi connection pool | tenant-a | incident |
| doc-b-1 | Quy trình triển khai ứng dụng | tenant-b | runbook |

Dữ liệu test nên:

- Không chứa PII hoặc secret thật.
- Có ID cố định để kiểm tra delete/upsert.
- Có metadata đủ để test filter.
- Có nội dung khác nhau rõ ràng để kiểm tra retrieval.
- Được tạo mới cho mỗi test hoặc có namespace riêng.

### 6.2. Những test bắt buộc

| Test | Hành vi cần xác minh |
|---|---|
| Add and search | Document vừa thêm có thể tìm thấy |
| TopK | Số kết quả không vượt quá K và thứ tự phù hợp |
| Metadata filter | Query chỉ trả document thỏa filter |
| Tenant isolation | Query tenant A không trả document tenant B |
| Delete | Document đã xóa không còn xuất hiện sau visibility SLA |
| Upsert | Cùng logical ID không tạo duplicate ngoài ý muốn |
| Metadata update | Giá trị mới được thay thế/merge theo contract |
| Empty corpus | Search trả kết quả rỗng ổn định |
| Small corpus | K lớn hơn số record vẫn xử lý đúng |
| Batch | Batch lớn được chia theo giới hạn backend |
| Retry | Retry không tạo bản ghi trùng |
| Dimension validation | Vector sai dimension bị từ chối trước khi ghi |

### 6.3. Ví dụ bộ contract test với Spring AI

Đoạn mã sau minh họa cách tái sử dụng cùng test suite cho nhiều bean VectorStore. Fixture và filter expression cần điều chỉnh theo adapter và phiên bản Spring AI đang pin.

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

import static org.assertj.core.api.Assertions.assertThat;

abstract class VectorStoreContractTest {

    protected abstract VectorStore vectorStore();

    protected abstract String tenantAFilter();

    protected abstract void awaitSearchVisibility();

    protected abstract void awaitDeleteVisibility();

    @Test
    void addedDocumentCanBeRetrieved() {
        String id = "contract-runbook-001";
        Document document = Document.builder()
                .id(id)
                .text("Runbook for PostgreSQL connection pool recovery")
                .metadata(Map.of(
                        "tenantId", "tenant-a",
                        "documentType", "runbook"))
                .build();

        vectorStore().add(List.of(document));
        awaitSearchVisibility();

        List<Document> results = vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query("recover PostgreSQL connection pool")
                        .topK(5)
                        .filterExpression(tenantAFilter())
                        .build());

        assertThat(results)
                .extracting(Document::getId)
                .contains(id);
    }

    @Test
    void deleteRemovesDocumentFromSearch() {
        String id = "contract-delete-001";
        Document document = Document.builder()
                .id(id)
                .text("Temporary document for delete contract")
                .metadata(Map.of("tenantId", "tenant-a"))
                .build();

        vectorStore().add(List.of(document));
        awaitSearchVisibility();
        vectorStore().delete(List.of(id));
        awaitDeleteVisibility();

        List<Document> results = vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query("temporary document delete contract")
                        .topK(10)
                        .filterExpression(tenantAFilter())
                        .build());

        assertThat(results)
                .extracting(Document::getId)
                .doesNotContain(id);
    }
}
~~~

Test class cụ thể cho source và target kế thừa contract suite, cung cấp VectorStore, filter expression và hàm chờ visibility. Không dùng Thread.sleep() cố định nếu backend có thể cung cấp polling hoặc consistency barrier. Nếu API backend là eventual consistency, polling cần timeout hữu hạn và báo lỗi rõ ràng.

Mỗi test phải dọn dữ liệu sau khi chạy, kể cả khi assertion thất bại. Có thể dùng collection/namespace riêng cho test để tránh ảnh hưởng dữ liệu khác.

### 6.4. Contract test cho upsert

Upsert cần được định nghĩa theo nghiệp vụ:

1. Ghi document có ID cố định và nội dung phiên bản A.
2. Ghi lại cùng ID với nội dung phiên bản B.
3. Chờ target đạt visibility.
4. Kiểm tra chỉ có một logical record.
5. Search bằng nội dung B phải tìm thấy bản cập nhật.
6. Search bằng nội dung A không được trả bản cũ nếu contract yêu cầu thay thế.

Nếu backend không hỗ trợ upsert nguyên tử, adapter có thể phải dùng delete-then-add hoặc một API update riêng. Cần kiểm tra race condition khi hai worker cùng cập nhật một ID.

### 6.5. Contract test cho filter

Test ít nhất:

- Equality trên tenantId.
- Kết hợp tenantId và documentType.
- Range trên timestamp/number nếu ứng dụng dùng.
- Field thiếu hoặc null.
- Case sensitivity.
- Metadata nested nếu schema có nested object.

Không chỉ kiểm tra số lượng kết quả. Hãy xác minh ID của từng kết quả thuộc tập được phép. Đây là kiểm tra quan trọng cho tenant isolation.

## 7. Kiểm thử retrieval quality trước khi migration

Contract test xác minh semantics cơ bản, nhưng chưa đủ để chứng minh chất lượng tìm kiếm tương đương.

### 7.1. Tập query chuẩn

Chuẩn bị một query set đại diện:

- Query phổ biến.
- Query dài và query ngắn.
- Query tiếng Việt có dấu/không dấu.
- Query chứa thuật ngữ kỹ thuật, mã lỗi hoặc tên sản phẩm.
- Query có metadata filter/tenant.
- Query không có kết quả.
- Query cần phân biệt tài liệu gần nghĩa.

Với mỗi query, lưu query text đã được phép dùng trong bộ đánh giá, embedding generation, filter, tenant context, K và relevant document IDs/qrels. Không đưa query nhạy cảm hoặc dữ liệu người dùng thật vào bộ test nếu chưa có phê duyệt và biện pháp bảo vệ.

### 7.2. Metric so sánh

| Metric | Ý nghĩa |
|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy |
| Precision@K | Tỷ lệ kết quả top K có liên quan |
| MRR | Vị trí kết quả liên quan đầu tiên |
| nDCG@K | Chất lượng thứ hạng theo nhiều mức relevance |
| ID overlap@K | Mức trùng ID giữa source và target |
| Empty-result rate | Tỷ lệ truy vấn không trả kết quả |
| p50/p95/p99 | Độ trễ truy xuất |
| Filter correctness | Tỷ lệ kết quả thỏa đúng điều kiện filter |

ID overlap giúp phát hiện khác biệt nhưng không phải thước đo relevance tuyệt đối. Hai backend có thể trả ID khác nhau ở vị trí K do tie hoặc ANN index, trong khi chất lượng nội dung vẫn tương đương. Vì vậy, kết hợp qrels và relevance metrics.

### 7.3. Giữ query embedding giống nhau khi so sánh storage

Để cô lập tác động của backend, tạo query embedding một lần bằng cùng model và truyền cùng vector tới source/target nếu adapter cho phép. Nếu VectorStore tự tạo embedding từ query text, cấu hình cả hai store bằng cùng EmbeddingModel và revision.

Không đổi model đồng thời với backend trong benchmark ban đầu. Nếu cần đổi cả hai, chạy một ma trận thử nghiệm để phân biệt tác động của model với tác động của storage.

## 8. Kế hoạch chuyển dữ liệu

Một kế hoạch migration nên có các giai đoạn rõ ràng:

~~~mermaid
flowchart TD
    A[Inventory và contract] --> B[Chuẩn bị target]
    B --> C[Smoke test target]
    C --> D[Snapshot source]
    D --> E[Bulk backfill]
    E --> F[Catch-up thay đổi mới]
    F --> G[Validate dữ liệu và retrieval]
    G --> H[Shadow read / canary]
    H --> I{Đạt tiêu chí?}
    I -->|Không| J[Giữ source, xử lý lỗi]
    J --> E
    I -->|Có| K[Cutover]
    K --> L[Rollback window]
    L --> M[Retire source]
~~~

### 8.1. Giai đoạn chuẩn bị

- Chốt contract và compatibility matrix.
- Tạo collection/schema/index ở target.
- Thiết lập credential riêng và quyền tối thiểu.
- Kiểm tra dimension, metric, metadata và filter.
- Chạy smoke test add/search/delete.
- Đo batch limit, throughput và consistency delay.
- Ước lượng storage, network và thời gian backfill.

Không bắt đầu backfill quy mô lớn khi smoke test chưa đạt.

### 8.2. Snapshot nguồn

Chọn snapshot hoặc watermark ổn định để xác định tập dữ liệu ban đầu. Mỗi item nên chứa logical ID, source ID, document/chunk ID, vector và dimension, nội dung được phép lưu, metadata đã chuẩn hóa, content hash, tenant/namespace và source version hoặc updated_at.

Nếu backend source không hỗ trợ export vector trực tiếp, cần xác định cách đọc vector qua API/SQL và giới hạn payload. Tránh export raw text hoặc metadata nhạy cảm vào file tạm không được bảo vệ.

### 8.3. Backfill theo batch

Backfill worker:

1. Đọc một batch theo keyset cursor hoặc snapshot.
2. Kiểm tra item còn hợp lệ và chưa bị tombstone.
3. Ánh xạ ID, namespace, metadata và vector.
4. Validate dimension, kiểu dữ liệu và giá trị hữu hạn.
5. Upsert vào target bằng idempotency key.
6. Ghi checkpoint thành công.
7. Retry lỗi tạm thời với backoff.
8. Đưa lỗi dữ liệu hoặc lỗi không retry vào dead-letter.

Không dùng offset pagination trên source đang thay đổi nếu có thể gây bỏ sót hoặc trùng. Không đánh dấu batch hoàn tất trước khi xác nhận target đã nhận dữ liệu.

### 8.4. Checkpoint và idempotency

Một khóa idempotency có thể dựa trên:

\[
K = hash(migrationId, sourceId, logicalId, contentHash)
\]

Checkpoint nên lưu migration_id, source cursor/watermark, item ID hoặc batch ID, trạng thái, attempt_count, error_code đã làm sạch, target acknowledgement/version và updated_at.

Nếu worker timeout sau khi target đã ghi thành công nhưng trước khi checkpoint được cập nhật, retry phải không tạo duplicate. Đây là lý do cần idempotent upsert hoặc mapping table có unique constraint.

## 9. Đồng bộ thay đổi trong lúc backfill

Snapshot chỉ phản ánh dữ liệu tại một thời điểm. Nếu ingestion vẫn hoạt động, source tiếp tục có create/update/delete trong khi backfill chạy.

### 9.1. Dual-write

Mỗi thay đổi được ghi vào source và target:

- Add/update: ghi vector mới vào cả hai.
- Delete: xóa hoặc tạo tombstone ở cả hai.
- Metadata update: đồng bộ metadata theo contract.

Hai backend thường không tham gia cùng một distributed transaction. Có thể source ghi thành công nhưng target thất bại. Vì vậy, cần outbox/retry hoặc trạng thái đồng bộ để phát hiện và sửa lệch.

### 9.2. Outbox/CDC

Ghi sự kiện thay đổi trong cùng transaction với nguồn dữ liệu:

| Event | Hành động ở target |
|---|---|
| DOCUMENT_CREATED | Tạo chunk/vector |
| DOCUMENT_UPDATED | Upsert chunk/vector mới, xóa chunk cũ nếu cấu trúc thay đổi |
| DOCUMENT_DELETED | Xóa vector và metadata |
| METADATA_CHANGED | Cập nhật metadata hoặc upsert lại |
| ACCESS_REVOKED | Thu hồi kết quả khỏi target theo SLA |

Consumer cần xử lý duplicate, thứ tự sự kiện, replay và tombstone. Nếu update đến sau delete do event ordering, phải dùng source version hoặc sequence để tránh khôi phục document đã bị xóa.

### 9.3. Reconciliation

Sau backfill và catch-up, chạy reconciliation:

- So sánh source ID và target ID.
- So sánh content_hash/metadata hash.
- Tìm item thiếu ở target.
- Tìm item thừa hoặc đã bị xóa ở target.
- Kiểm tra dimension và namespace.
- Xác nhận watermark đã bắt kịp.

Không chỉ dựa vào tổng row count. Hai hệ thống có thể cùng số row nhưng khác ID hoặc metadata.

## 10. Ví dụ mapping và upsert vào target

Giả sử target cung cấp một API ghi vector có logical ID, vector, metadata và namespace. Adapter migration nên tách mapping khỏi logic backfill:

~~~java
public record VectorRecord(
        String logicalId,
        String namespace,
        float[] embedding,
        String content,
        Map<String, Object> metadata,
        String contentHash
) {}

public interface TargetVectorWriter {
    void upsert(List<VectorRecord> records);
}

public class VectorRecordMapper {

    public VectorRecord map(SourceVectorRecord source) {
        validate(source.embedding(), source.expectedDimensions());

        Map<String, Object> metadata = Map.of(
                "tenantId", source.tenantId(),
                "documentType", source.documentType(),
                "sourceId", source.sourceId(),
                "classification", source.classification()
        );

        return new VectorRecord(
                source.logicalId(),
                source.namespace(),
                source.embedding(),
                source.content(),
                metadata,
                source.contentHash()
        );
    }

    private void validate(float[] vector, int expectedDimensions) {
        if (vector == null || vector.length != expectedDimensions) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector contains non-finite value");
            }
        }
    }
}
~~~

SourceVectorRecord và TargetVectorWriter là abstraction minh họa do ứng dụng định nghĩa, không phải class built-in của Spring AI. Mapper phải dùng allowlist metadata, giữ đúng tenant/namespace và không chuyển secret hoặc raw field không được phê duyệt.

Nếu target API có batch limit, chia list trước khi gọi upsert. Nếu batch thành công một phần, writer cần trả trạng thái từng item hoặc cho phép xác định chính xác item cần retry.

## 11. Shadow read và so sánh source/target

Trước khi chuyển traffic, có thể gửi cùng query tới cả hai backend:

1. Query chính vẫn đọc source.
2. Một bản query an toàn được chạy trên target.
3. Cả hai dùng cùng embedding generation, filter, topK và corpus snapshot tương đương.
4. So sánh ID, rank, relevance, filter correctness và latency.
5. Chỉ ghi telemetry đã làm sạch; không lưu raw query hoặc nội dung nhạy cảm.

Shadow read cần giới hạn tỷ lệ vì tăng tải và chi phí. Nếu target chưa có đủ dữ liệu, kết quả shadow chưa thể dùng để kết luận chất lượng cuối.

### 11.1. Đánh giá khác biệt kết quả

Khi source và target trả kết quả khác nhau, phân loại nguyên nhân:

- Dữ liệu thiếu hoặc stale.
- Mapping ID/metadata sai.
- Filter semantics khác.
- Metric hoặc normalization khác.
- ANN index và search parameters khác.
- Consistency delay.
- Tie hoặc thứ tự kết quả khác khi score gần nhau.

Không tự động coi mọi khác biệt ID là lỗi dữ liệu. Dùng relevance labels và exact baseline nếu cần phân biệt chất lượng ANN với semantics backend.

## 12. Cutover theo từng bước

Chỉ chuyển traffic khi các tiêu chí đã được thống nhất và đo được:

- Contract test source và target đều pass.
- Backfill coverage đạt ngưỡng.
- Reconciliation không còn mismatch chưa giải thích.
- Outbox/CDC backlog về 0 hoặc dưới ngưỡng cho phép.
- Filter correctness và tenant isolation pass.
- Retrieval quality đạt ngưỡng.
- Latency p95/p99 và throughput đạt SLO.
- Delete visibility đáp ứng SLA.
- Có rollback plan và người trực vận hành.

### 12.1. Canary

Chuyển một nhóm tenant hoặc tỷ lệ traffic nhỏ sang target:

1. Chọn nhóm canary có dữ liệu đại diện.
2. Chuyển read traffic trước, giữ write synchronization.
3. Theo dõi lỗi, latency, empty-result rate và relevance.
4. Mở rộng theo các đợt.
5. Dừng rollout nếu vượt ngưỡng.
6. Chỉ chuyển toàn bộ khi canary ổn định.

Nếu target cần một active generation pointer, cập nhật pointer theo cơ chế nhất quán. Mỗi request phải dùng một backend/generation đã chọn từ đầu đến cuối, tránh đọc source ở bước đầu rồi target ở bước sau.

### 12.2. Cutover read và write

Có thể chọn thứ tự:

- **Read cutover:** chuyển query sang target trong khi source vẫn là nơi ghi chính; tiếp tục replicate thay đổi.
- **Write cutover:** chuyển ingestion sang target sau khi target đã theo kịp.
- **Source freeze:** trong cửa sổ ngắn, chặn write, xử lý watermark cuối, xác minh rồi chuyển cả read/write.

Read cutover trước giúp quan sát chất lượng target khi vẫn có nguồn dữ liệu cũ để so sánh. Write cutover cần bảo đảm không còn consumer ghi vào source ngoài dự kiến.

## 13. Rollback

Rollback phải được thiết kế trước khi cutover. Các tình huống kích hoạt:

- Contract test hoặc runtime error xuất hiện sau cutover.
- Filter/tenant isolation sai.
- Recall hoặc relevance giảm vượt ngưỡng.
- Latency p95/p99 vượt SLO.
- Delete không đáp ứng SLA.
- Target mất khả năng ghi hoặc truy vấn.
- Chi phí hoặc giới hạn provider vượt ngân sách.

Các bước rollback:

1. Dừng mở rộng canary hoặc traffic mới.
2. Chuyển read pointer về source.
3. Khôi phục write routing về source hoặc giữ dual-write trong lúc sửa.
4. Kiểm tra source đã nhận mọi thay đổi mới nhất chưa.
5. Replay outbox/CDC để bắt kịp source nếu cần.
6. Xác nhận filter và tenant context ở source.
7. Giữ target để điều tra, không xóa dữ liệu migration ngay.

Nếu target đã nhận write nhưng source không được đồng bộ, rollback có thể làm mất cập nhật. Vì vậy, cần tiếp tục dual-write hoặc có outbox đủ khả năng replay cho tới khi hết rollback window.

Không xóa source ngay sau khi cutover. Chỉ retire khi hết thời hạn rollback, đã xác nhận không còn consumer và đã xử lý retention/deletion.

## 14. Bảo mật và quyền riêng tư trong migration

Migration có thể tạo thêm nhiều bản sao vector và metadata. Cần kiểm soát:

- Credential riêng cho migration worker, quyền tối thiểu.
- TLS và mã hóa storage/backup theo yêu cầu.
- Tenant/namespace mapping chính xác.
- Metadata allowlist và classification.
- Không log raw document, query, vector payload hoặc secret.
- Bảo vệ snapshot, export, checkpoint và dead-letter queue.
- Kiểm soát quyền truy cập trực tiếp vào source và target.
- Xóa artifact tạm sau khi migration hoàn tất.
- Thực hiện delete/tombstone trên cả hai backend trong migration window.

Nếu target đặt ở region hoặc nhà cung cấp khác, đánh giá lại data residency, retention, backup và điều khoản xử lý dữ liệu trước khi copy.

## 15. Vận hành và theo dõi migration

Các metric nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| migration_total_records | Tổng record trong snapshot |
| migration_copied_records | Record đã ghi vào target |
| migration_failed_records | Record lỗi cuối cùng |
| migration_retry_count | Số lần retry |
| migration_lag | Độ trễ đồng bộ source → target |
| migration_mismatch_count | ID/hash/metadata mismatch |
| migration_rate | Record mỗi giây |
| target_write_latency | Độ trễ ghi target |
| target_search_latency | Độ trễ query target |
| delete_visibility_delay | Thời gian xóa có hiệu lực |
| filtered_recall_at_k | Recall trong tập filter |
| tenant_filter_violation | Số lần kết quả vi phạm tenant filter |

Không dùng raw query, email hoặc document text làm metric label. Dùng mã nhóm, trạng thái và số liệu tổng hợp.

### 15.1. Pause và resume

Migration worker cần hỗ trợ:

- Pause/resume.
- Checkpoint bền vững.
- Retry theo loại lỗi.
- Dead-letter cho record không thể chuyển.
- Giới hạn concurrency và batch size.
- Backpressure khi target chậm hoặc rate limit.
- Reconciliation sau restart.

Nếu client timeout sau khi target có thể đã ghi thành công, retry phải idempotent. Không giả định timeout đồng nghĩa thao tác chưa xảy ra.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra ứng dụng khởi động | Không phát hiện semantics khác | Chạy contract test trên cả hai adapter |
| Giả định add luôn là upsert | Tạo duplicate hoặc ghi đè sai | Định nghĩa duplicate/upsert contract và test |
| So sánh raw score giữa provider | Kết luận sai về relevance | So sánh rank/ID và qrels; hiệu chỉnh score nếu cần |
| Bỏ qua filter mapping | Rò rỉ tenant hoặc thiếu kết quả | Contract test filter và tenant isolation |
| Chỉ so sánh row count | Không phát hiện ID/hash/metadata sai | Reconcile theo logical ID và content hash |
| Backfill không checkpoint | Restart gây bỏ sót hoặc duplicate | Idempotency key và job state bền vững |
| Chỉ copy snapshot | Mất create/update/delete phát sinh | Dual-write hoặc outbox/CDC |
| Không đo delete visibility | Dữ liệu đã xóa vẫn xuất hiện | Đặt SLA và polling contract |
| Chuyển model cùng backend | Không phân biệt nguyên nhân chất lượng thay đổi | Giữ embedding generation trong migration storage |
| Cutover toàn bộ ngay | Rủi ro diện rộng | Shadow read và canary |
| Xóa source ngay | Không thể rollback hoặc reconcile | Giữ rollback window |
| Log payload migration | Rò rỉ dữ liệu qua observability | Log ID đã làm sạch và trạng thái |

## 17. Quy trình triển khai mẫu

1. **Đóng băng contract:** chốt write, read, filter, delete, consistency, dimension và metric.
2. **Inventory:** thống kê corpus, namespace, metadata, ID và workload.
3. **Compatibility review:** lập mapping source-target và ghi nhận phần không tương thích.
4. **Tạo target:** schema/collection, index, credential và quyền.
5. **Chạy contract suite:** cùng test suite trên source và target.
6. **Chạy retrieval benchmark:** query set cố định, qrels và filter đại diện.
7. **Chụp snapshot:** ghi watermark và xác định tập dữ liệu cần copy.
8. **Backfill:** batch, checkpoint, idempotency và retry.
9. **Đồng bộ delta:** dual-write hoặc outbox/CDC.
10. **Reconcile:** kiểm tra ID, hash, metadata, delete và backlog.
11. **Shadow read:** so sánh kết quả và latency trên workload được phép.
12. **Canary:** chuyển nhóm nhỏ sang target.
13. **Cutover:** chuyển read/write theo watermark và pointer nhất quán.
14. **Rollback window:** giữ source và khả năng replay.
15. **Retire:** xóa source theo retention policy sau khi hết rollback.

## 18. Checklist trước khi cutover

- [ ] Contract chuẩn đã định nghĩa cho add/upsert, search, filter, delete và consistency.
- [ ] Embedding model, revision, dimension, normalization và metric được giữ tương thích.
- [ ] ID, namespace và metadata mapping đã được kiểm thử.
- [ ] Contract suite pass trên source và target.
- [ ] Test tenant isolation và ACL pass.
- [ ] Filter semantics và delete visibility đáp ứng yêu cầu.
- [ ] Retrieval quality được so sánh trên query set cố định.
- [ ] Backfill có snapshot, checkpoint, idempotency và retry giới hạn.
- [ ] Dual-write hoặc outbox/CDC bắt kịp create/update/delete.
- [ ] Reconciliation không còn mismatch chưa giải thích.
- [ ] Latency, throughput, cost và storage nằm trong ngân sách.
- [ ] Shadow read và canary đạt tiêu chí.
- [ ] Rollback đã được diễn tập và source còn khả dụng.
- [ ] Log/trace không chứa payload nhạy cảm.
- [ ] Có kế hoạch retire, retention và deletion cho source.

## 19. Ghi nhớ

- VectorStore abstraction giảm phụ thuộc provider nhưng không bảo đảm semantics của mọi backend giống nhau.
- Contract test phải kiểm tra write/upsert, search, filter, delete, consistency, error và tenant isolation.
- Dimension bằng nhau chưa đủ; metric, normalization và embedding generation cũng phải tương thích.
- ID và metadata mapping cần ổn định, có thể đối chiếu và idempotent.
- Backfill phải có snapshot, checkpoint, retry và reconciliation.
- Dual-write hoặc outbox/CDC giúp đồng bộ thay đổi phát sinh trong lúc copy.
- Shadow read và canary giúp đánh giá target trước khi chuyển toàn bộ traffic.
- Rollback cần giữ source và bảo đảm dữ liệu mới có thể replay hoặc đồng bộ ngược.
- Chỉ retire source sau khi hết rollback window và hoàn tất retention/deletion.

Đổi vector store là một migration về dữ liệu và hành vi truy xuất. Khi contract được định nghĩa rõ, cùng một bộ test chạy trên cả hai backend, dữ liệu được backfill và đồng bộ có kiểm soát, nhóm phát triển có thể chuyển storage mà vẫn giữ đúng semantics, chất lượng retrieval và ranh giới bảo mật của ứng dụng Spring AI.

## Tài liệu tham khảo

- Spring AI Reference – Vector Store API: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference – Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- pgvector – Querying, indexing and filtering: https://github.com/pgvector/pgvector
- PostgreSQL – Logical Decoding: https://www.postgresql.org/docs/current/logicaldecoding.html
