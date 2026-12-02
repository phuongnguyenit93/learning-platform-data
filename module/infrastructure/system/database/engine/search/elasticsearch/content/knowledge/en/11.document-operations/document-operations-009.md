# Phân biệt khả năng đọc thấy qua Get API và Search API

## Mục tiêu bài học

Trong chương **Thao tác document** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, một thao tác ghi thành công chưa có nghĩa mọi API đọc đều nhìn thấy dữ liệu mới ngay lập tức. Elasticsearch có hai cách đọc thường gặp với ngữ nghĩa khác nhau:

- **Get API** lấy một document theo `_id` và mặc định hỗ trợ đọc thời gian thực (*real-time*).
- **Search API** tìm document theo Query DSL trên cấu trúc đã được refresh, vì vậy có tính chất **near real-time**.

Sau bài này, bạn có thể:

1. Giải thích vì sao `GET /index/_doc/id` có thể thấy document mới trong khi `_search` chưa tìm thấy.
2. Phân biệt `realtime=true` và `realtime=false` của Get API với cơ chế refresh của Search API.
3. Mô tả refresh làm thay đổi khả năng tìm kiếm như thế nào và phân biệt refresh với flush/commit.
4. Kiểm thử được tình huống create, update, delete trước và sau refresh.
5. Chọn đúng `refresh=false`, `refresh=true` hoặc `refresh=wait_for` theo yêu cầu độ trễ và thông lượng.
6. Nhận diện các yếu tố routing, replica, `_source`, quyền truy cập và cache có thể ảnh hưởng cách đọc kết quả.
7. Thiết kế luồng đọc/ghi đúng cho ứng dụng Java hoặc Spring Data Elasticsearch.

Bài dùng Elasticsearch REST API trong Kibana Dev Tools. Ví dụ có thể chạy trên một index lab riêng; cú pháp chi tiết và mặc định refresh cần được đối chiếu với phiên bản Elasticsearch thực tế.

## 1. Hai câu hỏi đọc dữ liệu khác nhau

Giả sử ứng dụng vừa ghi document:

```http
PUT /products/_doc/p01
{
  "sku": "ES-001",
  "title": "Elasticsearch căn bản",
  "status": "active"
}
```

Ngay sau đó ứng dụng thực hiện hai request:

```http
GET /products/_doc/p01

GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Có thể xảy ra tình huống:

- Get API trả `found: true` và `_source` của `p01`.
- Search API trả `hits.total.value: 0` vì thay đổi chưa được refresh để tìm kiếm.

Đây không phải mâu thuẫn. Hai API đọc theo **hai cơ chế khác nhau**:

| API | Cách định vị document | Khả năng thấy thay đổi mới | Dùng khi |
|---|---|---|---|
| **Get API** | Truy cập một document theo `_id` (và routing nếu có) | Real-time mặc định; có thể thấy thay đổi chưa refresh | Đọc một bản ghi đã biết ID, xác minh thao tác ghi theo ID |
| **Search API** | Chạy query trên các shard và cấu trúc tìm kiếm đã refresh | Near real-time; chỉ thấy thay đổi đã được công bố qua refresh | Tìm theo nội dung/field, lọc, sort, aggregation, phân trang |
| **Multi Get API** | Lấy nhiều document theo danh sách ID | Real-time mặc định theo ngữ nghĩa Get | Đọc một nhóm ID đã biết |
| **Count API** | Đếm document qua cơ chế tìm kiếm | Phụ thuộc khả năng nhìn thấy qua refresh | Đếm kết quả thỏa điều kiện |

**Ghi nhớ:** Get trả lời câu hỏi “document có ID này hiện có nội dung gì?”. Search trả lời câu hỏi “những document nào khớp điều kiện trong tập dữ liệu đang có thể tìm kiếm?”.

## 2. Get API: đọc theo ID và mặc định real-time

### 2.1. Get API không cần chạy full-text query

Cú pháp cơ bản:

```http
GET /products/_doc/p01
```

Một phản hồi thành công điển hình:

```json
{
  "_index": "products",
  "_id": "p01",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "ES-001",
    "title": "Elasticsearch căn bản",
    "status": "active"
  }
}
```

Giải thích:

- `_index`: index chứa document.
- `_id`: định danh document.
- `_version`: phiên bản document theo cơ chế versioning.
- `_seq_no` và `_primary_term`: metadata phục vụ thứ tự thao tác và kiểm soát concurrency.
- `found`: cho biết document có tồn tại theo thao tác Get hay không.
- `_source`: nội dung JSON nguồn nếu index giữ `_source`.

Get API truy xuất một document theo định danh. Nó không phân tích chuỗi `title` bằng analyzer, không tính relevance `_score` như một truy vấn full-text, và không dùng `match`/`bool` để tìm nhiều document.

### 2.2. Get mặc định có `realtime=true`

Get API là **real-time theo mặc định**. Sau khi một thao tác index/update/delete được chấp nhận, Get có thể trả trạng thái mới nhất ngay cả khi thay đổi đó chưa xuất hiện trong Search API.

Có thể viết rõ tham số:

```http
GET /products/_doc/p01?realtime=true
```

Đây cũng là hành vi mặc định khi không truyền `realtime`. Get API có thể sử dụng trạng thái cập nhật mới nhất được Elasticsearch quản lý, bao gồm thông tin chưa được đưa vào searcher qua refresh.

Vì vậy, khi backend ghi document rồi đọc lại đúng ID để xác nhận nội dung, Get API thường phù hợp hơn việc lập tức chạy một truy vấn Search.

### 2.3. `realtime=false` yêu cầu đọc theo trạng thái đã refresh

Get API cũng hỗ trợ:

```http
GET /products/_doc/p01?realtime=false
```

Ở chế độ này, Get không sử dụng đường đọc real-time để lấy thay đổi chưa refresh. Kết quả phản ánh trạng thái đã có thể đọc qua searcher; nếu document mới chưa được refresh, request có thể trả `found: false`. Nếu document vừa được cập nhật nhưng chưa refresh, Get non-real-time có thể thấy phiên bản cũ đã được công bố.

Đây là cách kiểm chứng rõ sự khác nhau giữa trạng thái cập nhật mới nhất và trạng thái đã được công bố cho tìm kiếm.

**Lưu ý:** `realtime=false` không phải cơ chế “chờ cho dữ liệu mới xuất hiện” theo cùng cách với `refresh=wait_for`. Nó tắt hành vi real-time của Get; nếu cần chờ một lần refresh, hãy điều khiển refresh ở thao tác ghi hoặc theo quy trình phù hợp.

### 2.4. Điều kiện để Get lấy được nội dung

Get có thể trả `found: true` ngay cả khi không trả `_source`, nếu index được cấu hình tắt lưu `_source` hoặc request không yêu cầu nguồn. Khi cần lấy nội dung nghiệp vụ, phải kiểm tra mapping và lựa chọn trả source phù hợp.

Nếu document được ghi với **custom routing**, thao tác Get phải dùng cùng routing value để tìm đúng shard:

```http
GET /products/_doc/p01?routing=tenant-7
```

Nếu document được index với `routing=tenant-7` nhưng Get không truyền routing đó, request có thể tìm sai shard và trả `found: false` dù document vẫn tồn tại. Đây là lỗi dễ nhầm với lỗi refresh.

## 3. Search API: tìm trên dữ liệu đã refresh

### 3.1. Search sử dụng cấu trúc tìm kiếm của Lucene

Cú pháp:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Search API phân phối truy vấn đến các shard liên quan, sử dụng những cấu trúc tìm kiếm đã được mở cho search, thu thập kết quả và trả về các hit phù hợp.

Một phản hồi thường có:

- `hits.total`: số document khớp, có thể là giá trị chính xác hoặc quan hệ phụ thuộc cách cấu hình/loại truy vấn.
- `hits.hits[]`: danh sách hit, có `_id`, `_score`, `_source` hoặc field được yêu cầu.
- `aggregations`: kết quả thống kê nếu request có aggregation.
- Thông tin shard: số shard thành công/thất bại khi thực thi.

Search có thể tìm theo text, exact term, range, bool query, nested query và nhiều kiểu truy vấn khác. Nhưng Search chỉ thấy những thay đổi đã được công bố qua **refresh** trên các shard copy được chọn để thực thi truy vấn.

### 3.2. Vì sao Search là near real-time?

Elasticsearch dùng Lucene bên dưới. Khi một document được ghi, thay đổi được xử lý trong engine ghi và các cơ chế lưu trữ liên quan. Lucene chưa nhất thiết đã mở một searcher mới nhìn thấy phần thay đổi đó.

**Refresh** tạo/công bố trạng thái segment mới cho hoạt động tìm kiếm, làm cho những thay đổi đủ điều kiện trở nên nhìn thấy qua Search API. Do đó có một khoảng thời gian giữa ghi và tìm thấy dữ liệu.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant ES as Elasticsearch
    participant GET as Get API
    participant SEARCH as Search API
    participant L as Lucene searcher

    App->>ES: PUT /index/_doc/id
    ES-->>App: Ghi nhận thao tác
    App->>GET: GET /index/_doc/id
    GET-->>App: Có thể thấy phiên bản mới
    App->>SEARCH: _search theo id/field
    SEARCH->>L: Tìm trên trạng thái đã refresh
    L-->>SEARCH: Chưa có document mới
    SEARCH-->>App: Chưa thấy thay đổi
    Note over ES,L: Refresh công bố trạng thái mới
    App->>SEARCH: _search lần nữa
    SEARCH->>L: Tìm trên searcher mới
    L-->>SEARCH: Có document mới
    SEARCH-->>App: Trả hit
```

Đây là lý do Elasticsearch thường được mô tả là hệ thống **near real-time search** thay vì đảm bảo mọi ghi lập tức xuất hiện trong mọi truy vấn tìm kiếm.

### 3.3. Search theo ID vẫn chịu refresh

Bạn có thể dùng query `ids` hoặc query trên `_id` để tìm một document đã biết ID:

```http
GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Mặc dù điều kiện là ID, đây vẫn là **Search API**, nên nó tuân theo khả năng nhìn thấy của searcher sau refresh. Đừng nhầm query ID với Get API chỉ vì cả hai đều biết `_id`.

Tương tự, `_count` và các API dựa trên tìm kiếm không tự biến thành real-time Get chỉ vì truy vấn đơn giản.

## 4. Refresh: điểm chuyển giữa ghi nhận và tìm kiếm

### 4.1. Refresh làm gì?

Refresh làm cho các thay đổi đã được ghi nhận trở nên nhìn thấy với Search API bằng cách công bố trạng thái segment/searcher mới. Hoạt động này gắn với shard; một request refresh trên index yêu cầu Elasticsearch refresh các shard copy liên quan theo cơ chế của cluster.

Sau refresh:

- Search có thể tìm thấy document vừa được index.
- Search phản ánh nội dung đã cập nhật.
- Search không còn trả document đã xóa sau khi trạng thái xóa được refresh.
- Get real-time vẫn đọc được trạng thái mới nhất, nhưng lúc này Get và Search đã có thể thống nhất về khả năng nhìn thấy.

Refresh **không đồng nghĩa với flush/commit** và không phải thao tác backup. Nó phục vụ khả năng tìm kiếm; độ bền dữ liệu và translog/commit là vấn đề riêng.

### 4.2. Refresh thủ công

Cú pháp:

```http
POST /products/_refresh
```

Chỉ nên dùng refresh thủ công trong kiểm thử, công cụ vận hành có chủ đích hoặc trường hợp đã đánh giá tác động. Gọi refresh sau từng document có thể tạo nhiều segment nhỏ, tăng chi phí merge, I/O và ảnh hưởng thông lượng ingest.

### 4.3. Refresh interval

Index có setting `index.refresh_interval`. Chu kỳ refresh tự động thực tế phụ thuộc cấu hình, phiên bản và hoạt động của index. Hãy kiểm tra:

```http
GET /products/_settings?filter_path=*.settings.index.refresh_interval
```

Không nên hard-code giả định rằng mọi index luôn refresh đúng mỗi một giây. Một số phiên bản/hành vi mặc định có điều kiện theo việc index có hoạt động tìm kiếm hay không; hệ thống có thể đặt interval riêng để ưu tiên ingest hoặc search.

Khi cần kiểm tra trong lab, có thể đặt `refresh_interval: -1` để tắt refresh tự động rồi chủ động gọi `_refresh`. Đây là cấu hình thử nghiệm để tạo kết quả có thể tái hiện, không phải mặc định production.

### 4.4. Refresh khác flush như thế nào?

| Hoạt động | Mục đích | Có làm Search thấy thay đổi mới? | Ý nghĩa chính |
|---|---|---|---|
| **Index request** | Ghi document/update/delete | Không nhất thiết ngay | Ghi nhận thao tác |
| **Refresh** | Công bố segment/searcher mới | **Có** | Làm thay đổi có thể tìm kiếm |
| **Flush** | Thực hiện commit Lucene và xử lý vòng đời translog | Không phải cơ chế người dùng cần gọi để hiện dữ liệu | Hỗ trợ quản lý khả năng khôi phục |
| **Merge** | Hợp nhất các segment | Không phải thao tác người dùng cần gọi để hiện dữ liệu | Tối ưu cấu trúc lưu trữ/tìm kiếm |

Đừng gọi flush sau mỗi request với suy nghĩ rằng đó là cách bật Search. Cần refresh để công bố thay đổi cho searcher; flush có mục tiêu lưu trữ và phục hồi khác.

## 5. Ba lựa chọn refresh trên thao tác ghi

Các API index, update, delete và Bulk hỗ trợ tham số `refresh` với những lựa chọn phổ biến:

| Giá trị | Hành vi | Khi phù hợp |
|---|---|---|
| `false` | Không chờ refresh; đây là lựa chọn mặc định thông thường | Ingest thông lượng cao, không yêu cầu đọc ngay qua Search |
| `true` | Thực hiện refresh ngay trên shard bị ảnh hưởng trước khi request hoàn tất | Lab hoặc tình huống thật sự cần Search thấy ngay và đã cân nhắc chi phí |
| `wait_for` | Chờ lần refresh tiếp theo làm thay đổi nhìn thấy được rồi mới trả response | Cần đọc qua Search ngay sau khi ghi nhưng muốn tận dụng refresh tự động |

### 5.1. `refresh=false`

Ví dụ:

```http
PUT /products/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch căn bản"
}
```

Thao tác không yêu cầu refresh ngay. Get real-time có thể đọc document mới, trong khi Search có thể chưa thấy cho đến refresh tiếp theo.

### 5.2. `refresh=true`

Ví dụ:

```http
PUT /products/_doc/p02?refresh=true
{
  "sku": "ES-002",
  "title": "Lucene thực hành"
}
```

Request yêu cầu refresh ngay để thay đổi có thể được Search nhìn thấy khi response trả về. Đây là lựa chọn tốn tài nguyên hơn nếu dùng lặp lại với tần suất cao; không nên áp dụng hàng loạt cho từng request ghi trong hệ thống tải lớn.

### 5.3. `refresh=wait_for`

Ví dụ:

```http
PUT /products/_doc/p03?refresh=wait_for
{
  "sku": "ES-003",
  "title": "Query DSL"
}
```

Request đợi lần refresh kế tiếp thay vì ép một refresh riêng ngay lập tức. Điều này phù hợp khi ứng dụng muốn đảm bảo thao tác có thể tìm kiếm trước khi trả response, nhưng vẫn để refresh theo nhịp index.

Nếu `refresh_interval` đang là `-1`, sẽ không có refresh tự động theo chu kỳ; request `wait_for` có thể tiếp tục chờ cho tới khi có một refresh được kích hoạt bằng cách khác. Vì vậy, không kết hợp mù quáng `refresh_interval: -1` với `refresh=wait_for` mà không có kế hoạch gọi refresh.

### 5.4. `wait_for_active_shards` không giống `refresh=wait_for`

Hai tham số có chữ “wait” nhưng giải quyết hai vấn đề khác nhau:

- `wait_for_active_shards` kiểm tra số shard copy đang hoạt động trước khi thao tác ghi bắt đầu.
- `refresh=wait_for` đợi thay đổi trở nên nhìn thấy qua Search sau refresh.

Một request có thể chờ đủ shard copy hoạt động nhưng vẫn chưa được Search nhìn thấy nếu chưa refresh. Ngược lại, refresh không chứng minh rằng cluster có đủ replica hoặc có khả năng chịu lỗi như yêu cầu.

## 6. Thực hành: quan sát Get và Search trước/sau refresh

Bài lab sử dụng index riêng `es-lab-visibility-009`. Chạy trong Kibana Dev Tools hoặc HTTP client tương đương. Bạn cần quyền tạo index, index/update/delete document và search.

Trước khi tạo, kiểm tra tên index:

```http
HEAD /es-lab-visibility-009
```

Nếu index đã tồn tại, chọn tên khác và thay thống nhất trong các request; không xóa dữ liệu của người khác.

### Bước 1 — Tạo index tắt refresh tự động

```http
PUT /es-lab-visibility-009
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "status": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

`refresh_interval: -1` giúp lab không tự refresh trong lúc kiểm tra. Điều này làm hành vi trước/sau refresh rõ ràng và có thể tái hiện. Không dùng cấu hình này cho index production mà không đánh giá tác động tới người dùng Search.

### Bước 2 — Tạo document với `refresh=false`

```http
PUT /es-lab-visibility-009/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch phiên bản cũ",
  "status": "draft",
  "price_vnd": 250000
}
```

Request ghi thành công không yêu cầu refresh. Bây giờ chạy ba API:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kết quả kỳ vọng:

| Request | Kết quả kỳ vọng trước refresh |
|---|---|
| `GET /_doc/p01` | `found: true`, có title “Elasticsearch phiên bản cũ” |
| `GET /_doc/p01?realtime=false` | Chưa tìm thấy document ở trạng thái đã refresh |
| `_search` theo ID | `hits.total.value: 0` |

Điều này chứng minh Get real-time có thể thấy document chưa refresh, trong khi Get non-real-time và Search chưa thấy.

### Bước 3 — Refresh và đọc lại

```http
POST /es-lab-visibility-009/_refresh
```

Sau đó chạy lại:

```http
GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kỳ vọng cả Get non-real-time và Search đều nhìn thấy `p01` với title “Elasticsearch phiên bản cũ”. Trạng thái tìm kiếm đã được refresh.

### Bước 4 — Cập nhật document nhưng chưa refresh

Ghi phiên bản mới cùng ID:

```http
PUT /es-lab-visibility-009/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch phiên bản mới",
  "status": "published",
  "price_vnd": 320000
}
```

Đọc lại:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kết quả kỳ vọng:

| API | Nội dung thấy được trước refresh lần hai |
|---|---|
| Get real-time | Title “Elasticsearch phiên bản mới”, status `published` |
| Get `realtime=false` | Phiên bản đã refresh trước đó: “Elasticsearch phiên bản cũ”, status `draft` |
| Search | Vẫn trả phiên bản đã refresh trước đó |

Khi update một document, Elasticsearch quản lý phiên bản mới và trạng thái cũ theo cơ chế nội bộ; Searcher cũ vẫn có thể phục vụ truy vấn cho tới khi refresh công bố thay đổi mới.

### Bước 5 — Refresh để công bố phiên bản mới

```http
POST /es-lab-visibility-009/_refresh
```

Search lại:

```http
GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kỳ vọng Search trả title “Elasticsearch phiên bản mới” và status `published`. Get real-time, Get non-real-time và Search giờ có thể quan sát cùng phiên bản document.

### Bước 6 — Xóa document nhưng chưa refresh

```http
DELETE /es-lab-visibility-009/_doc/p01?refresh=false
```

Sau đó:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kết quả kỳ vọng:

- Get real-time báo `found: false` vì trạng thái mới nhất đã là xóa.
- Get non-real-time có thể vẫn nhìn thấy phiên bản cũ đã refresh.
- Search có thể vẫn trả document cho đến khi trạng thái xóa được refresh.

Điều này cho thấy khác biệt không chỉ xảy ra với thao tác tạo mới mà còn với **update và delete**. Một hệ thống vừa xóa document có thể vẫn thấy kết quả cũ qua Search trong khoảng thời gian trước refresh.

### Bước 7 — Refresh để công bố thao tác xóa

```http
POST /es-lab-visibility-009/_refresh
```

Chạy lại:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Kỳ vọng:

- Get real-time: `found: false`.
- Search: không còn hit `p01`.

Đến đây đã kiểm tra đủ ba vòng đời create/update/delete trước và sau refresh.

## 7. Thực hành `refresh=true` và `refresh=wait_for`

Index lab hiện đang có `refresh_interval: -1`. Để kiểm tra lựa chọn `wait_for` theo một nhịp refresh tự động, đặt lại interval:

```http
PUT /es-lab-visibility-009/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Giá trị `1s` ở đây là **cấu hình lab**, không phải khẳng định mọi cluster phải dùng một giây. Kiểm tra settings:

```http
GET /es-lab-visibility-009/_settings?filter_path=*.settings.index.refresh_interval
```

### 7.1. Thử `refresh=wait_for`

```http
PUT /es-lab-visibility-009/_doc/p02?refresh=wait_for
{
  "sku": "ES-002",
  "title": "Document được công bố khi refresh",
  "status": "published",
  "price_vnd": 280000
}
```

Request đợi refresh tiếp theo trước khi trả response. Khi response đã hoàn tất, chạy:

```http
GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p02"]
    }
  }
}
```

Kỳ vọng Search đã thấy `p02`. Độ trễ phụ thuộc thời điểm request so với chu kỳ refresh; không có một thời gian phản hồi cố định cho mọi môi trường.

### 7.2. Thử `refresh=true`

```http
PUT /es-lab-visibility-009/_doc/p03?refresh=true
{
  "sku": "ES-003",
  "title": "Document được refresh ngay",
  "status": "published",
  "price_vnd": 300000
}
```

Sau khi request trả response, Search có thể thấy `p03` do refresh đã được yêu cầu ngay cho shard bị ảnh hưởng.

`refresh=true` hữu ích trong tình huống thật sự cần tính nhìn thấy tức thời qua Search, nhưng ép refresh thường xuyên có thể làm giảm hiệu năng ghi. Nếu nhiều request cùng đòi refresh, hệ thống phải tạo nhiều điểm công bố segment hơn cần thiết.

### 7.3. Khôi phục cấu hình lab

Nếu muốn giữ index lab ở chế độ refresh tự động bình thường theo cấu hình môi trường, hãy đặt lại một giá trị phù hợp. Ví dụ:

```http
PUT /es-lab-visibility-009/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Nếu bạn đã thay bằng một giá trị khác cho mục đích riêng, khôi phục giá trị theo chính sách lab/cluster của mình. Không thay refresh interval của index production chỉ để chạy bài thực hành.

## 8. Đọc thấy dữ liệu và tính nhất quán trong ứng dụng

### 8.1. Khi nào nên dùng Get ngay sau khi ghi?

Ví dụ luồng API tạo sản phẩm:

1. Backend nhận yêu cầu tạo sản phẩm.
2. Backend gửi Index API với `_id` xác định.
3. Elasticsearch xác nhận thao tác ghi.
4. Backend gọi Get theo ID để đọc lại document.
5. Backend trả chi tiết sản phẩm cho client.

Nếu use case chỉ cần **đọc đúng document theo ID**, Get real-time có thể đáp ứng mà không cần ép refresh cho Search. Đây thường là lựa chọn ít tốn kém hơn việc refresh shard chỉ để xác nhận một ID.

### 8.2. Khi nào cần Search nhìn thấy ngay?

Ví dụ người dùng tạo sản phẩm rồi ngay lập tức mở trang danh sách có bộ lọc/search. Trang danh sách gọi Search API; nếu index chưa refresh, sản phẩm có thể chưa xuất hiện.

Có một số chiến lược:

- Dùng `refresh=wait_for` ở thao tác ghi nếu request cần đợi Search có thể thấy dữ liệu.
- Dùng `refresh=true` chỉ cho luồng đặc biệt cần công bố ngay và chấp nhận chi phí.
- Sau khi ghi, trang chi tiết đọc bằng Get theo ID; trang danh sách chấp nhận near-real-time và cập nhật sau refresh.
- Ứng dụng tạm thời hiển thị đối tượng vừa tạo từ kết quả write hoặc cache riêng, nhưng phải quản lý tính nhất quán giữa nguồn tạm và Search.

Lựa chọn phụ thuộc trải nghiệm người dùng, độ trễ cho phép, tốc độ ingest và số lượng request đồng thời.

### 8.3. Không nên refresh sau từng document

Một sai lầm thường gặp:

```text
for each document:
    index(document, refresh=true)
```

Nếu ingest hàng nghìn document, ép refresh cho từng request làm phát sinh nhiều segment nhỏ, tăng I/O, CPU và chi phí merge. Cách thường tốt hơn:

- Ghi theo batch/Bulk với `refresh=false` (hoặc mặc định).
- Để refresh tự động theo chu kỳ.
- Nếu cần đọc sau cả batch, dùng `refresh=wait_for` cho request phù hợp hoặc chủ động refresh **một lần sau batch** trong quy trình lab/bulk có kiểm soát.
- Đo throughput và latency thay vì đặt một giá trị refresh quá thấp theo cảm tính.

### 8.4. Search có thể chọn shard copy nào?

Trong cluster phân tán, Search có thể được điều phối tới primary hoặc replica shard copy phù hợp. Việc refresh và replication diễn ra trên shard copy; trạng thái từng copy, lựa chọn shard và thời điểm quan sát có thể ảnh hưởng kết quả trong một khoảng chuyển tiếp.

Đừng tự giả định rằng Get/Search luôn đọc cùng một node hoặc cùng một bản copy. Nếu ứng dụng có yêu cầu đọc sau ghi nghiêm ngặt trên nhiều thao tác, cần hiểu rõ refresh, routing, replication, retry và cơ chế concurrency của phiên bản Elasticsearch đang dùng.

### 8.5. Get/Search và custom routing

Khi dùng custom routing, thao tác ghi và Get phải thống nhất routing value để đi tới cùng shard. Search không truyền routing có thể fan-out trên các shard liên quan và tìm được document nếu đã refresh; khi có routing phù hợp, search có thể giới hạn phạm vi shard.

Một ví dụ:

```http
PUT /tenant-products/_doc/p01?routing=tenant-7
{
  "title": "Sản phẩm của tenant 7"
}

GET /tenant-products/_doc/p01?routing=tenant-7
```

Nếu Get bỏ `routing=tenant-7`, nó có thể tìm nhầm shard. Đừng vội kết luận document chưa refresh hoặc đã bị xóa khi lỗi thực ra do routing không khớp.

## 9. Phân biệt các khái niệm thường bị nhầm

| Khái niệm | Câu hỏi nó trả lời | Không bảo đảm điều gì? |
|---|---|---|
| Write acknowledgement | Elasticsearch đã chấp nhận/xử lý thao tác ghi theo điều kiện request chưa? | Không bảo đảm Search thấy ngay |
| Get real-time | Document theo ID đang có trạng thái nào? | Không thay thế tìm kiếm nhiều document |
| Refresh | Thay đổi đã có thể nhìn thấy qua Search chưa? | Không phải backup hoặc flush/commit |
| `refresh=wait_for` | Có thể đợi tới khi thay đổi nhìn thấy qua Search không? | Không bảo đảm có đủ replica dự phòng |
| `wait_for_active_shards` | Có đủ shard copy hoạt động theo điều kiện trước khi ghi không? | Không bảo đảm Search đã refresh |
| Flush | Commit Lucene và quản lý translog như thế nào? | Không phải cách thay thế Search refresh |
| Snapshot | Có bản sao lưu để phục hồi không? | Không thay thế khả năng đọc realtime hoặc search |

### 9.1. Write acknowledgement không đồng nghĩa Search visibility

Request ghi có thể trả thành công trong khi Search vẫn chưa thấy dữ liệu. Điều này bình thường nếu không yêu cầu refresh. Hãy phân biệt:

- **Đã ghi nhận:** thao tác index/update/delete đã được Elasticsearch xử lý theo phản hồi.
- **Đã có thể Get:** Get real-time có thể nhìn thấy trạng thái mới.
- **Đã có thể Search:** refresh đã công bố thay đổi cho searcher.

Ba thời điểm này có liên quan nhưng không nhất thiết trùng nhau.

### 9.2. Refresh không phải durability guarantee

Refresh làm thay đổi nhìn thấy qua Search; không nên diễn giải nó là thao tác đảm bảo mọi byte đã được commit bền vững theo cùng semantics của flush/translog. Độ bền dữ liệu phụ thuộc cơ chế ghi, translog, cấu hình durability, replica và phần cứng/hạ tầng.

Tương tự, việc Get thấy document mới không chứng minh đã có snapshot. Nếu cần phục hồi khi xóa nhầm hoặc sự cố nghiêm trọng, phải thiết kế snapshot/restore riêng.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Get thấy document nhưng Search không thấy | Chưa refresh | Gọi `_refresh` trên index lab; kiểm tra `refresh_interval` |
| Get real-time thấy dữ liệu mới nhưng Get `realtime=false` thấy cũ | Thay đổi chưa được refresh | Refresh rồi đọc lại |
| Search vẫn trả document đã xóa | Delete chưa refresh | Refresh và chạy lại Search |
| Search chưa thấy document vừa tạo | Ghi thành công nhưng chưa refresh hoặc đang query sai index | Kiểm tra phản hồi write, index, routing và refresh |
| `_count` thấp hơn số lần ghi | Một số thao tác thất bại hoặc chưa refresh | Xem Bulk item errors, refresh và ID |
| `refresh=wait_for` chờ quá lâu | Refresh interval bị tắt/đặt quá dài hoặc cluster đang gặp vấn đề | Kiểm tra `index.refresh_interval` và trạng thái shard |
| `refresh=true` làm ingest chậm | Ép refresh quá thường xuyên | Bỏ refresh cưỡng bức khỏi từng request, dùng batch/wait_for có kiểm soát |
| Get trả `found: false` dù Search thấy document | Custom routing không được truyền đúng cho Get hoặc đang đọc nhầm index | Đối chiếu routing lúc index và Get |
| Get trả `found: true` nhưng thiếu `_source` | `_source` bị tắt hoặc request không trả nguồn | Kiểm tra mapping và tham số source |
| Get non-realtime chưa thấy document mới | Searcher chưa refresh | Refresh rồi thử lại |
| Kết quả khác nhau giữa các lần search trong cluster | Refresh/replica/relocation và lựa chọn shard copy trong thời điểm chuyển tiếp | Kiểm tra shard health, refresh, routing và thời điểm ghi |
| Dùng query `ids` nhưng vẫn không thấy ngay | `ids` vẫn là Search API | Dùng Get nếu cần đọc theo ID hoặc chờ refresh |

### Trình tự chẩn đoán ngắn

```mermaid
flowchart TD
    A["Vừa ghi document"] --> B["GET /index/_doc/id"]
    B --> C{"found = true?"}
    C -->|Không| D["Kiểm tra write response, index, id, routing, quyền"]
    C -->|Có| E["GET /index/_doc/id?realtime=false"]
    E --> F["Chạy _search hoặc _count"]
    F --> G{"Search đã thấy?"}
    G -->|Có| H["Đọc được cả theo ID và qua Search"]
    G -->|Không| I["Kiểm tra refresh_interval"]
    I --> J["Refresh hoặc dùng refresh=wait_for theo use case"]
    J --> K["Chạy Search lại"]
```

Đây là luồng chẩn đoán cho bài toán vừa ghi xong. Nếu Get real-time cũng không thấy, hãy kiểm tra lỗi write, routing, index/ID, quyền và trạng thái shard trước khi quy nguyên nhân cho refresh.

## 11. Lưu ý khi tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, hai thao tác sau có ý nghĩa khác nhau:

- Lấy document theo ID qua Get API: thích hợp cho trang chi tiết hoặc đọc lại đối tượng vừa ghi.
- Tìm theo điều kiện qua Search API: phù hợp danh sách, bộ lọc, full-text, sort và aggregation; phụ thuộc refresh.

Khi dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch:

1. Xác định repository method nào phát sinh Get theo ID và method nào phát sinh search query.
2. Đừng dùng `findById` và `search` như thể chúng có cùng semantics về visibility.
3. Nếu API tạo document cần Search thấy ngay, chọn chính sách refresh có chủ đích ở thao tác ghi hoặc batch.
4. Nếu chỉ cần trả chi tiết document vừa tạo, có thể đọc theo ID hoặc trả dữ liệu đã xác thực từ kết quả write.
5. Với custom routing, truyền routing nhất quán trong cả index và Get.
6. Viết integration test mô phỏng ghi → Get → Search trước refresh → refresh → Search sau refresh.
7. Đo ảnh hưởng của `refresh=wait_for` hoặc `refresh=true` dưới tải; không bật cưỡng bức cho mọi thao tác repository chỉ để tránh trạng thái “chưa thấy ngay”.

Tên phương thức/annotation và khả năng cấu hình refresh phụ thuộc phiên bản Spring Data Elasticsearch và client. Hãy xác minh API của phiên bản đang dùng thay vì sao chép cấu hình từ một major version khác.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `GET /index/_doc/p01` có thể thấy document mới trong khi `GET /index/_search` chưa thấy?
2. Get API mặc định có `realtime` là true hay false?
3. `GET /index/_doc/p01?realtime=false` thay đổi hành vi đọc như thế nào?
4. Nếu dùng query `ids` trong Search API, request có trở thành real-time Get không?
5. Refresh công bố thay đổi nào cho Search? Vì sao refresh không đồng nghĩa flush?
6. Ba giá trị `refresh=false`, `refresh=true` và `refresh=wait_for` khác nhau ra sao?
7. Nếu `index.refresh_interval = -1`, vì sao `refresh=wait_for` có thể chờ lâu?
8. Sau khi update document nhưng chưa refresh, Get real-time và Search có thể trả nội dung khác nhau như thế nào?
9. Sau khi delete document nhưng chưa refresh, Get và Search có thể trả kết quả gì?
10. Vì sao không nên dùng `refresh=true` sau từng document trong Bulk ingest?
11. `wait_for_active_shards` có đảm bảo Search thấy document ngay không?
12. Nếu document được ghi với custom routing, vì sao Get phải truyền lại routing?
13. Khi nào dùng Get API tốt hơn việc chạy Search theo ID?
14. `_source` bị tắt có làm Get API không tìm thấy document không?
15. Trong ứng dụng Java/Spring Data Elasticsearch, cần kiểm thử những thời điểm nào để phát hiện lỗi visibility?

**Đáp án định hướng:**

1. Get mặc định real-time; Search chỉ thấy thay đổi sau refresh.
2. `true`.
3. Tắt đường đọc real-time; kết quả phản ánh trạng thái đã refresh.
4. Không; `ids` vẫn là query qua Search API và phụ thuộc refresh.
5. Refresh mở trạng thái segment/searcher mới; flush liên quan commit Lucene và translog.
6. `false` không chờ; `true` ép refresh ngay; `wait_for` đợi lần refresh kế tiếp.
7. Vì không có refresh tự động theo chu kỳ khi interval bị tắt; phải có refresh khác kích hoạt.
8. Get real-time có thể trả nội dung mới; Search có thể trả phiên bản cũ đã refresh.
9. Get real-time có thể báo không tìm thấy; Search vẫn có thể trả bản cũ cho tới refresh.
10. Vì tạo nhiều segment nhỏ, tăng CPU/I/O/merge và giảm throughput.
11. Không; nó kiểm tra shard copy hoạt động trước ghi, không phải refresh visibility.
12. Vì routing quyết định shard chứa document; thiếu routing có thể đọc nhầm shard.
13. Khi đã biết chính xác ID và chỉ cần lấy một document.
14. Không; document có thể vẫn được tìm thấy, nhưng không có nội dung nguồn để trả theo cấu hình đã tắt.
15. Ghi, Get realtime, Get non-realtime, Search trước refresh, refresh, Search sau refresh và update/delete.

## 13. Ghi nhớ

**Get API và Search API trả lời hai câu hỏi khác nhau.** Get mặc định real-time và lấy document theo ID; Search tìm qua cấu trúc đã refresh nên near real-time. Vì vậy, sau một thao tác ghi, Get có thể nhìn thấy phiên bản mới trước khi Search có thể tìm thấy nó. Sau update/delete, hai API cũng có thể tạm thời quan sát trạng thái khác nhau cho tới refresh.

Khi thiết kế luồng document operations, hãy quyết định rõ ứng dụng cần **đọc lại theo ID** hay **tìm kiếm theo điều kiện**. Dùng Get cho trường hợp đã biết ID; dùng Search khi cần Query DSL; dùng `refresh=wait_for` hoặc `refresh=true` chỉ khi nghiệp vụ thật sự yêu cầu Search thấy dữ liệu ngay và đã đánh giá chi phí. Sự phân biệt này giúp ứng dụng Java/Spring Data Elasticsearch xử lý đúng trải nghiệm đọc sau ghi mà vẫn giữ thông lượng và khả năng mở rộng của cluster.
