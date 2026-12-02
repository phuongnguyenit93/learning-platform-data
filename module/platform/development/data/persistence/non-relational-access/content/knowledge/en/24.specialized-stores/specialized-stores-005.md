# Chọn phép đo tương đồng và lọc siêu dữ liệu theo khả năng hệ thống

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; thực hành thiết kế đọc/ghi, chọn driver, đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Kho chuyên dụng. Bài này tập trung vào **vector similarity search** trong các kho chuyên dụng và hệ tìm kiếm có khả năng lưu vector: **chọn đúng phép đo tương đồng**, **lọc theo metadata được hỗ trợ** và **kiểm chứng tốc độ, độ đúng, phân quyền** khi triển khai dịch vụ Java.

Một ứng dụng gợi ý tài liệu lưu embedding của mỗi bài viết để tìm nội dung gần nghĩa với câu hỏi người dùng. Nhưng chỉ tìm những bài thuộc `tenant-a`, đang `published=true` và có `language=vi`. Nếu chọn **dot product** cho những vector chưa chuẩn hóa, tài liệu có độ lớn vector cao có thể đứng đầu dù hướng ngữ nghĩa không gần nhất. Nếu engine tìm 10 lân cận trước rồi Java mới lọc tenant, kết quả có thể chỉ còn một tài liệu hoặc không có tài liệu nào, mặc dù hàng nghìn tài liệu hợp lệ có mức tương đồng tốt. Nếu bộ lọc quyền truy cập chỉ tồn tại trong UI, tài liệu thuộc tenant khác có nguy cơ bị lộ.

**Thông điệp chính:** Một truy vấn vector production không chỉ là `embedding + topK`. Nó là hợp đồng gồm **mô hình embedding, kích thước/chuẩn hóa vector, hàm khoảng cách, cách engine diễn giải score, metadata filter, chiến lược ANN, giới hạn tài nguyên và ranh giới authorization**. Khả năng biểu diễn và tối ưu bộ lọc thay đổi theo từng engine, chỉ mục, phiên bản và dữ liệu thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vector embedding, **cosine similarity**, **inner/dot product**, **Euclidean/L2 distance** và chiều sắp xếp score/distance.
2. Tính một ví dụ số để thấy cùng các vector nhưng phép đo khác nhau có thể tạo thứ hạng khác nhau.
3. Giải thích điều kiện **L2-normalization**, vector 0, dimension mismatch, finite values và tại sao không trộn embedding từ các model/version khác nhau.
4. Phân biệt **exact nearest neighbor** với **approximate nearest neighbor (ANN)**; đọc khái niệm recall@K, latency, candidates/ef và memory.
5. Hiểu metadata filtering: equality, range, Boolean, array/membership, AND/OR/NOT, khả năng prefilter/inline filter và postfilter, cùng hệ quả khi filter chọn lọc mạnh.
6. Chọn hệ lưu trữ và index theo **filter được hỗ trợ thật**, không chỉ theo việc có API tìm vector.
7. Thiết kế filter cho tenant, published status, locale, ACL, thời gian hiệu lực và soft delete, bao gồm kiểm tra quyền nguồn khi dữ liệu stale.
8. Viết Java tham chiếu cho exact topK sau filter, dùng làm oracle để kiểm thử ANN.
9. Gọi một vector-search API từ Java với query vector, filter, limit và kiểm soát kết quả/timeout.
10. Thiết kế test recall@K, filter selectivity, data drift, versioning, concurrent update và phân loại lỗi; đánh giá hybrid lexical–vector khi phù hợp.

## 2. Bài toán và đường truy cập: vector + metadata

Một hệ thống hỏi đáp trên tài liệu nội bộ:

```mermaid
flowchart LR
    U["User question"] --> A["Java API\nAuthN/AuthZ"]
    A --> E["Embedding model\nversion=v3"]
    E --> Q["Query vector\ndimension=d"]
    A --> F["Trusted filter\ntenant / role / state"]
    Q --> V["Vector index\nANN topK"]
    F --> V
    V --> C["Candidate IDs + scores"]
    C --> R["Source/ACL check\n+ rerank"]
    R --> X["Allowed results\n+ citations"]
```

Document indexed:

```json
{
  "id": "tenant-a|doc-104|chunk-2",
  "vector": [0.15, -0.32, 0.41, 0.08],
  "metadata": {
    "tenantId": "tenant-a",
    "documentId": "doc-104",
    "chunkId": "chunk-2",
    "language": "vi",
    "published": true,
    "category": "security",
    "modelVersion": "embed-v3",
    "sourceVersion": 12
  }
}
```

Đây là **JSON logic minh họa**, không phải payload chung cho tất cả các vector DB. Hệ lưu trữ có thể gọi metadata là `payload`, `attributes`, document fields hoặc properties; mỗi hệ có cú pháp index/filter khác nhau.

Mục tiêu API không phải “10 vector gần nhất của toàn hệ”, mà là:

> Lấy tối đa 10 đoạn tài liệu có embedding gần câu hỏi **trong tập tài liệu mà người gọi được phép xem, đã công bố, đúng ngôn ngữ và phiên bản embedding**.

Điều kiện này phải được chuyển thành **query contract** trước khi tối ưu chỉ mục hoặc đổi nhà cung cấp.

## 3. Vector embedding là gì?

Một embedding là dãy số thực mô tả một đối tượng trong không gian nhiều chiều:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d)\in \mathbb{R}^d.
\]

Đối tượng có thể là câu văn, ảnh, đoạn mã, sản phẩm, người dùng hoặc chuỗi sự kiện. Model embedding cố gắng đặt các đối tượng liên quan gần nhau **theo hình học mà model đã học**, chứ không đảm bảo mọi khái niệm “liên quan nghiệp vụ” đều được mô tả chính xác.

### 3.1. Kích thước và model là phần của schema

Một index vector thường yêu cầu **dimension cố định**. Nếu index được cấu hình `d=768`, một vector 384 hoặc 1.536 chiều không thể tự đưa vào mà không thay đổi schema hay biến đổi có căn cứ.

Metadata nên ghi lại:

```text
embeddingModelId   = "text-embed-v3"
embeddingDimension = 768
normalization      = "l2-unit"
distanceMetric     = "cosine"
schemaVersion      = 2
```

Các giá trị chỉ là ví dụ. Chúng giúp tránh lấy vector của model A truy vấn trên corpus được sinh bằng model B. Hai model cùng dimension **không có nghĩa tọa độ cùng ngữ nghĩa**; có thể cần index mới, backfill và cutover có kiểm chứng.

### 3.2. Kiểu và chất lượng dữ liệu đầu vào

Kiểm tra ít nhất:

- Vector có đủ `d` chiều, không rỗng.
- Không có `NaN`, `+Infinity`, `-Infinity` hoặc các giá trị không thể serialize an toàn.
- Không dùng vector 0 trong tính cosine (norm bằng 0).
- Quy tắc chuẩn hóa nhất quán cho cả document và query.
- Độ chính xác/quantization của vector store phù hợp model.
- Document ID và version ổn định cho retry/reindex.

Hãy xử lý lỗi vector ngay tại ingestion/query boundary; một index chứa embedding sai model có thể trả ranking sai nhưng **không tạo exception**, khó phát hiện hơn lỗi dimension.

## 4. Cosine similarity: so sánh hướng

Với hai vector khác 0:

\[
\operatorname{cos}(\mathbf{x},\mathbf{q})=
\frac{\mathbf{x}\cdot\mathbf{q}}
{\|\mathbf{x}\|_2\,\|\mathbf{q}\|_2}.
\]

Ở đây:

\[
\mathbf{x}\cdot\mathbf{q}=\sum_{i=1}^{d}x_i q_i,
\quad
\|\mathbf{x}\|_2=\sqrt{\sum_{i=1}^{d}x_i^2}.
\]

Trong không gian số thực, cosine similarity nằm trong khoảng `[-1,1]` (lỗi làm tròn có thể gây sai số nhỏ). Giá trị lớn hơn nghĩa là hướng gần nhau hơn. Hai vector dương cùng hướng, dù độ lớn khác nhau, có cosine bằng 1.

**Ví dụ:**

```text
query = [1, 0]
A     = [2, 0]
B     = [0.9, 0.1]
C     = [1, 1]

cos(query, A) = 1.0000
cos(query, B) ≈ 0.9939
cos(query, C) ≈ 0.7071

Thứ hạng cosine: A > B > C
```

Cosine thường phù hợp khi **hướng tương đối** quan trọng và độ lớn không được định nghĩa như tín hiệu nghiệp vụ. Nhưng một số embedding models được thiết kế/đánh giá cho **dot product hoặc cách đo khác**; không mặc định cosine luôn tốt nhất.

### 4.1. Cosine similarity khác cosine distance

Một số hệ lưu:

\[
d_{\text{cosine}}=1-\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

Lúc đó **distance nhỏ hơn là tốt hơn**. Engine khác có thể trả `score` đã chuyển đổi hoặc không nằm đúng trong `[-1,1]`. Không so trực tiếp threshold `0.8` của engine này với engine khác mà chưa biết score semantics.

### 4.2. Vector 0 và độ lớn cực nhỏ

Nếu `||x||=0`, cosine không xác định. Nếu norm gần 0, tính toán có thể mất ổn định. Phải reject hoặc có policy riêng; **không** thay bằng similarity 0 rồi coi như dữ liệu hợp lệ nếu model không định nghĩa như thế.

## 5. Dot product: hướng và độ lớn cùng tác động

Inner product:

\[
\operatorname{dot}(\mathbf{x},\mathbf{q})
=\sum_{i=1}^{d}x_i q_i.
\]

Điểm lớn hơn thường được hiểu là gần hơn nếu ứng dụng chọn phép đo **maximum inner product search (MIPS)**, nhưng dot product không bị chặn trong `[-1,1]` khi vector chưa chuẩn hóa.

Trong ví dụ ở mục 4:

```text
dot(query, A) = 2.0
dot(query, B) = 0.9
dot(query, C) = 1.0

Thứ hạng dot product: A > C > B
```

Cosine xếp B trên C, trong khi dot product xếp C trên B. Đây **không phải bug**: hai phép đo đang tối ưu hai mục tiêu hình học khác nhau.

### 5.1. Khi nên cân nhắc dot product?

- Model embedding được train/khuyến nghị rõ để dùng inner product.
- Norm vector chứa thông tin hữu ích đã được kiểm chứng bằng relevance evaluation.
- Hệ ANN hỗ trợ metric/score convention phù hợp.
- Bạn muốn tránh chi phí chia norm ở query time nếu mọi vectors đã chuẩn hóa từ ingestion.

**Không chọn dot chỉ vì tốc độ của một benchmark đơn lẻ** mà chưa xét sự khác biệt trong ranking.

## 6. Euclidean/L2 distance: khoảng cách tuyệt đối

Khoảng cách Euclidean:

\[
d_{L2}(\mathbf{x},\mathbf{q})=
\sqrt{\sum_{i=1}^{d}(x_i-q_i)^2}.
\]

L2 **nhỏ hơn là tốt hơn**. Một số index/engine dùng **squared L2** để tối ưu:

\[
d^2_{L2}=\sum_{i=1}^{d}(x_i-q_i)^2.
\]

Vì căn bậc hai tăng đơn điệu trên số không âm, L2 và squared L2 cho cùng thứ hạng; nhưng **giá trị threshold không giống nhau**.

Trong ví dụ:

```text
L2(query, A) = 1.0000
L2(query, B) ≈ 0.1414
L2(query, C) = 1.0000

Thứ hạng L2: B tốt nhất; A và C bằng nhau
```

L2 phù hợp nếu **độ lớn và vị trí tuyệt đối** trong embedding space có ý nghĩa. Nếu model sinh vector với norm biến thiên nhưng norm không mang tín hiệu hữu ích, L2 có thể cho ranking không mong muốn.

### 6.1. Một bảng so sánh cùng dữ liệu

| Vector | Cosine (cao tốt) | Dot (cao tốt) | L2 (thấp tốt) |
| --- | ---: | ---: | ---: |
| A = [2,0] | 1.0000 | 2.0 | 1.0000 |
| B = [0.9,0.1] | 0.9939 | 0.9 | 0.1414 |
| C = [1,1] | 0.7071 | 1.0 | 1.0000 |

**Bài học:** Không được lưu `score` mà không kèm metadata mô tả **metric, hướng tốt/xấu, phép biến đổi và phiên bản model**.

## 7. Chuẩn hóa L2: khi các phép đo liên hệ với nhau

L2-normalization:

\[
\hat{\mathbf{x}}=
\frac{\mathbf{x}}{\|\mathbf{x}\|_2}.
\]

Với hai vector đơn vị:

\[
\hat{\mathbf{x}}\cdot\hat{\mathbf{q}}
=\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

Và:

\[
\|\hat{\mathbf{x}}-\hat{\mathbf{q}}\|_2^2
=2-2\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

Do vậy, trên tập **cả query và documents đều được chuẩn hóa thành norm 1**, **tối đa hóa dot product**, **tối đa hóa cosine similarity** và **tối thiểu hóa squared L2** cho **cùng thứ hạng toán học** (bỏ qua tie-breaks, quantization và gần đúng ANN).

Nhưng:

- Nếu chỉ chuẩn hóa query mà không chuẩn hóa documents, **không** có đồng nhất này.
- Một số vector stores thực hiện normalization nội bộ cho metric cosine; phải kiểm tra index behavior và score trả về.
- Quantization/ANN có thể tạo sai khác nhỏ hoặc thay thứ hạng ở điểm gần nhau.
- Không trộn vector đã normalized với vector raw nếu schema/engine không quy định rõ.
- Nếu norm chứa tín hiệu cần giữ, chuẩn hóa có thể làm mất thông tin đó.

### 7.1. Chọn từ hướng dẫn model trước, thử nghiệm thực tế sau

Một quy trình đúng:

1. Đọc contract của **embedding model**: được train với metric nào và có normalize sẵn không?
2. Kiểm tra vector store hỗ trợ metric đó ở **index creation time** hay per query.
3. Kiểm tra score convention của API và các phép chuyển đổi.
4. Xây bộ câu hỏi–tài liệu được đánh nhãn relevance theo domain.
5. Chạy **exact baseline** cùng embeddings và filters.
6. Đo chất lượng ranking rồi mới chọn ANN index/cấu hình.
7. Khóa version model/metric/normalization trong cấu hình có thể tái tạo.

Không chỉnh cosine thành dot trong production mà không revalidate index, score thresholds, recall và downstream ranking.

## 8. Từ exact KNN đến ANN: đổi độ chính xác lấy tốc độ

**Exact nearest neighbor** tính score cho toàn bộ candidates hợp lệ, rồi sort lấy `topK`. Với `N` documents có `d` chiều, cách trực tiếp cần khoảng `O(Nd)` phép tính score cho một query (chưa tính sort/optimizations). Khi N lớn, chi phí này có thể không phù hợp latency SLO.

**Approximate nearest neighbor (ANN)** dùng index để tìm các vectors **có khả năng** gần query mà không phải duyệt toàn bộ corpus:

- **HNSW/graph-based ANN:** duyệt đồ thị lân cận; có tham số search width/ef và đánh đổi recall, latency, memory.
- **IVF/cluster-based:** phân vùng vectors, tìm những clusters gần query rồi xét candidates; điều chỉnh probes.
- **Quantization/PQ/disk ANN:** nén/giảm IO và đánh đổi sai số, phụ thuộc hệ.
- **Flat/exact index:** phù hợp corpus nhỏ hoặc baseline chất lượng; có thể tối ưu bằng SIMD/hardware.

Tên/tham số cụ thể khác nhau theo MongoDB Atlas Vector Search, Redis Vector Similarity, Elasticsearch/OpenSearch kNN, Qdrant, Milvus, Weaviate, Pinecone, pgvector và phiên bản engine. Không gọi `efSearch` trên engine chỉ hỗ trợ `numCandidates` rồi cho rằng hai tham số tương đương.

### 8.1. Recall@K đo ANN làm mất bao nhiêu kết quả gần nhất

Với tập kết quả exact `E_K` và ANN `A_K` sau **cùng filter**:

\[
\operatorname{Recall@K}
=\frac{|A_K\cap E_K|}{K}
\]

khi có ít nhất K candidates hợp lệ; nếu không, định nghĩa denominator theo `min(K, số item hợp lệ)` và ghi rõ. Recall@K chỉ đo ANN khớp exact ranking, **không** tự đo kết quả có hữu ích với người dùng hay không.

### 8.2. Metric “đúng” chưa đủ nếu ANN lấy sai candidates

Một phép đo cosine có thể phù hợp nhưng index ANN với candidate budget quá thấp vẫn bỏ qua nearest neighbors thật. Khi thêm metadata filter cực chọn lọc, recall có thể giảm mạnh nếu engine không kết hợp filter và traversal hiệu quả.

**Hai tầng đánh giá khác nhau:**

1. **Ranking quality/metric:** cùng tập candidates đầy đủ, ranking có phù hợp domain?
2. **Retrieval quality/ANN:** với cùng metric/filter, ANN có tìm được candidates gần nhất mà exact baseline sẽ tìm không?

Tách hai câu hỏi để không “sửa” lỗi ANN bằng cách đổi embedding model hoặc ngược lại.

## 9. Metadata là phần của search contract, không chỉ dữ liệu hiển thị

Metadata thường chứa:

```text
tenantId         = "tenant-a"
published        = true
language         = "vi"
category         = "security"
documentId       = "doc-104"
ownerId          = "user-33"
visibility       = "team"
allowedGroupIds  = ["team-7", "team-9"]
validFrom        = 2026-11-01T00:00:00Z
validUntil       = null
sourceVersion    = 12
embeddingModelId = "embed-v3"
```

Bộ lọc ví dụ:

> `tenantId == tenant-a AND published == true AND language == vi AND (visibility == public OR allowedGroupIds CONTAINS team-7)`.

Mỗi field cần xác định **kiểu, tính bắt buộc, cardinality, indexability, semantics khi null/missing và tính nhất quán với source of truth**. Metadata không phải chỉ là JSON có thể filter mọi thứ miễn phí.

### 9.1. Các phép lọc phổ biến

| Phép lọc | Ví dụ | Câu hỏi kỹ thuật |
| --- | --- | --- |
| Equality | `tenantId = "tenant-a"` | Field có index/filter support? |
| Boolean | `published = true` | Missing/null được coi là false hay unknown? |
| Set membership | `category IN ["sec","infra"]` | Phép IN/membership được engine hỗ trợ ở đâu? |
| Array contains | `allowedGroupIds contains "team-7"` | Mảng là multivalue hay string JSON? |
| Numeric range | `priceMinor >= 1000` | Kiểu numeric, unit, range index? |
| Time range | `validFrom <= now` | Timezone, time precision, server/client clock? |
| AND/OR/NOT | `tenant AND (public OR team)` | Có hỗ trợ Boolean nesting và NOT chính xác? |
| Exists/null | `expiresAt exists` | Missing khác null như thế nào? |
| Geo | `within radius 5 km` | Engine có geo-index kết hợp vector search không? |
| Full text | keyword trên title/content | Có hybrid lexical–vector trong cùng query? |

**Chú ý:** Khả năng **lưu metadata** không đồng nghĩa khả năng **lọc metadata hiệu quả trong ANN**. Một provider có thể lưu JSON phức tạp nhưng chỉ filter được scalar fields đã được index.

### 9.2. Thiết kế schema theo truy vấn

Nếu service luôn lọc `tenantId` và `published`, chúng không phải metadata “phụ”; đó là thành phần bắt buộc của retrieval. Nên index/filter-config các field này theo engine và monitor selectivity. Nếu không có khả năng lọc an toàn theo tenant, phải xem lại thiết kế **collection/index per tenant** hoặc chọn engine khác phù hợp.

## 10. Prefilter, inline filter và postfilter

Ba khái niệm cần phân biệt:

- **Logical prefilter:** Xác định tập documents hợp lệ theo metadata, rồi chọn topK trên tập đó.
- **Integrated/inline filtering:** Engine lồng bộ lọc vào quá trình ANN candidate generation; về mặt kết quả hướng tới topK hợp lệ, nhưng physical plan không nhất thiết lọc mọi document trước.
- **Postfilter:** ANN lấy top candidates từ toàn bộ/tập rộng, sau đó loại những candidates không thỏa điều kiện.

### 10.1. Vì sao postfilter có thể trả thiếu kết quả?

Giả sử `K=10` và chỉ 1% corpus thuộc `tenant-a`:

```text
ANN tìm 10 tài liệu gần nhất toàn index
  9 tài liệu tenant-b
  1 tài liệu tenant-a

Java lọc tenant-a:
  => chỉ còn 1 kết quả

Nhưng corpus tenant-a thực tế có >10 tài liệu gần query.
```

Nếu dùng prefilter/integrated filter đúng, engine có thể tìm tối đa 10 vectors phù hợp trong tập tenant-a (trong giới hạn ANN recall/availability). Dùng postfilter với `K=10` **không tương đương** “top 10 trong tenant-a”.

### 10.2. Oversampling không phải bảo đảm đầy đủ

Một workaround là lấy `K'=1000` rồi lọc còn 10. Điều này:

- Tăng network, CPU, memory và latency.
- Có thể vẫn không đủ khi filter cực chọn lọc.
- Không đảm bảo đúng topK sau filter nếu ANN đã bỏ sót candidates.
- Có thể đưa IDs/metadata nhạy cảm vào logs hoặc bộ nhớ Java trước khi lọc.
- Không thay thế authorization ở ranh giới đáng tin.

Oversampling có thể là chiến thuật **đã đo và kiểm soát** khi engine thiếu prefilter, nhưng không nên là mặc định cho multi-tenant search yêu cầu cách ly nghiêm ngặt.

### 10.3. Logic filter và physical execution có thể khác nhau

Một API hỗ trợ `filter` trong vector query không chứng minh engine thực hiện “scan filter toàn bộ rồi exact search”. Engine có thể dùng bitmap, inverted metadata index, graph traversal có skip, partition isolation hoặc hybrid heuristics. Cần xem **khả năng được tài liệu hóa, index configuration, explain/profiling và kết quả thực nghiệm**.

## 11. Filter selectivity, topK và số ứng viên hợp lệ

**Selectivity** có thể hiểu là tỷ lệ documents thỏa filter trên tập đang xét:

\[
s=\frac{N_{\text{eligible}}}{N_{\text{total}}}.
\]

Ví dụ 1.000.000 vectors, chỉ 2.000 thuộc `tenant-a`:

\[
s=\frac{2{,}000}{1{,}000{,}000}=0.002=0.2\%.
\]

Nếu mỗi request thường lọc một tenant nhỏ, ANN toàn index với postfilter rất dễ trả thiếu. Một cấu trúc index được thiết kế cho **filtered ANN** hoặc phân tách dữ liệu theo tenant có thể phù hợp hơn.

### 11.1. Các trường hợp khi filter cực chọn lọc

- **Kết quả 0:** Tập hợp hợp lệ thực sự rỗng; khác với ANN không tìm đủ.
- **Kết quả ít hơn K:** Có thể hợp lệ nếu chỉ có N dưới K; cũng có thể là hạn chế recall/candidate budget.
- **Filter có giá trị vắng mặt:** Ví dụ `published` missing; có thể bị loại, không mặc nhiên là false.
- **K rất lớn:** ANN với filter rộng có thể trả nhiều dữ liệu, tăng memory/latency.
- **Tập hợp hợp lệ nhỏ:** Exact vector scan **trên tập đã prefilter** đôi khi rẻ và chính xác hơn ANN.
- **Tập hợp hợp lệ lớn:** ANN có thể có lợi nhưng phải đo recall và p99.

### 11.2. Cần biết `K` ở tầng nào

`K` có thể là:

- Số candidates ANN engine xem xét.
- Số hits tối đa engine trả.
- Số candidates đưa vào reranker.
- Số kết quả cuối hiển thị cho người dùng.

Các con số này không nhất thiết bằng nhau. Một pipeline có thể `ANN fetch=100 → ACL/source validation=85 → rerank=20 → UI limit=10`. Thiết kế budget rõ để không nhầm “10 kết quả hiển thị” với “chỉ 10 candidates được chấm”.

## 12. Chọn store theo năng lực lọc thực sự

Một bảng khảo sát khi lựa chọn công cụ:

| Nhu cầu | Cần kiểm tra ở engine | Bằng chứng phù hợp |
| --- | --- | --- |
| Cosine/dot/L2 | Metric được chọn ở index hay query? Normalize thế nào? | Tài liệu + test ranking vector nhỏ |
| ANN index | HNSW/IVF/flat, candidate knobs, quantization | Benchmark recall@K và p99 |
| Metadata filter | Equality/range/boolean/arrays/OR/NOT/exists | Test filter đúng với dữ liệu thật |
| Filtered ANN | Filter được tích hợp vào candidate selection hay postfilter? | Bench độ chọn lọc 0.1%, 1%, 50% |
| Multi-tenancy | Collection/namespace/partition/filter hỗ trợ cách ly nào? | Cross-tenant leakage tests và quyền DB |
| Updates/deletes | Khi nào vector/metadata mới được search thấy? | Visibility/consistency tests |
| Hybrid search | BM25 + dense, fusion/rerank được hỗ trợ? | Relevance judgments, đo latency |
| Data type | Numeric/date/geo/list/missing semantics | Schema contract + test negative cases |
| Consistency | NRT/eventual, read-after-write, replicas | Read freshness under load/failover |
| Java access | SDK, REST/gRPC, filters có type-safe? | Integration test, timeout/retry tracing |
| Lifecycle | Snapshot, migration, rebuild index, backup | Recovery drill và operational plan |
| Chi phí | RAM/vector, index size, storage, query/update pricing | Benchmark representative workload |

### 12.1. Những nhóm hệ thống thường gặp

- **Vector DB chuyên dụng:** Qdrant, Milvus, Weaviate, Pinecone và những hệ tương tự, tập trung ANN + metadata/payload filter; phạm vi filter, partition và nhất quán thay đổi theo sản phẩm.
- **Search engine có vector support:** Elasticsearch/OpenSearch hỗ trợ kết hợp lexical search và vector/kNN cùng document fields; khả năng filtered kNN phụ thuộc version/index engine.
- **Kho đa mục đích có vector index:** MongoDB Atlas Vector Search, Redis Search/Vector Similarity, Neo4j vector index, PostgreSQL/pgvector và các lựa chọn khác; thuận lợi khi dữ liệu và query pattern đã ở đó, nhưng filtered ANN và transaction/read model semantics cần xem từng engine.

**Không xem đây là bảng khẳng định mọi sản phẩm có cùng API/đặc tính.** Một hệ có feature trong phiên bản mới không có nghĩa deployment đang dùng đã bật/index đúng feature ấy.

### 12.2. Danh sách câu hỏi trước khi chọn

1. Bộ lọc bắt buộc có thể được đẩy xuống cùng ANN query không?
2. Có thể index `tenantId`, `published`, `language` và range timestamp theo cách engine hiểu không?
3. `NOT` hoặc array membership có hoạt động đúng với null/missing không?
4. Engine xếp kết quả theo similarity tăng hay distance giảm?
5. Metric có phải cố định tại lúc tạo vector index không?
6. Candidate budget/ANN parameters có thể điều chỉnh để đạt recall trên tập đã lọc không?
7. Có bảo vệ version khi cập nhật document/vector cùng ID không?
8. Có đường cập nhật metadata riêng không, và khi nào thay đổi filter visible?
9. Có hỗ trợ namespaces/collection-per-tenant nếu isolation và data residency đòi hỏi?
10. SDK Java có xử lý timeout, pagination, batch, tracing, auth và TLS phù hợp không?

## 13. Lọc tenant, ACL và dữ liệu nhạy cảm

**Bảo mật không được giao cho ranking score.** Một vector rất gần query nhưng thuộc tenant khác vẫn phải bị loại trước khi trả thông tin; không có ngưỡng similarity nào thay được quyền truy cập.

### 13.1. Tenant filter bắt buộc

Ví dụ predicate logic:

```text
tenantId = authenticatedTenantId
AND published = true
AND embeddingModelId = expectedModelId
AND (visibility = "public" OR allowedGroupIds CONTAINS groupId)
```

- `authenticatedTenantId` lấy từ JWT/session/identity server đã xác minh, không lấy từ JSON body và tin ngay.
- Lọc cả `tenantId` và quyền cấp document nếu domain có ACL trong tenant.
- Nếu một tài liệu có danh sách quyền được sửa, search index có thể **stale** do ingestion/refresh lag; khi trả nội dung nhạy cảm, phải có **source-of-truth authorization check** hoặc cơ chế isolation/permissions được chứng minh phù hợp.
- Nếu metadata ACL không hỗ trợ lọc theo phép toán cần thiết, đừng âm thầm bỏ điều kiện và gọi filter client-side là tương đương.
- Không log vector, raw text hoặc IDs/ACL nhạy cảm vào metric labels.

### 13.2. “TopK trước rồi lọc quyền” vừa thiếu kết quả vừa tăng rủi ro

Ngay cả nếu Java lọc lại ở cuối và không phát thông tin unauthorized cho UI, đoạn code xử lý candidates không được phép có thể vẫn:
- Tạo logs/traces nhạy cảm.
- Tính rerank/LLM prompt trên nội dung không được phép.
- Tạo side channels qua số lượng và latency.
- Trả thiếu số lượng dù có documents hợp lệ.

Ưu tiên **namespace/collection partition hoặc filtered retrieval ở nguồn tìm kiếm**, cộng kiểm tra quyền cuối trên nguồn authoritative.

### 13.3. Soft delete và retention

`deleted=true` hoặc `published=false` trên metadata là filter hữu ích, nhưng nếu trạng thái xóa mới nhất chưa được index, các truy vấn ANN có thể còn thấy vector cũ. Với xóa vì pháp lý/bảo mật, phải cập nhật hệ thống phân quyền và cấm đọc nội dung **ngay theo nguồn đáng tin**, không chờ vector index refresh.

## 14. Thiết kế schema metadata có thể lọc

Ví dụ document logic:

```json
{
  "id": "tenant-a|doc-104|chunk-2",
  "embedding": [0.15, -0.32, 0.41, 0.08],
  "tenantId": "tenant-a",
  "documentId": "doc-104",
  "chunkOrdinal": 2,
  "language": "vi",
  "published": true,
  "visibility": "team",
  "allowedGroupIds": ["team-7", "team-9"],
  "validFromEpochMs": 1793491200000,
  "validUntilEpochMs": null,
  "sourceVersion": 12,
  "modelVersion": "embed-v3"
}
```

### 14.1. Kiểu dữ liệu phải thống nhất

- `published` là Boolean, không lúc `"true"` lúc `true`.
- `sourceVersion` là số nguyên có thứ tự rõ, không dùng string lexical `"10" < "2"`.
- Timestamps chọn UTC/epoch milliseconds hoặc datetime type được engine hỗ trợ; tránh timezone không rõ.
- `allowedGroupIds` là mảng IDs chuẩn hóa, nhưng filter membership semantics phải được test.
- `validUntil` null/missing có nghĩa gì? Phải viết rõ predicate “không hết hạn” theo engine.
- `modelVersion` là một phần validation; không có nghĩa mọi vector cùng dimension đều tương thích.
- Với chunked documents, mỗi chunk phải giữ tenant/document ACL metadata nhất quán với nguồn.

### 14.2. Metadata index không giống vector index

Vector index tăng tốc lân cận. Metadata/payload/inverted indexes tăng tốc những điều kiện như `tenantId` hoặc range. Một store có thể cho phép filter không có metadata index nhưng phải quét/kiểm tra nhiều candidates, làm p99 tệ hơn. Cần tạo index metadata phù hợp **tập query thường xuyên** thay vì index tất cả fields một cách vô điều kiện.

### 14.3. Không đặt dữ liệu riêng tư vào metadata chỉ để tiện lọc

Metadata được lưu trong vector store có thể có chính sách truy cập, backup và retention khác nguồn. Thay vì lưu email/phone tên thật, cân nhắc ID nội bộ hoặc group keys không nhạy cảm. Vẫn phải xác minh quyền; hashed identifiers không tự làm dữ liệu vô danh nếu có khả năng nối lại.

## 15. Ví dụ Qdrant: chọn cosine và filter payload

Qdrant là ví dụ cụ thể cho một kho vector. API REST và schema ở đây mang tính **minh họa theo các phiên bản hỗ trợ Query Points API**; hãy xác minh deployment, auth, network policy, version và payload index settings trước khi chạy.

### 15.1. Tạo collection với metric cố định

```http
PUT /collections/document-chunks
Content-Type: application/json

{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  }
}
```

Kích thước 4 chỉ để học bằng tay; embedding model production có thể có d khác. Qdrant tính cosine theo semantics riêng (bao gồm xử lý chuẩn hóa tương ứng); không suy từ tên metric rằng raw stored vector/score bằng code Java của bạn từng chữ số.

Tạo payload index cho các field filter thường dùng tùy cấu hình/phiên bản:

```http
PUT /collections/document-chunks/index
Content-Type: application/json

{
  "field_name": "tenantId",
  "field_schema": "keyword"
}
```

```http
PUT /collections/document-chunks/index
Content-Type: application/json

{
  "field_name": "published",
  "field_schema": "bool"
}
```

Payload indexes giúp engine lập kế hoạch filter tốt hơn theo data shape; tạo index cũng tốn tài nguyên, phải chọn dựa trên workload và quan sát hiệu năng.

### 15.2. Query vector với filter được đưa xuống engine

```http
POST /collections/document-chunks/points/query
Content-Type: application/json

{
  "query": [0.15, -0.32, 0.41, 0.08],
  "filter": {
    "must": [
      {"key": "tenantId", "match": {"value": "tenant-a"}},
      {"key": "published", "match": {"value": true}},
      {"key": "language", "match": {"value": "vi"}}
    ]
  },
  "limit": 10,
  "with_payload": ["documentId", "tenantId", "language", "sourceVersion"]
}
```

Ở đây **AND** các điều kiện được diễn đạt bằng `must`. Filter là input của vector search engine, khác với việc Java gọi query không có filter rồi tự loại kết quả sau đó. Kết quả có score theo semantics metric/engine; kiểm tra thực tế về score hướng tốt, filter được áp đúng và giới hạn latency.

**Đừng sao chép tham số/response này sang Elasticsearch/MongoDB/Redis như thể mọi engine cùng dùng JSON Qdrant.**

## 16. Ví dụ MongoDB Atlas Vector Search: field phải nằm trong index filter

MongoDB có thể là **source of truth** hoặc đồng thời phục vụ vector search khi deployment hỗ trợ. Một truy vấn Atlas Vector Search thường dùng pipeline với `$vectorSearch`; ví dụ:

```javascript
db.documents.aggregate([
  {
    $vectorSearch: {
      index: "document_vector_index",
      path: "embedding",
      queryVector: [0.15, -0.32, 0.41, 0.08],
      numCandidates: 100,
      limit: 10,
      filter: {
        tenantId: "tenant-a",
        published: true,
        language: "vi"
      }
    }
  },
  {
    $project: {
      _id: 0,
      documentId: 1,
      tenantId: 1,
      language: 1,
      score: { $meta: "vectorSearchScore" }
    }
  }
]);
```

Để filter các field trên, **vector search index definition phải cấu hình các field tương ứng có type `filter`** (cùng vector field có dimension/similarity phù hợp). Chỉ có field trong document collection không có nghĩa `$vectorSearch.filter` sẽ được phép dùng field đó ở mọi index/version.

### 16.1. Tên tham số ANN không tương đương ngữ nghĩa

`numCandidates=100` ở đây là điều khiển số ứng viên theo Atlas Vector Search API/version. Nó **không** là `topK=100` trả ra hay tương đương từng bit với HNSW `efSearch`/Qdrant params. Đánh giá bằng recall@K/latency chứ không chuyển thẳng cùng một con số khi migrate.

### 16.2. Không mang score từ hệ này sang hệ kia

`vectorSearchScore` có semantics và scale của Atlas Vector Search; `score` trong Qdrant/Redis/OpenSearch hoặc `cosine` tự tính có thể khác nhau. Khi trả API chung, có thể đưa `score` kèm `metricId` và provenance, hoặc chuẩn hóa/hiệu chỉnh **qua đánh giá thực nghiệm**, không giả định “0.82 giống nhau ở mọi provider”.

## 17. Java: cài đặt exact topK để kiểm chứng metric và filter

Đây là **reference implementation** bằng Java 17 cho một tập vectors nhỏ. Nó chạy **lọc metadata trước**, sau đó tính exact score. Dùng nó làm oracle trong unit/integration tests, không thay ANN index cho corpus hàng triệu document.

### 17.1. DTO và metric

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

enum Metric { COSINE, DOT, L2_SQUARED }

record VectorDoc(
    String id,
    String tenantId,
    String language,
    boolean published,
    String modelVersion,
    double[] vector
) {}

record VectorHit(String id, double rankScore) {}
```

Trong code tham chiếu, **`rankScore` luôn được thiết kế “cao hơn tốt hơn”**. Với L2, ta dùng **âm squared distance** để sort chung; đây **không** là score mà mọi vector DB dùng.

### 17.2. Hàm chấm điểm và validation

```java
static void validateVector(double[] values, int dimension) {
    if (values == null || values.length != dimension
            || dimension <= 0) {
        throw new IllegalArgumentException("Invalid dimension");
    }
    for (double value : values) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("Non-finite vector");
        }
    }
}

static double rankScore(
    double[] query, double[] doc, Metric metric
) {
    validateVector(query, query.length);
    validateVector(doc, query.length);

    double dot = 0.0;
    double qNorm2 = 0.0;
    double dNorm2 = 0.0;
    double squaredDistance = 0.0;

    for (int i = 0; i < query.length; i++) {
        double q = query[i];
        double d = doc[i];

        dot += q * d;
        qNorm2 += q * q;
        dNorm2 += d * d;
        squaredDistance += (q - d) * (q - d);
    }

    double score = switch (metric) {
        case DOT -> dot;
        case L2_SQUARED -> -squaredDistance;
        case COSINE -> {
            if (qNorm2 <= 0.0 || dNorm2 <= 0.0) {
                throw new IllegalArgumentException(
                    "Cosine undefined for zero vector"
                );
            }
            yield dot / Math.sqrt(qNorm2 * dNorm2);
        }
    };

    if (!Double.isFinite(score)) {
        throw new IllegalArgumentException("Invalid score");
    }
    return score;
}

static double[] normalizeL2(double[] values) {
    validateVector(values, values.length);
    double norm2 = 0.0;
    for (double value : values) {
        norm2 += value * value;
    }
    if (!(norm2 > 0.0) || !Double.isFinite(norm2)) {
        throw new IllegalArgumentException("Invalid norm");
    }
    double norm = Math.sqrt(norm2);
    return Arrays.stream(values)
        .map(x -> x / norm)
        .toArray();
}
```

Hàm trên là baseline giáo dục, không thay thư viện toán học được kiểm chứng cho vector cực lớn/giá trị cực đoan. Tính tổng bình phương bằng double có thể overflow/underflow ở input quá lớn/nhỏ; production nên kiểm soát scale theo embedding model và dùng implementation ổn định nếu cần.

### 17.3. Lọc theo tenant/language/published trước khi xếp hạng

```java
static List<VectorHit> exactTopK(
    List<VectorDoc> corpus,
    double[] query,
    Metric metric,
    String tenantId,
    String language,
    String expectedModelVersion,
    int k
) {
    if (k <= 0 || k > 100) {
        throw new IllegalArgumentException("Invalid topK");
    }
    validateVector(query, query.length);

    return corpus.stream()
        .filter(doc -> tenantId.equals(doc.tenantId()))
        .filter(VectorDoc::published)
        .filter(doc -> language.equals(doc.language()))
        .filter(doc -> expectedModelVersion.equals(
            doc.modelVersion()
        ))
        .map(doc -> new VectorHit(
            doc.id(), rankScore(query, doc.vector(), metric)
        ))
        .sorted(
            Comparator.comparingDouble(VectorHit::rankScore)
                .reversed()
                .thenComparing(VectorHit::id)
        )
        .limit(k)
        .toList();
}
```

Hàm giả định `tenantId`, `language` và `expectedModelVersion` được xác minh không null ở API boundary. Nó minh họa rằng filter là **phần logic của phép tìm nearest neighbors**, không phải công đoạn tùy ý sau khi đã cắt tập topK.

### 17.4. Ví dụ kiểm tra bằng tay

```java
var docs = List.of(
    new VectorDoc("A", "tenant-a", "vi",
        true, "v3", new double[]{2, 0}),
    new VectorDoc("B", "tenant-a", "vi",
        true, "v3", new double[]{0.9, 0.1}),
    new VectorDoc("C", "tenant-a", "vi",
        true, "v3", new double[]{1, 1}),
    new VectorDoc("D", "tenant-b", "vi",
        true, "v3", new double[]{100, 0}),
    new VectorDoc("E", "tenant-a", "en",
        true, "v3", new double[]{10, 0}),
    new VectorDoc("F", "tenant-a", "vi",
        false, "v3", new double[]{10, 0})
);

var cosine = exactTopK(
    docs, new double[]{1, 0}, Metric.COSINE,
    "tenant-a", "vi", "v3", 3
);
// ID theo score và tie-break: [A, B, C].

var dot = exactTopK(
    docs, new double[]{1, 0}, Metric.DOT,
    "tenant-a", "vi", "v3", 3
);
// ID: [A, C, B].

var l2 = exactTopK(
    docs, new double[]{1, 0}, Metric.L2_SQUARED,
    "tenant-a", "vi", "v3", 3
);
// ID: [B, A, C] (A/C cùng khoảng cách; ID tie-break).
```

D/E/F có điểm vector có thể cao nhưng phải bị loại do tenant/ngôn ngữ/trạng thái. Nếu một ANN query cho D xuất hiện trong kết quả tenant-a, đó là lỗi filter hoặc mapping/identity cần điều tra, không chỉ lỗi relevance.

## 18. Java: gọi vector store qua HTTP với filter có kiểu

Ví dụ dùng **Qdrant Query Points API**, `java.net.http.HttpClient` và Jackson `ObjectMapper`. Nó cho thấy cách **build filter từ dữ liệu đã xác thực** thay vì nhận raw JSON filter từ client. Đây là read-only example, với dimension 4 minh họa.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record QdrantHit(
    String id,
    double score,
    String documentId,
    long sourceVersion
) {}

final class VectorSearchGateway {
    private final HttpClient http;
    private final ObjectMapper json;
    private final URI queryEndpoint;
    private final String apiKey;

    VectorSearchGateway(
        HttpClient http, ObjectMapper json,
        URI queryEndpoint, String apiKey
    ) {
        this.http = http;
        this.json = json;
        this.queryEndpoint = queryEndpoint;
        this.apiKey = apiKey;
    }

    List<QdrantHit> search(
        String authenticatedTenantId,
        String language,
        double[] embedding,
        int limit
    ) throws Exception {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid limit");
        }
        validateVector(embedding, 4);

        List<Double> vector = new ArrayList<>();
        for (double value : embedding) {
            vector.add(value);
        }

        var filter = Map.of(
            "must", List.of(
                Map.of("key", "tenantId",
                       "match", Map.of(
                           "value", authenticatedTenantId)),
                Map.of("key", "language",
                       "match", Map.of("value", language)),
                Map.of("key", "published",
                       "match", Map.of("value", true))
            )
        );

        var body = Map.of(
            "query", vector,
            "filter", filter,
            "limit", limit,
            "with_payload", List.of(
                "tenantId", "documentId", "sourceVersion"
            )
        );

        HttpRequest.Builder builder = HttpRequest.newBuilder()
            .uri(queryEndpoint)
            .timeout(Duration.ofSeconds(2))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(body)
            ));

        if (apiKey != null && !apiKey.isBlank()) {
            builder.header("api-key", apiKey);
        }

        HttpResponse<String> response = http.send(
            builder.build(),
            HttpResponse.BodyHandlers.ofString()
        );

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Vector query HTTP " + response.statusCode()
            );
        }

        JsonNode points = json.readTree(response.body())
            .path("result").path("points");

        if (!points.isArray()) {
            throw new IllegalStateException(
                "Unexpected Qdrant response shape"
            );
        }

        List<QdrantHit> hits = new ArrayList<>();
        for (JsonNode point : points) {
            JsonNode payload = point.path("payload");
            String resultTenant =
                payload.path("tenantId").asText("");

            if (!authenticatedTenantId.equals(resultTenant)) {
                throw new SecurityException(
                    "Unexpected cross-tenant search result"
                );
            }

            hits.add(new QdrantHit(
                point.path("id").asText(),
                point.path("score").asDouble(),
                payload.path("documentId").asText(),
                payload.path("sourceVersion").asLong()
            ));
        }
        return List.copyOf(hits);
    }
}
```

**Giới hạn của ví dụ:**

- `queryEndpoint` phải được cấu hình từ **trusted application config**, không lắp từ URL do người dùng nhập; cần HTTPS/TLS và credential management phù hợp.
- Phải validate `authenticatedTenantId` và `language` ở controller/service; chính sách authorization từ source vẫn là nguồn cuối khi có dữ liệu nhạy cảm.
- Với production, **không im lặng dùng `asLong()` default cho version thiếu**; ví dụ cần bổ sung validation payload/ID/score trước khi nhận hit.
- Khi `HTTP 429/5xx`, phân loại lỗi, bounded retry/backoff/jitter, circuit breaker và request deadline; không retry vô hạn.
- Đọc những field payload tối thiểu, tránh trả embedding/full text nếu không cần.
- `QdrantHit.score` không được quy đổi sang “xác suất đúng” hay dùng threshold của provider khác.
- API response shape, pagination và options tùy Qdrant version; xác minh trên hệ được triển khai.

Một lớp tích hợp thực tế nên map kết quả về DTO không phụ thuộc Qdrant, đồng thời lưu metric ID/version và chẩn đoán provenance trong log/tracing.

## 19. Kết hợp lexical search, vector search và reranking

Vector similarity không giải quyết tất cả nhu cầu. Trong truy vấn “CVE-2026-12345” hoặc một mã SKU hiếm, **exact keyword match** có thể quan trọng hơn “gần nghĩa”.

Một pipeline hybrid thường là:

```mermaid
flowchart LR
    Q["User query"] --> T["Query parsing / authorization"]
    T --> L["Lexical/BM25 retrieval\nfilter theo tenant"]
    T --> V["Vector ANN retrieval\ncùng filter"]
    L --> F["Fusion/RRF\nloại trùng theo documentId"]
    V --> F
    F --> R["Rerank\n+ source ACL check"]
    R --> O["Final topK"]
```

### 19.1. Vì sao không cộng thẳng score?

BM25 score, cosine similarity, L2 distance và vector-store-specific score có **thang đo khác nhau**. Cộng `bm25Score + cosineScore` không có cơ sở nếu chưa hiệu chỉnh distribution và trọng số bằng dữ liệu đánh nhãn.

Một lựa chọn là **Reciprocal Rank Fusion (RRF)** dựa trên thứ hạng:

\[
\operatorname{RRF}(d)
=\sum_{r\in\text{rankers}}
\frac{1}{k_{\text{rrf}}+\operatorname{rank}_r(d)}.
\]

Đây là một phương pháp rank fusion, không tự xử lý quyền/tenant. Cả lexical lẫn vector branch phải dùng filter nhất quán trước khi fusion; thêm bước kiểm tra quyền cuối nếu dữ liệu có thể stale.

### 19.2. Reranker không thay retrieval quality

Cross-encoder/LLM reranker chỉ xếp lại **candidates đã được lấy**. Nếu postfilter làm mất 9 kết quả hợp lệ hoặc ANN recall thấp, reranker không thể phục hồi tài liệu chưa được đưa vào candidate set. Vì vậy phải đánh giá retrieval recall/filter correctness trước khi tối ưu rerank model.

### 19.3. Dùng graph/keyword làm metadata gate

Trong hệ Java NoSQL này, Neo4j có thể xác định các document IDs liên quan theo quan hệ, MongoDB giữ metadata authoritative, Redis cache một số quyền/tags, Cassandra giữ projection theo key. Nhưng gọi lần lượt nhiều stores có thể tạo race/eventual consistency khác nhau. Thiết kế **một nguồn dữ liệu quyền authoritative**, quy tắc invalidation và query-plan hạn chế N+1; không coi “JOIN ở Java” là một transaction ACID xuyên kho.

## 20. Chọn threshold và giải thích “không tìm thấy”

Một API có thể muốn chỉ trả kết quả “đủ tương đồng”:

```text
if score >= 0.80:
    return hit
else:
    omit
```

Quy tắc trên **chỉ có nghĩa** nếu:

- Score của engine thực sự **cao hơn tốt hơn**.
- Score scale tương ứng với threshold.
- Model, normalization, metric và index không thay đổi ngoài ý muốn.
- Threshold được đánh giá bằng bộ relevance labels đại diện domain.
- Filter đã áp đúng; kết quả rỗng không chỉ vì hết candidate budget.
- Có policy khác cho query khác ngôn ngữ/độ dài hoặc dữ liệu không thuộc miền.

Với raw L2 distance, thường **nhỏ hơn tốt hơn**, nên `score >= 0.8` là sai hướng. Nếu Java baseline dùng `rankScore=-L2^2`, threshold phải được chuyển đổi theo công thức riêng, không mang số 0.8 từ cosine sang.

### 20.1. Zero results có nhiều nguyên nhân

| Triệu chứng | Có thể do | Hướng kiểm tra |
| --- | --- | --- |
| Corpus tenant thật sự rỗng | Không có tài liệu hợp lệ | Count bằng filter metadata |
| Bộ lọc quá chặt | AND nhầm, thiếu field, null | In lại filter logic và test fixtures |
| Metadata chưa index | Eventual consistency/CDC lag | Đo sourceVersion/refresh |
| Vector sai model | Query/corpus không cùng space | So modelVersion/dimension |
| ANN recall thấp | Filter rất chọn lọc/candidate budget thấp | Exact baseline và tăng search budget |
| Threshold sai | Dùng score scale/chiều sai | Kiểm tra metric và phân phối score |
| Query sai collection/namespace | Multi-tenant routing/alias lỗi | Kiểm tra config target và trace |
| Authorization cấm hết | Người dùng không đủ quyền | Trả 0 hợp lệ, không bypass filter |
| Index/search partial failure | Shard/node lỗi | Kiểm tra response errors/health |
| Dữ liệu bị xóa đúng | Retention/visibility policy | Source-of-truth state và tombstones |

Không tự “fallback sang tìm kiếm không filter” khi số kết quả ít — việc này có thể mở rộng truy cập ngoài quyền đã được cấp.

## 21. Cập nhật metadata, embedding và sự nhất quán giữa các kho

Một tài liệu có ba thay đổi độc lập:

```text
T0: nội dung đổi, sourceVersion=12
T1: ACL đổi, permissionVersion=9
T2: embedding model được nâng từ embed-v2 lên embed-v3
```

Nếu indexer xử lý bất đồng bộ, vector và metadata có thể tạm không cùng trạng thái nguồn. Các khả năng:

- Embedding đã v3, metadata vẫn permissionVersion 8.
- ACL đã thu hồi, search index vẫn cho phép nhóm cũ.
- Search index có vector mới nhưng chunkId cũ.
- Worker ghi event sourceVersion 11 sau event V12 và làm đảo ngược metadata.
- Alias mới trỏ index v3 nhưng query encoder vẫn sinh v2.

**Đây là rủi ro đồng bộ projection, không chỉ là “ANN score thấp”.**

### 21.1. Gắn version và thứ tự sự kiện

Mỗi index document có thể lưu:

```text
sourceVersion
embeddingModelVersion
embeddingGenerationId
permissionVersion
documentId
chunkId
indexedAt
```

Sử dụng ID ổn định, event ordering theo aggregate key, version gates khi ghi và reconciliation theo nguồn. Chỉ đọc current version ở Java rồi gửi unconditional write **không** tạo CAS nếu có hai indexer cùng race.

### 21.2. Reindex khi đổi model/metric

Một quy trình chuyển đổi có kiểm soát:

1. Chốt embedding model mới và metric/normalization.
2. Tạo index/collection mới phù hợp dimension và filter schema.
3. Backfill vectors cùng metadata/version có kiểm tra.
4. Chạy dual-read/evaluation corpus, so recall@K, precision và p95/p99.
5. Bắt kịp các source events còn pending.
6. Chuyển routing/alias/version selection theo một kế hoạch rollback.
7. Giữ index cũ trong thời gian cần rollback rồi dọn theo retention.

Không overwrite embeddings v2 bằng v3 trong index cũ rồi tiếp tục dùng query vectors v2 trong một khoảng “chấp nhận được” nếu chưa có thiết kế mixed-version rõ ràng.

### 21.3. TTL/soft delete và revocation

Vector DB có thể không cùng TTL/transaction semantics với MongoDB/Redis/Cassandra/Neo4j. Nếu document bị xóa, cần xóa hoặc đánh dấu index item, cập nhật permission cache và chống sự kiện cũ tái tạo dữ liệu. Khi quyền truy cập nhạy cảm, **dừng trả nội dung tại source authorization** ngay cả khi search index chưa bắt kịp.

## 22. Hiệu năng: lọc đúng, recall đủ và latency trong ngân sách

Một benchmark có ý nghĩa phải dùng workload **đại diện**:

```text
N documents           = 1.000.000
embedding dim         = 768
topK                  = 10
filter tenant         = 0.2% / 2% / 20% / 100%
published ratio       = 70%
ANN candidate budget  = nhiều mức
query distribution    = từ traffic thực đã ẩn danh
index state           = steady state + có updates
concurrency           = 1 / 10 / 100 requests
```

Đo ít nhất:

- **p50/p95/p99 latency** và timeout rate của query.
- **Recall@K** so với exact baseline **sau cùng filter**.
- **Số kết quả hợp lệ trả về** và tỷ lệ empty/underfilled khi có đủ documents.
- **False positives từ filter** (phải bằng 0 theo hợp đồng, nhất là tenant/ACL).
- CPU, RAM, SSD/IO, index size và build/rebuild time.
- Update/delete/metadata freshness lag.
- Chi phí network bytes và lượng dữ liệu trả về cho Java service.
- Ảnh hưởng của index concurrency, filtering selectivity, burst/replica failover.

### 22.1. Trade-off nhiều chiều

| Tối ưu | Lợi ích thường hướng tới | Chi phí có thể tăng |
| --- | --- | --- |
| Tăng ANN candidates/ef | Recall cao hơn | CPU/latency/memory |
| Giảm candidate budget | Query nhanh hơn | Bỏ sót gần nhất |
| Exact search sau prefilter | Recall chính xác trong subset nhỏ | Tốn chi phí khi subset lớn |
| Metadata index nhiều fields | Filter nhanh hơn | Storage, ingestion/update overhead |
| Quantization | Giảm RAM/IO | Sai số similarity/recall |
| Tách collection theo tenant | Isolation/filter selectivity | Nhiều indexes và vận hành phức tạp |
| Hybrid BM25 + ANN | Tăng relevance nhiều nhóm truy vấn | Hai pipelines và fusion/rerank cost |
| Oversample sau ANN | Có thể đủ kết quả sau postfilter | Không đảm bảo topK, chi phí cao |
| Cache query | Giảm latency | Stale results, ACL invalidation rủi ro |

Không tối ưu một metric độc lập. `p95=15ms` nhưng trả nhầm tenant hoặc recall@10=0.3 **không đạt** yêu cầu.

### 22.2. Threshold và relevance evaluation

Tạo bộ câu hỏi thật có nhãn `relevant/non-relevant` hoặc mức độ 0–3 và thống kê Precision@K, nDCG, Recall@K theo user cohort. Đánh giá cosine/dot/L2 với **cùng model/dataset/filter**, không so các config khác nhau rồi quy chênh lệch hoàn toàn cho metric.

### 22.3. Query timeout và degraded mode

Nếu vector store không sẵn sàng, có thể trả lỗi có trạng thái hoặc fallback sang **lexical search đã lọc quyền** nếu product contract cho phép. Không tự động trả kết quả toàn cục chưa lọc; không giữ HTTP requests chờ vô hạn. Số lần retry và các tầng SDK/network cần chung một deadline; bounded backoff + jitter tránh làm cluster đang nghẽn tệ hơn.

## 23. Kiểm thử đúng đắn và lỗi phân tán

Một số integration tests cần chạy trên engine/version thực tế, không chỉ mock client. Tạo một bộ vectors đủ nhỏ để tính exact bằng Java, đồng thời một dataset lớn có filter selectivity và churn thực tế.

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Cosine ranking | q=[1,0], A/B/C như ví dụ | A > B > C |
| Dot ranking | Cùng A/B/C | A > C > B |
| L2 ranking | Cùng A/B/C | B đứng đầu, A/C hòa |
| Normalize both sides | Non-zero vectors, unit norm | Cos/dot/squared-L2 cho cùng thứ hạng |
| Vector 0 | q=[0,0], cosine | Validation reject/đường xử lý riêng |
| Dimension mismatch | Query d=3, index d=4 | Client/server từ chối |
| NaN/Infinity | Payload không hữu hạn | Không index/query |
| Model mismatch | Corpus v2, query v3 | Không trộn; version routing rõ |
| Filter tenant | D rất gần nhưng tenant-b | D không bao giờ trả tenant-a |
| Filter published | F có score cao, unpublished | F không được trả |
| Range filter | updatedAt trong khoảng | Đúng boundaries/types/timezone |
| Missing metadata | published thiếu | Theo policy bị loại; không đoán default |
| Boolean OR/AND | public hoặc nhóm đã cho | Không biến OR thành AND |
| Array membership | allowedGroupIds chứa team-7 | Khớp theo semantics đúng |
| Exact after filter | tenant-a có 20 docs, K=10 | 10 kết quả hợp lệ nếu có đủ |
| Postfilter underfill | ANN global K=10, 1% eligible | Phát hiện thiếu kết quả so với exact |
| ANN recall | Các mức candidate budget | Recall@K và p99 đạt threshold |
| Empty tenant | Không có doc hợp lệ | 0 đúng, không fallback ngoài tenant |
| Missing permission | ACL mới thu hồi, index chưa cập nhật | Source check chặn nội dung |
| Duplicate events | Event sourceVersion 12 lặp | Không tạo document trùng/side effect |
| Out-of-order events | V12 index trước V11 | V11 không ghi ngược |
| Delete + late upsert | Delete V13, upsert V12 đến muộn | Không resurrect |
| Index rebuild | Cutover v2→v3 | Query model và index version khớp |
| Sparse/high-selectivity | Tenant chiếm 0.1% | Recall và filter correct |
| Concurrent updates | Metadata/embedding cùng ID | Version guard chống ghi cũ |
| HTTP 429/5xx | Mock/proxy lỗi có kiểm soát | Bounded retry/timeout/degraded mode |
| Result mapping | Response thiếu field/score invalid | Reject; không làm lộ dữ liệu |
| Multi-store lag | MongoDB đổi ACL, vector store chưa | Không coi search index là quyền authoritative |

### 23.1. Kiểm thử recall@K sau cùng filter

```text
Given:
  1.000 vectors có nhãn tenant, published, language.
  Filter: tenant=a AND published=true AND language=vi
  K=10
When:
  Java exactTopK tính cosine trên tập hợp lệ.
  Vector store ANN dùng cùng metric và filter.
Then:
  Mọi ANN hit đều thỏa filter.
  Recall@10 = overlap(ANN, EXACT)/10 được đo.
  Nếu có >=10 vectors hợp lệ, underfilled result cần điều tra.
  p95/p99 query và candidate budget được ghi nhận.
```

### 23.2. Kiểm thử quyền sau khi metadata stale

```text
Given:
  Doc X ban đầu public, nằm trong vector index.
  Source cập nhật X -> restricted ở version 9.
  Search projection vẫn public version 8.

When:
  User không có quyền chạy vector search trong thời gian lag.

Then:
  Search layer không được cung cấp nội dung X nếu policy yêu cầu
  revocation có hiệu lực ngay.
  Source-level ACL check chặn X trước khi trả text/chunk.
  Metrics ghi nhận projection lag; không tự bypass authorization.
```

### 23.3. Fault injection cho indexer

Chặn ACK sau khi vector store đã ghi; phát lại event với cùng ID/version, đồng thời cập nhật source lên version mới. Kết quả mong đợi: không tạo duplicate IDs, không overwrite newer version, không gắn sai modelVersion, và có reconciliation nếu outcome lần đầu không xác định. Test này khác test ANN metric; nó kiểm tra **đường vận hành và consistency**.

## 24. Bài tập thực hành

**Bối cảnh:** Xây dựng API Java tìm kiếm tài liệu nội bộ đa tenant. MongoDB lưu document gốc/ACL, Redis cache metadata, Cassandra lưu event theo access pattern, Neo4j lưu liên hệ giữa chủ đề và tài liệu, vector store lưu embeddings của từng đoạn. Người dùng chỉ được xem tài liệu đã công bố trong tenant của mình và các nhóm được cấp quyền.

### Bài tập A — Chọn metric bằng số cụ thể

Cho:

```text
q=[1,0]
A=[2,0]
B=[0.9,0.1]
C=[1,1]
```

1. Tính dot/cosine/L2 cho A, B, C.
2. Sắp xếp thứ hạng theo từng metric.
3. Chuẩn hóa q/A/B/C về norm 1, chứng minh dot/cosine/L2 squared có thứ hạng tương ứng.
4. Giải thích vì sao threshold cosine=0.9 không được dùng nguyên cho L2 distance.
5. Chọn metric khi model khuyến nghị dot product và norm có ý nghĩa.

### Bài tập B — Thiết kế bộ lọc metadata

Corpus có fields:

```text
tenantId, published, language,
allowedGroupIds, visibility, validUntil,
modelVersion, sourceVersion
```

Viết predicate:

- Người dùng thuộc tenant-a, groups team-7 và team-9.
- Document published, language=vi.
- visibility public **hoặc** allowedGroupIds chứa một group được cấp.
- validUntil vắng mặt hoặc chưa hết hạn theo nguồn thời gian đáng tin.
- Model version đúng query encoder.

Nêu các phép filter engine **phải hỗ trợ**; nếu engine không lọc được array membership/OR, trình bày thiết kế khác thay vì bỏ điều kiện.

### Bài tập C — Exact Java baseline và ANN evaluation

Cài đặt `exactTopK` bằng Java 17. Sinh dataset nhỏ có nhãn tenant/published, rồi so kết quả với Qdrant hoặc engine được phép. Đo Recall@10 ở các mức filter selectivity 0.1%, 1%, 10%, 100%, và tăng ANN candidates cho tới khi đạt SLO.

### Bài tập D — Java vector query có authorization

Viết gateway với signature:

```java
List<SearchHit> search(
    AuthenticatedPrincipal principal,
    float[] embedding,
    SearchFilter filter,
    int topK
);
```

Yêu cầu:

1. `tenantId` lấy từ principal, không từ client request.
2. Validate dimension, finite values, modelVersion và giới hạn K.
3. Serialize filter được allowlist sang API engine.
4. Timeout, retry/backoff có giới hạn, phân loại error.
5. Dùng per-hit ID để lấy nội dung từ MongoDB hoặc nguồn đáng tin và **kiểm tra ACL**.
6. Log các metrics latency/filter count/recall tests mà không lộ raw vectors/PII.

### Bài tập E — Chọn engine theo khả năng lọc

So sánh ít nhất ba lựa chọn phù hợp hạ tầng:

- Một vector database chuyên dụng.
- Elasticsearch/OpenSearch có vector search.
- MongoDB Atlas Vector Search hoặc Redis/Neo4j vector index.

Tạo capability matrix: metric, dimension, filtered ANN, Boolean/range/array filter, metadata index, tenant isolation, consistency, Java SDK, throughput, recall, chi phí và backup/reindex. Mỗi ô kết luận phải dựa trên **phiên bản triển khai thật hoặc integration test**, không ghi “có hỗ trợ” chỉ vì một bài blog nói vậy.

### Bài tập F — Eventual consistency và thu hồi quyền

Source thu hồi quyền truy cập doc-104 ở permissionVersion=9, nhưng vector store còn version 8. Viết test chứng minh người dùng không được nhận nội dung cũ, kể cả khi ANN trả hit. Thiết kế workflow cập nhật metadata, tombstone/reconciliation và event ordering để ngăn quyền bị khôi phục bởi sự kiện đến muộn.

### Bài tập G — Hybrid lexical + vector

Cho query tìm SKU chính xác và query tự nhiên. So sánh lexical/BM25, vector cosine và fusion RRF. Đánh giá Precision@10/nDCG, p95 latency và filter correctness theo tenant. Giải thích vì sao trộn raw BM25 score với cosine không có hiệu chỉnh là một baseline yếu.

**Tiêu chí chấm:** Kết quả phải chứng minh **metric/normalization nhất quán**, **metadata filter đúng ngữ nghĩa và khả năng engine**, **recall đủ trong tập đã lọc**, **không rò dữ liệu giữa tenants**, cùng một kế hoạch Java cho timeout, versioning và migration index.

## 25. Sai lầm thường gặp

1. **“Vector gần nhất” mà không ghi metric.** Cùng dữ liệu cho thứ hạng khác nhau.
2. **Xem cosine và dot luôn tương đương.** Chỉ đồng nhất thứ hạng theo điều kiện chuẩn hóa thích hợp.
3. **Nhầm L2 distance thấp với score cao.** Sai hướng sort/threshold.
4. **Đổi metric nhưng giữ nguyên threshold.** Thang đo không tương thích.
5. **Cho phép vector 0/NaN/Infinity.** Cosine không xác định hoặc score lỗi.
6. **Trộn embedding models chỉ vì cùng dimension.** Tọa độ không cùng không gian ngữ nghĩa.
7. **Đặt `topK=10` rồi mới lọc tenant trong Java.** Có thể trả 0–1 kết quả dù còn nhiều docs phù hợp.
8. **Tin oversample luôn sửa postfilter.** Không đảm bảo đủ topK/recall.
9. **Nghĩ metadata lưu được tức là lọc ANN hiệu quả.** Phải kiểm tra index/filter support.
10. **Bỏ filter group/OR vì engine không hỗ trợ.** Đó là lỗi authorization nghiêm trọng.
11. **Tin filter trên index stale đủ cho quyền bị thu hồi.** Cần source authorization.
12. **So raw Qdrant score với Atlas score.** Không chắc cùng semantics.
13. **Coi ANN recall@K bằng độ liên quan người dùng.** Đây là hai metric đánh giá khác nhau.
14. **Đánh giá ANN không áp cùng filter exact baseline.** So sánh không công bằng.
15. **Xem ít kết quả là chắc chắn ít documents.** Có thể ANN/filter/candidate budget sai.
16. **Dùng `DISTINCT`/dedupe sau ranking mà không biết cardinality chunk.** Có thể mất topK documents.
17. **Query embedding bằng model mới trên index cũ.** Kết quả có thể sai âm thầm.
18. **Chỉ lưu sourceVersion trong JSON rồi cho là CAS.** Race nếu update không bảo vệ server-side.
19. **Xóa doc rồi replay event cũ.** Có thể resurrect vector/ACL.
20. **Lấy score làm xác suất trả lời đúng.** Cần calibration và relevance evaluation.
21. **Coi filter metadata là miễn phí.** Index storage/update và query planning có chi phí.
22. **Tăng candidates không giới hạn khi recall thấp.** Có thể phá latency SLO.
23. **Đưa nội dung không có quyền vào reranker/LLM rồi mới lọc.** Có nguy cơ lộ dữ liệu.
24. **Dùng một collection-per-tenant không kiểm soát số tenant.** Vận hành/index count có thể phình.
25. **Benchmark corpus nhỏ, filter rộng rồi áp kết quả cho tenant 0.1%.** Không đại diện workload.
26. **Bỏ qua timestamp/null/type semantics.** Range/expiration filter trả sai.
27. **Không kiểm tra mapping/alias/index version sau reindex.** Query lạc vào index khác.
28. **Không giới hạn timeout, K và HTTP retries.** Tạo quá tải và latency đuôi lớn.

## 26. Checklist trước khi dùng vector similarity + metadata filter trong production

- [ ] Có hợp đồng embedding model ID, dimension, normalization và version.
- [ ] Metric cosine/dot/L2 được chọn theo model và relevance benchmark, không theo trực giác.
- [ ] Biết score là similarity hay distance; direction/threshold được kiểm tra.
- [ ] Validation loại vector sai dimension, zero norm khi cosine và NaN/Infinity.
- [ ] Query và corpus không trộn embedding spaces không tương thích.
- [ ] Có exact baseline và đánh giá ANN Recall@K dưới **cùng filter**.
- [ ] Metadata fields được typed và indexed theo khả năng thực sự của engine.
- [ ] Kiểm tra equality/range/Boolean/array/OR/NOT/exists/null semantics cần cho nghiệp vụ.
- [ ] Bộ lọc tenant và ACL đến từ authenticated principal/trusted policy.
- [ ] Không dùng topK rồi postfilter như giải pháp mặc định cho filter chọn lọc.
- [ ] Nếu dùng integrated filtered ANN, có test recall/underfilled results theo selectivity.
- [ ] Kiểm tra per-hit quyền nguồn khi ACL thay đổi nhanh hoặc chứa dữ liệu nhạy cảm.
- [ ] Metadata delete/published/sourceVersion/modelVersion có lifecycle và ordering rõ.
- [ ] Có chiến lược chống event cũ overwrite/tái tạo dữ liệu đã xóa.
- [ ] K/topK/candidate budget/rerank budget/threshold được đặt giới hạn rõ.
- [ ] Có định danh ổn định cho document/chunk và dedupe logic khi retry.
- [ ] Vector store và nguồn dữ liệu chính có consistency/replication/SLO riêng.
- [ ] Java gateway dùng HTTPS/auth, parameter validation, timeout, backoff/circuit breaker.
- [ ] API chỉ trả payload/projection đã được phép, không chuyển raw ACL text vào metrics/logs.
- [ ] Score/metric provenance được giữ để debug migration và A/B evaluation.
- [ ] Đo p95/p99, recall@K, empty/underfill, filter violations, index/update freshness.
- [ ] Không fallback sang query không lọc quyền khi engine lỗi hoặc không đủ candidates.
- [ ] Có test concurrency, out-of-order events, stale ACL, reindex/cutover và recovery.
- [ ] Chọn store theo capability matrix thực chứng của **đúng version/config**.
- [ ] Có chiến lược backup/rebuild index, quota đa tenant và retention/erasure.

**Tiêu chí hoàn thành:** Khi được giao “tìm 10 tài liệu gần câu hỏi nhưng chỉ trong tenant và nhóm được phép”, người học phải giải thích được **(1)** metric nào phù hợp embeddings và vì sao, **(2)** cosine/dot/L2 thay đổi thứ hạng thế nào, **(3)** filter được áp trong ANN hay sau topK và tác động tới recall, **(4)** hệ lưu trữ có hỗ trợ đúng các phép lọc và index metadata cần thiết không, **(5)** Java bảo vệ quyền truy cập, versioning, latency và kiểm thử ra sao. Chỉ khi những điều kiện này được chứng minh, **vector similarity và metadata filter** mới tạo ra tìm kiếm vừa hữu ích vừa an toàn.

