# Giảm chức năng tìm kiếm khi cluster gặp sự cố

Một hệ thống tìm kiếm có thể tiếp tục phục vụ người dùng khi một node, một shard copy hoặc một remote cluster gặp sự cố, nhưng kết quả có thể không còn đầy đủ hoặc độ trễ tăng cao. Thiết kế **graceful degradation** giúp dịch vụ duy trì phần chức năng còn an toàn, thông báo rõ giới hạn dữ liệu và tránh để retry hoặc truy vấn nặng làm sự cố lan rộng.

Bài học thuộc chương **Sẵn sàng và liên cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung đi từ trạng thái green/yellow/red, shard availability và partial search results đến timeout, circuit breaker ở ứng dụng, fallback cache, Cross-cluster Search (CCS), cấu hình remote cluster optional/required và cách kiểm chứng trạng thái từng cluster.

Nguyên tắc xuyên suốt là: **phân biệt kết quả rỗng với kết quả không đầy đủ; phân biệt dữ liệu cũ với dữ liệu mới; chỉ bỏ qua nguồn dữ liệu đã được xác định là optional; giữ nguyên quyền truy cập và điều kiện nghiệp vụ trong mọi chế độ dự phòng**.

## 1. Graceful degradation trong tìm kiếm

Graceful degradation là cách dịch vụ tiếp tục cung cấp một phần giá trị khi một dependency không còn đáp ứng đầy đủ. Với Elasticsearch, sự cố có thể giới hạn ở một replica, một primary shard, một node, toàn bộ cluster hoặc một remote cluster trong truy vấn liên cluster.

Ví dụ một trang tìm kiếm sản phẩm có thể có các chức năng:

- Tìm sản phẩm theo từ khóa.
- Lọc theo thương hiệu, giá và tồn kho.
- Hiển thị tổng số kết quả và facet.
- Sắp xếp theo mức độ liên quan, giá hoặc độ mới.
- Gợi ý autocomplete.
- Kết hợp dữ liệu sản phẩm hiện tại với dữ liệu lưu trữ ở remote cluster.

Khi cluster thiếu một replica, tìm kiếm vẫn có thể chạy đầy đủ trên primary shards đang hoạt động nhưng khả năng chịu lỗi giảm. Khi một primary shard không có bản sao hoạt động, dữ liệu thuộc shard đó có thể không truy cập được. Khi một remote cluster không kết nối được, CCS có thể bỏ qua nguồn đó nếu được cấu hình optional. Khi toàn bộ Elasticsearch không truy cập được, ứng dụng cần dùng cache phù hợp hoặc trả trạng thái unavailable.

Không phải mọi chức năng đều nên bị tắt cùng lúc. Hãy xác định phần nào có thể giảm, phần nào phải giữ chính xác và phần nào phải từ chối phục vụ nếu thiếu dữ liệu.

### 1.1. Mục tiêu của chế độ suy giảm

Một thiết kế tốt hướng tới bốn mục tiêu:

1. Giữ endpoint phản hồi trong deadline hợp lý.
2. Bảo toàn tính đúng đắn và quyền truy cập của dữ liệu được trả về.
3. Thông báo rõ kết quả đầy đủ, một phần hay lấy từ cache.
4. Giới hạn tải phát sinh để hệ thống có thời gian phục hồi.

Graceful degradation không có nghĩa là luôn trả HTTP 200. Nếu dữ liệu thiếu khiến kết quả có thể gây quyết định sai, trả lỗi rõ ràng là lựa chọn an toàn hơn.

### 1.2. Phân biệt các trạng thái kết quả

| Trạng thái ứng dụng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Complete | Tất cả nguồn bắt buộc và shard liên quan hoàn tất | Search không timeout, không shard failure |
| Partial | Một số shard hoặc nguồn optional không đóng góp dữ liệu | CCS bỏ qua một remote cluster |
| Stale | Kết quả lấy từ cache hoặc bản sao có độ trễ đã biết | Cache kết quả phổ biến cập nhật cách đây 3 phút |
| Unavailable | Không thể tạo kết quả đáng tin cậy | Không có primary shard cần thiết và không có fallback |
| Empty | Search hoàn tất nhưng không có document khớp | 0 hits, không có lỗi hay nguồn bị bỏ qua |

Không gộp Empty, Partial và Unavailable thành cùng một response rỗng. Nếu giao diện hiển thị “Không tìm thấy kết quả” trong khi Elasticsearch thực tế bị lỗi, người dùng có thể hiểu sai dữ liệu.

## 2. Hiểu cluster health trước khi giảm chức năng

Elasticsearch báo cluster health bằng ba trạng thái chính:

| Trạng thái | Ý nghĩa về shard | Tác động thường gặp |
| --- | --- | --- |
| Green | Tất cả primary và replica shards được cấp phát | Đủ số shard copies theo cấu hình |
| Yellow | Tất cả primary shards được cấp phát, có replica chưa được cấp phát | Search vẫn có thể truy cập dữ liệu; redundancy giảm và tải có thể tập trung |
| Red | Có ít nhất một primary shard chưa được cấp phát | Dữ liệu của shard đó không khả dụng; search trên index bị ảnh hưởng có thể lỗi hoặc trả partial results |

Health của index được quyết định bởi shard có trạng thái xấu nhất trong index. Cluster health toàn cục cũng bị chi phối bởi index xấu nhất. Vì vậy, một cluster red không nhất thiết mọi index đều không thể search; cần kiểm tra health của index mà request thực sự sử dụng.

### 2.1. Yellow không đồng nghĩa search đã hỏng

Khi cluster yellow, primary shard vẫn hoạt động. Search có thể tiếp tục dùng primary copies. Tuy nhiên:

- Một replica copy không còn để phục vụ failover hoặc phân phối search.
- Tải có thể dồn lên ít node hơn.
- Một lỗi node tiếp theo có thể làm primary shard mất khả năng phục vụ.
- Một số thao tác quản trị hoặc lifecycle có thể bị trì hoãn cho tới khi health phục hồi.

Không tự động tắt search chỉ vì cluster yellow. Hãy giảm tải không thiết yếu nếu cần, cảnh báo vận hành và ưu tiên phục hồi replica.

### 2.2. Red chỉ ra primary shard chưa sẵn sàng

Khi primary shard unassigned, dữ liệu nằm trong shard đó không có bản sao hoạt động để phục vụ request. Search vào index bị ảnh hưởng có thể:

- Trả kết quả partial nếu cho phép partial results.
- Trả lỗi nếu request yêu cầu all-or-nothing.
- Không trả kết quả nếu tất cả shard cần thiết đều không sẵn sàng.

Một index khác vẫn có thể search đầy đủ nếu các shard của nó hoạt động. Vì vậy, kiểm tra index-level health trước khi kết luận toàn bộ search service bị outage.

### 2.3. Kiểm tra cluster và index health

~~~http
GET /_cluster/health?filter_path=status,active_shards,unassigned_shards,unassigned_primary_shards
~~~

Kiểm tra index cụ thể:
~~~http
GET /_cluster/health/catalog-products?level=shards
~~~

Xem shard allocation:
~~~http
GET /_cat/shards/catalog-products?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
~~~

Nếu shard unassigned, dùng allocation explain để biết lý do:
~~~http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "catalog-products",
  "shard": 0,
  "primary": true
}
~~~

Không ép allocate stale shard hoặc xóa dữ liệu shard để đổi health sang green khi chưa xác định bản sao nào có dữ liệu đúng.

## 3. Shard availability và search routing

Mỗi primary shard có thể có một hoặc nhiều replica copies. Search request có thể được gửi tới một shard copy đủ điều kiện, không nhất thiết luôn tới primary.

Elasticsearch mặc định dùng **adaptive replica selection** để chọn node dựa trên các tín hiệu như:

- Thời gian phản hồi trước đó giữa coordinating node và node đích.
- Thời gian node đó xử lý các search trước.
- Độ dài queue của search thread pool trên node.
- Shard allocation awareness và các bản sao đủ điều kiện.

Cơ chế này giúp tránh gửi search vào node đang quá tải khi có replica khác khỏe hơn.

### 3.1. Khi một node mất kết nối

Nếu node chứa một shard copy bị lỗi:

1. Cluster phát hiện node rời cluster.
2. Nếu còn một shard copy active, Elasticsearch có thể tiếp tục phục vụ dữ liệu từ copy đó.
3. Replica còn lại có thể được promote thành primary nếu cần.
4. Cluster tìm cách phục hồi redundancy bằng cách cấp phát replica mới.
5. Search routing chọn các shard copies còn hoạt động.

Trong khoảng chuyển trạng thái, request có thể tăng latency hoặc gặp lỗi tạm thời. Ứng dụng nên có deadline và retry giới hạn cho các lỗi phù hợp.

### 3.2. Không có shard copy khả dụng

Nếu không còn primary hoặc replica active cho shard cần search, dữ liệu thuộc shard đó không thể được truy vấn tại thời điểm đó. Replica không phải backup độc lập; nếu mọi bản sao bị mất hoặc hỏng, cần quy trình restore từ snapshot hoặc nguồn dữ liệu khác.

### 3.3. Search routing và preference

Mặc định, Elasticsearch chọn các shard copies đủ điều kiện. Có thể dùng preference để giới hạn hoặc ổn định lựa chọn shard trong một số use case:

~~~http
GET /catalog-products/_search?preference=_local
~~~

Giá trị **_local** ưu tiên shard copy trên node nhận request và có thể fallback sang node khác nếu không có copy local. Preference tùy chỉnh có thể giúp request lặp lại dùng cùng shard copies để tăng cache locality, nhưng shard relocation hoặc failure có thể làm thay đổi routing.

Không dùng preference để cố định request vào một node đang lỗi hoặc để thay thế cơ chế failover.

## 4. Partial search results và hợp đồng dữ liệu

Search API mặc định cho phép trả partial results khi shard failures hoặc shard request timeout xảy ra. Query parameter **allow_partial_search_results** có thể điều khiển hành vi từng request. Giá trị mặc định hiện hành là **true**; có thể đặt cluster default bằng **search.default_allow_partial_results**.

### 4.1. Cho phép partial results

~~~http
GET /catalog-products/_search?allow_partial_search_results=true
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Khi có shard failure, response có thể chứa hits từ shard thành công và metadata mô tả shard lỗi. Đây là lựa chọn phù hợp khi sản phẩm chấp nhận kết quả một phần, chẳng hạn tìm kiếm khám phá không mang tính quyết định.

### 4.2. Yêu cầu kết quả đầy đủ

~~~http
GET /catalog-products/_search?allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "term": {
      "sku": "SKU-1001"
    }
  }
}
~~~

Nếu shard failure xảy ra, request trả lỗi thay vì trả partial results. Dùng chế độ nghiêm ngặt khi tính đầy đủ là điều kiện bắt buộc, ví dụ tra cứu tồn kho cho giao dịch hoặc báo cáo đối soát.

Chọn chế độ theo hợp đồng nghiệp vụ. Không bật partial results cho mọi API chỉ vì muốn giảm HTTP 5xx.

### 4.3. Đọc metadata trong response

Một response search có các trường cần kiểm tra:
~~~json
{
  "took": 38,
  "timed_out": false,
  "_shards": {
    "total": 8,
    "successful": 7,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 3,
        "index": "catalog-products",
        "reason": {
          "type": "no_shard_available_action_exception",
          "reason": "No shard available"
        }
      }
    ]
  },
  "hits": {
    "total": {
      "value": 120,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

Ứng dụng cần đọc ít nhất:

- **timed_out**: có shard vượt thời gian search cho phép hay không.
- **_shards.failed**: số shard không trả kết quả thành công.
- **_shards.failures**: chi tiết lỗi shard.
- **_shards.successful**: số shard hoàn tất.
- **hits.total.relation**: **eq** là số đếm chính xác; **gte** là cận dưới.
- **terminated_early**: query có bị dừng sớm theo **terminate_after** hay không.

**_shards.skipped** thường có thể phản ánh shard được bỏ qua hợp lệ trong can-match prefilter; không tự động xem mọi skipped shard là lỗi.

### 4.4. HTTP 200 không chứng minh kết quả đầy đủ

Khi **allow_partial_search_results=true**, Elasticsearch có thể trả HTTP 200 kèm **timed_out=true** hoặc **_shards.failed > 0**. Ứng dụng phải đánh giá metadata và hợp đồng dữ liệu trước khi gắn nhãn response là complete.

Nếu ứng dụng chỉ kiểm tra HTTP status, người dùng có thể nhận kết quả thiếu mà không được thông báo.

### 4.5. Phân biệt count chính xác và count giới hạn

**hits.total.relation = gte** có thể xuất hiện khi **track_total_hits** đặt ngưỡng hoặc tắt exact count. Điều này không nhất thiết là shard failure. Giao diện phải hiểu đây là số lượng tối thiểu hoặc không có exact count, không hiển thị như tổng chính xác.

### 4.6. Early termination

**terminate_after** có thể dừng thu thập hits sớm trên từng shard. Nếu response có **terminated_early: true**, kết quả đã được giới hạn theo yêu cầu. Chỉ dùng cho chức năng kiểm tra có/không hoặc use case chấp nhận giới hạn; không dùng làm cách âm thầm cắt kết quả cho chức năng yêu cầu ranking đầy đủ.

## 5. Timeout và deadline khi Elasticsearch chậm

Mặc định, search request không tự timeout ở cấp search nếu không cấu hình. Có thể truyền **timeout** trong Search API để giới hạn thời gian query phase trên từng shard.

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "timeout": "150ms",
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Timeout này áp dụng riêng theo shard, bắt đầu khi query phase trên shard đó chạy. Nó không phải deadline tổng bao phủ toàn bộ network, queue, fetch, coordinator reduction và xử lý ở application. Khi một shard vượt timeout, response có thể có **timed_out: true** và kết quả không đầy đủ.

### 5.1. Ba lớp timeout

| Lớp | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Client/application deadline | 500 ms cho toàn request API | Giới hạn thời gian người dùng chờ |
| Elasticsearch search timeout | 150 ms trong body search | Giới hạn query phase trên mỗi shard |
| Gateway/proxy timeout | 700 ms | Giới hạn thời gian kết nối và chờ upstream |

Các timeout phải có thứ tự và ngân sách rõ ràng. Nếu proxy timeout trước application, ứng dụng có thể vẫn tiếp tục xử lý request đã bị người dùng bỏ. Nếu application deadline quá ngắn so với Elasticsearch, nhiều request có thể bị hủy trong khi tài nguyên đã được sử dụng.

### 5.2. Deadline tổng ở application

Ứng dụng nên truyền một deadline tổng cho search operation và hủy công việc khi deadline hết nếu client/API hỗ trợ. Search timeout phía Elasticsearch là một lớp bảo vệ bổ sung, không thay thế deadline tổng.

Có thể cấu hình cluster-level default search timeout bằng setting **search.default_search_timeout** ở các phiên bản hỗ trợ. Kiểm tra version và hành vi setting trước khi áp dụng toàn cluster vì nó ảnh hưởng mọi search request không có timeout riêng.

### 5.3. Timeout không đồng nghĩa kết quả rỗng

Nếu **timed_out=true**, không hiển thị “Không tìm thấy kết quả”. Gắn trạng thái partial hoặc timeout và áp dụng chính sách fallback phù hợp. Nếu tính đầy đủ bắt buộc, trả lỗi có thể retry hoặc thông báo dịch vụ tạm thời không khả dụng.

## 6. Giảm công việc tìm kiếm khi cluster chịu tải

Khi cluster thiếu tài nguyên, cần giảm công việc không thiết yếu trước khi queue và circuit breaker tiếp tục tăng.

Các cách giảm chi phí có thể gồm:

- Giới hạn **size** và số field trả về.
- Tắt exact hit count nếu giao diện không cần.
- Bỏ aggregation/facets không thiết yếu trong chế độ suy giảm.
- Giới hạn thời gian range và số index được truy vấn.
- Hạn chế deep pagination.
- Tạm tắt autocomplete hoặc suggest tốn tài nguyên.
- Giới hạn concurrency ở application.
- Rate limit các client hoặc tenant gây burst.
- Ưu tiên query đơn giản và truy vấn dữ liệu gần đây.

### 6.1. Chế độ search cơ bản

Ví dụ request đầy đủ có hits và facets:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "size": 24,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand.keyword",
        "size": 20
      }
    }
  }
}
~~~

Chế độ suy giảm có thể bỏ aggregation, giới hạn hit count và chỉ trả một trang nhỏ:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "size": 12,
  "track_total_hits": false,
  "_source": [
    "name",
    "brand",
    "price",
    "thumbnail"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
~~~

Đây là thay đổi hợp lệ khi product contract cho phép ẩn exact count và facets. Không bỏ filter quyền truy cập, tenant hoặc điều kiện bảo mật khi chuyển sang chế độ nhẹ hơn.

### 6.2. Không thay đổi semantics âm thầm

Nếu bỏ aggregation, count hoặc một filter có ảnh hưởng kết quả, phải phản ánh điều đó trong response hoặc UI. Không nên trả facet từ cache cũ nhưng hits mới mà không cho biết thời điểm dữ liệu khác nhau.

### 6.3. Ưu tiên theo loại query

Một chính sách mẫu:

| Query class | Khi tải cao | Lý do |
| --- | --- | --- |
| Exact lookup theo ID/SKU | Ưu tiên | Thường có chi phí thấp và có giá trị trực tiếp |
| Search từ khóa cơ bản | Giữ với giới hạn hit | Duy trì chức năng chính |
| Faceted aggregation | Giảm hoặc tạm tắt | Có thể tốn CPU/heap |
| Autocomplete | Rate limit hoặc tạm tắt | Lưu lượng cao, nhiều request lặp |
| Reporting dài hạn | Chuyển sang async hoặc hoãn | Không cần cạnh tranh với interactive search |
| Vector/hybrid search nặng | Giảm candidate hoặc fallback lexical | Có thể tiêu thụ nhiều tài nguyên |

Thứ tự ưu tiên phải dựa trên SLA và giá trị nghiệp vụ của hệ thống, không phải quy tắc chung cho mọi sản phẩm.

## 7. Circuit breaker, bulkhead và retry ở application

Nếu Elasticsearch chậm hoặc trả 429, application có thể vô tình làm sự cố nặng hơn bằng cách gửi thêm request, retry đồng loạt hoặc giữ quá nhiều request đang chờ.

### 7.1. Circuit breaker ở application

Circuit breaker ở application thường có ba trạng thái:

- **Closed**: request được phép đi tới Elasticsearch; theo dõi lỗi và latency.
- **Open**: tạm ngừng gửi request tới dependency khi lỗi vượt ngưỡng; dùng fallback hoặc trả unavailable.
- **Half-open**: cho một số request thử nghiệm đi qua để xác định dependency đã hồi phục chưa.

Circuit breaker giúp giảm request vô ích khi dependency đang outage. Nó khác với Elasticsearch circuit breaker: Elasticsearch circuit breaker bảo vệ JVM heap của node; application circuit breaker bảo vệ luồng gọi dependency và tránh cascading failure.

### 7.2. Bulkhead và concurrency limit

Tách pool hoặc semaphore cho các nhóm search khác nhau:

- Interactive search.
- Autocomplete.
- Reporting/aggregation.
- Cross-cluster search.

Nếu reporting chiếm hết connection hoặc worker của ứng dụng, interactive search có thể bị ảnh hưởng. Bulkhead giới hạn mức tài nguyên một nhóm được phép sử dụng.

### 7.3. Retry có giới hạn

Elasticsearch có thể trả HTTP 429 **TOO_MANY_REQUESTS** khi thread pool hoặc tài nguyên bị bão hòa. Có thể retry một số request, nhưng cần exponential backoff và jitter để tránh mọi client retry cùng lúc.

Nguyên tắc:

- Giới hạn số lần retry và tổng retry budget.
- Chỉ retry lỗi tạm thời; không retry lỗi mapping, authentication hoặc query syntax.
- Tôn trọng deadline tổng của request.
- Thêm jitter vào thời gian chờ.
- Giảm concurrency khi 429 tăng kéo dài.
- Không retry ngay lập tức trong vòng lặp.
- Không retry một request đã hết hạn hoặc người dùng đã hủy.

Search request là thao tác đọc nên thường có thể retry có giới hạn; tuy nhiên retry vẫn tiêu thụ tài nguyên và có thể trả snapshot dữ liệu khác nếu index thay đổi giữa hai lần.

### 7.4. Không tăng queue chỉ để che overload

Queue dài làm request chờ lâu và giữ thêm công việc trong bộ nhớ. Khi rejection tăng, điều tra query cost, node hotspot, CPU/heap, disk, traffic burst và shard fan-out. Điều tiết tải thường hiệu quả hơn việc chỉ tăng queue capacity.

## 8. Cache và fallback khi Elasticsearch không khả dụng

Cache là một lựa chọn dự phòng hữu ích cho các truy vấn phổ biến hoặc dữ liệu ít thay đổi. Cache cần có freshness metadata và được thiết kế theo quyền truy cập.

### 8.1. Các kiểu fallback

| Fallback | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Cache kết quả phổ biến | Query lặp lại, dữ liệu thay đổi chậm | Có thể stale |
| Cache theo danh mục/landing page | Trang chủ, danh mục nổi bật | Không đáp ứng query tùy ý |
| Danh sách curated/static | Tìm kiếm khám phá không bắt buộc cá nhân hóa | Nội dung ít linh hoạt |
| Replica/DR cluster đã đồng bộ | Cần tiếp tục search khi cluster chính lỗi | Có replication lag và quy trình chuyển hướng |
| Thông báo unavailable | Không có fallback đủ tin cậy | Người dùng không thể search tạm thời |

Không gọi một fallback cache là kết quả live. Response cần cho biết nguồn và thời điểm dữ liệu được tạo.

### 8.2. Cache key phải chứa ngữ cảnh quyền

Nếu kết quả phụ thuộc tenant, user role, region hoặc ACL, cache key phải bao gồm các yếu tố ảnh hưởng đến tập kết quả. Không dùng cache chung cho các user khác quyền nếu có thể làm lộ document.

Mọi fallback phải giữ lại tenant filter, access-control filter và chính sách ẩn dữ liệu. Không bỏ security filter để “cứu” search.

### 8.3. Cache freshness và stale-while-revalidate

Một chiến lược có thể:

1. Dùng cache mới trong TTL bình thường.
2. Khi Elasticsearch chậm, trả cache còn trong stale window và đánh dấu **stale**.
3. Chỉ refresh cache khi dependency hồi phục và request được giới hạn.
4. Khi dữ liệu vượt stale window hoặc rủi ro nghiệp vụ cao, trả unavailable.

Stale-while-revalidate không phù hợp với dữ liệu cần chính xác tức thời như tồn kho để checkout, trạng thái thanh toán hoặc quyền truy cập.

### 8.4. Không biến lỗi thành empty cache entry

Nếu request tới Elasticsearch lỗi, không lưu response lỗi như một kết quả tìm kiếm rỗng. Cache negative result chỉ khi search thực sự hoàn tất và xác nhận không có hits, đồng thời có TTL hợp lý.

## 9. Thiết kế response cho partial, stale và unavailable

API application nên cung cấp trạng thái rõ ràng để frontend và downstream service không phải tự suy luận từ HTTP status.

Ví dụ response partial:

~~~json
{
  "status": "partial",
  "results": {
    "items": [],
    "total": null,
    "total_relation": "unknown"
  },
  "degradation": {
    "reason": "remote_cluster_unavailable",
    "omitted_sources": [
      "archive"
    ],
    "message": "Một phần dữ liệu lưu trữ hiện chưa khả dụng."
  },
  "data_as_of": "2026-11-29T10:15:00Z"
}
~~~

Ví dụ response stale:

~~~json
{
  "status": "stale",
  "results": {
    "items": []
  },
  "degradation": {
    "reason": "search_cluster_unavailable",
    "source": "application_cache",
    "message": "Đang hiển thị dữ liệu đã lưu gần nhất."
  },
  "data_as_of": "2026-11-29T10:12:00Z"
}
~~~

Ví dụ unavailable:

~~~json
{
  "status": "unavailable",
  "error": {
    "code": "SEARCH_TEMPORARILY_UNAVAILABLE",
    "message": "Tìm kiếm tạm thời không khả dụng. Vui lòng thử lại sau."
  }
}
~~~

Đây là response contract ở application, không phải schema mặc định của Elasticsearch.

### 9.1. Gợi ý ánh xạ trạng thái

| Tình huống | Trạng thái ứng dụng | Hành vi HTTP có thể chọn |
| --- | --- | --- |
| Search đầy đủ | complete | 200 |
| Partial results được nghiệp vụ chấp nhận | partial | 200 với metadata rõ |
| Dữ liệu từ cache | stale | 200 với freshness rõ |
| Dependency quá tải và không có fallback | unavailable | 503 |
| Request không hợp lệ | client error | 4xx |
| Người dùng không có quyền | forbidden | 403 |

Không trả 200 cho mọi trường hợp. Status code phải nhất quán với API contract và client behavior.

## 10. Khi nào nên chấp nhận partial results?

Partial results hữu ích nếu sản phẩm ưu tiên availability và người dùng hiểu rằng kết quả có thể thiếu. Tuy nhiên, partial data có thể làm sai tổng số, ranking, facet và phân trang.

### 10.1. Use case có thể chấp nhận

- Search khám phá nội dung công khai.
- Tìm kiếm log/observability khi một vùng dữ liệu tạm thời mất kết nối.
- Gợi ý hoặc autocomplete không mang tính quyết định.
- Dashboard có nhãn dữ liệu không đầy đủ.
- CCS tìm kiếm nhiều nguồn độc lập, một số nguồn đã được xác định là optional.

### 10.2. Use case nên yêu cầu đầy đủ

- Đối soát tài chính hoặc kiểm toán.
- Kiểm tra quyền, compliance hoặc fraud.
- Tính tồn kho để xác nhận giao dịch.
- Báo cáo chính thức cần tổng số chính xác.
- Tìm kiếm trong dữ liệu mà bỏ sót một shard có thể làm người dùng đưa ra quyết định nguy hiểm.
- Truy vấn nghiệp vụ cần tất cả remote clusters bắt buộc.

### 10.3. Tác động lên ranking và pagination

Nếu một shard hoặc remote cluster bị bỏ qua:

- Một document đáng lẽ đứng đầu có thể không xuất hiện.
- Score/rank trong tập kết quả còn lại có thể không phản ánh toàn bộ corpus.
- Facet counts có thể thấp hơn thực tế.
- hits.total có thể không chính xác hoặc chỉ là lower bound.
- Trang tiếp theo có thể không nhất quán với trang trước khi nguồn phục hồi.

Vì vậy, khi partial, cân nhắc ẩn exact total/facets, không cho người dùng export dữ liệu đầy đủ và tránh tuyên bố kết quả đã được sắp xếp trên toàn bộ tập dữ liệu.

## 11. Cross-cluster search và remote cluster optional/required

Cross-cluster search (CCS) cho phép một request search trên local cluster và một hoặc nhiều remote clusters. Một remote cluster có thể là nguồn bắt buộc hoặc optional tùy nghiệp vụ.

Ví dụ:
~~~http
GET /catalog-products-*,archive:catalog-products-*/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Response CCS có thêm metadata **_clusters** để mô tả trạng thái search trên từng cluster.

### 11.1. skip_unavailable

Setting **cluster.remote.<cluster_alias>.skip_unavailable** quyết định cách CCS xử lý khi remote cluster không khả dụng hoặc trả lỗi theo các điều kiện được hỗ trợ.

- **true**: remote cluster được xem là optional; nếu không kết nối được, CCS có thể bỏ qua cluster đó và trả kết quả từ nguồn còn lại.
- **false**: remote cluster là required; nếu cluster không khả dụng hoặc search trên tất cả shard của cluster thất bại, toàn bộ CCS request có thể thất bại.

Không chọn true cho mọi remote cluster theo thói quen. Nếu thiếu dữ liệu remote làm kết quả không còn đúng, cluster đó phải là required.

### 11.2. Thay đổi mặc định ở Elasticsearch 8.15

Từ Elasticsearch 8.15, mặc định của **skip_unavailable** đổi từ false sang true. Trước 8.15, mặc định là false. Giá trị này được quyết định ở local/querying cluster nơi cấu hình remote cluster.

Khi nâng cấp, cấu hình không ghi rõ **skip_unavailable** có thể đổi hành vi mà không cần thay đổi request. Nên đặt tường minh từng remote alias để tránh khác biệt giữa version hoặc môi trường.

### 11.3. Cấu hình optional và required tường minh

Ví dụ dynamic cluster settings khi remote aliases đã được khai báo:
~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": true,
    "cluster.remote.regulatory.skip_unavailable": false
  }
}
~~~

Trong ví dụ:
- **archive** là nguồn lịch sử optional; khi mất kết nối, search có thể tiếp tục với local và nguồn khác.
- **regulatory** là nguồn bắt buộc; nếu không truy cập được, ứng dụng không được coi kết quả là đầy đủ.

Kiểm tra cấu hình hiệu lực sau thay đổi và ghi rõ lý do nghiệp vụ cho mỗi alias.

### 11.4. Partial shard failure trên remote cluster

**skip_unavailable=true** chủ yếu cho phép bỏ qua remote cluster không khả dụng và một số lỗi remote theo CCS semantics. Nếu ít nhất một shard của remote cluster trả kết quả trong khi shard khác lỗi, Elasticsearch vẫn có thể dùng phần dữ liệu thành công và đánh dấu cluster là partial, bất kể skip_unavailable.

Do đó, skip_unavailable=true không bảo đảm remote cluster chỉ có hai trạng thái all-or-nothing. Trong chế độ này, CCS cũng bỏ qua tham số allow_partial_search_results và cluster default tương ứng khi search trên remote; remote search vẫn có thể trả partial results. Nếu ít nhất một shard remote trả kết quả còn shard khác lỗi, Elasticsearch vẫn có thể dùng phần thành công và đánh dấu cluster là partial. Application phải đọc **_clusters.details** và shard failure metadata.

## 12. Đọc _clusters trong response CCS

Khi search một hoặc nhiều remote clusters, response có thể chứa:
~~~json
{
  "took": 120,
  "timed_out": false,
  "_shards": {
    "total": 12,
    "successful": 12,
    "skipped": 0,
    "failed": 0
  },
  "_clusters": {
    "total": 2,
    "successful": 1,
    "skipped": 1,
    "running": 0,
    "partial": 0,
    "failed": 0,
    "details": {
      "(local)": {
        "status": "successful",
        "indices": "catalog-products-*"
      },
      "archive": {
        "status": "skipped",
        "indices": "catalog-products-*"
      }
    }
  },
  "hits": {
    "total": {
      "value": 80,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

HTTP 200 không có nghĩa tất cả remote sources đều đóng góp dữ liệu. Trong ví dụ, archive bị skipped và 80 hits chỉ phản ánh các nguồn đã search thành công.

### 12.1. Các trạng thái cluster

| Trạng thái | Ý nghĩa |
| --- | --- |
| running | Search trên cluster vẫn đang chạy, thường gặp ở async search chưa hoàn tất |
| successful | Search trên tất cả shard liên quan của cluster hoàn tất |
| partial | Một phần shard thành công, một phần shard lỗi hoặc search bị gián đoạn |
| skipped | Remote cluster optional không khả dụng nên bị bỏ qua |
| failed | Search trên cluster required thất bại |

Các counter ở _clusters tổng hợp số cluster trong từng trạng thái. details cho biết trạng thái theo alias, index expression, thời gian và shard results nếu có.

### 12.2. Điều kiện ứng dụng nên kiểm tra

Với CCS, tối thiểu kiểm tra:

- **_clusters.failed > 0**: có nguồn required thất bại.
- **_clusters.skipped > 0**: có nguồn optional bị bỏ qua.
- **_clusters.partial > 0**: có nguồn chỉ trả một phần.
- **_clusters.running > 0**: async search chưa hoàn tất.
- **_shards.failed > 0**: có shard failure ở phạm vi response.
- **timed_out = true**: một phần search vượt timeout.

Nếu skipped hoặc partial tăng, không tự động gắn response thành complete chỉ vì HTTP 200.

### 12.3. Async search

CCS async search có thể trả trạng thái đang chạy và cập nhật _clusters khi từng cluster hoàn thành. Trường **is_partial** cho biết kết quả hiện tại có partial hay không; **is_running** cho biết search vẫn đang thực thi.

Khi dùng async search:

- Đặt wait_for_completion_timeout phù hợp.
- Poll theo nhịp có backoff, không polling liên tục.
- Theo dõi is_running, is_partial và _clusters.
- Chỉ công bố kết quả cuối khi trạng thái hoàn tất hoặc sản phẩm chủ động chấp nhận snapshot partial.
- Hủy search không còn cần thiết và quản lý keep-alive/result retention.

## 13. Kiểm tra remote cluster trước và trong khi search

Có hai API thường được dùng để kiểm tra CCS.

### 13.1. Remote info

~~~http
GET /_remote/info
~~~

API cho biết local cluster hiện có kết nối tới remote clusters như thế nào, ví dụ connected, số node kết nối, mode và skip_unavailable.

Tuy nhiên, connected=true chỉ mô tả trạng thái kết nối từ local cluster tại thời điểm kiểm tra. Nó không bảo đảm user có quyền search remote index, mọi shard đều active hoặc remote cluster vẫn khỏe khi request tiếp theo chạy.

### 13.2. Resolve cluster

~~~http
GET /_resolve/cluster/catalog-products-*,archive:catalog-products-*
~~~

**_resolve/cluster** chủ động thử kết nối remote clusters trong index expression và trả thông tin về:

- Remote cluster có kết nối được không.
- skip_unavailable đang true hay false.
- Có index, alias hoặc data stream khớp expression không.
- Có khả năng gặp lỗi query hoặc authorization không.
- Version của cluster.

API này hữu ích trước CCS để quyết định nguồn nào được đưa vào request hoặc cần báo unavailable. Nó cần privilege phù hợp, thường gồm view_index_metadata cho các index được resolve.

### 13.3. Preflight không thay thế xử lý lỗi trong request

Remote cluster có thể disconnect sau khi preflight thành công. Do đó, application vẫn phải đọc _clusters trong response thực tế. Health check và resolve chỉ giúp chuẩn bị; chúng không khóa trạng thái cluster trong suốt thời gian query.

### 13.4. Kiểm tra privilege riêng với connectivity

Một remote cluster connected không có nghĩa user được phép search dữ liệu. Thiếu remote privileges có thể biểu hiện thành shard/query errors. Kiểm tra security privileges, remote index permissions và API key scope khi điều tra lỗi CCS.

## 14. Chiến lược chọn nguồn dữ liệu

Với nhiều cluster, hãy phân loại nguồn theo vai trò:

| Nguồn | Vai trò | Khi không khả dụng |
| --- | --- | --- |
| Local catalog | Nguồn chính cho search sản phẩm hiện tại | Nếu lỗi, chỉ fallback khi có cache/DR đủ mới |
| Archive cluster | Dữ liệu lịch sử bổ sung | Có thể skip nếu sản phẩm chấp nhận thiếu lịch sử |
| Regulatory cluster | Dữ liệu bắt buộc cho kiểm tra compliance | Fail closed nếu không truy cập được |
| Analytics cluster | Dữ liệu thống kê/facet phụ | Có thể ẩn panel hoặc dùng cache có nhãn |
| DR cluster | Bản sao dự phòng | Chỉ failover theo runbook và freshness threshold |

### 14.1. Required sources

Một nguồn là required nếu thiếu nó khiến câu trả lời sai về bản chất. Ví dụ search toàn bộ hồ sơ tuân thủ không thể bỏ qua cluster chứa một vùng dữ liệu bắt buộc.

Đặt skip_unavailable=false và application contract phải trả lỗi khi nguồn đó thất bại.

### 14.2. Optional sources

Một nguồn là optional nếu dữ liệu của nó chỉ bổ sung trải nghiệm và kết quả từ nguồn còn lại vẫn có ý nghĩa. Ví dụ archive cluster chứa dữ liệu cũ mà trang tìm kiếm có thể tạm thời chỉ hiển thị dữ liệu hiện hành.

Đặt skip_unavailable=true, nhưng giao diện phải báo rằng một phần lịch sử chưa có.

### 14.3. Không dùng wildcard thay cho source policy

Một wildcard search có thể vô tình mở rộng sang index hoặc remote cluster mới. Quản lý rõ aliases, index patterns và source classification. Khi thêm remote cluster, cần review skip_unavailable, privilege, mapping compatibility và ý nghĩa dữ liệu trước khi đưa vào query mix.

## 15. Failover sang cache hoặc DR cluster

Nếu local cluster không phục vụ được search, có thể dùng cache hoặc một cluster dự phòng. Hai lựa chọn có đặc tính khác nhau.

### 15.1. Cache fallback

Cache phù hợp với query phổ biến, dữ liệu ít thay đổi và yêu cầu phản hồi nhanh. Phải có:

- TTL và stale window rõ.
- Timestamp dữ liệu.
- Cache key chứa tenant/security context.
- Cơ chế invalidation hoặc refresh.
- Giới hạn số lượng entry và memory.
- Quy tắc loại bỏ kết quả quá cũ.

### 15.2. DR/search replica cluster

Một cluster dự phòng có thể nhận dữ liệu qua snapshot/restore, CCR follower hoặc pipeline replication. Trước khi chuyển traffic, xác minh:

- Follower/index đã bắt kịp tới mức chấp nhận được.
- Mapping, analyzers và aliases tương thích.
- Security roles/API keys đã có.
- Query templates và runtime configuration sẵn sàng.
- DNS/load balancer có thể chuyển hướng.
- Có quy trình quay lại cluster chính.

Không xem replica hoặc CCR follower như bản sao đồng bộ tuyệt đối. Luôn có thể có replication lag và khoảng thời gian dữ liệu chưa được chuyển.

### 15.3. Read failover không tự động là write failover

Một DR cluster có thể phục vụ read-only search. Chuyển cả indexing/write traffic cần quy trình riêng để tránh split-brain, duplicate writes hoặc mất dữ liệu. Bài học này tập trung vào degraded read/search path; không tự động promote DR cluster thành nơi ghi.

## 16. Bảo vệ tính đúng đắn trong chế độ suy giảm

Một phần kết quả có thể vẫn hữu ích nhưng không được làm sai các ràng buộc bảo mật hoặc nghiệp vụ.

- Không bỏ tenant filter, ACL hoặc document-level security.
- Không trả dữ liệu từ cache của tenant khác.
- Không hiển thị count partial như exact count.
- Không cho export/reporting chính thức từ dữ liệu partial.
- Không thực hiện giao dịch dựa trên kết quả tồn kho stale.
- Không coi một nguồn optional bị skip là không có document.
- Không lưu partial result vào cache complete.
- Không dùng fallback cũ hơn freshness threshold của nghiệp vụ.
- Không che giấu lỗi authorization bằng cách skip nguồn bắt buộc.

Nếu response có cả hits và facets từ các nguồn khác thời điểm, phải ghi rõ freshness hoặc bỏ phần không đáng tin.

## 17. Giám sát và cảnh báo

Một dashboard availability nên quan sát cả Elasticsearch và application.

| Lớp | Chỉ số | Điều cần phát hiện |
| --- | --- | --- |
| Cluster | Health, active/unassigned primary shards | Primary shard unavailable |
| Index | Health theo index, shard allocation | Index quan trọng bị ảnh hưởng |
| Search response | timed_out, _shards.failed, partial result ratio | Kết quả thiếu hoặc timeout |
| CCS | _clusters.skipped, partial, failed, running | Remote source không ổn định |
| Remote connectivity | /_remote/info, resolve status | Kết nối liên cluster |
| Load | Search queue, rejected, 429 | Quá tải |
| JVM | Heap, GC, circuit breaker | Memory pressure |
| Application | p95/p99, error rate, circuit state | Người dùng bị ảnh hưởng |
| Fallback | Cache hit, stale age, DR lag | Chất lượng dữ liệu dự phòng |

### 17.1. API quan sát

~~~http
GET /_cluster/health?filter_path=status,*_shards
~~~

~~~http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
~~~

~~~http
GET /_cat/thread_pool/search?v&h=node_name,active,queue,rejected,completed
~~~

~~~http
GET /_nodes/stats/breaker,jvm,thread_pool
~~~

~~~http
GET /_remote/info
~~~

Các counter như rejected và breaker trips có thể tích lũy từ lúc node khởi động; hãy theo dõi delta/rate theo cửa sổ thay vì chỉ đọc giá trị tổng.

### 17.2. Alert theo tác động

Alert ưu tiên:

- Primary shard của index quan trọng unassigned.
- Search partial ratio hoặc timeout tăng.
- Required remote cluster failed.
- Optional remote cluster skipped vượt ngưỡng.
- HTTP 429/rejected tăng kéo dài.
- Application circuit breaker mở.
- Cache fallback trả dữ liệu vượt stale window.

Không page chỉ vì cluster yellow nếu user-facing SLO vẫn ổn và redundancy đang được phục hồi; vẫn cần ticket/cảnh báo vận hành phù hợp.

## 18. Runbook xử lý sự cố search

Khi nhận cảnh báo search degraded:

1. Xác định route, tenant và query class bị ảnh hưởng.
2. Kiểm tra application latency, timeout, error rate và circuit breaker.
3. Kiểm tra Elasticsearch cluster health và index health cụ thể.
4. Xem unassigned shards và allocation explain.
5. Kiểm tra search queue, rejected, breaker và node pressure.
6. Với CCS, xem /_remote/info, _resolve/cluster và _clusters response.
7. Xác định source nào required/optional.
8. Chọn partial, cache fallback hoặc unavailable theo hợp đồng.
9. Giảm concurrency, tắt feature không thiết yếu hoặc rate limit khi overload.
10. Khôi phục cluster/remote connectivity và chờ shard recovery.
11. Xác nhận kết quả complete trước khi tắt degraded mode.
12. Ghi lại thời gian, nguyên nhân, phạm vi dữ liệu thiếu và freshness của fallback.

Không bật lại toàn bộ feature cùng lúc khi cluster vừa phục hồi. Tăng tải theo từng bước để tránh recovery traffic và search traffic tạo overload lần nữa.

## 19. Lab: mô phỏng degraded search và CCS optional source

Lab cần hai Elasticsearch clusters: local cluster và ít nhất một remote cluster. Dùng môi trường kiểm thử riêng; không ngắt kết nối cluster production để mô phỏng lỗi.

### Bước 1. Chuẩn bị nguồn dữ liệu

Tạo index có cùng mapping đơn giản trên local và remote:

~~~http
PUT /catalog-products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

Nạp một số document khác nhau vào local và remote để có thể nhận biết nguồn nào đóng góp kết quả.

### Bước 2. Cấu hình remote cluster

Khai báo remote alias, security và connection mode theo môi trường lab. Đảm bảo local coordinating node có remote_cluster_client role và kết nối remote đã được xác thực.

### Bước 3. Kiểm tra kết nối

~~~http
GET /_remote/info
~~~

Sau đó resolve index expression:

~~~http
GET /_resolve/cluster/catalog-products,archive:catalog-products
~~~

Xác nhận alias, index match, connected state và skip_unavailable.

### Bước 4. Đánh dấu archive là optional

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": true
  }
}
~~~

Chỉ áp dụng nếu archive thực sự optional đối với sản phẩm.

### Bước 5. Chạy CCS bình thường

~~~http
GET /catalog-products,archive:catalog-products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

Kiểm tra hits, _shards và _clusters. Xác nhận cả local và archive đều ở trạng thái successful.

### Bước 6. Mô phỏng remote unavailable trong lab

Trong môi trường thử nghiệm, chặn network hoặc dừng remote cluster theo cách có thể khôi phục. Không thay đổi dữ liệu hoặc allocation trên local cluster.

Chạy lại cùng CCS request. Khi remote alias optional và không kết nối được, response có thể vẫn là HTTP 200 nhưng _clusters.skipped tăng và details của archive có status skipped.

### Bước 7. Kiểm tra ứng dụng phân loại partial

Application phải đọc _clusters.skipped và trả trạng thái partial, ví dụ thông báo rằng dữ liệu archive tạm thời chưa có. Không hiển thị kết quả như một search hoàn chỉnh.

### Bước 8. Đổi archive thành required

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": false
  }
}
~~~

Khi remote không khả dụng, chạy lại request và quan sát CCS failure. Ứng dụng phải trả unavailable/error theo contract thay vì dùng hits local như kết quả đầy đủ.

### Bước 9. Thử partial shard results ở local

Gọi search với allow_partial_search_results=true và quan sát metadata. Sau đó thử false để xác nhận request strict trả lỗi khi có shard failure. Không chủ động làm hỏng shard trên cluster dùng chung; dùng kịch bản fault injection được phê duyệt trong lab riêng.

### Bước 10. Kiểm tra timeout và fallback

Chạy query có timeout ngắn:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "timeout": "1ms",
  "query": {
    "match_all": {}
  }
}
~~~

Kết quả phụ thuộc tải và dữ liệu; không giả định request chắc chắn timeout. Kiểm tra timed_out, shard metadata và application deadline. Cuối cùng tắt remote outage, chờ kết nối hồi phục, xác nhận _clusters successful rồi mới đưa ứng dụng về complete mode.

## 20. Lỗi thường gặp khi giảm chức năng

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Xem yellow là toàn bộ search outage | Tắt chức năng không cần thiết | Kiểm tra primary và index-level health |
| Xem red là mọi index đều hỏng | Mất khả năng phục vụ index còn khỏe | Xác định index/shard bị ảnh hưởng |
| Chỉ kiểm tra HTTP 200 | Bỏ qua partial results | Kiểm tra timed_out, _shards và _clusters |
| Trả 0 hits khi Elasticsearch timeout | Người dùng tưởng dữ liệu không tồn tại | Phân biệt Empty với Unavailable |
| Bật partial cho mọi query | Dữ liệu quan trọng có thể thiếu | Chọn policy theo nghiệp vụ |
| Coi skip_unavailable=true là kết quả đầy đủ | Remote data có thể bị bỏ qua | Kiểm tra _clusters.skipped và partial |
| Không đặt skip_unavailable tường minh | Upgrade 8.15 có thể đổi behavior mặc định | Cấu hình rõ từng remote alias |
| Chỉ gọi /_remote/info để xác nhận remote khỏe | Kết nối có thể thay đổi sau kiểm tra | Kiểm tra response CCS và resolve khi cần |
| Retry ngay khi nhận 429 | Tạo retry storm | Exponential backoff, jitter và giới hạn retry |
| Tăng queue để hết rejection | Queue backlog và latency tăng | Giảm tải và xử lý bottleneck |
| Dùng cache stale cho tồn kho/permission | Quyết định sai hoặc rò dữ liệu | Đặt freshness threshold và giữ ACL |
| Bỏ filter để query chạy nhanh | Vi phạm security/business constraints | Giữ filter bắt buộc trong mọi mode |
| Dùng partial data cho export/đối soát | Báo cáo thiếu dữ liệu | Fail closed hoặc chạy lại khi đầy đủ |
| Chuyển read sang DR nhưng không kiểm tra lag | Kết quả cũ ngoài mức chấp nhận | Kiểm tra replication freshness và runbook |

## 21. Checklist production

- [ ] Đã phân loại Empty, Complete, Partial, Stale và Unavailable.
- [ ] Đã xác định SLO và deadline tổng ở application.
- [ ] Đã kiểm tra health ở cấp cluster và index.
- [ ] Đã xác định primary shards nào ảnh hưởng search.
- [ ] Đã hiểu yellow là replica thiếu và red là primary thiếu.
- [ ] Đã quyết định endpoint nào cho phép partial results.
- [ ] Đã kiểm tra timed_out, _shards.failed và failure details.
- [ ] Đã phân biệt hits.total.relation với shard failure.
- [ ] Đã đọc terminated_early nếu dùng early termination.
- [ ] Đã phân loại từng remote cluster là optional hoặc required.
- [ ] Đã đặt skip_unavailable tường minh cho từng alias.
- [ ] Đã rà soát thay đổi mặc định skip_unavailable từ Elasticsearch 8.15.
- [ ] Đã kiểm tra _clusters.skipped, partial, failed và running.
- [ ] Đã có cache/DR fallback với freshness metadata.
- [ ] Cache key bảo toàn tenant và authorization context.
- [ ] Đã giữ ACL và business filters trong degraded mode.
- [ ] Đã có application circuit breaker, bulkhead và concurrency limit.
- [ ] Retry có giới hạn, backoff và jitter.
- [ ] Đã có dashboard và alert cho shard health, 429, timeout và CCS.
- [ ] Đã diễn tập local shard failure và remote cluster outage.
- [ ] Đã có tiêu chí vào/ra degraded mode và quy trình phục hồi.

## 22. Bài tập tự kiểm tra

1. Graceful degradation trong search service nhằm giải quyết những vấn đề nào?
2. Phân biệt Empty, Partial, Stale và Unavailable.
3. Cluster yellow khác red ở primary và replica allocation như thế nào?
4. Vì sao cluster red không có nghĩa tất cả index đều không thể search?
5. Adaptive replica selection giúp search tiếp tục khi node quá tải ra sao?
6. Khi nào search request có thể trả partial results?
7. allow_partial_search_results=false thay đổi hành vi thế nào?
8. Vì sao HTTP 200 chưa đủ để kết luận kết quả search đầy đủ?
9. Phân biệt timed_out, _shards.failed và hits.total.relation.
10. Search timeout trong request áp dụng ở phạm vi nào?
11. Vì sao application vẫn cần deadline tổng dù đã đặt Elasticsearch timeout?
12. Khi nào nên giảm exact hit count, aggregation hoặc autocomplete?
13. Phân biệt Elasticsearch circuit breaker và application circuit breaker.
14. Retry 429 cần backoff và jitter vì sao?
15. Những điều kiện nào khiến cache fallback không an toàn?
16. skip_unavailable=true và false khác nhau thế nào?
17. Vì sao cần đặt skip_unavailable tường minh sau khi nâng cấp lên Elasticsearch 8.15?
18. Đọc _clusters.skipped, partial và failed để xác định nguồn nào đang lỗi như thế nào?
19. /_remote/info và /_resolve/cluster khác nhau ra sao?
20. Thiết kế degraded search policy cho local catalog, archive optional và regulatory required.

## 23. Tổng kết

Giảm chức năng tìm kiếm khi cluster gặp sự cố cần dựa trên phạm vi shard và giá trị nghiệp vụ của từng nguồn dữ liệu. Yellow thường vẫn phục vụ được search qua primary shards; red báo có primary shard không khả dụng và chỉ phần dữ liệu bị ảnh hưởng mới nhất thiết mất khả năng truy cập. Search API có thể trả partial results, vì vậy ứng dụng phải đọc timed_out, _shards.failed và các failure details thay vì chỉ nhìn HTTP status.

Với CCS, skip_unavailable phân biệt remote cluster optional và required. Kể từ Elasticsearch 8.15, mặc định đã đổi sang true, nên cần cấu hình tường minh từng alias. _clusters cho biết remote source successful, partial, skipped hoặc failed; HTTP 200 vẫn có thể bỏ qua dữ liệu từ một remote cluster.

Ở tầng application, dùng deadline, circuit breaker, bulkhead, retry có giới hạn và cache fallback có freshness metadata. Giữ nguyên tenant/ACL filters trong mọi chế độ; không biến partial thành empty hoặc stale thành live. Khi cluster phục hồi, chỉ trở lại complete mode sau khi shard và remote sources đã đáp ứng điều kiện health, freshness và correctness.

### Tài liệu tham khảo

- [Elasticsearch – The search API](https://www.elastic.co/docs/solutions/search/the-search-api)
- [Elasticsearch – Run a search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Elasticsearch – Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health)
- [Elasticsearch – Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elasticsearch – Search shard routing and adaptive replica selection](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing)
- [Elasticsearch – Cross-cluster search](https://www.elastic.co/docs/explore-analyze/cross-cluster-search)
- [Elasticsearch – Remote cluster settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/remote-clusters)
- [Elasticsearch – Resolve cluster API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-resolve-cluster)
- [Elasticsearch – Troubleshoot remote clusters](https://www.elastic.co/docs/troubleshoot/elasticsearch/remote-clusters)
- [Elasticsearch – Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elasticsearch – Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)