# Kho tìm kiếm, chuỗi thời gian và vectơ trong bức tranh truy cập dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt bài toán tìm kiếm toàn văn, phân tích chuỗi thời gian và truy vấn tương đồng vectơ với các thao tác CRUD thông thường.
- Giải thích vì sao mỗi loại kho dữ liệu có cấu trúc chỉ mục, cách ghi và cách đọc khác nhau; nhận ra khi nào cơ sở dữ liệu chính đã đủ và khi nào cần một kho chuyên biệt.
- Phác thảo luồng tích hợp từ ứng dụng Java đến kho tìm kiếm, kho chuỗi thời gian hoặc kho vectơ, bao gồm đồng bộ dữ liệu, kiểm soát quyền và xử lý lỗi.
- Đánh giá những đánh đổi về độ trễ, độ mới của dữ liệu, độ chính xác của kết quả, khả năng mở rộng và chi phí vận hành.

## 1. Vì sao cần nhìn xa hơn document, key-value, wide-column và graph?

Trong hệ thống Java, **MongoDB** thường được cân nhắc cho document; **Redis** cho key-value hoặc cấu trúc dữ liệu truy cập nhanh; **Cassandra** cho luồng ghi phân tán và truy vấn theo khóa đã thiết kế; **Neo4j** cho quan hệ và phép duyệt đồ thị. Đây là những mô hình rất hữu ích, nhưng không phải mọi câu hỏi đều được giải tốt chỉ bằng truy vấn theo khóa, thuộc tính hay cạnh.

Hãy xét ba yêu cầu:

1. Người dùng gõ “tai nghe chống ồn không dây” và muốn tìm sản phẩm phù hợp dù tên sản phẩm không trùng nguyên văn câu tìm kiếm.
2. Nhân viên vận hành muốn xem nhiệt độ trung bình của một cảm biến theo từng giờ trong 30 ngày.
3. Trợ lý tri thức cần tìm các đoạn tài liệu có **ý nghĩa gần** với câu hỏi “Làm thế nào khôi phục kết nối khi Redis bị gián đoạn?”, ngay cả khi các đoạn đó dùng từ khác.

Yêu cầu thứ nhất thiên về **tìm kiếm văn bản**; yêu cầu thứ hai thiên về **chuỗi thời gian**; yêu cầu thứ ba thiên về **tương đồng ngữ nghĩa qua vectơ**. Cả ba đều có thể cùng xuất hiện trong một hệ thống, thậm chí bên cạnh cùng một cơ sở dữ liệu giao dịch.

| Góc nhìn | Kho tìm kiếm (search) | Kho chuỗi thời gian (time series) | Kho vectơ (vector) |
| --- | --- | --- | --- |
| Câu hỏi điển hình | “Tài liệu nào khớp từ khóa và bộ lọc?” | “Giá trị biến đổi ra sao trong khoảng thời gian?” | “Đối tượng nào có nội dung tương tự nhất?” |
| Đơn vị truy cập | Tài liệu đã lập chỉ mục | Điểm đo hoặc sự kiện gắn thời điểm | Vectơ biểu diễn đối tượng hoặc đoạn nội dung |
| Cấu trúc nổi bật | Inverted index, bộ phân tích từ, chỉ mục lọc | Chỉ mục thời gian, phân vùng, nén, tổng hợp theo cửa sổ | Chỉ mục lân cận gần đúng (ANN), ví dụ HNSW |
| Truy vấn chủ đạo | Match, phrase, filter, relevance ranking | Time-range, aggregation, downsampling | Nearest neighbors, top-k, metadata filter |
| Ví dụ công nghệ | Elasticsearch, OpenSearch; khả năng search của MongoDB/Redis | InfluxDB, TimescaleDB, MongoDB time-series collections | Qdrant, Milvus, các khả năng vector search của Redis/MongoDB/Neo4j |
| Vấn đề cần đo | Độ liên quan, độ mới của chỉ mục, p95 truy vấn | Tốc độ ghi, chi phí lưu giữ, thời gian quét theo khoảng | Recall@k, p95, chi phí embedding và bộ nhớ |

**Lưu ý về cách phân loại:** “Search”, “time series” và “vector” mô tả **kiểu tải công việc và khả năng truy cập**, không nhất thiết là ba họ cơ sở dữ liệu tách biệt. Một sản phẩm có thể hỗ trợ nhiều kiểu cùng lúc. Ví dụ, TimescaleDB xây trên PostgreSQL (hệ quan hệ), còn MongoDB và Redis có thể bổ sung khả năng tìm kiếm ngoài vai trò document hoặc key-value. Vì vậy, cần chọn dựa trên truy vấn và ràng buộc vận hành, thay vì dựa duy nhất vào nhãn “NoSQL”.

## 2. Kho tìm kiếm: tối ưu việc tìm tài liệu và xếp hạng kết quả

### 2.1. Inverted index khác gì chỉ mục theo khóa?

Chỉ mục B-tree thông thường rất phù hợp cho điều kiện dạng `product_id = ...`, so sánh hoặc sắp xếp theo một trường. Khi người dùng tìm nhiều từ trong mô tả tự do, kho tìm kiếm thường dùng **inverted index**: với mỗi từ đã được xử lý, chỉ mục ghi lại danh sách tài liệu chứa từ đó.

Ví dụ sau bước tách từ (chỉ mang tính minh họa):

```text
Tài liệu P1: "tai nghe bluetooth chống ồn"
Tài liệu P2: "tai nghe có dây"

"tai"       -> [P1, P2]
"nghe"      -> [P1, P2]
"bluetooth" -> [P1]
"chống"     -> [P1]
"ồn"        -> [P1]
```

Thực tế, quá trình **analysis** có thể chuẩn hóa chữ hoa/thường, tách token, xử lý dấu, từ đồng nghĩa hoặc cấu trúc ngôn ngữ. Các cấu hình này ảnh hưởng trực tiếp đến khả năng tìm tiếng Việt; không nên giả định mọi engine đều tách từ tiếng Việt chính xác khi chỉ dùng cấu hình mặc định.

Engine tìm kiếm còn thường dùng một phương pháp chấm điểm độ liên quan như **BM25**, kết hợp các tín hiệu như tần suất từ trong tài liệu và mức độ hiếm của từ trong tập tài liệu. Kết quả vừa cần *khớp* vừa cần được *xếp hạng*. Điều này khác với truy vấn `WHERE` chỉ nhằm xác định những bản ghi thỏa điều kiện.

### 2.2. Phân biệt trường `text` và trường lọc chính xác

Giả sử mỗi sản phẩm có dữ liệu nguồn:

```json
{
  "id": "p-101",
  "tenantId": "shop-a",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1290000,
  "inStock": true
}
```

Khi lập chỉ mục, `name` thường là trường `text` để tìm theo từ; `tenantId` và `category` nên là trường dạng `keyword` để lọc chính xác; `price` là số để lọc khoảng; `inStock` là boolean. Ví dụ yêu cầu tìm kiếm theo cú pháp Elasticsearch/OpenSearch DSL (giả sử mapping đã được tạo phù hợp):

```http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe chống ồn" } }
      ],
      "filter": [
        { "term": { "tenantId": "shop-a" } },
        { "term": { "inStock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "size": 10
}
```

Ở đây, `must` phục vụ tìm văn bản có tính đến điểm liên quan, còn `filter` phục vụ điều kiện chính xác, đặc biệt là **ranh giới tenant**. Muốn tìm đúng cụm từ theo thứ tự, cần cân nhắc `match_phrase`; muốn tìm tiền tố, gõ dở, gần đúng hoặc từ đồng nghĩa, cần thiết kế analyzer, tokenizer và loại truy vấn phù hợp. Không nên áp dụng wildcard trên mọi bản ghi rồi mặc nhiên coi đó là một thiết kế tìm kiếm tốt.

### 2.3. Vị trí của search trong kiến trúc ghi/đọc

Trong ứng dụng bán hàng, MongoDB hoặc một cơ sở dữ liệu giao dịch có thể vẫn giữ bản ghi sản phẩm chuẩn; search index đóng vai trò **mô hình đọc được xây riêng**. Quy trình điển hình:

1. Java API ghi thay đổi sản phẩm vào kho dữ liệu nguồn.
2. Hệ thống phát sự kiện thay đổi bằng **transactional outbox** hoặc **change data capture (CDC)** phù hợp với nguồn dữ liệu.
3. Worker lập chỉ mục chuyển dữ liệu sang dạng phục vụ tìm kiếm, sau đó `upsert` vào search index theo ID ổn định.
4. API tìm kiếm đọc từ index và có thể lấy thêm chi tiết mới nhất từ kho nguồn khi nghiệp vụ cần tính chính xác cao.

```mermaid
flowchart LR
    API[Java API] -->|Ghi dữ liệu| DB[(Kho dữ liệu nguồn)]
    DB -->|Outbox / CDC| Worker[Indexer worker]
    Worker -->|Upsert / delete| Index[(Search index)]
    Client[Người tìm kiếm] -->|Từ khóa + bộ lọc| SearchAPI[Search API]
    SearchAPI --> Index
```

**Hệ quả nhất quán:** thao tác ghi thành công ở kho nguồn không bảo đảm kết quả xuất hiện ngay trong search index. Việc làm mới chỉ mục, độ trễ hàng đợi và lỗi indexer tạo ra **độ trễ đồng bộ (indexing lag)**. Do đó, chức năng tra cứu toàn văn thường chấp nhận mức độ nhất quán cuối cùng (*eventual consistency*); màn hình thanh toán hoặc kiểm tra tồn kho cần tham chiếu nguồn dữ liệu có thẩm quyền.

Những quyết định vận hành phải được nêu rõ: khóa tài liệu và version để xử lý sự kiện lặp/đảo thứ tự, xóa khỏi index khi dữ liệu nguồn bị xóa, hàng đợi lỗi (dead-letter queue), cơ chế rebuild toàn bộ chỉ mục và chuyển alias sang phiên bản index mới khi đổi mapping.

## 3. Kho chuỗi thời gian: tối ưu dòng đo và phép tính theo thời điểm

### 3.1. Mô hình dữ liệu thời gian

Một bản ghi đo thường có bốn nhóm thông tin:

- **Timestamp:** thời điểm phép đo thực sự xảy ra (`event time`); nên lưu bằng thời gian có mốc rõ ràng, phổ biến là UTC.
- **Tags/metadata:** nguồn hoặc nhóm đo, ví dụ `tenantId`, `deviceId`, `site`; dùng để lọc và phân nhóm.
- **Fields:** giá trị đo như nhiệt độ, áp suất, số request, độ trễ.
- **ID sự kiện/nguồn:** hỗ trợ phát hiện bản ghi lặp nếu quá trình nhận dữ liệu có thể gửi lại.

Ví dụ điểm đo:

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "meta": {
    "tenantId": "factory-a",
    "deviceId": "pump-07",
    "site": "line-2"
  },
  "temperatureC": 42.6,
  "vibrationMmS": 2.1,
  "eventId": "reading-1001"
}
```

Khác với một bản ghi khách hàng cần cập nhật nhiều lần, dòng đo có xu hướng **ghi thêm liên tục**, đọc theo **cửa sổ thời gian**, rồi tính trung bình, min/max, số lượng hoặc percentile. Một số hệ thống còn cần trả lời “giá trị mới nhất của cảm biến X là gì?”. Kiến trúc lưu giữ thường có nhiều mức phân giải: dữ liệu thô trong thời gian ngắn, dữ liệu đã gộp theo phút/giờ trong thời gian dài.

### 3.2. Các thao tác cốt lõi

| Thao tác | Ví dụ | Điểm cần thiết kế |
| --- | --- | --- |
| Ghi liên tiếp | 20.000 điểm đo/giây | Batch, kích thước ghi, backpressure, khả năng ghi lại |
| Lọc theo khoảng | Tất cả phép đo của `pump-07` trong 24 giờ | Tổ chức phân vùng theo thời gian và khóa nguồn |
| Tổng hợp | Trung bình nhiệt độ theo giờ | Time-bucketing, pre-aggregation, xử lý điểm thiếu |
| Lấy điểm mới nhất | Trạng thái vừa ghi của thiết bị | Chỉ mục/đường đọc tối ưu riêng; có thể cache |
| Lưu giữ và xóa | Thô 30 ngày, tổng hợp 1 năm | Retention, TTL, downsampling, yêu cầu lưu trữ |

Đối với dữ liệu có hàng triệu `deviceId` hoặc một tag gần như khác nhau ở mỗi điểm đo (chẳng hạn `requestId`), **cardinality** có thể làm nở chỉ mục và tăng mạnh chi phí bộ nhớ. Cần đánh giá tag nào thật sự phục vụ truy vấn và tag nào chỉ nên để trong phần dữ liệu hay nhật ký liên quan.

### 3.3. Ví dụ với MongoDB time-series collection

MongoDB hỗ trợ time-series collections, phù hợp để minh họa rằng một hệ document cũng có thể lưu chuỗi thời gian chuyên biệt. Ví dụ trên `mongosh`:

```javascript
db.createCollection("device_measurements", {
  timeseries: {
    timeField: "timestamp",
    metaField: "meta",
    granularity: "seconds"
  },
  expireAfterSeconds: 30 * 24 * 60 * 60
});

db.device_measurements.insertOne({
  timestamp: ISODate("2026-11-29T08:00:00Z"),
  meta: {
    tenantId: "factory-a",
    deviceId: "pump-07",
    site: "line-2"
  },
  temperatureC: 42.6,
  vibrationMmS: 2.1,
  eventId: "reading-1001"
});

db.device_measurements.aggregate([
  {
    $match: {
      "meta.tenantId": "factory-a",
      "meta.deviceId": "pump-07",
      timestamp: {
        $gte: ISODate("2026-11-29T00:00:00Z"),
        $lt: ISODate("2026-11-30T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: { $dateTrunc: { date: "$timestamp", unit: "hour" } },
      avgTemperatureC: { $avg: "$temperatureC" },
      samples: { $sum: 1 }
    }
  },
  { $sort: { _id: 1 } }
]);
```

Kết quả là các nhóm theo giờ kèm nhiệt độ trung bình và số điểm đo trong mỗi nhóm. `expireAfterSeconds` đặt chính sách lưu giữ, nhưng việc xóa do TTL thực hiện bất đồng bộ: không được xem đó là lời hứa xóa chính xác ngay tại giây hết hạn. Cách tạo collection, khả năng lập chỉ mục và giới hạn cập nhật tùy phiên bản MongoDB; cần kiểm tra tài liệu của phiên bản triển khai trước khi đưa vào sản xuất.

### 3.4. Những sai lệch thường gặp trong dữ liệu thời gian

- **Event time khác ingestion time:** thiết bị mất mạng có thể gửi phép đo cũ sau nhiều giờ. Cần quy định cách tính cửa sổ, chấp nhận dữ liệu đến muộn và tái tính kết quả tổng hợp.
- **Thiếu điểm đo không đồng nghĩa giá trị bằng 0:** trung bình số đo quan sát được có thể khác trung bình theo thời gian nếu khoảng lấy mẫu không đều.
- **Gửi lại tạo trùng lặp:** hệ thống nhận ít nhất một lần (*at-least-once*) cần chiến lược khử trùng phù hợp. Không giả định mọi time-series collection hỗ trợ ràng buộc duy nhất theo `eventId`.
- **Số lượng tag và thời hạn lưu giữ là quyết định kiến trúc:** chọn sai có thể khiến chi phí lớn hơn nhiều so với dữ liệu nghiệp vụ chính.

InfluxDB là một lựa chọn hướng time series; TimescaleDB phù hợp khi muốn khai thác thêm SQL/PostgreSQL; Cassandra có thể lưu chuỗi thời gian hiệu quả khi partition key, clustering key và cách giới hạn kích thước phân vùng được thiết kế theo truy vấn. Những công nghệ này khác nhau về mô hình truy cập, giao dịch và phương thức quản trị; cùng lưu được timestamp không có nghĩa là chúng vận hành giống nhau.

## 4. Kho vectơ: tìm theo ý nghĩa và độ tương tự

### 4.1. Từ văn bản đến embedding

Một mô hình embedding biến văn bản, hình ảnh hoặc đối tượng khác thành một vectơ số có số chiều cố định. Hai nội dung liên quan về ngữ nghĩa có thể tạo ra các vectơ gần nhau theo một độ đo được chọn:

```text
"Cách xử lý timeout khi gọi Redis"
                |
                v
      Embedding model phiên bản M
                |
                v
       [0.12, -0.08, 0.31, ...]
                |
                v
        Vector index / top-k
```

Độ gần có thể được tính bằng **cosine similarity**, **dot product** hoặc **Euclidean distance**. Không thể lấy điểm số từ các hệ, metric hoặc mô hình khác nhau rồi so sánh trực tiếp nếu chưa biết cách chuẩn hóa. Để trả lời nhanh trong tập hàng triệu vectơ, kho chuyên biệt thường dùng kỹ thuật tìm lân cận **gần đúng** (*approximate nearest neighbor*, ANN), chẳng hạn HNSW; đánh đổi là tốc độ và chi phí tài nguyên để đạt độ bao phủ kết quả (*recall*) mong muốn.

### 4.2. Pipeline nạp và truy vấn

Giả sử hệ thống có tài liệu hướng dẫn nội bộ và muốn tìm các đoạn liên quan đến câu hỏi của người dùng:

1. Trích xuất nội dung, làm sạch và chia tài liệu thành các đoạn (*chunks*) có thể tra cứu.
2. Tạo embedding cho từng đoạn bằng **cùng một mô hình và cấu hình** đã chọn; lưu `documentId`, `chunkId`, `tenantId`, phiên bản mô hình và metadata phân quyền.
3. Upsert embedding cùng metadata vào vector index; bảo đảm khi tài liệu bị thay đổi hoặc xóa, các đoạn tương ứng cũng được cập nhật hoặc xóa.
4. Khi truy vấn, tạo embedding cho câu hỏi bằng mô hình tương thích, lọc dữ liệu được phép xem, rồi lấy `top-k` đoạn gần nhất.
5. Nếu dùng để sinh câu trả lời, thường cần **rerank**, kiểm tra quyền truy cập và cung cấp nguồn trích dẫn cho mô hình sinh văn bản. Kho vectơ chỉ thực hiện truy xuất ứng viên; nó không xác minh sự thật thay cho ứng dụng.

Ví dụ HTTP API của **Qdrant** dưới đây dùng vectơ **4 chiều chỉ để minh họa định dạng**. Embedding thực tế thường có số chiều lớn hơn; số chiều collection phải khớp hoàn toàn với mô hình đang dùng.

```http
PUT /collections/knowledge_chunks
Content-Type: application/json

{
  "vectors": { "size": 4, "distance": "Cosine" }
}
```

```http
PUT /collections/knowledge_chunks/points?wait=true
Content-Type: application/json

{
  "points": [
    {
      "id": 1001,
      "vector": [0.12, -0.08, 0.31, 0.15],
      "payload": {
        "tenantId": "team-a",
        "documentId": "runbook-redis",
        "chunkId": "runbook-redis#3",
        "text": "Khi Redis mất kết nối, thử lại có giới hạn..."
      }
    }
  ]
}
```

```http
POST /collections/knowledge_chunks/points/query
Content-Type: application/json

{
  "query": [0.10, -0.07, 0.28, 0.14],
  "filter": {
    "must": [
      { "key": "tenantId", "match": { "value": "team-a" } }
    ]
  },
  "limit": 5,
  "with_payload": true
}
```

Trong ví dụ, `tenantId` phải được lấy từ ngữ cảnh xác thực trên server; không tin giá trị tenant mà client tự gửi. Với tài liệu có quyền truy cập chi tiết hơn tenant, bộ lọc cũng phải phản ánh quyền đó; nên tái kiểm tra quyền trước khi trả nội dung. Việc tạo payload index cho các trường lọc thường cần được cân nhắc theo khối lượng dữ liệu và cách truy vấn.

### 4.3. Tìm kiếm vectơ không thay thế hoàn toàn tìm kiếm từ khóa

Người dùng tìm **mã lỗi `ERR-7421`**, **mã sản phẩm** hoặc tên API chính xác thường cần lexical search hoặc exact match. Ngược lại, truy vấn “Vì sao hệ thống cứ bị ngắt khi cache quá tải?” có thể được tìm tốt bằng tìm kiếm ngữ nghĩa dù tài liệu không chứa từng từ trong câu hỏi.

Vì vậy, một thiết kế hữu ích là **hybrid search**: lấy ứng viên bằng từ khóa/BM25 và bằng vectơ, sau đó hợp nhất xếp hạng (ví dụ *reciprocal rank fusion*) hoặc rerank. Chất lượng phải được kiểm tra trên tập câu hỏi có nhãn, thay vì đánh giá bằng vài ví dụ trông có vẻ đúng.

Rủi ro cần tính đến gồm: embedding thay đổi khi nâng cấp mô hình; dùng nhầm số chiều hoặc metric; đoạn cắt quá ngắn/dài; metadata lỗi thời; dữ liệu nhạy cảm xuất hiện trong payload; vector index thiếu bộ lọc phân quyền; và kết quả gần về mặt toán học nhưng sai ý định nghiệp vụ.

## 5. Tích hợp trong Java: mỗi kiểu truy cập có hợp đồng riêng

Ứng dụng Java thường kết nối bằng client/driver chính thức, Spring Data khi phù hợp hoặc giao thức HTTP/gRPC của engine. Ví dụ:

| Nhu cầu | Lựa chọn tích hợp Java tiêu biểu | Lưu ý |
| --- | --- | --- |
| Search | Elasticsearch Java API Client, OpenSearch Java client, Spring Data Elasticsearch | Ghép đúng phiên bản client với server, cấu hình analyzer/mapping rõ ràng |
| Time series | MongoDB Java Sync/Reactive Driver, InfluxDB client, JDBC với TimescaleDB | Quản lý batch, thời điểm UTC, retention và truy vấn cửa sổ |
| Vector | Qdrant Java client, SDK của kho vectơ được chọn, Spring AI/LangChain4j khi cần lớp tích hợp AI | Phân tách bước tạo embedding khỏi lưu/truy vấn, kiểm soát model version |

Không nên thiết kế một repository chung với phương thức `findAll()` rồi kỳ vọng tối ưu được cả ba tải công việc. Ví dụ, các interface ở tầng ứng dụng có thể nói rõ **ý định truy vấn** (Java 17; minh họa hợp đồng, chưa phải mã kết nối thực tế):

```java
import java.time.Instant;
import java.util.List;

record SearchHit(String productId, String title, double score) {}
record HourlyTemperature(Instant hourUtc, double averageC, long samples) {}
record SimilarChunk(String chunkId, String documentId, double score) {}

interface CatalogSearchPort {
    List<SearchHit> search(String tenantId, String keywords,
                           long maxPrice, int limit);
}

interface MeasurementQueryPort {
    List<HourlyTemperature> averageByHour(
            String tenantId, String deviceId,
            Instant fromInclusive, Instant toExclusive);
}

interface KnowledgeVectorPort {
    List<SimilarChunk> nearest(
            String tenantId, float[] queryEmbedding, int limit);
}
```

Tầng triển khai của từng port mới biết cách gọi client, xác thực, timeout, mapping kết quả và retry. `tenantId` trong các chữ ký trên chỉ là biểu diễn đơn giản; ở hệ thống thật, cần lấy và kiểm tra nó từ security context, sau đó áp dụng lọc tại nơi đọc dữ liệu. Ngoài ra, nên giới hạn `limit`, khoảng thời gian, kích thước câu truy vấn và độ dài embedding để bảo vệ tài nguyên.

Một giao diện truy vấn vẫn cần **hợp đồng lỗi**: timeout là lỗi có thể thử lại có kiểm soát; lỗi mapping hoặc số chiều embedding không tương thích là lỗi cấu hình cần sửa; kết quả rỗng có thể là truy vấn hợp lệ, cũng có thể do pipeline đồng bộ bị trễ. Không được biến mọi ngoại lệ thành “không tìm thấy dữ liệu”.

## 6. Phối hợp nhiều kho dữ liệu trong một hệ thống

Xét nền tảng bảo trì thiết bị:

- **MongoDB** lưu hồ sơ thiết bị, phiếu bảo trì và thông tin nghiệp vụ có thẩm quyền.
- **Search index** hỗ trợ tìm phiếu bảo trì bằng mã, mô tả lỗi và bộ lọc trạng thái.
- **Time-series store** giữ nhiệt độ, rung động và thông số vận hành theo thời gian.
- **Vector store** giúp tìm các đoạn runbook hoặc lịch sử xử lý sự cố có ý nghĩa tương tự câu hỏi mới.
- **Redis** có thể cache kết quả hoặc trạng thái mới nhất nếu đo được lợi ích, với chính sách hết hạn và vô hiệu hóa cache rõ ràng.

```mermaid
flowchart TB
    App[Java application] -->|CRUD nghiệp vụ| Source[(MongoDB: dữ liệu nguồn)]
    Source -->|Outbox / CDC| Projection[Projection workers]
    Projection -->|Lập chỉ mục văn bản| Search[(Search index)]
    Projection -->|Chia đoạn + embedding| Vector[(Vector index)]
    Devices[Thiết bị] --> Intake[Ingestion / validation]
    Intake --> Time[(Time-series store)]
    App -->|Tìm từ khóa| Search
    App -->|Tìm tương đồng| Vector
    App -->|Khoảng thời gian + tổng hợp| Time
```

Sơ đồ biểu diễn **các đường đọc/ghi có mục đích khác nhau**. Mỗi kho không bắt buộc phải tồn tại ngay từ ngày đầu: nếu một MongoDB collection với chỉ mục phù hợp đáp ứng lượng dữ liệu và truy vấn thực tế, chưa cần thêm engine riêng. Ngược lại, khi yêu cầu xếp hạng tìm kiếm, lưu lượng điểm đo hoặc độ trễ truy vấn vectơ vượt khả năng hiện có, có cơ sở để bổ sung kho chuyên biệt.

Một bản ghi có thể xuất hiện ở nhiều kho dưới các dạng khác nhau. Cần xác định nguồn dữ liệu nào là **source of truth** cho từng trường: hồ sơ thiết bị ở MongoDB, điểm đo gốc ở kho chuỗi thời gian, còn search/vector index thường là **bản dựng lại được** từ nguồn. Khi xảy ra xung đột, quy tắc xử lý dựa trên nguồn có thẩm quyền và phiên bản sự kiện, không dựa vào kho trả lời nhanh nhất.

## 7. Đánh giá thiết kế trước khi chọn công nghệ

| Câu hỏi đánh giá | Search | Time series | Vector |
| --- | --- | --- | --- |
| Truy vấn quan trọng nhất | Từ khóa, phrase, autocomplete, lọc | Range theo thời gian, rollup, latest | Similarity top-k, lọc metadata, hybrid |
| Tốc độ ghi và cập nhật | Tốc độ reindex, sự kiện đổi/xóa | Điểm đo/giây, batch, late arrival | Tốc độ embedding, upsert và rebuild |
| Chất lượng | Precision/recall của truy vấn thực tế, thứ tự kết quả | Sai lệch tổng hợp, xử lý dữ liệu thiếu/trễ | Recall@k, đánh giá relevance, khả năng rerank |
| Độ trễ | p95 truy vấn và indexing lag | p95 theo độ dài cửa sổ và số chuỗi | p95 theo k, số chiều, filter và ANN |
| Lưu trữ | Số trường lập chỉ mục, replica, retention | Cardinality, nén, retention, downsampling | Số vectơ, số chiều, bản sao, bộ nhớ chỉ mục |
| Tính đúng đắn | Đồng bộ xóa/đổi quyền, schema mapping | UTC, trùng lặp, đúng khoảng thời gian | Model/version, lọc quyền, xóa embedding cũ |

Khi thử nghiệm, nên dùng một **tập dữ liệu và tập truy vấn gần với sản xuất**, gồm các trường hợp khó: từ tiếng Việt có dấu và không dấu, thiết bị gửi trễ hoặc thiếu dữ liệu, truy vấn vectơ có bộ lọc tenant, dữ liệu bị xóa. Đo đồng thời chất lượng kết quả và p95/p99, tốc độ ghi, dung lượng chỉ mục, độ trễ cập nhật và khả năng khôi phục khi worker hỏng.

Đối với tính nhất quán và sự cố:

1. **Thiết kế ghi lặp an toàn:** upsert theo ID ổn định; dùng version hoặc thứ tự sự kiện để tránh sự kiện cũ ghi đè dữ liệu mới.
2. **Giới hạn retry và tải:** timeout, exponential backoff có jitter, circuit breaker khi cần; giới hạn hàng đợi để tránh khuếch đại lỗi lúc kho dữ liệu quá tải.
3. **Theo dõi độ mới:** đo thời gian từ thay đổi ở nguồn đến khi tìm thấy ở index, cảnh báo khi backlog tăng.
4. **Phục hồi:** xác định cách dựng lại index, backfill khoảng dữ liệu thời gian, cập nhật hàng loạt embedding khi đổi mô hình.
5. **Bảo mật:** mã hóa trên đường truyền, phân quyền tài khoản truy cập, filter theo tenant/ACL và kiểm soát dữ liệu nhạy cảm trong log, embedding payload và bản sao.

## 8. Bài tập ứng dụng

Một hệ thống chăm sóc khách hàng Java có ba yêu cầu:

**A.** Tìm tất cả ticket có nội dung gần với “không đăng nhập được” và lọc theo trạng thái `OPEN`.

**B.** Vẽ tỷ lệ request lỗi theo từng phút trong 7 ngày, đồng thời giữ điểm đo thô 14 ngày và dữ liệu tổng hợp 6 tháng.

**C.** Khi người dùng hỏi “Làm sao xử lý đăng nhập lỗi sau khi đổi mật khẩu?”, tìm các đoạn hướng dẫn liên quan dù không có cùng từ khóa.

Hãy trả lời cho từng yêu cầu: kiểu truy cập thích hợp, nơi giữ dữ liệu có thẩm quyền, trường cần lập chỉ mục/bộ lọc, và một chỉ số đánh giá. Sau đó, giải thích cách hệ thống bảo đảm một ticket đã xóa hoặc thu hồi quyền không còn xuất hiện trong kết quả tìm kiếm hoặc vectơ.

**Gợi ý hướng giải:**

- **A:** tìm kiếm văn bản kết hợp `status`/`tenantId` filter; ticket nghiệp vụ ở nguồn dữ liệu chính; đo độ liên quan và độ trễ đồng bộ index.
- **B:** kho chuỗi thời gian hoặc khả năng time-series phù hợp; timestamp, service, endpoint và giá trị lỗi/tổng request; thiết kế rollup theo phút và hai chính sách retention; đo chi phí lưu trữ và độ chính xác tỷ lệ (tính `sum(errors) / sum(requests)`, tránh trung bình đơn giản các tỷ lệ với mẫu số khác nhau).
- **C:** embedding + vector top-k và metadata filter; tài liệu gốc ở kho nội dung; đánh giá recall@k và độ phù hợp trên câu hỏi có nhãn, cân nhắc hybrid search.
- **Thu hồi/xóa:** phát sự kiện xóa/đổi quyền, cập nhật cả search và vector index, theo dõi độ trễ đồng bộ; bắt buộc kiểm tra quyền hiện hành ở tầng phục vụ kết quả khi yêu cầu bảo mật không chấp nhận khoảng trễ.

## Kết luận

Kho tìm kiếm giải quyết bài toán **khớp và xếp hạng văn bản**; kho chuỗi thời gian giải quyết **ghi và tổng hợp dữ liệu theo thời điểm**; kho vectơ giải quyết **truy xuất đối tượng tương tự**. Cả ba bổ sung cho các mô hình document, key-value, wide-column và graph trong hệ sinh thái truy cập dữ liệu của Java. Chọn đúng công cụ bắt đầu từ câu hỏi nghiệp vụ, hình dạng dữ liệu, tính nhất quán cần thiết và phép đo trên tải thực tế; sau đó mới quyết định dùng khả năng sẵn có của cơ sở dữ liệu chính hay một kho chuyên biệt.
