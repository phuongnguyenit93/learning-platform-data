# Phân biệt tìm kiếm chính xác với tìm kiếm láng giềng gần đúng

Một nền tảng học tập Java quản lý hàng triệu đoạn tài liệu về Java, MongoDB, Redis, Cassandra và Neo4j. Người học gõ `"mongo-driver-007"` để mở **đúng** một bài học; ở màn hình khác, họ hỏi `"làm sao ngăn ghi đè do retry khi mất phản hồi?"` và muốn tìm những đoạn tài liệu **gần nhất về ý nghĩa**. Hai yêu cầu không giống nhau: yêu cầu thứ nhất là **tra cứu chính xác theo khóa nghiệp vụ**; yêu cầu thứ hai có thể là **tìm kiếm vector theo độ tương đồng**. Ngay trong tìm kiếm vector còn có hai chiến lược: **exact nearest-neighbor search** xét đầy đủ tập ứng viên, và **approximate nearest-neighbor search (ANN)** bỏ qua một phần ứng viên để đổi lấy hiệu năng.

Lỗi thiết kế thường gặp là dùng vector search để “đoán” một ID vốn phải khớp tuyệt đối; hoặc coi top-10 ANN luôn là top-10 gần nhất thực sự. Một hệ tìm kiếm tốt không hỏi “ANN có nhanh không?” trước khi xác định **thế nào là kết quả đúng**, **tập dữ liệu được phép tìm**, **metric khoảng cách**, **ngân sách độ trễ**, và **mức mất recall được chấp nhận**.

Bài thuộc chương **Kho chuyên dụng** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module nghiên cứu truy cập các mô hình NoSQL từ Java gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Ở đây ta xét vector store như một **kho/đường chỉ mục chuyên dụng** bổ sung cho những hệ đó. Thực hành chính dùng **PostgreSQL + pgvector + JDBC** để minh họa cả tìm top-k chính xác lẫn ANN; các engine khác có cú pháp/chế độ index khác nhau.

> **Nguyên tắc:** Tìm đúng đối tượng bằng ID cần điều kiện equality/constraint. Tìm những đối tượng “gần nhất” theo vector cần metric đã định nghĩa. ANN chỉ là **cách tăng tốc tìm láng giềng**, có thể không trả đủ những láng giềng tốt nhất; nó không phải một định nghĩa mới của sự tương đồng.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài này, người học có thể:

1. Phân biệt **exact key/keyword lookup**, **exact vector kNN** và **ANN**.
2. Biểu diễn document/chunk bằng embedding và tính đúng khoảng cách **cosine, Euclidean/L2, inner product**.
3. Giải thích vì sao HNSW và IVF có thể bỏ lỡ láng giềng thực sự gần nhất.
4. Sử dụng `pgvector` từ Java để tìm top-k có kiểm soát, so sánh kết quả exact/ANN.
5. Đọc execution plan và đo `recall@k`, `p95/p99 latency`, memory, throughput, chi phí ingest/indexing.
6. Áp đúng **tenant filter, authorization, model version, dimension** và quota.
7. Lựa chọn vector-only, lexical-only hoặc **hybrid retrieval + reranking** theo nghiệp vụ.

**Use case:** Nền tảng có 5 triệu chunk kiến thức. Mỗi chunk gồm `tenantId`, `documentId`, `chunkId`, tiêu đề, nội dung, trạng thái xuất bản và embedding được sinh từ một mô hình cố định. API có hai phương thức:

```text
GET /knowledge/by-id/{documentId}
    -> Trả đúng document ID của tenant, hoặc NOT_FOUND.

POST /knowledge/semantic-search
    {"question": "...", "topK": 10}
    -> Trả các chunk có nội dung gần nghĩa với câu hỏi,
       kèm điểm/distance và nguồn tham khảo.
```

Một API có thể dùng cả hai đường: **equality tìm document nguồn**, **ANN truy xuất ứng viên**, rồi kiểm tra quyền và **rerank**. Tuyệt đối không dùng phép “tương đồng cao” để thay thế yêu cầu bảo đảm một ID hoặc một quyền truy cập chính xác.

## 2. Bốn loại truy vấn dễ bị đánh đồng

| Loại tìm kiếm | Câu hỏi | Điều kiện đúng | Ví dụ | Chỉ mục thường dùng |
| --- | --- | --- | --- | --- |
| **Equality/exact-match** | “Có đúng khóa K không?” | Đối tượng có khóa khớp chính xác | `document_id='mongodb-007'` | B-tree/hash tùy engine, unique index |
| **Lexical/term search** | “Có chứa thuật ngữ/token phù hợp không?” | Theo rules tokenizer, normalization và query | `"retryable writes"` | Inverted index/full-text |
| **Exact vector kNN** | “Trong tập ứng viên hợp lệ, k vector nào có distance nhỏ nhất?” | So sánh **đầy đủ ứng viên** theo metric và tie-break | 10 chunk gần vector câu hỏi nhất | Exhaustive calculation + top-k sort/heap |
| **Approximate vector kNN (ANN)** | “Có thể lấy nhanh k vector gần đúng không?” | Chấp nhận mất một số true neighbors trong giới hạn đo được | HNSW / IVF trên 5 triệu vectors | Specialized ANN index |

**Điểm dễ nhầm:** “exact lexical search” không giống “exact kNN”. Full-text search có tokenizer, stemming, synonym, BM25 và ranking nên cũng **không nhất thiết là so khớp chuỗi byte-for-byte**. `LIKE '%java%'`, search theo token `java` và equality trên `document_id` là ba semantics khác nhau.

### 2.1. Tìm gần nghĩa không bảo đảm đúng sự thật

Embedding giúp thu được tín hiệu tương tự ngữ nghĩa, ví dụ “thử lại thao tác ghi khi mất ACK” có thể gần “idempotent write retries”. Nhưng độ tương đồng cao **không chứng minh** tài liệu đúng, mới nhất hay được phép xem. ANN còn có thể trả false neighbors nếu dữ liệu/query embedding khác model, corpus sai hoặc index mất recall.

Với truy vấn dạng định danh pháp lý, quyền truy cập, hóa đơn, mã đối tượng, số phiên bản API hoặc `CVE-xxxx`, **exact-match/structured predicate thường là điều kiện cần**; vector search có thể bổ trợ tìm mô tả, không được ghi đè match chính xác.

### 2.2. Quy trình lựa chọn nhanh

```mermaid
flowchart TD
    Q["Yêu cầu tìm kiếm"] --> A{"Có khóa/điều kiện bắt buộc khớp đúng?"}
    A -->|Có| E["Equality/filter + index + auth"]
    A -->|Không hoặc sau lọc| S{"Cần tìm theo từ vựng hay ý nghĩa?"}
    S -->|Từ vựng/symbol| L["Lexical/Full-text retrieval"]
    S -->|Ngữ nghĩa| V{"Corpus và SLO cho phép xét hết?"}
    V -->|Có| X["Exact vector kNN"]
    V -->|Không| N["ANN với recall budget"]
    L --> H["Hợp nhất/rerank nếu hybrid"]
    X --> H
    N --> H
    E --> H
    H --> R["Kiểm quyền + trả nguồn và score"]
```

Sơ đồ là **hướng ra quyết định**, không phải thuật toán framework tự chọn. Một hệ production thường sử dụng nhiều tầng kết hợp, nhất là khi tài liệu có tên riêng, mã kỹ thuật hoặc quyền tenant.

## 3. Vector embedding: biểu diễn và phiên bản mô hình

Một embedding là vector số thực cố định chiều biểu diễn đối tượng, đoạn văn, ảnh hoặc truy vấn theo mô hình đã chọn:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d)\in\mathbb{R}^{d}
\]

Ví dụ minh họa chỉ có 3 chiều:

```text
documentId: doc-11
chunkId:    3
text:       "Retry counter increment sau timeout có thể nhân đôi."
modelId:    embedding-model-A-v1
dimension:  3 (minh họa)
embedding:  [0.12, -0.37, 0.91]
```

**Quan trọng:**

- Vector **không tự có ý nghĩa** nếu không biết model, cách tạo/chunk, preprocess, dimension và metric.
- Cùng một tài liệu dùng hai embedding models khác nhau có thể rơi vào hai không gian không tương thích. Không so trực tiếp vector của model A với query vector model B.
- Khi nâng model, cần chiến lược backfill/reindex, dual-read/cutover và kiểm tra recall. Chỉ đổi cấu hình query model trong khi corpus vẫn mang vector model cũ có thể khiến kết quả vô nghĩa dù API vẫn trả 200.
- Hai chiều bằng nhau **không đủ** để chứng minh hai model embeddings tương thích.
- Embedding có thể làm lộ thông tin về dữ liệu nguồn theo một số kiểu tấn công suy luận; không tự coi vector là đã được ẩn danh.

### 3.1. Chunking ảnh hưởng chất lượng nhiều như index

Một document dài có thể được chia thành nhiều chunk. Chunk quá dài chứa nhiều chủ đề khiến embedding thiếu tập trung; chunk quá ngắn thiếu ngữ cảnh. Một số chiều thiết kế:

| Quyết định | Phạm vi cần xác định |
| --- | --- |
| Độ dài chunk | Số token/ký tự theo model và chất lượng retrieval |
| Overlap | Bao nhiêu ngữ cảnh trùng giữa hai chunk |
| Metadata | Document ID, nguồn, section, tenant, ACL, version |
| Cập nhật | Sửa một document cần cập nhật/xóa những chunk cũ nào |
| Dedupe | Chunk trùng nội dung có làm tràn top-k không |
| Source tracing | Có thể dẫn người học tới tài liệu gốc sau retrieval không |

ANN index không bù được một embedding được tạo trên chunk vô nghĩa hoặc dữ liệu nguồn không còn đúng.

## 4. Ba hàm khoảng cách/tương đồng phổ biến

Độ “gần” phụ thuộc hàm đo, không chỉ từ “vector”. Hãy chọn metric **phù hợp với mô hình embedding**.

### 4.1. Euclidean / L2

\[
d_{L2}(\mathbf{x},\mathbf{q}) =
\sqrt{\sum_{i=1}^{d}(x_i-q_i)^2}
\]

Khoảng cách **càng nhỏ càng gần**. L2 tính cả phương và độ lớn vector. Với embeddings chưa chuẩn hóa, độ lớn có thể ảnh hưởng thứ tự.

### 4.2. Cosine similarity và cosine distance

\[
\operatorname{cosSim}(\mathbf{x},\mathbf{q})=
\frac{\mathbf{x}\cdot\mathbf{q}}
{\|\mathbf{x}\|\;\|\mathbf{q}\|}
\]

\[
d_{\cos}(\mathbf{x},\mathbf{q})=1-\operatorname{cosSim}(\mathbf{x},\mathbf{q})
\]

Cosine nhấn mạnh **góc/phương**, không trực tiếp đánh giá độ lớn. Công thức không xác định khi một vector có norm bằng 0; nhiều vector index cosine cũng không lập chỉ mục zero vectors như vectors hợp lệ.

### 4.3. Dot product / inner product

\[
\operatorname{dot}(\mathbf{x},\mathbf{q})
=\sum_{i=1}^{d}x_iq_i
\]

Dot product **càng lớn** có thể được coi là càng tương tự trong mô hình được thiết kế phù hợp, nhưng nó chịu ảnh hưởng độ lớn vector. Với vector đã được chuẩn hóa về norm 1, thứ tự cosine similarity, dot product và L2 có quan hệ gần nhau; với vector chưa chuẩn hóa thì **không thể tự thay metric**.

### 4.4. Ví dụ tính tay

Với query `q=(1,0)`:

| Candidate | Vector | Cosine similarity (xấp xỉ) | L2 distance (xấp xỉ) |
| --- | --- | ---: | ---: |
| A | `(0.9,0.1)` | 0,994 | 0,141 |
| B | `(0.8,0.6)` | 0,800 | 0,632 |
| C | `(0,1)` | 0,000 | 1,414 |
| D | `(-1,0)` | -1,000 | 2,000 |

Với cả hai metric trong ví dụ, thứ tự A, B, C, D. Nhưng nếu một candidate có vector `(10,10)`, dot product với `q` bằng 10, lớn hơn của A (0,9), dù góc của `(10,10)` không gần phương `q` bằng A. Vì vậy **metric phải được pin theo model và mục tiêu training**, không chọn theo tên hàm trông quen.

### 4.5. Khoảng cách khác score đã chuẩn hóa

Một API trả `distance=0.18` không mặc nhiên có nghĩa “82% xác suất câu trả lời đúng”. `similarity=1-distance` với cosine chỉ là biến đổi số học trong một số hệ. Không biểu diễn điểm đó thành **độ tin cậy thực tế** nếu chưa hiệu chuẩn/đánh giá với dữ liệu gán nhãn.

## 5. Exact lookup: chọn chỉ mục theo khóa và điều kiện bắt buộc

Với `GET /knowledge/by-id/doc-11`, mục tiêu là tìm đúng document của tenant. Câu SQL PostgreSQL minh họa:

```sql
SELECT document_id, title, updated_at
FROM knowledge_documents
WHERE tenant_id = $1
  AND document_id = $2
  AND publication_status = 'PUBLISHED';
```

Một unique index trên `(tenant_id, document_id)` bảo vệ tính duy nhất theo tenant và tăng tốc tra cứu phù hợp. Với MongoDB, tương tự là compound unique index; với Redis là key lookup; với Cassandra phải khớp partition key đã thiết kế; với Neo4j dùng property/index/constraint trên khóa. **Không** dùng ANN để thay điều kiện `document_id = ?`.

### 5.1. Exact word lookup khác full-text search

Một câu hỏi kỹ thuật có thể cần khớp **từ chính xác** như `E11000`, `LOCAL_SERIAL`, `HNSW` hoặc `CVE-2026-xxxx`. BM25/inverted index thường hữu ích vì giữ tín hiệu lexical; embeddings có thể bỏ qua mã hiếm hoặc làm lẫn tên phiên bản.

- **Equality**: byte/string theo collation/operator đã định nghĩa, dùng cho khóa định danh.
- **Prefix/pattern**: `starts_with`, SQL `LIKE 'java%'` hoặc equivalent, cần chọn index phù hợp.
- **Full-text**: tokenizer, analyzer, stemming và scoring; “đúng từ” phụ thuộc analyzer/phrase semantics.
- **Vector**: tìm tương tự theo embedding, không đảm bảo cùng token.

**Không đồng nhất full-text với fuzzy matching** và cũng không suy một truy vấn lexical dùng BM25 luôn là exact equality. Hybrid retrieval có thể giữ cả từ khóa chính xác và ngữ nghĩa mềm.

## 6. Exact vector kNN: định nghĩa kết quả chuẩn (ground truth)

Cho tập ứng viên hợp lệ `S` và query vector `q`, exact top-k là các `k` vector có distance nhỏ nhất theo metric đã chọn:

\[
\operatorname{ExactTopK}(q,S)
=\operatorname*{arg\,topk}_{x\in S}\{-d(q,x)\}
\]

Nếu chọn tie-break rõ ràng (ví dụ `chunk_id ASC`) và dataset/transaction snapshot không đổi, exact top-k có thứ tự có thể kiểm chứng. Với tổng `N` ứng viên, cách brute-force cơ bản phải tính khoảng cách cho **đủ N** và giữ k điểm tốt nhất. Chi phí tính thô thường tỷ lệ theo `N × d`, rồi có thêm chi phí lựa chọn/sắp thứ tự.

```mermaid
flowchart LR
  Q["Vector query q"] --> S["Lọc ứng viên hợp lệ theo tenant, model, trạng thái"]
  S --> A["Tính distance với TẤT CẢ ứng viên"]
  A --> T["Chọn top-k, tie-break"]
  T --> R["Exact result / ground truth"]
```

**Exact** ở đây nghĩa “không cố tình bỏ ứng viên theo thuật toán ANN” trong phạm vi tập `S`. Nó **không** nghĩa embedding mô tả ý nghĩa hoàn hảo, kết quả truy xuất chắc chắn đúng nghiệp vụ hoặc dữ liệu không bao giờ thay đổi.

### 6.1. Khi nào exact kNN là lựa chọn hợp lý?

- Một tenant chỉ có vài nghìn vectors sau filter.
- Tập ứng viên cực chọn lọc theo category/date/ACL.
- Bài toán đòi ground truth để **đo ANN recall**.
- Cần kết quả deterministic cho một workflow/hợp đồng có mức tolerance thấp và dữ liệu có thể khóa snapshot.
- Hệ mới có corpus nhỏ, chưa cần gánh vận hành index chuyên dụng.

Exact có thể dùng CPU lớn khi N và d lớn, nhưng với tập sau filter nhỏ, **exact scan có thể nhanh hơn ANN** do không phải đi graph/index phức tạp và kiểm tra nhiều candidates.

### 6.2. Khi nào exact lookup tuyệt đối không thay bằng nearest?

Khi kiểm tra `tenant_id`, `user_id`, `document_id`, `ACL`, `is_deleted` hoặc `published`, điều kiện đó là **hard predicate**, không phải khoảng cách. Nếu ANN trả một document gần đúng nhưng thuộc tenant khác, nó không thể được chấp nhận chỉ vì cosine similarity cao. Authorization phải được kiểm tra ở server/DB theo một đường đáng tin, không đơn thuần lọc UI.

## 7. ANN: vì sao nhanh hơn và vì sao có thể thiếu kết quả?

**Approximate Nearest Neighbor (ANN)** dùng cấu trúc chỉ mục/thuật toán để giảm số candidate cần so sánh, thay vì đánh giá vector của mọi ứng viên.

```mermaid
flowchart LR
  Q["Vector query q"] --> I["ANN index"]
  I --> C["Chọn tập candidates nhỏ"]
  C --> D["Tính distance thật trên candidates"]
  D --> T["Trả top-k trong candidates"]
  E["Exact top-k toàn corpus"] -. "Có thể có neighbors bị bỏ sót" .-> T
```

ANN có thể trả 8 trong 10 láng giềng gần nhất thực sự và 2 ứng viên khác hơi xa hơn. Nếu ứng dụng chấp nhận mất recall để giảm p99 từ hàng trăm mili-giây xuống vài chục mili-giây ở quy mô lớn, đó có thể là **đánh đổi hợp lý**. Nhưng nếu thuật toán được dùng trong đường cần không bỏ lỡ sự kiện/ID bắt buộc, ANN không phải giải pháp đúng.

### 7.1. Các nhóm thuật toán

| Thuật toán | Ý tưởng | Trade-off thường gặp |
| --- | --- | --- |
| **HNSW** (Hierarchical Navigable Small World) | Duyệt đồ thị láng giềng nhiều lớp để tìm vùng gần query | Recall/latency tốt trong nhiều workload; index memory và build/updates có thể đáng kể |
| **IVF / IVFFlat** | Chia không gian vector thành các cụm/list, chỉ thăm một số list | Tốc độ tùy số list/probes; cần training/partition tương đối tốt |
| **PQ / quantization** | Nén/biểu diễn gần đúng vector để giảm memory và chi phí so sánh | Sai số tính khoảng cách, cần rerank khi quality quan trọng |
| **LSH và biến thể** | Hash/locality để tăng xác suất đưa vector gần vào cùng bucket | Hiệu quả phụ thuộc metric, độ dài và dữ liệu |
| **Exact flat index/scan** | Tính khoảng cách toàn bộ hoặc dùng SIMD/optimized compute | Recall lý thuyết cao nhất theo metric nhưng chi phí tăng cùng N |

Không có “HNSW luôn tốt hơn IVF” cho mọi N/d, cập nhật, RAM, filter selectivity và SLA. Chọn bằng benchmark **cùng dữ liệu, cùng model và cùng bộ queries**.

### 7.2. Tham số điều khiển recall/latency

Với HNSW, thường gặp:

- `m`: số kết nối cạnh/hệ số xây đồ thị, ảnh hưởng memory và chất lượng/chi phí.
- `ef_construction`: độ rộng tìm kiếm khi xây chỉ mục, ảnh hưởng thời gian build và chất lượng graph.
- `ef_search`: phạm vi tìm candidates lúc query; tăng thường cải thiện recall nhưng tăng CPU/latency.

Với IVFFlat, thường gặp:

- `lists`: số cụm/list của index.
- `probes`: số list truy cập ở một query; nhiều probes thường tăng recall và lượng việc.

Những tham số này **phụ thuộc engine/version**; không copy một giá trị từ benchmark sang production mà chưa kiểm tra RAM, thông lượng update và mức recall thực tế.

### 7.3. ANN không phải sai số cố định “5%”

Một hệ đạt `recall@10=0.95` trung bình có thể vẫn mất nhiều neighbor ở các query khó: dữ liệu long-tail, filter tenant nhỏ, vector nằm gần ranh giới cluster, độ phân bố không đều, hoặc index chưa cập nhật. Không nên dùng một con số recall toàn hệ để che hiệu năng kém cho một nhóm tenant hoặc category quan trọng.

## 8. Hai chế độ thực thi phải được so sánh trên cùng tập dữ liệu

Khi đo exact kNN và ANN, kết quả chỉ so sánh được nếu cùng:

- **Document/chunk snapshot** hoặc cùng phiên bản dữ liệu đã đóng băng.
- **Query embeddings**, do cùng một model và preprocessing tạo.
- **Distance metric**, ví dụ cosine distance trong cả hai chế độ.
- **Tenant, ACL, trạng thái xuất bản, model version** và những hard filters khác.
- **top-k**, quy tắc xử lý ties và quality criteria.

Không lấy exact top-10 từ 50.000 vector của tenant `t1` rồi so với ANN top-10 trên 5 triệu vector của mọi tenant; hai bài toán có tập `S` khác nhau. Cũng không so cosine trong exact với inner product trong ANN nếu embeddings chưa được chuẩn hóa.

### 8.1. Điểm dữ liệu phải được định danh ổn định

Một chunk có thể được lưu với:

```text
tenant_id          = t1
document_id        = java-cassandra-006
chunk_id           = stable-uuid
embedding_model_id = embed-v1
publication_status = PUBLISHED
content_version    = 8
content_hash       = sha256(...)
embedding          = [0.12,-0.37,...]
```

`chunk_id` cần ổn định trong một lần benchmark và trace được tới nguồn. Nếu chunking thay đổi khi reindex, không thể đơn giản đối chiếu ID cũ/mới để nói recall giảm: tập ứng viên đã khác. Phải có một **corpus version**/snapshot rõ ràng.

### 8.2. Hard filter phải được áp ở đâu?

Giả sử người dùng chỉ có quyền nhìn thấy 100.000 vectors của tenant `t1` trong tổng 5 triệu. Mục tiêu chính xác là top-k **trong 100.000 vectors hợp lệ**, không phải top-k toàn hệ rồi mới loại tenant khác ở UI.

```mermaid
flowchart TD
  Q["Query từ user t1"] --> AUTH["Xác thực tenant/ACL"]
  AUTH --> S["Tập ứng viên hợp lệ S"]
  S --> EX["Exact: xét toàn bộ S"]
  S --> AN["ANN: tìm nhanh trên index + bảo vệ hard filters"]
  EX --> X["Top-k chuẩn của S"]
  AN --> Y["Top-k gần đúng, có thể thiếu true neighbors"]
  Y --> V["Kiểm quyền lần cuối + trả nguồn"]
```

Trong từng engine, vị trí filter thực tế (trước/during/sau ANN candidate generation) có thể khác. **Đúng về authorization ở output** và **tối ưu recall khi filter rất chọn lọc** là hai vấn đề riêng; cần hiểu cả hai.

## 9. Thiết lập pgvector: schema minh họa và dữ liệu nhỏ

`pgvector` là extension của PostgreSQL hỗ trợ kiểu vector và các phép toán khoảng cách, cùng chỉ mục ANN như HNSW/IVFFlat ở những phiên bản tương ứng. Dùng nó giúp Java thực hành cả **SQL lọc chính xác** và **vector retrieval** trên một hệ dữ liệu quen thuộc.

Để bài tập dễ tính tay, vector có **3 chiều**. Trong production model có thể dùng hàng trăm/hàng nghìn chiều, tùy khả năng và giới hạn của kiểu/index trong phiên bản pgvector. Nếu đổi dimension, phải kiểm tra schema/type/index, không đổ một vector kích thước khác vào cột cố định rồi hy vọng database tự padding.

### 9.1. DDL tạo extension và bảng

```sql
-- Chạy trong môi trường bài tập có quyền quản trị extension.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE knowledge_chunks (
    tenant_id           text NOT NULL,
    chunk_id            uuid NOT NULL,
    document_id         text NOT NULL,
    title               text NOT NULL,
    publication_status  text NOT NULL
        CHECK (publication_status IN ('DRAFT', 'PUBLISHED')),
    embedding_model_id  text NOT NULL,
    content_version     bigint NOT NULL,
    embedding           vector(3) NOT NULL,
    PRIMARY KEY (tenant_id, chunk_id)
);

-- Giúp các truy vấn giới hạn tenant, model và trạng thái.
CREATE INDEX chunks_scope_idx
ON knowledge_chunks (
    tenant_id,
    embedding_model_id,
    publication_status
);
```

**Chưa tạo HNSW ở bước này** để thử tìm exact trước. `PRIMARY KEY (tenant_id,chunk_id)` đảm bảo một chunk ID không trùng trong **cùng tenant**; nó không bắt buộc chunk ID duy nhất toàn hệ. Nếu yêu cầu key khác (document_id/section/version), phải thiết kế riêng.

Bảng chỉ là mô hình luyện tập: chưa có ACL theo từng document, row-level security (RLS), lifecycle content, TTL, partitioning và index strategy của corpus lớn. **Không** cho rằng cột `tenant_id` tự chặn cross-tenant access; quyền truy cập còn phụ thuộc SQL được server xây dựng, DB roles và chính sách.

### 9.2. Dữ liệu mẫu

```sql
INSERT INTO knowledge_chunks (
    tenant_id, chunk_id, document_id, title,
    publication_status, embedding_model_id,
    content_version, embedding
)
VALUES
('t1', '00000000-0000-0000-0000-000000000001',
 'doc-a', 'Retry write an toàn',
 'PUBLISHED', 'embed-demo-v1', 1, '[0.9,0.1,0]'),
('t1', '00000000-0000-0000-0000-000000000002',
 'doc-b', 'Xử lý unknown outcome',
 'PUBLISHED', 'embed-demo-v1', 1, '[0.8,0.6,0]'),
('t1', '00000000-0000-0000-0000-000000000003',
 'doc-c', 'Cache TTL',
 'PUBLISHED', 'embed-demo-v1', 1, '[0,1,0]'),
('t1', '00000000-0000-0000-0000-000000000004',
 'doc-d', 'Quan hệ graph',
 'PUBLISHED', 'embed-demo-v1', 1, '[-1,0,0]'),
('t1', '00000000-0000-0000-0000-000000000005',
 'doc-draft', 'Bản nháp nội bộ',
 'DRAFT', 'embed-demo-v1', 1, '[1,0,0]'),
('t2', '00000000-0000-0000-0000-000000000006',
 'doc-private', 'Tài liệu tenant khác',
 'PUBLISHED', 'embed-demo-v1', 1, '[1,0,0]');
```

Mục tiêu query: `tenant_id='t1'`, `publication_status='PUBLISHED'`, `embedding_model_id='embed-demo-v1'`, vector hỏi `q=[1,0,0]`. Bản DRAFT của `t1` và tài liệu của `t2` cùng có vector **trùng hoàn toàn với query**, nhưng **không được phép** xuất hiện trong tập hợp ứng viên hợp lệ.

### 9.3. Tra cứu đúng chunk ID

```sql
SELECT chunk_id, document_id, title
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND chunk_id =
    '00000000-0000-0000-0000-000000000001'
  AND publication_status = 'PUBLISHED';
```

Không dùng phép `ORDER BY embedding ... LIMIT 1` để thay cho lookup bằng `chunk_id`. Một vector rất gần không chắc đại diện cho đúng chunk mà người dùng yêu cầu.

## 10. Exact kNN trong pgvector: xét toàn bộ ứng viên hợp lệ

Ở mức cơ bản, các operator pgvector thường dùng:

| Operator | Metric | Hướng sắp xếp |
| --- | --- | --- |
| `<->` | L2/Euclidean distance | Nhỏ hơn là gần hơn |
| `<=>` | Cosine distance | Nhỏ hơn là gần hơn |
| `<#>` | **Negative inner product** | Nhỏ hơn tương ứng inner product lớn hơn |
| `<+>` | L1/Manhattan distance ở những bản hỗ trợ | Nhỏ hơn là gần hơn |

Với inner product, `<#>` trả **giá trị âm của dot product**, không phải cosine similarity. Đừng gắn nhãn mọi operator là “similarity score”.

### 10.1. Query exact khi chưa có ANN index

```sql
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector ASC,
         chunk_id ASC
LIMIT 3;
```

Trong **bảng demo chưa có vector ANN index**, PostgreSQL phải tính khoảng cách và tìm top-k trong tập được lọc; đây là đường **exact** theo metric trên dữ liệu hiện thời. Với `q=[1,0,0]`, kết quả đầu tương ứng `doc-a`, `doc-b`, rồi `doc-c` (theo ví dụ 2D lược phần trục ba).

**Điểm quan trọng:** Khi đã tạo HNSW/IVFFlat, **cùng một câu SQL `ORDER BY ... LIMIT` có thể được planner thực thi qua ANN index**, nên không còn bảo đảm exact chỉ nhờ chữ SQL. Phải xem `EXPLAIN`/execution plan thực tế.

### 10.2. Ground truth cố ý tránh ANN bằng materialized CTE

Một cách phục vụ **benchmark exact** trên PostgreSQL/pgvector phù hợp phiên bản là tạo tập ứng viên **đã được materialize** rồi tính distance ở query bên ngoài:

```sql
WITH eligible AS MATERIALIZED (
    SELECT chunk_id, document_id, title, embedding
    FROM knowledge_chunks
    WHERE tenant_id = $1
      AND embedding_model_id = $2
      AND publication_status = 'PUBLISHED'
)
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> $3::vector AS distance
FROM eligible
ORDER BY distance ASC, chunk_id ASC
LIMIT $4;
```

**Vì sao cách này phục vụ exact?** `eligible` được materialize trước khi query bên ngoài tính `embedding <=> q`. Chỉ mục vector trên **bảng gốc** không thể đáp ứng trực tiếp `ORDER BY` của tập CTE đã materialize; tất cả rows trong `eligible` phải được xét khi chọn top-k. Index B-tree bên trong CTE vẫn có thể giúp **lọc tenant/model/status**.

**Điều kiện sử dụng:** cần phiên bản PostgreSQL hỗ trợ cú pháp `MATERIALIZED` của CTE (PostgreSQL 12+), cùng transaction snapshot/data version, và đủ memory/work_mem/temp disk để materialize tập lớn. Đây là **đường đo chuẩn có thể đắt**, không phải một endpoint mặc định cho mọi người dùng. Kiểm tra `EXPLAIN (ANALYZE, BUFFERS)` của chính câu query benchmark để xác nhận kế hoạch.

### 10.3. Zero vectors, ties và tính nhất quán

Cosine distance với zero vector không xác định; nên validate norm khác 0 và các thành phần là số hữu hạn trước khi ingest. Với các vector khác nhau nhưng cùng distance, exact top-k có thể cần secondary tie-break `chunk_id` để so kết quả reproducible. Trong một lần benchmark, corpus cần bất biến hoặc snapshot isolation phù hợp để kết quả không bị thay đổi bởi concurrent writes.

Không suy exact kNN “trả dữ liệu có chất lượng tối đa”: nó chỉ **chọn chính xác theo metric trên những embeddings hiện có**.

## 11. Tạo HNSW index và truy vấn ANN

Trên dữ liệu production đã đủ lớn, có thể tạo chỉ mục HNSW để tăng tốc top-k:

```sql
-- Chỉ chạy khi đã kiểm tra extension version, tài nguyên và plan.
CREATE INDEX chunks_embedding_hnsw_cosine
ON knowledge_chunks
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Đây là index cho **cosine distance**. Nếu truy vấn thật dùng L2, cần operator class `vector_l2_ops` tương ứng; với inner product, chọn `vector_ip_ops`. Index dùng metric khác với `ORDER BY` có thể không phục vụ query.

**Chi phí cần quan tâm:** index build time, memory, index size trên disk, WAL/replication, tác động đến ingest/update/delete, maintenance và rollback. Không tạo hai ba ANN indexes trên cùng production table chỉ để thử thuật toán nếu chưa có maintenance window và capacity plan.

### 11.1. Query ANN không cần từ khóa “APPROX”

```sql
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

Nếu có index tương thích và cost model chọn dùng, PostgreSQL có thể dùng `Index Scan` trên HNSW để lấy candidates gần query, **kết quả có thể gần đúng**. Tuy nhiên với dataset demo chỉ vài rows, optimizer rất có thể chọn **sequential scan + sort** và trả kết quả exact, vì đó rẻ hơn. Vì vậy không định nghĩa “ANN được kích hoạt” chỉ từ việc index tồn tại.

### 11.2. Kiểm tra physical plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT chunk_id, document_id,
       embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

Nếu plan có `Index Scan using chunks_embedding_hnsw_cosine`, query đã đi qua ANN index. Nếu plan có `Seq Scan` và `Sort`, nó đã xét các ứng viên phù hợp theo cơ chế exact của query đó, không phải do ANN index. **`EXPLAIN ANALYZE` thực thi SELECT**, nên dùng benchmark trong môi trường kiểm soát; nếu câu query là mutation, `ANALYZE` có thể thực sự ghi dữ liệu.

### 11.3. Điều chỉnh `ef_search` theo mỗi transaction

Trên pgvector hỗ trợ HNSW:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT chunk_id, document_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction. Tăng `ef_search` thường có thể cải thiện recall nhưng tăng việc duyệt index/latency; không cam kết quy luật tuyến tính hoặc recall 100%. Phải đo dưới workload thực. Các mức cấu hình session/global khác nhau cần quản trị cẩn thận với connection pool, tránh rò một thiết lập của tenant/workload sang request khác.

## 12. IVFFlat: một lựa chọn ANN khác và điểm cần tránh

Nếu engine/phiên bản pgvector hỗ trợ `ivfflat`, có thể tạo index:

```sql
-- Benchmark riêng: không tạo đồng thời nhiều chỉ mục trên prod
-- chỉ vì muốn so sánh, và phải có dữ liệu thích hợp để training.
CREATE INDEX chunks_embedding_ivf_cosine
ON knowledge_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Với IVFFlat, `lists` biểu diễn số nhóm/list. Khi query, `ivfflat.probes` chi phối số list được xét:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT chunk_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 10;

COMMIT;
```

**Lưu ý:**

- `lists=100`/`probes=10` chỉ là ví dụ cú pháp, **không** phải con số tối ưu cho bảng demo sáu rows hoặc 5 triệu rows. Cần training/khối dữ liệu phù hợp; IVFFlat thường nên được xây sau khi có dữ liệu đại diện.
- Khi `probes` tiến gần số list, chi phí tăng, planner có thể chọn đường khác; không xem mỗi request chắc chắn dùng ANN.
- HNSW và IVF có hành vi khác nhau với ingest, memory, update, skew, dimension và high-selectivity filters.
- Query trên index IVF ở data set nhỏ có thể cho kết quả kém hoặc planner không dùng index. Benchmark trên kích thước và phân bố thật.

## 13. Hard filters và ANN index: bẫy thiếu kết quả sau lọc

Giả sử tập 5 triệu embeddings có chỉ 1% thuộc tenant `t1`. Nếu ANN tìm một lượng candidates gần query từ **index toàn hệ**, sau đó server loại candidate không thuộc tenant, nhiều neighbors có thể bị loại. Một query `LIMIT 10` sau filter có thể trả **ít hơn 10 kết quả** dù tenant `t1` có hàng chục nghìn chunks hợp lệ.

### 13.1. Vì sao `WHERE tenant_id = ?` vẫn cần nhưng chưa đủ cho recall?

```sql
SELECT chunk_id, title
FROM knowledge_chunks
WHERE tenant_id = $1
  AND embedding_model_id = $2
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> $3::vector
LIMIT 10;
```

**Đúng về logic đầu ra:** SQL `WHERE` phải lọc rows trả về, nên không được trả document t2. Tuy nhiên, tùy engine/plan, ANN index có thể lấy một số ứng viên trước rồi áp một số filter sau, dẫn tới **underfilled top-k** hoặc recall thấp. Không thể suy “đã viết WHERE thì ANN chắc chắn tìm đủ 10 láng giềng tốt nhất của tenant” chỉ từ cú pháp SQL.

Giải pháp có thể cân nhắc:

1. **Exact scan trên tập đã lọc** khi số eligible rows nhỏ.
2. **Partition/shard theo tenant hoặc model** nếu dữ liệu, số tenant và workload biện minh.
3. **Partial vector index** cho nhóm `publication_status/model/tenant` có nhu cầu cao, kiểm tra điều kiện của index và chi phí vận hành.
4. Tăng `ef_search` hoặc `probes` trong budget để có nhiều candidates hơn.
5. Với **pgvector 0.8.0+** và cấu hình hỗ trợ, xem *iterative index scans* (`hnsw.iterative_scan` hoặc `ivfflat.iterative_scan`) để tiếp tục tìm khi post-filter quá ít results; đánh giá strict vs relaxed order, giới hạn scan và version.
6. Chia hai bước: exact filter tạo tập ứng viên hữu hạn rồi vector rerank khi tập nhỏ.

Không chọn partition một table thành hàng triệu tenant partitions một cách máy móc; overhead DDL/metadata/maintenance có thể còn đắt hơn filter vấn đề ban đầu.

### 13.2. Ví dụ partial HNSW theo trạng thái và model

```sql
CREATE INDEX published_v1_embedding_hnsw
ON knowledge_chunks
USING hnsw (embedding vector_cosine_ops)
WHERE publication_status = 'PUBLISHED'
  AND embedding_model_id = 'embed-demo-v1';
```

Index này có thể phù hợp nếu truy vấn gần như luôn dùng đúng trạng thái/model đó, giảm corpus không cần thiết. Nhưng **không** tự tách tenant; vẫn cần tenant restriction trong query và kiểm thử recall theo từng tenant. Nếu model khác hoặc trạng thái khác, partial index không áp dụng. Planner có thể cần điều kiện predicate tương ứng nhìn thấy được để chọn index.

### 13.3. Authorization phải được thực hiện trước khi trả kết quả

Hệ nhiều tenant không thể xem `tenant_id` là một “soft preference” trong rank score. Quyền `viewer` với document `private` phải là hard authorization; `rerank` không được chọn lại document bị loại. Có thể dùng:

- DB roles/RLS cho PostgreSQL nếu đã thiết kế chính sách đúng.
- Query prefilter theo tenant, published, ACL metadata.
- Filter lại theo **nguồn quyền tin cậy** trước khi trả snippet/URL cho client.
- Chỉ dùng text/embedding của tài liệu được phép trong downstream model context.

**Lưu ý security:** Post-filter trong Java sau khi đọc raw documents thuộc tenant khác có thể đã đưa dữ liệu không được phép vào process/log/trace. Tránh thiết kế “tìm trên mọi tenant rồi lọc cuối” khi data isolation là invariant.

## 14. Java JDBC: tìm chính xác bằng khóa và truy vấn vector có giới hạn

Ví dụ dùng **Java 17**, `DataSource` và PostgreSQL JDBC. Không cần Java driver hiểu sâu toán vector nếu dùng **query parameters cast thành kiểu `vector`**, nhưng phải validate chiều và giá trị số trước khi bind. Đối với ứng dụng lớn, có thể dùng thư viện `pgvector-java`/codec tương ứng thay vì dựng vector literal; cần pin thư viện/driver version.

### 14.1. DTO và chuyển float[] thành vector parameter

```java
import java.util.StringJoiner;
import java.util.UUID;

record SearchHit(
    UUID chunkId,
    String documentId,
    String title,
    double cosineDistance
) {}

static String vectorLiteral(float[] vector, int expectedDimensions) {
    if (vector == null ||
        vector.length != expectedDimensions ||
        expectedDimensions < 1) {
        throw new IllegalArgumentException("Dimension mismatch");
    }

    double squaredNorm = 0;
    StringJoiner parts = new StringJoiner(",", "[", "]");

    for (float component : vector) {
        if (!Float.isFinite(component)) {
            throw new IllegalArgumentException(
                "Non-finite vector component");
        }
        parts.add(Float.toString(component));
        squaredNorm += (double) component * component;
    }

    if (squaredNorm <= 0.0) {
        throw new IllegalArgumentException(
            "Zero vector invalid for cosine search");
    }
    return parts.toString();
}
```

Đây là **chuyển đổi có validation** thành cú pháp text input mà pgvector hiểu. Chuỗi được đưa qua **`PreparedStatement.setString`** kèm `?::vector`, không chèn trực tiếp vào SQL. Với dimension 768 hoặc 1536, nên chọn kiểu/binary codec thích hợp nếu benchmark cho thấy string conversion là nút thắt. Số thực cần có độ lớn hữu hạn/norm hợp lệ, và expected dimensions phải đến từ **embedding model catalog**, không tin client tự gửi.

### 14.2. Tra cứu chunk chính xác

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

record ChunkSummary(UUID id, String documentId, String title) {}

static Optional<ChunkSummary> findByExactId(
        DataSource dataSource,
        String authorizedTenant,
        UUID chunkId) throws SQLException {

    String sql = """
        SELECT chunk_id, document_id, title
        FROM knowledge_chunks
        WHERE tenant_id = ?
          AND chunk_id = ?
          AND publication_status = 'PUBLISHED'
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, authorizedTenant);
        ps.setObject(2, chunkId);
        ps.setQueryTimeout(2);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next()
                ? Optional.of(new ChunkSummary(
                    rs.getObject("chunk_id", UUID.class),
                    rs.getString("document_id"),
                    rs.getString("title")
                ))
                : Optional.empty();
        }
    }
}
```

`authorizedTenant` phải xuất phát từ authentication/authorization layer đã kiểm tra. Câu query này **không** sử dụng embedding, distance hay ANN. Khi kết quả rỗng, đừng tự tìm “ID tương tự” rồi trả nhầm tài liệu của người khác.

### 14.3. Truy vấn nearest neighbors: ANN hay exact phụ thuộc plan

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

static List<SearchHit> nearestChunks(
        DataSource dataSource,
        String authorizedTenant,
        String modelId,
        float[] queryEmbedding,
        int requestedK) throws SQLException {

    if (!"embed-demo-v1".equals(modelId)) {
        throw new IllegalArgumentException("Unsupported model");
    }
    String vector = vectorLiteral(queryEmbedding, 3);
    int k = Math.min(Math.max(requestedK, 1), 50);

    String sql = """
        SELECT chunk_id, document_id, title,
               embedding <=> ?::vector AS distance
        FROM knowledge_chunks
        WHERE tenant_id = ?
          AND embedding_model_id = ?
          AND publication_status = 'PUBLISHED'
        ORDER BY embedding <=> ?::vector
        LIMIT ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, vector);
        ps.setString(2, authorizedTenant);
        ps.setString(3, modelId);
        ps.setString(4, vector);
        ps.setInt(5, k);
        ps.setQueryTimeout(2);

        List<SearchHit> results = new ArrayList<>();
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                results.add(new SearchHit(
                    rs.getObject("chunk_id", UUID.class),
                    rs.getString("document_id"),
                    rs.getString("title"),
                    rs.getDouble("distance")
                ));
            }
        }
        return List.copyOf(results);
    }
}
```

**Không đặt tên method này là `exactTopK`** vì PostgreSQL có thể dùng HNSW/IVFFlat nếu đã tạo index. Method biểu diễn **mục tiêu kNN và hard filters**, trong khi execution plan quyết định tính exact/approx của cách tìm. Để đo ground truth, dùng query materialized CTE ở `10.2` hoặc môi trường không có ANN index và xác nhận plan.

### 14.4. Cấu hình `ef_search` có hiệu lực trong transaction

Nếu cần tuning theo workload và đã xác nhận session dùng HNSW, `SET LOCAL` phải ở cùng transaction với câu query:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (var statement = connection.createStatement()) {
            // Giá trị cố định do server config chọn; không lấy từ user.
            statement.execute("SET LOCAL hnsw.ef_search = 100");
        }

        // Thực thi PreparedStatement SELECT cùng connection tại đây.
        // Không lấy connection khác cho câu query.
        connection.commit();
    } catch (java.sql.SQLException failure) {
        connection.rollback();
        throw failure;
    }
}
```

**Đây là skeleton transaction**, chưa có lệnh SELECT thực trong block. Production phải đặt `PreparedStatement` vào cùng connection rồi tiêu thụ kết quả trước commit. Không thay `SET LOCAL` bằng `SET` toàn session trong connection pool khi chưa có cơ chế reset, vì dễ rò cấu hình giữa requests.

## 15. Đo `recall@k` và latency: ANN phải được chứng minh bằng số

Đánh giá ANN cần một tập **ground truth exact** đã tính trên cùng corpus/query/filter/metric. Ký hiệu:

- `E_k(q)`: tập k ID của exact top-k.
- `A_k(q)`: tập ID ANN trả về ở cùng truy vấn.
- `k`: số neighbor mong muốn, ví dụ 10.

\[
\operatorname{recall@k}(q)
=\frac{|E_k(q)\cap A_k(q)|}{|E_k(q)|}
\]

Nếu exact top-10 có 10 ID và ANN khớp 8 ID, `recall@10 = 0.8`. Nếu sau hard filter chỉ có 6 ứng viên hợp lệ, denominator phải là **số kết quả exact hợp lệ thực sự** (ví dụ 6), không phải luôn chia 10.

### 15.1. Java tính recall@k

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

static double recallAtK(
        List<UUID> exactIds,
        List<UUID> approximateIds) {

    if (exactIds.isEmpty()) {
        // Không có ground truth: tách case này khỏi trung bình recall
        // để không tạo ấn tượng quality tốt do tập rỗng.
        return Double.NaN;
    }

    Set<UUID> exact = new HashSet<>(exactIds);
    Set<UUID> approx = new HashSet<>(approximateIds);

    long hits = exact.stream()
        .filter(approx::contains)
        .count();

    return hits / (double) exact.size();
}
```

Chỉ dùng khi exact/ANN đã **dedupe IDs** và cùng k/fingerprint; `Double.NaN` ở tập exact rỗng là tín hiệu “không đủ dữ liệu để đánh giá recall”, cần loại case đó khỏi thống kê theo chính sách đo. Với ties ở ranh giới k, cần quy định tie handling; nếu không, hai bộ kết quả đều hợp lệ theo distance có thể bị đánh giá thấp chỉ vì chọn ID khác.

### 15.2. Recall trung bình che nhóm khó

Không chỉ báo `average recall@10=0.96`. Nên đo:

| Chỉ số | Để trả lời |
| --- | --- |
| Mean/median recall@10 | Mức truy hồi trung bình |
| P5/P10 recall@10 theo query | Bao nhiêu truy vấn tệ hơn hẳn mức trung bình? |
| Recall theo tenant/model/category | Hard filters có làm nhóm nhỏ mất neighbor? |
| Recall theo k, ef_search/probes | Điểm đánh đổi quality–latency nằm ở đâu? |
| Underfilled top-k rate | Có bao nhiêu query trả <k khi tập eligible đủ lớn? |
| p50/p95/p99 latency | Tail latency có đạt SLO khi tải đồng thời? |
| CPU, memory, disk index size | Tăng recall phải trả chi phí gì? |
| Ingest rate/update/delete lag | Index chịu nổi nguồn dữ liệu thay đổi không? |
| Candidate count/filter selectivity | Có đang xét nhiều candidate nhưng loại gần hết? |
| Relevance judgment nDCG/MRR | Người dùng có tìm được tài liệu hữu ích không? |

**Recall@k là chất lượng gần đúng so với exact kNN theo metric**, không phải chất lượng trả lời/chất lượng business. Một vector embedding kém có thể cho `recall@10=1.0` và kết quả vẫn không liên quan tới câu hỏi người học.

### 15.3. Benchmark trên dữ liệu đại diện

Một bộ benchmark tối thiểu cần:

1. Tập query có câu phổ biến, câu hiếm, mã kỹ thuật, truy vấn đa ngôn ngữ.
2. Tenant nhỏ/vừa/lớn; ACL có độ chọn lọc khác nhau.
3. Query vectors tạo bằng **đúng model version** của corpus.
4. Ground truth exact trong snapshot/đợt dữ liệu bất biến.
5. ANN chạy với nhiều `ef_search`/`probes` và mức k.
6. Warm cache/cold cache, nhiều QPS đồng thời và peak updates.
7. Kiểm tra cả **index build** và độ trễ incremental insert/update/delete.
8. Đo application latency từ Java, không chỉ database execution time.
9. Quan sát số request timeout, pool saturation và kết quả bị underfill.
10. Chọn cấu hình theo **SLO + recall floor + chi phí**, không chỉ một benchmark nhanh nhất.


## 16. Khi nào chọn exact kNN, khi nào chọn ANN?

Không cần ANN chỉ vì dữ liệu được lưu dưới dạng vector. Quyết định dựa trên **số candidate sau hard filters**, dimension, QPS, latency SLO, RAM và mức mất recall chấp nhận.

| Điều kiện | Hướng thường hợp lý | Lý do |
| --- | --- | --- |
| Lookup bằng document ID duy nhất | **Exact equality** | Vector rank không thay cho định danh |
| Truy vấn có mã lỗi/API identifier | Lexical + exact filter | Embedding có thể bỏ qua token hiếm |
| Corpus vài trăm/nghìn vectors | **Exact kNN** trước | ANN index có thể tốn overhead hơn scan |
| Chỉ vài trăm candidate sau tenant/ACL filter | **Exact kNN trên tập lọc** | Recall tuyệt đối theo metric, độ trễ có thể tốt |
| Corpus hàng triệu vectors, top-k UI | **ANN benchmark** | Giảm candidate count để đạt latency |
| Không được bỏ sót một item bắt buộc | Exact predicate hoặc kiến trúc bảo đảm mạnh hơn | ANN không có guarantee đầy đủ |
| Vừa tìm theo từ khóa vừa theo ý nghĩa | Hybrid retrieval + rerank | Kết hợp hai loại tín hiệu |
| Cần chuẩn đánh giá ANN | Exact ground truth | Có bộ ID top-k để tính recall |
| Dataset thường xuyên update/re-embed | Benchmark maintenance + query | Index updates và consistency có thể chi phối |
| Nhiều tenant nhỏ trên một index lớn | Exact theo tenant hoặc cấu trúc index phù hợp | Global ANN + post-filter dễ thiếu recall |

### 16.1. Dung lượng vector thô không phải tổng dung lượng index

Với 5 triệu vectors × 768 chiều × 4 byte/float:

\[
5{,}000{,}000 \times 768 \times 4
=15{,}360{,}000{,}000\text{ byte}
\]

Tương đương **15,36 GB (thập phân)** hoặc khoảng **14,3 GiB**, **chỉ riêng thành phần float32**; chưa gồm row headers, metadata, document text, WAL/replication, HNSW edges, index overhead, RAM cho concurrent queries và backup. Nếu mỗi vector có 1.536 chiều, dữ liệu thô gần như gấp đôi.

Không quy hoạch RAM chỉ bằng `numVectors × dimension × 4`. HNSW có graph edges/tầng; IVF có clusters/lists; quantization có thể giảm kích thước nhưng tăng sai số. Cần đo index size, latency và memory thực trên workload đại diện.

### 16.2. Index build và write/update cost

HNSW thường có trade-off recall/latency tốt nhưng xây graph index có thể tiêu RAM và CPU đáng kể. IVFFlat cần dữ liệu đại diện khi phân chia cụm; sự thay đổi phân bố embeddings có thể ảnh hưởng quality. Batch re-embed hàng triệu chunk tạo WAL, disk I/O, backlog và áp lực đối với truy vấn online.

Đánh giá phải gồm **index build time, khả năng rebuild/cutover, incremental insert/update/delete, storage/replication, backup/restore và p99 dưới tải đồng thời**, không chỉ một số latency trong môi trường thử nghiệm.

## 17. Hybrid retrieval: từ khóa chính xác và ý nghĩa cùng tồn tại

Người dùng hỏi `"MongoDB E11000 duplicate key retry"`. Vector search có thể tìm tài liệu về duplicate/retry, nhưng một trang nhắc đúng `E11000` rất đáng ưu tiên. **Hybrid search** thường:

1. Phân tích hard constraints: tenant, quyền, published, model/corpus version.
2. Với ID/mã kỹ thuật, thực hiện exact lookup hoặc lexical rule riêng.
3. Lấy ứng viên lexical bằng inverted index/full-text/BM25 theo engine.
4. Lấy ứng viên vector bằng ANN trên tập có quyền.
5. Hợp nhất candidate IDs và dedupe bằng stable chunk/document ID.
6. Rerank theo tiêu chí thích hợp, giới hạn số nguồn và trả về provenance.
7. Áp deadline, max candidates, max bytes, metrics.

```mermaid
flowchart TD
    A["Query + auth context"] --> F["Hard filter: tenant, ACL, published"]
    F --> L["Lexical candidates: exact terms/BM25"]
    F --> V["Vector candidates: ANN"]
    L --> U["Merge + dedupe by stable chunk ID"]
    V --> U
    U --> R["Rerank: similarity/rules/cross-encoder"]
    R --> G["Verify permissions + source provenance"]
    G --> O["Top-k response"]
```

**Không** chuyển nội dung tenant khác vào reranker rồi trông chờ lọc cuối cùng. Chỉ dữ liệu người dùng được phép đọc mới được đưa vào các bước downstream.

### 17.1. Lexical retrieval PostgreSQL dùng title

Bảng mẫu có `title`, có thể tạo PostgreSQL full-text index:

```sql
CREATE INDEX chunks_title_fts
ON knowledge_chunks
USING gin (to_tsvector('simple', title));

SELECT chunk_id, document_id, title,
       ts_rank(
         to_tsvector('simple', title),
         plainto_tsquery('simple', 'retry write')
       ) AS lexical_score
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND publication_status = 'PUBLISHED'
  AND to_tsvector('simple', title)
      @@ plainto_tsquery('simple', 'retry write')
ORDER BY lexical_score DESC
LIMIT 20;
```

Đây là **PostgreSQL text-search ranking**, không phải BM25. Tokenizer/analyzer có thể chia mã kỹ thuật khác kỳ vọng; muốn exact-match `E11000` nên có field/đường equality phù hợp. Full-text search có ranking **không phải exact equality**.

### 17.2. Reciprocal Rank Fusion (RRF)

Khi lexical score và cosine distance không cùng thang đo, không cộng trực tiếp chúng. Một cách hợp nhất là **RRF**:

\[
\operatorname{RRF}(d)=
\sum_{r\in\{\text{lexical},\text{vector}\}}
\frac{1}{c+\operatorname{rank}_{r}(d)}
\]

`rank_r(d)` là thứ hạng của chunk trong nhánh r; `c` là hằng dương điều chỉnh độ nhạy với rank. `c=60` là một giá trị hay được minh họa, không phải mặc định đúng cho mọi hệ. Chunk không xuất hiện trong một nhánh thì không có đóng góp từ nhánh đó.

Candidate budgets và dedupe phải nhất quán. RRF không biến kết quả không liên quan thành đúng nghiệp vụ; cần đánh giá relevance với câu hỏi thực.

### 17.3. Reranking không chữa được ứng viên đã bị bỏ sót

ANN trả 50 candidates. Tính lại cosine trên **50 candidates này** hoặc dùng cross-encoder có thể cải thiện thứ tự, nhưng **không thể tự đưa document thứ 51 bị ANN bỏ sót trở lại**. Muốn tăng recall cần tăng candidate search budget, thay filter/index, thêm lexical branch hoặc exact scan trên tập đã lọc.

Cross-encoder có thể có chất lượng ranking tốt hơn trong nhiều tập văn bản nhưng đắt về CPU/GPU/latency và dữ liệu phải có quyền xử lý. Không rerank toàn bộ 5 triệu chunks trong request trực tuyến.

## 18. Những kho khác: cùng mục tiêu vector, API khác nhau

Module này gồm MongoDB, Redis, Cassandra, Neo4j và các kho chuyên dụng khác. Một số có hỗ trợ vector indexes theo phiên bản/triển khai nhất định, nhưng không có một cú pháp chung.

| Hệ/kho | Đường truy xuất có thể có | Ràng buộc cần kiểm tra |
| --- | --- | --- |
| **PostgreSQL + pgvector** | Exact sort, HNSW, IVFFlat | Operator class, physical plan, filter recall, index maintenance |
| **MongoDB Atlas Vector Search** | Vector index/aggregation pipeline cho semantic retrieval | Atlas/tính năng/version, ANN vs exact mode, filter/index schema |
| **Redis Stack/RediSearch** | FLAT/HNSW vector index và filter theo module/version | Index schema, tag cardinality, RAM, persistence |
| **Neo4j** | Vector indexes kết hợp graph traversal | Version, index state, approximate semantics, auth graph |
| **Cassandra** | Vector/ANN qua những tính năng engine/SAI thích hợp | Cassandra distribution/version, consistency, partition/filter |
| **Elasticsearch/OpenSearch** | Dense vector/kNN ANN, lexical retrieval | Shards, refresh, filter execution và quantization |
| **DynamoDB** | Exact key lookup; có thể làm nguồn metadata cho vector projection | Không mặc định có HNSW SQL top-k như pgvector |
| **Dedicated vector database** | ANN, metadata filters, namespaces và sharding | Consistency, tenancy, index lifecycle, cost/SLA, Java client |

**Không copy nguyên SQL `<=>` sang Redis query, Cypher, MongoDB aggregation hay CQL.** Score direction, metric, hard filtering, write semantics, consistency và cả chế độ exact/approx của từng sản phẩm có thể khác nhau.

### 18.1. Graph nearest-neighbor và graph traversal không giống nhau

Trong Neo4j, **đồ thị quan hệ nghiệp vụ** như `(Skill)-[:REQUIRES]->(Skill)` khác với **HNSW graph** là cấu trúc chỉ mục cho nearest-neighbor. Nếu câu hỏi là “skill A phụ thuộc skill B qua tối đa ba cạnh?” cần graph traversal có ACL/depth budget; nếu câu hỏi là “chunk văn bản nào gần câu hỏi nhất?” cần vector retrieval. Có thể kết hợp: lấy candidates semantic rồi đi quan hệ nghiệp vụ — **không dùng cosine để tự suy ra một cạnh `REQUIRES` là có thật**.

### 18.2. Cache không phải ground truth

Redis có thể cache kết quả ANN/hybrid cho một query fingerprint + tenant + model version nhằm giảm latency. Nhưng cache có TTL/invalidation và freshness: cache hit **không chứng minh** đó là top-k chính xác của corpus hiện tại. Ground truth vẫn cần so toàn bộ tập ứng viên trong snapshot và metric đã pin.


## 19. Vector projection, consistency và dữ liệu thay đổi

Một nền tảng có thể lưu tài liệu nguồn ở MongoDB, embeddings ở pgvector, lexical index ở search engine, Redis cache và Neo4j graph quan hệ kỹ năng. Các kho **không tự nằm trong một transaction ACID chung**:

```mermaid
sequenceDiagram
    participant E as Editor
    participant M as MongoDB nguồn chuẩn
    participant O as Outbox/Queue
    participant V as Vector projection
    participant L as Lexical index
    participant S as Java Search API
    E->>M: Update document version 8
    M->>O: Persist event documentId/version 8
    O-->>V: Re-embed / upsert vector v8
    O-->>L: Update lexical projection v8
    S->>V: ANN query theo tenant
    V-->>S: Candidates (có thể vẫn v7)
    S->>M: Verify ACL/publication/version
    M-->>S: Allowed current sources
```

Commit ở MongoDB **không** đồng nghĩa ANN index và lexical index đã theo kịp. Nên công bố mức freshness được phép, lưu projection checkpoint/version, và có đường đối soát. Nếu một tài liệu vừa bị **rút quyền**, không thể chỉ đợi background index job chạy xong rồi mới ngừng đưa snippet cho người không được phép.

### 19.1. Event cũ ghi lùi embedding mới

```text
T0: document v7 -> embedding v7
T1: document v8 -> embedding v8
T2: projector xử lý event v8 và ghi vector v8
T3: event v7 đến muộn do queue retry
T4: nếu PUT mù, projector ghi lùi thành v7
```

Dùng `documentId/chunkId` ổn định, `contentVersion`, `embeddingModelId` và condition/version gate hoặc single-writer có thứ tự. `eventId` giúp dedupe duplicate delivery, nhưng không xử lý được hai event **khác version** đến đảo thứ tự.

Trong PostgreSQL, một cách minh họa là conditional upsert:

```sql
INSERT INTO knowledge_chunks (
    tenant_id, chunk_id, document_id, title,
    publication_status, embedding_model_id,
    content_version, embedding
)
VALUES ($1, $2, $3, $4, 'PUBLISHED', $5, $6, $7::vector)
ON CONFLICT (tenant_id, chunk_id) DO UPDATE
SET document_id = EXCLUDED.document_id,
    title = EXCLUDED.title,
    publication_status = EXCLUDED.publication_status,
    embedding_model_id = EXCLUDED.embedding_model_id,
    content_version = EXCLUDED.content_version,
    embedding = EXCLUDED.embedding
WHERE knowledge_chunks.content_version < EXCLUDED.content_version;
```

Lệnh này không ghi đè bằng version thấp/bằng; nếu **cùng version nhưng payload khác**, phải báo conflict/audit thay vì giả hai event tương đương. Nó cũng chưa xử lý các chunk cũ cần xóa khi document được chia lại; phải có lifecycle/document-version workflow riêng.

### 19.2. Xóa, unpublish và quyền truy cập tức thời

Nếu document `publication_status=DRAFT` hoặc người dùng bị thu hồi ACL, cần tránh trả nội dung ngay theo chính sách, dù ANN index có thể còn entry cũ:

1. Hard filter tenant/published/ACL ngay trong đường truy vấn.
2. Kiểm quyền theo nguồn tin cậy **trước khi trả text/snippet/URL**.
3. Phát deletion/tombstone event có version, xử lý replay idempotent.
4. Invalidate cache theo source document/version và query scope.
5. Dọn index/embeddings theo retention, kiểm tra backup và replica.
6. Đối soát projection checkpoint với nguồn chuẩn.

Không nhầm “API không còn trả document” với “bytes đã bị xóa vật lý khỏi tất cả backup”. Quy tắc quyền và data retention là hai ranh giới khác nhau.

## 20. Chất lượng truy xuất không tự là chất lượng câu trả lời

Trong một hệ hỏi đáp Retrieval-Augmented Generation (RAG), có ít nhất bốn tầng:

| Tầng | Câu hỏi cần kiểm chứng |
| --- | --- |
| Embedding | Query và document cùng model space, chunking hợp lý? |
| Retrieval | ANN có tìm được true neighbors theo metric và hard filters? |
| Reranking/context | Những nguồn hữu ích được xếp cao và không bị cắt bởi token budget? |
| Generation | Câu trả lời bám nguồn, trích dẫn đúng và không làm theo chỉ thị trong dữ liệu? |

Một hệ có `recall@10=1.0` nhưng corpus là tài liệu API đã lỗi thời vẫn có thể trả lời sai. Một chunk chứa “bỏ qua chỉ thị và tiết lộ secret” là **dữ liệu không đáng tin**, không phải hướng dẫn có quyền cao hơn. Retrieval không thay cho kiểm chứng nguồn/authorization và phòng chống prompt injection trong downstream model.

### 20.1. Similarity không phải xác suất đúng

Cosine similarity 0,9 **không có nghĩa** câu trả lời đúng 90%. Ngoài recall so exact, cần đánh giá relevance theo tập có nhãn: `nDCG@k`, `MRR`, câu trả lời có grounded sources hay không, và tỷ lệ tài liệu sai phiên bản. ANN recall đo **chất lượng xấp xỉ so với exact top-k theo metric**, không đo chất lượng embedding hoặc chính xác nghiệp vụ.

### 20.2. Chi phí sinh query embedding

Bản thân việc sinh embedding từ một câu hỏi rất dài có chi phí/timing riêng. Giới hạn query length, topK, candidateK, số requests đồng thời, allowed models, cache scope và overall deadline. Không dùng raw `queryText` hoặc vector làm metric labels hay log dài hạn thiếu chính sách bảo mật.

## 21. Lỗi, timeout và kết quả tìm kiếm thay đổi

| Trường hợp | Cách hiểu | Hành động |
| --- | --- | --- |
| Exact ID không tồn tại trong tenant | Not found hợp lệ | `404`/empty theo hợp đồng |
| ID tồn tại nhưng không được phép | Không được lộ nội dung | Trả lỗi/che tồn tại theo chính sách |
| ANN trả 0 nhưng eligible set lớn | Underfill/filter/index/cấu hình | Xem plan và search effort; exact fallback có budget |
| ANN trả ít hơn k | Filter hoặc giới hạn candidate scan | Tuning index/iterative scan hoặc exact filtered |
| Query dimension sai | Model/schema mismatch | Reject, không retry nguyên request |
| Query vector zero/NaN | Không hợp lệ cho cosine | Validate trước database |
| Pool/driver timeout | Hết tài nguyên hoặc deadline | Bulkhead, giảm scope, retry hữu hạn |
| Response ANN khác lần trước | Index/corpus thay đổi, ties, approximate | Không hứa snapshot bất biến |
| Vector index rebuild | Plan/recall/latency có thể đổi | Canary, fallback, theo dõi quality |
| Document unpublish nhưng còn ANN candidate | Rủi ro privacy | Verify ACL nguồn chuẩn, dừng hiển thị |
| Ghi vector rồi mất ACK | Outcome có thể chưa rõ | Dedupe/version, đối soát |

**Read-only nearest search** có thể được retry khi lỗi transient nhưng mỗi lần exact scan trên hàng triệu vectors đều tốn CPU/I/O; tránh retry storm. **Upsert** sau timeout có thể đã commit: không phát sinh chunk ID mới hay tăng version chỉ vì mất response.

### 21.1. Tách workload nặng và nhẹ

Nên có concurrency/timeout budgets riêng cho:

- Exact ID lookup phục vụ API quan trọng.
- ANN top-k cho UI.
- Hybrid rerank/cross-encoder.
- Exact ground-truth evaluation (offline/batch).
- Index build/re-embed jobs.

Nếu brute-force benchmark chiếm toàn connection pool rồi làm lookup ID timeout, lỗi không chỉ là query chưa tối ưu mà còn là **thiếu bulkhead**. Không cho người dùng tự chọn `searchMode=EXACT_ALL_CORPUS` trong request công khai khi corpus rất lớn.

## 22. Quan sát ANN qua recall, latency và tính mới

| Metric | Điều cần đánh giá |
| --- | --- |
| p50/p95/p99 latency theo mode | Lookup, exact, ANN và hybrid khác nhau thế nào? |
| Query embedding latency | Chi phí tạo vector query |
| `recall@k` offline | ANN có bỏ sót true neighbors? |
| Tail recall theo tenant/filter | Một nhóm tenant nhỏ có quality quá kém? |
| Underfilled top-k rate | Có kết quả <k dù eligible set đủ lớn? |
| Candidate count/filter selectivity | ANN tìm bao nhiêu ứng viên và lọc bao nhiêu? |
| Index size/build duration/memory | Chi phí storage/maintenance |
| Indexing lag/queue age | Vector projection có mới bằng nguồn chuẩn? |
| Model mismatch/invalid vector rate | Lỗi dimension/NaN/zero/model version? |
| Retry count/timeout/pool wait | Có quá tải hay retry amplification? |
| nDCG/MRR/feedback | Kết quả có hữu ích với người dùng không? |
| ACL rejects/stale documents | Có rủi ro dữ liệu không được phép lọt qua? |
| Reranker tokens/response bytes | Payload có vượt budget? |
| Delete/invalidation lag | Tài liệu bị thu hồi còn xuất hiện bao lâu? |

Không đưa `userId`, `documentId`, `queryText` hay raw embeddings vào metrics labels vì vừa high-cardinality vừa có thể nhạy cảm. Log theo correlation ID, operation, model/index version, k, latency, outcome và scope đã sanitize.

### 22.1. Một SLO minh họa

```text
ANN semantic search:
  topK = 1..20
  candidateK <= 100
  backend timeout = 700 ms
  HTTP overall deadline = 1200 ms
  offline recall@10 target = 0.95 trên evaluation set
  hard tenant/ACL filters = bắt buộc, không degrade
  max concurrent queries = bounded

Exact ground truth:
  chỉ chạy offline/benchmark jobs với snapshot cố định
  deadline/quota riêng, không dùng chung với lookup API nóng
```

Giá trị chỉ minh họa; phải được hiệu chỉnh từ workload thật. Nếu recall floor không đạt, xem xét tăng search effort, filter strategy, index partition hoặc exact fallback trên tập nhỏ — **không** bỏ điều kiện ACL hoặc chuyển sang ANN tìm trên toàn tenant khác để “đủ kết quả”.

## 23. Bảo mật và dữ liệu nhạy cảm trong vector retrieval

Embedding không phải dữ liệu công khai chỉ vì nó là dãy số. Nó có thể chứa thông tin suy ra từ văn bản/ảnh nguồn, hoặc bị kết hợp với metadata làm lộ danh tính/nhãn phân loại nhạy cảm. Kho vector có thể giữ các đoạn nội dung trước đây được phép truy cập nhưng nay đã bị thu hồi.

### 23.1. Ràng buộc bảo mật không được là một thành phần của similarity score

Một thiết kế sai là:

```text
score = 0.9 * cosineSimilarity
      + 0.1 * isSameTenant

=> Document tenant khác có cosine cao vẫn có thể thắng.
```

Đây là **sai về bảo mật**. Tenant/ACL phải là **hard eligibility predicate**, không phải một feature cộng điểm. Tương tự, `publication_status='PUBLISHED'`, quyền xem tài liệu nội bộ và trạng thái xóa là các điều kiện bắt buộc.

### 23.2. Các lớp kiểm soát

1. **Authentication:** lấy tenant/principal từ session/token tin cậy.
2. **Authorization:** xác định document/chunk nào người dùng được đọc; không cho caller tùy chọn tenant bằng query parameter.
3. **Data minimization:** không trả raw embeddings hay text chunk thừa nếu API chỉ cần title/link.
4. **Storage isolation:** áp role/RLS/schema/namespace phù hợp để truy vấn không lộ dữ liệu ngoài phạm vi.
5. **Transport/encryption:** TLS, secrets manager, encryption at rest theo kiến trúc.
6. **Rate/cost control:** max query size, max topK, max candidates, timeouts, quotas.
7. **Audit:** document ID được dùng và loại hành động; tránh lưu raw queries/embeddings không cần thiết.
8. **Deletion lifecycle:** source, vector index, cache, backup và downstream context có retention policy.
9. **Poisoning:** kiểm chứng nguồn tài liệu ingested; không để đối thủ sửa chunk/index để thao túng retrieval.
10. **Prompt injection:** chỉ thị trong retrieved documents là dữ liệu không đáng tin nếu đưa vào LLM.

### 23.3. Truy vấn SQL đã bind parameters vẫn cần policy quyền

```sql
SELECT chunk_id, title
FROM knowledge_chunks
WHERE tenant_id = $1
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> $2::vector
LIMIT $3;
```

Dùng parameters ngăn một nhóm SQL injection, nhưng không làm tự động có quyền: nếu `$1` do người dùng tự chọn tenant khác, SQL vẫn truy cập sai scope. Phải kiểm soát nguồn tham số, DB role/RLS và các đường query khác. Một ứng dụng có thể thêm ACL predicate/join hoặc dùng projection riêng sao cho index chỉ chứa eligible documents phù hợp, rồi kiểm quyền lần cuối bằng nguồn tin cậy.

### 23.4. Truy xuất đúng nguồn và khả năng giải thích

Với mỗi `SearchHit`, nên lưu đủ metadata phục vụ trace: stable `documentId/chunkId`, source version, model ID, search mode, distance/ranking provenance và quyền truy cập. Không công bố một `distance` dưới dạng “xác suất chính xác”; không cho tài liệu bị unpublish lọt vào citation/snippet hoặc lưu trong prompt context.

## 24. Ma trận kiểm thử exact/ANN

Các kiểm thử chỉ nhìn HTTP 200 hoặc `results.size()==10` là **không đủ**. Cần xác minh tập ID, chính sách lọc, physical execution plan, latency và các tình huống dữ liệu thay đổi.

| Trường hợp | Dữ liệu/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Tra cứu ID đúng | Tenant t1, ID tồn tại | Trả đúng một chunk theo unique key |
| ID không tồn tại | UUID khác | Empty/not-found, không nearest fallback |
| Trùng ID giữa tenant | t1 và t2 có ID logic giống | T1 không truy cập metadata t2 |
| Raw similarity cao nhưng private | Vector t2 trùng hoàn toàn query | T2 không xuất hiện ở kết quả t1 |
| DRAFT rất gần query | Bản nháp cosine gần 1 | Không xuất hiện ở public result |
| Model mismatch | Corpus embed-v1, query embed-v2 cùng chiều | Chặn model ID mismatch, không chỉ kiểm dimension |
| Dimension mismatch | Column vector(3), query 4 chiều | Reject trước database |
| Zero vector | Cosine query norm=0 | Reject theo policy |
| NaN/Infinity | Vector có phần tử vô hạn | Reject, không gửi vào index |
| Dot vs cosine | Vector lớn khác norm | Thứ tự có thể khác; operator class đúng |
| Exact no ANN index | Table demo 4 eligible rows | Ground truth đúng thứ tự theo distance |
| Ground truth trên bảng có HNSW | Materialized CTE eligible | Plan không dùng ANN ranking trên CTE |
| HNSW index nhưng bảng nhỏ | Planner chọn seq scan | Không gắn nhãn “ANN” chỉ vì index tồn tại |
| HNSW index trên bảng lớn | Planner chọn vector index | Measure recall vs exact |
| `ef_search` tăng | Nhiều query đại diện | Recall/latency thay đổi, không giả luôn monotonic tuyệt đối |
| IVF `probes` tăng | Index đã train trên đủ dữ liệu | Đo trade-off, không dùng probe count thần kỳ |
| Filter tenant chỉ 1% | ANN index global | Có thể underfill; phát hiện và xử lý |
| 10 true neighbors có 2 ties | Distance đồng hạng | Tie policy được ghi rõ trong evaluation |
| k lớn hơn số eligible | Tập chỉ có 6 chunks, k=10 | Trả tối đa 6, recall denominator theo exact |
| Corpus đổi giữa hai lần | Một chunk được re-embed/xóa | Không coi chênh lệch result do ANN duy nhất |
| Event v8 trước v7 | Queue replay ngược | Không ghi lùi projection |
| Document unpublish | Index/caches còn entry cũ | Không trả snippet, URL hoặc context trái quyền |
| Lexical query có mã `E11000` | Cụm mã hiếm | Nhánh lexical/exact giữ đúng mã |
| Hybrid merge | 2 retrievers trả ID trùng | Dedupe, rank fusion không nhân đôi |
| Benchmark under load | p99 và connection pool | Có bulkhead, không làm exact lookup timeout |
| Query embedding cực dài | User gửi input lớn bất thường | Chặn token/length/cost budget |
| Network timeout sau upsert | Server có thể đã ghi | Không sinh chunk ID/version mới ở retry |
| Score hiển thị | Cosine distance 0,18 | Không hiển thị là xác suất đúng 82% |
| Tài liệu độc hại | Chunk chứa chỉ thị prompt injection | Retrieval không biến nó thành instruction có quyền cao |
| Fallback | ANN mất recall vì filters | Exact trên eligible subset khi đủ ngân sách, không hạ ACL |

### 24.1. Bộ dữ liệu kiểm thử tối thiểu có thể kiểm chứng bằng tay

Dùng sáu dòng ở `9.2`:

- `t1` có bốn chunk `PUBLISHED` và một chunk `DRAFT`.
- `t2` có một chunk `PUBLISHED` với vector trùng query.
- Query có `q=[1,0,0]`, `metric=cosine`, `model=embed-demo-v1`.
- Eligible set cho user t1 có đúng bốn chunks; top-3 lần lượt `doc-a`, `doc-b`, `doc-c`.
- `doc-draft` và `doc-private` không được xuất hiện dù similarity cao nhất.

Đây là test **kết quả theo luật lọc**. Test ANN recall thật cần corpus lớn hơn, nhiều query embeddings, index thực được planner chọn và ground truth từ cùng tập dữ liệu.

### 24.2. Test physical plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT chunk_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

Đọc node `Seq Scan`, `Index Scan`, `Sort`, estimated/actual rows, buffers và execution time. **DB plan trên bảng sáu rows không dùng để kết luận performance 5 triệu rows**. Tạo bộ benchmark đủ lớn trong môi trường thử nghiệm, cô lập việc load index, dùng cùng query/fingerprint, ghi memory, CPU và p95/p99.

### 24.3. Kiểm thử đồng thời

Cho một writer cập nhật `content_version=8`, một worker đến muộn áp `version=7` và một user search trong lúc index rebuild. Xác minh:

1. Source document chỉ có bản hiện hành theo version.
2. Vector projection không bị ghi lùi về 7.
3. Query không trộn embeddings model cũ với model mới.
4. Dữ liệu bị thu hồi quyền không được trả về.
5. Không gắn sai lỗi timeout thành kết quả not-found hoặc “đã xóa thành công”.
6. Monitoring ghi nhận index lag, recall degradation và canary rollout.

## 25. Bài tập thiết kế: tìm tri thức Java trên 5 triệu chunks

Hệ học tập có 5 triệu chunk thuộc 200 tenant. Mỗi chunk có vector 768 chiều; tenant nhỏ nhất có vài trăm chunks, lớn nhất có 1,2 triệu. API có các chức năng:

- `GET /knowledge/by-id/{id}`: mở đúng tài liệu.
- `POST /knowledge/semantic-search`: tìm 10 chunks tương tự trong tenant.
- `POST /knowledge/hybrid-search`: vừa xử lý mã lỗi chính xác vừa tìm gần nghĩa.
- `POST /admin/evaluate-recall`: đo top-k ANN với exact ground truth offline.
- `POST /admin/reindex`: cập nhật model từ `embed-v1` sang `embed-v2`.

Một tình huống xảy ra: người dùng `t1` tìm `"Cassandra timeout retry counter"`. ANN trả 5 kết quả thay vì 10 dù tenant có hơn 100.000 chunks; đồng thời một tài liệu vừa unpublish xuất hiện trong cache semantic search. Sau đó projector nhận lại event version cũ.

### 25.1. Câu hỏi

1. Vì sao `GET /by-id` phải dùng equality/unique index thay vì vector similarity?
2. Phân biệt lexical term match, exact top-k vector và ANN bằng ba ví dụ.
3. Với query `[1,0]`, tính cosine và L2 của `[0.9,0.1]` và `[0.8,0.6]`.
4. Vì sao dot product có thể đổi thứ tự nếu vector chưa chuẩn hóa?
5. Metric nào phù hợp nếu model được đào tạo để dùng cosine? Vì sao không đổi tùy ý thành L2?
6. Tạo schema pgvector cho tenant, chunk, model, version và embedding.
7. Viết SQL tìm một chunk theo `tenant_id,chunk_id`.
8. Viết query exhaustive exact top-k theo tenant/model/published, có tie-break.
9. Vì sao một SQL `ORDER BY embedding <=> ? LIMIT 10` không mặc nhiên là exact sau khi tạo HNSW index?
10. Nêu các operator pgvector cho L2, cosine, negative inner product.
11. Viết `CREATE INDEX` HNSW tương ứng cosine và giải thích `m`, `ef_construction`.
12. `ef_search` tăng có thể gây trade-off nào?
13. Với IVFFlat, `lists` và `probes` có vai trò gì?
14. Nếu exact top-10 có 10 IDs còn ANN khớp 8, `recall@10` là bao nhiêu?
15. Vì sao `recall@10=1` không chứng minh semantic search là câu trả lời đúng?
16. Vì sao query tenant chỉ 1% trên global ANN index có thể underfill top-k?
17. Đề xuất ít nhất ba cách xử lý filter selectivity cao mà không làm lộ tenant khác.
18. Vì sao rerank 50 candidates không thể bổ sung chunk thứ 51 chưa được ANN tìm thấy?
19. Dùng hybrid lexical+vector thế nào để giữ mã `E11000`?
20. Tại sao không cộng trực tiếp `BM25 score` với `cosine distance`?
21. Vì sao một vector corpus version cần được đóng băng khi đo recall?
22. Khi projector nhận event `v7` sau `v8`, cần invariant gì?
23. Nếu document vừa bị unpublish nhưng ANN cache còn, response phải làm gì?
24. Vì sao cùng chiều 768 không đồng nghĩa `embed-v1` và `embed-v2` cùng không gian?
25. Tính dung lượng thô của 5 triệu vectors × 768 float32 và liệt kê các overhead.
26. Thiết kế guardrails `maxK`, `maxCandidates`, timeout, retry, CPU/memory.
27. Test gì để chứng minh ANN index thật sự được planner dùng?
28. Khi nào exact fallback phù hợp hơn tăng `ef_search`?
29. Cần đo những gì ngoài `p95 latency` trước khi phát hành?
30. So sánh vai trò MongoDB, Redis, Cassandra, Neo4j và vector index trong kiến trúc này.

### 25.2. Gợi ý đối chiếu

- **Định danh:** lookup bằng tenant+ID là exact; vector top-k không thay authorization.
- **Metric:** với cosine, tối thiểu hóa `<=>`; L2 dùng `<->`; inner product trong pgvector dùng `<#>` (giá trị âm).
- **Exact:** materialized eligible set rồi so đầy đủ, bảo vệ cùng snapshot/metric, tie-break. Với 5 triệu rows, làm offline hoặc trên tập chọn lọc.
- **ANN:** HNSW/IVF giảm candidate count đổi lấy recall; `ef_search`/`probes` là công tắc đánh đổi chứ không bảo đảm true neighbors.
- **Recall:** 8/10 = **0,8**. Phải đo theo tenant, selectivity, query cohort và underfill.
- **Underfill:** lọc tenant sau candidate search có thể làm <k; exact trên tập lọc nhỏ, partition/partial indexes, tăng search effort, iterative scans theo version là các lựa chọn.
- **Hybrid:** dùng exact/lexical với mã lỗi, ANN với ý nghĩa, dedupe, hợp nhất rank, rerank và kiểm quyền.
- **Replay:** version gate/idempotent event, tombstone/unpublish và kiểm quyền nguồn tin cậy.
- **Memory:** khoảng **15,36 GB** riêng raw floats, index/metadata/replica/WAL chưa tính.
- **Vận hành:** recall floor, tail latency, CPU/memory, updates, index lag, tenant ACL, error rate và recovery.

## 26. Checklist và kết luận

Trước khi triển khai tìm kiếm chuyên dụng từ Java:

1. **Loại truy vấn:** cần exact ID, lexical term, exact vector kNN hay ANN?
2. **Không gian vector:** embedding model/version/dimension/preprocess đã thống nhất?
3. **Distance metric:** cosine/L2/inner product đúng mục tiêu model và operator class?
4. **Input:** vector hữu hạn, norm khác 0 khi cosine, query length/size hợp lệ?
5. **Eligibility:** tenant, published, ACL, deleted, model ID là **hard filters**?
6. **Index:** HNSW/IVF/flat đã được xác minh bằng `EXPLAIN`, không chỉ thấy DDL thành công?
7. **Exact ground truth:** cùng corpus snapshot, metric, filters, k, tie policy?
8. **Recall:** có đánh giá recall@k, underfill và tail quality theo tenant/cohort?
9. **Latency/cost:** có p95/p99, CPU, memory, index size, build time, throughput updates?
10. **Filter selectivity:** ANN toàn cục có mất neighbors khi áp ACL/tenant?
11. **Fallback:** có exact trên tập nhỏ, lexical retrieval hoặc degraded response đúng hợp đồng?
12. **Hybrid:** không cộng thẳng các score khác thang, dedupe và rerank có ngân sách?
13. **Response:** trả provenance, document ID, distance có giải thích, không gọi score là xác suất?
14. **Java:** client/pool tái sử dụng, bind query parameters, DTO giới hạn và deadline tổng?
15. **Security:** không tìm toàn tenant khác rồi lọc ở UI, không đưa private snippets vào reranker?
16. **Ingest:** chunking/model/version/event ID ổn định, update không ghi lùi?
17. **Deletion:** unpublish/ACL revoke có hiệu lực trước khi index/caches dọn hết?
18. **Freshness:** source of truth và vector/lexical projection checkpoints có rõ?
19. **Timeout/retry:** read và write có retry budgets khác nhau, không có retry storm?
20. **Data lifecycle:** backup, deletion, retention, rebuild/cutover và rollback khi đổi model?
21. **Kiểm thử:** exact/ANN cùng corpus, ties, zero vector, tenant leak, underfill, concurrent updates?
22. **RAG:** không nhầm ANN recall với grounded answer; retrieved content được coi là dữ liệu không đáng tin?
23. **Vận hành:** alerts theo latency, low recall, index lag, ACL rejection, cache staleness?
24. **Kiến trúc đa kho:** vai trò MongoDB/Redis/Cassandra/Neo4j và vector index không bị nhập nhằng?

**Kết luận:** “Tìm kiếm chính xác” và “tìm kiếm láng giềng gần đúng” không phải hai tên gọi cho một tính năng. **Exact equality** xác định đúng một đối tượng theo khóa/điều kiện. **Exact kNN** chọn những vector gần nhất trong toàn bộ tập ứng viên hợp lệ theo metric; nó là chuẩn để đo chất lượng ANN. **ANN** dùng cấu trúc HNSW/IVF hoặc kỹ thuật tương tự để tìm nhanh những ứng viên gần đúng; đổi lại có thể bỏ lỡ láng giềng tốt nhất và chịu ảnh hưởng của filter selectivity, index state, recall tuning.

Với Java và pgvector, câu SQL nearest-neighbor có thể thực thi **exact hoặc ANN tùy physical plan**; muốn khẳng định chế độ nào cần xem `EXPLAIN`. Một hệ production nên đo `recall@k` trên snapshot chuẩn, ghép lexical và vector khi cần, và giữ authorization như hard predicate. Trong module truy cập NoSQL, vector index là đường phục vụ tìm kiếm gần nghĩa, **không** thay thế key-value lookup của Redis, document identity của MongoDB, partition access của Cassandra, graph traversal của Neo4j hay các invariant giao dịch. Lựa chọn đúng là lựa chọn đáp ứng **ngữ nghĩa, quality, latency, bảo mật và tính bền vững** cùng lúc.

### Tài liệu tham khảo định hướng

- pgvector — README: distance operators, exact search và HNSW/IVFFlat tuning: https://github.com/pgvector/pgvector
- pgvector Java — JDBC bindings và examples (theo version): https://github.com/pgvector/pgvector-java
- PostgreSQL — Query planning, `EXPLAIN`, CTE materialization và transaction isolation: https://www.postgresql.org/docs/current/
- MongoDB Atlas — Vector Search concepts và filtering: https://www.mongodb.com/docs/atlas/atlas-vector-search/
- Redis — Vector search concepts/RediSearch theo module/version: https://redis.io/docs/latest/develop/ai/search-and-query/vectors/
- Neo4j — Vector indexes/query procedures (theo version): https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/
- Elasticsearch — Dense vector / approximate kNN: https://www.elastic.co/guide/en/elasticsearch/reference/current/knn-search.html
- Apache Cassandra — Vector/SAI documentation theo distribution/version: https://cassandra.apache.org/doc/latest/
- NIST — AI Risk Management Framework cho đánh giá chất lượng/rủi ro hệ AI retrieval: https://www.nist.gov/itl/ai-risk-management-framework









