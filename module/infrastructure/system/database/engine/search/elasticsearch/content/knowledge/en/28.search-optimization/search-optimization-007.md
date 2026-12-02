# Index sorting, routing và thu hẹp tập shard cần truy vấn

Một truy vấn Elasticsearch thường được điều phối đến nhiều shard của các index đích. Mỗi shard phải nhận request, thực hiện phần việc của mình và gửi kết quả về node điều phối để hợp nhất. Khi một truy vấn chỉ cần dữ liệu của một tenant hoặc một khoảng thời gian nhỏ, việc gửi request đến toàn bộ shard có thể tạo ra chi phí mạng, CPU và bộ nhớ không cần thiết.

Có ba kỹ thuật thường được phối hợp để giảm chi phí này:

- **Routing** đưa thao tác ghi và truy vấn đến shard chứa nhóm dữ liệu liên quan.
- **Index sorting** sắp xếp document trong segment theo thứ tự phù hợp với truy vấn, giúp lấy top kết quả nhanh hơn trong một số trường hợp.
- **Shard pre-filtering** và lựa chọn index đích giúp Elasticsearch bỏ qua shard mà metadata cho thấy chắc chắn không có kết quả.

Ba kỹ thuật giải quyết các phần khác nhau của quá trình tìm kiếm. Routing và pre-filtering có thể giảm số shard được truy vấn; index sorting tối ưu việc tìm và thu thập kết quả bên trong shard đã được chọn. Vì vậy, index sorting không thay thế routing, còn một filter trong Query DSL tự nó không đảm bảo Elasticsearch bỏ qua shard.

## 1. Elasticsearch chọn shard cho một search request như thế nào?

Client gửi search request đến một node bất kỳ. Node đó đóng vai trò coordinator, xác định các index hoặc data stream đích, xác định shard cần tham gia, gửi request đến các shard copy phù hợp và hợp nhất kết quả trả về.

Với một truy vấn không có routing và nhắm đến một index gồm sáu primary shard, Elasticsearch thường phải gửi phần truy vấn đến cả sáu shard logic. Replica giúp hệ thống có thêm shard copy để phân phối tải và duy trì khả năng phục vụ; replica không làm giảm số primary shard logic mà truy vấn phải xét.

Có thể hình dung chi phí tìm kiếm qua hai phần:

1. **Fan-out:** coordinator phải gửi request đến bao nhiêu shard và nhận bao nhiêu phản hồi.
2. **Work per shard:** mỗi shard phải đọc bao nhiêu dữ liệu, đánh giá bao nhiêu document và thu thập bao nhiêu kết quả.

Routing và việc thu hẹp index/shard đích tác động chủ yếu đến fan-out. Index sorting tác động chủ yếu đến work per shard khi thứ tự sort của truy vấn phù hợp với thứ tự index.

## 2. Custom routing: đưa dữ liệu liên quan về cùng shard

Mặc định, Elasticsearch dùng document ID làm giá trị routing. Giá trị này được băm để chọn một primary shard trong index. Khi ghi document với custom routing, ứng dụng truyền một giá trị như `tenant_id`, `customer_id` hoặc `account_id`; Elasticsearch dùng giá trị đó để chọn shard.

Nếu nhiều document của cùng tenant được ghi với cùng routing value, chúng sẽ được đưa về cùng một shard khi index dùng routing thông thường. Khi truy vấn chỉ cần tenant đó, client truyền lại routing value để Elasticsearch chỉ gửi search request đến shard tương ứng.

### 2.1. Khai báo mapping và ghi document

Ví dụ index đơn hàng có trường `tenant_id`. Mapping yêu cầu routing để một request ghi thiếu routing bị từ chối sớm, tránh vô tình lưu document theo routing mặc định là `_id`.

```http
PUT orders-v1
{
  "settings": {
    "number_of_shards": 6
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" },
      "total": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

Ghi document với routing là `tenant-42`:

```http
PUT orders-v1/_doc/order-100?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "created_at": "2026-11-28T09:30:00Z",
  "status": "paid",
  "total": 125.50
}
```

Với Bulk API, routing được đặt trong metadata của từng action:

```http
POST _bulk
{ "index": { "_index": "orders-v1", "_id": "order-101", "routing": "tenant-42" } }
{ "tenant_id": "tenant-42", "created_at": "2026-11-28T10:00:00Z", "status": "pending", "total": 80.00 }
```

### 2.2. Truy vấn với cùng routing value

Khi chỉ đọc đơn hàng của `tenant-42`, truyền cùng routing value vào search request:

```http
GET orders-v1/_search?routing=tenant-42
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

`routing=tenant-42` giúp coordinator xác định shard cần truy vấn. Điều kiện `term` trên `tenant_id` vẫn cần thiết để biểu đạt điều kiện nghiệp vụ và kiểm tra dữ liệu. Routing là cơ chế định tuyến request, không phải cơ chế phân quyền hay bộ lọc bảo mật.

Giá trị routing phải nhất quán giữa lúc ghi và lúc đọc. Nếu ghi bằng `routing=tenant-42` nhưng search bằng một routing value khác, shard được truy vấn có thể không chứa document cần tìm và kết quả sẽ thiếu. Nếu bỏ routing khi search, Elasticsearch có thể phải truy vấn tất cả shard, nhưng query filter vẫn tìm được document đã ghi đúng. Các thao tác Get, Update và Delete theo ID cũng cần truyền đúng routing value nếu document được ghi bằng custom routing.

Một search request có thể nhận nhiều routing value, phân tách bằng dấu phẩy:

```http
GET orders-v1/_search?routing=tenant-42,tenant-43
```

Mỗi routing value có thể ánh xạ đến một shard khác nhau. Khi số routing value tăng, số shard được chọn cũng có thể tăng; truyền danh sách tất cả tenant vào request thường làm mất lợi ích của việc thu hẹp fan-out.

### 2.3. Routing qua alias

Alias có thể lưu routing mặc định cho thao tác ghi và tìm kiếm. Cách này hữu ích khi một ứng dụng hoặc một thành phần chỉ làm việc với một tenant cụ thể:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "orders-v1",
        "alias": "tenant-42-orders",
        "index_routing": "tenant-42",
        "search_routing": "tenant-42"
      }
    }
  ]
}
```

Ứng dụng có thể truy vấn alias mà không phải lặp lại routing trong mọi request:

```http
GET tenant-42-orders/_search
{
  "query": {
    "term": {
      "tenant_id": "tenant-42"
    }
  }
}
```

`index_routing` áp dụng cho thao tác ghi qua alias; `search_routing` áp dụng cho thao tác tìm kiếm qua alias. Nếu alias trỏ đến nhiều index, cần bảo đảm routing convention tương thích trên tất cả index đó. Alias filter có thể giới hạn document phù hợp nhưng không nên được xem là thay thế cho search routing khi mục tiêu là giảm số shard được gọi.

## 3. Partitioned routing cho tenant lớn

Routing thông thường đưa tất cả document có cùng routing value về một shard trong mỗi index. Cách này rất hiệu quả khi tenant có kích thước và lưu lượng tương đối đồng đều. Tuy nhiên, một tenant rất lớn hoặc có tốc độ ghi cao có thể biến shard đó thành hot shard, trong khi các shard khác vẫn còn dư tài nguyên.

Elasticsearch hỗ trợ `index.routing_partition_size` để phân tán document có cùng routing value trên một nhóm shard giới hạn. Khi partition size lớn hơn một, routing value xác định partition shard; document ID tiếp tục được dùng để chọn shard bên trong partition. Vì vậy, document của một tenant có thể nằm trên một vài shard thay vì chỉ một shard.

Ví dụ tạo index có tám primary shard và partition size bằng hai:

```http
PUT orders-partitioned-v1
{
  "settings": {
    "number_of_shards": 8,
    "routing_partition_size": 2
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" }
    }
  }
}
```

Khi ghi, ứng dụng vẫn truyền routing theo tenant:

```http
PUT orders-partitioned-v1/_doc/order-200?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "created_at": "2026-11-28T11:00:00Z",
  "status": "paid"
}
```

Khi search với `routing=tenant-42`, Elasticsearch truy vấn các shard thuộc partition của tenant đó. Số shard được truy vấn lớn hơn routing thông thường nhưng vẫn có thể nhỏ hơn nhiều so với toàn bộ tám shard.

Partition size là quyết định thiết kế index và cần được đặt khi tạo index. Giá trị phải nhỏ hơn số primary shard. Tăng partition size có thể phân tán tải ghi của tenant lớn tốt hơn, nhưng cũng làm tăng số shard phải truy vấn cho mỗi request của tenant đó. Hãy chọn giá trị dựa trên phân bố kích thước tenant, tốc độ ghi và tỷ lệ truy vấn; không tăng partition size chỉ vì một shard có lúc sử dụng CPU cao.

## 4. Index sorting: sắp xếp document để lấy top kết quả hiệu quả hơn

Elasticsearch lưu document trong Lucene segment. Index sorting cho phép cấu hình thứ tự sắp xếp document khi segment được tạo và duy trì thứ tự đó qua quá trình merge. Ví dụ, một index log có thể được sắp xếp theo `@timestamp` giảm dần để phục vụ truy vấn lấy các log mới nhất.

Index sorting là cấu hình ở cấp index và phải được thiết lập khi tạo index. Không thể bật hoặc thay đổi thứ tự index sort cho một index đã tồn tại bằng cách cập nhật setting thông thường. Khi cần đổi cách sắp xếp, hãy tạo index mới với setting phù hợp rồi chuyển dữ liệu theo quy trình reindex hoặc rollover của hệ thống.

### 4.1. Cấu hình index sort

Ví dụ index đơn hàng được sắp xếp theo thời gian tạo giảm dần:

```http
PUT orders-sorted-v1
{
  "settings": {
    "number_of_shards": 6,
    "index": {
      "sort.field": ["created_at"],
      "sort.order": ["desc"]
    }
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" }
    }
  }
}
```

Các field dùng để index sort cần có kiểu dữ liệu hỗ trợ sắp xếp và có doc values. Những kiểu thường dùng gồm `keyword`, kiểu số, `date` và `boolean`. Field `text` được phân tích thành token không phù hợp để dùng trực tiếp; nếu cần sort theo nội dung chuỗi, hãy dùng một field `keyword` riêng hoặc multi-field. Nested field không được hỗ trợ làm index sort field.

Có thể cấu hình nhiều field và thứ tự tăng/giảm cho từng field:

```json
{
  "index": {
    "sort.field": ["tenant_id", "created_at"],
    "sort.order": ["asc", "desc"]
  }
}
```

Thứ tự field có ý nghĩa. Với ví dụ trên, `tenant_id` là tiêu chí sắp xếp chính; `created_at` chỉ phân thứ tự tiếp theo trong cùng tenant. Khi field có nhiều giá trị, có thể cấu hình `index.sort.mode` với `min` hoặc `max` để xác định giá trị dùng khi sắp xếp. Cần giữ cho cách xử lý field nhiều giá trị nhất quán với sort của truy vấn.

### 4.2. Để query sort khớp với index sort

Index sorting có thể giúp Elasticsearch kết thúc sớm việc thu thập top document trong từng segment khi sort của truy vấn khớp với thứ tự index sort. Ví dụ, với index sort `created_at desc`, truy vấn lấy hai mươi đơn hàng mới nhất nên dùng cùng thứ tự:

```http
GET orders-sorted-v1/_search
{
  "size": 20,
  "track_total_hits": false,
  "sort": [
    { "created_at": { "order": "desc" } }
  ],
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

`track_total_hits: false` cho phép bỏ qua việc tính tổng số hit chính xác. Nếu ứng dụng yêu cầu tổng hit chính xác, Elasticsearch có thể phải tiếp tục đánh giá document phù hợp thay vì chỉ dừng sau khi đã thu thập đủ top kết quả. Do đó, khả năng early termination phụ thuộc cả vào thứ tự sort và yêu cầu đếm hit.

Index sort không tạo ra một thứ tự toàn cục cho toàn index. Document được sắp xếp trong từng segment; search vẫn phải kết hợp kết quả từ các segment và shard tham gia. Nếu sort của truy vấn khác thứ tự index sort, Elasticsearch vẫn trả kết quả đúng theo sort được yêu cầu nhưng có thể không tận dụng được lợi ích early termination.

### 4.3. Chi phí của index sorting

Sắp xếp document làm tăng công việc trong quá trình indexing, tạo segment và merge. Điều này có thể làm giảm tốc độ ingest hoặc tăng áp lực merge, đặc biệt khi index nhận lưu lượng ghi lớn. Index sort thường phù hợp với workload đọc nhiều, truy vấn top N lặp lại theo một vài thứ tự ổn định.

Không nên cấu hình index sort theo mọi field mà ứng dụng có thể sort. Hãy bắt đầu từ truy vấn quan trọng nhất, xác định thứ tự sort thực tế, rồi đo cả thời gian search lẫn tốc độ indexing trước và sau thay đổi.

## 5. Thu hẹp tập index và shard được truy vấn

Routing là một cách chọn shard có chủ đích. Ngoài ra, có thể giảm fan-out bằng cách giới hạn index đích và để Elasticsearch loại shard không thể có kết quả.

### 5.1. Chọn index hoặc data stream phù hợp

Nếu dữ liệu được chia theo thời gian, hãy nhắm đến data stream, alias hoặc nhóm index có phạm vi thời gian cần thiết. Ví dụ, truy vấn dữ liệu ngày 28/11 không nên vô tình nhắm đến toàn bộ index log của nhiều năm.

```http
GET logs-2026.11.28,logs-2026.11.29/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

Tên index trong ví dụ chỉ là minh họa. Trong hệ thống thực tế, nên dùng data stream hoặc alias ổn định để ứng dụng không phải tự quản lý danh sách index vật lý sau mỗi lần rollover.

### 5.2. Shard pre-filtering và `can_match`

Khi request nhắm đến nhiều shard, Elasticsearch có thể chạy một bước pre-filter trước pha query chính. Ở bước này, shard kiểm tra liệu query có khả năng khớp dữ liệu dựa trên metadata mà shard nắm giữ hay không. Nếu shard xác định chắc chắn không thể có kết quả, coordinator có thể bỏ qua shard đó trong pha query chính.

Ví dụ thường gặp là query range trên field thời gian đối với các index hoặc shard có phạm vi dữ liệu khác nhau. Nếu khoảng thời gian truy vấn không giao với phạm vi dữ liệu của một shard, shard đó có thể bị loại khỏi request chính.

Tham số `pre_filter_shard_size` điều khiển ngưỡng số shard để kích hoạt bước pre-filter. Ví dụ:

```http
GET logs-*/_search?pre_filter_shard_size=64
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

Pre-filtering không đảm bảo loại được shard trong mọi query. Khả năng bỏ qua phụ thuộc vào query và metadata có sẵn. Hãy giữ điều kiện thời gian rõ ràng, chọn phạm vi index hợp lý và chỉ thay đổi ngưỡng pre-filter sau khi quan sát workload thực tế.

### 5.3. Phân biệt shard pruning với các tham số khác

Một số tham số có thể thay đổi cách search được thực thi nhưng không trực tiếp thu hẹp tập shard logic:

| Cơ chế | Tác động chính | Có tự giảm số shard cần query không? |
| --- | --- | --- |
| `routing` | Chọn shard theo routing value | Có |
| `search_routing` của alias | Áp dụng routing mặc định cho search qua alias | Có |
| Giới hạn index/data stream đích | Giảm số index và shard nằm trong phạm vi request | Có |
| `can_match` pre-filter | Bỏ qua shard được xác định chắc chắn không thể khớp | Có, khi đủ điều kiện |
| Query `term` hoặc `range` trong filter | Giảm document phù hợp bên trong shard | Không đảm bảo |
| `preference` | Ảnh hưởng việc chọn shard copy/replica phục vụ request | Không |
| `size` | Giới hạn số hit trả về client | Không |
| `terminate_after` | Giới hạn số document được thu thập trên mỗi shard | Không |

Phân biệt các cơ chế này giúp tránh tối ưu nhầm chỗ. Ví dụ, giảm `size` từ 100 xuống 10 không làm coordinator bớt gửi request đến shard. Thêm `term` filter có thể giảm lượng document cần đánh giá, nhưng nếu không có routing hoặc điều kiện pre-filter phù hợp thì toàn bộ shard trong phạm vi index vẫn có thể được gọi.

## 6. Kết hợp routing và index sorting trong một luồng truy vấn

Giả sử hệ thống quản lý đơn hàng có nhiều tenant. Phần lớn truy vấn lấy các đơn mới nhất của một tenant, trong khi một số tenant lớn tạo ra lượng ghi cao. Có thể thiết kế như sau:

1. Dùng `tenant_id` làm custom routing để truy vấn tenant không phải fan-out đến mọi shard.
2. Dùng partitioned routing nếu một tenant đơn lẻ tạo ra hot shard; chọn partition size dựa trên số shard và lưu lượng thực tế.
3. Sắp xếp index theo `created_at desc` nếu truy vấn top đơn hàng mới nhất chiếm tỷ trọng lớn.
4. Giữ điều kiện `tenant_id` trong filter để biểu đạt phạm vi dữ liệu của nghiệp vụ.
5. Với dữ liệu lưu theo thời gian, giới hạn index hoặc data stream theo khoảng thời gian và tận dụng pre-filter khi metadata cho phép.

Một request kết hợp routing và index sort có thể trông như sau:

```http
GET orders-sorted-v1/_search?routing=tenant-42
{
  "size": 20,
  "track_total_hits": false,
  "sort": [
    { "created_at": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        { "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
        }},
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

Trong request này, routing thu hẹp shard được gọi; filter xác định tenant, khoảng thời gian và trạng thái cần lấy; sort khớp với index sort để hỗ trợ thu thập top kết quả. Mỗi phần có vai trò riêng, và hiệu quả cuối cùng phụ thuộc vào phân bố dữ liệu cũng như tỷ lệ truy vấn thực tế.

## 7. Các lỗi thiết kế thường gặp

### Dùng một routing value cho gần như toàn bộ dữ liệu

Nếu tất cả document đều dùng cùng một routing value, phần lớn dữ liệu sẽ dồn vào một shard. Shard đó có thể trở thành điểm nóng về indexing, search và merge. Chọn routing key có khả năng phân tán workload; với dữ liệu multi-tenant, cần xem xét cả số lượng tenant và chênh lệch kích thước giữa các tenant.

### Không truyền routing nhất quán

Một đường ghi dùng `tenant_id`, trong khi đường ghi khác bỏ routing hoặc dùng một biểu thức khác có thể làm dữ liệu cùng tenant nằm trên nhiều shard. Khi search theo một routing value, các document bị ghi sai routing sẽ không xuất hiện. Hãy chuẩn hóa routing tại lớp truy cập dữ liệu và kiểm tra cả Bulk API, retry, reindex cũng như các tác vụ cập nhật/xóa.

### Dùng routing làm ranh giới bảo mật

Routing chỉ chọn shard. Người dùng có thể gửi request với routing value khác nếu API cho phép họ tự chỉ định tham số đó. Backend phải xác thực tenant từ danh tính đã được kiểm tra, tự gắn routing và vẫn áp dụng điều kiện phân quyền tương ứng trong query.

### Chọn partition size quá lớn

Partition size lớn giúp một tenant phân tán tải trên nhiều shard nhưng làm tăng số shard phải tham gia vào mỗi truy vấn tenant đó. Chọn partition size bằng cách cân bằng giữa hot shard và fan-out, sau đó đo lại p95/p99 latency và tốc độ ingest.

### Mong đợi index sorting giảm số shard

Index sorting không chọn shard. Nếu request vẫn nhắm đến hàng trăm shard, mỗi shard vẫn phải nhận và xử lý phần việc của nó. Hãy xử lý fan-out bằng index target, routing hoặc pre-filter; dùng index sorting để tối ưu công việc trên shard được chọn.

### Bật index sorting mà không đo chi phí ghi

Index sorting có thể cải thiện top-N search nhưng làm tăng công việc khi tạo và merge segment. Nếu workload ingest là ưu tiên chính hoặc các query dùng nhiều kiểu sort khác nhau, lợi ích có thể không bù được chi phí. Đo cả search latency, indexing throughput và merge activity.

## 8. Quy trình đánh giá trong môi trường thực tế

Trước khi thay đổi index hoặc routing strategy, hãy lấy baseline từ workload đại diện: tỷ lệ truy vấn theo tenant, số shard trung bình mỗi request chạm tới, kích thước tenant lớn nhất, tốc độ ghi, p50/p95/p99 search latency và indexing throughput.

Sau khi thay đổi, kiểm tra các điểm sau:

- **Tính đúng:** so sánh kết quả truy vấn có routing với truy vấn đầy đủ trên cùng tập dữ liệu; kiểm tra các trường hợp tenant lớn, nhiều routing value và thao tác Get/Update/Delete.
- **Phân bố shard:** quan sát document count, indexing rate và tải search theo shard để phát hiện hot shard hoặc phân bố mất cân bằng.
- **Fan-out:** xác nhận request theo tenant thực sự chỉ chạm vào shard dự kiến; kiểm tra số index/shard đích của truy vấn theo thời gian.
- **Lợi ích index sort:** dùng cùng query, dữ liệu và tải để so sánh latency trước/sau; giữ nguyên yêu cầu `track_total_hits` trong các lần so sánh.
- **Chi phí ingest:** theo dõi tốc độ bulk indexing, segment creation và merge sau khi bật index sorting.
- **Độ ổn định:** chạy thử với tải đồng thời và phân bố tenant gần với production, không chỉ với một tenant nhỏ trong môi trường phát triển.

Có thể dùng Profile API để hiểu query phase của một truy vấn cụ thể, nhưng Profile tạo thêm overhead và không nên là phép đo latency duy nhất. Kết hợp số liệu cluster, shard, slow logs và benchmark ngoài để đánh giá toàn bộ request path.

Khi tạo index mới qua rollover, cần áp dụng lại các setting index sort và routing partition tương ứng cho index mới. Kiểm tra mapping và setting của tất cả backing index phía sau alias hoặc data stream; một alias có thể trỏ đến các index được tạo ở những thời điểm khác nhau với cấu hình khác nhau.

## 9. Checklist thiết kế

- [ ] Truy vấn có phạm vi tenant hoặc nhóm dữ liệu rõ ràng và có routing key ổn định.
- [ ] Tất cả đường ghi, Bulk API, retry và tác vụ cập nhật/xóa dùng đúng routing value.
- [ ] Mapping yêu cầu routing nếu ứng dụng không cho phép document thiếu custom routing.
- [ ] Routing key không dồn phần lớn lưu lượng vào một shard; tenant lớn đã được đánh giá riêng.
- [ ] Partition size được chọn dựa trên fan-out và mức độ phân tán tải.
- [ ] Index sort phản ánh thứ tự sort phổ biến, dùng field có doc values và được cấu hình từ lúc tạo index.
- [ ] Query sort khớp với index sort; yêu cầu đếm total hits được cân nhắc rõ ràng.
- [ ] Search target được giới hạn bằng index, alias hoặc data stream phù hợp; query thời gian có khoảng `gte`/`lt` rõ ràng.
- [ ] Đã phân biệt routing, pre-filtering, query filter, `preference`, `size` và `terminate_after` khi phân tích fan-out.
- [ ] Đã đo cả search latency, indexing throughput, merge activity và tính đúng của kết quả.

Khi routing, index sorting và shard pre-filtering được thiết kế theo đúng workload, Elasticsearch có thể giảm lượng shard phải tham gia và giảm công việc cần làm trên từng shard. Hiệu quả phụ thuộc vào routing convention, phân bố dữ liệu, cấu hình index và hình dạng truy vấn; cần xác nhận bằng số liệu của chính hệ thống trước khi áp dụng rộng rãi.
