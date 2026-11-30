# Bucket Script, Bucket Selector và Bucket Sort trong Elasticsearch

Một báo cáo doanh thu thường cần nhiều bước xử lý trên từng nhóm dữ liệu: cộng doanh thu, cộng chi phí, tính lợi nhuận, loại các nhóm không đạt ngưỡng và sắp xếp các nhóm còn lại theo lợi nhuận. Nếu đưa toàn bộ phép tính về ứng dụng, client phải tải nhiều bucket rồi tự tính, lọc và sắp xếp. Elasticsearch cung cấp **pipeline aggregations** để thực hiện các bước này trên kết quả của những aggregation khác.

Ba pipeline aggregation quan trọng trong bài này là:

- **Bucket Script:** tính một metric mới cho từng bucket từ các metric anh em.
- **Bucket Selector:** giữ hoặc loại bucket dựa trên kết quả một script Boolean.
- **Bucket Sort:** sắp xếp, bỏ qua một số bucket đầu và giới hạn số bucket được trả về.

Chúng làm việc trên kết quả aggregation. Chúng không thay thế query/filter để giảm document đầu vào và không thay đổi danh sách search hits.

Bài học thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào cách kết hợp ba pipeline aggregation để tạo báo cáo có metric tính toán, điều kiện lọc bucket và thứ tự kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt metric aggregation, bucket aggregation và pipeline aggregation.
2. Giải thích vì sao pipeline aggregation xử lý kết quả aggregation đã được tạo.
3. Dùng buckets_path để tham chiếu metric trong bucket hiện tại.
4. Viết Bucket Script để tính lợi nhuận, tỷ lệ hoặc metric dẫn xuất.
5. Viết Bucket Selector để giữ bucket theo điều kiện.
6. Dùng Bucket Sort để sắp xếp và giới hạn bucket.
7. Phân biệt việc lọc bucket với việc lọc document trong query context.
8. Hiểu ảnh hưởng của gap_policy, format, from, size và sort path.
9. Nhận biết giới hạn của Bucket Sort khi parent là Terms aggregation.
10. Thiết kế và kiểm thử một báo cáo tổng hợp nhiều bước trên dữ liệu thực tế.

## 2. Nhìn lại ba loại aggregation

Elasticsearch có nhiều aggregation, có thể chia theo vai trò:

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Bucket aggregation | Chia document thành các nhóm | terms, date_histogram, range, filter |
| Metric aggregation | Tính số liệu trên document trong một phạm vi | sum, avg, min, max, value_count |
| Pipeline aggregation | Tính toán hoặc xử lý kết quả của aggregation khác | bucket_script, bucket_selector, bucket_sort |

Ví dụ báo cáo theo danh mục:

1. terms tạo bucket cho từng category.
2. sum tính tổng revenue và cost trong mỗi category.
3. bucket_script tính profit và profit margin từ hai tổng đó.
4. bucket_selector loại category không đạt ngưỡng lợi nhuận.
5. bucket_sort sắp xếp category theo profit và chỉ trả một số bucket đầu.

### 2.1. Pipeline aggregation không chạy trực tiếp trên từng document

Pipeline aggregation nhận đầu vào là kết quả của aggregation khác. Trong ví dụ trên, Bucket Script không duyệt từng order để tự cộng doanh thu; các sum aggregation đã tính tổng trong mỗi bucket. Script chỉ dùng các kết quả đó để tạo metric mới.

```mermaid
flowchart TD
    A["Search query / filter"] --> B["Bucket aggregation: terms theo category"]
    B --> C["Metric aggregation: sum revenue, sum cost"]
    C --> D["Bucket Script: profit, margin"]
    D --> E["Bucket Selector: giữ bucket đạt ngưỡng"]
    E --> F["Bucket Sort: sort và giới hạn bucket"]
    F --> G["Aggregation response"]
```

Sơ đồ thể hiện luồng xử lý logic. Các pipeline aggregation chỉ làm việc trên cây kết quả aggregation; chúng không sửa dữ liệu đã index.

## 3. Chuẩn bị dữ liệu thực hành

Ta tạo index sales_pipeline_demo để tính doanh thu, chi phí, lợi nhuận và biên lợi nhuận theo category. Các lệnh dùng Kibana Dev Tools hoặc Elasticsearch Console trên cluster dev/test.

### 3.1. Mapping

```http
PUT /sales_pipeline_demo
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "revenue_vnd": { "type": "double" },
      "cost_vnd": { "type": "double" },
      "quantity": { "type": "integer" },
      "order_date": { "type": "date" }
    }
  }
}
```

Doanh thu và chi phí dùng kiểu số để có thể cộng và tính toán. Với tiền tệ thực tế, cần chọn quy ước lưu trữ phù hợp; nhiều hệ thống lưu đơn vị nhỏ nhất bằng integer/long để tránh sai số floating point.

### 3.2. Index document mẫu

```http
PUT /sales_pipeline_demo/_doc/o-001
{
  "order_id": "o-001",
  "category": "headphones",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 5000000,
  "cost_vnd": 3500000,
  "quantity": 10,
  "order_date": "2026-11-01"
}

PUT /sales_pipeline_demo/_doc/o-002
{
  "order_id": "o-002",
  "category": "headphones",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 2000000,
  "cost_vnd": 1300000,
  "quantity": 4,
  "order_date": "2026-11-02"
}

PUT /sales_pipeline_demo/_doc/o-003
{
  "order_id": "o-003",
  "category": "earbuds",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 4000000,
  "cost_vnd": 3200000,
  "quantity": 20,
  "order_date": "2026-11-03"
}

PUT /sales_pipeline_demo/_doc/o-004
{
  "order_id": "o-004",
  "category": "earbuds",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 2000000,
  "cost_vnd": 1400000,
  "quantity": 10,
  "order_date": "2026-11-04"
}

PUT /sales_pipeline_demo/_doc/o-005
{
  "order_id": "o-005",
  "category": "speakers",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 3000000,
  "cost_vnd": 2700000,
  "quantity": 6,
  "order_date": "2026-11-05"
}

PUT /sales_pipeline_demo/_doc/o-006
{
  "order_id": "o-006",
  "category": "accessories",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 1000000,
  "cost_vnd": 600000,
  "quantity": 25,
  "order_date": "2026-11-06"
}

PUT /sales_pipeline_demo/_doc/o-007
{
  "order_id": "o-007",
  "category": "wearables",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 10000000,
  "cost_vnd": 9500000,
  "quantity": 8,
  "order_date": "2026-11-07"
}

PUT /sales_pipeline_demo/_doc/o-008
{
  "order_id": "o-008",
  "category": "headphones",
  "region": "north",
  "status": "cancelled",
  "revenue_vnd": 900000,
  "cost_vnd": 500000,
  "quantity": 2,
  "order_date": "2026-11-08"
}

POST /sales_pipeline_demo/_refresh
```

Document o-008 có trạng thái cancelled để minh họa query filter. Các phép tính báo cáo sẽ chỉ tính đơn hàng paid.

### 3.3. Kết quả kỳ vọng trước khi dùng pipeline

Với các đơn hàng paid:

| Category | Revenue | Cost | Profit | Margin |
|---|---:|---:|---:|---:|
| headphones | 7.000.000 | 4.800.000 | 2.200.000 | 31,43% |
| earbuds | 6.000.000 | 4.600.000 | 1.400.000 | 23,33% |
| speakers | 3.000.000 | 2.700.000 | 300.000 | 10,00% |
| accessories | 1.000.000 | 600.000 | 400.000 | 40,00% |
| wearables | 10.000.000 | 9.500.000 | 500.000 | 5,00% |

Margin được tính bằng:

\[
ProfitMargin(\%) =
\frac{Revenue - Cost}{Revenue} \times 100
\]

Ta sẽ dùng các số liệu này để kiểm tra Bucket Script, Bucket Selector và Bucket Sort.

## 4. buckets_path: cách pipeline đọc metric

Pipeline aggregation cần biết metric đầu vào nằm ở đâu. Tham số buckets_path ánh xạ một tên biến trong script với đường dẫn aggregation.

Ví dụ:

```json
"buckets_path": {
  "revenue": "total_revenue",
  "cost": "total_cost"
}
```

Script có thể đọc hai giá trị thông qua params.revenue và params.cost.

Một số quy tắc:

- Đường dẫn metric thường tham chiếu tên aggregation con trong bucket hiện tại.
- Với bucket aggregation lồng nhau, dùng dấu > để đi qua các cấp bucket.
- Với multi-value metric aggregation, có thể cần chỉ rõ phần metric như stats.avg.
- _count là đường dẫn đặc biệt để tham chiếu doc_count của bucket trong các pipeline aggregation hỗ trợ.
- Metric đầu vào phải có giá trị số phù hợp với phép tính.

Ví dụ đường dẫn:

| Đường dẫn | Ý nghĩa |
|---|---|
| total_revenue | Metric con tên total_revenue trong bucket hiện tại |
| sales_stats.avg | Giá trị avg của multi-value metric sales_stats |
| by_region>total_revenue | Đi qua bucket aggregation by_region để tới metric con |
| _count | Số document trong bucket, với pipeline hỗ trợ path này |

Đường dẫn phải phù hợp với cấu trúc aggregation thực tế. Nếu tên metric sai hoặc metric không tồn tại ở scope đó, Elasticsearch có thể báo lỗi khi parse hoặc chạy aggregation.

## 5. Bucket Script: tính metric mới cho từng bucket

Bucket Script là parent pipeline aggregation. Nó chạy script cho từng bucket của parent multi-bucket aggregation và tạo ra một metric số mới từ các metric đã có.

### 5.1. Ví dụ tính profit

Ta nhóm order theo category, tính tổng revenue và cost, sau đó lấy hiệu:

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        }
      }
    }
  }
}
```

Trong mỗi bucket:

1. total_revenue tính tổng doanh thu.
2. total_cost tính tổng chi phí.
3. profit lấy hai giá trị đó và tính hiệu.

Một phần response minh họa:

```json
{
  "key": "headphones",
  "doc_count": 2,
  "total_revenue": {
    "value": 7000000.0
  },
  "total_cost": {
    "value": 4800000.0
  },
  "profit": {
    "value": 2200000.0
  }
}
```

Bucket Script không cộng trực tiếp các document và không tạo bucket mới. Nó chỉ tạo một metric dẫn xuất cho bucket hiện tại.

### 5.2. Tính profit margin

Có thể tham chiếu metric profit vừa tạo để tính tỷ lệ:

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "margin_percent": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "profit": "profit"
            },
            "script": "params.revenue > 0 ? 100.0 * params.profit / params.revenue : 0.0",
            "format": "###.##"
          }
        }
      }
    }
  }
}
```

format định dạng chuỗi hiển thị bổ sung value_as_string; giá trị số value vẫn được giữ để các bước xử lý tiếp theo sử dụng. Kiểm tra response thực tế khi cần hiển thị số thập phân hoặc đơn vị tiền tệ.

Điều kiện params.revenue > 0 ngăn phép chia cho 0. Nếu nghiệp vụ có cách xử lý riêng cho category không có doanh thu, hãy chọn giá trị trả về phù hợp thay vì mặc định 0 một cách máy móc.

### 5.3. Dùng _count để tính trung bình trên mỗi document

Bucket Script cũng có thể kết hợp metric với số document trong bucket:

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "average_revenue_per_order": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "orders": "_count"
            },
            "script": "params.orders > 0 ? params.revenue / params.orders : 0.0"
          }
        }
      }
    }
  }
}
```

Trong bucket headphones, doc_count bằng 2 và total_revenue bằng 7.000.000, nên doanh thu trung bình mỗi order là 3.500.000.

### 5.4. gap_policy và metric bị thiếu

Pipeline aggregation có thể gặp bucket không có giá trị đầu vào hợp lệ. gap_policy quy định cách xử lý gap:

| Giá trị | Ý nghĩa |
|---|---|
| skip | Bỏ qua bucket có giá trị đầu vào bị thiếu |
| insert_zeros | Thay giá trị bị thiếu bằng 0 |

Ví dụ:

```json
{
  "bucket_script": {
    "buckets_path": {
      "revenue": "total_revenue",
      "cost": "total_cost"
    },
    "gap_policy": "skip",
    "script": "params.revenue - params.cost"
  }
}
```

Chọn insert_zeros chỉ khi số 0 thực sự có ý nghĩa nghiệp vụ. Nếu một metric bị thiếu do dữ liệu không đầy đủ, biến nó thành 0 có thể làm báo cáo sai.

## 6. Bucket Selector: lọc bucket bằng script

Bucket Selector là parent pipeline aggregation dùng script trả về Boolean. Bucket có script trả true được giữ lại; bucket trả false bị loại khỏi kết quả aggregation.

### 6.1. Chỉ giữ category có profit tối thiểu

Giả sử báo cáo chỉ cần category có lợi nhuận ít nhất 500.000 VND:

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "profitable_only": {
          "bucket_selector": {
            "buckets_path": {
              "profit": "profit"
            },
            "script": "params.profit >= 500000"
          }
        }
      }
    }
  }
}
```

Trong dữ liệu lab:

- headphones có profit 2.200.000: giữ lại.
- earbuds có profit 1.400.000: giữ lại.
- speakers có profit 300.000: loại.
- accessories có profit 400.000: loại.
- wearables có profit 500.000: giữ lại vì đạt ngưỡng.

### 6.2. Kết hợp nhiều điều kiện

Có thể lọc theo profit và margin cùng lúc:

```json
{
  "bucket_selector": {
    "buckets_path": {
      "profit": "profit",
      "margin": "margin_percent"
    },
    "script": "params.profit >= 500000 && params.margin >= 15"
  }
}
```

Với điều kiện này:

- headphones: profit 2.200.000 và margin khoảng 31,43% → giữ.
- earbuds: profit 1.400.000 và margin khoảng 23,33% → giữ.
- speakers: profit dưới 500.000 và margin dưới 15% → loại.
- accessories: profit dưới 500.000 dù margin cao → loại.
- wearables: profit đạt 500.000 nhưng margin dưới 15% → loại.

Kết quả cuối cùng chỉ còn headphones và earbuds.

### 6.3. Bucket Selector không giảm công việc aggregation phía trước

Đây là điểm rất quan trọng về hiệu năng:

- Elasticsearch vẫn phải chạy parent bucket aggregation.
- Các metric aggregation như sum vẫn phải tính cho các bucket.
- Bucket Script cần được thực hiện để tạo metric đầu vào.
- Bucket Selector chỉ loại bucket khỏi kết quả sau khi các giá trị cần thiết đã được tính.

Vì vậy, Bucket Selector **không tương đương query filter** và không phải cách giảm số document được xử lý. Nếu muốn giảm document đầu vào, hãy đặt điều kiện trong query hoặc filter aggregation. Dùng Bucket Selector khi điều kiện phụ thuộc vào kết quả metric của bucket.

### 6.4. Bucket Selector không lọc search hits

Bucket Selector chỉ ảnh hưởng bucket trong cây aggregation. Nó không xóa document khỏi index, không thay đổi kết quả query và không loại hit khỏi hits.hits. Nếu request có size lớn hơn 0, hits vẫn phản ánh query ban đầu, trong khi aggregation response có thể chỉ còn một số bucket.

### 6.5. gap_policy

Bucket Selector cũng hỗ trợ gap_policy. Với skip, bucket có đầu vào bị thiếu sẽ không được script đánh giá theo cách thông thường; với insert_zeros, giá trị thiếu được thay bằng 0. Cần chọn theo semantics của báo cáo và kiểm thử trường hợp metric không có dữ liệu.

## 7. Bucket Sort: sắp xếp và giới hạn bucket

Bucket Sort là parent pipeline aggregation dùng để sắp xếp các bucket của parent multi-bucket aggregation, sau đó có thể bỏ qua một số bucket đầu và giới hạn số bucket trả về.

### 7.1. Sắp xếp theo metric

Ví dụ sắp xếp category theo profit giảm dần:

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "sort_by_profit": {
          "bucket_sort": {
            "sort": [
              {
                "profit": {
                  "order": "desc"
                }
              },
              {
                "_key": {
                  "order": "asc"
                }
              }
            ]
          }
        }
      }
    }
  }
}
```

Bucket Sort sắp xếp theo profit giảm dần. Nếu hai bucket có cùng profit, _key tăng dần được dùng làm tiêu chí phụ để thứ tự ổn định hơn.

### 7.2. Dùng from và size

Bucket Sort có thể lấy một lát cắt của danh sách bucket:

```json
{
  "bucket_sort": {
    "sort": [
      {
        "profit": {
          "order": "desc"
        }
      }
    ],
    "from": 0,
    "size": 2
  }
}
```

- from: 0: bắt đầu từ bucket đầu tiên.
- size: 2: chỉ giữ tối đa hai bucket sau khi sắp xếp.
- from: 2, size: 2: bỏ hai bucket đầu và lấy hai bucket tiếp theo trong tập bucket hiện có.

from và size ở đây điều khiển bucket trong aggregation response; chúng không phải from/size của search hits.

### 7.3. Sắp xếp theo key hoặc document count

Bucket Sort hỗ trợ các tiêu chí đặc biệt:

| Sort path | Ý nghĩa |
|---|---|
| _key | Khóa bucket, ví dụ tên category |
| _count | Số document trong bucket |
| Tên metric con | Giá trị metric aggregation hoặc pipeline metric trong bucket |

Ví dụ sort theo document count giảm dần:

```json
{
  "bucket_sort": {
    "sort": [
      {
        "_count": {
          "order": "desc"
        }
      }
    ],
    "size": 5
  }
}
```

Sort theo _count trả bucket có nhiều document nhất trong tập bucket mà parent đã cung cấp. Nếu cần xếp theo doanh thu, lợi nhuận hoặc tỷ lệ đã tính, hãy dùng path tới metric tương ứng.

## 8. Kết hợp cả ba pipeline aggregation

Báo cáo cuối cùng cần:

1. Chỉ tính đơn hàng đã thanh toán.
2. Gom theo category.
3. Tính tổng revenue và cost.
4. Tính profit và margin.
5. Giữ category có profit ít nhất 500.000 VND và margin ít nhất 15%.
6. Sắp xếp profit giảm dần và chỉ lấy hai category đầu.

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "margin_percent": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "profit": "profit"
            },
            "script": "params.revenue > 0 ? 100.0 * params.profit / params.revenue : 0.0",
            "format": "###.##"
          }
        },
        "keep_profitable": {
          "bucket_selector": {
            "buckets_path": {
              "profit": "profit",
              "margin": "margin_percent"
            },
            "script": "params.profit >= 500000 && params.margin >= 15"
          }
        },
        "top_by_profit": {
          "bucket_sort": {
            "sort": [
              {
                "profit": {
                  "order": "desc"
                }
              },
              {
                "_key": {
                  "order": "asc"
                }
              }
            ],
            "from": 0,
            "size": 2
          }
        }
      }
    }
  }
}
```

Kết quả kỳ vọng theo dữ liệu lab:

| Thứ tự | Category | Revenue | Cost | Profit | Margin |
|---:|---|---:|---:|---:|---:|
| 1 | headphones | 7.000.000 | 4.800.000 | 2.200.000 | 31,43% |
| 2 | earbuds | 6.000.000 | 4.600.000 | 1.400.000 | 23,33% |

Đọc luồng:

- Query loại order cancelled trước khi aggregation chạy.
- Terms tạo bucket category.
- Sum tính hai metric cơ sở.
- Bucket Script tạo profit và margin_percent.
- Bucket Selector giữ các bucket đạt hai ngưỡng.
- Bucket Sort sắp xếp các bucket còn lại và trả tối đa hai bucket.

Pipeline aggregation được khai báo như các aggregation con của by_category, cùng scope với các metric mà chúng tham chiếu. Hãy kiểm tra response trên phiên bản Elasticsearch đang chạy nếu thay đổi cấu trúc hoặc dependency giữa nhiều pipeline aggregation.

Các pipeline trong ví dụ là các aggregation anh em dưới cùng parent bucket. Không đặt Bucket Selector làm child của Bucket Script hoặc đặt Bucket Sort làm child của Bucket Selector; mỗi pipeline cần nằm trong scope multi-bucket aggregation phù hợp và tham chiếu metric qua buckets_path.

## 9. Giới hạn quan trọng của Bucket Sort với Terms

Bucket Sort chỉ xử lý các bucket mà parent multi-bucket aggregation đã tạo và trả về cho bước pipeline. Nó **không thể khôi phục bucket đã bị parent loại trước đó**.

Ví dụ:

```json
{
  "terms": {
    "field": "category",
    "size": 20
  },
  "aggs": {
    "top_by_profit": {
      "bucket_sort": {
        "sort": [
          {
            "profit": {
              "order": "desc"
            }
          }
        ],
        "size": 5
      }
    }
  }
}
```

Bucket Sort chỉ sắp xếp tối đa 20 bucket do Terms parent trả về. Nếu index có 50.000 category, các category không nằm trong 20 bucket ban đầu sẽ không thể xuất hiện sau Bucket Sort.

### 9.1. Parent terms.size và bucket_sort.size là hai giới hạn khác nhau

| Tham số | Tác động |
|---|---|
| terms.size | Giới hạn số bucket mà Terms parent trả về |
| terms.shard_size | Điều chỉnh số candidate bucket được lấy từ mỗi shard để giảm sai lệch khi tổng hợp Terms |
| bucket_sort.from | Bỏ qua bucket đầu trong tập parent đã trả |
| bucket_sort.size | Giới hạn số bucket cuối cùng trong pipeline response |

Nếu parent terms.size là 20 và bucket_sort.size là 5, pipeline chỉ có thể trả tối đa 5 trong 20 bucket đó.

### 9.2. Không dùng Bucket Sort như phân trang toàn bộ bucket

Bucket Sort có from và size, nhưng đó là phân trang trên tập bucket đã được parent trả về. Tăng from không yêu cầu Terms parent tìm thêm bucket ngoài giới hạn size.

Nếu cần duyệt một tập key lớn theo từng trang, hãy tìm hiểu Composite aggregation và after_key. Composite được thiết kế cho việc phân trang bucket key; Bucket Sort phù hợp với việc sắp xếp/giới hạn kết quả của parent bucket hiện có.

### 9.3. Cẩn trọng khi xếp hạng Terms theo pipeline metric

Terms parent đã chọn candidate bucket trước khi Bucket Sort chạy. Do đó, Bucket Sort không bảo đảm tìm được top category theo profit trên toàn bộ cardinality cao nếu Terms đã bỏ qua category có profit cao nhưng không lọt vào candidate set ban đầu.

Để có báo cáo xếp hạng đáng tin cậy:

- Chọn terms.size và shard_size phù hợp với số nhóm và phân bố dữ liệu.
- Kiểm thử trên dữ liệu nhiều shard, có phân bố lệch.
- Nếu cần duyệt toàn bộ key, dùng chiến lược phân trang bucket phù hợp.
- Nếu cần xếp hạng toàn cục chính xác trên cardinality rất cao, cân nhắc thiết kế dữ liệu/luồng xử lý chuyên biệt thay vì giả định một Bucket Sort nhỏ sẽ thấy mọi bucket.

## 10. Bucket Script, Selector và Sort khác nhau thế nào?

| Pipeline | Đầu vào | Kết quả | Có loại bucket? | Có sắp xếp? |
|---|---|---|---|---|
| Bucket Script | Metric path và script số | Metric mới trong từng bucket | Không | Không |
| Bucket Selector | Metric path và script Boolean | Giữ hoặc loại bucket | Có | Không |
| Bucket Sort | Bucket parent và sort path | Danh sách bucket đã sắp xếp/giới hạn | Có thể bỏ bucket ngoài lát cắt | Có |

### 10.1. Khi nào dùng Bucket Script?

Dùng khi cần metric dẫn xuất từ các metric đã có:

- Profit = revenue - cost.
- Conversion rate = conversions / visits.
- Average order value = revenue / order count.
- Tỷ lệ giữa hai metric hoặc điểm tổng hợp có công thức.

Script cần trả về kiểu số phù hợp. Nếu mẫu số có thể bằng 0 hoặc metric đầu vào có thể thiếu, phải xử lý rõ.

### 10.2. Khi nào dùng Bucket Selector?

Dùng khi muốn loại bucket dựa trên kết quả metric:

- Chỉ giữ category có revenue trên ngưỡng.
- Chỉ giữ region có số khách hàng duy nhất đủ lớn.
- Chỉ giữ ngày có conversion rate cao hơn mục tiêu.

Nếu điều kiện chỉ phụ thuộc field document như status hoặc tenant, nên dùng query/filter trước aggregation thay vì tính xong rồi mới loại bucket.

### 10.3. Khi nào dùng Bucket Sort?

Dùng khi muốn:

- Sắp xếp bucket theo metric đã tính.
- Chọn top N bucket trong tập parent đã trả về.
- Lấy lát cắt bucket với from và size.
- Tạo thứ tự phụ theo _key để ổn định kết quả khi metric bằng nhau.

## 11. buckets_path lồng nhiều cấp

Trong aggregation nhiều tầng, pipeline cần tham chiếu đúng scope. Ví dụ:

```json
{
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          },
          "aggs": {
            "total_revenue": {
              "sum": {
                "field": "revenue_vnd"
              }
            },
            "average_revenue": {
              "bucket_script": {
                "buckets_path": {
                  "revenue": "total_revenue",
                  "orders": "_count"
                },
                "script": "params.orders > 0 ? params.revenue / params.orders : 0.0"
              }
            }
          }
        }
      }
    }
  }
}
```

Bucket Script được đặt bên trong by_category, vì vậy nó tính trung bình cho từng bucket category trong từng region. Nếu tham chiếu aggregation ở cấp bucket khác, đường dẫn phải đi qua đúng cấp bucket bằng dấu >.

Đừng nhầm path tới metric với tên field trong document. buckets_path tham chiếu tên aggregation trong cây aggregation, còn metric aggregation mới chỉ định field document cần tính.

## 12. gap_policy, giá trị rỗng và lỗi script

Pipeline aggregation phụ thuộc metric đầu vào. Một số bucket có thể không có dữ liệu hoặc metric không được tạo như mong đợi.

### 12.1. Chọn gap policy

| Trường hợp | skip | insert_zeros |
|---|---|---|
| Không có giá trị đầu vào | Bỏ qua bucket trong pipeline | Thay giá trị thiếu bằng 0 |
| Chỉ số thiếu mang nghĩa “không có dữ liệu” | Thường phù hợp hơn | Có thể gây hiểu sai thành 0 |
| Không có doanh thu mang nghĩa doanh thu bằng 0 | Cần cân nhắc semantics | Có thể phù hợp |

Không nên chọn insert_zeros chỉ để tránh lỗi. Số 0 và dữ liệu không có là hai trạng thái khác nhau trong báo cáo.

### 12.2. Kiểm tra phép chia

```painless
params.denominator > 0
    ? params.numerator / params.denominator
    : 0.0
```

Hãy quyết định giá trị thay thế theo yêu cầu nghiệp vụ. Trong một số báo cáo, bỏ qua bucket không có mẫu số có thể đúng hơn việc trả 0%.

### 12.3. Giữ script đơn giản

Bucket Script và Bucket Selector dùng Painless. Nên:

- Tham chiếu metric qua params thay vì truy vấn lại document.
- Tránh vòng lặp và cấu trúc script phức tạp không cần thiết.
- Kiểm tra kiểu dữ liệu và mẫu số.
- Dùng script source ổn định để tận dụng script compilation cache.
- Không nối input không tin cậy trực tiếp vào script source.

## 13. Hiệu năng và cách đặt điều kiện đúng tầng

Pipeline aggregation hữu ích nhưng có thêm công việc sau khi bucket/metric đã được tính. Hãy đặt mỗi điều kiện ở tầng phù hợp:

| Điều kiện | Nơi nên xử lý |
|---|---|
| Chỉ lấy order đã paid | Query/filter trước aggregation |
| Chỉ lấy ngày trong tháng | Range query hoặc filter aggregation |
| Chỉ giữ category có profit > ngưỡng | Bucket Selector |
| Tính profit từ revenue và cost | Bucket Script |
| Sắp xếp category theo profit | Bucket Sort |
| Giới hạn số category parent tạo ra | Parent bucket aggregation, ví dụ Terms size |

### 13.1. Query filter trước aggregation

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "region": "north" } },
        {
          "range": {
            "order_date": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
```

Query filter giảm tập document đi vào aggregation. Bucket Selector chỉ nên được dùng cho điều kiện phụ thuộc metric của bucket mà query/filter không thể biểu đạt trực tiếp.

### 13.2. Giới hạn số bucket

Terms size lớn có thể tạo nhiều bucket và sub-aggregation. Nếu mỗi bucket lại chứa nhiều pipeline aggregation, chi phí xử lý và response tăng. Hãy:

- Giới hạn kích thước parent bucket theo nhu cầu.
- Không tạo nhiều metric/pipeline không được sử dụng.
- Dùng filter query để giảm document trước aggregation.
- Tránh lồng quá nhiều tầng bucket có cardinality cao.
- Theo dõi latency, heap, circuit breaker và kích thước response.

## 14. Những lỗi thường gặp

**Lỗi 1 — Đặt Bucket Script ngoài multi-bucket aggregation.** Bucket Script cần một tập bucket cha để chạy trên từng bucket.

**Lỗi 2 — Dùng tên field document trong buckets_path.** Path phải tham chiếu tên aggregation, ví dụ total_revenue, không phải field revenue_vnd.

**Lỗi 3 — Nhầm Bucket Selector với query filter.** Selector lọc bucket sau khi metric được tính; query filter giảm document đầu vào.

**Lỗi 4 — Nghĩ Bucket Selector loại search hits.** Nó chỉ loại bucket khỏi aggregation response.

**Lỗi 5 — Dùng Bucket Selector để giảm chi phí sum.** Các aggregation cần thiết đã phải chạy trước khi selector đánh giá điều kiện.

**Lỗi 6 — Chia cho 0 trong Bucket Script.** Kiểm tra mẫu số và định nghĩa hành vi cho bucket không có doanh thu.

**Lỗi 7 — Dùng insert_zeros cho mọi gap.** Dữ liệu thiếu không phải lúc nào cũng đồng nghĩa giá trị bằng 0.

**Lỗi 8 — Dùng Bucket Sort mà không tăng parent Terms size.** Bucket Sort không nhìn thấy bucket parent đã loại trước đó.

**Lỗi 9 — Nhầm bucket_sort.size với terms.size.** Một cái giới hạn kết quả pipeline; một cái giới hạn bucket parent trả về.

**Lỗi 10 — Nghĩ from của Bucket Sort phân trang toàn bộ bucket.** Nó chỉ bỏ qua bucket trong tập parent hiện có.

**Lỗi 11 — Xếp hạng toàn cục trên Terms candidate set nhỏ.** Category không được Terms chọn sẽ không thể xuất hiện trong Bucket Sort.

**Lỗi 12 — Sort theo metric chưa tồn tại.** Tên sort path phải trùng với metric aggregation trong bucket và đúng scope.

**Lỗi 13 — Dùng script quá phức tạp.** Script chạy trên từng bucket; nhiều bucket cùng script nặng có thể làm tăng latency.

**Lỗi 14 — Chỉ nhìn kết quả cuối mà không kiểm tra metric trung gian.** Khi kết quả bất thường, chạy riêng Bucket Script và đối chiếu sum trước khi thêm selector/sort.

## 15. Tích hợp Java API Client và Spring Data Elasticsearch

Elasticsearch Java API Client hỗ trợ pipeline aggregation qua các builder tương ứng. Tên builder và kiểu dữ liệu cụ thể phụ thuộc phiên bản client; REST request trong bài là cách kiểm chứng semantics trên cluster.

Ví dụ khởi tạo Bucket Script bằng Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import java.util.Map;

Aggregation profitAggregation = Aggregation.of(a -> a
    .bucketScript(bs -> bs
        .bucketsPath(Map.of(
            "revenue", "total_revenue",
            "cost", "total_cost"
        ))
        .script(Script.of(s -> s.inline(i -> i
            .source("params.revenue - params.cost")
        )))
    )
);
```

Aggregation này được đặt làm child aggregation của Terms theo category, cùng scope với total_revenue và total_cost. Tương tự, Bucket Selector dùng script Boolean; Bucket Sort nhận danh sách sort options, from và size.

Với Spring Data Elasticsearch, có thể dùng NativeQuery hoặc native aggregation builder theo phiên bản đang chạy. Nên kiểm thử request JSON và response aggregation trên cluster tích hợp, sau đó ánh xạ các metric vào DTO báo cáo riêng.

### 15.1. Tách DTO báo cáo khỏi entity

Response aggregation không phải document domain thông thường. Một DTO báo cáo có thể chứa:

- category key.
- document count.
- total revenue và total cost.
- profit và margin percent.

Tách DTO giúp API không phụ thuộc vào toàn bộ cấu trúc aggregation response và tránh nhầm bucket metric với field trong document.

## 16. Quy trình debug pipeline aggregation

Khi kết quả cuối không như mong đợi, hãy kiểm tra theo từng tầng:

1. Chạy query và parent bucket aggregation, chưa thêm pipeline.
2. Thêm các metric cơ sở như sum/avg và kiểm tra doc_count.
3. Thêm Bucket Script, đối chiếu phép tính thủ công trên một vài bucket.
4. Thêm Bucket Selector và kiểm tra từng bucket bị loại bởi điều kiện nào.
5. Thêm Bucket Sort, xác nhận sort path và parent size.
6. Kiểm tra các trường hợp metric thiếu, mẫu số bằng 0 và bucket rỗng.
7. Thử trên nhiều shard và dữ liệu phân bố lệch.

Profile API có thể giúp phân tích thời gian thực thi của query/aggregation trong môi trường chẩn đoán, nhưng có overhead. Benchmark latency bình thường bằng request không bật profile.

## 17. Bài tập thực hành

### Bài 1 — Tính profit bằng Bucket Script

Dùng index sales_pipeline_demo, nhóm theo category và tính tổng revenue, cost. Thêm Bucket Script tính profit.

**Kết quả mong đợi:** profit của headphones là 2.200.000 VND và earbuds là 1.400.000 VND.

### Bài 2 — Tính margin percent

Thêm metric margin percent và xử lý trường hợp revenue bằng 0. Kiểm tra format hiển thị và giá trị số.

**Kết quả mong đợi:** phân biệt value với value_as_string, hiểu cách bảo vệ phép chia.

### Bài 3 — Lọc bucket theo profit

Dùng Bucket Selector để giữ category có profit tối thiểu 500.000 VND.

**Kết quả mong đợi:** xác định headphones, earbuds và wearables được giữ theo ngưỡng này.

### Bài 4 — Lọc theo profit và margin

Thêm điều kiện margin tối thiểu 15%. So sánh kết quả trước và sau selector.

**Kết quả mong đợi:** chỉ còn headphones và earbuds.

### Bài 5 — Sort theo profit

Dùng Bucket Sort để sắp xếp profit giảm dần và lấy hai bucket đầu.

**Kết quả mong đợi:** headphones đứng trước earbuds.

### Bài 6 — Thử parent size

Tạo thêm nhiều category, đặt Terms size nhỏ rồi tăng bucket_sort.size. Quan sát vì sao Bucket Sort không thể trả bucket parent chưa tạo.

**Kết quả mong đợi:** phân biệt giới hạn parent và pipeline.

### Bài 7 — Bucket Selector và query filter

So sánh lọc status=paid bằng query với việc tạo bucket theo status rồi dùng selector. Ghi lại số document và chi phí.

**Kết quả mong đợi:** hiểu điều kiện document nên đặt trước aggregation, còn selector dành cho metric theo bucket.

### Bài 8 — Xử lý gap

Tạo bucket có metric đầu vào thiếu hoặc bằng 0. Thử skip và insert_zeros, ghi lại tác động lên script và kết quả báo cáo.

**Kết quả mong đợi:** chọn gap policy theo semantics dữ liệu.

### Bài 9 — Viết service Java

Tạo service trả category, profit, margin và top 5 bucket theo profit. Ánh xạ response sang DTO báo cáo.

**Kết quả mong đợi:** tích hợp pipeline aggregation mà không trộn bucket response với document entity.

## 18. Câu hỏi tự kiểm tra

1. Bucket aggregation, metric aggregation và pipeline aggregation khác nhau thế nào?
2. Vì sao pipeline aggregation chạy trên kết quả của aggregation khác?
3. Bucket Script trả về loại giá trị nào?
4. buckets_path dùng để làm gì?
5. Khi nào cần dùng _count?
6. Dấu > trong buckets_path có ý nghĩa gì?
7. format của Bucket Script thay đổi giá trị số hay chỉ định dạng chuỗi?
8. Bucket Selector yêu cầu script trả về kiểu gì?
9. Bucket Selector có làm giảm số document được query xử lý không?
10. Bucket Selector có loại search hits không?
11. Bucket Sort có thể sort theo những path đặc biệt nào?
12. from và size của Bucket Sort tác động lên phần nào?
13. Vì sao terms.size giới hạn khả năng của Bucket Sort?
14. terms.shard_size có vai trò gì?
15. Vì sao Bucket Sort không phải giải pháp phân trang toàn bộ bucket?
16. Khi nào nên dùng Composite aggregation?
17. Khác nhau giữa query filter và Bucket Selector là gì?
18. skip và insert_zeros khác nhau thế nào?
19. Cần kiểm tra gì khi script có phép chia?
20. Nên debug pipeline aggregation theo thứ tự nào?

## 19. Ghi nhớ

Bucket Script **tính metric mới** từ các metric trong từng bucket. Bucket Selector **giữ hoặc loại bucket** theo điều kiện Boolean. Bucket Sort **sắp xếp và giới hạn bucket** mà parent aggregation đã cung cấp. Cả ba là pipeline aggregation, hoạt động trên kết quả aggregation và không thay thế query/filter để giảm document đầu vào.

Khi kết hợp chúng, hãy tạo metric cơ sở trước, tham chiếu đúng bằng buckets_path, xử lý gap và phép chia rõ ràng, sau đó mới lọc và sắp xếp. Đặc biệt, Bucket Sort không thể thấy bucket mà parent Terms đã loại do size hoặc candidate selection. Chọn parent bucket size phù hợp, benchmark trên dữ liệu nhiều shard và dùng Composite khi cần duyệt bucket key theo trang.
