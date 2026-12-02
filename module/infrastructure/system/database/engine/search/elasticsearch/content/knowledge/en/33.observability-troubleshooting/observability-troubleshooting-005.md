# Chẩn đoán mapper_parsing_exception và dữ liệu sai kiểu

Lỗi mapper_parsing_exception xuất hiện khi Elasticsearch không thể chuyển một giá trị trong document thành kiểu dữ liệu mà mapping của field yêu cầu. Ví dụ, field price được khai báo là double nhưng ứng dụng gửi chuỗi "unknown", hoặc field address được map thành object nhưng request lại gửi một chuỗi. Elasticsearch từ chối document đó vì không thể tạo một giá trị phù hợp với cấu trúc đã định nghĩa.

Muốn xử lý dứt điểm, cần xác định field nào bị lỗi, kiểu dữ liệu mapping mong đợi, giá trị thực tế được gửi và thành phần nào tạo ra giá trị đó. Sửa mapping, sửa dữ liệu đầu vào hoặc chuyển đổi dữ liệu trong ingest pipeline phải dựa trên nguyên nhân. Nếu mapping hiện tại đã không còn phù hợp với dữ liệu hợp lệ của nghiệp vụ, thường cần tạo index mới với mapping đúng rồi reindex dữ liệu.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Quan sát và xử lý lỗi**, bài này tập trung vào cách đọc mapper_parsing_exception, đối chiếu mapping với payload, xử lý dữ liệu sai kiểu và ngăn lỗi lặp lại trong luồng ingest.

## 1. Hiểu mapper_parsing_exception

Mapping quy định Elasticsearch diễn giải và lưu trữ từng field như thế nào. Một field có thể có kiểu keyword, text, integer, long, double, date, boolean, object, nested, geo_point hoặc các kiểu chuyên biệt khác. Khi document được index, Elasticsearch phải parse giá trị gửi lên theo mapping của field tương ứng.

Ví dụ mapping:

~~~json
PUT products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      },
      "quantity": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Document hợp lệ:

~~~json
POST products/_doc/p-100
{
  "name": "Mechanical Keyboard",
  "price": 89.5,
  "quantity": 12,
  "created_at": "2026-11-29T10:30:00Z"
}
~~~

Document sau không hợp lệ với mapping trên vì price không thể parse thành số:

~~~json
POST products/_doc/p-101
{
  "name": "Wireless Mouse",
  "price": "unknown",
  "quantity": 5,
  "created_at": "2026-11-29T10:35:00Z"
}
~~~

Lỗi có thể có dạng rút gọn như sau:

~~~json
{
  "error": {
    "type": "mapper_parsing_exception",
    "reason": "failed to parse field [price] of type [double] in document with id 'p-101'. Preview of field's value: 'unknown'",
    "caused_by": {
      "type": "number_format_exception",
      "reason": "For input string: \"unknown\""
    }
  },
  "status": 400
}
~~~

Đây là ví dụ minh họa cấu trúc lỗi; nội dung chính xác phụ thuộc phiên bản và kiểu field. Hãy đọc cả ba phần:

- **type:** loại lỗi Elasticsearch báo ra. mapper_parsing_exception thường cho biết lỗi phát sinh trong quá trình parse field theo mapping.
- **reason:** mô tả field, kiểu mapping và giá trị preview nếu Elasticsearch cung cấp.
- **caused_by:** nguyên nhân sâu hơn, chẳng hạn number_format_exception hoặc lỗi parse ngày. Phần này thường giúp phân biệt lỗi dữ liệu với lỗi mapping.

Một lỗi có thể chứa nhiều lớp caused_by. Đừng chỉ tìm chuỗi mapper_parsing_exception rồi bỏ qua nguyên nhân sâu hơn.

### Phân biệt lỗi parse và lỗi mapping conflict

Hai tình huống dễ bị nhầm:

- **mapper_parsing_exception:** một document có giá trị không thể parse theo mapping hiện tại, ví dụ chuỗi không phải số gửi vào field double.
- **Mapping conflict giữa nhiều index:** cùng một field có kiểu khác nhau ở các index khác nhau, ví dụ price là double trong products-v1 nhưng keyword trong products-v2. Truy vấn nhiều index có thể gặp lỗi hoặc hành vi không đồng nhất dù từng document được index thành công trong index riêng.

Lỗi mapping conflict thường được phát hiện qua Field Capabilities API hoặc khi truy vấn nhiều index. Cần phân biệt nó với lỗi parse của một document cụ thể.

## 2. Đọc lỗi từ Index API và Bulk API

Khi gửi một document đơn lẻ, Elasticsearch thường trả HTTP 400 cùng phần error mô tả field bị lỗi. Ứng dụng nên lưu lại index, document ID, tên field, error type, caused_by và correlation ID để điều tra.

Với Bulk API, một request có thể chứa nhiều thao tác và mỗi thao tác có kết quả riêng. HTTP response của bulk không nên được dùng làm tín hiệu duy nhất để kết luận mọi document đều thành công. Kiểm tra trường errors và từng phần tử trong items.

Ví dụ request bulk:

~~~http
POST _bulk
{"index":{"_index":"products","_id":"p-101"}}
{"name":"Wireless Mouse","price":"unknown","quantity":5}
{"index":{"_index":"products","_id":"p-102"}}
{"name":"USB Hub","price":24.9,"quantity":8}
~~~

Phản hồi rút gọn có thể chứa một item lỗi và một item thành công:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "p-101",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price] of type [double]",
          "caused_by": {
            "type": "number_format_exception",
            "reason": "For input string: \"unknown\""
          }
        }
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "p-102",
        "status": 201,
        "result": "created"
      }
    }
  ]
}
~~~

Trong ví dụ, document p-102 vẫn được index thành công dù p-101 thất bại. Consumer của bulk phải đọc từng item, phân loại lỗi có thể retry và lỗi dữ liệu cần xử lý. Không retry vô hạn một document có giá trị sai kiểu vì mỗi lần gửi lại sẽ tiếp tục thất bại.

Nên xây dựng dead-letter queue (DLQ) hoặc index cách ly để giữ payload lỗi cùng thông tin nguồn, thời điểm, index đích và lý do thất bại. Giữ dữ liệu đủ để sửa và phát lại, đồng thời che hoặc loại bỏ thông tin nhạy cảm khỏi log và hệ thống quan sát.

## 3. Đối chiếu mapping với document thực tế

Bước đầu tiên là lấy mapping của index bị lỗi:

~~~http
GET products/_mapping
~~~

Có thể lấy mapping riêng của một field:

~~~http
GET products/_mapping/field/price
~~~

Đối chiếu đường dẫn field trong lỗi với cấu trúc document. Với object lồng nhau, field có thể có đường dẫn như customer.address.zip_code. Kiểm tra từng cấp object và kiểu dữ liệu cuối cùng.

Ví dụ mapping mong đợi:

~~~json
{
  "properties": {
    "customer": {
      "properties": {
        "address": {
          "properties": {
            "zip_code": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Document tương ứng:

~~~json
{
  "customer": {
    "address": {
      "zip_code": "700000"
    }
  }
}
~~~

Nếu ứng dụng gửi zip_code dưới dạng object hoặc array lồng không đúng cấu trúc, lỗi có thể xuất hiện ở field con. Hãy xem payload thực tế sau tất cả bước serialize, enrich và transform; không chỉ xem object trong code trước khi gửi request.

### Kiểm tra nhiều index

Nếu lỗi xuất hiện khi ứng dụng ghi hoặc truy vấn theo alias/wildcard trỏ tới nhiều index, kiểm tra mapping từng index và dùng Field Capabilities API:

~~~http
POST products-*/_field_caps?fields=price,created_at,status
~~~

API trả về các kiểu field được sử dụng trong tập index được chọn, cùng thông tin searchable và aggregatable khi có. Nếu một field có nhiều kiểu giữa các index, cần thống nhất schema hoặc tách nhóm index khi truy vấn.

Một ví dụ: products-2026.10 map price là double, trong khi products-legacy map price là keyword. Ứng dụng truy vấn products-* có thể gặp khác biệt khi sort, aggregate hoặc thực hiện thao tác yêu cầu cùng kiểu dữ liệu.

### Kiểm tra document và payload

Khi đã biết document ID và index, lấy document hiện có nếu nó đã được index:

~~~http
GET products/_doc/p-101
~~~

Tuy nhiên, document gây lỗi có thể chưa được ghi vào index nên GET không trả về payload bị từ chối. Khi đó phải lấy request từ log ứng dụng, DLQ hoặc hệ thống ingest. Tránh log toàn bộ document trong production nếu payload chứa dữ liệu cá nhân, bí mật hoặc thông tin thanh toán.

Ghi lại các thông tin tối thiểu:

- Index hoặc data stream đích.
- Document ID hoặc khóa nghiệp vụ có thể truy vết.
- Đường dẫn field bị lỗi.
- Kiểu field trong mapping.
- Kiểu và giá trị đầu vào sau serialization.
- Pipeline hoặc transform đã chạy.
- Error type, reason, caused_by và correlation ID.

## 4. Các kiểu dữ liệu sai thường gặp

### Số bị gửi thành chuỗi không hợp lệ

Field integer, long, float hoặc double cần giá trị có thể chuyển thành số theo quy tắc của field.

Mapping:

~~~json
{
  "properties": {
    "quantity": {
      "type": "integer"
    },
    "price": {
      "type": "double"
    }
  }
}
~~~

Payload sai:

~~~json
{
  "quantity": "many",
  "price": "free"
}
~~~

Payload phù hợp:

~~~json
{
  "quantity": 3,
  "price": 0.0
}
~~~

Nếu nghiệp vụ cần biểu diễn trạng thái như "free", không nên nhét chuỗi đó vào field số. Có thể dùng field riêng như price_type hoặc promotion_label, còn price giữ kiểu số nhất quán.

### Chuỗi số và tùy chọn coerce

Một số field số cho phép Elasticsearch chuyển chuỗi số như "12" thành số khi coerce được bật. Coercion có thể hữu ích với nguồn dữ liệu không nhất quán, nhưng không nên xem nó là cách thay thế kiểm tra kiểu ở ứng dụng.

Với kiểu số nguyên, coercion có thể cắt phần thập phân trong một số trường hợp. Ví dụ, giá trị 12.7 được đưa vào field integer có thể trở thành 12 khi coercion cho phép. Điều này có thể làm mất ý nghĩa dữ liệu nếu ứng dụng không chủ động kiểm tra.

Có thể xem setting coerce của index hoặc field. Ví dụ đặt mặc định cho index:

~~~json
PUT products-v2
{
  "settings": {
    "index.mapping.coerce": false
  },
  "mappings": {
    "properties": {
      "quantity": {
        "type": "integer"
      }
    }
  }
}
~~~

Setting cấp index có thể được ghi đè ở cấp field nếu kiểu field hỗ trợ. Chỉ bật coercion khi hợp đồng dữ liệu cho phép chuyển đổi đó và đã có kiểm thử cho các trường hợp biên.

### Ngày tháng không đúng format

Field date chỉ chấp nhận giá trị khớp một trong các format được cấu hình. Chuỗi ngày như "29/11/2026" có thể không parse được với format mặc định nếu không có pattern tương ứng.

Mapping rõ format:

~~~json
PUT events-v2
{
  "mappings": {
    "properties": {
      "occurred_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis||dd/MM/yyyy"
      }
    }
  }
}
~~~

Các payload có thể được chấp nhận theo format đã khai báo:

~~~json
{
  "occurred_at": "2026-11-29T10:30:00Z"
}
~~~

~~~json
{
  "occurred_at": "29/11/2026"
}
~~~

Hãy thống nhất timezone và biểu diễn thời gian ở phía ứng dụng. Một timestamp thiếu timezone có thể được diễn giải theo quy tắc không giống kỳ vọng của nghiệp vụ. Nếu dữ liệu nguồn có nhiều định dạng, chuẩn hóa về ISO 8601 trước khi index hoặc khai báo format có chủ đích.

### Object bị gửi thành scalar hoặc ngược lại

Mapping object:

~~~json
{
  "properties": {
    "address": {
      "type": "object",
      "properties": {
        "city": {
          "type": "keyword"
        },
        "postal_code": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

Document phù hợp:

~~~json
{
  "address": {
    "city": "Ho Chi Minh City",
    "postal_code": "700000"
  }
}
~~~

Document sai cấu trúc:

~~~json
{
  "address": "Ho Chi Minh City"
}
~~~

Một field đã được map là object không thể nhận scalar string thay cho object. Tương tự, field đã map là keyword không thể nhận object JSON.

Nếu dữ liệu thực tế cần lưu cả giá trị hiển thị và cấu trúc địa chỉ, thiết kế schema rõ ràng, ví dụ address_text cho chuỗi hiển thị và address cho object.

### Object và nested

Kiểu object thông thường làm phẳng các giá trị con vào cùng document nội bộ. Kiểu nested tạo các nested document riêng để bảo toàn quan hệ giữa các object trong array.

Ví dụ mapping nested:

~~~json
{
  "properties": {
    "items": {
      "type": "nested",
      "properties": {
        "sku": {
          "type": "keyword"
        },
        "quantity": {
          "type": "integer"
        }
      }
    }
  }
}
~~~

Document:

~~~json
{
  "items": [
    {
      "sku": "SKU-1",
      "quantity": 2
    },
    {
      "sku": "SKU-2",
      "quantity": 1
    }
  ]
}
~~~

Nếu cùng một field đã được tạo là object, không thể đổi trực tiếp thành nested bằng update mapping. Khi cần thay đổi semantics truy vấn, phải tạo index mới với mapping phù hợp rồi chuyển dữ liệu.

### Array chứa nhiều kiểu dữ liệu

Elasticsearch không có kiểu array riêng trong mapping. Một field có thể nhận nhiều giá trị cùng kiểu, nhưng các phần tử phải tương thích với kiểu đã map.

Ví dụ field tags dạng keyword có thể nhận:

~~~json
{
  "tags": ["database", "search", "observability"]
}
~~~

Nhưng một array trộn object và string hoặc trộn chuỗi không phải số với số có thể gây lỗi parse hoặc mapping không mong muốn:

~~~json
{
  "quantity": [1, "many", 3]
}
~~~

Chuẩn hóa array ở phía ứng dụng, xác định kiểu phần tử và loại bỏ hoặc cách ly phần tử sai trước khi gửi.

### Boolean và giá trị null

Field boolean cần giá trị mà Elasticsearch có thể chuyển đổi theo quy tắc của kiểu field. Chuỗi tùy ý như "enabled" hoặc "yes" không nên được gửi nếu không nằm trong tập giá trị được hỗ trợ hoặc không được chuẩn hóa trước.

Giá trị null thường không tạo giá trị indexed cho field. Nếu cần phân biệt "không có dữ liệu", "chưa xác định" và false, hãy thiết kế schema riêng, chẳng hạn thêm status hoặc is_configured thay vì dùng nhiều kiểu giá trị trong một field.

## 5. Dynamic mapping và lỗi do dữ liệu đến không theo schema

Khi dynamic mapping được bật, Elasticsearch có thể tự tạo mapping cho field mới dựa trên giá trị đầu tiên mà nó quan sát được. Điều này tiện cho dữ liệu linh hoạt, nhưng có rủi ro nếu cùng một field được gửi với nhiều kiểu khác nhau.

Ví dụ document đầu tiên gửi:

~~~json
POST events/_doc/1
{
  "response_time": 120
}
~~~

Elasticsearch có thể tự map response_time thành long. Nếu document sau gửi:

~~~json
POST events/_doc/2
{
  "response_time": "fast"
}
~~~

document thứ hai không thể parse thành long và có thể gây mapper_parsing_exception.

Đây là lý do nên khai báo mapping cho các field quan trọng trước khi ingest. Không để kiểu dữ liệu của field nghiệp vụ phụ thuộc vào document đến đầu tiên.

### Chọn dynamic phù hợp

Có ba lựa chọn thường dùng:

| Giá trị dynamic | Hành vi | Khi phù hợp |
|---|---|---|
| true | Tự tạo mapping cho field mới | Schema thay đổi có kiểm soát và dữ liệu đáng tin |
| false | Không tạo mapping cho field mới; field vẫn có thể nằm trong _source | Muốn giữ payload nhưng không index field lạ |
| strict | Từ chối document có field chưa khai báo | Cần hợp đồng schema nghiêm ngặt |

Ví dụ strict mapping:

~~~json
PUT orders-v2
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "total": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Với dynamic strict, field ngoài schema cũng có thể làm document bị từ chối. Cách này giúp phát hiện sớm thay đổi payload, nhưng ứng dụng cần xử lý lỗi và có quy trình cập nhật schema.

Dynamic false phù hợp khi muốn giữ các field bổ sung trong _source mà không đưa chúng vào mapping. Nếu field lạ cần searchable hoặc aggregatable, phải bổ sung mapping sau khi đánh giá.

### Dùng dynamic templates

Dynamic templates cho phép quyết định kiểu mapping của field mới dựa trên tên field hoặc kiểu dữ liệu được phát hiện. Ví dụ các field có hậu tố _id được map thành keyword:

~~~json
PUT telemetry-v2
{
  "mappings": {
    "dynamic_templates": [
      {
        "id_fields_as_keyword": {
          "match": "*_id",
          "mapping": {
            "type": "keyword"
          }
        }
      }
    ],
    "properties": {
      "message": {
        "type": "text"
      }
    }
  }
}
~~~

Dynamic templates giúp kiểm soát một nhóm field mới, nhưng không tự sửa payload sai kiểu. Nếu field price đã được map là double và document gửi "unknown", template không thay đổi mapping hiện tại.

## 6. Dùng ingest pipeline để chuẩn hóa dữ liệu

Ingest pipeline có thể chuyển đổi dữ liệu trước khi Elasticsearch áp dụng mapping. Đây là nơi phù hợp để chuẩn hóa kiểu từ các nguồn đã biết, ví dụ chuyển chuỗi số sang double, chuẩn hóa timestamp hoặc loại bỏ field không hợp lệ theo quy tắc nghiệp vụ.

Ví dụ pipeline chuyển price thành double. Nếu chuyển đổi thất bại, pipeline loại bỏ field price khỏi document và đánh dấu trạng thái để hệ thống xử lý tiếp:

~~~json
PUT _ingest/pipeline/normalize-product-price
{
  "description": "Normalize price from upstream payload",
  "processors": [
    {
      "convert": {
        "field": "price",
        "type": "double",
        "ignore_missing": true,
        "on_failure": [
          {
            "remove": {
              "field": "price"
            }
          },
          {
            "set": {
              "field": "price_parse_status",
              "value": "INVALID"
            }
          }
        ]
      }
    }
  ]
}
~~~

Mapping đích cần khai báo field đánh dấu:

~~~json
PUT products-normalized
{
  "mappings": {
    "properties": {
      "price": {
        "type": "double"
      },
      "price_parse_status": {
        "type": "keyword"
      }
    }
  }
}
~~~

Trước khi áp dụng pipeline cho dữ liệu production, mô phỏng bằng Simulate API:

~~~json
POST _ingest/pipeline/normalize-product-price/_simulate
{
  "docs": [
    {
      "_source": {
        "name": "Keyboard",
        "price": "89.5"
      }
    },
    {
      "_source": {
        "name": "Mouse",
        "price": "unknown"
      }
    }
  ]
}
~~~

Kết quả mô phỏng giúp xác nhận document hợp lệ được chuyển thành số và document lỗi được đánh dấu theo quy tắc. Ví dụ trên chủ động loại field price sai kiểu; nếu nghiệp vụ không cho phép mất giá trị đó, hãy chuyển document vào DLQ hoặc index cách ly thay vì tiếp tục ingest như thể dữ liệu đã đầy đủ.

Pipeline không nên âm thầm biến dữ liệu sai thành 0 hoặc giá trị mặc định tùy tiện. Một phép chuyển đổi có thể làm thay đổi ý nghĩa nghiệp vụ; phải có quy tắc, metric và audit để biết bao nhiêu document đã bị chuyển đổi hoặc cách ly.

### Gắn pipeline vào request index

Có thể gọi pipeline qua query parameter:

~~~http
POST products-normalized/_doc?pipeline=normalize-product-price
{
  "name": "Keyboard",
  "price": "89.5"
}
~~~

Với Bulk API, có thể chỉ định pipeline cho request hoặc cho từng thao tác theo khả năng API. Hãy kiểm tra pipeline thực tế đã được áp dụng bằng cách mô phỏng và gửi một document thử vào index kiểm tra.

## 7. Chọn cách khắc phục đúng nguyên nhân

Không phải lỗi mapper_parsing_exception nào cũng nên sửa bằng mapping. Chọn cách xử lý dựa trên hợp đồng dữ liệu.

| Nguyên nhân | Cách xử lý phù hợp |
|---|---|
| Ứng dụng serialize số thành chuỗi tùy ý | Sửa serializer hoặc validate DTO trước khi gửi |
| Chuỗi số hợp lệ nhưng mapping không nhận theo cấu hình hiện tại | Xem xét coerce có kiểm soát hoặc chuẩn hóa bằng pipeline |
| Chuỗi ngày sai format | Chuẩn hóa timezone/format hoặc định nghĩa date format rõ |
| Object bị gửi thành scalar | Sửa cấu trúc payload và schema nguồn |
| Array trộn nhiều kiểu | Chuẩn hóa kiểu phần tử hoặc tách field theo ý nghĩa |
| Dynamic mapping chọn sai kiểu từ document đầu tiên | Khai báo mapping/template và tạo index mới nếu kiểu đã cố định |
| Nhiều index có cùng field nhưng khác kiểu | Dùng Field Capabilities API, chuẩn hóa schema hoặc tách truy vấn |
| Document có field lạ trong dynamic strict | Cập nhật hợp đồng schema hoặc xử lý field trước khi index |

### Khi có thể sửa ứng dụng hoặc pipeline

Nếu mapping hiện tại đúng với nghiệp vụ, sửa dữ liệu đầu vào. Ví dụ price phải là số thì API upstream cần gửi số, không gửi chuỗi "free". Nếu "free" là trạng thái khuyến mãi, chuyển nó sang field riêng.

Nếu nhiều nguồn gửi cùng một field theo định dạng khác nhau, dùng pipeline để chuẩn hóa trước khi mapping. Nên kiểm tra cả dữ liệu hợp lệ, null, chuỗi rỗng, giá trị vượt giới hạn, dấu thập phân và timezone.

### Khi cần tạo index mới

Kiểu dữ liệu của field đã được map không thể đổi trực tiếp bằng PUT mapping. Ví dụ không thể đổi field price từ keyword thành double chỉ bằng cách cập nhật properties.

Quy trình thông thường:

1. Xác định mapping mới và kiểm tra trên dữ liệu đại diện.
2. Tạo index đích với schema đúng.
3. Tạo ingest pipeline hoặc script chuyển đổi dữ liệu nếu cần.
4. Reindex từ index cũ sang index mới.
5. Đối chiếu số document, các bản ghi lỗi, mapping và truy vấn.
6. Đồng bộ các thao tác ghi phát sinh trong thời gian chuyển đổi.
7. Chuyển alias đọc/ghi sang index mới sau khi xác minh.
8. Giữ index cũ theo thời gian rollback và chính sách retention.

Tạo index đích:

~~~json
PUT products-v2
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      },
      "price_parse_status": {
        "type": "keyword"
      },
      "quantity": {
        "type": "integer"
      }
    }
  }
}
~~~

Reindex và áp dụng pipeline chuẩn hóa:

~~~json
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "pipeline": "normalize-product-price"
  }
}
~~~

Reindex có thể gặp lỗi ở các document khác ngoài field đang điều tra. Kiểm tra kết quả task, số lượng document đã xử lý và lỗi từng phần. Nếu dữ liệu lớn, dùng wait_for_completion=false và theo dõi task thay vì giữ một request đồng bộ quá lâu.

Nếu ứng dụng đang ghi trong lúc reindex, cần cơ chế đồng bộ thay đổi. Có thể tạm dừng ghi trong cửa sổ cutover, dual-write có kiểm soát hoặc phát lại event từ nguồn dữ liệu chuẩn. Chỉ đổi alias sau khi xác nhận không mất các thao tác ghi mới.

Ví dụ chuyển alias:

~~~json
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products",
        "is_write_index": true
      }
    }
  ]
}
~~~

Thao tác alias được gửi trong một request để thay đổi các action cùng nhau. Xác minh alias hiện trỏ đúng index trước khi mở lại luồng ghi.

## 8. Tìm và phát lại document bị lỗi

Sau khi sửa mapping hoặc pipeline, cần xử lý các document đã bị từ chối. Elasticsearch không tự động lưu document thất bại để retry. Nếu ứng dụng không lưu payload lỗi, dữ liệu có thể bị mất khỏi luồng ingest.

Một DLQ nên giữ:

- Payload gốc hoặc phiên bản đã được che dữ liệu nhạy cảm.
- Index đích và document ID.
- Thời điểm phát sinh và nguồn gửi.
- Error type, reason, caused_by.
- Phiên bản schema hoặc pipeline lúc xảy ra lỗi.
- Trạng thái xử lý và số lần retry.

Quy trình phát lại:

1. Xác nhận mapping và pipeline mới đã được triển khai.
2. Chọn một nhóm nhỏ document lỗi đại diện.
3. Chạy pipeline simulate hoặc gửi vào index thử.
4. Phát lại với ID ổn định để tránh tạo bản ghi trùng.
5. Kiểm tra kết quả từng item trong Bulk API.
6. Chỉ đánh dấu DLQ record đã xử lý khi document được index thành công và dữ liệu được xác minh.
7. Tăng dần batch size và theo dõi lỗi, throughput cùng cluster health.

Không xóa DLQ sau khi gửi lại request. Chỉ xóa hoặc archive record khi có xác nhận thành công và chính sách lưu trữ cho phép.

## 9. Ngăn lỗi lặp lại ở tầng ứng dụng

Mapping là hợp đồng dữ liệu giữa ứng dụng và Elasticsearch. Hãy đặt hợp đồng này ở một nơi có thể kiểm tra và version hóa.

Ở ứng dụng:

- Dùng DTO có kiểu dữ liệu rõ ràng thay vì Map tùy ý cho field nghiệp vụ.
- Validate số, ngày, boolean, object và array trước khi serialize.
- Chuẩn hóa timezone và đơn vị đo.
- Phân biệt giá trị không có, null, chuỗi rỗng và giá trị mặc định.
- Không dùng cùng một field cho nhiều ý nghĩa hoặc nhiều kiểu.
- Ghi nhận schema version và correlation ID để truy vết.

Ở Elasticsearch:

- Dùng explicit mapping cho field quan trọng.
- Quản lý index template để index mới có cùng schema.
- Dùng dynamic strict ở vùng dữ liệu cần hợp đồng chặt.
- Dùng dynamic templates cho nhóm field có quy tắc rõ.
- Dùng ingest pipeline để chuẩn hóa nguồn dữ liệu không đồng nhất.
- Theo dõi bulk item failures và DLQ rate.
- Dùng Field Capabilities API để phát hiện mapping conflict giữa nhiều index.

### Quản lý schema theo version

Khi thay đổi kiểu field, tạo version index mới như products-v2 thay vì cố sửa field cũ. Gắn alias ổn định cho ứng dụng để việc chuyển index không buộc mọi client phải thay tên index ngay lập tức.

Index template giúp áp dụng mapping cho index mới:

~~~json
PUT _index_template/products-template
{
  "index_patterns": ["products-*"],
  "template": {
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "name": {
          "type": "text"
        },
        "price": {
          "type": "double"
        },
        "quantity": {
          "type": "integer"
        },
        "created_at": {
          "type": "date"
        }
      }
    }
  }
}
~~~

Kiểm tra template trước khi tạo index:

~~~http
POST _index_template/_simulate_index/products-2026.11
~~~

Việc thay template chỉ ảnh hưởng index mới hoặc index được tạo lại theo template; nó không tự chuyển kiểu field trong index đã tồn tại.

## 10. Theo dõi lỗi ingest và mapping

Để phát hiện lỗi trước khi người dùng báo, nên thu thập metric ở cả tầng ứng dụng và Elasticsearch.

Các chỉ số hữu ích:

- Tổng document được gửi và được index thành công.
- Số bulk request có errors=true.
- Số item lỗi theo error type và index.
- Tỷ lệ mapper_parsing_exception trên tổng document.
- Số record vào DLQ và tuổi của record lâu nhất.
- Số lần retry và tỷ lệ retry thành công.
- Ingest pipeline failure count.
- Thời gian xử lý bulk, indexing pressure, CPU và disk I/O.
- Mapping field count và tốc độ tăng số field.

Không dùng document ID hoặc giá trị payload làm label metric có cardinality cao. Dùng tên index, pipeline, error type và nguồn ingest đã chuẩn hóa. Log chi tiết cần được kiểm soát quyền truy cập và che dữ liệu nhạy cảm.

Có thể kiểm tra thống kê ingest pipeline:

~~~http
GET _nodes/stats/ingest
~~~

Kiểm tra mapping và field capabilities định kỳ:

~~~http
GET products/_mapping
~~~

~~~http
POST products-*/_field_caps?fields=price,quantity,created_at
~~~

Nếu tỷ lệ lỗi tăng đột ngột sau một lần release, so sánh schema version, serializer, template và pipeline của release mới với phiên bản trước. Tìm theo correlation ID để nối request ứng dụng với lỗi bulk và log Elasticsearch.

## 11. Quy trình chẩn đoán thực tế

Khi nhận được mapper_parsing_exception, thực hiện theo trình tự sau:

1. **Xác định phạm vi:** lỗi đến từ Index API hay Bulk API; một index hay nhiều index; một field hay nhiều field.
2. **Đọc caused_by:** tìm nguyên nhân sâu nhất như number_format_exception hoặc lỗi parse date.
3. **Lấy mapping:** dùng GET index/_mapping hoặc GET index/_mapping/field/field_name.
4. **Kiểm tra payload:** lấy document từ request log hoặc DLQ, đối chiếu kiểu thực tế sau serialization.
5. **Kiểm tra pipeline:** xem pipeline đã chuyển đổi hoặc làm thay đổi field chưa; dùng _simulate để kiểm tra.
6. **Kiểm tra index khác:** dùng _field_caps khi alias hoặc wildcard chứa nhiều index.
7. **Chọn cách sửa:** sửa upstream, chuẩn hóa bằng pipeline, điều chỉnh dynamic policy hoặc tạo index mới.
8. **Thử với dữ liệu đại diện:** kiểm tra cả giá trị hợp lệ, null, chuỗi rỗng, biên số và dữ liệu lỗi.
9. **Phát lại document lỗi:** xử lý DLQ theo batch nhỏ và kiểm tra từng item.
10. **Theo dõi sau sửa:** đo tỷ lệ lỗi, ingest throughput và mapping conflict để xác nhận sự cố đã được giải quyết.

Ví dụ tình huống:

Một ứng dụng ghi đơn hàng vào index orders. Sau khi triển khai phiên bản mới, bulk request bắt đầu có nhiều item lỗi ở field total. Mapping quy định total là double, nhưng phiên bản mới serialize giá trị tiền thành chuỗi có ký hiệu tiền tệ như "1,250 USD".

Điều tra cho thấy caused_by là lỗi chuyển chuỗi thành số. Cách sửa phù hợp là chuẩn hóa số tiền ở ứng dụng thành giá trị số và lưu đơn vị tiền ở field riêng như currency. Không đổi total thành keyword chỉ để request mới được chấp nhận, vì việc đó làm hỏng khả năng sort và aggregation số trên toàn bộ dữ liệu.

Sau khi phát hành serializer mới, lấy các record thất bại từ DLQ, chuẩn hóa, phát lại theo batch và kiểm tra từng bulk item. Theo dõi lỗi total trong các request mới để bảo đảm lỗi không còn tái diễn.

## 12. Những lỗi xử lý thường gặp

- **Chỉ sửa một document mẫu:** các payload khác vẫn có thể chứa giá trị sai kiểu hoặc sai format.
- **Đổi field số thành keyword để tránh lỗi:** có thể làm mất khả năng tính toán, range query và aggregation số.
- **Bật coerce toàn cục mà không kiểm thử:** có thể biến đổi dữ liệu không đúng ý nghĩa, đặc biệt khi số thập phân đi vào field integer.
- **Dùng ignore_malformed cho mọi field:** một số field hỗ trợ setting này, nhưng nó có thể bỏ qua giá trị sai và làm document thiếu dữ liệu. Chỉ dùng khi nghiệp vụ chấp nhận và có giám sát.
- **Để dynamic mapping tự quyết định kiểu field quan trọng:** document đến đầu tiên có thể khiến mapping không phù hợp với dữ liệu về sau.
- **Cập nhật mapping để đổi kiểu field hiện có:** Elasticsearch không cho đổi trực tiếp kiểu; cần index mới và chuyển dữ liệu.
- **Bỏ qua Bulk API errors:** một request có thể chứa cả item thành công và item thất bại.
- **Retry vô hạn document sai dữ liệu:** retry không sửa được nguyên nhân parse.
- **Xóa DLQ sau khi gửi lại:** có thể mất dữ liệu nếu thao tác retry tiếp tục thất bại.
- **Không kiểm tra mapping conflict giữa index:** truy vấn qua alias hoặc wildcard có thể gặp các kiểu field khác nhau.

## 13. Checklist phòng ngừa mapper_parsing_exception

- [ ] Mapping của field nghiệp vụ quan trọng được khai báo tường minh.
- [ ] Kiểu dữ liệu trong DTO khớp với mapping.
- [ ] Date format và timezone được thống nhất.
- [ ] Object, nested và array có cấu trúc nhất quán.
- [ ] Dynamic mapping được chọn theo mức độ kiểm soát schema.
- [ ] Dynamic templates có quy tắc rõ và được kiểm thử.
- [ ] Coerce chỉ được bật khi chuyển đổi có ý nghĩa nghiệp vụ.
- [ ] Ingest pipeline đã được simulate với dữ liệu hợp lệ và lỗi.
- [ ] Bulk consumer kiểm tra errors và từng item.
- [ ] DLQ lưu đủ thông tin để sửa và phát lại.
- [ ] Mapping conflict giữa các index được kiểm tra bằng field_caps.
- [ ] Có quy trình tạo index mới, reindex và chuyển alias khi đổi kiểu field.
- [ ] Log lỗi không làm lộ payload nhạy cảm.
- [ ] Dashboard và cảnh báo theo dõi tỷ lệ lỗi ingest.

mapper_parsing_exception là tín hiệu cho thấy dữ liệu gửi đến Elasticsearch không khớp với hợp đồng mapping tại thời điểm index. Khi lần theo field, mapping, payload và caused_by, có thể xác định rõ nên sửa nguồn dữ liệu, chuẩn hóa ở pipeline hay thiết kế lại schema. Kiểm soát kiểu dữ liệu từ ứng dụng, template và ingest pipeline sẽ giảm lỗi lặp lại, đồng thời giữ chất lượng dữ liệu cho tìm kiếm và aggregation.

