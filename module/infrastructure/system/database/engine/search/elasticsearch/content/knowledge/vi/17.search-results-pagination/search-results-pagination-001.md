# Đọc hits, total, _score, took và thông tin shard thất bại

Một request tìm kiếm Elasticsearch không chỉ trả về danh sách document. Response còn cho biết **có bao nhiêu kết quả khớp**, mỗi hit được xếp hạng thế nào, Elasticsearch mất bao lâu để xử lý và các shard có hoàn thành truy vấn hay không. Nếu ứng dụng chỉ đọc `hits.hits` rồi bỏ qua metadata, nó có thể hiển thị sai số lượng kết quả, hiểu nhầm điểm relevance hoặc coi một response thiếu dữ liệu là kết quả đầy đủ.

Bài học thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung giải thích cấu trúc Search API response, `hits`, `total`, `_score`, `max_score`, `took`, `_shards`, lỗi shard và partial results. Các ví dụ giúp ứng dụng Java/Spring Data Elasticsearch phân biệt kết quả chính xác, cận dưới, kết quả bị timeout và kết quả có shard thất bại.

## 1. Cấu trúc tổng thể của Search response

Gọi Search API:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "size": 10
}
~~~

Response điển hình có cấu trúc:

~~~json
{
  "took": 12,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 4.82,
    "hits": [
      {
        "_index": "products",
        "_id": "p-1001",
        "_score": 4.82,
        "_source": {
          "name": "Tai nghe Bluetooth chống ồn",
          "price": 1290000
        }
      },
      {
        "_index": "products",
        "_id": "p-1002",
        "_score": 2.31,
        "_source": {
          "name": "Tai nghe Bluetooth",
          "price": 890000
        }
      }
    ]
  }
}
~~~

Đây là response minh họa; số `took`, score, ID và số shard thực tế phụ thuộc dữ liệu, mapping và cluster.

| Trường | Ý nghĩa |
| --- | --- |
| `took` | Thời gian Elasticsearch xử lý search request, đơn vị millisecond |
| `timed_out` | Cho biết search có vượt thời gian chờ và kết thúc sớm hay không |
| `_shards` | Thống kê shard được truy vấn, shard thành công, bị bỏ qua và thất bại |
| `hits.total` | Tổng số document khớp hoặc cận dưới theo chế độ đếm |
| `hits.max_score` | Điểm cao nhất trong các hit được trả về, nếu score được tính |
| `hits.hits` | Mảng document tìm được trong trang hiện tại |

Response có thể có thêm `aggregations`, `suggest`, `profile`, `_clusters` khi dùng cross-cluster search, hoặc các metadata khác tùy request và phiên bản. Bài này tập trung vào những trường cần đọc ở hầu hết endpoint tìm kiếm.

## 2. hits.hits: các document trong trang hiện tại

`hits.hits` là mảng những document Elasticsearch trả về cho request hiện tại. Mỗi phần tử là một **hit** với metadata và nội dung document.

Ví dụ một hit:

~~~json
{
  "_index": "products",
  "_id": "p-1001",
  "_score": 4.82,
  "_source": {
    "name": "Tai nghe Bluetooth chống ồn",
    "category": "audio",
    "price": 1290000,
    "in_stock": true
  }
}
~~~

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `_index` | Index vật lý chứa document được trả về |
| `_id` | ID document trong index |
| `_score` | Điểm relevance của hit; có thể là `null` nếu không tính score |
| `_source` | JSON nguồn của document, nếu được yêu cầu và khả dụng |
| `sort` | Các giá trị sort của hit khi request dùng sort; cần giữ nguyên để phân trang bằng `search_after` |
| `highlight` | Các fragment văn bản được đánh dấu nếu request bật highlight |
| `fields` | Giá trị field được yêu cầu qua `fields` hoặc cơ chế tương ứng |
| `matched_queries` | Tên các named query đã khớp nếu request đặt tên query |

Không phải hit nào cũng có mọi trường trên. Ví dụ, `_source` có thể bị tắt hoặc lọc bằng `_source: false`, `includes` hay `excludes`; `sort` chỉ xuất hiện khi có sort; `highlight` chỉ xuất hiện khi request yêu cầu.

### 2.1. hits.hits chỉ là một trang

Nếu request dùng:

~~~json
{
  "from": 0,
  "size": 10
}
~~~

thì `hits.hits` chứa tối đa 10 hit của trang đầu, không phải toàn bộ document khớp. `hits.total` có thể lớn hơn số phần tử trong mảng.

Ví dụ:

- `hits.total.value = 245`
- `hits.total.relation = "eq"`
- `hits.hits.length = 10`

Điều đó có nghĩa có 245 document khớp, nhưng response chỉ mang 10 document của trang hiện tại.

Nếu `hits.hits` rỗng, chưa thể kết luận index không có document. Query có thể không match, filter có thể loại hết kết quả, `size` có thể bằng 0, shard có thể thất bại hoặc response có thể bị ảnh hưởng bởi timeout. Hãy đọc toàn bộ response trước khi đưa ra kết luận.

### 2.2. _source không phải toàn bộ metadata

`_source` là nội dung JSON nguồn được lưu cùng document theo cấu hình index. Các trường `_index`, `_id`, `_score` là metadata của hit và nằm bên ngoài `_source`.

Ví dụ request chỉ lấy một phần source:

~~~http
GET /products/_search
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

Ứng dụng chỉ nhận `name` và `price` trong `_source`, nhưng vẫn có thể đọc `_index`, `_id` và các metadata khác của hit. Source filtering giúp giảm payload; nó không phải cơ chế phân quyền field.

## 3. hits.total: tổng số document khớp

Trong các phiên bản Elasticsearch hiện đại, `hits.total` thường là một object:

~~~json
{
  "value": 245,
  "relation": "eq"
}
~~~

Hai thuộc tính có ý nghĩa khác nhau:

- `value`: số lượng chính xác hoặc ngưỡng/cận dưới được báo cáo.
- `relation`: quan hệ của giá trị với tổng thực tế.

| relation | Ý nghĩa |
| --- | --- |
| `eq` | Giá trị là tổng số hit chính xác |
| `gte` | Tổng thực tế **lớn hơn hoặc bằng** giá trị được báo |

Ví dụ:

~~~json
{
  "value": 10000,
  "relation": "gte"
}
~~~

Điều này có nghĩa có **ít nhất 10.000** document khớp; không thể nói tổng chính xác là 10.000.

Một số phiên bản cũ có thể trả `hits.total` dưới dạng số nguyên thay vì object. Khi tích hợp nhiều phiên bản, hãy dùng client/model tương ứng với version và không giả định mọi cluster đều có cùng shape.

### 3.1. Vì sao total có thể chỉ là cận dưới?

Đếm chính xác toàn bộ document khớp có thể tốn thêm công việc, đặc biệt khi query khớp rất nhiều document trên nhiều shard. Search API có tùy chọn `track_total_hits` để điều khiển mức độ đếm:

| Giá trị | Hành vi |
| --- | --- |
| Bỏ qua tham số | Mặc định thường theo dõi chính xác đến ngưỡng 10.000 hit |
| `true` | Theo dõi tổng số hit chính xác |
| `false` | Không theo dõi tổng số hit; response có thể không có `hits.total` |
| Số nguyên, ví dụ `1000` | Đếm chính xác đến ngưỡng đó; nếu vượt, báo cận dưới với `relation: "gte"` |

Mặc định và chi tiết có thể phụ thuộc phiên bản. Hãy kiểm tra tài liệu Search API của cluster đang dùng.

### 3.2. Yêu cầu đếm chính xác

~~~http
GET /products/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Nếu response trả:

~~~json
{
  "hits": {
    "total": {
      "value": 245678,
      "relation": "eq"
    }
  }
}
~~~

thì tổng 245.678 là chính xác theo kết quả của request đó. Tuy nhiên, đếm chính xác có thể tăng chi phí search; chỉ bật khi sản phẩm thật sự cần con số chính xác.

### 3.3. Giới hạn total để cải thiện hiệu năng

~~~http
GET /products/_search
Content-Type: application/json

{
  "track_total_hits": 1000,
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

Nếu có 600 hit, response có thể trả `value: 600`, `relation: "eq"`. Nếu có 80.000 hit, response có thể trả `value: 1000`, `relation: "gte"`.

Ứng dụng nên hiển thị theo quan hệ:

- `eq`: “245 kết quả”.
- `gte`: “Ít nhất 1.000 kết quả”.
- Không có `hits.total`: không có số tổng đáng tin từ response; UI có thể chỉ hiển thị danh sách trang hiện tại.

Không hiển thị `gte` như số chính xác. Nếu API trả cận dưới 1.000, câu “Có 1.000 kết quả” là thông tin sai.

### 3.4. track_total_hits không phải size

Hai tham số này giải quyết hai nhu cầu khác nhau:

| Tham số | Tác động |
| --- | --- |
| `size` | Số hit tối đa được trả về trong `hits.hits` |
| `track_total_hits` | Mức độ Elasticsearch theo dõi số hit khớp |

Ví dụ `size: 20` và `track_total_hits: true` có thể trả 20 hit cùng tổng chính xác 245.678. `size: 100` và `track_total_hits: 1000` có thể trả 100 hit nhưng chỉ báo tổng cận dưới nếu số hit vượt ngưỡng.

## 4. _score và max_score: điểm relevance

`_score` là điểm Elasticsearch dùng để xếp hạng hit theo mức độ phù hợp với query. Với truy vấn full-text như `match`, score có thể phụ thuộc BM25, term frequency, độ hiếm của term, độ dài field và boost.

Ví dụ:

~~~json
{
  "hits": {
    "max_score": 4.82,
    "hits": [
      {
        "_id": "p-1001",
        "_score": 4.82
      },
      {
        "_id": "p-1002",
        "_score": 2.31
      }
    ]
  }
}
~~~

Trong ví dụ này, `p-1001` có điểm cao hơn `p-1002` đối với query đang chạy. `_score` là **điểm xếp hạng**, không phải xác suất, phần trăm đúng hoặc điểm đánh giá tuyệt đối.

### 4.1. Khi nào _score có giá trị?

Nếu không khai báo sort, Search API thường sắp xếp theo `_score` giảm dần. Các query trong query context như `match`, `multi_match`, `must` và `should` có thể đóng góp vào score.

Các điều kiện nằm trong filter context như `bool.filter` và `must_not` chỉ quyết định document được giữ lại hay không; chúng không đóng góp điểm relevance.

Ví dụ:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Ở đây, query `match` có thể quyết định thứ tự relevance; category và stock chỉ giới hạn tập document.

### 4.2. Khi _score có thể là null?

Nếu request sort theo field:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Elasticsearch có thể không tính score vì thứ tự kết quả được quyết định bởi `price`. Khi đó `_score` của hit và `max_score` có thể là `null`.

Nếu muốn sort theo field nhưng vẫn yêu cầu tính score để đọc hoặc dùng ở nơi khác trong response, bật:

~~~json
{
  "track_scores": true,
  "sort": [
    { "price": "asc" }
  ]
}
~~~

`track_scores: true` yêu cầu tính và trả score; nó **không thay đổi thứ tự sort**. Kết quả vẫn được sắp theo `price` trước. Nếu muốn `_score` là tiêu chí phụ, phải khai báo thêm `_score` trong danh sách sort theo đúng thứ tự ưu tiên.

### 4.3. max_score không phải điểm tối đa của toàn index

`hits.max_score` biểu thị điểm cao nhất trong các hit của response hiện tại khi score được tính. Nó không phải:

- Điểm tối đa lý thuyết của Elasticsearch.
- Điểm cao nhất của mọi document trong index.
- Một ngưỡng relevance cố định có thể dùng để so sánh mọi query.
- Xác suất document phù hợp.

Nếu `hits.hits` rỗng hoặc score không được tính, `max_score` có thể là `null`.

### 4.4. Không so sánh score giữa các query độc lập

Một document có `_score: 5.2` trong query A không nhất thiết phù hợp hơn document có `_score: 3.7` trong query B. Thống kê term, field, boost, analyzer, similarity và tập document khác nhau có thể làm thang điểm thay đổi.

Nếu cần đánh giá chất lượng ranking, dùng tập truy vấn kiểm thử và relevance judgments, đo các chỉ số như precision/recall hoặc NDCG; không đặt một ngưỡng score chung mà không hiệu chỉnh.

## 5. took: thời gian Elasticsearch xử lý search

Trường `took` có đơn vị **millisecond**:

~~~json
{
  "took": 18
}
~~~

Nó biểu thị thời gian Elasticsearch thực hiện search request trong cluster, từ lúc request được nhận đến khi response sẵn sàng gửi đi theo cách đo của Elasticsearch. Đây không phải toàn bộ thời gian mà người dùng trải nghiệm ở trình duyệt.

Thời gian đầu cuối của ứng dụng còn có thể gồm:

- Thời gian client chờ connection pool.
- Độ trễ mạng giữa ứng dụng và cluster.
- Thời gian gateway/proxy.
- Thời gian ứng dụng xây query và serialize request.
- Thời gian deserialize response và xử lý kết quả.
- Thời gian render UI.

Vì vậy, `took: 18` không có nghĩa người dùng chắc chắn nhận được kết quả trong 18 ms.

### 5.1. took không phải tổng thời gian cộng từng shard

Các shard có thể xử lý song song. `took` là thời gian của search request theo góc nhìn điều phối, không phải phép cộng đơn giản thời gian của mọi shard. Một shard chậm có thể ảnh hưởng thời gian hoàn tất chung; nhiều shard chạy song song không đồng nghĩa `took` bằng tổng các thời gian riêng lẻ.

### 5.2. Đo cả server time và client latency

Ứng dụng nên ghi nhận ít nhất hai số:

| Metric | Nguồn | Mục đích |
| --- | --- | --- |
| Elasticsearch `took` | Search response | Quan sát thời gian xử lý trong cluster |
| Client elapsed time | Đồng hồ monotonic ở ứng dụng | Đo thời gian end-to-end mà service chờ |

Ví dụ:

~~~text
client_elapsed_ms = 74
elasticsearch_took_ms = 18
~~~

Khoảng chênh không thể tự động quy về một nguyên nhân duy nhất, nhưng giúp xác định có đáng điều tra connection pool, mạng, gateway hoặc xử lý ứng dụng hay không.

### 5.3. Dùng took để theo dõi xu hướng

Một response đơn lẻ không đủ để kết luận cluster nhanh hay chậm. Nên theo dõi:

- p50, p95, p99 của `took`.
- p50, p95, p99 của client elapsed time.
- Query profile/endpoint và kích thước request.
- Số shard thành công/thất bại.
- `timed_out`, 429/503 và tỷ lệ lỗi.
- CPU, heap, GC, thread pool queue/rejected và I/O.

Không chỉ lấy trung bình; một số request rất chậm có thể bị che khuất bởi nhiều request nhanh.

## 6. _shards: shard nào thành công hoặc thất bại?

Elasticsearch phân phối search tới các shard liên quan. Phần `_shards` cho biết tình trạng thực thi:

~~~json
{
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1
  }
}
~~~

| Trường | Ý nghĩa |
| --- | --- |
| `total` | Số shard được nhắm tới trong search request |
| `successful` | Số shard hoàn thành thành công |
| `skipped` | Số shard được bỏ qua nhờ tối ưu pre-filtering hoặc cơ chế phù hợp |
| `failed` | Số shard thất bại |

`skipped` không đồng nghĩa với lỗi. Elasticsearch có thể xác định trước một shard không thể chứa kết quả phù hợp và bỏ qua nó. Ngược lại, `failed > 0` là tín hiệu cần xem chi tiết.

### 6.1. Chi tiết shard failure

Khi shard thất bại, response có thể chứa mảng `failures`:

~~~json
{
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "products",
        "node": "node-data-03",
        "reason": {
          "type": "query_shard_exception",
          "reason": "failed to create query"
        },
        "status": "400"
      }
    ]
  }
}
~~~

Đây là ví dụ rút gọn. Failure thực tế có thể chứa `index_uuid`, `node`, `status`, `reason.caused_by` và thông tin khác.

Khi debug, ghi nhận:

- Index nào có shard lỗi.
- Số shard và node liên quan.
- HTTP status hoặc loại exception.
- `reason.type`, `reason.reason` và `caused_by` nếu có.
- Query/request ID tương ứng để đối chiếu log.

Không nên chỉ ghi một thông báo chung “Elasticsearch search failed” rồi bỏ chi tiết shard; thông tin này thường là đầu mối để phân biệt lỗi mapping/query, node unavailable, circuit breaker hoặc timeout.

### 6.2. Shard failure có thể xảy ra dù có hit

Search có thể trả một phần kết quả từ các shard thành công trong khi shard khác thất bại, nếu partial results được cho phép. Khi đó:

- `hits.hits` có thể chứa document.
- `hits.total` có thể chỉ phản ánh phần shard đã hoàn thành.
- `_shards.failed` lớn hơn 0.
- Mảng `_shards.failures` mô tả shard lỗi.

Không được diễn giải kết quả đó như kết quả đầy đủ của toàn index. Với nghiệp vụ báo cáo, thanh toán hoặc quyết định cần dữ liệu toàn vẹn, partial results có thể không được chấp nhận.

## 7. Partial results và allow_partial_search_results

Search API có tham số `allow_partial_search_results` để kiểm soát việc trả kết quả một phần khi shard không sẵn sàng hoặc gặp lỗi:

~~~http
GET /products/_search?allow_partial_search_results=true
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Khi cho phép partial results, Elasticsearch có thể trả response chứa các hit từ shard thành công và thông tin lỗi trong `_shards`.

Nếu request đặt:

~~~http
GET /products/_search?allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

thì search request có thể thất bại thay vì trả kết quả một phần khi không thể thực hiện đầy đủ theo chính sách. Hãy kiểm tra HTTP status và error body ở client; không giả định luôn có `hits` để đọc.

Giá trị mặc định thường cho phép partial search results, nhưng có thể được điều chỉnh bởi cấu hình cluster hoặc tham số request. Ứng dụng cần chọn chính sách theo nghiệp vụ thay vì phụ thuộc mặc định.

### 7.1. Khi nào chấp nhận partial results?

| Use case | Partial results |
| --- | --- |
| Autocomplete/gợi ý nhanh | Có thể chấp nhận nếu UI thể hiện đây là kết quả best-effort |
| Search sản phẩm tương tác | Tùy yêu cầu; cần hiển thị trạng thái nếu thiếu shard |
| Dashboard phân tích | Thường phải cảnh báo hoặc không hiển thị như số liệu đầy đủ |
| Đối soát, báo cáo tài chính, kiểm tra tuân thủ | Thường không chấp nhận kết quả thiếu |
| Tìm document theo ID ở một index cụ thể | Xem xét semantics của API đọc; không áp dụng máy móc chính sách Search |

Nếu chấp nhận partial results, API của ứng dụng nên đưa trạng thái rõ ràng như `complete: false` hoặc `partial: true` cùng thông tin lỗi đã chuẩn hóa. Không để người dùng nghĩ số lượng/bucket là đầy đủ.

### 7.2. Partial results không chỉ do shard failure

Có những tín hiệu khác cũng làm response không đầy đủ:

- `timed_out: true`: search đã vượt thời gian cho phép và có thể dừng trước khi hoàn tất.
- `_shards.failed > 0`: một hoặc nhiều shard thất bại.
- `terminated_early: true`: query execution đã kết thúc sớm do `terminate_after`.
- `hits.total.relation: "gte"`: số hit chỉ là cận dưới, không phải tổng chính xác.
- `track_total_hits: false`: tổng hit không được theo dõi.

Các tín hiệu này có ý nghĩa khác nhau. Không gộp chúng thành một trạng thái “search success” duy nhất.

## 8. timed_out và terminated_early

### 8.1. timed_out

Ví dụ response:

~~~json
{
  "took": 2000,
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 5,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  }
}
~~~

Ví dụ này minh họa rằng `timed_out: true` có thể xuất hiện dù `failed` bằng 0. Timeout không đồng nghĩa một shard đã báo lỗi dạng exception; search có thể đã bị dừng theo deadline trong quá trình xử lý.

Ứng dụng cần quyết định:

- Nếu yêu cầu kết quả đầy đủ: đánh dấu request chưa hoàn tất và trả lỗi/thông báo phù hợp.
- Nếu chấp nhận best-effort: trả trạng thái partial, không tuyên bố tổng chính xác.
- Ghi nhận timeout theo endpoint và query profile để điều tra.

### 8.2. terminate_after và terminated_early

Tham số `terminate_after` giới hạn số document được thu thập cho mỗi shard trước khi dừng sớm:

~~~http
GET /products/_search?terminate_after=1000
Content-Type: application/json

{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Nếu query dừng sớm theo giới hạn này, response có thể có:

~~~json
{
  "terminated_early": true
}
~~~

Đây là cơ chế tối ưu có chủ đích cho một số use case, nhưng không phù hợp khi cần toàn bộ kết quả hoặc tổng số chính xác. Hãy kiểm tra `terminated_early` và không trình bày dữ liệu như đã quét hết mọi document.

## 9. Đọc các trường response cùng nhau

Không nên xem từng trường riêng lẻ. Một số tổ hợp thường gặp:

| Tình huống | hits | total | _score | took | shards |
| --- | --- | --- | --- | --- | --- |
| Search đầy đủ, có relevance | Có thể có hit | `eq` nếu đếm chính xác | Có giá trị | Bình thường | `failed: 0` |
| Nhiều kết quả, total bị giới hạn | Có hit theo `size` | `gte` | Có giá trị nếu tính score | Bình thường | `failed: 0` |
| Sort theo field, không track score | Có hit | Tùy `track_total_hits` | Có thể `null` | Bình thường | `failed: 0` |
| Một shard thất bại nhưng cho phép partial | Có thể có hit | Có thể thiếu so với toàn index | Có thể có giá trị | Có thể tăng | `failed > 0` |
| Search timeout | Có thể có hit hoặc rỗng | Có thể là cận dưới | Có thể có hoặc không | Gần deadline | Có thể `failed: 0` |
| Không có document khớp | Rỗng | `0`, `eq` nếu đếm chính xác | `max_score: null` | Bình thường | `failed: 0` |
| Không theo dõi total | Có hit | Có thể không có `hits.total` | Theo query/sort | Bình thường | Theo thực thi |

### 9.1. Ví dụ: response đầy đủ

~~~json
{
  "took": 14,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 3.5,
    "hits": [
      {
        "_index": "products",
        "_id": "p-1",
        "_score": 3.5,
        "_source": { "name": "Tai nghe Bluetooth" }
      },
      {
        "_index": "products",
        "_id": "p-2",
        "_score": 2.1,
        "_source": { "name": "Tai nghe không dây" }
      }
    ]
  }
}
~~~

Diễn giải:

- Có hai document khớp chính xác theo `hits.total`.
- Trang hiện tại chứa cả hai document.
- Hit `p-1` có score cao hơn trong query này.
- Elasticsearch mất 14 ms theo `took`.
- Cả ba shard thành công; không có shard failure.

### 9.2. Ví dụ: partial results

~~~json
{
  "took": 35,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 1,
        "index": "products",
        "node": "node-data-02",
        "reason": {
          "type": "unavailable_shards_exception",
          "reason": "primary shard is not active"
        },
        "status": "503"
      }
    ]
  },
  "hits": {
    "total": {
      "value": 80,
      "relation": "eq"
    },
    "hits": [
      {
        "_index": "products",
        "_id": "p-1",
        "_score": 2.8,
        "_source": { "name": "Tai nghe Bluetooth" }
      }
    ]
  }
}
~~~

Response trên chỉ để minh họa cách đọc metadata; `hits.total` trong response partial không thể được xem là tổng của toàn index. Dù `relation` hiển thị `eq`, ứng dụng vẫn phải xem `_shards.failed`: tổng chính xác chỉ có ý nghĩa trong phạm vi shard thực sự tham gia thành công, không bảo đảm toàn tập dữ liệu.

### 9.3. Ví dụ: sort theo giá

~~~json
{
  "hits": {
    "max_score": null,
    "hits": [
      {
        "_id": "p-2",
        "_score": null,
        "sort": [890000]
      },
      {
        "_id": "p-1",
        "_score": null,
        "sort": [1290000]
      }
    ]
  }
}
~~~

Đây là kết quả hợp lệ khi sort theo giá và không yêu cầu track score. Không nên coi `_score: null` là lỗi truy vấn.

## 10. Xử lý response ở tầng ứng dụng

Một API backend nên chuẩn hóa Search response trước khi trả về UI. Có thể dùng cấu trúc như:

~~~json
{
  "items": [],
  "total": {
    "value": 1000,
    "relation": "gte"
  },
  "tookMs": 18,
  "complete": false,
  "timedOut": false,
  "shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1
  }
}
~~~

Đây là DTO của **ứng dụng**, không phải response nguyên bản của Elasticsearch. Nó giúp UI hiểu:

- `items`: hit đã được chuyển thành DTO.
- `total.value` và `total.relation`: số lượng chính xác hay cận dưới.
- `tookMs`: thời gian server Elasticsearch báo.
- `complete`: ứng dụng đánh giá kết quả có đầy đủ theo chính sách hay không.
- `timedOut`: search có timeout không.
- `shards`: thông tin tổng hợp shard đã được chuẩn hóa.

### 10.1. Quy tắc xác định complete

Một chính sách nghiêm ngặt có thể coi response đầy đủ khi:

~~~text
complete =
    timed_out == false
    AND terminated_early != true
    AND shards.failed == 0
    AND request-level response succeeded
~~~

`hits.total.relation = "gte"` hoặc `track_total_hits=false` không nhất thiết có nghĩa danh sách hit bị thiếu; nó chỉ cho biết tổng không chính xác. Ứng dụng nên tách hai trạng thái:

- **Completeness của tập hit trong request:** shard có lỗi, timeout hay kết thúc sớm không?
- **Độ chính xác của total:** `eq`, `gte` hay không được theo dõi?

Ví dụ, một response có tất cả shard thành công và 20 hit đầu trang, nhưng total là `gte 1000`, vẫn có thể là một trang kết quả hợp lệ; chỉ số tổng không chính xác.

### 10.2. Chuẩn hóa shard failure

Không nhất thiết phải gửi toàn bộ exception nội bộ xuống browser. Backend có thể trả:

~~~json
{
  "complete": false,
  "warnings": [
    {
      "code": "SEARCH_SHARD_FAILED",
      "index": "products",
      "shard": 1,
      "message": "Một phân vùng dữ liệu không thể tìm kiếm lúc này."
    }
  ]
}
~~~

Chi tiết exception, node name và stack trace nên được ghi trong log có kiểm soát để đội vận hành điều tra. Không đưa thông tin nội bộ nhạy cảm ra client công khai.

## 11. Tích hợp Java API Client

Với Elasticsearch Java API Client, kết quả Search thường được biểu diễn qua `SearchResponse<T>`, `HitsMetadata<T>` và `Hit<T>`. Ví dụ:

~~~java
SearchResponse<ProductDoc> response = client.search(
    s -> s
        .index("products-results-lab")
        .query(q -> q.match(m -> m
            .field("name")
            .query("tai nghe bluetooth")
        ))
        .size(10),
    ProductDoc.class
);

long tookMs = response.took();
boolean timedOut = response.timedOut();

var hits = response.hits();
var total = hits.total();

if (total != null) {
    long totalValue = total.value();
    String totalRelation = total.relation().toString();
    System.out.println("total=" + totalValue + " relation=" + totalRelation);
}

for (var hit : hits.hits()) {
    String id = hit.id();
    Float score = hit.score();
    ProductDoc source = hit.source();

    System.out.println("id=" + id + ", score=" + score + ", product=" + source);
}

var shardStats = response.shards();
int failedShards = shardStats.failed();

if (failedShards > 0) {
    for (var failure : shardStats.failures()) {
        System.err.println(
            "index=" + failure.index()
                + ", shard=" + failure.shard()
                + ", reason=" + failure.reason().reason()
        );
    }
}
~~~

Ví dụ minh họa kiểu API của Java API Client hiện đại; import và chi tiết model có thể thay đổi theo phiên bản. Khi nâng phiên bản client, kiểm tra lại chữ ký `SearchResponse`, `ShardStatistics` và `ShardFailure`.

Điểm cần chú ý:

- `total` có thể null nếu request không theo dõi tổng.
- `score` có thể null nếu request không tính score.
- `source` có thể null nếu source bị tắt hoặc không trả.
- Phải kiểm tra `timedOut()` và `shards().failed()` trước khi coi kết quả là đầy đủ.
- Nếu request-level search thất bại, client có thể ném exception thay vì trả `SearchResponse`; cần xử lý cả hai nhánh.

### 11.1. Đo client elapsed time

Java có thể dùng `System.nanoTime()` để đo thời gian trôi qua:

~~~java
long startedAt = System.nanoTime();

SearchResponse<ProductDoc> response = client.search(
    s -> s.index("products-results-lab").size(10),
    ProductDoc.class
);

long clientElapsedMs =
    (System.nanoTime() - startedAt) / 1_000_000;

long elasticsearchTookMs = response.took();

System.out.println("clientElapsedMs=" + clientElapsedMs);
System.out.println("elasticsearchTookMs=" + elasticsearchTookMs);
~~~

Đoạn code rút gọn bỏ qua phần query builder; trong ứng dụng thật, hãy ghi cả exception, timeout client và cancellation.

## 12. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp abstraction `SearchHits<T>` và `SearchHit<T>` để đọc kết quả:

~~~java
SearchHits<ProductDoc> searchHits =
    operations.search(query, ProductDoc.class);

long totalHits = searchHits.getTotalHits();
float maxScore = searchHits.getMaxScore();

for (SearchHit<ProductDoc> hit : searchHits.getSearchHits()) {
    String id = hit.getId();
    float score = hit.getScore();
    ProductDoc content = hit.getContent();
}
~~~

Các phương thức cụ thể và metadata được expose có thể khác theo phiên bản Spring Data Elasticsearch. `SearchHits` thường giúp đọc tổng hit, max score và danh sách hit; nếu cần toàn bộ chi tiết raw như `took`, shard failure, timeout hoặc response metadata mới của Elasticsearch, có thể cần dùng Elasticsearch Java API Client trực tiếp hoặc extension phù hợp của phiên bản.

**Không giả định abstraction nào cũng giữ nguyên mọi trường trong REST response.** Nếu nghiệp vụ cần phát hiện partial results, hãy xác minh Search API metadata có sẵn trong phiên bản Spring Data đang sử dụng và thiết kế lớp adapter phù hợp.

## 13. Các lỗi thường gặp khi đọc Search response

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `hits.hits.length` làm tổng kết quả | Chỉ đếm số hit trong trang hiện tại | Đọc `hits.total` và `relation` |
| Hiển thị `gte 10000` thành đúng 10.000 | Báo sai số lượng | Hiển thị “ít nhất 10.000” |
| Giả định `hits.total` luôn có | Lỗi khi `track_total_hits=false` hoặc API/version khác | Kiểm tra null/shape và relation |
| Nghĩ `_score` là phần trăm | Diễn giải sai relevance | Xem score là thước đo xếp hạng |
| Coi `_score: null` là lỗi | Báo lỗi sai khi sort theo field | Bật `track_scores` nếu cần score |
| So sánh score của hai query khác nhau | Ranking không có cùng thang đo | Đánh giá trên cùng query/test set |
| Dùng `took` làm client latency | Đo thiếu network/app overhead | Đo thêm elapsed time ở client |
| Chỉ đọc `took`, bỏ qua timeout | Có thể dùng kết quả chưa hoàn tất | Kiểm tra `timed_out` |
| Bỏ qua `_shards.failed` | Hiển thị partial results như đầy đủ | Đọc `failures[]`, đặt chính sách partial |
| Coi `skipped` là lỗi | Báo cảnh báo sai | Phân biệt skipped và failed |
| Thấy `failed=0` rồi kết luận đầy đủ | Có thể còn timeout hoặc terminated early | Kiểm tra mọi tín hiệu completeness |
| Chỉ bắt exception, bỏ qua partial response | Không phát hiện shard lỗi trong HTTP 200 | Kiểm tra response metadata |
| Gửi nguyên shard/node exception ra UI | Lộ chi tiết hạ tầng | Chuẩn hóa warning và giữ chi tiết trong log |

## 14. Lab: đọc và diễn giải kết quả Search API

Tạo index thử nghiệm:

~~~http
PUT /products-results-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Thêm dữ liệu:

~~~http
POST /products-results-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1290000,"status":"active"}
{"index":{"_id":"p-2"}}
{"name":"Tai nghe Bluetooth","category":"audio","price":890000,"status":"active"}
{"index":{"_id":"p-3"}}
{"name":"Bàn phím không dây","category":"accessory","price":890000,"status":"active"}
~~~

### Bước 1. Đọc hits, total và score

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 10,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

Quan sát:

- `hits.total.value`: tổng hit chính xác.
- `hits.total.relation`: phải là `eq` nếu đếm chính xác.
- `hits.hits`: số document thực tế trong trang.
- `_score`: điểm của từng hit.
- `max_score`: điểm cao nhất trong trang.

### Bước 2. Thử giới hạn total

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": 1,
  "size": 10,
  "query": {
    "match_all": {}
  }
}
~~~

Với ba document lab, tổng vẫn có thể được đếm chính xác là 3 vì chưa vượt ngưỡng. Để quan sát `relation: "gte"`, hãy dùng index thử nghiệm có nhiều document hơn ngưỡng đã chọn hoặc đặt ngưỡng nhỏ hơn số document khớp.

### Bước 3. Tắt theo dõi total

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": false,
  "size": 10,
  "query": {
    "match_all": {}
  }
}
~~~

Quan sát response và cách client xử lý khi không có tổng hit được theo dõi. UI vẫn có thể hiển thị các hit của trang hiện tại, nhưng không được tự suy ra tổng từ độ dài mảng.

### Bước 4. Sort theo field và theo dõi score

Không bật `track_scores`:

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

So sánh với:

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_scores": true,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Thứ tự vẫn theo giá tăng dần; request thứ hai yêu cầu Elasticsearch tính score để trả về.

### Bước 5. Đọc took và shard stats

Chạy cùng một query nhiều lần, ghi lại `took`, `_shards.total`, `successful`, `skipped`, `failed`. Không suy ra cluster ổn định chỉ từ một lần chạy; quan sát nhiều lần và so sánh với client elapsed time.

### Bước 6. Kiểm tra timeout/partial policy

Trong môi trường lab có workload đủ nặng, thử timeout ngắn và quan sát `timed_out`. Không cố tình làm hỏng shard production để tạo failure. Dùng response mẫu ở phần 9.2 để luyện cách đọc `_shards.failures`.

## 15. Bài tập tự kiểm tra

1. Vì sao `hits.hits.length = 10` không có nghĩa query chỉ tìm được 10 document?
2. Phân biệt `hits.total.value` và `hits.total.relation`. `gte` có ý nghĩa gì với UI?
3. `track_total_hits: true`, `false` và `1000` khác nhau thế nào?
4. Khi nào `_score` có thể là `null` dù query `match` hợp lệ?
5. `track_scores: true` có thay đổi thứ tự sort theo `price` không?
6. Vì sao không thể so sánh trực tiếp `_score` của hai query độc lập?
7. `took` khác client elapsed time ở những thành phần nào?
8. Phân biệt `_shards.skipped` và `_shards.failed`.
9. Một response HTTP 200 có `failed: 1` và vẫn có hits. Ứng dụng có thể kết luận gì, và không thể kết luận gì?
10. Vì sao `timed_out: true` vẫn cần được xử lý ngay cả khi `_shards.failed = 0`?
11. `terminated_early: true` ảnh hưởng thế nào đến việc diễn giải tổng kết quả?
12. Thiết kế DTO ứng dụng để phân biệt completeness của hit list với độ chính xác của total.

## 16. Tổng kết

Khi đọc Search response, hãy xem đồng thời **`hits.hits`, `hits.total`, `_score`, `max_score`, `took`, `timed_out` và `_shards`**. `hits.hits` là trang hiện tại; `hits.total` có thể chính xác (`eq`), chỉ là cận dưới (`gte`) hoặc không được theo dõi. `_score` là điểm relevance, có thể null khi không tính score; `took` là thời gian Elasticsearch xử lý, không phải latency đầu cuối của ứng dụng.

`_shards.failed`, mảng `failures`, `timed_out` và `terminated_early` cho biết response có thể chưa đầy đủ. HTTP 200 không tự bảo đảm tất cả shard thành công. Hãy đặt chính sách partial results theo nghiệp vụ, chuẩn hóa metadata trong API backend và log đủ thông tin để vận hành.

Khi ứng dụng đọc đúng những trường này, nó có thể hiển thị số lượng kết quả trung thực, giải thích relevance hợp lý, theo dõi hiệu năng và tránh đưa dữ liệu thiếu thành kết quả hoàn chỉnh. Đây là nền tảng cho phân trang, aggregation và các ứng dụng tìm kiếm Elasticsearch đáng tin cậy.

### Tài liệu tham khảo

- [Elasticsearch – Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elasticsearch – Search response](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-search)
- [Elasticsearch – Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch Java API Client – Search](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching)
- [Spring Data Elasticsearch – Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
