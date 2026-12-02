# Cân nhắc tính toán lúc ingest, lúc truy vấn hoặc trong ứng dụng

## 1. Bối cảnh và mục tiêu

Một document Elasticsearch thường chứa dữ liệu gốc như đơn giá, số lượng, thời điểm, trạng thái và thuộc tính mô tả. Ứng dụng có thể cần thêm giá trị dẫn xuất như thành tiền, thời gian xử lý, nhãn chuẩn hóa hoặc điểm tổng hợp. Câu hỏi thiết kế là: nên tính giá trị đó khi ghi document vào index, mỗi lần truy vấn, hay ngay trong ứng dụng trước khi gửi dữ liệu?

Không có một vị trí luôn tốt nhất. Quyết định phụ thuộc vào cách dùng giá trị, tần suất đọc/ghi, độ phức tạp của quy tắc, yêu cầu nhất quán và chi phí vận hành.

- **Tính lúc ingest:** tính một lần khi document được index và lưu kết quả thành field thông thường. Search và aggregation đọc giá trị đã materialize.
- **Tính lúc truy vấn:** giữ dữ liệu nguồn, dùng runtime field hoặc script để tính khi search. Linh hoạt khi thử nghiệm hoặc khi chưa muốn ghi thêm field.
- **Tính trong ứng dụng:** backend hoặc worker tính giá trị theo quy tắc nghiệp vụ rồi gửi kết quả cùng document. Phù hợp khi phép tính là một phần của domain logic hoặc cần tái sử dụng ngoài Elasticsearch.

Bài thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt giá trị nguồn, giá trị dẫn xuất và runtime field.
2. Chọn giữa ingest pipeline, runtime field, script field và tính toán trong ứng dụng.
3. Viết Painless script cơ bản trong ingest context và runtime context.
4. Hiểu cách `runtime_mappings` tham gia query, sort và aggregation.
5. Phân biệt runtime field với `script_fields` chỉ dùng để bổ sung dữ liệu trả về.
6. Đánh giá chi phí CPU, latency, storage và độ nhất quán của từng lựa chọn.
7. Thiết kế cách backfill và cập nhật giá trị dẫn xuất khi dữ liệu nguồn thay đổi.
8. Áp dụng tham số hóa script và kiểm soát quyền để giảm rủi ro vận hành.

> **Phạm vi:** Ví dụ sử dụng Elasticsearch REST API và Kibana Dev Tools Console. Cú pháp API hoặc tính năng cụ thể có thể khác theo phiên bản. Hãy thử trên index thực hành và đối chiếu tài liệu của đúng phiên bản trước khi áp dụng vào production.

## 2. Ba thời điểm tính toán và các khái niệm liên quan

### 2.1. Giá trị nguồn và giá trị dẫn xuất

Giả sử mỗi document đơn hàng có `unit_price_vnd` và `quantity`. Hệ thống cần trường `line_total_vnd` bằng đơn giá nhân số lượng.

- `unit_price_vnd` và `quantity` là dữ liệu nguồn.
- `line_total_vnd` là giá trị dẫn xuất.
- Quy tắc `line_total_vnd = unit_price_vnd × quantity` là logic tính toán.
- Nơi thực thi logic có thể là ứng dụng, ingest pipeline hoặc runtime field.

Giá trị dẫn xuất có thể được lưu vào `_source` và lập chỉ mục như field thông thường, hoặc chỉ được tính khi truy vấn. Hai cách cho kết quả tương tự khi dữ liệu hợp lệ, nhưng có chi phí và vòng đời khác nhau.

### 2.2. So sánh nhanh

| Tiêu chí | Tính lúc ingest | Tính lúc truy vấn | Tính trong ứng dụng |
|---|---|---|---|
| Thời điểm | Khi index document | Khi search | Trước khi gửi document hoặc khi xử lý nghiệp vụ |
| Lưu kết quả | Có, thành field thường | Không bắt buộc; runtime field không materialize vào index | Có thể gửi kết quả vào document |
| Chi phí chính | Write/indexing và storage | CPU/search latency | CPU ứng dụng và đồng bộ logic |
| Query/aggregation | Đọc field đã index | Runtime field dùng được trong query/aggregation được hỗ trợ | Đọc field đã index nếu ứng dụng lưu |
| Linh hoạt đổi quy tắc | Cần cập nhật/reprocess dữ liệu cũ | Có thể đổi script cho request/mapping | Cần triển khai ứng dụng và cập nhật dữ liệu |
| Tái sử dụng ngoài Elasticsearch | Có nếu field được lưu | Thấp, logic nằm trong search | Cao, domain service có thể dùng chung |
| Phù hợp | Giá trị đọc nhiều, quy tắc ổn định | Trường phụ, thử nghiệm, dữ liệu cũ chưa backfill | Quy tắc nghiệp vụ phức tạp, cần kiểm soát giao dịch |

Bảng này mô tả xu hướng chung. Ingest pipeline vẫn có chi phí xử lý lúc ghi; runtime field vẫn có thể hữu ích trên dữ liệu lớn nếu query giới hạn tốt; ứng dụng có thể tính một lần rồi ghi field để Elasticsearch truy vấn nhanh.

### 2.3. Phân biệt runtime field, script field và script query

Ba khái niệm thường bị gọi chung là “script”, nhưng mục đích khác nhau:

- **Runtime field:** khai báo một field được tính khi truy vấn. Nó có thể tham gia các thao tác tương thích như query, sort và aggregation mà không cần lưu giá trị dẫn xuất vào index.
- **`script_fields`:** tính giá trị bổ sung cho từng hit được trả về. Giá trị này chỉ phục vụ response, không trở thành field để query hoặc aggregation.
- **Script query:** dùng biểu thức script để quyết định document có match hay không. Đây là cách linh hoạt nhưng có thể tốn CPU; nếu có thể biểu diễn điều kiện bằng query chuẩn thì nên ưu tiên query chuẩn.

`runtime_mappings` trong một search request là cách khai báo runtime field chỉ cho request đó. Runtime field cũng có thể được khai báo trong mapping để dùng lại ở nhiều request.

### 2.4. Painless và script context

Painless là ngôn ngữ scripting được Elasticsearch thiết kế cho các ngữ cảnh như ingest, runtime field, script field, query và aggregation. Một script chạy trong context cụ thể sẽ có biến và API được phép khác nhau.

| Context | Dữ liệu thường truy cập | Kết quả script |
|---|---|---|
| Ingest processor | `ctx` đại diện cho document đang đi qua pipeline | Sửa `ctx` hoặc metadata của ingest |
| Runtime field | `doc` đọc indexed values/doc values; `params` nhận tham số | Gọi `emit(...)` để phát giá trị field |
| Script field | `doc`, `params` | `return` giá trị bổ sung cho hit |
| Script query | `doc`, `params` | Trả boolean match/no match |
| Script score | `doc`, `params`, `_score` và API theo context | Trả score |

Không sao chép nguyên script từ context này sang context khác. Ví dụ `ctx` trong ingest processor không phải cách truy cập field của runtime field; runtime field dùng `doc` và `emit`.

## 3. Tính toán lúc ingest: materialize giá trị dẫn xuất

### 3.1. Khi nào nên tính lúc ingest?

Chọn ingest-time khi giá trị:

- Được dùng thường xuyên trong filter, range query, sort hoặc aggregation.
- Có công thức ổn định và dễ xác định từ dữ liệu của document.
- Không cần thay đổi theo thời điểm truy vấn hoặc trạng thái bên ngoài.
- Nên được lưu để các client khác nhau đọc cùng một kết quả.
- Có thể tính một lần khi ghi thay vì lặp lại cho mỗi search.

Ví dụ: thành tiền dòng đơn hàng, chuẩn hóa mã, tách trường ngày từ timestamp, tạo nhãn đơn giản hoặc kết hợp một số thuộc tính thành khóa tìm kiếm.

Nếu giá trị phụ thuộc vào tỷ giá hiện tại, chính sách giảm giá theo thời gian hoặc quyền của người dùng đang đăng nhập, hãy cân nhắc nơi sở hữu quy tắc và thời điểm chốt kết quả. Một giá trị được tính lúc ingest sẽ giữ kết quả tại thời điểm đó trừ khi document được cập nhật/reprocess.

### 3.2. Ingest pipeline và script processor

Ingest pipeline gồm các processor chạy trước khi document được index. `script` processor dùng Painless để đọc hoặc sửa document qua `ctx`.

Tạo pipeline tính `line_total_vnd` khi đủ dữ liệu:

~~~http
PUT /_ingest/pipeline/order-total-v1
{
  "description": "Tính thành tiền từ đơn giá và số lượng",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.containsKey('unit_price_vnd') && ctx.unit_price_vnd != null && ctx.containsKey('quantity') && ctx.quantity != null) { ctx.line_total_vnd = ctx.unit_price_vnd * ctx.quantity; } else { ctx.remove('line_total_vnd'); }"
      }
    }
  ]
}
~~~

Script kiểm tra field có tồn tại và không null trước khi nhân. Nếu thiếu dữ liệu, nó xóa giá trị dẫn xuất cũ để tránh giữ lại `line_total_vnd` không còn đúng. Trong hệ thống thật, có thể chọn chính sách khác: từ chối document, gắn cờ dữ liệu không hợp lệ hoặc lưu trạng thái chưa tính. Hãy chọn một quy tắc rõ ràng và theo dõi số document không tính được.

### 3.3. Gắn pipeline vào index

Có thể đặt `default_pipeline` trong index settings để index request tự chạy pipeline mặc định:

~~~http
PUT /orders_ingest_demo
{
  "settings": {
    "default_pipeline": "order-total-v1"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "unit_price_vnd": { "type": "long" },
      "quantity": { "type": "integer" },
      "line_total_vnd": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Hoặc truyền `?pipeline=order-total-v1` vào index/bulk request khi muốn chọn pipeline tường minh. Dùng `default_pipeline` giúp giảm khả năng client quên gọi pipeline; pipeline có thể bị thay đổi theo cấu hình index nên cần quản lý version và kiểm tra khi deploy.

### 3.4. Index document và xác minh giá trị

~~~http
POST /orders_ingest_demo/_bulk?refresh=wait_for
{ "index": { "_id": "O-1001" } }
{ "order_id": "O-1001", "unit_price_vnd": 100000, "quantity": 2, "status": "paid" }
{ "index": { "_id": "O-1002" } }
{ "order_id": "O-1002", "unit_price_vnd": 250000, "quantity": 1, "status": "paid" }
{ "index": { "_id": "O-1003" } }
{ "order_id": "O-1003", "unit_price_vnd": 50000, "quantity": 4, "status": "pending" }
{ "index": { "_id": "O-1004" } }
{ "order_id": "O-1004", "unit_price_vnd": 120000, "quantity": 3, "status": "paid" }
{ "index": { "_id": "O-1005" } }
{ "order_id": "O-1005", "quantity": 2, "status": "pending" }
~~~

Document O-1005 không có `unit_price_vnd`, do đó pipeline không phát sinh `line_total_vnd`. Các giá trị được tính cho bốn document còn lại:

| Order | Đơn giá (VND) | Quantity | Thành tiền (VND) |
|---|---:|---:|---:|
| O-1001 | 100.000 | 2 | 200.000 |
| O-1002 | 250.000 | 1 | 250.000 |
| O-1003 | 50.000 | 4 | 200.000 |
| O-1004 | 120.000 | 3 | 360.000 |
| O-1005 | Thiếu | 2 | Missing |

Xác minh `_source` của document:

~~~http
GET /orders_ingest_demo/_doc/O-1001
~~~

Kết quả phải có `line_total_vnd: 200000`. Kiểm tra thêm O-1005 để xác nhận field dẫn xuất không tồn tại.

### 3.5. Ưu điểm và chi phí của materialization

**Ưu điểm:**

- Query, sort và aggregation đọc field thông thường, thường rẻ hơn việc chạy script trên từng document được xét.
- Giá trị dẫn xuất có thể được dùng bởi nhiều ứng dụng và báo cáo.
- Có thể tạo mapping, validation và index strategy riêng cho field.
- Phép tính chỉ chạy khi document được ghi hoặc reprocess, không lặp lại mỗi lần search.

**Chi phí và trách nhiệm:**

- Tăng dung lượng `_source`, doc values và có thể tăng index size.
- Ghi document chậm hơn do pipeline thực thi.
- Khi quy tắc thay đổi, document cũ không tự tính lại.
- Mọi đường ghi/update phải tuân thủ cùng quy trình tính toán.
- Nếu đầu vào thay đổi mà field dẫn xuất không được cập nhật, dữ liệu bị stale.

### 3.6. Cập nhật dữ liệu nguồn và backfill

Giả sử `unit_price_vnd` hoặc `quantity` thay đổi. `line_total_vnd` phải được tính lại. Đừng chỉ sửa field nguồn rồi để giá trị dẫn xuất cũ tồn tại.

Có ba hướng phổ biến:

1. Backend gửi lại document qua index request có pipeline.
2. Chạy một job reprocess/backfill có kiểm soát để đọc dữ liệu nguồn, tính lại và ghi lại document qua pipeline.
3. Dùng `_reindex` với destination index có pipeline để tạo index mới, kiểm tra kết quả rồi chuyển alias.

Trước khi backfill, hãy xác định snapshot nguồn, tốc độ ghi mới, xử lý concurrent updates, retry và cách tránh ghi đè dữ liệu mới hơn. Với index lớn, thường nên tạo index đích, đồng bộ thay đổi phát sinh trong lúc backfill, xác minh rồi mới chuyển alias. Chi tiết API và cơ chế đồng bộ cần kiểm tra theo phiên bản và kiến trúc triển khai.


## 4. Tính lúc truy vấn: runtime fields và Painless

### 4.1. Khi nào nên dùng runtime field?

Runtime field phù hợp khi muốn thử một field dẫn xuất trước khi materialize, chỉ dùng trong một số dashboard, cần truy vấn dữ liệu cũ chưa backfill hoặc muốn định nghĩa field trong một request. Runtime field không lưu kết quả vào inverted index/doc values như field thường; script được thực thi khi query cần giá trị đó, vì vậy linh hoạt nhưng có thể tăng CPU và latency.

### 4.2. Khai báo runtime field trong search request

Ví dụ tạo runtime field `line_total_calc` từ `unit_price_vnd` và `quantity`:

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "aggs": {
    "calculated_total": {
      "stats": {
        "field": "line_total_calc"
      }
    },
    "missing_calculated_total": {
      "missing": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

Trong runtime context:

- `doc.containsKey('field')` kiểm tra field có trong mapping của shard hay không.
- `doc['field'].size() > 0` kiểm tra document hiện tại có indexed value.
- `doc['field'].value` đọc giá trị đầu tiên; ví dụ giả định mỗi field là single-valued.
- `emit(value)` phát giá trị cho runtime field.
- Nếu điều kiện không thỏa, script không gọi `emit` và document không có giá trị runtime field.

Với dữ liệu lab, bốn đơn hàng có đủ đơn giá và số lượng. `calculated_total.count` bằng 4; tổng là 1.010.000 VND; average là 252.500 VND. O-1005 không phát giá trị vì thiếu đơn giá. Runtime field trong `runtime_mappings` chỉ có hiệu lực ở request hiện tại; request khác phải khai báo lại, trừ khi field được định nghĩa trong mapping.

### 4.3. Dùng runtime field trong query và aggregation

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "query": {
    "range": {
      "line_total_calc": {
        "gte": 200000
      }
    }
  },
  "aggs": {
    "total_stats": {
      "stats": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

Bốn đơn hàng O-1001, O-1002, O-1003 và O-1004 có thành tiền từ 200.000 VND trở lên; O-1003 đúng bằng ngưỡng nên cũng được tính. `total_stats.count` bằng 4. Runtime field có thể làm đầu vào cho query và aggregation, nhưng Elasticsearch phải tính giá trị khi đánh giá điều kiện và metric.

### 4.4. Runtime field ở cấp mapping

Nếu nhiều request cùng dùng field dẫn xuất, có thể khai báo trong mapping:

~~~http
PUT /orders_runtime_demo
{
  "mappings": {
    "properties": {
      "unit_price_vnd": { "type": "long" },
      "quantity": { "type": "integer" }
    },
    "runtime": {
      "line_total_calc": {
        "type": "double",
        "script": {
          "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
        }
      }
    }
  }
}
~~~

Runtime field trong mapping có thể được dùng lại mà không lặp script trong từng request. Script và field trở thành một phần của mapping contract; hãy review, version hóa và kiểm thử như thay đổi mapping khác.

### 4.5. Runtime field và doc values

Script tìm kiếm thường nên đọc `doc['field']` khi field có doc values, nhất là numeric, date và keyword. Doc values là cấu trúc dữ liệu dạng cột được tối ưu cho truy cập theo field khi search, sort và aggregation.

Truy cập `_source` trong script thường tốn chi phí hơn vì có thể phải đọc và giải mã source. Chỉ dùng `_source` khi cần dữ liệu không có trong doc values hoặc cần cấu trúc nguồn. Với text, thường dùng subfield keyword cho aggregation thay vì aggregate trực tiếp trên text.

Nếu query chạy trên nhiều index có mapping khác nhau, kiểm tra field có tồn tại ở từng shard/index. `doc.containsKey` giúp tránh truy cập field chưa được map; `size()` giúp xử lý document không có value.

### 4.6. Kiểu dữ liệu và multi-valued fields

Ví dụ trên giả định đơn giá và số lượng là single-valued. Với field nhiều giá trị, `.value` đọc giá trị đầu tiên theo semantics của doc values; đó có thể không phải giá trị nghiệp vụ mong muốn. Không nhân hai mảng theo vị trí nếu dữ liệu không bảo đảm thứ tự và độ dài tương ứng. Khi logic trở nên phức tạp, hãy tính và lưu cấu trúc kết quả ở ingest hoặc ứng dụng.

## 5. Script fields: tính giá trị chỉ để trả về

### 5.1. Khi nào dùng script_fields?

Dùng `script_fields` khi một giá trị chỉ cần xuất hiện trong response của các hit được trả về, ví dụ hiển thị phép tính nhỏ trên trang chi tiết hoặc tạo nhãn tạm để debug.

~~~http
GET /orders_ingest_demo/_search
{
  "size": 3,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "line_total_preview": {
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { return doc['unit_price_vnd'].value * doc['quantity'].value; } return null;"
      }
    }
  }
}
~~~

Giá trị được trả trong `fields.line_total_preview` của mỗi hit. Script field không được dùng như field đầu vào cho query, sort hoặc aggregation trong cùng request. Nếu cần các thao tác đó, dùng runtime field hoặc lưu field thông thường.

### 5.2. Script field không phải runtime field

| Nhu cầu | Cách dùng |
|---|---|
| Tính field để filter document | Runtime field hoặc materialized field |
| Tính field để group/aggregate | Runtime field hoặc materialized field |
| Sort theo giá trị tính toán | Runtime field hoặc materialized field |
| Chỉ thêm giá trị vào response hits | `script_fields` |
| Dùng lại giá trị cho nhiều client/query | Materialized field hoặc runtime field trong mapping |

Không thêm `script_fields` chỉ để né khai báo runtime field nếu query cần lọc theo kết quả. Script field phục vụ response, không thay thế query semantics.

## 6. Tính trong ứng dụng: đặt logic ở domain layer

### 6.1. Khi nào nên tính trong ứng dụng?

Tính trong ứng dụng phù hợp khi phép tính là quy tắc nghiệp vụ chính thức, cần kiểm tra quyền/trạng thái giao dịch, phụ thuộc dữ liệu từ nhiều dịch vụ, cần dùng chung cho API/event/storage hoặc cần kiểm soát rounding, currency, timezone, thuế và audit trail.

Thành tiền có thể đơn giản, nhưng tổng hóa đơn có thể bao gồm discount theo khách hàng, thuế theo địa bàn, phí vận chuyển, voucher, rounding và thời điểm hiệu lực. Đây thường là domain logic của ứng dụng. Elasticsearch nên nhận kết quả đã được tính theo quy tắc chính thức nếu cần tìm kiếm hoặc aggregation trên nó.

### 6.2. Ví dụ tính tiền trong Java

Với VND được lưu bằng số nguyên, có thể dùng `long` và kiểm tra overflow:

~~~java
long lineTotalVnd = Math.multiplyExact(unitPriceVnd, quantity);
~~~

Với loại tiền có phần thập phân, dùng `BigDecimal` và quy định rounding mode:

~~~java
BigDecimal lineTotal = unitPrice
    .multiply(BigDecimal.valueOf(quantity))
    .setScale(2, RoundingMode.HALF_UP);
~~~

Không dùng `double` cho phép tính tiền cần độ chính xác thập phân. Nếu Elasticsearch chỉ cần thống kê, có thể index số tiền theo đơn vị nhỏ nhất (minor unit) hoặc theo một scale đã thống nhất; tên field và mapping phải ghi rõ đơn vị.

### 6.3. Gửi cả dữ liệu nguồn và kết quả dẫn xuất

Ứng dụng có thể tính trước rồi index cả hai:

~~~http
PUT /orders_app_demo/_doc/O-2001
{
  "order_id": "O-2001",
  "unit_price_vnd": 100000,
  "quantity": 2,
  "line_total_vnd": 200000,
  "calculation_version": "order-pricing-v2"
}
~~~

Giữ dữ liệu nguồn giúp có thể kiểm toán và tính lại. `calculation_version` giúp truy vết quy tắc đã tạo kết quả. Tránh để nhiều service tự tính cùng field theo những phiên bản quy tắc khác nhau; hãy có một domain service hoặc hợp đồng dữ liệu thống nhất.

### 6.4. Ai chịu trách nhiệm khi dữ liệu thay đổi?

Nếu giá hoặc số lượng đổi, ứng dụng phải cập nhật kết quả dẫn xuất trong cùng quy trình ghi. Nếu logic được chia sẻ cho nhiều writer, hãy version hóa quy tắc và có kiểm tra đối chiếu.

Nếu field được tính từ dữ liệu bên ngoài thay đổi độc lập (ví dụ tỷ giá), cần xác định rõ đó là snapshot tại thời điểm giao dịch hay giá trị hiện tại. Không nên tính lại tùy tiện khi search nếu hai câu hỏi nghiệp vụ khác nhau.


## 7. Cách chọn vị trí tính toán

### 7.1. Decision matrix theo cách sử dụng field

| Câu hỏi cần trả lời | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| Giá trị có phải quy tắc nghiệp vụ chuẩn, cần dùng ở nhiều nơi? | Ứng dụng | Domain layer sở hữu quy tắc và test |
| Giá trị cần filter/sort/aggregate với tần suất cao? | Ingest hoặc ứng dụng rồi materialize | Search đọc field đã index |
| Giá trị chỉ phục vụ một truy vấn hoặc dashboard ít dùng? | Runtime field | Không cần thay đổi schema dữ liệu gốc |
| Muốn thử công thức trước khi backfill? | Runtime field | Có thể so sánh kết quả trước khi materialize |
| Chỉ cần bổ sung một con số vào hit trả về? | `script_fields` | Chỉ tính cho hits được trả |
| Giá trị phụ thuộc dữ liệu bên ngoài hoặc transaction? | Ứng dụng | Elasticsearch không phải nơi điều phối nghiệp vụ |
| Quy tắc ổn định, có thể tính từ document khi index? | Ingest pipeline | Tính một lần và tái sử dụng |

Một quy tắc hữu ích: nếu một giá trị dẫn xuất là thành phần quan trọng của nghiệp vụ, hãy để ứng dụng/domain service sở hữu tính đúng đắn. Nếu giá trị là thuộc tính phục vụ tìm kiếm, ingest pipeline có thể materialize nó. Nếu chỉ cần thử nghiệm hoặc truy vấn tạm thời, runtime field là lựa chọn linh hoạt.

### 7.2. Quy trình ra quyết định

1. Xác định field dẫn xuất có cần được lưu lâu dài hay không.
2. Xác định field có tham gia filter, sort, aggregation hoặc chỉ hiển thị.
3. Đo tần suất query và số document phải xét.
4. Xác định công thức có phụ thuộc transaction, thời điểm hoặc dữ liệu bên ngoài không.
5. Chọn nơi sở hữu logic và chính sách cập nhật.
6. So sánh kết quả giữa công thức gốc và field dẫn xuất trên tập mẫu.
7. Benchmark latency, indexing throughput, storage và chi phí vận hành.
8. Ghi lại phiên bản công thức và quy trình backfill/rollback.

### 7.3. Không tính lại cùng một giá trị ở nhiều lớp

Nếu ứng dụng, ingest pipeline và runtime field đều tự triển khai công thức `unit_price × quantity`, ba phiên bản có thể lệch nhau khi một nơi được cập nhật mà nơi khác chưa đổi.

Hãy xác định một nguồn sở hữu công thức chính. Những nơi khác chỉ nên tái hiện công thức khi có mục đích rõ ràng, có test đối chiếu và có version. Với quy tắc nghiệp vụ quan trọng, ứng dụng thường là nguồn chuẩn; ingest hoặc runtime chỉ là cơ chế tạo biểu diễn phù hợp cho tìm kiếm.

## 8. Hiệu năng, khả năng bảo trì và bảo mật

### 8.1. Chi phí của runtime field

Chi phí runtime phụ thuộc vào số document mà query cần xét, số lần script được gọi, độ phức tạp của biểu thức và số aggregation/sort dùng field đó.

Để giảm chi phí:

- Thu hẹp document bằng query/filter chuẩn trước khi dùng runtime field nếu semantics cho phép.
- Chỉ emit giá trị cần thiết; tránh vòng lặp hoặc thao tác chuỗi nặng.
- Ưu tiên `doc`/doc values cho numeric, date và keyword khi phù hợp.
- Tránh nhiều runtime field lồng nhau hoặc lặp cùng một phép tính trong nhiều script.
- Chỉ trả `size` hits cần thiết; không dùng `script_fields` cho hàng nghìn hit nếu không cần.
- Đo p50/p95 latency và CPU trên dữ liệu có quy mô gần production.

Runtime field có thể là giải pháp tốt cho một số truy vấn, nhưng không nên mặc định thay thế field đã materialize nếu truy vấn đó là đường đi nóng.

### 8.2. Script compilation cache và tham số hóa

Elasticsearch biên dịch Painless script và có cơ chế cache script đã biên dịch. Khi giá trị đầu vào thay đổi, hãy truyền qua `params` thay vì ghép giá trị vào chuỗi source. Cách này giúp tái sử dụng source và tránh tạo nhiều script source gần giống nhau.

Ví dụ script query dùng tham số:

~~~http
GET /orders_ingest_demo/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['unit_price_vnd'].size() > 0 && doc['quantity'].size() > 0 && doc['unit_price_vnd'].value * doc['quantity'].value >= params.minimum_total",
        "params": {
          "minimum_total": 200000
        }
      }
    }
  }
}
~~~

Script query trong ví dụ chỉ minh họa cách truyền tham số; với phép tính có thể biểu diễn bằng runtime field và range query hoặc field đã materialize, hãy cân nhắc hai cách đó để query rõ nghĩa và dễ tối ưu hơn.

Stored script giúp quản lý source tập trung và gọi lại bằng ID. Nó giảm việc gửi source lặp lại từ client và thuận tiện kiểm soát version; nó không tự làm phép tính runtime rẻ hơn. Vẫn phải đo số lần thực thi và độ phức tạp script.

### 8.3. Tránh script động từ input người dùng

Không nối trực tiếp text do người dùng gửi vào source Painless. Hãy dùng query DSL chuẩn và `params` cho giá trị. Giới hạn ai được tạo/cập nhật stored scripts và pipeline; chỉ cấp quyền cần thiết.

Painless chạy trong sandbox với API được phép theo từng context, nhưng script vẫn tiêu tốn CPU và có thể làm search chậm. Không xem sandbox là lý do để cho phép mọi người gửi script tùy ý.

### 8.4. Ingest pipeline và lỗi dữ liệu

Pipeline có thể làm index request thất bại nếu script gặp lỗi hoặc dữ liệu không đúng kiểu. Thiết kế rõ cách xử lý:

- Thiếu field: bỏ field dẫn xuất, gắn trạng thái hoặc từ chối document.
- Giá trị null: phân biệt null với field absent theo quy tắc.
- Sai kiểu/giá trị âm: kiểm tra validation theo domain.
- Overflow: chọn kiểu numeric đủ lớn hoặc tính trong ứng dụng với kiểm tra overflow.
- Processor lỗi: theo dõi Bulk item errors và quyết định retry/dead-letter.

Không tự thay dữ liệu thiếu bằng 0 nếu 0 có ý nghĩa nghiệp vụ khác với “chưa biết”. Field missing thường thể hiện sự thiếu dữ liệu trung thực hơn.

### 8.5. Số tiền, thời gian và độ chính xác

- Dùng integer minor units hoặc `long` cho giá trị tiền nguyên như VND.
- Dùng `BigDecimal` ở ứng dụng khi currency có phần thập phân; quy định rounding mode.
- Không dùng `double` cho phép tính tiền yêu cầu chính xác thập phân.
- Chuẩn hóa timezone và lưu timestamp theo quy ước rõ ràng.
- Ghi đơn vị trong tên field, ví dụ `duration_ms`, `price_vnd`, `distance_m`.
- Kiểm tra overflow và giới hạn miền giá trị trước khi ghi index.

### 8.6. Theo dõi và kiểm soát thay đổi

Theo dõi indexing latency, ingest failures, search latency, CPU, script compilation rate/cache behavior và số document thiếu field dẫn xuất. Khi sửa script hoặc pipeline, version hóa ID (ví dụ `order-total-v2`), test trên staging và có kế hoạch xử lý document cũ.


## 9. Lab REST API: so sánh kết quả ở ba thời điểm

Lab dùng index `orders_ingest_demo` và pipeline `order-total-v1` đã tạo ở phần 3. Chạy request trong Kibana Dev Tools Console. Nếu chưa chạy phần ingest, hãy thực hiện các bước tạo pipeline, index và bulk trước. Không xóa index có dữ liệu thật.

### 9.1. Bước 1 — Kiểm tra pipeline bằng simulate

~~~http
POST /_ingest/pipeline/order-total-v1/_simulate
{
  "docs": [
    {
      "_source": {
        "order_id": "O-SIM-1",
        "unit_price_vnd": 100000,
        "quantity": 2
      }
    },
    {
      "_source": {
        "order_id": "O-SIM-2",
        "quantity": 2
      }
    }
  ]
}
~~~

Document đầu phải có `line_total_vnd: 200000`; document thứ hai không có field đó. Simulate giúp kiểm tra pipeline mà không ghi document vào index.

### 9.2. Bước 2 — Query và aggregation trên field đã materialize

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_line_totals": {
      "stats": {
        "field": "line_total_vnd"
      }
    },
    "missing_total": {
      "missing": {
        "field": "line_total_vnd"
      }
    }
  }
}
~~~

Trong nhóm paid có O-1001, O-1002 và O-1004. Kết quả mong đợi: count = 3, sum = 810.000 VND, average = 270.000 VND, missing = 0. Field thông thường cho phép Elasticsearch dùng mapping và doc values của field đã index.

### 9.3. Bước 3 — Tính cùng công thức bằng runtime field

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_line_totals": {
      "stats": {
        "field": "line_total_calc"
      }
    },
    "missing_total": {
      "missing": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

Kết quả phải có cùng count = 3, sum = 810.000 VND và average = 270.000 VND. Hai cách cho cùng giá trị trên sample này, nhưng runtime field tính lại khi search. Trên index lớn, hãy đo chênh lệch latency và CPU thay vì suy ra hiệu năng chỉ từ lab nhỏ.

### 9.4. Bước 4 — Dùng script_fields chỉ cho response

~~~http
GET /orders_ingest_demo/_search
{
  "size": 3,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "line_total_preview": {
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { return doc['unit_price_vnd'].value * doc['quantity'].value; } return null;"
      }
    }
  }
}
~~~

So sánh `fields.line_total_preview` với `_source.line_total_vnd` trong từng hit. Script field chỉ bổ sung giá trị cho response, không tham gia filter hoặc aggregation.

### 9.5. Bước 5 — So sánh kết quả và ghi nhận

| Cách tính | Giá trị cho O-1001 | Có thể filter/aggregate? | Kết quả được lưu thành field thường? |
|---|---:|---|---|
| Ingest pipeline | 200.000 | Có | Có |
| Runtime field | 200.000 | Có, theo hỗ trợ runtime field | Không |
| Script field | 200.000 trong response | Không | Không |
| Ứng dụng | 200.000 | Có nếu gửi field vào index | Có nếu ứng dụng lưu |

Ghi nhận query latency, indexing latency, CPU, Bulk errors và số document thiếu dữ liệu. Với dữ liệu nhỏ, kết quả bằng nhau chỉ xác nhận logic mẫu; quyết định production cần benchmark và kiểm tra update/backfill.

## 10. Lỗi thường gặp và cách chẩn đoán

### 10.1. Runtime field không có giá trị

**Nguyên nhân:** field nguồn không có indexed value, field chưa được map trên một index, script không gọi emit hoặc tên field sai.

**Cách xử lý:** kiểm tra mapping, chạy exists query cho field nguồn, kiểm tra doc.containsKey và doc['field'].size() trước khi đọc value. Xác nhận script dùng đúng runtime context.

### 10.2. Runtime field query chậm

**Nguyên nhân:** query phải tính script trên nhiều document, script có vòng lặp/thao tác nặng hoặc nhiều aggregation cùng dùng field.

**Cách xử lý:** thu hẹp query scope bằng filter chuẩn, đơn giản hóa script, benchmark trên dữ liệu gần production và cân nhắc materialize field nếu đây là truy vấn thường xuyên.

### 10.3. Giá trị runtime khác field đã lưu

**Nguyên nhân:** hai công thức khác phiên bản, một bên xử lý null/multi-value khác bên kia, hoặc dữ liệu nguồn đã thay đổi mà field dẫn xuất chưa cập nhật.

**Cách xử lý:** đối chiếu cùng document ID và cùng source snapshot; version hóa công thức; kiểm thử null, missing, zero, giá trị âm và overflow; chạy reconciliation trước khi chuyển sang materialized field.

### 10.4. Pipeline không tạo field dẫn xuất

**Nguyên nhân:** index request không chạy pipeline dự kiến, default_pipeline sai, script lỗi hoặc document thiếu input.

**Cách xử lý:** kiểm tra pipeline ID và index settings; gọi simulate; kiểm tra lỗi từng item trong Bulk response; xác minh _source sau khi index. Không chỉ nhìn HTTP status tổng của Bulk request.

### 10.5. Field dẫn xuất bị stale sau update

**Nguyên nhân:** đường update không chạy lại logic tính toán hoặc một writer chỉ cập nhật field nguồn.

**Cách xử lý:** chuẩn hóa write path; tính lại trong ứng dụng hoặc gửi lại document qua pipeline theo API được hỗ trợ; chạy backfill có kiểm soát cho dữ liệu cũ. Đối chiếu field dẫn xuất với công thức trên một mẫu.

### 10.6. Script bị biên dịch lặp hoặc quá nhiều source khác nhau

**Nguyên nhân:** ứng dụng tạo source động bằng cách nối giá trị vào chuỗi script.

**Cách xử lý:** giữ source ổn định, truyền biến qua params, dùng stored script khi cần quản lý tập trung và theo dõi script compilation/cache metrics.

### 10.7. Script field không lọc được document

**Nguyên nhân:** script_fields chỉ tính giá trị cho hits được trả về sau query; nó không tạo field tham gia query.

**Cách xử lý:** chuyển logic sang runtime_mappings hoặc materialize field vào index.

### 10.8. Số tiền sai do precision hoặc rounding

**Nguyên nhân:** dùng floating-point cho tiền, không thống nhất minor unit, rounding mode hoặc currency scale.

**Cách xử lý:** tính trong ứng dụng bằng integer/BigDecimal, xác định rounding policy và lưu giá trị theo đơn vị/scale thống nhất.


## 11. Bài tập tự kiểm tra

### Bài 1 — Chọn vị trí tính thành tiền

Một cửa hàng có 20 triệu đơn hàng. Dashboard liên tục lọc và tổng hợp theo thành tiền; công thức chỉ là đơn giá nhân số lượng.

**Đáp án:** Tính và materialize lúc ingest hoặc trong ứng dụng rồi lưu field numeric. Runtime field có thể dùng để kiểm chứng công thức, nhưng chạy lại trên hàng triệu document ở mỗi query thường không phải lựa chọn tối ưu cho đường truy vấn nóng.

### Bài 2 — Chỉ cần hiển thị giá trị phụ

Một trang chi tiết chỉ hiển thị phép tính phụ cho ba hit trả về; không cần lọc hoặc group theo giá trị đó.

**Đáp án:** Có thể dùng `script_fields`. Nếu sau này cần range query hoặc aggregation, chuyển sang runtime field hoặc materialize field.

### Bài 3 — Dữ liệu cũ chưa có field dẫn xuất

Index đã có nhiều document và chưa thể backfill ngay. Một dashboard nội bộ cần xem thử giá trị tính toán trong một vài query.

**Đáp án:** Khai báo `runtime_mappings` trong request để thử công thức và đối chiếu. Khi đã ổn định và được dùng thường xuyên, cân nhắc backfill thành field thường.

### Bài 4 — Quy tắc tính phụ thuộc thuế và voucher

Tổng hóa đơn phụ thuộc địa chỉ giao hàng, thời điểm hiệu lực, quyền lợi khách hàng và voucher.

**Đáp án:** Để ứng dụng/domain service sở hữu logic vì nó phụ thuộc nhiều dữ liệu nghiệp vụ và cần audit. Nếu cần tìm kiếm theo tổng đã chốt, gửi kết quả và calculation version vào Elasticsearch.

### Bài 5 — Vì sao field đã lưu không đổi khi sửa pipeline?

Pipeline phiên bản mới đổi công thức nhưng các document cũ vẫn giữ giá trị cũ.

**Đáp án:** Pipeline chỉ chạy trên các index request được áp dụng pipeline; nó không tự chạy lại trên document đã tồn tại. Cần reprocess/backfill hoặc reindex có kiểm soát.

### Bài 6 — Vì sao script_fields không dùng được trong range query?

Bạn đã khai báo `script_fields.line_total_preview`, sau đó thêm range query trên field đó nhưng không tìm được document.

**Đáp án:** Script field chỉ bổ sung giá trị vào response hits sau khi query xác định document. Dùng runtime field trong `runtime_mappings` hoặc materialize field vào index.

### Bài 7 — Missing khác zero thế nào?

Một đơn hàng thiếu đơn giá; ứng dụng thay thành tiền bằng 0 để pipeline luôn có kết quả.

**Đáp án:** 0 có thể mang nghĩa miễn phí hoặc giá trị thực bằng zero, còn missing có nghĩa chưa có dữ liệu để tính. Chỉ dùng zero nếu đó là quy tắc nghiệp vụ đã xác nhận.

## 12. Checklist trước khi triển khai

- [ ] Đã xác định giá trị là dữ liệu nguồn hay giá trị dẫn xuất.
- [ ] Đã xác định nơi sở hữu quy tắc nghiệp vụ chính thức.
- [ ] Đã kiểm tra giá trị có cần filter, sort, aggregation hay chỉ hiển thị.
- [ ] Đã so sánh ingest-time, runtime field và application-side calculation.
- [ ] Runtime field có kiểm tra field mapping và missing indexed value.
- [ ] Script dùng đúng context: `ctx`, `doc`, `emit` hoặc `return`.
- [ ] Field numeric/date/keyword được đọc qua doc values khi phù hợp.
- [ ] Field multi-valued có semantics rõ ràng.
- [ ] Null, missing, zero, sai kiểu, giá trị âm và overflow có chính sách cụ thể.
- [ ] Script dùng params thay vì ghép input vào source.
- [ ] Không cho người dùng không tin cậy gửi Painless source tùy ý.
- [ ] Pipeline ID và script được version hóa.
- [ ] Mọi write/update path đều cập nhật field dẫn xuất nhất quán.
- [ ] Có kế hoạch backfill/reindex cho dữ liệu cũ.
- [ ] Đã đo indexing throughput, query latency, CPU và storage trên dữ liệu đại diện.
- [ ] Đã theo dõi lỗi từng item của Bulk response.
- [ ] Có kiểm tra đối chiếu field dẫn xuất với công thức nguồn.
- [ ] Có kế hoạch rollback khi thay pipeline hoặc mapping.

## 13. Ghi nhớ trọng tâm

Tính lúc ingest phù hợp với giá trị ổn định, được truy vấn thường xuyên và cần filter/sort/aggregation hiệu quả. Runtime field phù hợp để thử nghiệm, truy vấn dữ liệu cũ hoặc tính toán chỉ dùng trong một số request; nó linh hoạt nhưng phải trả chi phí script khi search. `script_fields` chỉ bổ sung giá trị vào hits trả về, không tham gia query. Tính trong ứng dụng phù hợp với domain logic, transaction, rounding, quyền và quy tắc phụ thuộc nhiều nguồn.

Hãy chọn một nơi sở hữu công thức chính, xác định chính sách missing/null và update, version hóa script/pipeline, kiểm tra bằng cùng một bộ dữ liệu và benchmark trên quy mô thực tế. Khi giá trị dẫn xuất là đường truy vấn nóng, cân nhắc materialize; khi chỉ cần một giá trị tạm thời, runtime field có thể giúp tránh thay đổi dữ liệu gốc.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): pipeline xử lý document trước khi index.
- [Elasticsearch — Script processor](https://www.elastic.co/docs/reference/enrich-processor/script-processor): dùng Painless để sửa document trong ingest pipeline.
- [Elasticsearch — Runtime fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/runtime): khai báo field tính khi truy vấn và sử dụng trong query/aggregation.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): biến và API khả dụng theo từng script context.
- [Elasticsearch — Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields#script-fields): tính field bổ sung trong search response.
- [Elasticsearch — Painless scripting](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-scripting): ngôn ngữ và cách sử dụng Painless.
- [Elasticsearch — Default pipeline setting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/default-pipeline): cấu hình pipeline mặc định cho index.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): tạo index đích từ dữ liệu hiện có và áp dụng quy trình reindex.
