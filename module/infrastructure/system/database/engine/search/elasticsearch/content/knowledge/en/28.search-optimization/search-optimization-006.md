# Giới hạn phân trang sâu, số bucket và số lượng kết quả

**Chương:** Tối ưu tìm kiếm  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Kiểm soát số hit trả về, tổng số hit và số bucket aggregation; hiểu chi phí của from/size; dùng search_after kết hợp Point in Time (PIT) cho phân trang sâu ổn định; chọn Scroll cho batch export; giới hạn terms/date histogram/top_hits; dùng composite aggregation để duyệt bucket theo trang; tích hợp các kỹ thuật này vào Java/Spring Data Elasticsearch.

## 1. Vì sao phải giới hạn kết quả tìm kiếm?

Một API tìm kiếm có thể trả về hàng triệu document phù hợp. Nếu ứng dụng cố lấy tất cả trong một request hoặc cho phép client tùy ý yêu cầu trang rất sâu, Elasticsearch phải thực hiện nhiều công việc hơn mức cần thiết:

- Mỗi shard phải thu thập và giữ nhiều hit ứng viên để phục vụ offset lớn.
- Coordinator node phải nhận, hợp nhất và sắp xếp kết quả từ các shard.
- Aggregation có thể tạo ra hàng nghìn hoặc hàng triệu bucket trung gian.
- top_hits có thể trả thêm nhiều document cho từng bucket.
- Tính tổng hit chính xác có thể yêu cầu kiểm tra nhiều document hơn.
- Response lớn làm tăng network, heap, serialization và latency phía ứng dụng.

Vấn đề không chỉ là response JSON lớn. Chi phí còn xuất hiện ở shard, coordinator, heap, CPU, network và thời gian giữ search context.

Bài này tập trung vào ba loại giới hạn cần thiết kế riêng:

1. **Số hit:** số document thực tế trả về trong `hits.hits`.
2. **Tổng số hit:** số document khớp query được báo trong `hits.total`.
3. **Số bucket:** số nhóm aggregation được tạo và trả về.

Ba con số này không giống nhau. Ví dụ một request có thể trả 20 hit, báo tổng số hit là ít nhất 10.000 và tạo 500 bucket aggregation.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao from/size trở nên đắt khi offset lớn.
- Hiểu và cấu hình index.max_result_window.
- Dùng search_after với sort ổn định và PIT.
- Phân biệt PIT pagination với Scroll.
- Chọn track_total_hits theo yêu cầu UI và nghiệp vụ.
- Dùng Count API khi chỉ cần số lượng document.
- Hiểu giới hạn search.max_buckets và index.max_inner_result_window.
- Kiểm soát terms, date_histogram, cardinality, composite và top_hits.
- Tránh tạo bucket không giới hạn hoặc response quá lớn.
- Đọc kết quả, lỗi và số liệu quan sát để điều chỉnh.
- Tích hợp phân trang và aggregation có giới hạn trong Java/Spring Data Elasticsearch.

## 2. Phân biệt hit, total hits và bucket

| Thành phần | Nằm ở đâu | Ý nghĩa | Điều khiển bởi |
|---|---|---|---|
| Returned hits | hits.hits | Document thực sự có trong response | size, from, search_after |
| Total hits | hits.total | Số document khớp query hoặc cận dưới | track_total_hits |
| Aggregation buckets | aggregations | Nhóm kết quả thống kê | size, shard_size, composite size, search.max_buckets |
| Inner hits | hits.hits[].inner_hits | Document con hoặc kết quả lồng nhau | inner_hits size/from, index.max_inner_result_window |
| top_hits | Bucket aggregation | Hit chi tiết trong mỗi bucket | top_hits size/from |

Ví dụ response:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": [
      {
        "_id": "product-1",
        "_source": {
          "name": "Keyboard"
        }
      }
    ]
  },
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "keyboard",
          "doc_count": 1200
        }
      ]
    }
  }
}
~~~

Trong response này:
- Một hit được trả về trong ví dụ rút gọn.
- Tổng số hit ít nhất là 10.000 vì relation là gte.
- Aggregation có một bucket trong phần response được minh họa.

Không dùng size để suy ra tổng số document khớp query. Cũng không coi số bucket là số document.

## 3. from/size: phân trang thông thường

from/size phù hợp với giao diện có số trang nhỏ, chẳng hạn trang đầu, trang 2 hoặc trang 5.

### 3.1. Request cơ bản

~~~http
POST /products/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  },
  "sort": [
    {
      "created_at": "desc"
    }
  ]
}
~~~

- from là số hit bỏ qua ở đầu kết quả.
- size là số hit cần trả về.
- Trang đầu dùng from = 0.
- Trang thứ hai với 20 hit/trang dùng from = 20.
- Trang thứ ba dùng from = 40.

### 3.2. Chi phí tăng theo offset

Khi yêu cầu from = 9900 và size = 100, Elasticsearch phải xử lý đủ số hit cần thiết để bỏ qua 9.900 kết quả đầu và giữ 100 kết quả tiếp theo.

Trong cluster nhiều shard, mỗi shard cần gửi các ứng viên phù hợp cho coordinator để hợp nhất. Vì vậy, chi phí tăng theo from + size và số shard tham gia.

Ví dụ trang thứ 501 với 20 hit/trang:

~~~http
POST /products/_search
{
  "from": 10000,
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

Request này vượt giới hạn mặc định của nhiều index.

### 3.3. index.max_result_window

Elasticsearch mặc định giới hạn from + size ở 10.000 hit qua setting `index.max_result_window`.

Ví dụ:
- from = 0, size = 20: tổng window 20.
- from = 9.980, size = 20: tổng window 10.000.
- from = 10.000, size = 20: tổng window 10.020, vượt mặc định.

Có thể xem setting:

~~~http
GET /products/_settings?filter_path=*.settings.index.max_result_window
~~~

Có thể thay đổi setting:

~~~http
PUT /products/_settings
{
  "index": {
    "max_result_window": 10000
  }
}
~~~

Không tăng giới hạn chỉ để cho phép UI nhảy tới trang rất sâu. Tăng max_result_window làm tăng lượng dữ liệu shard phải thu thập và giữ trong bộ nhớ. Nếu use case cần duyệt toàn bộ tập kết quả, hãy chọn search_after hoặc Scroll.

### 3.4. Khi nào from/size phù hợp?

Dùng from/size khi:
- Tập kết quả có giới hạn.
- Người dùng chỉ xem các trang đầu.
- Cần nhảy trực tiếp tới trang số nhỏ.
- Sort và query không tạo response quá lớn.
- Tổng window vẫn nằm trong giới hạn index.

Không nên dùng from/size để export hàng triệu document hoặc làm backend cho một crawler cần duyệt toàn bộ kết quả.

### 3.5. Phân trang theo trang số và cursor

Giao diện số trang thuận tiện cho tập dữ liệu nhỏ. Cursor pagination phù hợp hơn khi dữ liệu lớn hoặc thay đổi liên tục.

| Kiểu phân trang | Request tiếp theo | Điểm mạnh | Giới hạn |
|---|---|---|---|
| from/size | Gửi số offset | Dễ hiểu, nhảy trang nhỏ | Offset sâu đắt |
| search_after | Gửi sort values của hit cuối | Không phải bỏ qua toàn bộ offset | Cần sort ổn định, không nhảy tùy ý tới trang |
| PIT + search_after | Gửi PIT ID và sort values | Snapshot nhất quán giữa các trang | Phải quản lý PIT lifecycle |
| Scroll | Gửi scroll ID | Duyệt batch lớn | Giữ search context, không phù hợp UI tương tác |

## 4. search_after: phân trang sâu bằng cursor

search_after không yêu cầu Elasticsearch bỏ qua hàng nghìn hit đầu. Thay vào đó, client gửi giá trị sort của hit cuối trang trước để lấy các hit tiếp theo.

### 4.1. Yêu cầu sort ổn định

search_after cần một sort order xác định. Nếu nhiều document có cùng giá trị sort, hãy thêm tie-breaker duy nhất hoặc dùng PIT để có tie-breaker nội bộ ổn định.

Không nên sort chỉ theo created_at nếu nhiều document có cùng timestamp mà không có tie-breaker. Thứ tự giữa các document đồng hạng có thể thay đổi giữa request.

Ví dụ sort theo timestamp và document key:

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

product_id cần có mapping keyword và giá trị duy nhất trong phạm vi tập kết quả. Không mặc định sort trực tiếp theo _id; _id không có doc values và không được thiết kế làm field sort thông thường.

### 4.2. Lấy sort values của hit cuối

Mỗi hit có trường sort nếu request có sort. Ví dụ:

~~~json
{
  "_id": "product-020",
  "sort": [
    1795939200000,
    "SKU-1020"
  ],
  "_source": {
    "product_id": "SKU-1020",
    "name": "Wireless Keyboard"
  }
}
~~~

Client lưu chính xác mảng sort của hit cuối cùng. Trang sau gửi mảng này qua search_after.

### 4.3. Request trang tiếp theo

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    1795939200000,
    "SKU-1020"
  ]
}
~~~

Giá trị search_after phải khớp đúng thứ tự và kiểu của sort array. Không tự tính timestamp, không lấy giá trị _source thay cho sort value và không bỏ mất tie-breaker.

### 4.4. search_after không dùng offset

Khi dùng search_after:
- Giữ from ở mặc định 0 hoặc không gửi.
- Không kết hợp với Scroll.
- Dùng cùng query và sort cho mọi trang.
- Chỉ thay search_after bằng sort values của hit cuối trang trước.
- Nếu sort hoặc query thay đổi, cursor cũ không còn ý nghĩa.

search_after phù hợp khi người dùng đi tuần tự qua các trang tiếp theo. Nó không hỗ trợ nhảy thẳng tới trang 500 như offset pagination.

## 5. PIT + search_after: giữ snapshot ổn định

search_after không có PIT có thể gặp duplicate hoặc bỏ sót khi index thay đổi giữa các request. Ví dụ một document mới được chèn hoặc timestamp của document khác thay đổi, vị trí sort có thể dịch chuyển.

**Point in Time (PIT)** tạo một view ổn định của index trong một khoảng thời gian. Kết hợp PIT với search_after giúp các trang tiếp theo đọc cùng một snapshot logic.

### 5.1. Mở PIT

~~~http
POST /products/_pit?keep_alive=2m
~~~

Response trả về PIT ID:

~~~json
{
  "id": "46ToAw..."
}
~~~

keep_alive là thời gian Elasticsearch giữ PIT sau hoạt động gần nhất. Chọn khoảng vừa đủ cho tốc độ duyệt dữ liệu; không mở PIT trong thời gian dài không cần thiết.

### 5.2. Trang đầu với PIT

~~~http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "46ToAw...",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "track_total_hits": false
}
~~~

Khi dùng PIT, Elasticsearch cung cấp tie-breaker nội bộ _shard_doc nếu sort chưa có. Có thể dùng _shard_doc rõ ràng như ví dụ để xác định thứ tự trong snapshot. Đây là thứ tự kỹ thuật trong PIT, không phải thứ tự nghiệp vụ.

### 5.3. Trang tiếp theo

Giả sử hit cuối trang trước trả sort:

~~~json
{
  "sort": [
    1795939200000,
    4294967298
  ]
}
~~~

Gửi tiếp:

~~~http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "46ToAw...",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "search_after": [
    1795939200000,
    4294967298
  ],
  "track_total_hits": false
}
~~~

Giá trị search_after phải được copy nguyên vẹn từ sort của hit cuối. Không tạo cursor bằng cách tăng timestamp hoặc cộng một vào _shard_doc.

### 5.4. Dùng PIT ID mới nhất

Search response có thể trả PIT ID mới. Nếu response có pit_id, client nên tiếp tục dùng ID mới nhất trong các request kế tiếp. Đồng thời gia hạn keep_alive trong mỗi request khi cần tiếp tục duyệt.

Thiết kế cursor phía ứng dụng nên giữ:
- PIT ID mới nhất.
- Sort values của hit cuối.
- Phiên bản query/sort hoặc token được ký.
- Thời điểm hết hạn.

Không gửi PIT ID và sort values cho client không tin cậy mà không kiểm tra quyền và phạm vi query.

### 5.5. Đóng PIT

Khi hoàn tất hoặc người dùng dừng phiên, đóng PIT:

~~~http
DELETE /_pit
{
  "id": "46ToAw..."
}
~~~

PIT tự hết hạn sau keep_alive nếu client không gia hạn. Tuy vậy, nên đóng chủ động để giải phóng search context sớm.

### 5.6. Lưu ý khi dùng PIT

- PIT giữ tham chiếu tới các segment cần thiết; refresh/merge có thể làm tài nguyên cũ phải tồn tại lâu hơn.
- Quá nhiều PIT sống lâu có thể làm tăng file handles, disk và memory pressure.
- PIT không phải snapshot backup và không thay thế snapshot repository.
- Không dùng một PIT vô thời hạn cho mọi người dùng.
- Nếu query cần thay đổi, mở PIT mới và bắt đầu cursor mới.
- PIT có thể được mở trên index, alias hoặc data stream phù hợp với quyền truy cập.

## 6. Scroll: duyệt dữ liệu theo batch

Scroll giữ search context để lấy lần lượt các batch document từ một search ban đầu. Nó phù hợp với export, reindex hoặc batch processing lớn khi cần duyệt toàn bộ kết quả.

Scroll không được thiết kế cho phân trang UI tương tác:
- Search context được giữ trên cluster.
- Tài nguyên được giữ trong thời gian scroll.
- Kết quả đại diện cho search context ban đầu, không phải view cập nhật theo mỗi trang.
- Client phải quản lý scroll ID và đóng context.

### 6.1. Mở scroll

~~~http
POST /products/_search?scroll=1m
{
  "size": 1000,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-01-01T00:00:00Z"
      }
    }
  },
  "sort": [
    "_doc"
  ]
}
~~~

Sort theo _doc phù hợp khi cần duyệt nhanh theo thứ tự nội bộ và không cần business ordering.

### 6.2. Lấy batch tiếp theo

Response đầu tiên trả _scroll_id. Dùng ID đó để lấy batch kế:

~~~http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "DXF1ZXJ5..."
}
~~~

Tiếp tục cho tới khi hits.hits rỗng. Dùng scroll ID mới nhất được trả về nếu response cung cấp ID mới.

### 6.3. Đóng scroll context

~~~http
DELETE /_search/scroll
{
  "scroll_id": [
    "DXF1ZXJ5..."
  ]
}
~~~

Luôn đóng scroll khi hoàn tất, kể cả khi batch job thất bại hoặc bị hủy. Ở client, dùng finally/cleanup để tránh giữ context không cần thiết.

### 6.4. Chọn PIT hay Scroll?

| Use case | Lựa chọn |
|---|---|
| Người dùng bấm “trang tiếp theo” | PIT + search_after |
| Duyệt sâu kết quả với sort nghiệp vụ | PIT + search_after |
| Export hàng triệu document theo batch | Scroll hoặc PIT + search_after tùy workload |
| Reindex/batch scan cần thứ tự nội bộ | Scroll với _doc có thể phù hợp |
| Trang 1–5 của UI | from/size |
| Muốn nhảy thẳng trang 500 | from/size chỉ khi window còn nhỏ; nếu sâu, thiết kế lại UX/cursor |

Scroll vẫn được hỗ trợ cho batch use case. Với luồng mới cần pagination ổn định, PIT + search_after thường là lựa chọn linh hoạt hơn.

## 7. Giới hạn số hit và tổng số hit

### 7.1. size chỉ điều khiển số hit trả về

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Request trả tối đa 20 hit. Điều đó không có nghĩa chỉ có 20 document phù hợp.

### 7.2. track_total_hits

Elasticsearch mặc định có thể đếm chính xác tới ngưỡng 10.000 hit. Khi vượt ngưỡng, response có thể trả relation = gte để biểu thị tổng số thực tế lớn hơn hoặc bằng giá trị đã báo.

Các lựa chọn:

| Giá trị | Ý nghĩa | Khi dùng |
|---|---|---|
| false | Không yêu cầu total hits | UI không cần tổng số |
| true | Đếm chính xác mọi hit phù hợp | Báo cáo cần exact count |
| Số nguyên N | Đếm chính xác tới ngưỡng N | UI chỉ cần biết tới một mức |

Yêu cầu track_total_hits = true có thể làm mất một số tối ưu hóa thu thập top hit như Max WAND. Chỉ bật exact count khi nghiệp vụ thực sự cần con số chính xác.

Ví dụ không cần tổng số chính xác:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

Ví dụ cần exact total:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": true,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Ví dụ chỉ cần biết có ít nhất 1.000 kết quả:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": 1000,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

### 7.3. Đọc relation

Response có thể chứa:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  }
}
~~~

- relation = eq: value là tổng chính xác.
- relation = gte: value là cận dưới; số thực tế có thể lớn hơn.

Không hiển thị “10.000 kết quả chính xác” nếu relation là gte. UI nên hiển thị “10.000+ kết quả” hoặc chỉ hiển thị số trang phù hợp.

### 7.4. Exact count với Count API

Nếu chỉ cần số lượng document khớp query mà không cần hit, dùng Count API:

~~~http
POST /products/_count
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "range": {
            "price": {
              "gte": 100
            }
          }
        }
      ]
    }
  }
}
~~~

Count API trả số document phù hợp. Exact count vẫn có chi phí thực thi query; không nên gọi count đắt tiền cho mọi lần người dùng gõ một ký tự. Có thể cache hoặc tính bất đồng bộ nếu nghiệp vụ cho phép.

### 7.5. terminate_after

terminate_after giới hạn số document được thu thập trên mỗi shard trước khi query execution dừng sớm. Đây là giới hạn theo shard, không phải một giới hạn toàn cục chính xác cho toàn bộ cluster.

Ví dụ:

~~~http
POST /products/_search
{
  "size": 10,
  "terminate_after": 1000,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Khi query dừng sớm, response có thể có terminated_early = true. Không dùng kết quả này như exact total hoặc báo cáo thống kê chính xác. terminate_after cũng không thay thế size, track_total_hits hay search.max_buckets.

Vì giới hạn được áp dụng theo từng shard và query có thể dừng trước khi xử lý hết document phù hợp, không dùng terminate_after cho báo cáo cần aggregation hoặc thống kê đầy đủ.

## 8. Giới hạn aggregation buckets

Aggregation có thể tạo nhiều bucket. Một request terms theo user_id với hàng triệu giá trị duy nhất có thể tiêu tốn bộ nhớ lớn ngay cả khi response cuối cùng không cần mọi bucket.

### 8.1. search.max_buckets

Cluster setting `search.max_buckets` giới hạn số bucket tối đa được phép trong một response. Giá trị mặc định là 65.536 bucket.

Khi vượt giới hạn, Elasticsearch có thể trả lỗi `too_many_buckets_exception`.

Có thể xem setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.max_buckets
~~~

Không nên tăng search.max_buckets như cách xử lý đầu tiên. Hãy giới hạn cardinality, khoảng thời gian, số bucket của từng aggregation hoặc chuyển sang composite pagination.

### 8.2. Bucket count có thể nhân lên qua aggregation lồng nhau

Ví dụ:
- 100 bucket category.
- Mỗi category có 30 bucket brand.
- Mỗi brand có 12 bucket month.

Số bucket con có thể tăng theo tích số lượng của các tầng. Một aggregation tree nhỏ về mặt JSON có thể tạo hàng chục nghìn bucket.

Khi thiết kế, tính ước lượng số bucket tối đa theo cấu trúc lồng nhau trước khi chạy trên production.

### 8.3. Terms aggregation: giới hạn size

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

size = 20 yêu cầu trả tối đa 20 bucket category. Đây là lựa chọn tốt cho dashboard hiển thị top categories.

Terms aggregation mặc định chỉ trả 10 bucket. Không bỏ size mặc định rồi giả định Elasticsearch sẽ trả toàn bộ giá trị duy nhất.

### 8.4. shard_size và độ chính xác của terms

Terms aggregation chạy phân tán:
1. Mỗi shard thu thập các bucket ứng viên.
2. Shard gửi ứng viên về coordinator.
3. Coordinator hợp nhất và chọn top bucket cuối.

shard_size điều khiển số bucket ứng viên mỗi shard gửi lên. Giá trị mặc định thường được tính từ size, xấp xỉ size × 1.5 + 10.

Tăng shard_size có thể cải thiện độ chính xác của top terms và doc_count khi dữ liệu phân bố lệch giữa shard, nhưng làm tăng memory và network. Nó không làm tăng số bucket cuối cùng mà size trả về.

Ví dụ:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "shard_size": 50,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

show_term_doc_count_error giúp quan sát sai số đếm trong trường hợp phù hợp. Nếu cần liệt kê toàn bộ giá trị cardinality cao, không tăng size vô hạn; hãy cân nhắc composite aggregation.

### 8.5. bucket_sort không giảm chi phí tạo bucket upstream

bucket_sort là pipeline aggregation chạy sau khi parent multi-bucket aggregation đã tạo bucket. Nó có thể sắp xếp hoặc cắt danh sách bucket trong response, nhưng không làm parent terms aggregation tạo ít bucket ứng viên hơn.

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 500
      },
      "aggs": {
        "top_20_only": {
          "bucket_sort": {
            "sort": [
              {
                "_count": {
                  "order": "desc"
                }
              }
            ],
            "size": 20
          }
        }
      }
    }
  }
}
~~~

Ví dụ này vẫn tạo tối đa 500 bucket ở parent rồi mới giữ 20 bucket trong output. Nếu mục tiêu là giảm số bucket và memory ngay từ đầu, hãy giới hạn terms size ở 20 hoặc dùng composite pagination cho toàn bộ key.

### 8.6. Terms order và độ chính xác

Terms aggregation phân tán có thể ước lượng doc_count cho bucket được chọn. Sắp xếp theo _count desc là trường hợp phổ biến, nhưng vẫn cần hiểu sai số phân tán.

Sắp xếp theo metric sub-aggregation hoặc _count asc có thể tạo kết quả khó dự đoán hoặc đắt hơn. Đối với use case cần liệt kê toàn bộ nhóm và đếm chính xác, composite aggregation hoặc quy trình xử lý chuyên biệt thường phù hợp hơn.

## 9. Composite aggregation: phân trang qua bucket

Composite aggregation cho phép duyệt tập bucket theo từng trang thay vì cố trả hàng trăm nghìn bucket trong một response.

### 9.1. Request trang đầu

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

size = 500 giới hạn số bucket trong một trang composite. Mỗi bucket có key kết hợp category và brand.

### 9.2. Dùng after_key

Response có thể chứa:

~~~json
{
  "aggregations": {
    "products_by_category": {
      "after_key": {
        "category": "keyboard",
        "brand": "vendor-z"
      },
      "buckets": [
        {
          "key": {
            "category": "keyboard",
            "brand": "vendor-a"
          },
          "doc_count": 120
        }
      ]
    }
  }
}
~~~

Client lấy chính after_key từ response và gửi vào request kế tiếp. Không tự dựng after_key từ bucket cuối; giá trị after_key do Elasticsearch trả mới là cursor cần dùng.

### 9.3. Request trang tiếp theo

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "composite": {
        "size": 500,
        "after": {
          "category": "keyboard",
          "brand": "vendor-z"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Lặp lại cho tới khi response không còn after_key hoặc không còn bucket.

### 9.4. Composite pagination và dữ liệu thay đổi

Nếu cần duyệt bucket nhất quán trong khi index vẫn thay đổi, cân nhắc giữ cùng một PIT trong các request aggregation nếu phiên bản và API hỗ trợ composite aggregation với PIT. Nếu không dùng snapshot, bucket có thể thay đổi giữa các trang do document được index/update/delete.

Giữ nguyên:
- Query/filter.
- Composite sources và thứ tự source.
- Size.
- PIT (nếu dùng).
- after_key do Elasticsearch trả.

### 9.5. Composite không thay thế mọi terms aggregation

| Nhu cầu | Nên dùng |
|---|---|
| Top 10 category | terms size 10 |
| Top 100 brand theo doc_count | terms có size/shard_size hợp lý |
| Duyệt tất cả cặp category + brand | composite |
| Duyệt bucket theo nhiều dimension | composite |
| Thống kê cardinality xấp xỉ | cardinality |
| Nhóm cố định vài trạng thái | filters aggregation |

Composite phù hợp với việc enumerate bucket theo trang, không nhất thiết là lựa chọn tốt nhất cho dashboard top-N cần xếp hạng theo metric phức tạp.

## 10. Kiểm soát date_histogram và bucket rỗng

Date histogram có thể tạo nhiều bucket theo khoảng thời gian. Nếu query 5 năm với interval 1 phút, số bucket có thể rất lớn.

### 10.1. Chọn calendar_interval hoặc fixed_interval phù hợp

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  },
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 1
      }
    }
  }
}
~~~

calendar_interval phù hợp đơn vị lịch như day, week, month. fixed_interval phù hợp khoảng thời gian cố định như 5m, 1h. Chọn interval theo độ phân giải dashboard, không theo độ chính xác timestamp đầu vào.

### 10.2. extended_bounds có thể tạo bucket rỗng

extended_bounds và min_doc_count = 0 có thể yêu cầu Elasticsearch trả cả các khoảng không có document. Điều này hữu ích cho biểu đồ liên tục, nhưng nếu range quá dài và interval quá nhỏ, bucket count tăng nhanh.

extended_bounds chỉ mở rộng phạm vi bucket được tạo; nó không thay thế query range để lọc document đầu vào. Nếu cần giới hạn dữ liệu được tính, hãy thêm range query riêng như ví dụ date_histogram ở mục trước.

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "fixed_interval": "1h",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-07T23:00:00Z"
    }
  }
}
~~~

Luôn giới hạn khoảng thời gian và tính số bucket dự kiến. Không dùng extended_bounds vô hạn hoặc nhận range không giới hạn từ client.

### 10.3. auto_date_histogram

auto_date_histogram có thể chọn interval phù hợp để tạo gần với số bucket mong muốn:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_over_time": {
      "auto_date_histogram": {
        "field": "created_at",
        "buckets": 100
      }
    }
  }
}
~~~

Đây là lựa chọn hữu ích cho visualization cần giới hạn số điểm theo khoảng dữ liệu. Số bucket thực tế có thể khác mục tiêu do Elasticsearch chọn interval phù hợp.

## 11. Cardinality và thống kê số giá trị duy nhất

Nếu chỉ cần ước lượng số user, product hoặc session duy nhất, dùng cardinality aggregation thay vì tạo một terms bucket cho từng giá trị.

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 3000
      }
    }
  }
}
~~~

Cardinality dùng thuật toán HyperLogLog++ và trả kết quả ước lượng. precision_threshold điều khiển trade-off giữa độ chính xác và memory; giá trị càng cao thường cần nhiều memory hơn. Đây không phải exact count tuyệt đối.

Nếu nghiệp vụ cần danh sách từng user hoặc kết quả chính xác cho từng group, cardinality không thay thế composite/terms. Nếu chỉ cần số lượng unique gần đúng cho dashboard, nó thường hiệu quả hơn việc tạo bucket cho mọi user.

## 12. top_hits, top_metrics và inner_hits

### 12.1. top_hits trả document trong mỗi bucket

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "created_at": "desc"
              }
            ],
            "_source": {
              "includes": [
                "product_id",
                "name",
                "created_at"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

20 category × 1 hit mỗi bucket tạo tối đa 20 top hits. Nếu size top_hits tăng lên 100, response có thể chứa tới 2.000 hit chỉ từ aggregation này.

### 12.2. Dùng top_metrics khi chỉ cần vài giá trị

Nếu không cần toàn bộ hit và chỉ muốn lấy giá trị field theo sort, top_metrics thường nhẹ hơn top_hits:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "latest_product": {
          "top_metrics": {
            "metrics": [
              {
                "field": "price"
              },
              {
                "field": "product_id"
              }
            ],
            "sort": {
              "created_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

top_metrics có giới hạn về kiểu metric và sort; kiểm tra field type/phiên bản trước khi thay thế top_hits. Nếu cần highlight, source đầy đủ hoặc nhiều metadata hit, top_hits vẫn có thể cần thiết.

top_metrics được thiết kế cho trường hợp lấy metric của document đứng đầu theo sort; nó không phải API để trả về một document đầy đủ. Giữ số field metric và sort đơn giản để response nhỏ.

### 12.3. index.max_inner_result_window

index.max_inner_result_window giới hạn tổng from + size của inner hits và top_hits. Giá trị mặc định là 100.

Setting này khác index.max_result_window:
- max_result_window áp dụng phân trang hit ở cấp search.
- max_inner_result_window áp dụng inner hits/top_hits lồng trong response.

Không tăng giới hạn inner window nếu chỉ cần một hoặc vài hit đại diện mỗi bucket. Giảm size top_hits thường là giải pháp đúng hơn.

### 12.4. Field collapse và inner_hits

Collapse gom các hit theo một field keyword và chỉ trả một hit đại diện mỗi group. Nếu thêm inner_hits để lấy các document khác trong group, số hit lồng nhau có thể tăng nhanh.

Giới hạn:
- Số group cần hiển thị.
- Số inner hits mỗi group.
- Số field trong source.
- Số group cần expand theo yêu cầu người dùng.

Đừng trả toàn bộ document của mọi group nếu UI chỉ cần một preview.

## 13. Các giới hạn khác ảnh hưởng response

### 13.1. _source filtering

Chỉ trả field ứng dụng cần dùng:

~~~http
POST /products/_search
{
  "size": 20,
  "_source": [
    "product_id",
    "name",
    "price",
    "category"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Giảm _source payload giúp giảm network và serialization. Với field phù hợp, có thể dùng docvalue_fields thay cho toàn bộ _source. Chọn cách trả field theo mapping và nhu cầu ứng dụng.

### 13.2. Search size bằng 0 khi chỉ cần aggregation

~~~http
POST /products/_search
{
  "size": 0,
  "track_total_hits": false,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

size = 0 không trả hit nhưng aggregation vẫn chạy. track_total_hits false tránh yêu cầu đếm tổng hit nếu dashboard không cần con số đó.

### 13.3. Query timeout và partial results

Có thể cấu hình timeout cho search request:

~~~http
POST /products/_search?timeout=2s
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
~~~

Timeout không có nghĩa query đã được hủy ngay lập tức ở mọi tầng; response có thể đánh dấu timed_out và trả partial results tùy cấu hình. Ứng dụng phải kiểm tra timed_out và _shards.failed trước khi hiển thị dữ liệu như kết quả hoàn chỉnh.

Không đặt allow_partial_search_results một cách tùy tiện. Với báo cáo tài chính hoặc nghiệp vụ cần tính đầy đủ, partial response phải được xử lý rõ ràng.

### 13.4. filter_path chỉ giảm response truyền về

Có thể dùng filter_path để chỉ nhận một phần response:

~~~http
POST /products/_search?filter_path=hits.total,hits.hits._id,hits.hits._source
{
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

filter_path giảm payload response qua network nhưng không nhất thiết giảm công việc query/aggregation mà Elasticsearch đã thực hiện. Muốn giảm compute, phải tối ưu query, sort, size, track_total_hits và aggregation.

## 14. Thiết kế API pagination và aggregation có giới hạn

### 14.1. Không cho client gửi trực tiếp mọi tham số Elasticsearch

Backend nên kiểm soát:
- Max page size.
- Danh sách sort field được phép.
- Max date range.
- Các aggregation được phép.
- Bucket size.
- track_total_hits policy.
- PIT keep_alive.
- Số cursor/PIT đang hoạt động theo user/tenant.

Không nhận size=100000 hoặc arbitrary aggregation tree từ client rồi chuyển thẳng xuống Elasticsearch.

### 14.2. Giới hạn page size ở API

Ví dụ API quy định:
- Default page size: 20.
- Max page size: 100.
- from/size chỉ dùng trong 20 trang đầu.
- Sau ngưỡng đó, API chuyển sang cursor pagination.

Giới hạn ứng dụng nên thấp hơn hoặc bằng giới hạn Elasticsearch để tránh request xấu tới cluster.

### 14.3. Cursor opaque

Client chỉ nên nhận cursor token do backend phát hành. Token có thể mã hóa/ký:
- PIT ID.
- search_after sort values.
- Query fingerprint.
- Sort version.
- Expiry.
- Tenant/security context.

Backend xác minh token và quyền truy cập trước khi gọi Elasticsearch. Không cho client tự sửa PIT ID, sort values hoặc tenant filter.

### 14.4. Hết hạn cursor

Khi PIT hết hạn:
- Trả lỗi cursor expired rõ ràng.
- Đề nghị client bắt đầu phiên tìm kiếm mới.
- Không tự mở PIT mới rồi tiếp tục với search_after cũ vì snapshot mới có thể có thứ tự khác.
- Dọn state cursor ở backend nếu có lưu.

### 14.5. Giới hạn aggregation theo endpoint

Không nên xây một endpoint nhận mọi aggregation DSL. Hãy tạo endpoint theo use case:
- Dashboard top categories.
- Orders theo ngày trong 30 ngày.
- Unique users theo tuần.
- Export tất cả category-brand groups qua composite cursor.

Mỗi endpoint có thể giới hạn size, interval, date range và số tầng bucket phù hợp.

## 15. Java và Spring Data Elasticsearch

### 15.1. Java API Client: from/size

~~~java
// PSEUDOCODE: typed builder phụ thuộc Elasticsearch Java API Client version.
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .from(0)
    .size(20)
    .trackTotalHits(t -> t.enabled(false))
    .query(q -> q.match(m -> m
        .field("name")
        .query("wireless keyboard")
    ))
);

SearchResponse<ProductDocument> response =
    client.search(request, ProductDocument.class);
~~~

Ví dụ minh họa cách đặt page size và tắt total hit count. Kiểm tra generated builder của đúng phiên bản Java API Client.

### 15.2. Java API Client: search_after và PIT

~~~java
// PSEUDOCODE: SearchRequest/Pit/SortOptions builder thay đổi theo client version.
SearchRequest request = SearchRequest.of(s -> s
    .size(100)
    .pit(p -> p.id(pitId).keepAlive(k -> k.time("2m")))
    .sort(sortOptions)
    .searchAfter(lastSortValues)
    .trackTotalHits(t -> t.enabled(false))
);

SearchResponse<ProductDocument> response =
    client.search(request, ProductDocument.class);
~~~

Ứng dụng cần:
1. Mở PIT trước khi lấy trang đầu.
2. Giữ PIT ID mới nhất.
3. Đọc sort values từ hit cuối.
4. Tạo cursor mới.
5. Đóng PIT khi hoàn tất hoặc hết phiên.

Đoạn code là pseudocode; kiểu JsonData, FieldValue, SortOptions và builder phụ thuộc client version. Không copy trực tiếp nếu chưa đối chiếu dependency thực tế.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp Pageable và SearchHits cho phân trang thông thường. Với from/size nhỏ, có thể dùng Pageable:

~~~java
// PSEUDOCODE: API cụ thể phụ thuộc Spring Data Elasticsearch version.
Pageable pageable = PageRequest.of(0, 20, Sort.by(Sort.Direction.DESC, "createdAt"));
Query query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withPageable(pageable)
    .build();
SearchHits<ProductDocument> hits = operations.search(query, ProductDocument.class);
~~~

Với search_after/PIT hoặc aggregation nâng cao:
- Dùng NativeQuery/ElasticsearchOperations nếu abstraction hỗ trợ đầy đủ.
- Có thể dùng Elasticsearch Java API Client trực tiếp khi cần PIT lifecycle và typed sort values.
- Tách cursor token khỏi entity document.
- Không lưu PIT ID vào entity hoặc database business như một thuộc tính của sản phẩm.
- Đóng PIT khi người dùng kết thúc hoặc cursor hết hạn.

### 15.4. Aggregation trong ứng dụng

Backend nên map aggregation response thành DTO gọn:
- Chỉ giữ key, doc_count và metric cần thiết.
- Không trả toàn bộ bucket metadata nếu UI không dùng.
- Composite pagination nên có API cursor riêng.
- Cardinality phải được đánh dấu là ước lượng nếu nghiệp vụ hiển thị số unique.
- Kiểm tra timed_out, shard failures và bucket count trước khi coi response là hoàn chỉnh.

### 15.5. Multi-tenant

Nếu index chứa nhiều tenant:
- Luôn gắn tenant filter phía server.
- Query fingerprint trong cursor phải bao gồm tenant context.
- Không cho client thay tenant_id trong cursor.
- Giới hạn PIT theo user/tenant.
- Không dùng cursor của một tenant cho request tenant khác.

## 16. Đo lường và chẩn đoán

### 16.1. Profile API

Profile API giúp xem thời gian thực thi query và aggregation ở shard:

~~~http
POST /products/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Profile tạo thêm overhead; chỉ dùng để chẩn đoán trong môi trường phù hợp, không bật cho mọi request production.

### 16.2. Theo dõi các chỉ số

Theo dõi:
- Search latency p50/p95/p99.
- Query rate và rejected search tasks.
- Search thread pool queue/rejections.
- Heap pressure và GC.
- Response size.
- Số hit trả về và total hit relation.
- Số bucket mỗi aggregation.
- PIT/scroll context đang mở.
- Request timeout và partial shard failures.
- 429 hoặc circuit breaker exceptions.

### 16.3. Dùng slow log đúng mục đích

Search slow log giúp phát hiện query chậm theo shard. Nó không thay thế metrics tổng thể. Kết hợp:
- Application tracing.
- Search slow log.
- Profile API.
- Cluster/node stats.
- Query template và request sampling.

### 16.4. Circuit breaker và lỗi bucket

Nếu request tạo quá nhiều bucket hoặc response quá lớn, Elasticsearch có thể trả lỗi như too_many_buckets_exception hoặc circuit_breaking_exception. Không retry ngay cùng request; giảm size, cardinality, range hoặc số tầng aggregation trước.

## 17. Lab 1 — Phân trang nông và giới hạn result window

### Bước 1 — Tạo index lab

~~~http
PUT /products-pagination-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

### Bước 2 — Nạp dữ liệu

~~~http
POST /products-pagination-lab/_bulk?refresh=true
{"index":{"_id":"p-001"}}
{"product_id":"p-001","name":"Wireless Keyboard","category":"keyboard","created_at":"2026-11-01T08:00:00Z","price":1299.5}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","name":"Mechanical Keyboard","category":"keyboard","created_at":"2026-11-02T08:00:00Z","price":1599.0}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","name":"Wireless Mouse","category":"mouse","created_at":"2026-11-03T08:00:00Z","price":499.0}
~~~

Với lab nhỏ, có thể bổ sung document bằng script hoặc Bulk API. Mục tiêu là có đủ dữ liệu để quan sát pagination và sort.

### Bước 3 — Phân trang from/size

~~~http
POST /products-pagination-lab/_search
{
  "from": 0,
  "size": 2,
  "sort": [
    {
      "product_id": "asc"
    }
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Đổi from = 2 để xem trang tiếp theo.

### Bước 4 — Kiểm tra max_result_window

~~~http
PUT /products-pagination-lab/_settings
{
  "index.max_result_window": 3
}
~~~

Thử request from = 2, size = 2. Tổng from + size là 4 nên vượt giới hạn lab.

Đặt lại 10.000 hoặc xóa setting override sau khi hoàn tất lab:

~~~http
PUT /products-pagination-lab/_settings
{
  "index.max_result_window": 10000
}
~~~

## 18. Lab 2 — PIT và search_after

### Bước 1 — Mở PIT

~~~http
POST /products-pagination-lab/_pit?keep_alive=2m
~~~

Lưu PIT ID trả về.

### Bước 2 — Lấy trang đầu

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "REPLACE_WITH_PIT_ID",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "track_total_hits": false
}
~~~

Ghi lại sort values của hit cuối.

### Bước 3 — Lấy trang tiếp theo

Thay search_after bằng mảng sort của hit cuối trang trước:

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "REPLACE_WITH_LATEST_PIT_ID",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "search_after": [
    1793510400000,
    4294967298
  ],
  "track_total_hits": false
}
~~~

Giá trị timestamp và _shard_doc ở trên chỉ minh họa. Dùng đúng sort array từ response thực tế.

### Bước 4 — Kiểm tra snapshot

Trong lúc PIT còn sống, index thêm document mới. Tiếp tục pagination bằng PIT cũ và quan sát view ổn định. Mở PIT mới để thấy document vừa thêm.

### Bước 5 — Đóng PIT

~~~http
DELETE /_pit
{
  "id": "REPLACE_WITH_LATEST_PIT_ID"
}
~~~

## 19. Lab 3 — Giới hạn bucket và composite aggregation

### Bước 1 — Terms top-N

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 5
      }
    }
  }
}
~~~

### Bước 2 — Date histogram

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "products_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 1
      }
    }
  }
}
~~~

### Bước 3 — Composite aggregation

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "product": {
              "terms": {
                "field": "product_id"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Lấy after_key từ response và gửi request tiếp theo với trường after. Không tự tạo cursor từ bucket cuối.

### Bước 4 — So sánh cardinality và terms

Dùng cardinality để đếm ước lượng product_id duy nhất. Dùng composite để liệt kê từng key. Giải thích vì sao hai API giải quyết hai mục tiêu khác nhau.

## 20. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Result window exceeded | from + size vượt max_result_window | Dùng search_after hoặc giới hạn trang |
| Trang sâu rất chậm | Offset lớn trên nhiều shard | Cursor pagination |
| Có document trùng giữa các trang | Sort không duy nhất hoặc index thay đổi | Thêm tie-breaker và dùng PIT |
| Bỏ sót document giữa các trang | Sort value thay đổi hoặc refresh giữa request | Dùng PIT và giữ query/sort ổn định |
| search_after trả kết quả sai | Dùng sort values không đúng thứ tự/kiểu | Copy nguyên mảng sort từ hit cuối |
| PIT expired | keep_alive quá ngắn hoặc client bỏ lâu | Mở phiên mới, không tiếp tục cursor cũ |
| Scroll context tăng cao | Không clear scroll hoặc batch giữ quá lâu | Cleanup scroll trong finally |
| Tổng hit hiển thị không chính xác | relation là gte nhưng UI coi là eq | Hiển thị cận dưới hoặc yêu cầu exact count |
| Search chậm khi đếm tổng | track_total_hits true trên tập lớn | Dùng false/threshold hoặc Count API khi thực sự cần |
| too_many_buckets_exception | Quá nhiều bucket lồng nhau | Giới hạn size/range hoặc composite pagination |
| Terms bỏ sót top bucket | shard_size thấp với phân bố lệch | Tăng shard_size có kiểm soát hoặc dùng composite |
| Terms trả count xấp xỉ | Distributed candidate collection | Kiểm tra doc_count_error và chọn aggregation phù hợp |
| Date histogram quá nhiều bucket | Interval nhỏ và range dài | Tăng interval, giới hạn range |
| top_hits response lớn | Nhiều bucket × nhiều hit | Giảm size, dùng top_metrics |
| Inner hits vượt window | from + size lớn hơn max_inner_result_window | Giảm inner hits hoặc thiết kế endpoint riêng |
| PIT giữ tài nguyên lâu | keep_alive dài và nhiều cursor | Giới hạn thời gian/số PIT và đóng chủ động |
| Timeout nhưng vẫn hiển thị partial | Không kiểm tra timed_out/shard failures | Kiểm tra trạng thái response trước khi trả kết quả |
| Tăng search.max_buckets vẫn OOM | Bucket count không phải giới hạn duy nhất | Giảm cardinality và response complexity |

## 21. Checklist production

- [ ] from/size chỉ dùng cho pagination nông.
- [ ] from + size nằm trong max_result_window.
- [ ] API có max page size.
- [ ] Sort có tie-breaker ổn định.
- [ ] search_after dùng đúng sort values của hit cuối.
- [ ] PIT được dùng khi cần snapshot ổn định.
- [ ] PIT ID mới nhất được giữ và gia hạn đúng.
- [ ] PIT/Scroll được đóng hoặc hết hạn có kiểm soát.
- [ ] Scroll chỉ dùng cho batch workload phù hợp.
- [ ] track_total_hits được chọn theo nhu cầu nghiệp vụ.
- [ ] UI phân biệt relation eq và gte.
- [ ] Count API chỉ dùng khi cần exact count.
- [ ] terminate_after không được dùng như exact count.
- [ ] terms size/shard_size được giới hạn.
- [ ] search.max_buckets được giữ ở mức an toàn.
- [ ] Composite aggregation dùng after_key từ response.
- [ ] Date histogram có range và interval hợp lý.
- [ ] Cardinality được hiển thị là ước lượng.
- [ ] top_hits/inner_hits có giới hạn rõ.
- [ ] top_metrics được cân nhắc khi chỉ cần field values.
- [ ] _source filtering giảm response payload.
- [ ] Dashboard chỉ dùng size = 0 khi không cần hits.
- [ ] Backend kiểm tra timeout, terminated_early và shard failures.
- [ ] Cursor token được ký và ràng buộc tenant/query.
- [ ] Có monitoring latency, bucket count, PIT/scroll context và heap.

## 22. Câu hỏi tự kiểm tra

1. Returned hits khác total hits như thế nào?
2. Vì sao from/size càng sâu càng đắt?
3. index.max_result_window giới hạn giá trị nào?
4. Khi nào from/size vẫn là lựa chọn phù hợp?
5. search_after dùng thông tin gì để lấy trang tiếp theo?
6. Vì sao sort cần tie-breaker duy nhất?
7. Vì sao search_after không có PIT có thể bỏ sót hoặc lặp hit?
8. PIT giúp pagination ổn định như thế nào?
9. Vì sao cần dùng PIT ID mới nhất và đóng PIT?
10. Scroll phù hợp với workload nào?
11. track_total_hits false, true và số nguyên khác nhau ra sao?
12. relation gte có ý nghĩa gì?
13. Khi nào nên dùng Count API?
14. terminate_after giới hạn theo shard hay toàn cluster?
15. search.max_buckets mặc định là bao nhiêu?
16. Terms size khác shard_size như thế nào?
17. Vì sao tăng shard_size làm tăng memory/network?
18. Khi nào composite aggregation phù hợp hơn terms?
19. Vì sao phải dùng after_key từ response?
20. extended_bounds có thể tạo nhiều bucket rỗng như thế nào?
21. Cardinality aggregation có exact không?
22. top_hits khác top_metrics ở mục đích nào?
23. index.max_inner_result_window áp dụng cho trường hợp nào?
24. filter_path có làm query compute rẻ hơn không?
25. Vì sao API backend cần ký cursor token và ràng buộc tenant?

### Bài tập tình huống

Một nền tảng thương mại điện tử có 100 triệu sản phẩm và đơn hàng. Trang tìm kiếm cần hiển thị 20 kết quả mỗi lần; người dùng có thể tiếp tục cuộn tới hàng trăm nghìn kết quả. Dashboard cần top 20 category, số đơn theo ngày trong 90 ngày và số user duy nhất. Một tác vụ đêm cần export toàn bộ đơn hàng phù hợp để đối soát.

Hãy thiết kế:

1. from/size cho trang đầu và giới hạn page size.
2. PIT + search_after cho cursor pagination.
3. Sort field và tie-breaker duy nhất.
4. Cursor token chứa PIT ID, sort values, query fingerprint và tenant.
5. track_total_hits policy cho UI.
6. Count API cho báo cáo cần exact total.
7. Terms aggregation cho top 20 category.
8. Date histogram với interval phù hợp cho 90 ngày.
9. Cardinality cho unique users và cách biểu thị ước lượng.
10. Composite aggregation nếu cần export toàn bộ bucket.
11. Scroll hoặc PIT + search_after cho batch export.
12. Cleanup PIT/scroll khi client hủy hoặc hoàn tất.
13. Giới hạn top_hits, inner_hits và response source.
14. Monitoring latency, bucket count, heap và timeout.

Giải thích vì sao không nên tăng max_result_window để phục vụ hàng trăm nghìn kết quả, và vì sao tổng hit chính xác không phải lúc nào cũng cần cho giao diện tìm kiếm.

## 23. Tài liệu tham khảo

- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results) — from/size, search_after, PIT và Scroll.
- [Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time) — mở PIT và quản lý snapshot search context.
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search) — size, from, track_total_hits, terminate_after và aggregations.
- [Count API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count) — đếm document theo query.
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings) — search.max_buckets và các giới hạn search.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation) — size, shard_size và distributed count accuracy.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation) — phân trang qua bucket với after_key.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation) — calendar/fixed interval, bounds và bucket count.
- [Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation) — ước lượng số giá trị duy nhất.
- [Top hits aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-hits-aggregation) — giới hạn hit trong từng bucket.
- [Top metrics aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-metrics) — lấy metric theo sort với response gọn hơn.

**Tiêu chí hoàn thành:** Người học giới hạn được số hit, total hits và bucket theo mục tiêu; dùng from/size cho trang nông, PIT + search_after cho phân trang sâu và Scroll cho batch; chọn track_total_hits/Count API phù hợp; thiết kế terms/composite/date_histogram/cardinality/top_hits có giới hạn; đọc đúng relation, after_key, timeout và shard failures; đồng thời triển khai cursor pagination và aggregation an toàn trong Java/Spring Data Elasticsearch.

