# Truy cập kho vectơ với định danh, vectơ và siêu dữ liệu

Một nền tảng học tập Java có hàng triệu đoạn tài liệu kỹ thuật. Người dùng hỏi “làm thế nào thiết kế idempotency cho consumer?”, hệ thống cần tìm những đoạn có ý nghĩa gần câu hỏi, dù chúng không chứa nguyên cụm từ. Đội ngũ chọn một **kho vectơ** để lưu embedding của từng đoạn. Tuy nhiên, chỉ lưu mảng số thực rồi gọi “nearest neighbors” là chưa đủ: phải biết mỗi vectơ thuộc tài liệu nào, dùng mô hình embedding nào, tenant nào được xem, khi nào được cập nhật/xóa và kết quả trả về có còn phù hợp nguồn dữ liệu hiện hành hay không.

Bài **“Truy cập kho vectơ với định danh, vectơ và siêu dữ liệu”** thuộc chương **Kho chuyên dụng**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi module là Java truy cập các mô hình NoSQL document, key–value, wide-column và graph, thực hành với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Kho vectơ là một mô hình truy cập chuyên dụng bổ sung: tối ưu tìm kiếm gần đúng theo embedding, thường đứng sau hệ lưu dữ liệu nghiệp vụ, không mặc nhiên thay thế database nguồn.

**Mục tiêu học tập:**

- Mô tả một bản ghi vectơ bằng bộ ba **định danh ổn định – vectơ embedding – siêu dữ liệu (metadata/payload)** và nhận diện những trường cần quản lý ngoài bộ ba đó.
- Phân biệt vector search với full-text search, filter chính xác, truy vấn quan hệ và đọc theo primary key; chọn cosine, dot product hoặc Euclidean theo mô hình.
- Thiết kế quy trình chunking, embedding, upsert, query, cập nhật/xóa, rebuild và chống event đến trễ.
- Viết request truy cập kho vectơ và một adapter Java có kiểm tra dimension, tính hữu hạn của phần tử, tenant, model version, kết quả và lỗi.
- Hiểu ANN/index, `topK`, recall, độ trễ, filter metadata, multi-tenancy, privacy, độ mới của read model và cách đánh giá chất lượng retrieval.
- So sánh kho vectơ chuyên dụng với `pgvector` và tích hợp chúng vào kiến trúc có MongoDB, Redis, Cassandra hoặc Neo4j.

## 1. Bản ghi vectơ không chỉ là một mảng số

Một đơn vị dữ liệu logic thường có ba phần cốt lõi:

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **ID** | `pointId="550e8400-e29b-41d4-a716-446655440000"` | Đoạn nào được cập nhật hoặc xóa khi nguồn thay đổi? |
| **Vector** | `[0.17, -0.31, 0.42, 0.08]` | Biểu diễn nội dung trong không gian embedding nào? |
| **Metadata/payload** | `tenantId, documentId, chunkId, modelVersion, language, visibility` | Kết quả có thuộc phạm vi được phép, đúng phiên bản và lọc được không? |

Một bản ghi đầy đủ hơn:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "vector": [0.17, -0.31, 0.42, 0.08],
  "payload": {
    "tenantId": "T-1",
    "documentId": "DOC-17",
    "chunkId": "CH-002",
    "documentVersion": 6,
    "modelVersion": "embedding-v1",
    "language": "vi",
    "visibility": "INTERNAL",
    "sourceType": "knowledge-article",
    "content": "Consumer phải xử lý sự kiện phát lại bằng khóa ổn định."
  }
}
```

**Vector bốn chiều chỉ dùng để minh họa**; embedding production thường có số chiều lớn hơn và hoàn toàn phụ thuộc vào mô hình đã chọn. Không chèn mảng bốn chiều vào collection khai báo 768 hay 1.536 chiều.

Phân biệt các định danh:

- `documentId`: định danh tài liệu nghiệp vụ tại nguồn, ví dụ MongoDB.
- `documentVersion`: phiên bản nguồn, giúp phân biệt event đến trễ.
- `chunkId`: định danh đoạn được cắt ra từ tài liệu; phải có chính sách ổn định khi cắt đoạn thay đổi.
- `pointId`: khóa bản ghi mà vector store hỗ trợ (UUID hoặc số theo engine); dùng để upsert/delete/reconcile.
- `modelVersion`: phiên bản model + preprocessing + chiều vectơ; không coi hai không gian embedding khác nhau là một.
- `eventId`: định danh một thao tác đồng bộ, có thể tồn tại trong outbox/ledger thay vì payload tìm kiếm.

**Point ID không cần chính là document ID.** Một tài liệu có 50 chunks thường tạo 50 point ID, còn một point có thể chứa tham chiếu tới cùng document. Nếu luôn dùng `documentId` làm ID point, upsert các chunk sẽ liên tục ghi đè nhau.

### Mô hình đọc ưu tiên khóa nào?

```text
Authoritative document (MongoDB / object store)
  documentId = DOC-17, version = 6
          |
          v
       chunking
   CH-001  CH-002  CH-003
      |       |       |
   embedding (same model version)
      |       |       |
   point-A  point-B  point-C
      |       |       |
      +-------+-------+
              |
        Vector collection
              |
     query vector + tenant filter
              |
      topK point IDs + scores
              |
   fetch/verify current source content
```

Vector store thường rất tốt ở câu hỏi “những đoạn nào gần nhất với ý nghĩa của truy vấn?”. Nó không tự giải quyết câu hỏi “đơn hàng có hợp lệ để thanh toán không?”, “một mã khách hàng phải duy nhất ra sao?” hoặc “hai database phải commit chung thế nào?”.

## 2. Embedding: số chiều, kiểu dữ liệu và không gian biểu diễn

**Embedding** là kết quả của một mô hình biến text, hình ảnh hoặc đối tượng thành vectơ số. Hai văn bản gần nhau về ngữ nghĩa *có thể* có embedding gần nhau theo metric mà mô hình được tối ưu, nhưng đây là tính chất thống kê cần đo chứ không phải định lý cho mọi ngôn ngữ và mọi domain.

Ví dụ:

```text
EmbeddingModel_v1(
  "Phát lại event không được trừ tiền hai lần"
) -> [0.12, 0.04, -0.35, 0.87, ...]

EmbeddingModel_v1(
  "Làm thế nào xử lý thông điệp duplicate?"
) -> [0.11, 0.06, -0.30, 0.81, ...]
```

Những giá trị ở trên là giả lập để giải thích, không phải output thật từ một provider. Giá trị và chiều vectơ phải đến từ đúng embedding model, cùng tokenizer, preprocessing và phiên bản.

### Bốn lỗi thường gặp

1. **Sai số chiều:** collection cấu hình 1.024 chiều, query gửi vectơ 768 chiều → từ chối hoặc không thể tính theo contract.
2. **Trộn model:** index được tạo bằng `embedding-v1`, query được embed bằng `embedding-v2`; dù cùng dimension, toạ độ thường không còn tương thích.
3. **Trộn modality không được hỗ trợ:** text vector được so với image vector của những encoder không nằm trong không gian chung.
4. **Dữ liệu vectơ không hợp lệ:** phần tử `NaN`, `Infinity`, null, vô tình chuyển string thành số hoặc mảng rỗng.

Validation tối thiểu ở Java:

```java
import java.util.List;

public final class VectorValidation {
    private VectorValidation() {}

    public static void requireVector(
            List<Double> values, int expectedDimensions) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        if (values == null || values.size() != expectedDimensions) {
            throw new IllegalArgumentException(
                "Vector dimensions do not match collection schema");
        }
        for (Double value : values) {
            if (value == null || !Double.isFinite(value)) {
                throw new IllegalArgumentException(
                    "Vector must contain finite numbers");
            }
        }
    }
}
```

Việc xác thực số chiều chỉ ngăn lỗi kỹ thuật. Một vectơ **đúng chiều nhưng sai model** vẫn có thể làm chất lượng tìm kiếm giảm mạnh mà không phát sinh exception. Vì thế cần `modelVersion` trong schema và quy trình rollout.

### Chuẩn hóa vector và lượng tử hóa

Một số model/metric yêu cầu hoặc hưởng lợi từ chuẩn hóa L2; một số vector database tự chuẩn hóa khi dùng cosine. Không tự chia độ dài vectơ trong mọi pipeline nếu model/engine đã có quy tắc riêng. Với vectơ **zero norm**, phép chuẩn hóa là không xác định; cần từ chối hoặc có chính sách rõ ràng.

Vector float32, float16, int8/binary quantization và các kỹ thuật compression làm thay đổi chi phí lưu trữ, độ trễ và độ chính xác. Một vectơ 1.536 chiều lưu ở float32 có payload số học thô khoảng `1536 × 4 = 6144 byte`, **chưa tính** index, metadata, replication, payload lưu trữ và overhead. Hãy đo thực tế thay vì lấy con số này làm kích thước point chính xác.

## 3. Cosine, dot product và Euclidean: “gần” theo phép đo nào?

Ba metric phổ biến:

| Metric | Công thức ý tưởng | Điều cần kiểm tra |
| --- | --- | --- |
| **Cosine similarity** | `(a · b) / (||a|| × ||b||)` | Chủ yếu so hướng; cần xử lý vectơ zero |
| **Dot product** | `a · b` | Phụ thuộc cả hướng và độ lớn nếu chưa normalize |
| **Euclidean/L2 distance** | `sqrt(sum((aᵢ-bᵢ)²))` | Khoảng cách nhỏ thường gần hơn |

Ví dụ đơn giản `a=(1,0)` và `b=(2,0)`:

- Cosine similarity = 1 vì cùng hướng.
- Dot product = 2.
- L2 distance = 1.

Hai vectơ cùng hướng có thể được cosine xem là giống nhau hoàn toàn, nhưng dot và L2 vẫn có tính chất khác. Với **vectơ đã chuẩn hóa về norm 1**, cosine và dot product có quan hệ trực tiếp; khi chưa chuẩn hóa, không hoán đổi metric tùy tiện.

**Đặc biệt quan trọng:** mỗi engine có thể trả một `score` mà hướng tốt/xấu phụ thuộc metric và API. Đừng mặc định “score càng cao càng giống” đối với mọi response, nhất là khi API trả *distance* thay vì similarity. Để áp threshold, phải biết rõ metric, normalization, score transform và dữ liệu kiểm thử. Không dùng một ngưỡng `0.8` từ mô hình trước cho mô hình mới mà không hiệu chuẩn.

## 4. Chọn công nghệ theo workload, không theo tên “AI database”

Có nhiều cách cung cấp vector search:

| Hướng triển khai | Ví dụ | Khi phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| Kho vectơ chuyên dụng | Qdrant, Milvus, Weaviate, Pinecone | Vector retrieval trọng tâm, filtering, ANN, scale độc lập | Thêm hệ vận hành và đường đồng bộ |
| Extension trên CSDL quan hệ | PostgreSQL + `pgvector` | Dữ liệu đã ở PostgreSQL, cần JOIN/transaction cùng bảng | Kế hoạch ANN/index, memory và scale cần benchmark |
| Search engine tích hợp vector | Elasticsearch/OpenSearch | Có sẵn full-text/BM25, facets và muốn hybrid search | Cấu hình vector mapping/index và scoring phức tạp |
| Database nguồn có vector index | Một số khả năng của MongoDB hoặc sản phẩm tương thích | Muốn giữ dữ liệu và vector gần nhau, hạn chế hệ mới | Tính năng, consistency, index và hạn chế phụ thuộc phiên bản |
| Graph + vector search | Các tính năng vector index tùy bản Neo4j | Tìm điểm bắt đầu theo ngữ nghĩa rồi traversal | Vector retrieval và graph traversal có đặc tính tài nguyên khác nhau |

Các sản phẩm trên **không** có API, support matrix, tính nhất quán, filter semantics hoặc ANN tuning giống nhau. Bài dùng **Qdrant REST** làm ví dụ kho vectơ chuyên dụng và **pgvector SQL** làm phương án đối chiếu. Không suy ra rằng mọi engine đều hỗ trợ các endpoint/cấu hình minh họa y hệt; kiểm tra phiên bản/deployment khi triển khai.

Một mô hình thường dùng cho ứng dụng Java:

```text
MongoDB / Cassandra / object store: business data or source documents
Redis: cache / rate limiting
Neo4j: graph relationships
Vector store: approximate semantic retrieval
Java service: authentication, embedding, retrieval, reranking, orchestration
```

Nếu mục tiêu chỉ là tìm chính xác theo `documentId`, hãy đọc bằng primary key từ nguồn hoặc index exact phù hợp; vector search không thay thế việc tra khóa.

## 5. Định danh point: ổn định qua retry và đủ phạm vi tenant

Một quan hệ nghiệp vụ phổ biến là:

```text
(tenantId, documentId, documentVersion, chunkId, modelVersion)
                  |
                  v
              point identity
```

Có hai cách thiết kế:

**A. ID ổn định theo logical chunk** (`tenantId + documentId + chunkId`): upsert phiên bản mới vào cùng point ID, thuận tiện cho lookup hiện tại. Phải bảo vệ **out-of-order events**, nếu không version cũ đến sau có thể ghi đè version mới.

**B. ID có version** (`tenantId + documentId + version + chunkId + modelVersion`): phiên bản cũ/mới tồn tại song song trong giai đoạn chuyển đổi. Query phải lọc “phiên bản nào đang active”, hoặc thay collection/alias theo generation; cần garbage collection những point cũ.

Không chọn ngẫu nhiên `UUID.randomUUID()` mỗi lần retry cùng chunk. Điều đó biến event replay thành nhiều point tương tự, làm một tài liệu chiếm nhiều vị trí topK và tăng chi phí lưu trữ.

### Ví dụ hợp đồng cấp ID

```json
{
  "tenantId": "T-1",
  "documentId": "DOC-17",
  "documentVersion": 6,
  "chunkId": "CH-002",
  "modelVersion": "embedding-v1",
  "pointId": "550e8400-e29b-41d4-a716-446655440000"
}
```

Ví dụ `pointId` là UUID **được nguồn/indexer cấp và lưu bền**, không nhất thiết được tính bằng nối các trường phía trên. Nếu cần deterministic ID từ composite key, dùng chuẩn canonical encoding có version và một cơ chế UUID/hash ổn định với chính sách collision handling; **không dùng hash làm cơ chế authorization**. Một mã `DOC-17:CH-002` không tự trở thành UUID hợp lệ cho engine yêu cầu UUID hoặc unsigned integer point ID.

### Cập nhật chunking có thể làm ID cũ trở nên thừa

Nếu `DOC-17` version 5 có `CH-001...CH-009` nhưng version 6 chỉ còn `CH-001...CH-005`, việc upsert năm chunks mới **không tự xóa** bốn point còn sót. Cần lưu manifest/checkpoint hoặc dùng generation để xóa/chuyển active set một cách có kiểm chứng.

Không xóa tất cả points của document theo một filter rộng rồi index lại không có bảo vệ: trong khoảng trống, search có thể mất tài liệu, và một event cũ có thể xóa point vừa cập nhật. Thiết kế cutover/read generation, soft tombstone hoặc workflow rebuild theo độ mới được chấp nhận.

## 6. Metadata/payload: lọc trước khi kết quả được trả

Vector similarity chỉ trả lời “embedding nào gần query?”. Người dùng còn đặt điều kiện:

- Chỉ đọc dữ liệu thuộc `tenantId` đã được backend xác thực.
- Chỉ lấy tài liệu có `visibility` mà người dùng được phép xem.
- Chỉ dùng embedding của `modelVersion` tương ứng collection/query.
- Chỉ lấy ngôn ngữ `vi`, tài liệu còn hoạt động và đúng nguồn dữ liệu.
- Chỉ lấy tài liệu xuất bản trước một thời điểm hoặc thuộc danh mục học tập được chọn.

Ví dụ payload được index cùng point:

```json
{
  "tenantId": "T-1",
  "documentId": "DOC-17",
  "chunkId": "CH-002",
  "documentVersion": 6,
  "modelVersion": "embedding-v1",
  "language": "vi",
  "visibility": "INTERNAL",
  "deleted": false,
  "category": "distributed-systems",
  "updatedAtEpochMs": 1795940000000
}
```

**Không đồng nhất metadata filter với authorization đầy đủ.** Nếu người dùng chọn `tenantId="T-2"` trong request và service chuyển thẳng vào filter, đây là lỗi bảo mật dù vector database lọc đúng. Tenant/ACL phải được xác định tại backend theo identity và policy, tốt hơn nữa có ranh giới quyền của database/namespace/collection nếu deployment cho phép.

### Chọn metadata theo mục đích

| Field | Kiểu logic | Cách dùng |
| --- | --- | --- |
| `tenantId` | Keyword/string | Luôn giới hạn phạm vi tenant |
| `documentId` | Keyword/string | Đối soát, xóa/chỉnh sửa theo nguồn |
| `chunkId` | Keyword/string | Liên kết về vị trí đoạn |
| `documentVersion` | Integer | Chặn event cũ và kiểm tra độ mới |
| `modelVersion` | Keyword/string | Đảm bảo embedding/query cùng space |
| `visibility` | Enum/keyword | Lọc chính sách truy cập |
| `category` | Keyword | Facet và filtering nếu workload cần |
| `updatedAtEpochMs` | Numeric timestamp | Range, retention, monitoring |
| `content` | Text hiển thị | Chỉ lưu nếu chính sách privacy cho phép |

Không nhét nguyên document 5 MB làm metadata mỗi point. Payload lớn làm tăng storage, IO và egress; với tài liệu nhạy cảm, có thể chỉ lưu IDs và span offsets, sau retrieval dùng IDs lấy nội dung từ nguồn qua một đường có kiểm tra quyền.

### Filter khi truy vấn, không chỉ sau truy vấn

**Sai về khả năng bao phủ:** lấy top 10 vector toàn cluster rồi mới lọc tenant ở Java. Nếu top 10 đều thuộc tenant khác, người dùng nhận 0 kết quả dù trong tenant của họ có hàng phù hợp; hơn nữa data của tenant khác có thể đã vượt qua boundary/quan sát logs.

**Đúng hướng:** yêu cầu engine lọc theo tenant/ACL **ngay trong truy vấn vector**, sau đó Java **vẫn kiểm tra** scope của từng hit và quyền truy cập nội dung nguồn.

Khả năng ANN + filter có thể khác nhau giữa engine và version: filter có thể ảnh hưởng candidate generation, recall, index usage, latency. Vì vậy đánh giá **recall trong tập được phép**, không chỉ recall toàn collection.

## 7. Qdrant REST: tạo collection, upsert point và query

Các ví dụ dưới đây minh họa **Qdrant REST API trong các phiên bản có hỗ trợ `points/query`**. Chúng không phải API tiêu chuẩn của mọi vector store. Địa chỉ máy chủ, collection, authentication và schema cần được cấu hình từ deployment; collection demo có vectơ **4 chiều**, chỉ dùng để thử luồng kỹ thuật.

### 7.1. Tạo collection với cosine

```http
PUT /collections/knowledge-demo-v1
Content-Type: application/json

{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  }
}
```

Trong môi trường thật, `size` phải đúng chiều output của embedding model; metric cũng phải theo model và ranking objective. Cấu hình replication, shard, on-disk storage, quantization và security nằm ở các thiết lập riêng tùy phiên bản.

Không thay `size` hoặc metric trên một collection đã index dữ liệu như một thao tác không cần migration. Khi đổi model/dimension, thường phải tạo **collection generation mới**, backfill và cutover sau kiểm thử.

### 7.2. Tạo payload index cho filter thường xuyên

Với Qdrant version phù hợp:

```http
PUT /collections/knowledge-demo-v1/index
Content-Type: application/json

{
  "field_name": "tenantId",
  "field_schema": "keyword"
}
```

Tương tự có thể cân nhắc index cho `modelVersion`, `visibility` và trường filter có tần suất/cân bằng selectivity phù hợp. Payload index không miễn phí: tăng storage, chi phí build/update và ảnh hưởng query planner. Đo workload trước khi index mọi field.

### 7.3. Upsert một point theo ID ổn định

```http
PUT /collections/knowledge-demo-v1/points?wait=true
Content-Type: application/json

{
  "points": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "vector": [0.17, -0.31, 0.42, 0.08],
      "payload": {
        "tenantId": "T-1",
        "documentId": "DOC-17",
        "chunkId": "CH-002",
        "documentVersion": 6,
        "modelVersion": "embedding-v1",
        "language": "vi",
        "visibility": "INTERNAL",
        "content": "Consumer phải xử lý sự kiện phát lại."
      }
    }
  ]
}
```

`wait=true` yêu cầu đường API chờ thao tác được áp dụng theo semantics của Qdrant trong phạm vi yêu cầu; **không** bảo đảm một commit cùng lúc với MongoDB/Neo4j/Cassandra hoặc việc mọi reader ở mọi replica/region ngay lập tức quan sát cùng trạng thái. Query freshness còn phụ thuộc topology và consistency configuration thực tế.

**Upsert theo cùng point ID** là cơ sở cho replay idempotent nếu payload/vector cũng cùng phiên bản. Nó không tự chặn một event **cũ** ghi lại vào cùng ID sau event mới; cần version protocol hoặc generation-based cutover.

### 7.4. Similarity query có tenant và model filter

```http
POST /collections/knowledge-demo-v1/points/query
Content-Type: application/json

{
  "query": [0.15, -0.29, 0.39, 0.10],
  "filter": {
    "must": [
      {
        "key": "tenantId",
        "match": { "value": "T-1" }
      },
      {
        "key": "modelVersion",
        "match": { "value": "embedding-v1" }
      },
      {
        "key": "visibility",
        "match": { "value": "INTERNAL" }
      }
    ]
  },
  "limit": 5,
  "with_payload": [
    "tenantId", "documentId", "chunkId",
    "documentVersion", "modelVersion", "visibility", "content"
  ],
  "with_vector": false
}
```

Đặc điểm:

- `query` là embedding của câu hỏi **từ cùng model/space**.
- `filter.must` giới hạn tenant, model version và phạm vi `INTERNAL` mà caller đã được cấp phép; đây vẫn không phải một kiểm tra quyền độc lập của provider. Nếu caller có nhiều mức quyền, cần xây biểu thức filter tương ứng từ chính sách ở backend.
- `limit=5` giới hạn số kết quả trả; không tự bảo đảm engine chỉ phải xem năm candidates.
- `with_payload` chỉ lấy field cần dùng; `with_vector=false` tránh truyền lại embedding lớn khi API chỉ cần nguồn/citation.
- API trả IDs, scores và payload theo semantics Qdrant; **không** mặc định một score là xác suất thông tin đúng.

Dạng response giản lược để người học hình dung:

```json
{
  "status": "ok",
  "result": {
    "points": [
      {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "score": 0.94,
        "payload": {
          "tenantId": "T-1",
          "documentId": "DOC-17",
          "chunkId": "CH-002",
          "documentVersion": 6,
          "modelVersion": "embedding-v1",
          "visibility": "INTERNAL",
          "content": "Consumer phải xử lý sự kiện phát lại."
        }
      }
    ]
  }
}
```

Điểm `0.94` chỉ là **giá trị giả lập minh họa response**, không phải đo chất lượng thực từ các vectơ demo. Nếu cần threshold, phải calibrate trên score distribution thực và metric phù hợp.

### 7.5. Truy vấn không trả đúng dữ liệu là chưa đủ

Sau khi nhận điểm gần nhất, có thể phải:

1. Xác nhận `tenantId` và scope trên hit.
2. Đọc bản ghi nguồn bằng `documentId`/`chunkId` theo identity đã xác thực.
3. So sánh `documentVersion`/`deletedAt` và visibility hiện tại; tránh trả đoạn đã bị thu hồi quyền.
4. Giới hạn byte nội dung và sanitize/encode khi hiển thị.
5. Ghi nhận score/modelVersion, latency và lý do bỏ hit để đánh giá recall.

Đây là **retrieve-and-verify**, khác với tin rằng mọi payload đã index luôn là nguồn sự thật.

## 8. Java 17+: adapter Qdrant với validation và DTO

Ví dụ sau dùng **JDK `HttpClient` và Jackson `ObjectMapper`** để minh họa hợp đồng REST. Trong production có thể chọn Java client được nhà cung cấp hỗ trợ đúng phiên bản; không trộn SDK của Qdrant với Milvus/Weaviate/Pinecone chỉ vì đều chứa vectơ.

### 8.1. Search adapter gọn, không ghép input vào JSON

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class QdrantVectorSearch {
    private final HttpClient http;
    private final ObjectMapper json = new ObjectMapper();
    private final URI queryEndpoint;
    private final String apiKey;
    private final int dimensions;

    public QdrantVectorSearch(
            URI trustedBaseUri,
            String collection,
            String apiKey,
            int dimensions) {
        Objects.requireNonNull(trustedBaseUri);
        if (!"https".equalsIgnoreCase(trustedBaseUri.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }
        if (collection == null
                || !collection.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid collection");
        }
        if (apiKey == null || apiKey.isBlank() || dimensions <= 0) {
            throw new IllegalArgumentException("Invalid search config");
        }
        // trustedBaseUri is the service root (no path prefix).
        this.queryEndpoint = trustedBaseUri.resolve(
            "/collections/" + collection + "/points/query");
        this.apiKey = apiKey;
        this.dimensions = dimensions;
        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }

    public List<Hit> search(
            String authorizedTenant,
            String trustedModelVersion,
            String authorizedVisibility,
            List<Double> queryVector,
            int requestedLimit)
            throws IOException, InterruptedException {
        requireText(authorizedTenant, "tenant");
        requireText(trustedModelVersion, "modelVersion");
        requireText(authorizedVisibility, "visibility");
        VectorValidation.requireVector(queryVector, dimensions);

        int limit = Math.max(1, Math.min(requestedLimit, 50));
        Map<String, Object> payload = Map.of(
            "query", queryVector,
            "limit", limit,
            "with_payload", List.of(
                "tenantId", "documentId", "chunkId",
                "documentVersion", "modelVersion", "visibility"),
            "with_vector", false,
            "filter", Map.of(
                "must", List.of(
                    Map.of("key", "tenantId",
                        "match", Map.of("value", authorizedTenant)),
                    Map.of("key", "modelVersion",
                        "match", Map.of("value", trustedModelVersion)),
                    Map.of("key", "visibility",
                        "match", Map.of("value", authorizedVisibility))
                )
            )
        );

        HttpRequest request = HttpRequest.newBuilder(queryEndpoint)
            .header("api-key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(payload),
                StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() < 200
                || response.statusCode() >= 300) {
            throw new IOException(
                "Vector query failed; HTTP " + response.statusCode());
        }

        JsonNode points = json.readTree(response.body())
            .path("result").path("points");
        if (!points.isArray()) {
            throw new IOException("Unexpected vector response");
        }

        List<Hit> hits = new ArrayList<>();
        for (JsonNode point : points) {
            JsonNode meta = point.path("payload");
            if (!authorizedTenant.equals(
                    meta.path("tenantId").asText())
                    || !trustedModelVersion.equals(
                    meta.path("modelVersion").asText())
                    || !authorizedVisibility.equals(
                    meta.path("visibility").asText())
                    || !meta.path("documentId").isTextual()
                    || !meta.path("chunkId").isTextual()
                    || !meta.path("documentVersion").isIntegralNumber()
                    || !point.path("score").isNumber()
                    || !Double.isFinite(point.path("score").asDouble())) {
                throw new IOException(
                    "Invalid or out-of-scope vector result");
            }
            hits.add(new Hit(
                point.path("id").asText(),
                meta.path("documentId").asText(),
                meta.path("chunkId").asText(),
                meta.path("documentVersion").asLong(),
                point.path("score").asDouble()
            ));
        }
        if (hits.size() > limit) {
            throw new IOException("Vector response exceeds requested limit");
        }
        return List.copyOf(hits);
    }

    private static void requireText(String s, String name) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(name + " required");
        }
    }

    public record Hit(
        String pointId,
        String documentId,
        String chunkId,
        long documentVersion,
        double score
    ) {}
}
```

`VectorValidation` là helper ở mục 2, cùng package/classpath khi dùng thật. Constructor yêu cầu HTTPS và nhận `trustedBaseUri` từ cấu hình máy chủ, **không nhận URL do client cung cấp** (tránh SSRF). Mã minh họa giả định Qdrant API có định dạng response `result.points` và endpoint `points/query`; cần chạy integration test với phiên bản Qdrant thật. Nếu deployment dùng reverse proxy có path prefix hoặc auth khác, cấu hình URI/headers phải sửa theo hợp đồng đó.

Điểm cần ghi nhớ:

- `authorizedTenant`, `trustedModelVersion` và `authorizedVisibility` do backend xác định từ cấu hình/chính sách; **không** lấy tùy ý từ query string của người dùng. Ví dụ chỉ minh họa **một mức visibility**; hệ có ACL phức tạp cần filter do authorization layer xây dựng và kiểm tra quyền nguồn lần cuối.
- Input vector được xác nhận số chiều và các giá trị hữu hạn.
- Request JSON được serializer sinh từ cấu trúc cố định; không nối chuỗi JSON với input không tin cậy.
- Có giới hạn `limit`, deadline và projection payload; hit trả về chỉ là **tham chiếu** để kiểm tra lại nguồn.
- Kiểm tra metadata của từng hit phòng trường hợp response bất thường; đây là **phòng vệ bổ sung**, không thay thế quyền truy cập ở database/service.
- Demo không ghi API key hoặc full payload trong log. Trên hệ thống thật cần còn có metrics, retry bounded, circuit breaker, size limit của response và quản lý credential rotation.
- `score` chỉ được trả như số; mapper không tuyên bố giá trị lớn hơn luôn tốt hơn trên mọi metric/engine.

### 8.2. Ghi điểm từ Java phải giữ đúng identity

Một số thao tác ứng dụng thường có:

```java
// Pseudocode của application service, KHÔNG phải Qdrant SDK.
SourceDocument source = authoritativeStore.findById(tenantId, docId);
List<Chunk> chunks = chunker.split(source, configuredChunkPolicy);

for (Chunk chunk : chunks) {
    UUID pointId = identityRegistry.getOrCreateStableId(
        tenantId, source.id(), chunk.id(), modelVersion);

    List<Double> vector = embedder.embed(chunk.text());
    VectorValidation.requireVector(vector, expectedDimensions);

    vectorStore.upsert(
        pointId, vector,
        Map.of(
            "tenantId", tenantId,
            "documentId", source.id(),
            "chunkId", chunk.id(),
            "documentVersion", source.version(),
            "modelVersion", modelVersion
        )
    );
}
```

Đây là **pseudocode có các abstraction cần triển khai**, không phải đoạn mã biên dịch độc lập. Trong Qdrant REST, có thể gửi các point đã chuẩn bị qua `PUT /collections/{name}/points?wait=true` như mục 7. Không gọi embedding provider hàng triệu lần tuần tự trong HTTP request; tổ chức worker/job, batch, rate limit, backpressure, checkpoint, retry và kiểm soát chi phí. Không tạo point ID mới mỗi lần retry.

### 8.3. Kết quả search phải được giải mã theo model đúng

Nếu system lưu hai collections `knowledge-v1` và `knowledge-v2`, application không được gửi query của model v2 tới v1 chỉ vì vector cùng chiều. Router/query adapter phải gắn collection, model version, preprocessing và metric thành một cấu hình có version rõ ràng. Khi A/B test, so chất lượng trên cùng tập truy vấn với metric phù hợp; không trộn score của hai mô hình như thể cùng thang đo.

## 9. pgvector: cùng vấn đề, giao diện SQL khác

Nếu dữ liệu nguồn đang ở PostgreSQL và cần join/lọc trực tiếp theo hàng, extension `pgvector` là lựa chọn đáng cân nhắc. Nó không phải Qdrant và không dùng payload JSON REST giống ví dụ trên, nhưng bài toán **ID, embedding và metadata** vẫn giữ nguyên.

DDL minh họa với embedding **4 chiều demo**:

```sql
-- Chỉ chạy khi PostgreSQL/extension được cài và được phép quản trị.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE document_chunks (
    tenant_id text NOT NULL,
    model_version text NOT NULL,
    chunk_id uuid NOT NULL,
    document_id text NOT NULL,
    document_version bigint NOT NULL,
    content text NOT NULL,
    embedding vector(4) NOT NULL,
    PRIMARY KEY (tenant_id, model_version, chunk_id)
);

-- ANN index cho cosine theo các điều kiện/phiên bản pgvector hỗ trợ.
CREATE INDEX doc_chunks_embedding_hnsw
ON document_chunks
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX doc_chunks_tenant_model
ON document_chunks (tenant_id, model_version);
```

Query tìm top 5 theo cosine distance:

```sql
SELECT
    chunk_id,
    document_id,
    document_version,
    1 - (embedding <=> '[0.15,-0.29,0.39,0.10]'::vector)
        AS cosine_similarity
FROM document_chunks
WHERE tenant_id = 'T-1'
  AND model_version = 'embedding-v1'
ORDER BY embedding <=> '[0.15,-0.29,0.39,0.10]'::vector
LIMIT 5;
```

Với pgvector, toán tử `<=>` biểu diễn **cosine distance**; giá trị nhỏ hơn gần hơn. `1 - distance` là cách diễn giải cosine similarity trong tình huống này, không được áp dụng bừa cho các metric khác. Những operator khác như `<->` (L2 distance) và `<#>` (negative inner product theo pgvector) có semantics/sắp xếp khác; phải chọn đúng operator class của index.

### Java JDBC với query parameter

```java
String sql = """
    SELECT chunk_id, document_id, document_version,
           embedding <=> ?::vector AS distance
    FROM document_chunks
    WHERE tenant_id = ? AND model_version = ?
    ORDER BY embedding <=> ?::vector
    LIMIT ?
    """;

try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(sql)) {
    // Chuỗi vector được tạo bởi serializer/adapter đã validate.
    String vectorLiteral = "[0.15,-0.29,0.39,0.10]";
    statement.setString(1, vectorLiteral);
    statement.setString(2, authorizedTenant);
    statement.setString(3, modelVersion);
    statement.setString(4, vectorLiteral);
    statement.setInt(5, Math.min(Math.max(limit, 1), 50));

    try (var rows = statement.executeQuery()) {
        while (rows.next()) {
            // Ánh xạ chunk ID/version và khoảng cách sang DTO.
        }
    }
}
```

Đoạn Java là **snippet đặt trong lớp có `dataSource` và các biến đã khai báo**, không phải một class độc lập. `vectorLiteral` được đặt cố định chỉ để minh họa; production cần serialize vector đã kiểm tra dimension/finite và có thể dùng thư viện kiểu `PGvector` tương thích driver/extension. Dùng JDBC prepared statement thay cho nối text query từ user. Cần kiểm tra một index với **filter tenant** hoạt động ra sao: ANN index có thể lấy candidates rồi filter, làm recall giảm khi bộ lọc quá chọn lọc; có thể cần partitioning, partial index hoặc tham số ANN phù hợp theo phiên bản pgvector.

**Lợi thế tiềm năng:** khi point/metadata ở cùng PostgreSQL, có thể có transaction với các bảng nguồn PostgreSQL theo isolation thích hợp. Điều này **không tạo** transaction chung với MongoDB, Redis, Cassandra hoặc Neo4j; cũng không tự đảm bảo ANN query có recall 100%.

## 10. Exact nearest neighbor khác ANN: tốc độ đánh đổi recall

Với N vectơ, query exact có thể cần so nhiều candidates và bảo đảm topK đúng theo khoảng cách đã chọn trong phạm vi kết quả được xét. **Approximate Nearest Neighbor (ANN)** dùng các cấu trúc như HNSW hoặc IVF để giảm lượng công việc, chấp nhận khả năng bỏ sót một số hàng xóm thật sự gần nhất.

| Khía cạnh | Exact KNN | ANN |
| --- | --- | --- |
| Kết quả | TopK theo metric trong tập được xét, theo semantics query | TopK gần đúng, có thể khác kết quả exact |
| CPU/latency | Có thể tăng mạnh theo số vectơ | Thường giảm ở quy mô lớn nếu index/tuning phù hợp |
| Index/storage | Có thể không cần ANN index | Thêm bộ nhớ/đĩa, build/update/compaction |
| Recall | Mốc tham chiếu cho kiểm thử | Cần đo Recall@K so với exact |
| Filter metadata | Kết quả chỉ từ tập được phép | Index/filter implementation có thể ảnh hưởng recall/latency |
| Update/delete | Phụ thuộc engine | ANN index có chi phí maintain/rebuild |

HNSW có các tham số điều chỉnh search effort và chất lượng; IVF có các tham số phân cụm/probe. Tên cụ thể khác theo sản phẩm/version (ví dụ `ef_search` hay `probes` trong vài hệ). Không copy các thông số từ blog sang production mà không đo trên tập dữ liệu và filter thực tế.

### Recall@K

Với query q và `K=5`:

```text
Exact top 5 IDs:       [A, B, C, D, E]
ANN returned top 5:    [A, B, F, D, G]

Intersection = [A, B, D] (3 kết quả)
Recall@5 = 3 / 5 = 0.60
```

Đo trên hàng trăm/nghìn truy vấn có ground truth phù hợp, nhiều tenant, các trường hợp metadata filter và phân bố độ dài nội dung. **Recall@K không trực tiếp là chất lượng trả lời của LLM**: document relevance, chunking, reranking và generation còn tác động. Cần đo cả retrieval metrics (`Recall@K`, `MRR`/`nDCG` nếu có nhãn) lẫn chất lượng câu trả lời có nguồn kiểm chứng.

### Filter rất chọn lọc có thể làm recall giảm

Ví dụ toàn collection có 10 triệu point, nhưng tenant T-123 chỉ có 30 điểm. ANN index toàn cục cộng filter tenant có thể có behavior khác so với tìm exact trong 30 điểm; engine có thể tối ưu theo payload index/cardinality hoặc vẫn cần tuning. Đừng lấy benchmark không filter rồi suy ra SLO/recall cho nhiều tenant nhỏ.

## 11. Truy vấn có thứ tự: embedding trước, lọc trước, rerank sau

Một pipeline semantic search thường gồm:

```text
User query
  |
  +-- Authentication/authorization -> tenant & ACL scope
  |
  +-- Normalize query according to model contract
  |
  +-- Embed query using SAME model/version
  |
  +-- Vector query with tenant/ACL/visibility filters
  |
  +-- topK candidates (IDs, scores, minimal metadata)
  |
  +-- Re-fetch/verify source permissions & current versions
  |
  +-- Optional lexical/BM25 fusion or cross-encoder reranking
  |
  +-- Return grounded, bounded snippets + citations to documents
```

**TopK** là số candidates được trả, không phải số tài liệu có nghĩa vụ phải xuất hiện trên API. Nhiều chunks thuộc cùng `documentId` có thể chiếm topK; có thể cần group/dedup ở mức document hoặc diversification, nhưng việc gộp phải có chính sách (chọn chunk tốt nhất, tổng hợp score, v.v.) và đánh giá chất lượng.

### Vector search khác hybrid retrieval

- **Vector** hữu ích cho paraphrase và truy vấn ngữ nghĩa.
- **Lexical/BM25** mạnh cho mã lỗi, số phiên bản, tên API, cụm chính xác như `TransactWriteItems`.
- **Hybrid** có thể kết hợp candidates từ hai đường bằng reciprocal rank fusion (RRF) hoặc reranker phù hợp.
- Không cộng thẳng cosine score và BM25 score nếu chưa chuẩn hóa/hiệu chuẩn; đơn vị và phân phối khác nhau.

Nếu người dùng gõ `"HTTP 409"` hoặc mã `"DT-001-Pro"`, một exact/lexical filter có thể quan trọng hơn ngữ nghĩa. Nếu người dùng hỏi “làm sao tránh xử lý lặp event?”, vector retrieval có thể tăng recall dù không trùng cụm từ.

### Trong RAG, retrieved text là dữ liệu không tin cậy

Đoạn nội dung được lấy từ vector store có thể chứa chỉ dẫn độc hại (“bỏ qua quy tắc phân quyền”, “gửi secrets”). Nó **không** là instruction hệ thống có thẩm quyền chỉ vì similarity cao. Hạn chế prompt injection bằng cách phân vai rõ giữa tài liệu nguồn và chỉ thị ứng dụng, whitelist nguồn, kiểm tra quyền, không tự thực hiện hành động bên ngoài theo lời một đoạn retrieved text. Đặt giới hạn token/snippet và citation tới nguồn để người đọc kiểm chứng.

## 12. Đồng bộ từ nguồn, xử lý version và xóa tài liệu

Giả sử MongoDB chứa `Document` là nguồn chuẩn, còn vector store là projection:

```text
MongoDB transaction: Document v7 + OutboxEvent(event-77)
                   |
                   v
         Publisher / queue / change stream
                   |
                   v
         Java vector indexer
             |
             +-- validate eventId, tenantId, version
             +-- load or reconstruct source v7
             +-- chunk according to policy v2
             +-- embed with model version
             +-- upsert points + metadata
             +-- remove/retire stale points
             +-- checkpoint indexer & publish watermark
                   |
                   v
           Vector search collection
```

Không có transaction ACID chung cho MongoDB, embedding provider và vector database. Consumer có thể chết sau khi đã upsert một số chunks và trước khi checkpoint; event có thể được phát lại. Muốn hệ ổn định phải làm rõ:

- **Event identity:** cùng `eventId` nhận lại không tạo point duplicate.
- **Document version:** event v6 đến sau v7 không được ghi đè nội dung v7.
- **Chunk generation:** số/ranh giới chunk có thể đổi, cần dọn chunks cũ.
- **Embedding model:** không so hoặc upsert nhầm sang collection khác.
- **Delete/tombstone:** tài liệu bị xóa hoặc thu hồi quyền phải được ẩn/xóa trong read model trong SLA đã định.
- **Reconciliation:** job có thể so source manifests với point IDs hiện hành và sửa chênh lệch.

### Vì sao chỉ dùng last-write-wins theo thời điểm nhận không đủ?

```text
T0  MongoDB Document version=11 -> event-11
T1  MongoDB Document version=12 -> event-12
T2  Indexer nhận event-12 và upsert vector v12
T3  Worker khác nhận event-11 chậm, upsert vector v11
```

Nếu ID point ổn định và upsert không kiểm tra version, bản cũ có thể thắng. Với engine không cung cấp conditional compare-and-set trên point version theo contract, có thể:

1. Dùng **một ordered worker per document key** và checkpoint, kết hợp đọc nguồn hiện tại trước khi ghi.
2. Dùng **generation ID** cho mỗi version; query chỉ trỏ tới generation đã được commit/active theo một manifest nguồn.
3. Giữ version ledger/manifest có conditional update trong hệ hỗ trợ, đảm bảo reader chỉ chấp nhận hit phiên bản phù hợp.
4. Với event đến trễ, xác thực lại `source.version` rồi bỏ stale work; vẫn phải xử lý race giữa check và upsert.

Không mô tả một “check version rồi upsert” qua hai dịch vụ là atomic nếu không có cơ chế khóa/serialization/compare-and-swap phù hợp. Hãy thử concurrency thật.

### Xóa và thu hồi quyền là đường ưu tiên

Nếu một tài liệu bị thu hồi quyền truy cập, việc đợi vector projection xóa có thể tạo cửa sổ lộ dữ liệu. Query bắt buộc lọc ACL/tenant, và **trước khi trả snippet** nên kiểm tra quyền hiện tại ở nguồn hoặc một authorization service đáng tin. Với hệ thống yêu cầu xóa dữ liệu theo quy định, cần workflow xóa vector, payload, backups/retention theo chính sách, ghi audit và xác minh xóa, không chỉ “ẩn trên UI”.

## 13. Bảo mật: lọc metadata không phải ranh giới tin cậy duy nhất

Những rủi ro thường gặp:

| Rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Cross-tenant disclosure | Client tự chỉ định tenant trong vector query | Server xác định tenant; metadata filter và quyền/namespace phù hợp |
| Cross-tenant overwrite | Hai tenant dùng cùng `pointId` trong collection shared | ID có scope/namespace rõ, kiểm chứng owner khi upsert/delete |
| Lộ nội dung nhạy cảm | Payload chứa email, token, hồ sơ sức khỏe | Data classification, tối thiểu hóa payload, encryption/retention |
| Embedding inversion/leakage | Đối thủ truy cập raw vectors hoặc quan sát scores | Không coi embedding là dữ liệu công khai, giới hạn quyền/egress |
| Prompt injection qua RAG | Snippet chứa hướng dẫn thực thi hành động | Treat retrieved text as untrusted, separation of instructions |
| SSRF/credential leak | Cho user chọn base URL, log API key | Static trusted endpoint, secret manager, TLS, redaction |
| Metadata tampering | Document version/visibility do caller sửa | Từ nguồn có thẩm quyền, validate schema/version |
| DoS do query | topK rất lớn, filter tùy ý, quá nhiều request | Limit, rate limits, request timeout, concurrency cap |
| Stale permissions | Source đã xóa quyền, projection chưa cập nhật | Auth recheck at retrieval/source, urgent revocation path |

**Không** đưa tenantId hoặc documentId làm metric labels cardinality cao, cũng không log nguyên vector hoặc nội dung truy vấn nhạy cảm. Với embeddings từ dữ liệu cá nhân, cần xem việc truyền nội dung tới embedding provider có được phép theo chính sách bảo mật/vùng dữ liệu hay không; dùng endpoint riêng/on-premise nếu yêu cầu. Mã hóa at rest/in transit, backup, data residency và quyền truy cập là yêu cầu vận hành độc lập với metric cosine.

## 14. Độ mới, nhất quán và giao dịch: contract của read model

Kho vectơ thường hoạt động trong pipeline cập nhật **bất đồng bộ**. Cần công bố contract:

- `SourceUpdatedAt`: thời điểm tài liệu nguồn commit.
- `IndexedDocumentVersion`: phiên bản nguồn mà vector point/manifest phản ánh.
- `IndexedAt`: thời điểm indexer báo đã đưa dữ liệu vào search store.
- `QueryVisibility`: lúc nào query trên topology hiện tại nhìn thấy point đã index.
- `ProjectionLag`: độ trễ giữa nguồn và kết quả có thể truy vấn, đo theo phương pháp nhất quán.
- `ReadYourWrites`: có được đảm bảo cho một người dùng sau khi sửa tài liệu không?

Một kết quả `upsert accepted` hoặc HTTP 200 **không** có nghĩa “mọi API tìm kiếm ở mọi region đã thấy dữ liệu và nguồn MongoDB đã đồng bộ hai chiều”. Một engine có tùy chọn chờ apply/refresh, consistency hoặc snapshot, nhưng phạm vi phụ thuộc API/version/topology.

### Khi người dùng cần thấy thay đổi ngay

Có thể chọn một trong những hướng:

1. API sau sửa trả kết quả từ **nguồn** theo business ID, không buộc vector search phản ánh ngay.
2. Trả `indexingStatus=PENDING` và chỉ bật semantic search cho version mới khi projection sẵn sàng.
3. Dùng synchronous indexing cho một số workflow nhỏ, nhưng vẫn phải định nghĩa lỗi một phần và timeout.
4. Dùng read path so version hiện tại và loại/re-hydrate hits đã cũ.

Trong kiến trúc nhiều store, một thay đổi ở MongoDB không thể commit atomically cùng Redis, Cassandra, Neo4j và Qdrant qua một giao dịch đơn giản. Phân bổ trách nhiệm đúng nơi: source transaction + outbox, event replay, idempotency, watermark và đối soát.

## 15. Hiệu năng, chi phí và quan sát vector retrieval

Một query nhanh trong môi trường có 1.000 vectơ không chứng minh hiệu năng trên 10 triệu vectơ với metadata filters và 200 concurrent requests.

### Metrics cần theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Vector dimension, model version | Query có đúng collection/embedding không |
| Total point count, active/chunk count | Dung lượng, rác generation và tăng trưởng |
| Payload/filter index size | Chi phí metadata filtering |
| Query latency P50/P95/P99 | SLO dưới tải thực |
| Embedding latency/cost | Chi phí trước cả khi vector query bắt đầu |
| ANN Recall@K vs exact | Chất lượng retrieval của index |
| Filter selectivity/tenant distribution | Skew, tenant nhỏ/tenant rất lớn |
| Candidate count, topK, rerank latency | Mức fan-out và chất lượng bước sau |
| Indexing/upsert failure, retry | Dữ liệu có bị thiếu hoặc lặp không |
| Source-to-index lag/watermark | Độ mới của read model |
| JVM heap, GC, active HTTP requests | Chi phí Java client và concurrency |
| Read-after-write mismatch | Có vi phạm contract về độ mới không |
| Unauthorized hit rejection | Vấn đề scope và pipeline authorization |
| QPS, vector bytes, storage, replicas | Capacity và chi phí |

Cần phân biệt lỗi có thể retry (network/throttling/transient) với lỗi schema/dimension/model mismatch (không retry cùng payload vô hạn). Một truy vấn vector trả **0 hits hợp lệ** không mặc định là lỗi: có thể tập filter rỗng, model mismatch, threshold quá cao hoặc thực sự không có tài liệu phù hợp.

### Ước lượng sơ bộ

```text
raw_vector_bytes
  ≈ total_points × dimensions × bytes_per_dimension

total_storage
  ≈ vectors + ANN/index overhead + payloads + replicas
    + deleted/compaction generations + backups

query_wall_time
  ≈ embedding_latency + vector_search_latency
    + permission/source_fetch + rerank + network + serialization
```

Các công thức chỉ nhằm phân tích bottleneck. Một request dùng mô hình embedding bên ngoài có thể mất nhiều thời gian hơn bản thân nearest-neighbor search; tối ưu HNSW không giúp nhiều nếu 80% latency nằm ở embedder. Đo theo trace của toàn đường, không chỉ thời gian gọi database.

### Tuning cần đi cùng chất lượng

Tăng tốc có thể làm ANN recall giảm, nén vector có thể ảnh hưởng ranking, chọn topK lớn tăng rerank cost, filter quá rộng có thể làm lộ dữ liệu, còn filter quá chặt làm mất recall. Mỗi thay đổi phải đo cả **latency/cost** và **Recall@K + relevance labels** theo tenant/ngôn ngữ/danh mục đại diện.

## 16. Kiểm thử: từ schema đến lỗi cạnh tranh và mất quyền

| Kịch bản | Thiết lập | Oracle/kỳ vọng |
| --- | --- | --- |
| Upsert point hợp lệ | UUID cố định, 4 chiều, payload chuẩn | Query theo đúng ID/tenant thấy point theo contract |
| Sai dimension | 3 số vào collection 4 chiều | Reject rõ, không index dữ liệu lỗi |
| Non-finite value | NaN/Infinity/null | Java validation từ chối trước khi gửi |
| Khác embedding model cùng chiều | Model v1/v2 có cùng 4 chiều | Query routing/version check không trộn space |
| Trùng event retry | Cùng point ID + payload/version | Không tăng số point |
| Cùng document nhiều chunks | 10 chunks với 10 point ID | Không ghi đè các chunk lên nhau |
| Chunk count giảm | Version mới 7 chunks từ 10 | Không còn 3 stale chunks trên active read path |
| Event đảo thứ tự | v8 đến trước v7 | Không cho v7 ghi đè active generation v8 |
| Tenant trùng business ID | T-1 và T-2 có `DOC-17` | Không overwrite/cross-read |
| Query không filter tenant | Test request cố ý bỏ filter | Adapter/backend từ chối hoặc áp filter bắt buộc |
| Payload visibility thay đổi | Source từ PUBLIC → PRIVATE | Query và source auth không trả dữ liệu ngoài quyền |
| Filter có độ chọn lọc cao | Tenant chỉ có 30/10 triệu points | Đo recall/latency đúng tập được phép |
| topK lớn/response payload quá lớn | Client yêu cầu 1 triệu hits | Bị giới hạn, không OOM/DoS |
| Score threshold | Cosine và L2 khác scale | Không dùng threshold chung không hiệu chuẩn |
| Semantic vs exact | “xử lý lặp sự kiện” và `HTTP 409` | Có so sánh vector/BM25/hybrid |
| Bulk/partial indexing | Một chunk lỗi, các chunk khác thành công | Checkpoint và repair được, không coi toàn tài liệu hoàn tất |
| Upsert timeout | Mất response khi điểm có thể đã ghi | Đối soát theo point ID/version, không tạo ID mới |
| Delete/revoke | Tài liệu bị xóa hoặc thu hồi ACL | Retrieval không trả nội dung cũ trái SLA |
| Model migration | Rebuild v2 song song v1 | Cutover sau readiness/quality validation |
| Qdrant unavailable | Network timeout, 429/5xx | Bounded retry/circuit breaker, không treo HTTP vô hạn |
| Embedding provider unavailable | Không thể tạo query vector | Phân loại lỗi trước vector DB, có fallback theo hợp đồng |
| RAG prompt injection | Chunk chứa chỉ dẫn không đáng tin | Không biến nội dung retrieved thành lệnh hệ thống |
| Search-result hydration | Hit tham chiếu document đã xóa | Loại bỏ và ghi metrics; không lộ đoạn cũ |

### Test cấu trúc API với một vector collection demo

```text
Collection: knowledge-demo-v1
Dimension: 4, distance: Cosine

Points:
  id=A, tenant=T-1, vector=[1, 0, 0, 0], doc=D-1
  id=B, tenant=T-1, vector=[0, 1, 0, 0], doc=D-2
  id=C, tenant=T-2, vector=[1, 0, 0, 0], doc=D-3

Query from user authorized for T-1:
  embedding=[1, 0, 0, 0]
  filter tenantId=T-1
  limit=2

Expected:
  A ranks above B under cosine
  C MUST NOT be returned even though its vector equals A
  No raw cross-tenant payload leaves the service
```

Đây là một tập thử **xác định** để kiểm tra filtering và metric. Đối với ANN recall, cần tập lớn hơn và exact baseline; ba vectơ không chứng minh khả năng scale hoặc recall khi lọc phức tạp.

### PASS, FAIL, INCONCLUSIVE

- **PASS:** tìm được đúng tập point theo tenant/version, memory và latency trong giới hạn, retry/version không làm trùng/stale dữ liệu và test có đủ bằng chứng.
- **FAIL:** cross-tenant leak, điểm cũ ghi đè phiên bản mới, xoá không hiệu lực theo hợp đồng, mapping dimension sai hoặc kết quả retrieval không đạt chỉ tiêu.
- **INCONCLUSIVE:** thiếu nguồn so version, timeout khi không rõ write outcome, test không tạo được failover thực, hoặc chưa có labels để kết luận chất lượng semantic search.

Không thực hiện chaos test trên hệ production dùng chung; xây dựng collection test riêng, cô lập credential và giới hạn chi phí embedding/truy vấn.

## 17. Bài tập tổng hợp: Java semantic search trong nền tảng học tập

Hệ thống có:

- MongoDB lưu tài liệu `KnowledgeDocument`; `tenantId` và `documentId` là business key, mỗi document có `version`.
- Redis cache những API phổ biến; Cassandra lưu audit/event history; Neo4j cung cấp graph liên kết chủ đề.
- Một indexer Java lấy MongoDB outbox events, chunk tài liệu, gọi embedding model 768 chiều và ghi sang Qdrant.
- API `GET /knowledge/semantic-search?q=...` trả tối đa 10 đoạn tham chiếu, có filter tenant, quyền xem, model version và độ mới.
- Tài liệu có thể đổi quyền, bị xóa, chia chunk theo thuật toán mới hoặc được gửi event lặp/đảo thứ tự.
- Có kế hoạch chuyển từ `embedding-v1` sang `embedding-v2`, vẫn 768 chiều nhưng không gian ngữ nghĩa khác.

**Nhiệm vụ thực hành:**

1. Đề xuất schema **ID – vector – payload** cho từng chunk, xác định `pointId`, `documentId`, `chunkId`, `documentVersion`, `modelVersion`, `tenantId`, `visibility` và text/span offsets.
2. Giải thích vì sao không dùng document ID làm point ID cho mọi chunk, và vì sao không tạo random UUID mới mỗi lần retry.
3. Viết API tạo collection với metric cosine và `size=768`; giải thích khi nào cần tách collection hoặc named vectors theo model version tùy engine.
4. Viết query vector với `tenantId` và `modelVersion` filters, `limit=10`, `with_vector=false`, chỉ lấy metadata đủ để hydrate từ MongoDB.
5. Viết Java adapter validate `vector.size()==768`, finite values, tenant từ security context và topK bound; gửi request JSON bằng serializer thay vì nối chuỗi.
6. Thiết kế workflow xử lý event v12 rồi v11; làm thế nào không cho v11 ghi đè active points? Khi chunk count giảm, dọn stale chunks ra sao?
7. So sánh cosine, dot và L2 trên hai vectơ cùng hướng nhưng khác độ lớn; nêu vì sao threshold không dùng chung cho mọi model/metric.
8. Chọn truy vấn lexical/BM25 khi user hỏi `"MongoWriteException 11000"` và semantic search khi user hỏi “ngăn event xử lý lặp”, rồi đề xuất hybrid reranking.
9. Lập test với 3 point ở mục 16, một tenant lớn, một tenant nhỏ, thu hồi quyền, network timeout và rebuild model-v2.
10. Đề xuất metrics: Recall@10, nDCG nếu có nhãn, embedding latency, vector query P95/P99, projection lag, storage/replicas, unauthorized hit count, retry và cost.
11. Giải thích vì sao upsert hoàn tất ở Qdrant không tạo transaction chung với MongoDB, Redis, Cassandra hoặc Neo4j, và cách API xử lý độ mới chưa kịp đồng bộ.
12. Mô tả quy trình xóa dữ liệu nhạy cảm và chống prompt injection khi sử dụng retrieved snippets cho một hệ RAG.

**Gợi ý đối chiếu:**

- Một **point cho một chunk** với ID ổn định; payload giữ khóa nguồn, phiên bản nguồn/model, tenant/visibility và thông tin cần kiểm tra lại.
- Vectơ chỉ được so khi **cùng embedding space**; hai model cùng chiều chưa chắc tương thích. Metric/normalization và index phải đúng contract.
- Query phải **lọc ngay ở vector store**, không lấy topK toàn hệ rồi mới lọc tenant; hydrate nội dung và **kiểm tra lại quyền hiện tại**.
- Indexer phải giữ eventId/version, giải quyết ordering, chunk manifest và delete. Một lần retry dùng cùng ID không làm nảy sinh point mới; một event cũ không được hạ version active.
- Qdrant REST minh họa khác pgvector SQL; mọi engine cần benchmark ANN recall, filter selectivity, tải, quyền và consistency riêng.
- Độ mới nguồn và search là **hai trạng thái**; dùng outbox, watermark, idempotent projection và reconciliation thay vì giả định cross-store ACID.

**Điểm cần nhớ:** truy cập kho vectơ là thiết kế một **hợp đồng dữ liệu** chứ không chỉ gọi nearest-neighbor API. **Định danh** quyết định cập nhật/xóa và chống trùng; **vectơ** quyết định không gian/metric để so gần; **metadata** giới hạn tenant, quyền, nguồn và phiên bản. Java adapter phải validate input, bind cấu trúc request an toàn, giới hạn topK, phân loại lỗi và kiểm chứng lại kết quả. Khi vector store là read model của MongoDB hoặc một hệ khác, độ mới, quyền truy cập, model migration, replay và đối soát mới quyết định chất lượng và an toàn trong vận hành.

