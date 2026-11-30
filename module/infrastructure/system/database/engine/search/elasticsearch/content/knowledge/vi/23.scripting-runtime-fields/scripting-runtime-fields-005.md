# Khai báo runtime_mappings cho từng yêu cầu tìm kiếm

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Khi lập chỉ mục dữ liệu, đôi khi ta chưa biết hết nhu cầu phân tích hoặc cần thử một trường dẫn xuất trước khi quyết định thay đổi mapping và pipeline ingest. Một ví dụ quen thuộc là tính tổng tiền của đơn hàng từ số lượng và đơn giá, nhóm thời điểm theo thứ trong tuần, chuẩn hóa một giá trị cũ hoặc trích xuất thuộc tính từ cấu trúc document.

Elasticsearch hỗ trợ **runtime fields**: các trường được tính khi truy vấn thay vì lưu sẵn trong inverted index hoặc doc values. Với Search API, có thể khai báo trường runtime ngay trong phần **runtime_mappings** của từng request. Trường này chỉ tồn tại trong ngữ cảnh request đó, nên phù hợp để khám phá dữ liệu, thử công thức hoặc phục vụ một báo cáo riêng mà chưa cần thay đổi mapping của index.

Bài này tập trung vào request-level runtime_mappings, cách viết Painless script, kiểm tra giá trị thiếu, sử dụng trường runtime trong query/sort/aggregation và đánh giá chi phí thực thi.

Sau bài học, bạn có thể:

1. Giải thích runtime field và phạm vi tồn tại của runtime_mappings trong Search API.
2. Khai báo runtime field với type, script, params và emit.
3. Truy cập field qua doc values và xử lý document thiếu giá trị.
4. Dùng runtime field trong query, sort, aggregation và fields response.
5. Phân biệt runtime_mappings cấp request với runtime mapping cấp index.
6. So sánh runtime field, script_fields và field được index sẵn.
7. Đánh giá chi phí Painless, script compilation, heap và latency.
8. Thiết kế ví dụ tính toán an toàn, có kiểu dữ liệu rõ ràng.
9. Tích hợp request vào Java/Spring Boot.
10. Xác định khi nào nên chuyển trường runtime thành field được tính ở ingest hoặc index time.

> **Nguyên tắc:** runtime_mappings cho phép bổ sung một trường tính toán trong đúng một search request. Nó giúp thử nghiệm nhanh và tránh thay đổi index, nhưng script phải chạy khi Elasticsearch cần giá trị đó. Nếu một trường được dùng thường xuyên để lọc, sắp xếp hoặc tổng hợp trên tập dữ liệu lớn, hãy cân nhắc index sẵn giá trị.

## 2. Runtime field là gì?

Runtime field là field được đánh giá tại query time. Elasticsearch chạy script cho document cần giá trị và phát ra một hoặc nhiều giá trị theo type đã khai báo.

Một runtime field có thể giúp:

- Tạo field dẫn xuất mà không reindex dữ liệu.
- Thử schema hoặc công thức trước khi đưa vào mapping chính thức.
- Chuẩn hóa dữ liệu không đồng nhất trong lúc tìm kiếm.
- Ghi đè cách diễn giải một field hiện có trong phạm vi truy vấn.
- Dùng cùng một giá trị tính toán cho query, sort, aggregation và response fields.

Ví dụ, document lưu số lượng và đơn giá:

~~~json
{
  "order_id": "ORD-1001",
  "quantity": 3,
  "unit_price": 250000
}
~~~

Ta có thể tính tổng dòng hàng:

\[
line\_total = quantity \times unit\_price
\]

Nếu cần thử báo cáo trong một request, không cần bổ sung field line_total vào từng document. Ta khai báo runtime field và để Elasticsearch tính khi chạy request.

### 2.1. Runtime field không phải field được index

Runtime field không được ghi vào inverted index như keyword/text field thông thường. Giá trị được tính khi truy vấn cần đến nó. Vì vậy:

- Không làm tăng index size theo cách của một field được index sẵn.
- Không cần reindex chỉ để thêm định nghĩa runtime field.
- Có thể tốn CPU và tăng latency vì script được thực thi trong quá trình tìm kiếm.
- Không thể mặc định có cùng hiệu năng với field được index và có doc values.
- Giá trị runtime không xuất hiện trong _source của document gốc.

### 2.2. Sơ đồ xử lý

~~~mermaid
flowchart TD
    REQ["Search request"] --> MAP["runtime_mappings"]
    MAP --> SCRIPT["Painless script + params"]
    DOC["Document đã index"] --> INPUT["doc values / _source"]
    INPUT --> SCRIPT
    SCRIPT --> EMIT["emit(value)"]
    EMIT --> USE["query / sort / aggregation / fields"]
    USE --> RESP["Search response"]
~~~

Runtime field chỉ được tính khi có phần request cần đọc giá trị. Ví dụ dùng nó trong aggregation có thể khiến script chạy trên nhiều document phù hợp; chỉ lấy field runtime trong response của top hits thường có phạm vi thực thi nhỏ hơn.

## 3. runtime_mappings trong Search API

Đặt runtime_mappings ở cấp cao nhất của search request, cùng cấp với query, sort, aggs, fields và size.

Cấu trúc tổng quát:

~~~http
GET /my-index/_search
{
  "runtime_mappings": {
    "runtime_field_name": {
      "type": "keyword",
      "script": {
        "source": "emit('calculated-value')"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": [
    "runtime_field_name"
  ]
}
~~~

Một field definition thường có:

| Thành phần | Vai trò |
|---|---|
| Tên field | Tên runtime field mà query có thể tham chiếu |
| type | Kiểu dữ liệu của giá trị được emit |
| script.source | Mã Painless tạo giá trị |
| script.params | Tham số thay đổi theo request |
| format | Định dạng cho runtime field kiểu date khi cần |
| on_script_error | Chính sách xử lý lỗi script nếu được cấu hình |

Trong phần lớn trường hợp, ta chỉ cần type, script.source và có thể thêm script.params.

### 3.1. Cùng cấu trúc với runtime mapping

Định nghĩa trong runtime_mappings của request sử dụng cùng dạng field definition với runtime section ở index mapping. Khác biệt chính là phạm vi:

- runtime_mappings: chỉ áp dụng cho search request hiện tại.
- mappings.runtime: định nghĩa runtime field trong mapping của index, có hiệu lực cho các truy vấn trên index đó.

Không cần sửa mapping index để thử request-level runtime field.

### 3.2. Trường runtime cùng tên với field đã index

Runtime field khai báo trong request có thể dùng cùng tên với field trong mapping. Khi đó định nghĩa runtime trong request được ưu tiên trong phạm vi request và che khuất giá trị field đã map.

Đây là khả năng hữu ích khi kiểm tra một cách diễn giải khác, nhưng cũng là nguồn lỗi khó phát hiện. Tránh đặt tên trùng trong truy vấn nghiệp vụ thông thường. Nếu cố ý override, hãy đặt tên rõ trong code review và test để biết query đang đọc giá trị nào.

## 4. Chuẩn bị index thực hành

Ta dùng ví dụ đơn hàng. Index lưu dữ liệu gốc như số lượng, đơn giá, trạng thái và thời gian tạo. Trường tổng tiền chưa được lưu.

~~~http
PUT /orders-runtime-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "quantity": {
        "type": "long"
      },
      "unit_price": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Nạp dữ liệu mẫu:

~~~http
POST /orders-runtime-lab/_bulk?refresh=wait_for
{"index":{"_id":"1"}}
{"order_id":"ORD-1001","tenant_id":"tenant-a","status":"paid","category":"audio","quantity":3,"unit_price":250000,"created_at":"2026-11-01T08:15:00Z"}
{"index":{"_id":"2"}}
{"order_id":"ORD-1002","tenant_id":"tenant-a","status":"paid","category":"computer","quantity":1,"unit_price":12500000,"created_at":"2026-11-02T10:30:00Z"}
{"index":{"_id":"3"}}
{"order_id":"ORD-1003","tenant_id":"tenant-a","status":"pending","category":"audio","quantity":2,"unit_price":790000,"created_at":"2026-11-03T14:20:00Z"}
{"index":{"_id":"4"}}
{"order_id":"ORD-1004","tenant_id":"tenant-b","status":"paid","category":"home","quantity":5,"unit_price":180000,"created_at":"2026-11-04T09:00:00Z"}
{"index":{"_id":"5"}}
{"order_id":"ORD-1005","tenant_id":"tenant-a","status":"paid","category":"audio","quantity":0,"unit_price":500000,"created_at":"2026-11-05T16:45:00Z"}
{"index":{"_id":"6"}}
{"order_id":"ORD-1006","tenant_id":"tenant-a","status":"paid","category":"audio","unit_price":350000,"created_at":"2026-11-06T11:10:00Z"}
~~~

Document ORD-1006 không có quantity. Ví dụ này giúp kiểm tra việc xử lý field thiếu. Document ORD-1005 có quantity bằng 0; giá trị bằng 0 khác với giá trị không tồn tại.

## 5. Viết Painless script và emit giá trị

Runtime field script sử dụng Painless. Trong runtime field context, script cần gọi emit để trả giá trị; return không thay thế emit.

Ví dụ khai báo tổng tiền dòng hàng:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "fields": [
    "line_total"
  ],
  "_source": [
    "order_id",
    "quantity",
    "unit_price"
  ]
}
~~~

Với document có đủ hai field, script nhân quantity với unit_price và emit một số double. Với document thiếu quantity hoặc unit_price, script không gọi emit; không có giá trị runtime được tạo cho document đó.

Response rút gọn có dạng:

~~~json
{
  "hits": {
    "hits": [
      {
        "_id": "1",
        "_source": {
          "order_id": "ORD-1001",
          "quantity": 3,
          "unit_price": 250000
        },
        "fields": {
          "line_total": [750000.0]
        }
      }
    ]
  }
}
~~~

Kết quả runtime nằm trong phần fields. Nó không được ghi ngược vào _source hoặc index.

### 5.1. Type phải khớp với emit

Kiểu type quyết định kiểu giá trị mà emit chấp nhận. Ví dụ:

| Runtime type | Giá trị thường emit |
|---|---|
| keyword | String |
| long | Số nguyên kiểu long |
| double | Số thực |
| boolean | true hoặc false |
| date | Giá trị thời gian theo dạng được runtime field hỗ trợ |
| ip | Địa chỉ IP hợp lệ |
| geo_point | Giá trị điểm địa lý theo định dạng được hỗ trợ |

Nếu script emit sai kiểu, request có thể lỗi ở query phase. Hãy khai báo type theo dữ liệu đầu ra và kiểm tra trên sample document có đủ, thiếu và giá trị biên.

### 5.2. Có thể emit nhiều giá trị

Một runtime field có thể emit nhiều giá trị cho một document. Điều này hữu ích khi tạo các tag hoặc nhóm dẫn xuất:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "order_labels": {
      "type": "keyword",
      "script": {
        "source": "if (doc['status'].size() != 0) { emit(doc['status'].value); } if (doc['category'].size() != 0) { emit(doc['category'].value); }"
      }
    }
  },
  "fields": [
    "order_labels"
  ],
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
~~~

Mỗi lần emit tạo thêm một giá trị trong runtime field. Với field nhiều giá trị, hãy xác định semantics rõ: aggregation đếm document theo term, còn response fields có thể chứa nhiều value.

## 6. Xử lý field thiếu và giá trị không hợp lệ

Lỗi thường gặp nhất trong Painless là đọc .value khi document không có giá trị cho field đó.

### 6.1. Kiểm tra mapping và giá trị của document

Có hai phép kiểm tra khác nhau:

- doc.containsKey('field'): kiểm tra field có trong mapping/doc-value lookup của document context hay không. Hữu ích khi truy vấn alias nhiều index có mapping không đồng nhất.
- doc['field'].size() != 0: kiểm tra document hiện tại có giá trị cho field hay không.

Nếu field không được map ở một index trong alias, truy cập trực tiếp có thể gây lỗi. Nếu field có mapping nhưng document không chứa giá trị, size() trả về 0.

Mẫu an toàn:

~~~painless
if (doc.containsKey('quantity') && doc['quantity'].size() != 0) {
    emit(doc['quantity'].value);
}
~~~

### 6.2. Phân biệt missing, zero và null

Với số lượng:

- Không có field quantity: size() bằng 0.
- quantity = 0: size() lớn hơn 0 và value bằng 0.
- quantity có giá trị dương: size() lớn hơn 0 và value lớn hơn 0.

Không dùng điều kiện value != 0 để thay cho kiểm tra missing nếu số 0 là dữ liệu hợp lệ.

### 6.3. Không emit null

emit không chấp nhận null. Nếu dữ liệu thiếu, hãy bỏ qua emit hoặc áp dụng giá trị mặc định theo nghiệp vụ.

Ví dụ nếu thiếu discount thì coi discount là 0:

~~~painless
if (doc['unit_price'].size() != 0 && doc['quantity'].size() != 0) {
    double discount = 0.0;
    if (doc['discount_rate'].size() != 0) {
        discount = doc['discount_rate'].value;
    }
    double total = doc['unit_price'].value * doc['quantity'].value;
    emit(total * (1.0 - discount));
}
~~~

Chỉ dùng default khi nghiệp vụ định nghĩa rõ. Nếu thiếu discount có nghĩa dữ liệu lỗi hoặc chưa hoàn chỉnh, bỏ qua document hoặc gắn trạng thái kiểm tra thay vì âm thầm coi là 0.

## 7. Truyền tham số bằng params

Không nối giá trị biến vào chuỗi source. Hãy truyền tham số qua params để giữ script source ổn định và giảm số lần biên dịch script khác nhau.

Ví dụ tính giá sau thuế với tax_rate thay đổi theo request:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "gross_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value * params.tax_rate); }",
        "params": {
          "tax_rate": 1.1
        }
      }
    }
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "fields": [
    "gross_total"
  ]
}
~~~

Có thể thay tax_rate thành 1.08 ở request tiếp theo mà không phải tạo source string mới.

### 7.1. Vì sao nên dùng params?

- Giữ source ổn định để tận dụng script compilation cache.
- Tách logic tính toán khỏi dữ liệu đầu vào.
- Giảm rủi ro tạo script source từ input người dùng.
- Giúp review và test công thức dễ hơn.

### 7.2. Không cho client điều khiển script tùy ý

Client chỉ nên gửi tham số nghiệp vụ nằm trong allowlist, ví dụ tax rate hoặc ngưỡng phân loại. Backend kiểm tra miền giá trị trước khi tạo request.

Không nhận trực tiếp Painless source, tên field tùy ý hoặc script body từ người dùng cuối. Nếu cần nhiều công thức, chọn một tập công thức được định nghĩa trong backend.

## 8. Dùng runtime field trong query

Sau khi khai báo runtime_mappings, query DSL có thể tham chiếu field như một field thông thường.

Ví dụ tìm đơn hàng đã thanh toán có tổng tiền từ một triệu trở lên:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "bool": {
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
        },
        {
          "range": {
            "line_total": {
              "gte": 1000000
            }
          }
        }
      ]
    }
  },
  "_source": [
    "order_id",
    "quantity",
    "unit_price"
  ],
  "fields": [
    "line_total"
  ]
}
~~~

Các filter tenant và status sử dụng field được index để thu hẹp tập document trước. Range trên line_total cần đánh giá runtime script trên những document liên quan.

### 8.1. Kết hợp query field đã index với runtime field

Nên ưu tiên điều kiện có thể dùng inverted index/doc values để giảm tập document trước khi tính field runtime.

Ví dụ:

1. Lọc tenant_id bằng term.
2. Lọc status bằng term.
3. Lọc created_at bằng range.
4. Dùng runtime field để áp dụng điều kiện tính toán.

Thứ tự trong bool.filter không phải lời hứa rằng Elasticsearch thực thi đúng thứ tự viết. Ý chính là thiết kế query có các điều kiện indexed/selective để engine có thể giảm candidate trước khi phải đánh giá script.

### 8.2. Runtime field không phải script query

Script query trả kết quả boolean trực tiếp từ script. Runtime field tạo một field có type và emit giá trị; sau đó các query như range, term, exists có thể tham chiếu field đó.

Runtime field thường dễ tái sử dụng trong cùng request cho query, sort, aggregation và fields. Tuy nhiên, nó vẫn có chi phí tính toán tại query time.

## 9. Dùng runtime field trong aggregation

Một điểm mạnh của runtime field là có thể dùng trong aggregation mà không cần index lại dữ liệu.

Ví dụ thống kê tổng tiền và nhóm đơn hàng theo ngày trong tuần:

~~~http
GET /orders-runtime-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    },
    "created_day": {
      "type": "keyword",
      "script": {
        "source": "if (doc['created_at'].size() != 0) { emit(doc['created_at'].value.dayOfWeekEnum.toString()); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "total_stats": {
      "stats": {
        "field": "line_total"
      }
    },
    "orders_by_day": {
      "terms": {
        "field": "created_day",
        "size": 7
      }
    }
  }
}
~~~

created_day dùng giá trị ngày trong tuần từ date doc value. line_total tính tổng dòng hàng. Cả hai chỉ được tính trong request này.

### 9.1. Aggregation có thể khiến script chạy trên nhiều document

Khi aggregation cần giá trị runtime của toàn bộ tập document phù hợp, script có thể được đánh giá trên rất nhiều document. Một request có size: 0 vẫn có thể tốn tài nguyên nếu aggregation chạy trên tập lớn.

Giới hạn dữ liệu đầu vào bằng filter được index, giới hạn bucket và đo latency với cardinality thực tế.

### 9.2. Metric và bucket aggregation

Runtime field số có thể dùng trong avg, sum, stats, min/max và các aggregation phù hợp. Runtime field keyword có thể dùng trong terms hoặc composite aggregation nếu loại field và aggregation hỗ trợ.

Đừng giả định runtime field tự động có cùng hiệu năng hoặc mọi khả năng như indexed field. Kiểm tra mapping, query type và chi phí trên version Elasticsearch đang triển khai.

## 10. Dùng runtime field để sort và trả về fields

### 10.1. Sort theo giá trị tính toán

Ví dụ sắp xếp đơn hàng theo tổng tiền:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "sort": [
    {
      "line_total": {
        "order": "desc",
        "missing": "_last"
      }
    }
  ],
  "fields": [
    "line_total"
  ]
}
~~~

Sort trên runtime field cần tính giá trị cho các document tham gia sắp xếp. Với tập kết quả lớn, đây có thể là phần chi phí đáng kể.

### 10.2. Trả runtime value qua fields

Runtime field không được thêm vào _source. Muốn đọc giá trị, yêu cầu trong fields:

~~~json
{
  "fields": [
    "line_total",
    "created_day"
  ]
}
~~~

Trong mỗi hit, phần fields thường trả giá trị dưới dạng mảng, kể cả field chỉ có một giá trị:

~~~json
{
  "fields": {
    "line_total": [
      750000.0
    ],
    "created_day": [
      "SUNDAY"
    ]
  }
}
~~~

Nếu chỉ muốn trả giá trị runtime cho top hits, dùng fields và source filtering để giới hạn payload. Đừng mong tìm thấy line_total trong _source vì runtime field không sửa document gốc.

## 11. Đọc dữ liệu từ doc values và _source

Painless runtime field script có thể truy cập dữ liệu qua doc và _source. Chọn nguồn đọc phù hợp.

### 11.1. Ưu tiên doc values khi có thể

doc values là cấu trúc cột được lưu phục vụ truy vấn và aggregation. Truy cập qua doc thường phù hợp cho keyword, số, ngày và các field có doc values.

Ví dụ:

~~~painless
if (doc['unit_price'].size() != 0) {
    emit(doc['unit_price'].value);
}
~~~

Field text thường không có doc values mặc định. Nếu cần đọc token/giá trị chính xác để tính toán, hãy dùng multi-field keyword phù hợp như title.keyword hoặc cân nhắc _source khi thực sự cần nội dung gốc.

Không bật fielddata trên text chỉ để tránh thiết kế field phù hợp; fielddata có thể tiêu tốn heap đáng kể.

### 11.2. Đọc _source khi cần cấu trúc gốc

Ví dụ document có customer object:

~~~json
{
  "customer": {
    "first_name": "An",
    "last_name": "Nguyen"
  }
}
~~~

Runtime field tạo full_name:

~~~http
GET /customers/_search
{
  "runtime_mappings": {
    "full_name": {
      "type": "keyword",
      "script": {
        "source": "def customer = params['_source']['customer']; if (customer != null && customer['first_name'] != null && customer['last_name'] != null) { emit(customer['first_name'] + ' ' + customer['last_name']); }"
      }
    }
  },
  "fields": [
    "full_name"
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Đọc _source linh hoạt nhưng thường tốn chi phí hơn doc values vì phải truy cập và giải cấu trúc source. Với aggregation trên nhiều document, hãy đo cẩn thận.

### 11.3. Field lồng nhau và mảng object

Nếu _source chứa object hoặc array, script phải kiểm tra null và kiểu cấu trúc trước khi truy cập. Không giả định mọi document đều có cùng shape.

Khi dữ liệu lồng nhau có semantics nested, cần phân biệt root document với nested document và context của aggregation/query. Runtime script không tự thay đổi quan hệ nested trong mapping.

## 12. Nhiều index và mapping không đồng nhất

Một alias hoặc data stream có thể trỏ tới nhiều index được tạo ở những thời điểm khác nhau. Một số index có field quantity, index khác chưa có.

Dùng doc.containsKey để kiểm tra field có được map trước khi truy cập:

~~~painless
if (doc.containsKey('quantity') && doc['quantity'].size() != 0) {
    emit(doc['quantity'].value);
}
~~~

Tuy nhiên, containsKey không giải quyết mọi khác biệt schema. Nếu cùng tên field có type khác nhau giữa các index, script có thể vẫn gặp lỗi hoặc nhận semantics không tương thích. Hãy chuẩn hóa mapping bằng index template hoặc xử lý từng index phù hợp.

### 12.1. Runtime field có thể che field mapped

Search request có thể định nghĩa runtime field cùng tên với mapped field và runtime definition được ưu tiên trong request đó. Điều này giúp chuyển đổi cách diễn giải tạm thời, ví dụ đọc một giá trị cũ và tạo type mới.

Dùng tính năng này thận trọng. Một query dùng cùng tên field có thể cho kết quả khác query khác nếu chỉ một request khai báo runtime_mappings.

### 12.2. Kiểm tra field capabilities

Trước khi chạy query trên alias nhiều index, kiểm tra mapping và field capabilities để biết type và doc values của field. Nếu schema khác nhau, xử lý rõ thay vì dựa vào giả định rằng mọi index đều giống nhau.

## 13. Request-level runtime_mappings và các cách tiếp cận khác

| Cách tiếp cận | Phạm vi | Có thể query/filter | Có thể sort/aggregate | Có cần reindex |
|---|---|---:|---:|---:|
| Request runtime_mappings | Một search request | Có | Có | Không |
| Mapping-level runtime field | Index mapping | Có | Có | Không chỉ để thêm runtime definition |
| script_fields | Giá trị trả về của hits | Không dùng như field query thông thường | Không dùng như field aggregation thông thường | Không |
| Script query | Điều kiện boolean của query | Có | Không tạo field tái sử dụng | Không |
| Indexed field | Giá trị được index sẵn | Có | Có | Thường cần ingest/reindex để backfill |

### 13.1. Khi dùng request-level runtime_mappings

Dùng khi:

- Muốn thử một phép tính trong một báo cáo.
- Một endpoint cần trường dẫn xuất riêng.
- Đang khám phá dữ liệu hoặc sửa cách diễn giải tạm thời.
- Chưa muốn thay đổi mapping dùng chung.
- Cần kiểm tra tác động trước khi materialize field.

### 13.2. Khi dùng mapping-level runtime field

Dùng khi nhiều request cần cùng một định nghĩa runtime field và muốn quản lý nó như một phần của schema index. Định nghĩa nằm trong mappings.runtime và có thể được dùng bởi nhiều search request.

Mapping-level runtime field vẫn được tính lúc query time; việc đưa định nghĩa vào mapping không biến nó thành indexed field.

### 13.3. Khi dùng script_fields

script_fields phù hợp khi chỉ cần trả một giá trị tính toán cho các hit đã chọn. Nó không cung cấp cùng khả năng dùng field trong query, sort và aggregation như runtime field.

Nếu cần lọc theo giá trị tính toán hoặc group theo giá trị đó, runtime field thường phù hợp hơn.

### 13.4. Khi materialize field

Nếu trường dẫn xuất được dùng thường xuyên để lọc, sắp xếp hoặc tổng hợp trên lượng document lớn, hãy cân nhắc:

- Tính trong ứng dụng trước khi index.
- Dùng ingest pipeline.
- Tạo field indexed và doc values.
- Backfill dữ liệu cũ bằng reindex/update-by-query khi phù hợp.

Chi phí ingest và storage tăng lên, nhưng query không cần tính lại công thức trên từng document.

## 14. Hiệu năng và giới hạn vận hành

### 14.1. Chi phí phụ thuộc số document cần tính

Runtime script không chạy một lần cho toàn request rồi tái sử dụng như một giá trị đã index. Khi query, sort hoặc aggregation cần field runtime trên nhiều document, script có thể được thực thi nhiều lần.

Tác động phụ thuộc:

- Số document đi vào query phase.
- Số document cần sort hoặc aggregate.
- Độ phức tạp script.
- Nguồn dữ liệu đọc qua doc values hay _source.
- Số runtime field trong request.
- Số shard và mức độ phân tán của request.

### 14.2. Lọc bằng indexed field trước

Giữ các filter chọn lọc như tenant_id, status, timestamp và category dưới dạng indexed fields. Chỉ dùng runtime field cho phép tính không thể biểu diễn trực tiếp bằng field có sẵn.

Ví dụ lọc tenant và khoảng thời gian trước khi tính line_total. Không dùng runtime script thay cho mọi điều kiện cơ bản nếu đã có field index phù hợp.

### 14.3. Script compilation cache

Elasticsearch biên dịch Painless script và có cache cho các script phù hợp. Nếu source thay đổi liên tục do nhúng giá trị vào chuỗi, số biến thể script tăng và có thể làm tăng compilation overhead.

Giữ script source ổn định, truyền biến qua params và theo dõi script compilation/cache metrics.

### 14.4. Expensive queries

Runtime fields không có index riêng để tìm kiếm trực tiếp như indexed fields. Elasticsearch xem query trên runtime fields là thao tác tốn kém. Nếu cluster đặt search.allow_expensive_queries=false, truy vấn runtime field có thể bị từ chối.

Hãy xác minh cấu hình cluster và kiểm thử request trong môi trường tương ứng. Không bật expensive queries trên production chỉ để làm một query runtime chạy được mà chưa đánh giá tải và quyền sử dụng.

### 14.5. Đặt giới hạn request

- Giới hạn thời gian và khoảng dữ liệu mà endpoint cho phép.
- Giới hạn size, số bucket và mức concurrency.
- Không cho client gửi script source tùy ý.
- Dùng timeout và cancellation ở tầng ứng dụng.
- Theo dõi P50/P95/P99, CPU, heap, search thread pool, timeout và shard failure.
- Benchmark trên snapshot và workload gần production.

## 15. Kiểm tra và debug Painless script

### 15.1. Kiểm tra từng bước

Khi runtime field lỗi:

1. Xác nhận index có đúng field nguồn.
2. Kiểm tra mapping và type của field nguồn.
3. Dùng size() để kiểm tra giá trị có mặt.
4. Đảm bảo emit đúng type.
5. Kiểm tra script source và params.
6. Thử trên một tập document nhỏ.
7. Sau đó mới thêm query, sort hoặc aggregation phức tạp.

### 15.2. Lỗi return thay cho emit

Runtime field context yêu cầu emit để phát giá trị. Đoạn sau không đúng:

~~~painless
return doc['quantity'].value * doc['unit_price'].value;
~~~

Sửa thành:

~~~painless
if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) {
    emit(doc['quantity'].value * doc['unit_price'].value);
}
~~~

return có thể xuất hiện trong các Painless context khác, nhưng không dùng nó để trả giá trị runtime field.

### 15.3. Lỗi do thiếu field hoặc type mismatch

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| all shards failed | Script lỗi trên document hoặc type mismatch | Xem root_cause và thử từng script đơn giản |
| No field found for [x] | Field không tồn tại trong mapping của index/shard | Kiểm tra mapping, dùng containsKey khi cần |
| A document doesn't have a value | Document thiếu giá trị | Kiểm tra size trước khi đọc value |
| Cannot cast ... to void | Script dùng return thay vì emit | Gọi emit với giá trị đúng type |
| Field runtime không xuất hiện trong _source | Runtime field không được ghi vào source | Lấy qua fields |
| Query bị từ chối là expensive | search.allow_expensive_queries=false | Đánh giá indexed field hoặc chính sách cluster |
| Kết quả khác dự kiến | Runtime field che mapped field cùng tên hoặc default sai | Đổi tên field và kiểm tra logic |

### 15.4. Xem lỗi chi tiết

Không chỉ đọc thông báo "all shards failed". Kiểm tra error.root_cause, phase và reason để phân biệt compile error, runtime exception, mapping conflict và expensive query rejection.

Tài liệu Elastic có hướng dẫn debug runtime field exception và ví dụ lỗi return/emit ở phần tham khảo cuối bài.

## 16. Tích hợp Java và Spring Boot

### 16.1. Xây request body bằng Map và Jackson

Ví dụ Java 17 dùng HttpClient và Jackson. Cách này giữ JSON DSL rõ ràng và tránh nối chuỗi thủ công:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public class RuntimeOrderSearchClient {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String elasticsearchUrl;
    private final String apiKey;

    public RuntimeOrderSearchClient(
            ObjectMapper objectMapper,
            String elasticsearchUrl,
            String apiKey
    ) {
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        this.objectMapper = objectMapper;
        this.elasticsearchUrl = elasticsearchUrl;
        this.apiKey = apiKey;
    }

    public String findLargePaidOrders(
            String tenantId,
            double minimumTotal
    ) throws Exception {
        Map<String, Object> lineTotal = Map.of(
            "type", "double",
            "script", Map.of(
                "source",
                "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
            )
        );

        Map<String, Object> body = Map.of(
            "size", 20,
            "runtime_mappings", Map.of(
                "line_total", lineTotal
            ),
            "query", Map.of(
                "bool", Map.of(
                    "filter", java.util.List.of(
                        Map.of("term", Map.of("tenant_id", tenantId)),
                        Map.of("term", Map.of("status", "paid")),
                        Map.of("range", Map.of(
                            "line_total",
                            Map.of("gte", minimumTotal)
                        ))
                    )
                )
            ),
            "sort", java.util.List.of(
                Map.of("line_total", Map.of("order", "desc"))
            ),
            "fields", java.util.List.of("line_total"),
            "_source", java.util.List.of(
                "order_id",
                "quantity",
                "unit_price",
                "status"
            )
        );

        String json = objectMapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                elasticsearchUrl + "/orders-runtime-lab/_search"
            ))
            .timeout(Duration.ofSeconds(3))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Runtime search failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Trong Spring Boot, đăng ký HttpClient và client Elasticsearch dưới dạng bean dùng chung thay vì tạo kết nối mới cho từng request. Đưa URL và credential vào cấu hình an toàn/secret manager; không hard-code API key trong source.

### 16.2. Dùng Elasticsearch Java API Client

Elasticsearch Java API Client cung cấp kiểu dữ liệu cho search request và runtime mappings. Tên builder và cách biểu diễn RuntimeField có thể khác giữa các phiên bản client. Khi dùng typed client:

1. Kiểm tra version của elasticsearch-java trong dependency tree.
2. Dùng SearchRequest.Builder/runtimeMappings theo API của đúng version.
3. Đảm bảo script.source và params được serialize đúng JSON.
4. Kiểm tra response.fields để đọc runtime values.
5. Không giả định runtime field có trong hit.source.

Nếu DSL thay đổi thường xuyên, có thể serialize một request body bằng Jackson và gửi qua transport đã cấu hình của ứng dụng. Tránh tạo một HTTP client mới cho mỗi lần gõ hoặc mỗi request.

### 16.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp ElasticsearchOperations và NativeQuery để làm việc với Query DSL. Với runtime_mappings cấp request, hãy xác minh builder API của phiên bản Spring Data đang dùng có hỗ trợ đầy đủ runtime fields và params. Nếu không, gửi raw search request bằng Java API Client/REST client đã cấu hình rồi map response về DTO.

Không đặt script logic rải rác trong nhiều repository method. Tách:
- Bộ tạo runtime field definition.
- Bộ tạo query filter đã được authorization.
- Client thực thi search.
- Mapper đọc fields và aggregation response.
- Metrics/logging không chứa dữ liệu nhạy cảm.

### 16.4. Đọc runtime value từ response

Runtime values được trả dưới fields. Ví dụ parse bằng Jackson:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode hits = root.path("hits").path("hits");

for (JsonNode hit : hits) {
    String orderId = hit.path("_source")
        .path("order_id")
        .asText();

    JsonNode totals = hit.path("fields").path("line_total");
    if (!totals.isMissingNode() && !totals.isEmpty()) {
        double lineTotal = totals.get(0).asDouble();
        // Map orderId và lineTotal vào DTO.
    }
}
~~~

Kiểm tra field có tồn tại và có phần tử trước khi gọi get(0). Document thiếu field nguồn có thể không có runtime value.

## 17. Bảo mật và độ tin cậy

Painless chạy trong sandbox của Elasticsearch, nhưng điều đó không có nghĩa mọi script đầu vào đều an toàn hoặc rẻ.

- Chỉ backend định nghĩa script source đã được review.
- Client chỉ truyền params nằm trong allowlist.
- Không cho phép client chọn tên field tùy ý nếu field có thể vượt phạm vi nghiệp vụ.
- Áp dụng tenant authorization trong query bằng security context đã xác thực.
- Không để runtime field ghi đè field mapped có ý nghĩa bảo mật.
- Không đưa secret, token hoặc dữ liệu cá nhân vào script params nếu không cần.
- Giới hạn query range, size, aggregation buckets và concurrency.
- Xử lý timeout, shard failures và script exceptions như lỗi request; không biến lỗi thành kết quả rỗng mà không quan sát.
- Ghi log script ID/version và loại request; tránh ghi raw dữ liệu nhạy cảm.

Runtime field không thay thế document-level security hoặc authorization. Một script có thể tạo giá trị dẫn xuất từ dữ liệu document mà người dùng không được phép xem; query phải giới hạn tập document ngay từ đầu.

## 18. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Khai báo runtime_mappings sai cấp | Search request không hợp lệ | Đặt ở top-level cùng query/aggs |
| Quên type | Không xác định kiểu giá trị đầu ra | Khai báo type rõ ràng |
| Dùng return thay emit | Script compile/runtime error | Dùng emit(value) |
| Đọc .value khi field thiếu | Document làm request lỗi | Kiểm tra containsKey và size |
| Coi zero là missing | Bỏ mất giá trị hợp lệ | Phân biệt size() và value |
| Emit null | Runtime field exception | Bỏ qua emit hoặc dùng default theo nghiệp vụ |
| Emit sai type | Lỗi chuyển kiểu | Đồng bộ type với giá trị script |
| Dùng text field qua doc values | Không có doc values hoặc cần fielddata | Dùng keyword multi-field hoặc _source có kiểm soát |
| Nối params vào source | Nhiều script source và tăng compilation | Dùng script.params |
| Dùng runtime field cho mọi filter | Query chậm trên tập lớn | Ưu tiên indexed fields để lọc |
| Nghĩ runtime field nằm trong _source | Ứng dụng không đọc được giá trị | Yêu cầu fields |
| Dùng script_fields cho aggregation | Không thể group/filter như runtime field | Chuyển sang runtime_mappings |
| Không để ý field trùng tên | Runtime value che mapped value | Đặt tên riêng hoặc kiểm tra override có chủ đích |
| Aggregation trên tập quá rộng | CPU/latency tăng | Filter indexed fields và giới hạn bucket |
| Runtime query bị chặn | Request rejected khi expensive queries tắt | Dùng indexed field hoặc điều chỉnh thiết kế theo policy |
| Client gửi script tùy ý | Rủi ro bảo mật và tài nguyên | Backend quản lý script, client chỉ gửi params |

## 19. Quy trình thiết kế và quyết định materialize

Khi cần một field tính toán mới, đi theo quy trình:

1. **Mô tả nghiệp vụ:** xác định công thức, đơn vị, null/missing và giá trị biên.
2. **Kiểm tra mapping:** xác nhận type, doc values và sự khác nhau giữa các index.
3. **Tạo runtime_mappings:** dùng tên field riêng, type rõ và script source ổn định.
4. **Kiểm thử script:** có document đủ field, thiếu field, zero, null và giá trị cực trị.
5. **Kiểm tra query usage:** thử fields, query, sort và aggregation theo đúng use case.
6. **Đo hiệu năng:** dùng cùng data snapshot, filter, concurrency và workload.
7. **Đánh giá tần suất:** xác định field có được dùng ở nhiều endpoint hay không.
8. **Quyết định:** giữ request-level, chuyển thành mapping-level runtime hoặc materialize thành indexed field.
9. **Theo dõi:** ghi latency, error, timeout, script compilation và thay đổi dữ liệu.

### 19.1. Khi nào nên materialize?

Cân nhắc indexed field nếu:
- Runtime field được dùng trong hầu hết request.
- Query cần lọc/selectivity cao trên giá trị dẫn xuất.
- Aggregation phải quét hàng triệu document thường xuyên.
- SLO latency nghiêm ngặt.
- Công thức ổn định và có thể tính ở ingest.
- Có thể chấp nhận storage/indexing cost và quy trình backfill.

Giữ runtime field nếu:
- Chỉ dùng trong báo cáo ít thường xuyên.
- Đang khám phá hoặc thử nghiệm schema.
- Công thức thay đổi theo request.
- Tập document nhỏ hoặc đã được lọc mạnh.
- Cần tránh reindex trong giai đoạn xác minh.

### 19.2. Chuyển từ runtime sang indexed field

Khi công thức được chốt:
1. Bổ sung field vào mapping/index template.
2. Tính field trong ứng dụng hoặc ingest pipeline.
3. Backfill document cũ bằng reindex hoặc update-by-query theo kế hoạch.
4. So sánh giá trị indexed với runtime field trên sample.
5. Chuyển query sang indexed field.
6. Theo dõi latency và tính nhất quán sau rollout.

Giữ công thức runtime làm oracle đối chiếu trong giai đoạn migration nếu cần, rồi loại bỏ khi dữ liệu đã được xác minh.

## 20. Bài tập thực hành

### Bài 1 — Tính line_total

Trên index orders-runtime-lab, khai báo line_total = quantity × unit_price. Trả line_total bằng fields và kiểm tra document thiếu quantity.

### Bài 2 — Phân biệt missing và zero

Tạo thêm document có quantity bằng 0, document không có quantity và document có quantity dương. Viết script chỉ emit khi đủ field, sau đó ghi lại kết quả của từng trường hợp.

### Bài 3 — Truyền params

Tạo runtime field gross_total với tax_rate nhận từ params. Chạy hai request với tax_rate khác nhau và giữ nguyên script source.

### Bài 4 — Query theo runtime field

Dùng range query để lọc line_total từ một triệu trở lên. Kết hợp tenant_id, status và created_at là indexed filters.

### Bài 5 — Aggregation theo runtime field

Tính stats trên line_total và terms aggregation trên một runtime keyword field. Đo latency khi số document tăng từ 1.000 lên 100.000.

### Bài 6 — Sort theo runtime field

Sắp xếp đơn hàng giảm dần theo line_total. So sánh latency với một field total_amount đã được index sẵn.

### Bài 7 — doc values và _source

Tạo một runtime keyword field từ title.keyword, sau đó tạo một runtime field khác đọc từ _source. So sánh độ phức tạp script và latency.

### Bài 8 — Multi-index mapping

Tạo hai index có schema khác nhau: một index có quantity, index còn lại thiếu field. Dùng alias và doc.containsKey để tránh lỗi khi query.

### Bài 9 — Quyết định materialize

Đo cùng một workload với runtime line_total và indexed total_amount. So sánh indexing cost, index size, CPU, P95/P99 và độ phức tạp vận hành. Viết quyết định giữ runtime hay materialize cùng lý do.

## 21. Kiến thức cần ghi nhớ

- runtime_mappings khai báo runtime field trong đúng một search request; định nghĩa không được lưu vào mapping index.
- Field definition dùng type và script; Painless runtime field phải dùng emit để phát giá trị.
- Runtime field có thể dùng trong query, sort, aggregation và fields response.
- Runtime value không xuất hiện trong _source; hãy lấy qua fields.
- doc.containsKey kiểm tra field có trong mapping context; size() kiểm tra document hiện tại có giá trị.
- Không emit null; type phải khớp giá trị emit.
- Dùng params thay vì nối giá trị vào script source để giữ script ổn định và giảm compilation overhead.
- Ưu tiên doc values; đọc _source khi thật sự cần cấu trúc gốc và đã đo chi phí.
- Request runtime field có thể che mapped field cùng tên trong request đó.
- Runtime fields tiết kiệm index storage và tránh reindex nhưng tăng chi phí query time.
- Filter bằng indexed fields trước; tránh script runtime trên tập document rộng khi có thể thu hẹp candidate.
- Script_fields chỉ trả giá trị cho hits; runtime field có thể tham gia query/sort/aggregation.
- Nếu runtime field được dùng thường xuyên và cần latency thấp, cân nhắc tính ở ingest/index time.
- Bảo vệ script source, params, tenant filter và dữ liệu nhạy cảm ở backend.

runtime_mappings giúp bổ sung một lớp tính toán linh hoạt ngay trong Search API. Hãy dùng nó để thử nghiệm và giải quyết nhu cầu có phạm vi rõ ràng, sau đó đo hiệu năng và chuyển sang indexed field khi công thức trở thành một phần thường xuyên của workload.

## 22. Tài liệu tham khảo

- [Define runtime fields in a search request](https://www.elastic.co/docs/manage-data/data-store/mapping/define-runtime-fields-in-search-request)
- [Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields)
- [Map a runtime field](https://www.elastic.co/docs/manage-data/data-store/mapping/map-runtime-field)
- [Use Painless scripts in runtime fields](https://www.elastic.co/docs/reference/scripting-languages/painless/use-painless-scripts-in-runtime-fields)
- [Painless runtime fields context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-runtime-fields-context)
- [Debug runtime field exceptions](https://www.elastic.co/docs/explore-analyze/scripting/painless-runtime-field-exceptions)
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
