# Multi Search, hủy yêu cầu và xử lý kết quả một phần

Một màn hình tìm kiếm có thể cần nhiều kết quả độc lập: danh sách sản phẩm, bộ lọc danh mục, số liệu tổng hợp, tồn kho hoặc gợi ý. Gửi từng truy vấn bằng một HTTP request làm tăng số lần trao đổi giữa ứng dụng và Elasticsearch. **Multi Search API (`_msearch`)** gom nhiều truy vấn vào một request theo định dạng NDJSON, nhưng vẫn trả kết quả riêng cho từng truy vấn con.

Khi truy vấn chạy lâu hoặc người dùng đổi màn hình, ứng dụng có thể cần hủy request đang chờ. Khi một shard lỗi hoặc hết thời gian, Elasticsearch cũng có thể trả về kết quả chưa đầy đủ. Bài học tập trung vào ba việc: gom truy vấn, dừng công việc không còn cần thiết và nhận diện rõ kết quả đầy đủ, một phần hay thất bại.

Bài học thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Query DSL, mapping, index/shard, relevance scoring, tối ưu truy vấn và tích hợp Java/Spring Boot.

Sau bài học, bạn có thể:
1. Thiết kế request `_msearch` với các cặp header/body NDJSON và đọc kết quả theo đúng thứ tự.
2. Phân biệt Multi Search với một truy vấn tìm trên nhiều index và với Async Search.
3. Kiểm soát số truy vấn đồng thời và số shard request trong một batch.
4. Nhận biết lỗi toàn request, lỗi một truy vấn con và kết quả một phần do shard/timeout.
5. Dùng `allow_partial_search_results`, `timeout`, `timed_out` và `_shards` đúng mục đích.
6. Hủy truy vấn bằng cách đóng HTTP connection hoặc Task Management API.
7. Theo dõi request bằng `X-Opaque-Id`, xử lý cancellation và retry có kiểm soát.
8. Tích hợp NDJSON, kết quả từng phần và hủy request vào ứng dụng Java/Spring.

> **Phạm vi:** Các ví dụ REST API dùng cú pháp Elasticsearch 8.19/9.x. Một số giới hạn và hành vi phụ thuộc phiên bản, cấu hình cluster, HTTP client và quyền bảo mật. Đối chiếu tài liệu đúng phiên bản đang vận hành.

## 1. Multi Search giải quyết vấn đề gì?

Giả sử trang danh mục cần hiển thị đồng thời danh sách sản phẩm, top danh mục, sản phẩm còn hàng và gợi ý. Nếu gửi 4 request search riêng, ứng dụng phải quản lý 4 lần gọi HTTP. Với `_msearch`, ứng dụng gửi các truy vấn đó trong một request:

```text
Ứng dụng
   |
   | POST /_msearch (một HTTP request)
   v
Elasticsearch coordinating node
   |
   +---- Search #1: danh sách sản phẩm
   +---- Search #2: aggregation danh mục
   +---- Search #3: sản phẩm còn hàng
   +---- Search #4: gợi ý
           |
           v
       responses[0..3]
       (giữ thứ tự request)
```

Mỗi phần tử trong `responses` tương ứng với một search request con. Chúng có thể tìm index khác nhau, dùng query khác nhau và có trạng thái thành công/lỗi riêng.

**Multi Search giảm overhead HTTP và cho phép Elasticsearch điều phối nhiều search trong một lần gọi.** Nó không biến các truy vấn thành một query duy nhất, không chia sẻ relevance score giữa các truy vấn và không bảo đảm mọi truy vấn con đều thành công cùng lúc.

### 1.1. Phân biệt ba cách tìm kiếm

| Cách gọi | Mục tiêu | Cấu trúc kết quả |
|---|---|---|
| Một `_search` trên nhiều index | Cùng một query chạy trên nhiều index | Một tập hits chung |
| `_msearch` | Nhiều query độc lập trong một HTTP request | Một response cho mỗi query con |
| `_async_search` | Theo dõi một search dài, lấy kết quả từng phần và truy vấn lại sau đó | Một async search context có ID |

Nếu cần tìm cùng cụm từ trên `products-*` và `products-archive-*` rồi xếp hạng chung, một `_search` trên nhiều index thường phù hợp. Nếu cần danh sách sản phẩm, aggregation tồn kho và thống kê đơn hàng độc lập, `_msearch` phù hợp hơn. Nếu một truy vấn analytics mất nhiều thời gian và cần lấy partial result rồi poll để nhận kết quả mới, xem Async Search.

## 2. Cấu trúc NDJSON của `_msearch`

Endpoint:

```http
POST /_msearch
```

Hoặc chỉ định index mặc định:

```http
POST /catalog_lab/_msearch
```

Request body dùng **Newline Delimited JSON (NDJSON)**. Mỗi search được mô tả bằng hai dòng:

1. **Header:** metadata giới hạn hoặc thay đổi search request tiếp theo. Header có thể là `{}`.
2. **Body:** nội dung search request, ví dụ `query`, `size`, `sort`, `aggs`.

Cấu trúc:

```text
header dòng 1
body dòng 1
header dòng 2
body dòng 2
header dòng 3
body dòng 3
```

Các quy tắc cần nhớ:

- Header và body của mỗi search là hai JSON object riêng biệt.
- Mỗi object nằm trên **một dòng NDJSON**. Không pretty-print JSON thành nhiều dòng trong body.
- Dòng cuối cùng phải kết thúc bằng newline. Có thể dùng LF hoặc CRLF.
- `Content-Type` phải là `application/x-ndjson`.
- Header `{}` có nghĩa dùng metadata mặc định từ URL/request.
- Số cặp header/body quyết định số phần tử trong `responses`.

### 2.1. Header và body có vai trò khác nhau

Header thường chứa:

| Trường | Vai trò |
|---|---|
| `index` | Index, data stream hoặc alias cho search kế tiếp |
| `routing` | Routing value để giới hạn shard |
| `preference` | Điều khiển preference khi chọn shard |
| `search_type` | Ví dụ `query_then_fetch` hoặc `dfs_query_then_fetch` |
| `request_cache` | Bật/tắt request cache cho search |
| `ignore_unavailable` | Bỏ qua index đóng/không khả dụng khi được phép |
| `allow_no_indices` | Cho phép index pattern không resolve ra index |
| `allow_partial_search_results` | Cho phép hoặc từ chối kết quả một phần cho search đó |
| `max_concurrent_shard_requests` | Giới hạn shard requests đồng thời trên mỗi node cho search |

Body dùng các thuộc tính Search API như `query`, `post_filter`, `aggs`, `sort`, `from`, `size`, `search_after`, `track_total_hits`, `timeout`, `terminate_after`, `_source`, `fields`, `highlight`, `pit` và `knn`.

Đặt metadata ở header giúp mỗi search có thể dùng index/routing khác nhau mà không phải tách thành nhiều HTTP request.

## 3. Lab: tạo dữ liệu và chạy nhiều truy vấn

Thực hành trên index lab riêng trong Kibana Dev Tools. Tạo index:

```http
PUT /catalog_lab
{
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "price": {"type": "double"},
      "in_stock": {"type": "boolean"},
      "rating": {"type": "float"}
    }
  }
}
```

Thêm dữ liệu mẫu:

```http
POST /catalog_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"product_id":"p1","title":"Máy ảnh mirrorless","category":"camera","price":1250,"in_stock":true,"rating":4.8}
{"index":{"_id":"p2"}}
{"product_id":"p2","title":"Máy ảnh du lịch","category":"camera","price":420,"in_stock":false,"rating":4.2}
{"index":{"_id":"p3"}}
{"product_id":"p3","title":"Ống kính chân dung","category":"lens","price":680,"in_stock":true,"rating":4.9}
{"index":{"_id":"p4"}}
{"product_id":"p4","title":"Chân máy ảnh","category":"accessory","price":95,"in_stock":true,"rating":4.1}
```

Tạo thêm index đơn hàng:

```http
PUT /orders_lab
{
  "mappings": {
    "properties": {
      "order_id": {"type": "keyword"},
      "status": {"type": "keyword"},
      "total": {"type": "double"},
      "created_at": {"type": "date"}
    }
  }
}

POST /orders_lab/_bulk?refresh=true
{"index":{"_id":"o1"}}
{"order_id":"o1","status":"pending","total":1500,"created_at":"2026-11-28T10:00:00Z"}
{"index":{"_id":"o2"}}
{"order_id":"o2","status":"paid","total":420,"created_at":"2026-11-28T11:00:00Z"}
```

### 3.1. Chạy ba search trong một request

```http
POST /_msearch
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"size":5,"sort":[{"rating":"desc"}]}
{"index":"catalog_lab"}
{"size":0,"aggs":{"categories":{"terms":{"field":"category"}}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}},"sort":[{"created_at":"desc"}]}
```

Ba cặp header/body lần lượt tìm sản phẩm, đếm sản phẩm theo category và tìm đơn hàng pending. Response có ba phần tử trong `responses` theo đúng thứ tự đã gửi.

### 3.2. Gửi bằng curl

Dùng `--data-binary` để giữ nguyên newline của NDJSON:

```bash
curl -X POST "http://localhost:9200/_msearch" -H "Content-Type: application/x-ndjson" --data-binary @requests.ndjson
```

File `requests.ndjson` cần có mỗi header/body trên một dòng và newline cuối cùng:

```text
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"size":5}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

### 3.3. Lỗi định dạng thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `Content-Type` không hợp lệ | Gửi `application/json` hoặc `text/plain` | Dùng `application/x-ndjson` |
| Parser báo lỗi JSON | Body bị pretty-print thành nhiều dòng | Mỗi header/body là một JSON object trên một dòng |
| Số response không đúng | Thiếu header hoặc body trong một cặp | Kiểm tra từng cặp và newline |
| Request cuối không được parse như mong muốn | Thiếu newline cuối cùng | Thêm newline sau body cuối |
| Search dùng sai index | Header trống hoặc index mặc định khác dự kiến | Ghi rõ `index` trong header hoặc path |
| Một search báo index missing | Index trong header không tồn tại/đã đóng | Kiểm tra index expression hoặc đặt `ignore_unavailable` có chủ đích |

## 4. Đọc response và giữ đúng thứ tự

Response tổng quát:

```json
{
  "took": 18,
  "responses": [
    {
      "took": 7,
      "timed_out": false,
      "_shards": {
        "total": 1,
        "successful": 1,
        "skipped": 0,
        "failed": 0
      },
      "hits": {
        "total": {"value": 2, "relation": "eq"},
        "max_score": 1.4,
        "hits": []
      }
    },
    {
      "took": 3,
      "timed_out": false,
      "_shards": {
        "total": 1,
        "successful": 1,
        "skipped": 0,
        "failed": 0
      },
      "hits": {"total": {"value": 0, "relation": "eq"}, "hits": []},
      "aggregations": {}
    }
  ]
}
```

Đây là response rút gọn minh họa cấu trúc; giá trị `took`, score, số hit và aggregation phụ thuộc dữ liệu.

Các điểm quan trọng:

- `took` ở cấp ngoài là thời gian xử lý toàn bộ Multi Search request tại Elasticsearch.
- Mỗi phần tử response có `took` riêng và cấu trúc Search API tương ứng.
- `responses` giữ nguyên thứ tự request, không sắp xếp theo thời gian hoàn thành.
- Ứng dụng nên giữ metadata ánh xạ từ vị trí request sang tên use case/index.
- Một phần tử `responses` có thể là search result bình thường hoặc error response.
- Search trả `hits.total.value = 0` vẫn là một search thành công, chỉ là không có document khớp.

### 4.1. Đặt tên truy vấn ở tầng ứng dụng

| Vị trí | Tên use case | Index | Kết quả mong đợi |
|---:|---|---|---|
| 0 | `product_hits` | `catalog_lab` | Danh sách sản phẩm |
| 1 | `category_facets` | `catalog_lab` | Aggregation category |
| 2 | `pending_orders` | `orders_lab` | Đơn hàng chờ xử lý |

Tên use case không phải metadata tự động của `_msearch`. Ứng dụng cần lưu danh sách request descriptors theo đúng thứ tự đã serialize để ánh xạ từng response về component hoặc service tương ứng.
## 5. Kiểm soát concurrency và tải cluster

Multi Search giảm số lần gọi HTTP nhưng một batch có thể tạo nhiều search operations và shard requests. Nếu gửi batch quá lớn hoặc để tất cả search chạy đồng thời, cluster vẫn có thể bị quá tải.

| Tham số | Phạm vi | Ý nghĩa |
|---|---|---|
| `max_concurrent_searches` | Toàn bộ `_msearch` request | Giới hạn số search con được thực thi đồng thời |
| `max_concurrent_shard_requests` | Mỗi search con, trên mỗi node | Giới hạn số shard requests đồng thời mà search đó gửi đến một node |

Ví dụ:

```http
POST /_msearch?max_concurrent_searches=4&max_concurrent_shard_requests=2
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"catalog_lab"}
{"query":{"term":{"category":"camera"}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

Giá trị mặc định `max_concurrent_searches` được tính theo số data nodes và search thread pool size; `max_concurrent_shard_requests` mặc định là 5. Không tăng tùy tiện các giới hạn này vì số shard requests đồng thời có thể nhân lên nhanh chóng.

### 5.1. Chiến lược batching

- Gom những truy vấn thường được hiển thị cùng một màn hình hoặc cùng một nghiệp vụ.
- Chia batch lớn thành các batch nhỏ có giới hạn.
- Giữ `max_concurrent_searches` phù hợp với tải và tài nguyên cluster.
- Dùng `routing` nếu dữ liệu có routing key và truy vấn có thể giới hạn đúng shard.
- Tránh lặp lại cùng một query tốn kém chỉ vì client chưa tổ chức request.
- Đo latency tổng và latency từng phần tử; một search chậm có thể làm request tổng thể phải đợi.
- Theo dõi search thread pool queue/rejections, CPU, heap và số shard tham gia.

## 6. Ba tầng lỗi cần phân biệt

```text
Tầng 1 — Lỗi toàn request
  NDJSON sai, request/auth không hợp lệ, lỗi transport
  -> không có tập responses đáng tin cậy

Tầng 2 — Lỗi một search item
  Một index/query con thất bại
  -> phần tử tương ứng trong responses có error/status
  -> các phần tử khác vẫn có thể thành công

Tầng 3 — Search item trả partial result
  Shard timeout/failure hoặc cluster con không đầy đủ
  -> có hits nhưng timed_out / _shards.failed / _clusters báo trạng thái
```

### 6.1. Lỗi toàn request

Các trường hợp thường gặp: body không phải NDJSON hợp lệ, thiếu newline/cặp header-body bị lệch, thiếu quyền truy cập, lỗi kết nối/TLS/proxy hoặc request quá lớn bị gateway từ chối.

Đây là lỗi ở tầng HTTP/request. Ứng dụng cần xử lý exception/status của HTTP client; không giả định có thể đọc đủ mọi phần tử `responses`.

### 6.2. Lỗi riêng một search item

Ví dụ một query dùng index không tồn tại, trong khi query còn lại vẫn thành công. `_msearch` có thể trả HTTP 200 nhưng một phần tử response có `error` và `status`:

```json
{
  "took": 12,
  "responses": [
    {
      "took": 5,
      "timed_out": false,
      "_shards": {"total": 1, "successful": 1, "skipped": 0, "failed": 0},
      "hits": {"total": {"value": 2, "relation": "eq"}, "hits": []}
    },
    {
      "error": {
        "type": "index_not_found_exception",
        "reason": "no such index [missing_catalog]"
      },
      "status": 404
    },
    {
      "took": 4,
      "timed_out": false,
      "_shards": {"total": 1, "successful": 1, "skipped": 0, "failed": 0},
      "hits": {"total": {"value": 1, "relation": "eq"}, "hits": []}
    }
  ]
}
```

Đây là response minh họa. Ứng dụng phải kiểm tra từng item:

- Nếu có `error`, đánh dấu search item đó thất bại.
- Nếu không có `error`, tiếp tục kiểm tra `timed_out`, `_shards` và `_clusters`.
- Không bỏ toàn bộ response chỉ vì một item thất bại, trừ khi nghiệp vụ yêu cầu tất cả search phải thành công mới hiển thị trang.

### 6.3. Không có kết quả không phải lỗi

Response hợp lệ có thể có `hits.total.value = 0` và `hits.hits = []`. Đây là trạng thái **thành công với 0 hit**. Không retry một truy vấn chỉ vì `hits` rỗng; retry chỉ hợp lý khi có lỗi tạm thời hoặc dữ liệu có thể thay đổi theo chính sách nghiệp vụ.

## 7. Kết quả một phần từ shard

Một search có thể nhận kết quả từ một số shard nhưng không nhận được kết quả từ tất cả shard tham gia. Response Search API có các trường:

| Trường | Cách đọc |
|---|---|
| `timed_out` | `true` nghĩa search không hoàn tất trước timeout; hits có thể một phần hoặc rỗng |
| `_shards.total` | Tổng số shard tham gia |
| `_shards.successful` | Số shard trả kết quả thành công |
| `_shards.skipped` | Số shard được bỏ qua có chủ đích bởi tối ưu/pre-filter |
| `_shards.failed` | Số shard thất bại |
| `_shards.failures` | Chi tiết lỗi, index, shard, node và nguyên nhân khi có |
| `hits.total.value` | Số hit hoặc cận dưới tùy relation và cấu hình tracking |
| `hits.total.relation` | `eq` là số chính xác; `gte` là cận dưới |

Ví dụ một search item có kết quả một phần:

```json
{
  "took": 1200,
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "catalog_lab",
        "reason": {
          "type": "node_not_connected_exception",
          "reason": "Node not connected"
        }
      }
    ]
  },
  "hits": {
    "total": {"value": 80, "relation": "gte"},
    "hits": []
  }
}
```

Ứng dụng cần hiển thị hoặc ghi nhận rõ rằng dữ liệu chưa đầy đủ; không trình bày số hit như một tổng số chính xác.

**Lưu ý:** `hits.total.relation = gte` không tự chứng minh shard đã lỗi. Nó cũng có thể xuất hiện khi `track_total_hits` giới hạn số hit được đếm. Hãy đọc đồng thời `timed_out`, `_shards.failed`, `_shards.failures` và cấu hình `track_total_hits`.

## 8. `allow_partial_search_results`

Search API mặc định cho phép trả kết quả một phần khi shard timeout hoặc thất bại. Header của từng search trong `_msearch` có thể điều khiển hành vi này:

```http
POST /_msearch
{"index":"catalog_lab","allow_partial_search_results":true}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"catalog_lab","allow_partial_search_results":false}
{"query":{"match":{"title":"ống kính"}}}
```

- `true`: nếu một số shard timeout/fail, search có thể trả các kết quả nhận được cùng trạng thái partial.
- `false`: search đó trả lỗi khi shard request timeout/fail, không trả partial hits cho search đó.
- Giá trị mặc định là `true`, trừ khi cluster setting thay đổi hành vi mặc định.

`allow_partial_search_results` giúp lựa chọn giữa độ sẵn sàng và tính đầy đủ. Với trang khám phá nội dung, partial result có thể hữu ích nếu UI gắn nhãn rõ. Với báo cáo đối soát, kiểm toán hoặc tính toán cần dữ liệu đầy đủ, ứng dụng thường nên từ chối kết quả partial và báo lỗi/retry theo chính sách.

Không nhầm `allow_partial_search_results` với việc một query trả về ít hit. Nó điều khiển hành vi khi search không nhận được phản hồi đầy đủ từ shard.

## 9. Timeout, terminate_after và Async Search

### 9.1. Search timeout

Có thể đặt timeout trong body của từng search:

```http
POST /_msearch
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"timeout":"800ms"}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}},"timeout":"2s"}
```

Timeout của Search API là ngưỡng xử lý theo shard, bắt đầu khi query phase trên shard bắt đầu. Nó **không phải deadline tổng cho toàn bộ vòng đời request từ client**, cũng không bảo đảm mọi giai đoạn mạng/serialize đều dừng đúng tại con số đã đặt.

Khi timeout xảy ra, đọc `timed_out` và trạng thái shard trong response. Nếu ứng dụng cần deadline tổng, đặt timeout ở HTTP client/gateway và bảo đảm khi hết hạn client thật sự hủy request/đóng connection.

### 9.2. `terminate_after` không phải timeout

`terminate_after` giới hạn số document được collect trên mỗi shard. Khi chạm giới hạn, Elasticsearch dừng collect sớm và có thể đánh dấu `terminated_early: true`.

Đây là chủ đích lấy kết quả sớm theo giới hạn số document, khác với timeout, partial search policy và hủy request. Không dùng `terminate_after` như một cơ chế timeout tổng hoặc để bảo đảm số hit chính xác.

### 9.3. Khi nào dùng Async Search?

`_msearch` đồng bộ vẫn đợi request tổng hợp trả về. Nếu một search dài cần trả partial result sớm và cho phép client truy vấn lại cùng search context để lấy kết quả mới, hãy cân nhắc Async Search.

| Nhu cầu | Lựa chọn |
|---|---|
| Nhiều query độc lập cho một trang | `_msearch` |
| Một query cần tìm trên nhiều index và xếp hạng chung | `_search` trên nhiều index |
| Một query dài cần trả partial result và poll sau đó | `_async_search` |
| Dừng một search đang chạy | Hủy HTTP request hoặc Task Management API |

## 10. Hủy request bằng HTTP client

Elasticsearch tự động hủy search request khi HTTP connection của client đóng. Vì vậy, khi người dùng đổi trang, đổi bộ lọc, đóng màn hình, bấm Cancel hoặc deadline phía ứng dụng hết hạn, HTTP client cần **thực sự abort request hoặc đóng connection**.

Chỉ ngừng chờ kết quả trong code mà vẫn giữ HTTP request đang chạy không bảo đảm Elasticsearch dừng công việc.

### 10.1. Ví dụ với Fetch và AbortController

```javascript
const controller = new AbortController();

const request = fetch("/_msearch", {
  method: "POST",
  headers: {
    "Content-Type": "application/x-ndjson"
  },
  body: ndjsonBody,
  signal: controller.signal
});

request
  .then(response => response.json())
  .then(data => renderSearchResults(data.responses))
  .catch(error => {
    if (error.name === "AbortError") {
      // Người dùng đã hủy request.
      return;
    }
    reportSearchFailure(error);
  });

// Khi người dùng bấm Cancel hoặc rời màn hình:
controller.abort();
```

`AbortController.abort()` yêu cầu browser hủy fetch. Việc transport đóng kết nối tới Elasticsearch phụ thuộc proxy/gateway và cấu hình mạng; hãy kiểm chứng hành vi thực tế bằng task tracking trong môi trường staging.

### 10.2. Quy tắc khi UI gửi liên tiếp nhiều search

Một trang autocomplete hoặc filter panel có thể gửi request mới mỗi khi input thay đổi. Nên giữ handle request đang chạy, hủy request cũ khi có input mới, gửi request mới với request ID mới và chỉ render response thuộc request hiện tại.

Cancellation không phải lúc nào cũng tức thời. Một response cũ vẫn có thể về gần thời điểm request mới bắt đầu; UI phải ngăn response cũ ghi đè kết quả mới.

## 11. Hủy search bằng Task Management API

Có thể xem các task đang chạy:

```http
GET /_tasks?actions=*search&detailed=true
```

Task search thường có action tương tự `indices:data/read/search`. Các trường đáng chú ý:

- `node` và `id`: định danh task.
- `action`: loại tác vụ đang chạy.
- `description`: thông tin nhận diện search.
- `running_time_in_nanos`: thời gian đã chạy.
- `cancellable`: task có thể được hủy hay không.
- `cancelled`: lệnh hủy đã được xử lý hay chưa.
- `headers`: có thể chứa `X-Opaque-Id` do client gửi.

Chỉ hủy task đúng với request cần dừng và có `cancellable: true`.

### 11.1. Gắn `X-Opaque-Id` để theo dõi

Khi gửi request, thêm một ID tương quan:

```http
POST /_msearch
X-Opaque-Id: catalog-page-req-8f31
Content-Type: application/x-ndjson

{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

`X-Opaque-Id` được Elasticsearch đưa vào header/task metadata để hỗ trợ nhận diện request. Dùng ID ngẫu nhiên hoặc correlation ID của hệ thống; không nhúng access token, dữ liệu cá nhân hay nội dung truy vấn nhạy cảm vào giá trị này.

Kiểm tra task:

```http
GET /_tasks?actions=*search&detailed=true&group_by=none
```

Tìm task có `headers.X-Opaque-Id` trùng với request ID và xác nhận `cancellable` là `true`. Một `_msearch` có thể tạo nhiều search tasks; không giả định luôn chỉ có một task ID duy nhất cho toàn batch.

### 11.2. Gửi lệnh cancel

Task ID có dạng `<node_id>:<task_number>`. Ví dụ:

```http
POST /_tasks/oTUltX4IQMOUUVeiohTt8A:464/_cancel
```

API có thể trả task đã nhận lệnh hủy. Task không nhất thiết dừng ngay tại thời điểm nhận lệnh: Elasticsearch phải chờ đến điểm an toàn để dừng và có thể còn công việc liên quan cần hoàn tất.

Sau khi gửi lệnh, có thể kiểm tra lại task list để xem `cancelled` và xác nhận task đã biến mất khi hoàn tất. Quyền thường cần `monitor` để xem task list và `manage` ở cluster scope để cancel task.

Task Management API có cảnh báo về trạng thái beta/khả năng thay đổi trong tài liệu API; hãy đối chiếu đúng phiên bản và quyền trên cluster. Tránh gọi `POST /_tasks/_cancel` không có bộ lọc trong môi trường dùng chung vì nó có thể nhắm đến nhiều task hơn dự định.

## 12. Kết hợp cancellation, timeout và retry

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Ai khởi tạo? | Ý nghĩa |
|---|---|---|
| Client abort | Browser/ứng dụng | Người dùng hoặc deadline không còn cần kết quả |
| Task cancel | Ứng dụng/quản trị viên qua Task API | Yêu cầu Elasticsearch dừng một task cụ thể |
| Search timeout | Search body hoặc cluster setting | Giới hạn thời gian xử lý search trên shard |

Retry là quyết định khác với cancellation. Không retry một request chỉ vì người dùng đã hủy; cũng không retry liên tục một query quá đắt mà không thay đổi điều kiện.

### 12.1. Retry có kiểm soát

Có thể retry khi lỗi có khả năng tạm thời, index/shard đã phục hồi, query vẫn còn ý nghĩa với người dùng và deadline chưa hết. Ứng dụng nên retry đúng search item thất bại, không gửi lại toàn bộ batch nếu các item khác đã thành công.

Áp dụng exponential backoff có jitter, số lần thử tối đa và deadline tổng. Search là thao tác đọc nhưng retry vẫn có thể nhân tải cluster; retry storm cũng là một dạng quá tải.

### 12.2. Không che giấu kết quả partial bằng retry vô hạn

Một search item có `timed_out: true` hoặc `_shards.failed > 0` nên được ghi nhận là partial/failed tùy chính sách. Nếu retry một lần và thành công, có thể thay thế bằng kết quả mới. Nếu vẫn lỗi, trả trạng thái rõ ràng cho caller.

Không trộn hits từ lần chạy partial với hits của lần chạy retry như thể chúng là cùng một snapshot. Mỗi lần search có thể quan sát dữ liệu ở thời điểm khác nhau; nếu cần tính nhất quán khi phân trang hoặc tổng hợp, xem xét Point in Time và thiết kế snapshot phù hợp.

## 13. Mô hình trạng thái kết quả cho ứng dụng

Nên chuẩn hóa trạng thái cho từng search item thay vì truyền nguyên response Elasticsearch xuyên suốt mọi tầng.

| Trạng thái ứng dụng | Điều kiện nhận diện | Cách xử lý |
|---|---|---|
| `COMPLETE` | Không có error, không timeout, không shard/cluster failure | Hiển thị như kết quả đầy đủ |
| `EMPTY` | Search hoàn tất, `hits.total.value = 0` | Hiển thị trạng thái không có kết quả |
| `PARTIAL` | Có hits nhưng `timed_out`, shard failure hoặc cluster partial | Hiển thị kèm nhãn dữ liệu chưa đầy đủ |
| `FAILED` | Response item có `error/status`, hoặc request toàn phần thất bại | Hiển thị lỗi và cho phép retry phù hợp |
| `CANCELLED` | Client đã abort hoặc task đã nhận lệnh hủy | Dừng loading; không báo là search thành công |
| `TIMED_OUT` | Deadline/timeout đã hết | Có thể giữ partial hits nếu chính sách cho phép, nhưng phải thể hiện timeout |

`EMPTY` là một trạng thái thành công đặc biệt, không phải lỗi. `PARTIAL` khác `FAILED`: partial có thể chứa dữ liệu hữu ích nhưng chưa đầy đủ. Nếu nghiệp vụ không chấp nhận partial, ứng dụng có thể chuyển partial thành trạng thái không sử dụng dữ liệu và yêu cầu retry.

### 13.1. Quy trình đánh giá mỗi response item

```text
Nhận responses[i]
      |
      v
Có error/status?
   | Có -> FAILED
   |
   Không
      |
      v
timed_out = true
hoặc _shards.failed > 0
hoặc _clusters.partial/failed > 0?
   | Có -> PARTIAL / TIMED_OUT
   |
   Không
      |
      v
hits.total.value = 0?
   | Có -> EMPTY
   |
   Không -> COMPLETE
```

Đây là logic minh họa. Nếu dùng Cross-Cluster Search, cần xem thêm `_clusters`. Nếu `track_total_hits` bị giới hạn, `relation: gte` chỉ cho biết tổng hit là cận dưới, không tự động biến search thành partial.

### 13.2. Hiển thị kết quả một phần

Một giao diện tốt nên giữ kết quả từ các search item hoàn tất, gắn nhãn khi một phần dữ liệu chưa sẵn sàng, hiển thị trạng thái riêng cho widget thất bại và cho phép retry widget cần thiết. Không hiển thị aggregation partial như số liệu đầy đủ trong báo cáo tài chính/đối soát.

Ghi log correlation ID, index, query use case, `took`, `timed_out`, shard failures và trạng thái cuối. Không biến `hits.total.value` thành số đếm tuyệt đối khi `relation` là `gte`.

## 14. Ví dụ tích hợp Spring Boot với WebClient

Dưới đây là cách gửi NDJSON bằng Spring WebFlux `WebClient`. Cách này giữ nguyên body NDJSON và có subscription handle để hủy request.

### 14.1. Tạo NDJSON body

```java
String ndjson = String.join("\n",
    "{\"index\":\"catalog_lab\"}",
    "{\"query\":{\"match\":{\"title\":\"máy ảnh\"}},\"size\":5}",
    "{\"index\":\"orders_lab\"}",
    "{\"query\":{\"term\":{\"status\":\"pending\"}},\"size\":10}"
) + "\n";
```

Dòng cuối có newline. Không serialize toàn bộ chuỗi này thành JSON string có dấu quote bao ngoài; body HTTP phải là NDJSON thô.

### 14.2. Gửi request và nhận response

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .defaultHeader("X-Opaque-Id", "catalog-page-req-8f31")
    .build();

Mono<JsonNode> responseMono = elasticsearch.post()
    .uri("/_msearch")
    .contentType(MediaType.parseMediaType("application/x-ndjson"))
    .bodyValue(ndjson)
    .retrieve()
    .bodyToMono(JsonNode.class);

Disposable inFlight = responseMono.subscribe(
    response -> {
        JsonNode responses = response.path("responses");
        for (int i = 0; i < responses.size(); i++) {
            JsonNode item = responses.get(i);
            if (item.has("error")) {
                // Đánh dấu search item thứ i thất bại.
                continue;
            }

            boolean timedOut = item.path("timed_out").asBoolean(false);
            int failedShards = item.path("_shards")
                .path("failed").asInt(0);

            if (timedOut || failedShards > 0) {
                // Xử lý PARTIAL theo chính sách ứng dụng.
            } else {
                // Xử lý kết quả hoàn tất.
            }
        }
    },
    error -> {
        // Lỗi HTTP, transport hoặc parse response.
    }
);

// Khi người dùng bấm Cancel hoặc component bị dispose:
inFlight.dispose();
```

Ví dụ dùng `JsonNode` để tập trung vào cách phân loại response. Trong production, nên chuyển từng item sang DTO/use case tương ứng, ghi lại correlation ID và xử lý lỗi riêng cho từng widget.

`Disposable.dispose()` hủy subscription Reactive. Để Elasticsearch tự hủy search, HTTP connector phải truyền cancellation xuống transport và đóng/abort request. Kiểm tra với HTTP connector thực tế (ví dụ Reactor Netty), reverse proxy và task list của cluster; việc hủy publisher ở tầng ứng dụng không thay thế kiểm chứng hành vi mạng.

### 14.3. Tách response thành kết quả nghiệp vụ

Một DTO có thể chứa:

```java
public record SearchPartResult<T>(
    String name,
    SearchPartStatus status,
    T data,
    String errorMessage,
    long tookMillis,
    int failedShards
) {}

public enum SearchPartStatus {
    COMPLETE,
    EMPTY,
    PARTIAL,
    FAILED,
    CANCELLED,
    TIMED_OUT
}
```

Danh sách descriptor của request nên giữ thứ tự giống các cặp NDJSON. Khi đọc `responses[i]`, dùng descriptor thứ `i` để biết kết quả đó thuộc widget/service nào. Không dựa vào thứ tự xử lý nội bộ hoặc `took` để ghép kết quả.

## 15. Bảo vệ và quan sát vận hành

Một endpoint `_msearch` có thể cho phép client gửi nhiều truy vấn vào cluster. Backend cần kiểm soát:

- Danh sách index/alias được phép; không cho client tự do tìm mọi index.
- Field và query shape được phép; giới hạn query complexity, wildcard và aggregation.
- Số search item tối đa trong một batch.
- `size`, page size, `track_total_hits`, `timeout` và concurrency.
- Tenant filter/routing bắt buộc; không để client bỏ qua phạm vi dữ liệu.
- Quyền `read` với index và quyền Task API chỉ cấp cho service cần thiết.
- `X-Opaque-Id` để trace request, tránh đưa thông tin nhạy cảm vào header.

### 15.1. Metrics cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Số `_msearch` request | Lưu lượng batch |
| Số search items/request | Kích thước batch trung bình và phân vị cao |
| `took` tổng và từng item | Phát hiện một search con làm chậm batch |
| Tỷ lệ `responses[i].error` | Lỗi độc lập theo use case |
| Tỷ lệ `timed_out` và `_shards.failed` | Kết quả partial |
| Số request bị client abort | Nhu cầu hủy và truy vấn thừa |
| Search thread pool queue/rejections | Áp lực thực thi search |
| Retry count và retry success | Chất lượng phục hồi, nguy cơ retry storm |
| Response size | Chi phí serialize/network và memory phía ứng dụng |

Một `_msearch` có `took` tổng cao có thể chứa một truy vấn rất chậm và nhiều truy vấn rất nhanh; chỉ nhìn thời gian tổng không đủ để tìm nguyên nhân. Đo latency từng item theo use case/index.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `_msearch` trả 400 | NDJSON sai, body không theo cặp header/body, thiếu newline | Kiểm tra từng dòng và newline cuối |
| HTTP 200 nhưng có một phần tử lỗi | Search item riêng thất bại | Kiểm tra `responses[i].error` và `status` |
| Số response không bằng số search dự kiến | Header/body lệch hoặc serialize sai | Đếm cặp NDJSON trước khi gửi |
| Response bị gán nhầm widget | Ứng dụng không giữ request order | Giữ descriptor list theo thứ tự NDJSON |
| Có hits nhưng dữ liệu không đầy đủ | `timed_out` hoặc shard failure | Kiểm tra `timed_out`, `_shards.failed`, `failures` |
| `hits.total.relation` là `gte` | Hit count bị giới hạn hoặc chỉ là cận dưới | Kiểm tra `track_total_hits`; không kết luận shard lỗi chỉ từ relation |
| Một search item chậm làm trang chậm | `_msearch` đồng bộ chờ batch response | Giảm query cost, tách widget độc lập hoặc cân nhắc Async Search |
| Cancel ở UI nhưng task vẫn chạy | HTTP connection chưa bị abort/đóng hoặc server chưa tới điểm dừng an toàn | Kiểm tra connector, `X-Opaque-Id`, task list và trạng thái cancelled |
| Task cancel chưa biến mất ngay | Elasticsearch cần hoàn tất công việc liên quan trước khi dừng | Kiểm tra lại task; không gửi cancel lặp vô hạn |
| Cluster quá tải khi tăng batch | Quá nhiều search đồng thời/shard requests | Giảm batch, `max_concurrent_searches`, `max_concurrent_shard_requests` |
| Retry làm tải cluster tăng mạnh | Retry không có backoff hoặc retry cả batch | Retry item lỗi có giới hạn, exponential backoff và jitter |
| Không thấy task để cancel | Search quá nhanh, task không còn chạy, filter sai hoặc quyền thiếu | Kiểm tra `GET /_tasks?actions=*search&detailed=true`, quyền `monitor` |
| Dữ liệu partial được hiển thị như hoàn chỉnh | Ứng dụng bỏ qua metadata shard/timeout | Chuẩn hóa status `COMPLETE/PARTIAL/FAILED` trước khi render |
| Index missing bị bỏ qua âm thầm | Dùng `ignore_unavailable`/`allow_no_indices` không phù hợp | Kiểm tra header và index expression; chỉ bỏ qua khi có chủ đích |

### 16.1. Checklist debug

1. Xác nhận số cặp header/body và newline cuối của NDJSON.
2. Kiểm tra `Content-Type: application/x-ndjson`.
3. Kiểm tra HTTP status toàn request.
4. Đếm số phần tử `responses` và ghép theo đúng request order.
5. Với từng item, kiểm tra `error`, `status`, `timed_out`, `_shards` và `_clusters`.
6. Nếu partial, kiểm tra shard failure reason, node health và timeout.
7. Nếu cần hủy, kiểm tra client có abort connection và task có `cancellable: true`.
8. Dùng `X-Opaque-Id` để liên hệ request với task/log.
9. Đo latency từng item, concurrency, queue/rejections và response size.
10. Chỉ retry item lỗi khi request còn ý nghĩa và cluster có khả năng phục hồi.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** `_msearch` dùng định dạng body nào?  
*Đáp án:* NDJSON, gồm các cặp header/body; mỗi JSON object trên một dòng và dòng cuối kết thúc bằng newline.

**Câu 2.** `Content-Type` cần đặt là gì?  
*Đáp án:* `application/x-ndjson`.

**Câu 3.** Response của `_msearch` có giữ thứ tự request không?  
*Đáp án:* Có. Phần tử `responses[i]` tương ứng search thứ `i` đã gửi.

**Câu 4.** Một response item có `error` có nghĩa toàn bộ `_msearch` thất bại không?  
*Đáp án:* Không nhất thiết. Các search item khác vẫn có thể thành công.

**Câu 5.** HTTP 200 có bảo đảm tất cả search item hoàn tất không?  
*Đáp án:* Không. Cần kiểm tra từng item, `timed_out`, `_shards` và `_clusters`.

**Câu 6.** `hits.total.value = 0` có phải lỗi không?  
*Đáp án:* Không. Đó là search thành công nhưng không có document phù hợp.

**Câu 7.** `timed_out: true` nói lên điều gì?  
*Đáp án:* Search không hoàn tất trước timeout; hits có thể partial hoặc rỗng.

**Câu 8.** `_shards.failed` khác `_shards.skipped` như thế nào?  
*Đáp án:* `failed` là shard thất bại; `skipped` là shard được bỏ qua bởi cơ chế tối ưu/pre-filter.

**Câu 9.** `hits.total.relation = gte` có luôn đồng nghĩa shard failure không?  
*Đáp án:* Không. Nó có thể do `track_total_hits` giới hạn số đếm.

**Câu 10.** `allow_partial_search_results: false` có tác dụng gì?  
*Đáp án:* Search trả lỗi thay vì trả partial result khi shard request timeout hoặc thất bại.

**Câu 11.** `max_concurrent_searches` điều khiển điều gì?  
*Đáp án:* Số search con được `_msearch` thực thi đồng thời.

**Câu 12.** Làm thế nào để Elasticsearch tự hủy search khi client abort?  
*Đáp án:* Client phải đóng/abort HTTP connection thực sự; Elasticsearch tự động cancel search khi connection đóng.

**Câu 13.** `X-Opaque-Id` hữu ích ở điểm nào?  
*Đáp án:* Liên kết request với task/log để theo dõi và tìm task cần hủy.

**Câu 14.** Task cancel có dừng ngay lập tức không?  
*Đáp án:* Không bảo đảm. Elasticsearch dừng khi có thể an toàn và có thể cần hoàn tất công việc liên quan.

**Câu 15.** Khi nào nên dùng Async Search thay cho `_msearch`?  
*Đáp án:* Khi một search dài cần trả partial result sớm và cho phép poll cùng search context để lấy kết quả cập nhật.

## 18. Tài liệu tham khảo chính thức

1. [Run multiple searches — Multi Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-msearch).
2. [The Search API — timeout, partial results và search cancellation](https://www.elastic.co/docs/solutions/search/the-search-api).
3. [Run a search — partial search results, timeout và response fields](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search).
4. [Get all tasks — Task Management API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-list).
5. [Cancel a task — Task Management API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-cancel).
6. [Run an async search — Async Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-async-search-submit).
7. [Search thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings).
8. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
9. [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html).
10. [Elasticsearch security privileges](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-the-document-field-level).

Khi triển khai, đối chiếu API version của cluster, Java client và Spring release train. Đặc biệt kiểm tra hành vi abort của HTTP connector, Task API privileges và cấu hình partial results trên cluster.

## 19. Dọn dữ liệu lab

Chỉ chạy lệnh xóa sau khi hoàn thành thực hành trên index lab riêng và không còn cần dữ liệu:

```http
DELETE /catalog_lab
DELETE /orders_lab
```

Các lệnh này xóa index và toàn bộ document bên trong. Không chạy trên production hoặc index dùng chung.
