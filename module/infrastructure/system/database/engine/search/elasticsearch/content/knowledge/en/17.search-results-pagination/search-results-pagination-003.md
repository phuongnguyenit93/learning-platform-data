# Sắp xếp nhiều trường, missing value và thứ tự ổn định

## 1. Vì sao kết quả tìm kiếm cần thứ tự ổn định?

Một trang danh sách sản phẩm có thể sắp xếp theo giá tăng dần, sau đó theo mức độ phổ biến giảm dần. Nếu hai sản phẩm có cùng giá và cùng popularity, hệ thống cần một quy tắc cuối để quyết định sản phẩm nào đứng trước. Nếu không có tie-breaker, thứ tự giữa các document bằng điểm sort có thể thay đổi giữa các lần tìm kiếm hoặc giữa các trang.

Tương tự, một số document không có ngày xuất bản, giá trị rating hoặc trường popularity. Nếu không quy định cách xử lý giá trị thiếu, kết quả có thể không đúng với kỳ vọng của giao diện hoặc nghiệp vụ. Khi dữ liệu nằm ở nhiều index, một số index còn có thể không có field được dùng để sort hoặc khai báo field với kiểu khác nhau.

Trong Elasticsearch, **sort** là danh sách các tiêu chí được áp dụng theo thứ tự ưu tiên. **Missing value** là giá trị không có để so sánh trong một field. **Thứ tự ổn định** yêu cầu có cách phân định thứ tự nhất quán giữa các document, đặc biệt khi phân trang.

Bài thuộc chương **Kết quả và phân trang** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối mapping, doc values, Query DSL, relevance score, shard, deep pagination và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Sắp xếp kết quả theo nhiều field và hiểu thứ tự ưu tiên của từng khóa.
2. Chọn asc/desc và xử lý field thiếu bằng _first, _last hoặc giá trị thay thế.
3. Dùng mode cho field có nhiều giá trị và nested sort cho object lồng nhau.
4. Sắp xếp trên keyword/numeric/date field đúng kiểu mapping.
5. Xử lý field không được map hoặc có kiểu khác nhau khi tìm trên nhiều index.
6. Tạo tie-breaker duy nhất để kết quả không bị đảo thứ tự tùy ý.
7. Phân biệt phân trang nông bằng from/size với phân trang sâu bằng search_after.
8. Dùng Point in Time (PIT) kết hợp search_after để duyệt một snapshot ổn định.
9. Kiểm thử sort values, missing values và tính nhất quán qua nhiều trang.

**Nguyên tắc cốt lõi:** mỗi sort key giải quyết một tiêu chí; khóa cuối cùng cần phân định các document còn hòa điểm. Khi phải duyệt nhiều trang trên index đang thay đổi, dùng PIT để giữ snapshot và truyền nguyên sort values của hit cuối sang request tiếp theo.

## 2. Sắp xếp nhiều trường

### 2.1. Cấu trúc sort

Một search request có thể có mảng sort:

~~~json
{
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  },
  "sort": [
    { "price_minor": "asc" },
    { "popularity": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Elasticsearch áp dụng sort theo **thứ tự từ trái sang phải**:

1. So sánh price_minor tăng dần.
2. Nếu hai document cùng giá, so sánh popularity giảm dần.
3. Nếu cả giá và popularity đều bằng nhau, so sánh product_id tăng dần.

Sort thứ hai chỉ có ý nghĩa khi sort thứ nhất hòa; sort thứ ba chỉ được dùng khi cả hai khóa trước đó hòa.

Ví dụ:

| Document | price_minor | popularity | product_id |
|---|---:|---:|---|
| A | 500000 | 20 | p-003 |
| B | 500000 | 80 | p-002 |
| C | 500000 | 80 | p-005 |
| D | 700000 | 99 | p-001 |

Với sort price_minor asc, popularity desc, product_id asc, thứ tự là **B → C → A → D**.

### 2.2. Mỗi field có thể có hướng riêng

~~~json
{
  "sort": [
    { "created_at": { "order": "desc" } },
    { "price_minor": { "order": "asc" } },
    { "product_id": { "order": "asc" } }
  ]
}
~~~

- Ngày mới nhất trước.
- Trong cùng thời điểm, giá thấp hơn trước.
- Nếu vẫn hòa, product ID tăng dần.

Nếu không chỉ định order, hướng mặc định của field sort thường là asc; tuy nhiên nên khai báo rõ để query dễ đọc và tránh phụ thuộc vào suy đoán của người bảo trì.

### 2.3. Sort theo relevance score

Khi search full-text, có thể sort theo _score:

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Điểm liên quan cao nhất được ưu tiên. Nếu nhiều document có cùng _score, created_at quyết định tiếp; nếu ngày cũng trùng, product_id làm tie-breaker.

Khi khai báo một sort theo field khác mà không có _score, Elasticsearch không cần xếp hạng theo relevance score như truy vấn full-text thông thường. Nếu sản phẩm cần relevance đứng đầu rồi mới xét độ mới/giá, phải đưa _score vào danh sách sort.

### 2.4. Sort key phải có kiểu dữ liệu phù hợp

| Mục tiêu | Mapping thường dùng | Ví dụ |
|---|---|---|
| Giá, số lượng | long, integer, scaled_float | price_minor |
| Thời điểm | date, date_nanos | created_at |
| Nhãn, mã, tên chuẩn hóa | keyword | product_id, brand |
| Full-text | text kèm keyword subfield | title và title.raw |
| Điểm relevance | _score | Điểm từ query |

Không sort trực tiếp trên field text theo mặc định vì text field không có doc values. Cách thông dụng là tạo multi-field keyword:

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
      }
    }
  }
}
~~~

Sau đó sort theo title.raw:

~~~json
{
  "sort": [
    { "title.raw": { "order": "asc" } }
  ]
}
~~~

Không bật fielddata trên text chỉ để sort nếu chưa đánh giá heap; fielddata có thể tiêu tốn bộ nhớ đáng kể. Keyword subfield thường là lựa chọn phù hợp hơn cho sort và aggregation.

## 3. Missing value: field không có giá trị

### 3.1. Điều gì được xem là missing?

Một field có thể không có giá trị vì:

- Document không gửi field đó.
- Giá trị JSON là null và mapping không cấu hình null_value.
- Field không được index do ignore_above, ignore_malformed hoặc cấu hình liên quan.
- Một index trong tập index tìm kiếm không có mapping cho field đó.
- Một nested object phù hợp với nested filter không tồn tại.

**Chuỗi rỗng, số 0 và boolean false là các giá trị có thật**, không tự động tương đương missing. Ví dụ popularity: 0 vẫn có thể sort như một giá trị numeric bình thường.

Nếu mapping đặt null_value, giá trị null tường minh có thể được thay bằng giá trị cấu hình khi index; field bị bỏ hẳn vẫn là missing. Cần phân biệt hai trường hợp này khi thiết kế sort.

### 3.2. Dùng _last và _first

Ví dụ giá tăng dần, sản phẩm không có giá xếp cuối:

~~~json
{
  "sort": [
    {
      "price_minor": {
        "order": "asc",
        "missing": "_last"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

Để sản phẩm thiếu ngày đứng đầu:

~~~json
{
  "sort": [
    {
      "published_at": {
        "order": "desc",
        "missing": "_first"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

_first và _last chỉ định vị trí của missing value một cách rõ ràng. Chúng vẫn có ý nghĩa tương ứng khi đổi hướng asc hoặc desc; _last luôn đưa missing xuống cuối theo khóa đó.

**Nên khai báo missing tường minh** cho những field có thể thiếu và có ý nghĩa hiển thị. Không để thứ tự thiếu giá trị phụ thuộc vào giả định không được ghi thành hợp đồng API.

### 3.3. Thay missing bằng giá trị tùy chỉnh

Có thể truyền một giá trị cùng kiểu với field:

~~~json
{
  "sort": [
    {
      "price_minor": {
        "order": "asc",
        "missing": 999999999
      }
    }
  ]
}
~~~

Với keyword field, giá trị missing phải là chuỗi tương thích:

~~~json
{
  "sort": [
    {
      "brand": {
        "order": "asc",
        "missing": "zzzz"
      }
    }
  ]
}
~~~

Giá trị thay thế được dùng như một sort value thực. Vì vậy, nó có thể va chạm với dữ liệu thật hoặc không nằm ở vị trí mong muốn nếu hướng sort thay đổi. _last thường rõ nghĩa hơn khi yêu cầu chỉ là “đưa document thiếu xuống cuối”.

Nếu dùng sentinel như 999999999, hãy xác nhận miền dữ liệu không thể chứa giá trị đó và ghi rõ hợp đồng trong API.

### 3.4. Missing và ignore_above

Với keyword subfield có ignore_above, chuỗi vượt giới hạn có thể không được index vào subfield đó. Khi sort theo subfield, document có thể được xem như không có giá trị cho khóa sort đó dù _source vẫn chứa title.

Ví dụ:

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
~~~

Nếu title dài hơn giới hạn, title.raw không có term để sort. Dùng missing: "_last" nếu muốn những document đó ở cuối, hoặc thiết kế field sort riêng có độ dài/chuẩn hóa phù hợp.

## 4. Sort trên field có nhiều giá trị

Một document có thể chứa nhiều giá trị trong cùng field:

~~~json
{
  "product_id": "p-101",
  "price_history": [1200000, 1100000, 1250000],
  "tags": ["audio", "bluetooth", "sale"]
}
~~~

Với field multi-valued, Elasticsearch cần một giá trị đại diện để sort. Thuộc tính mode chọn cách tổng hợp các giá trị:

| Mode | Ý nghĩa | Phù hợp với |
|---|---|---|
| min | Giá trị nhỏ nhất | Giá thấp nhất, ngày sớm nhất |
| max | Giá trị lớn nhất | Giá cao nhất, ngày mới nhất |
| sum | Tổng các giá trị | Tổng số lượng/điểm khi có ý nghĩa |
| avg | Trung bình | Điểm trung bình, số đo |
| median | Trung vị | Dữ liệu có outlier, khi kiểu field hỗ trợ |

Ví dụ sort theo giá thấp nhất trong mảng:

~~~json
{
  "sort": [
    {
      "price_history": {
        "order": "asc",
        "mode": "min"
      }
    }
  ]
}
~~~

Nếu không chỉ định mode, Elasticsearch thường dùng min cho ascending và max cho descending. Hãy khai báo mode khi quy tắc nghiệp vụ cần rõ ràng, thay vì dựa vào default.

Không phải mọi mode đều phù hợp với mọi kiểu field. sum, avg, median có ý nghĩa với numeric values; với keyword, chủ yếu dùng min/max theo thứ tự term.

## 5. Nested sort cho object lồng nhau

### 5.1. Vì sao nested object cần cấu hình riêng?

Giả sử một sản phẩm có nhiều offer từ nhiều nhà bán:

~~~json
{
  "product_id": "p-101",
  "offers": [
    { "seller": "A", "price_minor": 1200000, "active": true },
    { "seller": "B", "price_minor": 1100000, "active": false },
    { "seller": "C", "price_minor": 1250000, "active": true }
  ]
}
~~~

Nếu offers được mapping kiểu nested, sort theo offers.price_minor cần xác định:

- Nested path nào cung cấp giá trị.
- Có filter nested nào loại offer không phù hợp không.
- Dùng giá thấp nhất, cao nhất hay cách tổng hợp nào.

Mapping:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "price_minor": { "type": "long" },
          "active": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

### 5.2. Sort theo offer đang hoạt động rẻ nhất

~~~json
{
  "sort": [
    {
      "offers.price_minor": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": {
              "offers.active": true
            }
          }
        }
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

Nested filter chỉ lấy offer có active=true; mode: min chọn giá thấp nhất trong các offer đó. Nếu một sản phẩm không có offer active phù hợp, giá trị sort có thể là missing; kết hợp missing: "_last" nếu cần quy định rõ vị trí.

Đừng nhầm object thường với nested. Nếu mapping là object thường, các giá trị mảng được flatten theo cách khác và không thể dùng nested sort path như trên. Mapping phải được xác định trước khi index dữ liệu.

## 6. Sort trên nhiều index

Khi search alias hoặc wildcard trỏ tới nhiều index, có thể gặp hai tình huống.

### 6.1. Field không được map ở một số index

Ví dụ index mới có published_at, index cũ chưa có field đó. Dùng unmapped_type để chỉ định kiểu sort cho index không có mapping:

~~~json
{
  "sort": [
    {
      "published_at": {
        "order": "desc",
        "unmapped_type": "date",
        "missing": "_last"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

unmapped_type giúp query không thất bại chỉ vì một index không có field. Nó không sửa mapping và không chuyển đổi một field đã map sai kiểu.

### 6.2. Field có kiểu khác nhau giữa các index

Nếu cùng tên field là date ở index này nhưng date_nanos ở index khác, có thể dùng numeric_type để chuẩn hóa kiểu sort trong các trường hợp được hỗ trợ:

~~~json
{
  "sort": [
    {
      "event_time": {
        "order": "desc",
        "numeric_type": "date_nanos",
        "format": "strict_date_optional_time_nanos"
      }
    }
  ]
}
~~~

Khi chuyển giữa date và date_nanos, cần kiểm tra độ chính xác và giá trị sort trả về. Nếu client dùng search_after, truyền lại chính xác sort values do Elasticsearch trả về; không tự làm tròn timestamp.

Với các kiểu numeric khác nhau, chọn numeric_type tương thích nếu API hỗ trợ và kiểm tra miền giá trị. Giải pháp dài hạn tốt hơn là **đồng nhất mapping giữa các index** qua index template và quy trình rollover/migration.

### 6.3. unmapped_type và numeric_type khác nhau

| Thuộc tính | Giải quyết tình huống | Không giải quyết |
|---|---|---|
| unmapped_type | Field không tồn tại trong mapping của một index | Field tồn tại nhưng mapping sai kiểu |
| numeric_type | Chuẩn hóa một số kiểu numeric/date khi sort trên nhiều index | Không thay thế schema governance |
| missing | Xác định vị trí document thiếu giá trị | Không sửa dữ liệu hoặc mapping |

Đừng dùng unmapped_type để che giấu việc index mới và cũ đang có schema không nhất quán nếu hệ thống có thể sửa index template và reindex.

## 7. Tie-breaker: khóa cuối để thứ tự có tính xác định

### 7.1. Tại sao sort nhiều field vẫn có thể chưa đủ?

Nếu sort chỉ theo giá và ngày:

~~~json
{
  "sort": [
    { "price_minor": "asc" },
    { "created_at": "desc" }
  ]
}
~~~

Hai document có cùng giá và cùng ngày vẫn hòa. Elasticsearch không bảo đảm một thứ tự nghiệp vụ ổn định giữa các document hòa tất cả sort keys.

Giải pháp là thêm một field có giá trị duy nhất và ổn định:

~~~json
{
  "sort": [
    { "price_minor": "asc" },
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

product_id nên là keyword có doc values và duy nhất trong toàn bộ tập kết quả. Nếu tìm trên nhiều index mà ID chỉ duy nhất bên trong từng index, hãy dùng khóa kết hợp như catalog_id hoặc index_key + document_id để bảo đảm duy nhất toàn cục.

### 7.2. Không sort trực tiếp theo _id

Field _id được Elasticsearch lưu để định danh document nhưng không phải field doc values thông thường để sort. Hãy copy khóa nghiệp vụ sang field keyword riêng, ví dụ product_id, khi index document.

Ví dụ:

~~~json
{
  "product_id": "catalog-a:p-101",
  "title": "Tai nghe Bluetooth"
}
~~~

Field này vừa có thể sort vừa có thể dùng làm tie-breaker.

### 7.3. Tie-breaker cần ổn định theo thời gian

Một tie-breaker tốt phải:

- Không thay đổi sau mỗi lần cập nhật document.
- Duy nhất trong phạm vi toàn bộ tập kết quả.
- Có mapping keyword/numeric phù hợp để sort.
- Không được tái sử dụng cho document khác trong khi phiên tìm kiếm cũ còn hiệu lực.

Tie-breaker tạo thứ tự xác định khi các khóa trước hòa. Tuy nhiên, nếu index thay đổi giữa các request phân trang, chỉ tie-breaker thôi **không tạo snapshot nhất quán**. Để giữ cùng một tập dữ liệu, kết hợp PIT với search_after.

## 8. Phân trang: from/size và search_after

### 8.1. Phân trang nông với from/size

Ví dụ trang 3, mỗi trang 20 kết quả:

~~~json
{
  "from": 40,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

Cách này đơn giản cho các trang đầu. Tuy nhiên, mỗi shard phải giữ và xử lý các hit cần thiết cho from + size, nên chi phí tăng khi offset sâu.

Elasticsearch mặc định giới hạn from + size bằng index.max_result_window, thường là 10.000. Tăng giới hạn không phải cách tối ưu deep pagination vì có thể tăng memory và CPU trên shard/coordinating node.

### 8.2. Vì sao from/size có thể trùng hoặc bỏ sót?

Giả sử trang 1 đã trả 20 document. Trước khi client gọi trang 2, một document mới được index hoặc một document cũ được cập nhật khiến thứ tự thay đổi. Các hit dịch chuyển vị trí:

- Document đã thấy có thể xuất hiện lại ở trang 2.
- Document chưa thấy có thể bị đẩy qua vị trí khác và bị bỏ sót.
- Score hoặc sort field thay đổi có thể làm thứ tự không còn giống lần gọi trước.

Một tie-breaker xử lý các trường hợp hòa sort keys trên cùng trạng thái dữ liệu, nhưng không ngăn index thay đổi. Cần snapshot nếu ứng dụng muốn duyệt một tập kết quả nhất quán.

### 8.3. search_after dùng sort values của hit cuối

search_after không dùng số trang. Client lấy mảng sort của hit cuối trang hiện tại rồi gửi nguyên mảng đó trong request tiếp theo.

Trang đầu:

~~~json
{
  "size": 2,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

Giả sử hit cuối trang đầu trả:

~~~json
{
  "_id": "p-002",
  "sort": [100000, "p-002"]
}
~~~

Trang kế:

~~~json
{
  "size": 2,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ],
  "search_after": [100000, "p-002"]
}
~~~

Giá trị search_after phải tương ứng đúng thứ tự và kiểu của các sort fields. Không tự chuyển chuỗi thành số, không bỏ giá trị null, không chỉ truyền một phần mảng. Nếu sort có _score, ngày hoặc nhiều field, phải giữ đầy đủ từng giá trị.

### 8.4. search_after không tự tạo snapshot

Nếu index tiếp tục thay đổi giữa trang 1 và trang 2, search_after không đảm bảo tập kết quả cố định. Nó chỉ xác định vị trí tiếp tục dựa trên sort values.

Để có snapshot nhất quán, dùng **Point in Time (PIT)** cùng search_after.

## 9. PIT + search_after cho deep pagination ổn định

### 9.1. PIT là gì?

PIT giữ một góc nhìn nhất quán của index trong một khoảng thời gian. Các request search tiếp theo dùng cùng PIT ID để nhìn thấy cùng trạng thái dữ liệu, ngay cả khi index tiếp tục nhận ghi mới.

PIT không phải transaction lâu dài và không nên giữ mở vô hạn. keep_alive là thời gian PIT cần được giữ sau request; ứng dụng có thể gia hạn trong các trang tiếp theo. Khi kết thúc duyệt, đóng PIT để giải phóng tài nguyên.

### 9.2. Mở PIT

~~~http
POST /products/_pit?keep_alive=1m
~~~

Response trả về PIT ID. Trong ví dụ sau, thay PIT_ID_FROM_RESPONSE bằng ID thật.

### 9.3. Trang đầu với PIT

Khi search bằng PIT, gửi request tới /_search và không chỉ định index trong URL:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

PIT search có tie-breaker nội bộ _shard_doc được thêm tự động nếu request không khai báo nó. Đây là giá trị duy nhất cho document trong phạm vi PIT, giúp thứ tự phân trang nhất quán và có chi phí thấp. Nếu cần thứ tự nghiệp vụ có thể tái hiện ngoài PIT, vẫn nên có field unique riêng như product_id.

### 9.4. Trang tiếp theo

Lấy mảng sort của hit cuối từ response trước. Ví dụ giả định:

~~~json
{
  "_id": "p-002",
  "sort": [100000, "p-002", 4294967298]
}
~~~

Trong ví dụ PIT, phần tử cuối là _shard_doc được Elasticsearch thêm vào. Gửi lại **toàn bộ mảng**:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ],
  "search_after": [100000, "p-002", 4294967298]
}
~~~

Không tự tạo hoặc tăng _shard_doc; hãy sao chép nguyên sort array. Nếu response trả PIT ID mới, dùng ID mới nhất cho request tiếp theo.

### 9.5. Đóng PIT

Khi duyệt xong:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "LATEST_PIT_ID"
}
~~~

Đóng PIT sớm giúp giải phóng tài nguyên giữ snapshot. Nếu client bị lỗi giữa chừng, PIT sẽ hết hạn theo keep_alive, nhưng ứng dụng vẫn nên có cleanup rõ ràng.

### 9.6. Sort ổn định khi có _score

Ví dụ lexical search theo relevance, sau đó mới đến ngày và ID:

~~~json
{
  "size": 20,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "created_at": "desc", "missing": "_last" },
    { "product_id": "asc" }
  ]
}
~~~

Nếu nhiều document cùng _score và ngày, product ID phân định. PIT còn cung cấp _shard_doc nội bộ để xử lý trường hợp các sort key đã khai báo vẫn hòa.

Lưu ý: sort theo _score có thể yêu cầu tính score cho candidate; nếu chỉ sort theo field nghiệp vụ, có thể cân nhắc track_scores: false khi không cần score trả về. Đo trên query thực tế thay vì bật mọi tùy chọn mặc định.

## 10. Quy tắc sort quan trọng trong thực tế

### 10.1. track_scores

Khi sort theo field, Elasticsearch không nhất thiết cần tính và trả _score. Nếu response cần score dù sort theo field, có thể bật track_scores: true. Nếu không cần score, tránh yêu cầu tính điểm không cần thiết.

### 10.2. track_total_hits

track_total_hits điều khiển mức độ đếm tổng số hit chính xác. Nó không làm sort trở nên ổn định và không thay thế PIT. Với giao diện chỉ cần “còn kết quả tiếp theo không”, có thể dùng cách lấy thêm một hit hoặc cấu hình đếm phù hợp thay vì luôn yêu cầu exact total trên index lớn.

### 10.3. search_after và sort array phải giống nhau

Mỗi request trong cùng một phiên search_after cần giữ:

- Cùng query logic.
- Cùng sort fields và directions.
- Cùng missing policy.
- Cùng mode, nested, numeric_type và format liên quan.
- Cùng PIT snapshot nếu cần consistency.
- Cùng các tham số ảnh hưởng score như now_millis trong script scoring.

Nếu đổi sort giữa các trang, search_after cũ không còn biểu diễn đúng vị trí tiếp tục.

### 10.4. Không dùng _doc làm sort nghiệp vụ

_doc là thứ tự nội bộ hữu ích trong một số tác vụ như scroll tối ưu throughput, nhưng không biểu diễn thứ tự nghiệp vụ ổn định. Dùng field sort rõ ràng và tie-breaker cho giao diện phân trang.

## 11. REST lab: sort nhiều field, missing value và PIT

Lab dùng index riêng, document giả và REST API. Cần endpoint HTTPS cùng API key có quyền tạo index, index document, search, mở/đóng PIT và đọc mapping.

### 11.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_sort_003"
~~~

Không ghi API key thật vào Git, URL hoặc log. Nếu index cùng tên đã tồn tại, chọn tên lab khác thay vì xóa dữ liệu không rõ nguồn gốc.

### 11.2. Tạo mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword" }
          }
        },
        "price_minor": { "type": "long" },
        "created_at": { "type": "date" },
        "popularity": { "type": "long" },
        "rating": { "type": "scaled_float", "scaling_factor": 100 },
        "tags": { "type": "keyword" },
        "offers": {
          "type": "nested",
          "properties": {
            "seller": { "type": "keyword" },
            "price_minor": { "type": "long" },
            "active": { "type": "boolean" }
          }
        }
      }
    }
  }'
~~~

### 11.3. Index document có và không có field

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-001?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-001",
    "title": "Tai nghe có dây",
    "price_minor": 500000,
    "created_at": "2026-11-20T10:00:00Z",
    "popularity": 10,
    "rating": 4.5,
    "tags": ["audio", "wired"],
    "offers": [
      { "seller": "A", "price_minor": 520000, "active": true },
      { "seller": "B", "price_minor": 490000, "active": false }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-002?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-002",
    "title": "Tai nghe Bluetooth cao cấp",
    "price_minor": 500000,
    "created_at": "2026-11-22T10:00:00Z",
    "popularity": 80,
    "rating": 4.8,
    "tags": ["audio", "bluetooth"],
    "offers": [
      { "seller": "A", "price_minor": 510000, "active": true },
      { "seller": "C", "price_minor": 505000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-003?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-003",
    "title": "Tai nghe thể thao",
    "price_minor": 500000,
    "popularity": 30,
    "rating": 4.2,
    "tags": ["audio", "sport"],
    "offers": []
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-004?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-004",
    "title": "Loa Bluetooth mini",
    "price_minor": 300000,
    "created_at": "2026-11-21T10:00:00Z",
    "rating": 4.9,
    "tags": ["audio", "portable"],
    "offers": [
      { "seller": "A", "price_minor": 310000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-005?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-005",
    "title": "Tai nghe gaming",
    "price_minor": 700000,
    "created_at": "2026-11-21T10:00:00Z",
    "popularity": 20,
    "rating": 4.6,
    "tags": ["audio", "gaming"],
    "offers": [
      { "seller": "D", "price_minor": 690000, "active": false }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-006?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-006",
    "title": "Tai nghe Bluetooth phiên bản khác",
    "price_minor": 500000,
    "created_at": "2026-11-22T10:00:00Z",
    "popularity": 80,
    "rating": 4.7,
    "tags": ["audio", "bluetooth"],
    "offers": [
      { "seller": "E", "price_minor": 515000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu tất cả thao tác thành công, _count dự kiến là **6**. Document p-003 thiếu created_at; p-004 thiếu popularity; p-002 và p-006 có cùng giá, ngày và popularity để kiểm tra tie-breaker.

### 11.4. Sort giá tăng, ngày mới trước, ID tăng

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": { "order": "asc" } },
      {
        "created_at": {
          "order": "desc",
          "missing": "_last"
        }
      },
      { "product_id": { "order": "asc" } }
    ],
    "_source": ["product_id", "price_minor", "created_at"],
    "size": 10
  }'
~~~

Thứ tự kỳ vọng:

1. **p-004** — giá 300.000.
2. **p-002** — giá 500.000, ngày 22/11, product ID nhỏ hơn.
3. **p-006** — giá 500.000, ngày 22/11, product ID lớn hơn.
4. **p-001** — giá 500.000, ngày 20/11.
5. **p-003** — giá 500.000, thiếu ngày nên đứng cuối trong nhóm giá này.
6. **p-005** — giá 700.000.

Ví dụ này minh họa thứ tự ưu tiên: giá quyết định trước, ngày chỉ so sánh khi giá bằng nhau, ID giải quyết trường hợp hai khóa đầu đều bằng nhau.

### 11.5. Missing popularity xuống cuối

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      {
        "popularity": {
          "order": "desc",
          "missing": "_last"
        }
      },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "popularity"],
    "size": 10
  }'
~~~

p-004 không có popularity nên đứng cuối. Các document khác được xếp theo popularity giảm dần; nếu trùng popularity, product_id tăng dần.

### 11.6. Sort theo title keyword

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "title.raw": { "order": "asc" } },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Sort trên title.raw theo thứ tự term keyword. Đây không phải relevance ranking và không phải thứ tự ngôn ngữ tự nhiên theo locale. Nếu sản phẩm yêu cầu collation theo ngôn ngữ, cần giải pháp sort/collation phù hợp thay vì mặc định cho rằng keyword sort giống cách con người sắp xếp từ.

### 11.7. Sort theo offer active rẻ nhất

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      {
        "offers.price_minor": {
          "order": "asc",
          "mode": "min",
          "missing": "_last",
          "nested": {
            "path": "offers",
            "filter": {
              "term": {
                "offers.active": true
              }
            }
          }
        }
      },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "offers"],
    "size": 10
  }'
~~~

Nested sort chỉ xét offer active. p-003 không có offer; p-005 chỉ có offer inactive nên không có giá trị sort phù hợp. Hai document này được đưa xuống cuối theo missing: _last; ID phân định nếu cùng missing.

### 11.8. Phân trang nông bằng from/size

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "from": 0,
    "size": 2,
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

Đổi from thành 2 để lấy trang kế tiếp trong lab tĩnh. Trong index đang thay đổi, hai request riêng vẫn có thể nhìn thấy trạng thái khác nhau.

### 11.9. PIT + search_after qua REST API

Mở PIT:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_pit?keep_alive=1m" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Copy id từ response vào biến:

~~~bash
export PIT_ID="PIT_ID_FROM_RESPONSE"
~~~

Request trang đầu:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 2,
    "pit": {
      "id": "'"$PIT_ID"'",
      "keep_alive": "1m"
    },
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

Lấy nguyên mảng sort của hit cuối response. Ví dụ minh họa:

~~~json
{
  "_id": "p-002",
  "sort": [500000, "p-002", 4294967298]
}
~~~

Dùng toàn bộ mảng này trong request tiếp theo:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 2,
    "pit": {
      "id": "'"$PIT_ID"'",
      "keep_alive": "1m"
    },
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ],
    "search_after": [500000, "p-002", 4294967298]
  }'
~~~

Giá trị _shard_doc trong ví dụ chỉ minh họa; không tự tạo số này. Sao chép mảng sort thật từ hit cuối. Nếu Elasticsearch trả PIT ID mới, dùng ID mới nhất cho request tiếp theo.

Đóng PIT khi hoàn tất:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_pit" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"id":"'"$PIT_ID"'"}'
~~~

PIT giữ tài nguyên snapshot trong cluster. Không mở nhiều PIT lâu hơn nhu cầu; đóng ngay khi client hoàn thành hoặc hủy quá trình duyệt.

## 12. Tích hợp Java và Spring Data Elasticsearch

### 12.1. Sort nhiều field trong Java

Trong Java, mỗi sort option tương ứng một khóa trong danh sách, giữ đúng thứ tự. Với Elasticsearch Java API Client, request có thể được xây bằng các sort options theo version client đang dùng. Pseudocode:

~~~java
var request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q.matchAll(m -> m))
    .sort(so -> so.field(f -> f
        .field("price_minor")
        .order(SortOrder.Asc)
    ))
    .sort(so -> so.field(f -> f
        .field("created_at")
        .order(SortOrder.Desc)
        .missing("_last")
    ))
    .sort(so -> so.field(f -> f
        .field("product_id")
        .order(SortOrder.Asc)
    ))
);
~~~

Đây là ví dụ định hướng; builder overload có thể khác theo version Java API Client. Điểm cần giữ là thứ tự các sort clause và cách biểu diễn missing.

### 12.2. search_after trong ứng dụng

Luồng ứng dụng:

1. Mở PIT và giữ PIT ID ở server-side pagination context.
2. Gửi request search với query/sort cố định.
3. Trả kết quả và cursor được tạo từ sort values của hit cuối.
4. Request tiếp theo gửi lại PIT ID và cursor.
5. Gia hạn keep_alive khi cần và cập nhật PIT ID mới nhất.
6. Đóng PIT khi kết thúc hoặc hết phiên.

Không tin cursor tùy ý từ client nếu nó cho phép sửa sort values, PIT ID hoặc query filters. Có thể mã hóa/ký cursor để bảo đảm tính toàn vẹn và gắn nó với user/tenant/session.

### 12.3. Spring Data Elasticsearch

Spring Data có abstraction cho Sort, Pageable và SearchHits, nhưng hỗ trợ PIT/search_after phụ thuộc phiên bản. Khi cần deep pagination ổn định, có thể dùng Elasticsearch Java API Client trực tiếp ở tầng repository adapter hoặc native query API được phiên bản Spring Data hỗ trợ.

Hãy kiểm tra request JSON thực tế được gửi, đặc biệt:

- Thứ tự sort fields.
- Missing policy.
- Sort values trong response.
- PIT ID và keep_alive.
- search_after array.
- Tie-breaker và filter tenant.
- Precision của date/date_nanos.

Đừng giả định Pageable với PageRequest.of(page, size) sẽ tự chuyển thành PIT + search_after. Offset pagination và cursor pagination là hai cơ chế khác nhau.

## 13. Hiệu năng và vận hành

### 13.1. Ưu tiên field có doc values

Sort thường đọc doc values. Numeric, date và keyword fields thường bật doc values mặc định. Tắt doc values để giảm dung lượng index có thể khiến field không dùng được cho sort/aggregation thông thường.

Không sort theo text field bằng fielddata nếu keyword multi-field có thể giải quyết. Fielddata có thể nạp dữ liệu lớn lên heap.

### 13.2. Giữ số sort keys vừa đủ

Mỗi sort key thêm công việc so sánh và yêu cầu field value. Dùng đúng các khóa cần cho UX:

- Một khóa chính để đáp ứng yêu cầu sắp xếp.
- Một hoặc hai khóa phụ nếu có quy tắc nghiệp vụ.
- Một tie-breaker cuối cùng.

Tránh thêm nhiều sort key tùy tiện vì chúng làm API phức tạp và tăng chi phí.

### 13.3. Index sorting

Elasticsearch hỗ trợ index sorting cấu hình khi tạo index. Nếu workload thường xuyên sort theo cùng một thứ tự, index sort có thể giúp một số truy vấn top-N dừng sớm hơn hoặc giảm công việc sort.

Tuy nhiên:

- Index sorting phải được thiết lập khi tạo index; không phải thay đổi tùy ý sau khi đã có dữ liệu.
- Nó làm tăng chi phí indexing/flush và có thể ảnh hưởng throughput ghi.
- Cấu hình sort của query cần tương thích với index sort để tận dụng tối đa.
- Phải benchmark trên workload đọc/ghi thực tế.

Không bật index sorting chỉ vì một endpoint có nhiều sort options khác nhau.

### 13.4. Deep pagination và giới hạn result window

Dùng from/size cho trang đầu và các trang nông. Với deep pagination, ưu tiên search_after; nếu cần snapshot nhất quán, kết hợp PIT.

Không tăng index.max_result_window lên rất lớn như cách mặc định xử lý deep pagination. Điều đó có thể làm mỗi shard cần giữ nhiều kết quả hơn và tăng memory/CPU.

### 13.5. Theo dõi shard và query latency

Một sort có thể chậm nếu field có cardinality lớn, dữ liệu nằm trên nhiều shard hoặc query candidate rộng. Theo dõi:

- Search latency p50/p95/p99.
- Shard-level query time.
- Heap và GC.
- Số hit cần sort/candidate count.
- Tỷ lệ request deep pagination.
- PIT đang mở và thời gian sống.
- Tỷ lệ lỗi cursor/search_after.
- Tải đọc khi indexing/merge diễn ra.

Nếu cùng một sort query chậm trên một shard, kiểm tra phân bố dữ liệu, mapping và shard skew trước khi tăng số shard.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Sort trên text báo lỗi | Field không có doc values | Dùng keyword subfield |
| Document thiếu giá đứng đầu ngoài ý muốn | Missing policy không rõ | Khai báo missing: _last hoặc _first |
| Hai document đảo vị trí giữa lần gọi | Sort keys hòa, không có tie-breaker | Thêm field unique ổn định |
| Trùng/bỏ sót kết quả giữa trang | Index thay đổi giữa các request | PIT + search_after |
| search_after trả kết quả lặp | Sort array thiếu/sai thứ tự hoặc query thay đổi | Copy nguyên sort values và giữ query/sort cố định |
| Search trên nhiều index báo unmapped field | Một số index thiếu field | Dùng unmapped_type và chuẩn hóa schema |
| Search nhiều index lỗi kiểu date | date/date_nanos không đồng nhất | Dùng numeric_type nếu phù hợp; sửa template |
| Nested sort không đúng offer | Thiếu nested path/filter | Khai báo nested sort và filter |
| Giá multi-value sort sai | Dùng mode không đúng nghiệp vụ | Chọn min/max/sum/avg phù hợp |
| Sort title dài thành missing | Keyword subfield bị ignore_above | Điều chỉnh mapping hoặc field sort riêng |
| Trang sâu rất chậm | Offset from/size lớn | Chuyển sang search_after |
| PIT hết hạn giữa phiên | keep_alive quá ngắn hoặc client không gia hạn | Gia hạn đúng hạn, xử lý cursor expired |
| Cursor lỗi khi đổi sort | sort values không còn khớp query | Tạo phiên pagination mới |
| Sort theo score không ổn định | Score trùng và không có tie-breaker | Thêm field phụ và dùng PIT khi duyệt sâu |

### 14.1. Trình tự chẩn đoán

1. Đọc mapping để xác nhận sort field có đúng kiểu và doc values.
2. Kiểm tra document có field thật hay đang missing/ignore_above.
3. Chạy query với một sort key, sau đó thêm từng khóa.
4. Xác minh thứ tự ưu tiên và missing policy.
5. Thêm tie-breaker unique và kiểm tra sort array trả về.
6. Nếu phân trang sâu, chuyển sang PIT + search_after.
7. Nếu nhiều index, kiểm tra unmapped_type/numeric_type và mapping consistency.
8. Dùng Profile API khi cần chẩn đoán, sau đó benchmark lại không bật profile.

## 15. Bài tập tự kiểm tra

1. Với sort price asc, popularity desc, product_id asc, document nào được so sánh trước và khóa thứ ba được dùng khi nào?
2. Vì sao chuỗi rỗng, 0 và false không tự động được xem là missing?
3. Khi nào nên dùng missing: _first và khi nào dùng _last?
4. Vì sao sentinel numeric như 999999999 có thể gây lỗi thứ tự?
5. Phân biệt unmapped_type và numeric_type.
6. Một field chứa nhiều giá trị số; giải thích khác nhau giữa mode min, max, avg và sum.
7. Vì sao nested sort cần path và có thể cần nested filter?
8. Vì sao _id không phải tie-breaker sort phù hợp; cần tạo field nào thay thế?
9. Tie-breaker unique có giải quyết được dữ liệu thay đổi giữa các trang không? Vì sao?
10. Khi nào from/size phù hợp và khi nào chuyển sang search_after?
11. Vì sao search_after phải truyền toàn bộ sort values của hit cuối?
12. PIT giải quyết vấn đề nào mà search_after đơn lẻ không giải quyết?
13. Vì sao PIT cần keep_alive và cần đóng khi hoàn tất?
14. Khi sort theo _score, tại sao vẫn nên có sort key phụ?
15. Thiết kế query sort giá tăng, ngày mới trước, missing date xuống cuối và ID tăng làm tie-breaker.
16. Một alias trỏ tới index có created_at: date và index có created_at: date_nanos; bạn xử lý thế nào?
17. Khi nào index sorting có ích và chi phí của nó là gì?
18. Thiết kế cursor pagination cho REST API để client không thể sửa PIT ID hoặc search_after values tùy ý.

## 16. Checklist trước khi phát hành

- [ ] Mỗi sort field có mapping numeric/date/keyword đúng mục đích.
- [ ] Text field dùng keyword subfield khi cần sort.
- [ ] Thứ tự sort keys được ghi rõ theo ưu tiên nghiệp vụ.
- [ ] Mỗi sort key có hướng asc/desc tường minh.
- [ ] Field có thể thiếu đã khai báo missing policy.
- [ ] Không nhầm empty string, 0 hoặc false với missing.
- [ ] Custom missing value cùng kiểu và không va chạm miền dữ liệu.
- [ ] Multi-valued field có mode phù hợp.
- [ ] Nested sort có đúng path/filter.
- [ ] Multi-index search có unmapped_type/numeric_type khi cần.
- [ ] Mapping giữa index mới/cũ được chuẩn hóa bằng template.
- [ ] Có tie-breaker keyword/numeric duy nhất và ổn định.
- [ ] Không dùng _id trực tiếp làm sort key.
- [ ] from/size chỉ dùng cho trang nông trong giới hạn hợp lý.
- [ ] Deep pagination dùng search_after.
- [ ] PIT được dùng khi cần snapshot nhất quán.
- [ ] search_after copy nguyên sort array từ hit cuối.
- [ ] PIT keep_alive được gia hạn và đóng khi hoàn tất.
- [ ] Cursor gắn với query, sort và quyền tenant/user.
- [ ] Đã benchmark latency, heap, shard và workload đọc/ghi.
- [ ] Regression tests có document missing, tie values và dữ liệu nhiều index.

## 17. Tài liệu tham khảo chính thức

- [Elasticsearch — Sort search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results): field sort, multi-field sort, missing, mode, nested và sort values.
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): from/size, search_after, PIT và deep pagination.
- [Elasticsearch — Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time): mở snapshot cho các search request.
- [Elasticsearch — Close Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-close-point-in-time): giải phóng PIT.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): cấu trúc cột phục vụ sort và aggregation.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): tạo keyword subfield cho text.
- [Elasticsearch — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): mapping và truy vấn object lồng nhau.
- [Elasticsearch — Index sorting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting): tối ưu một số pattern sort khi tạo index.

**Ghi nhớ:** sort nhiều trường được áp dụng theo thứ tự ưu tiên từ trái sang phải. Missing policy quyết định document thiếu field đứng ở đâu; tie-breaker duy nhất xử lý trường hợp các khóa trước hòa. Với phân trang sâu trên dữ liệu có thể thay đổi, hãy dùng PIT + search_after, sao chép nguyên sort values và đóng PIT khi hoàn tất.
