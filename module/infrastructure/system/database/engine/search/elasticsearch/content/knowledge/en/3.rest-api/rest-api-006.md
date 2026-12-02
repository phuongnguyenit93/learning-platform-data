# Định dạng NDJSON trong Bulk API và Multi Search API

## 1. Vì sao cần NDJSON khi làm việc với Elasticsearch?

Trong chương **REST API** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, ta đã biết Elasticsearch cung cấp HTTP API để tạo chỉ mục, lưu document, tìm kiếm toàn văn và phân tích dữ liệu. Khi một ứng dụng cần **ghi nhiều document** hoặc **thực hiện nhiều truy vấn tìm kiếm** trong cùng một lần gửi HTTP, cách truyền một JSON object duy nhất không còn thuận tiện.

Elasticsearch sử dụng **NDJSON (Newline Delimited JSON)** cho hai nhóm API quan trọng:

- **Bulk API (`_bulk`):** gửi nhiều thao tác ghi, cập nhật hoặc xóa document trong một HTTP request.
- **Multi Search API (`_msearch`):** gửi nhiều truy vấn tìm kiếm độc lập trong một HTTP request, rồi nhận tập kết quả theo thứ tự tương ứng.

NDJSON giúp phía máy chủ đọc request theo từng dòng và xử lý các cặp thông tin mà không nhất thiết phải dựng một cây JSON lớn cho toàn bộ payload. Đây là **định dạng truyền tải của request**, không phải kiểu dữ liệu của index hay một ngôn ngữ truy vấn mới.

Trong lộ trình học Elasticsearch, kiến thức NDJSON kết nối trực tiếp với các phần **mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search** và xử lý lỗi. Ví dụ, `_bulk` có thể đẩy hàng nghìn document để thực nghiệm indexing; `_msearch` có thể lấy danh sách kết quả, gợi ý và thống kê trong một lượt gọi từ giao diện tìm kiếm.

### Mục tiêu sau bài học

1. Nhận biết chính xác cấu trúc NDJSON, điểm khác biệt với JSON array và yêu cầu xuống dòng cuối.
2. Tạo được request `_bulk` gồm `index`, `create`, `update` và `delete` theo đúng số dòng.
3. Tạo được request `_msearch` bằng các cặp **header/body**, kể cả khi header rỗng.
4. Phân tích phản hồi và lỗi **theo từng thao tác** hoặc **từng truy vấn con**.
5. Gửi tệp NDJSON an toàn qua `curl`, tránh lỗi encoding, xuống dòng hoặc mất byte trong quá trình truyền.
6. Chọn cách chia lô, thử lại và giới hạn tài nguyên phù hợp với ứng dụng thực tế.

## 2. NDJSON là gì?

NDJSON là một chuỗi các giá trị JSON độc lập được ngăn cách bằng ký tự xuống dòng (newline). Trong hai API đang học, mỗi dòng nội dung cần là **một JSON object hợp lệ**, viết trên **một dòng vật lý**.

Ví dụ hợp lệ:

```ndjson
{"id":101,"name":"Tai nghe Bluetooth"}
{"id":102,"name":"Bàn phím cơ"}
{"id":103,"name":"Chuột không dây"}
```

Đây là **ba JSON object**, mỗi object nằm riêng trên một dòng. Toàn bộ payload **không** phải một JSON array.

Cấu trúc JSON array dưới đây là JSON hợp lệ, nhưng **không phải định dạng request** mà `_bulk` và `_msearch` yêu cầu:

```json
[
  {"id":101,"name":"Tai nghe Bluetooth"},
  {"id":102,"name":"Bàn phím cơ"}
]
```

Tương tự, JSON object bị chia thành nhiều dòng theo kiểu pretty-print sẽ làm hỏng ranh giới NDJSON:

```text
{
  "id": 101,
  "name": "Tai nghe Bluetooth"
}
```

Với NDJSON, bốn dòng trên không được gộp thành một object khi Elasticsearch đọc theo từng dòng; parser sẽ hiểu sai hoặc trả lỗi.

### 2.1. Quy tắc truyền tải cần nhớ

| Quy tắc | Giải thích |
| --- | --- |
| Mỗi dòng là một JSON object | Không đặt dấu phẩy giữa các dòng; không bọc toàn bộ trong `[ ]` |
| Một object nằm trọn trên một dòng | Tránh pretty-print và xuống dòng thật bên trong object |
| Dòng cuối **phải kết thúc bằng newline** | Cả Bulk và Multi Search yêu cầu kết thúc payload bằng `\n`; `\r\n` cũng được chấp nhận |
| Dùng UTF-8 | Nên lưu tệp UTF-8 **không BOM**, nhất là khi có tiếng Việt |
| Content-Type phù hợp | Gửi `Content-Type: application/x-ndjson`; các API cũng hỗ trợ `application/json` nhưng NDJSON rõ nghĩa hơn |
| Giữ nguyên byte của tệp | Dùng `curl --data-binary @file.ndjson` thay cho cách gửi có thể thay đổi hoặc loại bỏ ký tự xuống dòng |
| Không thêm dòng trống tùy tiện | Dòng trống có thể phá vỡ cặp action/source hoặc header/body |

Một chuỗi JSON có thể biểu diễn ký tự xuống dòng **bên trong giá trị** bằng escape `\n`; escape này không làm tách dòng NDJSON. Ngược lại, ký tự xuống dòng vật lý bên trong dấu ngoặc kép sẽ làm JSON không hợp lệ.

### 2.2. Cách đọc một request NDJSON

Có thể hình dung việc phân tích request theo chuỗi dòng:

```mermaid
flowchart LR
  A["HTTP request body"] --> B["Tách theo newline"]
  B --> C["Parse JSON của từng dòng"]
  C --> D{"API nào?"}
  D -->|"Bulk"| E["Action metadata + dữ liệu thao tác"]
  D -->|"Multi Search"| F["Search header + search body"]
  E --> G["Xử lý các thao tác ghi"]
  F --> H["Thực hiện các truy vấn tìm kiếm"]
```

Điểm khác nhau nằm ở **ngữ nghĩa các dòng**, không phải bản thân cú pháp JSON.

## 3. Chuẩn bị môi trường thực hành

Các ví dụ giả định Elasticsearch đang chạy cục bộ tại `http://localhost:9200` và cho phép gọi HTTP trực tiếp (lab đã cấu hình phù hợp). Với môi trường bảo mật, hãy dùng **HTTPS và phương thức xác thực được cấp**; không nên tắt bảo mật chỉ để chạy ví dụ.

Có thể dùng terminal Linux/macOS với `curl` hoặc Windows PowerShell với `curl.exe`. Trên Windows PowerShell 5.1, gọi `curl.exe` giúp tránh nhầm với alias `curl` dành cho `Invoke-WebRequest`.

Kiểm tra kết nối:

```powershell
curl.exe "http://localhost:9200/"
curl.exe "http://localhost:9200/_cluster/health?pretty"
```

Để có kết quả tìm kiếm và aggregation nhất quán với ví dụ, tạo index `products` trước:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name":        { "type": "text" },
      "description": { "type": "text" },
      "category":    { "type": "keyword" },
      "price":       { "type": "long" },
      "stock":       { "type": "integer" }
    }
  }
}
```

Ở đây `name` và `description` dùng `text` để tìm kiếm toàn văn; `category` dùng `keyword` cho lọc/aggregation; `price` và `stock` dùng kiểu số. Nếu index `products` đã tồn tại và mapping khác, hãy chọn một index thử nghiệm mới hoặc kiểm tra mapping trước khi thực hiện.

Lệnh HTTP tương đương trên PowerShell:

```powershell
$indexJson = '{"mappings":{"properties":{"name":{"type":"text"},"description":{"type":"text"},"category":{"type":"keyword"},"price":{"type":"long"},"stock":{"type":"integer"}}}}'
Invoke-RestMethod -Method Put -Uri "http://localhost:9200/products" -ContentType "application/json" -Body $indexJson
```

Các đoạn `http` trong bài minh họa cú pháp REST API theo phong cách Kibana Dev Tools; các đoạn `powershell` và `bash` minh họa lệnh terminal.

## 4. Bulk API: cách các dòng NDJSON biểu diễn thao tác ghi

Endpoint thường dùng:

```http
POST /_bulk
```

Có thể chỉ định index mặc định trên đường dẫn:

```http
POST /products/_bulk
```

Một request Bulk là chuỗi các **action**. Tùy loại action, Elasticsearch sẽ đọc thêm một dòng dữ liệu ngay sau dòng metadata.

| Action | Dòng thứ nhất | Dòng thứ hai | Ý nghĩa |
| --- | --- | --- | --- |
| `index` | `{"index":{"_index":"products","_id":"101"}}` | Toàn bộ `_source` document | Tạo mới hoặc thay thế document theo ID |
| `create` | `{"create":{"_index":"products","_id":"102"}}` | Toàn bộ `_source` document | Chỉ tạo nếu ID chưa tồn tại; nếu trùng thường trả xung đột |
| `update` | `{"update":{"_index":"products","_id":"101"}}` | Object có `doc`, `script`, `upsert`... | Cập nhật document hiện có theo yêu cầu cụ thể |
| `delete` | `{"delete":{"_index":"products","_id":"102"}}` | **Không có** | Xóa document theo ID |

Lưu ý rằng `_index` là tên index chứa document, còn `_id` là định danh document. Khi đã dùng đường dẫn `/products/_bulk`, có thể bỏ `_index` ở từng metadata line nếu tất cả cùng gửi đến `products`.

### 4.1. Sơ đồ số dòng Bulk

```text
Dòng 1: {"index":{...}}     ← action metadata
Dòng 2: {"name":"...",...}  ← document source
Dòng 3: {"update":{...}}    ← action metadata
Dòng 4: {"doc":{...}}       ← update body
Dòng 5: {"delete":{...}}    ← action metadata; không có dòng dữ liệu
Dòng 6: {"create":{...}}    ← action metadata
Dòng 7: {"name":"...",...}  ← document source
Dòng cuối kết thúc bằng newline
```

**Không thể suy ra số thao tác Bulk chỉ bằng cách chia đôi số dòng**, vì `delete` chỉ chiếm một dòng. Đây là khác biệt quan trọng so với `_msearch`.

### 4.2. Ví dụ sai cần nhận biết

Sai vì có dấu phẩy giữa hai object và bọc trong array:

```json
[
  {"index":{"_id":"101"}},
  {"name":"Tai nghe Bluetooth"}
]
```

Sai vì `delete` bị gắn thêm dòng dữ liệu:

```ndjson
{"delete":{"_index":"products","_id":"101"}}
{"name":"Dòng này không thuộc delete"}
```

Elasticsearch sẽ cố diễn giải dòng thứ hai như action metadata tiếp theo, dẫn đến lỗi. Để tránh sai, cần lập danh sách action và tự kiểm tra từng cặp dòng trước khi gửi.

## 5. Thực hành: nạp document bằng Bulk API

Tạo tệp `bulk-products.ndjson` có **chính xác** nội dung dưới đây; đảm bảo có newline sau dấu `}` ở dòng cuối:

```ndjson
{"index":{"_index":"products","_id":"101"}}
{"name":"Tai nghe Bluetooth chống ồn","description":"Tai nghe không dây cho công việc","category":"audio","price":1490000,"stock":12}
{"create":{"_index":"products","_id":"102"}}
{"name":"Bàn phím cơ","description":"Bàn phím dùng cho lập trình","category":"accessories","price":890000,"stock":5}
{"index":{"_index":"products","_id":"103"}}
{"name":"Tai nghe chụp tai","description":"Micro chống ồn, âm thanh rõ","category":"audio","price":990000,"stock":8}
```

Payload này có **sáu dòng nội dung và ba action**: hai `index`, một `create`.

### 5.1. Gửi file bằng cURL

Trên Linux/macOS:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-products.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Trên Windows PowerShell, để tránh khó khăn khi xuống dòng lệnh, có thể viết thành một dòng:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@bulk-products.ndjson" "http://localhost:9200/_bulk?refresh=wait_for"
```

Dấu `@` trong đối số của `--data-binary` bảo cURL đọc nội dung từ tệp. Không dùng dạng gửi JSON string thông thường nếu nó làm thay đổi ranh giới các dòng.

Tham số `refresh=wait_for` phục vụ **thực hành**: yêu cầu đợi refresh liên quan để những thao tác ghi hoàn tất có thể được nhìn thấy trong tìm kiếm. Đây không phải chỉ thị phải refresh ngay lập tức trong mọi trường hợp. Với tải nhập dữ liệu lớn, cần cân nhắc chính sách refresh để tránh giảm throughput.

### 5.2. Phân tích phản hồi Bulk

Phản hồi minh họa (rút gọn, các trường/thời gian thực tế có thể khác):

```json
{
  "took": 18,
  "errors": false,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "102",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "103",
        "status": 201,
        "result": "created"
      }
    }
  ]
}
```

- `took` biểu diễn thời gian xử lý phía Elasticsearch theo đơn vị mili giây.
- `errors` cho biết có ít nhất một action thất bại hay không; nếu `false` thì các action trong request đã không báo lỗi xử lý tương ứng.
- `items` trả kết quả **theo đúng thứ tự action trong request**, giúp ánh xạ lỗi về document gốc.
- Mỗi item có `status`, và nếu thất bại thường có thêm thông tin `error`.

**Cực kỳ quan trọng:** HTTP request Bulk có thể trả mã HTTP thành công dù **một số thao tác bên trong thất bại**. Không được coi HTTP 200 là bằng chứng rằng mọi document đều được lưu; luôn đọc `errors` và kiểm tra từng phần tử `items` khi cần.

### 5.3. Kiểm tra document sau khi nạp

```powershell
curl.exe "http://localhost:9200/products/_count?pretty"
curl.exe "http://localhost:9200/products/_search?q=category:audio&pretty"
```

Nếu đây là index mới chỉ chứa ba document mẫu và cả ba action thành công, `_count` dự kiến là **3**, còn truy vấn `category:audio` phù hợp với hai sản phẩm `101` và `103`. Dùng Query DSL sẽ rõ ràng hơn khi phát triển ứng dụng:

```http
GET /products/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

## 6. Bulk update và delete: số dòng không còn cố định theo cặp

Tạo tệp thứ hai có tên `bulk-changes.ndjson`:

```ndjson
{"update":{"_index":"products","_id":"101"}}
{"doc":{"stock":10}}
{"delete":{"_index":"products","_id":"102"}}
```

Dòng 1 yêu cầu cập nhật document `101`; dòng 2 cung cấp phần dữ liệu muốn thay đổi, ở đây là `stock`. Dòng 3 xóa document `102` và **không có dòng kế tiếp dành cho delete**.

Gửi request:

```bash
curl -sS -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-changes.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Sau khi thành công, document `101` có `stock=10`; document `102` bị xóa; document `103` vẫn tồn tại. Nếu xóa một ID không có sẵn, item `delete` có thể trả `404/not_found`; ứng dụng cần phân biệt trường hợp này với lỗi hệ thống.

Có thể dùng `script` trong body của `update` để thực hiện phép cập nhật như tăng số đếm. Tuy nhiên, lặp lại một phép tăng khi retry có thể làm tăng **hai lần**. Phải hiểu tính lặp lại của thao tác trước khi thiết kế logic thử lại.

## 7. Bulk không phải giao dịch toàn bộ: xử lý lỗi và thử lại

Một request Bulk được tối ưu để giảm chi phí nhiều lần gọi HTTP và phối hợp gửi các thao tác, nhưng **không bảo đảm atomicity cho toàn bộ request** theo kiểu “thành công tất cả hoặc rollback tất cả”. Một phần document có thể ghi thành công trong khi phần khác lỗi.

Ví dụ phản hồi có lỗi ở một item:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "101",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "102",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    }
  ]
}
```

Ví dụ này minh họa việc `create` trùng ID có thể thất bại dù thao tác `index` khác vẫn thành công. Thông báo thực tế và trường bổ sung phụ thuộc phiên bản Elasticsearch.

### 7.1. Các mã trạng thái cần phân biệt

| Mã/hiện tượng | Ví dụ nguyên nhân | Cách xử lý thường gặp |
| --- | --- | --- |
| `200`, `201` theo item | Cập nhật, xóa hoặc tạo thành công | Ghi nhận thành công theo item |
| `400` | Mapping/type sai, document hoặc payload không hợp lệ | Sửa dữ liệu hay mapping; không retry vô hạn |
| `404` | Update/delete document không có sẵn hoặc index không có | Kiểm tra yêu cầu nghiệp vụ và ID; phân biệt not-found với lỗi dịch vụ |
| `409` | `create` trùng ID hoặc xung đột phiên bản | Kiểm tra trùng lặp, concurrency và chiến lược upsert/định danh |
| `429` | Từ chối vì quá tải tài nguyên hoặc hàng đợi | Retry có giới hạn với exponential backoff và jitter |
| `503` hoặc lỗi tạm thời | Node/shard chưa sẵn sàng, dịch vụ gián đoạn | Kiểm tra trạng thái cluster rồi retry có kiểm soát |
| Request trả lỗi `413` | Payload vượt giới hạn HTTP request | Giảm kích thước lô |
| Timeout hoặc mất kết nối | Chưa rõ thao tác đã được thực hiện hay chưa | Xác minh trạng thái, áp dụng chiến lược ghi idempotent trước khi thử lại |

Lỗi mức request khác với lỗi mức item. Nếu HTTP request bị từ chối trước khi xử lý thì có thể không có `items`; nếu một số item lỗi sau khi xử lý thì cần đọc từng phần tử `items` để biết chính xác.

### 7.2. Quy trình retry thực tế

1. Gán cho mỗi action một định danh trong ứng dụng để tìm lại payload gốc và vị trí trong `items`.
2. Đọc phản hồi; chỉ đưa các item cần thử lại vào lô mới, với action và source tương ứng.
3. Phân loại lỗi **tạm thời** (như `429`, lỗi hạ tầng) và lỗi **cố định** (như mapping sai); đặt số lần retry tối đa, thời gian chờ tăng dần và ghi log.
4. Với timeout không rõ đã ghi thành công hay chưa, phải xem xét **tính idempotent** của action. `index` cùng một `_id` và cùng dữ liệu có thể đưa `_source` về trạng thái giống nhau khi gửi lại, nhưng `create` có thể trả `409`; `update` bằng script tăng số có thể tạo tác dụng phụ thêm lần nữa.
5. Đưa các item lỗi kéo dài vào luồng xử lý riêng (ví dụ dead-letter queue hoặc báo cáo nhập liệu), tránh làm mất dữ liệu hoặc chặn toàn bộ pipeline.

**Không retry toàn bộ Bulk một cách mù quáng** sau khi đã thấy lỗi một phần. Đặc biệt, hãy lưu ý thao tác update theo script, xung đột phiên bản và các thay đổi đồng thời từ ứng dụng khác.

### 7.3. Chọn kích thước lô

Không có một số lượng document “đúng cho mọi hệ thống”. Một lô quá nhỏ tăng overhead HTTP; một lô quá lớn tiêu tốn bộ nhớ, tăng độ trễ, làm khó retry và có thể vượt giới hạn kích thước request. Nên bắt đầu với lô vừa phải, đo cả **số document**, **số byte**, throughput indexing, CPU/heap, thời gian phản hồi và tỷ lệ `429`, rồi điều chỉnh.

Việc chạy nhiều Bulk request đồng thời có thể cải thiện throughput cho đến khi cluster bị bão hòa. Luôn áp dụng **backpressure**, giới hạn số request đồng thời và quan sát trạng thái shard/heap. Nếu dùng Java Elasticsearch Client hay Spring Data Elasticsearch để nạp dữ liệu, vẫn phải kiểm tra phản hồi từng item và thiết kế retry với cùng nguyên tắc.

## 8. Multi Search API: một request chứa nhiều truy vấn độc lập

Bulk xử lý **thao tác ghi**; Multi Search (msearch) xử lý **truy vấn đọc**. Đây là khác biệt quan trọng về mục đích, dù cả hai đều dùng NDJSON.

Endpoint phổ biến:

```http
POST /_msearch
```

Hoặc đặt index mặc định ở path:

```http
POST /products/_msearch
```

Msearch đọc **các cặp hai dòng**:

1. **Header line:** một JSON object mô tả ngữ cảnh truy vấn, ví dụ `{"index":"products"}`; nếu index mặc định đã được cung cấp trên path, có thể dùng header rỗng `{}`.
2. **Body line:** một JSON object chứa search request body, tức là Query DSL, `size`, `sort`, `aggs` và các trường hợp lệ khác của search body.

```text
Dòng 1: {"index":"products"}     ← header tìm kiếm 1
Dòng 2: {"query":{...}}           ← body tìm kiếm 1
Dòng 3: {"index":"products"}     ← header tìm kiếm 2
Dòng 4: {"query":{...}}           ← body tìm kiếm 2
...
Dòng cuối kết thúc bằng newline
```

Nếu không cần tùy chọn header riêng và path đã cho biết index, **vẫn phải giữ dòng header**:

```ndjson
{}
{"query":{"match":{"name":"tai nghe"}}}
{}
{"query":{"term":{"category":"audio"}}}
```

Dòng `{}` rỗng về thuộc tính nhưng **không được xóa**: thiếu nó sẽ lệch toàn bộ cách ghép cặp.

### 8.1. Header và body không phải cùng một JSON object

| Nơi đặt tham số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Header | `{"index":"products"}` | Chọn index cho truy vấn tương ứng |
| Header | `{"index":"products","search_type":"query_then_fetch"}` | Cấu hình một số tùy chọn thực thi search |
| Body | `{"query":{"match":{"name":"tai nghe"}}}` | Truy vấn toàn văn |
| Body | `{"size":0,"aggs":{"by_category":{"terms":{"field":"category"}}}}` | Trả aggregation mà không cần hits |
| Body | `{"sort":[{"price":"asc"}],"size":5}` | Sắp xếp và giới hạn kết quả |

Không đặt toàn bộ các truy vấn dưới khóa `searches` trong một JSON object, và không đặt `index` như một trường tùy ý bên trong phần `query`. Elasticsearch diễn giải từng header trước khi xử lý body đi kèm.

## 9. Thực hành: hai truy vấn trong một Multi Search request

Giả sử `products` đã được nạp từ mục Bulk và không còn document `102` sau ví dụ cập nhật/xóa. Tạo tệp `product-searches.ndjson` chứa bốn dòng sau:

```ndjson
{"index":"products"}
{"query":{"match":{"name":"tai nghe"}},"size":5}
{"index":"products"}
{"query":{"bool":{"filter":[{"term":{"category":"audio"}},{"range":{"price":{"lte":2000000}}}]}},"size":0,"aggs":{"avg_audio_price":{"avg":{"field":"price"}}}}
```

**Truy vấn 1** tìm toàn văn “tai nghe” trên `name` và trả tối đa năm hits. Elasticsearch sẽ dùng analyzer phù hợp với mapping để xử lý trường `text`; xếp hạng phụ thuộc nội dung và cấu hình relevance scoring.

**Truy vấn 2** lấy các document thuộc danh mục `audio` và có giá không quá 2.000.000, sau đó tính giá trung bình qua `avg` aggregation. `size:0` bỏ qua danh sách hits nhưng vẫn cho phép trả kết quả tổng hợp. Vì `category` có mapping `keyword`, dùng `term` cho giá trị chính xác.

Gửi request:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@product-searches.ndjson' \
  'http://localhost:9200/_msearch'
```

Hoặc trên PowerShell:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@product-searches.ndjson" "http://localhost:9200/_msearch"
```

### 9.1. Đọc phản hồi theo thứ tự

Msearch trả một object có trường `responses` là array. Mỗi phần tử tương ứng **theo thứ tự gửi** với một cặp header/body; request thứ nhất ở `responses[0]`, request thứ hai ở `responses[1]`.

Ví dụ minh họa được rút gọn để làm rõ cấu trúc, không phải phản hồi Elasticsearch nguyên văn:

```json
{
  "responses": [
    {
      "status": 200,
      "hits": {
        "hits": [
          {"_id": "101", "_source": {"name": "Tai nghe Bluetooth chống ồn"}},
          {"_id": "103", "_source": {"name": "Tai nghe chụp tai"}}
        ]
      }
    },
    {
      "status": 200,
      "hits": {"hits": []},
      "aggregations": {
        "avg_audio_price": {"value": 1240000.0}
      }
    }
  ]
}
```

Nếu index chỉ có hai sản phẩm `audio` như ví dụ và giá chưa thay đổi, giá trung bình là **(1.490.000 + 990.000) / 2 = 1.240.000**. Thứ tự hits của truy vấn toàn văn có thể thay đổi theo điểm relevance, nên không nên hard-code thứ tự ID.

### 9.2. Tại sao Msearch khác một truy vấn `bool`?

- Một truy vấn `bool` tạo **một** tập kết quả theo tổ hợp các điều kiện; các điều kiện đóng góp vào một quá trình lọc/xếp hạng.
- Một request `_msearch` tạo **nhiều** truy vấn độc lập với cấu hình, filter, sort và aggregations riêng; phản hồi có nhiều kết quả riêng.
- Ví dụ giao diện thương mại điện tử: truy vấn A lấy 10 sản phẩm khớp từ khóa; truy vấn B lấy sản phẩm mới; truy vấn C trả phân bố sản phẩm theo thương hiệu. Msearch gom chúng trong một lần trao đổi HTTP.
- Msearch có thể tiết kiệm overhead của nhiều lần request, nhưng không khiến mọi truy vấn trở nên rẻ hơn. Các truy vấn nặng vẫn tốn tài nguyên và có thể chạy đồng thời tùy thiết lập/hạn mức của cluster.

## 10. Lỗi Multi Search và tính độc lập của các truy vấn

Giống Bulk, không nên chỉ dựa vào mã HTTP bên ngoài để kết luận mọi truy vấn con đã thành công. Một truy vấn có thể lỗi do index không tồn tại, field hoặc cú pháp truy vấn không hợp lệ, thiếu tài nguyên hoặc timeout, trong khi truy vấn khác thành công.

Ví dụ **minh họa cấu trúc** phản hồi có một truy vấn lỗi:

```json
{
  "responses": [
    {
      "status": 200,
      "hits": {"hits": []}
    },
    {
      "status": 404,
      "error": {
        "type": "index_not_found_exception",
        "reason": "no such index"
      }
    }
  ]
}
```

Trong thực tế, đối tượng lỗi có thể chứa các trường khác. Khi xử lý phản hồi:

1. Đánh số truy vấn từ lúc xây payload, lưu loại truy vấn hoặc mục tiêu UI tương ứng.
2. Duyệt từng phần tử `responses[i]` và kiểm tra `status`/`error` theo từng truy vấn.
3. Hiển thị dữ liệu thành công ở phần giao diện tương ứng; lỗi của một ô thống kê không nhất thiết làm hỏng toàn bộ danh sách kết quả.
4. Với lỗi tạm thời, retry có kiểm soát; với lỗi cấu hình hoặc syntax, sửa truy vấn.
5. Không suy luận rằng mọi kết quả đều đến từ **một snapshot giao dịch đồng nhất** khi dữ liệu liên tục thay đổi. Msearch nhóm request qua HTTP, không biến nhiều phép đọc thành một giao dịch ACID.

Nếu ứng dụng yêu cầu tính nhất quán thời điểm giữa nhiều truy vấn, hãy nghiên cứu các cơ chế phù hợp như point-in-time khi được API hỗ trợ, cách quản lý làm mới index và quy tắc nghiệp vụ. Đừng xem một request Msearch là đủ để bảo đảm đồng nhất tuyệt đối.

## 11. So sánh nhanh Bulk và Multi Search

| Tiêu chí | Bulk API (`_bulk`) | Multi Search API (`_msearch`) |
| --- | --- | --- |
| Mục tiêu | Ghi, cập nhật, xóa nhiều document | Thực hiện nhiều truy vấn tìm kiếm |
| Loại thao tác | `index`, `create`, `update`, `delete` | Nhiều search body chứa Query DSL/aggregation |
| Cấu trúc dòng | Action metadata; thêm source/body trừ `delete` | Luôn là cặp header + body |
| Dòng trống header | Không có khái niệm tương tự | Có thể dùng `{}` làm header |
| Kết quả chính | `items` và `errors` | `responses` |
| Điều cần kiểm tra | `status`/`error` của **từng action** | `status`/`error` của **từng search** |
| Tính toàn bộ | Không atomic cho toàn lô | Không có snapshot giao dịch chung chỉ vì gọi cùng request |
| Tối ưu | Giảm overhead nạp dữ liệu, tăng throughput có kiểm soát | Giảm overhead nhiều lời gọi tìm kiếm |
| Sai lầm thường gặp | Quên source line, thêm source sau `delete`, retry cả lô mù quáng | Quên header `{}`, ghép sai dòng, coi mọi subsearch đều thành công |

Cả hai API đều cần **dòng cuối kết thúc bằng newline** và đều thường dùng `Content-Type: application/x-ndjson`.

## 12. Những lỗi thường gặp khi tạo và gửi NDJSON

### 12.1. Thiếu newline cuối tệp

Editor có thể lưu đoạn text cuối mà không thêm `\n`. Một số request sẽ bị Elasticsearch từ chối với thông báo liên quan tới phần kết thúc NDJSON. Hãy bật tùy chọn “insert final newline” trong editor và kiểm tra byte cuối.

Trên PowerShell:

```powershell
$path = (Resolve-Path ".\bulk-products.ndjson").Path
$bytes = [System.IO.File]::ReadAllBytes($path)
($bytes.Length -gt 0) -and ($bytes[$bytes.Length - 1] -eq 10)
```

Kết quả `True` nghĩa là byte cuối là LF (mã 10). Nếu file dùng CRLF, byte cuối vẫn là LF. Kiểm tra này **chỉ kiểm tra newline cuối**, chưa xác minh toàn bộ payload có đúng cú pháp.

### 12.2. File lưu bằng UTF-8 có BOM hoặc encoding khác

Với tiếng Việt, nên lưu NDJSON ở **UTF-8 không BOM**. BOM ở đầu tệp có thể khiến dòng JSON đầu tiên không được parser nhận như mong đợi. Chú ý rằng Windows PowerShell 5.1 và PowerShell phiên bản mới có cách mặc định hóa encoding khác nhau khi ghi tệp. Nếu tạo file bằng editor, nên kiểm tra định dạng mã hóa ở thanh trạng thái và lưu lại theo UTF-8 không BOM.

### 12.3. Dùng pretty-print hoặc serialization sai

Ví dụ, trình serializer tạo JSON có thụt dòng thì khi dùng cho NDJSON, một object có thể chiếm nhiều dòng. Cần serialize **từng object** thành **một dòng JSON compact**, nối các dòng bằng `\n` và thêm `\n` ở cuối payload.

Pseudo-code xây một Msearch payload:

```text
lines = []
for each search:
    lines.add(serializeCompact(search.header))
    lines.add(serializeCompact(search.body))
payload = join(lines, "\n") + "\n"
```

Đối với Bulk, thuật toán cần phân biệt action có source/body hay không; không áp dụng quy tắc cố định “mỗi action luôn có hai dòng”.

### 12.4. Dùng `-d @file` thay cho `--data-binary @file`

Khi đọc file gửi lên Elasticsearch, dùng `--data-binary` để giữ nguyên nội dung, bao gồm ký tự xuống dòng:

```bash
curl -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-products.ndjson' \
  'http://localhost:9200/_bulk'
```

Các cách gửi dữ liệu dạng form hoặc text có thể làm thay đổi byte payload. Việc có Content-Type đúng **không sửa được** một payload đã bị thay đổi ký tự phân tách.

### 12.5. Không khớp số dòng header/body của Msearch

Với `_msearch`, mỗi truy vấn cần hai dòng. Có thể kiểm tra sơ bộ số dòng nội dung sau khi loại bỏ newline kết thúc: số dòng phải chẵn và mỗi dòng phải là object JSON hợp lệ. Với `_bulk`, đếm dòng chẵn/lẻ **không đủ**, do `delete` chỉ có một dòng.

Trên PowerShell, kiểm tra định dạng JSON từng dòng trong tệp thử nghiệm:

```powershell
$path = (Resolve-Path ".\product-searches.ndjson").Path
$lines = [System.IO.File]::ReadAllLines($path, [System.Text.Encoding]::UTF8)
$lines.Count % 2 -eq 0
foreach ($line in $lines) { $null = $line | ConvertFrom-Json }
```

Kiểm tra này chưa xác minh header có đúng thuộc tính hay body chứa Query DSL hợp lệ; đó là việc của các bước validation khác và phản hồi Elasticsearch.

### 12.6. Payload quá lớn hoặc có quá nhiều tìm kiếm đồng thời

Mỗi request đều tiêu thụ tài nguyên ở coordinator và các shard liên quan. Bulk quá lớn có thể bị từ chối hoặc tạo áp lực heap; Multi Search chứa nhiều truy vấn đắt đỏ cũng có thể gây hàng đợi và timeout. Đo hiệu năng với dữ liệu thực, giới hạn đồng thời và không coi gộp nhiều thao tác vào một HTTP request là biện pháp tối ưu mặc định trong mọi tình huống.

## 13. Áp dụng trong Java và Spring Data Elasticsearch

Ở tầng ứng dụng, thông thường bạn không cần ghép NDJSON thủ công nếu **client đang dùng đã hỗ trợ Bulk/Msearch**. Java API Client có các builder/request type cho bulk và msearch; Spring Data Elasticsearch cũng có các API thao tác document, tìm kiếm và thực hiện bulk theo khả năng phiên bản. Nên kiểm tra API phù hợp với phiên bản thư viện và Elasticsearch server.

Dù client tự serialize, các nguyên tắc vẫn giữ nguyên:

- `Bulk`: phân chia batch theo số thao tác và kích thước byte; theo dõi lỗi item, retry an toàn và đảm bảo định danh document.
- `Msearch`: ánh xạ vị trí kết quả với từng truy vấn ban đầu; kiểm tra lỗi trên mỗi response và giới hạn các truy vấn nặng.
- `Mapping`: chuẩn hóa kiểu trường từ đầu để bulk không thất bại vì sai kiểu và để tìm kiếm/aggregation trả kết quả đúng.
- `Analyzer và relevance scoring`: quyết định cách `match` phân tích từ khóa và xếp hạng hits; NDJSON chỉ bao bọc search body.
- `Vector search`: nếu phiên bản Elasticsearch và mapping hỗ trợ, có thể đặt truy vấn vector/kNN hợp lệ trong từng search body của Msearch. Các giới hạn và cú pháp phải được đối chiếu với client/server thực tế.

**Lưu ý bảo mật:** Không chèn API key, mật khẩu, thông tin cá nhân hay document nhạy cảm vào ví dụ công khai, log toàn bộ request hoặc repository. Khi chạy thật, bảo vệ kết nối HTTP bằng HTTPS và cấp quyền truy cập tối thiểu cho tài khoản ghi/tìm kiếm.

## 14. Bài tập thực hành và tiêu chí tự kiểm tra

**Bài tập A — Bulk có nhiều loại action.** Từ index `products`, tạo một NDJSON request lần lượt: tạo document `104`, cập nhật `stock` của `101` và xóa `103`. Đếm số dòng nội dung cần có và giải thích vì sao không nhất thiết là sáu dòng. Sau khi chạy, xem `errors` và từng `items` để khẳng định thao tác nào thành công.

**Bài tập B — Msearch cho trang danh mục.** Tạo tệp gồm ba cặp header/body để lấy: (1) năm sản phẩm phù hợp với cụm “tai nghe”; (2) sản phẩm `category=audio` được sắp theo `price` tăng dần; (3) số sản phẩm theo `category` bằng `terms` aggregation. Xác minh rằng `responses` có ba phần tử, mỗi phần tử ứng với một truy vấn gốc.

**Bài tập C — Tìm lỗi NDJSON.** Cho payload sau, hãy chỉ ra những điểm khiến nó không chạy đúng:

```text
{"index":{"_id":"105"}}
{
  "name":"Chuột Bluetooth",
  "price":350000
}
{"delete":{"_id":"104"}}
{"name":"Dòng dư"}
```

Gợi ý: có object bị pretty-print, body của action `delete` không được xuất hiện; cần có index mặc định trên đường dẫn nếu metadata không chỉ định `_index` và phải có newline cuối.

**Bài tập D — Retry.** Tưởng tượng lô Bulk có 50 action: 47 thành công, 2 bị `429`, 1 bị `400` do sai kiểu `price`. Hãy mô tả cách giữ liên kết giữa action và lỗi, action nào có thể thử lại, action nào phải đưa sang luồng sửa dữ liệu, và vì sao không nên gửi lại toàn bộ 50 thao tác.

### Câu hỏi ghi nhớ

1. Tại sao `_bulk` và `_msearch` dùng NDJSON mà không dùng một JSON array thông thường?
2. Tại sao `delete` trong Bulk chỉ có một dòng, còn một truy vấn trong Msearch luôn có hai dòng?
3. Tại sao phải dùng `--data-binary` khi truyền tệp NDJSON bằng cURL?
4. Tại sao HTTP 200 không đủ để kết luận mọi thao tác Bulk hoặc mọi truy vấn Msearch đều thành công?
5. Khi nào `create` có thể thất bại nếu gửi lại cùng payload, dù `index` với cùng `_id` có thể ghi đè?
6. Gộp ba truy vấn tìm kiếm trong một `_msearch` có giúp chúng đọc cùng một snapshot giao dịch không?

**Điểm cốt lõi:** NDJSON là giao ước **mỗi object một dòng**. Trong `_bulk`, dòng metadata mô tả action và có thể đi kèm dòng dữ liệu; trong `_msearch`, mỗi search được biểu diễn bằng cặp header/body. Đúng định dạng mới là điều kiện đầu tiên; để chạy ổn định còn phải kiểm tra kết quả từng item, xử lý lỗi và điều tiết tải theo tài nguyên cluster.
