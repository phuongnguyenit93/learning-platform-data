# Đọc phản hồi thành công, mã HTTP và cấu trúc lỗi trong Elasticsearch REST API

## 1. Mục tiêu và bối cảnh

Trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, người học làm việc với Elasticsearch để **lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document**, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search, shard, hiệu năng, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Khi sử dụng REST API, thao tác thành công trên giao thức HTTP chưa đủ để khẳng định dữ liệu đã đúng hay toàn bộ công việc đã hoàn tất.

Bài thuộc chương **REST API**, tập trung vào đề bài **“Đọc phản hồi thành công, mã HTTP và cấu trúc lỗi”**. Sau khi học, bạn có thể:

- Đọc status line, header và JSON body khi gọi Elasticsearch qua Kibana Dev Tools, `curl` hoặc ứng dụng Java.
- Phân biệt `200 OK`, `201 Created`, `404 Not Found`, `409 Conflict`, `429 Too Many Requests` và các mã khác theo ngữ cảnh endpoint.
- Hiểu `result`, `found`, `_shards`, `hits`, `timed_out`, `acknowledged`, `errors` và `items` trong từng nhóm API.
- Phân tích `error.type`, `error.reason`, `error.root_cause`, `caused_by` và `status` để xác định nguyên nhân lỗi.
- Xử lý đúng các trường hợp **HTTP thành công nhưng một phần thao tác thất bại**; quyết định có nên retry, sửa truy vấn hay báo lỗi nghiệp vụ.

> **Quy tắc xuyên suốt:** Xét **mã HTTP trước**, sau đó đọc **schema của đúng API**, rồi mới kết luận thành công về mặt nghiệp vụ. Không suy ra “mọi thứ đã xong” chỉ từ `status = 200`.

Các JSON response dưới đây là ví dụ minh họa thực tế về cấu trúc; tên node, số shard, điểm `_score`, thời gian và nội dung lỗi thay đổi theo dữ liệu, cấu hình cụm, phiên bản và API.

## 2. Anatomy của HTTP response

Một HTTP response thường có **status line**, **header**, dòng trống và **body**:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
```

Ý nghĩa:

| Phần | Cách đọc | Điều cần ghi nhớ |
|---|---|---|
| Status line | `201 Created` | Cho biết ý nghĩa của lần gọi API tại cấp HTTP |
| Header | `Content-Type: application/json` | Cho client biết định dạng body; một số API trả text, một số không có body |
| `_index`, `_id` | Tên index và ID của document | Xác nhận đối tượng được thao tác |
| `result` | `created` | Cho biết kết quả cụ thể, có thể khác dù HTTP đều thành công |
| `_version`, `_seq_no`, `_primary_term` | Thông tin phiên bản/điều phối đồng thời | Hữu ích với optimistic concurrency control |
| `_shards` | Số shard và tình trạng thao tác ghi | Phản ánh mức độ ghi nhận ở shard; không phải bằng chứng ứng dụng khác đã thấy dữ liệu |
 
API trả về JSON thường sử dụng header `Content-Type: application/json` hoặc media type có thông tin tương thích phiên bản. Các API `HEAD` không trả body; một số API quản trị `_cat` trả text theo mặc định và có thể dùng `?format=json` để lấy JSON. Client phải dựa trên **tài liệu của endpoint và Content-Type** thay vì luôn giả định body là một object JSON.

### Ba mức kiểm tra sau mỗi lần gọi

1. **HTTP:** Có kết nối và nhận response không? Status nằm trong khoảng thành công hay lỗi?
2. **API:** Body thể hiện `found`, `result`, `errors`, `timed_out`, `_shards.failed` hoặc `acknowledged` như thế nào?
3. **Nghiệp vụ:** Kết quả có đáp ứng nhu cầu thật không? Ví dụ đơn hàng cần thấy đúng giá tại thời điểm xác nhận, trong khi một trang tìm kiếm có thể chấp nhận dữ liệu cập nhật chậm.

## 3. Bảng mã HTTP thường gặp

| Mã | Ý nghĩa chung | Ví dụ trong Elasticsearch | Cách xử lý ban đầu |
|---|---|---|---|
| `200 OK` | Request hoàn tất theo quy tắc endpoint | `GET /_search`; lấy document; cập nhật/xóa thành công; `_bulk` đã xử lý batch | Đọc body để xác định tìm thấy gì và có lỗi từng phần không |
| `201 Created` | Tạo thành công tài nguyên/document | Lập chỉ mục document mới | Đọc `result: "created"`, `_id` và metadata |
| `202 Accepted` | Request được chấp nhận để xử lý | Chỉ áp dụng khi **endpoint cụ thể** quy định cơ chế chấp nhận/xử lý bất đồng bộ | Xem task/status theo hợp đồng endpoint; không mặc nhiên coi công việc đã xong |
| `204 No Content` | Thành công, không có body | Tùy endpoint/hạ tầng HTTP; không phải response mặc định của mọi thao tác Elasticsearch | Không cố parse JSON từ body rỗng |
| `400 Bad Request` | Request sai cú pháp, tham số hoặc dữ liệu | Query DSL sai, mapping không nhận giá trị, parse request lỗi | Sửa request hoặc dữ liệu theo `error.type` và `reason` |
| `401 Unauthorized` | Thiếu hoặc sai thông tin xác thực | Không gửi credential/API key hợp lệ | Kiểm tra cấu hình xác thực; không retry liên tục cùng credential lỗi |
| `403 Forbidden` | Đã xác thực nhưng thiếu quyền hoặc bị chính sách chặn | Không được phép `read`/`write`/`manage` đối với tài nguyên | Kiểm tra role/privilege và phạm vi quyền |
| `404 Not Found` | Không tìm thấy đối tượng hay tài nguyên theo API | `GET /index/_doc/id` không có document; index không tồn tại | Phân biệt “document không có” với lỗi index không tồn tại |
| `409 Conflict` | Xung đột trạng thái hoặc phiên bản | `op_type=create` với ID đã có; `if_seq_no`/`if_primary_term` không khớp | Đọc trạng thái hiện tại, hòa giải cạnh tranh hoặc điều chỉnh logic |
| `413 Content Too Large` | Payload vượt giới hạn | Bulk request lớn hơn giới hạn của proxy/server | Chia nhỏ batch, kiểm tra cấu hình và giới hạn kích thước |
| `429 Too Many Requests` | Hệ thống từ chối/tạm hạn chế xử lý do tải hoặc giới hạn | Bị từ chối ghi/tìm kiếm, bị circuit breaker tùy nguyên nhân | Retry có giới hạn với backoff, giảm song song, quan sát tài nguyên |
| `500 Internal Server Error` | Lỗi phía server | Lỗi nội bộ không xử lý được | Ghi nhận chi tiết an toàn, điều tra; retry tùy tính chất thao tác |
| `502 Bad Gateway`, `504 Gateway Timeout` | Lỗi tầng proxy/gateway | Proxy không nhận response hợp lệ hoặc quá thời gian chờ | Kiểm tra cả proxy và Elasticsearch; kết quả thao tác có thể chưa xác định |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể đáp ứng | Cluster/node/shard hoặc thành phần liên quan chưa sẵn sàng | Retry có giới hạn nếu an toàn; kiểm tra sức khỏe cụm |

**Không phải API nào cũng trả mọi mã trong bảng.** Hành vi phụ thuộc vào endpoint, phiên bản Elasticsearch và hạ tầng đứng trước cluster. Ví dụ `202` và `204` là mã HTTP chuẩn, nhưng không được giả định một thao tác Elasticsearch cụ thể trả những mã này nếu chưa kiểm tra hợp đồng API.

Ngoài mã số, cần lưu ý:

- `401` nói về **authentication**; `403` thường nói về **authorization** hoặc một chính sách truy cập. Nêu đúng nguyên nhân trước khi cấp thêm quyền.
- `429` là tín hiệu áp lực tài nguyên hoặc giới hạn; chỉ tăng timeout thường không giải quyết gốc rễ.
- `500`/`502`/`503`/`504` không cho biết chắc thao tác ghi đã được áp dụng hay chưa; khi thử lại cần **idempotency**.
- `404` có thể là kết quả bình thường của thao tác kiểm tra tồn tại, nhưng cũng có thể là dấu hiệu cấu hình sai tên index/alias.

## 4. Đọc response khi tạo, lấy, cập nhật và xóa document

Giả sử index `products` đã được tạo với mapping phù hợp. Có thể thử các request trong **Kibana Dev Tools → Console**; đây là cú pháp HTTP rút gọn của Console.

### 4.1. Index document mới: `201` và `result: created`

```http
PUT /products/_doc/P001?refresh=wait_for
{
  "name": "Tai nghe Bluetooth",
  "price": 1590000,
  "in_stock": true
}
```

Ví dụ response khi `P001` chưa tồn tại:

```http
HTTP/1.1 201 Created

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 5,
  "_primary_term": 1
}
```

Nếu gửi lại `PUT /products/_doc/P001` và không bật `op_type=create`, Elasticsearch có thể **thay thế document** với response `200 OK` và `result: "updated"`. Lần ghi đầu và lần ghi tiếp theo đều có thể được API coi là thành công, nhưng `result` cho biết sự khác nhau.

- `_id` là ID document.
- `_version` tăng khi tài liệu được thay đổi theo cơ chế versioning.
- `_seq_no` và `_primary_term` có thể dùng để bảo vệ ghi đồng thời bằng `if_seq_no` và `if_primary_term`.
- `_shards.successful` cho biết số shard copy báo thành công trong kết quả thao tác; kiểm tra nó theo tổng và cấu hình replica, thay vì đòi `successful = total` trong mọi tình huống.
- `refresh=wait_for` đợi một refresh thích hợp để nội dung vừa ghi có thể được thấy trong search; nó **không tạo transaction chung** giữa Elasticsearch và PostgreSQL, cũng không bảo đảm các consumer bên ngoài đã cập nhật xong.

### 4.2. GET document hiện có: `200` và `found: true`

```http
GET /products/_doc/P001
```

```http
HTTP/1.1 200 OK

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "_seq_no": 5,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "name": "Tai nghe Bluetooth",
    "price": 1590000,
    "in_stock": true
  }
}
```

`found: true` xác nhận document có tồn tại khi gọi GET. `_source` chứa dữ liệu gốc được lưu và có thể bị giới hạn hoặc không được trả về nếu request/mapping cấu hình khác; vì vậy client không nên suy đoán rằng mọi GET đều có đầy đủ mọi field ban đầu.

### 4.3. GET document không tồn tại: `404` và `found: false`

```http
GET /products/_doc/UNKNOWN
```

```http
HTTP/1.1 404 Not Found

{
  "_index": "products",
  "_id": "UNKNOWN",
  "found": false
}
```

Đây có thể là kết quả **dự kiến trong nghiệp vụ** (không có sản phẩm `UNKNOWN`). Body không cần có object `error`. Nếu toàn bộ index `products` không tồn tại, response thường có `error.type: "index_not_found_exception"`, dù mã cũng là `404`.

**Kết luận thao tác:** Xử lý `404` phải dựa trên **đường dẫn request** và **dạng body**, không dựa duy nhất vào status.

### 4.4. HEAD để kiểm tra tồn tại: chỉ đọc status

```http
HEAD /products/_doc/P001
```

- `200`: document tồn tại.
- `404`: document không tồn tại (hoặc tài nguyên không thể truy cập theo ngữ nghĩa endpoint).
- Không có JSON body để đọc `found` hoặc `error`.

Tương tự, `HEAD /products` kiểm tra tồn tại của index. Vì không có body, hãy đảm bảo trình xử lý Java không gọi JSON parser vô điều kiện cho mọi HTTP response.

### 4.5. DELETE hoặc UPDATE: đọc `result`

```http
DELETE /products/_doc/P001
```

Ví dụ response:

```json
{
  "_index": "products",
  "_id": "P001",
  "_version": 2,
  "result": "deleted",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 6,
  "_primary_term": 1
}
```

Nếu document đã không còn, Delete API có thể trả `404` với `result: "not_found"`. Với Update API, `result` có thể là `updated` hoặc `noop` khi hệ thống xác định không cần thay đổi dữ liệu. Vì vậy mã HTTP và giá trị `result` cần được xem cùng nhau.

## 5. Đọc response của Search API

Với Query DSL, kết quả tìm kiếm có cấu trúc khác với Index/Get API. Ví dụ:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "in_stock": true } }
      ]
    }
  },
  "size": 2,
  "aggs": {
    "by_stock": {
      "terms": { "field": "in_stock" }
    }
  }
}
```

Response minh họa:

```http
HTTP/1.1 200 OK

{
  "took": 8,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 1.82,
    "hits": [
      {
        "_index": "products",
        "_id": "P010",
        "_score": 1.82,
        "_source": {
          "name": "Tai nghe Bluetooth",
          "price": 1590000,
          "in_stock": true
        }
      },
      {
        "_index": "products",
        "_id": "P011",
        "_score": 1.21,
        "_source": {
          "name": "Tai nghe có dây",
          "price": 390000,
          "in_stock": true
        }
      }
    ]
  },
  "aggregations": {
    "by_stock": {
      "doc_count_error_upper_bound": 0,
      "sum_other_doc_count": 0,
      "buckets": [
        { "key": 1, "key_as_string": "true", "doc_count": 2 }
      ]
    }
  }
}
```

Các số và bucket bên trên chỉ nhằm minh họa cấu trúc. Đặc biệt, giá trị `key` và `key_as_string` của aggregation phụ thuộc loại field/kiểu trả về; khi viết client, hãy đọc theo schema thực tế thay vì cứng hóa giả định hiển thị của ví dụ.

### 5.1. Các field quan trọng

| Field | Ý nghĩa | Sai lầm dễ gặp |
|---|---|---|
| `took` | Thời gian Elasticsearch xử lý request, thường tính bằng ms | Xem đây là độ trễ đầu cuối kể cả mạng, proxy và ứng dụng |
| `timed_out` | Truy vấn bị timeout một phần hay toàn bộ ở tầng xử lý search | Chỉ kiểm tra HTTP `200` và bỏ qua cờ này |
| `_shards.total` | Số shard liên quan request | Hiểu thành số document hoặc số node |
| `_shards.successful` / `failed` / `skipped` | Tình trạng thực thi trên shard | Coi kết quả là đầy đủ khi vẫn có shard thất bại |
| `hits.total.value` | Số hit theo mức thống kê được cấu hình | Mặc định coi luôn là tổng chính xác |
| `hits.total.relation` | `eq` là bằng đúng; `gte` là ít nhất bằng | Bỏ qua `relation` khi hiển thị phân trang hoặc tổng số kết quả |
| `hits.hits[]` | Danh sách các document được trả về theo truy vấn/size | Lẫn số lượng trả về với tổng số hit |
| `_score` | Điểm phù hợp của hit trong ngữ cảnh truy vấn | Xem là xác suất đúng hoặc dùng để so sánh tuyệt đối giữa truy vấn khác nhau |
| `_source` | Nội dung document (nếu được trả về) | Giả định tất cả field luôn có mặt |
| `aggregations` | Kết quả tính toán theo aggregation đã yêu cầu | Lầm tưởng chỉ tổng hợp trên số hit được `size` trả về |

**Lưu ý `hits.total`:** Elasticsearch có thể chỉ đếm chính xác đến một ngưỡng tối ưu. Ví dụ `"total": {"value": 10000, "relation": "gte"}` nghĩa là **ít nhất 10.000 hit**, không phải chắc chắn đúng 10.000. Nếu sản phẩm bắt buộc hiển thị tổng chính xác, đánh giá dùng `track_total_hits: true` cùng chi phí hiệu năng.

Khi chỉ muốn lấy kết quả aggregation, có thể dùng `size: 0`; khi đó `hits.hits` rỗng dù tổng số document khớp query vẫn có thể lớn. Nếu sử dụng sorting theo field và tắt theo dõi score, `_score` hoặc `max_score` có thể là `null`, không phải lỗi.

### 5.2. HTTP `200` nhưng kết quả tìm kiếm có vấn đề

Một request search có thể trả HTTP `200` dù một số shard thất bại, nếu cấu hình cho phép **partial search results**:

```json
{
  "took": 150,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 0,
        "index": "products",
        "node": "node-example",
        "reason": {
          "type": "query_shard_exception",
          "reason": "failed to create query"
        }
      }
    ]
  },
  "hits": {
    "total": { "value": 5, "relation": "eq" },
    "max_score": 1.3,
    "hits": []
  }
}
```

Đây là ví dụ rút gọn và không dùng để suy đoán rằng `hits.total` vẫn đáng tin tuyệt đối sau lỗi shard. Nếu `_shards.failed > 0` hoặc `timed_out: true`, dữ liệu hiển thị có thể **không đầy đủ**. Với những hệ thống đòi hỏi kết quả đầy đủ, cần cân nhắc `allow_partial_search_results=false` và xử lý lỗi tương ứng; tham số này không biến kết quả search thành một transaction.

**Quy tắc xử lý phù hợp:** client đọc cả `HTTP status`, `timed_out`, `_shards.failed` và chính sách chấp nhận kết quả không đầy đủ. Search trả 0 hit kèm `timed_out:false` và `failed:0` là một kết quả tìm kiếm hợp lệ, không phải lỗi `404`.

### 5.3. Trạng thái màu của cluster không phải mã HTTP

`GET /_cluster/health` có thể trả HTTP `200 OK` cùng body chứa `"status": "green"`, `"yellow"` hoặc `"red"`. Đây là **tình trạng phân bổ shard/cluster**, không phải HTTP status:

- `green`: primary và replica shards đã được gán theo kỳ vọng.
- `yellow`: primary shards được gán nhưng có replica shards chưa được gán.
- `red`: có primary shard chưa được gán.

Không nên coi `200 OK` là bằng chứng cluster `green`, cũng không coi chuỗi `red` là HTTP `500`. Theo dõi thêm những chỉ số liên quan và tác động thực tế đến dịch vụ.

## 6. Bulk API: thành công ở cấp request, lỗi ở từng item

`_bulk` là ví dụ quan trọng nhất về giới hạn của việc chỉ kiểm tra HTTP status. Một request bulk hợp lệ có thể xử lý được một số document nhưng thất bại ở các document khác, đồng thời trả **HTTP 200**.

Request Bulk dùng **NDJSON**: mỗi dòng action được theo sau bởi dòng source khi action yêu cầu; payload cần có newline cuối cùng. Trong Dev Tools:

```http
POST /_bulk
{ "index": { "_index": "products", "_id": "P020" } }
{ "name": "Tai nghe thể thao", "price": 990000 }
{ "index": { "_index": "products", "_id": "P021" } }
{ "name": "Loa di động", "price": "khong-phai-so" }
```

**Điều kiện ví dụ:** mapping hiện tại của `price` là `long`. Document `P021` vì vậy có giá trị giá không hợp lệ.

Response rút gọn:

```http
HTTP/1.1 200 OK

{
  "took": 19,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "P020",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "P021",
        "status": 400,
        "error": {
          "type": "document_parsing_exception",
          "reason": "failed to parse field [price] of type [long]"
        }
      }
    }
  ]
}
```

Ba điều cần đọc:

1. **HTTP status:** `200` cho biết Bulk API đã nhận/xử lý request ở cấp batch; chưa chứng minh mọi item đều thành công.
2. **`errors`:** `true` nghĩa là có ít nhất một item lỗi; `false` nghĩa là không có item error theo response của batch.
3. **`items[]`:** Mỗi phần tử tương ứng với một action theo thứ tự request và có một object theo tên action (`index`, `create`, `update`, `delete`), chứa `status` và `error` nếu thất bại.

Khi `errors: true`, phải **ghi nhận và xử lý đúng những item lỗi**; không lặp lại toàn bộ batch một cách mù quáng. Chỉ retry các item có lý do tạm thời và thao tác an toàn khi lặp; lỗi mapping/parse `400` cần sửa dữ liệu hoặc mapping. Với batch bị từ chối hoàn toàn ở cấp HTTP, phải phân biệt tình huống request không thực thi và tình huống kết quả không xác định để chọn chiến lược idempotent.

Ví dụ retry có giới hạn khi một item `429`:

```text
for each item in bulk response:
    if status in 200..299:
        mark_success(item)
    else if status in {429, 503} and retry_budget_available:
        enqueue_retry_with_backoff_and_jitter(item)
    else:
        record_failed_item_for_investigation(item)
```

Pseudocode trên chỉ minh họa nguyên tắc. Thực tế cần theo dõi ID, action, nội dung tối thiểu cần retry, giới hạn số lần, timeout, dead-letter queue và chống xử lý trùng. `409` có thể là xung đột dự kiến của `create`; quyết định xử lý theo nghiệp vụ, không tự động coi là lỗi hệ thống.

## 7. Cấu trúc lỗi Elasticsearch

Khi request thất bại ở cấp API, body JSON **thường** có object `error` cùng mã `status`. Ví dụ truy vấn đến index không tồn tại:

```http
GET /products_missing/_search
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "root_cause": [
      {
        "type": "index_not_found_exception",
        "reason": "no such index [products_missing]",
        "resource.type": "index_or_alias",
        "resource.id": "products_missing",
        "index_uuid": "_na_",
        "index": "products_missing"
      }
    ],
    "type": "index_not_found_exception",
    "reason": "no such index [products_missing]",
    "resource.type": "index_or_alias",
    "resource.id": "products_missing",
    "index_uuid": "_na_",
    "index": "products_missing"
  },
  "status": 404
}
```

| Trường | Ý nghĩa | Cách dùng |
|---|---|---|
| `status` | Mã HTTP ứng với lỗi ở cấp API | Đối chiếu với status line; không nhầm với status của từng Bulk item |
| `error.type` | Loại lỗi có tính phân loại, ví dụ `index_not_found_exception` | Phân loại lỗi để log và thiết kế luồng xử lý |
| `error.reason` | Diễn giải ngắn về nguyên nhân | Chẩn đoán; không coi là định dạng văn bản ổn định để parse |
| `error.root_cause[]` | Các nguyên nhân gốc được Elasticsearch báo cáo | Tìm nguyên nhân cụ thể thay vì chỉ nhìn lỗi bao ngoài |
| `error.caused_by` | Chuỗi ngoại lệ nguyên nhân sâu hơn, nếu có | Phân tích lỗi parser, mapping, conversion hoặc shard |
| `error.failed_shards[]` | Thông tin những shard thất bại, nếu có | Tìm index, shard, node và lý do trong lỗi tìm kiếm |
| Các trường phụ | Ví dụ `index`, `resource.id`, `stack_trace` khi được bật | Chỉ dùng khi có; không cố định schema cho mọi loại lỗi |

**Không phải mọi lỗi có đúng cấu trúc này.** Thực tế có endpoint trả `found:false` hoặc `result:not_found` mà không có `error`, API Bulk lồng lỗi trong `items[]`, lỗi từ proxy có thể là HTML/text, và `HEAD` không có body. Client phải kiểm tra kiểu dữ liệu và việc tồn tại của trường trước khi truy cập.

### 7.1. Phân biệt `root_cause` với `caused_by`

- `root_cause` thường là **mảng**, có thể chứa một hoặc nhiều lỗi chính được Elasticsearch tổng hợp.
- `caused_by` thường là **object lồng** trong một lỗi khi có nguyên nhân kỹ thuật sâu hơn.
- `reason` là thông báo cho việc điều tra; nội dung thay đổi theo phiên bản, dữ liệu đầu vào và tình huống.

Ví dụ lỗi mapping khi gửi `price` sai kiểu có thể được biểu diễn bằng một lỗi `document_parsing_exception` với `caused_by` là lỗi chuyển đổi số. Khi thấy `error.type` chung chung, đọc `caused_by.type` và `caused_by.reason` để biết field nào bị lỗi.

### 7.2. Một số loại lỗi cần nhận diện

| `error.type` / dạng lỗi | Mã thường gặp | Cách suy luận |
|---|---|---|
| `index_not_found_exception` | `404` | Sai tên index/alias, chưa tạo hoặc đã xóa |
| `resource_not_found_exception` | `404` | Task/tài nguyên tương ứng không tìm thấy, tùy API |
| `parsing_exception`, `x_content_parse_exception` | `400` | JSON, Query DSL hoặc tham số không hợp lệ |
| `document_parsing_exception`, `mapper_parsing_exception` | `400` | Dữ liệu document không phù hợp mapping |
| `illegal_argument_exception` | `400` hoặc mã do ngữ cảnh API quy định | Tham số, phép toán hay cấu hình không hợp lệ |
| `security_exception` | `401` hoặc `403` tùy nguyên nhân | Xác thực, quyền hoặc chính sách bảo mật |
| `version_conflict_engine_exception` | `409` | Cập nhật cạnh tranh, version/seq_no/primary_term không khớp |
| `es_rejected_execution_exception` | `429` trong nhiều tình huống | Queue/khả năng xử lý của node đang quá tải |
| `circuit_breaking_exception` | Thường `429` | Request vượt giới hạn bảo vệ bộ nhớ; xem cụ thể response |
| `unavailable_shards_exception` | Tùy endpoint và tình trạng cụm | Shard cần thiết chưa khả dụng; có thể cần kiểm tra cluster |

Các cặp lỗi/mã trong bảng chỉ là **mẫu thường gặp**. Không xây dựng phân loại cứng dựa vào một `error.type` đơn lẻ hoặc kỳ vọng tất cả phiên bản Elasticsearch trả nguyên vẹn chuỗi lỗi. Khi phân tích sự cố, kết hợp **HTTP code + API path + error.type + reason + cluster state**.

### 7.3. Ví dụ `400` do Query DSL sai

```http
POST /products/_search
{
  "query": {
    "matchh": {
      "name": "tai nghe"
    }
  }
}
```

Một response lỗi điển hình:

```json
{
  "error": {
    "root_cause": [
      {
        "type": "parsing_exception",
        "reason": "unknown query [matchh]"
      }
    ],
    "type": "parsing_exception",
    "reason": "unknown query [matchh]"
  },
  "status": 400
}
```

Cần sửa từ `matchh` thành `match` và kiểm tra cấu trúc Query DSL. Retry nhiều lần với cùng payload sai không giúp khắc phục lỗi.

### 7.4. Ví dụ `409` do xung đột ghi

```http
PUT /products/_doc/P001?op_type=create
{
  "name": "Tai nghe mới"
}
```

Nếu `P001` đã tồn tại, Create operation theo ID có thể trả:

```json
{
  "error": {
    "root_cause": [
      {
        "type": "version_conflict_engine_exception",
        "reason": "[P001]: version conflict, document already exists"
      }
    ],
    "type": "version_conflict_engine_exception",
    "reason": "[P001]: version conflict, document already exists"
  },
  "status": 409
}
```

Đây có thể là xung đột **dự kiến** khi yêu cầu tạo mới duy nhất. Tùy nghiệp vụ, ứng dụng có thể hiển thị “sản phẩm đã tồn tại” hoặc đọc trạng thái mới nhất rồi quyết định cập nhật, thay vì tự động ghi đè để tránh lỗi.

## 8. Phân biệt lỗi giao thức, lỗi API và lỗi nghiệp vụ

Cùng một luồng có thể có nhiều điểm thất bại:

```mermaid
flowchart TD
    A[Gửi request Elasticsearch] --> B{Có HTTP response?}
    B -->|Không| N[Lỗi mạng / TLS / timeout client]
    B -->|Có| C{HTTP status}
    C -->|4xx hoặc 5xx| D[Đọc error hoặc body theo endpoint]
    D --> E{Có thể retry an toàn?}
    E -->|Có| F[Backoff có giới hạn, theo dõi idempotency]
    E -->|Không| G[Sửa request, quyền hoặc logic nghiệp vụ]
    C -->|2xx| H[Đọc schema API]
    H --> I{Bulk errors / shard failed / timed_out?}
    I -->|Có| J[Xử lý lỗi từng phần hoặc chấp nhận có điều kiện]
    I -->|Không| K[Kiểm tra kết quả nghiệp vụ]
```

**Lỗi mạng không đồng nghĩa với việc server không thực hiện ghi.** Ví dụ, Elasticsearch có thể đã nhận và ghi document nhưng client hết thời gian chờ trước khi đọc được response. Retry với ID ngẫu nhiên mới có thể gây trùng dữ liệu. Vì vậy dùng ID ổn định, quy tắc update/create phù hợp và cơ chế khử trùng lặp khi thiết kế ingestion pipeline.

Bảng quyết định thực dụng:

| Tình huống | Hành động ưu tiên | Có nên tự động retry? |
|---|---|---|
| `400` sai Query DSL hoặc mapping | Sửa query/payload/mapping; có thể cần reindex | Không, khi input chưa thay đổi |
| `401` credential không hợp lệ | Kiểm tra API key, token hoặc cấu hình xác thực | Không, khi cùng credential vẫn sai |
| `403` thiếu quyền | Kiểm tra role/privileges và index alias | Không, trừ khi quyền đã được điều chỉnh |
| `404` document không tồn tại | Trả kết quả “không tìm thấy” nếu đúng nghiệp vụ | Không cần, trừ trường hợp kỳ vọng độ trễ đồng bộ |
| `404` index không tồn tại | Kiểm tra cấu hình triển khai và alias | Không tự tạo index trong code nếu chưa có chủ trương |
| `409` version conflict | Đọc phiên bản hiện tại, hòa giải thay đổi | Chỉ retry theo chính sách cạnh tranh rõ ràng |
| `429` hoặc `503` tạm thời | Giảm tải, exponential backoff có jitter, giám sát | Có thể, có giới hạn và an toàn về idempotency |
| `502`/`504`/client timeout ở request ghi | Kiểm tra trạng thái theo ID hoặc replay idempotent | Có điều kiện; outcome có thể không xác định |
| Bulk HTTP `200`, `errors:true` | Phân loại từng item, retry lỗi tạm thời, lưu lỗi vĩnh viễn | Chỉ các item thích hợp |
| Search HTTP `200`, `failed>0` hoặc `timed_out:true` | Cảnh báo/không chấp nhận kết quả thiếu theo SLA | Tùy chính sách đầy đủ kết quả và ngân sách retry |

## 9. Thực hành đọc lỗi an toàn trong Java

Một ứng dụng Java/Spring Boot có thể dùng **Elasticsearch Java API Client** hoặc **Spring Data Elasticsearch** để nhận model/exception chuyên biệt. Tuy nhiên, hiểu cấu trúc REST gốc giúp debug khi client ném exception hoặc trả kết quả bất ngờ.

Đoạn mã dưới đây minh họa sử dụng **Java 17 `HttpClient`** và **Jackson `ObjectMapper`** để đọc response của **Search API**. Đây là cách minh họa lớp HTTP; khi làm ứng dụng Spring Boot đầy đủ, có thể tận dụng client Elasticsearch chính thức và khả năng mapping exception của thư viện.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class SearchResponseExample {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ELASTICSEARCH_SEARCH_URL");
        String apiKey = System.getenv("ELASTICSEARCH_API_KEY");

        if (endpoint == null || apiKey == null) {
            throw new IllegalStateException("Missing Elasticsearch configuration");
        }

        // Dùng HTTPS và API key được quản lý an toàn trong môi trường thực.
        String payload = """
            {
              "query": {
                "match": {
                  "name": "tai nghe"
                }
              },
              "size": 10
            }
            """;

        HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(payload))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int httpStatus = response.statusCode();
        String responseText = response.body();
        ObjectMapper mapper = new ObjectMapper();

        JsonNode json = responseText == null || responseText.isBlank()
            ? mapper.createObjectNode()
            : mapper.readTree(responseText);

        if (httpStatus >= 400) {
            JsonNode error = json.path("error");
            String type = error.path("type").asText("unknown");
            String reason = error.path("reason").asText("no reason provided");

            // Trong thực tế: phân loại retry vs lỗi vĩnh viễn ở một nơi riêng.
            throw new IllegalStateException(
                "Elasticsearch HTTP " + httpStatus
                    + ", type=" + type
                    + ", reason=" + reason
            );
        }

        if (httpStatus < 200 || httpStatus >= 300) {
            throw new IllegalStateException("Unexpected HTTP status: " + httpStatus);
        }

        boolean timedOut = json.path("timed_out").asBoolean(false);
        int failedShards = json.path("_shards").path("failed").asInt(0);

        if (timedOut || failedShards > 0) {
            throw new IllegalStateException("Search result may be incomplete");
        }

        JsonNode hits = json.path("hits").path("hits");
        for (JsonNode hit : hits) {
            System.out.println(
                hit.path("_id").asText()
                    + " -> "
                    + hit.path("_source").path("name").asText()
            );
        }
    }
}
```

Ví dụ cấu hình `ELASTICSEARCH_SEARCH_URL` trỏ đến `https://your-es-host:9200/products/_search` (đây là giá trị placeholder, không phải endpoint có sẵn). Ứng dụng thực tế cần cấu hình SSL/TLS và trust store đúng hệ thống; không tắt kiểm tra chứng chỉ để “sửa nhanh” kết nối.

**Giới hạn của ví dụ:**

- Chỉ xử lý **Search API**, chưa kiểm tra `errors`/`items` của Bulk hoặc `found` của Get API.
- Nếu server/proxy trả HTML hoặc response không hợp lệ, `readTree` sẽ ném lỗi parse; ứng dụng sản xuất cần phân loại riêng **lỗi parse/transport** trước khi thao tác với JSON.
- Ghi trực tiếp `reason` vào thông báo ngoại lệ có thể làm lộ dữ liệu truy vấn trong log. Ứng dụng thực tế cần kiểm soát thông tin log, che credential, PII và giới hạn độ dài message.
- Cần bổ sung connect/request timeout, retry/backoff với jitter, circuit breaker phù hợp và metrics; không retry bừa mọi lỗi.
- Khi dùng Java API Client chính thức, ưu tiên đọc **HTTP status và typed error/exception** theo phiên bản thư viện đã chọn; không phụ thuộc cứng vào chuỗi message để phân loại.

## 10. Log, giám sát và xử lý sự cố

Khi tích hợp Elasticsearch, một bản ghi log hữu ích nên chứa:

- **Ngữ cảnh request:** HTTP method, endpoint loại nào (`_search`, `_bulk`, `_doc`), tên index/alias cho phép ghi log, request ID/correlation ID, thời lượng đầu cuối.
- **HTTP outcome:** status code, lỗi transport hay không, timeout ở tầng nào.
- **API outcome:** `error.type`, mã lỗi item Bulk, `errors`, `timed_out`, số shard thất bại, kết quả `created`/`updated`/`deleted`/`noop` khi có.
- **Vận hành:** số lần retry, queue backlog, độ trễ index, số lỗi mapping, tỷ lệ response `429`/`5xx`, ảnh hưởng đến yêu cầu người dùng.

Không log nguyên văn API key, Authorization header, mật khẩu hoặc toàn bộ `_source` chứa dữ liệu nhạy cảm. `error.reason` và stack trace có thể chứa tên field, giá trị đầu vào hoặc chi tiết nội bộ: lưu ở mức truy cập và thời gian cần thiết.

Các dấu hiệu cần phân biệt khi điều tra:

1. **HTTP 200 nhưng search không thấy document mới:** Kiểm tra `refresh` và độ trễ đồng bộ từ hệ dữ liệu gốc. GET theo ID và Search có thể cho hành vi nhìn thấy khác nhau.
2. **HTTP 200 nhưng Bulk bị mất một số document:** Kiểm tra `errors:true`, từng `items[].status`, queue lỗi và quy trình retry.
3. **HTTP 404:** Xác định rõ request đến index/alias nào và lỗi là `found:false` hay `index_not_found_exception`.
4. **HTTP 429 tăng đột ngột:** Kiểm tra tốc độ gửi Bulk, số lượng request đồng thời, pressure bộ nhớ, indexing/search thread pools và tài nguyên cluster.
5. **Search trả ít kết quả bất thường:** Kiểm tra `timed_out`, `_shards.failed`, analyzer/mapping, Query DSL và tham số tổng hit. Không mặc định mọi trường hợp thiếu kết quả đều do relevance scoring.
6. **HTTP 200 từ health API nhưng `status:red`:** Điều tra shard allocation và availability; tách rõ health của cluster với mức thành công của HTTP request.

Khi test REST API, đừng để `filter_path` hoặc công cụ tự động rút gọn response che mất `status`, `errors`, `items`, `_shards` và `timed_out` cần thiết để đánh giá kết quả.

## 11. Bài tập thực hành

### Bài 1 — Phân loại response

Giải thích từng tình huống sau và đề xuất hành động:

| Tình huống | Dữ liệu quan sát được |
|---|---|
| A | `GET /products/_doc/P009` → HTTP `404`, `found:false` |
| B | `GET /products_missing/_search` → HTTP `404`, `error.type:index_not_found_exception` |
| C | `POST /products/_search` → HTTP `200`, `timed_out:false`, `_shards.failed:0`, `hits.total.value:0` |
| D | `POST /_bulk` → HTTP `200`, `errors:true`, một item `429` |
| E | `PUT /products/_doc/P001?op_type=create` → HTTP `409` |
| F | `GET /_cluster/health` → HTTP `200`, body `status:"yellow"` |

*Gợi ý kiểm tra:* A/C có thể là kết quả hợp lệ theo nghiệp vụ; B cần kiểm tra index/alias; D xử lý theo từng item; E là conflict; F phản ánh replica allocation, không phải lỗi HTTP.

### Bài 2 — Đọc JSON search

Cho một response có `hits.total.value=10000`, `hits.total.relation="gte"`, `hits.hits.length=10` và `took=12`. Trả lời:

1. Có chắc hệ thống chỉ có 10.000 tài liệu khớp không?
2. Vì sao `hits.hits` chỉ chứa 10 phần tử?
3. `took=12` có nghĩa request từ trình duyệt mất đúng 12 ms không?
4. Tham số nào có thể yêu cầu Elasticsearch đếm tổng hit chính xác và đổi lấy chi phí gì?

### Bài 3 — Tìm lỗi request

Tạo index `products` với `price` kiểu `long`. Gửi thử một document có `price: "khong-phai-so"`. Xác định HTTP status, `error.type`, `reason` và `caused_by` (nếu có). Sửa payload rồi thử lại với ID cố định.

### Bài 4 — Bulk có lỗi một phần

Tạo ba action Bulk: một document hợp lệ, một document sai mapping, một document hợp lệ khác. Xác nhận vì sao batch có thể trả HTTP `200` trong khi `errors:true`. Viết bảng liệt kê `_id`, `status`, `error.type` và quyết định retry hoặc sửa dữ liệu cho từng item.

### Bài 5 — Xử lý lỗi trong Java/Spring Boot

Thiết kế bộ phân loại lỗi theo ba nhóm: **request không hợp lệ**, **xung đột/không tìm thấy theo nghiệp vụ** và **lỗi tạm thời có thể thử lại**. Mô tả cách xử lý riêng cho `429`, `503`, `409`, `404`, Bulk `errors:true` và network timeout. Giải thích cách sử dụng ID ổn định để hạn chế ghi trùng sau retry.

### Bài 6 — Đánh giá độ tin cậy của search

Cho request search trả HTTP `200`, `timed_out:true`, `_shards.failed=1`. Thiết kế hai cách xử lý: một cho giao diện khám phá sản phẩm cho phép kết quả thiếu có cảnh báo, và một cho báo cáo tuân thủ yêu cầu dữ liệu đầy đủ. Nêu vì sao chính sách cần được quyết định ở tầng nghiệp vụ.

## 12. Ghi nhớ khi xây dựng client Elasticsearch

Một trình xử lý REST an toàn phải **đọc đúng endpoint**. Với Get API, xem `found`; với Write API, xem `result` và metadata; với Search API, xem `timed_out`, `_shards`, `hits` và `aggregations`; với Bulk API, xem `errors` và từng `items[]`; với lỗi ở cấp API, xem `status`, `error.type`, `root_cause` và `caused_by` khi có.

Dùng HTTP status để phân loại bước đầu, nhưng luôn kết hợp các field đặc thù trước khi xác nhận thành công. Đó là nền tảng để kết nối Java/Spring Data Elasticsearch đúng đắn, chẩn đoán lỗi Query DSL/mapping, vận hành shard ổn định và thiết kế chiến lược retry có thể kiểm soát trong hệ thống thực tế.
