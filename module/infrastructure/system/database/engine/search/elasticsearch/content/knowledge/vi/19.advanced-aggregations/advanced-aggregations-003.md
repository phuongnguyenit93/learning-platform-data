# Pipeline aggregation: derivative, cumulative_sum và moving_fn

## Mục tiêu bài học

Trong chương **Aggregation nâng cao** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, metric aggregation như `sum`, `avg` và `value_count` mô tả dữ liệu trong từng tập document. Khi phân tích chuỗi thời gian, ta thường cần đi xa hơn: mức thay đổi giữa hai kỳ, tổng tích lũy đến thời điểm hiện tại, hoặc xu hướng đã được làm mượt qua một cửa sổ gần nhất.

**Pipeline aggregation** giải quyết nhóm bài toán này bằng cách đọc kết quả của những aggregation khác và tính toán trên các bucket đã được tạo.

Sau bài học, bạn có thể:

1. Giải thích pipeline aggregation hoạt động trên kết quả aggregation và phân biệt nó với metric aggregation đọc trực tiếp document.
2. Hiểu phạm vi của parent pipeline aggregation và cách đặt nó bên trong multi-bucket aggregation.
3. Dùng `buckets_path` để tham chiếu metric hoặc pipeline input theo đúng tên aggregation.
4. Dùng `derivative` để tính mức thay đổi giữa các bucket liên tiếp và chuẩn hóa theo đơn vị thời gian.
5. Dùng `cumulative_sum` để tính tổng lũy kế qua các bucket.
6. Dùng `moving_fn` cùng Painless MovingFunctions để tính trung bình trượt, max/min hoặc hàm cửa sổ phù hợp.
7. Xử lý bucket rỗng, giá trị thiếu, `gap_policy`, `min_doc_count` và `extended_bounds`.
8. Kết hợp pipeline aggregation với `date_histogram`, `terms` và query filter.
9. Diễn giải đúng kết quả, kiểm tra bằng dataset đối chứng và tích hợp trong Java/Spring Data Elasticsearch.

Các ví dụ dùng Elasticsearch REST API trong Kibana Dev Tools. Pipeline aggregation được tính từ kết quả aggregation trong request; nó không ghi lại giá trị mới vào document. Cú pháp script, tham số và response cần được xác minh trên phiên bản cluster thực tế.

## 1. Pipeline aggregation giải quyết bài toán gì?

### 1.1. Metric aggregation tính trên document

Giả sử index lưu đơn hàng với field `amount` và `created_at`. Ta có thể tính tổng doanh thu theo ngày bằng `sum` nằm trong `date_histogram`:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Kết quả có một bucket cho mỗi ngày và một giá trị `daily_sales`. Đây là metric aggregation: nó đọc giá trị từ các document thuộc bucket rồi tính tổng.

### 1.2. Khi cần tính trên kết quả của bucket

Từ chuỗi doanh thu theo ngày, nghiệp vụ có thể hỏi:

- Doanh thu hôm nay tăng hay giảm bao nhiêu so với hôm qua?
- Tổng doanh thu lũy kế từ đầu kỳ đến ngày hiện tại là bao nhiêu?
- Trung bình doanh thu của ba ngày gần nhất là bao nhiêu?
- Xu hướng tăng trưởng có ổn định hay chỉ là một đỉnh đột biến?

Những phép tính này cần đọc các kết quả `daily_sales` của những bucket khác nhau. Pipeline aggregation làm việc đó:

- `derivative` tính chênh lệch giữa bucket hiện tại và bucket trước.
- `cumulative_sum` cộng dồn giá trị qua thứ tự bucket.
- `moving_fn` áp dụng hàm trên một cửa sổ gồm nhiều bucket gần nhau.

### 1.3. Luồng tính toán

```mermaid
flowchart TD
    A["Document trong index"] --> B["Query filter"]
    B --> C["Date histogram / Terms buckets"]
    C --> D["Metric aggregation: sum, avg, count"]
    D --> E["Pipeline aggregation"]
    E --> F["Derivative: chênh lệch"]
    E --> G["Cumulative sum: tổng lũy kế"]
    E --> H["Moving function: cửa sổ trượt"]
    F --> I["Aggregation response"]
    G --> I
    H --> I
```

Pipeline aggregation chạy sau khi các metric/bucket aggregation đầu vào đã tạo kết quả. Vì vậy, nó phụ thuộc vào cấu trúc bucket và tên metric đã khai báo.

### 1.4. Pipeline aggregation không đọc raw document lần nữa

Một pipeline aggregation không thay thế `sum`, `avg` hay `date_histogram`. Nó nhận đầu ra của chúng.

Ví dụ:

- `sum(amount)` tính doanh thu trong một ngày.
- `derivative(daily_sales)` lấy chuỗi doanh thu theo ngày rồi tính chênh lệch.
- `cumulative_sum(daily_sales)` lấy chuỗi doanh thu theo ngày rồi cộng dồn.

Nếu không có metric/bucket input phù hợp, pipeline aggregation không có dữ liệu để tính.

## 2. Cấu trúc và phạm vi của Pipeline Aggregation

### 2.1. Parent pipeline aggregation

Ba aggregation trong bài là parent pipeline aggregation. Chúng được khai báo bên trong một multi-bucket aggregation, nơi mỗi bucket chứa metric nguồn và kết quả pipeline tương ứng.

Ví dụ cấu trúc:

```json
{
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

`sales_by_day` tạo nhiều bucket. Trong mỗi bucket:

- `daily_sales` tính metric đầu vào.
- `daily_change` đọc metric đó và bucket liền trước.
- `running_sales` cộng giá trị hiện tại với các bucket trước.
- `moving_average` lấy một cửa sổ bucket và áp dụng hàm.

### 2.2. Khác với sibling pipeline aggregation

Elasticsearch có nhiều loại pipeline aggregation. Parent pipeline aggregation như derivative, cumulative sum và moving function tạo giá trị cho từng bucket của parent multi-bucket aggregation.

Sibling pipeline aggregation hoạt động trên các bucket con của một aggregation anh em và thường trả một kết quả tổng hợp ở cấp sibling. Ví dụ `stats_bucket` tính thống kê trên metric của nhiều bucket.

Trong bài này, ta tập trung vào parent pipeline vì cần một giá trị mới gắn với từng ngày hoặc từng nhóm thời gian.

### 2.3. Vì sao không đặt ở top-level?

`derivative`, `cumulative_sum` và `moving_fn` cần một chuỗi bucket để tính toán. Chúng phải được đặt trong aggregation cha tạo ra các bucket, chẳng hạn `date_histogram`, `histogram` hoặc `terms`.

Một request chỉ có:

```json
{
  "aggs": {
    "daily_change": {
      "derivative": {
        "buckets_path": "daily_sales"
      }
    }
  }
}
```

không có multi-bucket parent phù hợp và không phải cấu trúc hợp lệ cho những parent pipeline aggregation này.

## 3. buckets_path — tham chiếu dữ liệu đầu vào

### 3.1. Trỏ tới metric cùng bucket

`buckets_path` là đường dẫn tới aggregation mà pipeline cần đọc. Trong ví dụ:

```json
{
  "aggs": {
    "daily_sales": {
      "sum": {
        "field": "amount"
      }
    },
    "daily_change": {
      "derivative": {
        "buckets_path": "daily_sales"
      }
    }
  }
}
```

`daily_sales` là tên aggregation, không phải tên field trong mapping. Pipeline đọc kết quả của metric `daily_sales` trong từng bucket.

### 3.2. Trỏ tới metric lồng nhau

Nếu metric nằm bên trong bucket aggregation con, có thể dùng dấu `>` để đi qua cấp aggregation:

```json
{
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service"
      },
      "aggs": {
        "daily": {
          "date_histogram": {
            "field": "@timestamp",
            "fixed_interval": "1d"
          },
          "aggs": {
            "latency_avg": {
              "avg": {
                "field": "latency_ms"
              }
            },
            "latency_change": {
              "derivative": {
                "buckets_path": "latency_avg"
              }
            }
          }
        }
      }
    }
  }
}
```

Ở đây `latency_change` nằm trong `daily` nên path chỉ cần `latency_avg`. Nếu pipeline được đặt ở một cấp khác, đường dẫn phải đi qua đúng tên bucket aggregation, ví dụ `daily>latency_avg`.

### 3.3. Multi-value metric

Một số metric aggregation trả nhiều giá trị, chẳng hạn `stats` có `avg`, `min`, `max` và `sum`. Khi cần một giá trị cụ thể, thêm tên property sau dấu chấm:

```json
{
  "buckets_path": "latency_stats.avg"
}
```

Đừng trỏ vào một multi-value metric mà không chọn giá trị thành phần nếu pipeline yêu cầu một numeric input đơn.

### 3.4. Các path đặc biệt

Một số pipeline aggregation hỗ trợ path đặc biệt như `_count` để tham chiếu số document trong bucket. Ví dụ có thể tính derivative trên số đơn hàng mỗi ngày:

```json
{
  "orders_change": {
    "derivative": {
      "buckets_path": "_count"
    }
  }
}
```

`_count` là số document trong bucket, không phải tổng field số. Nếu cần doanh thu, hãy dùng metric `sum` trên `amount`.

## 4. Derivative Aggregation

### 4.1. Derivative là gì?

Derivative tính chênh lệch giữa giá trị của bucket hiện tại và bucket ngay trước nó:

```text
derivative hiện tại = metric hiện tại - metric trước
```

Với doanh thu theo ngày:

| Ngày | Doanh thu | Derivative |
|---|---:|---:|
| Ngày 1 | 100 | null |
| Ngày 2 | 150 | +50 |
| Ngày 3 | 120 | -30 |
| Ngày 4 | 180 | +60 |

Bucket đầu tiên không có bucket trước để so sánh nên derivative thường là `null`. Giá trị dương biểu thị tăng, âm biểu thị giảm, bằng 0 biểu thị không đổi.

Derivative là chênh lệch tuyệt đối, không phải phần trăm tăng trưởng. Muốn tính phần trăm thay đổi cần một phép tính bổ sung, thường dùng pipeline khác hoặc script phù hợp.

### 4.2. Cú pháp cơ bản

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

`daily_change.value` trong từng bucket là chênh lệch giữa `daily_sales` của bucket đó và bucket trước.

### 4.3. Chuẩn hóa theo đơn vị thời gian

Nếu bucket có khoảng thời gian cố định, có thể chỉ định `unit` để chuẩn hóa derivative theo một đơn vị thời gian:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "sales_per_day": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        }
      }
    }
  }
}
```

Khi dùng unit, response có thể chứa cả `value` và `normalized_value`. `value` là chênh lệch metric thô giữa hai bucket; `normalized_value` là giá trị đã điều chỉnh theo đơn vị thời gian được yêu cầu.

Ví dụ nếu hai bucket cách nhau một ngày, chênh lệch 50 đơn vị tương ứng 50 đơn vị/ngày. Nếu khoảng cách giữa các bucket khác nhau, chuẩn hóa giúp so sánh tốc độ thay đổi theo cùng đơn vị.

Với chuỗi thời gian, nên chọn interval và unit có ý nghĩa. Không dùng `unit` để biến một bucket không đều thành dữ liệu có chất lượng nếu timestamp hoặc bucket boundary vốn không phản ánh đúng kỳ đo.

### 4.4. Derivative trên số lượng đơn hàng

Có thể dùng `_count` thay vì metric sum:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "order_count_change": {
          "derivative": {
            "buckets_path": "_count"
          }
        }
      }
    }
  }
}
```

Nếu ngày hôm qua có 20 đơn và hôm nay có 27 đơn, derivative là +7 đơn. Nếu hôm nay còn 15 đơn, derivative là -5 đơn.

### 4.5. Derivative không phải tăng trưởng phần trăm

Với doanh thu từ 100 lên 150:

- Derivative là +50.
- Tăng trưởng tương đối là 50%.

Với doanh thu từ 1.000 lên 1.050:

- Derivative cũng là +50.
- Tăng trưởng tương đối chỉ là 5%.

Nếu dashboard cần tăng trưởng phần trăm, không được gắn nhãn derivative là `growth_rate`. Hãy tính tỷ lệ bằng phép toán bổ sung và xử lý trường hợp giá trị trước bằng 0.

### 4.6. Bucket đầu tiên và khoảng trống

Bucket đầu tiên không có giá trị trước nên derivative là null. Nếu metric của một bucket ở giữa bị thiếu, hành vi phụ thuộc `gap_policy` và metric đầu vào. Phần 8 sẽ giải thích cách tạo bucket rỗng và cách xử lý giá trị thiếu.

## 5. Cumulative Sum Aggregation

### 5.1. Cumulative sum là gì?

`cumulative_sum` tính tổng lũy kế theo thứ tự bucket:

```text
running_total hiện tại
    = running_total trước + metric hiện tại
```

Ví dụ:

| Ngày | Doanh thu ngày | Doanh thu lũy kế |
|---|---:|---:|
| Ngày 1 | 100 | 100 |
| Ngày 2 | 150 | 250 |
| Ngày 3 | 120 | 370 |
| Ngày 4 | 180 | 550 |

Metric nguồn là doanh thu trong từng bucket; cumulative sum cộng dồn qua các bucket.

### 5.2. Cú pháp

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

Mỗi bucket trả thêm `running_sales.value`. Bucket đầu tiên bắt đầu bằng metric của chính bucket đó; các bucket tiếp theo cộng thêm metric hiện tại.

### 5.3. Thứ tự bucket quyết định ý nghĩa

Cumulative sum chạy theo thứ tự bucket mà parent aggregation cung cấp. Với báo cáo thời gian, dùng `date_histogram` theo thứ tự thời gian tăng dần để giá trị lũy kế mang nghĩa từ quá khứ tới hiện tại.

Nếu bucket được sắp xếp theo một metric khác, tổng lũy kế vẫn cộng theo thứ tự bucket hiện tại nhưng có thể không còn mang nghĩa thời gian. Hãy xác định rõ thứ tự trước khi diễn giải.

### 5.4. Cumulative sum không phải tổng toàn kỳ

`sum` ở cấp tổng hợp có thể trả một tổng cho toàn bộ document trong phạm vi query. `cumulative_sum` trả một chuỗi tổng lũy kế theo từng bucket.

Dùng:
- `sum` nếu chỉ cần tổng doanh thu của cả khoảng.
- `cumulative_sum` nếu cần đường biểu diễn tổng doanh thu tích lũy theo ngày/tháng.
- `derivative` nếu cần chênh lệch giữa hai kỳ.

### 5.5. Cumulative sum với bucket không có document

Nếu date histogram tạo bucket rỗng và metric `sum` trả 0 cho bucket đó, tổng lũy kế giữ nguyên qua ngày không có doanh thu.

Ví dụ: doanh thu ngày 1 là 100, ngày 2 là 0, ngày 3 là 50 thì cumulative lần lượt là 100, 100, 150.

Đây là hành vi phù hợp khi không có document nghĩa là không có giao dịch. Với metric khác như `avg`, bucket rỗng có thể không có giá trị; cần chọn `gap_policy` theo nghiệp vụ.

## 6. Moving Function Aggregation

### 6.1. Moving function là gì?

Moving function áp dụng một hàm lên cửa sổ các bucket lân cận. Khi cửa sổ dịch qua chuỗi bucket, kết quả được tính lại tại từng vị trí.

Một số ứng dụng:

- Trung bình trượt để làm mượt biến động doanh thu.
- Max trượt để quan sát đỉnh trong một số kỳ gần nhất.
- Min trượt để quan sát mức thấp nhất.
- Tổng trượt để tính tổng trong một cửa sổ.
- Hàm tùy chỉnh để tạo chỉ báo theo nghiệp vụ.

`moving_fn` dùng script Painless và có thể gọi các hàm có sẵn trong `MovingFunctions`.

### 6.2. Cú pháp cơ bản

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

- `buckets_path`: metric cần đưa vào cửa sổ.
- `window`: số bucket trong cửa sổ.
- `script`: hàm Painless tính kết quả từ mảng `values`.
- `MovingFunctions.unweightedAvg(values)`: trung bình cộng không trọng số của các giá trị trong cửa sổ.

Với date histogram mỗi ngày, `window: 3` biểu diễn ba bucket ngày, không phải ba giờ hoặc một khoảng thời gian tự động suy ra từ timestamp.

### 6.3. Cửa sổ trượt được căn về bucket hiện tại

Moving window mặc định được căn về bucket hiện tại và nhìn ngược về các bucket trước. Với `window: 3`, kết quả ở ngày hiện tại sử dụng tối đa ba bucket: ngày hiện tại và hai bucket đứng trước.

Ví dụ chuỗi:

```text
100, 150, 0, 120, 180, 160, 220
```

Khi cửa sổ đủ ba bucket:
- Vị trí 3: (100 + 150 + 0) / 3 = 83,33.
- Vị trí 4: (150 + 0 + 120) / 3 = 90.
- Vị trí 5: (0 + 120 + 180) / 3 = 100.
- Vị trí 6: (120 + 180 + 160) / 3 = 153,33.
- Vị trí 7: (180 + 160 + 220) / 3 = 186,67.

Ở đầu chuỗi chưa đủ ba bucket để lấp đầy window. Hành vi cụ thể của các bucket đầu cần được kiểm tra trên phiên bản cluster đang dùng; không nên hard-code một giả định về partial window khi chưa xác minh response.

### 6.4. Những hàm MovingFunctions thường dùng

Ví dụ trung bình trượt:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.unweightedAvg(values)"
  }
}
```

Ví dụ giá trị lớn nhất trong cửa sổ:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.max(values)"
  }
}
```

Ví dụ tổng trong cửa sổ:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.sum(values)"
  }
}
```

Tên hàm và tham số có thể phụ thuộc phiên bản Elasticsearch. Kiểm tra API MovingFunctions của phiên bản mục tiêu trước khi dùng một hàm cụ thể trong production.

### 6.5. Moving average không phải cumulative average

Hai khái niệm dễ nhầm:

- **Moving average:** chỉ dùng một cửa sổ hữu hạn gần nhất, ví dụ ba ngày.
- **Cumulative average:** tính trung bình từ đầu chuỗi đến bucket hiện tại.

`moving_fn` với `window: 3` sẽ bỏ các bucket cũ ra khỏi cửa sổ khi thời gian tiến lên. `cumulative_sum` không bỏ giá trị cũ; nó giữ tổng tích lũy từ đầu chuỗi.

### 6.6. Moving function và dữ liệu có nhịp không đều

`window` đếm bucket, không đếm số mili giây. Nếu date histogram dùng `calendar_interval: 1M`, window 3 là ba bucket tháng. Nếu bucket có khoảng thời gian không đều hoặc dữ liệu thiếu bucket, cần hiểu cách tạo bucket trước khi diễn giải.

Với chuỗi thời gian, hãy dùng histogram có interval phù hợp và tạo các bucket rỗng nếu nghiệp vụ yêu cầu một chuỗi liên tục.

## 7. Kết hợp ba Pipeline Aggregation trong cùng request

### 7.1. Ví dụ hoàn chỉnh theo ngày

```http
GET /orders/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "order": {
          "_key": "asc"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_7d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 7,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

Request này:
1. Chỉ xét đơn hàng paid.
2. Nhóm doanh thu theo ngày.
3. Tính doanh thu mỗi ngày.
4. Tính mức thay đổi so với ngày trước.
5. Tính tổng doanh thu lũy kế.
6. Tính trung bình trượt trên tối đa bảy bucket gần nhất.

`size: 0` chỉ ẩn danh sách hit trong response; nó không ngăn aggregation chạy trên tập document đã được query chọn.

### 7.2. Đặt pipeline trong Terms bucket

Nếu muốn tính riêng theo từng service:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service",
        "size": 10
      },
      "aggs": {
        "sales_by_day": {
          "date_histogram": {
            "field": "created_at",
            "fixed_interval": "1d",
            "min_doc_count": 0
          },
          "aggs": {
            "daily_sales": {
              "sum": {
                "field": "amount"
              }
            },
            "daily_change": {
              "derivative": {
                "buckets_path": "daily_sales"
              }
            },
            "running_sales": {
              "cumulative_sum": {
                "buckets_path": "daily_sales"
              }
            },
            "moving_avg": {
              "moving_fn": {
                "buckets_path": "daily_sales",
                "window": 3,
                "script": "MovingFunctions.unweightedAvg(values)"
              }
            }
          }
        }
      }
    }
  }
}
```

Mỗi service có chuỗi bucket thời gian và pipeline result riêng. Cần lưu ý terms aggregation chỉ tạo bucket cho các term được trả về theo size/order; nếu service không nằm trong bucket được chọn, nó không có kết quả trong response.

### 7.3. Query filter giới hạn phạm vi pipeline

Aggregation hoạt động trên tập document sau khi query được áp dụng. Ví dụ lọc môi trường production:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "prod" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

Pipeline không tự biết đâu là production, staging hay đơn hàng hợp lệ. Hãy áp dụng filter đúng trước khi tạo bucket.

### 7.4. Phân biệt query filter và pipeline output

- Query filter quyết định document nào tham gia aggregation.
- Bucket aggregation chia tập document thành nhóm.
- Metric aggregation tính số liệu trong từng nhóm.
- Pipeline aggregation biến đổi chuỗi metric đã tính.

Không dùng derivative hoặc moving average như điều kiện lọc document. Chúng là phép tính trên bucket response, không phải query chạy trên từng document.

## 8. Bucket rỗng, gap_policy và extended_bounds

### 8.1. Vì sao bucket rỗng quan trọng?

Một chuỗi thời gian có thể không có document trong một ngày. Nếu date histogram chỉ tạo bucket cho ngày có dữ liệu, chuỗi trả về sẽ bỏ qua ngày đó.

Ví dụ dữ liệu:

```text
Ngày 1: 100
Ngày 2: 150
Ngày 4: 120
```

Nếu không tạo bucket ngày 3, derivative giữa ngày 2 và ngày 4 sẽ tính trên hai bucket liền kề trong response. Nó không tự biết rằng đã có một ngày lịch bị bỏ qua.

Nếu cần chuỗi ngày liên tục, dùng `min_doc_count: 0` và `extended_bounds`.

### 8.2. Tạo bucket rỗng bằng min_doc_count và extended_bounds

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

`min_doc_count: 0` cho phép tạo bucket rỗng giữa các bucket có dữ liệu. `extended_bounds` yêu cầu mở rộng phạm vi bucket tới ngày đầu/cuối chỉ định, kể cả khi không có document ở biên.

Extended bounds không phải query filter. Nó không thay đổi document nào được chọn; nó điều khiển phạm vi bucket được tạo.

### 8.3. Gap Policy

Pipeline aggregation có thể gặp metric value bị thiếu trong một bucket. `gap_policy` quy định cách xử lý:

| Giá trị | Ý nghĩa |
|---|---|
| `skip` | Bỏ qua giá trị thiếu khi pipeline tính toán |
| `insert_zeros` | Thay giá trị thiếu bằng 0 |

Ví dụ:

```json
{
  "moving_avg": {
    "moving_fn": {
      "buckets_path": "average_latency",
      "window": 3,
      "script": "MovingFunctions.unweightedAvg(values)",
      "gap_policy": "skip"
    }
  }
}
```

Nếu bucket không có giá trị average latency, `skip` không đưa giá trị thiếu đó vào hàm. Với `insert_zeros`, bucket thiếu được xem như 0, làm thay đổi trung bình hoặc derivative.

Chọn policy theo ý nghĩa metric:
- Doanh thu không phát sinh trong ngày có thể được xem là 0 nếu bucket đã được tạo đúng.
- Latency không có request thường là “không có quan sát”, không phải latency 0 ms.
- Số đơn hàng của ngày không có document có thể là 0 nếu dataset đầy đủ.

### 8.4. Empty bucket khác missing metric

Đây là điểm quan trọng:

- `min_doc_count: 0` tạo bucket thời gian rỗng.
- Metric `sum` trên bucket rỗng thường có giá trị 0.
- Metric `avg` trên bucket không có giá trị thường không có kết quả số.
- `gap_policy` xử lý giá trị thiếu mà pipeline nhận được; nó không tự tạo ngày lịch bị thiếu.

Nếu sum của bucket rỗng đã là 0, `gap_policy: skip` không biến nó thành missing. Nó vẫn là giá trị 0 hợp lệ trong chuỗi.

### 8.5. Calendar interval và fixed interval

`fixed_interval` dùng khoảng thời gian cố định như `1h`, `1d`. `calendar_interval` dùng đơn vị lịch như ngày/tháng và có thể chịu ảnh hưởng của lịch, múi giờ và daylight saving time.

Khi tính derivative theo thời gian, hãy xác định bucket thực tế và đơn vị chuẩn hóa. Khi dùng moving window, nhớ rằng window đếm số bucket, không đếm số ngày tuyệt đối nếu bucket calendar có độ dài thay đổi.

## 9. Thực hành: phân tích doanh thu theo ngày

Bài lab dùng Kibana Dev Tools Console. Index riêng là `es-lab-pipeline-003`. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-pipeline-003
```

Nếu index đã tồn tại, chọn tên khác chưa sử dụng và thay thống nhất trong tất cả request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### 9.1. Tạo mapping

```http
PUT /es-lab-pipeline-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "service": {
        "type": "keyword"
      },
      "environment": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "latency_ms": {
        "type": "long"
      },
      "@timestamp": {
        "type": "date"
      }
    }
  }
}
```

Field:
- `service`: nhóm dịch vụ.
- `environment`: môi trường.
- `status`: trạng thái event.
- `amount`: doanh thu/giá trị giao dịch.
- `latency_ms`: độ trễ để minh họa metric average có bucket thiếu.
- `@timestamp`: thời điểm giao dịch.

Kiểm tra mapping:

```http
GET /es-lab-pipeline-003/_mapping
```

### 9.2. Nạp dữ liệu đối chứng

Catalog có một ngày không phát sinh giao dịch ở ngày 3. Search không có giao dịch ở ngày 4. Một ngày có thể có nhiều giao dịch, nên metric sum phải cộng tất cả document trong ngày.

```http
POST /es-lab-pipeline-003/_bulk
{"index":{"_id":"c01"}}
{"service":"catalog","environment":"prod","status":"paid","amount":100,"latency_ms":100,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"c02"}}
{"service":"catalog","environment":"prod","status":"paid","amount":100,"latency_ms":120,"@timestamp":"2026-11-02T10:00:00Z"}
{"index":{"_id":"c03"}}
{"service":"catalog","environment":"prod","status":"paid","amount":50,"latency_ms":80,"@timestamp":"2026-11-02T15:00:00Z"}
{"index":{"_id":"c04"}}
{"service":"catalog","environment":"prod","status":"paid","amount":120,"latency_ms":140,"@timestamp":"2026-11-04T10:00:00Z"}
{"index":{"_id":"c05"}}
{"service":"catalog","environment":"prod","status":"paid","amount":180,"latency_ms":180,"@timestamp":"2026-11-05T10:00:00Z"}
{"index":{"_id":"c06"}}
{"service":"catalog","environment":"prod","status":"paid","amount":160,"latency_ms":160,"@timestamp":"2026-11-06T10:00:00Z"}
{"index":{"_id":"c07"}}
{"service":"catalog","environment":"prod","status":"paid","amount":220,"latency_ms":220,"@timestamp":"2026-11-07T10:00:00Z"}
{"index":{"_id":"s01"}}
{"service":"search","environment":"prod","status":"paid","amount":80,"latency_ms":80,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"s02"}}
{"service":"search","environment":"prod","status":"paid","amount":90,"latency_ms":90,"@timestamp":"2026-11-02T10:00:00Z"}
{"index":{"_id":"s03"}}
{"service":"search","environment":"prod","status":"paid","amount":110,"latency_ms":110,"@timestamp":"2026-11-03T10:00:00Z"}
{"index":{"_id":"s04"}}
{"service":"search","environment":"prod","status":"paid","amount":130,"latency_ms":130,"@timestamp":"2026-11-05T10:00:00Z"}
{"index":{"_id":"s05"}}
{"service":"search","environment":"prod","status":"paid","amount":150,"latency_ms":150,"@timestamp":"2026-11-06T10:00:00Z"}
{"index":{"_id":"s06"}}
{"service":"search","environment":"prod","status":"paid","amount":140,"latency_ms":140,"@timestamp":"2026-11-07T10:00:00Z"}

```

Bulk API nhận NDJSON: mỗi dòng action đi kèm một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` cùng từng `items[].index`; HTTP 200 không bảo đảm tất cả item đều thành công.

Refresh và đếm:

```http
POST /es-lab-pipeline-003/_refresh
GET /es-lab-pipeline-003/_count
```

Kỳ vọng `count: 13`. Trong đó catalog có 7 document, search có 6 document. Nếu count khác 13, xử lý lỗi ingest trước khi chạy pipeline query.

### 9.3. T01 — Derivative, cumulative sum và moving average cho catalog

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "service": "catalog" } },
        { "term": { "environment": "prod" } },
        { "term": { "status": "paid" } }
      ]
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "time_zone": "UTC",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        },
        "order": {
          "_key": "asc"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

Expected daily sales, derivative và cumulative sum:

| Ngày | Daily sales | Derivative | Cumulative sum |
|---|---:|---:|---:|
| 2026-11-01 | 100 | null | 100 |
| 2026-11-02 | 150 | +50 | 250 |
| 2026-11-03 | 0 | -150 | 250 |
| 2026-11-04 | 120 | +120 | 370 |
| 2026-11-05 | 180 | +60 | 550 |
| 2026-11-06 | 160 | -20 | 710 |
| 2026-11-07 | 220 | +60 | 930 |

Ngày 3 không có document. Nhờ `min_doc_count: 0`, bucket ngày 3 vẫn xuất hiện; `sum` của bucket rỗng là 0. Derivative ngày 3 vì thế là 0 - 150 = -150; ngày 4 là 120 - 0 = +120.

Moving average ba bucket khi cửa sổ đã đủ:

| Ngày kết thúc cửa sổ | Ba giá trị | Moving average |
|---|---|---:|
| 2026-11-03 | 100, 150, 0 | 83,33 |
| 2026-11-04 | 150, 0, 120 | 90 |
| 2026-11-05 | 0, 120, 180 | 100 |
| 2026-11-06 | 120, 180, 160 | 153,33 |
| 2026-11-07 | 180, 160, 220 | 186,67 |

Các giá trị đầu chuỗi có thể được tính với số bucket sẵn có nhỏ hơn window; tập trung kiểm tra những cửa sổ đủ ba bucket để đối chiếu công thức rõ ràng.

### 9.4. T02 — Pipeline riêng cho search service

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "search"
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

Expected chuỗi metric:

| Ngày | Daily sales | Derivative | Cumulative sum |
|---|---:|---:|---:|
| 2026-11-01 | 80 | null | 80 |
| 2026-11-02 | 90 | +10 | 170 |
| 2026-11-03 | 110 | +20 | 280 |
| 2026-11-04 | 0 | -110 | 280 |
| 2026-11-05 | 130 | +130 | 410 |
| 2026-11-06 | 150 | +20 | 560 |
| 2026-11-07 | 140 | -10 | 700 |

Ngày 4 là bucket rỗng được tạo bởi histogram. Moving average ba bucket khi đủ cửa sổ:

| Ngày kết thúc cửa sổ | Ba giá trị | Moving average |
|---|---|---:|
| 2026-11-03 | 80, 90, 110 | 93,33 |
| 2026-11-04 | 90, 110, 0 | 66,67 |
| 2026-11-05 | 110, 0, 130 | 80 |
| 2026-11-06 | 0, 130, 150 | 93,33 |
| 2026-11-07 | 130, 150, 140 | 140 |

### 9.5. T03 — Pipeline lồng trong Terms theo service

Request sau tính chuỗi doanh thu cho từng service trong cùng một lần search:

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service",
        "size": 10
      },
      "aggs": {
        "sales_by_day": {
          "date_histogram": {
            "field": "@timestamp",
            "fixed_interval": "1d",
            "min_doc_count": 0,
            "extended_bounds": {
              "min": "2026-11-01",
              "max": "2026-11-07"
            }
          },
          "aggs": {
            "daily_sales": {
              "sum": {
                "field": "amount"
              }
            },
            "daily_change": {
              "derivative": {
                "buckets_path": "daily_sales"
              }
            },
            "running_sales": {
              "cumulative_sum": {
                "buckets_path": "daily_sales"
              }
            }
          }
        }
      }
    }
  }
}
```

Kỳ vọng có hai bucket service: `catalog` và `search`. Mỗi bucket có bảy bucket ngày và pipeline output riêng. Doanh thu lũy kế cuối kỳ lần lượt là 930 và 700.

### 9.6. T04 — Moving function trên average latency và gap policy

Doanh thu ngày không có giao dịch có thể mang nghĩa 0. Latency ngày không có request lại không nên được hiểu là 0 ms. Với metric `avg`, ngày không có document có thể không có giá trị số để moving function xử lý.

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "search"
    }
  },
  "aggs": {
    "latency_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "average_latency": {
          "avg": {
            "field": "latency_ms"
          }
        },
        "moving_latency_skip": {
          "moving_fn": {
            "buckets_path": "average_latency",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)",
            "gap_policy": "skip"
          }
        },
        "moving_latency_zero": {
          "moving_fn": {
            "buckets_path": "average_latency",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)",
            "gap_policy": "insert_zeros"
          }
        }
      }
    }
  }
}
```

So sánh hai kết quả ở ngày 4:
- `skip` bỏ qua giá trị average latency thiếu khi tính cửa sổ.
- `insert_zeros` xem giá trị thiếu là 0 và làm trung bình thấp đi.

Với ngày không có request, `skip` thường phản ánh đúng nghĩa “không có quan sát”. Không dùng `insert_zeros` nếu 0 ms không phải một phép đo hợp lệ trong nghiệp vụ.

### 9.7. T05 — Derivative chuẩn hóa theo ngày

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "catalog"
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "change_per_day": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        }
      }
    }
  }
}
```

Với interval 1 ngày, normalized derivative theo ngày có cùng độ lớn số học với chênh lệch bucket trong fixture. Kiểm tra response của từng bucket để phân biệt `value` và `normalized_value` nếu unit được áp dụng.

### 9.8. T06 — Pipeline trên document count

Có thể tính số document thay đổi theo ngày:

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "catalog"
    }
  },
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "order_count_change": {
          "derivative": {
            "buckets_path": "_count"
          }
        },
        "running_order_count": {
          "cumulative_sum": {
            "buckets_path": "_count"
          }
        }
      }
    }
  }
}
```

Với catalog, số đơn theo ngày là 1, 2, 0, 1, 1, 1, 1. Số lượng đơn lũy kế cuối ngày 7 là 7. Derivative là null, +1, -2, +1, 0, 0, 0.

### 9.9. Bảng kiểm tra kết quả

| Test | Mục tiêu | Kết quả cần xác nhận |
|---|---|---|
| T01 | Catalog sales pipeline | Daily sales, derivative, cumulative và moving average khớp bảng |
| T02 | Search sales pipeline | Ngày 4 có bucket 0; cumulative cuối kỳ 700 |
| T03 | Terms + date histogram | Hai service, mỗi service bảy bucket ngày |
| T04 | Gap policy với avg latency | Skip và insert_zeros cho kết quả khác ở ngày thiếu |
| T05 | Derivative unit | Response có chênh lệch và giá trị chuẩn hóa theo ngày |
| T06 | Pipeline trên _count | Catalog có 7 document; running count cuối kỳ bằng 7 |

Đối chiếu cả số lượng bucket, key ngày, metric đầu vào và pipeline output. Nếu chỉ nhìn một giá trị cumulative cuối cùng, có thể bỏ sót việc một bucket rỗng hoặc một ngày bị thiếu.

## 10. Diễn giải kết quả trong dashboard

### 10.1. Derivative dương và âm

Derivative dương có nghĩa metric tăng so với bucket trước; derivative âm có nghĩa giảm. Nó không giải thích nguyên nhân.

Nếu doanh thu giảm, cần kiểm tra thêm số đơn, giá trị trung bình mỗi đơn, traffic, campaign và chất lượng ingest. Không kết luận doanh nghiệp suy giảm chỉ từ derivative của một ngày.

### 10.2. Cumulative sum

Cumulative sum phù hợp với biểu đồ tiến độ trong kỳ:
- Doanh thu lũy kế tháng.
- Số đơn tích lũy.
- Số sự kiện tích lũy.
- Tổng dung lượng đã xử lý trong một đợt.

Nếu mỗi dashboard có phạm vi thời gian khác nhau, điểm bắt đầu cumulative cũng khác. Hãy ghi rõ ngày bắt đầu và filter.

### 10.3. Moving function

Moving average giúp giảm nhiễu của chuỗi nhưng có độ trễ: một thay đổi đột ngột có thể được làm mượt và xuất hiện chậm hơn trong chỉ báo. Window nhỏ phản ứng nhanh hơn nhưng nhiễu hơn; window lớn mượt hơn nhưng chậm hơn.

Không dùng moving average làm dữ liệu gốc. Nên hiển thị cùng metric thô để người đọc thấy cả xu hướng và biến động thực.

### 10.4. Đơn vị và độ dài bucket

Nếu doanh thu tính bằng VND, derivative cũng có đơn vị VND trên bucket hoặc VND/ngày khi normalize theo ngày. Moving average cũng giữ đơn vị VND.

Nếu metric là latency ms:
- Derivative có đơn vị ms trên bucket hoặc ms/đơn vị thời gian.
- Moving average giữ đơn vị ms.

Không trộn field có đơn vị khác nhau vào cùng một pipeline chỉ vì cả hai đều là numeric.

## 11. Hiệu năng và vận hành

### 11.1. Pipeline aggregation vẫn cần bucket input

Chi phí tổng thể phụ thuộc:
- Số document tham gia query.
- Số bucket tạo ra.
- Số metric aggregation trong mỗi bucket.
- Số pipeline aggregation.
- Kích thước cửa sổ của moving function.
- Số cấp bucket lồng nhau.

Pipeline không làm biến mất chi phí của aggregation đầu vào. Nếu terms tạo hàng nghìn bucket và mỗi bucket có date histogram, số bucket con có thể tăng rất nhanh.

### 11.2. Giới hạn bucket

Theo dõi giới hạn `search.max_buckets` của cluster. Không tạo date histogram quá mịn trên khoảng thời gian dài nếu không cần thiết. Ví dụ bucket từng giây trong nhiều tháng có thể tạo lượng bucket lớn trước cả khi pipeline tính toán.

Hãy chọn interval phù hợp với mục tiêu dashboard và dùng filter thời gian để giới hạn dữ liệu.

### 11.3. Moving window và số bucket

`window` lớn hơn đồng nghĩa mỗi kết quả cần xem xét nhiều giá trị hơn. Trên số bucket lớn, nhiều pipeline và nhiều nhóm, chi phí tổng hợp tăng theo quy mô. Chọn window theo mục tiêu phân tích, không tăng tùy tiện.

### 11.4. Script và MovingFunctions

`moving_fn` dùng script. Các hàm MovingFunctions có sẵn giúp tránh phải tự viết thuật toán cho những phép tính phổ biến. Với script tùy chỉnh:
- Giữ script ngắn và xác định.
- Tránh vòng lặp không cần thiết.
- Kiểm tra kiểu dữ liệu và giá trị thiếu.
- Thử trên tập dữ liệu đại diện.
- Theo dõi thời gian aggregation và giới hạn script của cluster.

### 11.5. Không lưu pipeline output thành field tự động

Pipeline aggregation tạo kết quả trong response. Nó không cập nhật document hoặc tạo field mới trong mapping. Nếu cần lưu chỉ số theo kỳ để dùng cho hệ thống khác, ứng dụng có thể đọc kết quả và ghi vào một index summary riêng theo quy trình idempotent.

Đừng nhầm output của pipeline aggregation với ingest pipeline. Ingest pipeline xử lý document khi ingest; aggregation pipeline xử lý kết quả nhóm trong lúc search.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pipeline aggregation báo không tìm thấy buckets_path | Sai tên aggregation hoặc sai cấp lồng | Kiểm tra tên metric và vị trí pipeline |
| Derivative bucket đầu là null | Không có bucket trước để tính chênh lệch | Đây là hành vi bình thường |
| Derivative tính qua hai ngày không liên tiếp | Histogram không tạo bucket rỗng | Dùng min_doc_count 0 và extended_bounds nếu cần |
| Cumulative sum giữ nguyên ở ngày không có doanh thu | Sum của bucket rỗng là 0 | Kiểm tra bucket key và metric nguồn |
| Moving average giảm mạnh ở ngày không có dữ liệu | Gap được insert thành 0 hoặc metric sum trả 0 | Chọn gap policy và metric phù hợp |
| Moving function không trả giá trị như mong đợi | Window, script, bucket order hoặc gap policy | Kiểm tra values trong cửa sổ và phiên bản |
| Pipeline đặt ở top-level không hợp lệ | Thiếu multi-bucket parent | Đặt trong date_histogram/terms/histogram |
| Cumulative sum không theo thời gian | Parent buckets được sắp xếp theo metric | Sắp xếp bucket theo key thời gian tăng dần |
| Derivative có đơn vị khó hiểu | Chưa chuẩn hóa hoặc unit không khớp interval | Xác định bucket interval và unit |
| Tổng lũy kế bị nhân đôi | Dữ liệu trùng hoặc document bị ingest lặp | Kiểm tra ID, ingest idempotency và filter |
| Kết quả thiếu ngày đầu/cuối | Không có bucket ở biên | Dùng extended_bounds và kiểm tra time range |
| Aggregation vượt giới hạn bucket | Quá nhiều terms/date buckets lồng nhau | Giảm cardinality, tăng interval hoặc thu hẹp phạm vi |
| Script lỗi | Script syntax/API không tương thích phiên bản | Kiểm tra MovingFunctions/Painless của cluster |
| Giá trị avg ở bucket rỗng là null | Không có observation để tính average | Chọn skip/insert_zeros theo semantics |

### Checklist trước khi đưa pipeline aggregation vào production

```text
[ ] Có multi-bucket aggregation làm parent?
[ ] buckets_path trỏ đúng metric và đúng cấp?
[ ] Bucket order có phù hợp với ý nghĩa chuỗi?
[ ] Derivative đã hiểu bucket đầu null?
[ ] Unit có khớp interval và đơn vị metric?
[ ] Cumulative sum bắt đầu ở đúng bucket?
[ ] Moving window được hiểu là số bucket?
[ ] Bucket rỗng được tạo khi cần bằng min_doc_count/extended_bounds?
[ ] gap_policy phù hợp với ý nghĩa missing?
[ ] Không nhầm sum rỗng bằng 0 với avg thiếu giá trị?
[ ] Số bucket và cardinality nằm trong giới hạn?
[ ] Script đã được kiểm tra trên phiên bản cluster?
[ ] Dashboard hiển thị đơn vị và phạm vi thời gian?
[ ] Kết quả đã được so sánh với dataset đối chứng?
```

## 13. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, pipeline aggregation được gửi như một phần của Search request. Elasticsearch Java API Client và Spring Data Elasticsearch cung cấp các abstraction khác nhau tùy phiên bản; cấu trúc Query DSL và semantics của aggregation vẫn giống REST API.

Một quy trình triển khai:

1. Xác định index mapping cho timestamp và metric numeric.
2. Tạo query filter để giới hạn trạng thái, môi trường và khoảng thời gian.
3. Tạo multi-bucket aggregation, thường là date histogram hoặc terms kết hợp date histogram.
4. Khai báo metric nguồn như sum/avg/value_count.
5. Khai báo derivative, cumulative_sum hoặc moving_fn với buckets_path trỏ đúng metric.
6. Đọc từng bucket key và các pipeline result từ aggregation response.
7. Chuyển giá trị null thành trạng thái “không có phép so sánh” thay vì ép về 0.
8. Gắn đơn vị, interval và filter context vào DTO/dashboard.
9. Viết integration test với fixture có bucket rỗng, bucket nhiều document và bucket tăng/giảm.

Nếu dùng Spring Data Elasticsearch, có thể xây Search request bằng NativeQuery/ElasticsearchOperations hoặc Java API Client tùy phiên bản. Khi abstraction không biểu diễn được một pipeline option, dùng native aggregation phù hợp với dependency của dự án. Tránh sao chép builder API từ phiên bản khác mà chưa kiểm tra compile/runtime.

Response pipeline aggregation thường chứa giá trị metric trong từng bucket. DTO nên giữ:
- Bucket key/key_as_string.
- Metric nguồn.
- Derivative value và normalized value nếu có.
- Cumulative value.
- Moving function value.
- Đơn vị và window.
- Trạng thái missing/null.

Không chỉ trả một con số đã làm mượt nếu người dùng cần đối chiếu với metric gốc.

## 14. Câu hỏi tự kiểm tra

1. Pipeline aggregation đọc dữ liệu từ đâu?
2. Parent pipeline aggregation khác sibling pipeline aggregation như thế nào?
3. Vì sao derivative, cumulative_sum và moving_fn cần multi-bucket parent?
4. `buckets_path` trỏ tới tên field hay tên aggregation?
5. Dùng path nào để lấy trường avg của một stats aggregation?
6. Derivative tính phép toán gì?
7. Vì sao derivative của bucket đầu tiên là null?
8. `unit` trong derivative dùng để làm gì?
9. Derivative có phải phần trăm tăng trưởng không?
10. Cumulative sum khác sum toàn kỳ như thế nào?
11. Vì sao thứ tự bucket ảnh hưởng cumulative sum?
12. `moving_fn.window` đếm số gì?
13. Moving average khác cumulative average như thế nào?
14. `MovingFunctions.unweightedAvg(values)` làm phép tính gì?
15. `min_doc_count: 0` và `extended_bounds` có vai trò gì?
16. `gap_policy: skip` khác `insert_zeros` như thế nào?
17. Vì sao bucket rỗng có thể có sum bằng 0 nhưng avg lại thiếu giá trị?
18. Pipeline aggregation có cập nhật document trong index không?
19. Vì sao cần giới hạn số bucket khi lồng terms và date_histogram?
20. Khi tích hợp Java/Spring Data Elasticsearch, cần kiểm thử những trường hợp nào?

**Đáp án định hướng:**

1. Từ kết quả của bucket/metric aggregation đã chạy trong cùng Search request.
2. Parent pipeline tạo kết quả theo từng bucket của parent; sibling pipeline tổng hợp trên các bucket anh em.
3. Vì chúng cần một chuỗi bucket để so sánh, cộng dồn hoặc lấy cửa sổ.
4. Tên aggregation.
5. `stats_name.avg`.
6. Giá trị metric hiện tại trừ giá trị metric của bucket trước.
7. Không có bucket trước để so sánh.
8. Chuẩn hóa chênh lệch theo đơn vị thời gian.
9. Không; derivative là chênh lệch tuyệt đối.
10. Sum trả một tổng; cumulative_sum trả chuỗi tổng lũy kế theo bucket.
11. Pipeline cộng theo thứ tự bucket được cung cấp.
12. Số bucket trong cửa sổ.
13. Moving average chỉ dùng cửa sổ hữu hạn; cumulative average dùng toàn bộ từ đầu chuỗi.
14. Trung bình cộng không trọng số của các giá trị trong window.
15. Tạo bucket rỗng và mở rộng phạm vi bucket tới hai biên yêu cầu.
16. Skip bỏ qua giá trị thiếu; insert_zeros thay giá trị thiếu bằng 0.
17. Sum của tập rỗng thường là 0; avg không có mẫu để tính nên không có giá trị số.
18. Không; nó chỉ tạo kết quả trong aggregation response.
19. Vì số bucket và cấu trúc tóm tắt tăng theo cardinality và interval.
20. Bucket đầu null, ngày thiếu, nhiều document/ngày, thứ tự bucket, gap policy, đơn vị và response null.

## 15. Ghi nhớ

**Pipeline aggregation tính toán trên kết quả của aggregation khác.** `derivative` cho biết metric thay đổi bao nhiêu giữa hai bucket; `cumulative_sum` tạo tổng lũy kế; `moving_fn` áp dụng hàm trên cửa sổ bucket gần nhất. Cả ba cần multi-bucket parent và một `buckets_path` trỏ tới metric số phù hợp.

Với chuỗi thời gian, hãy tạo bucket theo interval có ý nghĩa, giữ thứ tự thời gian, quyết định rõ cách xử lý ngày không có dữ liệu và phân biệt giá trị 0 với giá trị thiếu. Kiểm tra pipeline bằng fixture có bucket rỗng, metric tăng/giảm và nhiều document trong cùng kỳ. Trong Java/Spring Data Elasticsearch, giữ cả metric gốc lẫn pipeline output trong response model để dashboard có thể giải thích được biến động thay vì chỉ hiển thị một con số đã biến đổi.

