# Ngôn ngữ Painless và các ngữ cảnh thực thi

## 1. Painless là gì?

Painless là ngôn ngữ scripting mặc định của Elasticsearch, được thiết kế để thực thi các phép tính và thao tác dữ liệu trong những điểm mở rộng của Elasticsearch. Cú pháp có nhiều nét giống Java, chạy trên JVM và được biên dịch thành bytecode trước khi thực thi.

Painless được dùng trong nhiều công việc:

- Tính điểm relevance tùy chỉnh khi tìm kiếm.
- Tạo giá trị field động tại thời điểm query bằng runtime fields.
- Trả thêm giá trị tính toán cho từng hit bằng script fields.
- Sắp xếp document theo công thức riêng.
- Kiểm tra điều kiện bằng script query.
- Biến đổi document trong ingest pipeline.
- Thêm, sửa hoặc xóa field qua Update API, Update By Query và Reindex API.
- Tính toán metric hoặc pipeline aggregation.
- Viết điều kiện và transform cho Watcher.

Điểm quan trọng nhất khi học Painless là **execution context (ngữ cảnh thực thi)**. Cùng một đoạn cú pháp có thể hợp lệ trong context này nhưng không hợp lệ ở context khác, vì mỗi context quy định:

1. Biến nào được cung cấp, ví dụ **doc**, **ctx**, **params**, **_score**, **state**.
2. Những lớp Java và phương thức nào được phép gọi.
3. Script được phép đọc hoặc sửa dữ liệu nào.
4. Kiểu kết quả mà script phải trả về, ví dụ **boolean**, **double**, **String**, **void** hoặc giá trị do **emit()** phát ra.

Ví dụ, runtime field script phải gọi emit(value) để tạo giá trị field; score script phải trả về một số; script query phải trả về boolean; ingest script sửa document thông qua ctx; update script sửa ctx._source. Không thể lấy một script của context này rồi dán nguyên vào context khác mà không kiểm tra các quy tắc đó.

Bài thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối cú pháp Painless, kiểu dữ liệu, collections, doc values, _source, runtime fields, script fields, scoring, sorting, ingest, update, aggregations, bảo mật, hiệu năng và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Mô tả Painless, sandbox, compilation và API allowlist.
2. Đọc cú pháp Java-like, def, kiểu dữ liệu, Map/List và vòng lặp.
3. Phân biệt doc, params['_source'] và ctx._source.
4. Nhận biết input, side effects và return type của các context quan trọng.
5. Viết runtime field bằng emit() và kiểm tra field thiếu dữ liệu.
6. Dùng script fields, script query, script score và script sort đúng mục đích.
7. Biến đổi document bằng ingest pipeline và Update API.
8. Viết bucket script và hiểu các giai đoạn scripted metric.
9. Dùng params và stored scripts để tái sử dụng mã đã biên dịch.
10. Kiểm soát script types, script contexts và expensive queries.
11. Chẩn đoán lỗi compile/runtime và tối ưu chi phí script.
12. Tích hợp Painless với Elasticsearch Java API Client và Spring Data Elasticsearch.

**Quy tắc cần nhớ:** context quyết định biến, quyền và kiểu trả về. Trước khi viết script, hãy xác định script chạy ở đâu và đọc tài liệu context tương ứng.

## 2. Mô hình Painless và compilation

### 2.1. Từ source đến bytecode

Một script Painless thường được gửi trong request JSON hoặc được lưu dưới dạng stored script. Elasticsearch phân tích cú pháp, kiểm tra các API được phép, biên dịch source thành bytecode và thực thi trong context của thao tác gọi script.

~~~mermaid
flowchart TD
    A["Script source + params"] --> B["Chọn execution context"]
    B --> C["Parse và kiểm tra cú pháp"]
    C --> D["Kiểm tra API allowlist"]
    D --> E["Compile thành JVM bytecode"]
    E --> F["Script cache"]
    F --> G["Thực thi trên document / bucket"]
    G --> H["Giá trị, score hoặc side effect"]
~~~

Elasticsearch cache các script đã biên dịch để tránh compile lại mỗi lần request. Khi source không đổi, các request có thể tái sử dụng compiled script. Thay đổi giá trị đầu vào nên được truyền qua params thay vì sửa source.

### 2.2. Painless giống Java ở điểm nào?

Painless hỗ trợ nhiều cấu trúc quen thuộc:

- Biến có kiểu như int, long, double, boolean, String.
- Biểu thức số học, logic và so sánh.
- if, else, for, while, return.
- Mảng, Map, List và một số API collection.
- Hàm và lambda trong phạm vi được hỗ trợ.
- Các lớp Java được context cho phép.

Ví dụ:

~~~java
long quantity = 3L;
double price = 125000.0;
double total = quantity * price;

if (total >= 300000.0) {
    return "bulk";
}

return "single";
~~~

Đây là cú pháp Painless dùng trong context có kiểu trả về tương thích với String, chẳng hạn script field. Cùng code đó sẽ không phù hợp với runtime field kiểu long hoặc score context.

### 2.3. Painless không phải toàn bộ Java

Painless dùng cú pháp quen thuộc nhưng không mở toàn bộ JVM cho script. Một số khác biệt:

- Chỉ các lớp, phương thức và field nằm trong allowlist mới được phép.
- Không được dùng reflection tùy ý.
- Không truy cập tùy ý filesystem, network, process hoặc system resources.
- Không được tạo luồng thực thi tùy ý.
- Một số Java APIs có thể không khả dụng trong một context dù context khác hỗ trợ.
- Kiểu trả về và biến được cấp phụ thuộc context.

Mục tiêu là cho phép logic nghiệp vụ có kiểm soát trong Elasticsearch mà không biến script thành chương trình tùy ý chạy trên node.

### 2.4. Context quyết định khả năng truy cập

Không giả định mọi biến đều có trong mọi script:

| Biến | Vai trò thường gặp | Context tiêu biểu |
|---|---|---|
| params | Giá trị do request truyền vào, chỉ đọc | Hầu hết context |
| doc | Field values của document hiện tại qua doc values | Search, sort, score, runtime, aggregation |
| params['_source'] | JSON document được đọc dưới dạng Map/List | Script field, runtime field và một số search contexts |
| ctx | Map đại diện document/context có thể sửa trong một số context | Ingest, update, update by query, reindex |
| ctx._source | Nội dung document được lưu, có thể sửa trong update contexts | Update, update by query, reindex |
| _score | Score hiện tại của document | Score, sort và context có hỗ trợ |
| state | Trạng thái tích lũy của một shard | Scripted metric init/map/combine |
| states | Kết quả combine từ các shard | Scripted metric reduce |
| emit() | Phát ra giá trị runtime field | Runtime field |

Một script chỉ được dùng các biến mà context cụ thể cung cấp. Khi gặp lỗi Variable is not defined, trước hết hãy kiểm tra context và tài liệu biến của context đó.

## 3. Cú pháp, kiểu dữ liệu và collections

### 3.1. Khai báo biến

Có thể khai báo kiểu rõ ràng:

~~~java
int retryCount = 3;
long amountMinor = 1250000L;
double conversionRate = 0.125;
boolean active = true;
String category = "audio";
~~~

Kiểu rõ ràng giúp đọc code và phát hiện lỗi chuyển kiểu sớm. Painless cũng hỗ trợ def cho biến có kiểu xác định tại runtime:

~~~java
def value = params['threshold'];
def source = params['_source'];
~~~

def tiện khi xử lý Map/List hoặc dữ liệu JSON có cấu trúc không cố định. Tuy nhiên, lạm dụng def có thể làm lỗi kiểu chỉ xuất hiện khi script chạy trên document thực.

### 3.2. Chuyển kiểu và phép chia

Cẩn thận với phép chia số nguyên. Nếu cả hai toán hạng là số nguyên, kết quả có thể bị cắt phần thập phân.

~~~java
long revenue = 1000L;
long orders = 3L;

double average = (double) revenue / orders;
return average;
~~~

Trong các công thức tỷ lệ, phần trăm và trung bình, hãy chuyển một toán hạng sang double trước khi chia.

Với số tiền, nên lưu theo đơn vị nhỏ nhất (ví dụ đồng hoặc cent) dưới dạng integer/long để tránh sai số floating point. Chỉ chuyển sang double khi thực hiện công thức cần phần thập phân và xác định rõ quy tắc làm tròn.

### 3.3. Map và List

Painless hỗ trợ truy cập collection theo cú pháp ngắn:

~~~java
def order = params['order'];
def status = order.status;
def firstItem = order.items[0];
~~~

Cú pháp tương đương với việc truy cập key của Map và index của List trong các trường hợp tương ứng. Có thể dùng map['key'] khi key có dấu chấm, ký tự đặc biệt hoặc cần biểu đạt rõ ràng.

Trong ingest/update context, ctx và ctx._source là các cấu trúc Map/List biểu diễn JSON. Ví dụ:

~~~java
ctx._source.status = "processed";
ctx._source.audit = [
    "actor": params['actor'],
    "reason": params['reason']
];
~~~

Không nhầm Map của _source với doc values. doc dùng cách truy cập field đã được index/doc values; _source giữ cấu trúc JSON ban đầu.

### 3.4. Vòng lặp

Ví dụ duyệt một List:

~~~java
long total = 0L;

for (value in params['amounts']) {
    total += (long) value;
}

return total;
~~~

Vòng lặp hữu ích cho logic nhỏ trên một collection giới hạn. Tránh lặp qua mảng rất lớn hoặc tạo vòng lặp lồng nhau trên mỗi document trong search context.

### 3.5. So sánh và equality

Painless hỗ trợ các toán tử quen thuộc như +, -, *, /, %, &&, ||, !, >, >=, <, <=.

Với object, == thường kiểm tra equality theo nội dung (equals) trong các trường hợp được hỗ trợ. === dùng để so sánh identity/reference. Với chuỗi, nên dùng == để so sánh nội dung:

~~~java
if (doc['status'].value == 'published') {
    return true;
}
return false;
~~~

Không dùng so sánh reference cho hai chuỗi chỉ vì chúng có cùng nội dung.

### 3.6. Hàm và biểu thức

Có thể tách logic thành hàm để giảm lặp trong một script:

~~~java
double marginRate(double revenue, double cost) {
    if (revenue <= 0.0) {
        return 0.0;
    }

    return (revenue - cost) / revenue;
}

return marginRate(params.revenue, params.cost);
~~~

Hàm trong Painless vẫn chịu giới hạn của context. Hàm chỉ giúp tổ chức logic; nó không làm script chạy một lần thay vì chạy trên từng document.

## 4. Đọc dữ liệu: doc, _source và ctx._source

Đây là phần quan trọng nhất khi chuyển script giữa các context.

### 4.1. doc: truy cập field qua doc values

Trong search, sort, score và nhiều aggregation contexts, doc cung cấp field values của document hiện tại:

~~~java
long price = doc['price_minor'].value;
~~~

doc có các đặc điểm:

- Chỉ đọc.
- Truy cập field qua dữ liệu đã index/doc values.
- Thích hợp cho keyword, numeric, date và field có doc values.
- Không phải JSON tree nguyên bản.
- Với field multi-valued, .value lấy một giá trị; có thể dùng .get(index) để lấy phần tử cụ thể.
- Cần kiểm tra field có giá trị trước khi đọc .value.

Kiểm tra an toàn:

~~~java
if (doc['price_minor'].size() == 0) {
    return 0L;
}

return doc['price_minor'].value;
~~~

Field không tồn tại trong mapping hoặc không có doc value có thể gây lỗi khi truy cập. Với text field, hãy dùng keyword subfield hoặc dữ liệu phù hợp thay vì mặc định rằng doc['title'] có thể đọc như chuỗi.

### 4.2. _source: cấu trúc JSON gốc

_source chứa document JSON được gửi lúc index. Trong một số search contexts như script fields/runtime fields, có thể truy cập nội dung này qua:

~~~java
def title = params['_source']['title'];
~~~

_source hữu ích khi cần đọc cấu trúc JSON hoặc object lồng nhau mà doc values không biểu diễn trực tiếp. Tuy nhiên, đọc _source thường tốn chi phí hơn so với truy cập doc values.

Đừng đọc toàn bộ _source trong script nếu chỉ cần một field numeric có doc values.

### 4.3. ctx._source: document có thể sửa

Trong update contexts, ctx._source là Map/List chứa document được phép sửa:

~~~java
ctx._source.status = "archived";
ctx._source.archived_at = ctx._now;
~~~

Khác với doc, ctx._source cho phép thay đổi dữ liệu document trong các context hỗ trợ side effects như update, update by query hoặc reindex.

Trong ingest context, document hiện tại được đại diện bởi ctx trực tiếp:

~~~java
ctx.normalized_title = ctx.title.toLowerCase().trim();
~~~

Ingest context không cần ctx._source.title; field nằm ngay trong ctx.

### 4.4. Bảng phân biệt nhanh

| Cách truy cập | Dữ liệu | Đọc | Sửa | Dùng khi |
|---|---|---:|---:|---|
| doc['field'] | Field values đã index/doc values | Có | Không | Search, score, sort, runtime, aggregation |
| params['_source'] | JSON gốc dạng Map/List | Có | Không | Script field/runtime hoặc context hỗ trợ |
| ctx | Document trong ingest pipeline | Có | Có | Biến đổi trước khi index |
| ctx._source | JSON gốc của document update/reindex | Có | Có | Update, update by query, reindex |

Không thay doc bằng ctx._source theo thói quen. Context có thể không cung cấp biến đó và kiểu dữ liệu của hai cách truy cập khác nhau.

## 5. Execution context là hợp đồng của script

### 5.1. Bảng các context thường gặp

| Context | Dùng cho | Input chính | Kiểu kết quả / side effect |
|---|---|---|---|
| field | Script fields | doc, params, params['_source'] | Trả Object cho hit |
| runtime | Runtime fields | doc, params, params['_source'] | Gọi emit(value), không return giá trị |
| score | Script score/function score | doc, params, _score | Trả double không âm |
| filter | Script query | doc, params | Trả boolean |
| sort | Script sort | doc, params, _score | Trả double hoặc String theo sort type |
| ingest | Script processor | ctx, params | Sửa document trong ctx, không return |
| update | Update API | ctx._source, ctx.op, params | Sửa document hoặc đổi operation |
| update_by_query | Update By Query | ctx._source, ctx.op, params | Sửa document khớp query |
| reindex | Reindex API | ctx._source, metadata và params | Biến đổi document đích |
| bucket_script | Pipeline aggregation | params chứa bucket paths | Trả numeric value |
| bucket_selector | Lọc bucket | params chứa bucket paths | Trả boolean |
| scripted_metric | Metric aggregation tùy chỉnh | state, doc, states, params tùy phase | Giá trị tổng hợp qua các phase |

Bảng này là bản đồ định hướng. Mỗi context còn có các biến và API chi tiết riêng; khi triển khai, hãy kiểm tra tài liệu context tương ứng với phiên bản Elasticsearch đang chạy.

### 5.2. Vì sao context quan trọng?

Giả sử có công thức:

~~~java
return doc['gross_minor'].value - doc['cost_minor'].value;
~~~

Công thức này có thể dùng trong script field vì context đó cho phép đọc doc và trả Object. Nếu chuyển sang runtime field, phải phát giá trị bằng emit(...). Nếu chuyển sang ingest, phải đọc các field trong ctx và gán field mới. Nếu chuyển sang update, phải sửa ctx._source.

Cùng một phép tính nghiệp vụ nhưng cách viết và thời điểm thực thi khác nhau.

## 6. Script fields: tính giá trị trong fetch phase

### 6.1. Script fields dùng để làm gì?

script_fields thêm giá trị tùy chỉnh vào phần fields của mỗi hit sau khi Elasticsearch đã chọn document. Chúng phù hợp khi frontend cần một giá trị tính toán chỉ để hiển thị cho một số hit được trả về.

Ví dụ tính margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 5,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "margin_minor": {
      "script": {
        "lang": "painless",
        "source": "if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) return null; return doc['gross_minor'].value - doc['cost_minor'].value;"
      }
    }
  }
}
~~~

Script trả null nếu thiếu một trong hai field. Trong response, giá trị script field xuất hiện trong hits.hits[].fields, thường dưới dạng mảng.

### 6.2. Script field không phải runtime field

Script field chỉ trang trí các hits đã được chọn ở fetch phase. Không thể dùng nó như field để lọc document trước khi chọn hits hoặc làm aggregation.

Nếu cần field tính toán tham gia query/filter, aggregation, sort hoặc truy xuất qua fields theo runtime mapping, hãy cân nhắc runtime field. Nếu phép tính được dùng thường xuyên và có thể materialize, có thể lưu field thật trong ingest pipeline.

### 6.3. Chỉ trả dữ liệu cần thiết

Script field không nên dùng để tính một object lớn hoặc lặp qua nhiều dữ liệu không cần thiết. Hãy giới hạn size, chỉ trả những script fields mà client cần và tránh dùng _source khi doc values đủ đáp ứng.

## 7. Runtime fields: field tính tại query time

### 7.1. Runtime field là gì?

Runtime field là field được tính khi query chạy thay vì lưu sẵn trong inverted index/doc values. Có thể định nghĩa runtime field:

- Trong mapping của index để tái sử dụng.
- Trong runtime_mappings của một search request để phục vụ một truy vấn cụ thể.

Runtime fields có thể tham gia query, filter, aggregation, sort và được lấy qua fields. Chúng giúp thêm field vào schema mà không cần reindex document, nhưng chi phí tính toán được trả ở query time.

### 7.2. Runtime field dùng emit()

Runtime field script không trả giá trị bằng return. Nó gọi emit(value) để phát ra một hoặc nhiều giá trị phù hợp với kiểu field.

Ví dụ mapping-level runtime field tính margin:

~~~http
PUT lab_painless_orders_001/_mapping
Content-Type: application/json

{
  "runtime": {
    "margin_minor": {
      "type": "long",
      "script": {
        "source": """
          if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
            return;
          }

          emit(doc['gross_minor'].value - doc['cost_minor'].value);
        """
      }
    },
    "margin_rate": {
      "type": "double",
      "script": {
        "source": """
          if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
            return;
          }

          long gross = doc['gross_minor'].value;
          if (gross <= 0) {
            return;
          }

          double rate = (double)(gross - doc['cost_minor'].value) / gross;
          emit(rate);
        """
      }
    }
  }
}
~~~

Trong runtime context:

- emit là phương thức bắt buộc để tạo giá trị.
- Có thể gọi emit nhiều lần nếu runtime field có nhiều giá trị.
- Không được gọi emit(null).
- Nếu field nguồn thiếu hoặc không hợp lệ, bỏ qua emit.
- Kiểu giá trị emit phải tương thích với type của runtime field.

### 7.3. Truy vấn runtime field

Sau khi mapping được cập nhật, có thể lấy field như field thông thường:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "range": {
      "margin_minor": {
        "gte": 100000
      }
    }
  },
  "fields": [
    "order_id",
    "margin_minor",
    "margin_rate"
  ],
  "_source": [
    "order_id",
    "gross_minor",
    "cost_minor"
  ]
}
~~~

Runtime field cũng có thể dùng trong aggregation:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "average_margin_rate": {
      "avg": {
        "field": "margin_rate"
      }
    }
  }
}
~~~

Elasticsearch chạy script để tính giá trị runtime cho document tham gia aggregation. Nếu query nền quá rộng, chi phí có thể đáng kể.

### 7.4. Runtime mapping ở cấp request

Nếu chỉ cần field cho một truy vấn, không nhất thiết phải thay đổi mapping:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "order_size": {
      "type": "keyword",
      "script": {
        "source": """
          if (doc['quantity'].size() == 0) {
            return;
          }

          long quantity = doc['quantity'].value;

          if (quantity == 1) {
            emit('single');
          } else if (quantity <= 3) {
            emit('small');
          } else {
            emit('bulk');
          }
        """
      }
    }
  },
  "size": 10,
  "fields": [
    "order_size"
  ],
  "aggs": {
    "orders_by_size": {
      "terms": {
        "field": "order_size"
      }
    }
  }
}
~~~

Request-level runtime field chỉ tồn tại trong request đó. Nó không thay đổi mapping lâu dài.

### 7.5. Runtime field hay indexed field?

| Tiêu chí | Runtime field | Indexed/materialized field |
|---|---|---|
| Thời điểm tính | Query time | Ingest/update time |
| Reindex dữ liệu cũ | Không cần để bắt đầu dùng | Cần backfill/reindex nếu field mới phải có trên dữ liệu cũ |
| Dung lượng index | Không thêm giá trị runtime vào index như field vật lý | Tốn dung lượng index/doc values |
| Query/filter/aggregation | Linh hoạt nhưng có chi phí script | Thường nhanh hơn |
| Khi logic thay đổi | Sửa script/mapping | Cần cập nhật dữ liệu đã lưu |
| Phù hợp | Khám phá dữ liệu, logic ít dùng, chuyển đổi dần | Field thường xuyên query, filter, sort hoặc aggregate |

Một chiến lược thực tế là dùng runtime field để kiểm chứng logic và khám phá dữ liệu. Khi công thức ổn định và được sử dụng thường xuyên, hãy materialize field qua ingest hoặc backfill.

## 8. Score context: tùy chỉnh relevance

### 8.1. Score script làm gì?

Score context được dùng trong script_score hoặc function_score để tính score mới cho document đã được query con chọn. Context cung cấp doc, params và _score.

Script phải trả về một số double không âm. Score âm sẽ gây lỗi.

Ví dụ tăng điểm theo popularity:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": "tai nghe"
              }
            }
          ],
          "filter": [
            {
              "term": {
                "tenant_id": "tenant-a"
              }
            },
            {
              "term": {
                "status": "paid"
              }
            }
          ]
        }
      },
      "script": {
        "source": """
          double baseScore = _score;
          long popularity = doc['popularity'].size() == 0
            ? 0L
            : doc['popularity'].value;

          return baseScore * (1.0 + Math.log(1.0 + popularity) * params.factor);
        """,
        "params": {
          "factor": 0.05
        }
      }
    }
  }
}
~~~

Query con lọc document theo nội dung, tenant và trạng thái. Script chỉ điều chỉnh score của các document đã qua query con.

### 8.2. Không thay query bằng script nếu query DSL đã đủ

Nếu cần điều kiện đơn giản như price_minor >= 500000, dùng range query. Nếu cần match text, dùng match query. Nếu cần filter theo keyword, dùng term query.

Script scoring phù hợp với công thức tùy chỉnh mà query DSL hoặc function score built-in không biểu đạt được. Đặt script trên tập document quá lớn có thể làm search chậm vì script cần chạy trên nhiều candidate.

### 8.3. Dùng _score cẩn thận

Nếu script dùng _score, đó là score do query con tính. Có thể nhân, cộng hoặc biến đổi score, nhưng phải giữ kết quả không âm.

Đừng giả định score mới cùng scale với BM25 hoặc các score của model khác. Khi kết hợp nhiều tín hiệu, cần đánh giá thứ hạng bằng query set có nhãn.

## 9. Filter context: script query trả về boolean

### 9.1. Script query

Script query cho phép viết điều kiện tùy chỉnh trả về true hoặc false:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "script": {
            "script": {
              "source": """
                if (doc['gross_minor'].size() == 0) {
                  return false;
                }

                return doc['gross_minor'].value >= params.minimum;
              """,
              "params": {
                "minimum": 500000
              }
            }
          }
        }
      ]
    }
  }
}
~~~

Filter context không tạo relevance score; script chỉ quyết định document có thỏa điều kiện hay không.

### 9.2. Script query có chi phí

Script query có thể chạy trên nhiều document và thường được coi là expensive query. Nếu có thể diễn đạt điều kiện bằng term/range/exists query, hãy dùng query DSL native.

Script query hữu ích khi điều kiện phụ thuộc công thức nhiều field hoặc logic không thể biểu đạt bằng query DSL. Hãy giới hạn tập document bằng các filter native trước khi chạy script.

## 10. Sort context: sắp xếp bằng công thức

### 10.1. Script sort

Sort context yêu cầu script trả về double hoặc String theo type của script sort.

Ví dụ sắp xếp theo margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "desc",
        "script": {
          "lang": "painless",
          "source": """
            if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
              return 0.0;
            }

            return (double)(doc['gross_minor'].value - doc['cost_minor'].value);
          """
        }
      }
    }
  ]
}
~~~

### 10.2. Script sort và runtime field

Nếu cùng công thức được dùng cho query, aggregation và sort, runtime field có thể giúp tái sử dụng logic. Nếu chỉ sort một truy vấn đặc biệt, script sort có thể đủ.

Khi một field luôn được dùng để sort, indexed field với doc values thường phù hợp hơn vì Elasticsearch có thể dùng cấu trúc dữ liệu đã chuẩn bị thay vì tính lại công thức cho mỗi document.

## 11. Ingest context: biến đổi document trước khi index

### 11.1. Script processor

Ingest pipeline chạy các processor tuần tự trước khi document được ghi vào index. Script processor dùng Painless trong ingest context và nhận document thông qua ctx.

Trong ingest context:

- ctx là Map/List chứa các field của document.
- params chứa giá trị truyền vào pipeline.
- Script có thể thêm, sửa hoặc xóa field.
- Script không trả về giá trị; thay đổi ctx là side effect.
- ctx['_index'] có thể được sửa để thay đổi index đích khi use case cho phép.

Ví dụ pipeline tạo field margin_minor và chuẩn hóa title:

~~~http
PUT _ingest/pipeline/lab_order_enrichment
Content-Type: application/json

{
  "description": "Tạo field dẫn xuất và chuẩn hóa title",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "params": {
          "default_status": "pending"
        },
        "source": """
          if (ctx.title != null) {
            ctx.normalized_title = ctx.title.toLowerCase().trim();
          }

          if (ctx.gross_minor != null && ctx.cost_minor != null) {
            ctx.margin_minor = ctx.gross_minor - ctx.cost_minor;
          }

          if (ctx.status == null) {
            ctx.status = params.default_status;
          }
        """
      }
    }
  ]
}
~~~

### 11.2. Test pipeline bằng _simulate

Trước khi áp dụng pipeline vào luồng ingest thật, dùng simulate:

~~~http
POST _ingest/pipeline/lab_order_enrichment/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-100",
        "title": "  Tai Nghe Bluetooth  ",
        "gross_minor": 1200000,
        "cost_minor": 800000
      }
    }
  ]
}
~~~

Kết quả kỳ vọng có:

- normalized_title: tai nghe bluetooth.
- margin_minor: 400000.
- status: pending.

Simulate giúp kiểm tra script và cấu trúc output mà không cần ghi document vào index.

### 11.3. Khi nào tính ở ingest?

Tính ở ingest phù hợp khi:

- Giá trị được dùng thường xuyên trong search/filter/sort/aggregation.
- Logic tương đối ổn định.
- Muốn giảm chi phí tính lặp lại ở query time.
- Có thể chấp nhận lưu thêm field.
- Có kế hoạch backfill document cũ khi thay công thức.

Nếu công thức thay đổi, field đã materialize không tự cập nhật. Cần reprocess dữ liệu hoặc dùng Update By Query/Reindex theo kế hoạch.

## 12. Update context: sửa document đã lưu

### 12.1. Update API

Update context cho phép thay đổi một document bằng ctx._source. Context có thêm metadata như ctx._id, ctx._index, ctx._version, ctx._now, ctx._routing và ctx.op theo quyền truy cập của context.

Ví dụ đánh dấu một đơn hàng đã kiểm tra:

~~~http
POST lab_painless_orders_001/_update/o-001
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": """
      ctx._source.reviewed = true;
      ctx._source.reviewed_at = ctx._now;
    """
  }
}
~~~

ctx._source là dữ liệu được sửa. ctx._now là timestamp hiện tại tính bằng milliseconds.

### 12.2. Dùng params thay giá trị hard-code

~~~http
POST lab_painless_orders_001/_update/o-001
Content-Type: application/json

{
  "script": {
    "source": """
      if (ctx._source.quantity == null) {
        ctx._source.quantity = 0;
      }

      ctx._source.quantity += params.increment;
    """,
    "params": {
      "increment": 2
    }
  }
}
~~~

Nếu cần cập nhật nhiều document với cùng logic, Update By Query có thể phù hợp hơn.

### 12.3. ctx.op

Trong update context, ctx.op điều khiển operation:

- index: ghi lại document đã sửa (mặc định).
- none: bỏ qua document, không tạo update.
- delete: xóa document hiện tại.

Ví dụ chỉ cập nhật nếu document chưa được review:

~~~java
if (ctx._source.reviewed == true) {
    ctx.op = 'none';
} else {
    ctx._source.reviewed = true;
}
~~~

Dùng none khi script xác định document không cần thay đổi. Không dùng delete nếu không có điều kiện nghiệp vụ rõ ràng.

## 13. Update By Query và Reindex contexts

### 13.1. Update By Query

Update By Query tìm các document khớp query, sau đó chạy script trong update-by-query context trên từng document. Ví dụ chuyển các order đang pending sang trạng thái expired:

~~~http
POST lab_painless_orders_001/_update_by_query
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "pending"
          }
        },
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": """
      ctx._source.status = params.new_status;
      ctx._source.status_changed_at = ctx._now;
    """,
    "params": {
      "new_status": "expired"
    }
  }
}
~~~

Query xác định document nào được cập nhật; script xác định cách sửa từng document.

Update By Query có thể tác động đến số lượng document lớn, tạo indexing/merge load và gặp version conflicts. Hãy filter chặt, kiểm thử trên tập nhỏ và đặt concurrency/throttle phù hợp.

### 13.2. Reindex context

Reindex API đọc document từ index nguồn và ghi sang index đích. Script có thể sửa ctx._source hoặc metadata trước khi ghi.

Ví dụ chuyển tên field cũ sang field mới:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "orders-v1"
  },
  "dest": {
    "index": "orders-v2"
  },
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('legacy_total')) {
        ctx._source.gross_minor = ctx._source.remove('legacy_total');
      }
    """
  }
}
~~~

Đây là ví dụ minh họa migration. Trước khi chạy trên dữ liệu thật, cần kiểm tra mapping đích, số document, khả năng rollback và tác động tài nguyên. Reindex script không thay thế bước thiết kế schema.

## 14. Aggregation contexts

### 14.1. Bucket script

bucket_script là pipeline aggregation dùng các metric đã tính trong bucket để tạo một giá trị dẫn xuất.

Ví dụ doanh thu trừ chi phí theo category:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "gross_minor"
          }
        },
        "cost": {
          "sum": {
            "field": "cost_minor"
          }
        },
        "margin": {
          "bucket_script": {
            "buckets_path": {
              "revenue_value": "revenue",
              "cost_value": "cost"
            },
            "script": "params.revenue_value - params.cost_value"
          }
        }
      }
    }
  }
}
~~~

Trong bucket script context, params có cả các giá trị được ánh xạ qua buckets_path. Script trả về numeric value.

### 14.2. Bucket selector

bucket_selector dùng kết quả metric để quyết định bucket nào được giữ lại:

~~~json
{
  "bucket_selector": {
    "buckets_path": {
      "margin_value": "margin"
    },
    "script": {
      "source": "params.margin_value > params.minimum",
      "params": {
        "minimum": 100000
      }
    }
  }
}
~~~

Script phải trả boolean. Bucket selector là pipeline aggregation chạy sau khi các aggregation cần thiết đã tính xong; nó lọc kết quả bucket nhưng không loại bỏ toàn bộ chi phí tạo bucket ban đầu.

### 14.3. Scripted metric aggregation

Scripted metric aggregation cho phép xây phép tính map/reduce tùy chỉnh qua bốn phase:

1. init_script: khởi tạo state một lần trên mỗi shard.
2. map_script: chạy cho từng document phù hợp trên shard và cập nhật state.
3. combine_script: gom state cục bộ thành kết quả shard.
4. reduce_script: hợp nhất các kết quả shard thành kết quả cuối cùng.

Ví dụ tính tổng margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "total_margin": {
      "scripted_metric": {
        "init_script": "state.total = 0L",
        "map_script": """
          if (doc['gross_minor'].size() != 0 && doc['cost_minor'].size() != 0) {
            state.total += doc['gross_minor'].value - doc['cost_minor'].value;
          }
        """,
        "combine_script": "return state.total",
        "reduce_script": """
          long total = 0L;

          for (shard_total in states) {
            total += shard_total;
          }

          return total;
        """
      }
    }
  }
}
~~~

state là dữ liệu shard-local được map và combine script dùng. states là danh sách kết quả từ các shard ở reduce phase.

Scripted metric mạnh nhưng có thể dùng nhiều bộ nhớ, đặc biệt khi state giữ danh sách hoặc object lớn. Nếu sum, avg, min, max, value_count hoặc bucket_script giải quyết được bài toán, hãy ưu tiên aggregation built-in.

## 15. Params, inline scripts và stored scripts

### 15.1. Vì sao nên dùng params?

Không nhúng giá trị thay đổi vào source:

~~~json
{
  "script": {
    "source": "doc['price_minor'].value * 1.1"
  }
}
~~~

Thay vào đó:

~~~json
{
  "script": {
    "source": "doc['price_minor'].value * params.multiplier",
    "params": {
      "multiplier": 1.1
    }
  }
}
~~~

Nếu multiplier thay đổi, source không đổi nên Elasticsearch có thể tái sử dụng compiled script. Điều này giúp giảm compile churn và làm script dễ tái sử dụng hơn.

Không nối input tùy ý của người dùng vào source. Truyền dữ liệu dưới dạng params và validate kiểu/giá trị ở tầng ứng dụng.

### 15.2. Inline script

Inline script gửi source trực tiếp trong request. Phù hợp khi thử nghiệm hoặc khi logic gắn với một request cụ thể.

### 15.3. Stored script

Stored script lưu source ở cluster state để nhiều request tham chiếu bằng ID:

~~~http
PUT _scripts/order-margin-v1
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": """
      if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
        return 0.0;
      }

      return (double)(doc['gross_minor'].value - doc['cost_minor'].value);
    """
  }
}
~~~

Sử dụng trong request:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "script_fields": {
    "margin_minor": {
      "script": {
        "id": "order-margin-v1"
      }
    }
  }
}
~~~

Stored scripts hữu ích khi cần quản lý phiên bản, review và tái sử dụng logic. Khi thay source, cần có quy trình kiểm thử tương tự thay đổi code ứng dụng.

### 15.4. Script cache và compilation rate

Elasticsearch cache compiled scripts. Nếu ứng dụng tạo rất nhiều source khác nhau chỉ vì thay một con số, cache có thể bị churn và compilation rate limit có thể bị chạm.

Cách giảm rủi ro:

- Dùng source ổn định và truyền biến bằng params.
- Tái sử dụng stored scripts khi logic dùng chung.
- Tránh sinh source động từ user input.
- Theo dõi compilation, cache evictions và lỗi compilation.
- Điều chỉnh cache/rate settings chỉ khi có số liệu cho thấy cấu hình hiện tại không phù hợp.

Tên và giá trị mặc định của các setting scripting có thể thay đổi theo phiên bản. Kiểm tra tài liệu cluster đang chạy trước khi thay đổi.

## 16. Bảo mật Painless

### 16.1. Sandbox và API allowlist

Painless chạy trong sandbox với allowlist kiểm soát những lớp và phương thức có thể truy cập. Script không được tự do truy cập filesystem, network hoặc chạy process hệ điều hành.

Đây là một lớp bảo vệ, không có nghĩa mọi script đều vô hại. Một script hợp lệ vẫn có thể tiêu thụ nhiều CPU hoặc memory nếu chạy trên quá nhiều document hoặc dùng thuật toán tốn kém.

### 16.2. Giới hạn script types

Elasticsearch có setting script.allowed_types để giới hạn inline/stored scripts. Các giá trị thường dùng gồm:

- inline: cho phép inline scripts.
- stored: cho phép stored scripts.
- none: chặn script types.

Ví dụ cấu hình chỉ cho inline:

~~~yaml
script.allowed_types: inline
~~~

Chỉ dùng cấu hình phù hợp với các tính năng đang chạy. Kibana hoặc pipeline có thể cần một loại script cụ thể.

### 16.3. Giới hạn execution contexts

script.allowed_contexts cho phép giới hạn nơi script được chạy.

Ví dụ:

~~~yaml
script.allowed_contexts: score, update
~~~

Cấu hình ví dụ này chỉ cho phép các context được liệt kê. Nếu hệ thống còn dùng ingest, runtime fields hoặc aggregation scripts, phải đưa context cần thiết vào allowlist.

Không đặt none hoặc giới hạn quá chặt nếu ứng dụng đang phụ thuộc vào các context bị chặn.

### 16.4. Giới hạn scripted metric

Có thể giới hạn script được phép trong scripted metric aggregation thông qua các setting search.aggs.only_allowed_metric_scripts, search.aggs.allowed_inline_metric_scripts và search.aggs.allowed_stored_metric_scripts.

Đây là cơ chế hữu ích khi người dùng có quyền chạy search/aggregation nhưng không nên được phép gửi tùy ý các scripted metrics nặng.

### 16.5. Không nhận raw script từ client

API ứng dụng không nên nhận nguyên Painless source từ người dùng cuối rồi chuyển tiếp tới Elasticsearch.

Thay vào đó:

- Định nghĩa script đã review ở backend.
- Chỉ cho client chọn các thao tác nghiệp vụ đã được cho phép.
- Truyền giá trị động bằng params sau khi validate.
- Áp giới hạn kích thước input, số document và timeout.
- Phân quyền Update API, Update By Query, Reindex và ingest pipeline riêng.
- Ghi log script ID/version và context, không ghi dữ liệu nhạy cảm không cần thiết.

## 17. Hiệu năng và lựa chọn đúng công cụ

### 17.1. Script chạy ở đâu và bao nhiêu lần?

| Cơ chế | Phạm vi chạy | Tác động chính |
|---|---|---|
| Script field | Các hit được fetch | Tính giá trị bổ sung cho kết quả trả về |
| Runtime field trong query | Document cần đánh giá runtime field | Có thể ảnh hưởng filter, sort, aggregation và fetch |
| Script query | Document được xét trong script query | Tốn CPU theo số document cần kiểm tra |
| Script score | Document được query con chọn để tính score | Tốn CPU theo candidate set |
| Script sort | Document cần được sắp xếp | Có thể cần tính giá trị cho nhiều document |
| Ingest script | Mỗi document đi qua pipeline | Tăng indexing CPU |
| Update script | Mỗi document update | Tạo phiên bản document mới |
| Scripted metric map | Mỗi document trong aggregation scope | Có thể tốn CPU và state memory |

Cùng một công thức có thể rẻ khi chạy trên 10 hits nhưng đắt khi chạy trên hàng triệu document.

### 17.2. Ưu tiên native query và aggregation

Nếu logic biểu đạt được bằng Query DSL hoặc aggregation built-in, ưu tiên cơ chế đó:

- term, range, exists thay cho script query đơn giản.
- sum, avg, min, max thay cho scripted metric đơn giản.
- Sort theo field có doc values thay cho script sort.
- function_score built-in functions khi đủ đáp ứng.
- Indexed field thay runtime field nếu được query thường xuyên.

Painless nên được dùng khi thực sự cần logic tùy chỉnh.

### 17.3. doc values thường tốt hơn _source cho search scripts

Trong search contexts, doc['field'] truy cập dữ liệu cột được chuẩn bị cho tìm kiếm, sort và aggregation. _source cần đọc/cấu trúc JSON gốc và thường tốn thêm chi phí.

Dùng doc khi:

- Field có mapping phù hợp.
- Chỉ cần một vài giá trị scalar.
- Cần xử lý nhiều document.
- Cần filter, score, sort hoặc aggregate.

Dùng _source khi thật sự cần cấu trúc JSON hoặc dữ liệu không có trong doc values.

### 17.4. Tránh script lặp nặng

Tránh:

- Vòng lặp lồng nhau qua collection lớn.
- Regex phức tạp trên chuỗi dài.
- Tạo Map/List lớn cho mỗi document.
- Gọi nhiều phép chuyển đổi lặp lại.
- Truy cập _source toàn bộ nếu chỉ cần một field.
- Scripted metric lưu tất cả document values khi có thể tích lũy một scalar.
- Runtime fields trên query scope rộng nếu có thể filter bằng indexed fields trước.

### 17.5. Runtime fields và expensive queries

Runtime fields linh hoạt nhưng các truy vấn trên runtime fields được coi là expensive trong Elasticsearch. Nếu search.allow_expensive_queries là false, Elasticsearch có thể từ chối các truy vấn runtime field. Script query và một số script-based operations cũng chịu các giới hạn expensive-query tương ứng.

Không bật expensive queries chỉ để làm một endpoint thiếu tối ưu hoạt động. Hãy xác định query cần thiết, giảm document scope và cân nhắc materialize field.

### 17.6. Script cache

Nếu script cache có nhiều eviction hoặc số lần compilation tăng nhanh:

- Kiểm tra source có bị thay đổi liên tục không.
- Chuyển giá trị động sang params.
- Dùng stored scripts cho logic dùng chung.
- Kiểm tra cache size và compilation rate.
- Xem xét số script khác nhau thực sự cần chạy đồng thời.

## 18. Kiểm thử và debug Painless

### 18.1. Xác định context trước khi debug

Khi script lỗi, ghi lại:

- API/aggregation đang gọi script.
- Context name.
- Variables được phép.
- Return type yêu cầu.
- Mapping của field.
- Document mẫu gây lỗi.
- Params thực tế.

Không debug như thể Painless là một Java class chạy độc lập. Script phụ thuộc context và dữ liệu Elasticsearch cung cấp.

### 18.2. Dùng Painless execute API

API POST /_scripts/painless/_execute hỗ trợ kiểm tra script trong một số context.

Ví dụ test filter context:

~~~http
POST _scripts/painless/_execute
Content-Type: application/json

{
  "script": {
    "source": "doc['gross_minor'].value >= params.minimum",
    "params": {
      "minimum": 500000
    }
  },
  "context": "filter",
  "context_setup": {
    "index": "lab_painless_orders_001",
    "document": {
      "gross_minor": 750000
    }
  }
}
~~~

Execute API giúp kiểm tra script với document giả lập trong context được hỗ trợ. Nó không thay thế integration test trên index thật, vì mapping, field values, shard và dữ liệu production có thể khác.

### 18.3. Kiểm tra field thiếu

Một lỗi phổ biến:

~~~java
return doc['discount_minor'].value;
~~~

Nếu document không có giá trị discount_minor, việc đọc .value có thể gây lỗi. Viết an toàn:

~~~java
if (doc['discount_minor'].size() == 0) {
    return 0L;
}

return doc['discount_minor'].value;
~~~

Với runtime field, bỏ qua emit nếu không có giá trị. Không phát null.

### 18.4. Phân biệt compile error và runtime error

| Lỗi | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Unknown variable | Dùng biến không có trong context | Đọc context reference |
| Cannot cast / type mismatch | Giá trị không đúng kiểu | Kiểm tra mapping, params và cast |
| Field not found | Field không có mapping hoặc sai tên | GET mapping và kiểm tra field path |
| No value for field | Document thiếu field | Kiểm tra .size() trước .value |
| Wrong return type | Context yêu cầu kiểu khác | Score cần số, filter cần boolean, runtime cần emit |
| emit null | Runtime field phát null | Chỉ emit khi có giá trị |
| Method not allowed | API không nằm trong allowlist/context | Kiểm tra API/context allowlist |
| Script compilation rate exceeded | Có quá nhiều unique scripts | Dùng params, stored scripts và kiểm tra cache |
| Expensive query rejected | Cluster không cho phép expensive queries | Tối ưu query hoặc xem chính sách cluster |

### 18.5. Profile và benchmark

Dùng Profile API khi cần xác định nhánh query/aggregation tốn thời gian, nhưng nhớ rằng profiling có overhead. Benchmark riêng:

- Query native không có script.
- Query có script.
- Script chạy trên tập nhỏ.
- Script chạy trên tập lớn.
- Warm cache và cold cache.
- Concurrency thực tế.

Đo p50/p95/p99, CPU, heap, compilation/eviction và số document bị script đánh giá.

## 19. REST lab: Painless trong các context chính

Lab sử dụng index riêng với dữ liệu đơn hàng giả. Cần endpoint Elasticsearch HTTPS và API key có quyền tạo index, bulk index, search, update và tạo ingest pipeline.

### 19.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_painless_contexts_001"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác; không xóa index không rõ quyền sở hữu.

### 19.2. Tạo mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "status": { "type": "keyword" },
        "gross_minor": { "type": "long" },
        "cost_minor": { "type": "long" },
        "quantity": { "type": "integer" },
        "popularity": { "type": "long" },
        "created_at": { "type": "date" },
        "tags": { "type": "keyword" }
      }
    }
  }'
~~~

### 19.3. Index dữ liệu mẫu

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"o-001"}}
{"order_id":"o-001","tenant_id":"tenant-a","title":"Tai nghe Bluetooth chống ồn","category":"audio","status":"paid","gross_minor":1200000,"cost_minor":800000,"quantity":2,"popularity":150,"created_at":"2026-11-01T10:00:00Z","tags":["bluetooth","sale"]}
{"index":{"_id":"o-002"}}
{"order_id":"o-002","tenant_id":"tenant-a","title":"Tai nghe có dây Basic","category":"audio","status":"paid","gross_minor":300000,"cost_minor":180000,"quantity":1,"popularity":80,"created_at":"2026-11-02T10:00:00Z","tags":["wired"]}
{"index":{"_id":"o-003"}}
{"order_id":"o-003","tenant_id":"tenant-a","title":"Bàn phím cơ","category":"accessories","status":"paid","gross_minor":950000,"cost_minor":600000,"quantity":1,"popularity":120,"created_at":"2026-11-03T10:00:00Z","tags":["keyboard"]}
{"index":{"_id":"o-004"}}
{"order_id":"o-004","tenant_id":"tenant-a","title":"Chuột không dây","category":"accessories","status":"pending","gross_minor":450000,"cost_minor":260000,"quantity":3,"popularity":70,"created_at":"2026-11-04T10:00:00Z","tags":["wireless"]}
{"index":{"_id":"o-005"}}
{"order_id":"o-005","tenant_id":"tenant-a","title":"Loa Bluetooth mini","category":"audio","status":"paid","gross_minor":780000,"cost_minor":500000,"quantity":2,"popularity":60,"created_at":"2026-11-05T10:00:00Z","tags":["bluetooth"]}
{"index":{"_id":"o-006"}}
{"order_id":"o-006","tenant_id":"tenant-b","title":"Tai nghe Bluetooth Studio","category":"audio","status":"paid","gross_minor":2000000,"cost_minor":1100000,"quantity":4,"popularity":300,"created_at":"2026-11-06T10:00:00Z","tags":["bluetooth","premium"]}
NDJSON
~~~

Bulk response phải báo không có lỗi và có 6 thao tác thành công. Document tenant-b được thêm để kiểm tra filter tenant trong các ví dụ.

### 19.4. Runtime field ở cấp mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_mapping" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "runtime": {
      "margin_minor": {
        "type": "long",
        "script": {
          "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return; emit(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value);"
        }
      }
    }
  }'
~~~

### 19.5. Đọc runtime field và aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "range": {
        "margin_minor": {
          "gte": 200000
        }
      }
    },
    "fields": ["order_id", "margin_minor"],
    "_source": ["order_id", "gross_minor", "cost_minor"]
  }'
~~~

Margin runtime được tính tại query time. Các order tenant-a có margin từ 200.000 trở lên gồm o-001, o-003 và o-005; o-006 thuộc tenant-b cũng có margin lớn nhưng request này chưa lọc tenant, nên kết quả có thể chứa nó. Hãy thêm filter tenant nếu endpoint chỉ phục vụ tenant-a.

Aggregation theo category:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "by_category": {
        "terms": {
          "field": "category"
        },
        "aggs": {
          "average_margin": {
            "avg": {
              "field": "margin_minor"
            }
          }
        }
      }
    }
  }'
~~~

### 19.6. Script field trong fetch phase

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "script_fields": {
      "margin_rate": {
        "script": {
          "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0 || doc['\''gross_minor'\''].value <= 0) return null; return (double)(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value) / doc['\''gross_minor'\''].value;"
        }
      }
    }
  }'
~~~

Giá trị margin_rate chỉ được tính cho các hits được fetch, không dùng được làm query/filter/aggregation như runtime field.

### 19.7. Script query trong filter context

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          {
            "script": {
              "script": {
                "source": "doc['\''gross_minor'\''].size() != 0 && doc['\''gross_minor'\''].value >= params.minimum",
                "params": {
                  "minimum": 500000
                }
              }
            }
          }
        ]
      }
    }
  }'
~~~

Kết quả phải thuộc tenant-a và có gross_minor từ 500.000 trở lên. Script query trả boolean.

### 19.8. Script score theo popularity

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "tenant_id": "tenant-a" } },
              { "term": { "status": "paid" } }
            ]
          }
        },
        "script": {
          "source": "double base = _score; long popularity = doc['\''popularity'\''].size() == 0 ? 0L : doc['\''popularity'\''].value; return base * (1.0 + Math.log(1.0 + popularity) * params.factor);",
          "params": {
            "factor": 0.05
          }
        }
      }
    }
  }'
~~~

Script dùng _score gốc từ match query và popularity để điều chỉnh ranking. Kết quả score phải không âm.

### 19.9. Script sort theo margin

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "sort": [
      {
        "_script": {
          "type": "number",
          "order": "desc",
          "script": {
            "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return 0.0; return (double)(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value);"
          }
        }
      }
    ]
  }'
~~~

Script sort tính margin cho các document trong tập query. Khi field này được dùng thường xuyên, cân nhắc materialize margin_minor.

### 19.10. Scripted metric aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "total_margin": {
        "scripted_metric": {
          "init_script": "state.total = 0L",
          "map_script": "if (doc['\''gross_minor'\''].size() != 0 && doc['\''cost_minor'\''].size() != 0) { state.total += doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value; }",
          "combine_script": "return state.total",
          "reduce_script": "long total = 0L; for (shard_total in states) { total += shard_total; } return total;"
        }
      }
    }
  }'
~~~

Scripted metric là ví dụ để hiểu state qua các phase. Với phép tính sum đơn giản, aggregation sum built-in sẽ phù hợp và hiệu quả hơn.

### 19.11. Tạo ingest pipeline và simulate

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab_painless_enrich_001" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Tính margin và chuẩn hóa title",
    "processors": [
      {
        "script": {
          "lang": "painless",
          "source": "if (ctx.title != null) { ctx.normalized_title = ctx.title.toLowerCase().trim(); } if (ctx.gross_minor != null && ctx.cost_minor != null) { ctx.margin_minor = ctx.gross_minor - ctx.cost_minor; }"
        }
      }
    ]
  }'
~~~

Simulate:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab_painless_enrich_001/_simulate" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-100",
          "title": "  Tai Nghe Bluetooth  ",
          "gross_minor": 1200000,
          "cost_minor": 800000
        }
      }
    ]
  }'
~~~

Kết quả kỳ vọng có normalized_title = tai nghe bluetooth và margin_minor = 400000.

### 19.12. Update document bằng Painless

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update/o-001" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "source": "ctx._source.reviewed = true; ctx._source.reviewed_at = ctx._now;"
    }
  }'
~~~

Đây là update context: script sửa ctx._source, không dùng emit() hoặc return score.

### 19.13. Test script bằng Painless execute API

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_scripts/painless/_execute" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "source": "doc['\''gross_minor'\''].value >= params.minimum",
      "params": {
        "minimum": 500000
      }
    },
    "context": "filter",
    "context_setup": {
      "index": "lab_painless_contexts_001",
      "document": {
        "gross_minor": 750000
      }
    }
  }'
~~~

Execute API hỗ trợ một số context và cần context_setup tương ứng. Nó hữu ích để kiểm tra logic nhỏ trước khi đặt script vào query hoặc pipeline.

### 19.14. Stored script

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_scripts/lab-margin-v1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "lang": "painless",
      "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return 0L; return doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value;"
    }
  }'
~~~

Sau khi lưu, request có thể tham chiếu id = lab-margin-v1 trong script field hoặc context hỗ trợ stored scripts.

### 19.15. Dọn lab

Chỉ xóa index/pipeline/script lab khi xác nhận chúng do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab_painless_enrich_001" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_scripts/lab-margin-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Các lệnh xóa chỉ dành cho tài nguyên lab. Không chạy trên index, pipeline hoặc stored script nghiệp vụ.

## 20. Tích hợp Java và Spring Data Elasticsearch

### 20.1. Phân biệt Java application và Painless

Java application chạy ở service của bạn và gọi Elasticsearch qua client. Painless chạy bên trong Elasticsearch ở context do API chọn.

- Dùng Java để validate input, phân quyền, chọn script ID và truyền params.
- Dùng Painless cho phép tính cần chạy gần dữ liệu hoặc cần truy cập document trong Elasticsearch.
- Không chuyển toàn bộ business logic phức tạp vào Painless nếu Java service hoặc ingest processor phù hợp hơn.
- Không nhận raw Painless source từ client cuối.

### 20.2. Truyền script và params qua Java API Client

Ví dụ minh họa dùng Elasticsearch Java API Client. Cú pháp builder cụ thể phụ thuộc version client:

~~~java
Map<String, JsonData> params = Map.of(
    "minimum", JsonData.of(500_000L)
);

Script painlessScript = Script.of(script -> script
    .inline(inline -> inline
        .lang("painless")
        .source("doc['gross_minor'].size() != 0 && doc['gross_minor'].value >= params.minimum")
        .params(params)
    )
);
~~~

Ứng dụng tạo script đã được review và truyền giá trị động bằng params. Không nối user input vào chuỗi source.

### 20.3. DTO cho runtime values

Có thể tách dữ liệu gốc và giá trị dẫn xuất ở response model:

~~~java
public record OrderSearchHit(
    String orderId,
    String title,
    Long grossMinor,
    Long costMinor,
    Long marginMinor,
    Double marginRate
) {}
~~~

marginMinor và marginRate có thể được trả từ runtime fields hoặc được lưu sẵn trong index. Chọn cách nào tùy tần suất sử dụng và yêu cầu latency.

### 20.4. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp abstraction cho query, repository và SearchHits. Các tính năng script cụ thể phụ thuộc phiên bản Spring Data và Elasticsearch Java API Client.

Khi cần context hoặc Query DSL nâng cao:

- Dùng NativeQuery hoặc API tương thích để tạo script query/score/sort.
- Dùng mapping runtime fields ở cấp index hoặc request.
- Dùng ingest pipeline thông qua IndexRequest/pipeline option.
- Dùng Update API cho thay đổi document.
- Parse script fields/runtime fields từ phần fields của SearchHit.
- Kiểm tra JSON request thực tế khi builder API thay đổi giữa các version.

Không giả định CriteriaQuery hoặc repository derived method tự động tạo đúng Painless context.

### 20.5. Error handling

Ứng dụng nên phân biệt:

- Compile error: source sai cú pháp hoặc gọi API không được phép.
- Runtime error: field thiếu, cast sai hoặc phép tính lỗi.
- Context mismatch: biến hoặc return type không phù hợp.
- Script disabled: type/context không nằm trong allowlist.
- Expensive query rejected: cluster không cho phép operation đó.
- Update conflict: document bị sửa đồng thời.
- Timeout/resource pressure: script chạy trên quá nhiều document.

Không bắt mọi exception rồi trả response rỗng. Log context, script ID/version, endpoint và error type; tránh ghi dữ liệu nhạy cảm của document hoặc params.

## 21. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| doc không tồn tại | Script chạy trong ingest/update context | Dùng ctx hoặc ctx._source theo context |
| ctx không tồn tại | Script chạy trong search context | Dùng doc, params hoặc biến context tương ứng |
| .value gây lỗi | Field thiếu giá trị | Kiểm tra .size() trước |
| Text field không đọc được qua doc | Field không có doc values | Dùng keyword subfield hoặc _source nếu cần |
| Runtime field không trả giá trị | Quên emit() hoặc gọi emit null | Phát giá trị đúng type, bỏ qua khi thiếu |
| Runtime field trả nhiều giá trị ngoài ý muốn | Gọi emit nhiều lần | Kiểm tra cardinality và semantics field |
| Script field không lọc document | Script field chỉ chạy ở fetch phase | Dùng runtime field hoặc script query |
| Script query lỗi return type | Script trả số/string | Trả boolean |
| Score script lỗi | Score âm hoặc kiểu không phải số | Trả double không âm |
| Script sort lỗi | Return type không khớp type | Trả double cho number, String cho string |
| Update script không thay đổi document | Sửa biến cục bộ thay vì ctx._source | Sửa trực tiếp Map document |
| Ingest script không thấy field | Dùng nhầm ctx._source | Truy cập field trực tiếp qua ctx |
| Bucket script thiếu params | buckets_path sai tên metric | Kiểm tra đường dẫn và tên params |
| Scripted metric tốn memory | State giữ quá nhiều dữ liệu | Tích lũy scalar hoặc dùng built-in aggregation |
| Compile rate exceeded | Source thay đổi liên tục | Dùng params và stored scripts |
| API bị từ chối | Script type/context bị chặn | Kiểm tra allowed_types/allowed_contexts |
| Runtime query bị từ chối | Expensive queries bị tắt | Tối ưu query và kiểm tra policy cluster |
| Search chậm sau khi thêm script | Script chạy trên quá nhiều document | Filter trước, giảm scope, materialize field |
| Script lỗi sau nâng version | API/context allowlist thay đổi | Kiểm tra tài liệu version và test lại |

### 21.1. Quy trình chẩn đoán

1. Xác định API đang gọi script.
2. Xác định execution context.
3. Kiểm tra variables và return type của context.
4. Kiểm tra mapping và dữ liệu document.
5. Kiểm tra .size() trước khi đọc .value.
6. Phân biệt doc, params['_source'], ctx và ctx._source.
7. Thử logic nhỏ bằng Painless execute API nếu context được hỗ trợ.
8. Kiểm tra params, script cache và compilation errors.
9. Đo số document/bucket mà script phải xử lý.
10. Kiểm tra allowed script types/contexts và expensive-query settings.
11. Chạy integration test trên index lab với dữ liệu thiếu/null/multi-valued.
12. Benchmark trước khi mở rộng workload production.

## 22. Bài tập tự kiểm tra

1. Painless là gì và vì sao nó không phải toàn bộ Java?
2. Execution context quyết định những gì?
3. Vì sao cùng một script có thể chạy ở score context nhưng không chạy ở runtime field context?
4. def khác long hoặc double như thế nào?
5. doc['field'].value khác params['_source']['field'] ra sao?
6. Khi nào dùng ctx và khi nào dùng ctx._source?
7. Vì sao cần kiểm tra .size() trước .value?
8. Runtime field dùng emit() để làm gì?
9. Script field khác runtime field ở phase nào và khả năng query ra sao?
10. Script query cần trả kiểu gì?
11. Score context cần trả kiểu gì và có giới hạn gì?
12. Script sort khác script score như thế nào?
13. Ingest script sửa document bằng cách nào?
14. Update context có thể điều khiển operation qua ctx.op ra sao?
15. Update By Query và Reindex khác nhau ở mục đích nào?
16. Bucket script lấy dữ liệu từ buckets_path như thế nào?
17. Scripted metric có bốn phase nào?
18. Vì sao nên truyền giá trị thay đổi qua params?
19. Stored script giúp ích gì trong quản trị và tái sử dụng?
20. script.allowed_types và script.allowed_contexts khác nhau thế nào?
21. Vì sao script query/runtime fields có thể làm query đắt?
22. Khi nào nên thay runtime field bằng field được materialize ở ingest?
23. Thiết kế script tính margin cho một order nhưng xử lý an toàn khi thiếu gross/cost.
24. Viết runtime field và script field cùng tính margin, sau đó so sánh phạm vi sử dụng.
25. Thiết kế script score kết hợp BM25 và popularity với score không âm.
26. Đề xuất test cases cho update script có điều kiện noop/delete.
27. Đưa ra chiến lược theo dõi compilation cache và script latency.

## 23. Checklist trước khi đưa Painless vào production

- [ ] Đã xác định đúng execution context.
- [ ] Đã đọc danh sách variables và return type của context.
- [ ] Đã phân biệt doc, params['_source'], ctx và ctx._source.
- [ ] Đã kiểm tra .size() trước khi đọc .value.
- [ ] Runtime field dùng emit() đúng type và không emit null.
- [ ] Script query trả boolean.
- [ ] Score script trả số không âm.
- [ ] Sort script trả kiểu khớp cấu hình number/string.
- [ ] Update/ingest script sửa đúng Map document.
- [ ] Các giá trị động được truyền qua params.
- [ ] Source không được tạo từ raw user input.
- [ ] Script cache và compilation rate được theo dõi.
- [ ] Stored scripts được review và version hóa khi cần.
- [ ] Script types và contexts được allowlist phù hợp.
- [ ] Scripted metric chỉ dùng khi built-in aggregations không đáp ứng.
- [ ] Runtime fields được benchmark trên document scope thực tế.
- [ ] Indexed fields được ưu tiên cho filter/sort thường xuyên.
- [ ] Có kiểm thử missing/null/multi-valued fields.
- [ ] Có test cho compile errors, runtime errors và context mismatch.
- [ ] Đã đo latency, CPU và memory khi chạy đồng thời.
- [ ] Update By Query/Reindex được giới hạn phạm vi và có kế hoạch rollback.
- [ ] Đã kiểm tra compatibility theo phiên bản Elasticsearch và Java client.

## 24. Tài liệu tham khảo chính thức

- [Elasticsearch — Painless language specification](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-language-specification): cú pháp, kiểu dữ liệu, operators và khác biệt với Java.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): danh sách context, variables, API và return type.
- [Elasticsearch — Runtime fields context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-runtime-fields-context): emit, doc, params và runtime scripts.
- [Elasticsearch — Field context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-field-context): script fields và fetch phase.
- [Elasticsearch — Score context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-score-context): _score, doc và score return.
- [Elasticsearch — Sort context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-sort-context): script sort và sort key.
- [Elasticsearch — Ingest processor context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-ingest-processor-context): ctx và biến đổi document.
- [Elasticsearch — Update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): ctx._source, ctx.op và metadata.
- [Elasticsearch — Bucket script aggregation context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-bucket-script-agg-context): buckets_path và numeric result.
- [Elasticsearch — Script security](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-security): sandbox, allowed script types và contexts.
- [Elasticsearch — Scripts, caching, and search speed](https://www.elastic.co/docs/explore-analyze/scripting/scripts-search-speed): params, compilation cache và hiệu năng.
- [Elasticsearch — Painless execute API](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-api-examples): kiểm thử script trong các context được hỗ trợ.

**Ghi nhớ:** Painless có cú pháp gần Java nhưng luôn chạy trong một execution context cụ thể. doc đọc field values, params['_source'] đọc JSON gốc ở các context hỗ trợ, còn ctx/ctx._source dùng cho biến đổi document. Runtime fields phát giá trị bằng emit(), score/filter/sort có kiểu trả về riêng, và ingest/update tạo side effects. Hãy dùng params, native query/aggregation khi đủ đáp ứng, kiểm soát script contexts và benchmark trên phạm vi document thực tế.
