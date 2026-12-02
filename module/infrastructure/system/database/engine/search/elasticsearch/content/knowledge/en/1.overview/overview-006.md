# Tìm kiếm gần thời gian thực và giới hạn nhất quán cần hiểu

## 1. Vì sao ghi thành công nhưng tìm kiếm chưa thấy?

Giả sử một ứng dụng Spring Boot lưu đơn hàng vào cơ sở dữ liệu nghiệp vụ, đồng thời đưa bản sao tìm kiếm của đơn hàng sang Elasticsearch. API lập chỉ mục trả về kết quả thành công, nhưng người dùng lập tức tìm theo mã đơn hàng và nhận danh sách rỗng. Vài giây sau, cùng truy vấn lại trả đúng đơn hàng đó.

Hiện tượng này thường là hành vi **near real-time (NRT, gần thời gian thực)** của Elasticsearch, không nhất thiết là lỗi mất dữ liệu. Elasticsearch tối ưu cho lập chỉ mục document, tìm kiếm toàn văn, tính điểm liên quan, aggregation và truy vấn vector trên lượng dữ liệu lớn. Để đạt thông lượng và tốc độ tìm kiếm tốt, nó tách thời điểm **ghi được chấp nhận** khỏi thời điểm **thay đổi được công bố cho các truy vấn tìm kiếm**.

Trong phạm vi học về Elasticsearch, cần phân biệt ít nhất bốn câu hỏi:

1. Yêu cầu ghi đã được Elasticsearch xử lý và trả lời thành công chưa?
2. Thay đổi đó đã có thể được đọc bằng API lấy document theo ID chưa?
3. Thay đổi đó đã xuất hiện trong `_search`, aggregation hoặc kết quả tìm kiếm vector chưa?
4. Thay đổi đã đạt mức bền vững dữ liệu nào, và các thao tác đồng thời có được bảo vệ khỏi ghi đè ngoài ý muốn không?

Bốn câu hỏi liên quan nhưng **không đồng nghĩa**. NRT chủ yếu giải thích câu hỏi thứ ba.

### Mục tiêu sau bài học

Sau khi học, bạn có thể giải thích chu trình `index → refresh → search`; phân biệt `refresh`, `flush` và cơ chế translog; chọn `refresh=false`, `refresh=wait_for` hoặc `refresh=true` đúng tình huống; đánh giá các giới hạn nhất quán giữa shard, replica và nhiều document; đồng thời thiết kế luồng Java/Spring phù hợp khi ứng dụng vừa ghi vừa tìm dữ liệu.

## 2. Elasticsearch biến thao tác ghi thành kết quả tìm kiếm như thế nào?

Một index Elasticsearch thường gồm nhiều **primary shard**; mỗi shard là một Lucene index và có thể có **replica shard**. Khi ghi document, Elasticsearch điều phối yêu cầu đến primary shard thích hợp và thực hiện cơ chế sao chép theo cấu hình. Dữ liệu ghi được xử lý trong bộ đệm lập chỉ mục và translog; sau đó, thao tác **refresh** tạo/mở các segment Lucene cần thiết để một searcher mới nhìn thấy thay đổi.

```text
Ứng dụng gửi INDEX / UPDATE / DELETE
                |
                v
       Primary shard xử lý ghi
                |
         +------+------+
         |             |
   Indexing buffer   Translog
         |             |
         +------+------+
                |              Sao chép tới replica theo cơ chế ghi
                +------------------------------+
                |                              |
       Phản hồi thao tác ghi              Replica shard
                |
        [Có thể GET theo ID]
                |
          REFRESH trên shard
                |
    Segment/searcher thấy phiên bản mới
                |
    _search / aggregation / kNN search
```

Sơ đồ là mô hình khái niệm: translog và replication tham gia đường ghi, còn refresh quản lý khả năng nhìn thấy của searcher. Không nên diễn giải các ô trong sơ đồ thành một chuỗi đồng bộ cứng cho mọi chi tiết triển khai.

### Các mốc thời gian cần nhớ

| Mốc | Diễn biến | Điều có thể quan sát |
|---|---|---|
| T0 | Client gửi `index`, `update` hoặc `delete` | Yêu cầu đang được xử lý. |
| T1 | Ghi được xác nhận theo kết quả API | Đã có phản hồi ghi; chưa suy ra rằng `_search` thấy phiên bản mới. |
| T2 | Client gọi `GET /index/_doc/id` | API GET theo ID mặc định hỗ trợ đọc real-time, có thể trả phiên bản ghi mới ngay cả trước refresh. |
| T3 | Shard hoàn tất refresh phù hợp | Searcher mới có thể tìm thấy phiên bản mới, thay thế hoặc không còn thấy document đã xóa. |

Khoảng T1 → T3 là **độ trễ hiển thị cho tìm kiếm (search visibility lag)**. Elasticsearch được gọi là *near real-time* vì khoảng trễ này thường ngắn, nhưng **không phải cam kết cứng rằng mọi document sẽ được tìm thấy trong đúng một giây**.

### Vì sao GET có thể thấy nhưng search chưa thấy?

`GET /<index>/_doc/<id>` là thao tác đọc theo ID và mặc định có chế độ real-time. Nó có thể đọc thay đổi mới từ trạng thái ghi chưa refresh. Trái lại, `_search` chạy trên tập dữ liệu đã được các searcher nhìn thấy. Các truy vấn `match`, `term`, `range`, aggregation, lọc, sắp xếp và tìm kiếm vector cũng chịu quy tắc visibility này.

Ví dụ, sau khi đổi `status` từ `PENDING` thành `PAID`:

- `GET` theo ID có thể thấy `PAID` ngay sau khi ghi được xác nhận.
- Một truy vấn `term` tìm `status=PAID` có thể chưa trả document.
- Một truy vấn tìm `status=PENDING` thậm chí có thể còn thấy phiên bản cũ cho đến refresh.

Đó là khác biệt giữa **đọc trực tiếp một document** và **tìm kiếm trên snapshot của searcher**.

## 3. Refresh, flush và độ bền dữ liệu là ba khái niệm khác nhau

### Refresh: công bố thay đổi cho searcher

Refresh làm các thay đổi lập chỉ mục gần đây trở nên khả kiến với tìm kiếm, chủ yếu bằng cách mở lại searcher để thấy segment mới. Thao tác này có chi phí CPU, I/O và quản lý segment. Refresh **không phải** một giao dịch commit của toàn bộ hệ thống và **không thay thế** cơ chế đảm bảo độ bền ghi.

Elasticsearch thường refresh theo chu kỳ cấu hình bởi `index.refresh_interval`. Trên các triển khai Elasticsearch thông dụng, giá trị thường gặp là `1s` đối với index có hoạt động tìm kiếm gần đây; việc refresh theo chu kỳ có thể phụ thuộc lịch sử search, loại triển khai và phiên bản. Một số môi trường được quản lý có mặc định khác. Vì vậy, hãy kiểm tra cấu hình thực tế của index và đo độ trễ, thay vì coi `1s` là SLA.

### Translog: hỗ trợ phục hồi thao tác ghi

**Transaction log (translog)** ghi nhận các thao tác gần đây để phục hồi sau sự cố trước khi chúng được kết hợp vào commit Lucene bền vững. Tùy thiết lập độ bền (`index.translog.durability`) và kết quả replication, thời điểm ghi được xác nhận có ý nghĩa riêng về khả năng chịu lỗi. Cấu hình mặc định `request` yêu cầu đồng bộ translog theo mỗi yêu cầu ghi; chế độ `async` đổi một phần độ bền lấy hiệu năng.

**Refresh không đồng nghĩa fsync translog**. Việc một document đã tìm thấy được không chứng minh một giao dịch nghiệp vụ đa hệ thống đã được commit an toàn.

### Flush: commit Lucene và quản lý translog

`_flush` tạo commit Lucene và cho phép quản lý/cắt giảm các thế hệ translog đã không còn cần để phục hồi. Đây là hoạt động liên quan độ bền và vận hành, **không phải nút điều khiển chính cho việc search nhìn thấy dữ liệu mới**.

| Hoạt động | Mục tiêu chính | Làm thay đổi mới tìm được ngay? |
|---|---|---|
| `index/update/delete` | Ghi một document; trả kết quả của thao tác | Không được bảo đảm nếu chưa refresh. |
| `_refresh` | Mở trạng thái tìm kiếm mới cho shard liên quan | Có, khi refresh hoàn tất và truy vấn đọc trạng thái đó. |
| `_flush` | Commit Lucene và quản lý translog | Không nên dùng làm cơ chế chờ visibility. |
| `GET _doc/id` | Đọc document theo ID | Mặc định real-time; không cần chờ refresh thông thường. |
| `_search` | Truy vấn nội dung đã khả kiến với searcher | Có thể thấy phiên bản cũ đến lần refresh phù hợp. |

## 4. Điều khiển thời điểm dữ liệu xuất hiện trong tìm kiếm

Các API ghi như Index, Update, Delete và Bulk hỗ trợ tham số `refresh`. Đây là lựa chọn quan trọng khi một luồng nghiệp vụ cần **read-your-writes bằng tìm kiếm**.

| Lựa chọn | Hành vi | Khi phù hợp | Đánh đổi |
|---|---|---|---|
| `refresh=false` | Không ép refresh trong yêu cầu ghi; dùng chu kỳ bình thường | Ghi liên tục, pipeline ingest, đồng bộ dữ liệu | Search có thể tạm thời chưa thấy thay đổi. |
| `refresh=wait_for` | Chờ đến khi một refresh làm thao tác ghi trở nên khả kiến | Sau khi tạo/sửa, cần trả kết quả để người dùng tìm ngay | Tăng thời gian đáp ứng; cần có refresh diễn ra. |
| `refresh=true` | Chủ động refresh các shard liên quan ngay sau thao tác ghi | Kiểm thử, thao tác hiếm thật sự cần hiển thị tức thì | Nhiều refresh nhỏ làm tăng chi phí segment/merge; không nên gắn vào mọi ghi. |

`refresh=wait_for` **không chủ động refresh sau mỗi request** trong điều kiện thông thường. Nó chờ chu kỳ refresh hoặc refresh thủ công, nên thường tiết kiệm tài nguyên hơn `refresh=true` khi nhiều ghi diễn ra. Đổi lại, nếu tắt refresh tự động bằng `index.refresh_interval=-1` và không có refresh thủ công, yêu cầu `wait_for` có thể chờ rất lâu. Dưới áp lực listener, Elasticsearch cũng có thể buộc refresh để giải phóng yêu cầu chờ; vì thế không nên xem `wait_for` là hoàn toàn miễn phí.

Thiết lập `index.refresh_interval` là lựa chọn ở mức index:

- Giá trị ngắn: search thường thấy thay đổi sớm hơn nhưng tiêu tốn tài nguyên refresh/merge nhiều hơn.
- Giá trị dài: giảm chi phí refresh thường xuyên, chấp nhận lag hiển thị lớn hơn.
- `-1`: tắt refresh định kỳ, hữu ích trong một số đợt nạp dữ liệu lớn; phải chủ động refresh hoặc bật lại chu kỳ khi cần tìm kiếm.

Chỉ giảm interval sau khi đo tải và độ trễ thực tế. Với một API cần đọc ngay chính document vừa tạo, `GET` theo ID hoặc nguồn dữ liệu giao dịch có thể phù hợp hơn việc ép refresh toàn index.

## 5. Thực hành tái hiện NRT một cách có kiểm soát

Ví dụ sau dùng Elasticsearch REST API (có thể chạy trong Kibana Dev Tools). Cố ý tắt refresh định kỳ để phân biệt kết quả của `GET` và `_search` mà không phụ thuộc tốc độ máy. Nên chạy trong môi trường học tập với index tên `nrt-demo` chưa tồn tại.

**Bước 1 — Tạo index với mapping rõ ràng và tắt refresh tự động:**

```http
PUT /nrt-demo
{
  "settings": {
    "index.refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status":   { "type": "keyword" },
      "total":    { "type": "double" }
    }
  }
}
```

**Bước 2 — Ghi một document và không yêu cầu refresh:**

```http
PUT /nrt-demo/_doc/o-100?refresh=false
{
  "order_id": "o-100",
  "status": "PAID",
  "total": 299000
}
```

Phản hồi thành công thường có `result: "created"` cùng `_id`, `_seq_no` và `_primary_term`. Các trường này mô tả kết quả ghi, không khẳng định rằng tìm kiếm đã nhìn thấy document.

**Bước 3 — Đọc theo ID và tìm theo trường đã lập chỉ mục:**

```http
GET /nrt-demo/_doc/o-100

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-100"
    }
  }
}
```

`GET` thường trả document vừa ghi. Vì refresh tự động đã bị tắt, `_search` chưa có lý do để thấy document mới và thường trả `hits.total.value = 0`. Nếu có tác nhân khác đã chủ động refresh index, kết quả tìm kiếm có thể khác; thử nghiệm này giả định môi trường chỉ có các lệnh trên.

**Bước 4 — Chủ động refresh rồi chạy lại cùng truy vấn:**

```http
POST /nrt-demo/_refresh

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-100"
    }
  }
}
```

Lúc này document có thể được tìm thấy. Đây là minh họa trực tiếp rằng thao tác ghi và thao tác công bố cho searcher là hai mốc khác nhau.

**Bước 5 — Bật lại refresh định kỳ và thử `wait_for`:**

```http
PUT /nrt-demo/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}

PUT /nrt-demo/_doc/o-101?refresh=wait_for
{
  "order_id": "o-101",
  "status": "PAID",
  "total": 150000
}

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-101"
    }
  }
}
```

Sau khi lệnh ghi `refresh=wait_for` trả về thành công, thay đổi đã được refresh để trở nên khả kiến đối với tìm kiếm. Ví dụ này không cam kết thời gian chờ cố định và không tạo ra giao dịch nguyên tử giữa các shard.

## 6. Những giới hạn nhất quán dễ bị hiểu nhầm

### 6.1. Xác nhận ghi không phải là tính nhất quán tìm kiếm ngay lập tức

Một phản hồi `201 Created` hoặc `200 OK` chứng tỏ API ghi đã xử lý theo ngữ nghĩa tương ứng. Tuy nhiên, cách sao chép và trạng thái các shard, cấu hình durability, lỗi từng shard và refresh có các ý nghĩa khác nhau. Đừng biến phản hồi ghi thành lời hứa rằng mọi truy vấn search tiếp theo đều thấy document tức thì.

Nếu API nghiệp vụ cần bảo đảm một kết quả có thể tìm thấy sau khi trả thành công, hãy thiết kế ranh giới rõ: dùng `refresh=wait_for` cho thao tác ghi phù hợp hoặc chờ một refresh đã xác nhận. Tránh dùng `sleep(1000)` như một bảo đảm, bởi refresh không có deadline tuyệt đối.

### 6.2. Mỗi shard và replica có lịch refresh riêng

Các shard độc lập quản lý searcher và refresh. Một truy vấn qua nhiều shard hoặc nhiều index có thể quan sát những trạng thái hiển thị khác nhau trong cùng một lần tìm kiếm. Primary và replica cũng có thể khác thời điểm refresh; Elasticsearch điều phối truy vấn đến các bản sao phù hợp với trạng thái cluster.

Ví dụ, ứng dụng cập nhật đơn hàng `o-100` ở shard A và dòng chi tiết ở shard B. Trước khi cả hai thay đổi đều được refresh, một phép tìm kiếm hoặc aggregation có thể thấy đơn hàng mới nhưng dòng chi tiết cũ. Việc ghi hai document liên tiếp **không tạo một giao dịch đọc nguyên tử trên nhiều shard**.

Một yêu cầu refresh hoàn tất hỗ trợ đưa thay đổi lên searcher, nhưng không bổ sung ràng buộc giao dịch xuyên document/shard.

### 6.3. Bulk không có tính nguyên tử cho toàn batch

`_bulk` gom nhiều thao tác để giảm overhead mạng và tăng thông lượng. Kết quả có trạng thái theo **từng item**; một item lỗi không đồng nghĩa các item khác phải rollback. Cần đọc `errors` và mảng `items`, phân loại lỗi có thể retry, xử lý trùng lặp và bảo đảm tác vụ đồng bộ có tính idempotent.

Tham số `refresh=wait_for` của Bulk xử lý **khả năng tìm thấy các ghi đã thành công**, không biến batch thành một transaction all-or-nothing.

### 6.4. Refresh không giải quyết tranh chấp ghi đồng thời

Hai worker cùng đọc một document rồi cùng cập nhật có thể ghi đè trạng thái của nhau theo thứ tự xử lý. Elasticsearch hỗ trợ **optimistic concurrency control** qua cặp `_seq_no` và `_primary_term`. Client đọc hai giá trị này, sau đó truyền `if_seq_no` và `if_primary_term` vào yêu cầu ghi; nếu document đã thay đổi, Elasticsearch trả conflict thay vì âm thầm ghi đè.

```text
GET /orders/_doc/o-100
-> Lấy _seq_no và _primary_term từ phản hồi

PUT /orders/_doc/o-100?if_seq_no=<seq_no_da_doc>&if_primary_term=<primary_term_da_doc>
-> Chỉ ghi nếu document chưa bị một thao tác khác thay đổi
```

Khi gặp `409 version_conflict_engine_exception`, hãy đọc lại trạng thái và áp dụng chiến lược retry/merge theo nghiệp vụ. `refresh=wait_for` **không ngăn lost update** và việc giảm `refresh_interval` không thể thay thế kiểm soát đồng thời.

### 6.5. Phân trang và đọc nhất quán qua nhiều request

Tìm kiếm trang 1 rồi tìm trang 2 trong lúc index được cập nhật có thể gặp phần tử lặp, thiếu hoặc thay đổi thứ tự, nhất là với dữ liệu có điểm liên quan hoặc trường sort thay đổi. **Point in Time (PIT)** kết hợp `search_after` giúp duy trì một góc nhìn tìm kiếm ổn định hơn cho chuỗi phân trang.

PIT ghi nhận trạng thái **đã khả kiến lúc mở PIT**. Nó không tự refresh những ghi còn ở indexing buffer, không biến nhiều lần ghi thành giao dịch phân tán và không đảm bảo rằng trang đọc sau sẽ chứa những cập nhật mới phát sinh. Dùng PIT cho nhu cầu ổn định kết quả, không dùng để thay thế bảo đảm read-your-writes.

### 6.6. Tìm kiếm, aggregation và vector search đều chịu visibility lag

Nếu document mới chưa refresh, một aggregation theo trạng thái đơn hàng có thể chưa tính nó; truy vấn full-text chưa tìm thấy câu mô tả vừa thêm; bộ lọc metadata hoặc tìm kiếm kNN có thể chưa bao gồm vector vừa ghi. Lý do nằm ở khả năng hiển thị của dữ liệu đã lập chỉ mục, không phải nhất thiết ở mapping, analyzer, query DSL hoặc relevance scoring.

Khi chẩn đoán “không thấy kết quả”, hãy kiểm tra cả thời điểm ghi/refresh và cách truy vấn. Sau khi xác định đã refresh, mới điều tra thêm analyzer, kiểu trường, tokenization, từ khóa, bộ lọc và điều kiện tìm kiếm.

## 7. Thiết kế ứng dụng theo nhu cầu nhất quán

Không có một chế độ refresh tối ưu cho mọi luồng. Hãy chọn theo hành vi người dùng cần quan sát:

| Nhu cầu | Giải pháp thường phù hợp | Lý do |
|---|---|---|
| Xem chi tiết document vừa tạo theo ID | `GET /index/_doc/id` hoặc đọc nguồn dữ liệu chính | Tránh ép refresh cho một thao tác chỉ cần đọc theo ID. |
| Vừa tạo xong là tìm được qua ô search | Ghi với `refresh=wait_for` khi độ trễ chấp nhận được | Phản hồi sau refresh liên quan, giảm trạng thái “tạo xong nhưng tìm không ra”. |
| Import hàng triệu document | Bulk theo lô, chọn refresh interval dài hoặc tắt tạm; refresh khi cần mở cho search | Giảm chi phí refresh thường xuyên; kiểm tra lỗi từng item và khôi phục cấu hình. |
| Dashboard chấp nhận trễ ngắn | Refresh định kỳ và hiển thị thời điểm dữ liệu cập nhật | Tối ưu thông lượng, tránh refresh từng sự kiện. |
| Phân trang ổn định trên tập kết quả lớn | PIT + `search_after` | Hạn chế thay đổi góc nhìn giữa các trang. |
| Nhiều writer sửa cùng document | `if_seq_no` + `if_primary_term` hoặc cơ chế version phù hợp | Bảo vệ khỏi ghi đè khi có xung đột. |
| Chuyển tiền, trừ tồn kho hay cần transaction đa bản ghi | Dùng cơ sở dữ liệu giao dịch làm nguồn sự thật; đồng bộ sang Elasticsearch | Elasticsearch là hệ tìm kiếm/phân tích, không cung cấp ACID transaction đa document như RDBMS. |

### Ví dụ tích hợp Java API Client

Với Elasticsearch Java API Client, một thao tác lập chỉ mục có thể yêu cầu chờ refresh như sau:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;

// client là ElasticsearchClient đã được cấu hình;
// order là đối tượng cần lập chỉ mục.
var response = client.index(i -> i
    .index("orders")
    .id("o-100")
    .document(order)
    .refresh(Refresh.WaitFor)
);

System.out.println(response.result());
```

Lựa chọn `Refresh.WaitFor` có ích khi chức năng “tạo đơn hàng → tìm đơn hàng” đòi hỏi nhìn thấy dữ liệu ngay sau khi API hoàn tất. Đối với pipeline ingest nền, thường nên để refresh theo chu kỳ. Khi dùng Spring Data Elasticsearch, hãy kiểm tra cách thư viện/phiên bản đang sử dụng truyền refresh policy xuống Elasticsearch thay vì mặc định cho rằng `repository.save()` đã làm document searchable ngay.

### Khi đồng bộ từ cơ sở dữ liệu giao dịch

Một kiến trúc phổ biến là lưu dữ liệu nghiệp vụ trong PostgreSQL/MySQL, sau đó tạo event đồng bộ để index vào Elasticsearch. Cần phân biệt hai kiểu trễ:

1. **Độ trễ đồng bộ**: từ lúc transaction trong cơ sở dữ liệu commit đến lúc Elasticsearch nhận thao tác ghi.
2. **Độ trễ refresh**: từ lúc Elasticsearch xử lý ghi đến lúc searcher thấy thay đổi.

`refresh=wait_for` chỉ tác động đến giai đoạn thứ hai. Nó không sửa được event bị trễ, consumer bị lỗi, mapping sai hoặc write thất bại. Nếu ứng dụng cần bảo đảm không bỏ sót thay đổi, cân nhắc transactional outbox, consumer retry có backoff, định danh document ổn định và cơ chế đối soát dữ liệu. API nghiệp vụ có thể tạm đọc cơ sở dữ liệu chính để hiển thị đơn hàng vừa tạo, trong khi Elasticsearch phục vụ ô tìm kiếm tổng quát.

## 8. Quan sát và xử lý sự cố NRT

Khi người dùng báo “ghi thành công nhưng tìm chưa ra”, nên lần lượt xác minh:

1. **Đúng document và đúng index chưa?** Kiểm tra ID, alias, routing (nếu dùng), tên index thực và phản hồi ghi. Dùng `GET` theo ID để xác nhận document, nhưng đừng suy từ GET rằng search đã refresh.
2. **Có thực sự được ghi thành công không?** Xem HTTP status, lỗi ghi, trạng thái từng `items` của `_bulk` và lỗi shard.
3. **Refresh đang chạy theo chính sách nào?** Xem `index.refresh_interval`; thử một `POST /index/_refresh` có kiểm soát trong môi trường test để cô lập nguyên nhân.
4. **Query có đúng mapping không?** Sau khi xác nhận refresh, kiểm tra `term` so với `match`, trường `text` so với `keyword`, analyzer, filter và phân quyền.
5. **Có tình trạng tải hoặc lag pipeline không?** Theo dõi thời gian ingest, refresh, indexing, merge và search; đo từ thời điểm ghi đến khi kết quả xuất hiện.

Một số lệnh quan sát có ích:

```http
GET /nrt-demo/_settings?filter_path=*.settings.index.refresh_interval

GET /nrt-demo/_stats/refresh,segments,merge,translog

GET /nrt-demo/_doc/o-100
```

Các chỉ số `refresh.total`, `refresh.total_time_in_millis`, số segment, hoạt động merge và translog giúp đặt hiện tượng vào bối cảnh hiệu năng. Không có một chỉ số đơn lẻ nào đại diện tuyệt đối cho “độ trễ từ ghi đến search thấy document”; với hệ thống có yêu cầu rõ ràng, hãy tự đo từ lúc API ghi thành công đến khi query mục tiêu thực sự trả kết quả.

**Không nên** dùng `POST /_refresh` toàn cluster trên mỗi request, gọi `sleep(1000)` như cam kết nhất quán, đặt refresh interval cực nhỏ mà chưa đo chi phí, hoặc dùng `_flush` để cố giải quyết lỗi visibility. Mỗi cách đều nhầm lẫn giữa các loại bảo đảm.

## 9. Tình huống áp dụng

Một trang bán hàng có yêu cầu: sau khi nhân viên đổi trạng thái đơn `PENDING → PAID`, trang chi tiết phải hiển thị trạng thái mới ngay; bộ lọc “Đơn đã thanh toán” nên cập nhật nhanh; dashboard doanh thu được phép trễ vài giây.

Thiết kế phù hợp có thể là:

- **Trang chi tiết**: đọc bản ghi giao dịch hoặc gọi GET theo ID; không phụ thuộc refresh của search.
- **Bộ lọc đơn hàng**: nếu thao tác chuyển trạng thái dẫn thẳng đến danh sách tìm kiếm và cần bảo đảm nhìn thấy, dùng `refresh=wait_for` cho lần cập nhật liên quan hoặc làm rõ trạng thái “đang đồng bộ”.
- **Dashboard doanh thu**: chấp nhận refresh theo chu kỳ và thể hiện thời điểm dữ liệu gần nhất; không ép refresh sau mỗi đơn.
- **Đồng bộ giữa database và Elasticsearch**: dùng hàng đợi/outbox, retry và idempotency; giám sát riêng sync lag và refresh lag.
- **Hai nhân viên cùng sửa đơn**: dùng cơ chế kiểm soát đồng thời từ nguồn giao dịch; nếu ghi trực tiếp document Elasticsearch, dùng `_seq_no` và `_primary_term` theo ngữ nghĩa API.

Điểm cốt lõi là mỗi màn hình cần **một hợp đồng về độ mới dữ liệu** phù hợp với nghiệp vụ. “Elasticsearch nhanh” không tự động có nghĩa “mọi truy vấn đọc được trạng thái cuối cùng ngay tại thời điểm ghi”.

## 10. Tự kiểm tra kiến thức

1. Vì sao `PUT /orders/_doc/1` thành công mà ngay sau đó `_search` vẫn chưa thấy document? Phân biệt đường đọc GET và search.
2. `refresh=wait_for` khác `refresh=true` ở chỗ nào? Vì sao `wait_for` có thể chờ lâu nếu `refresh_interval=-1`?
3. Vì sao `_flush` và translog durability không thay thế cho `_refresh`?
4. Nếu một Bulk có 100 thao tác, 2 thao tác lỗi và 98 thao tác thành công, liệu `refresh=wait_for` có biến cả batch thành một giao dịch không?
5. Một trang phân trang bằng `search_after` có PIT sẽ giải quyết vấn đề gì? Nó có bảo đảm thấy mọi document vừa ghi nhưng chưa refresh không?
6. Khi hai worker cùng sửa một document, vì sao cần `if_seq_no`/`if_primary_term` dù cả hai đều dùng `refresh=wait_for`?

**Kết luận:** Elasticsearch cung cấp tìm kiếm gần thời gian thực với cơ chế refresh để cân bằng tốc độ lập chỉ mục và khả năng tìm thấy dữ liệu. Thiết kế đúng phải tách biệt **xác nhận ghi**, **độ bền dữ liệu**, **khả năng nhìn thấy khi search**, **kiểm soát ghi đồng thời** và **tính nhất quán đa document**. Chỉ khi làm rõ từng ranh giới này mới có thể đưa ra cam kết đúng cho API, dashboard, đồng bộ sự kiện và các tính năng tìm kiếm trong ứng dụng Java/Spring.
