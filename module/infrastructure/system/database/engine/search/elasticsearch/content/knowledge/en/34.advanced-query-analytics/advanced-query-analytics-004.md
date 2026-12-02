# Đối chiếu Query DSL, SQL và ES|QL theo bài toán

Elasticsearch cung cấp nhiều cách diễn đạt một yêu cầu tìm kiếm hoặc phân tích. Query DSL biểu diễn truy vấn bằng JSON và cho phép điều khiển sâu các tính năng tìm kiếm. Elasticsearch SQL dùng cú pháp gần với SQL để đọc dữ liệu theo hàng và cột. ES|QL dùng chuỗi lệnh dạng pipeline, trong đó kết quả của bước trước được chuyển sang bước tiếp theo để lọc, tính toán, nhóm và sắp xếp.

Ba cách này có thể giải quyết một số bài toán giống nhau, nhưng khác về mô hình tư duy, khả năng biểu đạt và dạng kết quả. Chọn đúng ngôn ngữ giúp truy vấn dễ đọc, dễ bảo trì và tận dụng được tính năng phù hợp của Elasticsearch.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Truy vấn và phân tích mở rộng**, bài này đối chiếu Query DSL, SQL và ES|QL trên cùng các bài toán, đồng thời chỉ ra khi nào nên chọn từng cách.

## 1. Ba cách truy vấn và mục tiêu thiết kế

### Query DSL: biểu diễn trực tiếp khả năng tìm kiếm của Elasticsearch

Query DSL là ngôn ngữ truy vấn dạng JSON được gửi qua Search API. Một request có thể kết hợp:

- **Query context:** xác định document phù hợp và có thể tính relevance score.
- **Filter context:** lọc document theo điều kiện đúng/sai mà không cần tính score cho điều kiện đó.
- **Sort và pagination:** sắp xếp, phân trang bằng from/size hoặc search_after.
- **Aggregations:** nhóm và tính toán trên tập document phù hợp.
- **Highlight, suggest, inner_hits:** bổ sung trải nghiệm tìm kiếm.
- **Nested, geo, vector và các query chuyên biệt:** điều khiển các tính năng tìm kiếm nâng cao.

Query DSL phù hợp khi ứng dụng cần điều khiển chi tiết cách tìm kiếm, ranking và response. Đổi lại, request JSON có thể dài và lồng nhiều cấp, nhất là khi có nhiều nhánh bool hoặc aggregation.

### Elasticsearch SQL: diễn đạt truy vấn theo hàng và cột

Elasticsearch SQL cung cấp cú pháp gần với SQL quen thuộc: SELECT, FROM, WHERE, GROUP BY, ORDER BY và LIMIT. Người dùng có thể đọc dữ liệu Elasticsearch như một tập bảng logic và nhận kết quả dạng cột/hàng.

SQL hữu ích cho truy vấn ad hoc, báo cáo, phân tích bảng đơn giản và tích hợp qua JDBC hoặc ODBC. Elasticsearch SQL chỉ hỗ trợ một tập con của SQL phù hợp với mô hình dữ liệu và khả năng của Elasticsearch. Không nên giả định mọi cú pháp của một hệ quản trị quan hệ đều có thể chạy nguyên trạng.

### ES|QL: xử lý dữ liệu theo pipeline

ES|QL là ngôn ngữ truy vấn dạng pipeline. Truy vấn thường bắt đầu bằng FROM, sau đó nối các lệnh bằng dấu |. Mỗi lệnh nhận bảng kết quả từ bước trước và tạo ra bảng mới.

Các lệnh thường gặp:

- FROM: chọn index hoặc nguồn dữ liệu.
- WHERE: lọc hàng theo điều kiện.
- KEEP, DROP, RENAME: chọn, bỏ hoặc đổi tên cột.
- EVAL: tạo hoặc tính toán cột.
- STATS: nhóm và tính toán tổng hợp.
- SORT, LIMIT: sắp xếp và giới hạn kết quả.
- ENRICH: bổ sung thông tin từ enrich policy.
- LOOKUP JOIN: kết hợp dữ liệu tra cứu khi phiên bản và cấu hình hỗ trợ.

ES|QL hữu ích khi một bài toán cần nhiều bước biến đổi dữ liệu liên tiếp, cần thể hiện rõ luồng xử lý hoặc cần kết hợp lọc, tính cột và tổng hợp trong một câu truy vấn. Khả năng của ES|QL thay đổi theo phiên bản; cần kiểm tra lệnh, hàm và kiểu dữ liệu được hỗ trợ trong cluster đang sử dụng.

## 2. Chuẩn bị cùng một bộ dữ liệu để so sánh

Để so sánh công bằng, cả ba cách truy vấn phải dùng cùng index, mapping, dữ liệu và điều kiện nghiệp vụ. Ví dụ sử dụng index **orders** với các trường:

| Field | Mapping | Ý nghĩa |
|---|---|---|
| order_id | keyword | Mã đơn hàng |
| customer_id | keyword | Mã khách hàng |
| status | keyword | Trạng thái đơn |
| region | keyword | Khu vực |
| created_at | date | Thời điểm tạo |
| total | double | Tổng giá trị đơn |

Tạo index với mapping tường minh:

~~~json
PUT orders
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total": {
        "type": "double"
      }
    }
  }
}
~~~

Dữ liệu mẫu:

~~~http
POST _bulk
{"index":{"_index":"orders","_id":"o-1001"}}
{"order_id":"o-1001","customer_id":"c-01","status":"PAID","region":"north","created_at":"2026-11-03T09:15:00Z","total":125.5}
{"index":{"_index":"orders","_id":"o-1002"}}
{"order_id":"o-1002","customer_id":"c-02","status":"PAID","region":"south","created_at":"2026-11-05T11:20:00Z","total":240.0}
{"index":{"_index":"orders","_id":"o-1003"}}
{"order_id":"o-1003","customer_id":"c-03","status":"PENDING","region":"north","created_at":"2026-11-07T08:00:00Z","total":80.0}
{"index":{"_index":"orders","_id":"o-1004"}}
{"order_id":"o-1004","customer_id":"c-01","status":"PAID","region":"north","created_at":"2026-11-12T14:45:00Z","total":310.0}
{"index":{"_index":"orders","_id":"o-1005"}}
{"order_id":"o-1005","customer_id":"c-04","status":"CANCELLED","region":"west","created_at":"2026-11-15T16:10:00Z","total":55.0}
~~~

Bài toán xuyên suốt: **tính số đơn hàng đã thanh toán và tổng doanh thu theo khu vực trong tháng 11/2026, sắp xếp doanh thu giảm dần và lấy tối đa 10 khu vực**.

Điều kiện nghiệp vụ giống nhau ở cả ba truy vấn:

- status bằng PAID.
- created_at từ đầu tháng 11 đến trước đầu tháng 12/2026.
- Nhóm theo region.
- Tính số đơn và tổng total.
- Sắp xếp theo doanh thu giảm dần, lấy 10 nhóm.

Khoảng thời gian dùng cận đầu bao gồm và cận cuối không bao gồm giúp tránh phải đoán thời điểm cuối cùng của ngày hoặc tháng.

## 3. Cùng bài toán bằng Query DSL

Query DSL dùng bool.filter để áp dụng điều kiện trạng thái và khoảng thời gian. Vì bài toán chỉ cần thống kê, đặt size: 0 để không trả danh sách hit. Aggregation terms nhóm theo region; các metric con tính tổng doanh thu và số đơn.

~~~json
POST orders/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "revenue_by_region": {
      "terms": {
        "field": "region",
        "size": 10,
        "order": {
          "revenue": "desc"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total"
          }
        },
        "order_count": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

Một số điểm đáng chú ý:

- term phù hợp với status có mapping keyword, vì điều kiện cần khớp chính xác giá trị.
- range diễn đạt khoảng thời gian trên field date.
- filter không tính relevance score cho các điều kiện lọc.
- size: 0 bỏ phần hit, giảm response khi chỉ cần aggregation.
- terms tạo bucket theo từng region.
- order trong terms aggregation sắp xếp bucket theo metric revenue.

Kết quả nằm trong aggregations.revenue_by_region.buckets. Mỗi bucket có key, doc_count, revenue.value và order_count.value. Đây là response JSON có cấu trúc phù hợp để ứng dụng xử lý trực tiếp.

Lưu ý khi chạy trên nhiều shard: terms aggregation thu thập các bucket ứng viên từ từng shard rồi reduce ở coordinating node. Sắp xếp bucket theo một metric như sum giảm dần có thể bỏ sót bucket có tổng lớn nếu bucket đó không nằm trong tập ứng viên được gửi lên. Ví dụ trên phù hợp để minh họa cú pháp và dữ liệu nhỏ; với báo cáo cần đầy đủ hoặc top bucket chính xác, hãy kiểm tra độ chính xác phân tán, điều chỉnh shard_size khi phù hợp hoặc dùng composite aggregation để duyệt hết bucket rồi sắp xếp kết quả sau khi thu thập.

Query DSL cũng cho phép kết hợp aggregation nhiều tầng, filter aggregation, pipeline aggregation và các tính năng nâng cao khác. Khi bài toán cần kiểm soát chính xác cấu trúc response hoặc tận dụng đầy đủ tính năng search, Query DSL thường là lựa chọn trực tiếp nhất.

## 4. Cùng bài toán bằng Elasticsearch SQL

SQL diễn đạt cùng điều kiện theo cách quen thuộc với người làm báo cáo:

~~~json
POST /_sql?format=txt
{
  "query": "SELECT region, COUNT(*) AS order_count, SUM(total) AS revenue FROM orders WHERE status = 'PAID' AND created_at >= '2026-11-01T00:00:00Z' AND created_at < '2026-12-01T00:00:00Z' GROUP BY region ORDER BY revenue DESC LIMIT 10"
}
~~~

Đọc câu truy vấn theo thứ tự:

- SELECT chọn các cột cần trả về và biểu thức tổng hợp.
- FROM orders chọn index nguồn.
- WHERE lọc trạng thái và thời gian.
- GROUP BY region nhóm theo khu vực.
- ORDER BY revenue DESC sắp xếp doanh thu giảm dần.
- LIMIT 10 giới hạn số dòng.

Với format=txt, kết quả được trình bày thành bảng văn bản. Có thể dùng format=json để nhận cấu trúc JSON có columns và rows, thuận tiện cho ứng dụng hoặc công cụ phân tích.

SQL giúp câu truy vấn báo cáo ngắn và dễ đọc hơn khi người viết quen tư duy quan hệ. Tuy nhiên, cần kiểm tra khả năng hỗ trợ của Elasticsearch SQL đối với hàm, kiểu field và cú pháp được sử dụng. Một truy vấn SQL hợp lệ ở PostgreSQL hoặc MySQL không nhất thiết được Elasticsearch SQL chấp nhận.

### Dùng SQL cursor cho kết quả lớn

Khi kết quả có nhiều dòng, SQL có thể trả cursor để client lấy dữ liệu theo từng batch. Ví dụ:

~~~json
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, created_at, total FROM orders ORDER BY created_at DESC",
  "fetch_size": 1000
}
~~~

Nếu response có trường cursor, gửi cursor đó trong request tiếp theo để lấy batch kế tiếp:

~~~json
POST /_sql?format=json
{
  "cursor": "CURSOR_VALUE"
}
~~~

Khi hoàn tất, đóng cursor:

~~~json
POST /_sql/close
{
  "cursor": "CURSOR_VALUE"
}
~~~

CURSOR_VALUE là giá trị thực nhận từ response trước, không phải chuỗi cố định. Client cần đóng cursor khi đã đọc xong để giải phóng tài nguyên liên quan.

## 5. Cùng bài toán bằng ES|QL

ES|QL biểu diễn bài toán thành một chuỗi bước:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| WHERE status == \"PAID\" AND created_at >= TO_DATETIME(\"2026-11-01T00:00:00Z\") AND created_at < TO_DATETIME(\"2026-12-01T00:00:00Z\")\n| STATS order_count = COUNT(*), revenue = SUM(total) BY region\n| SORT revenue DESC\n| LIMIT 10"
}
~~~

Đọc pipeline từ trên xuống:

1. FROM orders đọc dữ liệu từ index orders.
2. WHERE giữ lại các đơn đã thanh toán trong khoảng thời gian.
3. STATS nhóm theo region và tính số đơn, doanh thu.
4. SORT sắp xếp theo doanh thu giảm dần.
5. LIMIT giữ tối đa 10 dòng.

Dấu | thể hiện kết quả của lệnh trước được chuyển sang lệnh tiếp theo. Cách viết này hữu ích khi cần thêm các bước biến đổi mà không phải lồng nhiều object JSON.

Ví dụ thêm cột phân loại quy mô đơn hàng trước khi tổng hợp:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| EVAL order_size = CASE(total >= 200, \"LARGE\", total >= 100, \"MEDIUM\", \"SMALL\")\n| WHERE status == \"PAID\"\n| STATS order_count = COUNT(*), revenue = SUM(total) BY region, order_size\n| SORT revenue DESC\n| LIMIT 20"
}
~~~

Ở đây EVAL tạo cột order_size; STATS nhóm theo cả region và order_size. Khi thêm nhiều bước như chuẩn hóa, phân loại, lọc và tổng hợp, pipeline thường thể hiện thứ tự xử lý rõ ràng.

Tên hàm, cú pháp biểu thức và kiểu dữ liệu được hỗ trợ phụ thuộc phiên bản Elasticsearch. Hãy kiểm tra ES|QL reference của phiên bản cluster trước khi dùng các hàm như CASE, TO_DATETIME hoặc các lệnh nâng cao trong production.

## 6. So sánh kết quả và cách diễn đạt

Cùng một bài toán nhưng ba API trả về kết quả theo ba hình thức:

| Tiêu chí | Query DSL | Elasticsearch SQL | ES|QL |
|---|---|---|---|
| Cách diễn đạt | JSON query và aggregation | Câu lệnh SQL | Pipeline các lệnh |
| Lọc dữ liệu | query, bool.filter | WHERE | WHERE |
| Tổng hợp | aggs | GROUP BY và hàm aggregate | STATS |
| Sắp xếp | sort, terms.order | ORDER BY | SORT |
| Giới hạn kết quả | size, bucket size | LIMIT, fetch_size | LIMIT và cơ chế truy vấn theo phiên bản |
| Kết quả | Hits và aggregation JSON | Cột và hàng | Bảng kết quả từ pipeline |
| Tính điểm relevance | Điều khiển trực tiếp qua query context | Hạn chế hơn so với Query DSL | Tùy khả năng full-text và score của ES|QL |
| Điều khiển tính năng search | Rất chi tiết | Theo tập con SQL được hỗ trợ | Theo lệnh và hàm ES|QL |
| Tích hợp quen thuộc | REST API và Elasticsearch client | JDBC, ODBC, REST SQL API | REST ES|QL và công cụ hỗ trợ ES|QL |

Nếu dùng format=json, SQL và ES|QL đều có thể trả dữ liệu dạng JSON, nhưng cấu trúc kết quả vẫn khác nhau. Query DSL trả về đối tượng search response với hits, aggregations và metadata. SQL/ES|QL thiên về kết quả dạng bảng, phù hợp để hiển thị hoặc chuyển sang bước phân tích tiếp theo.

Không nên so sánh hiệu năng chỉ bằng số ký tự của câu truy vấn. Một truy vấn SQL có thể được chuyển thành công việc tìm kiếm tương tự Query DSL; một pipeline ES|QL cũng có thể thực hiện nhiều bước xử lý. Kết quả phụ thuộc số shard, số document, mapping, filter selectivity, aggregation, sort, cache và tài nguyên cluster.

## 7. Chọn theo loại bài toán tìm kiếm

### Tìm kiếm toàn văn và relevance ranking

Khi cần tìm sản phẩm theo tên/mô tả, tăng trọng số một field, kết hợp nhiều query và điều khiển điểm relevance, Query DSL thường phù hợp nhất.

Ví dụ:

~~~json
POST products/_search
{
  "size": 20,
  "query": {
    "multi_match": {
      "query": "wireless mechanical keyboard",
      "fields": [
        "name^3",
        "description"
      ],
      "type": "best_fields"
    }
  },
  "highlight": {
    "fields": {
      "name": {},
      "description": {}
    }
  }
}
~~~

name^3 tăng trọng số field name so với description. highlight trả các đoạn văn bản có match để giao diện làm nổi bật. Những điều khiển như bool query, minimum_should_match, function_score, rescore hoặc các query chuyên biệt có cấu trúc tự nhiên trong Query DSL.

SQL và ES|QL có khả năng full-text theo các hàm và tính năng mà phiên bản hỗ trợ, nhưng khi cần cấu hình sâu về scoring, highlight, nested query hoặc response search chuyên biệt, hãy kiểm tra kỹ khả năng biểu đạt trước khi chọn chúng.

### Báo cáo và truy vấn bảng

Với yêu cầu như doanh thu theo tháng, số lượng đơn theo trạng thái, top khách hàng hoặc thống kê theo vùng, SQL có thể là lựa chọn dễ đọc cho nhóm quen SQL.

ES|QL phù hợp khi báo cáo cần nhiều bước biến đổi, ví dụ lọc dữ liệu, tính cột dẫn xuất, phân nhóm nhiều chiều, sắp xếp và giới hạn kết quả. Query DSL vẫn làm được các phép tổng hợp này nhưng cấu trúc aggregation lồng nhau có thể dài hơn.

### Truy vấn vector và tìm kiếm kết hợp

Khi cần kNN, semantic search, hybrid search hoặc kết hợp lexical query với vector query, Query DSL cung cấp cách điều khiển search request chi tiết theo tính năng và phiên bản. Các khả năng liên quan đến vector và semantic search có thể tiếp tục được mở rộng trong ES|QL theo từng phiên bản; không nên giả định hai giao diện hỗ trợ cùng một tập tính năng.

Trước khi chọn SQL hoặc ES|QL cho một truy vấn vector, kiểm tra tài liệu phiên bản, loại field vector, cách tính score, filter và giới hạn số candidate. Nếu một tính năng search chưa được ngôn ngữ đó hỗ trợ, dùng Query DSL hoặc API chuyên biệt.

## 8. So sánh cùng một bài toán theo các tiêu chí vận hành

| Tiêu chí quyết định | Query DSL phù hợp khi | SQL phù hợp khi | ES|QL phù hợp khi |
|---|---|---|---|
| Độ phức tạp search | Có nested, scoring, highlight, suggest, geo hoặc vector | Điều kiện lọc và phép tính tương đối chuẩn | Có chuỗi biến đổi và phân tích nhiều bước |
| Người viết | Developer tích hợp Elasticsearch | Analyst hoặc developer quen SQL | Analyst/engineer thích pipeline |
| Kết quả | Ứng dụng cần hits, score, highlight và aggregation JSON | Bảng hàng/cột hoặc connector BI | Bảng sau chuỗi xử lý |
| Tích hợp | REST API và Elasticsearch client | JDBC/ODBC và SQL REST API | REST ES|QL và công cụ hỗ trợ |
| Tính linh hoạt | Cao với tính năng search | Giới hạn theo SQL subset được hỗ trợ | Theo lệnh/hàm được hỗ trợ |
| Bảo trì | Cần quy ước cấu trúc JSON và builder | Câu SQL dễ đọc với truy vấn bảng | Pipeline thể hiện rõ từng bước |

Có thể dùng nhiều ngôn ngữ trong cùng một hệ thống. Ví dụ:

- Trang tìm kiếm sản phẩm dùng Query DSL để ranking và highlight.
- Dashboard doanh thu dùng SQL để nhóm và tính toán.
- Điều tra log hoặc phân tích dữ liệu nhiều bước dùng ES|QL.
- Một ứng dụng backend có thể gọi các API khác nhau theo từng endpoint, miễn là cùng thống nhất mapping, quyền và semantics dữ liệu.

## 9. Chuyển đổi và kiểm tra truy vấn

### Dịch SQL sang Query DSL

Elasticsearch SQL có Translate API để xem một câu SQL được chuyển thành Query DSL như thế nào:

~~~json
POST /_sql/translate
{
  "query": "SELECT order_id, total FROM orders WHERE status = 'PAID' ORDER BY total DESC LIMIT 10"
}
~~~

API trả về biểu diễn truy vấn tương ứng nếu câu SQL được hỗ trợ. Đây là công cụ hữu ích để học cách Elasticsearch thực thi một câu SQL hoặc điều tra sự khác biệt về hành vi. Bản dịch không có nghĩa mọi tính năng SQL đều tương đương hoàn toàn với một request Search API do ứng dụng tự thiết kế.

### Kiểm tra Query DSL

Có thể dùng Validate Query API để kiểm tra cú pháp và yêu cầu giải thích:

~~~json
POST orders/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        }
      ]
    }
  }
}
~~~

Khi cần điều tra chi phí query, Profile API có thể cung cấp chi tiết thời gian ở các phần thực thi. Profiling tạo overhead, vì vậy chỉ nên bật trong lúc chẩn đoán và đo lại bằng request bình thường.

### Kiểm tra ES|QL

ES|QL có cú pháp và kiểu dữ liệu riêng. Khi truy vấn lỗi, kiểm tra lần lượt nguồn dữ liệu, tên field, kiểu field, biểu thức, hàm và thứ tự các lệnh. Một cột được tạo bằng EVAL chỉ tồn tại trong pipeline từ vị trí tạo trở đi; không thể tham chiếu nó ở bước trước đó.

Có thể bắt đầu bằng pipeline nhỏ:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| LIMIT 5"
}
~~~

Sau đó thêm từng lệnh WHERE, EVAL, STATS hoặc SORT để khoanh vùng lỗi. Cách này đặc biệt hữu ích khi pipeline có nhiều biểu thức và hàm.

## 10. Hiệu năng và những khác biệt cần lưu ý

### Filter và scoring

Trong Query DSL, bool.filter diễn đạt điều kiện lọc không cần score, còn must và should có thể tham gia tính relevance. Khi tìm kiếm chính xác theo trạng thái, ID hoặc khoảng ngày, filter context thường phù hợp. Khi tìm văn bản cần xếp hạng, query context là thành phần quan trọng.

SQL WHERE và ES|QL WHERE chủ yếu diễn đạt điều kiện giữ hoặc loại hàng. Chúng không cung cấp cùng mức điều khiển scoring như cấu trúc Query DSL. Nếu score là một phần của logic sản phẩm, hãy xác định rõ cách API được chọn hỗ trợ nó.

### Aggregation và STATS

Query DSL có nhiều loại aggregation: bucket, metric, pipeline và các cấu trúc lồng nhau. SQL cung cấp các hàm tổng hợp quen thuộc và GROUP BY. ES|QL dùng STATS để nhóm và tính metric.

Một phép terms aggregation trong Query DSL có các tùy chọn riêng như size, shard_size, order và xử lý bucket. GROUP BY hay STATS BY không nhất thiết có semantics hoặc tùy chọn điều khiển hoàn toàn giống nhau. Khi kết quả cần chính xác về cardinality, thứ tự bucket hoặc phân trang bucket, hãy kiểm tra giới hạn và cách tính của từng API.

### Phân trang và kết quả lớn

- Query DSL có from/size cho phân trang nông. Với phân trang sâu, xem xét search_after và Point in Time (PIT) khi cần một góc nhìn ổn định.
- SQL hỗ trợ fetch_size và cursor để lấy kết quả theo batch.
- ES|QL có LIMIT và các cơ chế truy vấn/phân trang theo phiên bản. Kiểm tra API và giới hạn response của cluster khi kết quả lớn.

Không tải toàn bộ dữ liệu lớn vào bộ nhớ ứng dụng chỉ để xử lý tiếp nếu có thể lọc và tổng hợp gần nơi lưu trữ. Chọn fetch size, limit và cách phân trang theo kích thước dữ liệu, giới hạn API và tài nguyên client.

### Đo lường thay vì suy đoán

Khi so sánh ba cách truy vấn:

1. Dùng cùng index, mapping, dữ liệu và khoảng thời gian.
2. Dùng cùng điều kiện lọc và cùng logic tính toán.
3. Chạy nhiều lần để nhận biết ảnh hưởng cache và tải nền.
4. Ghi nhận latency p50/p95, response size và số dòng/bucket trả về.
5. Quan sát CPU, heap, disk I/O, search thread pool và tải shard.
6. Đo ở cả phía Elasticsearch và phía client.
7. Thử dưới concurrency gần với production.

Không bật profiling trong toàn bộ benchmark vì overhead có thể làm sai lệch kết quả. Trước tiên đo request bình thường, sau đó dùng công cụ chẩn đoán để tìm nguyên nhân khi có khác biệt đáng kể.

## 11. Quyền truy cập và an toàn dữ liệu

Query DSL, SQL và ES|QL đều truy cập dữ liệu trong cluster, vì vậy quyền cần được cấp theo index và tác vụ thực tế. Không nên cho người dùng báo cáo quyền quản trị cluster chỉ vì họ cần chạy truy vấn.

Một số nguyên tắc:

- Cấp quyền đọc trên đúng index hoặc data stream.
- Tách quyền quản trị template, ingest pipeline và cluster settings khỏi quyền truy vấn.
- Giới hạn quyền truy cập field hoặc document nếu dữ liệu nhạy cảm và phiên bản hỗ trợ.
- Không đưa dữ liệu cá nhân, token hoặc thông tin bí mật vào câu truy vấn, log hay dashboard không được bảo vệ.
- Giới hạn kích thước truy vấn, thời gian chạy và số lượng kết quả ở ứng dụng.
- Kiểm tra query do người dùng tạo để tránh truy vấn quá rộng hoặc gây tải bất thường.

Cú pháp khác nhau không làm thay đổi trách nhiệm bảo vệ dữ liệu. SQL hoặc ES|QL dễ đọc hơn không có nghĩa truy vấn tự động an toàn hơn Query DSL.

## 12. Quy trình chọn cách truy vấn

Khi bắt đầu một yêu cầu mới, có thể đi theo trình tự:

1. **Xác định đầu ra:** cần danh sách document, điểm relevance, highlight, bucket aggregation hay bảng kết quả?
2. **Xác định kiểu bài toán:** tìm kiếm tương tác, báo cáo, phân tích nhiều bước hay truy vấn vector?
3. **Kiểm tra mapping:** field có kiểu phù hợp cho exact match, full text, range, sort và aggregation không?
4. **Chọn giao diện:** Query DSL cho điều khiển search sâu; SQL cho truy vấn bảng quen thuộc; ES|QL cho pipeline biến đổi và phân tích.
5. **Viết truy vấn nhỏ:** bắt đầu từ filter hoặc source, sau đó thêm scoring, grouping hay transformation.
6. **So sánh semantics:** xác nhận ba cách đang lọc cùng tập dữ liệu và tính cùng một đại lượng.
7. **Đo hiệu năng:** dùng dữ liệu đại diện và tải gần production.
8. **Đóng gói vào ứng dụng:** chuẩn hóa query builder, tham số, timeout, quyền và xử lý lỗi.
9. **Theo dõi vận hành:** lưu latency, lỗi, response size và số kết quả mà không ghi lộ payload nhạy cảm.

## 13. Những nhầm lẫn thường gặp

- **Coi SQL là SQL quan hệ đầy đủ:** Elasticsearch SQL có tập cú pháp và khả năng riêng, cần kiểm tra giới hạn.
- **Coi ES|QL chỉ là cú pháp khác của Query DSL:** ES|QL là pipeline xử lý dữ liệu với lệnh và semantics riêng.
- **So sánh query bằng số dòng hoặc độ dài JSON:** phải so sánh cùng semantics và cùng dữ liệu.
- **Dùng term trên field text để tìm cụm từ:** exact match cần field keyword hoặc subfield phù hợp; full-text thường dùng match query.
- **Dùng scoring query cho điều kiện lọc thuần túy:** filter context phù hợp hơn khi không cần relevance score.
- **Giả định GROUP BY, terms và STATS hoàn toàn tương đương:** mỗi API có semantics và giới hạn riêng.
- **Dùng LIMIT thay cho chiến lược phân trang lớn:** cần xét cursor, search_after, PIT và giới hạn theo phiên bản.
- **Cho rằng cùng một câu truy vấn chạy được trên mọi phiên bản:** cú pháp, hàm và tính năng thay đổi theo phiên bản.
- **Không kiểm tra quyền truy cập:** một truy vấn đúng cú pháp vẫn có thể bị từ chối vì thiếu privilege.
- **Chọn ngôn ngữ theo sở thích mà bỏ qua yêu cầu sản phẩm:** ranking, highlight, nested và vector search có thể yêu cầu giao diện cụ thể.

## 14. Checklist trước khi đưa truy vấn vào production

- [ ] Đã xác định đầu ra và semantics nghiệp vụ.
- [ ] Mapping hỗ trợ đúng kiểu lọc, tìm kiếm, sort và aggregation.
- [ ] Đã chọn Query DSL, SQL hoặc ES|QL theo khả năng thực tế.
- [ ] Các ví dụ và cú pháp đã được kiểm tra trên phiên bản cluster.
- [ ] Đã đối chiếu kết quả bằng cùng dữ liệu và điều kiện.
- [ ] Đã giới hạn số hit, bucket hoặc dòng trả về.
- [ ] Đã chọn chiến lược phân trang cho kết quả lớn.
- [ ] Đã kiểm tra timeout, concurrency và giới hạn tài nguyên.
- [ ] Đã đo latency và response size trong tải đại diện.
- [ ] Đã cấp quyền đọc tối thiểu cần thiết.
- [ ] Log và metric không làm lộ dữ liệu nhạy cảm.
- [ ] Có kiểm thử hồi quy khi mapping, template hoặc phiên bản Elasticsearch thay đổi.

Query DSL, Elasticsearch SQL và ES|QL là ba giao diện phục vụ những cách làm việc khác nhau trên cùng nền tảng dữ liệu. Hãy chọn Query DSL khi cần điều khiển sâu hành vi tìm kiếm, chọn SQL khi cần diễn đạt truy vấn bảng quen thuộc và chọn ES|QL khi cần một pipeline biến đổi dữ liệu rõ ràng. Điều quan trọng là giữ semantics nhất quán, kiểm tra khả năng của phiên bản và đo hiệu năng bằng cùng một bài toán thực tế.

