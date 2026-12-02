# Inline script, stored script và truyền tham số an toàn

**Chương:** Script và trường tính toán  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Viết và chạy Painless inline script; lưu, gọi, cập nhật và xóa stored script; truyền dữ liệu động qua params; sử dụng script trong script_fields, script query, sort, score, aggregation và runtime fields; hiểu compilation cache, bảo mật, kiểm soát đầu vào, REST API và tích hợp Java/Spring Data Elasticsearch.

## 1. Vì sao cần script trong Elasticsearch?

Query DSL và aggregation DSL đã giải quyết được phần lớn nhu cầu tìm kiếm, lọc, xếp hạng và thống kê. Tuy nhiên, có những trường hợp cần tính toán theo quy tắc riêng:

- Tính lợi nhuận từ giá bán trừ giá vốn.
- Tính giá sau giảm theo tỷ lệ do người dùng chọn.
- Tạo điểm xếp hạng từ nhiều tín hiệu.
- Lọc tài liệu theo một biểu thức nghiệp vụ.
- Tính trường dẫn xuất mà chưa muốn thay đổi mapping hoặc ingest pipeline.
- Tái sử dụng cùng một đoạn logic trong nhiều request.

Elasticsearch hỗ trợ scripting, chủ yếu thông qua ngôn ngữ **Painless**. Script có thể chạy ở nhiều context khác nhau như query, score, sort, aggregation, runtime field hoặc script field. Mỗi context có API, biến đầu vào và kiểu kết quả riêng.

Có hai cách cung cấp source script:

- **Inline script:** gửi source trực tiếp trong request.
- **Stored script:** lưu source trên cluster với một ID, sau đó request gọi script bằng ID.

Dù source được gửi inline hay lưu trước, script vẫn được thực thi trong context tương ứng. Stored script giúp quản lý và tái sử dụng source thuận tiện; nó không tự động làm phép tính rẻ hơn hay biến script thành một cơ chế phân quyền.

Một nguyên tắc quan trọng xuyên suốt bài học: **đưa dữ liệu động qua params, giữ source script ổn định**. Không ghép input của người dùng vào chuỗi source để tạo script mới cho mỗi request.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích Painless và các script context thường dùng.
- Viết inline script với params.
- Lưu, đọc, cập nhật và xóa stored script.
- Gọi stored script từ Search API.
- Dùng script_fields để bổ sung giá trị vào search hit.
- Dùng runtime fields khi cần query, sort hoặc aggregate trên giá trị tính toán.
- Dùng script query, script sort, script_score và scripted metric đúng mục đích.
- Hiểu script compilation cache và tránh tạo source động không cần thiết.
- Kiểm tra field thiếu, kiểu dữ liệu và giới hạn tham số.
- Thiết kế API an toàn, không để người dùng điều khiển source hoặc context tùy ý.
- Tích hợp script bằng Elasticsearch Java API Client và Spring Data Elasticsearch.

## 2. Painless và script context

Painless là ngôn ngữ scripting được Elasticsearch thiết kế để thực thi trong môi trường có kiểm soát. Nó cung cấp cú pháp gần Java và các API được phép theo từng context.

Một đoạn Painless không thể mặc định chạy giống nhau ở mọi vị trí. Ví dụ:

- Script field thường trả về một giá trị bằng return.
- Runtime field thường phát ra giá trị bằng emit(...).
- Script query trả về boolean.
- Script score trả về numeric score.
- Script sort trả về giá trị có kiểu tương ứng với sort.
- Script trong aggregation có contract riêng của aggregation đó.

### 2.1. Các context thường gặp

| Context | Mục đích | Kết quả |
|---|---|---|
| script_fields | Thêm field tính toán vào mỗi hit | Giá trị hiển thị trong hit |
| runtime field | Tạo field tính toán lúc query | Có thể query, sort, aggregate và trả về |
| script query | Lọc document bằng biểu thức | true/false |
| script sort | Sắp xếp theo giá trị tính toán | Numeric/string sort value |
| script_score | Điều chỉnh relevance score | Numeric score |
| metric aggregation script | Tính metric từ field/params | Giá trị metric |
| update script | Cập nhật document bằng logic | Thay đổi source document |

Không dùng một đoạn script cho context khác mà không kiểm tra API, biến có sẵn và kiểu trả về.

### 2.2. Các biến Painless thường gặp

Tùy context, Painless có thể cung cấp:

- doc: truy cập field values qua doc values.
- params: tham số truyền từ request.
- ctx: context object, thường xuất hiện trong update hoặc ingest contexts.
- _score: relevance score hiện tại trong một số context.
- _source: source document trong những context hỗ trợ.

Với field có doc values, cách đọc thường gặp là:

~~~java
doc['price'].value
~~~

Nhưng trước khi truy cập .value, cần kiểm tra field có giá trị:

~~~java
if (doc['price'].size() == 0) {
    return null;
}
return doc['price'].value;
~~~

Cách kiểm tra missing và giá trị trả về phải phù hợp context. Một runtime field dùng emit thay cho return; script query cần trả boolean; script_score cần trả số.

### 2.3. doc values và _source

Ưu tiên doc values khi script cần đọc các field keyword, numeric hoặc date được hỗ trợ. Truy cập qua doc values thường phù hợp cho sort và aggregation.

_source là bản source document đã lưu. Đọc _source trong script có thể tốn chi phí hơn và có thể không khả dụng trong một số context. Không mặc định dùng _source cho mọi phép tính.

Ví dụ đọc numeric doc value:

~~~java
if (doc['price'].size() != 0) {
    return doc['price'].value;
}
return null;
~~~

Field kiểu text thường không có doc values mặc định. Nếu cần đọc/sort theo giá trị từ vựng, hãy tạo keyword multi-field hoặc thiết kế mapping phù hợp.

## 3. Chuẩn bị index lab

Ta dùng index sản phẩm với giá bán, giá vốn, trạng thái và category.

~~~http
PUT /products-script-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "stock": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Nạp dữ liệu:

~~~http
POST /products-script-lab/_bulk
{"index":{"_id":"p-101"}}
{"product_id":"p-101","name":"Laptop Pro","category":"laptop","status":"active","price":1500.0,"cost":1100.0,"stock":8,"created_at":"2026-11-20T08:00:00Z"}
{"index":{"_id":"p-102"}}
{"product_id":"p-102","name":"Laptop Air","category":"laptop","status":"active","price":1200.0,"cost":900.0,"stock":15,"created_at":"2026-11-21T08:00:00Z"}
{"index":{"_id":"p-103"}}
{"product_id":"p-103","name":"Laptop Draft","category":"laptop","status":"draft","price":1000.0,"cost":950.0,"stock":0,"created_at":"2026-11-22T08:00:00Z"}
{"index":{"_id":"p-201"}}
{"product_id":"p-201","name":"Monitor 27","category":"monitor","status":"active","price":450.0,"cost":300.0,"stock":20,"created_at":"2026-11-23T08:00:00Z"}
{"index":{"_id":"p-202"}}
{"product_id":"p-202","name":"Monitor 24","category":"monitor","status":"active","price":220.0,"cost":160.0,"stock":0,"created_at":"2026-11-24T08:00:00Z"}
{"index":{"_id":"p-301"}}
{"product_id":"p-301","name":"Keyboard","category":"keyboard","status":"active","price":90.0,"cost":45.0,"stock":50,"created_at":"2026-11-25T08:00:00Z"}
~~~

Kiểm tra Bulk response rồi refresh:

~~~http
POST /products-script-lab/_refresh
GET /products-script-lab/_count
~~~

Kỳ vọng sáu document nếu mọi item Bulk thành công.

## 4. Inline script: gửi source trực tiếp trong request

Inline script phù hợp khi:
- Logic ngắn và chỉ dùng trong một số request.
- Đang thử nghiệm hoặc benchmark.
- Source được quản lý trong ứng dụng và không cần đăng ký ID trên cluster.
- Cần thay đổi logic có kiểm soát qua quá trình phát hành ứng dụng.

Ví dụ tính margin:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Painless đọc price và cost qua doc values. Nếu một trong hai field thiếu, script trả null; nếu đủ, script trả hiệu giữa giá bán và giá vốn.

### 4.1. Inline script với params

Không nhúng tỷ lệ giảm trực tiếp vào source. Hãy truyền nó qua params:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);",
        "params": {
          "discount": 0.10
        }
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price"
  ]
}
~~~

Ứng dụng có thể truyền discount 0.05, 0.10 hoặc 0.15 mà không phải thay source script.

Lợi ích:
- Source giữ ổn định.
- Tránh ghép chuỗi input vào code.
- Giúp Elasticsearch tái sử dụng compiled script cache khi source/lang/context giống nhau.
- Dễ kiểm tra và giới hạn giá trị đầu vào ở tầng ứng dụng.

### 4.2. Truyền nhiều params

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "adjusted_price": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0) return null; return (doc['price'].value - params.discount_amount) * params.tax_factor;",
        "params": {
          "discount_amount": 20.0,
          "tax_factor": 1.08
        }
      }
    }
  }
}
~~~

Script sử dụng hai giá trị động:
- discount_amount: số tiền giảm.
- tax_factor: hệ số thuế.

Cần kiểm tra discount_amount không âm và không vượt giá trị hợp lệ; tax_factor phải nằm trong miền nghiệp vụ. Painless params không tự xác thực quy tắc domain.

### 4.3. Truyền danh sách params

Painless có thể nhận collection hoặc array trong params:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['category'].size() != 0 && params.allowed_categories.contains(doc['category'].value)",
        "params": {
          "allowed_categories": [
            "laptop",
            "monitor"
          ]
        }
      }
    }
  }
}
~~~

Đây là ví dụ để hiểu cách truyền danh sách; nếu điều kiện chỉ là lọc category, term/terms query thông thường thường hiệu quả và dễ tối ưu hơn script query. Chỉ dùng script khi có logic không thể biểu diễn rõ bằng Query DSL.

## 5. Stored script: lưu source trên cluster và gọi bằng ID

Stored script phù hợp khi:
- Nhiều ứng dụng hoặc request dùng chung một logic.
- Muốn source có ID ổn định và có thể quản lý tập trung.
- Muốn giảm payload request.
- Muốn phát hành script độc lập với code gọi API, có kiểm soát phiên bản.

### 5.1. Lưu stored script

Tạo script tính giá sau giảm:

~~~http
PUT /_scripts/discounted-price
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);"
  }
}
~~~

ID là discounted-price. Source vẫn là Painless và dùng params.discount.

### 5.2. Đọc stored script

~~~http
GET /_scripts/discounted-price
~~~

API trả về script đã lưu. Việc đọc giúp kiểm tra ID và source đang được đăng ký trên cluster.

### 5.3. Gọi stored script trong Search API

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "id": "discounted-price",
        "params": {
          "discount": 0.15
        }
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price"
  ]
}
~~~

Request không phải gửi lại source. Nó chỉ gửi ID và các params cụ thể cho lần thực thi.

### 5.4. Cập nhật stored script

Dùng lại PUT với cùng ID để cập nhật source:

~~~http
PUT /_scripts/discounted-price
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return Math.max(0.0, doc['price'].value * (1.0 - params.discount));"
  }
}
~~~

Ví dụ mới bảo đảm kết quả không âm. Trong môi trường thật, thay đổi stored script cần review, test và rollout có kiểm soát vì mọi caller dùng cùng ID có thể nhận logic mới.

Một quy ước tốt là đặt ID có version hoặc quản lý migration rõ ràng, ví dụ discounted-price-v1, discounted-price-v2, rồi chuyển caller theo kế hoạch.

### 5.5. Xóa stored script

~~~http
DELETE /_scripts/discounted-price
~~~

Chỉ xóa sau khi xác nhận không còn request hoặc ứng dụng nào gọi ID đó. Xóa script đang được sử dụng có thể làm request tương lai thất bại.

### 5.6. Inline và stored: khác nhau ở cách phân phối source

| Tiêu chí | Inline script | Stored script |
|---|---|---|
| Source nằm ở đâu | Trong request | Được lưu trên cluster |
| Request thực thi | Gửi source và params | Gửi ID và params |
| Tái sử dụng | Ứng dụng gửi lại source ổn định | Nhiều caller dùng cùng ID |
| Quản lý | Theo code/config ứng dụng | Theo lifecycle script trên cluster |
| Cập nhật | Phát hành source mới từ caller | PUT stored script hoặc ID version mới |
| Compilation cache | Có thể được cache | Cũng có thể được cache |
| Bảo mật | Phải kiểm soát source và quyền script | Phải kiểm soát source, quyền quản trị và caller |
| Hiệu năng phép tính | Phụ thuộc source/context/dữ liệu | Không tự động nhanh hơn inline cùng source |

Stored script chủ yếu cải thiện quản trị, tái sử dụng và giảm payload. Nó không phải một cơ chế tự động tối ưu mọi phép tính.

## 6. Params an toàn: quy tắc quan trọng nhất

### 6.1. Không ghép input vào source

Cách nguy hiểm là tạo source bằng nối chuỗi:

~~~java
String source = "doc['price'].value * " + userProvidedFactor;
~~~

Nếu input không được kiểm soát, ứng dụng có thể vô tình cho phép thay đổi logic script. Việc tạo source mới theo mỗi input cũng làm giảm khả năng tái sử dụng compilation cache và có thể gây áp lực compile.

Cách đúng là giữ source cố định và truyền dữ liệu qua params:

~~~java
String source = "doc['price'].value * params.factor";
Map<String, Object> params = Map.of("factor", validatedFactor);
~~~

### 6.2. Dữ liệu động nên là giá trị, không phải code

Params phù hợp với:
- Số tiền, tỷ lệ, ngưỡng.
- Danh sách ID hoặc category đã giới hạn.
- Khoảng thời gian.
- Cờ bật/tắt một nhánh logic.
- Các giá trị cấu hình được xác thực.

Không dùng params để:
- Truyền một đoạn Painless source.
- Truyền toán tử hoặc biểu thức tùy ý rồi ghép thành code.
- Bỏ qua kiểm tra quyền truy cập.
- Chọn field hoặc index bất kỳ mà không allowlist.

Nếu ứng dụng cần lựa chọn một trong vài trường tính toán, hãy map lựa chọn bên ngoài thành một script ID hoặc cấu hình đã định nghĩa trước. Không cho client gửi tên script tùy ý nếu endpoint chỉ được phép dùng một tập logic nhất định.

### 6.3. Validate kiểu và miền giá trị

Ví dụ API nhận discount:
- Kiểu numeric.
- Giá trị trong khoảng 0 đến 0.5.
- Không chấp nhận NaN hoặc Infinity.
- Không chấp nhận giá trị null.
- Có giới hạn tần suất gọi nếu request có chi phí cao.

Ví dụ Java:

~~~java
public record DiscountRequest(double discount) {
    public DiscountRequest {
        if (!Double.isFinite(discount) || discount < 0.0 || discount > 0.5) {
            throw new IllegalArgumentException("discount must be between 0 and 0.5");
        }
    }
}
~~~

Painless vẫn nên kiểm tra field missing và các điều kiện cần thiết. Validate ở ứng dụng không thay thế kiểm tra dữ liệu ở script, vì document cũ có thể thiếu field.

### 6.4. Params không thay thế authorization

Một request có params tenant_id không có nghĩa script đã bảo đảm cách ly tenant. Quyền truy cập phải được áp dụng bằng filter/authorization ở server và mọi đường query phải tuân thủ cùng chính sách.

Không cho client truyền script source, script ID, field name hoặc query filter bảo mật tùy ý. Tầng API cần allowlist các thao tác được phép.

## 7. Script trong các context khác nhau

### 7.1. script_fields: thêm giá trị vào từng hit

script_fields tính giá trị cho mỗi hit được trả về. Nó phù hợp để hiển thị thông tin dẫn xuất mà không cần sửa document.

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  }
}
~~~

Giá trị xuất hiện trong fields của từng hit, không tự trở thành field được index. Không thể dùng kết quả script_fields như một field đã lưu để lọc trước khi hit được chọn.

### 7.2. script query: lọc bằng biểu thức

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['stock'].size() != 0 && doc['price'].value < params.max_price && doc['stock'].value > params.min_stock",
        "params": {
          "max_price": 500.0,
          "min_stock": 0
        }
      }
    }
  }
}
~~~

Script query trả true hoặc false cho mỗi document được xét. Nó có thể đắt hơn term/range query thông thường vì phải thực thi biểu thức theo document.

Nếu có thể biểu diễn bằng bool/filter, term, range, exists hoặc các query native khác, hãy ưu tiên Query DSL để Elasticsearch tận dụng cấu trúc index tốt hơn.

### 7.3. script sort: sắp xếp theo giá trị tính toán

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "asc",
        "script": {
          "lang": "painless",
          "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return Double.MAX_VALUE; return doc['price'].value - doc['cost'].value;"
        }
      }
    },
    {
      "product_id": "asc"
    }
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Sort theo margin tăng dần, rồi product_id làm tie-break. Dùng giá trị fallback có chủ đích cho document thiếu field; cần hiểu giá trị đó ảnh hưởng vị trí sort như thế nào.

Script sort chạy trên các document cần xếp hạng. Với workload lớn, nên cân nhắc tính trước và index field dẫn xuất nếu giá trị có thể cập nhật ở ingest/update time.

### 7.4. script_score: thay đổi relevance score

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "laptop"
        }
      },
      "script": {
        "lang": "painless",
        "source": "_score * params.boost",
        "params": {
          "boost": 1.2
        }
      }
    }
  }
}
~~~

Script score lấy score gốc từ query con và nhân với boost. Đây là ví dụ đơn giản; score phải là giá trị số hợp lệ và không âm theo yêu cầu scoring. Không dùng script_score như cách thay thế mọi tính năng relevance đã có sẵn.

### 7.5. Metric aggregation với script

Có thể tính metric từ nhiều field:

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "aggs": {
    "average_margin": {
      "avg": {
        "script": {
          "lang": "painless",
          "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
        }
      }
    }
  }
}
~~~

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "aggs": {
    "documents_with_price_and_cost": {
      "filter": {
        "bool": {
          "filter": [
            { "exists": { "field": "price" } },
            { "exists": { "field": "cost" } }
          ]
        }
      },
      "aggs": {
        "average_margin": {
          "avg": {
            "script": {
              "lang": "painless",
              "source": "doc['price'].value - doc['cost'].value"
            }
          }
        }
      }
    }
  }
}
~~~

Filter aggregation loại document thiếu price hoặc cost trước khi script được tính, vì vậy script có thể đọc .value an toàn. Script được đánh giá trên các document còn lại. Nếu công thức đơn giản và có thể tính lúc ingest, lưu field margin thường giúp truy vấn nhanh hơn.

## 8. Runtime fields: trường tính toán có thể query và aggregate

Runtime field là field được tính khi truy vấn thay vì được lưu thành indexed field thông thường. Script của runtime field dùng emit để đưa giá trị ra runtime field.

### 8.1. Khai báo runtime field trong request

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) { emit(doc['price'].value - doc['cost'].value); }"
      }
    }
  },
  "fields": [
    "margin"
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Khác biệt cú pháp:
- script_fields thường return một giá trị.
- Runtime field dùng emit(value).
- Runtime field có type được khai báo.

### 8.2. Query trên runtime field

~~~http
POST /products-script-lab/_search
{
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "query": {
    "range": {
      "margin": {
        "gte": 100
      }
    }
  },
  "fields": [
    "margin"
  ]
}
~~~

Runtime field có thể được dùng trong query, sort, aggregation và response fields. Nhưng việc tính runtime field có chi phí lúc query; nó không giống field đã được index với inverted index/doc values thông thường.

### 8.3. Aggregation trên runtime field

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin"
      }
    }
  }
}
~~~

Đây là cách tách phần định nghĩa trường dẫn xuất khỏi aggregation. Runtime field có thể được khai báo trong mapping hoặc trong request; phạm vi và cách quản lý khác nhau.

### 8.4. script_fields và runtime fields khác nhau

| Tiêu chí | script_fields | Runtime field |
|---|---|---|
| Mục tiêu | Bổ sung giá trị vào hit | Mô phỏng field trong quá trình query |
| Dùng trong query filter | Không trực tiếp | Có |
| Dùng trong aggregation | Không trực tiếp | Có |
| Dùng trong sort | Không như field sort thông thường | Có |
| Cú pháp output | return | emit |
| Type | Không khai báo runtime field type | Khai báo type |
| Chi phí | Tính trên hit được trả | Có thể tính trên tập document query/agg/sort xét đến |
| Phù hợp | UI cần vài giá trị phụ | Cần query/agg trên field chưa index |

Đừng chọn runtime field chỉ vì cú pháp tiện. Nếu trường dẫn xuất được dùng thường xuyên trên corpus lớn, cân nhắc materialize khi ingest hoặc cập nhật document.

## 9. Stored script cho các context khác nhau

Stored script không chỉ dùng với script_fields. Nó có thể được gọi ở các context hỗ trợ script ID.

Ví dụ lưu script kiểm tra giá:

~~~http
PUT /_scripts/is-price-below
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value < params.max_price"
  }
}
~~~

Gọi trong script query:

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script": {
      "script": {
        "id": "is-price-below",
        "params": {
          "max_price": 500.0
        }
      }
    }
  }
}
~~~

Có thể lưu script dùng trong script_score:

~~~http
PUT /_scripts/boost-base-score
{
  "script": {
    "lang": "painless",
    "source": "_score * params.boost"
  }
}
~~~

Gọi stored script:

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "laptop"
        }
      },
      "script": {
        "id": "boost-base-score",
        "params": {
          "boost": 1.15
        }
      }
    }
  }
}
~~~

Stored script source vẫn phải tuân theo context. Một script viết cho script_fields có return value không nhất thiết chạy nguyên trạng ở runtime field context cần emit.

## 10. Compilation cache và hiệu năng

### 10.1. Vì sao script compilation có cache?

Elasticsearch biên dịch Painless source thành dạng có thể thực thi. Biên dịch source cho mọi request sẽ tốn chi phí. Elasticsearch có script compilation cache để tái sử dụng compiled script.

Một source ổn định với params thay đổi thường có thể tái sử dụng cache tốt hơn nhiều source khác nhau được tạo từ input.

### 10.2. Params không làm source thay đổi

Hai request:

~~~json
{
  "source": "doc['price'].value * params.factor",
  "params": {
    "factor": 1.05
  }
}
~~~

và

~~~json
{
  "source": "doc['price'].value * params.factor",
  "params": {
    "factor": 1.10
  }
}
~~~

dùng cùng source, chỉ khác giá trị runtime param. Đây là cách thiết kế thuận lợi cho cache.

Ngược lại, nếu ứng dụng tạo source mới như:

~~~java
String source = "doc['price'].value * " + factor;
~~~

mỗi factor có thể tạo source khác nhau, làm tăng compile churn và có nguy cơ chạm compilation rate limit.

### 10.3. Stored script có làm nhanh hơn inline không?

Không nên mặc định như vậy. Với cùng source, ngôn ngữ và context, inline script và stored script có thể dùng compilation cache. Stored script chủ yếu:
- Giảm kích thước request.
- Tập trung quản lý source.
- Cho phép nhiều caller dùng một ID.
- Tạo quy trình version/release tập trung.

Thời gian thực thi script vẫn phụ thuộc số document, context, field access và độ phức tạp logic.

### 10.4. Tránh script đắt

- Không chạy vòng lặp lớn trên mỗi document nếu có thể dùng aggregation/query native.
- Không truy cập _source khi doc values đáp ứng yêu cầu.
- Không tạo source động.
- Không truyền collection quá lớn qua params.
- Giới hạn số hit và khoảng thời gian.
- Cân nhắc tính trước field dẫn xuất nếu được dùng liên tục.
- Benchmark p95/p99 trên dữ liệu gần production.

### 10.5. Theo dõi compilation

Có thể kiểm tra node script stats:

~~~http
GET /_nodes/stats/script
~~~

Quan sát các chỉ số như compilation, cache eviction và compilation limit events nếu phiên bản cluster cung cấp. Nếu compile count/eviction tăng nhanh, kiểm tra source có bị tạo động, có quá nhiều script ID/source khác nhau hoặc cache settings chưa phù hợp.

Các setting liên quan script cache và compilation rate là cấu hình node/cluster; thay đổi cần theo quy trình quản trị và đánh giá trên môi trường thử nghiệm. Không tùy tiện tăng compilation rate để che giấu source churn.

## 11. Bảo mật và quản trị script

### 11.1. Painless sandbox không thay thế kiểm soát ứng dụng

Painless giới hạn các API được phép và thực thi trong context có kiểm soát. Tuy vậy:
- Script vẫn tiêu thụ CPU và memory.
- Script có thể làm query chậm nếu tính toán trên nhiều document.
- Người có quyền lưu/cập nhật stored script có thể thay đổi logic được ứng dụng gọi.
- Client không nên được tự do gửi script source.

### 11.2. Quản lý quyền

Tách quyền:
- Ứng dụng runtime chỉ cần quyền search/index phù hợp.
- Pipeline triển khai script cần quyền quản lý stored scripts.
- Người vận hành cluster quản lý allowed script types/contexts và cluster settings.
- Không cấp quyền quản trị stored scripts cho mọi client search.

Các cluster setting như script.allowed_types và script.allowed_contexts có thể giới hạn loại script hoặc context được phép. Tên và khả năng cấu hình phụ thuộc phiên bản Elasticsearch; việc thay đổi thuộc trách nhiệm quản trị cluster.

### 11.3. Allowlist script ID

Nếu API chỉ cần tính giá sau giảm và tính margin, server chỉ nên gọi hai ID đã biết:
- discounted-price-v1
- product-margin-v1

Không nhận arbitrary script ID từ client. Tương tự, không nhận source, language hoặc context do người dùng cuối tự định nghĩa.

### 11.4. Kiểm soát params

- Kiểm tra kiểu dữ liệu.
- Kiểm tra range/min/max.
- Giới hạn số phần tử của list.
- Giới hạn độ dài chuỗi.
- Không cho truyền object lồng sâu không cần thiết.
- Không cho params điều khiển field/index ngoài allowlist.
- Không dùng params để xây query vượt tenant/ACL.
- Có timeout/rate limit cho endpoint có script nặng.

### 11.5. Stored script là artifact cần review

Stored script nên được quản lý như code:
- Có ID rõ ràng.
- Có version hoặc release convention.
- Có review và test.
- Có quyền update/delete riêng.
- Có kế hoạch rollback.
- Có danh sách caller phụ thuộc ID.
- Không cập nhật source dùng chung mà không đánh giá tác động.

## 12. Inline script và stored script trong Java

### 12.1. Params trong Elasticsearch Java API Client

REST JSON là hợp đồng dễ kiểm tra. Với Elasticsearch Java API Client, script có thể được tạo bằng typed builder. Ví dụ khái niệm:

~~~java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.json.JsonData;

import java.util.Map;

Map<String, JsonData> params = Map.of(
    "discount", JsonData.of(0.10)
);

Script inlineScript = Script.of(s -> s.inline(i -> i
    .lang("painless")
    .source("if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);")
    .params(params)
));
~~~

Ví dụ minh họa cách đóng gói source và params. Generated builder/overload có thể khác theo version Elasticsearch Java API Client; kiểm tra dependency thực tế và biên dịch bằng IDE/compiler.

### 12.2. Stored script reference

Pseudocode:

~~~java
// PSEUDOCODE: builder stored script phụ thuộc Java API Client version.
Script storedScript = Script.of(s -> s.stored(st -> st
    .id("discounted-price")
    .params(params)
));
~~~

Ứng dụng gửi ID và params, không gửi source. ID cần được server allowlist và script phải tồn tại trên cluster.

### 12.3. Tạo SearchRequest

Pseudocode:

~~~java
// PSEUDOCODE: phần script_fields builder phụ thuộc client version.
SearchRequest request = buildSearchRequest(
    "products-script-lab",
    "discounted_price",
    storedScript
);

SearchResponse<ProductDocument> response =
    elasticsearchClient.search(request, ProductDocument.class);
~~~

Đoạn trên minh họa kiến trúc, không phải API hoàn chỉnh có thể copy compile. Phần builder của script_fields và response fields thay đổi theo generated client version.

### 12.4. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp ElasticsearchOperations, NativeQuery và các abstraction cho search. Với script nâng cao, có thể dùng NativeQuery hoặc Elasticsearch Java API Client trực tiếp tùy version.

Một cấu trúc service phù hợp:

1. Controller nhận request nghiệp vụ, ví dụ discount.
2. Validator kiểm tra giá trị và quyền.
3. Service chọn script ID đã allowlist hoặc source cố định từ code.
4. Query builder truyền params đã validate.
5. Elasticsearch client thực thi.
6. Response mapper đọc fields/runtime values.
7. DTO trả giá trị tính toán cùng dữ liệu nguồn cần thiết.

Không để controller nhận Painless source rồi chuyển thẳng xuống Elasticsearch.

## 13. Lab 1 — Inline script và params

### Bước 1 — Tạo index và nạp dữ liệu

Chạy mapping và bulk data ở mục 3. Kiểm tra count bằng sáu.

### Bước 2 — Tính margin

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  }
}
~~~

Kiểm tra p-101 có margin 400 và p-201 có margin 150.

### Bước 3 — Thay đổi discount qua params

Chạy cùng source với discount 0.05, 0.10 và 0.20. So sánh discounted_price mà không thay source.

### Bước 4 — Kiểm tra missing field

Index thêm một document lab thiếu cost hoặc tạo dữ liệu thử nghiệm riêng. Xác nhận script trả null theo logic thay vì truy cập .value khi field không có.

### Bước 5 — So sánh script query với range query

Nếu điều kiện chỉ là price nhỏ hơn 500, chạy:
- script query dùng params.max_price.
- range query price.lt.

So sánh kết quả và giải thích vì sao range query native thường là lựa chọn tốt hơn.

## 14. Lab 2 — Stored script lifecycle

### Bước 1 — Lưu script

~~~http
PUT /_scripts/discounted-price-lab
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);"
  }
}
~~~

### Bước 2 — Đọc script

~~~http
GET /_scripts/discounted-price-lab
~~~

Xác nhận ID và source.

### Bước 3 — Gọi stored script

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "id": "discounted-price-lab",
        "params": {
          "discount": 0.10
        }
      }
    }
  }
}
~~~

### Bước 4 — Cập nhật có version

Tạo ID discounted-price-lab-v2 hoặc cập nhật ID hiện tại theo quy trình đã review. Chạy regression request với cùng params và so sánh kết quả.

### Bước 5 — Xóa script lab

~~~http
DELETE /_scripts/discounted-price-lab
DELETE /_scripts/discounted-price-lab-v2
~~~

Chỉ xóa ID thứ hai nếu bạn đã tạo nó. Không xóa stored script production hoặc script dùng chung.

## 15. Lab 3 — Runtime field và aggregation

### Bước 1 — Tạo runtime field margin

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin"
      }
    }
  }
}
~~~

### Bước 2 — Filter theo margin

~~~http
POST /products-script-lab/_search
{
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "query": {
    "range": {
      "margin": {
        "gte": 100
      }
    }
  },
  "fields": [
    "product_id",
    "margin"
  ]
}
~~~

### Bước 3 — So sánh với field được materialize

Thiết kế thêm field margin được tính lúc ingest hoặc cập nhật document. So sánh:
- Chi phí index/update.
- Chi phí query.
- Khả năng filter/sort/aggregation.
- Độ trễ khi thay đổi công thức.
- Tính nhất quán giữa dữ liệu nguồn và giá trị dẫn xuất.

Không có lựa chọn tốt nhất cho mọi trường hợp. Runtime field thuận tiện khi logic ít dùng hoặc cần thay đổi nhanh; materialized field phù hợp khi query thường xuyên và cần hiệu năng ổn định.

## 16. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Script compile liên tục | Source thay đổi theo mỗi request | Giữ source cố định, dùng params |
| Compilation rate limit | Quá nhiều source/context khác nhau | Tìm source churn, tái sử dụng script và theo dõi stats |
| Script lỗi khi field thiếu | Truy cập .value mà không kiểm tra size | Kiểm tra doc[field].size() |
| Script query chậm | Dùng script cho điều kiện có query native | Dùng term/range/exists/bool khi có thể |
| script_fields không dùng được trong filter | Giá trị chỉ được thêm vào hit sau query | Dùng runtime field hoặc index field |
| Runtime field aggregation chậm | Tính trên nhiều document trong mỗi request | Filter sớm hoặc materialize field |
| Stored script not found | ID sai hoặc chưa deploy trên cluster | GET script và kiểm tra deployment |
| Caller đột ngột đổi kết quả | Stored script ID bị cập nhật dùng chung | Version ID, review và rollout có kiểm soát |
| Params gây lỗi kiểu | Giá trị không đúng type/range | Validate ở API và kiểm tra trong script |
| Dữ liệu người dùng điều khiển script | Ghép chuỗi input vào source | Dùng params, allowlist script ID |
| Sort sai khi thiếu field | Fallback không phù hợp | Định nghĩa missing behavior rõ ràng |
| Score không hợp lệ | Script score trả giá trị không hợp lệ/âm | Kiểm tra công thức và miền score |
| Không truy cập được field text | Field không có doc values | Dùng keyword subfield hoặc mapping phù hợp |
| Stored script không chạy trong context khác | Script dùng contract return/emit hoặc API context khác | Viết source phù hợp từng context |
| Script chạy được nhưng tốn CPU | Logic phức tạp trên nhiều document | Tối ưu query, giảm tập document hoặc tính trước |

## 17. Checklist trước khi đưa vào production

- [ ] Script dùng Painless và context phù hợp.
- [ ] Source ổn định, dữ liệu động truyền qua params.
- [ ] Không ghép input người dùng vào source.
- [ ] Params được validate kiểu, range, độ dài và số phần tử.
- [ ] Field access kiểm tra missing trước khi đọc value.
- [ ] Ưu tiên doc values khi phù hợp.
- [ ] Dùng script_fields chỉ cho giá trị cần hiển thị trên hit.
- [ ] Dùng runtime field khi cần query/sort/aggregation trên giá trị tính toán.
- [ ] Dùng native Query DSL nếu có thể thay script.
- [ ] Stored script ID được allowlist và version hóa.
- [ ] Quyền quản lý stored scripts tách khỏi quyền search runtime.
- [ ] Script không thay thế tenant/ACL authorization.
- [ ] Đã đo compile/cache stats và tránh source churn.
- [ ] Đã benchmark latency/CPU/heap trên dữ liệu gần production.
- [ ] Có review, regression test và rollback cho stored script changes.
- [ ] Đã cân nhắc materialize field nếu script chạy thường xuyên trên corpus lớn.

## 18. Câu hỏi tự kiểm tra

1. Painless là gì và vì sao Elasticsearch dùng nó?
2. Inline script khác stored script ở cách phân phối source như thế nào?
3. Stored script có tự động nhanh hơn inline script cùng source không?
4. params giúp tái sử dụng compilation cache như thế nào?
5. Vì sao không nối input người dùng vào source?
6. script_fields khác runtime field ở khả năng query/aggregation nào?
7. Vì sao runtime field dùng emit còn script_fields thường dùng return?
8. doc values khác _source ra sao khi đọc trong script?
9. Script query phải trả về kiểu giá trị nào?
10. script_score nhận _score và params như thế nào?
11. Khi nào native range query tốt hơn script query?
12. Vì sao phải kiểm tra doc[field].size() trước khi đọc .value?
13. Stored script ID nên được quản lý và version hóa thế nào?
14. script.allowed_types và script.allowed_contexts có vai trò gì?
15. Params có thay thế authorization không?
16. Khi nào nên materialize field thay vì tính runtime?
17. Có thể dùng cùng source script cho mọi context không? Vì sao?
18. Theo dõi compilation/cache stats giúp phát hiện vấn đề gì?
19. Vì sao stored script update có thể ảnh hưởng nhiều caller?
20. Thiết kế API nào giúp client không thể gửi Painless source tùy ý?

### Bài tập tình huống

Một nền tảng thương mại điện tử cần tính giá sau giảm, margin, điểm ưu tiên sản phẩm và lọc sản phẩm theo công thức riêng. Một số công thức được dùng ở nhiều service; tỷ lệ giảm do request truyền vào. Dữ liệu có thể thiếu cost hoặc stock. Hệ thống có nhiều tenant và yêu cầu không cho client tự thực thi script.

Hãy thiết kế:
1. Mapping cho price, cost, stock, status và các field cần tính.
2. Inline script cho công thức thử nghiệm và stored script cho logic dùng chung.
3. Params cho discount, tax factor và ngưỡng stock.
4. Validation type/range ở API.
5. script_fields cho giá trị hiển thị và runtime field cho query/aggregation.
6. Native Query DSL cho các điều kiện có thể biểu diễn trực tiếp.
7. Script ID allowlist, versioning, deployment và rollback.
8. Tenant/ACL filter ở server.
9. Monitoring compilation/cache, latency và CPU.
10. Quyết định field nào nên materialize khi workload tăng.

Giải thích vì sao params an toàn hơn source interpolation, vì sao stored script không phải cơ chế phân quyền và vì sao script_fields không thể thay thế một field đã index trong mọi query.

## 19. Tài liệu tham khảo

- [Painless scripting language](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-language-specification) — cú pháp, kiểu dữ liệu và ngôn ngữ Painless.
- [Scripting](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting) — tổng quan script, inline và stored scripts.
- [Run scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-using) — cách gọi script trong Search API.
- [Stored scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-stored-scripts) — lưu, đọc, cập nhật và xóa stored script.
- [Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields#script-fields) — trả giá trị tính toán trong search hits.
- [Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields) — field tính toán lúc query.
- [Script settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/script-maximum-compilations-rate) — compilation rate và cấu hình liên quan.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — typed Java client cho Search API.

**Tiêu chí hoàn thành:** Người học viết được inline Painless script và truyền dữ liệu qua params; lưu, đọc, gọi, version và xóa stored script; chọn đúng context giữa script_fields, runtime field, script query, sort, score và aggregation; giải thích được compilation cache và giới hạn bảo mật; validate dữ liệu đầu vào, không ghép user input vào source; đồng thời tích hợp script request vào Java/Spring Data Elasticsearch theo nguyên tắc allowlist và least privilege.

