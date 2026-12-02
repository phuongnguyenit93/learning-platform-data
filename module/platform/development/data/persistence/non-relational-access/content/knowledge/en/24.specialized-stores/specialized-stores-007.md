# Quản lý phiên bản mô hình tạo vectơ và dữ liệu cần lập chỉ mục lại

## 1. Tại sao nâng cấp mô hình embedding không chỉ là thay một tên model?

Một dịch vụ Java đang tìm kiếm ngữ nghĩa tài liệu bằng embedding model `embed-v1`. Mỗi đoạn văn bản được đổi thành vectơ 768 chiều rồi lưu vào một kho chuyên dụng. Khi đội ML chuyển sang `embed-v2`, họ muốn thay cấu hình Java thành tên model mới và tiếp tục truy vấn dữ liệu đã lưu.

Thay đổi đó có thể gây lỗi nghiêm trọng:

- Model mới xuất **1024 chiều** nên kho từ chối truy vấn trên index 768 chiều.
- Model mới vẫn **768 chiều** nhưng tọa độ biểu diễn đã thay đổi: kết quả tìm kiếm trở nên vô nghĩa hoặc giảm chất lượng.
- Model mới dùng tokenizer, instruction prefix hoặc normalization khác, nên một câu hỏi không còn được đưa vào cùng không gian với các đoạn lưu trong chỉ mục cũ.
- Dữ liệu nguồn đã sửa/xóa nhưng vectơ không được cập nhật, khiến hệ trả tài liệu lỗi thời hoặc không còn quyền truy cập.
- Backfill hàng triệu documents chạy nhiều giờ, trong lúc dữ liệu nguồn vẫn liên tục được sửa; nếu không có cơ chế bắt kịp thay đổi, chỉ mục mới bị thiếu các cập nhật xảy ra giữa lúc xây dựng.
- Đổi alias tới index mới trước khi mọi document và deletion events được xử lý có thể gây thiếu dữ liệu, trùng nội dung hoặc làm lộ dữ liệu đã bị xóa.

Vì vậy “đổi model embedding” là một **thay đổi schema dữ liệu, hợp đồng truy vấn và quy trình migration**, không chỉ là thay một dòng cấu hình.

Bài **“Quản lý phiên bản mô hình tạo vectơ và dữ liệu cần lập chỉ mục lại”** nằm trong chương **Kho chuyên dụng**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát Java truy cập các mô hình NoSQL document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi. Trong bối cảnh đó, kho vectơ có thể là một **read model/search projection** được đồng bộ từ các nguồn dữ liệu có thẩm quyền.

Mục tiêu học tập:

1. Nhận diện chính xác **phiên bản embedding pipeline**, không chỉ một tên model.
2. Phân loại các thay đổi cần **tính lại vectơ**, **xây lại chỉ mục ANN**, **cập nhật metadata** hay **không cần migration**.
3. Thiết kế metadata provenance liên kết source version, chunker, model, dimensions, metric và index generation.
4. Xây quy trình **backfill + CDC/outbox + watermark**, chống missed updates và duplicate processing.
5. Triển khai dual-index/blue-green với cutover nguyên tử ở lớp alias/router và có rollback.
6. Viết adapter Java bảo vệ dimension, version, tenant, revision, idempotency và query/read consistency.
7. Kiểm định chất lượng truy xuất, độ đầy đủ, an toàn quyền truy cập, chi phí và giới hạn tài nguyên.
8. Xác định sự khác biệt giữa những kho như Qdrant, Milvus, Weaviate, Elasticsearch/OpenSearch và pgvector.

## 2. Embedding là dữ liệu dẫn xuất, không phải nội dung nguồn

Một ứng dụng hỏi đáp nội bộ có thể có pipeline:

```mermaid
flowchart LR
    S["MongoDB / Cassandra / Neo4j / Object store"] --> O["CDC hoặc outbox"]
    O --> P["Chuẩn hóa + phân đoạn"]
    P --> M["Embedding model + tokenizer"]
    M --> E["Vector documents + provenance"]
    E --> I[("Vector index / ANN store")]
    Q["User query"] --> QM["Query embedding cùng contract"]
    QM --> I
    I --> R["Filter quyền + rerank + trả kết quả"]
```

**Dữ liệu nguồn** là tài liệu, mô tả sản phẩm, sự kiện hoặc tri thức nghiệp vụ. Embedding là **dữ liệu dẫn xuất** được sinh từ phiên bản cụ thể của nguồn và một pipeline. Một vectơ không chứa đầy đủ thông tin để tái tạo văn bản gốc hoặc bảo đảm provenance.

Nếu cần rebuild:

- Tìm lại bản gốc có thể truy xuất.
- Đọc version/revision của nội dung.
- Chạy cùng chính sách chuẩn hóa, tách chunk và model cần dùng.
- Ghi vectơ vào index thế hệ mới.
- Áp quyền truy cập hiện tại và deletion events đã được ghi nhận.
- Kiểm tra tính đầy đủ/chất lượng trước khi chuyển traffic.

### 2.1. Kho vectơ thường không nên là nguồn sự thật duy nhất

Một vector DB có thể lưu payload, tags hoặc một phần văn bản, nhưng nếu dùng làm **nguồn duy nhất** để rebuild khi đổi model thì có thể gặp:

- Chunks đã bị cắt và không đủ ngữ cảnh gốc.
- Văn bản đã chuẩn hóa mất format/ngôn ngữ/metadata.
- Payload bị truncation hoặc thiếu version/attachment.
- Dữ liệu đã bị thay đổi mà không lưu revision lịch sử.
- Không có bằng chứng quyền sử dụng nội dung và deletion request.
- Không có event log để bắt kịp cập nhật trong lúc backfill.

Thiết kế tốt thường giữ **authoritative source + event/revision stream** và coi vector index là projection có thể dựng lại.

### 2.2. Tìm kiếm vectơ khác tìm theo ID

Một `GET document by ID` yêu cầu trả đúng record. Một `nearestNeighbors(queryVector)` thường tìm lân cận theo metric/ANN index và có thể trả kết quả **xấp xỉ**. Đổi embedding hoặc index có thể thay top-K ngay cả khi văn bản không đổi.

Cần đánh giá hai loại tính đúng đắn:

- **Data correctness:** mỗi chunk thuộc đúng source revision, tenant, deletion state, model version.
- **Retrieval quality:** recall@K, MRR, nDCG, precision, ranking/hybrid relevance theo bộ câu hỏi kiểm định.

Một migration có thể đúng data completeness nhưng chất lượng tìm kiếm giảm.

## 3. “Version của mô hình” thực chất là một hợp đồng embedding

Tên `text-embedding-model` chưa đủ để so sánh hai vectơ. Một **embedding contract** nên bao gồm:

| Thành phần | Cần pin/ghi gì? | Nếu đổi |
| --- | --- | --- |
| Provider/runner | Tên dịch vụ/model runtime | Có thể đổi implementation hoặc tokenizer |
| Model identity | Model ID, checkpoint/revision/digest khi có | Có thể thay không gian embedding |
| Dimensions | Số chiều đầu ra thực tế | Có thể gây lỗi schema/ANN index |
| Input role | Query vs document/passage encoder | Hai mode có thể có prefix/encoder khác nhau |
| Tokenizer | Version/tokenization rules | Thay input thực tế của model |
| Preprocessing | Normalization, Unicode, language, stripping markup | Thay embedding của cùng nội dung |
| Chunking | Cách chia, window, overlap, separator | Thay tập đoạn và ID |
| Prompt/instructions | Prefix/instruction khi model yêu cầu | Có thể đổi kết quả embedding |
| Vector postprocessing | L2 normalize, clipping, quantization | Thay metric và ranking |
| Distance/similarity | Cosine, dot product, Euclidean | Thay cách tính lân cận |
| Index schema | Field/collection, ANN algorithm/config | Có thể cần rebuild index |
| Content provenance | Source revision, tenant, ACL và deletion state | Thay tính hợp lệ của dữ liệu |

Điểm then chốt:

> **Hai vectơ cùng 768 chiều có thể không nằm trong cùng không gian ý nghĩa.** Dimension check chỉ bắt lỗi hình dạng, không chứng minh tương thích semantic.

### 3.1. Model alias không nhất thiết là một revision bất biến

Một provider có thể cung cấp tên model cố định hoặc alias “latest”, nhưng implementation thực sự có thể thay đổi theo chính sách triển khai. Khi tái lập migration cần:

- Dùng model revision/digest bất biến nếu provider hỗ trợ.
- Ghi provider/model ID cùng pipeline version.
- Ghi một **contract fingerprint** từ cấu hình quan trọng.
- Lưu benchmark trước/sau triển khai.
- Có cách nhận biết khi provider thay model mà client vẫn dùng cùng tên.
- Nếu không thể pin backend revision, ghi rõ hạn chế về reproducibility.

Không mặc định một tên model public là một guarantee vĩnh viễn về vectơ tạo ra.

### 3.2. Query và document không phải lúc nào dùng input giống nhau

Một số mô hình bi-encoder dùng prefix hoặc hướng dẫn khác:

```text
Document input:
  "passage: Cách cấu hình CqlSession trong Java"

Query input:
  "query: kết nối Cassandra Java thế nào?"
```

Khác prefix có thể là **đúng theo contract của model**. Nhưng query pipeline phải sử dụng phiên bản model tương thích với document pipeline của cùng index. Không dùng “document encoder v1” và “query encoder v2” nếu model không hỗ trợ cross-version matching.

### 3.3. Embedding contract fingerprint

Ví dụ manifest:

```json
{
  "contractId": "kb-docs-embed-2026-11-v2",
  "model": {
    "provider": "self-hosted",
    "name": "encoder-v2",
    "revision": "sha256:MODEL_CHECKPOINT_DIGEST"
  },
  "dimensions": 1024,
  "documentPrefix": "passage: ",
  "queryPrefix": "query: ",
  "normalization": "l2",
  "metric": "cosine",
  "preprocessingVersion": "text-clean-v3",
  "chunkerVersion": "semantic-512-overlap64-v2",
  "payloadSchemaVersion": 4,
  "indexGeneration": "knowledge-v12"
}
```

Các giá trị mang tính minh họa. Một bản manifest thật cần canonical serialization và checksum/digest để các Java services xác minh cùng contract trước khi ghi/truy vấn.

## 4. Phân biệt model version, pipeline version và index generation

Ba version có vòng đời khác nhau:

| Loại | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Model version** | Tham số học được/model artifact và input mode | `encoder-v2@checkpoint-A` |
| **Pipeline/embedding contract version** | Preprocess, chunking, model, normalize, metric | `kb-embedding-v2` |
| **Index generation** | Bản build vật lý/collection/alias được triển khai | `kb_vectors_g012` |

Hai index generations có thể chứa **cùng embeddings** nhưng khác HNSW parameters hoặc shard layout. Ngược lại, hai pipeline versions có thể sinh embeddings khác nhau dù cùng model name.

### 4.1. Index generation là đơn vị triển khai/cutover

Ví dụ:

```text
knowledge_vectors_v11  -> embedding-contract-v1, dim 768
knowledge_vectors_v12  -> embedding-contract-v2, dim 1024

READ_ALIAS=knowledge_vectors_current
  trước: v11
  sau:  v12
```

Không ép trực tiếp tất cả documents 1024 chiều vào collection/index 768 chiều hiện có; hầu hết vector field schemas cố định dimension ở mức index/collection, và một số engine còn yêu cầu metric cố định.

### 4.2. Embedding pipeline version khác release version của ứng dụng Java

Java service có thể deploy version `2.9.1` nhưng vẫn dùng embedding contract `v1`; một deployment khác dùng code v2 nhưng rollout mới chỉ 10% queries vào index v2.

Dùng **feature flags và manifest** để điều khiển version dữ liệu độc lập với application release. Không suy “app code v2” = “mọi embeddings được tính bằng model v2”.

### 4.3. Cần identity cho cả chunk và nguồn

Một vector point nên biết:

```text
tenantId
sourceType
sourceId
sourceRevision
chunkerVersion
chunkId
embeddingContractId
indexGeneration
contentHash
aclRevision
deleted/active state (theo design)
```

Nếu thiếu `sourceRevision`, một batch cũ có thể ghi đè embedding mới của một tài liệu đã được cập nhật trong lúc migration.

## 5. Mô hình dữ liệu cho một vector point có thể kiểm toán

Ví dụ một record được lưu cạnh vectơ:

```json
{
  "pointId": "tenant-A:article-701:rev-42:chunk-03:contract-v2",
  "vector": [0.012, -0.087, 0.031],
  "payload": {
    "tenantId": "tenant-A",
    "sourceType": "ARTICLE",
    "sourceId": "article-701",
    "sourceRevision": 42,
    "contentHash": "sha256:...",
    "chunkIndex": 3,
    "chunkCount": 8,
    "chunkerVersion": "chunk-v2",
    "embeddingContractId": "contract-v2",
    "modelRevision": "checkpoint-2026-11",
    "indexGeneration": "knowledge-v12",
    "aclRevision": 9,
    "sourceUpdatedAt": "2026-11-29T08:00:00Z"
  }
}
```

Vectơ 3 chiều trong JSON chỉ để minh họa cấu trúc, **không phải** vectơ hợp lệ cho contract 1024 chiều ở phần trước. Hệ thật phải kiểm tra đúng số chiều khi upsert.

### 5.1. Point ID ổn định nhưng không gây update cũ thắng update mới

Có hai hướng identity:

1. **Per-revision ID:** ID chứa `sourceRevision` và `contractVersion`, mỗi revision sinh point riêng. Cần cleanup/filter active revision để không trả tài liệu cũ.
2. **Stable logical chunk ID:** ID có `tenant/source/chunkIndex/contract`, update thay vec hiện tại. Cần guard về revision để một worker trễ **không overwrite** bản mới.

Nếu kho vectơ không hỗ trợ conditional update/CAS theo revision, nên quản lý version ở authoritative projection coordinator, serialize updates per source, hoặc dùng per-revision immutable IDs với active marker/cutover an toàn. Không tin last-write-wins của vector DB tự biết revision mới hơn.

### 5.2. Chunk count có thể thay đổi

Nếu văn bản rút ngắn từ 8 chunks xuống 5, chỉ upsert chunks 0–4 **không xóa** chunks 5–7 cũ. Khi cập nhật một document, cần:

- Biết danh sách point IDs cũ.
- Xóa các chunks không còn thuộc revision mới.
- Upsert chunks mới.
- Giữ atomic visibility hoặc dùng generation marker nếu engine không hỗ trợ atomic replace tập points.
- Không để old chunks còn trả kết quả ngoài ý muốn.

### 5.3. Content hash giúp tránh tính embedding thừa

`contentHash` từ nội dung **sau chuẩn hóa** + các input ảnh hưởng embedding giúp xác định khi nào embeddings có thể tái sử dụng.

Ví dụ:

```text
hashInput =
  embeddingContractFingerprint
  + normalizedChunkText
  + documentPrefix
  + language/mode relevant to encoder
```

Hai tài liệu có cùng text có thể reuse vector kết quả nếu **cùng model contract**, nhưng quyền, tenant, nguồn, attribution và kết quả filter vẫn cần record riêng. Không dùng shared dedupe cache làm đường lộ nội dung giữa tenants.

### 5.4. ACL metadata có thể thay đổi mà không cần reembed

Một tài liệu giữ nguyên text nhưng user group quyền thay đổi. Có thể chỉ cần **cập nhật metadata ACL/filter** trong vector DB nếu index hỗ trợ. Tuy vậy mọi truy vấn phải áp quyền hiện hành; không giữ snapshot/ACL cũ làm giấy phép xem dữ liệu đã bị thu hồi.

## 6. Phân loại các thay đổi để quyết định việc cần làm

Không phải thay đổi nào cũng buộc gọi model lại.

| Thay đổi | Tính lại embedding? | Xây lại ANN index? | Lưu ý |
| --- | --- | --- | --- |
| Đổi model/checkpoint | **Thường có** | Thường có, index thế hệ mới | Cùng chiều vẫn không cùng không gian |
| Đổi output dimension | **Có** | **Có** | Schema dimension không tương thích |
| Đổi query prefix riêng, documents không đổi | Có thể không cho documents, nhưng phải kiểm định | Tùy | Cùng compatible model contract? |
| Đổi document preprocessing | **Có** cho dữ liệu ảnh hưởng | Có thể cần rebuild | Hash normalized text đổi |
| Đổi chunk size/overlap | **Có** | **Có** do tập points đổi | Chunk IDs/count/positions đổi |
| Đổi normalization vectơ | **Có thể tính lại từ vector hiện có** nếu đủ thông tin | Thường cần build/cập nhật vector/index | Không nhất thiết gọi encoder |
| Đổi cosine ↔ dot product | Tùy normalization/engine | Thường cần đổi index metric | Ranking có thể khác |
| Thay HNSW `M`/`efConstruction` | Không | **Có thể cần rebuild ANN** tùy engine | Embeddings giữ nguyên |
| Thay `efSearch`/query parameters | Không | Thường không | Cần benchmark recall/latency |
| Thêm filter metadata/ACL | Không | Tùy index metadata engine | Cần cập nhật mọi point có liên quan |
| Thay tên hiển thị không tham gia embedding | Không | Không | Chỉ update payload |
| Sửa nội dung source document | **Có cho chunks bị ảnh hưởng** | Thường index cập nhật points | Không nhất thiết rebuild toàn corpus |
| Xóa nguồn/thu hồi quyền | Không | Cần delete/update filter state | Ưu tiên correctness/privacy |
| Thay field typed filter/index schema | Không nếu text không đổi | Có thể cần reindex metadata | Tùy engine |
| Thay hybrid BM25 analyzer | Không cho vector | **Có thể cần rebuild inverted index** | Hybrid score thay |
| Đổi embedding cache key policy | Tùy hiệu lực cache | Không mặc nhiên | Không reuse vector sai contract |

**Quy tắc:** "Re-embedding" = tính lại vectơ từ input; "reindexing" = xây/cập nhật cấu trúc index chứa vectơ/metadata. Chúng thường đi cùng, nhưng **không đồng nghĩa**.

### 6.1. Cùng số chiều nhưng khác model

```text
encoder-A: [ 0.10, -0.30, 0.82, ...] dim=768
encoder-B: [-0.71,  0.14, 0.01, ...] dim=768

Query từ B dùng để tìm nearest document vectors A:
  không có guarantee relevance hữu ích
```

Metric cosine vẫn trả một số, nhưng số đó không chứng minh semantic similarity. Thêm version filter để không trộn model, hoặc query bằng đúng model hợp lệ cho index.

### 6.2. Embedding projection được thay thế, nguồn không được xóa bừa

Khi index v2 đã sẵn sàng, rollback có thể cần index v1 trong một thời hạn. Không delete source records hoặc xóa embeddings v1 ngay khi mới cắt một phần traffic, trừ khi lifecycle/privacy policy yêu cầu khác.

## 7. Normalization, metric và lượng tử hóa (quantization)

Trong tìm kiếm vectơ, chọn metric là một phần của hợp đồng.

| Metric | Ý nghĩa khái quát | Điểm cần lưu ý |
| --- | --- | --- |
| Cosine similarity/distance | Góc giữa các vectơ | Cần zero-vector policy; engine có thể normalize |
| Dot product/inner product | Tích vô hướng | Norm ảnh hưởng score nếu chưa normalized |
| Euclidean/L2 distance | Khoảng cách hình học | Nhạy với scale/norm |
| Hamming/quantized metrics | Trên vector mã hóa/quantized | Phụ thuộc representation và ANN engine |

Nếu các vectơ đều **unit-normalized**, một số metric cho thứ tự lân cận tương đương trong điều kiện toán học nhất định, nhưng **score scale** và cách triển khai/index engine có thể khác. Không coi metric switch là safe migration nếu chưa benchmark trên dữ liệu thực.

### 7.1. Zero, NaN và Infinity không được đưa vào vector store mù

Validator phải kiểm tra:

- Số chiều chính xác.
- Mọi phần tử là số hữu hạn.
- Nếu contract yêu cầu normalization, norm hợp lệ và không zero.
- Không có vector rỗng/shape sai.
- Model response tương ứng input index đúng, không đảo batch order.

### 7.2. Quantization có thể không cần gọi lại model

Nếu index từ float32 chuyển sang scalar quantization/PQ, có thể tái dùng **vectơ gốc** để build index quantized nếu được lưu và engine hỗ trợ. Nếu chỉ còn bản mã hóa mất thông tin, muốn đổi scheme có thể cần lấy raw embeddings hoặc reembed.

Vì vậy lưu raw vectors ngoài vector index có thể là một **tradeoff**: giảm cost reembedding, nhưng tăng storage, privacy footprint và vòng đời xóa. Chọn theo chi phí/quyền/khả năng phục hồi.

## 8. Dữ liệu nào thật sự cần lập chỉ mục lại?

Xây một inventory trước khi chạy migration:

1. **Nguồn authoritative**: collections/tables/paths nào cấp dữ liệu?
2. **Điều kiện thuộc corpus**: loại tài liệu, tenant, locale, trạng thái published, retention.
3. **Chính sách xóa**: source hard delete, logical delete, privacy erasure.
4. **Phạm vi embedding**: title, body, tags, OCR, metadata nào tham gia input?
5. **Version of source**: revision/sequence/updatedAt có bảo đảm monotonic không?
6. **Phạm vi chỉ mục**: collection/vector field/index alias, shards/partitions.
7. **Tài liệu không có text**: skip, keyword-only, hoặc xử lý multimodal.
8. **Dữ liệu lỗi/hỏng**: encoding, null, oversized, unauthorized.
9. **Backfill exclusions**: records hết TTL hoặc revoked tại watermark.
10. **Ghi nhận provenance**: thiếu model/chunker version ở dữ liệu legacy có cần rebuild toàn bộ?

Ví dụ manifest corpus:

```json
{
  "datasetId": "knowledge-base",
  "tenantScope": "all-authorized-tenants",
  "sources": [
    "mongo:articles",
    "cassandra:events_by_account"
  ],
  "eligibilityPolicyVersion": "public-documents-v4",
  "sourceSnapshotWatermark": "opaque-source-token",
  "targetContractId": "kb-embedding-v2",
  "targetIndexGeneration": "knowledge-v12",
  "expectedDocumentCount": 1200000,
  "estimatedChunkCount": 5400000
}
```

Các số lượng là ví dụ ước tính cho capacity planning, **không phải bằng chứng hoàn thành**. Phải tính thực tế theo số documents/chunks được xử lý, loại bỏ và lỗi.

### 8.1. Đừng lấy một biến `updatedAt > T0` làm CDC mặc định an toàn

Nếu timestamp do nhiều writers đặt, clock có thể lệch; một record sửa lúc T1 nhưng có updatedAt cũ vẫn lọt khỏi incremental query. Khi cần đồng bộ chính xác, ưu tiên **change stream/log sequence/transactional outbox** có checkpoint/ordering được xác nhận theo loại nguồn.

Nếu chỉ có updatedAt, phải chấp nhận limitations, dùng overlap window/reconcile scan và giải quyết update cũ ghi đè mới bằng revision/version.

### 8.2. Dữ liệu cần reindex không phải tất cả tài liệu từng tồn tại

Một source document đã bị xóa theo quyền riêng tư không được hồi sinh trong target index chỉ vì xuất hiện trong backup cũ. Backfill cần một **deletion ledger/tombstone policy** tương ứng, xử lý delete events đến sau và trước khi source record được đọc.

## 9. Chuỗi dữ liệu: source → preprocess → chunk → embed → upsert

Một worker reindex:

```mermaid
flowchart TD
    SRC["Read source revision + ACL"] --> VALID{"Eligible & not deleted?"}
    VALID -->|No| DEL["Delete/skip target points"]
    VALID -->|Yes| CLEAN["Normalize text v3"]
    CLEAN --> SPLIT["Chunker v2"]
    SPLIT --> HASH["Compute content/contract hashes"]
    HASH --> CACHE{"Embedding cache valid?"}
    CACHE -->|Yes| REUSE["Reuse compatible vector"]
    CACHE -->|No| EMB["Call pinned embedding model"]
    EMB --> CHECK["Validate dim/finite/norm"]
    REUSE --> CHECK
    CHECK --> UPSERT["Upsert target generation"]
    UPSERT --> REC["Persist per-source result/progress"]
```

Ở mọi bước cần giữ:

```text
tenantId + sourceId + sourceRevision
+ chunkerVersion + embeddingContractId
+ operationId + targetGeneration
```

Nếu mất những key này giữa queue, embedding service và vector upsert, khó phát hiện một output cũ ghi nhầm vào thế hệ index mới.

### 9.1. Chunk IDs không chỉ là số thứ tự

Một document mới có thể làm chunk boundaries dịch chuyển: chunk-03 của revision 42 không còn là cùng nội dung ở revision 43. ID nên gắn với source revision và chunker contract, hoặc có một chiến lược delete-old-points rõ ràng.

### 9.2. Batch embeddings cần map đúng outputs

Một model API nhận 32 text chunks có thể trả embeddings theo index/input order và metadata. Java phải kiểm tra count, input IDs và response mapping theo hợp đồng provider. Một response thiếu/mismatch không nên im lặng gán vector của chunk A cho chunk B.

### 9.3. Preprocessing không được âm thầm đổi giữa các workers

Nếu worker pod A deploy `text-clean-v3`, pod B vẫn là `text-clean-v2` nhưng cả hai ghi vào cùng target index v12, một corpus có thể trộn hai không gian/preprocessing khác nhau. Pin contract trong job manifest, verify fingerprint khi bắt đầu và trước mỗi batch.

## 10. Chọn cách nâng cấp: in-place, parallel field hay blue-green

Có ba cách chính:

| Phương án | Cách làm | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **In-place overwrite** | Ghi embeddings mới vào cùng vector field/collection | Ít tài nguyên đích | Trộn model trong migration, rollback khó, index dimension có thể không đổi được |
| **Parallel named vectors** | Giữ vectors v1/v2 như hai fields/named vectors | So sánh/routing theo field, reuse payload | Tăng storage, cấu hình và filter phức tạp |
| **Blue-green index/collection** | Xây thế hệ mới rồi chuyển alias/router | Isolation, kiểm chứng, rollback rõ | Cần double storage và đồng bộ thay đổi |

**Blue-green** thường dễ kiểm toán khi đổi model/dimensions/chunker lớn, vì không đưa v1 và v2 vào cùng một logical vector field trong thời gian backfill.

### 10.1. In-place chỉ nên dùng khi có chứng minh rõ

Có thể phù hợp với small test corpus hoặc bản rebuild offline có maintenance window. Không overwrite hàng triệu vectơ v1 bằng v2 trong cùng index live mà query encoder v1 vẫn chạy; chất lượng giảm âm thầm trong thời gian chuyển tiếp.

### 10.2. Named vectors có giới hạn engine cụ thể

Một số kho hỗ trợ nhiều vectơ có tên trên mỗi object/point hoặc multi-vector collections. Ví dụ khái niệm:

```json
{
  "id": "doc-701-chunk-03",
  "vectors": {
    "embedding_v1": [0.1, 0.2],
    "embedding_v2": [0.4, 0.5, 0.6]
  }
}
```

Các vectơ rút gọn để minh họa, không cùng dimensions thực. Truy vấn phải chọn **vector name** tương ứng; không gửi query v2 vào vector field v1.

Named vectors giảm số record payload trùng, nhưng update document/ACL/point lifecycle và rollback có thể phức tạp hơn hai collections tách biệt. Tùy product/version, việc thêm vector name hoặc thay dimensions có thể cần migration/recreate, nên kiểm tra API.

### 10.3. Dual-index là ranh giới triển khai rõ

```text
knowledge-g011 (v1)    READY, live queries
knowledge-g012 (v2)    BUILDING, backfill + CDC

READ_ALIAS -> knowledge-g011

Sau validate + catch-up:
READ_ALIAS -> knowledge-g012

knowledge-g011 giữ tới hết rollback window,
rồi dọn theo retention policy.
```

Không đổi alias trước khi có bằng chứng dữ liệu và quyền đã được đồng bộ đến mốc cutover.

## 11. Đổi dimension là thay schema, không phải resize mảng

Giả sử v1 output 768 và v2 output 1024:

```text
Index v1: dense_vector dims=768, metric=cosine
Index v2: dense_vector dims=1024, metric=cosine
```

Các cách **không hợp lệ về semantics**:

- Cắt 1024 chiều còn 768 để truy vấn index cũ.
- Thêm 256 số 0 vào embedding v1 để “đủ chiều” cho index mới.
- Chia vector thành hai phần rồi ghép tùy ý.
- Thay similarity metric mà không kiểm chứng hệ quả ranking.
- Dùng embeddings v1 như “fallback” trong index v2 khi call model mới lỗi.

Có các kỹ thuật giảm chiều, projection alignment và learned adapters, nhưng chỉ dùng khi được thiết kế, huấn luyện và đánh giá riêng; không coi padding/truncation ngẫu nhiên là migration.

### 11.1. Cùng dimension vẫn cần version gate

```text
if queryContractId != activeIndex.embeddingContractId:
    FAIL_CLOSED or route to compatible query encoder
```

Đây là **guard bắt buộc về dữ liệu**, không phải chỉ kiểm tra vector length. Nếu service A đang deploy v2 nhưng alias còn trỏ v1, API nên route query tới encoder v1 được pin hoặc trả lỗi nhất quán; không gửi vectơ sai không gian rồi im lặng trả top-K bất kỳ.

## 12. Reindex cần đồng bộ cả tài liệu nguồn đang thay đổi

Một backfill toàn corpus mất 8 giờ. Trong 8 giờ đó:

- User sửa 10.000 tài liệu.
- Admin xóa 500 tài liệu.
- Quyền ACL của 2.000 tài liệu thay đổi.
- 3.000 tài liệu mới được tạo.
- Một số events đến trễ, lặp lại hoặc không đúng thứ tự.
- Một pod retry embedding của source revision cũ.

Nếu chỉ scan nguồn từ đầu đến cuối rồi đổi alias, target có thể **lạc hậu ngay ở thời điểm cutover**.

Một phương pháp phổ biến:

1. Chốt một **logical snapshot/watermark** của nguồn hoặc cơ chế capture thay đổi an toàn.
2. Bắt đầu lưu/tiếp nhận **CDC/outbox** trước hoặc đồng thời với backfill sao cho không có khoảng trống.
3. Backfill mọi source records thuộc mốc được xác định.
4. Replay các create/update/delete/ACL changes tới target.
5. Bắt kịp watermark và xác minh projection lag trong ngưỡng.
6. Khóa/cắt writer route (hoặc tiếp tục dual-write theo giao thức) khi chuyển alias.
7. Giữ CDC consumer chạy cho target sau cutover.

**Không** dùng "quét xong lúc 16:00" làm bằng chứng đã thấy tất cả write trước 16:00 nếu nguồn và scan không có snapshot/sequence semantics.

### 12.1. Với MongoDB change streams

MongoDB có change streams/resume tokens để theo dõi thay đổi trong điều kiện triển khai phù hợp. Nhưng việc ghép snapshot ban đầu với change stream cần protocol để tránh gap, theo dõi resume token và xử lý deletes. Không đơn giản chạy `find()` rồi **sau đó mới** mở stream: các write giữa hai bước có thể bị bỏ lỡ.

### 12.2. Với Cassandra, Redis, Neo4j

Các kho có cơ chế khác nhau:

- **Cassandra:** không mặc định có một change stream chuẩn như MongoDB; thường cần application outbox, event log, CDC pipeline hoặc source-specific connector được thiết kế.
- **Redis:** keyspace notifications không phải một durable event log đầy đủ theo mặc định; dùng Redis Streams/outbox nguồn nếu cần replay bảo đảm.
- **Neo4j:** lựa chọn CDC/transaction event APIs phụ thuộc version/edition/deployment; cần quy tắc ordering/bookmark và quyền rõ.
- **MongoDB:** streams có retention/resume token và giới hạn failover tương ứng.

Không xây một worker “universal CDC” rồi giả định mọi kho có sự bảo đảm và restart protocol giống nhau.

### 12.3. Với DynamoDB Streams

DynamoDB Streams có thể phát thay đổi item cho hệ thống projection, nhưng cửa sổ lưu giữ stream records có giới hạn và phải xử lý checkpoint/shard ordering, stream activation, delete events, retries và initial backfill boundary. Khi job reindex kéo dài hơn stream retention, cần một event pipeline bền hơn hoặc cơ chế snapshot/reconciliation có bằng chứng; không coi việc quét bảng rồi đọc Stream từ “bây giờ” là không có khoảng trống.

## 13. Thiết kế backfill + change replay theo watermark

Một state machine triển khai có thể là:

```mermaid
flowchart TD
    PLAN["PLANNED: pin manifest"] --> CAP["CAPTURING_CHANGES"]
    CAP --> BUILD["BACKFILLING snapshot/corpus"]
    BUILD --> REPLAY["REPLAYING CDC + deletes"]
    REPLAY --> VERIFY["VERIFYING coverage & quality"]
    VERIFY --> READY["READY: watermark caught up"]
    READY --> CUT["CUTOVER: switch read route"]
    CUT --> WATCH["OBSERVING"]
    WATCH --> DONE["COMPLETED / retired old index"]
    VERIFY -->|Fail| BLOCK["BLOCKED: investigate"]
    CUT -->|Rollback| OLD["Return to old route"]
```

Mỗi trạng thái phải có bằng chứng, ví dụ:

| State | Điều kiện chuyển tiếp | Artifact/bằng chứng |
| --- | --- | --- |
| PLANNED | Contract/index/source inventory duyệt | Manifest immutable, owner, budget |
| CAPTURING_CHANGES | CDC/outbox đã durable từ đúng mốc | Source cursor/sequence và retention |
| BACKFILLING | Source snapshot/range scan hoàn tất | Per-shard progress, counts, failures |
| REPLAYING | Không còn pending events trước watermark | CDC offsets và projections applied |
| VERIFYING | Coverage/quality/ACL/deletes qua ngưỡng | Báo cáo kiểm định |
| READY | Query path v2 có SLO, target theo kịp | Readiness report + cutover plan |
| CUTOVER | Router/alias đổi đúng thế hệ | Active-generation record |
| OBSERVING | Latency, relevance, errors ổn định | Dashboard, sampled query results |
| COMPLETED | Hết rollback period và cleanup an toàn | Retention/decommission record |

### 13.1. Watermark không nhất thiết chỉ là một số

Với một event stream có nhiều partitions, watermark có thể là tập offsets:

```json
{
  "topic": "knowledge-events",
  "positions": {
    "partition-0": 10501,
    "partition-1": 8067,
    "partition-2": 9488
  }
}
```

Nếu hệ không có **global total order**, không lấy offset 10.501 của partition 0 để suy các partitions khác đã bắt kịp. Cần đủ offsets/per-source progress theo guarantee của pipeline.

### 13.2. Backfill và CDC có thể trùng sự kiện

Một document revision=42 được backfill, rồi event update revision=42 cũng đến. Nếu point ID/idempotency đúng, processing lặp không tạo duplicate hoặc thay đổi nội dung.

Quy tắc:

```text
If event.revision < appliedRevision:
    ignore stale event
If event.revision == appliedRevision:
    verify same operation/content hash, else flag conflict
If event.revision > appliedRevision:
    apply update and delete obsolete chunks
```

Nếu source revision không monotonic hoặc không có CAS ở vector store, cần một projection coordinator/ledger giữ revision có thẩm quyền. Đừng kiểm tra revision từ search store rồi update ở hai requests tách rời mà coi atomic trước concurrent workers.

### 13.3. Xóa phải thắng backfill cũ

```text
T0: Backfill đọc doc-701 revision=42
T1: User DELETE doc-701, event tombstone rev=43
T2: CDC worker xóa points doc-701
T3: Embedding worker cũ kết thúc và UPSERT rev=42
```

Nếu không có guard, doc bị xóa **sống lại trong search index**. Cách chống:

- Durable source deletion ledger với revision/generation.
- Trước publish/upsert, xác thực revision chưa bị supersede; cần guard/serialization thật, không check-then-write racy.
- Per-source ordered queue hoặc single-writer ownership.
- Staging index và publish visibility theo active source revision.
- Per-revision immutable points, query chỉ cho phép active revision/denylist, cleanup sau.

Với dữ liệu nhạy cảm, removal cần ưu tiên hơn throughput reindex. Không lấy “xóa vào cuối job” làm chính sách duy nhất nếu người dùng vẫn có thể query trong lúc migrate.

### 13.4. Source snapshot và CDC phải có điểm nối được chứng minh

Có hệ lưu trữ hỗ trợ snapshot token và change stream startAtOperationTime; có hệ chỉ có outbox sequence. Không dùng thuật ngữ “snapshot at T0” nếu không có API bảo đảm snapshot thật.

Nếu không lấy được snapshot và log boundary mạnh, một phương án thực tế là:

1. Bắt đầu capture changes trước scan.
2. Chạy scan có revision guard.
3. Replay events + reconcile scan/manifest.
4. Kiểm chứng không có missed sources/deletes.
5. Chấp nhận/ghi rõ giới hạn của guarantees.

Không tuyên bố exactly-once chỉ vì worker chạy một lần.

## 14. Backfill chia lô: checkpoint, retry và tính xác định

Với 5 triệu chunks, đừng tải tất cả text/vectors vào một `List` Java rồi gửi lên model API.

Một job nên có:

- Batch size theo **tokens** và bytes, không chỉ số documents.
- Rate limit theo model provider và vector store throughput.
- Partition/range scan có checkpoint.
- Backpressure khi API/cluster chậm.
- Retry có timeout, exponential backoff và jitter theo lỗi.
- Dead-letter/quarantine cho nội dung lỗi.
- Durable progress sau khi sink xác nhận và toàn bộ các chunks liên quan xử lý hợp lệ.
- Cancellation để dừng và resume theo job manifest.

### 14.1. Tính số tác vụ dự kiến

Giả sử:

```text
1,200,000 source documents
4.5 chunks / document (trung bình)
= 5,400,000 embeddings

Embedding request batch = 64 chunks
=> ít nhất 84,375 batches (chưa tính retry)
```

Đây là phép tính capacity planning đơn giản; giới hạn token/input của model có thể buộc batch nhỏ hơn. Cost phụ thuộc provider, số tokens, vector size và storage. Không phỏng đoán thời gian hoàn thành từ số batches khi chưa đo throughput.

### 14.2. Chiến lược retry theo lớp lỗi

| Lỗi | Hành động hợp lý |
| --- | --- |
| 429/rate limit model API | Backoff/jitter và giới hạn concurrency |
| 5xx transient | Bounded retry theo deadline/budget |
| Text vượt token limit | Chia lại chunk/quarantine theo policy |
| Model revision mismatch | **Dừng job**, không fallback sai model |
| Vector dimension mismatch | **Dừng hoặc cách ly batch**, không padding |
| NaN/Inf/zero vector không hợp lệ | Quarantine, không upsert |
| Source deleted/ACL revoked | Apply deletion/tombstone, không retry embedding cũ |
| Vector DB unavailable | Retry upsert idempotent, giữ progress |
| Validation/serialization invalid | Sửa mapping, không retry mù |
| CDC retention expired | Block/restart từ boundary mới có đối soát |

### 14.3. Checkpoint sau sink durable ack

```text
read source range
  -> preprocess
  -> embed
  -> upsert target
  -> receive acknowledgment
  -> persist applied revision / checkpoint
```

Nếu lưu checkpoint trước upsert, crash có thể làm mất chunks. Nếu upsert xong rồi crash trước checkpoint, range bị xử lý lại; đó là lý do upsert phải idempotent theo point ID + revision/contract.

Tuy nhiên một “upsert idempotent” về bytes không đủ nếu **revision cũ ghi đè revision mới**. Cần guard ordering/generation.

## 15. Java: định nghĩa EmbeddingContract và xác minh tương thích

Ví dụ Java 17+:

```java
import java.util.Objects;

public record EmbeddingContract(
    String contractId,
    String modelName,
    String modelRevision,
    int dimensions,
    SimilarityMetric metric,
    boolean unitNormalized,
    String preprocessingVersion,
    String chunkerVersion
) {
    public EmbeddingContract {
        Objects.requireNonNull(contractId);
        Objects.requireNonNull(modelName);
        Objects.requireNonNull(modelRevision);
        Objects.requireNonNull(metric);
        Objects.requireNonNull(preprocessingVersion);
        Objects.requireNonNull(chunkerVersion);
        if (dimensions <= 0) {
            throw new IllegalArgumentException(
                "Embedding dimension must be positive"
            );
        }
    }
}

public enum SimilarityMetric {
    COSINE, DOT_PRODUCT, EUCLIDEAN
}
```

Trong thực tế `contractId` nên liên kết với **manifest immutable/hash**. Không dựa vào một `String "v2"` có thể bị nhiều nhóm dùng để chỉ các cấu hình khác nhau.

### 15.1. Validate embedding ngay sau model response

```java
public final class VectorValidation {
    public static void validate(
        float[] vector,
        EmbeddingContract contract
    ) {
        if (vector == null
                || vector.length != contract.dimensions()) {
            throw new IllegalArgumentException(
                "Embedding dimension mismatch"
            );
        }

        double normSquared = 0d;
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException(
                    "Non-finite vector component"
                );
            }
            normSquared += (double) value * value;
        }

        if (!(normSquared > 0d)
                || !Double.isFinite(normSquared)) {
            throw new IllegalArgumentException(
                "Invalid or zero embedding norm"
            );
        }

        if (contract.unitNormalized()) {
            double norm = Math.sqrt(normSquared);
            if (Math.abs(norm - 1.0d) > 0.01d) {
                throw new IllegalArgumentException(
                    "Vector not unit-normalized"
                );
            }
        }
    }
}
```

Tolerance 0.01 là **ví dụ policy**; định nghĩa theo precision và vector postprocessing thực tế. Không normalize cả nguồn và query theo hai quy tắc khác nhau rồi chỉ kiểm tra dimension.

### 15.2. Validate không chứng minh relevance

Một vectơ 1024 chiều, toàn giá trị hữu hạn và L2 norm=1 vẫn có thể là embedding từ **sai model** hoặc nhầm text. Kết hợp schema validation với provenance, contract fingerprint và embedding quality tests.

### 15.3. Đặt validation ở cả write lẫn query

- Khi reindex: verify contract và output trước khi upsert.
- Khi truy vấn: verify active index contract và query vector trước search.
- Khi đọc kết quả: verify payload `embeddingContractId` và source status nếu index trộn versions.
- Khi metrics: log model contract ID nhưng không log raw embeddings/text PII.

## 16. Java: các port độc lập nhà cung cấp

Một interface giúp tách source, embedding service và vector store:

```java
import java.util.List;
import java.util.Optional;

public record SourceDocument(
    String tenantId,
    String sourceId,
    long revision,
    String text,
    boolean deleted
) {}

public record TextChunk(
    String chunkId,
    String text,
    String contentHash
) {}

public record VectorPoint(
    String pointId,
    String tenantId,
    String sourceId,
    long sourceRevision,
    String contractId,
    String chunkerVersion,
    String contentHash,
    float[] vector
) {}

public interface SourceReader {
    Optional<SourceDocument> findAtRevision(
        String tenantId, String sourceId, long revision
    );
}

public interface Chunker {
    List<TextChunk> split(
        SourceDocument document,
        EmbeddingContract contract
    );
}

public interface EmbeddingEncoder {
    List<float[]> embedDocuments(
        List<String> texts,
        EmbeddingContract contract
    );

    float[] embedQuery(
        String text,
        EmbeddingContract contract
    );
}

public interface VectorIndexWriter {
    void upsert(
        String generation,
        List<VectorPoint> points
    );
    void deleteSource(
        String generation, String tenantId, String sourceId
    );
}
```

Các ports trên không giả vờ support transaction/CAS chung ở mọi vector DB. `VectorIndexWriter.upsert` phải có adapter riêng cho Qdrant/Milvus/Weaviate/Elasticsearch/pgvector và semantics của update acknowledgment.

### 16.1. Lưu text ở đâu?

Có hai cách:

- Vector store payload chứa text chunk để phục vụ RAG nhanh.
- Vector store chỉ chứa source pointer/version; đọc text từ source trước khi trả/đưa vào LLM.

Cách một nhanh nhưng tăng replication/storage/privacy footprint. Cách hai giúp kiểm soát quyền mới nhất, nhưng tăng latency và phụ thuộc source availability. Có thể dùng kết hợp: lưu short snippet đã lọc, nhưng re-authorize/fetch source khi xử lý nội dung nhạy cảm.

### 16.2. Adapter phải kiểm tra generation

```java
void validateTarget(
    EmbeddingContract contract,
    IndexManifest manifest
) {
    if (!contract.contractId()
            .equals(manifest.embeddingContractId())) {
        throw new IllegalStateException(
            "Embedding contract does not match target"
        );
    }
    if (contract.dimensions() != manifest.dimensions()) {
        throw new IllegalStateException(
            "Target dimension mismatch"
        );
    }
    if (contract.metric() != manifest.metric()) {
        throw new IllegalStateException(
            "Metric mismatch"
        );
    }
}
```

`IndexManifest` là kiểu metadata của dự án, được định nghĩa ở phần tiếp theo; đây là ví dụ validation logic. Không để một worker dùng generation string trỏ sai collection do environment variable trôi trong lúc job chạy.

## 17. Java: xây từng source revision mà không trộn versions

Một pseudocode Java có kiểm soát:

```java
public void reindexOne(
    SourceDocument source,
    EmbeddingContract contract,
    String targetGeneration
) {
    if (source.deleted()) {
        vectorWriter.deleteSource(
            targetGeneration,
            source.tenantId(),
            source.sourceId()
        );
        return;
    }

    List<TextChunk> chunks = chunker.split(
        source, contract
    );

    List<float[]> vectors = encoder.embedDocuments(
        chunks.stream().map(TextChunk::text).toList(),
        contract
    );

    if (vectors.size() != chunks.size()) {
        throw new IllegalStateException(
            "Model response count mismatch"
        );
    }

    List<VectorPoint> points = new ArrayList<>();
    for (int i = 0; i < chunks.size(); i++) {
        VectorValidation.validate(vectors.get(i), contract);
        TextChunk chunk = chunks.get(i);
        points.add(new VectorPoint(
            source.tenantId() + ":" +
                source.sourceId() + ":rev" +
                source.revision() + ":" +
                chunk.chunkId() + ":" +
                contract.contractId(),
            source.tenantId(),
            source.sourceId(),
            source.revision(),
            contract.contractId(),
            contract.chunkerVersion(),
            chunk.contentHash(),
            vectors.get(i)
        ));
    }

    vectorWriter.upsert(targetGeneration, points);
}
```

**Đây là phần xử lý nội dung, chưa phải production-safe projector.** Nó chưa giải quyết:

- Source revision bị supersede giữa lúc embed và upsert.
- Old chunks còn trong target khi chunk count thay đổi.
- Ghi atomically một tập chunks của cùng document.
- Xóa có thể đến trước khi upsert cũ hoàn tất.
- Multi-worker concurrent ordering.
- Durable progress sau write và checkpoint.
- ACL/read-model versioning.
- Backpressure/retry/error classification.

Các vấn đề đó phải được giải quyết bằng revision guard/serialize-per-source/immutable generations ở kiến trúc, không chỉ thêm `synchronized` vào method.

### 17.1. Không dùng synchronized trong một JVM như distributed lock

Nếu ba pods cùng chạy reindex, `synchronized` không đảm bảo serial ordering giữa chúng. Nếu dùng lease, phải có **fencing token** hoặc revision checks ở sink/coordinator để worker giữ lease cũ không được ghi sau worker mới.

### 17.2. Batch worker phải chặn version mismatch sớm

Tại startup:

```text
model contract fingerprint == job manifest fingerprint
target index dimension == contract dimensions
target metric == contract metric
source schema version supported
CDC offsets available
```

Nếu không khớp, dừng trước khi ghi điểm nào vào target. Không tự fallback về embedding model gần nhất khi provider trả 404 cho revision đã pin.

## 18. Idempotency: nhiều lần chạy không đồng nghĩa nhiều bản sao

Những retries có thể xảy ra:

- Model API timeout dù request đã xử lý và có phát sinh chi phí.
- Vector upsert đã thành công nhưng response bị mất.
- Event consumer bị redeliver sau khi ACK mất.
- Worker restart giữa batch.
- Backfill và CDC xử lý cùng source revision.
- Job bị chạy lại toàn bộ theo yêu cầu vận hành.

### 18.1. ID/fingerprint cần ổn định

```text
businessKey = (tenantId, sourceId)
sourceRevision = 42
chunkKey = (chunkerVersion, chunkIndex or stable chunk hash)
contractId = kb-embed-v2
targetGeneration = knowledge-g012

idempotency key =
  hash(all of the above + meaningful mutation intent)
```

Nếu dùng random UUID **mỗi attempt**, sink sẽ có nhiều points cho cùng chunk. Một point ID deterministic giúp replay upsert cùng revision mà không tạo duplicate logical point.

### 18.2. Idempotent upsert vẫn có thể tạo stale data

```text
rev43 upsert và được visible
rev42 retry đến sau và overwrite điểm có stable ID
```

Nếu chỉ upsert theo sourceId+chunkNumber, bản cũ có thể thắng. Cần một trong:

- Conditional revision fence từ store nếu engine có semantics phù hợp.
- Single serialized projector per source kết hợp durable high-water revision.
- Immutable per-revision point IDs + active revision filter/manifest.
- Atomic generation swap/point set swap nếu engine hỗ trợ.

### 18.3. Không dùng hash text làm toàn bộ identity

Hai documents khác nhau có thể có nội dung y hệt nhưng ACL/tenant/provenance khác nhau. Dedupe embedding **computation** có thể hợp lệ với cùng contract; dedupe **security identity của point** thường không hợp lệ.

### 18.4. Embedding provider call có thể bị tính phí nhiều lần

Dù sink idempotent, model API retry vẫn có thể tạo thêm chi phí. Cache theo **contract fingerprint + normalized chunk hash** với TTL/permissions phù hợp; không để cache trả model-v1 vector cho model-v2 job.

## 19. Index manifest, generation và read router

Định nghĩa metadata:

```java
public record IndexManifest(
    String generation,
    String embeddingContractId,
    int dimensions,
    SimilarityMetric metric,
    String status,
    String sourceWatermark,
    String buildId,
    String configDigest
) {}
```

Ví dụ registry:

```json
{
  "dataset": "knowledge-base",
  "activeGeneration": "knowledge-g011",
  "candidateGeneration": "knowledge-g012",
  "generations": {
    "knowledge-g011": {
      "contractId": "kb-embed-v1",
      "state": "ACTIVE",
      "dimensions": 768
    },
    "knowledge-g012": {
      "contractId": "kb-embed-v2",
      "state": "READY",
      "dimensions": 1024,
      "replayWatermark": "opaque-offsets"
    }
  }
}
```

Một request tìm kiếm nên chốt:

1. Chọn **một active generation** từ router/alias.
2. Lấy **đúng embedding contract** của generation đó.
3. Tạo query embedding bằng model/processing tương thích.
4. Search trong target index đã chọn.
5. Kiểm soát tenant/ACL và trả kết quả.

### 19.1. Race khi active generation đổi giữa các bước

```text
T0: API đọc activeGeneration=v1
T1: API tạo queryEmbedding bằng encoder-v1
T2: Ops đổi alias sang v2
T3: API gửi vector-v1 vào alias hiện trỏ v2
```

Phải giải quyết bằng **pin generation per request**, ví dụ router trả (physical collection name, contractId) nguyên tử, và search tới **physical generation** đã pin; hoặc một routing layer hỗ trợ versioned request và atomic switch của toàn contract.

Không chỉ đổi tên alias mà bỏ quên cấu hình model của query encoder.

### 19.2. Cutover phải có một nguồn cấu hình có thẩm quyền

Đổi alias ở vector DB và feature flag model ở Java **không thuộc một transaction chung**. Nếu thực hiện bằng hai thao tác rời rạc, có cửa sổ lệch version.

Phương án:

- Một **route manifest** chứa physical index + embedding contract + query encoder config và được cập nhật atomically ở control plane.
- Request pin manifest version/generation.
- App deploy cả v1/v2 encoder và route tương ứng trong transition window.
- Cutover đổi manifest pointer; old generation vẫn đọc được cho in-flight requests.
- Chỉ retire old index sau in-flight/rollback window.

### 19.3. Alias có thể chuyển atomically ở engine, nhưng không bao Java

Một số engine (ví dụ Elasticsearch alias update) hỗ trợ atomic swap alias trong API quản lý. Điều này không đồng nghĩa model service, cache hay các pods Java đổi contract cùng lúc. Test race lúc cutover và giữ per-request generation pin.

## 20. Query path phải dùng đúng encoder và version

Một query service minh họa:

```java
public record SearchRoute(
    String physicalIndex,
    EmbeddingContract contract,
    long configEpoch
) {}

public interface SearchRouteRegistry {
    SearchRoute currentRoute(String dataset);
}

public interface VectorSearch {
    List<SearchHit> nearest(
        String physicalIndex,
        float[] vector,
        String tenantId,
        int k
    );
}

public record SearchHit(
    String sourceId,
    long revision,
    String chunkId,
    double score
) {}
```

Đọc và tìm:

```java
public List<SearchHit> semanticSearch(
    String dataset,
    String tenantId,
    String query,
    int topK
) {
    if (topK < 1 || topK > 100) {
        throw new IllegalArgumentException("Invalid topK");
    }

    SearchRoute route = routeRegistry.currentRoute(dataset);
    float[] vector = encoder.embedQuery(
        query, route.contract()
    );

    VectorValidation.validate(vector, route.contract());

    return vectorSearch.nearest(
        route.physicalIndex(),
        vector,
        tenantId,
        topK
    );
}
```

Đây là khung kiến trúc, giả định `routeRegistry`/`encoder`/`vectorSearch` là dependencies được inject. Trong production còn cần:

- Access control authoritative, không chỉ tenant filter.
- Query text validation, max tokens, deadlines, timeouts.
- Route/config cache có version/invalidations.
- Candidate dedup theo document khi nhiều chunks thuộc cùng source.
- Kết hợp score với lexical/rerank nếu hybrid.
- Lọc out-of-date/deleted source revisions.
- Observability và rate limiting.

### 20.1. Query vector không được fallback sang v1 mù

Nếu model-v2 unavailable, không gửi query vector v1 vào index v2 chỉ vì cùng dimensions. Có thể **chuyển toàn bộ request** sang route v1 + encoder v1 khi rollback/fallback được phê duyệt, với consistency/quality contract rõ.

### 20.2. Ghi và đọc có version independent

Trong migration, write pipeline có thể sinh embedding v2 vào target g012 trong khi read route vẫn phục vụ v1/g011. Điều này hợp lý; query route và write target không cần cùng generation trước cutover, nhưng cần được quản lý rõ để không có worker vô ý đưa payload v2 vào v1.

## 21. Dual-write: ưu điểm và nguy cơ

Một số hệ muốn mỗi source event cập nhật cả index cũ lẫn index mới trong thời gian migration:

```text
source event (rev=43)
   -> old projector v1 -> index g011
   -> new projector v2 -> index g012
```

Đây là **dual-projection**, không nên hiểu như một transaction atomic giữa hai vector indices.

Ưu điểm:

- Target gần realtime trong lúc backfill.
- Giảm lag đến cutover.
- Dễ so sánh online v1/v2 theo cùng source revisions.

Nguy cơ:

- Tăng chi phí model calls, storage và indexing.
- Một projector lỗi, hai index diverge.
- V1 model bị provider retire sớm nên không còn đường cập nhật old index để rollback.
- Events đến sai thứ tự giữa các projectors.
- Update to source revision cũ ghi đè revision mới.
- Deletion được xử lý chậm ở một index gây rủi ro quyền riêng tư.

### 21.1. Đừng để business write phụ thuộc cả hai index ACK

Nếu source-of-truth commit thành công nhưng write vào index v2 thất bại, API không nên tự báo transaction nguồn rollback nếu không có transaction thật. Việc cập nhật projections nên do durable event/outbox điều phối, có retry/reconciliation và lag metrics.

### 21.2. Không lấy sự bằng nhau của số points làm đủ

V1 chunker tạo 3 chunks/document, v2 tạo 5. Point count khác là bình thường. Cần so **độ bao phủ source documents/revisions**, deletion completeness, semantic benchmark và distribution của chunks. Equal point count không chứng minh relevance/ACL đúng.

### 21.3. Dual-read/Shadow query khác dual-write

Một shadow experiment:

```text
User query
  -> embed v1 -> search g011 -> trả user
  -> embed v2 -> search g012 -> chỉ ghi metrics
```

Shadow path cần giới hạn chi phí, sample rate và privacy; không gửi dữ liệu người dùng tới provider mới khi chưa có quyền/hợp đồng. Kết quả shadow không được tự ảnh hưởng UI trước khi rollout.

## 22. Migration quality gates: khi nào được phép cutover?

Một target index “không báo lỗi 500” chưa đủ READY. Chọn nhiều nhóm gate:

| Nhóm | Ví dụ bằng chứng | Fail nếu |
| --- | --- | --- |
| **Coverage** | Số source IDs eligible hiện diện trong target | Missing vượt threshold |
| **Revision freshness** | Target revision ≥ source watermark tương ứng | Có source bị stale |
| **Deletion correctness** | Không tìm thấy docs deleted/revoked | Có resurrection/leak |
| **Embedding integrity** | 100% dim/finite/norm đúng contract | Có vector sai model/shape |
| **Chunk integrity** | Không orphan/duplicate chunks, metadata đầy đủ | Chunk revision/ownership sai |
| **Retrieval quality** | Recall@K/nDCG/MRR trên golden set | Giảm vượt budget |
| **Latency** | P95/P99 query + embedding + search | Vượt SLO |
| **Resource/cost** | CPU, RAM, ANN size, model API cost | Quá ngân sách |
| **Security** | Tenant filter/ACL/PIT behavior đúng | Cross-tenant/PII leak |
| **Operations** | Rollback plan, monitoring, alerts sẵn | Không thể phục hồi |

Các threshold là **quyết định sản phẩm**, không có một con số “nDCG > 0.9” đúng cho mọi RAG/search system.

### 22.1. Golden queries phải phản ánh phân bố thực

Bộ đánh giá nên chứa:

- Query ngắn, đa nghĩa, tiếng Việt có dấu/không dấu.
- Query với tên mã, ID kỹ thuật, lỗi chính tả.
- Query domain-specific, synonym và thuật ngữ mới.
- Query đa ngôn ngữ nếu corpus có tiếng Anh/Việt.
- Long-tail queries và edge cases.
- Query chịu ACL/tenant filters.
- Cases với tài liệu bị xóa/sửa nhiều phiên bản.
- Queries có câu trả lời "không có dữ liệu".

Không chỉ dùng 10 câu hỏi mà đội triển khai đã nhìn thấy khi chọn model.

### 22.2. Các chỉ số chất lượng

- **Recall@K:** tỉ lệ tài liệu liên quan có mặt trong K ứng viên.
- **Precision@K:** tỉ lệ trong K ứng viên thực sự liên quan.
- **MRR:** vị trí của kết quả đúng đầu tiên.
- **nDCG@K:** đánh giá chất lượng thứ tự với mức độ liên quan.
- **Top-K overlap:** độ giao nhau v1/v2; chỉ mang tính tham khảo, không phải thước đo tốt/xấu nếu v2 cố ý đổi ranking.
- **Answer groundedness/citation quality:** với RAG, chất lượng trả lời sau retrieval cần đánh giá riêng.

### 22.3. ANN recall khác chất lượng embedding

Đánh giá có hai trục:

1. **Embedding model quality**: exact nearest neighbors của v2 có trả tài liệu liên quan không?
2. **ANN index recall**: index HNSW/IVF có tìm gần đủ exact neighbors của chính v2 không?

Nếu ANN recall thấp, tăng `efSearch` hoặc điều chỉnh index có thể cải thiện mà **không** đổi model. Nếu exact search cũng kém relevance, vấn đề có thể ở embedding/chunker/metric/data.

## 23. Recall@K và nDCG: cách diễn giải dữ liệu kiểm định

Một tập query có relevancy labels:

```text
Query q1: "kết nối MongoDB Java"
Relevant documents:
  [guide-1, api-2]

Query q2: "retry Cassandra timeout"
Relevant documents:
  [troubleshoot-7, operation-3]
```

Giả sử top-3 của v1 cho q1:

```text
[guide-1, unrelated-9, api-2]
Recall@3 = 2/2 = 1.0
Precision@3 = 2/3 = 0.667
```

Top-3 của v2:

```text
[guide-1, unrelated-9, unrelated-4]
Recall@3 = 1/2 = 0.5
Precision@3 = 1/3 = 0.333
```

V2 có thể tốt hơn với query khác nhưng kém trên q1. Muốn quyết định upgrade cần **trung bình, phân vị, phân nhóm critical queries** và đánh giá significance/nguồn labels.

### 23.1. Bộ nhãn không phải chân lý vĩnh viễn

Nếu tài liệu bị xóa/đã lỗi thời, gold labels phải được cập nhật. Không dùng evaluation set chứa các tài liệu privacy-erased rồi coi hệ đúng vì vẫn trả chúng.

### 23.2. So sánh cùng một corpus và policy

Để đánh giá **model** thay vì hiệu ứng lệch dữ liệu:

- Freeze hoặc kiểm soát cùng source snapshot cho v1/v2.
- Áp cùng quyền/tenant.
- Giữ bộ queries và relevance labels.
- Kiểm tra chunker khác nhau thì map về **source document-level** khi đo chất lượng tương đương.
- Ghi index parameters/ANN recall để tách model khỏi ANN tuning.
- Đo cost/latency cùng tải.

### 23.3. RAG cần thêm evaluation cuối chuỗi

RAG answer quality còn phụ thuộc prompt, LLM, reranking, context window, citation policy. Model embedding v2 tăng recall nhưng làm nhiều chunks kém tập trung có thể ảnh hưởng answer generation. Không quyết định chỉ dựa vào cosine score trung bình.

## 24. Index version và chỉ mục ANN theo từng kho

Các kho chuyên dụng không có một API reindex/alias/chỉ số giống hệt nhau.

| Kho | Tổ chức vector / versioning | Điều cần kiểm tra khi nâng cấp |
| --- | --- | --- |
| **Qdrant** | Collections, vector configs/named vectors, payload, aliases | Dimensions/metric, named-vector support, alias swap, payload filter, point upsert/delete |
| **Milvus** | Collections/partitions, vector fields, index build/load, aliases theo version | Fixed schema dimensions, index algorithm/metric, build/load readiness, alias route |
| **Weaviate** | Collections, vectorizers/bring-your-own-vectors, named vectors, tenant options | Vectorizer/model version, named vector settings, revectorization lifecycle |
| **Elasticsearch** | Index với dense_vector mappings, ANN kNN, aliases, reindex API | dims, similarity, index mapping, bulk reindex không tự đổi embedding |
| **OpenSearch** | k-NN vector fields, engine/index parameters, aliases | Mapping/metric/dim support, versioned plugin, reindex pipeline |
| **PostgreSQL + pgvector** | Tables/columns `vector(n)`, HNSW/IVFFlat indexes | vector(n) dimension, operator class, concurrent index build, transaction/MVCC |
| **Redis vector search** | Hash/JSON fields, search index schema/index aliases theo product/version | Vector bytes/dim/metric, updates/delete lifecycle, index schema |
| **MongoDB Atlas Vector Search** | Vector Search index definitions, filters, model vectors in documents | Number of dimensions, index definition lifecycle, consistency/propagation |

Đây là **ma trận định hướng**, không phải tài liệu tính năng đầy đủ. Các thao tác rename/alias/named-vector support, atomicity và API thay đổi theo product/version/edition. Trước khi chọn chiến lược migration, cần đọc tài liệu triển khai cụ thể và kiểm thử alias cutover/rollback trên cluster staging.

### 24.1. `_reindex` của Elasticsearch không tự tạo embedding mới

Elasticsearch Reindex API có thể copy documents giữa indices và chạy ingest pipeline nếu được cấu hình; nhưng **không mặc nhiên gọi model embedding mới** cho từng text chỉ vì target dense_vector có dimension khác.

Nếu source chỉ có vector v1 768 chiều còn target cần vector v2 1024 chiều, copy thẳng các vector không phải re-embedding. Cần inference pipeline được cấu hình/được hỗ trợ hoặc application re-embedding job có provenance/retries/capacity rõ.

### 24.2. Đổi ANN index không đồng nghĩa tính lại model

Với pgvector hoặc một kho giữ được raw vectors, thay HNSW index configuration có thể chỉ cần rebuild database index phù hợp mà không gọi embedding API. Ngược lại, đổi model/checkpoint gần như luôn cần sinh lại vectors tương thích (hoặc một alignment model được chứng minh).

### 24.3. Aliases có thể khác nhau về atomicity

Có engine hỗ trợ atomic multi-action alias updates, có engine routing/alias behavior khác. Không viết một “universal switchAlias()” rồi giả định cùng isolation/consistency. Adapter phải định nghĩa outcome rõ, có readiness, idempotent cutover, rollback và audit.

## 25. Phân vùng dữ liệu, tenant và quyền truy cập khi đổi model

Trong một kho đa tenant, một tài liệu có thể đổi:

- Chủ sở hữu hoặc tenant (phải kiểm soát theo domain).
- ACL group/user permissions.
- Classification (public, internal, confidential).
- Retention deadline/deletion status.
- Vị trí nguồn hoặc namespace.
- Phiên bản nội dung.

Không phải tất cả các thay đổi này đều cần tính lại embedding. Tuy nhiên **bất kỳ điểm vectơ nào còn truy vấn được với ACL cũ** có thể là lỗi bảo mật.

### 25.1. Tenant phải là một phần của identity và truy vấn

Ví dụ request:

```json
{
  "tenantId": "tenant-A",
  "query": "mẫu hợp đồng lao động",
  "topK": 10
}
```

Không được tin `tenantId` tự khai trong body. Java service lấy tenant từ principal đáng tin cậy và chuyển vào payload filter/namespace của vector store.

Nếu một index chứa nhiều tenants, mọi query vector, hybrid lexical và reranking phải áp cùng **tenant filter**. Dùng topK để lấy 50 kết quả rồi lọc tenant ở client có thể:

- Làm lộ metadata/score ở lớp logging.
- Trả thiếu dù có nhiều kết quả hợp lệ.
- Tăng chi phí và mở cơ hội data exfiltration.

Cần đưa filter xuống query engine khi store hỗ trợ, rồi vẫn xác minh quyền trước khi đưa nội dung ra ngoài.

### 25.2. Model provider là một bên xử lý dữ liệu

Khi đổi sang embedding API của nhà cung cấp khác, nội dung tài liệu gửi đến model provider có thể thay đổi boundary bảo mật/dữ liệu cá nhân. Trước backfill:

1. Kiểm tra quyền sử dụng và phân loại dữ liệu.
2. Chọn vùng xử lý dữ liệu được phép.
3. Xác định retention/logging policy của provider.
4. Không gửi secrets/password/PII vượt scope.
5. Kiểm tra DPA và các yêu cầu tuân thủ phù hợp.
6. Đánh giá self-hosted inference nếu dữ liệu không thể rời hạ tầng.

Không coi embedding là thao tác “không đọc nội dung” chỉ vì output là vectơ số.

### 25.3. Vector có thể mang tín hiệu nhạy cảm

Embedding không phải phương pháp ẩn danh dữ liệu. Từ vectơ có thể suy ra thông tin về nội dung hoặc dùng cho các kiểu inference/membership attack trong một số threat models. Bảo vệ vectơ, payload, cache và access logs như dữ liệu dẫn xuất có khả năng nhạy cảm.

### 25.4. Thu hồi quyền giữa migration

```text
T0: Backfill doc-701 với ACL=group-A
T1: Admin thu hồi group-A, source ACL revision=9
T2: Target index v2 vẫn có payload ACL revision=8
T3: User group-A query vào v2 sau cutover
```

Một readiness gate bắt buộc là **ACL/deletion changes đã catch up**. Khi cần ngăn lộ ngay lập tức, có thể dùng nguồn auth authoritative hoặc denylist cập nhật nhanh trong query path, không chỉ chờ vector index eventual update.

## 26. Xóa dữ liệu, TTL và privacy erasure xuyên các thế hệ index

Một yêu cầu xóa tài liệu có thể phải loại dữ liệu khỏi:

- Source of truth.
- Vector index v1 đang active.
- Vector index v2 đang build.
- Embedding cache.
- Text/snippet payload trong vector store.
- Backfill staging files, DLQ và logs.
- Snapshot/backups của index.
- Reranking cache, query result cache và downstream projections.

### 26.1. Đừng chỉ xóa active index

Nếu user yêu cầu xóa doc-701 ở T1 khi v1 đang active, chỉ xóa v1 mà không xóa v2 sẽ làm tài liệu **sống lại khi đổi alias v2**.

Delete event cần đi đến **mọi target generations** còn có thể phục vụ traffic hoặc rollback. Khi retention của generation cũ kết thúc, delete bản cũ theo policy mà không phục hồi dữ liệu đã xóa.

### 26.2. Quy trình xóa có bằng chứng

```mermaid
flowchart TD
    DEL["DELETE requested: sourceId + revision"] --> SRC["Record authoritative tombstone"]
    SRC --> EV["Durable delete event"]
    EV --> G1["Delete from index g011"]
    EV --> G2["Delete from index g012"]
    EV --> CACHE["Invalidate embedding/text caches"]
    G1 --> AUDIT["Record per-generation delete ack"]
    G2 --> AUDIT
    CACHE --> AUDIT
    AUDIT --> V["Verify no query exposure"]
```

Không lấy việc một engine trả “delete accepted” làm bằng chứng bytes đã bị xóa khỏi snapshots/backups. Cần retention/destruction policy theo yêu cầu dữ liệu.

### 26.3. Backfill phải tra deletion state đúng lúc publish

Có thể chạy embedding cho document bị xóa giữa lúc tính vector và upsert. Phải có revision/delete fence đủ mạnh ở sink hoặc query visibility để kết quả cũ không được publish sau deletion event.

Chỉ kiểm tra `source.deleted==false` **trước khi gọi model** không đủ khi có concurrency.

### 26.4. TTL trên vector store không bảo đảm deadline pháp lý chính xác

Một số engines có TTL/retention/expiration policy cho objects hoặc snapshots, nhưng cơ chế xóa có thể bất đồng bộ. Nếu tài liệu hết quyền truy cập tại deadline, API phải thực thi business validity/ACL, không tin rằng nền tảng đã xóa bytes vào đúng giây đó.

## 27. Cutover blue-green từng bước có rollback

Một runbook triển khai:

### 27.1. Trước khi bắt đầu

- Pin manifest embedding v2, source eligibility, chunker và schema.
- Đăng ký generation `g012`, route vẫn trỏ `g011`.
- Xác minh chỉ mục g012 có dimension/metric phù hợp.
- Dự trù model API budget, vector DB storage và năng lực write.
- Xác nhận CDC log retention đủ cho thời gian backfill + recovery.
- Đặt ownership, cảnh báo và rollback window.

### 27.2. Khi xây dựng

- Capture changes với durable offsets.
- Backfill nguồn theo ranges với revision guard.
- Replay create/update/delete/ACL events.
- Xử lý DLQ, không bỏ các tài liệu quan trọng để chạy đủ 100%.
- Theo dõi point/document coverage, embeddings quality, model cost, latency và index readiness.

### 27.3. Khi kiểm chứng

- Chạy exact/ANN recall benchmark.
- So sánh golden queries, hybrid relevance và cost.
- Kiểm tra query encoder v2/payload filters/ACL.
- Đảm bảo snapshot/reference watermark ở target đã catch up.
- Test same-version gate và race alias cutover.
- Phê duyệt SLO và kế hoạch rollback.

### 27.4. Khi cutover

```text
ROUTE_EPOCH=41
  activeGeneration=g011
  contractId=embedding-v1

Atomic publish new route:

ROUTE_EPOCH=42
  activeGeneration=g012
  contractId=embedding-v2
```

Các requests bắt đầu ở epoch 41 nên tiếp tục dùng **cặp g011/v1** trong in-flight interval; requests ở epoch 42 dùng **g012/v2**. Nếu physical alias cũng thay đổi, cần bảo đảm layer routing không tạo cặp **v1 encoder / v2 index**.

### 27.5. Sau cutover

- Canary 1%/5%/25%/100% hoặc rollout theo tenant nếu kiến trúc hỗ trợ, tránh chia ngẫu nhiên một yêu cầu giữa models.
- Giám sát latency, error rate, recall proxy, click/relevance, token/cost.
- Bảo đảm CDC tiếp tục cập nhật active generation.
- Giữ old generation queryable trong rollback window, **và tiếp tục cập nhật hoặc có kế hoạch catch-up**.
- Không xóa v1 ngay chỉ vì rollout 100% trong 5 phút.

### 27.6. Rollback không chỉ là đổi alias về g011

Nếu trong 2 giờ v2 active, g011 không được cập nhật, rollback về g011 sẽ làm người dùng thấy dữ liệu cũ/thiếu deletions.

Một rollback hợp lệ cần:

- G011 còn tồn tại và không bị bỏ qua deletes/ACL revocations.
- Có thể replay changes từ cutover đến giờ.
- Encoder v1 còn dùng được và vẫn hợp lệ theo hợp đồng bảo mật.
- Route manifest trở về **g011/v1** cùng nhau.
- In-flight requests của epoch 42 được kết thúc/handled.
- Ghi audit, source watermark, nguyên nhân và remediation.

**Rollback được chuẩn bị từ lúc bắt đầu migration**, không viết sau khi production lỗi.

## 28. Rollout từng phần: A/B experiment và version affinity

Khi dùng hai models v1/v2 để đánh giá online:

```text
User segment A -> model v1 + index g011
User segment B -> model v2 + index g012
```

Cần **affinity** đủ ổn định trong một phiên tìm kiếm. Nếu page1 dùng v1, page2 dùng v2 nhưng cursor/sort/score chỉ hợp lệ trong v1, thứ tự và kết quả có thể rối. API cursor phải gắn với:

- Route epoch/generation.
- Query embedding contract.
- Query/filter/ranking version.
- Snapshot/PIT ID nếu có.
- Identity/tenant/permission binding.
- Expiry và version định dạng cursor.

Không chuyển model ở giữa một cursor chain.

### 28.1. So sánh score khác model không đơn giản

Cosine 0.81 ở v1 và cosine 0.81 ở v2 **không nhất thiết có cùng ý nghĩa relevance**. Khi blend hai chỉ mục, cần:

- Calibration theo tập đánh giá, hoặc
- Rank fusion như reciprocal rank fusion (RRF) với các giả định rõ, hoặc
- Reranking model trên cùng candidate documents.

Không trực tiếp sort combined results bằng raw score từ hai embedding models mà không kiểm chứng.

### 28.2. Canary phải lấy mẫu theo tenant/quyền

Lấy mẫu không để rò PII hoặc vượt data residency rule. Các query nhạy cảm có thể chỉ chạy trên model/provider đã được duyệt; không dùng shadow traffic toàn bộ người dùng khi chưa có consent/legal basis phù hợp.

### 28.3. Mỗi segment có quality metrics riêng

Một model có thể cải thiện truy vấn tiếng Anh nhưng giảm truy vấn tiếng Việt, hoặc tốt cho FAQ nhưng kém tên mã sản phẩm. Báo cáo theo locale/domain/tenant tier/critical workflows, không chỉ trung bình toàn corpus.

## 29. Chi phí tính lại embedding và lập chỉ mục

Ngân sách migration thường gồm:

1. **Inference cost:** tokens qua model, provider charges, GPU/CPU nếu self-hosted.
2. **Network:** tải text nguồn, gửi đến encoder, gửi vectors tới store.
3. **Storage:** embeddings float32/float16, graph/index metadata, payloads, replicas.
4. **ANN building:** CPU/GPU, disk/heap, rebuild time.
5. **Duplication:** giữ g011 và g012 song song, backups/snapshots.
6. **CDC lag/catch-up:** chạy dual projectors, retry, DLQ.
7. **Quality testing:** golden data, reranking, shadow traffic.
8. **Operations:** monitoring, rollback, audit, privacy deletion.

### 29.1. Tính storage raw vectors tối thiểu

Giả sử 5,4 triệu chunks, mỗi embedding v2 dài 1024 thành phần float32:

\[
5{,}400{,}000 \times 1024 \times 4
= 22{,}118{,}400{,}000\ \text{bytes}
\]

Tức khoảng **22,1 GB decimal**, hay khoảng **20,6 GiB** chỉ tính raw vector values. Chưa gồm ANN graph, payload, IDs, replicas, WAL, backups, quantization metadata và dự phòng.

Trong giai đoạn giữ cả v1/v2, chi phí có thể lớn hơn nhiều raw vectors một thế hệ. Dùng kết quả capacity test trên engine cụ thể để dự đoán disk thật.

### 29.2. Bài toán throughput

```text
Total chunks       = 5,400,000
Average embed rate = 250 chunks/second (giả định)
Minimum embed time = 21,600 s = 6 h

Chưa tính:
  source scan
  rate limit/retry
  ANN index build
  target upsert
  CDC catch-up
  quality validation
  snapshot/rollback
```

Không báo thời gian migration từ công thức lý thuyết khi chưa đo model API quotas, token distribution, largest chunk, hot index partitions và retry budgets.

### 29.3. Tối ưu bằng selective reembedding

Nếu chỉ 10% tài liệu có nội dung thay đổi và **embedding contract không đổi**, có thể chỉ reembed chunks bị ảnh hưởng. Nếu **model contract đổi toàn bộ**, mọi vector cần tương thích mới với index đích, trừ khi có một phương pháp chuyển đổi đã được thiết kế và chứng minh.

Cache embedding có thể tiết kiệm model calls cho chunks trùng, nhưng phải gắn cache key với **model revision + preprocessing + document input mode**.

### 29.4. Khả năng phân tách source và index throughput

Nếu model API tạo vectors 1000/s nhưng vector store chỉ upsert 100/s, cần backpressure. Không tạo queue vô hạn làm hết RAM/disk hoặc làm chậm live reads. Chọn rate limits theo **cả source, model và sink**.

## 30. Giám sát và SLO trong suốt vòng đời embedding

| Nhóm | Chỉ số | Điều cần biết |
| --- | --- | --- |
| Contract | Version mismatch, dimension mismatch | Có worker/query chạy sai model không? |
| Source | Eligible document count, latest revisions | Corpus đầu vào có đủ không? |
| Backfill | Documents/chunks processed per minute | Tiến độ và backlog |
| CDC | Source offsets vs applied offsets | Có bắt kịp thay đổi không? |
| Data | Stale points, orphan chunks, deletes pending | Có tài liệu cũ/bị xóa còn visible? |
| Encoder | Latency, token count, error/429, cost | Provider có ổn định/budget đủ? |
| Vector sink | Upsert latency, failures, index capacity | Có bottleneck ở store? |
| ANN | Recall@K vs exact, query P95/P99 | Tuning có đáp ứng chất lượng không? |
| Product | nDCG, MRR, click/conversion, unanswered queries | Chất lượng có thật sự cải thiện? |
| Security | Cross-tenant hits, stale ACL, privacy delete lag | Có leak? |
| Cutover | Route epoch, active gen, in-flight old reads | Có model/index mismatch window? |
| Rollback | Old generation freshness, rollback readiness | Có thể quay lại an toàn? |

Không ghi raw query text, document content, embedding arrays hoặc provider credentials trong metrics labels. Model/contract IDs và error classes là metadata phù hợp hơn, nhưng vẫn cần kiểm soát logs chứa identifiers nhạy cảm.

### 30.1. SLO lag cần ngưỡng rõ

Ví dụ:

```text
SLO: 99% source changes visible in active vector index
     within 60 seconds, excluding approved maintenance windows.

Cutover gate:
  target applied all events at or before watermark W,
  no unresolved delete/ACL events,
  source lag <= 30 seconds for 15-minute stable window.
```

Các con số **chỉ minh họa**. Hệ có tài liệu bảo mật critical có thể đòi revocation nhanh hơn nhiều cập nhật nội dung thông thường.

### 30.2. Alert nên dựa vào correctness và chi phí

- Model contract mismatch: fail fast, alert nghiêm trọng.
- Deletion lag: nghiêm trọng với dữ liệu nhạy cảm.
- Source revision mismatch: cần chặn publish.
- Recall/quality regression: gate rollout hoặc rollback.
- Embedding rate 429: giảm concurrency, không nhân retry.
- Disk pressure vì giữ hai generations: tối ưu TTL/rollout window theo policy, không xóa index đang cần rollback mà không có phương án.

## 31. Kiểm thử dữ liệu: coverage, revision, deletion và embedding

Một ma trận kiểm thử tích hợp:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Query-v1 vào index-v1 | Tương thích model contract |
| Query-v2 vào index-v1 | Bị route đúng v1 hoặc reject |
| Cùng dim nhưng khác model revision | Contract mismatch bị chặn |
| Vector thiếu 1 chiều | Reject trước upsert/query |
| Vector có NaN/Infinity | Reject/quarantine |
| Query vector zero norm với cosine | Reject theo validation |
| Model response thiếu một embedding | Batch fail/quarantine, không gán lệch chunks |
| Chunker v1→v2 đổi số chunks | Không giữ orphan chunks |
| Source text đổi revision 42→43 | Target cập nhật đúng revision |
| CDC rev43 tới trước backfill rev42 | Rev42 không overwrite rev43 |
| Delete rev44 tới trước embed rev43 | Không resurrect |
| Same event delivered twice | Không duplicate point hay side effect |
| Document cùng text ở hai tenants | Không trộn ACL/identity |
| ACL revoked ở source | Query không trả doc bị thu hồi |
| Dual index có dimensions khác nhau | Mỗi generation dùng encoder tương thích |
| Alias đổi giữa embed và query | Per-request route pin tránh mismatch |
| Index target full/disk pressure | Backoff/capacity, không mất checkpoint |
| Model provider 429/5xx | Bounded retry, không dùng fallback sai model |
| CDC retention hết trong migration | Block/restart với gap recovery plan |
| Partial backfill/DLQ tồn | Không cutover khi critical documents thiếu |
| Benchmark v1/v2 cùng corpus | Có báo cáo quality/cost/relevance |
| ANN recall kém | Phân biệt issue index và issue encoder |
| Old index stale trong rollback window | Không rollback mất deletions |
| Cache hit model v1 khi job v2 | Bị reject/miss theo contract |
| Global alias per-tenant routing | Không truy vấn nhầm tenant/generation |
| Source snapshot/backup khác hiện tại | Không hồi sinh privacy-deleted docs |
| Query cursor v1 dùng sau cutover v2 | Pin v1 hoặc reset, không trộn |
| Rebuild index từ raw vectors cùng contract | Không gọi encoder thừa |
| Metric/index config thay, encoder không đổi | Đánh giá reindex-only path |

### 31.1. Test race: delete đến trước upsert cũ

```text
given:
  source doc-701 revision 42 active
  source deleted at revision 43

when:
  worker A reads rev42 then blocks before upsert
  worker B applies DELETE rev43
  worker A resumes with rev42 embedding

then:
  active search must NOT expose doc-701
  applied revision remains >=43
  deletion ledger remains durable
```

Test này phải chạy qua **projection coordinator/vector adapter thật** với failure injection. Unit test chỉ mock call sequence không chứng minh distributed fencing.

### 31.2. Test cutover giữa query embedding và vector search

```text
1. Request R đọc route epoch41 -> encoder-v1/index-g011
2. Pause R sau khi encoder-v1 trả vector
3. Publish route epoch42 -> encoder-v2/index-g012
4. Resume R
5. Assert R search vẫn ở index-g011
6. Request mới R2 search index-g012 với encoder-v2
```

Không để R search alias "current" đã chuyển v2 bằng query vector v1.

### 31.3. Test chunk count thay đổi

```text
rev42: 8 chunks -> 8 points
rev43: 5 chunks -> 5 points

expected:
  active rev43 has exactly 5 eligible chunks
  chunks 5..7 của rev42 không xuất hiện
  doc-level coverage vẫn đúng
```

Nếu dùng immutable points theo revision, phải đảm bảo filter activeRevision hoặc delete old revision ngăn truy vấn cũ.

## 32. Unit test Java cho kiểm tra contract và vectơ

Ví dụ JUnit 5:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VectorValidationTest {

    private final EmbeddingContract contract =
        new EmbeddingContract(
            "kb-v2",
            "encoder-v2",
            "checkpoint-42",
            3,
            SimilarityMetric.COSINE,
            true,
            "clean-v3",
            "chunk-v2"
        );

    @Test
    void acceptsUnitVectorWithCorrectDimension() {
        float[] vector = {1.0f, 0.0f, 0.0f};
        assertDoesNotThrow(() ->
            VectorValidation.validate(vector, contract)
        );
    }

    @Test
    void rejectsWrongDimension() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {1.0f, 0.0f},
                contract
            )
        );
    }

    @Test
    void rejectsNan() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {Float.NaN, 0.0f, 1.0f},
                contract
            )
        );
    }

    @Test
    void rejectsZeroVector() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {0.0f, 0.0f, 0.0f},
                contract
            )
        );
    }

    @Test
    void rejectsWrongNormalization() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {3.0f, 4.0f, 0.0f},
                contract
            )
        );
    }
}
```

Các ví dụ dùng dimension 3 **chỉ cho unit test**, không đại diện kích thước model production. Test số học/shape không thay thế integration test về kết quả embedding và tương thích semantic.

### 32.1. Test contract ID/fingerprint

```java
@Test
void doesNotPermitQueryOnDifferentGenerationContract() {
    var sourceContract = new EmbeddingContract(
        "v2", "encoder", "revision-2", 1024,
        SimilarityMetric.COSINE, true, "clean-3", "chunk-2"
    );

    var manifest = new IndexManifest(
        "g011", "v1", 768,
        SimilarityMetric.COSINE,
        "ACTIVE", "watermark-10", "build-1", "digest-1"
    );

    assertThrows(
        IllegalStateException.class,
        () -> validateTarget(sourceContract, manifest)
    );
}
```

Đây là unit test minh họa logic `validateTarget` định nghĩa trước; trong mã dự án, đặt method đúng class/visibility. Thử tiếp trường hợp **cùng dimensions nhưng contractId khác** để bắt lỗi semantic mà dimension check không thấy.

## 33. Phục hồi sau lỗi: job mất checkpoint, model API đổi, index hỏng

Một reindex runbook cần trả lời:

- Job đang ở generation nào?
- Embedding contract còn tải/replay được không?
- Source watermark và change log còn hợp lệ không?
- Đã upsert đến source revisions nào?
- DLQ có bao nhiêu records quan trọng chưa xử lý?
- Có delete/ACL events nào đang pending không?
- Candidate index đã có traffic chưa?
- Old index có còn đủ dữ liệu để rollback không?
- Chi phí và thời gian cho retry toàn bộ là bao nhiêu?

### 33.1. Nếu model revision đã pin biến mất

Không tự thay bằng latest model cùng dimension. Tùy severity:

1. Pause job và giữ manifest.
2. Khôi phục artifact/model revision từ registry nếu được phép.
3. Nếu không thể, định nghĩa một **contract v3 mới** và rebuild target mới, không silently tái dùng v2 ID.
4. Đánh giá lại quality/compatibility.
5. Ghi audit thay đổi và tác động.

### 33.2. Nếu CDC offset đã hết retention

Ví dụ backfill mất 5 ngày nhưng event log chỉ lưu 3 ngày. Worker không thể replay tất cả changes kể từ đầu. Không đưa target READY.

Các lựa chọn: restart từ snapshot/boundary mới có capture đúng, chạy full reconciliation với source và deletion ledger có evidence, hoặc tăng log retention cho migration tiếp theo.

### 33.3. Nếu vector store phục hồi snapshot cũ

Một restore có thể làm target mất các deletes/ACL changes sau snapshot. Cần replay source events qua khoảng mất dữ liệu; trong thời gian đó chặn hoặc filter những records không còn được phép xuất hiện. Không mở traffic trên restored index ngay và tin rằng chỉ cần bộ vectơ “đủ kích thước” là an toàn.

### 33.4. Nếu target index v2 không đạt quality

Giữ v1 active, phân tích root causes theo trục model/chunker/metric/ANN/query routing/corpus lag. Có thể sửa ANN index tuning **không cần reembed**; nếu thực sự đổi preprocessing/model, tạo contract và generation khác, không ghi đè metadata đã được phê duyệt của v2.

## 34. Bài thực hành end-to-end: nâng cấp corpus từ v1 lên v2

Giả định hệ học liệu có:

```text
Source:
  MongoDB articles
  mỗi article có id, revision, status, ACL và body
  change stream/outbox ghi lại create/update/delete

Active projection:
  knowledge-g011
  model-v1, 768 dims, cosine
  chunker-v1, 256 tokens, overlap 32

Candidate:
  knowledge-g012
  model-v2, 1024 dims, cosine
  chunker-v2, 512 tokens, overlap 64

Java:
  Spring Boot service với EmbeddingEncoder và VectorSearch ports
```

### 34.1. Bước 1: manifest version

Tạo **một contract immutable** gồm:

```json
{
  "contractId": "knowledge-embedding-v2",
  "model": "encoder-v2",
  "modelRevision": "revision-immutable-42",
  "dims": 1024,
  "metric": "cosine",
  "normalize": true,
  "preprocessing": "unicode-clean-v3",
  "chunker": "chunk-512-overlap64-v2",
  "documentInputMode": "passage",
  "queryInputMode": "query",
  "targetGeneration": "knowledge-g012"
}
```

**Bài nộp:** giải thích vì sao khóa `modelRevision`, `chunker` và `documentInputMode` đều có thể làm embedding thay đổi, và vì sao `dims` không đủ để chứng minh hai model tương thích.

### 34.2. Bước 2: tạo candidate index

Cấu hình physical collection/index v2, dimension=1024, metric cosine, metadata filter fields phù hợp tenant/ACL/source revision. Giữ alias/router live trỏ g011.

**Bài nộp:** bảng so sánh index schema v1/v2 và một validation gate chống worker v1 upsert vào g012.

### 34.3. Bước 3: snapshot/capture boundary

Đăng ký durable change stream/outbox offsets trước backfill, hoặc dùng protocol snapshot+CDC được source bảo đảm. Lưu theo source shard/partition khi không có global sequence.

**Bài nộp:** manifest progress chứng minh không có khoảng trống từ source snapshot tới event stream.

### 34.4. Bước 4: backfill

Đọc source theo bounded pages, preprocess/chunk v2, embed với model v2, validate dimensions, upsert target với ID/version ổn định và checkpoint sau ACK.

**Bài nộp:** thống kê documents eligible, chunk counts, skipped/quarantined, failed batches, rate limits, token cost.

### 34.5. Bước 5: replay và deletion

Mô phỏng:

```text
article-701 rev42: backfill đang embed
article-701 rev43: content updated
article-701 rev44: DELETE/ACL revoke
article-701 rev42: worker hoàn thành muộn
```

**Bài nộp:** quy tắc revision fencing hoặc immutable points để rev42 không thể làm tài liệu xuất hiện lại sau rev44. Nêu rõ trạng thái và bằng chứng từ ledger/coordinator.

### 34.6. Bước 6: đánh giá

Chạy bộ query có nhãn; đo recall@10, nDCG@10, P95/P99 latency, cost/query và filter ACL. Kiểm tra exact search vs ANN index để tách lỗi model khỏi index.

**Bài nộp:** báo cáo kết quả với ít nhất 3 nhóm truy vấn (tiếng Việt tự nhiên, tên định danh kỹ thuật, dữ liệu được ACL bảo vệ).

### 34.7. Bước 7: cutover và rollback

Tạo một `SearchRoute` có physical generation g012 + embedding contract v2; cập nhật route epoch atomically ở control plane. Giữ khả năng xử lý in-flight v1/g011.

**Bài nộp:** trace một request đã bắt đầu với route v1 ngay trước cutover: nó có được dùng encoder-v2 hoặc index g012 ở giữa không? Vì sao?

### 34.8. Bước 8: sau triển khai

Giám sát delete/ACL lag, quality regression, model/API error và rollback readiness. Giữ old index đủ lâu và cập nhật delete events cho đến khi hoàn toàn retire.

**Bài nộp:** runbook rollback có checklist về source watermark, model v1 availability, old index freshness và quyền hiện tại.

## 35. Bài tập tình huống và gợi ý giải

### Bài tập A: cùng dimension nhưng chất lượng giảm

Model v1 và v2 đều có 768 chiều. Java đã đổi model truy vấn v2, index vẫn chứa vectors v1. Search không báo lỗi, nhưng top-K bất thường.

**Gợi ý:** Dimension equal không chứng minh cùng embedding space. Chốt một contract ID cho mỗi index, dùng encoder tương thích hoặc chạy reembedding v2 vào target generation riêng và đánh giá quality.

### Bài tập B: chỉ đổi HNSW M

Team điều chỉnh `M` và `efConstruction` của HNSW, giữ nguyên model, vectors và payload. Người quản lý muốn gọi model API lại cho 10 triệu chunks.

**Gợi ý:** đây chủ yếu là **index rebuild/tuning**; nếu raw embeddings còn dùng được thì không cần reembed. Kiểm tra engine-specific index rebuild và recall/latency. Không tính lại model chỉ vì ANN graph config thay.

### Bài tập C: dữ liệu source thay đổi trong lúc backfill

Backfill quét documents từ ngày 1 đến ngày 5, CDC chỉ mở sau khi scan kết thúc. Một document sửa ở ngày 3 đã bị đọc trước đó.

**Gợi ý:** có gap; CDC phải được capture trước/đồng thời với snapshot theo protocol được chứng minh, hoặc reconciliation scan/ledger có guarantee tương ứng. Không tuyên bố target đầy đủ chỉ vì scan đạt 100%.

### Bài tập D: người dùng xóa tài liệu nhưng chỉ mục v2 hồi sinh

Source và index v1 đã nhận DELETE doc-701. Reindex worker đọc snapshot rev42 trước đó rồi upsert doc-701 vào v2 sau khi DELETE xảy ra.

**Gợi ý:** deletion ledger/revision fence, per-source serialized projector, active revision filter và propagate delete tới mọi generation, không chỉ active.

### Bài tập E: output embedding 1024 chiều nhưng target là 768

Một developer đề nghị bỏ 256 chiều cuối để query “vẫn chạy”.

**Gợi ý:** truncation không được huấn luyện/đánh giá không bảo đảm semantic alignment. Tạo target dimension=1024 và reindex theo contract, hoặc dùng một projection/alignment đã được thiết kế và kiểm định chuyên biệt.

### Bài tập F: chunker đổi làm trùng đoạn

Rev41 chia 8 chunks, rev42 chỉ còn 5. Java chỉ upsert 5 chunks mới, các chunks 5–7 cũ vẫn còn searchable.

**Gợi ý:** cần xóa orphan chunks của revision cũ hoặc dùng active generation/revision filter và cleanup. Chunk count phải là một kiểm tra coverage.

### Bài tập G: rollback sau 6 giờ làm lộ tài liệu đã thu hồi quyền

Sau cutover v2, nhóm vận hành ngừng cập nhật g011. Sáu giờ sau rollback về g011, tài liệu bị thu hồi quyền trong thời gian đó xuất hiện lại.

**Gợi ý:** rollback readiness bao gồm old index catch-up, đặc biệt deletes/ACL. Nếu không đủ, phải replay/reconcile hoặc giữ denylist authoritative trước khi chuyển traffic.

### Bài tập H: cùng một chunk xuất hiện ở hai tenants

Hai tenants có đoạn text y hệt, hệ dùng contentHash làm point ID duy nhất và lưu một payload ACL chung.

**Gợi ý:** embedding computation có thể dùng cache chung **nếu được cho phép**, nhưng vector point identity và tenant ACL phải tách. Dedupe cache không đồng nghĩa có thể gộp ownership.

### Bài tập I: model provider thay revision dưới alias

Provider giữ tên “encoder-latest” nhưng model artifact thay. Team tái chạy reindex bị kết quả khác mà metadata vẫn ghi v2.

**Gợi ý:** pin revision/digest nếu có, ghi fingerprint/config và provider limitations. Nếu không tái lập được contract cũ, coi là revision mới và chạy validation/quality gate.

### Bài tập J: chi phí inference tăng gấp đôi vì retry

Worker retry mỗi chunk sau timeout, dù model API đã xử lý yêu cầu và có billing. Vector DB upsert vẫn idempotent nhưng tổng phí cao.

**Gợi ý:** batch rate limits, retry budget, cache theo model-contract fingerprint+contentHash, dedupe job tasks và đo cost/tokens. Không dùng vector v1 trong cache v2.

### Bài tập K: vector index đúng nhưng truy vấn mới kém

Benchmark ANN recall@10 so với exact nearest neighbor của cùng model đạt 99%, nhưng nDCG theo người dùng giảm.

**Gợi ý:** có thể do **model/chunker/preprocessing/metric/ground-truth** chứ không phải HNSW. Chia evaluation thành retrieval quality và ANN approximation quality.

### Bài tập L: alias đổi giữa embed và search

Java đọc model-v1, tính vector-v1, rồi alias được chuyển sang index-v2 trước khi `nearest` thực thi.

**Gợi ý:** pin một SearchRoute gồm physicalIndex+contract cho toàn request; không dùng global alias thay đổi độc lập với encoder config. In-flight v1 vẫn đến g011.

### Bài tập M: RAG đa nguồn cần biết liệu đã lập chỉ mục đủ chưa

MongoDB source có revision mới, Cassandra events đến trễ và Neo4j permissions vừa thay. Index v2 có 100% số points dự tính.

**Gợi ý:** số point không đủ. Cần completeness theo từng source/watermark, ACL/deletion events, version và quality/tenant validation. Không gắn nhãn READY chỉ dựa trên count.

### Bài tập N: index v2 trả results của model v1

Collection hỗ trợ named vectors v1 và v2 nhưng query không chỉ rõ vector name, driver dùng default vector name là v1.

**Gợi ý:** routing manifest phải chứa **vector field/name** bên cạnh physical collection và model contract, và adapter phải validate query target. Cùng collection không nghĩa cùng index space.

## 36. Những anti-pattern và cách khắc phục

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ lưu `modelName` | Không biết model revision/chunker | Embedding contract fingerprint |
| Coi cùng dimensions là compatible | Relevance giảm âm thầm | Contract ID + semantic evaluation |
| Đổi alias mà Java encoder không đổi | Vectơ query sai space | Atomic route manifest/physical generation pin |
| Ghi v2 xen kẽ v1 trong một vector field | Search trộn spaces | Blue-green/named vector fields tách rõ |
| Copy vector v1 bằng reindex API để nâng v2 | Không có embeddings mới | Model inference/reembedding pipeline |
| Truncate/pad vector cho khớp dim | Metric sai nghĩa | Rebuild target schema |
| Backfill rồi mới bật CDC | Mất updates giữa hai mốc | Boundary protocol + replay |
| Tin `updatedAt` do client luôn tăng | Clock skew/late updates | Source revision/outbox sequence |
| Upsert chỉ theo sourceId+chunkIndex | Old revision overwrite latest | Revision fence/generation |
| Quên xóa old chunks | Search trả đoạn cũ | Delete-old-points/active revision filter |
| Xóa chỉ active index | Reindex/rollback resurrect data | Delete ledger tới mọi generations |
| Snapshot corpus chứa document đã bị xóa | Privacy leak | Tombstone/eligibility gate |
| Cache embeddings chỉ theo text | Reuse sai model/tenant | Fingerprint + isolation |
| Coi `upsert` là exactly-once workflow | Có thể lặp downstream/old wins | Durable offsets, idempotency, revision guard |
| Đo chỉ point count | Không biết data stale/missing | Source-level coverage+watermark |
| Dùng cosine score v1 và v2 để sort chung | Score scales không calibrated | Separate routes/rank fusion/reranker |
| Cắt tất cả traffic sang model v2 ngay | Không phát hiện relevance regressions | Canary, shadow validation và rollback |
| Rollback index cũ không cập nhật | Stale/deleted content | Dual-projection/replay before rollback |
| Chỉ xem latency mà bỏ qua recall | Search nhanh nhưng kém | Exact vs ANN recall, nDCG, golden queries |
| Lưu raw text/vector vào metrics | Privacy leak/cardinality | Structured safe metadata |
| Giữ cache/index cũ vĩnh viễn | Storage/security footprint | Retention có điều kiện và audit |
| Không pin model artifact | Không reproducible | Immutable model revision/digest nếu có |
| Quá tải provider trong backfill | 429, high cost, live traffic impact | Bounded batch/concurrency/rate limit |

## 37. Checklist review hệ thống trước reindex

### 37.1. Hợp đồng model và dữ liệu

- [ ] Đã có model ID và revision/digest được pin nếu provider hỗ trợ?
- [ ] Đã ghi tokenizer/input mode/document prefix/query prefix?
- [ ] Đã ghi preprocessing/chunker/overlap/version?
- [ ] Đã ghi dimensions, metric, normalization/quantization?
- [ ] Đã có immutable embedding contract fingerprint?
- [ ] Đã phân biệt model version, pipeline version và index generation?
- [ ] Data record có tenant/source ID/revision/chunk ID/contentHash?
- [ ] Query và target index có validation **cùng contract**?

### 37.2. Source, backfill và đồng bộ

- [ ] Đã xác định authoritative sources và điều kiện eligible?
- [ ] Có snapshot/change capture boundary không mất dữ liệu?
- [ ] CDC/outbox log retention đủ cho job và retry/recovery?
- [ ] Có per-partition watermark nếu không có global ordering?
- [ ] Reindex pipeline có revision guard chống old event overwrite?
- [ ] Có delete/ACL ledger được áp xuyên tất cả target generations?
- [ ] Có cleanup orphan chunks sau source/chunker changes?
- [ ] Checkpoint chỉ tiến sau sink durable acknowledgment?
- [ ] Có DLQ/quarantine và quy tắc chặn READY khi critical records lỗi?
- [ ] Có giới hạn batches, concurrency, token quotas và backpressure?

### 37.3. Read route, cutover và rollback

- [ ] Candidate index dimensions/metric đã được xác minh?
- [ ] Đã đánh giá coverage, quality, ANN recall, latency và cost?
- [ ] Có route manifest gồm physicalIndex+contractId+epoch?
- [ ] Request pin route trước khi embed và search?
- [ ] Không đổi encoder và alias độc lập mà để mismatch window?
- [ ] Có canary/segment affinity cho cả query và cursor?
- [ ] Có rollback window và old index đủ fresh/deletes applied?
- [ ] Có cleanup/retire kế hoạch khi rollback window kết thúc?
- [ ] Có cách pause/resume khi model API hoặc vector DB lỗi?
- [ ] Có thể giải thích rõ guarantee của từng vector store/version?

### 37.4. Bảo mật, dữ liệu nhạy cảm và chất lượng

- [ ] Tenant/ACL filter áp ở query engine và xác minh tại API?
- [ ] Delete/privacy erasure áp cả active và inactive generations?
- [ ] Embedding cache/query logs/raw vectors có retention và quyền?
- [ ] Provider model mới có quyền xử lý dữ liệu nhạy cảm phù hợp?
- [ ] Không dùng vector embeddings như dữ liệu đã ẩn danh?
- [ ] Test query tiếng Việt, tên mã, edge cases và empty answer?
- [ ] Có báo cáo recall@K/MRR/nDCG và ANN recall so với exact?
- [ ] Có giám sát source-to-index lag và delete/ACL lag?
- [ ] Có test model/index mismatches, stale workers, failover?
- [ ] Có runbook xử lý rollback với quyền hiện tại và source watermark?

## 38. Ghi nhớ

- **Embedding không chỉ có số chiều.** Model revision, tokenizer, input mode, preprocessing, chunking, normalization và metric cùng tạo ra một **embedding contract**.
- **Hai embeddings cùng dimension nhưng khác contract không được trộn chung** nếu không có cơ chế alignment được chứng minh. Search có thể chạy nhưng kết quả sai ngữ nghĩa.
- **Re-embedding và reindexing là hai việc khác nhau**: đổi model/chunker thường cần tính lại vectơ; đổi HNSW parameters có thể chỉ cần rebuild ANN index nếu raw embeddings còn.
- **Vector store thường là projection**, cần source revision và khả năng rebuild từ dữ liệu authoritative.
- **Backfill phải nối với CDC/outbox/watermark đúng quy tắc nguồn** để không mất các cập nhật diễn ra trong quá trình xây index.
- **Revision fence và delete ledger** ngăn worker cũ ghi đè phiên bản mới hoặc làm tài liệu đã xóa xuất hiện lại.
- **Blue-green generation** tách v1/v2, tạo ranh giới kiểm chứng và rollback rõ hơn việc ghi đè tại chỗ.
- **Query encoder và target index phải được pin cùng route manifest theo request**; alias đổi một mình không an toàn nếu encoder vẫn ở thế hệ khác.
- **Rollback phải duy trì freshness của index cũ**, đặc biệt với deletes và ACL; không đơn thuần chuyển alias về tên cũ.
- **Đo chất lượng retrieval lẫn ANN index recall**; model tốt nhưng ANN index tệ, hoặc ngược lại, đều có thể gây kết quả kém.
- **Đừng coi vector output là dữ liệu vô hại**: provenance, nội dung, metadata, cache và các bản copy có rủi ro privacy.
- **Quản lý chi phí** bằng batch/backpressure, compatible caching và capacity planning; không để reindex làm mất SLO hệ thống sống.
- **Không có một API reindex chung cho mọi vector store**; kiểm chứng dimensions, schema, alias, atomicity và visibility theo engine/version cụ thể.

## 39. Tài liệu tham khảo và hướng tra cứu

Khi triển khai thực tế, đối chiếu tài liệu của đúng engine/SDK/version, nhất là khả năng named vectors, schema changes, alias swap và ANN index builds:

- [Qdrant — Collections, vectors và vector configuration](https://qdrant.tech/documentation/concepts/collections/)
- [Qdrant — Aliases cho collections](https://qdrant.tech/documentation/guides/optimize/#use-collection-aliases)
- [Milvus — Vector Index](https://milvus.io/docs/index.md)
- [Milvus — Manage Collections và Aliases](https://milvus.io/docs/manage-collections.md)
- [Weaviate — Vector Index và Vectorizers](https://docs.weaviate.io/weaviate/concepts/vector-index)
- [Weaviate — Named Vectors](https://docs.weaviate.io/weaviate/config-refs/schema/multi-vector)
- [Elasticsearch — dense_vector mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices)
- [Elasticsearch — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [OpenSearch — k-NN index](https://docs.opensearch.org/latest/search-plugins/knn/)
- [pgvector — Indexing, Distance Operators và HNSW](https://github.com/pgvector/pgvector)
- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/)
- [Apache Cassandra — CDC overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html)
- [Neo4j — Change Data Capture](https://neo4j.com/docs/cdc/current/)
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/)

Các đường dẫn là nguồn đối chiếu theo sản phẩm, không có nghĩa mọi khả năng được nêu đều xuất hiện trên tất cả phiên bản hoặc gói dịch vụ. Thiết kế production phải dựa vào phiên bản cụ thể, benchmark và thỏa thuận xử lý dữ liệu với embedding provider.

**Phạm vi bài:** Quy trình quản lý version embedding, lựa chọn dữ liệu cần tái lập chỉ mục và bảo đảm không trộn các không gian vectơ trong Java/NoSQL. Việc chạy integration tests thực tế, xác nhận toàn bộ API theo phiên bản triển khai và vòng kiểm định nội dung học thuật chuyên sâu được thực hiện ở bước kiểm tra tiếp theo của dự án.
