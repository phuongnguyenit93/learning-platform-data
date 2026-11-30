# Runtime field và khác biệt với trường được lập chỉ mục trong Elasticsearch

Một hệ thống bán hàng lưu revenue và cost cho mỗi đơn hàng. Báo cáo cần tìm đơn có lợi nhuận trên 100.000 đồng, sắp xếp theo lợi nhuận và tính lợi nhuận trung bình theo danh mục. Ta có thể tính profit = revenue - cost trong ứng dụng trước khi index, hoặc khai báo một **runtime field** để Elasticsearch tính giá trị khi truy vấn.

Runtime field giúp bổ sung một field dẫn xuất mà không phải reindex toàn bộ dữ liệu. Nó có thể tham gia query, sort và aggregation giống field thông thường. Đổi lại, giá trị được tính lúc chạy truy vấn nên có thể tốn CPU và latency hơn field đã được lập chỉ mục.

Bài học thuộc chương **Script và trường tính toán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào bản chất runtime field, cách định nghĩa bằng Painless, khả năng sử dụng trong Search API và cách lựa chọn giữa tính toán lúc query với lưu sẵn giá trị lúc ingest.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích runtime field và cách nó tạo giá trị khi truy vấn.
2. Phân biệt runtime field với field được lập chỉ mục.
3. Phân biệt runtime field trong mapping và runtime_mappings của một request.
4. Viết Painless script sử dụng doc, params và emit.
5. Xử lý field thiếu, giá trị null và field nhiều giá trị.
6. Dùng runtime field trong query, sort, aggregation và response fields.
7. Phân biệt runtime field với script_fields.
8. Đánh giá chi phí CPU, latency và ảnh hưởng đến truy vấn.
9. Biết khi nào nên materialize giá trị ở ingest time.
10. Tích hợp runtime field vào Java API Client hoặc Spring Data Elasticsearch.

## 2. Field được lập chỉ mục hoạt động thế nào?

Khi một document được index, Elasticsearch phân tích và lưu các giá trị theo mapping. Tùy kiểu field, dữ liệu có thể được đưa vào inverted index, doc values hoặc các cấu trúc dữ liệu phù hợp khác.

Ví dụ:

```http
PUT /sales_indexed_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "revenue": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "profit": {
        "type": "double"
      }
    }
  }
}
```

Ứng dụng tính profit trước khi gửi document:

```json
{
  "order_id": "o-100",
  "category": "headphones",
  "revenue": 500000,
  "cost": 320000,
  "profit": 180000
}
```

profit đã có giá trị tại thời điểm index. Elasticsearch có thể sử dụng cấu trúc index/doc values tương ứng với mapping để lọc, sắp xếp và tổng hợp giá trị này mà không phải tính lại phép trừ cho từng request.

Ưu điểm:

- Query và aggregation thường hiệu quả hơn cho field có index phù hợp.
- Giá trị đã được tính một lần khi ingest.
- Dễ tái sử dụng trong nhiều truy vấn và dashboard.

Chi phí:

- Ứng dụng hoặc ingest pipeline phải tính đúng giá trị.
- Nếu công thức thay đổi, document cũ có thể cần update/reindex để tính lại.
- Tốn dung lượng lưu trữ cho field dẫn xuất.

## 3. Runtime field là gì?

Runtime field là field có giá trị được tính khi Elasticsearch cần sử dụng nó trong quá trình xử lý request. Thay vì lưu sẵn giá trị dẫn xuất trong document, ta khai báo kiểu dữ liệu và Painless script tạo giá trị thông qua emit(...).

Ví dụ, runtime field profit:

```json
"profit": {
  "type": "double",
  "script": {
    "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) { emit(doc['revenue'].value - doc['cost'].value); }"
  }
}
```

Script đọc revenue và cost, tính hiệu rồi phát ra một giá trị double. Nếu một trong hai field không có giá trị, script không gọi emit, do đó document không có giá trị runtime profit.

Đặc điểm:

- Không cần lưu giá trị runtime vào _source.
- Không cần reindex document chỉ để thêm field tính toán.
- Có thể dùng field trong query, sort, aggregation và lấy giá trị trả về.
- Giá trị được tính khi cần, nên chi phí phụ thuộc số document và số lần field được sử dụng.
- Runtime field không có inverted index riêng như field đã được lập chỉ mục.

Runtime field phù hợp với logic tính toán linh hoạt, field dẫn xuất ít được dùng hoặc các trường hợp cần thử nghiệm công thức trước khi quyết định materialize.

## 4. Runtime field và indexed field khác nhau thế nào?

| Tiêu chí | Indexed field | Runtime field |
|---|---|---|
| Thời điểm tạo giá trị | Thường ở ingest/index time | Khi query cần dùng |
| Lưu giá trị dẫn xuất trong document | Có thể lưu | Không lưu giá trị runtime vào _source |
| Inverted index/doc values | Có theo mapping và cấu hình field | Không xây inverted index riêng cho giá trị runtime |
| Query/filter | Tận dụng cấu trúc index phù hợp | Có thể cần tính script trên tập document được xét |
| Aggregation | Thường hiệu quả hơn với field đã index | Có thể tốn CPU khi phải tính nhiều giá trị |
| Sort | Dùng cấu trúc field đã index/doc values | Phải tính giá trị khi cần sort |
| Thay đổi công thức | Có thể cần cập nhật/reindex dữ liệu | Có thể sửa script trong mapping hoặc request |
| Dung lượng | Tốn thêm dung lượng cho giá trị lưu sẵn | Không lưu riêng giá trị runtime |
| Độ linh hoạt | Thấp hơn khi dữ liệu đã index | Cao, có thể khai báo theo request |

Điểm quan trọng: runtime field vẫn có thể được dùng như field trong Query DSL, nhưng khả năng sử dụng không có nghĩa hiệu năng tương đương indexed field.

### 4.1. Runtime field không phải field được index trễ

Runtime field không tạo inverted index cho giá trị tính toán. Khi query dùng field này, Elasticsearch phải chạy script để tạo giá trị trong lúc thực thi. Vì vậy một range query trên runtime field có thể tốn kém hơn range query trên numeric field đã được index.

### 4.2. Indexed field không phải lúc nào cũng nhanh tuyệt đối

Hiệu năng còn phụ thuộc mapping, doc values, cardinality, số document, shard, cache và dạng query. Tuy nhiên, nếu một metric được dùng liên tục trong filter/sort/aggregation trên tập dữ liệu lớn, lưu sẵn giá trị thường là lựa chọn dễ tối ưu hơn.

## 5. Hai cách khai báo runtime field

Elasticsearch hỗ trợ khai báo runtime field ở hai phạm vi chính.

### 5.1. Runtime field trong mapping

Runtime field được khai báo trong phần runtime của mapping:

```http
PUT /sales_runtime_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "revenue": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "quantity": {
        "type": "integer"
      },
      "order_date": {
        "type": "date"
      }
    },
    "runtime": {
      "profit": {
        "type": "double",
        "script": {
          "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) { emit(doc['revenue'].value - doc['cost'].value); }"
        }
      }
    }
  }
}
```

Runtime field profit có hiệu lực trong mapping của index. Các request trên index có thể sử dụng nó mà không phải gửi lại script.

### 5.2. Runtime field trong một Search request

Nếu chỉ muốn thử công thức hoặc chỉ cần field cho một request, dùng runtime_mappings:

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin_percent": {
      "type": "double",
      "script": {
        "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0 && doc['revenue'].value != 0) { emit(100.0 * (doc['revenue'].value - doc['cost'].value) / doc['revenue'].value); }"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin_percent"
      }
    }
  }
}
```

runtime_mappings tạo field trong phạm vi request. Mapping của index không bị thay đổi và request tiếp theo phải khai báo lại nếu muốn dùng field này.

### 5.3. Nên chọn phạm vi nào?

| Trường hợp | Cách khai báo |
|---|---|
| Field dẫn xuất được nhiều ứng dụng/query dùng chung | Runtime field trong mapping |
| Thử nghiệm công thức hoặc báo cáo chỉ dùng một lần | runtime_mappings |
| Một nhóm request trong ứng dụng dùng công thức riêng | runtime_mappings |
| Logic ổn định và dùng thường xuyên | Cân nhắc indexed field hoặc runtime field trong mapping tùy tải |

Không cần cập nhật mapping chỉ để thử một phép tính ngắn hạn. Ngược lại, không nên lặp lại cùng một script ở hàng chục request nếu field đó là một phần ổn định của mô hình dữ liệu.

## 6. Painless trong runtime field

Runtime field sử dụng Painless script. Script thường đọc field từ doc, tính toán rồi gọi emit để phát ra giá trị.

### 6.1. doc và doc values

doc['field'] truy cập giá trị field qua doc values khi field hỗ trợ doc values. Numeric và keyword field thường có doc values mặc định; text field thông thường không có doc values.

Ví dụ:

```painless
if (doc['revenue'].size() != 0) {
    emit(doc['revenue'].value);
}
```

- doc['revenue'].size() kiểm tra field có giá trị hay không.
- doc['revenue'].value đọc một giá trị.
- emit(...) phát giá trị theo kiểu runtime field đã khai báo.

### 6.2. Kiểm tra field thiếu

Không đọc .value trước khi kiểm tra field có giá trị. Với document thiếu field, .size() bằng 0.

```painless
if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) {
    emit(doc['revenue'].value - doc['cost'].value);
}
```

Nếu script không gọi emit, runtime field không có giá trị cho document đó. Hành vi này khác với phát ra số 0: missing và zero là hai trạng thái khác nhau.

### 6.3. Dùng params

Không nên nối giá trị đầu vào trực tiếp vào script source. Truyền giá trị thay đổi qua params giúp script ổn định hơn và hỗ trợ tận dụng script compilation cache.

Ví dụ runtime field có ngưỡng:

```http
GET /sales_runtime_demo/_search
{
  "runtime_mappings": {
    "profit_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0 || doc['cost'].size() == 0) return; double profit = doc['revenue'].value - doc['cost'].value; if (profit >= params.minimum_profit) { emit('high'); } else { emit('standard'); }",
        "params": {
          "minimum_profit": 100000
        }
      }
    }
  },
  "size": 0,
  "aggs": {
    "by_profit_band": {
      "terms": {
        "field": "profit_band"
      }
    }
  }
}
```

Tham số minimum_profit có thể thay đổi mà không phải sinh một script source mới cho mỗi ngưỡng. Kiểm tra cú pháp Painless trên phiên bản cluster đang chạy nếu script được mở rộng thêm logic.

### 6.4. emit một hoặc nhiều giá trị

Runtime field có thể phát ra nhiều giá trị cho một document nếu kiểu field và semantics cho phép. Ví dụ một document có thể tạo nhiều keyword tag dẫn xuất.

```painless
if (doc['category'].size() != 0) {
    emit(doc['category'].value);
}
if (doc['brand'].size() != 0) {
    emit(doc['brand'].value);
}
```

Với field nhiều giá trị, hãy xác định rõ có muốn emit từng giá trị hay chỉ một giá trị đại diện. Đừng mặc định .value có nghĩa là toàn bộ danh sách.

## 7. Xây dựng dữ liệu thực hành

Index sales_runtime_demo đã có mapping runtime profit. Ta thêm một số đơn hàng để thử query, aggregation và sort.

```http
PUT /sales_runtime_demo/_doc/o-001
{
  "order_id": "o-001",
  "category": "headphones",
  "revenue": 500000,
  "cost": 320000,
  "quantity": 2,
  "order_date": "2026-11-01"
}

PUT /sales_runtime_demo/_doc/o-002
{
  "order_id": "o-002",
  "category": "headphones",
  "revenue": 300000,
  "cost": 180000,
  "quantity": 1,
  "order_date": "2026-11-02"
}

PUT /sales_runtime_demo/_doc/o-003
{
  "order_id": "o-003",
  "category": "earbuds",
  "revenue": 150000,
  "cost": 90000,
  "quantity": 3,
  "order_date": "2026-11-03"
}

PUT /sales_runtime_demo/_doc/o-004
{
  "order_id": "o-004",
  "category": "speakers",
  "revenue": 900000,
  "cost": 650000,
  "quantity": 1,
  "order_date": "2026-11-04"
}

PUT /sales_runtime_demo/_doc/o-005
{
  "order_id": "o-005",
  "category": "accessories",
  "revenue": 80000,
  "cost": 95000,
  "quantity": 5,
  "order_date": "2026-11-05"
}

PUT /sales_runtime_demo/_doc/o-006
{
  "order_id": "o-006",
  "category": "accessories",
  "revenue": 200000,
  "quantity": 4,
  "order_date": "2026-11-06"
}

POST /sales_runtime_demo/_refresh
```

Document o-006 thiếu cost; runtime field profit sẽ không phát giá trị cho document này. Document o-005 có lợi nhuận âm, giúp kiểm thử cả giá trị âm lẫn điều kiện lọc.

Giá trị profit tính được:

| Order | Revenue | Cost | Profit |
|---|---:|---:|---:|
| o-001 | 500.000 | 320.000 | 180.000 |
| o-002 | 300.000 | 180.000 | 120.000 |
| o-003 | 150.000 | 90.000 | 60.000 |
| o-004 | 900.000 | 650.000 | 250.000 |
| o-005 | 80.000 | 95.000 | -15.000 |
| o-006 | 200.000 | thiếu | Không phát giá trị |

## 8. Dùng runtime field trong query

Runtime field có thể được tham chiếu bằng các query phù hợp với kiểu dữ liệu đã khai báo.

### 8.1. Range query trên profit

```http
GET /sales_runtime_demo/_search
{
  "query": {
    "range": {
      "profit": {
        "gte": 100000
      }
    }
  },
  "fields": [
    "order_id",
    "profit"
  ],
  "_source": [
    "order_id",
    "revenue",
    "cost"
  ]
}
```

Query tìm các đơn có profit ít nhất 100.000. Trong dữ liệu lab, o-001, o-002 và o-004 thỏa điều kiện.

Runtime field profit được tính trong quá trình query. Không cần thêm profit vào _source của document.

### 8.2. Query trên runtime keyword

Có thể tạo runtime field phân nhóm doanh thu:

```http
GET /sales_runtime_demo/_search
{
  "runtime_mappings": {
    "revenue_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0) return; if (doc['revenue'].value >= 500000) { emit('high'); } else { emit('normal'); }"
      }
    }
  },
  "query": {
    "term": {
      "revenue_band": "high"
    }
  },
  "_source": [
    "order_id",
    "revenue"
  ]
}
```

Runtime field không chỉ dành cho số. Có thể khai báo kiểu keyword, date, boolean hoặc kiểu runtime được Elasticsearch hỗ trợ, miễn script phát ra giá trị đúng kiểu.

## 9. Dùng runtime field trong aggregation

Runtime field có thể được dùng làm input cho metric và bucket aggregation.

### 9.1. Tính profit trung bình

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "aggs": {
    "average_profit": {
      "avg": {
        "field": "profit"
      }
    },
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "average_profit": {
          "avg": {
            "field": "profit"
          }
        }
      }
    }
  }
}
```

Elasticsearch tính runtime profit cho các document cần thiết rồi dùng giá trị đó trong avg. Document o-006 không phát profit nên không đóng góp vào metric average.

### 9.2. Terms aggregation trên runtime field

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "profit_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0 || doc['cost'].size() == 0) return; double value = doc['revenue'].value - doc['cost'].value; if (value >= 100000) { emit('high'); } else if (value >= 0) { emit('positive'); } else { emit('negative'); }"
      }
    }
  },
  "aggs": {
    "orders_by_profit_band": {
      "terms": {
        "field": "profit_band"
      }
    }
  }
}
```

Runtime keyword profit_band tạo bucket high, positive hoặc negative. Đây là cách thử nghiệm cách phân nhóm mà không phải tạo field mới trong từng document.

### 9.3. Phân biệt doc_count và giá trị runtime

doc_count của bucket đếm số document được phân vào bucket. Nó không phải tổng profit hay số lần script gọi emit. Với runtime field nhiều giá trị, một document có thể phát nhiều term và ảnh hưởng cách document được phân vào các bucket; hãy thiết kế schema và diễn giải count phù hợp.

## 10. Dùng runtime field để sort và lấy giá trị

### 10.1. Sort theo profit

```http
GET /sales_runtime_demo/_search
{
  "size": 10,
  "sort": [
    {
      "profit": {
        "order": "desc",
        "missing": "_last"
      }
    }
  ],
  "_source": [
    "order_id",
    "revenue",
    "cost"
  ],
  "fields": [
    "profit"
  ]
}
```

Document được sắp xếp theo giá trị profit tính lúc query. missing: _last đưa document không có runtime profit xuống cuối.

Sort theo runtime field có thể phải tính giá trị cho tập document cần sắp xếp. Nếu truy vấn thường xuyên sort trên hàng triệu document, hãy cân nhắc lưu sẵn field profit.

### 10.2. Lấy runtime field trong response

Runtime field có thể được yêu cầu thông qua fields:

```http
GET /sales_runtime_demo/_search
{
  "size": 3,
  "fields": [
    "profit"
  ],
  "_source": [
    "order_id",
    "category"
  ]
}
```

Giá trị trong fields thường được trả dưới dạng mảng, kể cả field có một giá trị. Runtime field không xuất hiện như một thuộc tính đã lưu trong _source.

## 11. Runtime field trong mapping và runtime_mappings của request

Hai cách khai báo có semantics sử dụng khác nhau:

| Tiêu chí | Mapping runtime | Request runtime_mappings |
|---|---|---|
| Phạm vi | Index mapping | Một Search request |
| Tái sử dụng | Các request trên index | Chỉ request khai báo |
| Thay đổi | Cập nhật mapping runtime | Thay đổi payload request |
| Mục đích | Field dẫn xuất dùng chung | Thử nghiệm hoặc logic theo truy vấn |
| Reindex | Thường không cần chỉ để thêm runtime field | Không cần |

### 11.1. Cập nhật runtime field trong mapping

Có thể thêm hoặc cập nhật runtime field trong mapping bằng mapping API:

```http
PUT /sales_runtime_demo/_mapping
{
  "runtime": {
    "revenue_per_item": {
      "type": "double",
      "script": {
        "source": "if (doc['revenue'].size() != 0 && doc['quantity'].size() != 0 && doc['quantity'].value != 0) { emit(doc['revenue'].value / doc['quantity'].value); }"
      }
    }
  }
}
```

Field revenue_per_item được thêm vào mapping. Các document cũ có thể dùng runtime field này ngay vì giá trị được tính từ field đã tồn tại; không cần reindex chỉ để tạo giá trị dẫn xuất.

### 11.2. Kiểm tra mapping

```http
GET /sales_runtime_demo/_mapping
```

Kiểm tra runtime field xuất hiện trong phần runtime, không nằm trong properties.

## 12. Runtime field và script_fields khác nhau thế nào?

Hai cơ chế đều có thể dùng script để tạo giá trị, nhưng mục đích khác nhau:

| Tiêu chí | Runtime field | script_fields |
|---|---|---|
| Mục tiêu | Bổ sung field ảo vào mô hình tìm kiếm | Tính giá trị phụ cho từng hit trả về |
| Query/filter | Có thể dùng | Không dùng như field query thông thường |
| Aggregation | Có thể dùng | Không dùng làm field input trực tiếp cho aggregation |
| Sort | Có thể dùng | Không dùng như runtime field để sort |
| Response | Qua fields | Qua fields của hit |
| Phạm vi | Mapping hoặc request | Search request |

Ví dụ script_fields:

```http
GET /sales_runtime_demo/_search
{
  "size": 5,
  "script_fields": {
    "profit_preview": {
      "script": {
          "source": "doc['revenue'].size() != 0 && doc['cost'].size() != 0 ? doc['revenue'].value - doc['cost'].value : null"
      }
    }
  }
}
```

profit_preview chỉ là giá trị bổ sung trong kết quả hit. Không thể dùng nó làm field để lọc range, group terms hoặc sort như runtime field.

Chọn:

- Runtime field nếu giá trị cần tham gia vào logic tìm kiếm/tổng hợp.
- script_fields nếu chỉ cần tính một giá trị để hiển thị trên các hit đã tìm được.

## 13. Dùng _source hay doc values?

Trong Painless, doc truy cập doc values khi field hỗ trợ. Với numeric và keyword field, doc values thường là cách hiệu quả để đọc giá trị.

Một số field, đặc biệt text field thông thường, không có doc values mặc định. Nếu cần xử lý nội dung text:

- Cân nhắc dùng keyword multi-field nếu cần giá trị nguyên văn để sort/aggregation.
- Cân nhắc analyzer hoặc ingest normalization nếu logic là chuẩn hóa text.
- Chỉ đọc _source trong script khi cần và đã đo chi phí.

Đọc _source có thể tốn chi phí hơn vì Elasticsearch phải tải và giải mã nội dung source. Không nên dùng script runtime quét object hoặc mảng lớn từ source trên truy vấn có lưu lượng cao nếu có thể mô hình hóa field phù hợp.

## 14. Hiệu năng và giới hạn

Runtime field đem lại tính linh hoạt nhưng chuyển một phần công việc sang thời điểm query.

### 14.1. Query runtime field có thể chậm hơn

Với indexed field, inverted index hoặc doc values có thể giúp Elasticsearch tìm và sắp xếp hiệu quả. Runtime field không có inverted index riêng cho giá trị được tính, vì vậy script có thể phải chạy trên nhiều document trong tập được xét.

Chi phí đặc biệt đáng chú ý khi:

- Query runtime field trên phần lớn document của index.
- Aggregation runtime field tạo nhiều bucket hoặc tính metric trên tập lớn.
- Sort theo runtime field trên nhiều kết quả.
- Một request dùng nhiều runtime field và nhiều script.
- Có nhiều request đồng thời.

### 14.2. Thu hẹp tập document trước

Đặt điều kiện trên indexed field trong bool.filter để giảm tập document trước khi runtime script cần chạy:

```http
GET /sales_runtime_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "headphones"
          }
        },
        {
          "range": {
            "order_date": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
            }
          }
        },
        {
          "range": {
            "profit": {
              "gte": 100000
            }
          }
        }
      ]
    }
  }
}
```

Hai điều kiện category và order_date dùng field đã index để giới hạn tập document. Điều kiện profit cần tính runtime field trên các document còn lại. Đây thường là cách thiết kế tốt hơn việc chỉ query runtime field trên toàn index.

### 14.3. Script compilation cache

Elasticsearch biên dịch Painless script và có cơ chế cache script đã biên dịch. Để tận dụng cache:

- Giữ source script ổn định.
- Truyền giá trị thay đổi bằng params.
- Tránh sinh source khác nhau cho từng request bằng cách nối chuỗi động.
- Theo dõi compilation rate và lỗi script nếu workload lớn.

### 14.4. Giới hạn script

Painless chạy trong các script context được kiểm soát. Script có thể bị giới hạn bởi quyền truy cập API, thời gian thực thi và cấu hình cluster. Không coi Painless như một môi trường chạy mã tùy ý không giới hạn.

Không nhận script source tùy ý từ người dùng cuối. Hãy định nghĩa script ở phía server, kiểm soát quyền và tham số đầu vào, đồng thời tránh đưa dữ liệu không tin cậy trực tiếp vào source.

## 15. Khi nào nên dùng runtime field?

Runtime field thường hữu ích trong các tình huống:

- Thử nghiệm một field dẫn xuất trước khi thay đổi pipeline ingest.
- Thêm field tính toán vào index cũ mà chưa muốn reindex.
- Một báo cáo ít được chạy cần công thức linh hoạt.
- Một field có logic đơn giản, chỉ dùng trên tập document đã được filter nhỏ.
- Cần tạo field tạm thời theo từng request.
- Dữ liệu đầu vào đã có nhưng chưa materialize metric dẫn xuất.

Ví dụ:

| Nhu cầu | Lựa chọn có thể phù hợp |
|---|---|
| Thử tính profit từ revenue và cost | Runtime field |
| Dashboard ngày nào cũng tính profit trên hàng trăm triệu order | Indexed/materialized profit |
| Một truy vấn ad hoc cần nhóm theo nhãn tính toán | runtime_mappings |
| Chỉ hiển thị một phép tính phụ cho top 10 hit | script_fields |
| Query thường xuyên lọc/sort theo giá trị dẫn xuất | Cân nhắc indexed field |

Không có ngưỡng số document cố định để quyết định. Tần suất query, độ chọn lọc, số shard, độ phức tạp script, SLA latency và tài nguyên cluster đều ảnh hưởng.

## 16. Khi nào nên materialize field lúc ingest?

Nếu công thức ổn định và được dùng thường xuyên, tính giá trị trước khi index thường phù hợp hơn.

### 16.1. Tính ở ứng dụng

Ứng dụng có thể tạo:

```json
{
  "order_id": "o-100",
  "revenue": 500000,
  "cost": 320000,
  "profit": 180000
}
```

Elasticsearch lưu profit như numeric field thông thường. Query, sort và aggregation có thể tận dụng index/doc values.

### 16.2. Tính bằng ingest pipeline

Ví dụ pipeline tính profit trước khi document được index:

```http
PUT /_ingest/pipeline/calculate-profit
{
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.revenue != null && ctx.cost != null) { ctx.profit = ctx.revenue - ctx.cost; }"
      }
    }
  ]
}
```

Tạo index với field profit được mapping numeric, sau đó gửi document qua pipeline:

```http
PUT /sales_materialized_demo
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "revenue": { "type": "double" },
      "cost": { "type": "double" },
      "profit": { "type": "double" }
    }
  }
}

PUT /sales_materialized_demo/_doc/o-100?pipeline=calculate-profit
{
  "order_id": "o-100",
  "revenue": 500000,
  "cost": 320000
}
```

Pipeline tính profit một lần lúc ingest. Nếu revenue hoặc cost thay đổi, cần cập nhật lại profit bằng pipeline hoặc logic ứng dụng tương ứng.

### 16.3. So sánh thời điểm tính

| Cách tính | Thời điểm | Ưu điểm | Chi phí |
|---|---|---|---|
| Runtime field | Query time | Linh hoạt, không cần reindex để thêm field tính toán | CPU/latency mỗi lần dùng |
| Ứng dụng | Trước khi gửi index | Chủ động, dễ kiểm thử nghiệp vụ | Phải giữ logic nhất quán giữa producer |
| Ingest pipeline | Ingest time | Logic tập trung ở Elasticsearch | Tăng chi phí ingest; thay đổi logic có thể cần update dữ liệu cũ |

## 17. Tích hợp Java API Client và Spring Data Elasticsearch

Java API Client cho phép khai báo runtime mappings trong Search request. Ví dụ minh họa:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class SalesSearchService {
    private final ElasticsearchClient client;

    public SalesSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<SaleDocument> findProfitableOrders(
            double minimumProfit) throws IOException {
        Query query = Query.of(q -> q.range(r -> r
                .number(n -> n
                        .field("profit")
                        .gte(minimumProfit))));

        return client.search(s -> s
                .index("sales_runtime_demo")
                .size(20)
                .runtimeMappings("margin_percent", rm -> rm
                        .double_(d -> d.script(script -> script
                                .inline(i -> i.source(
                                        "if (doc['revenue'].size()!=0 && doc['cost'].size()!=0 && doc['revenue'].value!=0) { emit(100.0 * (doc['revenue'].value-doc['cost'].value)/doc['revenue'].value); }"
                                )))))
                .query(query),
                SaleDocument.class);
    }
}
```

Ví dụ thể hiện cách gắn runtime mapping và query tới runtime field đã khai báo trong index. Builder/type có thể thay đổi theo phiên bản Java API Client; hãy compile với đúng dependency của dự án và kiểm tra request JSON sinh ra.

Với Spring Data Elasticsearch, có thể dùng NativeQuery/NativeQueryBuilder hoặc ElasticsearchOperations để dựng native search request theo phiên bản. Nếu abstraction đang dùng chưa hỗ trợ đầy đủ runtime_mappings, dùng Java API Client trực tiếp cho truy vấn này và ánh xạ kết quả về DTO.

### 17.1. Tách DTO khỏi entity

Runtime field là field phục vụ tìm kiếm, không nhất thiết là thuộc tính lưu trữ của entity. DTO kết quả có thể chứa:

- orderId.
- revenue và cost.
- profit runtime.
- marginPercent runtime.

Không ghi ngược runtime field vào entity rồi vô tình coi đó là dữ liệu đã được lưu trong index.

## 18. Quy trình kiểm thử runtime field

Khi một runtime field trả kết quả sai hoặc chậm, kiểm tra theo thứ tự:

1. Xác nhận mapping và kiểu dữ liệu của field nguồn.
2. Kiểm tra document có đủ giá trị nguồn hay không.
3. Chạy Painless script với một document đại diện.
4. Kiểm tra missing, null, zero và giá trị âm.
5. Dùng fields để xem giá trị runtime trên một số hit.
6. Chạy query, aggregation và sort riêng để xác định bước gây sai.
7. So sánh kết quả với phép tính độc lập trong ứng dụng.
8. Benchmark với filter rộng và filter hẹp.
9. So sánh với indexed/materialized field nếu đây là workload thường xuyên.

Đặc biệt kiểm thử các trường hợp:

- Thiếu revenue hoặc cost.
- Revenue bằng 0.
- Cost lớn hơn revenue.
- Field có nhiều giá trị.
- Document có dữ liệu cũ hoặc không đồng nhất.

## 19. Những lỗi thường gặp

**Lỗi 1 — Nghĩ runtime field đã được lưu vào _source.** Runtime field được tính khi cần và không được ghi vào source của document.

**Lỗi 2 — Nghĩ runtime field có inverted index riêng.** Runtime field không xây inverted index riêng cho giá trị script tạo ra.

**Lỗi 3 — Dùng .value mà không kiểm tra .size().** Document thiếu field có thể gây lỗi hoặc hành vi không mong muốn.

**Lỗi 4 — Coi missing giống zero.** Không gọi emit khác với emit(0); hai trạng thái có ý nghĩa nghiệp vụ khác nhau.

**Lỗi 5 — Đọc text field bằng doc values mặc định.** Text field thường không có doc values; cân nhắc keyword multi-field hoặc cách mô hình hóa khác.

**Lỗi 6 — Dùng _source cho mọi phép tính.** Đọc source trong script có thể tốn chi phí hơn truy cập doc values.

**Lỗi 7 — Dùng script_fields để lọc hoặc aggregation.** script_fields chỉ bổ sung giá trị cho hit, không phải field query.

**Lỗi 8 — Dùng runtime field cho dashboard tải cao mà không benchmark.** Script có thể phải chạy trên nhiều document và tăng CPU/latency.

**Lỗi 9 — Sinh script source khác nhau theo từng request.** Dùng params để tái sử dụng script compilation cache.

**Lỗi 10 — Thêm runtime field vào mapping nhưng quên request scope.** Field trong mapping dùng chung; runtime_mappings chỉ có hiệu lực ở request khai báo.

**Lỗi 11 — Thay đổi công thức mà không đối chiếu dữ liệu cũ.** Runtime field tính theo script hiện tại, trong khi indexed field materialized có thể vẫn mang công thức cũ.

**Lỗi 12 — Dùng runtime field để thay thế mọi field dẫn xuất.** Với metric ổn định, dùng thường xuyên trong filter/sort/aggregation, materialize lúc ingest thường dễ tối ưu hơn.

## 20. Câu hỏi tự kiểm tra

1. Runtime field là gì?
2. Runtime field tính giá trị ở thời điểm nào?
3. Field được lập chỉ mục có thể dùng những cấu trúc dữ liệu nào?
4. Vì sao runtime field không có inverted index riêng?
5. Khác nhau giữa runtime trong mapping và runtime_mappings trong request là gì?
6. Painless dùng emit để làm gì?
7. doc['field'].size() giúp kiểm tra điều gì?
8. Vì sao phải kiểm tra field thiếu trước khi đọc .value?
9. Runtime field có thể dùng trong query nào?
10. Có thể dùng runtime field trong aggregation và sort không?
11. Runtime field được lấy ra trong response qua tham số nào?
12. Runtime field khác script_fields thế nào?
13. Vì sao doc values thường phù hợp hơn _source khi script cần đọc numeric/keyword?
14. Runtime field có thể phát nhiều giá trị cho một document không?
15. params giúp cải thiện khả năng tái sử dụng script ra sao?
16. Những workload nào có thể làm runtime field chậm?
17. Làm sao giảm tập document trước khi chạy runtime script?
18. Khi nào nên materialize field lúc ingest?
19. Nếu thay đổi công thức indexed field, cần xử lý dữ liệu cũ thế nào?
20. Nên benchmark những yếu tố nào trước khi triển khai runtime field?

## 21. Ghi nhớ

Runtime field là field được tính bằng Painless khi Elasticsearch cần dùng nó trong query. Có thể khai báo lâu dài trong phần runtime của mapping hoặc tạm thời trong runtime_mappings của một Search request. Runtime field có thể tham gia query, sort, aggregation và response fields, nhưng không lưu giá trị vào _source và không xây inverted index riêng.

Field đã được lập chỉ mục thường phù hợp hơn với workload filter, sort và aggregation thường xuyên trên tập dữ liệu lớn. Runtime field phù hợp với logic linh hoạt, thử nghiệm hoặc truy vấn ít dùng. Hãy kiểm tra missing value, ưu tiên doc values, dùng params cho giá trị động, filter dữ liệu sớm và benchmark. Khi công thức ổn định và được dùng nhiều, cân nhắc tính ở ứng dụng hoặc ingest pipeline để materialize field.
