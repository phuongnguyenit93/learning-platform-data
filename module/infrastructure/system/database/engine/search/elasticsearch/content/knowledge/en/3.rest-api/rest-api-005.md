# Timeout phía máy khách, timeout phía máy chủ và kết quả một phần

**Chương:** REST API  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi bài học:** Thiết kế, thực thi và quan sát yêu cầu REST API Elasticsearch khi có timeout, lỗi shard hoặc kết quả tìm kiếm không đầy đủ. Bối cảnh sử dụng gồm ứng dụng Java/Spring Data Elasticsearch, hệ thống tìm kiếm toàn văn với mapping, analyzer, Query DSL, relevance scoring, aggregation và các hoạt động vận hành shard, tối ưu truy vấn, bảo mật, sao lưu.

## 1. Vì sao timeout và kết quả một phần cần được hiểu cùng nhau?

Giả sử một dịch vụ tìm kiếm tài liệu gọi Elasticsearch để lấy 20 bài viết phù hợp nhất với câu hỏi “cách cấu hình Spring Data Elasticsearch”, đồng thời đếm số bài theo chuyên mục bằng aggregation. Trong thực tế, yêu cầu có thể đi qua trình duyệt, API gateway, dịch vụ Java, HTTP client, nút điều phối của Elasticsearch rồi nhiều shard nằm trên các node khác nhau.

Có ít nhất ba kết cục khác nhau:

1. **Client hết thời gian chờ:** ứng dụng Java không nhận được phản hồi trước hạn nên báo timeout; Elasticsearch có thể đã xử lý xong, vẫn đang xử lý hoặc đã hủy tác vụ.
2. **Elasticsearch chạm ngưỡng timeout cho search:** server có thể trả về phản hồi chỉ chứa phần dữ liệu đã tính được, kèm dấu hiệu `timed_out`, hoặc trả về lỗi tùy chính sách kết quả một phần.
3. **Một hoặc nhiều shard thất bại:** server có thể trả HTTP 200 với kết quả từ các shard còn lại nếu cho phép kết quả một phần; số lượng hits, thứ hạng và aggregation có thể không phản ánh toàn bộ dữ liệu.

Điểm cốt lõi: **HTTP 200 chỉ nói rằng request đã có phản hồi thành công ở lớp HTTP; nó không tự bảo đảm kết quả tìm kiếm đầy đủ.** Muốn kết luận yêu cầu đã hoàn thành về mặt nghiệp vụ phải kiểm tra thêm `timed_out`, `_shards` và những cơ chế giới hạn kết quả đã dùng.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt timeout do kết nối, timeout chờ đọc/nhận dữ liệu ở client và timeout xử lý search ở server.
- Đọc đúng các trường `took`, `timed_out`, `_shards`, `hits.total.relation` và `terminated_early`.
- Chọn `allow_partial_search_results` dựa trên mức độ cần đầy đủ của bài toán.
- Thiết kế thời gian chờ xuyên suốt nhiều lớp và chiến lược retry không làm cluster quá tải thêm.
- Xử lý nhất quán lỗi/partial results trong Search API Java hoặc Spring Data Elasticsearch.
- Kiểm chứng bằng REST API, log, chỉ số và các tình huống lỗi có thể tái hiện.

## 2. Vòng đời một yêu cầu tìm kiếm

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant G as Gateway
    participant A as Search API (Java)
    participant C as Elasticsearch HTTP client
    participant E as Coordinating node
    participant S as Search shards
    U->>G: GET /articles/search?q=...
    G->>A: Chuyển yêu cầu có deadline
    A->>C: Gửi Query DSL
    C->>E: POST /articles/_search
    E->>S: Phân phát truy vấn
    S-->>E: Hits / aggregation hoặc lỗi / chậm
    E-->>C: Phản hồi đầy đủ, một phần hoặc lỗi
    C-->>A: HTTP response hoặc client timeout
    A-->>G: Kết quả / thông báo suy giảm / lỗi
    G-->>U: Phản hồi ứng dụng
~~~

Mỗi mũi tên có chi phí thời gian. Dù Elasticsearch trả kết quả trong thời gian mong muốn, một yêu cầu vẫn có thể timeout ở gateway hoặc client do chờ kết nối, mạng, TLS, hàng đợi hay xử lý JSON. Ngược lại, client có thể nhận HTTP 200 từ Elasticsearch nhưng một shard chưa đóng góp kết quả.

Tách hai khái niệm:

- **Thời gian quan sát tại client (end-to-end elapsed time):** tính cả thời gian thiết lập kết nối, gửi request, nhận response, giải mã và phần chi phí của tầng ứng dụng.
- **`took` của Elasticsearch:** thời gian xử lý search do Elasticsearch báo cáo. Đây không phải phép đo đầy đủ cho thời gian người dùng phải chờ và không bao gồm toàn bộ chi phí truyền mạng, gateway, ứng dụng.

Ví dụ, `took: 180` (mili giây) không phủ nhận việc HTTP client đo được 650 ms từ lúc gửi đến lúc nhận đủ phản hồi.

## 3. Timeout phía máy khách: ứng dụng quyết định ngừng chờ

Phía client có thể là curl, trình duyệt, Java API Client hoặc HTTP client mà Spring Data Elasticsearch sử dụng. Tên thuộc tính cấu hình thay đổi theo thư viện và phiên bản, nhưng thường cần phân biệt:

| Loại giới hạn | Điều gì đang bị giới hạn? | Khi vượt giới hạn |
|---|---|---|
| Connect timeout | Thời gian thiết lập kết nối mạng tới endpoint | Client báo lỗi kết nối trước khi nhận HTTP response |
| Response/read/socket timeout | Thời gian chờ dữ liệu phản hồi hoặc thời gian không có hoạt động đọc, tùy thư viện | Client báo lỗi chờ đọc; đôi khi server vẫn đang xử lý |
| Total/request deadline | Tổng thời gian cho một lần gọi hoặc toàn bộ tác vụ theo cách thư viện hỗ trợ | Client hủy hoặc dừng chờ khi hết ngân sách |
| Gateway/load-balancer timeout | Thời gian thành phần trung gian chờ upstream | Gateway có thể trả 504 hoặc đóng kết nối |
| Business deadline | Tổng thời gian dịch vụ được phép phục vụ một yêu cầu người dùng | Ứng dụng chọn trả kết quả dự phòng hoặc báo lỗi phù hợp |

**Lưu ý:** `read timeout` có thể được định nghĩa là thời gian chờ giữa các lần đọc, không nhất thiết là giới hạn tổng thời gian từ đầu tới cuối. Một số API gọi nó là `socket timeout`; một số cấu hình `request timeout` còn bao gồm thời gian chờ kết nối từ connection pool. Phải kiểm tra hợp đồng của client đang dùng, tránh đồng nhất các tên gọi.

### 3.1. Minh họa với curl

~~~bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 4 \
  -H 'Authorization: ApiKey <API_KEY>' \
  -H 'Content-Type: application/json' \
  -X POST \
  'https://es.example.internal:9200/knowledge_articles/_search?allow_partial_search_results=false' \
  --data '{"timeout":"2s","query":{"match":{"title":"elasticsearch"}}}'
~~~

Trong ví dụ này:

- `--connect-timeout 1` đặt tối đa một giây cho giai đoạn kết nối theo cơ chế của curl.
- `--max-time 4` giới hạn tổng thời gian chuyển giao của lời gọi curl là bốn giây.
- `"timeout":"2s"` là tham số **server-side search timeout** trong Query DSL, có ngữ nghĩa khác với hai tùy chọn curl.
- `allow_partial_search_results=false` yêu cầu Elasticsearch không chấp nhận trả về kết quả tìm kiếm một phần do shard thất bại hoặc bị timeout.

URL và `<API_KEY>` là giá trị minh họa; dùng endpoint HTTPS và phương thức xác thực đã được cấu hình cho môi trường của bạn. Không đưa khóa thật vào mã nguồn, lịch sử shell hoặc log chia sẻ.

**Quan trọng:** Nếu curl trả mã lỗi timeout (ví dụ curl exit code 28), đó là sự kiện **client không nhận kịp phản hồi**. Không thể suy ra rằng Elasticsearch chưa xử lý query, và cũng không có cơ sở để gán `timed_out=true` cho một phản hồi JSON mà client chưa nhận được.

### 3.2. Client timeout không tự động hủy toàn bộ công việc server

Đóng kết nối, hủy Future hay phát tín hiệu cancel từ client có thể khiến server nhận ra công việc không còn cần thiết, nhưng việc dừng tác vụ phụ thuộc loại tác vụ, thời điểm và khả năng đáp ứng hủy. Không nên thiết kế hệ thống dựa trên giả định “client timeout thì Elasticsearch chắc chắn đã dừng tiêu tốn CPU”.

Hệ quả:

- Nhiều lần retry ngay khi timeout có thể tạo thêm truy vấn trùng nhau và khuếch đại tình trạng quá tải.
- Với thao tác ghi qua REST API, timeout của client không chứng minh ghi đã thất bại. Cần kiểm tra trạng thái bằng ID ổn định, phiên bản hoặc cơ chế idempotent trước khi thử lại.
- Nên truyền một **deadline nghiệp vụ** qua các tầng thay vì để mỗi tầng tự khởi động một thời gian chờ lớn không liên hệ với nhau.

## 4. Timeout phía máy chủ trong Search API

Elasticsearch cung cấp tham số `timeout` trên Search API, thường đặt trong request body:

~~~http
GET /knowledge_articles/_search
{
  "timeout": "2s",
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
~~~

`timeout` giới hạn thời gian chờ/xử lý đối với hoạt động tìm kiếm theo cơ chế của Elasticsearch. **Không coi đây là hard deadline** có khả năng ngắt tức thì mọi công đoạn, thread, I/O và truyền tải phản hồi. Các điểm kiểm tra hủy/timeout, thực thi phân tán, hàng đợi và việc phối hợp nhiều shard có thể làm thời gian quan sát bên ngoài lớn hơn con số đã đặt.

Khi chạm giới hạn, nếu server có thể trả phản hồi thì `timed_out` có thể bằng `true`; phần dữ liệu đã xử lý có thể vẫn xuất hiện trong `hits` hoặc `aggregations` tùy tình trạng thực thi và chính sách partial results.

Không nên hiểu `timeout` của search thành một trong các khái niệm sau:

| Tham số/cơ chế | Ý nghĩa |
|---|---|
| `timeout` trên `_search` | Giới hạn liên quan đến thực thi tìm kiếm; có thể dẫn đến `timed_out` và kết quả không đầy đủ |
| `allow_partial_search_results` | Quy định có được chấp nhận phản hồi một phần khi shard lỗi/timeout hay không |
| `terminate_after` | Giới hạn số document được thu thập trên từng shard; có thể làm ngắn kết quả và đặt `terminated_early` |
| `track_total_hits` | Điều khiển cách tính tổng số document khớp; `relation: "gte"` không có nghĩa shard bị lỗi |
| `timeout` của một số API ghi/quản trị | Có thể là thời gian chờ shard hoạt động, điều kiện cluster hoặc xác nhận thao tác; không phải search timeout |
| Timeout của client/gateway | Giới hạn thời gian một thành phần bên ngoài sẵn sàng chờ response |

Các API `_bulk`, index document, tạo index hoặc `_cluster/health` có tham số timeout với ngữ nghĩa riêng, thường liên quan việc chờ điều kiện cluster/shard hay xác nhận. Không lấy “2s” trên một API rồi suy luận nó bảo đảm toàn bộ request kết thúc dưới hai giây như ở một API khác.

## 5. Kết quả một phần là gì?

Trong tìm kiếm phân tán, Elasticsearch có thể phân phát query tới nhiều shard. Nếu một số shard thành công nhưng một số shard lỗi hoặc timeout, server cần quyết định: **trả những gì đã có** hay **báo request thất bại**.

Tham số `allow_partial_search_results` điều khiển lựa chọn này cho Search API. Hành vi mặc định có thể chịu ảnh hưởng của cấu hình cluster; trong ứng dụng cần hợp đồng rõ ràng, nên truyền giá trị tường minh trên request.

### 5.1. Cho phép phản hồi một phần

~~~http
GET /knowledge_articles/_search?allow_partial_search_results=true
{
  "timeout": "1500ms",
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "multi_match": {
          "query": "elasticsearch",
          "fields": ["title^2", "body"]
        }}
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
~~~

Nếu một shard lỗi và các shard khác thành công, phản hồi minh họa rút gọn có thể trông như sau:

~~~json
{
  "took": 128,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "knowledge_articles_v1",
        "reason": {
          "type": "search_phase_execution_exception",
          "reason": "Ví dụ minh họa lỗi shard"
        }
      }
    ]
  },
  "hits": {
    "total": { "value": 42, "relation": "eq" },
    "hits": [
      {
        "_index": "knowledge_articles_v1",
        "_id": "article-17",
        "_score": 2.4,
        "_source": {
          "title": "Elasticsearch cơ bản",
          "category": "search"
        }
      }
    ]
  },
  "aggregations": {
    "by_category": {
      "buckets": [
        { "key": "search", "doc_count": 30 },
        { "key": "backend", "doc_count": 12 }
      ]
    }
  }
}
~~~

**Đây là JSON giả lập để học cách đọc phản hồi, không phải đầu ra bảo đảm của truy vấn vừa nêu.** Trong ví dụ, `timed_out=false` nhưng `_shards.failed=1`, vì vậy kết quả **không đầy đủ**. Dòng `hits.total.relation="eq"` chỉ biểu thị cách đếm trong phần xử lý có kết quả; nó không thể bù cho shard không được tính. Số đếm bucket cũng có thể thấp hơn thực tế.

Một phản hồi khác có thể chứa `"timed_out": true` ngay cả khi `_shards.failed=0`. Do đó phải kiểm tra **cả hai dấu hiệu**.

### 5.2. Không cho phép phản hồi một phần

~~~http
GET /knowledge_articles/_search?allow_partial_search_results=false
{
  "timeout": "1500ms",
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  }
}
~~~

Khi có shard failure hoặc timeout theo điều kiện mà Search API xem là không thể trả kết quả đầy đủ, Elasticsearch sẽ **trả lỗi** thay vì im lặng trả kết quả thiếu. Mã HTTP và cấu trúc `error` cụ thể phụ thuộc loại lỗi và phiên bản, nên client phải phân tích mã trạng thái cùng payload thực tế thay vì dựa vào một mã lỗi duy nhất.

Đây là lựa chọn phù hợp khi bài toán đòi tính toàn vẹn của tập kết quả, chẳng hạn:

- Báo cáo tổng hợp hoặc số liệu dùng để ra quyết định.
- Kết quả được xuất thành dữ liệu chính thức hoặc đối soát.
- Quy trình tìm kiếm mà bỏ sót document có thể gây sai hành vi nghiệp vụ nghiêm trọng.

Với giao diện tìm kiếm mang tính gợi ý, kết quả một phần **có thể** là lựa chọn chấp nhận được, nhưng phải hiển thị thông tin suy giảm phù hợp và không diễn giải facet/tổng số như số liệu đầy đủ. Không nên bật partial chỉ vì muốn giảm số lần trả lỗi.

### 5.3. Hệ quả của dữ liệu một phần

| Thành phần kết quả | Điều có thể xảy ra khi thiếu shard |
|---|---|
| `hits.hits` | Thiếu document phù hợp; trang đầu không còn đại diện đầy đủ |
| `hits.total` | Tổng số document khớp có thể thiếu dù `relation="eq"` |
| `_score` và thứ hạng | Có thể sai lệch vì tập ứng viên không đầy đủ; không so sánh cơ học giữa các lần truy vấn |
| `aggregations` | Bucket và metric có thể tính trên tập thiếu; không phù hợp cho báo cáo cần chính xác |
| Phân trang | Trang tiếp theo có thể không nhất quán nếu trạng thái shard hoặc dữ liệu thay đổi |
| Highlight | Chỉ có thể tạo highlight cho tài liệu thực sự được trả về |
| Quyết định nghiệp vụ | Có nguy cơ phân loại nhầm “không tìm thấy” dù tài liệu thật tồn tại |

Phân biệt **kết quả ít** với **kết quả không đầy đủ**: một truy vấn không có hit trên cluster khỏe mạnh có thể hoàn toàn đúng. Ngược lại, query trả nhiều hit vẫn có thể thiếu dữ liệu từ shard bị lỗi.

## 6. Giải mã các trường trong Search API response

| Trường | Ý nghĩa vận hành | Cách xử lý |
|---|---|---|
| `took` | Thời gian xử lý do Elasticsearch ghi nhận (ms) | Dùng để đối chiếu thời gian đo tại client, không thay thế metric end-to-end |
| `timed_out` | Có dấu hiệu search bị timeout trong thực thi | Nếu `true`, đánh dấu kết quả suy giảm/không đầy đủ |
| `_shards.total` | Tổng shard tham gia theo phản hồi | So cùng các trường successful/skipped/failed |
| `_shards.successful` | Shard được thực thi thành công | Không đủ để kết luận toàn bộ đã hoàn chỉnh nếu còn lỗi/timeout |
| `_shards.skipped` | Shard được bỏ qua hợp lệ bởi cơ chế tối ưu tìm kiếm | Không tự xem là lỗi hay mất dữ liệu |
| `_shards.failed` | Số shard thất bại | Nếu lớn hơn 0, coi kết quả không đầy đủ |
| `_shards.failures` | Chi tiết lỗi shard khi được trả về | Lưu thông tin để phân tích, tránh đưa nội bộ nhạy cảm ra frontend |
| `hits.total.value` | Tổng số hit theo chế độ đếm đã chọn | Không đồng nghĩa với tổng số thực toàn cluster khi search bị suy giảm |
| `hits.total.relation` | `eq`: giá trị đếm bằng số đã tính; `gte`: cận dưới | `gte` thường do giới hạn đếm, không chứng minh shard lỗi |
| `terminated_early` | Search kết thúc sớm khi dùng cơ chế như `terminate_after` | Tùy nghiệp vụ, coi số lượng/tập kết quả có thể bị cắt ngắn |

Đặc biệt lưu ý ba nhầm lẫn thường gặp:

1. **`timed_out=false` không đồng nghĩa với “không lỗi shard”.** Có thể có `_shards.failed > 0`.
2. **`_shards.skipped > 0` không đồng nghĩa với kết quả một phần.** Elasticsearch có thể bỏ qua shard không cần thiết một cách hợp lệ.
3. **`hits.total.relation="gte"` không đồng nghĩa với search timeout.** Nó có thể xuất hiện vì `track_total_hits` chỉ tính chính xác đến ngưỡng đã định.

Giới hạn `size: 10` chỉ định số hit trả về; nó không có nghĩa toàn bộ tập tìm kiếm “một phần” theo nghĩa shard error. Không gộp mọi hình thức giới hạn kết quả vào cùng một loại lỗi.

## 7. Thiết kế ngân sách thời gian xuyên suốt các tầng

Một hệ thống có nhiều thời gian chờ cần tránh tình trạng mỗi tầng cho phép thêm vài giây, khiến người dùng phải đợi lâu hoặc có nhiều công việc tồn đọng.

Ví dụ ngân sách minh họa cho một Search API:

| Chặng | Ngân sách thiết kế tham khảo |
|---|---:|
| Tổng hạn xử lý tại dịch vụ Java | 1.500 ms |
| Thời gian dành cho Elasticsearch search | Khoảng 900 ms |
| Khoảng đệm cho kết nối mạng, serialization và xử lý lỗi | Khoảng 600 ms |

Đây **không phải thông số mặc định hoặc khuyến nghị áp dụng chung**. Cần đo đạc trên cluster, mạng và tải thật để đặt các mốc. Timeout ở Elasticsearch cũng mang tính thực thi tốt nhất nên không bảo đảm phản hồi luôn quay về trước giới hạn client.

Quy tắc thiết kế:

1. Lấy deadline theo yêu cầu nghiệp vụ (SLO, giới hạn từ gateway, kỳ vọng người dùng).
2. Trừ phần đã tiêu tốn ở các tầng trước; tính thời gian còn lại trước mỗi lần gọi Elasticsearch.
3. Đặt search timeout ở server để giới hạn công việc xử lý hữu ích, đồng thời client có total deadline và connect/read timeout thích hợp.
4. Đặt giới hạn concurrency và hàng đợi tại dịch vụ gọi Elasticsearch; không cho phép vô số request chậm tích lũy.
5. Chỉ retry khi còn đủ thời gian, lỗi có khả năng phục hồi và hệ thống chấp nhận thêm tải.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu và deadline"] --> B{"Còn thời gian?"}
    B -- Không --> C["Trả lỗi/degraded response có chủ đích"]
    B -- Có --> D["Gửi search với timeout và chính sách partial tường minh"]
    D --> E{"Nhận được HTTP response?"}
    E -- Không --> F["Client timeout / network error"]
    E -- Có --> G{"HTTP thành công?"}
    G -- Không --> H["Phân loại lỗi, đo đạc và quyết định retry"]
    G -- Có --> I{"timed_out hoặc failed shards hoặc terminated_early?"}
    I -- Có --> J["Đánh dấu incomplete; áp dụng chính sách nghiệp vụ"]
    I -- Không --> K["Trả kết quả hoàn chỉnh theo contract"]
    F --> H
    H --> L{"Retry an toàn và đủ budget?"}
    L -- Có --> D
    L -- Không --> C
~~~

Ví dụ: một request đã tiêu 1.300 ms trong khi deadline tổng chỉ 1.500 ms thì việc retry nguyên một truy vấn có thể vô ích. Hãy dừng, ghi nhận nguyên nhân và trả trạng thái phù hợp thay vì tạo thêm tải.

## 8. Hợp đồng trả kết quả trong ứng dụng Java/Spring

Nên quyết định ở **server ứng dụng** rằng phản hồi Elasticsearch có đủ để cung cấp cho người dùng hay không. Đừng để frontend tự đoán từ việc có hay không có mảng `hits`.

### 8.1. Phân loại kết quả

Một Search API có thể dùng bốn trạng thái nghiệp vụ:

| Trạng thái nội bộ | Điều kiện điển hình | Hành vi |
|---|---|---|
| `COMPLETE` | Có HTTP thành công; `timed_out=false`; `_shards.failed=0`; không có cắt ngắn ngoài hợp đồng | Trả danh sách và facet bình thường |
| `INCOMPLETE` | Search đã có JSON nhưng timeout, shard fail hoặc `terminated_early` ảnh hưởng ngữ nghĩa | Có thể trả hit kèm `partial=true` hoặc báo lỗi, theo nghiệp vụ |
| `FAILED` | Elasticsearch trả lỗi HTTP, ví dụ không thể thực hiện query | Trả mã lỗi ứng dụng, log nguyên nhân, không tạo kết quả giả |
| `CLIENT_TIMEOUT` | Ứng dụng không nhận phản hồi trong hạn | Trả lỗi timeout; không giả định search server đã dừng |

Không cần công khai `_shards.failures` hoặc thông tin hạ tầng cho người dùng cuối. Có thể đưa ra hợp đồng API minh họa:

~~~json
{
  "items": [
    {
      "id": "article-17",
      "title": "Elasticsearch cơ bản"
    }
  ],
  "partial": true,
  "warning": "Kết quả có thể chưa đầy đủ, vui lòng thử lại.",
  "total": null,
  "facets": null,
  "requestId": "search-7fb92"
}
~~~

Đây là **định dạng của ứng dụng mẫu**, không phải response gốc của Elasticsearch. Việc để `total` và `facets` là `null` khi dữ liệu thiếu giúp tránh hiển thị số liệu như thể chúng chính xác. Với nghiệp vụ yêu cầu kết quả đầy đủ, ứng dụng nên trả lỗi thay vì cung cấp mảng `items` có thể thiếu.

### 8.2. Logic phân loại minh họa

~~~javascript
// Pseudocode ở tầng ứng dụng; không phải thư viện Elasticsearch chính thức.
function classifySearchResult(httpStatus, body, clientError) {
  if (clientError === "DEADLINE_EXCEEDED") return "CLIENT_TIMEOUT";
  if (clientError || httpStatus == null || httpStatus >= 400) return "FAILED";
  if (!body || typeof body.timed_out !== "boolean" ||
      !body._shards || typeof body._shards.failed !== "number") {
    return "FAILED"; // Không nhận diện được response: tránh báo complete nhầm.
  }
  if (body.timed_out || body._shards.failed > 0 ||
      body.terminated_early === true) {
    return "INCOMPLETE";
  }
  return "COMPLETE";
}
~~~

Trong code sản xuất, cần xử lý JSON không hợp lệ, mã HTTP 2xx khác mong đợi, kiểm soát bộ nhớ, request cancellation, các lý do partial theo tính năng đang bật và cấu trúc lỗi của client. Đặc biệt, **không phân loại “không có hit” thành COMPLETE nếu thiếu dữ liệu xác nhận tình trạng shard**.

### 8.3. Java API Client và Spring Data Elasticsearch

Trong Java, ưu tiên thực hiện các trách nhiệm sau ở một lớp adapter/search service nhất quán:

- Cấu hình connect/read/request timeout theo **phiên bản HTTP transport** và client đang dùng; không nhầm các cấu hình này với tham số Search API `timeout`.
- Gửi `timeout` và `allow_partial_search_results` trên mỗi search theo loại nghiệp vụ; phần mapping từ DSL sang API builder phụ thuộc phiên bản Elasticsearch Java API Client.
- Kiểm tra phản hồi có timeout hoặc shard failure trước khi chuyển thành DTO cho ứng dụng; truy cập các field qua response object mà thư viện cung cấp.
- Phân loại lỗi transport, lỗi HTTP và lỗi dữ liệu để quyết định retry.
- Truyền request ID/correlation ID trong log và metric, hạn chế ghi nguyên nội dung truy vấn chứa dữ liệu nhạy cảm.

Với **Spring Data Elasticsearch**, `ElasticsearchRepository` và `ElasticsearchOperations` giúp lập chỉ mục/truy vấn nhưng không làm biến mất các vấn đề thời gian chờ hay kết quả thiếu. Cần kiểm tra mức hỗ trợ các tùy chọn search và cách truy cập shard metadata trong đúng phiên bản thư viện. Khi abstraction không cung cấp đủ metadata để xác nhận tính đầy đủ, có thể cần dùng client cấp thấp hơn hoặc một lớp tích hợp có kiểm soát cho endpoint quan trọng.

## 9. Retry khi timeout: lúc nào nên và lúc nào không?

Retry có thể giúp khi lỗi tạm thời, nhưng cũng có thể kéo dài thời gian chờ và tăng tải lên các node đang bận. Một chiến lược retry hợp lý cần trả lời bốn câu hỏi:

| Câu hỏi | Điều cần kiểm tra |
|---|---|
| Lỗi có thể tự phục hồi không? | Mất kết nối ngắn hạn, quá tải tạm thời, node vừa rời cluster; phân biệt với sai DSL, thiếu quyền hoặc mapping không hợp lệ |
| Có còn deadline không? | Thời gian còn lại có đủ cho lần thử mới cộng chi phí kết nối/nhận phản hồi? |
| Thao tác có an toàn khi lặp không? | Search là đọc; với ghi phải dùng ID/idempotency và xử lý trường hợp “client timeout nhưng server đã ghi” |
| Lần thử mới có tăng tải nguy hiểm không? | Áp dụng giới hạn số lần, backoff, jitter, circuit breaker hoặc load shedding |

Không retry mù quáng khi:

- Query DSL sai cấu trúc hoặc thiếu quyền truy cập; thử lại cùng request không sửa được nguyên nhân.
- Cluster đang bị quá tải và hệ thống liên tục nhân bản các query nặng.
- Deadline nghiệp vụ đã hết.
- Kết quả một phần bị chấp nhận theo chính sách sản phẩm, nhưng retry lại tạo độ trễ lớn hơn lợi ích thực tế.

Khi nhận HTTP 429 hoặc mã lỗi quá tải có thể phục hồi, hãy cân nhắc chờ có giới hạn và tuân theo tín hiệu của hệ thống; không coi tất cả mã HTTP 5xx là tín hiệu retry vô điều kiện. Nếu nhiều tầng cùng retry (gateway, client, service), tổng số yêu cầu thực tế có thể tăng mạnh.

## 10. Lab thực hành: quan sát đủ, thiếu và timeout

**Môi trường:** Elasticsearch có REST API, quyền đọc/ghi một index thử nghiệm và Kibana Dev Tools hoặc curl. Lệnh `GET /...` bên dưới dùng cú pháp Dev Tools; ví dụ JSON hoàn chỉnh chỉ có ý nghĩa khi chạy trên cluster và index tương ứng. Không gây tải nặng hoặc ngắt node của production để mô phỏng lỗi.

### Bước 1 — Tạo index và dữ liệu thử

~~~http
PUT /timeout_lab_articles
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}

PUT /timeout_lab_articles/_doc/a-1
{
  "title": "Làm quen Elasticsearch REST API",
  "body": "Tìm kiếm toàn văn và truy vấn theo từ khóa",
  "category": "search",
  "status": "published",
  "created_at": "2026-11-01T00:00:00Z"
}

PUT /timeout_lab_articles/_doc/a-2
{
  "title": "Đo độ trễ truy vấn",
  "body": "Theo dõi tốc độ tìm kiếm và lỗi shard trong Elasticsearch",
  "category": "operations",
  "status": "published",
  "created_at": "2026-11-02T00:00:00Z"
}

POST /timeout_lab_articles/_refresh
~~~

Các thiết lập một shard, không replica chỉ nhằm phục vụ lab đơn giản trên một node. Trong cluster sản xuất, số primary và replica cần thiết kế theo tải và tính sẵn sàng. Refresh thủ công ở đây để phép thử có thể nhìn thấy document mới ngay lập tức, không phải thực hành mặc định sau mỗi lần ghi.

### Bước 2 — Quan sát phản hồi đầy đủ

~~~http
GET /timeout_lab_articles/_search?allow_partial_search_results=false
{
  "timeout": "5s",
  "track_total_hits": true,
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "body": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
~~~

Ghi lại `took`, `timed_out`, `_shards.total`, `_shards.successful`, `_shards.failed` và `hits.total`. Trên cluster khỏe mạnh với dữ liệu nhỏ, kỳ vọng `timed_out=false` và `_shards.failed=0`; tuy nhiên kết quả chính xác và thời gian thực tế tùy môi trường.

### Bước 3 — Kiểm tra giới hạn số lượng không phải partial failure

~~~http
GET /timeout_lab_articles/_search?allow_partial_search_results=false
{
  "size": 1,
  "track_total_hits": 1,
  "query": {
    "match_all": {}
  }
}
~~~

Truy vấn trên có thể chỉ trả một hit do `size: 1`, dù nhiều document khớp. Nếu tổng số vượt ngưỡng theo cấu hình `track_total_hits`, hãy quan sát `hits.total.relation`. Đây là ví dụ về **giới hạn thông tin trả về/đếm**, khác với trường hợp shard bị lỗi.

### Bước 4 — Đối chiếu timeout phía client và server

Dùng curl ở mục 3.1 với index `timeout_lab_articles`, thay đổi `--max-time` của curl và `"timeout"` trong body để so sánh. Với dữ liệu rất nhỏ, query thường hoàn tất trước cả hai giới hạn, vì vậy **không cam kết** rằng chỉ cần đặt `timeout: "1ms"` sẽ làm xuất hiện `timed_out=true`.

Để kiểm thử timeout có thể lặp lại, nên dùng môi trường staging và cơ chế fault injection có kiểm soát ở tầng mạng/client hoặc workload thử nghiệm đủ đại diện. Không đặt script truy vấn cố tình tiêu tốn CPU hay phá cluster để tạo timeout trên môi trường đang phục vụ người dùng.

Ghi lại:

1. Có nhận được JSON từ Elasticsearch hay không?
2. Nếu có, HTTP status và `timed_out` là gì?
3. `_shards.failed` và `_shards.failures` là gì?
4. Tổng thời gian quan sát ở client so với `took` chênh lệch bao nhiêu?
5. Ứng dụng cần trả `COMPLETE`, `INCOMPLETE`, `FAILED` hay `CLIENT_TIMEOUT`?

### Bước 5 — Kiểm thử các tình huống giả lập trong tầng ứng dụng

Vì một index lab chỉ có một shard có thể không dễ tạo kết quả một phần từ nhiều shard, viết các bài kiểm thử cho hàm phân loại với các bộ phản hồi giả lập sau:

| HTTP/transport | `timed_out` | `_shards.failed` | `terminated_early` | Kỳ vọng |
|---|---|---:|---|---|
| HTTP 200, JSON hợp lệ | `false` | 0 | không có | `COMPLETE` |
| HTTP 200, JSON hợp lệ | `true` | 0 | không có | `INCOMPLETE` |
| HTTP 200, JSON hợp lệ | `false` | 1 | không có | `INCOMPLETE` |
| HTTP 200, JSON hợp lệ | `false` | 0 | `true` | `INCOMPLETE` nếu nghiệp vụ cần tập đầy đủ |
| HTTP 5xx, JSON lỗi | không áp dụng | không áp dụng | không áp dụng | `FAILED` |
| Client báo deadline exceeded | không nhận được | không nhận được | không nhận được | `CLIENT_TIMEOUT` |
| HTTP 200, JSON thiếu metadata cần thiết | không xác định | không xác định | không xác định | `FAILED`/không báo hoàn chỉnh |

Mỗi trường hợp cần kiểm tra đồng thời phần hiển thị UI, metric và log. Đối với giao diện cho phép partial, thông báo phải chỉ rõ rằng danh sách/facet có thể chưa đầy đủ. Đối với báo cáo số liệu, partial phải bị từ chối hoặc được đánh dấu không hợp lệ.

### Bước 6 — Dọn tài nguyên lab

~~~http
DELETE /timeout_lab_articles
~~~

Chỉ xóa index lab mà bạn tạo trong môi trường thử nghiệm. Kiểm tra tên index trước khi thực hiện nếu môi trường được nhiều người dùng chung.

## 11. Quan sát và khắc phục sự cố trong thực tế

Khi nhận báo cáo “tìm kiếm lúc có lúc không” hoặc “kết quả trả ít bất thường”, nên phân tích theo chuỗi: **client → gateway → application → coordinating node → shard**.

| Triệu chứng | Bằng chứng cần thu thập | Hướng kiểm tra |
|---|---|---|
| Client timeout nhưng log Elasticsearch có query thành công | Deadline ứng dụng, `took`, thời gian network, gateway | Độ trễ kết nối, hàng đợi, response lớn, giới hạn gateway |
| HTTP 200 nhưng thiếu tài liệu | `timed_out`, `_shards.failed`, `_shards.failures` | Lỗi shard, timeout search, khả năng phân bổ shard |
| Aggregation thiếu bucket | Shard metadata, filter/query, thuật toán aggregation | Tập input đã bị lọc hay một phần; giới hạn `terms.size` |
| Search thường xuyên chạm timeout | Query DSL, profile, slow logs, p95/p99, CPU/heap/disk | Analyzer/mapping, truy vấn tốn kém, shard sizing, tải index/search |
| Chỉ lỗi khi traffic tăng | Thread pool rejections, 429, độ dài queue, heap, GC | Concurrency, retry amplification, backpressure |
| Hệ thống có nhiều lỗi 504 | Gateway logs, thời gian upstream, client traces | Gateway timeout so với server timeout và total deadline |
| Sau cập nhật dữ liệu vẫn không tìm thấy | Trạng thái index, refresh, đồng bộ, lỗi bulk | Near real-time, indexing lag, refresh policy; không vội quy về timeout |

Nên phát ra các chỉ số ứng dụng tự định nghĩa:

- `search_request_duration_ms`: latency tại ứng dụng, tách p50/p95/p99.
- `search_client_timeout_total`: số lần client hết deadline.
- `search_server_timed_out_total`: số phản hồi nhận được có `timed_out=true`.
- `search_partial_result_total`: số phản hồi bị đánh dấu `INCOMPLETE`.
- `search_shard_failure_total`: tổng số shard failure quan sát được.
- `search_retry_total`: số lần thử lại, phân nhóm theo lý do.

Đây là **tên metric gợi ý cho ứng dụng**, không phải các metric tích hợp mặc định của Elasticsearch. Theo dõi thêm cluster health, shard allocation, disk watermarks, JVM heap/GC, search/indexing thread pools, slow logs và trạng thái snapshot để phân biệt nguyên nhân hạ tầng với lỗi query.

Để tương quan một yêu cầu giữa các tầng, có thể dùng request ID nhất quán và khả năng theo dõi request của Elasticsearch như header `X-Opaque-Id` khi môi trường hỗ trợ. Không đưa token xác thực, thông tin nhạy cảm hoặc toàn bộ nội dung tìm kiếm của người dùng vào nhãn metric có cardinality cao.

### Các bước xử lý khi sự cố xảy ra

1. **Xác minh kiểu thất bại:** client không nhận JSON, HTTP lỗi hay HTTP 200 nhưng `timed_out`/`_shards.failed` bất thường.
2. **Định vị phạm vi:** chỉ một index/query hay nhiều index; xảy ra trên một node hay toàn cluster; có liên quan traffic tăng hoặc thay đổi deployment không.
3. **Kiểm tra dữ liệu và truy vấn:** đúng alias/index, mapping, analyzer, filter quyền truy cập, `size`, `track_total_hits`, `terminate_after` hay không.
4. **Kiểm tra tài nguyên:** shard chưa được phân bổ, heap, disk, CPU, hàng đợi tìm kiếm, giới hạn pool kết nối hoặc response quá lớn.
5. **Khắc phục và đánh giá lại:** giảm truy vấn tốn kém, điều chỉnh concurrency/retry, tối ưu mapping và shard phù hợp; đo lại p95/p99 và tỷ lệ partial sau thay đổi.

Không “chữa” một query sai bằng cách tăng timeout vô hạn. Thêm thời gian có thể giảm lỗi bề mặt nhưng vẫn khiến tài nguyên bị chiếm lâu hơn và làm giảm khả năng đáp ứng của các request khác.

## 12. Tình huống ra quyết định

### Tình huống A — Giao diện gợi ý bài viết

Kết quả search giúp người dùng khám phá tài liệu. Trong một số thiết kế, cung cấp các hit khả dụng kèm cảnh báo có thể tốt hơn trả màn hình trống. Ứng dụng có thể dùng `allow_partial_search_results=true`, nhưng cần:

- Gắn `partial=true` khi phản hồi không đầy đủ và tránh hiển thị tổng số/facet như dữ liệu chính xác.
- Giữ các filter phân quyền bắt buộc ở tầng server và kiểm tra quyền đối với tài liệu trả về.
- Không cache kết quả suy giảm như thể đó là kết quả chuẩn.
- Cho phép người dùng thử lại khi cần; đo tỷ lệ partial để phát hiện vấn đề cluster.

### Tình huống B — Báo cáo số lượng tài liệu theo danh mục

Báo cáo dùng để xác định số lượng bài đã xuất bản hoặc làm đầu vào nghiệp vụ. Thiếu một shard có thể làm sai số liệu. Nên dùng `allow_partial_search_results=false`, kiểm tra lỗi HTTP/timeout và chỉ công bố số liệu khi truy vấn đạt yêu cầu toàn vẹn. Trường hợp cần độ nhất quán chặt hơn giữa thời điểm các document được cập nhật, còn phải cân nhắc thiết kế snapshot dữ liệu, thời điểm chốt số liệu và đặc tính near real-time của Elasticsearch.

### Tình huống C — Tìm kiếm trên nhiều shard với relevance scoring

Thiếu một shard có thể làm biến mất bài phù hợp nhất khỏi top 10. Dù server trả 10 hit và không có `timed_out`, `_shards.failed > 0` vẫn cần được xử lý. Chất lượng relevance, vector search và hybrid ranking chỉ có thể được đánh giá đúng khi hiểu tập ứng viên nào đã được truy vấn thành công; số lượng hit không thể thay thế metadata về tính đầy đủ.

### Tình huống D — Ghi bulk bị client timeout

Không coi bulk là thất bại toàn bộ chỉ vì client không nhận response. Một số document có thể đã ghi, một số có thể lỗi. Cần dùng ID ổn định, đọc lại trạng thái cần thiết, đối soát dữ liệu nguồn và retry có kiểm soát từng phần. Nếu **có** bulk response, kiểm tra `errors` và `items`; nếu **không có** response vì client timeout, xử lý trạng thái chưa xác định thay vì giả định mọi item chưa ghi.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng sửa |
|---|---|---|
| “HTTP 200 nghĩa là tìm đủ dữ liệu” | Search có thể trả kết quả một phần | Kiểm tra `timed_out`, `_shards.failed` và các giới hạn chủ động |
| “Client timeout nghĩa là server đã ngừng” | Hủy công việc server không phải lúc nào cũng tức thì | Dùng deadline, cancellation khi hỗ trợ, đo tải và hạn chế retry |
| “`timed_out=false` nghĩa là mọi shard đều thành công” | Shard failure vẫn có thể xảy ra | Đọc `_shards` trong mọi phản hồi |
| “`hits.total.relation=gte` nghĩa là cluster lỗi” | Có thể là cận dưới do chế độ đếm | Phân biệt `track_total_hits` với shard metadata |
| “Tăng timeout sẽ tăng relevance” | Timeout không sửa mapping, analyzer hay scoring | Chẩn đoán truy vấn và chất lượng dữ liệu |
| “Giao diện có 10 hit nên aggregation đúng” | Hits và facet có thể cùng bị thiếu shard | Áp dụng chính sách partial theo nghiệp vụ |
| “Retry mọi lỗi sau timeout” | Có thể nhân tải trên cluster đã quá tải | Retry giới hạn, backoff, deadline và idempotency |
| “Timeout nào cũng giống nhau” | Các API có ngữ nghĩa giới hạn thời gian khác nhau | Đọc hợp đồng của từng endpoint và HTTP client |

## 14. Câu hỏi tự kiểm tra

1. Vì sao `took: 200` không bảo đảm client nhận kết quả trong 200 ms?
2. Elasticsearch trả HTTP 200, `timed_out=false`, `_shards.failed=1`. Kết quả có được xem là đầy đủ không? Vì sao?
3. Khi `allow_partial_search_results=false`, ứng dụng nên xử lý thế nào nếu một shard thất bại?
4. Khác biệt giữa `track_total_hits: 1`, `size: 1` và `terminate_after: 1` là gì?
5. Vì sao `hits.total.relation="eq"` chưa đủ để tin số lượng hit là chính xác khi một shard đã thất bại?
6. Khi một Bulk API call bị client timeout, có thể kết luận toàn bộ document chưa được ghi không?
7. Một báo cáo aggregation cần chính xác và một UI gợi ý tài liệu nên lựa chọn chính sách partial thế nào?
8. Tại sao một hệ thống retry ở cả gateway và Java client có thể làm Elasticsearch chậm hơn?
9. Khi tìm kiếm trả rỗng, những nguyên nhân nào ngoài timeout và shard failure cần kiểm tra?
10. Bạn sẽ ghi lại các trường và metric nào để phân biệt lỗi network, timeout server và shard failure?

### Tiêu chí hoàn thành

Người học đạt yêu cầu khi có thể tự viết một Search API với timeout phía client và server được cấu hình có chủ đích, lựa chọn `allow_partial_search_results` đúng nghiệp vụ, phân loại chính xác phản hồi bình thường/không đầy đủ/lỗi và chứng minh bằng log, metric cùng kiểm thử các tình huống giả lập. Trong triển khai thật, mọi cấu hình timeout, client và API cần được đối chiếu với phiên bản Elasticsearch và thư viện Java/Spring Data Elasticsearch đang sử dụng.
