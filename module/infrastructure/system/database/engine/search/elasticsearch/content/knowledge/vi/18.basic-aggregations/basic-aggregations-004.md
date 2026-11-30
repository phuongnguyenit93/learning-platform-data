# Percentiles, percentile_ranks và diễn giải phân bố

## Mục tiêu bài học

Trong chương **Aggregation cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, những số liệu như trung bình và tổng có thể che khuất hành vi ở phần đuôi của phân bố. Với hệ thống tìm kiếm, API hoặc pipeline xử lý dữ liệu, người vận hành thường cần biết 50%, 90%, 95% hoặc 99% request hoàn thành trong bao lâu, hay một ngưỡng latency cụ thể đang tốt hơn bao nhiêu phần trăm quan sát.

Elasticsearch cung cấp hai metric aggregation bổ sung cho nhau:

- **`percentiles`** nhận một danh sách percentile và trả về giá trị tương ứng trong phân bố.
- **`percentile_ranks`** nhận một danh sách giá trị ngưỡng và trả về percentile rank của từng ngưỡng.

Sau bài học, bạn có thể:

1. Giải thích percentile, percentile rank, median, p90, p95 và p99 bằng ngôn ngữ nghiệp vụ.
2. Dùng `percentiles` để ước lượng ngưỡng giá trị tại các percentile cần theo dõi.
3. Dùng `percentile_ranks` để ước lượng tỷ lệ quan sát nằm dưới hoặc bằng một ngưỡng.
4. Phân biệt hai hướng truy vấn: percentile → giá trị và giá trị → percentile rank.
5. Hiểu tính gần đúng của kết quả, vai trò của T-Digest và HDR Histogram.
6. Điều chỉnh `percents`, `values`, `keyed`, `tdigest.compression` và `hdr.number_of_significant_value_digits`.
7. Kết hợp percentile aggregation với query filter và bucket aggregation để phân tích từng nhóm.
8. Xử lý field thiếu, field đa trị, dữ liệu ngoại lai và các trường hợp phân bố lệch.
9. Diễn giải đúng kết quả trong dashboard, SLO và ứng dụng Java/Spring Data Elasticsearch.

Các ví dụ sử dụng Elasticsearch REST API trong Kibana Dev Tools. Kết quả percentile là ước lượng; độ chính xác phụ thuộc thuật toán, cấu hình, số lượng dữ liệu và cách dữ liệu được phân phối trên shard.

## 1. Vì sao cần nhìn vào phân bố?

Giả sử một API xử lý 1.000 request. Thời gian phản hồi phần lớn nằm trong khoảng 80–200 ms, nhưng một số request chậm tới vài giây. Trung bình có thể tăng, nhưng nó không cho biết người dùng ở phần lớn trường hợp đang trải nghiệm thế nào và phần đuôi chậm nghiêm trọng đến đâu.

Ví dụ hai tập latency:

| Tập | Các giá trị minh họa (ms) | Trung bình | Đặc điểm |
|---|---|---:|---|
| A | 90, 100, 110, 120, 130 | 110 | Các request khá đồng đều |
| B | 20, 30, 40, 100, 360 | 110 | Phần lớn nhanh nhưng có một request rất chậm |

Hai tập có cùng trung bình 110 ms nhưng phân bố rất khác. Khi vận hành, ta có thể muốn biết:

- 50% request hoàn thành trước bao lâu?
- 95% request hoàn thành trước bao lâu?
- Bao nhiêu phần trăm request có latency không quá 200 ms?
- Có bao nhiêu request vượt ngưỡng 1.000 ms?

Percentile và percentile rank trả lời hai hướng câu hỏi đó.

### 1.1. Percentile là gì?

Percentile thứ `p` là một giá trị ước lượng sao cho khoảng `p%` quan sát nằm ở hoặc dưới giá trị đó, theo định nghĩa percentile và cách nội suy của thuật toán.

Ví dụ:

- **P50** là median theo cách hiểu thông dụng: mốc giữa phân bố.
- **P90** là mốc mà khoảng 90% quan sát nằm ở hoặc dưới.
- **P95** là mốc mà khoảng 95% quan sát nằm ở hoặc dưới.
- **P99** là mốc mà khoảng 99% quan sát nằm ở hoặc dưới.

Nếu P95 latency là 420 ms, có thể diễn giải: khoảng 95% request trong tập dữ liệu có latency không vượt quá mốc 420 ms; khoảng 5% nằm cao hơn mốc đó. Đây là diễn giải theo giá trị ước lượng, không phải khẳng định mọi cửa sổ đo đều có đúng tỷ lệ đó.

### 1.2. Percentile rank là gì?

Percentile rank trả lời câu hỏi ngược: với một ngưỡng cụ thể, có khoảng bao nhiêu phần trăm quan sát nằm ở hoặc dưới ngưỡng đó?

Ví dụ:

- 200 ms có percentile rank 70: khoảng 70% request có latency không quá 200 ms.
- 500 ms có percentile rank 95: khoảng 95% request có latency không quá 500 ms.

Cách đọc rất quan trọng:

| Loại | Đầu vào | Đầu ra | Câu hỏi |
|---|---|---|---|
| Percentile | Tỷ lệ như 50, 90, 95, 99 | Giá trị trong đơn vị field | P95 latency là bao nhiêu ms? |
| Percentile rank | Giá trị như 200, 500, 1000 | Tỷ lệ phần trăm | Bao nhiêu % request có latency ≤ 500 ms? |

### 1.3. Minh họa hai chiều

```text
Percentile:
P95  ───────────────────────►  420 ms

Percentile rank:
500 ms ─────────────────────►  khoảng 95%
```

Một percentile không phải là số lượng document. P95 = 420 ms không có nghĩa có 95 document, cũng không có nghĩa 95% document có giá trị đúng bằng 420 ms. Nó là một ngưỡng trong phân bố.

## 2. Percentiles Aggregation

### 2.1. Cú pháp cơ bản

`percentiles` là metric aggregation nhận field số và danh sách percentile cần tính:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99]
      }
    }
  }
}
```

Giải thích:

- `size: 0`: không trả danh sách hit, chỉ cần aggregation.
- `field`: field số dùng để tính phân bố.
- `percents`: danh sách percentile muốn lấy.
- `latency_percentiles`: tên aggregation do người viết request đặt.

Response có thể có dạng:

```json
{
  "aggregations": {
    "latency_percentiles": {
      "values": {
        "50.0": 180.0,
        "90.0": 500.0,
        "95.0": 800.0,
        "99.0": 1200.0
      }
    }
  }
}
```

Các số trên chỉ minh họa cấu trúc response, không phải kết quả được bảo đảm cho mọi tập dữ liệu. Trong thực tế, Elasticsearch ước lượng các giá trị theo thuật toán percentile đã chọn.

### 2.2. Chọn percentile cần theo dõi

Một tập percentile thường dùng:

| Percentile | Ý nghĩa vận hành thường gặp |
|---|---|
| P50 | Trải nghiệm ở giữa phân bố |
| P75 | Mốc của nhóm 25% chậm hơn |
| P90 | Quan sát phần đuôi bắt đầu rõ hơn |
| P95 | Chỉ báo tail latency phổ biến |
| P99 | Phần đuôi chậm của hệ thống |
| P99.9 | Phần đuôi rất nhỏ; cần nhiều dữ liệu và kiểm soát độ chính xác |

Không nhất thiết phải yêu cầu tất cả percentile cho mọi dashboard. Chọn theo mục tiêu: P50/P95 cho dashboard dịch vụ, P99 khi cần theo dõi tail latency, hoặc các percentile khác nếu SLO yêu cầu.

P99.9 trên một tập rất nhỏ thường không ổn định về mặt thống kê. Cần đủ số quan sát và cửa sổ thời gian có ý nghĩa trước khi diễn giải.

### 2.3. Thay đổi danh sách percents

Có thể chọn các mốc riêng:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [25, 50, 75, 90, 95, 99, 99.9]
      }
    }
  }
}
```

Danh sách percentile có thể gồm số thập phân. Tên key trong response thường được biểu diễn dưới dạng chuỗi số, ví dụ `"99.9"` khi response ở dạng keyed.

### 2.4. Keyed và non-keyed response

Mặc định, percentile response thường ở dạng object keyed theo percentile:

```json
{
  "values": {
    "50.0": 180.0,
    "95.0": 800.0
  }
}
```

Nếu muốn response dạng mảng, đặt `keyed: false`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95],
        "keyed": false
      }
    }
  }
}
```

Response dạng mảng có cấu trúc gần như:

```json
{
  "values": [
    { "key": 50.0, "value": 180.0 },
    { "key": 95.0, "value": 800.0 }
  ]
}
```

`keyed: false` hữu ích khi client muốn xử lý danh sách có key/value thay vì đọc tên thuộc tính động. Dù dùng dạng nào, cần xử lý trường hợp giá trị không có dữ liệu hợp lệ; không giả định mọi value luôn là số.

## 3. Percentile Ranks Aggregation

### 3.1. Cú pháp cơ bản

`percentile_ranks` nhận các giá trị ngưỡng và trả về percentile rank tương ứng:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [100, 200, 500, 1000]
      }
    }
  }
}
```

Ví dụ response minh họa:

```json
{
  "aggregations": {
    "latency_ranks": {
      "values": {
        "100.0": 8.0,
        "200.0": 52.0,
        "500.0": 91.0,
        "1000.0": 98.0
      }
    }
  }
}
```

Diễn giải:

- Khoảng 8% quan sát có latency không quá 100 ms.
- Khoảng 52% quan sát có latency không quá 200 ms.
- Khoảng 91% quan sát có latency không quá 500 ms.
- Khoảng 98% quan sát có latency không quá 1.000 ms.

Các tỷ lệ trong ví dụ chỉ minh họa cách đọc. Giá trị thực tế được ước lượng và phụ thuộc dữ liệu, thuật toán.

### 3.2. Chọn ngưỡng theo SLA/SLO

Nếu mục tiêu dịch vụ là 95% request hoàn thành trong 500 ms, percentile rank có thể giúp trả lời trực tiếp:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "within_latency_budget": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [500]
      }
    }
  }
}
```

Nếu kết quả khoảng 93, mục tiêu 95% chưa đạt trong tập dữ liệu được đo. Nếu khoảng 97, tập dữ liệu có vẻ vượt ngưỡng mục tiêu. Cần diễn giải theo cùng cửa sổ thời gian, bộ lọc, định nghĩa request thành công và phạm vi dịch vụ mà SLO sử dụng.

### 3.3. Non-keyed response

Tương tự `percentiles`, có thể đặt `keyed: false`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [200, 500, 1000],
        "keyed": false
      }
    }
  }
}
```

Response dạng mảng giúp ứng dụng duyệt từng ngưỡng và tỷ lệ tương ứng. Đừng nhầm `values` trong percentile_ranks với `percents` trong percentiles:

- `percents` là các tỷ lệ phần trăm cần lấy giá trị.
- `values` là các giá trị ngưỡng cần lấy tỷ lệ.

## 4. T-Digest và độ chính xác gần đúng

### 4.1. Vì sao percentile là ước lượng?

Trong hệ thống phân tán, dữ liệu có thể nằm trên nhiều shard. Tính percentile chính xác bằng cách thu thập và sắp xếp toàn bộ giá trị có thể tốn nhiều bộ nhớ và chi phí. Elasticsearch dùng cấu trúc dữ liệu tóm tắt để ước lượng phân bố, sau đó kết hợp thông tin từ các shard.

Thuật toán mặc định thường dùng là **T-Digest**. Nó gom các quan sát thành các centroid để mô tả phân bố và hỗ trợ ước lượng percentile với bộ nhớ thấp hơn so với giữ toàn bộ giá trị đã sắp xếp.

Hệ quả:

- Kết quả không nhất thiết bằng percentile tính chính xác trên toàn bộ dữ liệu.
- Sai số phụ thuộc số lượng dữ liệu, phân bố, shard và cấu hình.
- Phần đuôi rất cao như P99.9 có thể nhạy hơn với độ chính xác.
- Hai lần chạy trên các tập dữ liệu khác nhau hoặc cấu trúc shard khác nhau có thể có sai khác nhỏ.

Đối với dashboard và theo dõi xu hướng, ước lượng thường hữu ích. Với quyết định cần số liệu chính xác tuyệt đối, cần chọn phương pháp kiểm chứng phù hợp thay vì coi percentile aggregation là phép sắp xếp toàn bộ dữ liệu chính xác.

### 4.2. Compression

T-Digest có tham số `compression`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99, 99.9],
        "tdigest": {
          "compression": 200
        }
      }
    }
  }
}
```

`compression` điều chỉnh mức độ chi tiết của digest:

- Tăng compression thường cải thiện độ chính xác ước lượng.
- Đổi lại, digest có thể sử dụng nhiều bộ nhớ hơn và tăng chi phí xử lý.
- Giảm compression tiết kiệm tài nguyên hơn nhưng có thể làm sai số tăng.

Không chọn compression lớn nhất chỉ để “chắc chắn”. Hãy so sánh kết quả với một bộ dữ liệu kiểm chứng, đo tài nguyên và chọn mức đáp ứng yêu cầu.

### 4.3. Compression không phải số percentile

`compression: 200` không có nghĩa là 200 percentile, 200 document hay độ chính xác 200%. Nó là tham số kiểm soát kích thước/độ chi tiết của digest.

Cũng không nên hiểu rằng tăng compression gấp đôi sẽ làm sai số giảm đúng một nửa. Mối quan hệ giữa compression và sai số phụ thuộc phân bố và vị trí percentile.

## 5. HDR Histogram

### 5.1. Chế độ HDR

Ngoài T-Digest, percentile aggregation có thể dùng HDR Histogram:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99, 99.9],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

`number_of_significant_value_digits` điều khiển độ chính xác đáng kể của histogram. Giá trị cao hơn giữ độ chính xác chi tiết hơn nhưng làm tăng bộ nhớ cần thiết.

HDR Histogram phù hợp với một số workload đo lường có miền giá trị và yêu cầu độ chính xác rõ ràng, đặc biệt các phép đo không âm như latency. Cần đánh giá giới hạn miền giá trị và chi phí bộ nhớ trước khi chọn.

### 5.2. So sánh T-Digest và HDR

| Tiêu chí | T-Digest | HDR Histogram |
|---|---|---|
| Mặc định | Thường là lựa chọn mặc định | Phải chọn rõ |
| Điều chỉnh | `compression` | `number_of_significant_value_digits` |
| Đặc điểm | Digest thích ứng theo phân bố | Histogram với độ chính xác đáng kể cấu hình được |
| Bộ nhớ | Tăng theo compression và số digest/shard | Phụ thuộc miền giá trị và độ chính xác cấu hình |
| Phù hợp | Phân bố tổng quát, nhiều loại dữ liệu số | Workload đo lường có miền giá trị phù hợp, thường không âm |
| Cần kiểm chứng | Sai số tại các percentile quan trọng | Miền giá trị, độ chính xác và bộ nhớ |

Không có thuật toán tốt nhất cho mọi trường hợp. Nếu dữ liệu có số âm hoặc miền giá trị không phù hợp với HDR, hãy chọn T-Digest hoặc một phương pháp khác phù hợp với dữ liệu. Đừng đổi thuật toán chỉ vì một dashboard có một percentile nhìn khác mong đợi; trước tiên hãy kiểm tra fixture và định nghĩa percentile.

### 5.3. Không cấu hình hai phương pháp cùng lúc

Trong một aggregation, chọn cấu hình phù hợp cho thuật toán đang dùng. Không gửi đồng thời `tdigest` và `hdr` với kỳ vọng Elasticsearch tự kết hợp hai phương pháp thành một digest lai. Nếu cần so sánh, chạy hai request riêng trên cùng dữ liệu và so sánh sai khác.

## 6. Diễn giải P50, P90, P95 và P99

### 6.1. P50 — mốc giữa phân bố

P50 thường gần median. Một nửa quan sát nằm ở hoặc dưới giá trị này, một nửa nằm ở hoặc trên theo cách diễn giải phân vị. Với số lượng quan sát chẵn, median tính chính xác có thể là trung bình của hai giá trị giữa; percentile aggregation ước lượng có thể dùng cách nội suy/thuật toán khác.

P50 hữu ích để theo dõi trải nghiệm điển hình nhưng không phản ánh phần đuôi chậm.

### 6.2. P90/P95 — phần đuôi đáng quan tâm

P90 và P95 thường dùng để theo dõi chất lượng dịch vụ. Nếu P95 tăng đột ngột nhưng P50 ổn định, có thể hệ thống chỉ gặp vấn đề ở một nhóm nhỏ request: truy vấn nặng, cache miss, queue, downstream chậm hoặc tài nguyên tranh chấp.

Đừng diễn giải P95 là “95% người dùng hài lòng”. Nó chỉ mô tả phân bố metric trong tập request được đưa vào aggregation.

### 6.3. P99/P99.9 — tail latency

P99 giúp nhìn sâu hơn vào nhóm request chậm nhất. P99.9 có thể hữu ích với hệ thống có lượng request lớn, nhưng trên tập nhỏ nó dễ dao động mạnh.

Ví dụ, nếu chỉ có 1.000 request, P99 tương ứng vùng gần 10 request cuối. P99.9 tương ứng vùng gần một request cuối. Một vài outlier hoặc thay đổi traffic có thể làm percentile thay đổi rõ rệt.

### 6.4. Đừng so sánh percentile khác cửa sổ

P95 của 5 phút không thể so sánh trực tiếp với P95 của 24 giờ nếu traffic, giờ cao điểm, loại request và tỷ lệ lỗi khác nhau. Dashboard nên cố định:

- Cửa sổ thời gian.
- Filter environment/region/service.
- Định nghĩa một observation là gì.
- Đơn vị đo.
- Cách loại request lỗi hoặc timeout.
- Thuật toán và cấu hình percentile.

Nếu thay đổi cách ingest hoặc filter, hãy đánh dấu thay đổi trên dashboard để tránh hiểu nhầm xu hướng.

## 7. Percentile trong Bucket Aggregation

### 7.1. Percentile theo từng service

Có thể đặt percentile metric bên trong terms bucket để so sánh phân bố của từng dịch vụ:

```http
GET /api-metrics/_search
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
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        }
      }
    }
  }
}
```

Mỗi bucket service có bộ P50/P95/P99 riêng. Query filter giới hạn dữ liệu trước khi aggregation; terms bucket chia dữ liệu còn lại theo service.

### 7.2. Percentile rank theo từng nhóm

Tương tự, có thể tính tỷ lệ request nằm trong ngưỡng theo từng service:

```http
GET /api-metrics/_search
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
        "within_budget": {
          "percentile_ranks": {
            "field": "latency_ms",
            "values": [200, 500, 1000]
          }
        }
      }
    }
  }
}
```

Kết quả giúp trả lời service nào có tỷ lệ request trong ngân sách latency tốt hơn. Khi so sánh, cần kiểm tra số lượng quan sát của mỗi bucket; một service có rất ít request có thể có percentile dao động mạnh.

### 7.3. Filter Aggregation và nhiều cửa sổ điều kiện

Nếu cần so sánh nhiều nhóm cố định trong cùng request, có thể dùng `filters` aggregation:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "environment_groups": {
      "filters": {
        "filters": {
          "production": {
            "term": {
              "environment": "prod"
            }
          },
          "staging": {
            "term": {
              "environment": "staging"
            }
          }
        }
      },
      "aggs": {
        "latency_p95": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [95]
          }
        }
      }
    }
  }
}
```

Mỗi filter bucket có percentile riêng. Cách này hữu ích khi dashboard cần so sánh một số nhóm đã biết thay vì tạo terms bucket động.

### 7.4. Percentile theo thời gian

Có thể kết hợp date histogram với percentile sub-aggregation để theo dõi tail latency theo từng khoảng thời gian:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "per_minute": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1m"
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        }
      }
    }
  }
}
```

Mỗi bucket phút là một phân bố riêng. Nếu một phút chỉ có vài request, P99 có thể không ổn định. Có thể tăng interval hoặc bổ sung số lượng quan sát để người đọc biết mức độ tin cậy của từng bucket.

## 8. Field thiếu, đa trị và dữ liệu bất thường

### 8.1. Field thiếu

Document không có giá trị cho field percentile thường không đóng góp quan sát vào phép tính. Ví dụ một event không có `latency_ms` sẽ không được xem như latency bằng 0.

Có thể chỉ định `missing` nếu nghiệp vụ thực sự muốn thay thế giá trị thiếu bằng một số:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "missing": 0,
        "percents": [50, 95]
      }
    }
  }
}
```

Trong ví dụ, document thiếu latency được xem như có latency 0 cho aggregation. Điều này chỉ đúng nếu giá trị thiếu thực sự mang ý nghĩa 0. Với latency chưa đo được, thay bằng 0 thường làm số liệu đẹp giả tạo và sai nghiệp vụ.

Nếu muốn phân biệt missing với giá trị hợp lệ, hãy tính thêm missing count bằng filter/exists aggregation hoặc một bucket riêng.

### 8.2. Field đa trị

Nếu một document có field số dạng mảng, ví dụ:

```json
{
  "latency_ms": [100, 120, 180]
}
```

Các giá trị số được lập chỉ mục cho field có thể tham gia aggregation như các quan sát riêng. Vì vậy, percentile trên field đa trị có thể có trọng số theo số phần tử, không phải mỗi document chỉ đóng góp đúng một observation.

Nếu mục tiêu là mỗi request/event là một quan sát, hãy lưu một giá trị latency cho mỗi document. Nếu mục tiêu là phân tích các lần đo nằm trong một document, hãy hiểu rõ rằng mỗi giá trị trong mảng đóng góp vào phân bố.

### 8.3. Giá trị ngoại lai

Một latency 60.000 ms có thể là sự cố thật, dữ liệu sai đơn vị hoặc một request timeout. Percentile giúp nhìn phần đuôi, nhưng không tự quyết định giá trị đó có hợp lệ hay không.

Trước khi loại outlier:

- Xác minh đơn vị (ms, µs hay ns).
- Xác minh timeout được ghi là giá trị đo hay trạng thái riêng.
- Kiểm tra lỗi ingest và parse.
- So sánh percentile trước/sau filter một cách minh bạch.
- Không xóa outlier chỉ vì nó làm dashboard xấu.

Một giá trị cực lớn có thể không làm P50 thay đổi nhiều nhưng ảnh hưởng P99/P99.9. Đây thường chính là tín hiệu cần điều tra.

### 8.4. Giá trị âm và HDR

Một số metric có thể âm, ví dụ nhiệt độ, độ lệch hoặc thay đổi ròng. Không nên mặc định dùng HDR Histogram cho mọi field numeric; hãy xác minh miền giá trị và yêu cầu thuật toán. T-Digest thường phù hợp hơn khi phân bố có số âm hoặc dữ liệu không đáp ứng điều kiện HDR.

### 8.5. Field type và đơn vị

Percentile aggregation cần field numeric phù hợp. Nếu latency được lưu dưới dạng `keyword` như `"250ms"`, aggregation sẽ không xử lý như một phép tính số. Nên lưu số và quản lý đơn vị riêng hoặc chuẩn hóa về một đơn vị thống nhất.

Ví dụ mapping:

```json
{
  "properties": {
    "latency_ms": {
      "type": "long"
    },
    "payload_kb": {
      "type": "double"
    },
    "environment": {
      "type": "keyword"
    },
    "service": {
      "type": "keyword"
    },
    "@timestamp": {
      "type": "date"
    }
  }
}
```

Trước khi tính percentile, xác minh mapping bằng `_mapping` và kiểm tra dữ liệu mẫu bằng Search API.

## 9. Thực hành: phân tích latency bằng Percentiles và Percentile Ranks

Bài lab dùng Kibana Dev Tools Console. Index riêng là `es-lab-percentiles-004`. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-percentiles-004
```

Nếu index đã tồn tại, chọn tên mới và thay nhất quán trong tất cả request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### 9.1. Tạo mapping

```http
PUT /es-lab-percentiles-004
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
      "latency_ms": {
        "type": "long"
      },
      "payload_kb": {
        "type": "double"
      },
      "@timestamp": {
        "type": "date"
      }
    }
  }
}
```

Field `latency_ms` dùng `long` vì đơn vị là mili giây nguyên. `payload_kb` dùng `double` để có thể chứa giá trị thập phân. `service` và `environment` dùng keyword để lọc và nhóm.

Kiểm tra mapping:

```http
GET /es-lab-percentiles-004/_mapping
```

### 9.2. Nạp dữ liệu đối chứng

Dataset có 12 quan sát latency production, một document thiếu latency và một document staging có latency rất cao để minh họa tác động của filter:

```http
POST /es-lab-percentiles-004/_bulk
{"index":{"_id":"c01"}}
{"service":"catalog","environment":"prod","latency_ms":80,"payload_kb":12.5,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"c02"}}
{"service":"catalog","environment":"prod","latency_ms":100,"payload_kb":15.0,"@timestamp":"2026-11-01T10:01:00Z"}
{"index":{"_id":"c03"}}
{"service":"catalog","environment":"prod","latency_ms":120,"payload_kb":18.0,"@timestamp":"2026-11-01T10:02:00Z"}
{"index":{"_id":"c04"}}
{"service":"catalog","environment":"prod","latency_ms":150,"payload_kb":20.0,"@timestamp":"2026-11-01T10:03:00Z"}
{"index":{"_id":"c05"}}
{"service":"catalog","environment":"prod","latency_ms":180,"payload_kb":24.0,"@timestamp":"2026-11-01T10:04:00Z"}
{"index":{"_id":"c06"}}
{"service":"catalog","environment":"prod","latency_ms":200,"payload_kb":26.0,"@timestamp":"2026-11-01T10:05:00Z"}
{"index":{"_id":"s01"}}
{"service":"search","environment":"prod","latency_ms":120,"payload_kb":30.0,"@timestamp":"2026-11-01T10:06:00Z"}
{"index":{"_id":"s02"}}
{"service":"search","environment":"prod","latency_ms":180,"payload_kb":35.0,"@timestamp":"2026-11-01T10:07:00Z"}
{"index":{"_id":"s03"}}
{"service":"search","environment":"prod","latency_ms":250,"payload_kb":40.0,"@timestamp":"2026-11-01T10:08:00Z"}
{"index":{"_id":"s04"}}
{"service":"search","environment":"prod","latency_ms":300,"payload_kb":45.0,"@timestamp":"2026-11-01T10:09:00Z"}
{"index":{"_id":"s05"}}
{"service":"search","environment":"prod","latency_ms":500,"payload_kb":55.0,"@timestamp":"2026-11-01T10:10:00Z"}
{"index":{"_id":"s06"}}
{"service":"search","environment":"prod","latency_ms":1200,"payload_kb":80.0,"@timestamp":"2026-11-01T10:11:00Z"}
{"index":{"_id":"s07"}}
{"service":"search","environment":"prod","payload_kb":28.0,"@timestamp":"2026-11-01T10:12:00Z"}
{"index":{"_id":"st01"}}
{"service":"search","environment":"staging","latency_ms":9999,"payload_kb":100.0,"@timestamp":"2026-11-01T10:13:00Z"}

```

`_bulk` nhận NDJSON: mỗi dòng action đi kèm một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` và từng `items[].index`; HTTP 200 không đảm bảo mọi item thành công.

Refresh và đếm:

```http
POST /es-lab-percentiles-004/_refresh
GET /es-lab-percentiles-004/_count
```

Kỳ vọng tổng count là **14 document**. Trong đó:
- 12 document production có `latency_ms`.
- `s07` production thiếu `latency_ms`.
- `st01` là staging có latency 9999 ms.

### 9.3. Tính P50, P90, P95 và P99 cho production

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99]
      }
    }
  }
}
```

Có 13 document production, nhưng chỉ 12 document có latency hợp lệ đóng góp vào percentile. Kết quả kỳ vọng có thứ tự tăng dần:

```text
P50 <= P90 <= P95 <= P99
```

Với fixture nhỏ này, không dùng một giá trị percentile thập phân cố định làm assertion vì thuật toán là ước lượng. Hãy quan sát giá trị và kiểm tra chúng nằm trong phạm vi dữ liệu, tăng dần theo percentile và phản ánh việc phần đuôi có các giá trị 500/1200 ms.

### 9.4. Tính percentile ranks tại các ngưỡng

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [100, 200, 500, 1000]
      }
    }
  }
}
```

Với 12 giá trị production hợp lệ, các tỷ lệ thực nghiệm chính xác theo cách đếm `<= threshold` là:

| Ngưỡng | Số quan sát ≤ ngưỡng | Tỷ lệ thực nghiệm |
|---:|---:|---:|
| 100 ms | 2/12 | 16,7% |
| 200 ms | 8/12 | 66,7% |
| 500 ms | 11/12 | 91,7% |
| 1.000 ms | 11/12 | 91,7% |

Percentile ranks trả kết quả ước lượng nên có thể chênh nhẹ so với tỷ lệ đếm trực tiếp, nhất là với fixture nhỏ. Bảng trên là mốc kiểm chứng logic để diễn giải, không phải cam kết response sẽ khớp từng chữ số thập phân.

### 9.5. So sánh hai service bằng percentile sub-aggregation

```http
POST /es-lab-percentiles-004/_search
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
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        },
        "latency_ranks": {
          "percentile_ranks": {
            "field": "latency_ms",
            "values": [200, 500, 1000]
          }
        }
      }
    }
  }
}
```

Kỳ vọng có hai bucket:

- `catalog`: sáu latency là 80, 100, 120, 150, 180, 200 ms. Tất cả sáu giá trị không quá 200 ms.
- `search`: sáu latency là 120, 180, 250, 300, 500, 1200 ms; năm trong sáu không quá 500 ms và năm trong sáu không quá 1000 ms.

Document `s07` thiếu latency nên không đóng góp vào metric; `st01` bị loại bởi filter environment prod.

### 9.6. So sánh production và staging

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "aggs": {
    "by_environment": {
      "terms": {
        "field": "environment",
        "size": 5
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        },
        "sample_count": {
          "value_count": {
            "field": "latency_ms"
          }
        }
      }
    }
  }
}
```

Aggregation này cho thấy staging có một quan sát 9999 ms. Bucket `staging` chỉ có một giá trị nên các percentile không đại diện cho một phân bố ổn định. Đừng kết luận staging chậm hơn production chỉ từ một document; cần đủ số lượng quan sát và cùng định nghĩa traffic.

### 9.7. Minh họa missing value

Chạy lại percentile và thay giá trị thiếu bằng 0:

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles_with_missing_zero": {
      "percentiles": {
        "field": "latency_ms",
        "missing": 0,
        "percents": [50, 95]
      }
    }
  }
}
```

Bây giờ `s07` được xem như một quan sát latency 0 ms. P50 và các percentile khác có thể giảm so với request trước. Đây là minh họa kỹ thuật; với latency chưa đo được, không nên thay bằng 0 trong báo cáo vận hành vì sẽ làm sai chất lượng thực tế.

### 9.8. Thử T-Digest compression

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99],
        "tdigest": {
          "compression": 200
        }
      }
    }
  }
}
```

So sánh với T-Digest mặc định. Với 12 giá trị, khác biệt có thể không đáng kể hoặc không rõ ràng. Muốn đánh giá compression, cần dataset lớn và phân bố có cả phần giữa lẫn tail đủ rộng.

### 9.9. Thử HDR Histogram trên dữ liệu không âm

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles_hdr": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

So sánh kết quả với T-Digest trên cùng fixture. Với dataset nhỏ, đây chỉ là bài kiểm tra cấu hình và cấu trúc response; không đủ để kết luận thuật toán nào tốt hơn về hiệu năng hoặc độ chính xác.

### 9.10. T10 — Percentile theo từng phút

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "per_minute": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1m"
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95]
          }
        },
        "latency_count": {
          "value_count": {
            "field": "latency_ms"
          }
        }
      }
    }
  }
}
```

Mỗi phút trong fixture chỉ có một document, nên percentile mỗi bucket tương ứng với một giá trị hoặc không có giá trị nếu field thiếu. Đây là ví dụ về cấu trúc date histogram, không phải cách đặt interval khuyến nghị cho production. Hãy chọn khoảng thời gian đủ lớn để có số quan sát có ý nghĩa.

## 10. Đọc kết quả và tránh diễn giải sai

### 10.1. Percentile không phải average

P95 latency 500 ms không có nghĩa thời gian trung bình là 500 ms. Trung bình có thể là 220 ms, trong khi phần đuôi vẫn có request chậm hơn nhiều.

Dùng percentile khi muốn hiểu ngưỡng của phân bố. Dùng avg khi muốn hiểu trung bình số học. Hai số bổ sung cho nhau.

### 10.2. P95 giảm không luôn có nghĩa hệ thống tốt hơn

P95 có thể giảm vì:

- Hệ thống thực sự nhanh hơn.
- Request chậm bị timeout và không được ghi vào metric.
- Traffic thay đổi, request nặng ít đi.
- Filter hoặc ingest pipeline loại nhầm dữ liệu.
- Cửa sổ thời gian có ít quan sát hơn.

Luôn theo dõi số lượng mẫu, tỷ lệ lỗi, timeout và định nghĩa event cùng percentile.

### 10.3. Percentile rank không phải percentile của document

Nếu `percentile_ranks` trả 90 cho ngưỡng 500 ms, nghĩa là khoảng 90% giá trị quan sát nằm ở hoặc dưới 500 ms. Nó không nói document đang ở rank thứ 90, cũng không nói 90% document có giá trị đúng bằng 500.

### 10.4. Tỷ lệ phần trăm không phải số lượng

Nếu percentile rank là 95 và có 10.000 request, có thể ước lượng khoảng 9.500 request không vượt ngưỡng trong điều kiện dữ liệu tương ứng. Nhưng percentile rank là tỷ lệ ước lượng, không thay thế count chính xác khi cần số lượng tuyệt đối.

Muốn biết số lượng request thỏa điều kiện, dùng filter + count hoặc bucket/filter aggregation phù hợp. Dùng percentile rank để hiểu tỷ lệ trong phân bố.

### 10.5. Không so sánh hai percentile khác tập dữ liệu

P95 của service A và service B chỉ so sánh có ý nghĩa khi cùng:
- Cửa sổ thời gian.
- Môi trường và khu vực.
- Định nghĩa event.
- Đơn vị và cách ingest.
- Chính sách loại bỏ timeout/error.
- Điều kiện lọc và chất lượng dữ liệu.

Nếu một service có 100 request và service kia có 10 triệu request, hãy thể hiện sample count và cân nhắc độ ổn định của percentile.

## 11. Hiệu năng và vận hành

### 11.1. Số lượng bucket làm tăng chi phí

Percentile metric trong một bucket cần duy trì cấu trúc tóm tắt. Khi kết hợp nhiều bucket (terms, date_histogram, filters), số digest/histogram có thể tăng đáng kể.

Ví dụ date histogram theo từng giây trong 30 ngày tạo rất nhiều bucket; mỗi bucket lại có percentile. Hãy chọn interval hợp lý, giới hạn số bucket và kiểm tra giới hạn bucket aggregation của cluster.

### 11.2. Nhiều percentile trong một aggregation

Yêu cầu P50, P90, P95, P99 trong cùng một `percentiles` aggregation thường hợp lý hơn việc gửi bốn aggregation riêng trên cùng field chỉ để lấy bốn mốc. Elasticsearch có thể dùng chung cấu trúc tóm tắt cho danh sách percentile đó.

Đừng tạo nhiều aggregation trùng lặp nếu một aggregation có thể trả đủ mốc cần thiết.

### 11.3. Tăng compression và tăng số shard

T-Digest được xây dựng trong quá trình aggregation trên shard và được kết hợp ở giai đoạn reduce. Cấu hình compression cao có thể tăng chi phí bộ nhớ. Nhiều shard/bucket cũng làm tăng số cấu trúc cần tổng hợp.

Khi percentile thay đổi sau khi reindex hoặc đổi số shard, hãy xem đó có phải sai số gần đúng và khác biệt reduce hay không. Không diễn giải sai khác nhỏ như biến động thực của hệ thống khi tập dữ liệu và thuật toán không thay đổi.

### 11.4. Theo dõi sample count

Dashboard percentile nên có số quan sát tương ứng. Có thể thêm `value_count`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_count": {
      "value_count": {
        "field": "latency_ms"
      }
    },
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95, 99]
      }
    }
  }
}
```

`value_count` đếm số giá trị được lập chỉ mục của field. Với field đa trị, count có thể đếm số giá trị chứ không nhất thiết là số document. Nếu cần số document, dùng `doc_count` của bucket hoặc một cách đếm phù hợp.

### 11.5. Khi cần percentile chính xác

Nếu bài toán đòi hỏi giá trị percentile chính xác theo một định nghĩa thống kê cụ thể, hãy cân nhắc:

- Xuất tập dữ liệu phù hợp và tính toán bằng công cụ thống kê chuyên dụng.
- Dùng một quy trình batch có thể sắp xếp/đếm toàn bộ giá trị.
- So sánh Elasticsearch approximation với kết quả chuẩn trên một tập mẫu.
- Ghi rõ định nghĩa percentile/interpolation dùng làm chuẩn.

Không dùng một con số percentile gần đúng như số liệu pháp lý/kế toán/chốt thanh toán nếu yêu cầu nghiệp vụ đòi hỏi tính chính xác tuyệt đối.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Percentile trả null | Không có giá trị numeric hợp lệ trong phạm vi bucket | Kiểm tra mapping, filter và missing data |
| P95 thấp bất thường | Field thiếu, timeout không được ingest, sai đơn vị hoặc filter quá rộng | So sánh count, error rate, mapping và fixture |
| P99 dao động mạnh | Sample count thấp hoặc tail thay đổi | Tăng cửa sổ thời gian, hiển thị count và theo dõi nhiều cửa sổ |
| Percentile rank không giống tỷ lệ đếm | Thuật toán ước lượng, dữ liệu nhỏ hoặc có ties | So sánh với fixture và count chính xác; hiểu sai số |
| P50 cao hơn P95 | Đọc nhầm key hoặc response | Xác minh percentile key và thứ tự |
| T-Digest giữa hai môi trường khác nhẹ | Compression, shard topology, phân bố dữ liệu khác | Chuẩn hóa cấu hình và so sánh trên cùng dataset |
| HDR không phù hợp | Dữ liệu có giá trị âm hoặc miền giá trị không phù hợp | Chọn T-Digest hoặc kiểm tra giới hạn HDR |
| Aggregation tốn bộ nhớ | Quá nhiều bucket và percentile digest | Giảm bucket, tăng interval, giảm percentile không cần thiết |
| Missing làm percentile thấp | Dùng `missing: 0` không đúng nghĩa | Bỏ missing override hoặc tách missing bucket |
| Giá trị đa trị làm count cao hơn document count | Mỗi giá trị trong mảng tham gia metric | Xác định đơn vị quan sát và schema đúng |
| Kết quả staging/prod khó so sánh | Traffic, sample count hoặc filter khác | Chuẩn hóa cửa sổ, môi trường và điều kiện query |
| Percentile bị sai đơn vị | Lẫn ms, µs, ns hoặc dữ liệu chuỗi | Chuẩn hóa ingest và dùng numeric field thống nhất |

### Checklist trước khi công bố percentile

```text
[ ] Field percentile có numeric mapping đúng?
[ ] Đơn vị và cách ingest đã thống nhất?
[ ] Cửa sổ thời gian và query filter đã được xác định?
[ ] Có sample count đi cùng percentile?
[ ] Missing value được xử lý đúng nghiệp vụ?
[ ] Field đa trị có đúng là nhiều observations không?
[ ] P50/P90/P95/P99 được diễn giải đúng?
[ ] Đã hiểu percentile aggregation là gần đúng?
[ ] Compression hoặc HDR precision đã được chọn có căn cứ?
[ ] Đã kiểm tra ảnh hưởng của outlier và tail?
[ ] Bucket count và bộ nhớ aggregation nằm trong giới hạn?
[ ] Dashboard không so sánh các nhóm khác điều kiện?
```

## 13. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, percentile và percentile rank thường được thực hiện như metric sub-aggregation trong Search request. Elasticsearch Java API Client và Spring Data Elasticsearch có cách biểu diễn request/response khác nhau theo phiên bản, nhưng semantics của aggregation vẫn giống REST API.

Các nguyên tắc:

- Dùng `percentiles` khi cần P50/P95/P99 theo field số.
- Dùng `percentile_ranks` khi có ngưỡng SLA và cần tỷ lệ quan sát nằm trong ngưỡng.
- Luôn đặt query filter đúng phạm vi dữ liệu trước khi so sánh.
- Có thể lồng percentile vào terms/date_histogram để phân tích theo service, region hoặc thời gian.
- Đọc response aggregation riêng với hits; `size: 0` phù hợp khi không cần danh sách document.
- Hiển thị sample count cạnh percentile để người dùng hiểu độ ổn định của số liệu.
- Xử lý giá trị null/empty và kiểu số khi deserialize response.
- Ghi nhận cấu hình thuật toán/compression cùng dashboard hoặc phiên bản query để có thể tái hiện kết quả.
- Viết integration test với dataset cố định và so sánh kết quả ước lượng trong tolerance phù hợp, không hard-code một số thập phân mong manh.

Nếu framework abstraction không biểu diễn đủ `tdigest`, `hdr` hoặc `keyed`, có thể dùng native aggregation/query builder của Elasticsearch Java API Client theo phiên bản đang sử dụng. Kiểm tra mapping và response thật trên cluster tương thích.

### 13.1. DTO kết quả nên giữ cả percentile và sample count

Một response DTO cho dashboard có thể chứa:

- Service/region hoặc bucket key.
- Số document có latency hợp lệ.
- P50, P95, P99.
- Percentile rank tại các ngưỡng SLA.
- Cửa sổ thời gian và đơn vị.
- Cấu hình/phiên bản metric.

Không nên chỉ lưu một trường `p95` mà bỏ mất đơn vị và sample count. P95 = 500 có ý nghĩa rất khác nếu đơn vị là ms hay µs.

## 14. Câu hỏi tự kiểm tra

1. Percentile trả lời câu hỏi gì? Percentile rank trả lời câu hỏi gì?
2. P50, P90, P95 và P99 khác nhau thế nào?
3. Vì sao P95 = 500 ms không có nghĩa trung bình latency là 500 ms?
4. Nếu percentile rank của 500 ms là 95, có thể diễn giải thế nào?
5. `percents` và `values` khác nhau thế nào trong hai aggregation?
6. Vì sao Elasticsearch percentile aggregation là gần đúng?
7. T-Digest sử dụng `compression` để điều khiển điều gì?
8. Tăng compression có đánh đổi gì?
9. HDR Histogram dùng `number_of_significant_value_digits` để điều khiển điều gì?
10. Khi nào cần thận trọng với HDR Histogram?
11. Vì sao P99.9 không ổn định trên tập dữ liệu nhỏ?
12. Có thể lồng percentiles vào terms/date_histogram không?
13. Document thiếu latency có mặc định được xem như latency 0 không?
14. `missing: 0` thay đổi cách tính như thế nào và khi nào nguy hiểm?
15. Field latency dạng mảng ảnh hưởng percentile ra sao?
16. Vì sao cần hiển thị sample count cùng P95/P99?
17. Percentile rank có thay thế count chính xác không?
18. Nếu P95 giảm nhưng error rate tăng, có thể kết luận hệ thống tốt hơn không?
19. Khi nào cần tính percentile chính xác bằng công cụ thống kê khác?
20. Trong Java/Spring Data Elasticsearch, cần kiểm thử những trường hợp nào?

**Đáp án định hướng:**

1. Percentile: tỷ lệ → giá trị; percentile rank: giá trị ngưỡng → tỷ lệ.
2. Chúng là các mốc khác nhau trong phân bố; percentile càng cao càng nhìn sâu vào phần đuôi.
3. Percentile là ngưỡng phân bố, không phải trung bình số học.
4. Khoảng 95% quan sát nằm ở hoặc dưới 500 ms.
5. `percents` là tỷ lệ cần lấy giá trị; `values` là ngưỡng cần lấy tỷ lệ.
6. Vì thuật toán dùng digest/histogram tóm tắt thay vì sắp xếp toàn bộ giá trị chính xác.
7. Mức độ chi tiết/kích thước digest.
8. Độ chính xác có thể tăng nhưng bộ nhớ và chi phí xử lý cũng tăng.
9. Độ chính xác đáng kể của histogram.
10. Khi dữ liệu có số âm hoặc miền giá trị không phù hợp.
11. Vì phần đuôi chỉ đại diện cho rất ít quan sát.
12. Có; dùng metric aggregation làm sub-aggregation.
13. Không; mặc định document thiếu field không đóng góp giá trị.
14. Nó xem field thiếu như giá trị 0; nguy hiểm nếu missing có nghĩa chưa đo được.
15. Mỗi giá trị trong mảng có thể đóng góp như một observation.
16. Để hiểu độ ổn định và quy mô dữ liệu tạo ra percentile.
17. Không; dùng count/filter aggregation nếu cần số lượng chính xác.
18. Không; phải xem error rate, timeout, sample count và định nghĩa dữ liệu.
19. Khi nghiệp vụ yêu cầu một định nghĩa percentile chính xác tuyệt đối.
20. Numeric mapping, missing, outlier, field đa trị, bucket, response null, thuật toán và tolerance.

## 15. Ghi nhớ

**Percentiles đi từ tỷ lệ đến giá trị; percentile ranks đi từ giá trị ngưỡng đến tỷ lệ.** P50 mô tả mốc giữa, P95/P99 giúp quan sát phần đuôi, còn percentile rank trả lời trực tiếp tỷ lệ dữ liệu nằm trong một ngân sách như 200 hoặc 500 ms.

Elasticsearch ước lượng percentile bằng T-Digest hoặc HDR Histogram; compression và độ chính xác histogram là các đánh đổi tài nguyên. Khi dùng trong dashboard, hãy cố định filter và cửa sổ thời gian, hiển thị sample count, xử lý missing đúng nghiệp vụ, và không diễn giải percentile như average hoặc count. Trong ứng dụng Java/Spring Data Elasticsearch, kiểm thử trên fixture có phân bố đã biết và giữ đơn vị/configuration cùng kết quả giúp các chỉ số P95/P99 trở thành tín hiệu vận hành đáng tin cậy thay vì một con số khó giải thích.
