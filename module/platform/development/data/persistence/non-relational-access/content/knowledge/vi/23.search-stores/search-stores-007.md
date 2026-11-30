# Phân trang kết quả lớn và giữ ngữ cảnh đọc ổn định theo khả năng của kho

## 1. Bài toán: một truy vấn tìm kiếm không chỉ có trang đầu

Một ứng dụng Java cung cấp tìm kiếm sản phẩm, nhật ký vận hành hoặc tài liệu thường có hai tình huống khác nhau:

- Người dùng nhập từ khóa, xem khoảng 20–50 kết quả đầu, lọc và chuyển vài trang.
- Một tác vụ backend cần đọc **hàng trăm nghìn hoặc hàng triệu** kết quả để xây báo cáo, đối soát, chuyển chỉ mục hoặc xử lý theo lô.

Nếu cùng dùng phép “bỏ qua N kết quả rồi lấy M kết quả”, trang thứ 20.000 có thể cực kỳ đắt. Nếu dữ liệu liên tục được thêm, xóa hoặc cập nhật giữa các yêu cầu, cùng một tài liệu còn có thể xuất hiện **hai lần** hoặc biến mất khỏi các trang.

Ví dụ, truy vấn có thứ tự thời gian giảm dần:

```text
T0: Trang 1, size=3
    [A(10:00), B(09:59), C(09:58)]

T1: Thêm X(10:01) vào đầu danh sách

T2: Trang 2, from=3, size=3
    [C(09:58), D(09:57), E(09:56)]

C xuất hiện trên cả trang 1 và trang 2.
```

Một tình huống khác là xóa hoặc cập nhật tài liệu làm dịch thứ hạng, khiến một kết quả bị **bỏ qua**. Không thể chữa các vấn đề này chỉ bằng tăng page size hoặc đặt read timeout dài hơn.

Bài học **“Phân trang kết quả lớn và giữ ngữ cảnh đọc ổn định theo khả năng của kho”** thuộc chương **Kho tìm kiếm**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module học Java truy cập NoSQL document, key–value, wide-column, graph như MongoDB, Redis, Cassandra, Neo4j, đồng thời xét chỉ mục, nhất quán, giao dịch, mở rộng và lỗi. Kho tìm kiếm như Elasticsearch hoặc OpenSearch đóng vai trò **search/read model** với những cơ chế phân trang khác database giao dịch.

Sau bài này, bạn có thể:

1. Phân biệt **offset pagination**, **keyset/cursor pagination**, **search_after**, **scroll** và **point in time (PIT)**.
2. Giải thích vì sao **sort có tie-breaker duy nhất** là điều kiện quan trọng.
3. Thiết kế `search_after` với PIT cho deep pagination có kết quả ổn định trong phạm vi chỉ mục được chụp.
4. Xác định khi nào dùng scroll/batch export, và chi phí giữ search context trên cluster.
5. Viết adapter Java, token trang tiếp theo, xác thực quyền, kiểm soát TTL/cancel/cleanup.
6. So sánh những gì Elasticsearch, OpenSearch, Solr và các kho NoSQL khác **thực sự bảo đảm**.
7. Kiểm thử inserts/deletes/updates, refresh, PIT expiry, shard failure, partial results và read backpressure.

## 2. Định nghĩa “phân trang ổn định” trước khi chọn API

Câu “phân trang phải ổn định” có thể chỉ nhiều mức yêu cầu:

| Mục tiêu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Thứ tự xác định** | Với một tập kết quả không đổi, mỗi tài liệu có vị trí nhất quán | Sort `createdAt DESC, id ASC` |
| **Không trùng/bỏ sót giữa trang** | Một lượt duyệt không lặp hoặc mất tài liệu do cách chia trang | Export tất cả sự kiện |
| **Ngữ cảnh chỉ mục nhất quán** | Các trang cùng thấy tập dữ liệu đã hiển thị tại một thời điểm | PIT của search index |
| **Read-your-writes** | Người dùng nhìn thấy chính thay đổi vừa ghi | Sau cập nhật hồ sơ |
| **Snapshot nguồn giao dịch** | Dữ liệu phản ánh trạng thái nhất quán của **source of truth** | Đối soát đơn hàng |
| **Quyền hiện tại** | Không trả tài liệu đã mất quyền truy cập | Search đa tenant/PII |
| **Resume sau lỗi** | Job khôi phục từ checkpoint mà không trùng side effect | Tái lập chỉ mục nhiều giờ |

Không nên đánh đồng:

> “PIT giúp các trang đọc cùng trạng thái **search index**”

với:

> “Ứng dụng có transaction snapshot trải qua MongoDB, Redis, Cassandra, Neo4j và search index.”

PIT **không phải** transaction xuyên nhiều kho. Kho tìm kiếm thường cập nhật bất đồng bộ từ nguồn dữ liệu qua CDC/outbox/event, nên PIT có thể là một ảnh chụp nhất quán của **projection đang trễ**.

### 2.1. Tập kết quả ổn định khác thông tin luôn mới

Nếu mở snapshot ở T0, một tài liệu được cập nhật ở T1 có thể không xuất hiện dưới phiên bản mới trong các trang sau. Điều này **đúng theo hợp đồng snapshot**, không phải bug.

Ngược lại, nếu UI yêu cầu “luôn là kết quả mới nhất”, snapshot cũ không phù hợp vô thời hạn; có thể phải reset cursor khi người dùng thay filter hoặc bấm refresh.

### 2.2. Chọn một hợp đồng cho từng endpoint

Một hợp đồng cho API:

```text
GET /search/products?q=keyboard&size=25
  -> ưu tiên dữ liệu gần mới nhất cho lượt tìm mới

GET /search/products?cursor=...
  -> tiếp tục cùng query, sort, tenant và PIT
  -> không tự trộn các write xảy ra sau PIT

POST /exports/products
  -> job có checkpoint và điều kiện đối soát riêng
  -> không giữ một PIT vô hạn cho cả ngày
```

Hợp đồng nên cho biết cursor có thể hết hạn, page size tối đa, cách tải lại khi snapshot mất và mức độ nhất quán được cung cấp.

## 3. Bản đồ các chiến lược phân trang

| Cơ chế | Điểm mạnh | Giới hạn | Dùng phù hợp |
| --- | --- | --- | --- |
| `from + size` / offset | Dễ triển khai, chọn trang gần tùy ý | Deep pages tốn memory/CPU; dịch vị trí khi index thay đổi | Vài trang đầu của UI |
| `search_after` | Keyset-style, không phải bỏ qua toàn bộ trang trước | Phải giữ sort và sort values; không snapshot nếu dùng một mình | “Xem thêm”, feed dài |
| **PIT + search_after** | Cùng ngữ cảnh search index giữa các page | Tốn tài nguyên, có TTL, cursor tuần tự | Deep UI/scan cần ổn định |
| **Scroll** | Search context được giữ, đọc nhiều batch | Giữ tài nguyên, không tối ưu cho UI tương tác; vòng đời/ID phức tạp | Batch/reindex legacy workflows |
| **Solr cursorMark** | Cursor dựa trên sort values, không giữ cursor state trên server | Không tự cố định snapshot trước cập nhật | Solr export theo sort có unique key |
| Snapshot database nguồn + keyset | Có thể đáp ứng ràng buộc giao dịch của nguồn | Phụ thuộc engine/isolation/retention | Đối soát khi source là authority |

Đối với Elasticsearch và OpenSearch hiện đại, hướng lựa chọn thông dụng là:

- **Shallow UI:** `from/size` với giới hạn nghiêm.
- **Deep UI, cần tập kết quả nhất quán:** `search_after` + PIT.
- **Cần nhiều dữ liệu để xử lý:** PIT + `search_after` theo batch và backpressure, hoặc công cụ scroll/bulk/reindex phù hợp, có checkpoint.
- **Chỉ muốn thứ tự ổn định nhưng chấp nhận dữ liệu thay đổi:** `search_after` + khóa sắp xếp duy nhất, hiểu rằng nó không bảo đảm snapshot.

## 4. `from/size`: dễ dùng nhưng chi phí tăng theo độ sâu

Elasticsearch/OpenSearch hỗ trợ:

```http
GET /products/_search
{
  "from": 0,
  "size": 25,
  "query": {
    "match": { "name": "keyboard" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "sku.keyword": "asc" }
  ]
}
```

Với trang thứ 400, size=25:

```text
from = (400 - 1) × 25 = 9975
size = 25
```

Để trả 25 hits, hệ phải xác định đủ những kết quả trước đó theo thứ tự, thường phối hợp trên nhiều shards. Chỉ số `from` càng lớn, việc giữ/sắp xếp top hits trên mỗi shard càng tốn tài nguyên.

Trong Elasticsearch, giới hạn `index.max_result_window` mặc định thường **10.000** hits cho `from + size`. Giá trị là **một giới hạn bảo vệ**, không phải mục tiêu phải nâng lên hàng triệu.

### 4.1. Đừng chỉnh `max_result_window` làm giải pháp chính

Nếu sản phẩm yêu cầu tìm trang 200.000, tăng giới hạn có thể gây:

- Tăng heap/CPU và garbage collection.
- Tăng lượng top hits cần thu thập trên mỗi shard.
- Tail latency tăng khi nhiều người dùng phân trang sâu.
- Tranh chấp tài nguyên với indexing/search queries khác.
- Chi phí hạ tầng tăng mà vẫn chưa giải quyết duplicate/skip khi index refresh.

**Đổi mô hình phân trang** thường đúng hơn nâng ngưỡng hàng loạt.

### 4.2. Offset không giữ tập kết quả cố định

Ngay cả khi sort có unique tiebreaker, `from=50` trên tập dữ liệu T1 có thể chỉ tới tài liệu khác với `from=50` tại T0, nếu document được thêm/xóa trước vị trí đó.

Unique sort xử lý **thứ tự giữa các document đang có**; PIT/snapshot xử lý **tập dữ liệu giữa các lần tìm**.

### 4.3. Khi nào vẫn nên dùng offset?

Một UI có 3–5 trang, size 20–50, bộ lọc có chọn lọc, và chấp nhận việc danh sách thay đổi khi người dùng quay lại có thể dùng offset vì tính đơn giản. Đừng áp thêm PIT chỉ để phân trang 2 trang sản phẩm không quan trọng nếu chi phí giữ snapshot vượt lợi ích.

## 5. Sort phải xác định: tạo thứ tự toàn phần

Giả sử tìm log theo `createdAt DESC`:

```text
L1 createdAt=10:00:00.000
L2 createdAt=10:00:00.000
L3 createdAt=10:00:00.000
L4 createdAt=09:59:59.999
```

Nếu sort chỉ có `createdAt`, ba tài liệu đầu có cùng sort key, thứ tự giữa chúng không được quyết định duy nhất. Khi các requests đi qua replicas với internal Lucene doc IDs khác nhau, kết quả có thể biến động.

Một chiến lược không dùng PIT là bổ sung một khóa **duy nhất và sort được**:

```json
{
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ]
}
```

Trong Elasticsearch, `tie_breaker_id` thường là một trường `keyword` chứa bản sao business ID/`_id` được index với **doc_values**, không trực tiếp sort trên `_id` một cách mặc định.

### 5.1. Vì sao `_id` không phải lựa chọn mặc định cho sort?

`_id` là metadata identifier, không được dùng như một field sort có doc_values thông thường. Tạo mapping field `tie_breaker_id` kiểu keyword và lưu giá trị ổn định từ ingest pipeline/application khi cần sort, thay vì giả định `sort: [{"_id":"asc"}]` luôn hợp lệ và rẻ.

```json
{
  "mappings": {
    "properties": {
      "createdAt": {
        "type": "date"
      },
      "tie_breaker_id": {
        "type": "keyword"
      }
    }
  }
}
```

Tất cả tài liệu phải có `tie_breaker_id`; nếu thiếu/trùng, sort toàn phần không còn được bảo đảm.

### 5.2. Unique sort key phải ổn định trong lượt duyệt

Nếu `tie_breaker_id` thay đổi trong khi phân trang không PIT, document có thể chuyển vị trí và xuất hiện lặp/bỏ sót. Dùng business ID ổn định, không dùng nickname, trạng thái hàng tồn hay điểm popularity thay đổi liên tục làm tiebreaker.

### 5.3. Sort field phải phù hợp type và mapping

Các lỗi thường gặp:

- Sort trường `text` đã analyzed thay vì `keyword` hoặc field phù hợp.
- Một số indices dùng `date`, indices khác dùng `date_nanos` nhưng không chuẩn hóa kiểu sort.
- Missing fields không có chính sách `missing` nhất quán.
- Trộn number và string trong cùng sort field qua indices.
- Sử dụng script sort đắt và không deterministic.
- Sort theo giá trị hiện tại `now()`/random score không cố định giữa trang.

Khi tìm qua alias nhiều indices, kiểm tra mapping/`numeric_type`/`format` theo phiên bản search engine; mỗi page phải cùng cách diễn giải sort values.

## 6. `search_after`: tiếp tục từ sort values của hit cuối

Với `search_after`, không hỏi “bỏ qua 10.000 hits”, mà hỏi “cho những hit **sau** bộ giá trị sort này”.

Trang đầu:

```http
GET /products/_search
{
  "size": 3,
  "query": {
    "term": { "tenantId": "tenant-A" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ]
}
```

Kết quả minh họa:

```json
{
  "hits": {
    "hits": [
      {
        "_id": "P-101",
        "sort": [1795953600000, "P-101"]
      },
      {
        "_id": "P-102",
        "sort": [1795953540000, "P-102"]
      },
      {
        "_id": "P-103",
        "sort": [1795953480000, "P-103"]
      }
    ]
  }
}
```

Trang sau lấy **nguyên bộ sort của hit cuối**:

```http
GET /products/_search
{
  "size": 3,
  "query": {
    "term": { "tenantId": "tenant-A" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ],
  "search_after": [1795953480000, "P-103"]
}
```

### 6.1. Quy tắc bắt buộc

1. Giữ **cùng query/filter** trên các trang.
2. Giữ **cùng sort** theo thứ tự field và hướng ASC/DESC.
3. Giữ cùng cách diễn giải date, number, missing và nested sort.
4. `search_after` chứa **đầy đủ sort values** từ last hit, không tự tính thủ công.
5. Không dùng offset sâu cùng `search_after`.
6. Đảm bảo permission/tenant filter còn hiệu lực; cursor không cấp quyền.
7. Nếu không có PIT, chấp nhận dataset và ranking có thể thay đổi giữa các requests.

### 6.2. Sort values có type

```json
"sort": [1795953480000, "P-103"]
```

Giá trị đầu có thể là Number, String date theo format, hoặc representation khác phụ thuộc query/mapping; phần sau có thể là String. **Đừng serialize mọi value thành string** rồi gửi lại vì engine có thể so sánh khác kiểu, gây lỗi phân trang.

### 6.3. Không lấy `_source.createdAt` thay sort value

Search engine có thể chuẩn hóa date, missing, nested, script score hoặc internal tie-breaker. `_source` là payload, còn `hit.sort[]` là **kết quả của biểu thức sort thật**. Token cursor nên giữ nguyên `hit.sort[]` theo type/ordering do engine trả.

## 7. `search_after` một mình không đóng băng dữ liệu

Giả sử sau trang đầu, một tài liệu cũ được cập nhật `createdAt` để nhảy từ cuối danh sách lên đầu; hoặc một document mới được chèn giữa các vị trí sort.

Dù dùng `search_after`:

- Document mới nằm **trước** cursor có thể không bao giờ được duyệt trong lượt hiện tại.
- Document đã đọc nhưng bị sửa để đứng **sau** cursor có thể lại xuất hiện.
- Document chưa đọc nhưng bị sửa để đứng **trước** cursor có thể bị bỏ qua.
- Delete có thể làm số kết quả sau cursor thay đổi.
- Search relevance score/segment refresh có thể làm sort order biến động.

`search_after` giảm chi phí **deep offset**, nhưng **không tự bảo đảm snapshot**.

Đó là lý do Elasticsearch và OpenSearch giới thiệu `Point in Time (PIT)` để đọc một trạng thái search index cố định trong nhiều yêu cầu.

### 7.1. Khi nào vẫn chọn search_after không PIT?

- UI feed có tính cập nhật liên tục, chấp nhận danh sách biến động.
- Dữ liệu gần như immutable, sort key ổn định, nhưng không đòi chứng minh exactly-once.
- Cursor chỉ duy trì rất ngắn và snapshot overhead không đáng.
- Kho/phiên bản không hỗ trợ PIT; cần thiết kế bù trừ và nói rõ giới hạn.

Không hứa “chắc chắn không lặp/bỏ sót” nếu chỉ có `search_after` trên một index đang ghi liên tục.

## 8. PIT: chụp ngữ cảnh chỉ mục cho nhiều request

Một **Point in Time** là ngữ cảnh tham chiếu trạng thái search index tại một thời điểm. Các search sau dùng PIT ID để đọc tập dữ liệu đó thay vì luôn lấy index mới nhất sau refresh.

```mermaid
sequenceDiagram
    participant App as Java API
    participant ES as Elasticsearch/OpenSearch
    participant Ix as Search index
    App->>ES: Open PIT for products at T0
    ES-->>App: pitId=A
    App->>ES: Search PIT A, sort, size=25
    ES-->>App: page1 + sortLast + pitId=B
    Ix->>Ix: Index refresh at T1 (new/update/delete)
    App->>ES: Search PIT B, search_after sortLast
    ES-->>App: page2 from T0 view
    App->>ES: Close PIT
```

**Trong Elasticsearch**, response search có thể trả **PIT ID mới** khác ID truyền vào. Client phải dùng **PIT ID mới nhất** cho yêu cầu tiếp theo và khi cleanup.

### 8.1. PIT giữ segment references, không tạo bản backup

PIT thường giữ các segment/nguồn dữ liệu cũ cần cho search context. Nó không phải:

- Snapshot repository có thể restore hạ tầng sau sự cố.
- Transaction snapshot của database nguồn.
- Bằng chứng đã replicate từ MongoDB/Cassandra.
- Khóa ngăn writer cập nhật hoặc xóa tài liệu.
- Cơ chế lưu trữ lâu dài sau khi job kết thúc.

Trong khi PIT còn hiệu lực, những segment cũ có thể chưa được dọn, tiêu tốn disk/file handles và tài nguyên node. Một PIT không bị đóng/không hết hạn có thể tăng chi phí cluster khi dữ liệu cập nhật liên tục.

### 8.2. PIT giúp ổn định thứ tự như thế nào?

Trong Elasticsearch, khi tìm bằng PIT, engine cung cấp một **tiebreaker ngầm `_shard_doc`** cho mỗi hit. Giá trị này duy nhất trong PIT và ổn định trong phạm vi PIT, nên có thể dùng làm phần cuối của `search_after`.

Nếu muốn thứ tự nghiệp vụ như `createdAt DESC`, giữ sort đó; `_shard_doc` xử lý các trường hợp createdAt trùng trong cùng PIT.

Nếu không cần thứ tự nghiệp vụ, scan theo `_shard_doc` và tắt `track_total_hits` thường được tối ưu cho việc duyệt toàn bộ tập hits.

### 8.3. PIT không thay đổi query authorization

PIT được mở trên index/alias/data stream; nó **không tự mang** toàn bộ bộ lọc truy cập theo tenant/role nếu client gửi search query khác. Mỗi lần search vẫn phải áp quyền hiện hành và ngăn client đổi query/filter ngoài contract.

### 8.4. PIT là một view chỉ mục, không phải version của chính từng document

Tài liệu mới được index sau T0 thường không xuất hiện trong PIT T0; tài liệu đã có ở T0 nhưng bị xóa lúc T1 có thể tiếp tục hiện trong PIT cũ. Đây là lý do **không được trả dữ liệu đã mất quyền truy cập chỉ vì PIT còn thấy nó**: kiểm soát quyền của ứng dụng cần được đánh giá riêng.

## 9. Elasticsearch REST: mở PIT

Trong Elasticsearch:

```http
POST /products/_pit?keep_alive=1m
```

Response minh họa:

```json
{
  "id": "BASE64_PIT_ID_FROM_SERVER",
  "_shards": {
    "total": 3,
    "successful": 3,
    "failed": 0
  }
}
```

Điều kiện:

- Index/alias `products` phải tồn tại hoặc policy xử lý missing rõ.
- Credentials cần quyền đọc cần thiết.
- Nếu không thể mở PIT đầy đủ vì shard thiếu, phải xác định **fail hay chấp nhận partial** theo API/config.
- `keep_alive` chỉ cần dài đủ giữa các requests; mỗi search có thể gia hạn theo hợp đồng của engine.
- Đặt một TTL ngắn nhưng đủ thực tế, không giữ nhiều giờ cho UI có thể đóng tab bất kỳ lúc nào.

### 9.1. Đừng nhầm endpoint OpenSearch với Elasticsearch

Ở các phiên bản OpenSearch hỗ trợ PIT (ví dụ 2.4 trở lên), endpoint tạo PIT khác Elasticsearch:

```http
POST /products/_search/point_in_time?keep_alive=1m
```

Response có thể dùng trường `pit_id`. **Không copy endpoint** `POST /products/_pit` của Elasticsearch sang OpenSearch và mặc định nó phải chạy; phải kiểm tra sản phẩm/phiên bản.

### 9.2. Mở PIT trên alias sau đó alias được đổi

Một alias `products-read` có thể trỏ tới index thế hệ v7 tại lúc mở PIT. Khi reindex/cutover alias sang v8, PIT đã mở tiếp tục biểu diễn tập dữ liệu/segments được chụp ở T0 theo phạm vi của nó, không tự chuyển sang v8.

Đây là hành vi có ích cho một lượt phân trang, nhưng index cũ/segments có thể còn cần để PIT tiếp tục hoạt động, làm chậm việc reclaim resources.

Khi người dùng muốn tìm trên bản index mới, phải bắt đầu **phiên search mới** và mở PIT mới.

## 10. Elasticsearch REST: tìm với PIT và `search_after`

Trang đầu:

```http
POST /_search
{
  "size": 25,
  "pit": {
    "id": "BASE64_PIT_ID_FROM_SERVER",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "name": "keyboard" } }
      ]
    }
  },
  "sort": [
    {
      "createdAt": {
        "order": "desc",
        "format": "strict_date_optional_time"
      }
    }
  ],
  "track_total_hits": false
}
```

Khi dùng PIT, **không** đặt index trong search path (ví dụ `POST /products/_search`), vì danh sách indices đã gắn vào PIT.

Response chứa:

```json
{
  "pit_id": "LATEST_PIT_ID",
  "hits": {
    "hits": [
      {
        "_id": "P-101",
        "_source": {
          "sku": "P-101",
          "name": "Keyboard"
        },
        "sort": [
          "2026-11-29T08:00:00.000Z",
          4294967300
        ]
      }
    ]
  }
}
```

Giá trị sort cuối `4294967300` minh họa `_shard_doc` ngầm. **Không tự tính** giá trị này ở Java.

Trang kế:

```http
POST /_search
{
  "size": 25,
  "pit": {
    "id": "LATEST_PIT_ID",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "name": "keyboard" } }
      ]
    }
  },
  "sort": [
    {
      "createdAt": {
        "order": "desc",
        "format": "strict_date_optional_time"
      }
    }
  ],
  "search_after": [
    "2026-11-29T08:00:00.000Z",
    4294967300
  ],
  "track_total_hits": false
}
```

### 10.1. Quy tắc vàng

- Dùng **PIT ID mới nhất** từ response sau mỗi search.
- Dùng **nguyên sort values cuối** của response (bao gồm `_shard_doc`).
- Giữ query, filter, sort và mapping cùng một ngữ nghĩa.
- Không thêm `index` trong request PIT search.
- Giữ cursor của mỗi lượt duyệt riêng, không trộn hai tab/tenants.
- Nếu response có shard failures/partial timeout, không âm thầm gắn cursor như một trang hoàn chỉnh.

### 10.2. `keep_alive` không phải thời lượng job tổng

Nếu mỗi page xong trong vài giây, `keep_alive=1m` có thể đủ để tiếp tục; mỗi search gia hạn TTL cho PIT theo semantics. Một export 30 phút không nhất thiết phải xin PIT 30 phút ngay từ đầu.

Khi ứng dụng dừng giữa chừng và không gửi trang tiếp trong hơn TTL, PIT có thể hết hạn; lúc đó **không còn ngữ cảnh cũ để tiếp tục nguyên vẹn**.

### 10.3. `track_total_hits=false` có phải luôn đúng?

Không. Nếu UI cần “Tìm thấy chính xác 27.341 kết quả”, cần mức tracking hits phù hợp với tính chính xác/chi phí mong muốn. Nếu chỉ cần nút “Load more” hay export không cần count chính xác, tắt total hits có thể tiết kiệm công việc.

Không đọc `hits.total.value` nếu đã tắt tracking hoặc total là một estimate/gte theo API.

## 11. Khóa sắp xếp và PIT phải dùng thống nhất

Một bộ sort cho UI:

```json
[
  { "_score": "desc" },
  { "publishedAt": "desc" }
]
```

Nếu nhiều document cùng score và publishedAt, PIT cho Elasticsearch tiebreaker `_shard_doc`. Khi không dùng PIT, cần thêm một tiebreaker duy nhất (ví dụ `tie_breaker_id`), và vẫn chấp nhận index changes giữa trang.

### 11.1. Relevance score có thể đổi

Search score phụ thuộc analyzer, term statistics, query expansion, vector search, re-ranking và các yếu tố khác. Nếu tìm lại trên index mới sau refresh, score có thể thay đổi, làm tài liệu chuyển thứ tự.

PIT giữ một ngữ cảnh index để hạn chế thay đổi này trong lượt duyệt theo cơ chế engine. Nhưng không sử dụng cùng cursor cho **query khác** hoặc model ranking khác: hãy mở một search mới.

### 11.2. Sort theo geo distance có yêu cầu riêng

Tìm cửa hàng gần vị trí người dùng có thể sort theo khoảng cách. Nếu tọa độ trung tâm thay đổi giữa các requests (GPS cập nhật), các sort values trước đó không còn phù hợp.

Cursor phải gắn với **cùng center/radius/filter** của lượt tìm. Với privacy, không ghi tọa độ chi tiết vào cursor không được bảo vệ hoặc logs công khai.

### 11.3. Sort nested fields/missing values

Nếu sort dựa vào nested price, array giá trị hoặc field có thể thiếu, phải cố định nested filter, sort mode/min-max, missing policy và mapping. Đừng lấy dữ liệu ở `_source` để giả lập sort key khi server đã trả giá trị đã tính toán trong `hit.sort`.

## 12. Vì sao PIT không miễn phí?

Khi giữ PIT, search engine có thể phải tiếp tục giữ những segments cũ dù merge/update/delete đã xảy ra. Chi phí có thể biểu hiện ở:

- Disk space và file handles tăng.
- Open search contexts vượt giới hạn.
- Heap/metadata cho deleted document state.
- Tải tìm kiếm cao khi mỗi người dùng mở PIT riêng.
- Khó reclaim index cũ sau rollover/reindex.
- Tăng rủi ro khi node/shard chết giữa lượt duyệt.

### 12.1. Quản lý vòng đời

Một vòng đời tốt:

```mermaid
flowchart TD
    A["First page: validate auth/query"] --> B["Open PIT"]
    B --> C["Search page with PIT + sort"]
    C --> D{"Has more + within deadline?"}
    D -->|Yes| E["Issue signed cursor with latest PIT ID"]
    E --> C
    D -->|No| F["Close PIT"]
    C -->|Error/cancel| G["Try close PIT and record outcome"]
    G --> H["Return error / resume policy"]
```

Phải đóng PIT bằng API tương ứng khi đã hết việc; TTL là **cơ chế phòng rò rỉ cuối cùng**, không phải lý do bỏ qua cleanup.

### 12.2. Không mở PIT với TTL nhiều giờ cho mỗi request UI

Một ứng dụng có 10.000 users, mỗi người mở PIT 1 giờ, có thể giữ rất nhiều search contexts, đặc biệt nếu không đóng khi user rời trang. Chọn TTL ngắn nhất đủ cho interaction, quota per-user, cleanup/reaper và metrics.

### 12.3. Không bỏ qua shard failures

Một PIT được tạo với partial shards có thể cung cấp một **snapshot thiếu dữ liệu**. Với export/đối soát yêu cầu đầy đủ, phải **fail closed**, không gửi kết quả thiếu rồi ghi nhận job thành công.

Nếu shard bị mất sau khi mở PIT, ngữ cảnh có thể không sử dụng được nữa. Tạo PIT mới là **một lượt đọc mới**, cần quy trình restart/dedup, không đơn giản nối sort values cũ vào PIT mới rồi hứa cùng snapshot.

## 13. Java Elasticsearch Client: chọn một API có hợp đồng rõ

Elasticsearch Java API Client hiện đại dùng package `co.elastic.clients.elasticsearch`. Trong hệ thật, version của client phải tương thích với phiên bản server được triển khai; không sao chép máy móc code Java 8.x sang OpenSearch Java client hoặc server dòng khác.

Một adapter nên tách:

```java
public record SearchItem(
    String id,
    String title,
    java.time.Instant createdAt
) {}

public record SearchPage(
    java.util.List<SearchItem> items,
    String nextCursor,
    boolean hasMore
) {}

public interface ProductSearchPort {
    SearchPage search(
        String tenantId,
        String keywords,
        int size,
        String cursor
    );
}
```

Hợp đồng ở đây có **opaque nextCursor**, không có `pageNumber` tùy ý cho deep pagination. REST endpoint có thể hỗ trợ page number cho vài trang đầu bằng một đường khác.

### 13.1. Thực thể chỉ mục khác entity nguồn

Một source-of-truth ở MongoDB/Cassandra có thể được đồng bộ tới search index:

```text
MongoDB order / Cassandra event / Neo4j graph
      |
  outbox / CDC / event processor
      v
Elasticsearch / OpenSearch projection
      |
Java ProductSearchPort
```

Một `SearchItem` không nhất thiết có tất cả fields và invariant của source. Không đưa kết quả từ search projection vào một lệnh update source mà thiếu kiểm tra version.

### 13.2. Query request phải gắn tenant

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "title": "keyboard" } }
      ]
    }
  }
}
```

`tenantId` phải đến từ **principal đã xác thực**, không tin một tham số cursor/client tự khai. Áp lại filter này ở mọi trang kể cả PIT cũ, và không cho người dùng đổi index path hoặc query body tùy ý từ cursor không xác thực.

## 14. Java: mở, đọc và đóng một PIT

Ví dụ này dùng các API phổ biến của **Elasticsearch Java API Client 8.x**, không phải OpenSearch Java Client; kiểm tra dependency/overload nếu dùng client bản mới.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;

import java.io.IOException;
import java.util.List;

public final class PitProductScanner {
    private final ElasticsearchClient client;

    public PitProductScanner(ElasticsearchClient client) {
        this.client = client;
    }

    public void scanAll(String tenantId) throws IOException {
        String pitId = client.openPointInTime(o -> o
            .index("products-read")
            .keepAlive(k -> k.time("1m"))
        ).id();

        List<FieldValue> lastSort = null;
        try {
            while (true) {
                final String requestPitId = pitId;
                final List<FieldValue> requestSort = lastSort;

                SearchResponse<ProductDocument> response =
                    client.search(s -> {
                        s.pit(p -> p
                            .id(requestPitId)
                            .keepAlive(k -> k.time("1m"))
                        );
                        s.size(500);
                        s.query(q -> q.bool(b -> b
                            .filter(f -> f.term(t -> t
                                .field("tenantId")
                                .value(tenantId)
                            ))
                        ));
                        s.sort(so -> so.field(f -> f
                            .field("createdAt")
                            .order(SortOrder.Asc)
                        ));
                        s.trackTotalHits(t -> t.enabled(false));
                        if (requestSort != null) {
                            s.searchAfter(requestSort);
                        }
                        return s;
                    }, ProductDocument.class);

                // Production: trước khi xử lý hits, kiểm tra
                // timed_out, failed shards và partial results.
                if (response.pitId() != null) {
                    pitId = response.pitId();
                }

                List<Hit<ProductDocument>> hits =
                    response.hits().hits();

                if (hits.isEmpty()) {
                    break;
                }

                for (Hit<ProductDocument> hit : hits) {
                    process(hit.id(), hit.source());
                }

                lastSort = hits.get(hits.size() - 1).sort();

                if (hits.size() < 500) {
                    break;
                }
            }
        } finally {
            try {
                final String latestPitId = pitId;
                client.closePointInTime(c -> c.id(latestPitId));
            } catch (IOException cleanupError) {
                // Log an toàn; PIT vẫn có TTL để tự hết hạn.
                // Không nuốt lỗi chính trong production.
            }
        }
    }

    private void process(String id, ProductDocument doc) {
        // Ghi/đẩy sang consumer có idempotency.
    }

    public static final class ProductDocument {
        public String tenantId;
        public String title;
        public java.time.Instant createdAt;
    }
}
```

**Lưu ý về trình bày:** đây là khung Java chuyên về vòng đời PIT; trong production phải xử lý exception/cleanup, codec ngày giờ, partial shard failures, bounded memory và checkpoint bền vững. Dùng `pitId()` từ response nếu server trả ID mới, không giữ mã PIT ban đầu cho toàn bộ lượt duyệt.

### 14.1. Tại sao không đặt `index("products-read")` trong SearchRequest?

Khi đã có PIT, index/alias được gắn tại bước mở PIT. Search request phải dùng `pit.id` thay vì gắn cả target index trong request; Elasticsearch từ chối sự kết hợp không phù hợp.

### 14.2. Vì sao không tự thêm `_shard_doc` vào Java example?

Khi dùng PIT trên Elasticsearch, tiebreaker này được bổ sung ngầm. `hit.sort()` trả đủ sort values để dùng lại trong `searchAfter(...)`. Nếu muốn hiển thị nó tường minh trong sort thì có thể cấu hình theo API/version.

### 14.3. Chuyển một request dài thành API trang ngắn

Trong ví dụ scanAll, một thread có thể quét hết dữ liệu. API web tốt hơn sẽ **chỉ đọc một page rồi trả cursor**, để client quyết định tải tiếp. Mỗi request:

1. Validate auth, size, query và cursor.
2. Mở PIT nếu chưa có, hoặc đọc PIT ID từ state.
3. Đọc đúng một page.
4. Serialize các sort values cuối cùng và PIT ID mới thành cursor.
5. Close PIT khi đã hết dữ liệu/cancel hoặc cho expiry dọn.
6. Trả JSON page.

Không giữ Java Session/ResultSet sống giữa các HTTP requests; giữ **opaque cursor + PIT reference** thay vì một đối tượng heap trong controller có thể chết khi pod restart.

## 15. Java cursor token: đừng đưa PIT ID thô làm toàn bộ API contract

Một token dùng để tải trang tiếp theo cần mô tả **ngữ cảnh truy vấn**, không chỉ `last_sort`.

Ví dụ cấu trúc **nội bộ** trước khi mã hóa/ký:

```json
{
  "v": 1,
  "engine": "elasticsearch",
  "pitId": "LATEST_PIT_ID",
  "queryFingerprint": "sha256-of-canonical-query",
  "tenantId": "tenant-A",
  "sortSpec": [
    ["createdAt", "asc"]
  ],
  "sortAfter": [
    "2026-11-29T08:00:00.000Z",
    4294967300
  ],
  "pageSize": 25,
  "expiresAtEpochSeconds": 1795953900
}
```

**Không gửi trực tiếp JSON mẫu trên như một cursor đáng tin cậy.** Client có thể sửa `tenantId`, `pitId` hoặc `sortAfter`. Cần:

- Token opaque được mã hóa/xác thực, hoặc
- Server-side cursor state với random handle và ACL, hoặc
- Một payload có **HMAC/AEAD** đúng cách, TTL và version.

Nếu dùng HMAC chỉ ký không mã hóa, client vẫn có thể đọc payload; PIT ID và thông tin query có thể nhạy cảm. Khi cần bảo mật, dùng AEAD hoặc lưu state server-side.

### 15.1. Những field cần ràng buộc

| Field | Vì sao cần |
| --- | --- |
| `version` | Nâng cấp định dạng cursor an toàn |
| `pitId`/snapshot handle | Giữ search context |
| `lastSort` | Vị trí tiếp theo |
| `queryFingerprint` | Không dùng cursor với query/filter khác |
| `tenant/subject/role fingerprint` | Chống chuyển cursor qua tài khoản |
| `sortSpec` | Giữ order và cách diễn giải sort values |
| `pageSize` | Ngăn client đổi chiến lược tuỳ ý |
| `expiresAt` | Chặn reuse cursor quá hạn |
| `index/alias identity` | Ngăn dùng cursor trên dataset không tương ứng |

Đối với PIT, index đã nằm trong PIT ID; metadata index vẫn có thể dùng để bind API context, audit và versioning.

### 15.2. Canonical fingerprint phải ổn định

Không hash một JSON object có thứ tự keys biến động giữa requests rồi coi hai query giống nhau thành khác. Canonicalize:

- Query normalized và analyzer/version nếu cần.
- Tenant/roles hiệu lực, filters.
- Sort fields, directions, missing, nested settings.
- Query time anchor như `now`/as-of.
- Dataset/index alias và schema version.
- Page size nếu API không cho đổi.

Khi người dùng thay giá, category, vị trí GPS hoặc từ khóa, **bắt đầu search mới**, không sửa token cũ.

### 15.3. Chỉ tin chính sách permission hiện tại

Một cursor được phát khi user còn quyền truy cập `tenant-A` không cho user giữ quyền đó mãi sau khi bị thu hồi. Mỗi request tiếp theo phải xác minh session/identity/tenant hiện hành.

Nếu snapshot chứa tài liệu đã bị thu hồi quyền, cần policy chặn hiển thị tại **thời điểm trả kết quả** hoặc giới hạn TTL/re-authorize qua source, tùy tính nhạy cảm. PIT không phải kiểm soát quyền truy cập.

### 15.4. Cursor không đảm bảo một URL “đi tới trang thứ 5”

`search_after` là con trỏ **tiến từ một vị trí sort**, không phải offset page number. Nếu UI cần nút “Back”, có thể giữ **stack của các cursor trước** trong client hoặc state phía server, và đảm bảo cùng PIT còn sống.

Đừng tự suy sortAfter của trang 5 từ số trang 5 nếu chưa xem các trang trước.

## 16. Khi PIT hết hạn hoặc bị mất, phải làm gì?

Tình huống:

```text
T0: API tạo PIT và trả cursor trang 1
T1: User mở tab khác, không tải thêm
T2: keep_alive hết hạn
T3: User bấm Next với PIT ID cũ
```

Search engine có thể trả lỗi vì PIT/search context không còn.

**Không** âm thầm tạo PIT mới rồi gửi lại `search_after` cũ và tuyên bố đây là cùng lượt phân trang. Trong PIT mới:

- Dữ liệu đã thay đổi.
- `_shard_doc` từ PIT trước **không có nghĩa** trong PIT mới.
- Mapping/index alias có thể thay đổi.
- Thứ tự relevance/sort có thể khác.

Một API có thể phản hồi:

```json
{
  "error": "SEARCH_CONTEXT_EXPIRED",
  "message": "Ngữ cảnh tìm kiếm đã hết hạn. Hãy bắt đầu tìm kiếm mới.",
  "restartRequired": true
}
```

HTTP status có thể là `410 Gone` hoặc một contract khác phù hợp client. Quan trọng là phân biệt **cursor hết hạn** với **không còn kết quả** hoặc **truy vấn không hợp lệ**.

### 16.1. Đọc trang tiếp theo có thể lỗi do shard unavailable

PIT không bảo đảm sống qua mọi node/shard failure. Nếu thiếu shard, lỗi `NoShardAvailableActionException` hoặc các dấu hiệu shard failures cần được xử lý. Một job yêu cầu đủ dữ liệu phải dừng và tạo một job/snapshot mới theo chiến lược đối soát, không nhảy trang mất dữ liệu.

### 16.2. Không dùng PIT mới với cursor cũ

Bất biến:

```text
PIT_ID + QUERY + SORT + SEARCH_AFTER
là một bộ ngữ cảnh, không tách rời.
```

Mất PIT nghĩa là mất snapshot. Nếu muốn resume long-running export, cần một **checkpoint nghiệp vụ** có ID/boundary ổn định riêng, không trộn `_shard_doc` mới/cũ.

### 16.3. Cursor có thể bị dùng đồng thời

Nếu cùng cursor được gửi hai lần từ hai tabs hoặc retry cùng HTTP request, hai lần có thể trả cùng page. Với user-facing UI, đây có thể chấp nhận. Với export side effects, cần idempotency theo **document ID + index generation + job ID** để tránh áp dụng lại.

Không coi cursor là một queue message đảm bảo at-most-once; nó chỉ là trạng thái đọc.

## 17. Cách đóng PIT và xử lý resource leak

Elasticsearch REST:

```http
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
```

OpenSearch REST có API xóa PIT khác:

```http
DELETE /_search/point_in_time
{
  "pit_id": "LATEST_PIT_ID"
}
```

Đoạn OpenSearch chỉ minh họa mục tiêu/shape cho phiên bản hỗ trợ; kiểm tra endpoint/JSON body và quyền ở version đang chạy, không dùng endpoint Elasticsearch mặc định.

### 17.1. Luồng cleanup đáng tin hơn chỉ dựa vào finally

Trong một backend stateless, trang 1 và trang 2 có thể đến hai pods khác nhau; client có thể rời trang không gửi cancel. Ngoài `try/finally` của một request:

- Đặt PIT TTL tương đối ngắn.
- Cung cấp endpoint cancel search nếu phù hợp.
- Ghi ownership/expiry trong server-side cursor manager khi cần.
- Theo dõi open contexts và tiến hành cleanup khi quota bị vượt.
- Không lưu PIT ID vào public log/tracing label.
- Nếu cleanup lỗi, log có kiểm soát và chờ expiry, không crash toàn API nếu primary business outcome đã kết thúc.

### 17.2. Có thể PIT ID đổi giữa các page

Mỗi request/response nên cập nhật `pitId` trong cursor mới; cleanup cuối cùng sử dụng **ID mới nhất** của lượt tìm. Khi nhiều requests song song, phải thiết kế cách chọn/giữ PIT references theo API engine và tránh cạnh tranh sửa state khiến client nhận cursor cũ.

### 17.3. Chống leak khi user không bấm “hủy”

Có thể áp tối đa N PITs / user, giới hạn TTL, dừng tạo PIT mới khi quota vượt, và dùng asynchronous cleanup/reaper theo nhu cầu sản phẩm. Không cho endpoint search mở một PIT mới mỗi lần refresh trang đầu mà không có chính sách quản lý.

## 18. `scroll`: khi nào nên dùng cho batch processing?

Scroll tạo một search context gắn với một truy vấn ban đầu và trả các batches liên tiếp. Trong Elasticsearch, scroll được thiết kế cho các công việc đọc nhiều dữ liệu, không phải lựa chọn ưu tiên cho UI realtime.

Khởi tạo:

```http
POST /products/_search?scroll=1m
{
  "size": 500,
  "sort": ["_doc"],
  "query": {
    "term": { "tenantId": "tenant-A" }
  }
}
```

Response có `_scroll_id`, dùng ở các lần lấy batch tiếp:

```http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "LATEST_SCROLL_ID"
}
```

Đọc tới khi response không còn hits, sau đó xóa scroll context:

```http
DELETE /_search/scroll
{
  "scroll_id": ["LATEST_SCROLL_ID"]
}
```

### 18.1. Scroll khác PIT + search_after thế nào?

| Đặc điểm | Scroll | PIT + search_after |
| --- | --- | --- |
| Ngữ cảnh đọc | Search context gắn với query ban đầu | PIT tách khỏi query, các search vẫn phải đồng bộ query/sort |
| Trang tiếp | `scroll_id` | Last sort values + PIT ID |
| Mục tiêu điển hình | Batch/legacy export, reindex | Deep UI và scan theo cursor |
| Snapshot | Phản ánh trạng thái chỉ mục khi bắt đầu scroll theo engine | Giữ trạng thái index lúc mở PIT |
| Tài nguyên | Open scroll context | Open PIT context, pinned segments |
| Retry page | Scroll cursor state có thể đã tiến | `search_after` request có thể lặp lại cùng cursor, cần xử lý trùng phía consumer |
| Kết thúc | Clear scroll | Close PIT |

Ở OpenSearch, tài liệu nêu scroll gắn query, có thể **tiến trạng thái khi gọi scroll**; nếu response trang bị mất, gọi lại có thể tiếp tục sang trang tiếp thay vì trả trang cũ. Không coi scroll là API replay trang tùy ý.

### 18.2. Khi nào scroll không phù hợp?

- UI “trang 1/2/3” với nhiều người dùng mở lâu.
- Một tab người dùng có thể nghỉ 20 phút rồi mới tải tiếp.
- Hệ cần truy vấn/sort thay đổi giữa các trang.
- Muốn random access page 999.
- Cần checkpoint bền qua cluster restart/node failure.
- Khi công cụ PIT + search_after phù hợp hơn trên engine/version hiện tại.

### 18.3. `_doc` là thứ tự nội bộ, không phải nghiệp vụ

Scroll có thể tối ưu scan theo `_doc` nếu không cần sort nghiệp vụ. `_doc` không có nghĩa document order ổn định cho người dùng hoặc giữa các snapshots. Không đưa thứ tự này làm hợp đồng hiển thị “mới nhất”.

### 18.4. Đừng giữ scroll context vô hạn

Scroll cũng giữ segments/files/resources. Cần clear scroll và giới hạn TTL, pages, số contexts per client, memory/CPU và volume ghi. Lỗi giữa batch không phải lý do giữ context hàng giờ.

## 19. Java batch export: backpressure và idempotent consumers

Với 2 triệu hits và `size=500`, số request cỡ:

\[
2{,}000{,}000 / 500 = 4{,}000\ \text{pages}
\]

Điều này chưa tính retry, shard failures hoặc số hits thay đổi trong index nếu không dùng PIT.

Thay vì:

```java
List<ProductDocument> everything = new ArrayList<>();
while (hasNextPage()) {
    everything.addAll(fetchPage());
}
sendEverythingToDownstream(everything);
```

nên:

```java
for (;;) {
    Page<ProductDocument> page = fetchNextPage(cursor);

    for (ProductDocument doc : page.items()) {
        sink.writeIdempotent(jobId, doc.id(), doc);
    }

    sink.flushOrCheckpoint();
    cursor = page.nextCursor();

    if (cursor == null) {
        break;
    }
}
```

Đây là **pseudocode Java**; các kiểu `Page`/`sink` do dự án định nghĩa. Ý tưởng: xử lý **batch có giới hạn**, checkpoint khi kết quả downstream đã bền và không giữ toàn bộ dataset trên heap.

### 19.1. Checkpoint phải theo trạng thái đã xử lý bền

Nếu Java lưu cursor sau khi fetch page nhưng trước khi ghi xong page vào destination, crash có thể làm **mất** các documents của page đó khi resume.

Nếu ghi page xong rồi lưu cursor, crash trước checkpoint có thể khiến page được xử lý **lặp**. Bởi vậy consumer/sink phải idempotent, ví dụ upsert theo `documentId + indexGeneration + jobId`, hoặc có transaction/checkpoint phù hợp.

### 19.2. Snapshot không giải quyết exactly-once side effect

PIT bảo đảm một tập hits ổn định trong thời gian sống, nhưng không đảm bảo downstream chỉ ghi mỗi hit đúng một lần trước/sau crash. Exactly-once ở mức business đòi thiết kế sink/checkpoint/idempotency riêng.

### 19.3. Không cho job giữ PIT cả ngày bằng heartbeats vô hạn

Nếu export dài nhiều giờ, PIT retention có thể tăng disk/file handles, gặp failures/restarts. Cân nhắc:

- Nhiều batch/partition theo time bucket với checkpoint riêng.
- Một ingestion watermark từ nguồn authoritative.
- Rebuild projection từ event log/CDC.
- Reindex/transform API chuyên dụng của search engine khi phù hợp.
- Ghi trước data snapshot source và replay events sau watermark.
- Job restart hoàn toàn hoặc scan theo immutable keys nếu PIT mất.

Chọn chiến lược dựa trên RPO/RTO/correctness của công việc, không mặc định một PIT dài là có thể phục hồi sau mọi lỗi.

## 20. Không thể “đến trang số 10.000” tức thì bằng search_after

Keyset pagination hoạt động tuần tự:

```text
cursor0 -> page1 -> cursor1
cursor1 -> page2 -> cursor2
...
cursor9999 -> page10000
```

Muốn đi thẳng trang 10.000, cần:

- Lưu checkpoints/cursors tại các mốc.
- Dùng offset nếu độ sâu còn đủ nhỏ và SLA cho phép.
- Thiết kế domain range/buckets để truy cập trực tiếp.
- Thay UI page number bằng **Next/Previous**, “Load more” hoặc “Jump to date”.

Không tự tạo cursor trang 10.000 bằng `page*size`; đó là offset và đánh mất lợi ích của `search_after`.

### 20.1. Previous page cần state

Có thể lưu stack các cursor đầu trang trong browser hoặc server session. Nếu muốn reverse paging, có thể đảo sort và dùng cursor/boundary phù hợp, nhưng cần kiểm thử thứ tự và inclusivity/exclusivity; không đơn giản đảo giá trị trong `search_after` rồi mong ra trang trước đúng.

### 20.2. Dừng ở đâu nếu không track total hits?

Với page size 25:

- Nếu trả 0 hits: hết trang.
- Nếu trả ít hơn 25 hits với response thành công/đầy đủ: thường đã hết tập kết quả.
- Nếu trả đúng 25 hits: có thể còn, cần một query tiếp theo mới biết chắc nếu không yêu cầu lookahead.
- Nếu request timed_out/partial shard: không tuyên bố hết tập kết quả.

API có thể lấy `size+1` để xác định hasMore trong một số chiến lược, nhưng với PIT + sort values/cursor phải cẩn thận **không làm mất cursor boundary** của hit trả lại cuối cùng.

## 21. Chính sách về `total hits` trong UI

Một trang tìm kiếm thường hiển thị:

```text
Khoảng 10.000+ kết quả
hoặc
Tìm thấy 12.351 kết quả
```

Trong Elasticsearch, `hits.total` có thể có `relation: "eq"` hoặc `"gte"` tùy mức tracking. Khi `track_total_hits=false`, bạn có thể không có exact total.

Không hiển thị “Có chính xác 10.000 kết quả” chỉ vì engine trả threshold 10.000 và relation gte.

### 21.1. Exact count có chi phí

Đối với tìm kiếm giao diện, tổng số kết quả chính xác trên query đắt có thể không cần thiết. Có thể dùng số xấp xỉ hoặc chỉ hiển thị nút “Xem thêm”.

Đối với reconciliation/audit, exact count có thể là một yêu cầu, nhưng **count một thời điểm** và **export qua nhiều trang** cần dùng cùng snapshot/watermark để đối chiếu có ý nghĩa.

### 21.2. Facets/aggregations là kết quả khác hits

Một trang có facets category/price có thể yêu cầu aggregations trên toàn tập kết quả, không chỉ 25 hits. PIT + search_after giữ ngữ cảnh index cho các yêu cầu liên quan, nhưng cần quyết định có tính lại aggregations trên từng trang hay chỉ lần đầu.

Scroll trong Elasticsearch có thể chỉ cung cấp aggregations ở response ban đầu theo tài liệu, không coi mọi scroll page là một truy vấn aggregation mới.

## 22. Lỗi có thể tạo trang thiếu mà HTTP vẫn thành công

Search responses có thể có:

- `timed_out=true`.
- `_shards.failed > 0`.
- `_shards.failures` mô tả shard lỗi.
- Partial results được bật theo request/cluster.
- PIT đã mất shard context.
- Một số dữ liệu bị loại bởi auth/query khác đi giữa trang.

Nếu ứng dụng chỉ kiểm tra HTTP 200 rồi phát cursor tiếp theo, export có thể “thành công” nhưng thiếu dữ liệu.

### 22.1. Phân loại outcome

| Tình huống | Outcome gợi ý | Phương án |
| --- | --- | --- |
| Search page đầy đủ | `PAGE_OK` | Trả hits và cursor |
| Không còn hits, response đầy đủ | `END_OF_RESULTS` | Close PIT |
| PIT không còn | `CURSOR_EXPIRED` | Reset/restart, không nối cursor cũ |
| Cursor signature sai | `INVALID_CURSOR` | Reject, không gọi engine |
| Tenant/query fingerprint khác | `CURSOR_SCOPE_MISMATCH` | Reject, yêu cầu search mới |
| Shard failure/partial result | `INCOMPLETE_PAGE` | Retry an toàn hoặc restart theo policy |
| Search timeout | `RETRYABLE_OR_FAILED` | Bounded retry, giữ nguyên cursor khi phù hợp |
| Cluster overload | `UNAVAILABLE` | Backoff/jitter, concurrency cap |
| Parse/mapping lỗi | `SCHEMA_ERROR` | Không silently skip document quan trọng |
| Auth bị thu hồi | `FORBIDDEN` | Không tiếp tục đọc PIT |

### 22.2. Không tiến cursor nếu page chưa xử lý thành công

Nếu response partial, hoặc consumer chỉ xử lý 80/100 documents rồi crash, lưu cursor của hit 100 sẽ mất 20 documents. Kết quả read cursor và **checkpoint xử lý** phải được tách rõ.

### 22.3. Retry nguyên request có thể trả trùng page

Với PIT + search_after, retry cùng PIT/query/sort/`lastSort` thường trả lại cùng vị trí trong snapshot (giả sử context còn và không lỗi). API nên cho phép lặp lại request; consumer idempotent xử lý side effect để tránh duplicate.

## 23. OpenSearch: cùng ý tưởng nhưng cần kiểm tra endpoint và phiên bản

OpenSearch có các phương thức phân trang:

- `from/size` cho vài trang đầu.
- `search_after` cho kết quả sâu, nhưng không tự snapshot.
- Scroll search cho batch dựa trên một search context.
- **PIT + search_after** cho phân trang ổn định trên một tập dữ liệu được chụp.

PIT được giới thiệu trong OpenSearch 2.4; phiên bản cluster/managed service thực tế quyết định API/giới hạn có sẵn.

### 23.1. Khác biệt endpoint

| Hành động | Elasticsearch | OpenSearch |
| --- | --- | --- |
| Tạo PIT | `POST /products/_pit?keep_alive=1m` | `POST /products/_search/point_in_time?keep_alive=1m` |
| Search với PIT | `POST /_search` và body `pit` | `GET/POST /_search` và body `pit` theo API |
| Nhận PIT ID | `id` ở open, `pit_id` ở search | `pit_id` theo response API |
| Xóa PIT | `DELETE /_pit` | `DELETE /_search/point_in_time` |

Elasticsearch Java API Client `co.elastic.clients.elasticsearch` và OpenSearch Java client **không phải** hai thư viện có thể thay package import là chạy. Serialization/API shape và supported versions khác nhau. Tách adapter theo loại engine hoặc dùng REST client có contract được test thay vì gom tất cả dưới tên "Elastic".

### 23.2. PIT của OpenSearch có thể mất khi cluster/node failure

Tài liệu OpenSearch mô tả PIT gắn vào các segments/ngữ cảnh của cluster; khi node hoặc cluster gặp lỗi, PIT có thể mất. Không coi PIT là bền vững như event log/backup.

Một job bị mất PIT phải biết **restart** và dedup xử lý; `search_after` cũ không chứng minh vị trí tương ứng trong snapshot mới.

### 23.3. OpenSearch scroll có rủi ro page loss khi lỗi

Scroll gắn với query và tiến trạng thái; theo tài liệu, một scroll request có thể làm cursor tiến, nên nếu trang lỗi/mất response, retry không luôn có ngữ nghĩa replay page. Đây là lý do PIT + search_after thường phù hợp hơn cho deep pagination tương tác và job có khả năng retry theo một cursor mốc.

### 23.4. Giới hạn PIT là quota vận hành

OpenSearch có giới hạn như `search.max_open_pit_context` theo node và `point_in_time.max_keep_alive` theo cluster; giá trị mặc định/tên setting theo phiên bản. Không hardcode một mức quota từ tài liệu mới vào deployment cũ.

Theo dõi contexts đang mở, pinned segments và lỗi tạo PIT do quota, thêm rate limit/quota theo tenant.

## 24. Apache Solr: `cursorMark` là logical cursor, không tự snapshot

Apache Solr có basic pagination `start/rows` tương tự `from/size`. Với deep pagination, Solr hỗ trợ `cursorMark`:

Trang đầu:

```http
GET /solr/products/select?q=keyboard&rows=100&sort=createdAt%20asc,id%20asc&cursorMark=*
```

Response có `nextCursorMark`; trang sau dùng nó làm `cursorMark`. Việc dừng thường được xác định khi `cursorMark` hiện tại **bằng** `nextCursorMark`, với điều kiện request không có partial results và sort không bị biến động theo cách phá cursor semantics.

### 24.1. Bắt buộc sort có uniqueKey

Solr yêu cầu sort clauses của cursor chứa **uniqueKey field** như `id`. Ví dụ:

```text
sort=createdAt asc,id asc
```

Nếu chỉ sort `createdAt` mà nhiều documents trùng, cursor không biết phải tiếp tục từ document nào trong nhóm cùng sort value.

### 24.2. Solr cursorMark không giữ snapshot trên server

CursorMark là **logical mark từ sort values**, không phải một search context server-side giữ toàn bộ dataset. Nếu index thay đổi giữa requests, kết quả có thể biến động. Đây là khác biệt quan trọng với PIT.

Nếu job bắt buộc một snapshot bất biến, phải tìm cơ chế snapshot/replica/searcher view hoặc chiến lược checkpoint khác phù hợp Solr deployment; không gọi cursorMark một mình là “PIT của Solr”.

### 24.3. Cẩn trọng với `NOW` và score

Solr khuyến cáo khi sort có date math tương đối `NOW`, phải giữ một giá trị NOW cố định giữa các trang, nếu không sort values có thể thay đổi dù documents không đổi. Sort theo `score` trên nhiều replicas cũng có thể chênh do thống kê term, dẫn tới duplicate/skip; cần đánh giá routing/preference/replica behavior theo hướng dẫn Solr.

### 24.4. Partial results làm điều kiện dừng không đáng tin

Nếu Solr response có `partialResults=true` do `timeAllowed`, việc nextCursorMark bằng cursorMark không chứng minh đã duyệt hết. Phải xử lý partial response/retry với điều kiện phù hợp; không đánh dấu export hoàn tất.

## 25. MongoDB: skip/limit khác keyset và snapshot read

MongoDB `find` có `skip/limit`:

```javascript
db.products.find({ tenantId: "tenant-A" })
  .sort({ createdAt: -1, _id: 1 })
  .skip(100000)
  .limit(100)
```

Offset sâu có thể tốn công dù index phù hợp; concurrent inserts/deletes trước offset có thể làm dịch trang. Thay bằng keyset condition trên **cặp sort keys**:

```javascript
db.products.find({
  tenantId: "tenant-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T08:00:00Z") } },
    {
      createdAt: ISODate("2026-11-29T08:00:00Z"),
      _id: { $gt: ObjectId("...") }
    }
  ]
}).sort({ createdAt: -1, _id: 1 }).limit(100)
```

Điều kiện trên tương ứng sort `createdAt DESC, _id ASC`. Để chạy nhanh cần index thích hợp theo tenant/createdAt/_id và kiểm tra `explain`.

### 25.1. Keyset không tự là snapshot MongoDB

Một MongoDB query ở T0 và query tiếp theo ở T1 có thể thấy dữ liệu đã thay đổi. Dùng `_id` làm tiebreaker giúp thứ tự toàn phần, nhưng document cập nhật `createdAt` vẫn có thể di chuyển qua cursor.

MongoDB có các cơ chế read concern/snapshot sessions/transactions theo topology/version, nhưng **không đồng nghĩa** một chuỗi HTTP pages độc lập mặc nhiên cùng snapshot. Nếu cần snapshot nguồn, phải chọn workflow/read concern/transaction lifecycle phù hợp, có giới hạn tài nguyên và thời gian.

### 25.2. MongoDB Atlas Search và token phân trang

Các phiên bản tính năng Atlas Search có khả năng search pagination qua token như `searchSequenceToken`, `searchAfter`/`searchBefore`. API, sort và độ ổn định của token phụ thuộc phiên bản và search feature. Không thay token của Atlas Search bằng MongoDB `ObjectId` rồi coi hai cơ chế tương đương, cũng không mặc định token giúp snapshot bất biến qua mọi index update.

### 25.3. MongoDB Change Streams là cơ chế khác

Change stream resume token dùng để tiếp tục **dòng sự kiện thay đổi**, không phải cursor trang tiếp theo của một kết quả full-text search. Một kiến trúc có thể dùng snapshot ban đầu + CDC replay để rebuild search index, nhưng cần xác định ranh giới watermark và guarantee của nguồn.

## 26. DynamoDB, Cassandra, Neo4j, Redis: cursor không cùng semantics

Module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` sử dụng nhiều NoSQL. Từ “cursor” hoặc “paging state” trong từng kho không hàm ý bảo đảm giống PIT.

| Kho | Cơ chế duyệt thường gặp | Có tự giữ snapshot bất biến cho nhiều request? |
| --- | --- | --- |
| **DynamoDB** | `Query/Scan` với `LastEvaluatedKey`, `ExclusiveStartKey` | **Không**; ngay cả strong read từng request không tạo snapshot toàn lượt |
| **Cassandra** | Java Driver paging state/`fetchNextPage`, clustering-key range | **Không mặc nhiên**; replica/TTL/tombstone changes ảnh hưởng |
| **Neo4j** | Cypher query, ordered keyset, transaction/session | Bookmark là causal consistency, không tự snapshot cho các HTTP requests độc lập |
| **Redis** | `SCAN`/`HSCAN` cursor | **Không**; có thể lặp, dữ liệu thay đổi giữa scan |
| **MongoDB** | Keyset / driver cursor / tùy chọn snapshot read | Tùy transaction/read concern và lifecycle |
| **Elasticsearch/OpenSearch** | PIT + `search_after` | Có snapshot của **search index** trong phạm vi PIT và thời hạn sống |
| **Solr** | `cursorMark` với uniqueKey | Không tự snapshot |

### 26.1. DynamoDB `LastEvaluatedKey`

Một `Query` có thể trả `LastEvaluatedKey` khi cần tiếp tục. Request sau truyền key này làm `ExclusiveStartKey`; đây là **bookmark vị trí duyệt**, không phải snapshot.

Đặc biệt, `Limit` của DynamoDB có thể giới hạn số items được **đánh giá**, trong khi `FilterExpression` làm số items trả về ít hơn. Một trang trả `Items=[]` vẫn có thể có `LastEvaluatedKey` → **chưa hết dữ liệu**.

GSI của DynamoDB chỉ có eventual consistency; `ConsistentRead=true` không hợp lệ với GSI. Không dùng việc Query GSI ít kết quả làm bằng chứng snapshot/export hoàn tất.

### 26.2. Cassandra paging state

Driver có paging state để tiếp tục đọc result. Nó phụ thuộc query, serialization, protocol/version và server; cần coi là opaque, có kiểm soát quyền. Cassandra paging qua các pages không mặc nhiên là một transaction snapshot. Hết TTL hoặc compaction/tombstones, concurrent writes và consistency level vẫn có thể ảnh hưởng hành vi.

Nếu cần export ổn định, có thể thiết kế time buckets immutable, watermark và idempotent sink thay vì dùng paging state như một snapshot global.

### 26.3. Neo4j bookmarks không phải pagination cursor

Neo4j bookmark dùng để bảo đảm **đọc thấy thay đổi mà transaction phụ thuộc**. Nó không đại diện cho trang tiếp theo trong một danh sách sort. Để phân trang một query graph, vẫn phải chọn `ORDER BY` ổn định và keyset/transaction strategy phù hợp.

### 26.4. Redis SCAN không duyệt snapshot

`SCAN` được dùng để iterate keyspace với batch phù hợp, nhưng kết quả có thể lặp và thay đổi khi keys được thêm/xóa; completion cursor 0 không chứng minh từng key đã tồn tại ở một mốc thời gian. Không dùng `KEYS *` để trả về millions keys production, cũng không coi `SCAN` là data export có snapshot/bảo đảm exactly-once.

## 27. Search index là projection: snapshot ở đâu mới đủ cho nghiệp vụ?

Giả sử nguồn MongoDB lưu order, Elasticsearch index các thuộc tính có thể tìm:

```mermaid
flowchart LR
    CLIENT["Order service"] --> M[("MongoDB source")]
    M --> OUT["Outbox / CDC"]
    OUT --> IDX[("Elasticsearch search index")]
    IDX --> API["Search API PIT + search_after"]
    API --> USER["User / export job"]
```

PIT mở lúc 10:00 sẽ bao gồm các documents **đã được index và refresh** trước khi snapshot được lấy. Nếu outbox từ 09:59 chưa được xử lý tới 10:00, PIT không thể tự “đoán” orders còn thiếu trong MongoDB.

### 27.1. Định nghĩa watermark

Nếu export đòi “tất cả orders tới sequence N”, nên dùng một **watermark đã xác minh** rằng search projection đã ứng dụng mọi event ≤ N trước khi mở PIT. Tùy pipeline, có thể cần:

- Sequence/version đơn điệu từ source/outbox.
- Ingestion checkpoint bền.
- Refresh visibility barrier của search index.
- Xác nhận không còn backlog trước watermark.
- Reconciliation sau export và xử lý duplicate events.

Không chọn `Instant.now()` tùy ý rồi tin Elasticsearch đã nhận mọi record trước đó.

### 27.2. Tách tính nhất quán của dữ liệu và tính nhất quán của hiển thị

- **Source consistency:** MongoDB/Cassandra có dữ liệu nghiệp vụ nào đã commit?
- **Projection freshness:** search index đã nhận đến version nào?
- **Pagination snapshot:** các trang có nhìn cùng index T0 không?
- **Authorization freshness:** người dùng còn được quyền xem tài liệu ở lúc trả response không?

Bốn câu hỏi có thể có câu trả lời khác nhau, và cần thể hiện qua SLO/monitoring riêng.

### 27.3. Khi search engine không phải nguồn sự thật

Nếu projection hỏng/mất PIT, có thể rebuild index từ nguồn. Không tạo một “search export” rồi dùng nó làm backup authoritative của tất cả đơn hàng mà không có bằng chứng về độ đầy đủ, retention và reconciliation.

## 28. Semantic, vector và hybrid search: keyset cần đặc biệt thận trọng

Full-text relevance có thể sort theo `_score`. Vector/ANN search và hybrid ranking có thể bổ sung:

- Approximate nearest neighbor algorithms.
- Re-ranking bằng model bên ngoài.
- Personalized scores theo user context.
- Kết quả chỉ gồm top-K ứng viên ở một giai đoạn.
- Search pipeline thay đổi giữa các requests.

Nếu một API định nghĩa “top 100 vector neighbors” ở mỗi page, chạy lại query với approximate search không nhất thiết tạo một **danh sách toàn phần bất biến** chỉ vì truyền `search_after`.

### 28.1. Đặt điều kiện tiên quyết

Trước khi triển khai deep pagination vector/hybrid cần xác minh:

1. Tính năng search của engine/version có hỗ trợ `search_after` với loại query đó không?
2. PIT có được hỗ trợ trong cùng query/ranking pipeline không?
3. Sort key/score có deterministic trong cùng context không?
4. Mô hình embeddings, query vector, filters và rescorer có giữ nguyên không?
5. Candidate set/top-K có đủ lớn cho số trang muốn duyệt không?
6. Các thay đổi index/model có bị chặn/định phiên bản trong lượt duyệt không?

Nếu không có bảo đảm, UI nên chỉ cho xem một số kết quả top-K hoặc dùng cơ chế retrieval được thiết kế riêng thay vì quảng cáo “duyệt hết mọi hàng triệu matches vector” với cursor tùy ý.

### 28.2. Một score bằng nhau không đủ để xác định thứ tự

Nếu nhiều kết quả cùng score, cần tie-breaker duy nhất. Không dùng `_score DESC` rồi tự cho rằng distributed search sẽ trả thứ tự giống nhau qua các replicas/refresh.

## 29. Thiết kế API tìm kiếm trong Java

Có thể tách phần điều phối:

```java
public record SearchRequest(
    String keywords,
    int requestedSize,
    String cursor
) {}

public record ProductView(
    String productId,
    String title,
    double relevance
) {}

public record SearchResponsePage(
    java.util.List<ProductView> hits,
    String nextCursor,
    boolean stableSnapshot
) {}
```

`stableSnapshot` không phải field bắt buộc: nếu API có hai chế độ `LIVE` và `SNAPSHOT` thì có thể giúp client hiểu guarantee. Không tuyên bố stable=true khi chỉ dùng search_after không PIT.

### 29.1. Luồng điều phối đề xuất

```mermaid
flowchart TD
    IN["GET /search/products"] --> AUTH["Authenticate + resolve tenant"]
    AUTH --> VAL["Validate size/query/cursor"]
    VAL --> C{"Cursor present?"}
    C -->|No| PIT["Open PIT or choose live mode"]
    C -->|Yes| VER["Verify signature, scope, expiry"]
    PIT --> BUILD["Build canonical query and sort"]
    VER --> BUILD
    BUILD --> SEARCH["Execute one page"]
    SEARCH --> HEALTH{"Full response? No shard failure?"}
    HEALTH -->|No| ERR["Return explicit incomplete/expired error"]
    HEALTH -->|Yes| NEXT{"More results?"}
    NEXT -->|Yes| SIGN["Sign cursor incl. latest PIT and sort"]
    NEXT -->|No| CLOSE["Close PIT"]
    SIGN --> RESP["Return page"]
    CLOSE --> RESP
```

### 29.2. Giới hạn request size và tự động giảm tải

Ví dụ policy:

```text
min size = 1
default size = 25
max UI size = 100
export batch size = 500 (job riêng)
PIT keep_alive = 1m (có thể khác theo workload)
max open searches per tenant = theo capacity test
```

Đây là **ví dụ policy**, không phải một giới hạn dịch vụ cố định. Chọn theo performance benchmark, resource budget, user behavior và SLA.

### 29.3. Không nhận arbitrary JSON query từ browser

Nếu client có thể tùy ý truyền body search và PIT ID, họ có thể thay tenant filter, sort hoặc query phức tạp để dò dữ liệu/DoS. Xây query ở backend theo parameters whitelist (keyword, category, bounded price range), xác minh auth và giới hạn expensive query types.

### 29.4. Cursor fingerprint không làm service stateless tuyệt đối

Một token đã ký giúp server không cần lưu mọi query state, nhưng PIT vẫn là **tài nguyên server-side của search cluster**. Nếu backend cần đóng PIT của tab bị bỏ, có thể cần registry/quota hoặc chấp nhận cleanup qua TTL. Đánh giá tradeoff stateful registry vs leak risk.

## 30. Bảo mật và riêng tư khi giữ snapshot lâu

Một ngữ cảnh search đã mở có thể tiếp tục tham chiếu tới tài liệu cũ dù nguồn đã sửa/xóa dữ liệu.

Các rủi ro:

- User mất quyền nhưng cursor cũ còn hoạt động.
- Tenant khác tái dùng cursor bị đánh cắp.
- Thay filter/query qua token chưa xác thực để đọc dữ liệu nhạy cảm.
- PIT giữ nội dung cũ sau khi đã có yêu cầu xóa/retention.
- Logs ghi raw PIT IDs, query parameters hoặc document IDs nhạy cảm.
- Một user tạo quá nhiều PIT gây resource exhaustion.

### 30.1. Những biện pháp tối thiểu

1. Xác thực và kiểm tra tenant/ACL **mỗi lần** tải trang tiếp.
2. Dùng cursor có ký/xác thực hoặc state server-side, thời hạn ngắn.
3. Không cho cursor thay đổi index/query/sort ngoài whitelist.
4. Giới hạn per-user/per-tenant PIT contexts và requests.
5. Không trả toàn bộ `_source` nếu API chỉ cần một số fields.
6. Đặt field-level redaction cho PII.
7. Có quy tắc vô hiệu hóa phiên tìm kiếm khi auth/role thay đổi.
8. Đánh giá data deletion/privacy khi snapshot còn giữ old segments.
9. Dùng TLS/least privilege giữa Java và search cluster.
10. Audit việc export/scan khối lượng lớn.

### 30.2. PIT không phải biện pháp giữ dữ liệu theo yêu cầu pháp lý

Snapshot search chỉ phục vụ ngữ cảnh đọc tạm thời. Không giữ một PIT để “lưu” tài liệu audit dài hạn; nếu cần archive phải dùng storage/backup/retention có thể kiểm chứng.

### 30.3. Cần chính sách với tài liệu bị thu hồi quyền giữa trang

Nếu user bị thu hồi quyền với một document sau T0 nhưng trước T1, việc PIT còn trả document không cho phép ứng dụng hiển thị nó nếu policy yêu cầu quyền hiện tại. Có thể re-authorize trước khi serialize response hoặc dùng một layer security policy thích hợp.

Điều đó có thể khiến **số hits trả về < page size**, dù engine trả đủ; khi ấy API cần xác định cách lấp trang và cursor theo **hits đã được scan** chứ không chỉ hits đã hiển thị, tránh vòng lặp/skip.

## 31. Hiệu năng: chi phí truy vấn, tài nguyên và backpressure

Những metrics cần theo dõi:

| Nhóm | Tín hiệu | Mục đích |
| --- | --- | --- |
| Query latency | P50/P95/P99 theo search mode | SLA shallow/deep |
| Heap/CPU | Search thread pool queue/rejections | Deep paging gây quá tải |
| Shards | Failed/timed_out shards, coordinator load | Không trả pages thiếu |
| PIT | Open PIT count, tuổi, quota errors | Phát hiện leaks |
| Scroll | Open scroll contexts, clear failures | Cleanup |
| Segments | Retained segments, disk/file handles | Chi phí snapshot |
| Fetch | Page size, bytes per page, time per page | Backpressure/throughput |
| Cursor | Invalid/tampered/expired/restart counts | UX và security |
| Business | Duplicate/skip theo export job, sink retry | Correctness |
| Projection | CDC/outbox lag, watermark age | Độ tươi search index |
| Access control | Forbidden cursor reuse, cross-tenant attempts | Data isolation |

Tên metric cụ thể phụ thuộc Elasticsearch/OpenSearch version, exporter và managed service. Đo trên deployment thực, không copy dashboard qua engines mà không đối chiếu.

### 31.1. Ảnh hưởng của page size

- Quá nhỏ: nhiều round trips, tổng overhead lớn.
- Quá lớn: response lớn, heap/GC tăng, query dài, khó retry.
- Độ sâu không phù hợp: `from/size` tăng chi phí với offset.
- Batch export: throughput tốt khi có **bounded concurrency** và sink đủ nhanh.

Một job nên có đồng thời tối đa N pages/partitions và giới hạn queue. Nếu downstream chậm, phải áp backpressure; không tiếp tục fetch cho tới khi JVM OOM.

### 31.2. PIT count tối đa theo cluster, không chỉ theo app

Một ứng dụng có thể có nhiều pods; quota per-pod không bảo đảm tổng PIT contexts của cả hệ nhỏ. Cần global/shared quota hoặc resource-aware admission control khi số người dùng lớn.

### 31.3. Đừng tính hiệu suất chỉ theo page latency

Nếu một query trả page sau 20 ms nhưng bỏ sót 1% data do partial shards, đó không phải hệ tốt. Measure throughput **cùng correctness metrics**: total eligible, seen unique IDs, duplicates, missing, source watermark, completion status và retry cost.

## 32. Ma trận kiểm thử phân trang và snapshot

| Kịch bản | Điều phải xác minh |
| --- | --- |
| `from/size` với 3 trang đầu | Kết quả đúng, giới hạn kích thước |
| Offset sâu quá result window | Có validation/error, không nâng limit vô ý |
| Sort có trùng timestamps | Thứ tự toàn phần nhờ tiebreaker/PIT |
| Sort field thiếu mapping | Fail rõ, không silent skip |
| `search_after` không PIT, index thay đổi | Hiểu duplicate/skip có thể xảy ra |
| PIT + search_after, chèn document | Document mới không chen vào snapshot T0 |
| PIT + search_after, xóa document | Đọc tiếp theo view T0 theo semantics |
| PIT + search_after, update sort field | Không đổi vị trí trong cùng PIT |
| PIT ID đổi trong response | Client dùng latest ID |
| Search request có index + PIT | Bị từ chối/adapter không phát sai request |
| Search_after thiếu `_shard_doc` | Không làm mất tiebreaker của PIT |
| Thay query/filter với cursor cũ | Cursor scope mismatch bị từ chối |
| Thay tenant/role với cursor cũ | Forbidden, không lộ cross-tenant |
| Cursor tampered/sai chữ ký | Không gọi search engine |
| Cursor hết hạn | 410/restart, không dùng PIT mới với sort cũ |
| PIT close sau hết trang | Open context giảm/cleanup đúng |
| User bỏ tab không close | TTL quota/reaper giải phóng |
| Open PIT partial shards | Fail closed cho job cần đủ data |
| Shard mất giữa lượt duyệt | Error/restart policy rõ |
| Elasticsearch/OpenSearch REST endpoint | Đúng engine/version |
| Solr cursorMark không uniqueKey | Query bị reject |
| Solr partialResults | Không đánh dấu hoàn tất |
| DynamoDB LastEvaluatedKey với Items rỗng | Tiếp tục khi vẫn có key |
| Cassandra paging state + TTL | Không hứa snapshot |
| Redis SCAN với keyspace thay đổi | Dedup/định nghĩa completeness |
| Import job crash sau fetch | Không bỏ sót unprocessed page |
| Import job crash trước checkpoint | Sink idempotent chống duplicate |
| Query rank/model thay đổi | Reset cursor/query fingerprint |
| ACL bị thu hồi giữa trang | Không trả document trái quyền |
| Multi-store projection lag | Watermark/SLO được kiểm chứng |

### 32.1. Test PIT trên search cluster thực

Pseudocode:

```text
1. Seed A,B,C với createdAt trùng, IDs duy nhất
2. Refresh index
3. Open PIT
4. Fetch page1, save latest PIT and last sort
5. Add document X, update B, delete C
6. Refresh index
7. Fetch remaining pages using same PIT and query/sort
8. Assert seen IDs/versions correspond to PIT snapshot
9. Close PIT
10. Start a new search; verify live view includes changes
```

Không dùng mock search client để tuyên bố PIT đảm bảo snapshot. Mock chỉ kiểm tra code gọi API đúng; integration test mới chứng minh hành vi của cluster.

### 32.2. Test lỗi mất response của page

```text
1. Fetch page 25, server trả thành công
2. Proxy drop response, Java thấy timeout
3. Retry same cursor, PIT còn sống
4. Consumer xử lý page idempotently
5. Persist checkpoint rồi mới tiến cursor
```

Điều cần chứng minh là **không bỏ sót side effects** và không gửi một cursor đã tiến khi consumer chưa commit.

### 32.3. Test resource leak

Mở N lượt tìm, giả lập client ngừng gửi Next. Sau TTL/grace phù hợp, open PIT count và retained segment resources phải trở về ngưỡng vận hành dự kiến. Nếu phát hiện tăng vô hạn, cần sửa cleanup/quota.

## 33. Bài tập tình huống

### Bài tập A: 50.000 trang kết quả tìm kiếm

UI yêu cầu page 50.000 với size=20 trên Elasticsearch, code dùng `from = page*size`.

**Yêu cầu:** giải thích chi phí, đề xuất API thay thế.

**Gợi ý:** deep offset trên shards tốn CPU/heap; dùng `search_after` + PIT, thay random page bằng nextCursor/scroll theo thời gian hoặc buckets.

### Bài tập B: Search_after vẫn bị trùng

Một ứng dụng dùng sort `createdAt DESC`, `search_after` và không có PIT; nhiều documents cùng createdAt, index tiếp tục ghi.

**Yêu cầu:** nêu hai nguyên nhân trùng/bỏ sót.

**Gợi ý:** sort không toàn phần và dataset/ranking thay đổi giữa requests. Dùng tiebreaker duy nhất và PIT khi cần snapshot.

### Bài tập C: PIT ID hết hạn

User giữ tab 10 phút nhưng PIT keep_alive chỉ 1 phút; request tiếp dùng cursor cũ.

**Yêu cầu:** API phải phản hồi thế nào?

**Gợi ý:** trả lỗi cursor expired/reset; không mở PIT mới và gắn search_after chứa `_shard_doc` của PIT cũ.

### Bài tập D: Reindex alias giữa các trang

PIT được mở khi `products-read` trỏ index v1; sau page1, admin đổi alias sang v2.

**Yêu cầu:** page2 đọc snapshot nào? Khi nào user thấy index v2?

**Gợi ý:** PIT tiếp tục tham chiếu view của v1 theo khả năng context; user cần lượt tìm mới để thấy alias v2. Cleanup contexts và index retention ảnh hưởng cutover.

### Bài tập E: Export 2 triệu hits nhưng downstream chậm

Job có batch size=500, đọc 100 pages/s nhưng sink chỉ xử lý 10 pages/s.

**Yêu cầu:** ngăn JVM OOM và mất checkpoint.

**Gợi ý:** bounded queue, backpressure, lưu cursor **sau** sink durable ack, idempotent write; không materialize mọi result.

### Bài tập F: Solr cursorMark và sort trùng

Solr `sort=createdAt asc`, không có `id` unique key.

**Yêu cầu:** sửa query và nêu giới hạn khi index update.

**Gợi ý:** `sort=createdAt asc,id asc`; cursorMark không tự snapshot, cần chiến lược khác nếu bắt buộc nhất quán toàn lượt.

### Bài tập G: DynamoDB Query trả Items rỗng

`Query` dùng `FilterExpression`, response có `Items=[]` nhưng `LastEvaluatedKey` vẫn tồn tại.

**Yêu cầu:** có được dừng không?

**Gợi ý:** không; key cho biết vẫn có phạm vi phải đánh giá. Chỉ kết thúc theo API token/LastEvaluatedKey và correctness policy.

### Bài tập H: PIT chứa document vừa bị thu hồi quyền

Một document có trong PIT T0, nhưng owner thu hồi quyền tại T1; user vẫn dùng cursor cũ.

**Yêu cầu:** xử lý bảo mật.

**Gợi ý:** mỗi page phải recheck auth/tenant/role; PIT không cấp quyền. Dùng policy redaction/revalidation hoặc buộc reset search, không trả nguồn nhạy cảm chỉ vì old snapshot còn thấy nó.

### Bài tập I: Tính total hits chính xác

Ứng dụng dùng `track_total_hits=false`, rồi hiển thị chính xác 1.000.000 kết quả.

**Yêu cầu:** xác định vấn đề.

**Gợi ý:** không có exact total từ response; cần query/count phù hợp, nhớ PIT/watermark để so sánh cùng tập dữ liệu.

### Bài tập J: Scroll bị mất page

OpenSearch scroll response page2 bị drop; ứng dụng gửi scroll request tiếp và nhận page3.

**Yêu cầu:** phòng mất dữ liệu.

**Gợi ý:** không mặc định scroll replay được trang cũ; thiết kế idempotent/restart, hoặc dùng PIT+search_after phù hợp, checkpoint và test retry behavior theo engine/version.

## 34. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Sửa theo hướng |
| --- | --- | --- |
| Tăng `index.max_result_window` lên rất lớn | Deep offset tốn tài nguyên | `search_after` + PIT |
| Sort chỉ theo timestamp có nhiều giá trị trùng | Thiếu thứ tự toàn phần | Tiebreaker unique/PIT `_shard_doc` |
| Dùng `search_after` không PIT rồi hứa snapshot | Dữ liệu thay đổi tạo duplicate/skip | PIT hoặc nêu rõ live semantics |
| Tự dựng searchAfter từ `_source` | Sai type/giá trị sort | Dùng `hit.sort[]` nguyên dạng |
| Gửi PIT search kèm index path | Request sai/ngữ cảnh xung đột | Index chỉ ở lúc mở PIT |
| Giữ PIT ID ban đầu mãi | Có thể không dùng latest PIT ID | Cập nhật từ mỗi search response |
| PIT TTL nhiều giờ cho mọi tab | Retained segments/resource leak | TTL ngắn, close/reaper/quota |
| Mất PIT nhưng dùng sortAfter cũ với PIT mới | Sai ngữ cảnh `_shard_doc` | Reset/restart theo policy |
| Dùng scroll cho UI realtime | Chi phí và retry phức tạp | PIT+search_after/offset nông |
| Chỉ cần response HTTP 200 | Partial shard failures bị bỏ qua | Kiểm tra timed_out/_shards |
| Base64 cursor không ký | Client đổi tenant/PIT/sort | HMAC/AEAD hoặc server state |
| Đổi query/filter giữa các trang | Cursor không cùng result set | Fingerprint, reject/reset |
| Tin rằng PIT bảo vệ ACL | Old snapshot có dữ liệu bị thu hồi | Re-authorize trước trả response |
| Fetch toàn bộ hits vào List | JVM OOM | Page bounded + stream/checkpoint |
| Save cursor trước sink ack | Crash gây mất dữ liệu | Checkpoint sau write durable |
| Retry không idempotent | Trùng side effects | Upsert/dedup theo ID + job |
| Dùng DynamoDB LastEvaluatedKey như snapshot | Dữ liệu vẫn thay đổi | Cấu trúc nguồn/watermark |
| Dùng Redis SCAN như danh sách nhất quán | Lặp/bỏ sót khi keyspace đổi | Dedup, policy nguồn bền |
| PIT search index = snapshot MongoDB | Projection lag | CDC watermark/reconciliation |
| Vector ANN top-K rồi hứa duyệt toàn bộ | Không đủ ordering/candidate guarantee | Thẩm định semantics, giới hạn UI |

## 35. Checklist review trước khi triển khai

1. Endpoint là **UI nông**, **deep UI** hay **bulk export**?
2. SLO cần snapshot ổn định hay chấp nhận kết quả live biến động?
3. Có yêu cầu **no duplicate/no omission** cho toàn lượt duyệt không?
4. Sort có **tiebreaker duy nhất và ổn định** không?
5. Sort field đã có mapping/doc_values phù hợp chưa?
6. Các indices trong alias có tương thích sort type/date resolution không?
7. Có đang dùng offset sâu thay vì `search_after` không?
8. Nếu không có PIT, đã mô tả rõ duplicate/skip risk chưa?
9. Nếu có PIT, index được chọn tại open PIT và search không kèm index chứ?
10. Client có dùng **latest PIT ID** sau mỗi response không?
11. `search_after` có giữ nguyên sort values/type và bao gồm tiebreaker không?
12. Query/filter/sort/page size có giữ ổn định giữa các pages không?
13. PIT `keep_alive` có đủ cho next page nhưng không quá dài không?
14. Có close PIT khi kết thúc/cancel/error và TTL fallback không?
15. Có quota per tenant/user và metrics open contexts không?
16. Cursor có **HMAC/AEAD/server-side state** thay vì unsigned base64 không?
17. Cursor có expiry, version, query fingerprint, tenant/user/role binding không?
18. Có kiểm tra authentication/authorization trên **mọi** page request không?
19. Có chính sách xử lý dữ liệu bị thu hồi quyền trong snapshot cũ không?
20. Có reject cursor khi query hoặc sort đổi không?
21. Có xử lý PIT expired bằng restart, không nối PIT cũ/mới?
22. Có kiểm tra timed_out/shard failures/partial responses trước khi phát cursor?
23. Có hiểu `hits.total.relation` khi hiển thị số kết quả không?
24. Có giới hạn page size, bytes, số contexts, concurrency và timeout?
25. Có phân biệt scroll cursor với PIT cursor không?
26. Với Solr, `cursorMark` có uniqueKey và xem partialResults chưa?
27. Với MongoDB/DynamoDB/Cassandra, có hiểu paging không tự snapshot chưa?
28. Với Redis SCAN, có dedup và không hứa snapshot chưa?
29. Search index có thể trễ source-of-truth bao lâu? Có watermark không?
30. Batch job có checkpoint **sau durable sink ack** và idempotency không?
31. Có test document insert/update/delete giữa pages không?
32. Có test PIT expiry, shard failure, alias rollover và restart job không?
33. Có đánh giá vector/hybrid search và top-K semantics riêng không?
34. Có tài liệu engine/version để xác minh endpoints/limits không?
35. Có phân biệt **snapshot phân trang**, **snapshot nguồn**, **fresh ACL** và **read-your-writes** không?

## 36. Ghi nhớ

- **Offset pagination (`from/size` hoặc `start/rows`) dễ dùng nhưng đắt ở trang sâu**, và không tự ổn định khi dữ liệu thay đổi.
- **`search_after` là cursor theo sort values**; giữ cùng query/sort và dùng nguyên `hit.sort[]` của kết quả cuối.
- **Unique tiebreaker** giúp thứ tự xác định, nhưng **không đủ** để snapshot một index liên tục cập nhật.
- **PIT + search_after** là cơ chế phù hợp để deep pagination ổn định trong Elasticsearch/OpenSearch hiện đại, với chi phí pinned segments/search contexts.
- **PIT ID có thể thay đổi giữa requests**, cần dùng latest ID; PIT search không chỉ định lại index path.
- **PIT có TTL và có thể mất khi shard/node lỗi**; hết hạn thì reset hoặc restart, không tiếp tục với `_shard_doc` từ PIT cũ.
- **Scroll phục vụ đọc nhiều batch, không ưu tiên UI realtime**; cursor state/retry/cleanup của scroll khác PIT.
- **Solr cursorMark cần sort uniqueKey nhưng không tự giữ snapshot**; DynamoDB LastEvaluatedKey, Cassandra paging state và Redis SCAN cũng không tự cung cấp snapshot cho nhiều requests.
- **Bookmark Neo4j là causal order, không phải cursor trang tiếp theo**.
- **Search snapshot chỉ là trạng thái projection**, không chứng minh source MongoDB/Cassandra đã đồng bộ tới cùng watermark.
- **Snapshot không bảo đảm quyền truy cập hiện tại hoặc exactly-once downstream**; cần auth mỗi page, idempotent sink và checkpoint.
- **Partial shard results, timeouts và cursor tampering phải được xử lý rõ**, không im lặng coi như đã hết kết quả.

## 37. Tài liệu tham khảo theo engine và phiên bản

Các API, giới hạn và endpoint có thể thay đổi theo phiên bản Elasticsearch/OpenSearch/Solr và Java client. Cần đối chiếu trực tiếp với cluster triển khai trước khi copy mã hoặc đặt SLO:

- [Elasticsearch — Paginate search results: from/size, search_after, PIT, scroll](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch — Open point in time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time)
- [Elasticsearch — Java API Client reference](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [OpenSearch — Pagination options](https://docs.opensearch.org/latest/search-plugins/searching-data/paginate/)
- [OpenSearch — Point in Time and search_after](https://docs.opensearch.org/latest/search-plugins/searching-data/point-in-time/)
- [OpenSearch — PIT API and limits](https://docs.opensearch.org/latest/api-reference/search-apis/point-in-time-api/)
- [Apache Solr — Pagination of Results and cursorMark](https://solr.apache.org/guide/solr/latest/query-guide/pagination-of-results.html)
- [DynamoDB — Working with Query and pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html)
- [MongoDB — Cursor methods, sort, skip and snapshot reads](https://www.mongodb.com/docs/manual/reference/method/cursor.skip/)
- [DataStax/Apache Cassandra Java Driver — paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Redis — SCAN family](https://redis.io/docs/latest/commands/scan/)
- [Neo4j Java Driver — Bookmarks and causal consistency](https://neo4j.com/docs/java-manual/current/bookmarks/)

Đây là bài Knowledge về lựa chọn phân trang và bảo đảm ổn định theo khả năng từng kho. Những chi tiết version-specific, đặc biệt Java client API, vector/hybrid queries, PIT lifecycle và error contracts, cần được kiểm thử trên deployment thực. Vòng kiểm định học thuật và refactor chuyên sâu được thực hiện ở giai đoạn Content QA tiếp theo.
