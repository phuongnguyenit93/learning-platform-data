# Min, max, sum, avg, value_count và stats

Elasticsearch không chỉ tìm document phù hợp mà còn có thể tính toán trên các giá trị được lập chỉ mục. Với **metric aggregations**, ứng dụng có thể tìm giá thấp nhất, cao nhất, tổng doanh thu, giá trung bình, số lượng giá trị hoặc nhiều thống kê cùng lúc mà không cần tải toàn bộ document về service để tự cộng.

Bài học thuộc chương **Aggregation cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung tập trung vào sáu metric aggregation thường dùng: `min`, `max`, `sum`, `avg`, `value_count` và `stats`. Bạn sẽ học cách xác định tập document được tính toán, chọn field có kiểu dữ liệu phù hợp, xử lý giá trị thiếu và field nhiều giá trị, đọc response, kết hợp metric với filter/bucket aggregation và tích hợp qua Java API Client hoặc Spring Data Elasticsearch.

## 1. Metric aggregation là gì?

Aggregation là cơ chế tổng hợp dữ liệu ở phía Elasticsearch. **Metric aggregation** tính một hoặc nhiều con số từ giá trị field của các document phù hợp.

| Aggregation | Kết quả | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| `min` | Giá trị nhỏ nhất | Sản phẩm rẻ nhất có giá bao nhiêu? |
| `max` | Giá trị lớn nhất | Đơn hàng lớn nhất là bao nhiêu? |
| `sum` | Tổng các giá trị | Tổng doanh thu của tập đơn hàng là bao nhiêu? |
| `avg` | Trung bình cộng | Giá bán trung bình là bao nhiêu? |
| `value_count` | Số giá trị được đọc từ field | Có bao nhiêu giá trị rating đã được ghi nhận? |
| `stats` | Count, min, max, avg, sum | Cần một bản tóm tắt thống kê của field |

Metric aggregation thường trả về một giá trị hoặc một object thống kê. Chúng không tạo bucket theo từng nhóm như `terms` aggregation; mỗi metric được tính trên tập document mà aggregation nhận được.

~~~mermaid
flowchart TD
    A["Search request"] --> B["Query: chọn document"]
    B --> C["Tập document khớp"]
    C --> D["Đọc giá trị field"]
    D --> E["Metric aggregations"]
    E --> F["min / max"]
    E --> G["sum / avg"]
    E --> H["value_count"]
    E --> I["stats"]
    F --> J["aggregations trong response"]
    G --> J
    H --> J
    I --> J
~~~

Ví dụ, với ba sản phẩm có giá lần lượt là 1.290.000, 890.000 và 590.000:

- `min(price)` = 590.000.
- `max(price)` = 1.290.000.
- `sum(price)` = 2.770.000.
- `avg(price)` ≈ 923.333,33.
- `value_count(price)` = 3 nếu mỗi document có đúng một giá trị `price`.

## 2. Aggregation được tính trên tập document nào?

Trong một Search API request, query xác định tập document đầu vào cho aggregation. Nếu không khai báo query, Elasticsearch mặc định dùng `match_all`, nghĩa là aggregation có thể xét toàn bộ document trong index đích (trong phạm vi quyền truy cập và shard thực thi).

Ví dụ chỉ tính giá của sản phẩm đang hoạt động:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "lowest_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

Ở đây:

- `query` chỉ chọn document có `status = active`.
- `lowest_price` chỉ tính trên document đã khớp query.
- `size: 0` yêu cầu không trả danh sách hit; response tập trung vào aggregation.

### 2.1. Query filter và aggregation

Nếu cần tính metric trên một tập chung, hãy đặt điều kiện trong query:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "audio" } },
        { "range": { "created_at": { "gte": "2026-01-01", "lt": "2027-01-01" } } }
      ]
    }
  },
  "aggs": {
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

`price_stats` chỉ tổng hợp giá của các sản phẩm active, thuộc category `audio`, được tạo trong năm 2026.

Nếu cần các metric có điều kiện khác nhau trong cùng một request, dùng `filter` aggregation để tạo từng tập con:

~~~json
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "all_active_price": {
      "avg": {
        "field": "price"
      }
    },
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

`all_active_price` tính trung bình trên mọi sản phẩm active. `in_stock.average_price` chỉ tính trên sản phẩm active còn hàng.

### 2.2. Vì sao thường đặt size bằng 0?

Aggregation không cần danh sách hit nếu service chỉ hiển thị số liệu. Đặt `size: 0` giúp tránh trả `_source` của các document không cần thiết và giảm payload response.

`size: 0` không có nghĩa Elasticsearch không đọc document hoặc aggregation miễn phí. Cluster vẫn phải thực thi query và tính metric trên các giá trị liên quan.

## 3. Điều kiện dữ liệu và mapping

Metric aggregation cần field có kiểu dữ liệu phù hợp. Với `min`, `max`, `sum`, `avg` và `stats`, ví dụ phổ biến là các field numeric:

| Mapping type | Ví dụ | Metric thường dùng |
| --- | --- | --- |
| `integer` | Số lượng sản phẩm | `min`, `max`, `sum`, `avg`, `value_count`, `stats` |
| `long` | Giá tính theo đơn vị nhỏ nhất, lượt xem | Các metric numeric |
| `float` / `double` | Điểm rating, hệ số | Các metric numeric |
| `scaled_float` | Giá hoặc tỷ lệ có scale | Các metric numeric |
| `keyword` | Mã, nhãn, tag | `value_count` để đếm số giá trị |

`min`, `max`, `sum`, `avg` và `stats` cần giá trị có thể xử lý theo số học. Không thể lấy trung bình có ý nghĩa trên một chuỗi `text` thông thường. `value_count` rộng hơn: nó đếm số giá trị được đọc từ field, nhưng field vẫn phải hỗ trợ truy cập/aggregation phù hợp.

### 3.1. Ví dụ mapping numeric

~~~http
PUT /orders-metrics-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "long"
      },
      "tax_rate": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "item_count": {
        "type": "integer"
      },
      "rating": {
        "type": "float"
      }
    }
  }
}
~~~

Trong ví dụ này:

- `total_amount` dùng `long` để lưu số tiền theo đơn vị nhỏ nhất của nghiệp vụ, chẳng hạn đồng hoặc cent.
- `tax_rate` dùng `scaled_float` để lưu số thập phân theo scale đã chọn.
- `item_count` là số nguyên.
- `rating` là số thực.

Với tiền tệ, nên xác định đơn vị lưu trữ thống nhất. Dùng số nguyên theo đơn vị nhỏ nhất thường tránh sai số biểu diễn nhị phân của floating-point. Nếu dùng `scaled_float`, cần chọn `scaling_factor` phù hợp và hiểu rằng dữ liệu được lưu theo giá trị đã scale.

### 3.2. Doc values và khả năng aggregation

Elasticsearch thường dùng **doc values** để truy cập field values hiệu quả khi sort và aggregation. Doc values được bật mặc định cho phần lớn kiểu field phù hợp như numeric, keyword và date; `text` thường không có doc values mặc định.

Kiểm tra mapping:

~~~http
GET /orders-metrics-lab/_mapping
~~~

Lưu ý:

- Field numeric thường phù hợp cho metric aggregation.
- Field `keyword` có thể dùng cho `value_count`, nhưng không thể dùng `avg` để tính trung bình số học.
- `text` được thiết kế cho full-text search, không phải số liệu aggregation.
- Không bật `fielddata` trên `text` chỉ để thực hiện aggregation số học; nó có thể tốn heap và không biến chuỗi thành numeric.
- Nếu cần tính toán trên một giá trị đang lưu dưới dạng chuỗi, hãy thiết kế mapping/ingest phù hợp hoặc tạo field numeric riêng.

## 4. Min aggregation

`min` trả về giá trị nhỏ nhất của field trong các document được aggregation xét.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "minimum_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

Response minh họa:

~~~json
{
  "aggregations": {
    "minimum_price": {
      "value": 590000.0
    }
  }
}
~~~

`value` là giá nhỏ nhất được tìm thấy. Elasticsearch có thể biểu diễn kết quả numeric dưới dạng số thực trong response dù field nguồn là `long`.

### 4.1. Min có filter

Tìm giá thấp nhất trong các sản phẩm audio còn hàng:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "aggs": {
    "minimum_audio_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

Metric không tự hiểu điều kiện nghiệp vụ “còn hàng”; điều kiện phải nằm trong query/filter hoặc một filter aggregation.

### 4.2. Không có giá trị

Nếu tập document không có giá trị hợp lệ cho field, `min` có thể trả `value: null`. Cần xử lý null trong ứng dụng thay vì tự coi nó là 0. Giá thấp nhất bằng 0 và không có giá trị là hai trạng thái khác nhau.

## 5. Max aggregation

`max` trả về giá trị lớn nhất:

~~~http
GET /orders/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "largest_order": {
      "max": {
        "field": "total_amount"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "largest_order": {
      "value": 85000000.0
    }
  }
}
~~~

Các ứng dụng thường dùng `max` để:

- Tìm đơn hàng có tổng tiền cao nhất.
- Tìm điểm rating cao nhất.
- Tìm số lượng tồn kho lớn nhất.
- Kiểm tra giá trị đo vượt ngưỡng.

### 5.1. Kết hợp min và max

Nếu cần cả hai đầu của khoảng giá:

~~~json
{
  "size": 0,
  "aggs": {
    "price_min": {
      "min": {
        "field": "price"
      }
    },
    "price_max": {
      "max": {
        "field": "price"
      }
    }
  }
}
~~~

Một request có thể chạy nhiều metric aggregation trên cùng tập document. Không cần gửi hai request riêng nếu chúng có cùng query scope.

## 6. Sum aggregation

`sum` cộng tất cả giá trị của field trong tập document:

~~~http
GET /orders/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_revenue": {
      "sum": {
        "field": "total_amount"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "paid_revenue": {
      "value": 125000000.0
    }
  }
}
~~~

Ở đây `sum` chỉ cộng các giá trị `total_amount` của document có `status = paid`.

### 6.1. Sum với field nhiều giá trị

Nếu một document có field numeric dạng mảng:

~~~json
{
  "daily_sales": [100, 200, 300]
}
~~~

thì metric aggregation làm việc trên các giá trị được lập chỉ mục của field. `sum` đóng góp cả ba giá trị, tổng là 600. Nó không mặc định chọn một giá trị đại diện cho document.

Vì vậy, hãy xác định field là single-valued hay multi-valued trước khi diễn giải kết quả nghiệp vụ. Một mảng giá trị rating không thể được xem như một rating duy nhất của mỗi document.

### 6.2. Sum và độ chính xác số

Với field `long`, giá trị nguồn là số nguyên nhưng response metric thường biểu diễn bằng kiểu số thực. Với dữ liệu rất lớn hoặc yêu cầu độ chính xác tài chính nghiêm ngặt, cần hiểu giới hạn biểu diễn số ở tầng Elasticsearch, JSON và ngôn ngữ client.

Khuyến nghị:

- Lưu tiền theo đơn vị nhỏ nhất dưới dạng integer/long.
- Tránh chuyển qua `float` ở tầng ứng dụng khi không cần.
- Kiểm tra phạm vi giá trị để tránh overflow ở hệ thống downstream.
- Định dạng đơn vị tiền tệ ở tầng nghiệp vụ/UI, không gắn ý nghĩa tiền tệ vào `sum` aggregation.

## 7. Avg aggregation

`avg` tính trung bình cộng của các giá trị field:

\[
\mathrm{avg} = \frac{\mathrm{sum\ of\ values}}{\mathrm{count\ of\ values}}
\]

Ví dụ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
~~~

Nếu ba giá trị là 1.290.000, 890.000 và 590.000:

\[
\frac{1.290.000 + 890.000 + 590.000}{3}
= 923.333,33\ldots
\]

Response minh họa:

~~~json
{
  "aggregations": {
    "average_price": {
      "value": 923333.3333333334
    }
  }
}
~~~

Số thập phân thực tế có thể có sai khác nhỏ do kiểu số và cách biểu diễn floating-point. Làm tròn để hiển thị theo quy tắc nghiệp vụ ở tầng ứng dụng.

### 7.1. Avg bỏ qua document thiếu field

Mặc định, document không có giá trị cho field được aggregation xét sẽ không đóng góp vào mẫu số. Ví dụ:

| Document | `rating` |
| --- | ---: |
| A | 4 |
| B | 5 |
| C | Không có |

Kết quả trung bình là:

\[
\frac{4 + 5}{2} = 4.5
\]

Không phải chia cho 3. Nếu nghiệp vụ muốn coi rating thiếu là 0, phải định nghĩa rõ và dùng `missing` phù hợp hoặc chuẩn hóa dữ liệu từ ingest; không tự giả định Elasticsearch xem missing là 0.

### 7.2. Avg trên field nhiều giá trị

Nếu một document có `rating: [4, 5]` và document khác có `rating: [3]`, `avg` tính trung bình trên ba giá trị: `(4 + 5 + 3) / 3 = 4`. Nó không tính trung bình từng document rồi lấy trung bình các document.

Nếu nghiệp vụ cần “trung bình rating của từng sản phẩm rồi trung bình các sản phẩm”, cần mô hình hóa hoặc tính toán theo hai bước phù hợp; không thể suy ra phép tính đó chỉ từ một `avg` trên mảng.

## 8. Value count aggregation

`value_count` đếm **số giá trị được đọc từ field**, không đếm số giá trị phân biệt và cũng không mặc định đếm số document.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "number_of_price_values": {
      "value_count": {
        "field": "price"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "number_of_price_values": {
      "value": 3
    }
  }
}
~~~

### 8.1. Value count khác document count

Giả sử có ba document:

| Document | `tags` |
| --- | --- |
| A | `["audio", "wireless"]` |
| B | `["audio"]` |
| C | Không có field |

`value_count(tags)` là 3: hai giá trị ở A và một giá trị ở B. Số document có ít nhất một giá trị `tags` là 2. Tổng số document trong tập query là 3.

Do đó:

- `value_count` đếm giá trị.
- `terms` bucket có `doc_count` đếm document thuộc bucket.
- `hits.total` đếm document khớp query theo chính sách `track_total_hits`.

Ba khái niệm này không thể thay thế nhau trong mọi trường hợp.

Nếu field là single-valued và luôn tồn tại trên mọi document trong tập query, `value_count(field)` có thể bằng số document đó. Đây là tính chất của dữ liệu, không phải bảo đảm chung của aggregation.

### 8.2. Value count không phải cardinality

`value_count` đếm tất cả lần xuất hiện của giá trị, kể cả trùng lặp. `cardinality` ước lượng số giá trị **distinct** theo thuật toán xấp xỉ.

Ví dụ:

| Document | `brand` |
| --- | --- |
| A | `acme` |
| B | `acme` |
| C | `other` |

`value_count(brand)` = 3, còn `cardinality(brand)` xấp xỉ 2 giá trị phân biệt. Nếu field là mảng, chênh lệch còn rõ hơn.

### 8.3. Value count trên keyword

Có thể dùng `value_count` để đếm số tag, mã hoặc giá trị keyword:

~~~json
{
  "size": 0,
  "aggs": {
    "tag_values": {
      "value_count": {
        "field": "tags"
      }
    }
  }
}
~~~

Nếu field không tồn tại trong document, document đó không đóng góp giá trị. Hãy kiểm tra mapping và khả năng truy cập field bằng doc values.

## 9. Stats aggregation

`stats` gộp năm thống kê cơ bản của một field vào cùng một aggregation:

- `count`
- `min`
- `max`
- `avg`
- `sum`

Ví dụ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "price_summary": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Response minh họa:

~~~json
{
  "aggregations": {
    "price_summary": {
      "count": 3,
      "min": 590000.0,
      "max": 1290000.0,
      "avg": 923333.3333333334,
      "sum": 2770000.0
    }
  }
}
~~~

`stats` thuận tiện khi dashboard cần nhiều chỉ số của cùng một field. Thay vì khai báo năm metric riêng, chỉ cần một `stats` aggregation.

### 9.1. Count trong stats là gì?

`stats.count` là số giá trị được aggregation xét. Nếu một document có field dạng mảng gồm hai giá trị, cả hai đều đóng góp vào count. Document không có field không đóng góp, trừ khi có chính sách `missing` được cấu hình.

Vì vậy, `stats.count` thường tương ứng với `value_count` trên cùng field và cùng phạm vi dữ liệu. Nó không tự động bằng số document khớp query.

### 9.2. Stats trên field thiếu dữ liệu

Nếu một số document không có field:

- `count` chỉ đếm các giá trị hiện có.
- `min`, `max`, `avg` chỉ dựa trên các giá trị được xét.
- `sum` cộng các giá trị được xét.

Nếu không có giá trị nào, `count` bằng 0; `min`, `max`, `avg` không có giá trị hữu hạn và có thể được biểu diễn là `null` trong response; `sum` thường trả 0. Hãy xử lý trường hợp rỗng rõ ràng ở tầng ứng dụng.

### 9.3. Stats hay nhiều metric riêng?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Cần cả count, min, max, avg, sum của cùng field | `stats` |
| Chỉ cần min và max | Hai metric riêng |
| Cần metric trên nhiều field khác nhau | Khai báo các aggregation tương ứng |
| Cần phương sai, độ lệch chuẩn và thống kê mở rộng | `extended_stats` |

`extended_stats` là một metric aggregation khác, cung cấp thêm variance, standard deviation và bounds. Nó nằm ngoài sáu phép tính chính của bài này, nhưng là bước tiếp theo khi phân tích phân phối số liệu.

## 10. Missing values và tham số missing

Document không có field hoặc field không có giá trị được lập chỉ mục thường bị metric aggregation bỏ qua. Đây là điểm quan trọng vì `avg`, `sum` và `count` có thể khác kết quả nếu nghiệp vụ xem missing là 0.

Một số metric aggregation hỗ trợ tham số `missing` để thay thế giá trị cho document không có field:

~~~json
{
  "size": 0,
  "aggs": {
    "average_discount_with_zero": {
      "avg": {
        "field": "discount",
        "missing": 0
      }
    }
  }
}
~~~

Với `missing: 0`, document không có `discount` được tính như có giá trị 0 trong aggregation này. Khi đó count và average thay đổi theo cách có ý nghĩa nghiệp vụ khác.

Ví dụ:

| Document | Discount |
| --- | ---: |
| A | 100 |
| B | Không có |
| C | 50 |

Không dùng `missing`:

\[
\mathrm{avg} = \frac{100 + 50}{2} = 75
\]

Dùng `missing: 0`:

\[
\mathrm{avg} = \frac{100 + 0 + 50}{3} = 50
\]

Không phải mọi field thiếu đều nên thay bằng 0. Ví dụ rating chưa được đánh giá khác với rating 0; giá chưa biết khác với giá miễn phí. Chọn `missing` theo định nghĩa dữ liệu, không chỉ để tránh null.

Nếu cần phân biệt document không có field với document có giá trị 0, hãy tính thêm một filter aggregation trên `exists` hoặc dùng metric/logic phù hợp để đo độ phủ dữ liệu.

## 11. Field nhiều giá trị và nested data

### 11.1. Numeric array

Một field numeric có thể chứa một giá trị hoặc một mảng:

~~~json
{
  "product_id": "p-1",
  "ratings": [4.0, 5.0, 4.5]
}
~~~

Metric aggregation làm việc trên các giá trị của field. Với `ratings` ở trên:

- `min` = 4.0.
- `max` = 5.0.
- `sum` = 13.5.
- `avg` = 4.5.
- `value_count` = 3.
- `stats.count` = 3.

Nếu mỗi document có nhiều giá trị, các metric sẽ có trọng số theo số giá trị, không phải mỗi document luôn có trọng số bằng nhau.

### 11.2. Nested field

Nếu dữ liệu được mapping là `nested`, các giá trị nằm trong nested documents. Để tổng hợp trên nested field, thường cần `nested` aggregation để chuyển phạm vi sang nested documents:

~~~json
{
  "size": 0,
  "aggs": {
    "items": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "average_item_price": {
          "avg": {
            "field": "items.price"
          }
        }
      }
    }
  }
}
~~~

Metric `average_item_price` được tính trên nested item values trong phạm vi `items`. Nếu field là object thông thường (không phải nested), cách lập chỉ mục và semantics khác; hãy kiểm tra mapping trước khi chọn aggregation.

## 12. Kết hợp nhiều metric trong một request

Một dashboard có thể cần giá thấp nhất, cao nhất, trung bình và tổng giá trị. Khai báo cùng lúc:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "price_min": {
      "min": {
        "field": "price"
      }
    },
    "price_max": {
      "max": {
        "field": "price"
      }
    },
    "price_sum": {
      "sum": {
        "field": "price"
      }
    },
    "price_avg": {
      "avg": {
        "field": "price"
      }
    },
    "price_count": {
      "value_count": {
        "field": "price"
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Mỗi aggregation có một tên do ứng dụng đặt. Response đặt kết quả dưới `aggregations` theo đúng các tên đó.

Không nhất thiết phải khai báo cả năm metric riêng và `stats` nếu cùng một field và `stats` đã cung cấp đủ kết quả. Ví dụ trên cố ý đặt cả hai để đối chiếu và giúp người học nhận ra `stats.count`, `stats.min`, `stats.max`, `stats.avg`, `stats.sum` tương ứng với các metric riêng.

## 13. Metric aggregation bên trong bucket aggregation

Metric có thể nằm bên trong bucket để tính số liệu theo từng nhóm. Ví dụ tính giá trung bình và cao nhất theo category:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        },
        "maximum_price": {
          "max": {
            "field": "price"
          }
        },
        "price_stats": {
          "stats": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

Response rút gọn:

~~~json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "audio",
          "doc_count": 12,
          "average_price": {
            "value": 1150000.0
          },
          "maximum_price": {
            "value": 2500000.0
          },
          "price_stats": {
            "count": 12,
            "min": 350000.0,
            "max": 2500000.0,
            "avg": 1150000.0,
            "sum": 13800000.0
          }
        }
      ]
    }
  }
}
~~~

Trong mỗi bucket:

- `doc_count` là số document thuộc bucket category.
- `average_price` là trung bình các giá trị `price` của bucket đó.
- `maximum_price` là giá cao nhất trong bucket.
- `price_stats` là thống kê của field trong bucket.

`doc_count` và `price_stats.count` có thể khác nhau nếu một số document không có `price` hoặc field có nhiều giá trị.

### 13.1. Metric trong filter bucket

Ví dụ tính tổng doanh thu riêng cho đơn đã thanh toán:

~~~json
{
  "size": 0,
  "aggs": {
    "paid_orders": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_amount"
          }
        },
        "order_amount_stats": {
          "stats": {
            "field": "total_amount"
          }
        }
      }
    }
  }
}
~~~

Filter bucket trả `doc_count` riêng và các metric con chỉ tính trên document trong bucket.

## 14. Đọc response và xử lý trong ứng dụng

Metric aggregation thường có response dạng:

~~~json
{
  "aggregations": {
    "minimum_price": {
      "value": 590000.0
    },
    "price_summary": {
      "count": 3,
      "min": 590000.0,
      "max": 1290000.0,
      "avg": 923333.3333333334,
      "sum": 2770000.0
    }
  }
}
~~~

Lưu ý khi xử lý:

- Đọc theo tên aggregation mà ứng dụng đã khai báo.
- Kiểm tra `value` có null trước khi chuyển sang kiểu primitive.
- Phân biệt `count` của metric với `doc_count` của bucket.
- Định dạng tiền tệ, phần trăm và đơn vị ở tầng ứng dụng.
- Không giả định `avg` có số chữ số thập phân cố định.
- Nếu query response có shard failure hoặc timeout, số liệu aggregation có thể không đại diện toàn bộ tập dữ liệu.

### 14.1. Java API Client

Ví dụ với Elasticsearch Java API Client, giả sử `client` đã được cấu hình:

~~~java
var response = client.search(s -> s
        .index("products")
        .size(0)
        .aggregations("price_stats", a -> a
            .stats(st -> st
                .field("price")
            )
        )
        .aggregations("price_count", a -> a
            .valueCount(vc -> vc
                .field("price")
            )
        ),
    ProductDoc.class
);

var stats = response.aggregations()
    .get("price_stats")
    .stats();

double min = stats.min();
double max = stats.max();
double avg = stats.avg();
double sum = stats.sum();
long count = stats.count();

var valueCount = response.aggregations()
    .get("price_count")
    .valueCount()
    .value();
~~~

Đoạn code minh họa API builder của Java API Client hiện đại; package/import và accessor cụ thể phụ thuộc phiên bản. Trong code production, kiểm tra aggregation key và kiểu variant trước khi gọi accessor, đồng thời xử lý response lỗi, timeout và shard failure.

Khi cần metric riêng:

~~~java
.aggregations("min_price", a -> a.min(m -> m.field("price")))
.aggregations("max_price", a -> a.max(m -> m.field("price")))
.aggregations("sum_price", a -> a.sum(s -> s.field("price")))
.aggregations("avg_price", a -> a.avg(v -> v.field("price")))
~~~

### 14.2. Spring Data Elasticsearch

Spring Data Elasticsearch cho phép xây native aggregation qua query abstraction và đọc kết quả từ `SearchHits`/aggregation container tùy phiên bản. Một ví dụ định hướng:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.term(t -> t
        .field("status")
        .value("active")
    ))
    .withAggregation("price_stats",
        Aggregation.of(a -> a.stats(s -> s.field("price")))
    )
    .withMaxResults(0)
    .build();

SearchHits<ProductDoc> hits =
    operations.search(query, ProductDoc.class);
~~~

Tên builder, overload và cách truy xuất aggregation result thay đổi giữa các phiên bản Spring Data Elasticsearch. Hãy đối chiếu phiên bản dependency của dự án và dùng aggregation container tương ứng; khi cần kiểm soát đầy đủ Elasticsearch response, có thể gọi Java API Client trực tiếp.

## 15. Lab: thống kê giá và rating sản phẩm

Ta tạo index thử nghiệm với giá, rating và discount:

~~~http
PUT /products-metrics-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "ratings": {
        "type": "float"
      },
      "discount": {
        "type": "long"
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
~~~

Thêm ba document:

~~~http
POST /products-metrics-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"name":"Tai nghe Bluetooth","category":"audio","status":"active","price":1290000,"ratings":[4.5,5.0],"discount":100000,"tags":["wireless","noise-canceling"]}
{"index":{"_id":"p-2"}}
{"name":"Tai nghe có dây","category":"audio","status":"active","price":890000,"ratings":[4.0],"tags":["wired"]}
{"index":{"_id":"p-3"}}
{"name":"Loa Bluetooth mini","category":"audio","status":"inactive","price":590000,"ratings":[],"discount":50000,"tags":["wireless"]}
~~~

### Bước 1. Tính min, max, sum và avg

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "min_price": {
      "min": {
        "field": "price"
      }
    },
    "max_price": {
      "max": {
        "field": "price"
      }
    },
    "total_price": {
      "sum": {
        "field": "price"
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
~~~

Kết quả kỳ vọng trên hai document active:

| Metric | Giá trị |
| --- | ---: |
| Min | 890.000 |
| Max | 1.290.000 |
| Sum | 2.180.000 |
| Avg | 1.090.000 |

### Bước 2. Đếm giá trị rating

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "rating_values": {
      "value_count": {
        "field": "ratings"
      }
    },
    "rating_stats": {
      "stats": {
        "field": "ratings"
      }
    }
  }
}
~~~

Kết quả kỳ vọng:

- `rating_values.value = 3`.
- `rating_stats.count = 3`.
- `rating_stats.min = 4.0`.
- `rating_stats.max = 5.0`.
- `rating_stats.sum = 13.5`.
- `rating_stats.avg = 4.5`.

Có hai document active nhưng có ba giá trị rating vì `p-1` chứa hai rating. Đây là điểm quan trọng để phân biệt value count với document count.

### Bước 3. Xử lý discount bị thiếu

Không thay missing:

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "discount_stats": {
      "stats": {
        "field": "discount"
      }
    }
  }
}
~~~

Chỉ `p-1` và `p-3` có discount; count là 2, sum là 150.000, avg là 75.000.

Nếu nghiệp vụ xác định discount thiếu tương đương 0:

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "discount_stats_with_zero": {
      "stats": {
        "field": "discount",
        "missing": 0
      }
    }
  }
}
~~~

Kết quả lúc này tính cả `p-2` như có discount bằng 0: count là 3, sum vẫn là 150.000, avg là 50.000. Hãy giải thích vì sao hai kết quả đều hợp lệ nhưng biểu diễn hai định nghĩa nghiệp vụ khác nhau.

### Bước 4. Tính metric theo category

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

Quan sát `doc_count` của bucket audio là 3, trong khi `price_stats.count` cũng là 3 vì mọi document đều có một giá. Nếu bỏ field `price` ở một document, hai con số sẽ khác nhau.

### Bước 5. Đối chiếu total hit với value_count

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "rating_value_count": {
      "value_count": {
        "field": "ratings"
      }
    }
  }
}
~~~

Kết quả:

- `hits.total.value = 2` document active.
- `rating_value_count.value = 3` rating values.

Giải thích vì sao không thể dùng `value_count` thay cho tổng document.

## 16. Hiệu năng và lưu ý vận hành

Metric aggregation thường hiệu quả khi field được mapping đúng và query scope được giới hạn phù hợp. Tuy vậy, tính toán trên tập document rất lớn vẫn tiêu thụ tài nguyên.

Các nguyên tắc:

- Dùng `size: 0` nếu không cần hits.
- Đặt query/filter để giới hạn tập document đúng nghiệp vụ.
- Dùng numeric field có doc values phù hợp.
- Tránh script runtime phức tạp nếu metric có thể tính từ field đã index.
- Không lặp nhiều aggregation giống nhau trên cùng field nếu `stats` đã đáp ứng.
- Hạn chế lồng metric dưới nhiều bucket cardinality cao.
- Đo latency và memory trên dữ liệu gần production.
- Xử lý shard failure/timeout trước khi công bố số liệu tổng hợp.

### 16.1. Metric aggregation và shard

Elasticsearch phân phối dữ liệu trên nhiều shard. Mỗi shard tính phần metric của mình, sau đó kết quả được reduce để tạo kết quả cuối cùng. Với `sum`, tổng được kết hợp từ các shard; với `min`/`max`, giá trị cực trị được chọn từ các kết quả shard; `avg` và `stats` cần kết hợp thông tin count/sum phù hợp.

Nếu một shard thất bại nhưng request cho phép partial results, aggregation response có thể không bao gồm dữ liệu của shard đó. Không được coi một con số partial là tổng đầy đủ của toàn index. Hãy kiểm tra `timed_out`, `_shards.failed` và `failures` trước khi dùng metric cho báo cáo quan trọng.

### 16.2. Floating-point và làm tròn

`avg`, `sum` và các kết quả metric có thể được biểu diễn dưới dạng floating-point. Số như 0.1 không phải lúc nào cũng có biểu diễn nhị phân hữu hạn; response có thể có nhiều chữ số thập phân hơn mong muốn.

Quy tắc thực hành:

- Giữ dữ liệu tiền ở đơn vị nhỏ nhất dạng integer nếu có thể.
- Chỉ làm tròn khi hiển thị hoặc ở ranh giới nghiệp vụ được xác định.
- Không dùng chuỗi đã định dạng (ví dụ `"1.290.000 đ"`) làm field numeric để aggregation.
- Không dùng `float` ở ứng dụng cho số tiền nếu `long`/`BigDecimal` phù hợp hơn.
- Kiểm tra chuyển đổi từ JSON number sang kiểu dữ liệu ứng dụng.

## 17. Lỗi thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng `avg` trên field `text` | Không thể tính trung bình số học đúng | Mapping field numeric |
| Bật `fielddata` trên text chỉ để aggregation | Tốn heap, vẫn sai ngữ nghĩa dữ liệu | Tạo field numeric/keyword đúng mục đích |
| Dùng `value_count` để đếm document | Đếm values, có thể nhiều hơn số document | Dùng `hits.total` hoặc bucket `doc_count` phù hợp |
| Coi `value_count` là distinct count | Giá trị trùng vẫn được đếm nhiều lần | Dùng `cardinality` nếu cần distinct estimate |
| Nghĩ missing bằng 0 | Average/sum bị diễn giải sai | Xác định chính sách missing rõ ràng |
| Quên field dạng mảng | Metric có trọng số theo từng value | Kiểm tra single-valued/multi-valued |
| Tính avg của mảng nhưng mong mỗi document một trọng số | Kết quả khác kỳ vọng | Mô hình hóa hoặc tổng hợp hai bước |
| Coi `stats.count` là số document | Count là số field values | So sánh với doc_count/hits.total |
| Lấy aggregation trên toàn index trong khi cần active | Số liệu gồm cả dữ liệu không phù hợp | Đặt query/filter scope |
| Quên `size: 0` | Response mang thêm hits không cần thiết | Chỉ trả aggregation nếu UI không cần document |
| Dùng `sum` cho tiền floating-point không kiểm soát | Có thể có sai số/làm tròn khó hiểu | Dùng integer minor units hoặc scaled_float |
| Bỏ qua shard failure | Công bố metric thiếu dữ liệu như đầy đủ | Kiểm tra metadata response |
| Lồng metric dưới bucket quá lớn | Tăng bucket và chi phí reduce | Giới hạn bucket/cardinality |

## 18. Bài tập tự kiểm tra

1. Với ba giá trị price là 100, 200 và 500, hãy tính min, max, sum, avg và stats.
2. Phân biệt `value_count`, `hits.total` và `doc_count`.
3. Một document có `ratings: [4, 5]`, document khác có `ratings: [3]`. `value_count` và `avg` cho kết quả gì?
4. Vì sao `avg` bỏ qua document không có field? Khi nào `missing: 0` làm kết quả đúng hơn?
5. Khi nào nên dùng `stats` thay vì năm metric aggregation riêng?
6. Một field tiền được mapping `keyword`. Vì sao `sum`/`avg` không phải phép tính phù hợp? Cần thay đổi data model thế nào?
7. Vì sao `stats.count` có thể khác `doc_count` của bucket?
8. Làm thế nào để tính giá trung bình chỉ cho sản phẩm active và còn hàng?
9. Viết request có hai filter bucket: đơn đã thanh toán và đơn bị hủy; mỗi bucket có `sum` và `avg` trên `total_amount`.
10. Nếu một shard thất bại khi tính `sum`, ứng dụng có nên công bố con số đó như tổng doanh thu toàn hệ thống không? Giải thích.
11. Với nested field `items.price`, cần aggregation nào trước khi gọi `avg`?
12. Nêu cách lưu và định dạng tiền để hạn chế sai số khi tính tổng và trung bình.

## 19. Tổng kết

`min`, `max`, `sum`, `avg`, `value_count` và `stats` là các metric aggregation nền tảng để tính toán trên field values của document phù hợp. `min`/`max` tìm cực trị; `sum` cộng giá trị; `avg` tính trung bình trên các giá trị hiện có; `value_count` đếm số values; `stats` trả count, min, max, avg và sum cùng lúc.

Để có kết quả đúng, hãy xác định query scope, mapping numeric/keyword, doc values, giá trị thiếu, field nhiều giá trị và nested path. Đặc biệt, đừng nhầm số field values với số document hoặc số giá trị distinct. Với dashboard và báo cáo, hãy dùng `size: 0`, giới hạn bucket, kiểm tra shard failures và định dạng số ở tầng ứng dụng.

Khi hiểu rõ cách metric aggregation đọc và kết hợp field values, bạn có thể xây dựng dashboard giá, doanh thu, rating và thống kê vận hành ngay trong Elasticsearch, đồng thời tích hợp kết quả có kiểm soát qua Java API Client hoặc Spring Data Elasticsearch.

### Tài liệu tham khảo

- [Elasticsearch – Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch – Min aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-min-aggregation)
- [Elasticsearch – Max aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-max-aggregation)
- [Elasticsearch – Sum aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-sum-aggregation)
- [Elasticsearch – Average aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-avg-aggregation)
- [Elasticsearch – Value count aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-valuecount-aggregation)
- [Elasticsearch – Stats aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-stats-aggregation)
- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch – Numeric field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number)
- [Spring Data Elasticsearch – Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
