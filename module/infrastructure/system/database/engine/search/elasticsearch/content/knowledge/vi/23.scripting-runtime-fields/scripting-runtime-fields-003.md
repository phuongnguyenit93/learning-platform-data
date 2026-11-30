# Đọc doc values, xử lý giá trị thiếu và kiểu dữ liệu trong script

Trong Painless, cách đọc field ảnh hưởng trực tiếp đến tính đúng đắn và chi phí của script. Với những field có doc values, script có thể đọc dữ liệu theo từng document qua biến `doc`. Tuy nhiên, một document có thể không có giá trị cho field đó, field có thể chứa nhiều giá trị, hoặc kiểu dữ liệu trả về có thể khác nhau giữa keyword, số và ngày. Đọc trực tiếp `doc['field'].value` mà không kiểm tra các trường hợp này dễ gây lỗi runtime hoặc tạo kết quả sai.

Bài học thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung giải thích cách doc values lưu và cung cấp dữ liệu cho script, phân biệt doc values với `_source` và fielddata, kiểm tra field mapping và giá trị thiếu, xử lý multi-valued field, ép kiểu số/ngày, xử lý null, rồi áp dụng vào runtime fields, script fields, query, sort và aggregation. Các ví dụ dùng Painless, REST API, Java API Client và Spring Data Elasticsearch.

Nguyên tắc xuyên suốt: **kiểm tra field có được mapping hay không, kiểm tra document hiện tại có giá trị hay không, rồi mới đọc value**. Đừng giả định mọi document đều có field, mọi field chỉ có một giá trị hoặc mọi giá trị đều có cùng kiểu.

## 1. Doc values là gì?

Doc values là cấu trúc dữ liệu dạng cột (column-oriented) được Elasticsearch/Lucene xây dựng khi index những field hỗ trợ doc values. Cấu trúc này tối ưu cho việc đọc giá trị của một field trên nhiều document, đặc biệt trong aggregation, sort và script.

Ví dụ index sản phẩm:

~~~json
{
  "product_id": "p-1001",
  "name": "Bàn phím cơ",
  "category": "keyboard",
  "price": 1250000,
  "discount_rate": 0.1,
  "active": true,
  "created_at": "2026-10-12T09:30:00Z"
}
~~~

Khi mapping `category` là `keyword`, `price` là `long`, `discount_rate` là `double`, `active` là `boolean` và `created_at` là `date`, Elasticsearch thường tạo doc values cho các field này. Painless có thể đọc:

~~~painless
String category = doc['category'].value;
long price = doc['price'].value;
double discountRate = doc['discount_rate'].value;
boolean active = doc['active'].value;
ZonedDateTime createdAt = doc['created_at'].value;
~~~

Đây là cách truy cập field theo document hiện tại trong các script context hỗ trợ biến `doc`. Không phải mọi context đều cung cấp cùng các biến; luôn kiểm tra script context của API đang dùng.

### 1.1. Doc values tổ chức dữ liệu theo field

Hãy hình dung dữ liệu theo hàng:

| Document | category | price | active |
| --- | --- | ---: | --- |
| P1 | keyboard | 1.250.000 | true |
| P2 | mouse | 450.000 | true |
| P3 | monitor | 3.900.000 | false |

Doc values giúp truy cập cột `price` hoặc `category` trên các document mà query chọn. Đây là lý do chúng phù hợp với:

- Aggregation theo keyword hoặc numeric field.
- Sort theo giá, ngày hoặc giá trị khác.
- Script đọc và tính toán field.
- Runtime field cần đọc field đã index.

Doc values được lưu trên đĩa cùng segment và được tối ưu cho truy cập theo cột. Chúng không phải một bản sao JSON đầy đủ của document.

### 1.2. Field thường có doc values

Nhiều kiểu field có doc values mặc định:

| Kiểu field | Doc values thường mặc định | Ghi chú |
| --- | --- | --- |
| `keyword` | Có | Phù hợp đọc chuỗi, terms aggregation và sort |
| `long`, `integer`, `short`, `byte` | Có | Giá trị số nguyên |
| `float`, `half_float`, `scaled_float`, `double` | Có | Giá trị số thực |
| `date`, `date_nanos` | Có | Painless thường nhận giá trị date dạng `ZonedDateTime` |
| `boolean` | Có | Giá trị true/false |
| `ip` | Có | Kiểu địa chỉ IP |
| `geo_point` | Có | Có API geo-specific trong một số script context |
| `text` | Không | Thường dùng inverted index; fielddata mặc định tắt |

Bảng là định hướng cho các field phổ biến; hãy kiểm tra mapping và tài liệu của kiểu field cụ thể. Một số field có thể tắt doc values bằng mapping parameter `doc_values: false`; một số kiểu đặc biệt có cơ chế lưu/truy cập riêng.

### 1.3. Vì sao text không có doc values mặc định?

Field `text` được phân tích thành token và tối ưu cho full-text search. Nó không có doc values mặc định để tránh chi phí bộ nhớ/đĩa cho các thao tác cột mà phần lớn truy vấn text không cần.

Ví dụ mapping:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

Khi cần đọc hoặc aggregate giá trị nguyên bản của tiêu đề, dùng `title.keyword`:

~~~painless
if (doc.containsKey('title.keyword') && doc['title.keyword'].size() != 0) {
    emit(doc['title.keyword'].value);
}
~~~

Không cố truy cập `doc['title']` như thể text field luôn có doc values. Có thể bật `fielddata` cho text trong một số trường hợp, nhưng fielddata được nạp vào heap và có thể tiêu thụ nhiều bộ nhớ. Với nhu cầu sort/aggregation theo chuỗi, keyword multi-field thường là lựa chọn phù hợp hơn.

## 2. Doc values, _source và fielddata khác nhau thế nào?

Ba cơ chế này có mục đích và chi phí khác nhau:

| Cơ chế | Nội dung | Phù hợp |
| --- | --- | --- |
| `doc_values` | Giá trị field theo dạng cột đã index | Script, sort, aggregation |
| `_source` | Document JSON gốc được lưu để trả về hoặc xử lý lại | Hiển thị document, reindex, ingest và một số script context |
| `fielddata` | Cấu trúc trong heap được xây từ inverted index của text | Một số thao tác aggregation/sort trên text khi thật sự cần |

### 2.1. Đọc bằng doc values

~~~painless
if (doc['price'].size() != 0) {
    emit(doc['price'].value);
}
~~~

Ưu điểm:

- Phù hợp truy cập field đã index.
- Đọc theo cột, hiệu quả cho aggregation và sort.
- Không cần giải mã toàn bộ document JSON cho mỗi field.

Giới hạn:

- Chỉ có thể truy cập field được mapping và có doc values phù hợp.
- Không giữ thứ tự ban đầu của các giá trị trong array.
- Một số kiểu field hoặc context không hỗ trợ cách truy cập này.
- Giá trị trả về theo kiểu dữ liệu đã index, không nhất thiết giữ nguyên biểu diễn JSON nguồn.

### 2.2. Đọc từ _source

`_source` giữ nội dung document ban đầu theo JSON (trừ khi cấu hình source filtering, synthetic source hoặc source mode khác). Nó hữu ích khi cần cấu trúc lồng nhau hoặc field không có doc values.

Tuy nhiên, truy cập source trong script có thể cần tải/giải mã document và thường tốn chi phí hơn doc values. Cách truy cập source và việc source có sẵn hay không phụ thuộc script context, API và cấu hình index; không giả định cú pháp hoặc khả năng này giống nhau ở mọi context.

Nếu chỉ cần `price`, hãy đọc `doc['price']`. Nếu cần một cấu trúc JSON gốc không có doc values, cân nhắc xử lý ở ứng dụng hoặc dùng source trong context hỗ trợ sau khi đo chi phí.

### 2.3. Fielddata cho text

Fielddata cho phép một số thao tác dựa trên term của field `text`, nhưng dữ liệu được nạp vào heap. Trên field cardinality cao hoặc index lớn, fielddata có thể gây áp lực heap và circuit breaker.

Trước khi bật fielddata:

1. Kiểm tra có keyword multi-field hay không.
2. Xem có thể thêm mapping multi-field và reindex hay không.
3. Đánh giá cardinality và heap.
4. Chỉ bật fielddata nếu có use case rõ ràng và đã benchmark.

## 3. Đọc doc values an toàn

Trong Painless, biểu thức:

~~~painless
doc['price'].value
~~~

đọc một giá trị của field `price` trên document hiện tại. Nếu document không có giá trị cho field, truy cập `.value` có thể phát sinh lỗi. Luôn kiểm tra số lượng giá trị trước.

### 3.1. Kiểm tra field có được mapping

`doc.containsKey('field')` kiểm tra field có tồn tại trong mapping của index hiện tại:

~~~painless
if (doc.containsKey('discount_rate')) {
    // Field có trong mapping; vẫn cần kiểm tra document hiện tại.
}
~~~

Kiểm tra này hữu ích khi search trên alias/data stream trỏ tới nhiều index mà một số index cũ chưa có field mới.

### 3.2. Kiểm tra document có giá trị

`doc['field'].size()` cho biết số giá trị doc values của field trong document hiện tại:

~~~painless
if (doc.containsKey('price') && doc['price'].size() > 0) {
    double price = doc['price'].value;
    emit(price);
}
~~~

Hai điều kiện có ý nghĩa khác nhau:

- `doc.containsKey`: field được khai báo trong mapping.
- `doc['field'].size() > 0`: document này có ít nhất một giá trị được index cho field.

Nếu field không có trong mapping, biểu thức `doc['field']` có thể gây lỗi. Nếu field có mapping nhưng document thiếu giá trị, `.size()` thường bằng 0.

### 3.3. Kết hợp hai bước kiểm tra

Mẫu an toàn khi chạy trên nhiều index:

~~~painless
if (!doc.containsKey('discount_rate')) {
    return;
}

if (doc['discount_rate'].size() == 0) {
    return;
}

double rate = doc['discount_rate'].value;
emit(rate);
~~~

Nếu tất cả index trong alias đều có mapping thống nhất, kiểm tra `containsKey` có thể không cần thiết. Nhưng kiểm tra giá trị ở từng document vẫn quan trọng.

### 3.4. Dùng trong runtime field

Runtime field có thể bỏ qua document thiếu dữ liệu bằng cách không gọi `emit`:

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 10,
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax);",
        "params": {
          "tax": 1.08
        }
      }
    }
  },
  "fields": [
    "price_with_tax"
  ]
}
~~~

Ở ví dụ này, document thiếu `price` không có giá trị runtime `price_with_tax`. Không emit tương đương field không có giá trị trên document đó; nó không tự tạo giá trị `0`.

## 4. Field thiếu, null, chuỗi rỗng và null_value

Không nên gom tất cả trường hợp “không có dữ liệu” vào một khái niệm.

| Dữ liệu trong JSON | Giá trị được index? | `doc['field'].size()` thường thấy |
| --- | --- | ---: |
| Không có field | Không | 0 |
| `"field": null` | Không, nếu không cấu hình `null_value` | 0 |
| `"field": []` | Không có phần tử | 0 |
| `"field": [null, null]` | Không có giá trị thực | 0 |
| `"field": ""` với keyword | Có giá trị chuỗi rỗng | 1 |
| `"field": "   "` với keyword | Có chuỗi chứa khoảng trắng | 1 |
| `"field": 0` | Có giá trị số 0 | 1 |
| `"field": false` | Có giá trị boolean false | 1 |

Đặc biệt, đừng dùng kiểm tra `value == null` để thay cho kiểm tra missing khi truy cập doc values. Cách an toàn là kiểm tra `.size()` trước khi đọc `.value`.

### 4.1. null_value trong mapping

Mapping có thể thay thế giá trị `null` tường minh bằng một giá trị cấu hình cho những kiểu field hỗ trợ `null_value`:

~~~http
PUT /products-null-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "discount_rate": {
        "type": "double",
        "null_value": -1
      },
      "category": {
        "type": "keyword",
        "null_value": "__NULL_CATEGORY__"
      }
    }
  }
}
~~~

Index:

~~~http
POST /products-null-lab/_doc/1
Content-Type: application/json

{
  "discount_rate": null,
  "category": null
}
~~~

Khi đọc doc values, field có `null_value` sẽ có giá trị thay thế đã index. Giá trị gốc trong `_source` vẫn là `null`; `null_value` không viết lại JSON nguồn.

### 4.2. Chọn sentinel cẩn thận

Nếu dùng `-1` để biểu diễn missing nhưng nghiệp vụ cho phép giá trị -1, script không thể phân biệt missing với giá trị thật. Tương tự, chuỗi `"__NULL_CATEGORY__"` có thể vô tình là dữ liệu hợp lệ.

Quy tắc:

- Chọn sentinel ngoài miền giá trị nghiệp vụ.
- Tài liệu hóa sentinel cho mọi consumer.
- Không trộn sentinel với giá trị mặc định nghiệp vụ như 0 nếu 0 là giá trị hợp lệ.
- Nếu cần phân biệt rõ ràng, thêm field trạng thái hoặc giữ missing riêng thay vì thay bằng sentinel.

### 4.3. exists query và doc values

`exists` query kiểm tra field có giá trị được index hay không. Nó không chỉ kiểm tra JSON có chứa key:

- `null` và mảng rỗng thường không thỏa `exists`.
- Chuỗi rỗng vẫn có thể thỏa `exists`.
- `null_value` được index như giá trị nên có thể thỏa `exists`.
- Field bị loại khỏi indexing hoặc không có giá trị searchable có semantics phụ thuộc mapping.

Để xử lý trong Painless, dùng `doc['field'].size()` trong context có doc values; để lọc document trước script, cân nhắc `exists` query.

## 5. Multi-valued fields và thứ tự giá trị

Elasticsearch cho phép một field chứa nhiều giá trị cùng kiểu:

~~~json
{
  "product_id": "p-2001",
  "tags": ["wireless", "audio", "sale"],
  "prices": [100, 120, 90]
}
~~~

Mapping:

~~~json
{
  "properties": {
    "tags": {
      "type": "keyword"
    },
    "prices": {
      "type": "long"
    }
  }
}
~~~

Đọc một giá trị qua `.value` không có nghĩa đó là phần tử đầu tiên trong JSON nguồn.

### 5.1. Doc values không bảo toàn thứ tự array ban đầu

Doc values được tối ưu theo field, không giữ thứ tự phần tử ban đầu như mảng JSON:

- Numeric doc values được sắp theo thứ tự số.
- Keyword doc values được sắp theo thứ tự term.
- Với keyword dùng sorted-set doc values, các giá trị trùng có thể được hợp nhất.

Vì vậy, không dùng `doc['prices'].value` để lấy “giá đầu tiên người dùng nhập”, cũng không dùng `doc['tags'].value` để lấy “tag đầu tiên trong JSON”. Nếu thứ tự là ý nghĩa nghiệp vụ, hãy lưu thêm `position` hoặc cấu trúc dữ liệu thể hiện thứ tự rõ ràng.

### 5.2. Đếm số giá trị

~~~painless
if (doc.containsKey('tags')) {
    int tagCount = doc['tags'].size();
    emit(tagCount);
}
~~~

Đoạn script chỉ emit số giá trị khi field có trong mapping. Nếu field có mapping nhưng document không có tag, `size()` là 0 và script vẫn có thể emit 0. Đây là khác biệt với việc không emit.

### 5.3. Duyệt tất cả giá trị

Ví dụ tạo runtime field cho mỗi tag (runtime field đa giá trị):

~~~painless
if (!doc.containsKey('tags')) return;

for (def tag : doc['tags']) {
    emit(tag);
}
~~~

Một document có thể emit nhiều giá trị. Khi truy vấn runtime field, các giá trị được xem như một field multi-valued.

### 5.4. Tính tổng các giá trị số

~~~painless
if (!doc.containsKey('prices')) return;

double total = 0.0;
for (def price : doc['prices']) {
    total += ((Number) price).doubleValue();
}
emit(total);
~~~

Ép về `Number` rồi gọi `doubleValue()` giúp xử lý các wrapper số khác nhau trong ví dụ tổng quát. Nếu mapping đã cố định là `long`, có thể dùng kiểu `long` để giữ số nguyên chính xác trong miền long.

### 5.5. Tìm giá trị lớn nhất

~~~painless
if (!doc.containsKey('prices') || doc['prices'].size() == 0) return;

long maximum = Long.MIN_VALUE;
for (def value : doc['prices']) {
    long current = ((Number) value).longValue();
    if (current > maximum) {
        maximum = current;
    }
}
emit(maximum);
~~~

Đừng giả định một field là single-valued chỉ vì phần lớn document hiện tại có một giá trị. Mapping không buộc field phải là scalar; document mới có thể gửi array vào cùng field.

## 6. Kiểu dữ liệu Painless thường đọc từ doc values

Doc values trả dữ liệu theo kiểu của field đã mapping. Hãy giữ đúng kiểu khi đọc, tính toán và emit.

| Mapping type | Cách dùng thường gặp trong Painless | Lưu ý |
| --- | --- | --- |
| keyword | String | Giá trị chuỗi đã index |
| long, integer, short, byte | Kiểu số nguyên | Chọn miền biểu diễn phù hợp |
| float, half_float, scaled_float, double | Kiểu số thực | Lưu ý sai số dấu phẩy động |
| boolean | boolean | false vẫn là một giá trị |
| date, date_nanos | ZonedDateTime trong Painless | Có thể chuyển sang epoch milliseconds |
| ip, geo_point | Kiểu chuyên biệt | Dùng API type-specific trong đúng context |

### 6.1. Keyword

~~~painless
if (!doc.containsKey('category') || doc['category'].size() == 0) {
    return;
}

String category = doc['category'].value;
emit(category.toLowerCase());
~~~

Đoạn này phù hợp với runtime field kiểu keyword. Xử lý chữ thường trong script không thay thế analyzer khi cần full-text search.

### 6.2. Numeric

~~~painless
if (!doc.containsKey('price') || doc['price'].size() == 0) return;

long price = doc['price'].value;
emit(price);
~~~

Khi mapping là long, giữ kết quả ở long nếu cần chính xác số nguyên. Với giá trị tiền tệ, lưu ý đơn vị và tránh chuyển sang double nếu cần đối soát chính xác.

### 6.3. Boolean

~~~painless
if (!doc.containsKey('active') || doc['active'].size() == 0) return;

boolean isActive = doc['active'].value;
emit(isActive);
~~~

Boolean false vẫn là một giá trị hợp lệ. Không nhầm false với missing: field có giá trị false vẫn có size bằng 1.

### 6.4. Date

Doc values của date được Painless cung cấp dưới dạng date-time object, thường là ZonedDateTime:

~~~painless
if (!doc.containsKey('created_at') || doc['created_at'].size() == 0) return;

long createdAtMillis = doc['created_at'].value.toInstant().toEpochMilli();
emit(createdAtMillis);
~~~

Nếu runtime field khai báo type long, epoch milliseconds là kết quả phù hợp. Nếu runtime field khai báo type date, hãy emit giá trị thời gian theo định dạng được runtime date field hỗ trợ.

### 6.5. IP và geo values

Một số field có kiểu Java/Painless chuyên biệt. Ví dụ IP có thể được biểu diễn qua địa chỉ mạng; geo_point có API geo-specific trong các script context phù hợp. Không ép mọi kiểu field về String rồi coi kết quả đó có thể dùng cho range, sort hoặc metric aggregation.

Với kiểu đặc biệt:

1. Kiểm tra mapping thực tế.
2. Đọc tài liệu Painless cho đúng field type và script context.
3. Ưu tiên API type-specific thay vì parse lại chuỗi.
4. Kiểm thử giá trị biên, missing và multi-valued.

## 7. Ép kiểu số và xử lý phép tính

Script thường kết hợp field có kiểu khác nhau. Hãy xác định kiểu kết quả trước khi tính.

### 7.1. Ép về Number khi kiểu đầu vào linh hoạt

~~~painless
if (!doc.containsKey('quantity') || doc['quantity'].size() == 0) return;

Number rawQuantity = doc['quantity'].value;
long quantity = rawQuantity.longValue();
emit(quantity);
~~~

Number có các phương thức như intValue(), longValue(), floatValue() và doubleValue(). Phép chuyển đổi có thể làm mất phần thập phân hoặc tràn miền biểu diễn nếu chọn kiểu đích quá nhỏ.

### 7.2. Tránh chia nguyên ngoài ý muốn

Nếu cả hai toán hạng là số nguyên, phép chia có thể cho kết quả nguyên. Ví dụ 5 chia 2 theo integer arithmetic cho 2. Muốn tỷ lệ dạng số thực, chuyển một toán hạng sang double:

~~~painless
if (doc['sold'].size() == 0 || doc['stock'].size() == 0) return;

long sold = doc['sold'].value;
long stock = doc['stock'].value;

if (stock == 0) return;

double sellThrough = ((double) sold) / stock;
emit(sellThrough);
~~~

Document có stock bằng 0 không emit tỷ lệ. Nếu nghiệp vụ muốn trả 0 hoặc sentinel, hãy quy định rõ thay vì để phép chia gây lỗi.

### 7.3. Tránh overflow

Số nguyên long có giới hạn. Khi cộng hoặc nhân số lớn, kết quả có thể overflow. Với phép tính cần miền lớn hơn hoặc độ chính xác thập phân, hãy chọn chiến lược lưu trữ phù hợp ở ingest hoặc xử lý ở ứng dụng.

~~~painless
if (doc['unit_price'].size() == 0 || doc['quantity'].size() == 0) return;

long unitPrice = doc['unit_price'].value;
long quantity = doc['quantity'].value;

// Kiểm tra giới hạn nghiệp vụ trước khi nhân trong hệ thống thật.
long lineTotal = unitPrice * quantity;
emit(lineTotal);
~~~

### 7.4. Tính giá sau giảm

~~~painless
if (doc['price'].size() == 0) return;

double price = doc['price'].value;
double discount = 0.0;

if (doc.containsKey('discount_rate') && doc['discount_rate'].size() > 0) {
    discount = doc['discount_rate'].value;
}

double finalPrice = price * (1.0 - discount);
emit(finalPrice);
~~~

Ví dụ dùng discount mặc định bằng 0 khi thiếu. Nếu field có giá trị nhưng ngoài khoảng hợp lệ, chẳng hạn nhỏ hơn 0 hoặc lớn hơn 1, cần validate hoặc áp dụng chính sách nghiệp vụ riêng.

### 7.5. Làm tròn

~~~painless
if (doc['price'].size() == 0) return;

double price = doc['price'].value;
long roundedPrice = Math.round(price);
emit(roundedPrice);
~~~

Quy tắc làm tròn tiền tệ có thể khác nhau giữa hệ thống. Nếu cần decimal precision hoặc quy tắc kế toán cụ thể, cân nhắc tính ở ứng dụng bằng decimal type thay vì dựa vào binary floating point.

## 8. Xử lý ngày tháng trong script

Date field có thể được đọc, so sánh và chuyển thành epoch time. Hãy kiểm tra missing trước khi đọc.

### 8.1. Tính số mili giây từ mốc thời gian

~~~painless
if (doc['created_at'].size() == 0) return;

long created = doc['created_at'].value.toInstant().toEpochMilli();
long now = params.now_millis;

long ageMillis = now - created;
emit(ageMillis);
~~~

Request truyền mốc thời gian qua params:

~~~json
{
  "runtime_mappings": {
    "age_millis": {
      "type": "long",
      "script": {
        "source": "if (doc['created_at'].size() == 0) return; long created = doc['created_at'].value.toInstant().toEpochMilli(); emit(params.now_millis - created);",
        "params": {
          "now_millis": 1791800000000
        }
      }
    }
  },
  "fields": ["age_millis"]
}
~~~

Truyền thời điểm hiện tại từ ứng dụng giúp request có tính xác định và tránh script tự lấy clock trong từng document. Trong production, chọn một mốc UTC và thống nhất đơn vị milliseconds.

### 8.2. Lấy năm hoặc tháng

~~~painless
if (doc['created_at'].size() == 0) return;

ZonedDateTime createdAt = doc['created_at'].value;
emit(createdAt.getYear());
~~~

Nếu runtime field khai báo long, giá trị năm là một số nguyên. Với tháng, getMonthValue() trả về 1 đến 12. Hãy cân nhắc timezone: cùng một instant có thể thuộc ngày/tháng/năm khác nhau khi nhìn theo timezone khác.

### 8.3. So sánh ngày

~~~painless
if (doc['expires_at'].size() == 0) return;

ZonedDateTime expiresAt = doc['expires_at'].value;
ZonedDateTime cutoff = ZonedDateTime.parse(params.cutoff);

emit(expiresAt.isAfter(cutoff));
~~~

Đây là runtime field kiểu boolean. Truyền cutoff ở dạng ISO-8601 có timezone rõ ràng, ví dụ 2026-12-31T23:59:59Z.

## 9. Runtime fields và emit đúng kiểu

Runtime field là field được tính khi truy vấn thay vì phải index giá trị tính toán trước. Script runtime field thường dùng emit(value) để xuất giá trị cho document hiện tại.

### 9.1. Quy tắc emit

- Runtime field keyword emit String.
- Runtime field long emit số nguyên tương thích.
- Runtime field double emit số thực.
- Runtime field boolean emit true/false.
- Runtime field date emit giá trị ngày theo dạng được hỗ trợ, thường là epoch milliseconds hoặc date-time phù hợp.
- Một document có thể gọi emit nhiều lần để tạo field multi-valued.
- Không emit null; khi thiếu dữ liệu, return mà không emit.

Nếu script emit kiểu không tương thích với runtime field mapping, truy vấn có thể lỗi khi thực thi.

### 9.2. Runtime keyword từ hai field

~~~http
POST /customers/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "full_name": {
      "type": "keyword",
      "script": {
        "source": "if (doc['first_name'].size() == 0 || doc['last_name'].size() == 0) return; emit(doc['first_name'].value + ' ' + doc['last_name'].value);"
      }
    }
  },
  "fields": ["full_name"]
}
~~~

Trong môi trường có nhiều index với mapping không đồng nhất, cần thêm doc.containsKey cho cả hai field trước khi truy cập.

### 9.3. Runtime field với default có chủ đích

Nếu nghiệp vụ quy định missing discount đồng nghĩa không giảm giá:

~~~json
{
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  }
}
~~~

Ví dụ này giả định discount_rate có trong mapping. Nếu query chạy qua alias có index chưa có field đó, cần kiểm tra mapping bằng doc.containsKey trước khi đọc.

### 9.4. Emit nhiều giá trị

~~~painless
if (!doc.containsKey('tags')) return;

for (def tag : doc['tags']) {
    if (tag != null) {
        emit(tag);
    }
}
~~~

Trong doc values, giá trị null thường không xuất hiện như một phần tử có thể duyệt; điều kiện tag != null là lớp phòng vệ cho script tổng quát, không thay thế việc hiểu semantics mapping.

## 10. Script fields, script query, script sort và runtime field

Các cơ chế scripting có thể đọc cùng doc values nhưng khác nhau về mục đích và cách trả kết quả:

| Cơ chế | Mục đích | Có thể filter/sort/aggregate như field? |
| --- | --- | --- |
| script_fields | Thêm giá trị tính toán vào từng hit trả về | Không phải field queryable để dùng lại trong cùng search như runtime field |
| Runtime field | Định nghĩa field tính toán trong request hoặc mapping | Có thể query, sort, aggregate và trả qua fields |
| Script query | Kiểm tra điều kiện bằng script | Chỉ quyết định document match |
| Script sort | Tính sort key cho từng document | Chỉ dùng làm khóa sắp xếp |
| script_score | Tính hoặc điều chỉnh relevance score | Dùng để xếp hạng kết quả |

### 10.1. Script fields

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "script_fields": {
    "final_price": {
      "script": {
        "source": "if (doc['price'].size() == 0) return null; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; return doc['price'].value * (1.0 - discount);"
      }
    }
  }
}
~~~

Script field được tính cho các hit trả về. Trong script context này, script trả kết quả bằng return; không dùng emit như runtime field. Cách truy cập source và các biến có sẵn phụ thuộc context, vì vậy không sao chép nguyên script giữa các context mà không kiểm tra.

### 10.2. Script query

~~~json
{
  "query": {
    "script": {
      "script": {
        "source": "doc['price'].size() > 0 && doc['price'].value >= params.minimum",
        "params": {
          "minimum": 1000000
        }
      }
    }
  }
}
~~~

Script query trả về điều kiện true/false. Nó có thể đắt hơn term/range query được index tối ưu; nếu điều kiện có thể biểu diễn bằng Query DSL thông thường, hãy ưu tiên query đó.

### 10.3. Script sort

~~~json
{
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "asc",
        "script": {
          "source": "if (doc['price'].size() == 0) return Double.MAX_VALUE; return doc['price'].value;",
          "params": {}
        }
      }
    }
  ]
}
~~~

Ở đây document thiếu giá được đưa về cuối bằng một sort key rất lớn. Chọn sentinel sort phù hợp với miền dữ liệu và chiều sort; với desc, cách xử lý sẽ khác.

### 10.4. Chọn đúng cơ chế

- Chỉ cần hiển thị một giá trị tính toán trong hit: cân nhắc script_fields.
- Cần lọc, sort, aggregate hoặc query một field tính toán: dùng runtime field.
- Cần một điều kiện đặc biệt khó biểu diễn bằng DSL: cân nhắc script query sau khi đo.
- Cần tính relevance score: dùng script_score và giữ script gọn.
- Giá trị tính toán được dùng thường xuyên, dữ liệu lớn: cân nhắc materialize lúc ingest để tránh tính lặp lại.

## 11. Dùng runtime field trong query và aggregation

Runtime field không chỉ dùng để trả giá trị trong response. Sau khi khai báo, field có thể được dùng trong Query DSL, sort và aggregation giống một field tính toán.

### 11.1. Tính giá sau thuế và aggregate

~~~http
POST /products/_search
Content-Type: application/json

{
  "size": 0,
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax_rate);",
        "params": {
          "tax_rate": 1.08
        }
      }
    }
  },
  "aggs": {
    "average_price_with_tax": {
      "avg": {
        "field": "price_with_tax"
      }
    }
  }
}
~~~

Aggregation chỉ tính trên document có giá trị runtime được emit. Document thiếu price không tự động được xem là giá 0.

### 11.2. Lọc bằng runtime field

~~~http
POST /products/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "price_with_tax": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; emit(doc['price'].value * params.tax_rate);",
        "params": {
          "tax_rate": 1.08
        }
      }
    }
  },
  "query": {
    "range": {
      "price_with_tax": {
        "gte": 1000000
      }
    }
  },
  "fields": ["price_with_tax"]
}
~~~

Range query trên runtime field có thể tốn chi phí hơn range query trên numeric field đã index vì script phải tính giá trị trong quá trình tìm kiếm. Nếu điều kiện này được dùng thường xuyên trên tập dữ liệu lớn, cân nhắc lưu sẵn giá sau thuế khi ingest.

### 11.3. Khai báo runtime field trong mapping

Runtime field có thể được khai báo trong mapping của index thay vì lặp lại ở từng search request:

~~~http
PUT /products-runtime-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "price": {
        "type": "long"
      },
      "discount_rate": {
        "type": "double"
      }
    },
    "runtime": {
      "final_price": {
        "type": "double",
        "script": {
          "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
        }
      }
    }
  }
}
~~~

Runtime field trong mapping có thể được dùng lại bởi các search request trên index đó. Thay đổi script runtime field không cần reindex dữ liệu gốc, nhưng mọi truy vấn sử dụng field vẫn phải trả chi phí thực thi script.

### 11.4. Tham số hóa script

Ưu tiên truyền biến qua params:

~~~json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 1.08
    }
  }
}
~~~

Không nối chuỗi để tạo source mới cho mỗi request. Giữ source ổn định và truyền dữ liệu thay đổi qua params giúp tận dụng script compilation cache, đồng thời giảm nguy cơ tạo script source ngoài ý muốn từ input người dùng.

## 12. Cấu hình doc_values và giới hạn mapping

Nhiều field có doc values mặc định, nhưng mapping có thể tắt:

~~~json
{
  "mappings": {
    "properties": {
      "event_code": {
        "type": "keyword",
        "doc_values": false
      },
      "price": {
        "type": "long",
        "doc_values": true
      }
    }
  }
}
~~~

Khi doc_values bị tắt:

- Field vẫn có thể tìm kiếm qua cấu trúc index phù hợp với type.
- Không thể mặc định dùng doc['event_code'] trong script như một keyword field có doc values.
- Sort và aggregation theo field đó có thể không được hỗ trợ theo cách thông thường.
- Không thể bật lại doc values cho field hiện hữu bằng một thay đổi mapping đơn giản; thường cần tạo index mới và reindex.

Vì vậy, chỉ tắt doc values khi đã hiểu rõ workload. Với field cần script, sort hoặc aggregation, giữ doc values là lựa chọn phổ biến.

### 12.1. Kiểm tra mapping

~~~http
GET /products/_mapping
~~~

Đọc type, multi-fields, doc_values, fielddata và các runtime fields. Không suy luận mapping chỉ từ kiểu dữ liệu trong JSON nguồn.

### 12.2. Alias trỏ tới nhiều index

Một alias có thể trỏ tới index tạo ở nhiều thời điểm. Ví dụ index cũ chưa có discount_rate, index mới đã có field này. Khi chạy cùng script trên alias:

~~~painless
if (!doc.containsKey('discount_rate')) {
    return;
}
if (doc['discount_rate'].size() == 0) {
    return;
}
emit(doc['discount_rate'].value);
~~~

Đây là cách bảo vệ khi field chưa tồn tại trong mapping của một index. Tuy nhiên, nếu field tồn tại nhưng có type khác nhau giữa các index (ví dụ keyword ở index cũ và double ở index mới), chỉ kiểm tra containsKey không giải quyết được xung đột kiểu. Hãy chuẩn hóa mapping hoặc tách alias/query theo nhóm index tương thích.

## 13. Thực hành: xử lý missing và multi-valued trong catalog

Lab tạo index sản phẩm với giá, discount, tag và ngày tạo. Mục tiêu là tạo runtime field giá cuối cùng, xử lý document thiếu dữ liệu và so sánh cách đọc một giá trị với cách duyệt nhiều giá trị.

### Bước 1. Tạo index và mapping

~~~http
PUT /products-script-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "long" },
      "discount_rate": { "type": "double" },
      "active": { "type": "boolean" },
      "tags": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

### Bước 2. Index dữ liệu có đủ và thiếu field

~~~http
POST /products-script-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Mechanical Keyboard","price":1250000,"discount_rate":0.1,"active":true,"tags":["keyboard","wireless","sale"],"created_at":"2026-10-12T09:30:00Z"}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Office Mouse","price":450000,"active":true,"tags":["mouse","wireless"],"created_at":"2026-10-15T10:00:00Z"}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Studio Monitor","price":3900000,"discount_rate":0.05,"active":false,"tags":[],"created_at":"2026-09-20T08:00:00Z"}
{"index":{"_id":"p-4"}}
{"product_id":"p-4","name":"USB Hub","discount_rate":null,"active":true,"tags":["usb","accessory"],"created_at":"2026-11-01T12:00:00Z"}
~~~

P2 thiếu discount_rate; P3 có mảng tag rỗng; P4 thiếu price và có discount null. Những trường hợp này được dùng để kiểm tra missing semantics.

### Bước 3. Xem mapping và kiểm tra tồn tại

~~~http
GET /products-script-lab/_mapping
~~~

Sau đó:

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "query": {
    "exists": {
      "field": "discount_rate"
    }
  },
  "fields": [
    "discount_rate"
  ],
  "_source": false
}
~~~

So sánh các hit với dữ liệu nguồn. P2 và P4 không có giá trị discount được index; P4 gửi null tường minh nhưng null không tự tạo doc value.

### Bước 4. Tạo runtime field final_price

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": ["final_price"],
  "_source": ["product_id", "name", "price", "discount_rate"]
}
~~~

Kết quả mong đợi:

- P1: 1.125.000.
- P2: 450.000 vì thiếu discount được quy ước là 0.
- P3: 3.705.000.
- P4: không có final_price vì thiếu price.

Đây là quy tắc của lab; hệ thống khác có thể chọn bỏ qua discount thiếu thay vì mặc định 0.

### Bước 5. Đếm tags và tạo runtime field số lượng tag

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "tag_count": {
      "type": "long",
      "script": {
        "source": "if (!doc.containsKey('tags')) return; emit(doc['tags'].size());"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": ["tag_count"]
}
~~~

Kết quả:

- P1 có 3 tag.
- P2 có 2 tag.
- P3 có 0 tag.
- P4 có 2 tag.

P3 minh họa khác biệt giữa field có mapping nhưng array rỗng và field thiếu hoàn toàn: cả hai đều có size bằng 0, nhưng script vẫn có thể emit số 0.

### Bước 6. Emit từng tag

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "tag_value": {
      "type": "keyword",
      "script": {
        "source": "if (!doc.containsKey('tags')) return; for (def tag : doc['tags']) { emit(tag); }"
      }
    }
  },
  "query": {
    "term": {
      "product_id": "p-1"
    }
  },
  "fields": ["tag_value"]
}
~~~

P1 trả nhiều giá trị tag_value. Thứ tự các giá trị đọc từ doc values không nhất thiết giống thứ tự array trong _source.

### Bước 7. Tính average bằng runtime field

~~~http
POST /products-script-lab/_search
Content-Type: application/json

{
  "size": 0,
  "runtime_mappings": {
    "final_price": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() == 0) return; double discount = doc['discount_rate'].size() == 0 ? 0.0 : doc['discount_rate'].value; emit(doc['price'].value * (1.0 - discount));"
      }
    }
  },
  "aggs": {
    "average_final_price": {
      "avg": {
        "field": "final_price"
      }
    }
  }
}
~~~

Chỉ ba document có price tham gia metric. Tính tay để đối chiếu kết quả và giải thích vì sao P4 không được tính.

### Bước 8. Thử sentinel null_value trên index riêng

Tạo một index mới có mapping discount_rate.null_value = -1, index document có discount null rồi đọc doc['discount_rate']. Xác nhận script nhìn thấy sentinel đã index trong khi _source vẫn giữ null. Không thay mapping index lab hiện tại; null_value phải được quyết định trước khi index dữ liệu.

## 14. Tích hợp Java API Client và Spring Data Elasticsearch

Java API Client biểu diễn Painless script bằng Script và InlineScript. Runtime field được cấu hình trong search request bằng runtime mapping tương ứng của client version.

Ví dụ tạo script có tham số cho script query:

~~~java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.json.JsonData;

Script script = Script.of(s -> s.inline(i -> i
    .source("doc['price'].size() > 0 && doc['price'].value >= params.minimum")
    .params("minimum", JsonData.of(1_000_000))
));

Query expensiveProducts = Query.of(q -> q.script(sc -> sc
    .script(script)
));
~~~

Đây là ví dụ cho script query. Với runtime field, tạo RuntimeField có type và Script, sau đó gắn vào SearchRequest.runtimeMappings(...); tên enum, package và overload có thể khác theo phiên bản Java API Client. Giữ nguyên Painless source đã kiểm thử qua REST để tránh khác biệt ngữ nghĩa khi chuyển sang builder.

Spring Data Elasticsearch cung cấp NativeQuery và ElasticsearchOperations để chạy Query DSL phức tạp. Runtime fields và script aggregation nên được biểu diễn theo API của phiên bản Spring Data đang dùng; khi abstraction không bao phủ đầy đủ một cấu trúc, có thể gọi Java API Client trong repository adapter.

Ví dụ định hướng với NativeQuery cho script query:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.script(sc -> sc.script(s -> s
        .inline(i -> i
            .source("doc['price'].size() > 0 && doc['price'].value >= params.minimum")
            .params("minimum", JsonData.of(1_000_000))
        )
    )))
    .withMaxResults(20)
    .build();

SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

Đây là khung minh họa; import, builder và overload phụ thuộc version. Kiểm tra compiler với dependency trong dự án. Với runtime field, cần khai báo runtime mapping cùng search request, không nhầm nó với script_fields.

## 15. Hiệu năng, cache và an toàn script

Script có thể chạy trên nhiều document trong mỗi search. Một biểu thức ngắn vẫn có thể đắt nếu query khớp hàng triệu document hoặc script được dùng trong sort/aggregation.

### 15.1. Ưu tiên Query DSL khi có thể

Nếu điều kiện là price >= 1000000, dùng range query thay cho script query. Query DSL tận dụng cấu trúc index và tối ưu hóa chuyên dụng.

Chỉ dùng script khi logic không thể biểu diễn rõ bằng query thông thường hoặc khi runtime field thực sự cần thiết.

### 15.2. Dùng doc values và giới hạn tập document

- Đặt term/range/filter query để giảm document trước khi script chạy.
- Đọc đúng field cần thiết qua doc values.
- Tránh duyệt _source nếu chỉ cần vài field scalar.
- Tránh loop trên array rất lớn trong từng document.
- Giới hạn số hit khi dùng script_fields.
- Không tạo nhiều runtime field phức tạp trong cùng request nếu không cần.

### 15.3. Dùng params để tái sử dụng compiled script

Script source ổn định có thể được cache sau khi compile. Truyền giá trị biến thiên qua params thay vì ghép thành source mới cho mỗi request.

Nếu script source thay đổi liên tục, script compilation cache có thể bị churn và gây áp lực compile. Theo dõi script compilation rate và cache eviction theo metric của cluster.

### 15.4. Runtime field và index-time field

| Tiêu chí | Runtime field | Index-time field |
| --- | --- | --- |
| Thay đổi logic | Có thể thay script mà không reindex dữ liệu gốc | Thường cần cập nhật pipeline/ứng dụng và reindex dữ liệu cũ |
| Chi phí ghi | Thấp hơn cho giá trị tính toán | Tốn thêm xử lý và lưu trữ khi index |
| Chi phí đọc | Tính khi query | Đọc giá trị đã index |
| Query/sort/aggregation | Có thể dùng nhưng tốn CPU hơn | Thường nhanh hơn |
| Phù hợp | Logic ít dùng, exploratory, thay đổi thường xuyên | Logic ổn định, dùng thường xuyên, dữ liệu lớn |

### 15.5. Giới hạn và bảo vệ script

- Chỉ cho phép script source do ứng dụng kiểm soát.
- Không nối trực tiếp input người dùng vào Painless source.
- Truyền input qua params và validate kiểu/range.
- Giới hạn kích thước tập document và số vòng lặp.
- Tôn trọng script context và sandbox/allowlist của cluster.
- Theo dõi timeout, circuit breaker, CPU và search latency.
- Không cấp quyền quản trị cluster chỉ để ứng dụng chạy search script.

## 16. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đọc .value mà không kiểm tra missing | Script có thể lỗi trên document thiếu field | Kiểm tra .size() trước |
| Chỉ kiểm tra containsKey | Field có mapping nhưng document không có value | Kết hợp containsKey và .size() |
| Dùng doc trên text field như keyword | Field text thường không có doc values | Dùng keyword multi-field |
| Bật fielddata cho text mà không đo | Tăng heap và nguy cơ circuit breaker | Ưu tiên keyword field |
| Nhầm null với chuỗi rỗng | Điều kiện missing sai | Hiểu semantics index và kiểm tra size |
| Nhầm false hoặc 0 với missing | Bỏ mất giá trị hợp lệ | Dùng .size() thay vì kiểm tra truthy |
| Coi .value là phần tử đầu JSON array | Đọc sai dữ liệu do doc values sắp xếp | Duyệt values hoặc lưu position |
| Giả định field chỉ có một giá trị | Bỏ sót giá trị hoặc tính sai | Kiểm tra .size() và duyệt khi cần |
| Chia hai số nguyên để tính tỷ lệ | Mất phần thập phân | Ép một toán hạng sang double |
| Ép long sang int hoặc double không cân nhắc | Overflow hoặc mất độ chính xác | Chọn kiểu đích theo miền dữ liệu |
| Emit sai kiểu runtime field | Query lỗi khi thực thi | Khớp kiểu emit với runtime mapping |
| Dùng return thay cho emit trong runtime field | Không tạo giá trị runtime | Dùng emit hoặc return khi bỏ qua document |
| Dùng emit trong script_fields | Sai script context | Script fields trả bằng return |
| Giả định _source luôn sẵn có | Script lỗi hoặc chậm | Kiểm tra context và ưu tiên doc values |
| Dùng script query thay cho range/term | Tốn CPU hơn query được index tối ưu | Ưu tiên Query DSL |
| Thay đổi source string mỗi request | Cache compile kém hiệu quả | Dùng params |
| Tắt doc_values rồi vẫn đọc qua doc | Không truy cập được theo cách mong muốn | Thiết kế mapping đúng hoặc reindex |
| Alias có mapping khác nhau giữa index | Script lỗi do field thiếu hoặc type conflict | Chuẩn hóa mapping, kiểm tra containsKey |

## 17. Checklist viết script an toàn

Trước khi triển khai script:

- [ ] Đã kiểm tra mapping và kiểu dữ liệu thật của field.
- [ ] Đã xác nhận field có doc values trong context cần dùng.
- [ ] Đã kiểm tra field mapping bằng doc.containsKey khi alias có mapping khác nhau.
- [ ] Đã kiểm tra missing bằng doc['field'].size().
- [ ] Đã phân biệt missing, null, empty string, 0 và false.
- [ ] Đã quyết định có bỏ qua document hay dùng default/sentinel.
- [ ] Đã kiểm tra multi-valued field và không dựa vào thứ tự _source.
- [ ] Đã dùng kiểu số phù hợp và kiểm tra chia cho 0/overflow.
- [ ] Đã xử lý timezone và đơn vị date nhất quán.
- [ ] Runtime field emit đúng kiểu và không emit null.
- [ ] Đã chọn đúng script context: runtime, script_fields, query hay sort.
- [ ] Đã dùng params thay cho ghép source động.
- [ ] Đã ưu tiên Query DSL khi điều kiện có thể biểu diễn bằng query chuẩn.
- [ ] Đã benchmark trên tập document và cardinality gần production.
- [ ] Đã cân nhắc materialize field nếu logic được dùng thường xuyên.

## 18. Bài tập tự kiểm tra

1. Doc values là cấu trúc dạng gì và vì sao phù hợp cho aggregation, sort và script?
2. Phân biệt doc values, _source và fielddata.
3. Vì sao field text thường không có doc values mặc định?
4. doc.containsKey('field') và doc['field'].size() kiểm tra hai điều gì khác nhau?
5. Phân biệt field thiếu, null, array rỗng, chuỗi rỗng, số 0 và boolean false.
6. null_value thay đổi dữ liệu index như thế nào và có thay đổi _source không?
7. Vì sao .value không bảo đảm trả phần tử đầu tiên trong JSON array?
8. Làm thế nào duyệt toàn bộ giá trị của một multi-valued field?
9. Vì sao 5 chia 2 có thể không cho tỷ lệ 2.5 trong script?
10. Date doc values được đọc dưới dạng gì và chuyển sang epoch milliseconds thế nào?
11. Khác biệt giữa emit của runtime field và return của script_fields là gì?
12. Khi nào nên dùng runtime field, script query, script sort và script_fields?
13. Vì sao nên truyền tham số qua params?
14. Khi nào nên tính field tại ingest thay vì runtime?
15. Thiết kế script tạo final_price có xử lý missing price và missing discount, sau đó aggregate giá trung bình.

## 19. Tổng kết

Doc values là cách truy cập field theo dạng cột, phù hợp cho Painless, sort và aggregation. _source giữ document JSON gốc; fielddata là cấu trúc trong heap dành cho một số thao tác trên text và có thể tốn bộ nhớ. Hãy ưu tiên doc values cho field đã index và không bật fielddata nếu keyword multi-field giải quyết được nhu cầu.

Trước khi đọc giá trị, phân biệt **field có trong mapping** với **document hiện tại có giá trị**: dùng doc.containsKey cho trường hợp mapping khác nhau giữa index và doc['field'].size() cho missing ở document. null, array rỗng thường không tạo doc value; chuỗi rỗng, số 0 và false vẫn là giá trị hợp lệ. null_value có thể thay null tường minh bằng sentinel đã index nhưng không sửa _source.

Với multi-valued field, doc values không bảo toàn thứ tự array ban đầu; hãy duyệt tất cả giá trị hoặc lưu position nếu thứ tự có ý nghĩa. Giữ đúng kiểu số và date, kiểm soát chia cho 0/overflow, emit đúng kiểu trong runtime field và dùng return trong các script context trả kết quả theo cách khác. Cuối cùng, dùng params, giới hạn tập document và ưu tiên Query DSL hoặc index-time field khi có thể để script an toàn và hiệu quả.

### Tài liệu tham khảo

- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch – Painless scripting language](https://www.elastic.co/docs/reference/scripting-languages/painless/painless)
- [Elasticsearch – Accessing document fields and doc values](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-field-context)
- [Elasticsearch – Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields)
- [Elasticsearch – Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields)
- [Elasticsearch – Fielddata](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/fielddata)
- [Elasticsearch – Null value mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value)
- [Elasticsearch Java API Client – Scripts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/queries)
- [Spring Data Elasticsearch – NativeQuery](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)

