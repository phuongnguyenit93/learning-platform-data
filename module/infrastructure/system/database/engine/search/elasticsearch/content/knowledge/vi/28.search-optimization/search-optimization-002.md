# Query cache, shard request cache và filesystem cache trong Elasticsearch

Một dashboard có thể lặp lại cùng bộ lọc trạng thái và khu vực trên hàng trăm nghìn đơn hàng. Một báo cáo khác có thể chạy lại cùng phép tổng hợp theo ngày mỗi phút. Một truy vấn tìm kiếm bất kỳ cũng phải đọc các segment Lucene từ storage. Elasticsearch và hệ điều hành có nhiều lớp cache để giảm phần công việc phải tính lại hoặc đọc lại.

Ba lớp thường được nhắc đến là **node query cache**, **shard request cache** và **filesystem cache**. Chúng lưu những thứ khác nhau: query cache giữ kết quả của các filter query theo segment; request cache giữ kết quả tìm kiếm ở cấp shard; filesystem cache giữ các trang dữ liệu của file index trong bộ nhớ do hệ điều hành quản lý.

Bài học thuộc chương **Tối ưu tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào cách ba lớp cache hoạt động, chọn đúng loại cache cho workload, theo dõi hit/miss và tránh tuning làm giảm hiệu năng tổng thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt node query cache, shard request cache và filesystem cache.
2. Giải thích query cache lưu kết quả filter theo Lucene segment.
3. Nhận biết query context và filter context trong Query DSL.
4. Giải thích request cache lưu kết quả search ở cấp shard.
5. Dùng request_cache và preference cho dashboard có truy vấn lặp lại.
6. Hiểu vì sao refresh có thể làm mất hiệu quả của request cache.
7. Giải thích vai trò của OS page cache đối với Lucene index files.
8. Đọc hit count, miss count, eviction và memory size.
9. Tối ưu query shape, refresh interval và bộ nhớ theo workload.
10. Thiết kế benchmark để xác định cache nào thực sự giúp ích.

## 2. Ba lớp cache giải quyết ba loại công việc

Elasticsearch không có một cache duy nhất lưu mọi kết quả tìm kiếm. Mỗi lớp hoạt động ở phạm vi và lưu dữ liệu khác nhau.

| Cache | Lưu gì? | Phạm vi | Có ích nhất khi |
|---|---|---|---|
| Node query cache | Tập document khớp một filter query trên một segment | Node, với entry gắn với Lucene segment | Filter giống nhau được dùng lặp lại |
| Shard request cache | Kết quả của một search request trên một shard | Shard copy trên node | Cùng request aggregation/search được chạy nhiều lần |
| Filesystem cache | Các trang byte của file Lucene trên filesystem | Hệ điều hành và node | Nhiều truy vấn đọc lại cùng segment/index files |

Ví dụ:

- Query cache có thể giữ kết quả filter status=paid để nhiều truy vấn khác nhau dùng lại.
- Request cache có thể giữ kết quả aggregation doanh thu theo category cho cùng một request.
- Filesystem cache có thể giữ các trang của segment Lucene trong RAM để truy vấn khác không phải đọc lại từ storage.

Các lớp có thể cùng hỗ trợ một workload. Nếu request cache hit, shard có thể trả kết quả đã lưu mà không cần thực thi lại toàn bộ search; nếu request cache miss, query cache và filesystem cache vẫn có thể giúp phần thực thi bên dưới.

## 3. Node query cache là gì?

Node query cache lưu kết quả của các query chạy trong **filter context**. Kết quả được biểu diễn theo tập document khớp trên từng Lucene segment. Query cache được quản lý ở cấp node và dùng chung cho các shard trên node đó.

Khi một filter query đủ điều kiện được sử dụng lặp lại, Elasticsearch có thể lưu tập document khớp. Lần sau cùng filter đó được áp dụng lên segment tương ứng, Elasticsearch có thể dùng kết quả cache thay vì đánh giá lại query trên từng document.

Ví dụ một filter:

~~~json
{
  "term": {
    "status": "paid"
  }
}
~~~

Nếu filter status=paid được dùng thường xuyên trên cùng các segment, query cache có thể giúp các truy vấn sau nhanh hơn.

### 3.1. Query cache lưu kết quả theo segment

Lucene index được chia thành các segment. Query cache không lưu một tập document duy nhất cho toàn index; entry được gắn với segment mà nó mô tả.

Điều này có một số hệ quả:

- Cùng một filter có thể có entry riêng cho các segment khác nhau.
- Segment mới chưa có cache entry và cần được đánh giá khi truy vấn.
- Khi segment bị merge và bị loại bỏ, entry gắn với segment cũ cũng không còn hữu ích.
- Cache được quản lý tự động; ứng dụng không cần tự tạo key theo segment.

### 3.2. Query cache không lưu toàn bộ search response

Query cache không lưu danh sách hit, aggregation tree hay JSON response hoàn chỉnh. Nó lưu kết quả của filter query để query execution có thể tái sử dụng.

Một request có thể dùng query cache cho filter clause, sau đó vẫn phải tính scoring, sort hoặc aggregation. Vì vậy query cache hit không đồng nghĩa toàn bộ request được trả về mà không xử lý thêm.

### 3.3. Cache admission và eviction

Elasticsearch tự quyết định query nào đáng cache dựa trên tần suất sử dụng và điều kiện của segment/query. Không phải mọi query filter đều được cache ngay lần đầu. Cache có giới hạn bộ nhớ và sử dụng cơ chế eviction để nhường chỗ cho entry khác.

Các filter có giá trị thay đổi liên tục, ít được lặp lại hoặc chỉ chạy một lần thường không hưởng lợi nhiều. Cache không phải nơi để ép lưu mọi query.

## 4. Filter context giúp query cache phát huy tác dụng

Query DSL có hai ngữ cảnh quan trọng:

- **Query context**: đánh giá document khớp đến mức nào và đóng góp vào _score.
- **Filter context**: chỉ xác định document có khớp hay không; không tính relevance score cho điều kiện đó.

Query cache tập trung vào query chạy trong filter context.

Ví dụ dùng bool.filter:

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

Hai điều kiện status và region không cần tính relevance score, nên được đặt trong filter. Nếu chúng được dùng lặp lại, chúng có thể đủ điều kiện cho query cache.

Nếu cần xếp hạng văn bản, giữ phần tìm kiếm văn bản trong query context và đặt điều kiện giới hạn dữ liệu trong filter:

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

match đóng góp điểm số cho kết quả; status và region giới hạn tập document. Cách chia này vừa giữ relevance scoring đúng mục đích, vừa tạo cơ hội tái sử dụng filter.

### 4.1. Không chuyển mọi query sang filter

Filter không tính điểm. Nếu ứng dụng cần relevance score để xếp hạng, không được chuyển phần tìm kiếm văn bản sang filter chỉ vì muốn cache. Hãy dùng query context cho điều kiện cần scoring và filter context cho điều kiện chỉ cần đúng/sai.

## 5. Shard request cache là gì?

Shard request cache lưu kết quả của search request ở cấp shard. Khi cùng một request được gửi lại tới cùng shard copy và cache entry còn hợp lệ, shard có thể trả kết quả đã lưu thay vì thực thi lại search trên dữ liệu.

Request cache đặc biệt hữu ích cho:

- Dashboard chạy lại cùng aggregation.
- Báo cáo tổng hợp không cần trả danh sách hit.
- Các truy vấn thống kê trên index ít thay đổi.
- Search request có body và tham số ổn định.

Khác với query cache, request cache lưu kết quả ở mức request/shard. Nó có thể tránh lặp lại nhiều bước xử lý query, aggregation và tính toán response trên shard.

### 5.1. Mặc định ưu tiên request size bằng 0

Theo mặc định, Elasticsearch chỉ cache search request có size: 0. Request dạng này không yêu cầu trả danh sách hit, thường dùng cho aggregation hoặc thống kê.

Ví dụ:

~~~http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_region": {
      "terms": {
        "field": "region"
      }
    }
  }
}
~~~

Nếu request được lặp lại và shard chưa refresh kể từ lần chạy trước, request cache có thể trả kết quả aggregation đã lưu.

### 5.2. Cache request có hit

Có thể yêu cầu cache cả search request trả hit bằng tham số request_cache=true:

~~~http
GET /orders/_search?request_cache=true
{
  "size": 20,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "sort": [
    {
      "order_date": {
        "order": "desc"
      }
    }
  ]
}
~~~

Chỉ bật cho request có khả năng lặp lại với kết quả ổn định. Request trả hit có thể thay đổi thường xuyên, đặc biệt trên index đang ingest, nên cache có thể bị invalidation trước khi được tái sử dụng.

### 5.3. Bật hoặc tắt request cache

Tham số request:

- request_cache=true: yêu cầu dùng request cache cho request.
- request_cache=false: không dùng request cache cho request.

Có thể điều khiển ở cấp index bằng setting:

~~~http
PUT /orders/_settings
{
  "index.requests.cache.enable": true
}
~~~

Setting cấp index cho phép bật/tắt khả năng request cache của index. Request vẫn có thể chủ động tắt cache khi cần.

## 6. Điều gì làm request cache hit hoặc miss?

Request cache chỉ hữu ích nếu request được lặp lại đủ giống nhau và shard copy có cache entry hợp lệ.

Các yếu tố quan trọng:

- Request body ổn định: thay đổi query, aggregation, sort hoặc các giá trị trong body có thể tạo cache key khác.
- Shard copy ổn định: request phải đến shard copy có cache entry.
- Dữ liệu shard chưa refresh: refresh làm invalidation request cache của shard.
- Request phải đủ điều kiện cache: một số dạng request, chẳng hạn dùng giá trị thời gian động now, không phù hợp để cache.
- Cache entry chưa bị eviction do áp lực bộ nhớ.

### 6.1. Dùng mốc thời gian cố định

Một dashboard gửi gte: now-24h ở mỗi lần chạy sẽ có điều kiện thay đổi theo thời điểm. Request dùng now không được request cache lưu như một kết quả ổn định.

Nếu báo cáo có thể dùng cửa sổ thời gian cố định, hãy gửi giá trị tuyệt đối:

~~~http
GET /orders/_search?request_cache=true&preference=orders-dashboard
{
  "size": 0,
  "query": {
    "range": {
      "order_date": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  },
  "aggs": {
    "revenue_by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
~~~

Khi gửi lại cùng body và cùng preference, request có cơ hội sử dụng cache entry nếu shard chưa refresh và entry còn tồn tại.

### 6.2. Dùng preference ổn định

Search request mặc định có thể được phân phối tới các shard copy khác nhau. Cache request nằm ở shard copy trên node, vì vậy lần chạy sau đến replica khác có thể không thấy entry đã tạo ở lần trước.

Tham số preference với một chuỗi ổn định, ví dụ preference=orders-dashboard, giúp các request cùng preference thường được định tuyến tới cùng shard copies, trừ khi cluster state thay đổi. Điều này có thể tăng cache locality.

Preference không làm dữ liệu bất biến và không ngăn refresh invalidation. Nó chỉ giúp request lặp lại có cơ hội đến đúng shard copy.

## 7. Refresh ảnh hưởng request cache như thế nào?

Request cache lưu kết quả dựa trên dữ liệu shard tại thời điểm request được thực thi. Khi shard refresh và searcher mới được mở, nội dung mà search có thể nhìn thấy thay đổi; Elasticsearch invalidates các entry request cache của shard đó.

Điều này đặc biệt quan trọng với index ghi liên tục:

- Ingest thường xuyên tạo thay đổi mới.
- Refresh làm request cache entry cũ không còn hợp lệ.
- Dashboard có thể miss cache nhiều nếu request chạy giữa các lần refresh.

Với index ít thay đổi hoặc đã read-only, request cache thường có cơ hội hit cao hơn vì shard không refresh liên tục.

### 7.1. Điều chỉnh refresh interval

Có thể tăng refresh interval để giảm tần suất refresh, nhưng đổi lại document mới mất nhiều thời gian hơn mới xuất hiện trong search.

Ví dụ:

~~~http
PUT /orders/_settings
{
  "index": {
    "refresh_interval": "30s"
  }
}
~~~

Không áp dụng giá trị này cho mọi index. Chọn refresh interval theo yêu cầu search visibility, ingest throughput và tần suất dashboard. Với dữ liệu cần xuất hiện gần realtime, refresh interval dài có thể không chấp nhận được.

### 7.2. Index read-only

Index lịch sử đã ngừng ingest là ứng viên tốt cho request cache. Nếu không có refresh mới, cùng request có thể được tái sử dụng lâu hơn, miễn cache entry chưa bị eviction và request vẫn đến shard copy tương ứng.

## 8. Filesystem cache và OS page cache

Elasticsearch sử dụng Lucene để lưu index. Lucene đọc các segment files từ filesystem; hệ điều hành có thể giữ các trang dữ liệu đã đọc trong **page cache** của RAM.

Filesystem cache không lưu kết quả query hay aggregation. Nó lưu nội dung file để lần đọc tiếp theo có thể được phục vụ từ RAM thay vì storage.

Ví dụ:

- Truy vấn A đọc term dictionary và postings từ segment.
- Các trang file đó được hệ điều hành giữ trong page cache.
- Truy vấn B đọc cùng vùng file có thể được phục vụ từ RAM.
- Truy vấn C dùng điều kiện khác nhưng vẫn truy cập các segment đó cũng có thể hưởng lợi.

Đây là lý do filesystem cache có ích cho nhiều loại query, kể cả khi query body khác nhau.

### 8.1. Page cache nằm ngoài JVM heap

Page cache do hệ điều hành quản lý, không phải heap cache do Elasticsearch trực tiếp cấp phát. RAM còn lại sau khi dành cho JVM heap có thể được dùng làm filesystem cache.

Nếu cấp gần hết RAM cho JVM heap, hệ điều hành sẽ thiếu bộ nhớ để cache index files. Khi đó truy vấn có thể phải đọc storage thường xuyên hơn.

Quy tắc khởi đầu phổ biến là dành khoảng một nửa RAM cho heap và phần còn lại cho hệ điều hành/page cache. Đây không phải tỷ lệ bắt buộc: cần xét container memory limit, workload, kích thước index, heap pressure và tài nguyên thực tế.

### 8.2. Segment và page cache

Lucene segment gần như bất biến sau khi được tạo. Các truy vấn đọc nhiều lần cùng segment có thể hưởng lợi từ page cache. Khi merge tạo segment mới, file cũ có thể được xóa sau khi không còn reader sử dụng; các trang của file cũ sẽ dần được hệ điều hành thu hồi.

Sau khi node restart hoặc shard relocation, page cache có thể lạnh. Truy vấn đầu tiên có thể chậm hơn các lần tiếp theo vì hệ điều hành cần đọc dữ liệu từ storage.

### 8.3. Không có API Elasticsearch để quản lý page cache như query cache

Page cache được quản lý bởi OS. Elasticsearch không cung cấp một setting kiểu request_cache để bật/tắt page cache theo index. Cần theo dõi RAM, I/O và filesystem ở cấp hệ điều hành.

Trên Linux, các công cụ như free, vmstat, iostat hoặc công cụ giám sát hạ tầng giúp quan sát memory pressure và storage I/O. API Nodes Stats của Elasticsearch có thể cung cấp thông tin filesystem và I/O tổng quan:

~~~http
GET /_nodes/stats/fs,os,process
~~~

Không suy ra page cache hit ratio chỉ từ một trường trong Elasticsearch node stats; kết hợp số liệu OS và benchmark truy vấn.

## 9. So sánh chi tiết ba cache

| Tiêu chí | Node query cache | Shard request cache | Filesystem cache |
|---|---|---|---|
| Đơn vị cache | Kết quả filter trên segment | Kết quả search request trên shard | Trang dữ liệu của file |
| Nội dung | Bitset/tập document khớp | Kết quả shard-level search | Byte của Lucene index files |
| Quản lý | Elasticsearch | Elasticsearch | Hệ điều hành |
| Phạm vi | Node, entry gắn với segment | Shard copy trên node | OS/node |
| Điều kiện hưởng lợi | Filter context được dùng lặp lại và đủ điều kiện | Request giống nhau, shard chưa refresh | File pages được truy cập lại |
| Invalidation thường gặp | Segment merge/đóng segment, eviction | Refresh, thay đổi liên quan shard, eviction | OS thu hồi trang do áp lực bộ nhớ, file bị xóa/không còn dùng hoặc node restart |
| Workload phù hợp | Filter lặp lại | Dashboard/aggregation lặp lại | Truy vấn đọc cùng index files |
| Cấu hình | Node/index settings liên quan query cache | Index/request settings | RAM và OS/storage |

Không nên so sánh hit ratio giữa ba loại cache như thể chúng đo cùng một thứ. Query cache hit có nghĩa filter result được tái sử dụng; request cache hit có nghĩa shard response được tái sử dụng; page cache hit có nghĩa dữ liệu file được phục vụ từ RAM.

## 10. Chuẩn bị index thực hành

Tạo index orders với các field phù hợp cho filter, sort và aggregation:

~~~http
PUT /orders
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1,
    "refresh_interval": "30s",
    "index.requests.cache.enable": true,
    "index.queries.cache.enabled": true
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "order_date": {
        "type": "date"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
~~~

Trong lab, refresh interval 30 giây giúp quan sát ảnh hưởng của refresh tới request cache. Với production, chỉ dùng interval phù hợp yêu cầu độ mới dữ liệu.

Thêm dữ liệu mẫu:

~~~http
POST /_bulk?refresh=true
{"index":{"_index":"orders","_id":"o-100"}}
{"order_id":"o-100","status":"paid","region":"north","category":"headphones","amount":1250000,"order_date":"2026-11-28T10:00:00Z","description":"Wireless headphones"}
{"index":{"_index":"orders","_id":"o-101"}}
{"order_id":"o-101","status":"pending","region":"south","category":"speakers","amount":850000,"order_date":"2026-11-28T11:00:00Z","description":"Portable speaker"}
{"index":{"_index":"orders","_id":"o-102"}}
{"order_id":"o-102","status":"paid","region":"north","category":"earbuds","amount":450000,"order_date":"2026-11-28T12:00:00Z","description":"Bluetooth earbuds"}
{"index":{"_index":"orders","_id":"o-103"}}
{"order_id":"o-103","status":"paid","region":"west","category":"headphones","amount":1750000,"order_date":"2026-11-28T13:00:00Z","description":"Noise cancelling headphones"}
{"index":{"_index":"orders","_id":"o-104"}}
{"order_id":"o-104","status":"cancelled","region":"south","category":"accessories","amount":120000,"order_date":"2026-11-28T14:00:00Z","description":"Protective case"}
~~~

Bulk request dùng refresh=true để lab nhìn thấy dữ liệu ngay sau khi nạp. Không dùng refresh=true cho từng document trong workload production có throughput cao.

## 11. Thực hành query cache

Để quan sát query cache, chạy filter trong filter context nhiều lần trên cùng tập segment. Trong ví dụ, tắt request cache để tập trung quan sát query execution:

~~~http
GET /orders/_search?request_cache=false
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "order_date": {
        "order": "desc"
      }
    }
  ]
}
~~~

Chạy request lặp lại. Nếu filter đủ điều kiện cache, Elasticsearch có thể tái sử dụng filter result theo segment. Query cache là cơ chế tự động; không có lệnh riêng để bắt buộc một filter phải được lưu.

### 11.1. Kiểm tra query cache của index

~~~http
GET /orders/_stats/query_cache
~~~

### 11.2. Kiểm tra query cache của node

~~~http
GET /_nodes/stats/indices/query_cache
~~~

Theo dõi các trường như:

- hit_count: số lần dùng cache thành công.
- miss_count: số lần không tìm thấy entry phù hợp.
- cache_size hoặc cache_count: số entry hiện tại tùy response/version.
- memory_size_in_bytes: bộ nhớ đang dùng.
- evictions: số entry bị loại khỏi cache.

Đọc số liệu theo khoảng thời gian và workload thực tế. Cache có thể không tăng hit count ngay trong lab nhỏ vì segment quá nhỏ, query chưa đủ lặp lại hoặc query không đủ điều kiện cache.

## 12. Thực hành shard request cache

Tạo request aggregation với size bằng 0 và body ổn định:

~~~http
GET /orders/_search?request_cache=true&preference=orders-dashboard
{
  "size": 0,
  "query": {
    "range": {
      "order_date": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  },
  "aggs": {
    "orders_by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
~~~

Gửi request nhiều lần với cùng body và preference. Khi cache entry còn hợp lệ, shard có thể trả kết quả đã cache.

### 12.1. Kiểm tra request cache

~~~http
GET /orders/_stats/request_cache
GET /_nodes/stats/indices/request_cache
~~~

Các trường thường cần xem:

- hit_count: số lần request cache hit.
- miss_count: số lần request cache miss.
- memory_size_in_bytes: bộ nhớ đang dùng.
- evictions: số entry bị loại khỏi cache.

Sau đó index thêm document hoặc để refresh diễn ra, rồi chạy lại request. Request cache entry của shard có thể bị invalidated nên miss tăng.

### 12.2. So sánh request_cache=true và false

Chạy cùng một request với:

- request_cache=true
- request_cache=false

So sánh latency và cache stats qua nhiều lần chạy. Không kết luận từ một lần chạy đơn lẻ vì lần đầu còn chịu ảnh hưởng filesystem cache lạnh, JVM warm-up, shard relocation và các yếu tố hệ thống khác.

## 13. Theo dõi và diễn giải cache statistics

Có thể xem cả hai cache của node:

~~~http
GET /_nodes/stats/indices/query_cache,request_cache
~~~

Hoặc xem theo index:

~~~http
GET /orders/_stats/query_cache,request_cache
~~~

### 13.1. Hit count và miss count

Hit count tăng khi request/query tìm được cache entry và tái sử dụng. Miss count tăng khi không có entry phù hợp hoặc entry không còn hợp lệ.

Hit ratio có thể ước tính theo delta trong một khoảng quan sát:

\[
hit\ ratio = \frac{\Delta hits}{\Delta hits + \Delta misses}
\]

Dùng delta thay vì chia tổng số tích lũy từ lúc node khởi động, vì node restart hoặc cache clear có thể làm bộ đếm thay đổi/reset.

### 13.2. Evictions

Eviction tăng có thể cho thấy cache chịu áp lực bộ nhớ hoặc workload có nhiều entry cạnh tranh. Tuy nhiên, eviction không tự động chứng minh cần tăng cache size. Trước tiên xác định:

- Cache nào có eviction?
- Workload có lặp lại đủ nhiều không?
- Có nhiều query body/filter khác nhau không?
- Node có heap pressure hay GC cao không?
- Tăng cache có lấy RAM khỏi phần khác quan trọng hơn không?

### 13.3. Memory size

Memory size cho biết cache đang dùng bao nhiêu bộ nhớ tại thời điểm đo. So sánh với heap pressure, GC, request latency và số lượng shard trên node. Cache lớn hơn không luôn đồng nghĩa truy vấn nhanh hơn.

## 14. Tối ưu query cache

### 14.1. Đặt điều kiện không cần scoring vào filter

Dùng bool.filter cho status, tenant, region, category và khoảng thời gian khi các điều kiện đó chỉ giới hạn document.

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

Không chuyển điều kiện cần relevance scoring sang filter chỉ để tăng cache.

### 14.2. Dùng mapping phù hợp

Filter thường dùng cho exact match nên các field như status, region và category thường phù hợp với keyword. Numeric/date field phù hợp với range filter. Tránh filter trên text field nếu semantics yêu cầu exact value; cân nhắc keyword multi-field và mapping rõ ràng.

### 14.3. Ưu tiên filter có khả năng tái sử dụng

Filter trạng thái hoặc tenant cố định được dùng bởi nhiều request có cơ hội tái sử dụng tốt hơn filter chứa user ID ngẫu nhiên hoặc giá trị chỉ xuất hiện một lần.

Tuy nhiên, đừng thay đổi semantics nghiệp vụ để ép cache. Chỉ tối ưu những điều kiện thực sự có thể dùng lại.

### 14.4. Không tăng query cache một cách mù quáng

Node setting indices.queries.cache.size điều khiển giới hạn kích thước query cache theo cấu hình Elasticsearch. Giá trị mặc định và hành vi có thể phụ thuộc phiên bản. Trước khi tăng:

1. Đo query cache hit/miss/evictions.
2. Kiểm tra heap pressure và GC.
3. Xác định workload có filter lặp lại hay không.
4. Thay đổi từng bước trên môi trường thử nghiệm.
5. So sánh latency và heap sau thay đổi.

Có thể tắt query cache cho index cụ thể bằng setting index.queries.cache.enabled, nhưng chỉ làm vậy khi đã chứng minh cache không đem lại lợi ích hoặc gây chi phí không cần thiết:

~~~http
PUT /ephemeral-events/_settings
{
  "index.queries.cache.enabled": false
}
~~~

## 15. Tối ưu shard request cache

### 15.1. Thiết kế request ổn định

- Dùng body giống nhau giữa các lần chạy.
- Dùng size: 0 cho dashboard chỉ cần aggregation.
- Tránh now nếu cần cache kết quả.
- Truyền time range cố định cho từng khoảng báo cáo.
- Dùng preference ổn định để tăng khả năng đến cùng shard copies.
- Tránh bật request_cache=true cho mọi truy vấn tùy biến.

### 15.2. Dùng request cache cho dashboard phù hợp

Dashboard tổng hợp theo ngày, tuần hoặc tháng thường có request lặp lại. Nếu dữ liệu nguồn ít thay đổi, request cache có thể giảm thời gian tính aggregation.

Với dashboard realtime, dữ liệu refresh liên tục và cửa sổ thời gian thay đổi từng giây, cache có thể miss thường xuyên. Cân nhắc tách phần thống kê lịch sử ổn định khỏi phần dữ liệu realtime.

### 15.3. Giới hạn bộ nhớ request cache

Node setting indices.requests.cache.size điều khiển bộ nhớ dành cho request cache. Giá trị mặc định thường nhỏ so với heap; hãy kiểm tra mặc định của phiên bản đang chạy trước khi thay đổi.

Nếu request cache có nhiều eviction nhưng hit thấp, vấn đề có thể là request không lặp lại chứ không phải cache quá nhỏ. Tăng cache trong trường hợp đó chỉ làm tăng heap usage.

### 15.4. Tần suất refresh và request cache

Tăng refresh interval có thể giúp request cache giữ entry lâu hơn, nhưng làm chậm khả năng search nhìn thấy document mới. Cần chọn cân bằng giữa freshness và cache reuse theo SLA của ứng dụng.

## 16. Tối ưu filesystem cache

Filesystem cache không được điều khiển bằng setting query cache/request cache. Tối ưu chủ yếu thông qua tài nguyên node và hành vi truy cập index files.

### 16.1. Để đủ RAM cho OS

Không cấp toàn bộ RAM cho JVM heap. Heap cần đủ cho indexing, search, metadata và các cấu trúc trong JVM; phần RAM còn lại giúp OS cache Lucene files.

Tỷ lệ khoảng 50% RAM cho heap là điểm bắt đầu phổ biến, không phải công thức cứng. Khi chạy trong container, phải tính theo memory limit mà process thực sự được cấp, không chỉ RAM vật lý của host.

### 16.2. Storage và I/O

Filesystem cache không thể bù hoàn toàn cho storage chậm khi dữ liệu chưa có trong RAM. Theo dõi:

- Read latency và IOPS của volume.
- Throughput đọc segment.
- Memory pressure và page reclaim.
- Page fault và cache behavior của OS.
- Search latency sau restart hoặc relocation.

### 16.3. Warm-up sau restart

Sau khi node restart, page cache có thể chưa chứa các trang file thường dùng. Truy vấn đầu tiên có thể chậm hơn. Khi workload đọc lặp lại, OS dần đưa các trang cần thiết vào RAM.

Không chạy một workload warm-up quá nặng làm ảnh hưởng production. Nếu cần warm-up, chọn query đại diện và tốc độ phù hợp.

### 16.4. Không nhầm filesystem cache với fielddata

Fielddata là cấu trúc dữ liệu được Elasticsearch giữ trong heap để hỗ trợ một số hoạt động trên text field; filesystem/page cache là cache file ở tầng OS. Chúng khác phạm vi, mục đích và cách theo dõi.

Không bật fielddata trên text field chỉ để cải thiện page cache hoặc request cache. Với aggregation/sort trên chuỗi, thường nên dùng keyword field phù hợp.

## 17. Cache invalidation và clear cache

Cache chỉ hữu ích nếu entry còn hợp lệ.

| Cache | Nguyên nhân entry không còn dùng được |
|---|---|
| Query cache | Segment bị merge/đóng, entry bị eviction hoặc query/segment không còn phù hợp |
| Request cache | Shard refresh, thay đổi liên quan mapping/shard hoặc entry bị eviction |
| Filesystem cache | OS thu hồi trang do áp lực bộ nhớ, file bị xóa/không còn dùng hoặc node restart |

### 17.1. Refresh và segment merge

Refresh mở searcher mới để search nhìn thấy các thay đổi đã được refresh. Request cache của shard bị invalidated vì kết quả search trước đó không còn đại diện cho nội dung shard mới.

Query cache gắn với segment; khi segment merge và file segment cũ không còn được dùng, entry tương ứng cũng không còn hữu ích. Segment mới cần được đánh giá và có thể được cache sau khi query đủ thường xuyên.

### 17.2. Clear Elasticsearch caches

Elasticsearch có Clear Cache API cho một số cache do Elasticsearch quản lý. Ví dụ:

~~~http
POST /orders/_cache/clear?query=true&request=true
~~~

Chỉ dùng khi có mục tiêu kiểm thử hoặc xử lý vận hành cụ thể. Clear cache làm các request sau phải tính lại và có thể khiến latency tăng tạm thời.

Clear Cache API không phải công cụ xóa OS page cache. Page cache do hệ điều hành quản lý.

## 18. Benchmark cache đúng cách

Không đánh giá cache chỉ bằng cách chạy một query hai lần rồi so thời gian. Kết quả còn chịu ảnh hưởng của JVM warm-up, filesystem cache, shard placement, network, concurrent load và refresh.

Quy trình benchmark:

1. Chọn workload đại diện: filter lặp lại, aggregation dashboard và truy vấn đọc segment.
2. Ghi lại query body, index, shard count và request parameters.
3. Đo baseline khi cache chưa được warm theo cách có thể tái lập.
4. Chạy nhiều vòng lặp với cùng request.
5. Theo dõi query cache/request cache hit, miss, eviction.
6. Đo p50, p95, p99 latency, throughput, CPU, heap và disk I/O.
7. Thử thay đổi một yếu tố mỗi lần: filter shape, preference, refresh interval hoặc cache size.
8. Kiểm tra độ mới dữ liệu sau khi thay refresh interval.
9. Lặp lại dưới concurrency gần với production.
10. Giữ lại cấu hình chỉ khi cải thiện có thể đo được và không làm suy giảm chỉ số khác.

### 18.1. Đo delta thay vì tổng tích lũy

Lấy cache stats ở thời điểm bắt đầu và kết thúc benchmark. Tính delta hit/miss/eviction trong khoảng đo. Cách này tránh kết luận sai từ số liệu tích lũy qua nhiều giờ hoặc nhiều lần restart.

### 18.2. Tách cache layers khi phân tích

Nếu request cache hit, không thể dùng kết quả đó để kết luận query cache nhanh hơn. Nếu page cache đã warm, không thể quy toàn bộ cải thiện cho query cache.

Để cô lập một lớp:

- Tắt request cache trong request benchmark query cache.
- Giữ cùng shard copies và cùng dữ liệu khi so sánh.
- Theo dõi query cache stats riêng.
- Dùng workload đọc ổn định để quan sát filesystem cache.
- Tránh clear tất cả cache giữa các lần đo nếu mục tiêu là mô phỏng workload thực.

## 19. Những lỗi thường gặp

**Lỗi 1 — Nghĩ query cache lưu toàn bộ search response.** Nó lưu kết quả filter query theo segment; request cache mới lưu kết quả search ở cấp shard.

**Lỗi 2 — Đặt mọi điều kiện vào must.** Điều kiện không cần scoring nên nằm trong filter context nếu semantics cho phép.

**Lỗi 3 — Nghĩ mọi filter đều được cache.** Elasticsearch tự quyết định query/segment đủ điều kiện và có tần suất sử dụng phù hợp.

**Lỗi 4 — Dùng request cache cho request luôn thay đổi.** Body khác nhau, dùng now hoặc shard refresh thường xuyên làm giảm cache reuse.

**Lỗi 5 — Chỉ kiểm tra HTTP latency.** Cần xem hit/miss/eviction và p95/p99 trong cùng khoảng đo.

**Lỗi 6 — Tăng cache size khi hit ratio thấp.** Nếu request không lặp lại, tăng bộ nhớ không tạo ra cache hit.

**Lỗi 7 — Tăng JVM heap để cải thiện filesystem cache.** Heap lớn hơn có thể lấy RAM khỏi OS page cache.

**Lỗi 8 — Coi page cache là cache do Elasticsearch điều khiển.** OS quản lý page cache; Elasticsearch chỉ đọc file index thông qua filesystem.

**Lỗi 9 — Tăng refresh interval mà quên freshness.** Request cache có thể hit tốt hơn nhưng document mới xuất hiện trong search chậm hơn.

**Lỗi 10 — Clear cache định kỳ như một cách tối ưu.** Clear cache thường làm mất lợi ích cache và gây tải lại.

**Lỗi 11 — Nhầm query cache với fielddata.** Hai cơ chế lưu dữ liệu khác nhau và có chi phí bộ nhớ khác nhau.

**Lỗi 12 — Kết luận cache hiệu quả từ một lần chạy.** Cần benchmark nhiều vòng, có concurrency và theo dõi cả heap, CPU, disk.

## 20. Java API Client và Spring Data Elasticsearch

Ứng dụng có thể truyền request cache và preference khi xây dựng Search request. Ví dụ với Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class OrderDashboardService {
    private final ElasticsearchClient client;

    public OrderDashboardService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<OrderDocument> loadDashboard()
            throws IOException {
        return client.search(request -> request
                .index("orders")
                .size(0)
                .requestCache(true)
                .preference("orders-dashboard")
                .aggregations("orders_by_region", aggregation -> aggregation
                        .terms(terms -> terms.field("region")))
                .query(query -> query.range(range -> range
                        .date(date -> date
                                .field("order_date")
                                .gte("2026-11-28T00:00:00Z")
                                .lt("2026-11-29T00:00:00Z")))),
                OrderDocument.class);
    }
}
~~~

Ví dụ minh họa cách truyền requestCache và preference cho Search request. Trong ứng dụng thực tế, cần thêm aggregation tương ứng và giữ time boundary ổn định nếu muốn cache request. Builder có thể khác giữa các phiên bản Java API Client; hãy compile với dependency dự án.

Với Spring Data Elasticsearch, có thể dùng NativeQuery/NativeQueryBuilder hoặc ElasticsearchOperations để tạo search request. Tùy phiên bản, abstraction có thể không expose mọi query parameter; khi cần kiểm soát request_cache hoặc preference chính xác, dùng Java API Client trực tiếp cho truy vấn dashboard.

Ứng dụng không cần tự quản lý node query cache hoặc OS page cache. Hãy tập trung tạo query ổn định, mapping đúng, filter context phù hợp và theo dõi hiệu năng qua metrics.

## 21. Quy trình tối ưu cache cho một dashboard

1. Xác định request nào chạy lặp lại và request nào thay đổi liên tục.
2. Tách phần tìm kiếm cần scoring khỏi filter điều kiện.
3. Dùng keyword/date/numeric mapping phù hợp.
4. Chuyển dashboard aggregation sang size 0 nếu không cần hits.
5. Dùng time boundary ổn định khi báo cáo không cần realtime.
6. Dùng preference ổn định để tăng shard cache locality.
7. Đo request cache hit/miss trước và sau thay đổi.
8. Đo query cache stats cho filter lặp lại.
9. Kiểm tra refresh interval và freshness SLA.
10. Kiểm tra OS memory, heap pressure và storage I/O.
11. Benchmark ở concurrency thực tế.
12. Lưu cấu hình tốt nhất và tiếp tục theo dõi sau rollout.

## 22. Bài tập thực hành

### Bài 1 — Phân biệt ba cache

Viết một ví dụ workload cho query cache, request cache và filesystem cache. Giải thích mỗi cache lưu loại dữ liệu nào.

**Kết quả mong đợi:** không nhầm filter result, shard response và file page.

### Bài 2 — Filter context

Chạy cùng filter status/region trong bool.filter nhiều lần. Theo dõi query cache stats.

**Kết quả mong đợi:** nhận biết filter lặp lại có thể được cache theo segment.

### Bài 3 — Query cache và request cache

Chạy query có request_cache=false nhưng giữ filter giống nhau. Quan sát query cache riêng.

**Kết quả mong đợi:** hiểu tắt request cache không đồng nghĩa tắt query cache.

### Bài 4 — Request cache cho aggregation

Chạy cùng aggregation với size=0 và request_cache=true nhiều lần. Theo dõi hit/miss.

**Kết quả mong đợi:** quan sát cache hit cho request ổn định.

### Bài 5 — now và mốc thời gian cố định

So sánh request dùng now-24h với request dùng hai timestamp tuyệt đối.

**Kết quả mong đợi:** hiểu request động có thể không cache được và cách tạo request ổn định.

### Bài 6 — Preference

Chạy request dashboard với preference cố định và không có preference. Quan sát cache locality khi có nhiều replica.

**Kết quả mong đợi:** hiểu preference giúp request lặp lại đến cùng shard copies.

### Bài 7 — Refresh invalidation

Chạy request cache lặp lại, sau đó index thêm document và chờ refresh. Theo dõi request cache stats.

**Kết quả mong đợi:** nhận biết refresh làm request cache entry của shard mất hiệu lực.

### Bài 8 — Filesystem cache

Đo truy vấn sau node restart và sau khi workload đọc lặp lại. Theo dõi OS memory và storage I/O.

**Kết quả mong đợi:** quan sát khác biệt giữa page cache lạnh và ấm.

### Bài 9 — Benchmark

Đo p50/p95/p99 latency, throughput, hit/miss và eviction trước/sau một thay đổi cache.

**Kết quả mong đợi:** đưa ra quyết định tuning dựa trên số liệu.

## 23. Câu hỏi tự kiểm tra

1. Node query cache lưu dữ liệu gì?
2. Vì sao query cache gắn với Lucene segment?
3. Filter context khác query context thế nào?
4. Vì sao bool.filter thường phù hợp với điều kiện không cần scoring?
5. Query cache có lưu toàn bộ search response không?
6. Shard request cache lưu dữ liệu ở cấp nào?
7. Vì sao request cache mặc định ưu tiên size=0?
8. request_cache=true có thể áp dụng cho request trả hits không?
9. Refresh ảnh hưởng request cache như thế nào?
10. Vì sao dùng now có thể làm request không cache được?
11. preference ổn định giúp cache locality ra sao?
12. Filesystem cache lưu dữ liệu gì?
13. Page cache nằm trong JVM heap hay do OS quản lý?
14. Vì sao không nên cấp toàn bộ RAM cho JVM heap?
15. Query cache, request cache và page cache khác nhau về invalidation thế nào?
16. Hit ratio nên tính theo delta hay tổng tích lũy?
17. Eviction tăng có luôn có nghĩa cần tăng cache size không?
18. Vì sao tăng refresh interval có thể cải thiện request cache nhưng ảnh hưởng freshness?
19. Clear Cache API có xóa OS page cache không?
20. Cần đo những chỉ số nào khi benchmark cache?

## 24. Ghi nhớ

**Node query cache** tái sử dụng kết quả filter query theo Lucene segment; nó phù hợp với filter context được lặp lại. **Shard request cache** tái sử dụng kết quả search ở cấp shard; nó phù hợp với dashboard và aggregation có request ổn định, đặc biệt khi size bằng 0 và shard ít refresh. **Filesystem cache** do hệ điều hành quản lý, giữ các trang của Lucene files trong RAM để giảm đọc storage.

Hãy chọn đúng cache theo workload, theo dõi hit/miss/eviction và đo latency cùng tài nguyên. Dùng filter context cho điều kiện không cần scoring, request body ổn định và preference phù hợp cho dashboard, đồng thời dành đủ RAM cho OS page cache. Tăng cache size hoặc refresh interval chỉ sau khi benchmark và xác nhận không làm giảm freshness hay gây heap pressure.
