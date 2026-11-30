# Track total hits, timeout và kiểm soát chi phí phản hồi

## 1. Vì sao cần kiểm soát chi phí của search response?

Một trang kết quả tìm kiếm thường cần trả về danh sách document, số lượng kết quả, trạng thái có trang tiếp theo và một số thông tin tổng hợp. Nhưng mỗi phần trong response có chi phí riêng:

- Đếm chính xác tất cả document khớp có thể buộc Elasticsearch tiếp tục đếm trên nhiều shard dù client chỉ hiển thị 20 kết quả.
- Một query có thể chạy lâu do nhiều shard, filter rộng, aggregation nặng hoặc script scoring.
- Trả về nhiều document và toàn bộ _source làm tăng lượng dữ liệu truyền qua mạng, parse JSON và bộ nhớ của client.
- Highlight, explain, profile và các aggregation có thể làm response lớn hoặc tăng đáng kể thời gian xử lý.
- Khi timeout hoặc shard lỗi, response có thể chỉ chứa kết quả một phần; ứng dụng cần nhận biết điều đó.

Elasticsearch cung cấp các cơ chế để điều chỉnh mức công việc và lượng dữ liệu trả về. Ba tham số thường bị nhầm lẫn là:

- **track_total_hits:** quyết định mức độ theo dõi tổng số document khớp.
- **timeout:** giới hạn thời gian xử lý search ở phía shard; khi hết hạn, kết quả có thể không đầy đủ.
- **terminate_after:** dừng thu thập sau một số lượng document khớp trên mỗi shard; kết quả có thể bị cắt sớm.

Chúng giải quyết các vấn đề khác nhau. Giảm số hit trả về không đồng nghĩa giảm chi phí đếm; timeout không bảo đảm kết quả đầy đủ; terminate_after không phải một cách an toàn để lấy top document chính xác.

Bài thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Search API, Query DSL, aggregation, shard, response payload, PIT/search_after và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt số hit trả về với tổng số document khớp.
2. Chọn track_total_hits false, true hoặc một ngưỡng số nguyên.
3. Đọc hits.total.value và hits.total.relation đúng ý nghĩa.
4. Xử lý timeout, shard failures và partial results ở tầng ứng dụng.
5. Phân biệt timeout với terminate_after và giới hạn size.
6. Giảm payload bằng _source filtering, fields và response filtering.
7. Thiết kế API pagination khi không cần tổng số chính xác.
8. Dùng PIT + search_after với total-hit tracking phù hợp.
9. Đo ảnh hưởng của exact count, aggregation, fetch phase và shard fan-out.
10. Xây dựng response contract trung thực khi kết quả chỉ là một phần.

**Nguyên tắc xuyên suốt:** chỉ tính và trả dữ liệu mà trải nghiệm người dùng thực sự cần. Nếu giao diện chỉ cần biết còn trang tiếp theo hay không, không nhất thiết phải đếm chính xác mọi hit. Nếu hệ thống cần tổng số cho báo cáo hoặc nghiệp vụ, phải chọn cơ chế đếm có chủ đích và xử lý timeout/partial results đúng cách.

## 2. Phân biệt hits, total hits và response size

### 2.1. Một query có ba con số khác nhau

Giả sử query khớp 18.420 document, request đặt size là 20:

| Khái niệm | Giá trị | Ý nghĩa |
|---|---:|---|
| Matching documents | 18.420 | Tổng document thỏa query trên toàn tập index |
| Returned hits | 20 | Số document trong mảng hits.hits |
| Total-hit tracking | Theo cấu hình | Mức độ Elasticsearch theo dõi tổng document khớp |

size điều khiển số hit trả về. Nó không mặc nhiên giới hạn số document cần xét để xác định thứ hạng, tính tổng hit hoặc aggregation.

Ví dụ:

~~~json
{
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Request này yêu cầu tối đa 20 document trong response. Nó không có nghĩa chỉ có 20 document được kiểm tra.

### 2.2. Cấu trúc response search

Một response thường có các phần:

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
      "value": 18420,
      "relation": "eq"
    },
    "max_score": 8.71,
    "hits": [
      {
        "_index": "products",
        "_id": "p-101",
        "_score": 8.71,
        "_source": {
          "title": "Wireless headphones"
        }
      }
    ]
  }
}
~~~

Ý nghĩa:

- **took:** thời gian Elasticsearch báo cho quá trình search, tính bằng millisecond; không bao gồm toàn bộ thời gian người dùng chờ ở client.
- **timed_out:** cho biết search có chạm timeout hay không.
- **_shards:** số shard tham gia, thành công, bị bỏ qua và thất bại.
- **hits.total:** tổng hit được theo dõi theo chế độ track_total_hits.
- **hits.max_score:** score cao nhất trong tập kết quả được trả theo query/sort.
- **hits.hits:** các document thực tế được trả về, tối đa theo size.

Không diễn giải took thành end-to-end latency. Client còn chịu thời gian queue, network, TLS, deserialize, ứng dụng xử lý và render UI.

### 2.3. relation có hai giá trị quan trọng

Khi total hits được trả về, relation cho biết giá trị có chính xác hay chỉ là cận dưới:

| relation | Ý nghĩa |
|---|---|
| eq | value là tổng số hit chính xác |
| gte | Có ít nhất value hit; tổng thực có thể lớn hơn |

Ví dụ:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    }
  }
}
~~~

Điều này có nghĩa là **ít nhất 10.000** document khớp, không có nghĩa tổng số chính xác là 10.000.

Nếu relation là eq:

~~~json
{
  "hits": {
    "total": {
      "value": 732,
      "relation": "eq"
    }
  }
}
~~~

Có chính xác 732 document khớp theo query và snapshot được search sử dụng.

Ứng dụng phải đọc cả value và relation. Nếu chỉ hiển thị value mà bỏ relation, người dùng có thể hiểu nhầm cận dưới thành tổng số chính xác.

## 3. track_total_hits: false, true và ngưỡng số nguyên

### 3.1. Không theo dõi tổng hit

Nếu giao diện không cần tổng số chính xác:

~~~json
{
  "track_total_hits": false,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Cấu hình này cho Elasticsearch biết không cần theo dõi tổng số hit. Tùy phiên bản và response contract, hits.total có thể không được trả về; client cần coi tổng số là **không có sẵn**, không được tự gán bằng 0.

Lợi ích là Elasticsearch có thể tránh một phần công việc cần thiết để đếm chính xác mọi document khớp. Mức cải thiện phụ thuộc query, shard, sort và dữ liệu. track_total_hits=false không làm mọi query trở nên rẻ; script scoring, sort, aggregation hoặc candidate set lớn vẫn có thể tốn tài nguyên.

Phù hợp với:

- Infinite scroll.
- Search-as-you-type.
- Trang kết quả chỉ cần nút “Xem thêm”.
- API chỉ trả top N.
- Kết quả đề xuất hoặc feed.
- Luồng dùng PIT + search_after và không hiển thị tổng số.

### 3.2. Đếm chính xác toàn bộ hit

Nếu nghiệp vụ cần tổng số chính xác:

~~~json
{
  "track_total_hits": true,
  "size": 20,
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

Elasticsearch theo dõi tổng số document khớp chính xác. Đây có thể là công việc tốn kém trên index lớn hoặc query rộng, đặc biệt khi search phải phối hợp nhiều shard.

Chỉ bật true khi sản phẩm thật sự cần con số chính xác, ví dụ:

- Báo cáo số đơn hàng phù hợp với điều kiện lọc.
- Trang quản trị cần hiển thị tổng record chính xác.
- Một quy trình nghiệp vụ yêu cầu xác nhận số lượng.
- Kiểm tra đối soát cần số hit đầy đủ.

Đừng bật true mặc định cho mọi request chỉ vì UI có chỗ hiển thị “10.000 kết quả”. Nếu chỉ cần hiển thị “10.000+”, ngưỡng hoặc cận dưới thường đã đủ.

### 3.3. Đếm chính xác tới một ngưỡng

Có thể truyền số nguyên:

~~~json
{
  "track_total_hits": 1000,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Ý nghĩa:

- Nếu số hit không vượt ngưỡng 1.000, Elasticsearch có thể trả tổng chính xác với relation eq.
- Nếu số hit vượt ngưỡng, response trả cận dưới với relation gte.
- Giá trị ngưỡng là giới hạn mức độ đếm chính xác mà ứng dụng yêu cầu.

Ví dụ:

~~~json
{
  "hits": {
    "total": {
      "value": 843,
      "relation": "eq"
    }
  }
}
~~~

Có chính xác 843 hit.

Nếu kết quả lớn hơn ngưỡng:

~~~json
{
  "hits": {
    "total": {
      "value": 1000,
      "relation": "gte"
    }
  }
}
~~~

Có ít nhất 1.000 hit. Ứng dụng có thể hiển thị “1.000+ kết quả”.

Đây là lựa chọn cân bằng cho nhiều giao diện: con số chính xác khi tập nhỏ, cận dưới khi tập lớn.

### 3.4. Mặc định 10.000 không có nghĩa mọi request đều cần exact count

Search API của Elasticsearch mặc định theo dõi total hits tới một ngưỡng thường là **10.000**. Khi vượt ngưỡng, response có thể báo value 10.000 và relation gte.

Nếu API cần hành vi nhất quán, khai báo track_total_hits rõ ràng thay vì dựa vào default. Giá trị mặc định có thể chịu ảnh hưởng phiên bản hoặc cấu hình; hãy kiểm tra đúng cluster đang vận hành.

### 3.5. Bảng chọn cấu hình

| Nhu cầu giao diện/nghiệp vụ | Cấu hình gợi ý | Response cần xử lý |
|---|---|---|
| Không cần tổng số | false | Tổng không có sẵn |
| Chỉ cần biết có ít nhất N hit | N | eq hoặc gte |
| Cần tổng chính xác | true | eq nếu request hoàn tất đầy đủ |
| Hiển thị “N+” | Ngưỡng N | gte khi đạt/vượt ngưỡng |
| Infinite scroll | false hoặc ngưỡng nhỏ | Dùng has_more/cursor |
| Báo cáo đối soát | true hoặc Count API | Kiểm tra timeout và shard failures |

### 3.6. Exact count không giống số hit trả về

Ví dụ request:

~~~json
{
  "track_total_hits": true,
  "size": 5,
  "query": {
    "match_all": {}
  }
}
~~~

Nếu index có 100.000 document, response có thể trả 5 document trong hits.hits và tổng 100.000 trong hits.total.

Ngược lại:

~~~json
{
  "track_total_hits": false,
  "size": 5,
  "query": {
    "match_all": {}
  }
}
~~~

Response vẫn có thể trả 5 document, nhưng tổng hit không được theo dõi. Việc tắt đếm tổng không đồng nghĩa tắt tìm kiếm hoặc chỉ tìm 5 document.

## 4. Timeout: giới hạn thời gian xử lý search

### 4.1. Cấu hình timeout

Có thể đặt timeout qua query parameter của Search API:

~~~http
POST /products/_search?timeout=1s
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Timeout là ngân sách thời gian cho hoạt động search ở phía shard. Mặc định không đặt timeout riêng cho request. Khi một shard chạm timeout, Elasticsearch có thể dừng phần công việc còn lại và trả kết quả một phần, với timed_out=true.

**Không coi timeout là cam kết hard deadline end-to-end.** Thời gian thực tế phía client còn bao gồm queue, network, coordinating node, serialize response và xử lý ứng dụng. Search timeout cũng không thay thế timeout ở HTTP client, reverse proxy hoặc API gateway.

### 4.2. Nhận biết timeout trong response

Ví dụ response đã timeout:

~~~json
{
  "took": 1007,
  "timed_out": true,
  "_shards": {
    "total": 8,
    "successful": 8,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_id": "p-101",
        "_score": 4.2
      }
    ]
  }
}
~~~

Các hit được trả có thể hữu ích nhưng không chứng minh rằng toàn bộ kết quả đã được tìm thấy. Không hiển thị “Không còn kết quả” chỉ vì mảng hits.hits có ít document khi timed_out=true.

Tùy cách request và shard kết thúc, thông tin shard có thể khác nhau. Luôn kiểm tra cả timed_out và _shards, không chỉ HTTP status hoặc took.

### 4.3. Timeout và partial results

Mặc định, Elasticsearch thường cho phép trả partial results khi shard timeout hoặc shard failure. Có thể điều khiển hành vi bằng query parameter allow_partial_search_results:

~~~http
POST /products/_search?timeout=1s&allow_partial_search_results=false
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

Khi không cho phép partial results, request có thể thất bại thay vì trả một kết quả không đầy đủ. Cần thiết kế tầng API để chuyển lỗi này thành trạng thái phù hợp, ví dụ retry có giới hạn, trả lỗi tạm thời hoặc hiển thị thông báo có thể thử lại.

Nếu cho phép partial results, response có thể hữu ích cho trải nghiệm ưu tiên tốc độ, nhưng API phải đánh dấu trạng thái partial rõ ràng. Không được biến kết quả một phần thành số liệu chính xác trong báo cáo.

### 4.4. Timeout không phải cách chữa query kém hiệu quả

Nếu một query luôn timeout, tăng timeout từ 1 giây lên 30 giây chỉ làm client chờ lâu hơn. Trước tiên cần tìm nguyên nhân:

- Query match_all hoặc điều kiện quá rộng.
- Script score chạy trên quá nhiều candidate.
- Aggregation cardinality cao.
- Sort trên field không phù hợp hoặc nhiều shard.
- Quá nhiều shard tham gia.
- Node đang chịu indexing/merge pressure.
- Queue, CPU, heap hoặc disk I/O đang quá tải.
- Highlight hoặc fetch nhiều field lớn.

Tối ưu query, mapping và shard fan-out trước khi nới timeout.

### 4.5. Tách timeout theo từng tầng

Một hệ thống có thể có nhiều timeout:

| Tầng | Ví dụ | Mục đích |
|---|---|---|
| Elasticsearch search timeout | timeout=1s | Giới hạn công việc search ở shard |
| HTTP client timeout | connect/read/request timeout | Giới hạn thời gian chờ từ ứng dụng |
| API gateway timeout | Gateway deadline | Không giữ kết nối người dùng vô hạn |
| Application deadline | Request budget | Chia ngân sách giữa các bước nghiệp vụ |
| Retry budget | Số lần/thời gian retry | Tránh retry vô hạn khi cluster quá tải |

Các timeout cần phối hợp. Nếu gateway timeout sau 2 giây nhưng ứng dụng retry 3 lần, mỗi lần chờ 2 giây, request vẫn có thể vượt deadline của người dùng.

## 5. terminate_after: dừng thu thập sớm

### 5.1. Cách hoạt động

Search API có tham số terminate_after để giới hạn số document khớp được thu thập trên **mỗi shard**. Ví dụ:

~~~http
POST /products/_search?terminate_after=1000
Content-Type: application/json

{
  "query": {
    "term": {
      "status": "published"
    }
  },
  "size": 20
}
~~~

Khi shard thu thập đủ số document theo giới hạn, nó có thể dừng phần thu thập tiếp theo. Response có thể có terminated_early=true.

Nếu index có 5 shard và terminate_after=1000, đây không phải giới hạn toàn request là 1.000 document; giới hạn áp dụng theo từng shard. Tổng lượng thu thập tiềm năng có thể lớn hơn nhiều so với con số tham số.

### 5.2. terminate_after được áp dụng trước sort

Đây là điểm đặc biệt quan trọng: terminate_after được áp dụng trước bước sort. Vì vậy, nếu query yêu cầu top sản phẩm phổ biến nhất hoặc mới nhất, shard có thể dừng trước khi gặp các document tốt nhất theo sort.

Ví dụ:

~~~json
{
  "sort": [
    { "popularity": "desc" },
    { "product_id": "asc" }
  ],
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

Nếu terminate_after dừng thu thập sớm, document có popularity rất cao nhưng được gặp sau ngưỡng có thể không được xem xét. Kết quả không còn đảm bảo là top-N chính xác trên toàn bộ tập khớp.

### 5.3. Khi nào dùng và khi nào không dùng?

Có thể cân nhắc terminate_after cho use case chấp nhận kết quả gần đúng hoặc chỉ cần phát hiện có đủ một lượng document khớp.

Không nên dùng khi cần:

- Tổng hit chính xác.
- Top-N đúng tuyệt đối theo sort.
- Báo cáo hoặc đối soát.
- Aggregation phải phản ánh toàn bộ document khớp.
- Phân trang đầy đủ qua toàn bộ tập kết quả.

Nếu request bị terminate sớm, không dùng total hit hoặc aggregation như thể chúng đại diện toàn bộ tập document. Kiểm tra terminated_early trong response và truyền trạng thái này tới tầng ứng dụng.

### 5.4. So sánh ba cơ chế

| Cơ chế | Kiểm soát điều gì? | Có thể làm kết quả không đầy đủ? | Mục đích |
|---|---|---|---|
| track_total_hits=false | Không theo dõi tổng hit | Tổng không có sẵn; hit list vẫn được tìm theo query | Giảm chi phí đếm |
| timeout | Thời gian search ở shard | Có, khi timeout | Giới hạn thời gian xử lý |
| terminate_after | Số document thu thập trên mỗi shard | Có, dừng sớm trước sort | Giới hạn thu thập gần đúng |
| size | Số hit trả về | Không tự làm tổng hit sai | Giới hạn response hits |
| _source filtering | Field trong _source được trả | Không thay đổi tập hit | Giảm payload |
| filter_path | Field trong JSON response | Không thay đổi search result nội bộ | Giảm response JSON gửi về |

Không thay cơ chế này bằng cơ chế khác chỉ vì chúng đều làm response ngắn hoặc nhanh hơn.

## 6. Giảm kích thước response

### 6.1. Chỉ trả số hit cần thiết

Nếu UI chỉ hiển thị 20 kết quả, đặt size=20. Không trả hàng trăm document rồi để client tự bỏ phần thừa.

~~~json
{
  "size": 20,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  }
}
~~~

size giới hạn số hit trong response, không thay thế giới hạn candidate hoặc exact count.

### 6.2. Lọc _source

Nếu UI chỉ cần title, thumbnail và giá:

~~~json
{
  "size": 20,
  "_source": [
    "title",
    "thumbnail_url",
    "price_minor"
  ],
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  }
}
~~~

Có thể dùng includes/excludes:

~~~json
{
  "_source": {
    "includes": [
      "title",
      "price_minor",
      "brand"
    ],
    "excludes": [
      "description",
      "raw_content",
      "embedding"
    ]
  },
  "query": {
    "match_all": {}
  }
}
~~~

Source filtering giảm dữ liệu được trả về. Tuy nhiên, Elasticsearch có thể vẫn cần nạp và giải mã _source để trích xuất field được chọn; nó không đồng nghĩa chi phí fetch bằng 0. Nếu chỉ cần field có doc values, cân nhắc fields hoặc docvalue_fields.

### 6.3. Dùng docvalue_fields cho field phù hợp

Ví dụ lấy thời gian và giá từ doc values:

~~~json
{
  "size": 20,
  "_source": false,
  "docvalue_fields": [
    "price_minor",
    {
      "field": "created_at",
      "format": "strict_date_optional_time"
    }
  ],
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

docvalue_fields phù hợp với các kiểu field hỗ trợ doc values như keyword, numeric và date. Không dùng nó để lấy nội dung text full-text thông thường. Kiểm tra kiểu dữ liệu và response format ở phiên bản Elasticsearch đang chạy.

### 6.4. Chỉ trả field cần cho client

Search response mặc định có thể bao gồm metadata như _index, _id, _score, sort values và _source. Client không cần trường nào thì không nên phụ thuộc vào nó.

Nếu cần loại bớt JSON response, có thể dùng filter_path:

~~~http
POST /products/_search?filter_path=took,timed_out,hits.total,hits.hits._id,hits.hits._score,hits.hits._source.title
Content-Type: application/json

{
  "size": 10,
  "track_total_hits": false,
  "_source": ["title"],
  "query": {
    "match_all": {}
  }
}
~~~

filter_path lọc các phần của response JSON ở tầng REST. Nó giảm payload truyền tới client nhưng **không thay thế tối ưu query/fetch bên trong Elasticsearch**. Muốn giảm chi phí thực thi, phải tối ưu query, size, fields, aggregations và các phần fetch.

### 6.5. Không trả embedding hoặc raw content nếu UI không cần

Các field như vector embedding, nội dung HTML lớn, log payload, file metadata hoặc full description có thể làm response phình to.

Thông thường:

- Dùng vector cho truy vấn nhưng không trả vector trong hits.
- Chỉ trả snippet hoặc excerpt thay cho toàn văn.
- Trả URL tham chiếu cho binary/object storage thay vì nhúng base64.
- Chỉ trả field hiển thị ở trang hiện tại.
- Dùng endpoint detail riêng nếu người dùng mở một document.

## 7. Aggregation và exact count

### 7.1. size=0 khi chỉ cần aggregation

Nếu endpoint chỉ cần số lượng theo category, không cần trả document hits:

~~~json
{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

size=0 loại bỏ hit documents khỏi response, nhưng Elasticsearch vẫn phải chạy aggregation trên tập document phù hợp. Nó không làm aggregation miễn phí.

### 7.2. track_total_hits=false không tắt aggregation

track_total_hits điều khiển theo dõi tổng hit, không tắt aggregation. Ví dụ query trên vẫn có thể trả buckets dù hits.total không được theo dõi.

Ngược lại, nếu aggregation phải xử lý hàng triệu document hoặc field có cardinality cao, chi phí có thể vẫn lớn. Tối ưu aggregation riêng: filter sớm, chọn field đúng, giới hạn buckets, cân nhắc composite aggregation cho phân trang buckets và theo dõi memory.

### 7.3. Khi chỉ cần count, cân nhắc Count API

Nếu endpoint chỉ cần tổng số document khớp, có thể dùng Count API:

~~~http
POST /orders/_count
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  }
}
~~~

Count API trả số document khớp mà không phải trả hits hoặc sort chúng như một search request. Nó vẫn phải thực hiện công việc xác định document phù hợp; không được xem là phép tính miễn phí. Nếu cần cả danh sách hits và count chính xác, hãy cân nhắc liệu hai request riêng có thực sự cần thiết hay có thể dùng track_total_hits=true trong cùng search.

### 7.4. Cardinality aggregation không phải exact count

Cardinality aggregation ước lượng số giá trị duy nhất bằng thuật toán HyperLogLog++. Nó phù hợp cho distinct count quy mô lớn khi chấp nhận sai số có kiểm soát; không thay thế exact count khi nghiệp vụ yêu cầu số chính xác.

Phân biệt:

- hits.total: số document khớp query.
- _count API: số document khớp query.
- cardinality: ước lượng số giá trị duy nhất của một field.
- terms bucket doc_count: số document trong từng bucket; tổng các bucket có thể không bằng tổng hit nếu chỉ lấy top buckets.

## 8. Phân trang khi không cần total hits chính xác

### 8.1. Dùng size + 1 để xác định has_more

Một giao diện infinite scroll thường chỉ cần biết còn kết quả tiếp theo hay không.

Nếu page size là 20, request 21 hit:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Ứng dụng xử lý:

1. Nếu trả 0 đến 20 hit, không có trang kế tiếp theo snapshot/query hiện tại.
2. Nếu trả 21 hit, trả 20 hit đầu cho client và đặt has_more=true.
3. Hit thứ 21 chỉ dùng để xác nhận còn dữ liệu.
4. Cursor trang kế tiếp phải lấy sort values của hit thứ 20 đã trả cho client, không lấy hit thứ 21.

Tại sao cursor lấy từ hit thứ 20? Vì request kế tiếp phải bắt đầu sau document cuối cùng người dùng đã nhận. Nếu lấy sort values của hit thứ 21, document đó sẽ bị bỏ qua.

### 8.2. Kết hợp search_after

Request đầu:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Giả sử ứng dụng trả 20 hit đầu và hit thứ 20 có sort values:

~~~json
{
  "sort": [7.81, "p-120"]
}
~~~

Request trang kế tiếp dùng:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ],
  "search_after": [7.81, "p-120"]
}
~~~

Giá trị trên chỉ là ví dụ. Ứng dụng phải sao chép chính xác sort array từ hit cuối đã trả, giữ nguyên kiểu và thứ tự.

### 8.3. PIT để giữ snapshot

Khi dữ liệu có thể thay đổi trong lúc người dùng lật trang, dùng PIT cùng search_after. Mỗi request trong cùng phiên cần giữ query và sort nhất quán, gia hạn keep_alive và dùng PIT ID mới nhất nếu response cập nhật ID.

Nếu query có score phụ thuộc thời gian, truyền cùng một now value cho toàn bộ phiên phân trang. Nếu không, thứ hạng có thể thay đổi giữa các trang dù PIT giữ snapshot document.

### 8.4. Không có total không có nghĩa không thể hiển thị UX tốt

Một số cách hiển thị:

- “Đang hiển thị 20 kết quả” thay vì “Có chính xác 20 kết quả”.
- “Còn kết quả tiếp theo” khi has_more=true.
- “Đã tải hết kết quả” khi request hoàn tất và không có hit dư.
- “Có ít nhất 10.000 kết quả” khi relation là gte.
- Ẩn tổng số nếu ứng dụng không cần nó.

Đừng biến một cận dưới thành số chính xác hoặc partial response thành “đã tải hết”.

## 9. Điều khiển shard fan-out và chi phí điều phối

### 9.1. Mỗi shard có công việc riêng

Search request thường được gửi tới các shard phù hợp. Coordinating node thu thập kết quả từ shard, reduce và trả response. Nếu alias trỏ tới nhiều index với hàng trăm shard, một truy vấn nhỏ từ client vẫn có thể tạo nhiều shard request.

Chi phí có thể đến từ:

- Query execution trên từng shard.
- Exact hit counting.
- Sort và top-N collection.
- Aggregation.
- Fetch document và _source.
- Network giữa node.
- Reduce kết quả tại coordinating node.

Giảm số shard tham gia có thể quan trọng hơn việc giảm vài field trong response.

### 9.2. Routing và filter

Nếu dữ liệu được phân vùng theo tenant và ứng dụng biết tenant ID, dùng routing khi index/search theo cùng routing scheme. Điều này có thể giảm số shard được truy vấn.

Ví dụ:

~~~http
POST /orders/_search?routing=tenant-a
Content-Type: application/json

{
  "track_total_hits": false,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
~~~

Routing phải nhất quán với cách document được index. Filter tenant vẫn cần được áp dụng để bảo đảm semantics và authorization. Không tự thêm routing do client không đáng tin cậy cung cấp.

### 9.3. Giới hạn số shard request đồng thời

Search API có tùy chọn max_concurrent_shard_requests để giới hạn số shard request đồng thời trên mỗi node cho một search request. Nó có thể giúp kiểm soát fan-out và tải đột biến, nhưng đặt quá thấp có thể tăng latency.

Đây là núm điều chỉnh cần benchmark theo số shard, node, concurrency và workload. Không tăng đồng thời batch indexing, search concurrency và shard concurrency mà không quan sát CPU, queue và p95/p99.

### 9.4. pre_filter_shard_size

Với truy vấn trên nhiều shard, pre_filter_shard_size có thể kích hoạt giai đoạn pre-filter để bỏ qua shard chắc chắn không có kết quả theo điều kiện có thể kiểm tra trước. Tính hữu ích phụ thuộc query, shard count, routing và metadata. Không thay thế filter trong query hoặc schema tốt.

### 9.5. batched_reduce_size

Khi một request nhận kết quả từ rất nhiều shard, coordinating node phải reduce dữ liệu. batched_reduce_size giới hạn số shard results được reduce cùng lúc để kiểm soát memory. Điều chỉnh có thể làm thay đổi trade-off giữa memory và latency; chỉ thay đổi sau khi đo trên cluster nhiều shard.

## 10. Request cache và tính ổn định của truy vấn

### 10.1. Search request cache

Request cache có thể hữu ích cho request aggregation lặp lại, đặc biệt khi request không cần hits. Search request cache mặc định thường phù hợp nhất với request có size=0. Cache có thể bị invalidation khi shard refresh và dữ liệu thay đổi.

Một request ví dụ:

~~~http
POST /products/_search?request_cache=true
Content-Type: application/json

{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

Chỉ bật khi request đủ ổn định và có khả năng được gọi lặp lại. Cache không giúp nhiều nếu mọi request có tham số khác nhau hoặc index refresh liên tục.

### 10.2. now và script params có thể làm cache kém hiệu quả

Truy vấn sử dụng now hoặc params thay đổi theo từng request có thể tạo cache key khác nhau hoặc kết quả thay đổi liên tục. Với báo cáo theo ngày đã chốt, tính ranh giới thời gian cố định ở ứng dụng và gửi timestamp cụ thể để truy vấn lặp lại dễ tái sử dụng hơn.

Không làm tròn thời gian chỉ để cache nếu nghiệp vụ thực sự yêu cầu rolling window. Đúng dữ liệu quan trọng hơn cache hit rate.

### 10.3. Request cache không thay query cache

Request cache lưu kết quả search request phù hợp ở cấp shard. Query cache lưu kết quả filter/query context phù hợp theo segment. Hai cache có semantics và điều kiện sử dụng khác nhau; không nên gộp chúng thành một khái niệm.

## 11. Những phần response thường làm tăng chi phí

| Thành phần | Tác động có thể có | Cách kiểm soát |
|---|---|---|
| Exact total hits | Tiếp tục đếm document khớp | false hoặc threshold nếu phù hợp |
| size lớn | Fetch và serialize nhiều document | Chỉ lấy số hit UI cần |
| _source lớn | Tăng I/O, parse và network | Source filtering hoặc docvalue_fields |
| Highlight | Phân tích field và tạo fragment | Chỉ highlight field cần thiết |
| Explain | Tính và trả chi tiết score | Chỉ bật cho debug |
| Profile | Thu thập số liệu chi tiết từng phần query | Dùng tạm thời khi chẩn đoán |
| Aggregation cardinality cao | Tăng CPU/memory và reduce | Filter sớm, giới hạn bucket, composite |
| Script score | Chạy script trên candidate | Thu hẹp inner query, dùng function_score nếu đủ |
| Nested query/inner_hits | Thêm công việc nested và fetch | Giới hạn inner_hits và nested scope |
| Sort nhiều field | Đọc/so sánh nhiều sort values | Giữ sort keys cần thiết |
| Nhiều shard | Fan-out, network và reduce | Routing, index design, shard sizing |
| Large response metadata | JSON và network overhead | Chọn field cần trả, filter_path |

Một response nhỏ không chứng minh query rẻ. Ví dụ size=1 có thể vẫn phải xét hàng triệu candidate để tìm document tốt nhất. Ngược lại, query đơn giản có thể chạy nhanh nhưng response lớn do trả nhiều _source.

## 12. Thiết kế response contract cho API ứng dụng

### 12.1. Không dùng một con số cho mọi trạng thái

API có thể trả cấu trúc:

~~~json
{
  "items": [],
  "page": {
    "size": 20,
    "has_more": true,
    "next_cursor": "opaque-signed-cursor"
  },
  "total": {
    "value": 1000,
    "relation": "gte",
    "exact": false
  },
  "execution": {
    "timed_out": false,
    "partial": false
  }
}
~~~

Nếu track_total_hits=false, total có thể là null/không có trường theo contract, thay vì value=0. Nếu relation=gte, exact=false. Nếu timed_out hoặc shard failures, execution.partial cần phản ánh trạng thái kết quả.

Đây là schema ứng dụng minh họa, không phải response mặc định của Elasticsearch.

### 12.2. Xử lý các trạng thái

| Elasticsearch response | Cách API ứng dụng nên diễn giải |
|---|---|
| timed_out=false, failed shards=0 | Search hoàn tất theo trạng thái shard được báo |
| timed_out=true | Kết quả có thể chưa đầy đủ |
| failed shards > 0 | Có shard không trả kết quả thành công |
| relation=eq | Total chính xác trong request hoàn tất |
| relation=gte | Total là cận dưới |
| total không có sẵn | Không biết tổng số; không gán 0 |
| terminated_early=true | Thu thập bị dừng sớm; không coi hits/total/aggregations là đầy đủ |

Nếu ứng dụng cho phép partial result, trả cờ rõ ràng và không đưa vào báo cáo chính xác. Nếu nghiệp vụ yêu cầu đầy đủ, cấu hình allow_partial_search_results=false và xử lý lỗi phù hợp.

### 12.3. Cursor nên được bảo vệ

Cursor pagination có thể chứa PIT ID, search_after values, query fingerprint, sort definition và thông tin tenant/session. Không nên để client tự sửa các giá trị này.

Có thể ký hoặc mã hóa cursor, gắn với user/tenant và thời hạn. Backend phải xác thực quyền ở mỗi request, kể cả khi PIT đang mở. PIT không phải cơ chế authorization.

## 13. REST lab: track_total_hits, timeout và payload

Lab dùng index riêng với dữ liệu giả. Cần endpoint HTTPS, API key có quyền tạo index, ghi document và search.

### 13.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_response_009"
~~~

Không commit API key vào Git hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác; không xóa index không rõ quyền sở hữu.

### 13.2. Tạo index và mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "status": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "price_minor": { "type": "long" },
        "description": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  }'
~~~

### 13.3. Nạp document mẫu

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe Bluetooth chống ồn","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":1290000,"description":"Tai nghe không dây chống ồn chủ động, thời lượng pin dài và micro đàm thoại rõ.","created_at":"2026-11-28T10:00:00Z"}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":890000,"description":"Thiết kế nhẹ cho vận động, chống mồ hôi và kết nối ổn định.","created_at":"2026-11-27T10:00:00Z"}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Loa Bluetooth mini","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":450000,"description":"Loa di động nhỏ gọn cho bàn làm việc và chuyến đi.","created_at":"2026-11-26T10:00:00Z"}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Tai nghe có dây","category":"audio","status":"draft","tenant_id":"tenant-a","price_minor":250000,"description":"Tai nghe có dây dùng cho học tập và gọi điện.","created_at":"2026-11-25T10:00:00Z"}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Bàn phím cơ","category":"computer-accessories","status":"published","tenant_id":"tenant-a","price_minor":1590000,"description":"Bàn phím cơ có đèn nền và switch tactile.","created_at":"2026-11-24T10:00:00Z"}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Tai nghe Bluetooth cao cấp","category":"audio","status":"published","tenant_id":"tenant-b","price_minor":2290000,"description":"Tai nghe cao cấp với âm thanh không gian và chống ồn.","created_at":"2026-11-23T10:00:00Z"}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","title":"Tai nghe Bluetooth văn phòng","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":1090000,"description":"Tai nghe cho cuộc gọi video, có micro khử nhiễu và đệm tai êm.","created_at":"2026-11-22T10:00:00Z"}
{"index":{"_id":"p-008"}}
{"product_id":"p-008","title":"Tai nghe gaming USB","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":990000,"description":"Tai nghe gaming với micro và âm thanh định hướng.","created_at":"2026-11-21T10:00:00Z"}
NDJSON
~~~

Nếu bulk response không có lỗi và tám thao tác thành công, _count của index dự kiến là 8. Lab dùng ID cố định nên chạy lại sẽ ghi đè cùng document, không tạo thêm bản sao.

### 13.4. Đếm chính xác

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": true,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Có 7 document status=published trong corpus mẫu, nên nếu request hoàn tất và không có shard failure, hits.total dự kiến là value=7, relation=eq. Response chỉ trả tối đa 3 document vì size=3.

### 13.5. Tắt total-hit tracking

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Kết quả vẫn trả tối đa ba document phù hợp. Không diễn giải việc total không được trả về thành zero matching documents.

### 13.6. Đếm chính xác tới ngưỡng

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": 5,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id"]
  }'
~~~

Với 7 document published, response total dự kiến có value=5, relation=gte. Đây là cận dưới, không phải tổng chính xác.

Thử thay ngưỡng thành 10: vì số hit là 7, response dự kiến value=7, relation=eq.

### 13.7. Filter tenant và trạng thái trước khi trả kết quả

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "track_total_hits": 10,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } }
        ]
      }
    },
    "_source": ["product_id", "title", "price_minor"]
  }'
~~~

Kỳ vọng 6 document của tenant-a có status published. p-004 bị loại vì draft; p-006 bị loại vì thuộc tenant-b. Đây là filter nghiệp vụ và phân quyền ở backend; không dựa vào client tự truyền tenant ID.

### 13.8. Giảm payload bằng source filtering

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "_source": ["product_id", "title", "price_minor"],
    "query": {
      "term": {
        "status": "published"
      }
    }
  }'
~~~

So sánh với request không có _source filter. Response không còn description dài. Tập hit và điều kiện match vẫn giữ nguyên.

### 13.9. Chỉ chạy aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "aggs": {
      "by_category": {
        "terms": {
          "field": "category"
        }
      }
    }
  }'
~~~

hits.hits không có document vì size=0, nhưng aggregation vẫn được tính. Trong corpus mẫu, bucket audio chứa các document published phù hợp; bucket computer-accessories chứa bàn phím cơ. Aggregation doc_count là số document trong bucket, không phải tổng hit response size.

### 13.10. Thử timeout

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?timeout=1ms&allow_partial_search_results=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "match_all": {}
    }
  }'
~~~

Index lab nhỏ có thể hoàn tất trước 1 ms nên timed_out có thể vẫn là false. Đây không phải bài test bắt buộc phải timeout; mục tiêu là quan sát trường timed_out và hiểu response contract. Không tạo tải cực lớn trên cluster dùng chung chỉ để ép timeout.

Nếu môi trường thử nghiệm có query đủ nặng và timeout xảy ra, ghi nhận timed_out=true và xác minh ứng dụng không đánh dấu kết quả là đầy đủ.

### 13.11. Thử terminate_after

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?terminate_after=1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

Trong index lab một shard mặc định, Elasticsearch có thể dừng sau khi thu thập một document khớp và response có thể báo terminated_early=true. Do terminate_after áp dụng trước sort, document trả về không được đảm bảo là document có giá thấp nhất trong toàn bộ tập published.

Kết quả thực tế phụ thuộc số shard, thứ tự segment và dữ liệu. Không dùng ví dụ này làm truy vấn production để lấy top-N chính xác.

### 13.12. Chỉ lấy một phần response bằng filter_path

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?filter_path=took,timed_out,_shards,hits.hits._id,hits.hits._source.product_id" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "_source": ["product_id"],
    "query": {
      "term": {
        "status": "published"
      }
    }
  }'
~~~

filter_path làm response JSON gọn hơn. Nó không thay thế việc giảm size, source filtering hoặc tối ưu query.

### 13.13. Dọn index lab

Chỉ xóa khi xác nhận index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh này xóa toàn bộ index. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 14. Tích hợp Java và Spring Data Elasticsearch

### 14.1. Thiết kế API response riêng với Elasticsearch response

Không nhất thiết trả nguyên SearchResponse cho frontend. Backend có thể chuyển đổi thành DTO rõ semantics:

~~~java
public record TotalHitsView(
    Long value,
    String relation,
    boolean exact
) {}

public record SearchExecutionView(
    boolean timedOut,
    boolean partial,
    boolean terminatedEarly
) {}

public record ProductSearchResponse<T>(
    List<T> items,
    TotalHitsView total,
    boolean hasMore,
    String nextCursor,
    SearchExecutionView execution
) {}
~~~

Nếu track_total_hits=false, total.value nên là null và exact=false. Nếu relation=gte, exact=false. Nếu timed_out hoặc shard failure, execution.partial=true theo chính sách API.

Đừng map total không có sẵn thành 0; 0 có nghĩa query hoàn tất và không có document phù hợp, khác hoàn toàn với “không yêu cầu đếm”.

### 14.2. Cấu hình request theo nhu cầu

Pseudocode Java API Client:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size(20)
    .trackTotalHits(t -> t.enabled(false))
    .query(q -> q.match(m -> m
        .field("title")
        .query("tai nghe bluetooth")
    ))
    .source(src -> src.filter(f -> f
        .includes("product_id", "title", "price_minor")
    ))
);
~~~

Builder API thay đổi theo phiên bản Java API Client. Đoạn trên minh họa mục tiêu cấu hình: size giới hạn hits trả về, trackTotalHits tắt exact count và source filtering giới hạn payload. Kiểm tra request JSON được gửi thực tế trong version đang dùng.

### 14.3. Xử lý total relation

Pseudocode:

~~~java
TotalHitsView toView(TotalHits totalHits) {
    if (totalHits == null) {
        return new TotalHitsView(null, null, false);
    }

    boolean exact = totalHits.relation() == TotalHitsRelation.Eq;

    return new TotalHitsView(
        totalHits.value(),
        totalHits.relation().jsonValue(),
        exact
    );
}
~~~

Tên method và enum có thể khác theo version client. Điều cần giữ là:

- Không có total: không biết tổng số.
- relation eq: total chính xác.
- relation gte: total là cận dưới.

### 14.4. Xử lý timeout và shard failures

Sau khi nhận response, kiểm tra:

- timed_out.
- _shards.failed và failure details.
- terminated_early.
- hits.total.relation.
- took và client elapsed time.

Nếu request ném exception do allow_partial_search_results=false hoặc transport timeout, chuyển sang error path. Không catch mọi exception rồi trả danh sách rỗng, vì điều đó làm lỗi hạ tầng giống như “không có kết quả”.

### 14.5. Pagination với search_after

Trong cursor pagination:

1. Dùng track_total_hits=false nếu không cần total.
2. Đặt size phù hợp và sort ổn định.
3. Lấy sort values của hit cuối đã trả cho client.
4. Ký cursor có chứa query fingerprint, sort, PIT ID và sort values.
5. Request sau xác minh cursor và dùng search_after.
6. Khi dùng size+1, cursor lấy từ hit thứ pageSize, không phải hit dư.
7. Đóng PIT khi hoàn tất hoặc hết phiên.

Spring Data Elasticsearch có các abstraction Pageable, SearchHits và native query; hỗ trợ PIT/search_after tùy version. Khi cần semantics chi tiết, dùng Java API Client trong adapter hoặc native API được version Spring Data hỗ trợ. Không giả định PageRequest tự động chuyển thành cursor pagination.

## 15. Đo lường và tối ưu theo ngân sách

### 15.1. Tách query phase, fetch phase và network

Một search request có thể tốn ở nhiều giai đoạn:

~~~text
Client request
   |
   v
Queue / coordinating node
   |
   v
Query phase trên các shard
   |-- Query matching
   |-- Sort / scoring
   |-- Total hit tracking
   |-- Aggregations
   |
   v
Reduce shard results
   |
   v
Fetch phase
   |-- Load requested fields
   |-- Highlight / source extraction
   |
   v
Serialize response
   |
   v
Network -> Application -> UI
~~~

took chủ yếu phản ánh thời gian Elasticsearch xử lý search, còn client elapsed time bao gồm nhiều phần khác. Đo cả hai để xác định bottleneck.

### 15.2. Ma trận benchmark

| Run | track_total_hits | size | _source | Mục tiêu |
|---|---|---:|---|---|
| A | true | 20 | Toàn bộ | Baseline exact count |
| B | false | 20 | Toàn bộ | Đo chi phí total-hit tracking |
| C | 1000 | 20 | Toàn bộ | Đo threshold |
| D | false | 20 | Chọn 3 field | Đo payload/fetch |
| E | false | 0 | Không cần hits | Đo aggregation-only |
| F | false | 21 | Chọn 3 field | Infinite scroll has_more |

Giữ nguyên query, corpus, mapping, shard, concurrency và workload. Chạy warm-up, lặp nhiều lần, ghi median/p95/p99. Đừng thay đồng thời track_total_hits, size, source filtering và shard count rồi kết luận yếu tố nào tạo cải thiện.

### 15.3. Metrics cần theo dõi

| Metric | Vì sao cần |
|---|---|
| Elasticsearch took | Thời gian xử lý search được báo từ cluster |
| Client end-to-end latency | Thời gian thực tế ứng dụng chờ |
| timed_out rate | Tỷ lệ search hết thời gian |
| shard failure rate | Tỷ lệ response thiếu shard |
| total relation distribution | Tỷ lệ eq/gte/không có total |
| response bytes | Payload thực truyền qua mạng |
| hits returned | Số document thực trả |
| aggregation latency | Chi phí tổng hợp riêng |
| CPU/heap/GC | Áp lực node |
| search queue/rejections | Khả năng tiếp nhận tải |
| PIT open count/lifetime | Chi phí giữ snapshot |
| has_more ratio | Mức độ người dùng tiếp tục phân trang |

### 15.4. Đặt ngân sách theo endpoint

Không có một cấu hình dùng chung cho mọi endpoint:

| Endpoint | Total-hit policy | Response policy | Timeout/partial policy |
|---|---|---|---|
| Search box | false | size nhỏ, source tối thiểu | Timeout ngắn, UX chịu partial có nhãn |
| Infinite scroll | false | size+1, cursor | PIT và cleanup |
| Trang admin | Threshold hoặc true | Field phục vụ bảng | Có thể yêu cầu đầy đủ hơn |
| Dashboard | false nếu aggregation đủ | size=0, buckets giới hạn | Cache khi phù hợp |
| Báo cáo đối soát | true hoặc Count API | Chỉ dữ liệu cần thiết | Không chấp nhận partial |
| Debug endpoint | Tùy mục tiêu | Explain/Profile có giới hạn | Chỉ dùng có kiểm soát |

Ngân sách nên dựa trên SLA, số shard, kích thước index, concurrency và mức chính xác mà nghiệp vụ yêu cầu.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| UI hiển thị 10.000 như tổng chính xác | relation gte bị bỏ qua | Đọc cả value và relation |
| track_total_hits=false nhưng ứng dụng báo 0 | Không có total bị map thành zero | Biểu diễn total là unknown/null |
| size=10 mà query vẫn chậm | Candidate rộng, exact count, sort hoặc aggregation | Tối ưu inner query/filter, total tracking và shard |
| timed_out=true nhưng UI báo hết kết quả | Không kiểm tra timeout flag | Đánh dấu partial, cho retry |
| HTTP 200 nhưng thiếu shard | Ứng dụng chỉ kiểm tra HTTP status | Kiểm tra _shards.failed và failures |
| terminate_after trả top hit sai | Dừng trước sort | Không dùng khi cần top-N chính xác |
| terminate_after không giới hạn toàn request | Nhầm per-shard thành global | Tính theo số shard và chấp nhận semantics |
| size=0 nhưng aggregation vẫn chậm | Aggregation phải xử lý toàn tập phù hợp | Filter sớm, giới hạn buckets, benchmark |
| filter_path làm query nhanh hơn nhiều như kỳ vọng | Nhầm response filtering với execution filtering | Giảm payload và tối ưu query riêng |
| Source filtering giảm payload nhưng fetch vẫn tốn | _source cần giải mã để trích field | Dùng docvalue_fields khi field phù hợp |
| Count API bị xem là miễn phí | Vẫn phải xác định document khớp | Giới hạn query và theo dõi latency |
| timeout bị tăng liên tục | Query/shard/node bottleneck chưa xử lý | Profile, giảm fan-out và candidate |
| PIT giữ tài nguyên quá lâu | Không đóng hoặc keep_alive quá dài | Cleanup và giới hạn phiên |
| has_more sai ở trang cuối | Không dùng size+1 hoặc cursor sai | Dùng pageSize+1 và cursor của hit cuối đã trả |

### 16.1. Trình tự chẩn đoán

1. Kiểm tra request có bật exact total hay không.
2. Kiểm tra size và số shard tham gia.
3. Đọc timed_out, _shards.failed và terminated_early.
4. Xác minh relation của hits.total.
5. Tách query-only khỏi aggregation và fetch.
6. Giảm _source, highlight và các field response không cần.
7. Đo took, client elapsed time và response bytes.
8. Dùng Profile API tạm thời nếu cần xác định query bottleneck.
9. Kiểm tra routing, shard fan-out, queue, CPU, heap và disk.
10. Xác nhận ứng dụng không biến partial/unknown thành complete/zero.

## 17. Bài tập tự kiểm tra

1. Phân biệt số document trong hits.hits với hits.total.
2. relation=gte có ý nghĩa gì? Vì sao không được hiển thị value như tổng chính xác?
3. Khi nào chọn track_total_hits=false, true và một số nguyên?
4. Nếu size=20 và tổng hit là 100.000, response trả bao nhiêu document?
5. Vì sao track_total_hits=false không làm aggregation miễn phí?
6. timeout khác terminate_after ở điểm nào?
7. Vì sao timeout=true không chứng minh query không có kết quả?
8. allow_partial_search_results=false có ý nghĩa gì với API cần kết quả đầy đủ?
9. terminate_after áp dụng theo shard hay toàn request?
10. Vì sao terminate_after có thể làm top-N theo sort không chính xác?
11. _source filtering khác filter_path thế nào?
12. Khi nào dùng docvalue_fields?
13. Vì sao size=0 vẫn có thể chạy aggregation tốn kém?
14. Count API và cardinality aggregation khác nhau thế nào?
15. Thiết kế has_more bằng size+1 cho page size 20; cursor lấy từ hit nào?
16. Vì sao PIT cần thiết khi index thay đổi trong quá trình search_after?
17. Nếu request timed_out=true nhưng có 10 hits, API nên trả execution state thế nào?
18. Thiết kế benchmark so sánh exact count, threshold và disabled total tracking trên cùng query.
19. Những metrics nào cần theo dõi để phân biệt query phase, fetch phase và network bottleneck?
20. Một dashboard chỉ cần số đơn theo trạng thái; hãy đề xuất search request giảm payload và không đếm total hits không cần thiết.

## 18. Checklist trước khi đưa search response vào production

- [ ] Đã xác định endpoint có thực sự cần tổng hit chính xác hay không.
- [ ] track_total_hits được đặt rõ: false, true hoặc threshold.
- [ ] Ứng dụng đọc hits.total.value cùng relation.
- [ ] Không biến total không có sẵn thành 0.
- [ ] relation gte được hiển thị như cận dưới.
- [ ] size chỉ lấy số hit UI cần.
- [ ] Infinite scroll dùng size+1 hoặc cursor có semantics rõ.
- [ ] Cursor lấy sort values từ hit cuối đã trả, không phải hit dư.
- [ ] Deep pagination dùng search_after và PIT khi cần snapshot.
- [ ] Timeout được cấu hình theo ngân sách endpoint.
- [ ] Ứng dụng kiểm tra timed_out và shard failures.
- [ ] Partial results có trạng thái riêng, không giả làm kết quả đầy đủ.
- [ ] terminate_after chỉ dùng khi chấp nhận semantics dừng sớm.
- [ ] Không dùng terminate_after cho exact count, top-N chính xác hoặc báo cáo đầy đủ.
- [ ] _source filtering/fields được giới hạn theo nhu cầu UI.
- [ ] docvalue_fields chỉ dùng với field hỗ trợ doc values.
- [ ] filter_path không bị nhầm là tối ưu query execution.
- [ ] Aggregation có size=0 khi không cần hits và có giới hạn buckets phù hợp.
- [ ] Count API được dùng cho count-only endpoint khi thích hợp.
- [ ] Cardinality không bị xem là exact distinct count.
- [ ] Shard fan-out, routing và concurrency được đo.
- [ ] Request cache chỉ bật khi request có khả năng tái sử dụng.
- [ ] Có metrics took, client latency, response bytes, timeout và shard failure.
- [ ] Có test cho relation eq/gte, total unknown, timeout, partial và terminated_early.

## 19. Tài liệu tham khảo chính thức

- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): track_total_hits, timeout, terminate_after, size, routing và các tham số search.
- [Elasticsearch — Search your data](https://www.elastic.co/docs/solutions/search): query, response và cách tìm kiếm.
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): from/size, search_after và PIT.
- [Elasticsearch — Count API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count): đếm document khớp query.
- [Elasticsearch — Search request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache): điều kiện cache và hành vi invalidation.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): đọc field dạng cột.
- [Elasticsearch — Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): phân tích chi phí query theo shard.
- [Elasticsearch — Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): các setting điều khiển search và partial results.

**Ghi nhớ:** track_total_hits điều khiển mức độ đếm, timeout giới hạn thời gian xử lý và terminate_after dừng thu thập sớm trên từng shard. size chỉ giới hạn số hit trả về; source filtering và filter_path chỉ làm response gọn hơn theo hai tầng khác nhau. Thiết kế API phải giữ nguyên semantics của total, timeout và partial results, đặc biệt khi dùng infinite scroll hoặc PIT + search_after.
