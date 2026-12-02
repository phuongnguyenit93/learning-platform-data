# Sub-aggregation và xây dựng thống kê theo nhiều chiều

## 1. Từ một con số tổng hợp đến báo cáo nhiều chiều

Một cửa hàng trực tuyến muốn xây dashboard doanh thu. Chỉ biết tổng doanh thu toàn hệ thống là chưa đủ. Đội vận hành cần trả lời:

- Doanh thu theo danh mục sản phẩm là bao nhiêu?
- Trong mỗi danh mục, thương hiệu nào đóng góp nhiều nhất?
- Với từng thương hiệu, doanh thu thay đổi theo tháng ra sao?
- Mỗi nhóm có bao nhiêu đơn hàng, bao nhiêu sản phẩm và giá trị trung bình thế nào?
- Có thể tách số liệu theo khu vực, trạng thái đơn hàng hoặc tenant không?

Elasticsearch hỗ trợ xây dựng các báo cáo đó bằng **bucket aggregation**, **metric aggregation** và **sub-aggregation**:

- Bucket aggregation chia document thành các nhóm.
- Metric aggregation tính tổng, trung bình, min, max hoặc số lượng distinct ước lượng.
- Sub-aggregation đặt aggregation bên trong một bucket aggregation để tiếp tục chia nhóm hoặc tính metric trên chính tập document của bucket cha.

Ví dụ, một báo cáo có thể đi theo cấu trúc:

```text
Doanh thu
└── category
    ├── revenue, quantity, order count
    └── brand
        ├── revenue, average price
        └── month
            ├── revenue
            └── quantity
```

Sub-aggregation giúp mô tả dữ liệu theo nhiều chiều trong cùng một Search request. Thiết kế tốt cần xác định rõ document đại diện cho đơn hàng, dòng hàng hay sản phẩm; nếu không, các phép đếm và tổng có thể mang ý nghĩa sai.

Bài thuộc chương **Aggregation cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu bucket aggregation, metric aggregation và sub-aggregation khác nhau thế nào.
2. Thiết kế cây aggregation theo category, brand, region và thời gian.
3. Kết hợp Terms, Date Histogram, Filters và metric aggregation.
4. Tính tổng, trung bình, số lượng và số lượng distinct ước lượng theo từng bucket.
5. Hiểu ý nghĩa của document count khi document đại diện cho order line.
6. Dùng nested aggregation và reverse_nested cho mảng object có mapping nested.
7. Dùng pipeline aggregation để tính toán hoặc sắp xếp bucket đã tạo.
8. Kiểm soát số lượng bucket, sai số và chi phí khi lồng nhiều chiều.
9. Thực hành REST API và tích hợp aggregation với Java/Spring.

## 2. Ba khái niệm cần phân biệt

### 2.1. Bucket aggregation

Bucket aggregation tạo các nhóm document theo một điều kiện hoặc giá trị field. Một số loại thường dùng:

| Aggregation | Cách chia nhóm |
|---|---|
| `terms` | Một bucket cho mỗi giá trị distinct được chọn |
| `date_histogram` | Bucket theo khoảng thời gian |
| `histogram` | Bucket theo khoảng số |
| `range` | Bucket theo các khoảng được khai báo |
| `filters` | Bucket theo từng query filter |
| `nested` | Chuyển phạm vi aggregation vào nested documents |

Bucket có thể chứa `doc_count` và các aggregation con.

### 2.2. Metric aggregation

Metric aggregation tính toán trên các document thuộc phạm vi hiện tại:

| Metric | Ý nghĩa |
|---|---|
| `sum` | Tổng giá trị |
| `avg` | Trung bình |
| `min`, `max` | Giá trị nhỏ nhất/lớn nhất |
| `value_count` | Số giá trị được đếm trong field |
| `cardinality` | Số giá trị distinct ước lượng |
| `stats` | Count, min, max, avg, sum |
| `extended_stats` | Stats cùng phương sai và độ lệch chuẩn |
| `percentiles` | Các phân vị |

Metric aggregation thường là aggregation lá trong cây, vì nó trả kết quả số thay vì tạo bucket con.

### 2.3. Sub-aggregation

Sub-aggregation là aggregation được khai báo trong `aggs` của một bucket aggregation cha.

Ví dụ:

```json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        }
      }
    }
  }
}
```

Ở đây, `by_category` là bucket aggregation cha; mỗi category tạo một bucket; `revenue` là metric sub-aggregation chạy trên document của bucket category tương ứng.

Sub-aggregation có thể là một metric hoặc một bucket aggregation khác, rồi tiếp tục có sub-aggregation sâu hơn. Chính cấu trúc lồng này tạo ra báo cáo nhiều chiều.

## 3. Xác định đúng document grain trước khi tổng hợp

Trước khi viết query, cần xác định một document đại diện cho điều gì. Với báo cáo bán hàng, có ít nhất ba mô hình phổ biến:

| Document grain | Một document đại diện cho | `doc_count` trong category có nghĩa |
|---|---|---|
| Order | Một đơn hàng | Số đơn hàng có category đó |
| Order line | Một dòng sản phẩm trong đơn | Số dòng hàng thuộc category đó |
| Product | Một sản phẩm trong catalog | Số sản phẩm thuộc category đó |

Trong bài lab, mỗi document là **một order line**. Vì vậy:

- `doc_count` là số dòng hàng, không phải số đơn hàng duy nhất.
- `sum(quantity)` là tổng số đơn vị sản phẩm.
- `sum(line_total)` là tổng doanh thu dòng hàng.
- `cardinality(order_id)` là ước lượng số đơn hàng distinct, không mặc định chính xác tuyệt đối.

Đây là quy tắc quan trọng nhất của báo cáo: metric chỉ có ý nghĩa khi document grain và đơn vị đo được xác định rõ.

## 4. Chuẩn bị dữ liệu lab

Ta xây dựng báo cáo theo cây category → brand → month. Dữ liệu mẫu có tenant, khu vực, ngày bán, số lượng, đơn giá và tổng tiền của dòng hàng.

### Bước 1 — Tạo index và mapping

```http
PUT /sales-lines-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "line_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "sold_at": { "type": "date" },
      "quantity": { "type": "integer" },
      "unit_price": { "type": "double" },
      "line_total": { "type": "double" }
    }
  }
}
```

Các field dùng để chia nhóm như `category`, `brand`, `region`, `tenant_id` là `keyword`. `sold_at` là `date`; `quantity`, `unit_price`, `line_total` là numeric để tính metric.

`number_of_replicas: 0` chỉ phục vụ lab một node. Production cần cấu hình replica theo yêu cầu sẵn sàng và khả năng cluster.

### Bước 2 — Nạp order line mẫu

```http
POST /sales-lines-lab/_bulk?refresh=wait_for
{"index":{"_id":"l-001"}}
{"order_id":"o-100","line_id":"l-001","product_id":"p-01","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-01-05T10:00:00+07:00","quantity":2,"unit_price":1200000,"line_total":2400000}
{"index":{"_id":"l-002"}}
{"order_id":"o-100","line_id":"l-002","product_id":"p-02","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-01-05T10:00:00+07:00","quantity":1,"unit_price":500000,"line_total":500000}
{"index":{"_id":"l-003"}}
{"order_id":"o-101","line_id":"l-003","product_id":"p-03","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","region":"north","status":"completed","sold_at":"2026-01-18T14:00:00+07:00","quantity":1,"unit_price":1800000,"line_total":1800000}
{"index":{"_id":"l-004"}}
{"order_id":"o-102","line_id":"l-004","product_id":"p-04","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-02-03T09:00:00+07:00","quantity":3,"unit_price":1100000,"line_total":3300000}
{"index":{"_id":"l-005"}}
{"order_id":"o-103","line_id":"l-005","product_id":"p-05","tenant_id":"tenant-a","category":"monitor","brand":"Dell","region":"north","status":"completed","sold_at":"2026-02-12T11:00:00+07:00","quantity":1,"unit_price":4200000,"line_total":4200000}
{"index":{"_id":"l-006"}}
{"order_id":"o-104","line_id":"l-006","product_id":"p-06","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","region":"south","status":"cancelled","sold_at":"2026-02-20T15:00:00+07:00","quantity":2,"unit_price":450000,"line_total":900000}
{"index":{"_id":"l-007"}}
{"order_id":"o-105","line_id":"l-007","product_id":"p-07","tenant_id":"tenant-b","category":"keyboard","brand":"Keychron","region":"central","status":"completed","sold_at":"2026-03-02T10:00:00+07:00","quantity":2,"unit_price":1750000,"line_total":3500000}
{"index":{"_id":"l-008"}}
{"order_id":"o-106","line_id":"l-008","product_id":"p-08","tenant_id":"tenant-a","category":"monitor","brand":"Dell","region":"south","status":"completed","sold_at":"2026-03-15T10:00:00+07:00","quantity":2,"unit_price":3900000,"line_total":7800000}
{"index":{"_id":"l-009"}}
{"order_id":"o-107","line_id":"l-009","product_id":"p-09","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","region":"north","status":"completed","sold_at":"2026-03-22T10:00:00+07:00","quantity":1,"unit_price":1850000,"line_total":1850000}
```

Bulk body là NDJSON, không phải JSON array. Mỗi action và source là một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`. `refresh=wait_for` giúp dữ liệu lab searchable sau khi ghi.

## 5. Sub-aggregation theo category → brand → month

Đây là ví dụ chính của bài. Truy vấn giới hạn tenant A và các dòng hàng hoàn tất trong năm 2026, sau đó chia category, brand và tháng.

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "completed" } },
        {
          "range": {
            "sold_at": {
              "gte": "2026-01-01T00:00:00+07:00",
              "lt": "2027-01-01T00:00:00+07:00"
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
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        },
        "average_line_value": {
          "avg": {
            "field": "line_total"
          }
        },
        "order_count_estimate": {
          "cardinality": {
            "field": "order_id",
            "precision_threshold": 1000
          }
        },
        "by_brand": {
          "terms": {
            "field": "brand",
            "size": 5
          },
          "aggs": {
            "brand_revenue": {
              "sum": {
                "field": "line_total"
              }
            },
            "brand_units": {
              "sum": {
                "field": "quantity"
              }
            },
            "by_month": {
              "date_histogram": {
                "field": "sold_at",
                "calendar_interval": "month",
                "time_zone": "Asia/Ho_Chi_Minh",
                "min_doc_count": 0
              },
              "aggs": {
                "monthly_revenue": {
                  "sum": {
                    "field": "line_total"
                  }
                },
                "monthly_units": {
                  "sum": {
                    "field": "quantity"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

### 5.1. Đọc cây kết quả

```text
aggregations
└── by_category
    └── buckets[]
        ├── key: keyboard | mouse | monitor
        ├── doc_count
        ├── revenue
        ├── units
        ├── average_line_value
        ├── order_count_estimate
        └── by_brand
            └── buckets[]
                ├── key: Logitech | Keychron | Dell
                ├── doc_count
                ├── brand_revenue
                ├── brand_units
                └── by_month
                    └── buckets[]
                        ├── key_as_string
                        ├── doc_count
                        ├── monthly_revenue
                        └── monthly_units
```

Mỗi cấp chỉ xử lý các document thuộc bucket cha. Ví dụ, `by_month` nằm bên trong một brand bucket của category keyboard nên chỉ tổng hợp các dòng hàng thuộc đúng category và brand đó.

### 5.2. Vì sao có `size: 0` ở Search request?

`size: 0` ở cấp Search request yêu cầu không trả danh sách hits. Aggregation vẫn chạy trên tập document phù hợp với query. Đây là lựa chọn thường dùng cho dashboard hoặc API báo cáo chỉ cần thống kê.

Nó khác `size` nằm trong Terms aggregation:

- Search `size`: số hit document trả về.
- Terms `size`: số bucket của aggregation trả về.

### 5.3. Vì sao query filter nằm ngoài aggregation?

`query.bool.filter` giới hạn tập document đầu vào cho toàn bộ aggregation. Trong ví dụ:

- Chỉ tenant A được tính.
- Chỉ order line có status completed được tính.
- Chỉ dữ liệu trong khoảng ngày được tính.

Đặt tenant filter ở server từ identity đã xác thực. Không để client tùy ý chọn tenant và coi filter là cơ chế phân quyền độc lập.

## 6. Kết hợp nhiều metric trong cùng một bucket

Trong mỗi category bucket, có thể tính nhiều metric cùng lúc:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "average_unit_price": {
          "avg": {
            "field": "unit_price"
          }
        },
        "min_price": {
          "min": {
            "field": "unit_price"
          }
        },
        "max_price": {
          "max": {
            "field": "unit_price"
          }
        },
        "price_stats": {
          "stats": {
            "field": "unit_price"
          }
        },
        "price_percentiles": {
          "percentiles": {
            "field": "unit_price",
            "percents": [50, 90, 95]
          }
        }
      }
    }
  }
}
```

Một bucket category có thể chứa nhiều kết quả metric độc lập. Không cần chạy nhiều Search request chỉ để lấy sum, avg, min, max trên cùng một tập document.

### 6.1. `value_count` không phải distinct count

- `value_count` đếm số giá trị được ghi nhận trong field.
- `cardinality` ước lượng số giá trị distinct.
- `doc_count` đếm số document trong bucket.

Nếu một document có một `order_id` thì `value_count(order_id)` thường bằng `doc_count`, dù nhiều dòng hàng có thể cùng một order ID. Muốn ước lượng số đơn hàng duy nhất, dùng cardinality hoặc mô hình dữ liệu phù hợp.

### 6.2. Cardinality là ước lượng

`cardinality` dùng thuật toán HyperLogLog++ để ước lượng số lượng distinct với bộ nhớ giới hạn. `precision_threshold` điều khiển mức chính xác/bộ nhớ mục tiêu; giá trị lớn hơn có thể tăng độ chính xác nhưng cũng tăng chi phí. Đây không phải cam kết kết quả luôn chính xác tuyệt đối.

Nếu báo cáo tài chính yêu cầu số đơn hàng duy nhất chính xác tuyệt đối, hãy cân nhắc mô hình hóa dữ liệu hoặc quy trình tính toán có bảo đảm chính xác thay vì mặc định dùng cardinality.

## 7. Nhiều chiều độc lập với Filters aggregation

Terms aggregation chia theo các giá trị field. Filters aggregation chia document theo các điều kiện định nghĩa trước, phù hợp khi dashboard cần các nhóm nghiệp vụ cố định.

Ví dụ tách completed, cancelled và pending:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_status": {
      "filters": {
        "filters": {
          "completed": {
            "term": {
              "status": "completed"
            }
          },
          "cancelled": {
            "term": {
              "status": "cancelled"
            }
          },
          "pending": {
            "term": {
              "status": "pending"
            }
          }
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          }
        }
      }
    }
  }
}
```

Kết quả có một bucket cho mỗi filter được đặt tên. Trong mỗi bucket trạng thái, sub-aggregation `revenue` tính tổng tiền và `by_category` tiếp tục chia theo category.

### 7.1. `filters` và `terms` khác nhau

| Tiêu chí | `terms` | `filters` |
|---|---|---|
| Cách tạo bucket | Từ giá trị field xuất hiện trong dữ liệu | Từ query filter do người viết định nghĩa |
| Số bucket | Phụ thuộc cardinality và `size` | Theo số filter đã khai báo |
| Bucket không có document | Thường không xuất hiện nếu không có term | Có thể trả bucket với `doc_count: 0` |
| Dùng khi | Top category/brand/status | Nhóm nghiệp vụ cố định như active/inactive hoặc các dải điều kiện |

Một document có thể khớp nhiều filter bucket nếu các filter chồng lấn. Vì thế tổng `doc_count` của các bucket filters không nhất thiết bằng số document duy nhất.

## 8. Date Histogram lồng trong Terms

Date Histogram tạo bucket theo thời gian. Khi đặt bên trong Terms aggregation, có thể xem xu hướng theo tháng của từng category hoặc brand.

Ví dụ category → tháng:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "monthly": {
          "date_histogram": {
            "field": "sold_at",
            "calendar_interval": "month",
            "time_zone": "Asia/Ho_Chi_Minh",
            "min_doc_count": 0,
            "extended_bounds": {
              "min": "2026-01-01",
              "max": "2026-06-30"
            }
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "line_total"
              }
            }
          }
        }
      }
    }
  }
}
```

### 8.1. Calendar interval và fixed interval

- `calendar_interval: month` chia theo tháng lịch, có độ dài khác nhau.
- `fixed_interval: 30d` chia theo khoảng thời gian cố định 30 ngày, không tương đương tháng lịch.
- `time_zone` quyết định cách căn bucket theo múi giờ.

Với báo cáo theo tháng của doanh nghiệp Việt Nam, cần thống nhất múi giờ nghiệp vụ, ví dụ `Asia/Ho_Chi_Minh`. Dữ liệu timestamp nên lưu nhất quán, thường là UTC hoặc có offset rõ ràng.

### 8.2. `min_doc_count` và `extended_bounds`

- `min_doc_count: 0` cho phép tạo bucket rỗng trong khoảng bounds được yêu cầu.
- `extended_bounds` mở rộng phạm vi bucket để bao gồm các mốc biên ngay cả khi không có document ở đó.
- `hard_bounds` có thể giới hạn phạm vi bucket được tạo trong những trường hợp cần kiểm soát miền thời gian.

`extended_bounds` không thay thế query range. Nếu cần giới hạn document đầu vào từ tháng 1 đến tháng 6, vẫn nên đặt range filter trong query. Bounds điều khiển bucket timeline, còn query điều khiển document được tổng hợp.

## 9. Xây dựng thống kê theo khu vực và category

Một báo cáo khác có thể cần category → region → metric:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "completed" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "by_region": {
          "terms": {
            "field": "region",
            "size": 10
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "line_total"
              }
            },
            "units": {
              "sum": {
                "field": "quantity"
              }
            },
            "average_unit_price": {
              "avg": {
                "field": "unit_price"
              }
            }
          }
        }
      }
    }
  }
}
```

Kết quả thể hiện doanh thu từng khu vực bên trong mỗi category. Đây là cấu trúc hữu ích cho dashboard drill-down: người dùng chọn category rồi xem các region tương ứng.

## 10. Filter aggregation so với query filter

Hai cách đều có thể giới hạn document nhưng phạm vi áp dụng khác nhau.

### 10.1. Query filter giới hạn toàn bộ aggregation

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "completed"
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Mọi aggregation bên dưới chỉ thấy các document completed.

### 10.2. Filter aggregation giới hạn một nhánh

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "all_lines_by_category": {
      "terms": {
        "field": "category"
      }
    },
    "completed_only": {
      "filter": {
        "term": {
          "status": "completed"
        }
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          }
        },
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        }
      }
    }
  }
}
```

Ở đây, `all_lines_by_category` tổng hợp mọi trạng thái; `completed_only` tạo một bucket filter riêng; các sub-aggregation trong `completed_only` chỉ tính trên document completed.

Dùng filter aggregation khi cùng một Search request cần nhiều nhánh thống kê trên các tập document khác nhau.

## 11. Nested aggregation cho mảng object

Một document sản phẩm có thể chứa mảng variants:

```json
{
  "product_id": "p-500",
  "name": "Laptop",
  "variants": [
    {
      "sku": "LAP-BLK-16",
      "color": "black",
      "stock": 5
    },
    {
      "sku": "LAP-SLV-32",
      "color": "silver",
      "stock": 8
    }
  ]
}
```

Nếu `variants` được map là object thông thường, Elasticsearch flatten các field của object array. Khi cần giữ quan hệ giữa các field của từng phần tử, khai báo kiểu `nested`.

### 11.1. Mapping nested

```http
PUT /products-nested-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Nested object được index như các nested documents riêng có liên kết với parent document. Cách này bảo toàn quan hệ giữa color, SKU và stock của từng variant, nhưng tăng số document nội bộ và chi phí truy vấn/aggregation.

### 11.2. Nested aggregation

```http
GET /products-nested-lab/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "total_stock": {
              "sum": {
                "field": "variants.stock"
              }
            }
          }
        }
      }
    }
  }
}
```

`nested` aggregation chuyển phạm vi từ parent document sang nested documents tại path `variants`. `doc_count` trong bucket màu lúc này đếm nested variant documents, không phải số sản phẩm cha.

### 11.3. Quay về parent với reverse_nested

Nếu cần đếm sản phẩm cha theo màu:

```http
GET /products-nested-lab/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "parent_products": {
              "reverse_nested": {},
              "aggs": {
                "product_count": {
                  "cardinality": {
                    "field": "product_id"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

`reverse_nested` chuyển từ nested scope về parent scope. `doc_count` trong bucket `parent_products` đếm parent documents được liên kết với nested bucket đó. Chỉ dùng `reverse_nested` bên trong nested aggregation phù hợp với mapping.

## 12. Pipeline sub-aggregation

Pipeline aggregation không đọc trực tiếp document field như metric aggregation thông thường. Nó lấy kết quả từ các aggregation/bucket đã được tính trước thông qua `buckets_path`.

Một số pipeline aggregation:

| Pipeline | Mục đích |
|---|---|
| `bucket_script` | Tính giá trị mới từ metric trong bucket |
| `bucket_selector` | Lọc bucket theo biểu thức |
| `bucket_sort` | Sắp xếp và giới hạn bucket đã tạo |
| `derivative` | Tính mức thay đổi giữa các bucket liên tiếp |
| `cumulative_sum` | Tính tổng tích lũy |
| `moving_fn` | Tính toán trên cửa sổ bucket trượt |

### 12.1. Tính doanh thu trên mỗi đơn vị

Trong mỗi category, có thể tính `revenue_per_unit` từ tổng doanh thu và tổng quantity:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        },
        "revenue_per_unit": {
          "bucket_script": {
            "buckets_path": {
              "total_revenue": "revenue",
              "total_units": "units"
            },
            "script": "params.total_units > 0 ? params.total_revenue / params.total_units : 0"
          }
        }
      }
    }
  }
}
```

`buckets_path` đặt alias cho các metric đầu vào. Script sử dụng giá trị metric đã được tính trong từng category bucket. Trường hợp mẫu xử lý chia cho 0 để tránh lỗi khi bucket không có quantity.

### 12.2. Lọc bucket theo metric

Ví dụ chỉ giữ category có doanh thu lớn hơn 5 triệu:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "high_revenue_only": {
          "bucket_selector": {
            "buckets_path": {
              "amount": "revenue"
            },
            "script": "params.amount > 5000000"
          }
        }
      }
    }
  }
}
```

Pipeline selector chạy sau khi bucket và metric đã được tính. Nó có thể loại bucket khỏi response, nhưng không làm Elasticsearch tránh công việc tính bucket/metric ban đầu.

### 12.3. Bucket sort chỉ sắp xếp bucket đã có

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 50
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "top_by_revenue": {
          "bucket_sort": {
            "sort": [
              {
                "revenue": {
                  "order": "desc"
                }
              }
            ],
            "size": 5
          }
        }
      }
    }
  }
}
```

`bucket_sort` chỉ sắp xếp các bucket cha đã được tạo và trả về từ Terms aggregation. Nó không thể khôi phục các category đã bị loại trước đó do Terms `size` hoặc shard candidate selection. Nếu cần top category theo doanh thu toàn cục, phải thiết kế chiến lược phân phối và ordering phù hợp, kiểm tra giới hạn chính xác của sub-aggregation ordering; không dựa vào bucket_sort để sửa candidate bị thiếu.

## 13. Top document bên trong từng bucket

Đôi khi dashboard cần số liệu tổng hợp cùng một vài sản phẩm đại diện trong mỗi nhóm. Có thể dùng `top_hits` hoặc `top_metrics` làm sub-aggregation.

Ví dụ lấy sản phẩm có giá trị dòng hàng cao nhất trong từng category:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "top_lines": {
          "top_hits": {
            "size": 2,
            "sort": [
              {
                "line_total": {
                  "order": "desc"
                }
              }
            ],
            "_source": [
              "product_id",
              "brand",
              "line_total",
              "sold_at"
            ]
          }
        }
      }
    }
  }
}
```

`top_hits` trả các document đầy đủ hơn nhưng có thể tốn bộ nhớ và response lớn. Nếu chỉ cần một vài field sort/value, cân nhắc `top_metrics` để giảm payload. Giới hạn số hit mỗi bucket và tổng số bucket.

## 14. Giới hạn số bucket và kiểm soát hiệu năng

Sub-aggregation nhiều chiều có thể tạo số bucket tăng theo cấp số nhân.

Ví dụ:

- 20 category.
- Mỗi category có 30 brand.
- Mỗi brand có 12 month.
- Mỗi month có thêm 5 region.

Số bucket lá tối đa theo cấu trúc lý thuyết có thể lên tới:

\[
20 \times 30 \times 12 \times 5 = 36{,}000
\]

Đây chưa tính bucket trung gian, metric, shard-level structures và các nhánh khác. Elasticsearch có giới hạn `search.max_buckets` để bảo vệ cluster khỏi response có quá nhiều bucket.

### 14.1. Nguyên tắc giảm chi phí

1. Dùng query filter để giới hạn tenant, thời gian và trạng thái ngay từ đầu.
2. Chỉ yêu cầu chiều thống kê mà dashboard thật sự cần.
3. Đặt `size` hợp lý cho từng Terms aggregation.
4. Tránh nhiều tầng Terms cardinality cao.
5. Dùng Date Histogram với khoảng thời gian phù hợp.
6. Giới hạn `top_hits` theo bucket.
7. Dùng Composite aggregation khi cần duyệt toàn bộ bucket theo trang.
8. Theo dõi heap, latency, aggregation circuit breaker và số bucket.
9. Cân nhắc báo cáo pre-aggregated hoặc transform khi cùng một thống kê được truy vấn thường xuyên trên dữ liệu lớn.

### 14.2. Sub-aggregation không làm giảm số document đầu vào

Lồng aggregation không có nghĩa mỗi tầng chỉ đọc một phần dữ liệu độc lập. Mỗi bucket con được tính trên document thuộc bucket cha. Nếu có nhiều chiều, Elasticsearch vẫn phải xử lý tập dữ liệu và cấu trúc bucket tương ứng.

Đừng tạo nhiều nhánh aggregation chỉ để “lấy sẵn mọi thứ”. Hãy thiết kế response theo nhu cầu thực tế của dashboard.

## 15. Đọc response và tránh nhầm đơn vị

Với cây category → brand → month:

- `by_category.buckets[].doc_count`: số order-line document của category.
- `revenue.value`: tổng `line_total` trong category.
- `units.value`: tổng quantity trong category.
- `order_count_estimate.value`: ước lượng số `order_id` distinct.
- `by_brand.buckets[].doc_count`: số order-line document thuộc brand trong category.
- `by_month.buckets[].doc_count`: số order-line document của brand trong tháng.
- `monthly_revenue.value`: tổng tiền trong tháng và brand đó.

### 15.1. Tổng doanh thu ở các cấp

Nếu các bucket con bao phủ toàn bộ bucket cha và không có sai số/candidate bị bỏ, tổng revenue của các brand có thể cộng về revenue category. Nhưng điều này không đúng nếu:

- Terms `size` cắt bỏ bucket.
- Filter hoặc `min_doc_count` loại một phần bucket.
- Dữ liệu có missing field hoặc multi-valued field.
- Terms aggregation phân tán có metric contribution thiếu do candidate.

Luôn kiểm tra phạm vi bucket và sai số trước khi đối chiếu tổng.

### 15.2. Metric trung bình không cộng được

Không cộng các giá trị `avg` của từng bucket để ra average tổng. Muốn tính average tổng, phải cộng `sum` và chia cho `value_count` hoặc dùng `avg` ở cấp cha trên đúng field và tập document. Average của các average con chỉ đúng trong trường hợp trọng số phù hợp.

## 16. Tích hợp Java API Client

Ví dụ xây dựng aggregation category → brand → month bằng Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.CalendarInterval;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class SalesAggregationService {
    private final ElasticsearchClient client;

    public SalesAggregationService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Void> aggregateSales() throws IOException {
        return client.search(s -> s
            .index("sales-lines-lab")
            .size(0)
            .aggregations("by_category", a -> a
                .terms(t -> t
                    .field("category")
                    .size(10)
                )
                .aggregations("revenue", child -> child
                    .sum(sum -> sum.field("line_total"))
                )
                .aggregations("by_brand", child -> child
                    .terms(t -> t
                        .field("brand")
                        .size(5)
                    )
                    .aggregations("orders", metric -> metric
                        .cardinality(c -> c.field("order_id"))
                    )
                    .aggregations("by_month", month -> month
                        .dateHistogram(h -> h
                            .field("sold_at")
                            .calendarInterval(CalendarInterval.Month)
                            .timeZone("Asia/Ho_Chi_Minh")
                        )
                        .aggregations("monthly_revenue", metric -> metric
                            .sum(sum -> sum.field("line_total"))
                        )
                    )
                )
            ),
            Void.class
        );
    }
}
```

Đây là ví dụ xây request; tên enum và builder có thể thay đổi theo phiên bản Java API Client. Trong ứng dụng thật, thêm query filter cho tenant/status/date range ở server trước khi chạy aggregation.

### 16.1. Đọc các bucket và metric

Ví dụ duyệt response:

```java
var categories = response.aggregations()
    .get("by_category")
    .sterms();

for (var categoryBucket : categories.buckets().array()) {
    String category = categoryBucket.key();
    double categoryRevenue = categoryBucket.aggregations()
        .get("revenue")
        .sum()
        .value();

    var brands = categoryBucket.aggregations()
        .get("by_brand")
        .sterms();

    for (var brandBucket : brands.buckets().array()) {
        String brand = brandBucket.key();
        long orderEstimate = brandBucket.aggregations()
            .get("orders")
            .cardinality()
            .value();

        var months = brandBucket.aggregations()
            .get("by_month")
            .dateHistogram();

        for (var monthBucket : months.buckets().array()) {
            double monthRevenue = monthBucket.aggregations()
                .get("monthly_revenue")
                .sum()
                .value();

            System.out.printf(
                "%s / %s / %s: revenue=%.2f%n",
                category,
                brand,
                monthBucket.keyAsString(),
                monthRevenue
            );
        }
    }
}
```

`categoryRevenue`, `brand` và `orderEstimate` minh họa cách đọc các nhánh khác nhau; điều chỉnh kiểu số và accessor theo generated API của phiên bản client. `cardinality` là ước lượng, nên đặt tên biến/field phản ánh đúng điều đó.

## 17. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ aggregation thông qua `ElasticsearchOperations` và query abstraction như `NativeQuery`. Cú pháp builder và package thay đổi theo phiên bản; khi xây dựng báo cáo nhiều chiều, cần dùng đúng version dependency đang chạy.

Một cách tổ chức service:

```java
import org.springframework.stereotype.Service;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;

@Service
public class SalesReportService {
    private final ElasticsearchOperations operations;

    public SalesReportService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    // Build a NativeQuery with the category -> brand -> month
    // aggregation tree, execute through operations.search(...),
    // then map the aggregation response to a report DTO.
}
```

Với aggregation phức tạp hoặc cần các tính năng mới của Elasticsearch, có thể dùng Java API Client trực tiếp trong Spring service. Tách query builder khỏi controller để:

- Whitelist field được phép group.
- Lấy tenant từ security context đã xác thực.
- Giới hạn số bucket và thời gian truy vấn.
- Chuẩn hóa response aggregation thành DTO ổn định cho frontend.
- Ghi log truy vấn và metric vận hành.

Không nhận raw aggregation DSL từ client và gửi thẳng tới cluster.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Revenue category lớn hơn tổng brand | Terms `size` của brand cắt bucket hoặc có sai số phân tán | Kiểm tra `size`, `shard_size`, error bound và bucket còn lại. |
| `doc_count` được hiểu là số order | Mỗi document thực ra là order line | Xác định document grain; dùng cardinality(order_id) nếu chấp nhận ước lượng. |
| Average tổng không bằng trung bình các average con | Các bucket có số document khác nhau | Tính từ sum/count hoặc chạy avg ở cấp cha. |
| Tháng bị lệch ngày | Thiếu `time_zone` hoặc timestamp không nhất quán | Thống nhất UTC/offset và timezone nghiệp vụ. |
| Không thấy tháng không có giao dịch | `min_doc_count` mặc định loại bucket rỗng | Dùng `min_doc_count: 0` và bounds phù hợp. |
| Nested aggregation không chạy | Field chưa map kiểu `nested` | Kiểm tra mapping; cần tạo index đúng schema và reindex nếu thay đổi. |
| Nested `doc_count` lớn hơn product count | Count đang đếm nested documents | Dùng `reverse_nested` để quay về parent scope. |
| Pipeline không tìm thấy metric | `buckets_path` sai tên hoặc sai cấp | Kiểm tra tên aggregation và đường dẫn tương đối trong bucket hiện tại. |
| Bucket selector không làm query nhanh hơn nhiều | Pipeline chạy sau khi bucket/metric đã được tính | Giảm bucket đầu vào và lọc sớm bằng query/filter khi phù hợp. |
| Bucket sort không trả category doanh thu cao nhất | Terms parent đã cắt candidate trước bucket_sort | Tăng candidate có kiểm soát hoặc thiết kế ordering/Composite phù hợp. |
| Vượt `search.max_buckets` | Quá nhiều tầng và cardinality | Giảm size/chiều, dùng Composite hoặc pre-aggregation. |
| Kết quả khác báo cáo SQL | Khác grain, timezone, missing values hoặc distinct-count approximation | Chuẩn hóa định nghĩa metric và đối chiếu cùng tập dữ liệu. |

## 19. Checklist thiết kế thống kê nhiều chiều

**Mô hình dữ liệu**

- Một document đại diện cho order, order line hay product?
- Field group-by có mapping keyword/date/numeric đúng?
- Mảng object có cần `nested` để giữ quan hệ giữa các field?
- Missing field và multi-valued field được xử lý thế nào?

**Cây aggregation**

- Bucket cha và bucket con có phản ánh chiều báo cáo?
- Metric nằm đúng scope bucket?
- Có cần Terms, Date Histogram, Filters hay Nested?
- Có cần quay lại parent bằng `reverse_nested`?
- Pipeline `buckets_path` trỏ đúng metric?

**Tính đúng**

- `doc_count` đang đếm loại document nào?
- Cardinality có chấp nhận sai số không?
- Average có được tính theo trọng số đúng?
- Timezone và khoảng ngày có thống nhất?
- Terms size/order có làm mất bucket?

**Hiệu năng**

- Tổng số bucket có thể tạo ra?
- Có nhiều Terms cardinality cao lồng nhau không?
- `top_hits` có giới hạn size?
- Có dùng Composite khi cần duyệt tất cả bucket?
- Đã đo latency, heap và circuit breaker?

**Bảo mật và ứng dụng**

- Tenant filter được thêm từ server?
- Client chỉ chọn chiều group-by đã whitelist?
- Response được chuyển thành DTO ổn định?
- Có timeout, giới hạn size và logging phù hợp?

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Category → brand → month

Trong `sales-lines-lab`:

1. Chạy aggregation category → brand → month.
2. Tính revenue, units và average line value ở mỗi cấp.
3. Chỉ lấy tenant A và status completed.
4. Kiểm tra tổng doanh thu category và tổng brand.
5. Giải thích nếu hai tổng không khớp.

### Bài tập 2 — Thống kê theo region

Thêm chiều region bên dưới category. So sánh doanh thu giữa north, south và central. Giới hạn khoảng thời gian theo quý và đặt timezone Việt Nam.

### Bài tập 3 — Filters aggregation

Tạo các bucket completed, cancelled và pending. Trong từng bucket, tính doanh thu theo category. Giải thích vì sao một document có thể thuộc nhiều filter bucket nếu các filter chồng lấn.

### Bài tập 4 — Nested và reverse_nested

Tạo index sản phẩm có variants kiểu nested. Thống kê stock theo color, sau đó dùng reverse_nested để đếm parent products theo màu.

### Bài tập 5 — Pipeline aggregation

Tính revenue per unit bằng bucket_script. Dùng bucket_selector để lọc category có doanh thu cao. Thử bucket_sort và giải thích giới hạn khi Terms parent đã cắt bucket.

### Bài tập 6 — Kiểm soát bucket explosion

Tạo cây category → brand → region → month. Tính số bucket lý thuyết, giảm size từng chiều và so sánh latency/response. Xác định khi nào nên chuyển sang Composite aggregation.

### Câu hỏi

1. Bucket aggregation khác metric aggregation thế nào?
2. Sub-aggregation chạy trên tập document nào?
3. Vì sao cần xác định document grain trước khi tổng hợp?
4. `doc_count` của order-line index có phải số đơn hàng không?
5. `cardinality` khác `value_count` thế nào?
6. Khi nào dùng Filters aggregation thay cho Terms?
7. `calendar_interval` khác `fixed_interval` ra sao?
8. Khi nào cần nested và reverse_nested?
9. Pipeline aggregation lấy dữ liệu từ đâu?
10. Vì sao bucket_sort không thể khôi phục bucket đã bị Terms loại?
11. Vì sao không cộng trực tiếp các average con để ra average tổng?
12. Những yếu tố nào làm số bucket và chi phí tăng theo cấp số nhân?

## 21. Tài liệu tham khảo chính thức

- [Sub-aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations): cách lồng aggregation bên trong bucket.
- [Bucket aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations/bucket-aggregations): Terms, Date Histogram, Filters và các loại bucket.
- [Metric aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations/metric-aggregations): Sum, Avg, Stats, Cardinality và các metric.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): calendar/fixed interval, timezone và bounds.
- [Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): tổng hợp nested documents.
- [Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): quay về parent scope.
- [Pipeline aggregations](https://www.elastic.co/docs/reference/aggregations/pipeline): Bucket Script, Bucket Selector, Bucket Sort và các pipeline khác.
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): giới hạn số bucket qua `search.max_buckets`.
- [Java API Client aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations): xây dựng và đọc aggregation trong Java.

**Ghi nhớ:** Sub-aggregation tạo ra báo cáo nhiều chiều bằng cách lồng bucket và metric trong cùng một cây. Hãy xác định document grain trước, đặt metric đúng scope, dùng Terms cho nhóm theo giá trị, Date Histogram cho thời gian, Filters cho nhóm điều kiện và Nested/Reverse Nested khi cần giữ quan hệ giữa object array. Pipeline aggregation tính trên bucket đã có; nó không thay thế bước chọn bucket ban đầu. Luôn kiểm soát số bucket, cardinality, sai số và quyền truy cập để dashboard vừa đúng nghiệp vụ vừa vận hành ổn định.
