# Range, date_range, histogram và date_histogram trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Aggregation cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch không chỉ tìm document bằng Query DSL mà còn tổng hợp dữ liệu để tạo báo cáo, facet, thống kê và biểu đồ. Bốn bucket aggregation thường gặp là **`range`**, **`date_range`**, **`histogram`** và **`date_histogram`**.

Chúng chia tập document thành các nhóm dựa trên khoảng giá trị hoặc mốc thời gian:

- `range`: nhóm các giá trị số theo các khoảng do ứng dụng định nghĩa, ví dụ giá thấp, trung bình và cao.
- `date_range`: nhóm ngày tháng vào các khoảng lịch, ví dụ trước tháng 11, trong tháng 11 và sau tháng 11.
- `histogram`: tạo các bucket số có độ rộng đều, ví dụ mỗi 500.000 đồng.
- `date_histogram`: nhóm thời gian theo ngày, tuần, tháng hoặc khoảng thời gian cố định như mỗi 15 phút.

Sau bài học, bạn có thể:

1. Phân biệt bucket aggregation với metric aggregation.
2. Hiểu quy ước biên `from` inclusive và `to` exclusive.
3. Thiết kế range theo các ngưỡng nghiệp vụ và đọc `doc_count`.
4. Chọn `histogram` cho số và điều chỉnh `interval`, `offset`, `min_doc_count`.
5. Chọn `date_histogram` với `calendar_interval` hoặc `fixed_interval`.
6. Kiểm soát múi giờ, thời điểm bắt đầu ngày và khoảng thời gian hiển thị.
7. Dùng `extended_bounds`, `hard_bounds`, `missing` và `keyed` đúng mục đích.
8. Lồng metric/sub-aggregation để tính tổng, trung bình và phân nhóm trong từng bucket.
9. Phân biệt filter ảnh hưởng aggregation với `post_filter` chỉ lọc hits.
10. Tích hợp aggregation vào ứng dụng Java/Spring và đánh giá hiệu năng.

> **Nguyên tắc:** Bucket aggregation chia document thành nhóm; metric aggregation tính giá trị trên document hoặc bucket. Hãy chọn loại bucket theo ý nghĩa dữ liệu: khoảng nghiệp vụ dùng `range`/`date_range`, phân bố đều dùng `histogram`/`date_histogram`.

## 2. Bucket aggregation và metric aggregation

Aggregation được khai báo trong phần `aggs` hoặc `aggregations` của Search API. Query ở cấp trên xác định tập document đầu vào; aggregation xử lý tập document phù hợp với query đó.

Ví dụ tổng số đơn hàng và giá trung bình:

~~~http
GET /sales/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "average_order_value": {
      "avg": {
        "field": "total_minor"
      }
    },
    "total_revenue": {
      "sum": {
        "field": "total_minor"
      }
    }
  }
}
~~~

`avg` và `sum` là metric aggregation: mỗi aggregation trả về một giá trị thống kê. Các bucket aggregation lại trả về tập bucket có `key`, `doc_count` và có thể chứa aggregation con.

### 2.1. Bucket và metric có thể lồng nhau

Ví dụ nhóm đơn theo khoảng giá trị rồi tính doanh thu trung bình trong từng khoảng:

~~~http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "order_value_bands": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "average_value": {
          "avg": {
            "field": "total_minor"
          }
        }
      }
    }
  }
}
~~~

Mỗi bucket cho biết có bao nhiêu document thuộc nhóm đó và giá trị trung bình của field `total_minor` trong nhóm.

### 2.2. `doc_count` đếm document, không tự động đếm số lượng nghiệp vụ

Nếu mỗi document là một đơn hàng, `doc_count` là số đơn hàng. Nếu document chứa `quantity: 5`, `doc_count` vẫn chỉ tăng 1 cho document đó. Muốn tính tổng số sản phẩm, thêm metric `sum` trên field quantity.

Tương tự, nếu document là một khách hàng, `doc_count` là số document khách hàng trong bucket; không mặc định là số giao dịch hoặc số sự kiện.

## 3. Chuẩn bị index thực hành

Ta dùng dữ liệu đơn hàng để minh họa khoảng giá trị, phân bố doanh thu và doanh số theo thời gian.

### 3.1. Tạo mapping

~~~http
PUT /sales-aggregation-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_minor": { "type": "long" },
      "quantity": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

`total_minor` lưu tiền bằng số nguyên theo đơn vị nhỏ nhất đã thống nhất trong hợp đồng dữ liệu. Cách lưu này tránh sai số floating point khi tính toán tiền. `created_at` dùng `date` để hỗ trợ date range và date histogram.

`number_of_replicas: 0` chỉ để lab chạy thuận tiện trên một data node. Production cần chọn replica theo yêu cầu availability và capacity.

### 3.2. Nạp dữ liệu mẫu

~~~http
PUT /sales-aggregation-lab/_doc/O001?refresh=wait_for
{
  "order_id": "O001",
  "customer_id": "C001",
  "category": "audio",
  "status": "completed",
  "total_minor": 350000,
  "quantity": 1,
  "created_at": "2026-11-01T02:15:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O002?refresh=wait_for
{
  "order_id": "O002",
  "customer_id": "C002",
  "category": "audio",
  "status": "completed",
  "total_minor": 1250000,
  "quantity": 2,
  "created_at": "2026-11-01T10:30:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O003?refresh=wait_for
{
  "order_id": "O003",
  "customer_id": "C003",
  "category": "computer",
  "status": "completed",
  "total_minor": 4200000,
  "quantity": 1,
  "created_at": "2026-11-03T04:45:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O004?refresh=wait_for
{
  "order_id": "O004",
  "customer_id": "C001",
  "category": "audio",
  "status": "pending",
  "total_minor": 790000,
  "quantity": 3,
  "created_at": "2026-11-05T15:00:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O005?refresh=wait_for
{
  "order_id": "O005",
  "customer_id": "C004",
  "category": "computer",
  "status": "completed",
  "total_minor": 2100000,
  "quantity": 1,
  "created_at": "2026-11-08T17:20:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O006?refresh=wait_for
{
  "order_id": "O006",
  "customer_id": "C005",
  "category": "audio",
  "status": "completed",
  "total_minor": 1250000,
  "quantity": 1,
  "created_at": "2026-11-15T03:10:00Z"
}
~~~

Các timestamp trong ví dụ được lưu theo UTC (`Z`). Khi báo cáo theo ngày tại Việt Nam, ta sẽ chỉ định `time_zone: "Asia/Ho_Chi_Minh"` trong date histogram.

## 4. `range` aggregation: nhóm theo khoảng số nghiệp vụ

`range` aggregation tạo các bucket từ các khoảng do người viết query định nghĩa. Nó phù hợp với các ngưỡng có ý nghĩa nghiệp vụ như phân khúc giá, tuổi, điểm, số lượng hoặc thời gian dạng số.

Ví dụ chia đơn hàng theo giá trị:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_ranges": {
      "range": {
        "field": "total_minor",
        "keyed": true,
        "ranges": [
          { "key": "under_500k", "to": 500000 },
          { "key": "500k_to_2m", "from": 500000, "to": 2000000 },
          { "key": "2m_and_more", "from": 2000000 }
        ]
      }
    }
  }
}
~~~

### 4.1. Quy ước biên của range

`from` được tính vào bucket, còn `to` không được tính. Có thể diễn đạt khoảng như sau:

\[
[from,\ to)
\]

Với ba khoảng ở trên:

| Bucket | Điều kiện | Giá trị biên |
|---|---|---|
| `under_500k` | `total_minor < 500000` | 500000 không thuộc bucket |
| `500k_to_2m` | `500000 <= total_minor < 2000000` | 500000 thuộc bucket |
| `2m_and_more` | `total_minor >= 2000000` | 2000000 thuộc bucket |

Các khoảng liền kề không bị trùng ở biên nếu dùng `to` của bucket trước và `from` của bucket sau cùng một giá trị.

### 4.2. Khoảng có thể chồng lấn hoặc có khoảng trống

Elasticsearch không bắt buộc ranges phải tạo thành một phân hoạch liên tục. Ví dụ:

~~~json
{
  "ranges": [
    { "key": "below_1m", "to": 1000000 },
    { "key": "above_500k", "from": 500000 }
  ]
}
~~~

Một document có giá trị 700.000 sẽ thuộc cả hai bucket. Đây là hành vi hợp lệ nếu muốn các phân khúc chồng lấn, nhưng tổng `doc_count` của bucket khi đó có thể lớn hơn số document duy nhất.

Nếu các khoảng không phủ kín miền dữ liệu, document nằm ngoài tất cả range sẽ không thuộc bucket nào. Hãy xác định rõ khoảng trống có chủ đích hay do bỏ sót ngưỡng.

### 4.3. Dùng key tự đặt và `keyed`

Khi `keyed: true`, response trả bucket dưới dạng object được đánh chỉ mục theo key:

~~~json
{
  "aggregations": {
    "order_value_ranges": {
      "buckets": {
        "under_500k": {
          "key": "under_500k",
          "to": 500000.0,
          "doc_count": 1
        },
        "500k_to_2m": {
          "key": "500k_to_2m",
          "from": 500000.0,
          "to": 2000000.0,
          "doc_count": 3
        },
        "2m_and_more": {
          "key": "2m_and_more",
          "from": 2000000.0,
          "doc_count": 2
        }
      }
    }
  }
}
~~~

Số liệu response trên chỉ để minh họa hình dạng; hãy chạy query trên dataset lab để nhận kết quả thực. Nếu bỏ `keyed`, `buckets` thường là một mảng. Key tùy chỉnh giúp ứng dụng ánh xạ bucket theo tên nghiệp vụ ổn định thay vì dựa vào vị trí phần tử.

### 4.4. Lồng metric trong từng range

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "order_value_ranges": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "average_order": {
          "avg": {
            "field": "total_minor"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        }
      }
    }
  }
}
~~~

Ở đây query cấp trên chỉ đưa đơn completed vào aggregation. Trong từng bucket, ta tính tổng doanh thu, giá trị đơn trung bình và tổng số đơn vị hàng hóa.

## 5. `date_range` aggregation: nhóm theo khoảng ngày

`date_range` tương tự `range`, nhưng dùng field kiểu `date` và nhận giá trị ngày/giờ hoặc date math. Nó phù hợp với báo cáo theo giai đoạn nghiệp vụ như tuần trước, tháng này, quý hiện tại hoặc thời gian trước/sau một mốc.

Ví dụ:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "sales_periods": {
      "date_range": {
        "field": "created_at",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd",
        "keyed": true,
        "ranges": [
          {
            "key": "before_november",
            "to": "2026-11-01"
          },
          {
            "key": "november",
            "from": "2026-11-01",
            "to": "2026-12-01"
          },
          {
            "key": "december_onward",
            "from": "2026-12-01"
          }
        ]
      }
    }
  }
}
~~~

### 5.1. Biên và múi giờ

`date_range` dùng cùng quy ước `from` inclusive, `to` exclusive. Với múi giờ `Asia/Ho_Chi_Minh`, mốc `"2026-11-01"` được hiểu theo ngày địa phương trong timezone đã chỉ định, không phải mặc định là nửa đêm UTC.

Nếu ứng dụng lưu timestamp UTC nhưng báo cáo theo ngày địa phương, hãy chỉ định timezone rõ ràng để các mốc ngày có ý nghĩa thống nhất với nghiệp vụ. Không tự cộng/trừ giờ vào mọi timestamp ở tầng ứng dụng rồi lại cấu hình timezone lần nữa, vì có thể làm lệch biên.

### 5.2. Date math

Các giá trị date có thể sử dụng date math trong nhiều ngữ cảnh, ví dụ `now-7d/d` hoặc `now/d`. Date math cần được đánh giá theo thời điểm thực thi query và timezone/rounding tương ứng.

Ví dụ lấy khoảng từ đầu ngày cách đây 7 ngày đến đầu ngày hiện tại:

~~~json
{
  "date_range": {
    "field": "created_at",
    "time_zone": "Asia/Ho_Chi_Minh",
    "ranges": [
      {
        "key": "last_7_local_days",
        "from": "now-7d/d",
        "to": "now/d"
      }
    ]
  }
}
~~~

Khoảng này không bao gồm ngày hiện tại vì `to` là exclusive. Nếu yêu cầu nghiệp vụ là “7 ngày gần nhất tính tới thời điểm hiện tại”, có thể dùng `to: "now"` thay vì `now/d`. Hãy mô tả chính xác định nghĩa thời gian cho dashboard và báo cáo.

### 5.3. Lồng metric theo giai đoạn

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "periods": {
      "date_range": {
        "field": "created_at",
        "time_zone": "Asia/Ho_Chi_Minh",
        "ranges": [
          { "key": "early_november", "from": "2026-11-01", "to": "2026-11-08" },
          { "key": "late_november", "from": "2026-11-08", "to": "2026-12-01" }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "orders": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

`doc_count` đếm document trong bucket; `value_count` đếm số giá trị của field. Với `order_id` luôn có một giá trị trên mỗi document đơn hàng, hai số thường trùng nhau; nếu field có thể thiếu hoặc có nhiều giá trị, chúng có thể khác.

## 6. `histogram` aggregation: bucket số có khoảng đều

Khác `range`, histogram tạo bucket với cùng một độ rộng `interval`. Nó phù hợp để quan sát phân bố số liệu, ví dụ phân bố giá trị đơn hàng, số lượng sản phẩm, latency hoặc kích thước document.

Ví dụ mỗi bucket có độ rộng 500.000 đơn vị tiền:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "min_doc_count": 0
      }
    }
  }
}
~~~

### 6.1. Cách xác định bucket key

Với `interval = 500000` và `offset = 0`, bucket key được căn theo bội số của interval. Về trực giác:

- Bucket key `0` bao phủ các giá trị từ 0 đến dưới 500.000.
- Bucket key `500000` bao phủ từ 500.000 đến dưới 1.000.000.
- Bucket key `1000000` bao phủ từ 1.000.000 đến dưới 1.500.000.

Giá trị tại đúng biên thuộc bucket bắt đầu ở biên đó. Bucket key là mốc bắt đầu, không phải giá trị trung bình của bucket.

Công thức khái quát:

\[
key = \left\lfloor \frac{value - offset}{interval} \right\rfloor
\times interval + offset
\]

### 6.2. `interval`

`interval` phải là số dương. Chọn interval theo ý nghĩa báo cáo:

- Giá trị đơn hàng: 500.000 hoặc 1.000.000 đơn vị tiền nhỏ nhất.
- Latency: 10 hoặc 50 milliseconds.
- Điểm đánh giá: 1 điểm.
- Dung lượng: 1 MiB hoặc 100 MiB sau khi chuẩn hóa đơn vị.

Interval quá nhỏ có thể tạo rất nhiều bucket; interval quá lớn làm mất chi tiết phân bố. Hãy cân bằng độ phân giải của biểu đồ với khả năng đọc và chi phí tính toán.

### 6.3. `offset`: dịch mốc bắt đầu bucket

`offset` dịch các ranh giới bucket. Ví dụ:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "shifted_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "offset": 250000
      }
    }
  }
}
~~~

Với interval 500.000 và offset 250.000, các bucket được căn tại 250.000, 750.000, 1.250.000, ... Giá trị offset phải được chọn theo đơn vị của field và quy tắc báo cáo. Không nhầm `offset` với điều kiện lọc hoặc với việc thay đổi giá trị gốc.

### 6.4. `min_doc_count` và bucket rỗng

`min_doc_count` xác định số document tối thiểu để một bucket được trả về. Với `min_doc_count: 0`, histogram có thể hiển thị bucket rỗng nằm giữa các bucket có dữ liệu.

Tuy nhiên, chỉ đặt `min_doc_count: 0` không nhất thiết tạo các bucket ngoài miền giá trị quan sát được. Để mở rộng miền hiển thị, dùng `extended_bounds`.

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "min_doc_count": 0,
        "extended_bounds": {
          "min": 0,
          "max": 5000000
        }
      }
    }
  }
}
~~~

`extended_bounds` yêu cầu tạo các bucket trong phạm vi hiển thị được khai báo, kể cả khi không có document ở một số bucket. Nó không lọc document đầu vào và không làm thay đổi kết quả query. Nếu muốn chỉ phân tích đơn hàng từ 0 đến 5.000.000, hãy thêm `range` query/filter tương ứng ở cấp trên.

## 7. `date_histogram` aggregation: nhóm theo trục thời gian

`date_histogram` là lựa chọn phổ biến để xây dựng biểu đồ theo thời gian. Nó tạo bucket theo ngày, tuần, tháng, giờ hoặc một khoảng thời gian cố định.

Ví dụ đếm đơn hàng theo ngày địa phương:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd",
        "min_doc_count": 0
      }
    }
  }
}
~~~

Response có thể chứa `key` dạng epoch milliseconds và `key_as_string` theo format đã chọn. `doc_count` là số document có timestamp rơi vào bucket đó.

### 7.1. `calendar_interval` và `fixed_interval`

Đây là lựa chọn quan trọng nhất của date histogram.

| Thuộc tính | `calendar_interval` | `fixed_interval` |
|---|---|---|
| Ý nghĩa | Đơn vị lịch | Khoảng thời gian cố định |
| Ví dụ | `day`, `week`, `month`, `quarter`, `year` | `15m`, `1h`, `24h`, `7d` |
| Ranh giới | Theo lịch và timezone | Theo duration cố định |
| Tháng | Theo độ dài tháng thực tế | Không dùng fixed interval theo tháng |
| Ngày ở timezone có DST | Có thể dài 23 hoặc 25 giờ | `24h` luôn là 24 giờ |
| Phù hợp | Báo cáo theo ngày/tháng lịch | Telemetry, cửa sổ thời gian đều |

Chỉ khai báo một trong hai tham số `calendar_interval` hoặc `fixed_interval` trong cùng date histogram.

Dùng `calendar_interval: "month"` khi báo cáo doanh thu từng tháng. Dùng `fixed_interval: "30d"` nếu thật sự cần cửa sổ duration 30 ngày. Hai cách không tương đương: tháng lịch có thể có 28, 29, 30 hoặc 31 ngày.

Với timezone có daylight saving time, một ngày lịch có thể dài 23 hoặc 25 giờ. `calendar_interval: "day"` theo timezone sẽ đi theo ranh giới ngày địa phương; `fixed_interval: "24h"` vẫn là duration 24 giờ.

### 7.2. Ví dụ theo tháng

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "revenue_per_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "orders": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

Mỗi bucket đại diện một tháng lịch theo timezone đã chọn. Metric `revenue` tính tổng tiền và `orders` đếm giá trị order ID trong tháng.

### 7.3. Ví dụ theo giờ cố định

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "orders_per_15_minutes": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "15m",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

Dùng fixed interval cho telemetry hoặc biểu đồ cần các cửa sổ duration đều nhau như mỗi 15 phút, mỗi giờ hoặc mỗi 24 giờ.

## 8. Múi giờ và `offset` trong date histogram

### 8.1. `time_zone`

Timestamp trong Elasticsearch thường được lưu và xử lý dưới dạng UTC. Báo cáo theo ngày địa phương cần chỉ định timezone ở aggregation:

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "day",
    "time_zone": "Asia/Ho_Chi_Minh"
  }
}
~~~

Nếu bỏ `time_zone`, bucket được căn theo UTC. Điều đó có thể khiến đơn hàng lúc 01:00 ngày 2/11 tại Việt Nam được tính vào ngày 1/11 UTC, không đúng cách báo cáo mà người dùng địa phương mong đợi.

Timezone cũng ảnh hưởng việc làm tròn ngày/tuần/tháng. Nên dùng tên IANA như `Asia/Ho_Chi_Minh` khi có thể để biểu đạt quy tắc timezone rõ ràng.

### 8.2. `offset`: ngày nghiệp vụ bắt đầu lúc khác nửa đêm

Một cửa hàng có thể định nghĩa ngày kinh doanh từ 06:00 sáng đến 05:59 sáng hôm sau. Có thể dịch ranh giới bucket bằng `offset`:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "business_day_sales": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

Offset được áp dụng vào ranh giới bucket sau khi xử lý timezone. Hãy kiểm thử các timestamp ngay trước và sau giờ cắt ngày để xác nhận cách phân nhóm phù hợp nghiệp vụ.

### 8.3. `extended_bounds` và `hard_bounds`

Với dashboard, đôi khi cần hiển thị cả ngày không có đơn hàng:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-10"
        }
      }
    }
  }
}
~~~

- `min_doc_count: 0` cho phép trả bucket rỗng.
- `extended_bounds` mở rộng phạm vi bucket hiển thị đến mốc min/max ngay cả khi không có document ở những mốc đó.
- `hard_bounds` có thể dùng để giới hạn các bucket được tạo trong một miền cứng, tránh tạo bucket ngoài khoảng quan tâm khi dữ liệu có timestamp xa bất thường.

`extended_bounds` không phải query filter. Nếu muốn loại document ngoài khoảng thời gian, hãy đặt `range` query/filter ở cấp trên. Chỉ dùng `hard_bounds` khi muốn giới hạn miền bucket; kiểm tra hỗ trợ và semantics của phiên bản Elasticsearch đang chạy trước khi đưa vào production.

## 9. So sánh bốn loại aggregation

| Loại | Field điển hình | Cách tạo bucket | Trường hợp dùng |
|---|---|---|---|
| `range` | Numeric | Khoảng tùy ý do ứng dụng định nghĩa | Phân khúc giá, điểm, tuổi |
| `date_range` | Date | Khoảng thời gian tùy ý | Giai đoạn chiến dịch, kỳ báo cáo |
| `histogram` | Numeric | Khoảng đều theo interval | Phân bố giá, latency, kích thước |
| `date_histogram` | Date | Bucket theo lịch hoặc duration cố định | Biểu đồ ngày, tuần, tháng, giờ |

Câu hỏi chọn nhanh:

- Có ngưỡng nghiệp vụ không đều? Chọn `range`/`date_range`.
- Cần biểu đồ phân bố số theo các khoảng bằng nhau? Chọn `histogram`.
- Cần chuỗi thời gian theo lịch hoặc duration? Chọn `date_histogram`.

Không dùng `date_range` để thay thế date histogram nếu cần tạo hàng loạt bucket thời gian đều nhau. Ngược lại, không dùng date histogram khi nghiệp vụ có những giai đoạn tùy ý không đều như trước chiến dịch, trong chiến dịch và sau chiến dịch.

## 10. Filter query, aggregation scope và `post_filter`

Aggregation ở cấp Search API xử lý document phù hợp với query cấp trên. Ví dụ:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "completed" } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

Query filter `status=completed` và `category=audio` giới hạn cả hits lẫn document được aggregation xử lý. `size: 10` chỉ giới hạn số hit trả về, không giới hạn aggregation chỉ xử lý 10 document đó.

### 10.1. `post_filter` chỉ lọc hits sau aggregation

Với giao diện faceted search, có lúc muốn aggregation tính facet trên tập kết quả rộng hơn, trong khi hits chỉ hiển thị category người dùng đã chọn.

~~~http
GET /sales-aggregation-lab/_search
{
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

Aggregation `categories` được tính trên các đơn completed trước `post_filter`. Hits cuối cùng mới bị giới hạn category audio. Nếu đưa category vào `query.bool.filter`, aggregation cũng chỉ thấy audio.

Không dùng `post_filter` để thực hiện authorization. Nếu aggregation hiển thị số liệu ngoài phạm vi quyền, việc chỉ lọc hits không bảo vệ được dữ liệu tổng hợp.

### 10.2. `size: 0` khi chỉ cần aggregation

Nếu endpoint chỉ trả báo cáo, đặt `size: 0` để không lấy danh sách hits không cần thiết. Aggregation vẫn được tính trên toàn bộ document phù hợp với query, không phải trên số hit response.

## 11. Missing values, key và thứ tự bucket

### 11.1. Document thiếu field

Document không có giá trị ở field dùng cho aggregation thường không được đưa vào bucket dựa trên field đó. Có thể dùng tham số `missing` để thay giá trị mặc định:

~~~json
{
  "histogram": {
    "field": "quantity",
    "interval": 5,
    "missing": 0
  }
}
~~~

Cẩn trọng với `missing: 0`: giá trị thay thế có thể làm thay đổi thống kê và gộp document thiếu dữ liệu vào bucket zero. Chỉ dùng nếu nghiệp vụ xác nhận “không có giá trị” có thể được hiểu là 0. Nếu thiếu khác với 0, nên theo dõi riêng bằng `missing` aggregation hoặc filter/exists phù hợp.

### 11.2. `keyed`

`keyed: true` trả bucket dưới dạng object theo key thay vì array. Dùng key tự đặt cho range/date_range khi cần tên nghiệp vụ ổn định. Với histogram/date_histogram, key thường là giá trị bucket (ví dụ epoch millis cho date histogram), còn `key_as_string` cung cấp biểu diễn đã format.

### 11.3. Thứ tự bucket

Với `range` và `date_range`, bucket được trả theo thứ tự các khoảng đã khai báo trong mảng `ranges`; hãy khai báo khoảng theo đúng thứ tự muốn hiển thị. Với `histogram` và `date_histogram`, bucket thường được trả theo key số hoặc thời gian tăng dần.

Nếu ứng dụng cần sắp xếp lại các nhóm theo `doc_count` hoặc metric, có thể xử lý thứ tự ở tầng ứng dụng sau khi nhận số bucket nhỏ. Với pipeline aggregation như `bucket_sort`, kiểm tra loại parent aggregation và semantics của phiên bản trước khi dùng; đừng thêm thuộc tính `order` vào một bucket aggregation nếu API của loại đó không hỗ trợ.

## 12. Kết hợp nhiều cấp bucket và metric

Aggregation có thể lồng nhiều tầng. Ví dụ nhóm doanh thu theo tháng, rồi theo category, sau đó tính tổng tiền và số đơn:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "months": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "total_minor"
              }
            },
            "average_order_value": {
              "avg": {
                "field": "total_minor"
              }
            }
          }
        }
      }
    }
  }
}
~~~

Cấu trúc kết quả có dạng:

~~~text
months
  ├── 2026-11
  │     ├── audio
  │     │     ├── doc_count
  │     │     ├── revenue
  │     │     └── average_order_value
  │     └── computer
  │           ├── doc_count
  │           ├── revenue
  │           └── average_order_value
  └── ...
~~~

Mỗi tầng có `doc_count` riêng. Ở tầng category, `doc_count` là số document thuộc category trong tháng đó. `revenue` và `average_order_value` được tính trên chính tập document của bucket category đó.

Nếu cần nhiều bucket ở cardinality rất cao, cân nhắc composite aggregation để paginate qua bucket thay vì đặt `terms.size` cực lớn. `terms` phù hợp top buckets; composite phù hợp duyệt bucket theo trang có `after_key`.

## 13. Kiểm tra và diễn giải kết quả

### 13.1. Chạy thử một query đầy đủ

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "value_ranges": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        }
      }
    },
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-20"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        }
      }
    }
  }
}
~~~

Query này trả hai nhóm tổng hợp độc lập trên cùng tập đơn completed:

- `value_ranges`: phân khúc theo giá trị đơn hàng.
- `daily_orders`: phân bố theo ngày địa phương, có bucket rỗng trong miền hiển thị.

### 13.2. Đọc response

Khi kiểm tra response, chú ý:

- `aggregations.<name>.buckets`: danh sách hoặc object bucket.
- `key`: khóa bucket.
- `key_as_string`: biểu diễn ngày đã format, nếu có.
- `from`/`to`: biên range được trả về khi áp dụng.
- `doc_count`: số document thuộc bucket.
- `value`: kết quả metric như `sum`, `avg`, `min`, `max`.
- `value_as_string`: biểu diễn format của metric nếu cấu hình.
- Bucket có `doc_count: 0`: không có document nhưng được trả do cấu hình empty bucket/bounds.

Không diễn giải `doc_count` là tổng tiền. Muốn tổng tiền phải dùng `sum` trên field tiền; muốn giá trị trung bình dùng `avg`.

### 13.3. Kiểm tra mốc thời gian sát biên

Để phát hiện lỗi timezone và offset, tạo các document ở các thời điểm:

- Ngay trước nửa đêm UTC.
- Ngay sau nửa đêm UTC.
- Ngay trước nửa đêm tại `Asia/Ho_Chi_Minh`.
- Ngay sau giờ bắt đầu ngày nghiệp vụ (ví dụ 06:00).
- Đúng mốc `from` và đúng mốc `to`.

Kiểm tra chúng rơi vào bucket nào. Một sai lệch timezone có thể làm doanh thu chuyển sang ngày hoặc tháng khác dù tổng doanh thu không đổi.

## 14. Java và Spring Boot

### 14.1. Tạo request aggregation bằng Java và Jackson

Khi cần giữ JSON Query DSL rõ ràng và tránh phụ thuộc vào overload builder thay đổi giữa các phiên bản client, có thể xây dựng request body bằng `Map` rồi serialize bằng Jackson. Ví dụ dùng Java 17 và Java HttpClient:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

public class SalesAggregationClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final String baseUrl;
    private final String apiKey;

    public SalesAggregationClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
    }

    public String loadPriceRanges() throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "aggs", Map.of(
                "order_value_ranges", Map.of(
                    "range", Map.of(
                        "field", "total_minor",
                        "keyed", true,
                        "ranges", List.of(
                            Map.of("key", "under_500k", "to", 500000),
                            Map.of(
                                "key", "500k_to_2m",
                                "from", 500000,
                                "to", 2000000
                            ),
                            Map.of("key", "2m_and_more", "from", 2000000)
                        )
                    )
                )
            )
        );

        String json = objectMapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/sales-aggregation-lab/_search"))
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
                "Aggregation request failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Jackson chịu trách nhiệm serialize chuỗi, số và object thành JSON hợp lệ. Production cần cấu hình TLS, timeout, credential từ secret manager, xử lý lỗi, metrics và giới hạn quyền đọc index.

### 14.2. Đọc bucket từ response

Có thể parse response bằng Jackson `JsonNode`:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("order_value_ranges")
    .path("buckets");

JsonNode medium = buckets.path("500k_to_2m");
long orderCount = medium.path("doc_count").asLong();
~~~

Với `keyed: true`, `buckets` là object nên có thể truy cập theo key. Nếu bỏ `keyed`, buckets là array và cần duyệt phần tử hoặc ánh xạ theo `key`.

Đối với `date_histogram`, đọc `key_as_string` để hiển thị ngày và `doc_count`/metric để vẽ biểu đồ. Không tự format epoch millis bằng timezone mặc định của server; dùng timezone nghiệp vụ đã thống nhất.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ aggregation thông qua `NativeQuery` và `ElasticsearchOperations`. Cấu trúc tổng quát:

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;

NativeQuery query = NativeQuery.builder()
    .withMaxResults(0)
    .withQuery(q -> q
        .term(t -> t
            .field("status")
            .value(FieldValue.of("completed"))
        )
    )
    .withAggregation(
        "orders_per_day",
        Aggregation.of(a -> a
            .dateHistogram(h -> h
                .field("created_at")
                .calendarInterval(CalendarInterval.Day)
                .timeZone("Asia/Ho_Chi_Minh")
            )
        )
    )
    .build();

SearchHits<OrderDocument> result =
    operations.search(query, OrderDocument.class);
~~~

Đây là cấu trúc minh họa theo Java API của Spring Data/Elasticsearch client; tên builder, enum interval và cách lấy aggregation response có thể khác theo phiên bản. Kiểm tra dependency thực tế và tài liệu đúng version trước khi sao chép vào dự án. Nếu cần kiểm soát đầy đủ aggregation DSL hoặc response bucket, có thể dùng Elasticsearch Java API Client trực tiếp.

## 15. Hiệu năng và vận hành aggregation

Aggregation xử lý tập document phù hợp với query, không chỉ các hit được trả trong `size`. Vì vậy, `size: 0` giảm payload hits nhưng không làm aggregation miễn phí.

### 15.1. Chọn field có mapping phù hợp

- Dùng `keyword` cho category, status, brand và mã cần nhóm chính xác.
- Dùng numeric field cho range/histogram.
- Dùng `date` cho date_range/date_histogram.
- Không chạy aggregation trực tiếp trên `text` nếu mục tiêu là nhóm giá trị nguyên văn; dùng subfield `keyword` thích hợp.

Doc values hỗ trợ truy cập dữ liệu cho nhiều aggregation. Field mapping sai có thể khiến aggregation không hoạt động hoặc buộc ứng dụng phải sửa lại schema/index.

### 15.2. Giữ số bucket trong giới hạn hợp lý

- Histogram interval quá nhỏ tạo nhiều bucket.
- Date histogram theo giây trên khoảng nhiều năm có thể tạo số bucket rất lớn.
- Lồng nhiều tầng bucket có thể làm số bucket tăng theo cấp số nhân.
- `terms.size` lớn hoặc cardinality cao có thể tiêu tốn memory.
- Nếu cần duyệt nhiều bucket, xem xét composite aggregation với `after_key`.

Chọn granularity theo mục tiêu dashboard. Biểu đồ doanh thu năm thường không cần bucket mỗi giây; biểu đồ latency vài phút có thể cần bucket nhỏ hơn.

### 15.3. Filter sớm theo phạm vi nghiệp vụ

Đặt query/filter giới hạn tenant, trạng thái, category và khoảng thời gian ở cấp trên để aggregation chỉ xử lý tập document cần thiết. Không dùng `post_filter` nếu muốn nó giới hạn cả aggregation; `post_filter` chỉ tác động hits sau aggregation.

Điều kiện tenant/authorization phải được backend xác định từ danh tính đã xác thực, không tin trực tiếp giá trị filter do client gửi.

### 15.4. Theo dõi và đo

Theo dõi:

- Search latency P50/P95/P99.
- CPU, heap và GC trên data node.
- Search thread pool queue/rejections.
- Số bucket và độ sâu aggregation.
- Shard failures và timeout.
- Kích thước response.
- Tần suất query có `terms` cardinality cao hoặc histogram granularity quá nhỏ.

Dùng Profile API có kiểm soát để điều tra query tốn thời gian; profiling có overhead và không thay thế benchmark dưới tải đại diện.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ `to` là inclusive | Document đúng tại ngưỡng bị đếm hai lần hoặc bỏ sót | Nhớ `from` inclusive, `to` exclusive |
| Range có khoảng trống ngoài ý muốn | Một số document không thuộc bucket nào | Kiểm tra toàn bộ miền giá trị và biên |
| Range chồng lấn ngoài ý muốn | Tổng doc_count lớn hơn số document duy nhất | Kiểm tra các cặp `from`/`to` |
| Dùng `range` cho ngày nhưng bỏ timezone | Mốc báo cáo lệch ngày địa phương | Dùng `date_range` và timezone rõ ràng |
| Nhầm `calendar_interval: month` với `fixed_interval: 30d` | Bucket không trùng tháng lịch | Chọn theo định nghĩa thời gian |
| Dùng `24h` để biểu diễn ngày lịch ở timezone có DST | Ranh giới ngày có thể lệch | Dùng `calendar_interval: day` |
| Chỉ đặt `min_doc_count: 0` và mong có bucket ngoài miền dữ liệu | Dashboard thiếu ngày/giá trị không có hit ở biên | Dùng `extended_bounds` |
| Nghĩ `extended_bounds` lọc document | Bucket chứa dữ liệu ngoài phạm vi nghiệp vụ | Thêm range query/filter cấp trên |
| Dùng `missing: 0` cho dữ liệu không xác định | Trộn giá trị thiếu với giá trị 0 thật | Chỉ thay missing khi đúng ngữ nghĩa |
| Dùng `doc_count` như doanh thu | Số đơn bị hiểu nhầm thành tổng tiền | Thêm metric `sum` |
| Aggregate trên field `text` | Lỗi fielddata hoặc nhóm không đúng | Dùng `keyword` subfield |
| Đặt `size: 0` rồi nghĩ aggregation chỉ xử lý 0 document | Không hiểu scope aggregation | `size` chỉ giới hạn hits response |
| Đưa filter vào `post_filter` nhưng muốn giới hạn aggregation | Facet vẫn thấy document rộng hơn | Đưa điều kiện vào query/filter |
| Tạo histogram interval quá nhỏ | Quá nhiều bucket và tăng latency | Chọn interval theo granularity |
| Lồng quá nhiều bucket aggregation | Tăng memory và số bucket | Giảm tầng hoặc dùng composite |
| Không xử lý timeout/shard failure | Báo cáo có thể thiếu dữ liệu | Kiểm tra `timed_out` và `_shards.failed` |

## 17. Bài tập thực hành

### Bài 1 — Phân khúc giá trị đơn hàng

Tạo `range` aggregation với bốn khoảng: dưới 500.000, 500.000–1.000.000, 1.000.000–2.000.000 và từ 2.000.000 trở lên. Kiểm tra document đúng tại từng ngưỡng và giải thích quy ước biên.

### Bài 2 — Khoảng ngày theo chiến dịch

Dùng `date_range` chia đơn hàng thành trước chiến dịch, trong chiến dịch và sau chiến dịch. Chọn timezone Việt Nam, lồng `sum(total_minor)` và `value_count(order_id)`.

### Bài 3 — Histogram và offset

Tạo `histogram` `total_minor` với interval 500.000. Thử offset 0 và 250.000. So sánh bucket key và số document trong từng bucket.

### Bài 4 — Empty buckets

Tạo histogram với `min_doc_count: 0` và `extended_bounds`. Sau đó bỏ từng tham số để quan sát bucket rỗng biến mất như thế nào. Xác nhận extended bounds không lọc document.

### Bài 5 — Doanh thu theo ngày và tháng

Viết hai date histogram: một dùng `calendar_interval: day`, một dùng `calendar_interval: month`. Lồng sum doanh thu và đếm đơn. So sánh bucket khi qua ranh giới tháng.

### Bài 6 — Calendar vs fixed interval

Chạy `calendar_interval: day` và `fixed_interval: 24h` trên timezone có daylight saving time. Giải thích vì sao ngày lịch có thể không bằng duration 24 giờ.

### Bài 7 — Ngày kinh doanh bắt đầu lúc 06:00

Dùng `time_zone: Asia/Ho_Chi_Minh` và `offset: +6h`. Tạo document ở 05:59, 06:00 và 06:01 để xác minh ranh giới ngày nghiệp vụ.

### Bài 8 — Query filter và post_filter

Tạo aggregation category cho đơn completed. So sánh đưa category vào `bool.filter` với `post_filter`. Giải thích tại sao số bucket khác nhau nhưng hits cuối có thể giống nhau.

### Bài 9 — Tích hợp Java/Spring

Xây dựng endpoint báo cáo doanh thu theo ngày và phân khúc giá. Dùng Jackson/Java API Client hoặc Spring Data, parse bucket key, xử lý bucket rỗng, timeout và shard failures. Không lấy timezone mặc định của máy chủ làm timezone báo cáo.

## 18. Kiến thức cần ghi nhớ

- `range` chia giá trị số theo các khoảng tùy chỉnh; `date_range` chia ngày tháng theo các giai đoạn tùy chỉnh.
- `histogram` tạo bucket số có độ rộng đều; `date_histogram` tạo bucket thời gian theo lịch hoặc duration cố định.
- Quy ước biên là **`from` inclusive, `to` exclusive**. Range có thể chồng lấn hoặc có khoảng trống nếu cấu hình như vậy.
- `interval` của histogram là số dương; `offset` dịch ranh giới bucket.
- `calendar_interval` theo lịch; `fixed_interval` theo duration. Tháng lịch không tương đương 30 ngày và ngày lịch có thể không bằng 24 giờ trong timezone có DST.
- `time_zone` quyết định cách căn bucket theo giờ địa phương; dùng timezone nghiệp vụ rõ ràng.
- `min_doc_count: 0` cho phép bucket rỗng; `extended_bounds` mở rộng miền bucket hiển thị và không lọc document.
- `doc_count` đếm document; dùng `sum`, `avg`, `value_count` hoặc metric phù hợp để tính chỉ số nghiệp vụ.
- Query cấp trên giới hạn cả hits và aggregation; `post_filter` chỉ lọc hits sau aggregation.
- Dùng field numeric/date/keyword có mapping phù hợp; kiểm soát số bucket, độ sâu lồng và cardinality.
- Đọc bucket key, `key_as_string`, `doc_count` và metric đúng ngữ nghĩa; kiểm tra timeout và shard failures trước khi công bố báo cáo.

Trong ứng dụng Elasticsearch Java/Spring, bốn bucket aggregation này là nền tảng cho báo cáo phân khúc và chuỗi thời gian. Chọn bucket theo ngữ nghĩa nghiệp vụ, xác định rõ biên và timezone, rồi kiểm thử các giá trị sát ranh giới để báo cáo nhất quán.
