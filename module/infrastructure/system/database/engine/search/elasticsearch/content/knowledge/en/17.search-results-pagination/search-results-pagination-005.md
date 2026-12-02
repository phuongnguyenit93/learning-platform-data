# From/size và chi phí phân trang sâu

## 1. Bối cảnh và mục tiêu

Trang kết quả tìm kiếm thường hiển thị một số document mỗi lần. Người dùng có thể bấm sang trang tiếp theo, quay lại trang trước hoặc kéo xuống sâu hơn để tìm kết quả phù hợp. Elasticsearch hỗ trợ phân trang cơ bản bằng hai tham số **`from`** và **`size`**, nhưng cách này trở nên tốn kém khi vị trí trang tăng lớn.

Ví dụ, trang đầu lấy 20 kết quả có thể dùng `from=0, size=20`. Trang thứ 2 dùng `from=20, size=20`. Trang thứ 500 dùng `from=9980, size=20`. Elasticsearch phải xử lý nhiều hit đứng trước vị trí cần hiển thị, dù client chỉ muốn nhận 20 hit cuối cùng.

Bài học này giải thích giới hạn và chi phí của phân trang sâu, sau đó so sánh các cơ chế phù hợp:

- **`from/size`:** phân trang theo offset, dễ triển khai cho các trang đầu và nhu cầu nhảy tới trang cụ thể.
- **`search_after`:** phân trang theo cursor dựa trên giá trị sort của hit cuối trang trước, phù hợp khi cần đi tiếp qua tập kết quả lớn.
- **Point in time (PIT):** giữ một góc nhìn ổn định của index trong suốt chuỗi request, thường kết hợp với `search_after`.
- **Scroll API:** đọc tập kết quả lớn theo batch cho xử lý nền/export; không phải lựa chọn mặc định cho UI phân trang tương tác.

Bài thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module học lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Dùng `from` và `size` để phân trang nông.
2. Giải thích `index.max_result_window` và vì sao tăng offset làm tăng chi phí.
3. Thiết kế sort ổn định với trường tie-breaker.
4. Dùng `search_after` để đi tiếp từ hit cuối trang trước.
5. Kết hợp PIT và `search_after` để giữ snapshot ổn định.
6. Phân biệt cursor pagination với numbered pagination và Scroll API.
7. Tối ưu số hit, total hits, source filtering và vòng đời cursor.
8. Kiểm thử tính đúng đắn khi index có document mới, bị xóa hoặc cập nhật trong lúc người dùng phân trang.

> **Phạm vi:** Ví dụ dùng Elasticsearch REST API qua Kibana Dev Tools Console. Các ID PIT, sort value và scroll ID trong response là giá trị do cluster sinh ra; hãy dùng đúng giá trị nhận được ở lần request trước, không tự tạo hoặc tái sử dụng giá trị minh họa.

## 2. Phân trang cơ bản với `from` và `size`

### 2.1. Hai tham số có ý nghĩa gì?

- `from`: số hit đầu tiên cần bỏ qua trước khi trả kết quả.
- `size`: số hit tối đa muốn nhận trong response.

Ví dụ lấy 10 hit đầu:

~~~http
GET /products/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  }
}
~~~

Lấy trang thứ hai với 10 hit mỗi trang:

~~~http
GET /products/_search
{
  "from": 10,
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  }
}
~~~

Lấy trang thứ ba:

~~~http
GET /products/_search
{
  "from": 20,
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  }
}
~~~

Với trang bắt đầu từ 1, công thức offset là:

\[
from = (page - 1) \times pageSize
\]

Ví dụ trang 8 với 25 hit mỗi trang:

\[
from = (8 - 1) \times 25 = 175
\]

### 2.2. Phân trang phải giữ nguyên query và sort

Nếu mỗi trang dùng query hoặc sort khác nhau, kết quả không còn là các lát cắt của cùng một tập kết quả. Trong ứng dụng, hãy giữ nguyên:

- Query DSL và filter.
- Sort và thứ tự các trường sort.
- Tenant/ACL filter do backend kiểm soát.
- Page size và các tùy chọn ảnh hưởng tập kết quả.

Ví dụ sort theo relevance giảm dần:

~~~http
GET /products/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "_score": "desc" }
  ]
}
~~~

Nếu nhiều document có cùng `_score`, thứ tự giữa chúng có thể không ổn định qua các lần search. Một trang kế tiếp có thể lặp hoặc bỏ sót document khi index thay đổi hoặc khi thứ tự tie không được xác định rõ. Phần sau sẽ bổ sung tie-breaker và PIT.

### 2.3. Giới hạn kết quả mặc định

Elasticsearch mặc định giới hạn tổng số hit có thể truy cập bằng `from + size` thông qua setting `index.max_result_window`. Giá trị mặc định phổ biến là **10.000**.

Ví dụ:

| `from` | `size` | `from + size` | Với giới hạn 10.000 |
|---:|---:|---:|---|
| 0 | 20 | 20 | Hợp lệ |
| 980 | 20 | 1.000 | Hợp lệ |
| 9.980 | 20 | 10.000 | Đúng giới hạn |
| 10.000 | 20 | 10.020 | Vượt giới hạn |

Nếu vượt giới hạn, Elasticsearch thường trả lỗi yêu cầu phân trang vượt `max_result_window`. Đây là giới hạn theo index, có thể được cấu hình lại, nhưng thay đổi setting không làm cho phân trang sâu trở nên rẻ.

Kiểm tra setting:

~~~http
GET /products/_settings?filter_path=*.settings.index.max_result_window
~~~

### 2.4. Vì sao offset lớn lại đắt?

Giả sử trang cần lấy có `from=9.980` và `size=20`. Để xác định đúng 20 hit đó, mỗi shard phải tham gia tìm và giữ các ứng viên đủ để coordinator tổng hợp vị trí top 10.000 theo sort. Coordinator cần merge các kết quả shard rồi bỏ 9.980 hit đầu trước khi trả 20 hit.

Nếu index có nhiều shard, chi phí thu thập ứng viên và dữ liệu cần merge có thể tăng đáng kể. Chi phí không chỉ là số hit gửi về client; nó còn bao gồm:

- Tính score hoặc sort cho tập ứng viên.
- Giữ top-K candidate ở shard.
- Truyền candidate giữa shard và coordinating node.
- Merge/sort candidate ở coordinator.
- Bộ nhớ và CPU tăng theo offset và kích thước trang.

Offset càng lớn, số hit cần xét/giữ càng lớn. Với truy vấn phức tạp, nhiều shard hoặc concurrency cao, phân trang sâu có thể làm tăng latency và áp lực heap.

### 2.5. Không tăng `max_result_window` chỉ để hết lỗi

Có thể điều chỉnh setting index:

~~~http
PUT /products/_settings
{
  "index": {
    "max_result_window": 20000
  }
}
~~~

Đây là ví dụ cấu hình, không phải khuyến nghị mặc định. Tăng giới hạn cho phép offset lớn hơn nhưng mỗi request sâu có thể cần giữ nhiều hit hơn trên mỗi shard. Khi nhiều người dùng cùng truy vấn, tổng áp lực bộ nhớ và CPU tăng theo.

Chỉ cân nhắc tăng setting khi:

- Tập kết quả và số shard được kiểm soát.
- Có benchmark ở tải gần production.
- Page depth thực sự cần thiết và không thể đổi UX.
- Có giới hạn concurrency, timeout và theo dõi heap/latency.
- Đã tính đến tác động trên mọi request vào index đó.

Với tập kết quả lớn, nên đổi sang cursor pagination hoặc cơ chế export theo batch thay vì nâng giới hạn không kiểm soát.

## 3. Sort ổn định và tie-breaker

### 3.1. Vì sao sort ổn định quan trọng?

Giả sử nhiều document có cùng ngày cập nhật:

| Document | `updated_at` |
|---|---|
| P-101 | 2026-11-29 |
| P-102 | 2026-11-29 |
| P-103 | 2026-11-29 |

Nếu chỉ sort theo `updated_at desc`, ba document bằng nhau ở trường sort. Elasticsearch có thể dùng thứ tự nội bộ để phân định, nhưng thứ tự đó không phải hợp đồng ổn định mà ứng dụng nên dựa vào giữa các request độc lập.

Thêm một trường tie-breaker có giá trị duy nhất, ví dụ `product_id` kiểu keyword:

~~~http
GET /products/_search
{
  "size": 20,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Nếu `product_id` thực sự duy nhất trong tập document và không thay đổi, sort tạo ra thứ tự toàn phần có thể lặp lại trên cùng một trạng thái index.

### 3.2. Chọn trường tie-breaker

Một trường phù hợp thường có các đặc tính:

- Có giá trị ở mọi document trong tập kết quả.
- Duy nhất trên toàn bộ tập index/search, không chỉ duy nhất trong một shard.
- Có kiểu hỗ trợ sort hiệu quả, thường là `keyword` hoặc numeric có doc values.
- Bất biến trong suốt vòng đời document.
- Được mapping và populate nhất quán.

Không nên sort trực tiếp trên `_id` như một field doc-values thông thường; nếu cần ID làm tie-breaker, thường tạo một field keyword riêng như `product_id` và index giá trị đó. Nếu dùng ID chỉ duy nhất trong từng tenant, cần kết hợp tenant key hoặc một khóa duy nhất toàn cục.

### 3.3. Sort theo score cũng cần tie-breaker

Khi relevance là tiêu chí chính, có thể sort:

~~~http
GET /products/_search
{
  "size": 20,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

`_score` quyết định relevance; `product_id` phân định các hit có cùng score. Khi sử dụng `search_after`, phải giữ nguyên toàn bộ sort definition và lấy tất cả giá trị trong mảng `sort` của hit cuối trang.

### 3.4. Sort field cần mapping phù hợp

Sort theo field `text` thường không phù hợp vì text được phân tích thành nhiều term. Hãy dùng subfield keyword nếu cần sort theo giá trị nguyên:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "product_id": {
        "type": "keyword"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
~~~

`title.raw` phù hợp sort theo chuỗi tiêu đề nguyên bản; `product_id` làm tie-breaker; `updated_at` sort theo thời gian. Với field số hoặc date, chọn kiểu mapping tương ứng ngay từ đầu.


## 4. `search_after`: phân trang theo cursor

### 4.1. Khác biệt với offset

`search_after` không yêu cầu Elasticsearch bỏ qua một số lượng hit từ đầu. Thay vào đó, request gửi các giá trị sort của hit cuối cùng ở trang trước. Elasticsearch tiếp tục tìm các hit đứng sau vị trí đó theo cùng sort order.

Cách này phù hợp với luồng:

1. Lấy trang đầu.
2. Lưu mảng `sort` của hit cuối.
3. Gửi mảng đó làm `search_after` trong request tiếp theo.
4. Lặp lại cho đến khi không còn hit.

`search_after` không hỗ trợ nhảy trực tiếp đến trang tùy ý như offset. Client cần đi tuần tự từ cursor trước đó.

### 4.2. Request đầu tiên

Giả sử sort theo ngày cập nhật giảm dần, sau đó theo ID sản phẩm tăng dần:

~~~http
GET /products/_search
{
  "size": 20,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Một hit trong response có thể chứa:

~~~json
{
  "_id": "P-105",
  "_source": {
    "product_id": "P-105",
    "title": "Coffee grinder pro",
    "updated_at": "2026-11-28T00:00:00Z"
  },
  "sort": [
    "2026-11-28T00:00:00Z",
    "P-105"
  ]
}
~~~

Mảng `sort` là metadata do Elasticsearch trả về theo đúng thứ tự các trường sort. Hãy lưu nguyên mảng này từ hit cuối cùng, không tự tái tạo từ `_source` hoặc chỉ lấy một phần tử.

### 4.3. Request tiếp theo

Nếu hit cuối trang trước có sort values như ví dụ, gửi:

~~~http
GET /products/_search
{
  "size": 20,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ],
  "search_after": [
    "2026-11-28T00:00:00Z",
    "P-105"
  ]
}
~~~

Query và sort phải giống request trước. `search_after` nhận đủ sort values của hit cuối; không dùng giá trị của hit đầu, không tự cộng/trừ ngày hoặc ID. Request sau tiếp tục từ vị trí sau hit đã chỉ ra.

### 4.4. Vì sao cần tie-breaker duy nhất?

Nếu sort chỉ theo ngày, nhiều document có thể cùng một giá trị. Khi các giá trị sort bằng nhau, ranh giới giữa các trang không đủ rõ. Một trường duy nhất như `product_id` giúp phân biệt từng hit.

Với sort theo relevance, có thể dùng:

~~~json
{
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Trường tie-breaker cần tồn tại và có giá trị duy nhất trong tập kết quả. Nếu sort theo nhiều trường, mảng `search_after` phải có đúng số phần tử và đúng kiểu/đúng thứ tự tương ứng.

### 4.5. Các quy tắc khi dùng `search_after`

- Không thay query, filter hoặc sort giữa các trang của cùng một luồng.
- Không đổi thứ tự sort fields.
- Lưu nguyên mảng sort từ hit cuối cùng.
- Dùng `from` bằng 0 hoặc bỏ qua; không kết hợp offset lớn với cursor.
- Nếu response không có hit, kết thúc luồng và không tạo cursor tiếp.
- Nếu client cần quay lại trang trước, tự lưu cursor của các trang đã đi qua.
- Cursor nên được backend đóng gói/kiểm soát, tránh để client sửa các giá trị sort hoặc bỏ filter bảo mật.

`search_after` giúp tránh chi phí offset tăng theo độ sâu, nhưng tự nó không đóng băng index. Nếu document được thêm, xóa hoặc cập nhật trong lúc phân trang, các request độc lập có thể nhìn thấy trạng thái khác nhau. Phần tiếp theo dùng PIT để giữ snapshot.

## 5. Point in time (PIT) kết hợp với `search_after`

### 5.1. Vì sao cần PIT?

Giả sử người dùng lấy trang đầu lúc 10:00. Trước khi họ yêu cầu trang thứ hai, một document mới được index hoặc một document cũ được cập nhật. Nếu request thứ hai chạy trên trạng thái index mới, thứ tự sort có thể thay đổi:

- Document mới có thể chen vào trước cursor.
- Document được cập nhật có thể chuyển từ sau cursor lên trước hoặc ngược lại.
- Người dùng có thể gặp document lặp hoặc bỏ sót giữa các trang.

**Point in time (PIT)** tạo một góc nhìn ổn định của index tại thời điểm mở PIT. Các request search dùng PIT tiếp tục đọc cùng snapshot trong thời gian PIT còn hiệu lực, ngay cả khi index tiếp tục nhận refresh mới.

PIT không phải transaction ghi dữ liệu; nó giữ một search view nhất quán để đọc kết quả phân trang.

### 5.2. Mở PIT

~~~http
POST /products/_pit?keep_alive=1m
~~~

Response trả về một ID PIT:

~~~json
{
  "id": "PIT_ID_FROM_ELASTICSEARCH"
}
~~~

Giá trị ID trên chỉ là placeholder. Trong ứng dụng, phải giữ chính xác ID do cluster trả về.

`keep_alive` là khoảng thời gian PIT được giữ sau khi sử dụng. Chọn đủ dài để client nhận response và gửi request kế tiếp, nhưng không nên để PIT mở lâu hơn nhu cầu. Có thể gia hạn trong các request tiếp theo.

### 5.3. Search trang đầu qua PIT

Khi đã mở PIT, search qua endpoint `/_search` và truyền PIT trong body. Không đặt index path ở endpoint search:

~~~http
POST /_search
{
  "size": 20,
  "pit": {
    "id": "PIT_ID_FROM_ELASTICSEARCH",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" }
  ]
}
~~~

Khi dùng PIT, Elasticsearch tự thêm `_shard_doc` làm tie-breaker nội bộ nếu cần để bảo đảm thứ tự phân trang. Mảng `sort` trong hit có thể chứa giá trị sort do ứng dụng khai báo cùng giá trị tie-breaker này. Hãy lưu **toàn bộ** mảng sort mà response trả về.

### 5.4. Search trang tiếp theo

Giả sử hit cuối trang đầu trả về sort values minh họa:

~~~json
{
  "sort": [
    "2026-11-28T00:00:00Z",
    4294967298
  ]
}
~~~

Request trang tiếp theo:

~~~http
POST /_search
{
  "size": 20,
  "pit": {
    "id": "LATEST_PIT_ID",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" }
  ],
  "search_after": [
    "2026-11-28T00:00:00Z",
    4294967298
  ]
}
~~~

Trong ví dụ này, `4294967298` chỉ là sort value minh họa. Hãy lấy toàn bộ sort array từ hit cuối thực tế, kể cả giá trị `_shard_doc` được thêm tự động.

Nếu response search trả về PIT ID mới, hãy dùng **ID mới nhất** cho request kế tiếp và khi đóng PIT. Giữ nguyên query, sort và các filter giữa các trang.

### 5.5. Đóng PIT khi hoàn tất

Khi người dùng kết thúc luồng hoặc cursor hết hạn, đóng PIT để giải phóng tài nguyên:

~~~http
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
~~~

Nếu client ngừng giữa chừng, PIT cũng hết hạn theo `keep_alive`; tuy nhiên ứng dụng nên chủ động đóng khi không còn sử dụng. PIT giữ tham chiếu tới các segment cũ trong lúc tồn tại, do đó mở quá nhiều PIT hoặc giữ chúng quá lâu có thể làm tăng áp lực tài nguyên và dung lượng đĩa.

### 5.6. Khi nào cần PIT?

| Tình huống | Gợi ý |
|---|---|
| Index ít thay đổi, sort có tie-breaker duy nhất | `search_after` có thể đủ |
| Index thay đổi liên tục trong lúc người dùng phân trang | PIT + `search_after` |
| Cần đọc một snapshot ổn định qua nhiều request | PIT + `search_after` |
| Chỉ hiển thị vài trang đầu, cần nhảy trang | `from/size` |
| Export nhiều document theo batch | Scroll hoặc `search_after` + PIT tùy workload |

PIT tăng tính nhất quán của luồng đọc, nhưng có chi phí quản lý search context. Hãy đặt TTL ngắn hợp lý, giới hạn số cursor đang hoạt động và đóng PIT khi hoàn tất.


## 6. Scroll API cho đọc dữ liệu theo batch

### 6.1. Scroll giải quyết bài toán nào?

Scroll API được thiết kế cho việc đọc tuần tự một tập kết quả lớn, ví dụ:

- Export toàn bộ document ra file.
- Batch migration hoặc đồng bộ dữ liệu.
- Xử lý offline theo lô.
- Chạy tác vụ nền cần duyệt qua nhiều hit.

Scroll giữ search context trong một khoảng thời gian để các batch tiếp theo tiếp tục đọc cùng tập kết quả. Nó không phù hợp làm cơ chế mặc định cho UI có nút “Trang 1, Trang 2, Trang 3” vì người dùng có thể mở nhiều tab, quay lại bất kỳ trang nào hoặc bỏ dở lâu.

Với phân trang sâu cho người dùng, ưu tiên PIT + `search_after`. Với batch export, Scroll vẫn là lựa chọn có thể phù hợp.

### 6.2. Bắt đầu một scroll

Ví dụ đọc document theo thứ tự nội bộ nhanh bằng `_doc`:

~~~http
GET /products/_search?scroll=1m
{
  "size": 1000,
  "sort": ["_doc"],
  "query": {
    "match_all": {}
  }
}
~~~

Response trả một `_scroll_id` và batch đầu tiên. Giá trị scroll ID là opaque token do Elasticsearch cấp; ứng dụng không phân tích hoặc tự tạo nó.

### 6.3. Lấy batch kế tiếp

Gửi scroll ID mới nhất trong request tiếp theo:

~~~http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "SCROLL_ID_FROM_PREVIOUS_RESPONSE"
}
~~~

Lặp lại cho đến khi response không còn hit. Dùng scroll ID mới nhất được trả về, vì ID có thể thay đổi qua các lần request. Thời gian `scroll` là thời gian context cần được giữ cho đến request tiếp theo; nó không phải tổng thời gian tối đa của toàn bộ tác vụ.

### 6.4. Đóng scroll context

Khi đã xử lý xong, chủ động clear scroll:

~~~http
DELETE /_search/scroll
{
  "scroll_id": "LATEST_SCROLL_ID"
}
~~~

Nếu không clear, context sẽ hết hạn theo keep-alive nhưng vẫn giữ tài nguyên trong thời gian tồn tại. Không mở nhiều scroll không giới hạn; giới hạn số tác vụ đồng thời và xử lý lỗi/timeout có kiểm soát.

### 6.5. Scroll và `search_after` khác nhau thế nào?

| Tiêu chí | Scroll | `search_after` + PIT |
|---|---|---|
| Mục tiêu chính | Đọc toàn bộ tập kết quả theo batch | Phân trang sâu theo cursor |
| Trải nghiệm UI | Không thuận tiện cho page navigation | Phù hợp nút tiếp theo/tải thêm |
| Trạng thái đọc | Search context/scroll ID | PIT ID và sort values |
| Sort | Có thể dùng `_doc` cho scan hiệu quả | Sort quyết định thứ tự nghiệp vụ |
| Kết thúc | Hết batch hoặc clear scroll | Hết hit hoặc close PIT |
| Ứng dụng thường gặp | Export, reindex, batch job | Search UI, duyệt kết quả dài |

Scroll không phải API phân trang nhanh hơn cho mọi trường hợp. Chọn theo mục tiêu: đọc toàn bộ dữ liệu nền hay cho người dùng duyệt kết quả.

## 7. Thiết kế UX và API cho pagination

### 7.1. Numbered pagination và cursor pagination

Numbered pagination thường hiển thị số trang và cho phép nhảy tới trang bất kỳ. Nó phù hợp với `from/size` ở phạm vi nông khi người dùng cần quay lại trang đã biết.

Cursor pagination thường có nút “Tiếp theo”, “Trước đó” hoặc “Tải thêm”. Backend trả cursor cho trang kế tiếp; client không cần biết offset tuyệt đối. Nó phù hợp với `search_after` khi tập kết quả lớn.

| Nhu cầu sản phẩm | Cách triển khai gợi ý |
|---|---|
| Trang đầu và vài trang tiếp theo | `from/size` |
| Nhảy tới trang 5 hoặc trang 10 | `from/size` nếu còn trong window |
| Duyệt tiếp hàng nghìn hit | `search_after` |
| Duyệt kết quả ổn định trong index thay đổi | PIT + `search_after` |
| Export toàn bộ document | Scroll hoặc `search_after` + PIT tùy workload |

Không nên hiển thị “Trang 500” nếu backend không thể nhảy trực tiếp tới trang đó. Cursor pagination là luồng tuần tự; muốn quay lại trang trước, client phải giữ cursor tương ứng hoặc backend phải hỗ trợ cursor history.

### 7.2. Cursor là trạng thái của một truy vấn

Cursor thường cần gắn với:

- PIT ID hiện hành nếu dùng PIT.
- Mảng sort values của hit cuối.
- Query và filter đã chuẩn hóa hoặc mã định danh phiên tìm kiếm.
- Sort definition và page size.
- Thời điểm hết hạn.
- Ngữ cảnh người dùng/tenant đã được xác thực ở backend.

Không tin cursor do client gửi mà không kiểm tra. Có thể mã hóa/ký token cursor để chống sửa đổi; vẫn phải xác thực người dùng và áp dụng ACL filter trên backend ở mọi request.

Không đưa PIT ID hoặc token nội bộ vào log công khai. Tránh để cursor chứa dữ liệu nhạy cảm nếu nó có thể xuất hiện trong URL, analytics hoặc referrer.

### 7.3. Giữ query nhất quán giữa các trang

Nếu người dùng thay từ khóa, filter, sort hoặc tenant, cursor cũ không còn đại diện cho cùng tập kết quả. Khi đó cần bắt đầu một search session mới, mở PIT mới nếu dùng PIT và bỏ cursor cũ.

Một cách làm:

1. Client gửi query/filter/sort mới.
2. Backend xác thực và chuẩn hóa request.
3. Backend mở PIT và chạy trang đầu.
4. Backend lưu PIT ID, sort values cuối và query fingerprint.
5. Backend trả kết quả cùng opaque cursor.
6. Khi nhận cursor tiếp theo, backend kiểm tra fingerprint và quyền rồi tiếp tục.
7. Khi người dùng đổi query hoặc kết thúc, đóng PIT.

### 7.4. Tổng số kết quả (`track_total_hits`)

Một số giao diện muốn hiển thị “Có 128.450 kết quả” hoặc tính tổng số trang. Đếm chính xác mọi hit có thể làm tăng chi phí search. Mặc định Elasticsearch theo dõi total hits chính xác tới ngưỡng 10.000; nếu vượt ngưỡng, response có thể báo quan hệ `gte`. Elasticsearch hỗ trợ điều khiển việc theo dõi total hits:

~~~http
GET /products/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  }
}
~~~

- `track_total_hits: false`: không yêu cầu đếm chính xác total hits.
- `track_total_hits: true`: yêu cầu đếm chính xác; có thể tốn thêm tài nguyên với tập lớn.
- `track_total_hits: 1000`: theo dõi chính xác tới ngưỡng cấu hình; trên ngưỡng, response có thể biểu diễn quan hệ `gte`.

Response có thể chứa:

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

`relation: gte` có nghĩa số hit ít nhất bằng giá trị được báo, không phải tổng chính xác. Nếu UI chỉ cần nút “Tải thêm”, không cần đếm toàn bộ hit. Nếu cần số trang chính xác, phải cân nhắc chi phí của exact total và giới hạn result window.

### 7.5. Tối ưu payload mỗi trang

Một search UI thường chỉ cần một số field để render. Dùng source filtering:

~~~http
GET /products/_search
{
  "size": 20,
  "_source": [
    "product_id",
    "title",
    "price_vnd",
    "thumbnail_url"
  ],
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Các thực hành hữu ích:

- Chọn page size vừa đủ; trang lớn làm tăng payload và thời gian render.
- Chỉ trả field cần thiết bằng `_source` filtering hoặc field retrieval phù hợp.
- Dùng filter cho điều kiện không cần scoring.
- Tắt exact total hits nếu UI không dùng.
- Tránh highlight, aggregation hoặc script sort nặng trên mọi lần bấm trang nếu không cần.
- Đặt timeout và giới hạn concurrency cho search endpoint.
- Theo dõi latency p50/p95/p99, heap, số PIT/scroll context và tỷ lệ request bị hủy.


## 8. Lab REST API: so sánh from/size, search_after và PIT

Lab dùng index mới `pagination_demo`. Thực hiện trên cluster thực hành với quyền tạo index, ghi và search. Nếu index đã tồn tại, chọn tên khác trong toàn bộ ví dụ; không xóa index có dữ liệu thật.

### 8.1. Bước 1 — Tạo mapping

~~~http
PUT /pagination_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "updated_at": { "type": "date" },
      "price_vnd": { "type": "long" },
      "is_active": { "type": "boolean" }
    }
  }
}
~~~

`product_id` là tie-breaker keyword duy nhất; `updated_at` là date để sort; `price_vnd` là field số; `is_active` phục vụ filter.

### 8.2. Bước 2 — Nạp dữ liệu có giá trị sort trùng nhau

~~~http
POST /pagination_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "updated_at": "2026-11-29T10:00:00Z", "price_vnd": 950000, "is_active": true }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "updated_at": "2026-11-29T10:00:00Z", "price_vnd": 1750000, "is_active": true }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee grinder compact", "updated_at": "2026-11-28T09:00:00Z", "price_vnd": 720000, "is_active": true }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee grinder silent", "updated_at": "2026-11-27T09:00:00Z", "price_vnd": 1100000, "is_active": true }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee grinder travel", "updated_at": "2026-11-26T09:00:00Z", "price_vnd": 680000, "is_active": true }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee grinder archived", "updated_at": "2026-11-29T11:00:00Z", "price_vnd": 500000, "is_active": false }
~~~

P-101 và P-102 có cùng `updated_at` để quan sát tie-breaker. P-106 mới nhất nhưng không hoạt động, sẽ bị loại bởi filter.

### 8.3. Bước 3 — Lấy trang đầu bằng from/size

~~~http
GET /pagination_demo/_search
{
  "from": 0,
  "size": 2,
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Với dữ liệu mẫu, P-101 và P-102 nằm trong nhóm có ngày mới nhất; tie-breaker `product_id asc` xác định thứ tự giữa chúng. P-106 không xuất hiện vì filter `is_active=true`.

### 8.4. Bước 4 — Lấy trang thứ hai bằng offset

~~~http
GET /pagination_demo/_search
{
  "from": 2,
  "size": 2,
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Kết quả tiếp tục sau hai hit đầu. Thử thay `from` bằng 4 để lấy batch kế tiếp. Với tập nhỏ này, offset chưa gây vấn đề; mục tiêu là hiểu phép tính vị trí.

### 8.5. Bước 5 — Lấy trang đầu bằng search_after

~~~http
GET /pagination_demo/_search
{
  "size": 2,
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Xem mảng `sort` của hit cuối trong response. Với dữ liệu mẫu, nếu hit cuối là P-102, giá trị có thể là:

~~~json
{
  "sort": [
    "2026-11-29T10:00:00.000Z",
    "P-102"
  ]
}
~~~

Dùng đúng sort values thực tế cho request sau. Ví dụ:

~~~http
GET /pagination_demo/_search
{
  "size": 2,
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ],
  "search_after": [
    "2026-11-29T10:00:00.000Z",
    "P-102"
  ]
}
~~~

Nếu hit cuối trang đầu khác P-102 trong cluster thực tế, thay cả hai phần tử trong mảng bằng giá trị response. Không nhập `from: 2` vào request cursor.

### 8.6. Bước 6 — Mở PIT

~~~http
POST /pagination_demo/_pit?keep_alive=1m
~~~

Lưu ID PIT trả về. Không dùng chuỗi placeholder trong request thật.

### 8.7. Bước 7 — Lấy trang đầu bằng PIT

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" }
  ]
}
~~~

Trong response, kiểm tra mảng `sort` của hit cuối. Khi PIT được dùng, Elasticsearch tự thêm tie-breaker `_shard_doc`; vì vậy mảng có thể chứa hai giá trị dù request chỉ khai báo một trường sort.

### 8.8. Bước 8 — Dùng PIT và search_after để đi tiếp

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "LATEST_PIT_ID",
    "keep_alive": "1m"
  },
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" }
  ],
  "search_after": [
    "2026-11-29T10:00:00.000Z",
    4294967298
  ]
}
~~~

Hai sort values trong ví dụ chỉ minh họa. Hãy thay bằng toàn bộ mảng `sort` từ hit cuối response trang trước, kể cả `_shard_doc`; dùng PIT ID mới nhất nếu response đã trả ID mới. Query và sort phải giữ nguyên.

### 8.9. Bước 9 — Đóng PIT

~~~http
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
~~~

Đóng PIT sau khi hoàn tất. Nếu thử lại lab, mở một PIT mới.

### 8.10. Bước 10 — Thử Scroll cho batch export

~~~http
GET /pagination_demo/_search?scroll=1m
{
  "size": 2,
  "sort": ["_doc"],
  "query": {
    "match_all": {}
  }
}
~~~

Lấy `scroll_id` từ response và tiếp tục:

~~~http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "LATEST_SCROLL_ID"
}
~~~

Lặp lại đến khi không còn hit, sau đó clear scroll:

~~~http
DELETE /_search/scroll
{
  "scroll_id": "LATEST_SCROLL_ID"
}
~~~

Scroll lab đọc cả document, không dùng filter `is_active`; mục tiêu là minh họa cách quét toàn bộ index theo batch. Trong tác vụ thực tế, thêm query/filter phù hợp với phạm vi export.


## 9. Xử lý thay đổi index và vòng đời cursor

### 9.1. Điều gì xảy ra nếu không dùng PIT?

`search_after` không PIT đọc trạng thái index tại từng request. Nếu index refresh giữa hai trang, tập document và sort order có thể thay đổi. Ví dụ:

- Một document mới được thêm với sort value nằm trước cursor: document đó có thể không xuất hiện trong phần còn lại của luồng.
- Một document được cập nhật và chuyển từ sau cursor lên trước cursor: người dùng có thể bỏ sót document.
- Một document được cập nhật và chuyển từ trước cursor xuống sau cursor: document có thể xuất hiện lặp lại.
- Một document bị xóa: tổng số hit và số trang còn lại thay đổi.

Tie-breaker duy nhất giải quyết trường hợp nhiều document có cùng sort value trong một trạng thái index; nó không tạo snapshot khi index thay đổi.

### 9.2. PIT giữ snapshot nhưng không giữ vô thời hạn

PIT cho phép các trang tiếp tục nhìn cùng một trạng thái index trong thời gian PIT còn hiệu lực. Tuy vậy:

- PIT có TTL; hết hạn thì cursor dựa trên PIT đó không còn dùng được.
- Mỗi request nên gia hạn keep_alive đủ để người dùng có thời gian lấy trang tiếp.
- Backend cần xử lý PIT expired bằng cách yêu cầu bắt đầu search session mới.
- PIT giữ tham chiếu tới segment cũ; quá nhiều PIT hoặc TTL quá dài gây áp lực tài nguyên.
- Khi search trả PIT ID mới, backend phải cập nhật ID hiện hành.

Không thể khôi phục snapshot cũ sau khi PIT đã hết hạn. Đừng âm thầm mở PIT mới rồi dùng sort cursor cũ như thể vẫn cùng snapshot.

### 9.3. Cursor hết hạn và query thay đổi

Cursor nên gắn với một search session có hạn. Khi nhận cursor:

1. Xác thực người dùng và tenant.
2. Kiểm tra token có chữ ký hợp lệ và chưa hết hạn.
3. Xác nhận query fingerprint, sort và page size không bị thay đổi.
4. Kiểm tra PIT còn hiệu lực.
5. Dùng sort values đã lưu để gọi trang kế.
6. Lưu PIT ID mới nhất và sort values mới nhất.
7. Trả cursor kế tiếp nếu response còn hit.

Nếu query/filter/sort thay đổi, bắt đầu session mới. Không cố tái sử dụng cursor cũ với query mới vì ranh giới sort có thể không còn ý nghĩa.

### 9.4. Xử lý lỗi trong cursor flow

| Tình huống | Cách xử lý |
|---|---|
| PIT expired hoặc không còn tồn tại | Báo cursor hết hạn, mở search session mới |
| Cursor sai chữ ký hoặc bị sửa | Từ chối request |
| Query fingerprint khác | Từ chối cursor cũ, yêu cầu search mới |
| Không còn hit | Đánh dấu hết trang, đóng PIT |
| Client hủy request | Không tạo cursor mới từ response chưa nhận; PIT sẽ hết hạn hoặc được đóng khi session kết thúc |
| Lỗi tạm thời ở cluster | Retry có kiểm soát với cùng session/cursor khi request chưa tạo kết quả mới; dùng PIT ID mới nhất đã biết |

Với lỗi mạng sau khi backend gửi search nhưng trước khi nhận response, backend có thể không biết PIT ID mới đã được sinh ra hay chưa. Cần quản lý session có thời hạn, giữ ID PIT cuối đã xác nhận và có đường xử lý khi PIT ID cũ không còn hợp lệ. Không nên giữ cursor vô thời hạn để thử lại.

## 10. Lỗi thường gặp và cách chẩn đoán

### 10.1. `Result window is too large`

**Nguyên nhân:** `from + size` vượt `index.max_result_window`.

**Xử lý:** giảm offset/page depth, chuyển sang `search_after` hoặc batch export; chỉ tăng setting sau benchmark và có giới hạn tải.

### 10.2. Trang bị lặp hoặc bỏ sót document

**Nguyên nhân có thể:**

- Sort không có tie-breaker duy nhất.
- Index thay đổi giữa các request mà không dùng PIT.
- Backend dùng sai sort values hoặc lấy cursor từ hit không phải cuối trang.
- Query, filter hoặc sort bị thay đổi giữa các trang.

**Xử lý:** dùng sort ổn định; giữ nguyên query/sort; dùng PIT + `search_after` khi cần snapshot; lưu toàn bộ mảng sort.

### 10.3. `search_after` trả kết quả sai vị trí

Kiểm tra:

- Mảng `search_after` có đủ phần tử không?
- Thứ tự giá trị có khớp với sort definition không?
- Kiểu dữ liệu sort value có được giữ nguyên không?
- Backend có dùng sort values của hit cuối trang trước không?
- Request có thay page size, sort hoặc query không?
- Khi dùng PIT, mảng có chứa giá trị tie-breaker `_shard_doc` không?

Không chuyển số sang chuỗi hoặc ngược lại một cách tùy tiện; giữ đúng JSON type trong sort array.

### 10.4. PIT hết hạn giữa lúc người dùng đọc

**Nguyên nhân:** `keep_alive` quá ngắn, người dùng để trang mở lâu hoặc backend không gia hạn trong request tiếp theo.

**Xử lý:** chọn TTL phù hợp, gia hạn khi có hoạt động, trả lỗi cursor hết hạn rõ ràng và cho người dùng bắt đầu lại. Không cố tiếp tục từ snapshot khác mà không thông báo.

### 10.5. Scroll context bị giữ quá lâu

**Nguyên nhân:** worker quên clear scroll, tạo quá nhiều tác vụ đồng thời hoặc đặt keep-alive quá dài.

**Xử lý:** luôn clear sau khi hoàn tất, giới hạn số scroll context, dùng keep-alive đủ cho batch kế tiếp và theo dõi tác vụ bị bỏ dở.

### 10.6. Tổng số kết quả không chính xác tuyệt đối

Nếu `track_total_hits` dùng ngưỡng hoặc tắt, response có thể không chứa exact count. UI cần hiểu `relation: gte` là “ít nhất bằng”, không hiển thị như tổng chính xác. Nếu không cần số trang, nên dùng “còn kết quả” hoặc nút “Tải thêm” thay vì ép đếm chính xác.

### 10.7. Sort theo field không hỗ trợ

**Nguyên nhân:** sort theo text field đã phân tích, field thiếu doc values hoặc mapping khác nhau giữa các index được search cùng lúc.

**Xử lý:** dùng keyword subfield/numeric/date phù hợp, kiểm tra mapping của mọi index/alias và xác định missing-value policy.


## 11. Bài tập tự kiểm tra

### Bài 1 — Tính offset

Một trang có 25 kết quả. Người dùng muốn xem trang 12, đánh số từ 1.

**Đáp án:** `from = (12 - 1) × 25 = 275`; `size = 25`.

### Bài 2 — Kiểm tra result window

Index giữ mặc định `index.max_result_window = 10000`. Request dùng `from=9980` và `size=30`.

**Câu hỏi:** Request có nằm trong giới hạn không?

**Đáp án:** Không. `from + size = 10010`, vượt giới hạn 10.000. Nên dùng cursor pagination hoặc giảm độ sâu; không tăng setting chỉ để bỏ qua lỗi.

### Bài 3 — Chọn tie-breaker

Bạn sort theo `updated_at desc` nhưng nhiều document có cùng timestamp. Cần bổ sung gì?

**Đáp án:** Một field bất biến, có doc values và duy nhất trên toàn bộ tập kết quả, ví dụ `product_id asc` kiểu keyword. Không dựa vào thứ tự nội bộ không được bảo đảm.

### Bài 4 — Tạo search_after cursor

Trang đầu trả về 20 hit. Hit cuối có mảng sort `["2026-11-28T00:00:00Z", "P-105"]`.

**Câu hỏi:** Giá trị nào cần gửi ở request trang tiếp?

**Đáp án:** Gửi nguyên mảng sort của hit cuối vào `search_after`, giữ nguyên query và sort. Không lấy sort values của hit đầu hoặc tự tính giá trị mới.

### Bài 5 — Khi nào cần PIT?

Index nhận document mới liên tục trong khi người dùng đang duyệt các trang. Bạn muốn các trang thuộc cùng một snapshot.

**Đáp án:** Mở PIT, dùng PIT ID trong mỗi search, kết hợp `search_after` và cập nhật PIT ID mới nhất từ response. Đóng PIT khi hoàn tất hoặc để TTL hết hạn nếu client bỏ dở.

### Bài 6 — Scroll hay search_after?

Một tác vụ nền cần export vài triệu document theo batch. Một UI cần nút “Tải thêm” để duyệt kết quả tìm kiếm.

**Đáp án:** Scroll có thể phù hợp với export batch; PIT + `search_after` phù hợp UI cursor pagination. Không dùng Scroll như page-number API.

### Bài 7 — Total hits

UI chỉ hiển thị 10 kết quả đầu và nút “Tải thêm”, không cần tổng số document.

**Đáp án:** Cân nhắc `track_total_hits: false` để tránh chi phí đếm chính xác. Nếu cần tổng chính xác hoặc tổng số trang, bật exact count có chủ đích và đánh giá latency.

### Bài 8 — Cursor bị thay query

Người dùng đã nhận cursor cho query “coffee grinder”, sau đó sửa từ khóa thành “coffee beans” nhưng client vẫn gửi cursor cũ.

**Đáp án:** Bắt đầu search session mới, mở PIT mới nếu cần và bỏ cursor cũ. Cursor gắn với query/filter/sort ban đầu.

## 12. Checklist triển khai pagination

- [ ] `from/size` chỉ dùng trong phạm vi page depth đã kiểm soát.
- [ ] Đã hiểu và theo dõi `index.max_result_window`.
- [ ] Không tăng result window mà chưa benchmark memory, CPU và concurrency.
- [ ] Query, filter và sort được giữ nguyên giữa các trang.
- [ ] Sort có tie-breaker duy nhất, bất biến và hỗ trợ doc values.
- [ ] `search_after` lấy nguyên sort array từ hit cuối trang trước.
- [ ] Không kết hợp offset lớn với cursor pagination.
- [ ] Dùng PIT khi cần snapshot ổn định qua nhiều request.
- [ ] Cập nhật PIT ID mới nhất và gia hạn `keep_alive` hợp lý.
- [ ] Đóng PIT khi hoàn tất; giới hạn số cursor/session đồng thời.
- [ ] Dùng Scroll cho batch export/scan khi phù hợp và clear sau khi xong.
- [ ] Cursor được ký/mã hóa hoặc xác thực ở backend; ACL/tenant filter vẫn được áp dụng.
- [ ] Xác định UX numbered pages hay next/previous cursor theo nhu cầu.
- [ ] Chỉ đếm exact total hits khi UI thực sự cần.
- [ ] Giới hạn page size và source fields để giảm payload.
- [ ] Kiểm thử document mới, cập nhật, xóa và sort ties giữa các trang.
- [ ] Theo dõi latency p50/p95/p99, heap, PIT/scroll contexts và lỗi cursor.

## 13. Ghi nhớ trọng tâm

`from/size` dễ hiểu và phù hợp cho các trang đầu, nhưng chi phí tăng theo offset vì Elasticsearch phải thu thập và merge nhiều hit đứng trước trang cần trả. `index.max_result_window` mặc định giới hạn `from + size` ở 10.000; tăng setting không giải quyết nguyên nhân chi phí.

`search_after` dùng sort values của hit cuối trang trước để tiếp tục, tránh offset sâu. Muốn cursor ổn định cần sort có tie-breaker; muốn giữ snapshot khi index thay đổi, kết hợp PIT và dùng toàn bộ sort array, kể cả tie-breaker tự động `_shard_doc`. `Scroll` phù hợp cho batch export và xử lý nền.

Chọn cơ chế dựa trên trải nghiệm cần xây: numbered pagination cho trang nông, cursor pagination cho tập lớn, PIT khi cần snapshot ổn định và Scroll cho tác vụ đọc dữ liệu theo batch. Giới hạn total hits và payload theo nhu cầu thật, quản lý TTL/cursor có trách nhiệm và đo hiệu năng trên dữ liệu gần production.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): from/size, search_after và giới hạn phân trang sâu.
- [Elasticsearch — Point in time API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/point-in-time-api): mở, gia hạn và đóng PIT.
- [Elasticsearch — Scroll search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results#scroll-search-results): đọc kết quả theo batch bằng scroll.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): query, sort, from/size, search_after và total hits.
- [Elasticsearch — Index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): cấu hình index và result window.
