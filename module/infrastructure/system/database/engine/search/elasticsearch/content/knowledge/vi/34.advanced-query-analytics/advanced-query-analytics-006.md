# Transform dạng pivot hoặc latest để tạo dữ liệu tổng hợp

Bài học thuộc chương **Truy vấn và phân tích mở rộng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi ứng dụng cần dashboard, báo cáo hoặc màn hình hiển thị trạng thái mới nhất của từng thực thể, việc chạy aggregation phức tạp trên index giao dịch ở mọi request có thể tốn tài nguyên và làm tăng độ trễ. Elasticsearch Transform giúp chuyển dữ liệu từ index nguồn thành một index đích được tổ chức theo cách phù hợp hơn với truy vấn đọc.

Có hai kiểu Transform thường gặp. **Pivot transform** nhóm nhiều document theo các chiều phân tích và tính các chỉ số tổng hợp. **Latest transform** chọn document mới nhất cho mỗi khóa thực thể, tạo một index thể hiện trạng thái gần nhất của từng đối tượng. Chọn đúng kiểu Transform giúp tạo dữ liệu phục vụ truy vấn nhanh, đồng thời làm rõ cách dữ liệu nguồn thay đổi và index đích được cập nhật.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích Transform và vai trò của index đích trong mô hình đọc.
- Phân biệt pivot transform với latest transform.
- Thiết kế source, destination, group_by, aggregations và unique_key.
- Dùng preview để kiểm tra cấu hình trước khi tạo Transform.
- Tạo và chạy batch transform hoặc continuous transform.
- Hiểu sync field, delay, checkpoint và giới hạn phát hiện thay đổi.
- Theo dõi trạng thái, hiệu năng và lỗi bằng Transform Stats API.
- Vận hành, dừng, khởi động lại và tái tạo dữ liệu tổng hợp an toàn.

## 1. Transform là gì?

Transform là một tác vụ Elasticsearch đọc document từ một hoặc nhiều index nguồn, xử lý chúng theo cấu hình và ghi kết quả vào một destination index. Index đích được thiết kế cho một cách truy vấn cụ thể, chẳng hạn:

- Báo cáo doanh thu theo ngày và khách hàng.
- Tổng số đơn hàng, giá trị trung bình và doanh thu theo khu vực.
- Trạng thái mới nhất của từng thiết bị.
- Hồ sơ hiện tại của từng tài khoản được tổng hợp từ các sự kiện.
- Chỉ số theo sản phẩm, cửa hàng hoặc khoảng thời gian.

Transform chạy như persistent task được quản lý bởi cluster. Nó không phải một truy vấn search thông thường mà ứng dụng gửi mỗi khi người dùng mở dashboard. Sau khi Transform ghi dữ liệu đích, ứng dụng đọc index đích bằng Search API, aggregation hoặc các truy vấn đơn giản hơn.

### 1.1. Mô hình hoạt động

```mermaid
flowchart LR
    A["Source indices<br/>orders-*"] --> B["Transform task"]
    B --> C{"Transform type"}
    C -->|Pivot| D["Group by + aggregations"]
    C -->|Latest| E["Latest document per key"]
    D --> F["Destination index"]
    E --> F
    F --> G["Dashboard / Search API"]
    H["Continuous sync field"] -.-> B
```

Transform tách workload đọc báo cáo khỏi cấu trúc index ghi giao dịch. Source index tiếp tục phục vụ ghi và truy vấn nghiệp vụ; destination index chứa dữ liệu đã được tổ chức theo nhu cầu phân tích.

### 1.2. Batch và continuous transform

| Kiểu chạy | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Batch | Xử lý dữ liệu nguồn tại thời điểm chạy và hoàn tất một lượt | Tạo báo cáo định kỳ, dữ liệu lịch sử hoặc snapshot phân tích |
| Continuous | Chạy lâu dài, phát hiện thay đổi theo sync field và xử lý theo checkpoint | Dashboard cần cập nhật thường xuyên, trạng thái mới nhất hoặc tổng hợp gần thời gian thực |

Batch transform không theo dõi source sau khi hoàn tất. Khi dữ liệu nguồn thay đổi, cần chạy lại Transform để tạo kết quả mới. Vì batch dùng composite aggregation để phân trang mà không giữ một search context xuyên suốt, các thay đổi source xảy ra ngay trong lúc Transform đang chạy có thể không được phản ánh đầy đủ trong kết quả của lượt đó. Với workload có ghi liên tục, hãy chọn cửa sổ chạy phù hợp hoặc dùng continuous transform.

Continuous transform sử dụng sync field kiểu date để phát hiện các thay đổi mới. Nó xử lý theo từng checkpoint thay vì quét lại toàn bộ source ở mỗi lần cập nhật. Continuous không có nghĩa destination thay đổi ngay lập tức sau từng thao tác ghi; độ trễ còn phụ thuộc frequency, delay, tải cluster và thời gian xử lý checkpoint.

## 2. Chọn pivot hay latest?

Hai kiểu Transform giải quyết hai câu hỏi dữ liệu khác nhau.

### 2.1. Pivot transform

Pivot transform nhóm document nguồn theo một hoặc nhiều chiều, sau đó tính các aggregation cho từng nhóm. Kết quả là một document đích đại diện cho mỗi tổ hợp giá trị group_by.

Ví dụ source có các đơn hàng:

| order_id | customer_id | event_time | amount |
|---|---|---|---:|
| O-1001 | C-01 | 2026-11-29 09:10 | 250000 |
| O-1002 | C-01 | 2026-11-29 10:20 | 150000 |
| O-1003 | C-02 | 2026-11-29 11:00 | 400000 |
| O-1004 | C-01 | 2026-11-30 08:30 | 300000 |

Nếu group_by theo ngày và khách hàng, destination có thể chứa:

| day | customer_id | order_count | revenue |
|---|---|---:|---:|
| 2026-11-29 | C-01 | 2 | 400000 |
| 2026-11-29 | C-02 | 1 | 400000 |
| 2026-11-30 | C-01 | 1 | 300000 |

Pivot phù hợp với câu hỏi “bao nhiêu”, “tổng là bao nhiêu”, “trung bình theo nhóm nào” hoặc “phân bố theo thời gian ra sao”.

### 2.2. Latest transform

Latest transform chọn document mới nhất cho mỗi thực thể dựa trên một hoặc nhiều trường khóa duy nhất và một trường sắp xếp biểu thị thứ tự mới nhất.

Ví dụ source có lịch sử sự kiện thiết bị:

| device_id | event_time | status | firmware |
|---|---|---|---|
| D-01 | 09:00 | online | 2.1 |
| D-02 | 09:05 | offline | 2.0 |
| D-01 | 09:20 | warning | 2.1 |
| D-02 | 09:30 | online | 2.1 |

Latest transform với unique_key là device_id và sort là event_time tạo ra một document cho D-01 và một document cho D-02, giữ toàn bộ nội dung của sự kiện mới nhất tương ứng.

Latest phù hợp với câu hỏi “trạng thái hiện tại của từng thiết bị là gì?”, “địa chỉ mới nhất của khách hàng là gì?” hoặc “phiên bản cuối cùng của mỗi sản phẩm là gì?”.

### 2.3. Bảng quyết định

| Nhu cầu | Chọn | Kết quả |
|---|---|---|
| Doanh thu theo ngày và cửa hàng | Pivot | Một document cho mỗi tổ hợp ngày/cửa hàng |
| Số đơn và giá trị trung bình theo khách hàng | Pivot | Các chỉ số đã tổng hợp theo khách hàng |
| Trạng thái mới nhất của thiết bị | Latest | Một document mới nhất cho mỗi thiết bị |
| Vị trí gần nhất của xe | Latest | Một document mới nhất cho mỗi xe |
| Lịch sử mọi sự kiện | Giữ source index | Transform latest chỉ giữ bản ghi mới nhất theo khóa |
| Nhiều metric trên từng nhóm | Pivot | Một document có các trường aggregation |

Không dùng latest để tính tổng hoặc trung bình. Không dùng pivot khi ứng dụng cần toàn bộ các trường của document mới nhất và không cần aggregation.

## 3. Chuẩn bị source và destination index

### 3.1. Chọn source index

Source có thể là một index hoặc index pattern. Trước khi tạo Transform, kiểm tra:

- Mapping của các trường group_by, unique_key và sort.
- Kiểu dữ liệu và tính đầy đủ của trường ngày.
- Doc values có được bật cho trường cần grouping, sorting và aggregation hay không.
- Số lượng document và cardinality của các chiều phân tích.
- Source query có lọc đúng tập dữ liệu cần tổng hợp hay không.
- Dữ liệu có được cập nhật hoặc xóa sau khi đã được Transform xử lý hay không.

Các trường text thường không phù hợp trực tiếp cho terms grouping. Nếu cần nhóm theo văn bản, nên dùng multi-field keyword như `customer_name.keyword` hoặc một trường keyword đã chuẩn hóa.

Trường numeric và date cần có mapping đúng kiểu. Nếu một trường có dữ liệu không đồng nhất giữa các index trong pattern, Transform có thể lỗi khi search hoặc aggregation.

### 3.2. Chọn destination index

Destination index lưu kết quả đã chuyển đổi. Tên index cần tách biệt với source pattern để tránh Transform đọc lại dữ liệu do chính nó tạo ra.

Ví dụ:

- Source: `orders-*`
- Destination: `orders-by-day`
- Source: `device-events-*`
- Destination: `latest-device-state`

Có thể để Elasticsearch tạo destination index khi Transform bắt đầu, nhưng trong production nên cân nhắc tạo index hoặc index template trước để kiểm soát mapping, shard, replica, analyzer và lifecycle.

Mapping rõ ràng giúp tránh dynamic mapping tạo sai kiểu dữ liệu khi dữ liệu nguồn có giá trị null, chuỗi số hoặc format không đồng nhất. Hãy kiểm tra mapping destination sau khi preview và sau lần chạy đầu tiên.

### 3.3. Chuẩn bị quyền

Tài khoản tạo và vận hành Transform cần quyền đọc source, tạo hoặc ghi destination và quản lý Transform theo chính sách bảo mật của cluster. Tài khoản dashboard chỉ nên có quyền đọc destination.

Nếu source chứa dữ liệu nhiều tenant, kiểm tra bộ lọc source và quyền truy cập trước khi tổng hợp. Transform tạo một index mới; dữ liệu đích phải được bảo vệ với privilege phù hợp, đặc biệt khi destination chứa thông tin tổng hợp từ nhiều document nguồn.

## 4. Pivot transform: tổng hợp theo nhiều chiều

### 4.1. Các thành phần của pivot

Pivot transform có ba phần chính:

- `source`: chọn index nguồn và query lọc document.
- `group_by`: xác định chiều phân nhóm, ví dụ terms, histogram hoặc date_histogram.
- `aggregations`: tính metric cho từng nhóm, ví dụ sum, avg, min, max, value_count hoặc cardinality.

Một pivot transform tạo document đích cho từng tổ hợp bucket group_by. Nếu group_by theo ngày, cửa hàng và sản phẩm, số document đích có thể tăng theo số tổ hợp thực tế của ba chiều này.

### 4.2. Ví dụ tổng hợp doanh thu theo ngày và khách hàng

Giả sử source index `orders-*` có các trường:

- `order_id`: keyword.
- `customer_id`: keyword.
- `event_time`: date dùng để phân tích theo ngày.
- `ingested_at`: date ghi nhận thời điểm document được ingest hoặc cập nhật.
- `amount`: numeric.
- `status`: keyword.

Tạo destination index với mapping mong muốn:

```http
PUT /orders-by-day
{
  "mappings": {
    "properties": {
      "day": { "type": "date" },
      "customer_id": { "type": "keyword" },
      "order_count": { "type": "long" },
      "revenue": { "type": "double" },
      "average_order_value": { "type": "double" }
    }
  }
}
```

Tạo pivot transform:

```http
PUT /_transform/orders-by-day-transform
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "dest": {
    "index": "orders-by-day"
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "revenue": {
        "sum": {
          "field": "amount"
        }
      },
      "average_order_value": {
        "avg": {
          "field": "amount"
        }
      }
    }
  }
}
```

Bắt đầu Transform:

```http
POST /_transform/orders-by-day-transform/_start
```

Kiểm tra trạng thái:

```http
GET /_transform/orders-by-day-transform
GET /_transform/orders-by-day-transform/_stats
```

Destination có một document cho mỗi ngày và khách hàng xuất hiện trong source query. Các trường aggregation được ghi vào document đích để dashboard truy vấn trực tiếp.

### 4.3. Chọn group_by phù hợp

| Grouping | Công dụng | Ví dụ |
|---|---|---|
| terms | Nhóm theo giá trị phân loại | customer_id, category, region |
| date_histogram | Nhóm theo khoảng thời gian | ngày, tuần, tháng |
| histogram | Nhóm số theo khoảng cố định | dải giá, điểm số |
| geotile_grid | Nhóm theo ô địa lý | mật độ sự kiện theo khu vực |

Tên và cấu hình grouping phải phù hợp với kiểu dữ liệu của field. Với date_histogram, chọn calendar interval khi cần ranh giới lịch như ngày/tháng; chọn fixed interval khi cần khoảng thời gian cố định theo duration.

Nếu dùng nhiều chiều group_by, cardinality của từng chiều kết hợp có thể tạo rất nhiều document đích. Trước khi đưa vào production, ước lượng số tổ hợp và kiểm tra kích thước destination.

### 4.4. Chọn aggregation

Các metric thường dùng:

- `sum`: tổng giá trị.
- `avg`: trung bình.
- `min` và `max`: giá trị nhỏ nhất/lớn nhất.
- `value_count`: số giá trị có mặt của một field.
- `cardinality`: ước lượng số giá trị phân biệt.

`value_count` đếm số giá trị field, không nhất thiết bằng số document nếu field bị thiếu hoặc là multi-valued. Nếu cần số document trong mỗi nhóm, chọn field luôn tồn tại một lần trên mỗi document hoặc xác minh dữ liệu nguồn trước khi dùng.

`cardinality` là phép ước lượng dựa trên thuật toán xác suất, không nên dùng khi cần số lượng chính xác tuyệt đối. Hãy xem yêu cầu nghiệp vụ trước khi chọn metric.

### 4.5. Query destination index

Sau khi Transform chạy xong, ứng dụng có thể truy vấn dữ liệu tổng hợp:

```http
GET /orders-by-day/_search
{
  "size": 0,
  "query": {
    "range": {
      "day": {
        "gte": "2026-11-01",
        "lt": "2026-12-01"
      }
    }
  },
  "aggs": {
    "revenue_by_customer": {
      "terms": {
        "field": "customer_id"
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue"
          }
        }
      }
    }
  }
}
```

Truy vấn báo cáo lúc này chạy trên destination nhỏ hơn và đã có sẵn metric theo ngày/khách hàng. Tuy nhiên, nếu dashboard chỉ cần tổng doanh thu đã tính sẵn, có thể đọc trực tiếp các document đích mà không cần chạy aggregation lồng thêm lần nữa.

## 5. Latest transform: giữ document mới nhất theo khóa

### 5.1. Cấu hình latest

Latest transform dùng:

- `unique_key`: một hoặc nhiều field xác định thực thể.
- `sort`: field dùng để xác định document mới nhất.

`unique_key` nên là các field có giá trị ổn định và có mapping phù hợp, thường là keyword hoặc numeric. Field `sort` phải là field kiểu date dùng để xác định document mới nhất theo thời gian. Kiểm tra mapping và bảo đảm field này có giá trị trên các document cần xử lý trước khi tạo Transform.

Ví dụ, mỗi thiết bị có nhiều event nhưng destination chỉ cần trạng thái mới nhất:

```http
PUT /_transform/latest-device-state
{
  "source": {
    "index": "device-events-*"
  },
  "dest": {
    "index": "latest-device-state"
  },
  "latest": {
    "unique_key": [
      "device_id"
    ],
    "sort": "event_time"
  }
}
```

Bắt đầu và theo dõi:

```http
POST /_transform/latest-device-state/_start
GET /_transform/latest-device-state/_stats
```

Với mỗi device_id, destination giữ document có event_time mới nhất. Các field khác của document được giữ theo bản ghi được chọn, thay vì được tổng hợp thành metric.

### 5.2. Khóa duy nhất gồm nhiều field

Một thực thể có thể được xác định bởi tổ hợp khóa. Ví dụ trạng thái theo từng thiết bị trong từng tenant:

```http
PUT /_transform/latest-tenant-device
{
  "source": {
    "index": "device-events-*"
  },
  "dest": {
    "index": "latest-tenant-device"
  },
  "latest": {
    "unique_key": [
      "tenant_id",
      "device_id"
    ],
    "sort": "event_time"
  }
}
```

Khi đó mỗi tổ hợp tenant_id và device_id có một document mới nhất. Việc đưa tenant vào unique_key giúp tránh gộp hai thực thể có cùng device_id nhưng thuộc hai tenant khác nhau.

### 5.3. Chọn trường sort đúng

Sort field phải phản ánh thứ tự cập nhật mà nghiệp vụ mong muốn. Có thể dùng event_time, updated_at hoặc sequence number nếu dữ liệu bảo đảm thứ tự.

Nếu hai document cùng khóa có cùng giá trị sort, việc xác định bản ghi nào là mới nhất có thể không phản ánh đúng thứ tự nghiệp vụ mong muốn. Hãy thiết kế trường sort có thứ tự rõ ràng, chẳng hạn timestamp đủ độ phân giải hoặc sequence tăng đơn điệu.

Không dùng thời điểm sự kiện do thiết bị gửi nếu đồng hồ thiết bị có thể sai lệch hoặc sự kiện đến trễ. Khi mục tiêu là trạng thái cập nhật gần nhất theo hệ thống tiếp nhận, một trường ingestion/update timestamp do pipeline kiểm soát có thể phù hợp hơn.

### 5.4. Latest không lưu lịch sử

Latest transform chỉ giữ một document cho mỗi khóa. Các bản ghi cũ không còn là document riêng trong destination. Nếu cần tra cứu lịch sử, hãy giữ source index hoặc tạo thêm một pivot transform phục vụ thống kê.

Destination latest phù hợp cho màn hình trạng thái, danh sách thiết bị hiện tại, hồ sơ hiện hành hoặc chỉ mục đọc nhanh. Nó không thay thế event log hay nguồn dữ liệu gốc.

## 6. Preview trước khi tạo Transform

Transform Preview API giúp kiểm tra cấu hình và xem một số document đầu ra mà chưa tạo persistent task.

Ví dụ preview pivot:

```http
POST /_transform/_preview
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "revenue": {
        "sum": {
          "field": "amount"
        }
      }
    }
  }
}
```

Preview trả về các document mẫu và thông tin mapping đích được suy ra. Dùng kết quả để kiểm tra:

- Tên field đích có đúng không.
- Kiểu dữ liệu có phù hợp với dashboard không.
- Nhóm có bị tách ngoài ý muốn do giá trị thiếu hoặc format ngày không.
- Aggregation có tạo ra giá trị hợp lý không.
- Destination có cần mapping được định nghĩa trước không.

Preview không thay thế kiểm thử trên tập dữ liệu đầy đủ. Nó chỉ cho một tập kết quả mẫu và không đo được toàn bộ chi phí chạy Transform trong production.

## 7. Continuous transform và sync field

### 7.1. Cách continuous transform phát hiện thay đổi

Continuous transform cần một sync field kiểu date trong source. Elasticsearch dùng giá trị của field này để xác định các thay đổi mới kể từ checkpoint trước.

Ví dụ source có:

- `event_time`: thời điểm sự kiện thực sự xảy ra, dùng để group_by theo ngày.
- `ingested_at`: thời điểm document được ghi hoặc cập nhật trong hệ thống, dùng để sync.

Hai field có mục đích khác nhau. Nếu một sự kiện xảy ra lúc 09:00 nhưng đến hệ thống lúc 09:20, dùng event_time làm sync field có thể khiến sự kiện đến muộn nằm ngoài cửa sổ checkpoint đã xử lý. Dùng ingestion/update timestamp phù hợp hơn khi cần phát hiện mọi lần ghi mới.

### 7.2. Cấu hình continuous pivot

Thêm `sync.time` vào pivot transform:

```http
PUT /_transform/orders-by-day-continuous
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "dest": {
    "index": "orders-by-day-live"
  },
  "frequency": "1m",
  "sync": {
    "time": {
      "field": "ingested_at",
      "delay": "60s"
    }
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "revenue": {
        "sum": {
          "field": "amount"
        }
      }
    }
  }
}
```

`frequency` là chu kỳ Transform kiểm tra và xử lý thay đổi. `delay` tạo một khoảng đệm để các document đến trễ trong thời gian ngắn có cơ hội được nhìn thấy trước khi checkpoint tiến lên.

Giá trị 1 phút và 60 giây chỉ là ví dụ. Chọn frequency và delay theo độ trễ ingest thực tế, yêu cầu cập nhật dashboard và chi phí xử lý.

### 7.3. Delay không phải cơ chế sửa mọi sự kiện đến muộn

Delay giúp xử lý độ trễ ingest thông thường. Nó không đảm bảo phát hiện một document đến rất muộn có sync timestamp cũ hơn vùng checkpoint đã hoàn tất.

Để xử lý late-arriving data:

- Dùng trường sync biểu thị thời điểm ingest hoặc cập nhật thực tế.
- Đảm bảo mọi lần sửa document đều cập nhật sync field.
- Đặt delay theo phân bố độ trễ ingest đã đo.
- Theo dõi dữ liệu đến trễ vượt delay.
- Có quy trình reconcile hoặc rebuild cho dữ liệu đến quá muộn.

Không nên dùng một event timestamp bất biến làm sync field nếu ứng dụng thường xuyên cập nhật document cũ mà không thay đổi timestamp đó.

### 7.4. Update và delete ở source

Continuous transform phát hiện thực thể thay đổi dựa trên sync field và cửa sổ thời gian của checkpoint. Khi update một document, ứng dụng cần cập nhật sync field và giá trị mới phải nằm trong khoảng mà checkpoint kế tiếp kiểm tra. Nếu document được sửa nhưng sync field không đổi, hoặc timestamp mới nằm ngoài cửa sổ đã xử lý, Transform có thể không phát hiện thay đổi đó.

Xóa document khỏi source không tạo ra một giá trị sync timestamp mới để Transform đọc. Vì vậy, không được mặc định rằng mọi source delete sẽ tự động xóa document tương ứng khỏi destination. Việc xóa index nguồn khỏi phạm vi source pattern cũng có thể để lại các thực thể chỉ tồn tại trong index đã xóa ở destination. Nếu nghiệp vụ có xóa hoặc thay đổi trạng thái làm document không còn thỏa source query, cần thiết kế cách reconcile destination, chẳng hạn đánh dấu trạng thái thay vì xóa vật lý, chạy quy trình rebuild có kiểm soát hoặc xử lý cleanup riêng.

Đây là điểm quan trọng với cả pivot và latest: destination là một projection được duy trì theo quy tắc Transform, không phải bản sao đầy đủ của source với mọi kiểu mutation được phản ánh tức thời.

## 8. Checkpoint và trạng thái Transform

### 8.1. Checkpoint là gì?

Continuous transform chia quá trình xử lý thành các checkpoint. Mỗi checkpoint biểu thị một mốc thay đổi đã được Transform xử lý. Khi checkpoint hoàn tất, Transform có thể bắt đầu xử lý các thay đổi tiếp theo.

Checkpoint giúp:

- Biết Transform đã xử lý đến đâu.
- Đo độ trễ giữa source và destination.
- Nhận biết Transform có đang theo kịp ingest không.
- Xác định lần chạy có lỗi search hoặc indexing không.
- Theo dõi tiến độ sau khi restart hoặc recovery.

Checkpoint không đồng nghĩa với snapshot backup. Nó là trạng thái tiến độ của tác vụ Transform.

### 8.2. Kiểm tra stats

```http
GET /_transform/orders-by-day-continuous/_stats
```

Response thống kê có thể chứa:

- `state`: trạng thái Transform.
- `checkpointing`: checkpoint hiện tại và thông tin tiến độ.
- `documents_processed`: số document đã xử lý.
- `documents_indexed`: số document đã ghi vào destination.
- `pages_processed`: số trang dữ liệu đã đọc.
- `search_failures` và `index_failures`: lỗi trong quá trình xử lý.
- Thông tin thời gian xử lý, trigger và indexing.

Tên trường và cấu trúc response có thể thay đổi theo phiên bản. Hãy đọc response thực tế và dùng các trường có sẵn trong phiên bản đang triển khai.

### 8.3. Đánh giá Transform có theo kịp hay không

Một Transform đang ở trạng thái started chưa chắc đã theo kịp source. Cần so sánh checkpoint, thời gian xử lý và tốc độ ingest.

Dấu hiệu cần điều tra:

- Checkpoint mới không hoàn thành trong nhiều chu kỳ.
- Số operation hoặc thay đổi còn phía sau tăng liên tục.
- Search hoặc indexing failure tăng.
- Destination không cập nhật dù source đã có dữ liệu mới.
- Transform liên tục retry hoặc bị dừng do lỗi.
- CPU, heap, disk hoặc thread pool của cluster chịu áp lực cao.

Độ trễ destination còn bao gồm frequency, delay và thời gian xử lý checkpoint. Khi thiết lập SLA cho dashboard, hãy đo end-to-end từ lúc source ghi document đến khi destination có kết quả mới.

## 9. Điều chỉnh hiệu năng và chi phí

### 9.1. Giảm lượng dữ liệu nguồn

Cách hiệu quả nhất thường là chỉ đưa document cần thiết vào Transform:

- Dùng source query để lọc loại document.
- Chỉ group_by các chiều thực sự cần.
- Chọn aggregation phù hợp với câu hỏi nghiệp vụ.
- Giữ source mapping rõ ràng và doc values cho field cần xử lý.
- Tránh grouping theo field cardinality quá cao nếu không cần thiết.

Một pivot với nhiều chiều cardinality lớn có thể tạo lượng bucket và destination document rất lớn. Ước lượng số tổ hợp trước khi chạy trên toàn bộ dữ liệu.

### 9.2. Page size và tốc độ xử lý

Pivot và latest transform đọc dữ liệu theo các trang composite aggregation. Cấu hình `settings.max_page_search_size` điều chỉnh kích thước trang ban đầu cho mỗi checkpoint; giá trị lớn hơn có thể giảm số lần truy vấn nhưng tăng bộ nhớ và chi phí xử lý mỗi page. Mặc định phổ biến là 500 cho pivot và 5.000 cho latest; giới hạn cấu hình là 10 đến 65.536. Khi gặp circuit breaker, Elasticsearch có thể tự giảm page size để tiếp tục xử lý.

Thay đổi từng bước và quan sát:

- Thời gian xử lý mỗi checkpoint.
- Số page và document đã xử lý.
- Heap, CPU và search thread pool.
- Indexing pressure trên destination.
- Tỷ lệ lỗi hoặc retry.

Không tăng page size chỉ vì muốn Transform chạy nhanh hơn. Nếu node thiếu heap hoặc source shard đang chịu tải search cao, page lớn có thể làm cluster quá tải.

### 9.3. Frequency và delay

Frequency ngắn giúp destination cập nhật thường xuyên hơn nhưng tăng số lần kiểm tra và overhead. Frequency dài giảm overhead nhưng tăng độ trễ dữ liệu.

Delay dài hơn giúp xử lý ingest trễ, nhưng cũng làm dashboard nhận dữ liệu muộn hơn. Hãy cân bằng yêu cầu freshness với phân bố độ trễ thực tế của pipeline ingest.

### 9.4. Tách destination khỏi source workload

Destination nên có mapping và shard phù hợp với truy vấn đọc. Không cần giữ số primary shard giống source trong mọi trường hợp; chọn theo dung lượng kết quả, số node, tải đọc và khả năng mở rộng.

Có thể dùng alias hoặc data view ở tầng ứng dụng để che giấu tên index vật lý, nhưng phải thiết kế cách cập nhật alias và destination khi rebuild Transform. Không để Transform vô tình đọc lại destination qua source pattern.

## 10. Vận hành Transform

### 10.1. Liệt kê và đọc cấu hình

```http
GET /_transform/_all
GET /_transform/orders-by-day-transform
```

Kiểm tra cấu hình source, destination, pivot/latest, sync, frequency và settings trước khi thay đổi hoặc khởi động lại.

### 10.2. Dừng Transform

Dừng một Transform:

```http
POST /_transform/orders-by-day-continuous/_stop?wait_for_completion=true
```

Dừng có thể cần thời gian để tác vụ hoàn tất phần công việc đang chạy. Trong quá trình dừng, destination vẫn chứa kết quả đã ghi trước đó.

### 10.3. Khởi động lại

```http
POST /_transform/orders-by-day-continuous/_start
```

Sau khi start, kiểm tra stats và checkpoint để xác nhận Transform tiếp tục hoạt động. Không nên xóa destination chỉ để xử lý một lỗi tạm thời nếu chưa hiểu tác động.

### 10.4. Xóa Transform

Transform cần được dừng trước khi xóa cấu hình:

```http
POST /_transform/orders-by-day-continuous/_stop?wait_for_completion=true
DELETE /_transform/orders-by-day-continuous
```

Mặc định, xóa cấu hình Transform không xóa destination index. API có tùy chọn `delete_dest_index=true` để xóa destination cùng Transform; chỉ dùng sau khi kiểm tra consumer, alias, dashboard và retention. Nếu không truyền tùy chọn này, destination được giữ lại.

### 10.5. Reset và rebuild

Khi cần tính lại toàn bộ dữ liệu, có thể cần reset Transform hoặc tạo một Transform mới cùng destination mới. Reset phải được thực hiện khi Transform đã dừng (hoặc dùng `force` theo quy trình được kiểm soát). Nếu destination index do Transform tự tạo, reset sẽ xóa index đó; nếu destination được tạo thủ công, reset không tự xóa index. Hãy xác minh cách tạo destination trước khi reset.

Ví dụ reset sau khi đã dừng Transform:

```http
POST /_transform/orders-by-day-continuous/_reset
```

Trước khi reset:

1. Xác định destination có đang được ứng dụng sử dụng không.
2. Chuẩn bị snapshot hoặc phương án rollback nếu dữ liệu đích quan trọng.
3. Kiểm tra source query và mapping đã được sửa.
4. Thực hiện reset trong cửa sổ phù hợp.
5. Start lại và chờ checkpoint đầu tiên hoàn tất.
6. Đối chiếu số lượng và metric với nguồn hoặc truy vấn chuẩn.

Không dùng reset để chữa một lỗi mapping hoặc permission chưa được xử lý. Lỗi gốc sẽ xuất hiện lại trong lần chạy mới.

## 11. Thiết kế dữ liệu và kiểm chứng kết quả

### 11.1. Đối chiếu pivot với aggregation trực tiếp

Để xác minh pivot, chạy một aggregation tương đương trên source với cùng filter, group_by và metric. So sánh một vài nhóm đại diện giữa kết quả aggregation và destination.

Ví dụ kiểm tra số đơn và doanh thu của một khách hàng trong một ngày:

```http
GET /orders-*/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "customer_id": "C-01" } },
        {
          "range": {
            "event_time": {
              "gte": "2026-11-29T00:00:00Z",
              "lt": "2026-11-30T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "revenue": {
      "sum": {
        "field": "amount"
      }
    },
    "orders": {
      "value_count": {
        "field": "order_id"
      }
    }
  }
}
```

So sánh với document tương ứng trong destination. Nếu khác nhau, kiểm tra timezone của date_histogram, source query, document đến muộn, missing field và checkpoint mới nhất.

### 11.2. Đối chiếu latest với source

Với latest transform, chọn một vài unique_key và truy vấn source theo khóa, sort giảm dần theo cùng sort field. Document đầu tiên phải khớp với document destination.

Nếu kết quả không khớp:

- Kiểm tra unique_key có thực sự xác định đúng thực thể không.
- Kiểm tra sort field có null hoặc sai kiểu không.
- Kiểm tra timestamp có trùng hoặc bị lệch đồng hồ không.
- Kiểm tra source query có loại document mới nhất ra khỏi tập dữ liệu không.
- Kiểm tra Transform đã xử lý checkpoint mới nhất chưa.

### 11.3. Destination là dữ liệu dẫn xuất

Destination index là dữ liệu dẫn xuất từ source và cấu hình Transform. Cần xác định source nào là nguồn dữ liệu chuẩn, destination có thể rebuild hay không và ai chịu trách nhiệm kiểm tra tính nhất quán.

Không nên cập nhật thủ công document trong destination khi Transform vẫn đang quản lý nó. Thay đổi thủ công có thể bị lần chạy sau ghi đè hoặc làm destination không còn phản ánh đúng source.

Nếu dashboard cần một trường tính toán mới, hãy sửa Transform hoặc tạo destination projection mới theo quy trình versioning, sau đó chuyển consumer khi kết quả đã được xác minh.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Preview báo field không tồn tại | Mapping source khác dự kiến | Kiểm tra mapping và index pattern |
| Terms grouping lỗi hoặc không phù hợp | Dùng text field thay vì keyword | Dùng multi-field keyword hoặc mapping phù hợp |
| Transform không tạo destination | Thiếu quyền hoặc lỗi mapping | Đọc Transform Stats và cluster logs |
| Latest không chọn đúng document | Sort field không phản ánh thứ tự nghiệp vụ | Kiểm tra timestamp, sequence và tie |
| Destination không cập nhật | Sync field không tăng hoặc Transform chưa checkpoint | Kiểm tra sync field và checkpoint |
| Dữ liệu đến muộn không xuất hiện | Sync timestamp nằm ngoài vùng đã xử lý | Dùng ingestion/update timestamp và reconcile |
| Destination còn document đã xóa ở source | Source delete không được phát hiện như một thay đổi có timestamp | Thiết kế cleanup/rebuild hoặc trạng thái tombstone |
| Transform chạy chậm | Cardinality cao, page size, source load hoặc destination indexing | Kiểm tra stats, node resource và group_by |
| Checkpoint thất bại | Search/index failure hoặc cluster quá tải | Đọc failure details và xử lý nguyên nhân |
| Reset không giải quyết lỗi | Cấu hình hoặc quyền vẫn sai | Sửa lỗi gốc trước khi reset |

## 13. Bài thực hành

Tạo một bài lab gồm hai luồng dữ liệu.

### Lab A: Pivot doanh thu

Source index `orders-lab` có document với các trường:

- `order_id`: keyword.
- `customer_id`: keyword.
- `event_time`: date.
- `ingested_at`: date.
- `amount`: double.
- `status`: keyword.

Thực hiện:

1. Tạo source index và nạp ít nhất 100 đơn hàng cho nhiều khách hàng và nhiều ngày.
2. Tạo destination index `orders-by-day-lab`.
3. Dùng Transform Preview để kiểm tra group_by ngày/khách hàng.
4. Tạo batch pivot transform với order_count, revenue và average_order_value.
5. Start Transform và đợi trạng thái hoàn tất.
6. So sánh 3 nhóm ngẫu nhiên với aggregation trực tiếp trên source.
7. Tạo continuous transform dùng ingested_at làm sync field.
8. Thêm document mới, chờ checkpoint và kiểm tra destination.
9. Cập nhật một document cũ nhưng thay ingested_at, xác minh nhóm liên quan được cập nhật.
10. Xóa một document ở source, quan sát và ghi lại cách destination phản ánh giới hạn delete detection.

### Lab B: Latest trạng thái thiết bị

Source index `device-events-lab` có device_id, event_time, ingested_at, status và firmware.

Thực hiện:

1. Nạp nhiều event cho mỗi thiết bị.
2. Tạo latest transform với unique_key là device_id và sort là event_time.
3. Kiểm tra destination có đúng một document cho mỗi device.
4. Thêm event mới với event_time lớn hơn và ingested_at mới hơn.
5. Chờ checkpoint và xác minh destination cập nhật.
6. Tạo hai event có timestamp trùng nhau để đánh giá tính phù hợp của sort field.
7. Thử thêm tenant_id vào unique_key và kiểm tra các thiết bị trùng ID giữa tenant.
8. So sánh kết quả latest với truy vấn source được sắp xếp giảm dần.

Câu hỏi thảo luận:

- Pivot và latest khác nhau ở cấu trúc document destination như thế nào?
- Khi nào cần dùng ingestion timestamp làm sync field thay vì event timestamp?
- Vì sao delay không bảo đảm phát hiện mọi sự kiện đến muộn?
- Nếu source document bị xóa, vì sao destination có thể còn dữ liệu cũ?
- Tác động của cardinality group_by đến số document đích là gì?
- Vì sao preview không đủ để đánh giá hiệu năng production?
- Khi nào nên tạo Transform mới và destination mới thay vì sửa trực tiếp projection đang phục vụ ứng dụng?
- Làm thế nào chứng minh destination nhất quán với source?

## 14. Checklist đưa Transform vào production

- [ ] Đã xác định câu hỏi nghiệp vụ và chọn pivot hoặc latest phù hợp.
- [ ] Đã kiểm tra source mapping và field type.
- [ ] Đã chọn group_by, aggregation hoặc unique_key, sort đúng.
- [ ] Đã kiểm tra cardinality và ước lượng kích thước destination.
- [ ] Đã chạy Transform Preview và kiểm tra document mẫu.
- [ ] Đã chuẩn bị destination mapping, shard và lifecycle.
- [ ] Đã tách destination khỏi source pattern.
- [ ] Đã cấp quyền source, destination và Transform theo least privilege.
- [ ] Đã chọn batch hay continuous theo yêu cầu freshness.
- [ ] Đã chọn sync field biểu thị thời điểm ingest/update đáng tin cậy.
- [ ] Đã đặt delay và frequency theo số liệu thực tế.
- [ ] Đã thiết kế xử lý late arrival, update và delete.
- [ ] Đã theo dõi checkpoint, documents processed/indexed và failure.
- [ ] Đã đối chiếu kết quả với aggregation hoặc truy vấn source chuẩn.
- [ ] Đã chuẩn bị quy trình stop, start, reset và rebuild.
- [ ] Đã xác định source là nguồn dữ liệu chuẩn và destination là projection có thể tái tạo.

Transform giúp tạo projection phù hợp cho phân tích và truy vấn đọc. Pivot gom nhiều document thành các metric theo nhóm; latest giữ document mới nhất cho từng khóa thực thể. Để vận hành ổn định, cần chọn đúng cấu trúc đích, dùng sync field đáng tin cậy, theo dõi checkpoint và kiểm chứng kết quả với source. Hãy coi destination là dữ liệu dẫn xuất có thể rebuild theo một quy trình rõ ràng, thay vì một bản sao thay thế nguồn dữ liệu nghiệp vụ.

