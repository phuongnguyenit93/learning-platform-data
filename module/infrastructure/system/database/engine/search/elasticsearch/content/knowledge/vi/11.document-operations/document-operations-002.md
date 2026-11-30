# Lấy tài liệu bằng Get API và nhiều tài liệu bằng Multi Get API

Elasticsearch không chỉ cung cấp Query DSL để tìm document theo nội dung mà còn có các API **lấy trực tiếp document theo định danh**. Khi ứng dụng đã biết `_index` và `_id`, dùng **Get API** thường rõ ràng và phù hợp hơn việc tạo truy vấn `_search` để tìm ID. Khi cần lấy nhiều document đã biết ID, **Multi Get API** (`_mget`) gom các yêu cầu vào một lần gọi và trả kết quả cho từng ID.

Trong chương **Thao tác document** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bài này đi từ cấu trúc phản hồi, tính realtime, `_source`, các tham số `routing` và `refresh`, đến cách đọc nhiều ID, xử lý kết quả thiếu/lỗi, tối ưu batch và tích hợp Java/Spring Data Elasticsearch. Những nguyên tắc đó bổ trợ cho việc học mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, bảo mật và sao lưu.

## 1. Khi nào dùng Get và Multi Get?

| Nhu cầu | API phù hợp | Ví dụ |
| --- | --- | --- |
| Biết chính xác ID của **một** document | **Get** | `GET /products/_doc/p-1001` |
| Chỉ kiểm tra ID có tồn tại | **Exists** (HEAD) | `HEAD /products/_doc/p-1001` |
| Chỉ muốn phần `_source` của một document | **Get source** | `GET /products/_source/p-1001` |
| Biết danh sách ID của **nhiều** document | **Multi Get** | `POST /products/_mget` |
| Cần lọc theo tên, giá, trạng thái, thời gian | **Search** / Query DSL | `GET /products/_search` |
| Không biết ID, cần relevance, sort hoặc aggregation | **Search** / Query DSL | `match`, `bool`, `aggs` |

**Get/Multi Get không thực hiện tìm kiếm toàn văn.** Chúng lấy document đã biết ID, không cần analyzer, `match`, BM25 hay vector similarity để xác định đối tượng cần đọc. Search là công cụ khác: nhận điều kiện truy vấn, lựa chọn shard và trả những hit phù hợp với Query DSL.

### 1.1. Index, ID và routing là chìa khóa đọc

Một document có định danh `_id` **trong phạm vi index**. Hai index khác nhau có thể cùng chứa `_id: "p-1001"` mà không phải cùng document. Khi tạo document, Elasticsearch xác định shard bằng quy tắc định tuyến; với hệ thống sử dụng **custom routing**, phải cung cấp routing phù hợp khi đọc.

~~~text
Ứng dụng đã biết:
  index = catalog-products-lab
  id    = p-1001
  (routing = ... nếu đã index bằng custom routing)

  -> Get API
  -> shard chứa document
  -> kết quả: found, _source, metadata
~~~

ID dạng chuỗi như `p-1001` có thể do ứng dụng gán hoặc do Elasticsearch sinh ra khi tạo document mà không chỉ định ID. Nếu dùng ID tự sinh, ứng dụng cần **lưu lại ID trả về** để Get/Multi Get về sau. Không mặc định Get có thể tìm document chỉ từ một trường nghiệp vụ `sku` nếu `sku` không phải `_id`.

## 2. Chuẩn bị dữ liệu thực hành

Các lệnh minh họa bằng REST API cho cluster thử nghiệm. Cần dùng endpoint HTTP(S), thông tin xác thực và quyền phù hợp với môi trường. Trong Kibana Dev Tools, có thể nhập phương thức, đường dẫn và JSON tương ứng; không phải chạy thêm service ngoài Elasticsearch.

### 2.1. Tạo index với mapping tường minh

~~~http
PUT /catalog-products-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword",
        "store": true
      },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Ví dụ dùng `store: true` cho `sku` để minh họa tham số `stored_fields` sau này. Thông thường **không cần** bật `store: true` cho tất cả trường: `_source` mặc định đã phục vụ việc lấy lại document JSON.

### 2.2. Tạo hai document có ID xác định

~~~http
PUT /catalog-products-lab/_doc/p-1001?refresh=false
Content-Type: application/json

{
  "sku": "AUD-1001",
  "name": "Tai nghe Bluetooth",
  "category": "audio",
  "price": 1290000,
  "in_stock": true,
  "updated_at": "2026-11-29T09:00:00Z"
}
~~~

~~~http
PUT /catalog-products-lab/_doc/p-1002?refresh=false
Content-Type: application/json

{
  "sku": "KEY-1002",
  "name": "Bàn phím không dây",
  "category": "accessory",
  "price": 890000,
  "in_stock": false,
  "updated_at": "2026-11-29T09:05:00Z"
}
~~~

Hai request trên ghi vào cùng index nhưng có hai `_id` khác nhau. `refresh=false` không yêu cầu refresh tức thì cho mỗi request; đó là cơ hội quan sát khác biệt giữa Get realtime và Search near real-time ở phần tiếp theo.

## 3. Get API: lấy một document theo ID

Cú pháp:

~~~http
GET /{index}/_doc/{id}
~~~

Với dữ liệu mẫu:

~~~http
GET /catalog-products-lab/_doc/p-1001
~~~

Phản hồi thành công điển hình (các số version/sequence chỉ có tính minh họa):

~~~json
{
  "_index": "catalog-products-lab",
  "_id": "p-1001",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "AUD-1001",
    "name": "Tai nghe Bluetooth",
    "category": "audio",
    "price": 1290000,
    "in_stock": true,
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
~~~

Các trường thường đáng chú ý:

| Trường phản hồi | Ý nghĩa |
| --- | --- |
| `_index` | Index vật lý mà Elasticsearch xác định là nơi chứa document |
| `_id` | ID của document trong index đó |
| `found` | Có tìm được document tại đích đã yêu cầu hay không |
| `_source` | Nội dung nguồn của document khi cấu hình cho phép trả source |
| `_version` | Version được Elasticsearch quản lý cho document |
| `_seq_no` | Số thứ tự thao tác, hữu ích với optimistic concurrency control |
| `_primary_term` | Thế hệ primary shard liên quan tới thao tác |

`_seq_no` và `_primary_term` có thể dùng làm điều kiện cập nhật/xóa **ở các API ghi hỗ trợ `if_seq_no` và `if_primary_term`**. Đừng xem chúng là trường nghiệp vụ để sắp xếp sản phẩm, hoặc giả định số thứ tự tăng tuyến tính trên toàn cluster. Các metadata thay đổi theo hoạt động thực tế; ví dụ response không nhằm đóng đinh số cụ thể.

### 3.1. Nếu ID không tồn tại?

~~~http
GET /catalog-products-lab/_doc/p-does-not-exist
~~~

Khi index tồn tại nhưng không có document ở ID/routing yêu cầu, phản hồi điển hình là **HTTP 404** cùng một body dạng:

~~~json
{
  "_index": "catalog-products-lab",
  "_id": "p-does-not-exist",
  "found": false
}
~~~

Điều này **khác** với các lỗi như index không tồn tại, thiếu quyền, sai routing, timeout hoặc một shard không khả dụng. Khi nhận 404, ứng dụng cần xem **bối cảnh và body/error** thay vì kết luận vô điều kiện rằng “sản phẩm đã bị xóa”.

Phân biệt thêm: GET theo `_id` chỉ có nghĩa khi xác định được đúng một index. Nếu một **index alias** trỏ tới nhiều index, các API yêu cầu một index duy nhất như Get có thể báo lỗi thay vì tự tìm ở mọi index. Muốn lấy cùng một ID từ nhiều index đã biết, nên dùng Multi Get với `_index` tường minh.

## 4. Realtime Get khác Search sau refresh

Một đặc điểm quan trọng: **Get API mặc định có tính realtime** (`realtime=true`). Nó có thể thấy document được index/update/delete gần đây ngay cả khi chưa diễn ra lần **refresh** để cập nhật searcher.

Ngược lại, **Search API** hoạt động theo mô hình **near real-time**: thay đổi mới xuất hiện trong `_search` sau khi được refresh.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant ES as Elasticsearch shard
    participant T as Translog / bộ nhớ ghi
    participant S as Searcher
    App->>ES: PUT /_doc/p-1001?refresh=false
    ES->>T: Ghi và xác nhận theo durability
    ES-->>App: Write acknowledged
    App->>ES: GET /_doc/p-1001
    ES-->>App: Có thể thấy phiên bản mới (realtime)
    App->>ES: GET /_search
    ES->>S: Tìm trong view đã refresh
    S-->>App: Có thể chưa thấy bản ghi mới
    App->>ES: POST /_refresh
    ES->>S: Mở view mới
    App->>ES: GET /_search
    S-->>App: Có thể thấy document mới
~~~

Sơ đồ mô tả các mốc logic: trong thực tế Elasticsearch có thể refresh nền xen kẽ, nên một truy vấn `_search` ngay sau write **cũng có thể** thấy document nếu refresh đã xảy ra.

### 4.1. Tham số realtime

~~~http
# Mặc định: Get realtime
GET /catalog-products-lab/_doc/p-1001?realtime=true

# Không yêu cầu đọc realtime
GET /catalog-products-lab/_doc/p-1001?realtime=false
~~~

Khi `realtime=false`, Get dựa trên trạng thái đã được refresh của shard, nên có thể chưa thấy bản ghi mới khi chưa refresh. Thay đổi tùy chọn này không giống việc bật/tắt translog durability, và **không phải** cách kiểm soát quyền truy cập.

### 4.2. Tham số refresh của Get

Get hỗ trợ yêu cầu refresh các shard liên quan trước khi thực hiện đọc:

~~~http
GET /catalog-products-lab/_doc/p-1001?refresh=true
~~~

Tuy nhiên, **không nên gọi `refresh=true` trên mọi lần đọc**: refresh thường xuyên có thể sinh nhiều segment nhỏ và làm tăng chi phí CPU/I/O. Với bài toán “ghi xong rồi phải `_search` thấy ngay”, cân nhắc `refresh=wait_for` ở thao tác ghi phù hợp thay vì dùng Get để ép refresh.

### 4.3. Refresh, flush và durability là các khái niệm khác nhau

| Khái niệm | Mục đích |
| --- | --- |
| **Realtime Get** | Đọc document theo ID với khả năng thấy thay đổi mới không cần chờ search refresh |
| **Refresh** | Làm thay đổi mới xuất hiện trong `_search` |
| **Flush** | Thực hiện Lucene commit và quản lý thế hệ translog để thuận lợi phục hồi |
| **Translog durability** | Kiểm soát việc đồng bộ thao tác ghi đã xác nhận để giảm rủi ro mất dữ liệu do sự cố |

Không gọi `_flush` để “sửa” lỗi Get không thấy document; hãy kiểm tra index, ID, routing, quyền và refresh/realtime semantics trước.

## 5. Lấy một phần nội dung bằng _source filtering

Ứng dụng thường không cần toàn bộ JSON. Ví dụ, trang danh sách sản phẩm chỉ cần `sku`, `name` và `price`. Get API hỗ trợ **source filtering**, chỉ trả các field được chọn trong `_source`.

~~~http
GET /catalog-products-lab/_doc/p-1001?_source_includes=sku,name,price
~~~

Phần `_source` trong kết quả chỉ chứa các field được chọn:

~~~json
{
  "sku": "AUD-1001",
  "name": "Tai nghe Bluetooth",
  "price": 1290000
}
~~~

Lưu ý đây chỉ là **phần `_source`** của response; Get API vẫn trả metadata bên ngoài như `_index`, `_id`, `found` khi thích hợp.

Loại trừ field không cần trả:

~~~http
GET /catalog-products-lab/_doc/p-1001?_source_excludes=updated_at
~~~

Có thể chỉ định mẫu wildcard trong include/exclude khi API cho phép, ví dụ các đường dẫn field lồng nhau. Với query URL, cần URL-encode các ký tự đặc biệt theo thư viện HTTP đang dùng.

### 5.1. Trả dữ liệu nguồn trực tiếp

Nếu không cần envelope metadata, dùng **Get source API**:

~~~http
GET /catalog-products-lab/_source/p-1001
~~~

API này trả nội dung source JSON trực tiếp thay vì object có `_index`, `_id`, `found`. Có thể kết hợp source filtering theo tham số API hỗ trợ.

Trường hợp chỉ cần kiểm tra có/không, không nên lấy cả `_source`: dùng **HEAD exists** ở phần kế tiếp.

### 5.2. Tắt trả _source không đồng nghĩa xóa source

~~~http
GET /catalog-products-lab/_doc/p-1001?_source=false
~~~

Khi tham số `_source=false`, Get không trả nội dung `_source`, nhưng vẫn có thể báo `found: true` và metadata tương ứng. Đây là **quyết định về response**.

Ngược lại, **tắt `_source` trong mapping** là quyết định cấu trúc index: source gốc có thể không được lưu để lấy lại theo cách thông thường. Một số khả năng như reindex, update hoặc debug dữ liệu phụ thuộc vào `_source`; không tắt ở production chỉ để tiết kiệm đĩa khi chưa hiểu hệ quả. Những hình thức **synthetic `_source`** có thể có trong một số phiên bản/hình thức triển khai và cần đánh giá riêng.

**Bảo mật:** `_source_includes`/`_source_excludes` là cách giảm dữ liệu trả về, **không phải** cơ chế bảo vệ bí mật. Client có quyền đọc `_source` có thể gửi request khác để yêu cầu trường khác nếu không có phân quyền thích hợp. Khi cần giới hạn field thực sự, dùng cơ chế quyền của Elasticsearch, thiết kế index, API gateway hoặc lớp ứng dụng có kiểm soát phù hợp.

## 6. Kiểm tra document có tồn tại bằng HEAD

~~~http
HEAD /catalog-products-lab/_doc/p-1001
HEAD /catalog-products-lab/_doc/p-does-not-exist
~~~

Trong trường hợp bình thường:

- **HTTP 200**: có document ở địa chỉ đã yêu cầu.
- **HTTP 404**: không có document tại địa chỉ đó.

HEAD không trả document body. Ứng dụng nên xử lý HTTP status thay vì mong phản hồi có `found` hoặc `_source`.

**Đánh đổi:** nếu bước tiếp theo chắc chắn phải lấy toàn bộ document, gọi HEAD rồi GET tạo **hai request**. Khi đó thường chỉ cần GET và kiểm tra `found`. HEAD phù hợp khi nghiệp vụ thật sự chỉ cần biết sự tồn tại, hoặc cần xác thực tiền điều kiện độc lập.

HEAD không thay optimistic concurrency control: trong khoảng giữa HEAD và thao tác ghi, document có thể bị thay đổi bởi request khác.

## 7. Stored fields và _source khác nhau

Trong mapping bài lab, `sku` được đặt `store: true`. Vì vậy có thể yêu cầu riêng field đó:

~~~http
GET /catalog-products-lab/_doc/p-1001?stored_fields=sku
~~~

Kết quả thường có `fields` chứa giá trị đã lưu riêng, ví dụ:

~~~json
{
  "_index": "catalog-products-lab",
  "_id": "p-1001",
  "found": true,
  "fields": {
    "sku": ["AUD-1001"]
  }
}
~~~

Ví dụ giản lược metadata version. Điểm cần nhớ:

| Cơ chế | Dữ liệu trả về | Điều kiện |
| --- | --- | --- |
| `_source` | Document nguồn JSON theo cấu hình source | Index có lưu/cung cấp source phù hợp |
| `_source_includes`/`_source_excludes` | Một tập con của source JSON | Source khả dụng |
| `stored_fields` | Những field đã bật `store: true` trong mapping | Field được lưu riêng |
| `HEAD` | Không có body document | Chỉ cần HTTP status |

**`doc_values` không tương đương `stored_fields`**: doc values tối ưu truy cập theo cột cho sort, aggregation hoặc một số truy vấn, còn stored field phục vụ cơ chế đọc trường đã lưu riêng. Với đa số ứng dụng CRUD thông thường, `_source` là cách lấy nội dung dễ sử dụng hơn.

Không bật `store: true` hàng loạt mà không đo chi phí lưu trữ. Elasticsearch có thể cần xử lý dữ liệu source để thực hiện filtering; giảm số field trả về thường giúp giảm payload mạng, nhưng **không bảo đảm giảm đúng tỷ lệ công việc đọc từ đĩa**.

## 8. Multi Get API: lấy nhiều document theo ID

**Multi Get** (`_mget`) gộp các lần lấy document đã biết ID vào **một request**. Elasticsearch có thể phân phối công việc đến những shard liên quan và trả lại một array kết quả theo thứ tự các mục yêu cầu.

~~~mermaid
flowchart LR
    App["Ứng dụng: danh sách ID"] --> Req["POST /_mget"]
    Req --> D1["Shard giữ p-1001"]
    Req --> D2["Shard giữ p-1002"]
    Req --> D3["Shard giữ p-2000"]
    D1 --> Resp["docs[]: từng phần tử"]
    D2 --> Resp
    D3 --> Resp
    Resp --> App
~~~

Multi Get giúp giảm **round trip HTTP** và overhead điều phối so với gọi Get riêng lẻ liên tiếp. Tuy nhiên, **một request MGET không có nghĩa chỉ cần một lần truy cập shard**, cũng không mặc định hiệu quả hơn mọi phương án request song song. Dung lượng payload, số lượng shard, heap và kích thước document vẫn quyết định hiệu năng.

### 8.1. Multi Get cho nhiều ID trong cùng một index

Dùng đường dẫn có index và mảng `ids`:

~~~http
POST /catalog-products-lab/_mget
Content-Type: application/json

{
  "ids": [
    "p-1001",
    "p-1002",
    "p-does-not-exist"
  ]
}
~~~

Phản hồi dạng rút gọn:

~~~json
{
  "docs": [
    {
      "_index": "catalog-products-lab",
      "_id": "p-1001",
      "found": true,
      "_source": {
        "sku": "AUD-1001",
        "name": "Tai nghe Bluetooth",
        "category": "audio",
        "price": 1290000,
        "in_stock": true,
        "updated_at": "2026-11-29T09:00:00Z"
      }
    },
    {
      "_index": "catalog-products-lab",
      "_id": "p-1002",
      "found": true,
      "_source": {
        "sku": "KEY-1002",
        "name": "Bàn phím không dây",
        "category": "accessory",
        "price": 890000,
        "in_stock": false,
        "updated_at": "2026-11-29T09:05:00Z"
      }
    },
    {
      "_index": "catalog-products-lab",
      "_id": "p-does-not-exist",
      "found": false
    }
  ]
}
~~~

Trong phản hồi thực tế, các phần tử tìm thấy có thể có thêm `_version`, `_seq_no` và `_primary_term`. **Điểm quan trọng là kết quả thiếu ID vẫn xuất hiện trong mảng `docs` với `found: false`**, không phải biến mất khiến client khó ghép với request ban đầu.

### 8.2. Multi Get trên nhiều index

Nếu document nằm ở nhiều index, dùng đường dẫn `/_mget` và mảng `docs` để chỉ định `_index` cho từng mục.

Trước hết tạo một index lưu trữ mẫu:

~~~http
PUT /catalog-products-archive-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "price": { "type": "long" }
    }
  }
}
~~~

~~~http
PUT /catalog-products-archive-lab/_doc/p-0999?refresh=wait_for
Content-Type: application/json

{
  "sku": "OLD-0999",
  "name": "Tai nghe phiên bản cũ",
  "price": 390000
}
~~~

Lấy hai document ở hai index bằng một lời gọi:

~~~http
POST /_mget
Content-Type: application/json

{
  "docs": [
    {
      "_index": "catalog-products-lab",
      "_id": "p-1001"
    },
    {
      "_index": "catalog-products-archive-lab",
      "_id": "p-0999"
    }
  ]
}
~~~

Không nên chỉ ánh xạ kết quả theo `_id` nếu ứng dụng lấy nhiều index: cùng `_id` có thể tồn tại ở cả hai. Khi ghép dữ liệu, sử dụng **cặp `(_index, _id)`**, và thêm routing nếu mô hình yêu cầu.

### 8.3. Nên dùng ids hay docs?

| Dạng request | Ưu điểm | Khi sử dụng |
| --- | --- | --- |
| `{"ids": [...]}` với `/{index}/_mget` | Ngắn, dễ đọc | Nhiều ID trong cùng một index, không cần tùy chọn riêng |
| `{"docs": [...]}` | Khai báo `_index`, `_id` và tùy chọn theo từng mục | Nhiều index hoặc cần routing/source filtering khác nhau |

Không dùng `ids` ở đường dẫn toàn cluster `/_mget` khi không có index mặc định để suy ra đích; với nhiều index, cung cấp `_index` tường minh cho từng document.

## 9. Chỉ lấy field cần thiết cho từng mục MGET

MGET cho phép chỉ định các trường nguồn khác nhau theo từng document trong mảng `docs`.

~~~http
POST /_mget
Content-Type: application/json

{
  "docs": [
    {
      "_index": "catalog-products-lab",
      "_id": "p-1001",
      "_source": ["sku", "name", "price"]
    },
    {
      "_index": "catalog-products-archive-lab",
      "_id": "p-0999",
      "_source": {
        "includes": ["sku", "name"],
        "excludes": []
      }
    }
  ]
}
~~~

Trường `_source` trong từng mục có thể được dùng để yêu cầu một tập con theo cú pháp API hỗ trợ. Khi chọn `"_source": false`, phần nội dung nguồn có thể không được trả cho mục tương ứng.

Lợi ích điển hình là **giảm kích thước JSON trả về** nếu document chứa mô tả dài, metadata lớn hoặc dữ liệu không cần ở màn hình hiện tại. Song source filtering không phải cơ chế phân quyền và không biến trường chưa được lưu thành dữ liệu có thể lấy được.

## 10. Realtime, refresh và lỗi ở cấp từng mục của MGET

Multi Get có các tham số như `realtime`, `refresh`, `preference` ở cấp request để điều chỉnh ngữ nghĩa đọc:

~~~http
POST /catalog-products-lab/_mget?realtime=true&refresh=false
Content-Type: application/json

{
  "ids": ["p-1001", "p-1002"]
}
~~~

**`realtime=true` là mặc định** và giúp đọc thay đổi gần đây theo ID mà không nhất thiết chờ search refresh. Còn `refresh=true` có thể khiến shard liên quan được refresh trước khi đọc; không nên bật thường xuyên nếu không cần. Từng phần tử MGET được lấy từ shard tương ứng và **không tạo một ảnh chụp giao dịch nhất quán của tất cả document tại cùng một thời điểm**.

### 10.1. Lỗi từng item khác lỗi toàn request

Một request MGET có thể chứa mục đọc được, mục không tồn tại và mục lỗi. Ví dụ một index không tồn tại có thể làm phần tử tương ứng chứa thông tin `error`:

~~~json
{
  "docs": [
    {
      "_index": "catalog-products-lab",
      "_id": "p-1001",
      "found": true,
      "_source": { "sku": "AUD-1001" }
    },
    {
      "_index": "catalog-products-lab",
      "_id": "p-nope",
      "found": false
    },
    {
      "_index": "index-does-not-exist",
      "_id": "x-1",
      "error": {
        "type": "index_not_found_exception",
        "reason": "no such index [index-does-not-exist]"
      }
    }
  ]
}
~~~

Đây là response **minh họa đã rút gọn**, không phải mẫu đầy đủ cho mọi phiên bản/kiểu lỗi. Đừng chỉ kiểm tra HTTP 200 rồi kết luận tất cả document thành công. Ứng dụng cần duyệt **từng phần tử**:

1. Có `error`: ghi nhận kiểu lỗi, index, ID, routing và quyết định retry/alert phù hợp.
2. `found: false`: xử lý thiếu document theo nghiệp vụ.
3. `found: true`: đọc `_source` nếu có và kiểm tra metadata cần thiết.

Không retry mù quáng các lỗi **thiếu quyền** hoặc **index không tồn tại** như thể đó là timeout tạm thời; cần phân loại lỗi trước. Với request mạng thất bại hoàn toàn, không có kết quả item đáng tin để sử dụng, nên xử lý theo retry/backoff ở cấp request.

### 10.2. Thứ tự kết quả và đồng bộ dữ liệu

MGET trả mảng `docs` theo thứ tự các phần tử đã yêu cầu, giúp ứng dụng ghép phản hồi với danh sách ID đầu vào. Tuy nhiên, nếu có ID trùng lặp hoặc đọc từ nhiều index, không nên tự ép kết quả vào map chỉ theo ID mà bỏ mất mục khác.

**MGET không phải một transaction đọc nhất quán trên nhiều shard.** Trong lúc MGET chạy, document A có thể vừa được update còn document B chưa; ứng dụng có thể quan sát các phiên bản không đồng thời. Nếu nghiệp vụ cần một snapshot logic nhất quán giữa nhiều đối tượng, cần thiết kế ở tầng dữ liệu hoặc quy trình ứng dụng, không dựa đơn thuần vào MGET.

## 11. Custom routing: tại sao đúng ID vẫn không đọc được?

Elasticsearch dùng **routing** để xác định shard chứa document. Theo mặc định, routing thường được suy ra từ ID. Khi ghi bằng **custom routing**, phải dùng routing tương ứng để tìm đúng shard.

Ví dụ index yêu cầu routing tường minh:

~~~http
PUT /tenant-products-lab
Content-Type: application/json

{
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "name": { "type": "text" }
    }
  }
}
~~~

Ghi document của tenant:

~~~http
PUT /tenant-products-lab/_doc/p-1001?routing=tenant-a&refresh=wait_for
Content-Type: application/json

{
  "tenant_id": "tenant-a",
  "name": "Tai nghe cho tenant A"
}
~~~

Đọc lại:

~~~http
# Đúng routing đã dùng khi index
GET /tenant-products-lab/_doc/p-1001?routing=tenant-a

# Trong MGET: đặt routing cho từng mục
POST /tenant-products-lab/_mget
Content-Type: application/json

{
  "docs": [
    { "_id": "p-1001", "routing": "tenant-a" }
  ]
}
~~~

Nếu thiếu hoặc dùng routing khác, Elasticsearch có thể từ chối yêu cầu (khi `_routing.required`) hoặc tìm nhầm shard và trả kết quả không có document, tùy cấu hình. **Đừng kết luận dữ liệu mất** khi ID đúng nhưng routing sai.

**Routing không phải cơ chế phân quyền tenant.** Với hệ thống đa tenant, cần xác thực tenant và kiểm soát quyền truy cập độc lập; không cho người dùng tùy ý gửi `routing` rồi dựa vào đó làm bảo mật.

## 12. Alias và việc lấy document

Ứng dụng thường sử dụng alias như `products-read` thay cho index vật lý để không phụ thuộc tên index khi reindex/cutover.

| Cấu hình alias | Get theo ID | Multi Get |
| --- | --- | --- |
| Alias trỏ **một** index | Có thể dùng khi API phân giải được một index | Có thể chỉ định alias như index đích theo quy tắc API |
| Alias trỏ **nhiều** index | Không thể giả định Get tự tìm ID trên tất cả; thường gặp lỗi yêu cầu một index duy nhất | Dùng `docs` với index cụ thể để bảo đảm rõ đích |
| Alias đổi đích từ v1 sang v2 | Request mới có thể đọc dữ liệu từ đích mới sau cập nhật alias | Cần xét từng request, index đích, consistency và thời điểm cutover |

**Lưu ý đặc biệt:** `is_write_index: true` dùng để chỉ định **write index** khi ghi qua alias; nó **không** làm Get theo ID mặc nhiên biết phải tìm ở write index nếu alias vẫn trỏ nhiều index. Khi thiết kế đường đọc theo ID, hãy dùng alias chỉ trỏ một index hoặc index vật lý xác định; với search trên nhiều index, dùng `_search` phù hợp.

Một lần chuyển alias nguyên tử chỉ thay đổi **metadata đích**, không sao chép document, không chờ reindex và không bảo đảm mọi cập nhật đồng thời đã được chuyển sang index mới. Vì vậy nếu Get sau cutover trả 404, hãy kiểm tra kế hoạch reindex/delta đồng bộ chứ không chỉ nghi ngờ cấu hình Get.

## 13. Java API Client: đọc một hoặc nhiều document

Với **Elasticsearch Java API Client**, kiểu trả về của Get thường là `GetResponse<T>`; nếu biết DTO tương ứng với `_source`, client có thể deserialize JSON thành object Java.

Ví dụ dùng `ProductDoc` là một record hoặc POJO của ứng dụng với các field/ánh xạ JSON tương ứng:

~~~java
// ElasticsearchClient client đã được cấu hình với endpoint, TLS, auth.
var response = client.get(
    g -> g.index("catalog-products-lab").id("p-1001"),
    ProductDoc.class
);

if (response.found()) {
    ProductDoc product = response.source();
    System.out.println(product);
} else {
    System.out.println("Không tìm thấy product");
}
~~~

**Cẩn thận:** `source()` có thể là `null` khi request không lấy source hoặc index không cung cấp source; không giả định `found()` luôn kéo theo object DTO được giải mã. Với GET missing, hành vi ném exception hoặc trả response `found=false` còn phụ thuộc vào phiên bản client/transport và cách xử lý status; cần dùng đúng API và kiểm tra ngoại lệ theo phiên bản đang triển khai.

Lấy nhiều ID:

~~~java
var response = client.mget(
    m -> m.index("catalog-products-lab")
          .ids("p-1001", "p-1002", "p-does-not-exist"),
    ProductDoc.class
);

for (var item : response.docs()) {
    if (item.isResult()) {
        var result = item.result();
        if (result.found()) {
            System.out.println(result.source());
        } else {
            System.out.println("ID không tồn tại: " + result.id());
        }
    } else if (item.isFailure()) {
        System.err.println("MGET item lỗi: " + item.failure());
    }
}
~~~

Đây là ví dụ hướng sử dụng **Java API Client kiểu typed response**; tên class/builder và cách phát hiện item lỗi cần đối chiếu với phiên bản thư viện trong ứng dụng. Điểm cốt lõi là **kiểm tra từng item**, không coi cả batch thành công chỉ vì `client.mget(...)` trả response.

### 13.1. Spring Data Elasticsearch

Trong **Spring Data Elasticsearch**, có thể dùng `ElasticsearchOperations`/`ElasticsearchRestTemplate` phù hợp với phiên bản để đọc theo ID, chẳng hạn:

~~~java
ProductDoc product = operations.get(
    "p-1001",
    ProductDoc.class,
    IndexCoordinates.of("catalog-products-lab")
);
~~~

Với nhiều ID, Spring Data có API multi-get trong những phiên bản tương ứng hoặc có thể dùng Elasticsearch Java API Client trực tiếp; hãy kiểm tra chữ ký và kiểu phản hồi của bản Spring Data đang dùng. Các repository dùng ID có thể có `findById` và `findAllById`, nhưng **không nên giả định mọi phương thức repository luôn tạo đúng một request MGET trong mọi phiên bản hoặc cấu hình**.

Một số quy tắc triển khai:

- Lưu `_id` cùng index/routing cần thiết trong mô hình nghiệp vụ hoặc metadata.
- Bỏ kết quả thiếu theo chính sách nghiệp vụ (trả 404, null, danh sách thiếu), không ép thành object rỗng.
- Xử lý timeout, retry có backoff và lỗi phân quyền/cluster riêng biệt.
- Giới hạn batch, tránh đưa danh sách ID khổng lồ vào một request.
- Kiểm soát dữ liệu trong log: không in toàn bộ `_source` nếu có PII, token hay thông tin nhạy cảm.

## 14. Hiệu năng, batching và các sai lầm phổ biến

### 14.1. MGET giảm round trip nhưng không thay đổi số shard phải đọc

Giả sử API của ứng dụng cần hiển thị 80 sản phẩm đã biết ID:

~~~text
Phương án A:
  HTTP GET p-1
  HTTP GET p-2
  ...
  HTTP GET p-80

Phương án B:
  HTTP POST /_mget
  ids: [p-1, p-2, ..., p-80]
~~~

Phương án B thường giảm overhead mạng và code điều phối so với 80 request **tuần tự**, nhưng Elasticsearch vẫn phải định tuyến từng ID đến shard tương ứng. Nếu response gồm những document rất lớn, tải mạng/heap của một batch vẫn có thể nặng. Cần benchmark theo **số ID, kích thước source, độ phân tán shard, concurrency và p95/p99 latency**.

### 14.2. Quy tắc batching thực tế

1. **Giới hạn số ID và dung lượng request/response** theo workload; không có một kích thước batch tối ưu cho mọi cluster.
2. Sử dụng `_source` filtering để giảm payload không cần thiết.
3. Nếu sử dụng **custom routing**, truyền routing đúng cho từng ID; có thể nhóm theo index/routing theo thiết kế.
4. Theo dõi **từng item failure**, phân biệt 404 hợp lệ, thiếu quyền và lỗi tạm thời.
5. Dùng timeout và retry có kiểm soát; khi request thất bại hoàn toàn, không được giả định đã có đầy đủ kết quả.
6. Đo độ trễ và thông lượng so với Get tuần tự/song song, không tối ưu chỉ theo số request HTTP.

### 14.3. Bảng sự cố

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Get 404 với ID “đúng” | Sai index/alias, sai routing, chưa đồng bộ sang index mới | Kiểm tra `_index`, `_id`, routing và cutover |
| Get tìm được nhưng không có `_source` | `_source=false` trong request hoặc source không khả dụng | Kiểm tra request và mapping |
| Get thấy bản ghi mới nhưng `_search` chưa thấy | Chưa refresh | Dùng `refresh=wait_for` khi ghi cần search ngay |
| HEAD 404 nhưng ứng dụng khẳng định đã ghi | Sai index/routing, write chưa hoàn tất, vấn đề đồng bộ | Kiểm tra write response và địa chỉ đọc |
| MGET HTTP 200 nhưng thiếu một số sản phẩm | Một số `docs[]` có `found:false` hoặc `error` | Duyệt từng item, lập chính sách lỗi/thiếu |
| MGET qua nhiều index trả sai document | Client chỉ ghép bằng `_id` | Ghép bằng index + ID (+ routing nếu cần) |
| MGET gây spike heap và p99 cao | Batch quá lớn, source lớn, phân bố shard phức tạp | Chia batch, lọc source, benchmark |
| Alias đọc trỏ nhiều index khiến Get lỗi | Get cần resolve đích đơn nhất | Dùng index cụ thể hoặc thiết kế alias single-index |
| `stored_fields` không trả field | Trường chưa được mapping `store: true` | Dùng `_source` hoặc cập nhật thiết kế index |
| Lộ dữ liệu qua Get | Quyền đọc quá rộng, chỉ dựa source filtering | Thiết lập role/FLS/DLS hoặc API bảo vệ đúng |

## 15. Lab tổng hợp: từ một ID đến nhiều ID

Sau khi tạo index và dữ liệu ở các phần trên, thực hiện các bước sau:

1. Gọi `GET /catalog-products-lab/_doc/p-1001` và xác định `_index`, `_id`, `found`, `_source`, `_seq_no`, `_primary_term`.
2. Gọi `HEAD /catalog-products-lab/_doc/p-1001` rồi `HEAD /catalog-products-lab/_doc/p-nope`. Quan sát **HTTP status**, không tìm body response.
3. Dùng `_source_includes=sku,name,price` để chỉ lấy ba trường; so sánh kích thước JSON trả về với Get đầy đủ.
4. Gọi `GET /catalog-products-lab/_source/p-1001` và phân biệt body của Get source với Get thông thường.
5. Gọi `GET /catalog-products-lab/_doc/p-1001?stored_fields=sku` và phân tích sự khác nhau giữa `fields` và `_source`.
6. Gọi `POST /catalog-products-lab/_mget` với hai ID có thật và một ID không tồn tại. Giải thích từng phần tử `docs[]`.
7. Gọi `POST /_mget` với `docs` chứa một ID từ `catalog-products-lab` và một ID từ `catalog-products-archive-lab`. Ghép kết quả theo `(_index, _id)`.
8. Tạo document với custom routing trong `tenant-products-lab`, rồi dùng Get/MGET với routing tương ứng. Giải thích vì sao đọc thiếu routing có thể thất bại.
9. Thực hiện một update ngắn trên `p-1001` với `refresh=false`; so sánh kết quả Get realtime và Search trước/sau `POST /catalog-products-lab/_refresh`.
10. Viết pseudocode/API handler trả danh sách sản phẩm theo thứ tự ID người dùng gửi: `found=true` trả DTO; `found=false` ghi nhận ID thiếu; `error` trả thông tin lỗi được chuẩn hóa mà không để lộ dữ liệu nhạy cảm.

**Bài mở rộng về tính nhất quán:** Một MGET lấy sản phẩm A và B trong lúc dịch vụ khác cập nhật giá của cả hai qua các request độc lập. Vì sao MGET có thể đọc giá mới của A nhưng giá cũ của B? Nếu nghiệp vụ cần cả hai giá thay đổi như một đơn vị, bạn phải thiết kế giải pháp ở đâu?

## 16. Tổng kết

**Get API** đọc **một document theo `_index` + `_id`** (và routing phù hợp khi có), mặc định realtime, trả metadata và `_source` khi khả dụng. **HEAD exists** phù hợp nếu chỉ cần biết document có tồn tại; **Get source** chỉ trả nội dung nguồn; `_source` filtering giúp giảm dữ liệu trả về nhưng không phải cơ chế phân quyền.

**Multi Get API** gom **nhiều ID** vào một request, hỗ trợ đọc từ một hoặc nhiều index và có thể chỉ định tùy chọn theo từng document. MGET tiết kiệm round trip nhưng không tự tạo giao dịch nhất quán giữa các document; phải duyệt `docs[]` để xử lý **found, missing và error** cho từng mục.

Khi ứng dụng cần truy vấn theo **nội dung, filter, relevance, aggregation hoặc vector**, dùng **Search API** thay vì cố thay bằng Get/MGET. Biết chọn đúng API, hiểu cơ chế refresh và xử lý đầy đủ các trường hợp lỗi là nền tảng vận hành Elasticsearch an toàn và hiệu quả từ REST đến Java/Spring Data Elasticsearch.

### Tài liệu tham khảo

- [Elastic Docs – Get a document](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-get)
- [Elastic Docs – Get multiple documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-mget)
- [Elastic Docs – Get document source](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-get-source)
- [Elastic Docs – Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search)
- [Elastic Docs – Source field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-source-field)
- [Elastic Docs – Routing field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field)
