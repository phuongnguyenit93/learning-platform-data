# Cây aggregation, bucket, metric và phạm vi dữ liệu đầu vào

## 1. Aggregation dùng để trả lời câu hỏi nào?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Search query thường trả về danh sách document phù hợp. Hệ thống phân tích còn cần trả lời các câu hỏi tổng hợp:

- Có bao nhiêu đơn hàng theo từng danh mục?
- Tổng doanh thu và giá trị đơn hàng trung bình của mỗi danh mục là bao nhiêu?
- Doanh thu theo trạng thái và khu vực thay đổi thế nào?
- Trong tháng nào số đơn tăng mạnh?
- SKU nào xuất hiện nhiều nhất trong các dòng hàng?

**Aggregation** là cơ chế phân tích dữ liệu ngay trong Elasticsearch. Một request có thể vừa tìm document, vừa gom nhóm chúng thành bucket, vừa tính các metric trên từng nhóm.

Trọng tâm bài học là ba thành phần:

1. **Aggregation tree**: cấu trúc cây gồm aggregation cha, aggregation con và các nhánh cùng cấp.
2. **Bucket aggregation**: chia tập document thành các nhóm theo điều kiện hoặc giá trị.
3. **Metric aggregation**: tính toán một hoặc nhiều giá trị trên tập document hiện tại.

Ngoài cấu trúc cây, phải hiểu **phạm vi dữ liệu đầu vào**. Query ở cấp search, `global`, `filter`, `post_filter`, `nested` và `reverse_nested` có thể làm aggregation nhìn thấy những tập document khác nhau.

Sau bài học, người học có thể đọc và thiết kế aggregation tree; phân biệt bucket với metric; chọn `terms`, `range`, `histogram`, `date_histogram`, `filter` và `filters`; dùng `sum`, `avg`, `min`, `max`, `value_count`, `cardinality`, `stats` và `percentiles`; đồng thời giải thích query scope, filter bucket, global scope, post-filter scope và nested scope.

## 2. Cây aggregation gồm những gì?

Aggregation được khai báo trong phần `aggs` hoặc `aggregations` của search request. Mỗi aggregation có tên do ứng dụng đặt, một loại aggregation và các tham số riêng. Một bucket aggregation có thể chứa aggregation con trong `aggs`.

Ví dụ:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        },
        "average_order": {
          "avg": {
            "field": "amount"
          }
        },
        "by_status": {
          "terms": {
            "field": "status"
          },
          "aggs": {
            "status_revenue": {
              "sum": {
                "field": "amount"
              }
            }
          }
        }
      }
    }
  }
}
```

Cây logic:

```mermaid
flowchart TD
    A["Search request<br/>query scope"] --> B["by_category<br/>terms bucket"]
    B --> C["revenue<br/>sum metric"]
    B --> D["average_order<br/>avg metric"]
    B --> E["by_status<br/>terms bucket"]
    E --> F["status_revenue<br/>sum metric"]
```

- `by_category` tạo bucket cho mỗi giá trị category.
- `revenue` và `average_order` tính trên document trong bucket category tương ứng.
- `by_status` tiếp tục chia document của từng category theo status.
- `status_revenue` tính tổng amount trong từng bucket status.

### 2.1. Aggregation cha và aggregation con

Aggregation con được thực hiện trên **phạm vi document mà bucket cha đã tạo ra**. Vì `by_status` nằm bên trong `by_category`, nó chỉ phân nhóm status của document thuộc category hiện tại.

Nếu `by_status` nằm ngang hàng với `by_category`, cả hai chạy trên cùng phạm vi đầu vào của aggregation tree. Vị trí trong cây vì thế mang ý nghĩa về phạm vi, không chỉ là cách trình bày JSON.

Một bucket aggregation có thể chứa metric aggregation, bucket aggregation khác hoặc pipeline aggregation. Pipeline aggregation tham chiếu kết quả bằng `buckets_path`; phần này sẽ được học sâu hơn ở chủ đề pipeline aggregation.

### 2.2. Tên aggregation và kiểu aggregation

Tên như `by_category`, `revenue` hoặc `average_order` do ứng dụng tự đặt. Kiểu aggregation là tên API như `terms`, `sum` hoặc `avg`.

```json
{
  "revenue": {
    "sum": {
      "field": "amount"
    }
  }
}
```

Ở đây `revenue` là tên kết quả trong response; `sum` mới là kiểu metric aggregation. Có thể đổi tên `revenue` thành `total_sales` mà không thay đổi phép tính.

## 3. Bucket aggregation: chia document thành các nhóm

Bucket aggregation tạo nhóm document dựa trên giá trị field, khoảng giá trị hoặc điều kiện. Mỗi bucket có `doc_count`, tức số document thuộc bucket trong phạm vi hiện tại.

`doc_count` không phải tổng số giá trị trong field và cũng không phải số document của toàn index. Nó đếm document trong bucket đang xét. Với nested aggregation, document được đếm có thể là nested document thay vì root document.

### 3.1. Terms: nhóm theo giá trị rời rạc

Dùng `terms` để nhóm theo category, status, region, brand hoặc field có tập giá trị rời rạc:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status",
        "size": 10,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
```

| Tham số | Ý nghĩa |
| --- | --- |
| `field` | Field dùng để phân nhóm. |
| `size` | Số bucket tối đa trả về. |
| `order` | Sắp xếp theo `_count`, `_key` hoặc metric con. |
| `min_doc_count` | Số document tối thiểu để bucket được trả về. |
| `missing` | Giá trị thay thế để gom document thiếu field vào một bucket. |
| `show_term_doc_count_error` | Yêu cầu hiển thị thông tin sai số đếm bucket trong một số trường hợp phân tán. |

`terms` mặc định trả về tối đa 10 bucket có document count cao nhất; nó không mặc nhiên trả về mọi giá trị trong index. Khi có nhiều shard, Elasticsearch thu thập candidate terms từ shard rồi hợp nhất ở coordinating node; `doc_count` có thể thiếu một phần trong trường hợp phân tán. Xem `doc_count_error_upper_bound` và `sum_other_doc_count` khi cần hiểu độ đầy đủ của kết quả.

Nếu cần liệt kê lượng giá trị rất lớn theo từng trang, hãy tìm hiểu `composite` aggregation. Không tăng `terms.size` tùy tiện lên hàng chục nghìn vì có thể tăng bộ nhớ và chi phí phối hợp giữa shard.

### 3.2. Chọn field có thể aggregate

`terms` thường dùng với `keyword`, numeric, boolean hoặc field có kiểu phù hợp. Với text field, mapping mặc định không bật fielddata vì việc xây dựng fielddata có thể tiêu tốn nhiều heap.

```json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword"
        }
      }
    },
    "category": {
      "type": "keyword"
    }
  }
}
```

Tìm kiếm toàn văn dùng `title`; aggregation hoặc sort theo toàn bộ giá trị title có thể dùng `title.keyword`. Không bật `fielddata: true` trên text field chỉ để làm aggregation chạy được nếu multi-field keyword giải quyết được bài toán.

### 3.3. Range: nhóm theo khoảng số hoặc ngày

`range` tạo bucket theo những khoảng do ứng dụng khai báo:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "amount_ranges": {
      "range": {
        "field": "amount",
        "keyed": true,
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 1000000 },
          { "key": "large", "from": 1000000 }
        ]
      }
    }
  }
}
```

`from` được tính vào khoảng, còn `to` là cận trên loại trừ. Vì vậy amount bằng 500.000 thuộc bucket `medium`, và amount bằng 1.000.000 thuộc bucket `large`.

`range` cũng dùng được với date field:

```json
{
  "created_periods": {
    "range": {
      "field": "created_at",
      "ranges": [
        {
          "key": "first_half",
          "from": "2026-01-01",
          "to": "2026-07-01"
        },
        {
          "key": "second_half",
          "from": "2026-07-01",
          "to": "2027-01-01"
        }
      ]
    }
  }
}
```

`range` phù hợp khi ranh giới bucket mang ý nghĩa nghiệp vụ cố định, chẳng hạn mức giá, độ tuổi hoặc kỳ báo cáo.

### 3.4. Histogram: chia số thành các khoảng đều

Nếu muốn tạo bucket theo khoảng số có cùng kích thước, dùng `histogram`:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "amount_distribution": {
      "histogram": {
        "field": "amount",
        "interval": 500000,
        "min_doc_count": 0,
        "extended_bounds": {
          "min": 0,
          "max": 2000000
        }
      }
    }
  }
}
```

`interval` là độ rộng bucket. `min_doc_count: 0` cho phép trả về bucket rỗng trong phạm vi được tạo; `extended_bounds` mở rộng khoảng bucket cần hiển thị, kể cả khi không có document ở hai đầu. `extended_bounds` không phải filter loại document và không thay thế query/range.

Nếu cần giới hạn cứng phạm vi bucket được tạo, xem xét `hard_bounds`. `extended_bounds` có thể mở rộng bucket để hiển thị, còn `hard_bounds` giới hạn bucket ở phạm vi chỉ định.

### 3.5. Date histogram: nhóm theo thời gian

`date_histogram` là dạng histogram dành cho date field:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_per_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "+07:00",
        "min_doc_count": 0
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

| Loại interval | Ví dụ | Cách hiểu |
| --- | --- | --- |
| `calendar_interval` | `day`, `week`, `month`, `quarter`, `year` | Theo lịch, có xét độ dài tháng/năm và quy tắc múi giờ. |
| `fixed_interval` | `1h`, `15m`, `7d` | Khoảng thời gian cố định theo đơn vị thời gian. |

Không dùng `calendar_interval` và `fixed_interval` cùng lúc trong một aggregation. Với báo cáo theo tháng, `calendar_interval: month` thường phù hợp hơn khoảng cố định 30 ngày. Chọn `time_zone` rõ ràng để ngày/tháng trong báo cáo khớp múi giờ nghiệp vụ.

Có thể dùng `extended_bounds` để hiển thị những tháng không có đơn hàng và `min_doc_count: 0` để tạo bucket rỗng. Nếu không giới hạn khoảng ngày bằng query hoặc bounds, không nên kỳ vọng aggregation tự sinh toàn bộ những khoảng thời gian mà người dùng muốn xem.

### 3.6. Filter và filters: nhóm theo điều kiện

`filter` tạo một bucket duy nhất từ những document thỏa một query:

```http
GET /orders/_search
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
        "paid_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

`filters` tạo nhiều bucket theo nhiều điều kiện:

```json
{
  "orders_by_state": {
    "filters": {
      "filters": {
        "paid": {
          "term": {
            "status": "paid"
          }
        },
        "cancelled": {
          "term": {
            "status": "cancelled"
          }
        }
      },
      "other_bucket": true,
      "other_bucket_key": "other"
    }
  }
}
```

Mỗi filter bucket có thể chứa metric con. Các filter trong `filters` có thể chồng lấn: một document có thể xuất hiện trong nhiều bucket nếu thỏa nhiều điều kiện. `other_bucket` gom document không khớp filter nào.

### 3.7. Bucket cho document thiếu giá trị

Một document thiếu field phân nhóm sẽ không tự động xuất hiện như một giá trị terms thông thường. Có thể dùng `missing` để gom các document thiếu giá trị vào một bucket:

```json
{
  "by_brand": {
    "terms": {
      "field": "brand",
      "missing": "unknown"
    }
  }
}
```

`missing` là nhãn thay thế trong aggregation; nó không ghi dữ liệu mặc định vào `_source` và không sửa mapping.

## 4. Metric aggregation: tính số liệu trên document

Metric aggregation tính giá trị số từ các document trong phạm vi hiện tại. Một metric có thể trả một số hoặc một nhóm số liệu.

### 4.1. Single-value metrics

| Metric | Ý nghĩa |
| --- | --- |
| `sum` | Tổng giá trị của field số. |
| `avg` | Trung bình các giá trị có mặt. |
| `min` | Giá trị nhỏ nhất. |
| `max` | Giá trị lớn nhất. |
| `value_count` | Đếm số giá trị của field, kể cả khi field là multi-valued. |
| `cardinality` | Ước lượng số giá trị khác nhau. |

Ví dụ:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "total_revenue": {
      "sum": {
        "field": "amount"
      }
    },
    "average_order_value": {
      "avg": {
        "field": "amount"
      }
    },
    "smallest_order": {
      "min": {
        "field": "amount"
      }
    },
    "largest_order": {
      "max": {
        "field": "amount"
      }
    },
    "amount_values": {
      "value_count": {
        "field": "amount"
      }
    },
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

`value_count` không phải số document khác nhau. Nếu một document có ba giá trị trong field multi-valued, nó đóng góp ba vào `value_count`. `doc_count` của bucket vẫn đếm document.

`cardinality` sử dụng thuật toán ước lượng để cân bằng độ chính xác và bộ nhớ. Nó hữu ích cho distinct count trên tập dữ liệu lớn, nhưng không nên dùng như phép đếm chính xác tuyệt đối. Có thể điều chỉnh `precision_threshold` để thay đổi đánh đổi giữa độ chính xác và bộ nhớ.

### 4.2. Multi-value metrics

`stats` trả nhiều thống kê trong một aggregation:

```json
{
  "amount_stats": {
    "stats": {
      "field": "amount"
    }
  }
}
```

Kết quả thường gồm `count`, `min`, `max`, `avg` và `sum`.

`extended_stats` bổ sung các thống kê như độ lệch chuẩn và phương sai:

```json
{
  "amount_extended_stats": {
    "extended_stats": {
      "field": "amount",
      "sigma": 2
    }
  }
}
```

`percentiles` ước lượng các percentile:

```json
{
  "amount_percentiles": {
    "percentiles": {
      "field": "amount",
      "percents": [50, 90, 95, 99]
    }
  }
}
```

Percentile hữu ích khi trung bình không mô tả tốt phân bố, ví dụ giá trị đơn hàng có ngoại lệ rất lớn hoặc latency có đuôi dài. Đây là phép tính ước lượng trên tập dữ liệu lớn; nếu cần độ chính xác hoặc thuật toán khác, hãy kiểm tra các tùy chọn và giới hạn theo phiên bản đang chạy.

### 4.3. Field thiếu giá trị và mẫu số metric

Metric thường bỏ qua document không có giá trị ở field đang tính. Ví dụ `avg(amount)` chia cho số giá trị amount hợp lệ, không mặc định chia cho toàn bộ `doc_count` nếu có document thiếu amount.

Phải phân biệt:

- `doc_count`: số document trong bucket.
- `value_count`: số giá trị field được đếm.
- `cardinality`: ước lượng số giá trị khác nhau.
- `avg`: trung bình trên những giá trị hợp lệ.

Khi báo cáo tỷ lệ hoặc trung bình, phải xác định rõ mẫu số nghiệp vụ. Không suy ra số đơn hàng từ `value_count` nếu field có thể chứa nhiều giá trị trên một document.

## 5. Phạm vi dữ liệu đầu vào của aggregation

Phạm vi dữ liệu là phần dễ nhầm nhất khi thiết kế aggregation tree. Một metric có thể đúng về công thức nhưng sai về ý nghĩa nếu nó nhận nhầm tập document.

### 5.1. Top-level query giới hạn đầu vào của aggregation

Khi search request có `query`, query được áp dụng trước khi tính aggregation. Các aggregation thông thường nhận document match query:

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
    "by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Ở đây `by_region` chỉ thống kê những đơn hàng đã thanh toán. Nếu một region có nhiều đơn cancelled, những đơn đó không được đưa vào bucket vì đã bị top-level query loại trước.

`size: 0` chỉ ẩn danh sách hits trong response; nó không làm aggregation nhận tập rỗng. Search query vẫn chạy và aggregation vẫn tính trên document match.

### 5.2. Filter aggregation tạo phạm vi con

Top-level query có thể chọn tập dữ liệu chung, sau đó mỗi `filter` bucket tạo một phạm vi hẹp hơn:

```http
GET /orders/_search
{
  "size": 0,
  "query": {
    "term": {
      "region": "north"
    }
  },
  "aggs": {
    "paid_in_north": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    },
    "shipped_in_north": {
      "filter": {
        "term": {
          "status": "shipped"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Cả hai filter aggregation chỉ nhận đơn hàng ở `north`, vì top-level query đã giới hạn region. Sau đó mỗi bucket lọc thêm status riêng. Đây là cách tính nhiều số liệu trên cùng một tập đầu vào chung.

Nếu cần nhiều điều kiện lọc song song, có thể dùng `filters` aggregation để tránh lặp cấu trúc bucket và dễ so sánh từng nhóm.

### 5.3. Global: bỏ qua top-level query

`global` aggregation tạo phạm vi gồm tất cả document trong search context của index, bỏ qua top-level query. Nó chỉ được đặt ở cấp aggregation cao nhất, không thể lồng bên trong một bucket aggregation khác:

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
    "paid_scope": {
      "terms": {
        "field": "region"
      }
    },
    "all_orders": {
      "global": {},
      "aggs": {
        "by_status": {
          "terms": {
            "field": "status"
          }
        },
        "all_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Hai nhánh có phạm vi khác nhau:

- `paid_scope` nhận document match query `status=paid`.
- `all_orders` nhận toàn bộ document của index, kể cả cancelled và shipped.

`global` không thay đổi hits của search request. Nó chỉ thay đổi phạm vi cho nhánh aggregation bên trong nó. Nếu cần global scope nhưng vẫn muốn áp dụng một điều kiện chung khác, hãy thêm `filter` aggregation bên trong `global` để thiết lập lại điều kiện đó.

Ví dụ muốn đếm tất cả đơn hàng thuộc khu vực north, bất kể status:

```json
{
  "all_north_orders": {
    "global": {},
    "aggs": {
      "north_only": {
        "filter": {
          "term": {
            "region": "north"
          }
        },
        "aggs": {
          "by_status": {
            "terms": {
              "field": "status"
            }
          }
        }
      }
    }
  }
}
```

### 5.4. Post filter: lọc hits nhưng giữ aggregation facets

`post_filter` được áp dụng sau khi aggregation đã được tính. Nó lọc danh sách hits trả về, nhưng không lọc đầu vào của aggregation:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  },
  "post_filter": {
    "term": {
      "brand": "acme"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

Hits chỉ gồm sản phẩm thương hiệu Acme, nhưng aggregation `brands` vẫn thống kê các thương hiệu trong tập document match query `description`. Đây là mẫu thường dùng cho faceted navigation: người dùng chọn một facet để thu hẹp danh sách sản phẩm, trong khi các facet khác vẫn hiển thị số lượng trên tập kết quả nền.

| Cơ chế | Hits | Aggregations thông thường |
| --- | --- | --- |
| Top-level `query` | Được lọc | Được lọc cùng phạm vi |
| `post_filter` | Được lọc thêm | Không bị ảnh hưởng |
| `filter` aggregation | Không tự lọc hits | Chỉ bucket đó và aggregation con bị lọc |
| `global` aggregation | Không thay đổi hits | Nhánh global bỏ qua top-level query |

Không thay top-level query bằng `post_filter` nếu mục tiêu là giảm cả số document mà aggregation phải phân tích. `post_filter` chủ yếu phục vụ trường hợp hits và facets cần phạm vi khác nhau.

### 5.5. Nested và reverse_nested: chuyển phạm vi giữa root và nested documents

Khi mapping khai báo một object là `nested`, Elasticsearch lưu nested object như document Lucene riêng để bảo toàn quan hệ giữa các field trong cùng object. Muốn aggregate các field bên trong nested path, cần dùng `nested` aggregation:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "line_items": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "by_sku": {
          "terms": {
            "field": "items.sku"
          },
          "aggs": {
            "item_revenue": {
              "sum": {
                "field": "items.line_total"
              }
            },
            "parent_orders": {
              "reverse_nested": {},
              "aggs": {
                "order_revenue": {
                  "sum": {
                    "field": "amount"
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

Phạm vi thay đổi theo cây:

1. Search query chọn root order documents.
2. `nested` chuyển sang nested documents ở path `items`.
3. `by_sku` nhóm các line item theo SKU.
4. `item_revenue` tính trên line item.
5. `reverse_nested` quay lại root order documents tương ứng với bucket SKU.
6. `order_revenue` tính trên những order root đó.

`doc_count` của bucket `by_sku` đếm nested line item. `doc_count` của bucket `parent_orders` sau `reverse_nested` đếm root order document. Hai con số có đơn vị khác nhau, cần ghi rõ khi hiển thị báo cáo.

## 6. Đọc response aggregation

Với aggregation tree ở phần trước, response thường có dạng:

```json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "electronics",
          "doc_count": 3,
          "revenue": {
            "value": 3400000.0
          },
          "average_order": {
            "value": 1133333.333
          },
          "by_status": {
            "buckets": [
              {
                "key": "paid",
                "doc_count": 2,
                "status_revenue": {
                  "value": 2600000.0
                }
              }
            ]
          }
        }
      ]
    }
  }
}
```

Các thành phần:

- `aggregations`: gốc của cây kết quả.
- `by_category`: tên aggregation do request khai báo.
- `buckets`: danh sách nhóm được tạo.
- `key`: giá trị hoặc key của bucket.
- `doc_count`: số document thuộc bucket.
- `revenue.value`: giá trị metric con.
- `by_status.buckets`: các bucket con nằm trong phạm vi category hiện tại.

Metric đơn thường có `value`. Bucket aggregation thường có `buckets`. Metric nhiều giá trị như `stats` trả object có nhiều thuộc tính, còn percentile trả các percentile trong cấu trúc `values`.

## 7. Thực hành REST API: phân tích đơn hàng

Bài lab dùng index riêng `lab_basic_aggregations_001`. Chạy riêng request `HEAD` ở bước 1 trước. Chỉ chạy `PUT` nếu index chưa tồn tại; nếu tên đã được sử dụng bởi người khác, chọn tên khác và thay nhất quán mọi request. Các thao tác tạo/xóa chỉ dành cho môi trường học tập.

### Bước 1 — Kiểm tra và tạo index

```http
HEAD /lab_basic_aggregations_001
```

Nếu index chưa tồn tại:

```http
PUT /lab_basic_aggregations_001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "region": { "type": "keyword" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "amount": { "type": "long" },
      "quantity": { "type": "integer" },
      "created_at": { "type": "date" },
      "items": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "quantity": { "type": "integer" },
          "line_total": { "type": "long" }
        }
      }
    }
  }
}
```

Lab dùng một primary shard và không có replica để chạy trên môi trường một node. Trong production, cấu hình shard/replica cần dựa trên dung lượng, khả năng mở rộng và yêu cầu sẵn sàng.

### Bước 2 — Index sáu đơn hàng mẫu

```http
PUT /lab_basic_aggregations_001/_doc/o-001?refresh=wait_for
{
  "order_id": "o-001",
  "customer_id": "c-01",
  "region": "north",
  "category": "electronics",
  "status": "paid",
  "amount": 1200000,
  "quantity": 1,
  "created_at": "2026-01-03T09:00:00+07:00",
  "items": [
    { "sku": "hp-01", "quantity": 1, "line_total": 1200000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-002?refresh=wait_for
{
  "order_id": "o-002",
  "customer_id": "c-02",
  "region": "north",
  "category": "electronics",
  "status": "shipped",
  "amount": 800000,
  "quantity": 2,
  "created_at": "2026-01-04T10:00:00+07:00",
  "items": [
    { "sku": "hp-02", "quantity": 2, "line_total": 800000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-003?refresh=wait_for
{
  "order_id": "o-003",
  "customer_id": "c-01",
  "region": "south",
  "category": "books",
  "status": "paid",
  "amount": 250000,
  "quantity": 3,
  "created_at": "2026-01-05T11:00:00+07:00",
  "items": [
    { "sku": "bk-01", "quantity": 2, "line_total": 150000 },
    { "sku": "bk-02", "quantity": 1, "line_total": 100000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-004?refresh=wait_for
{
  "order_id": "o-004",
  "customer_id": "c-03",
  "region": "south",
  "category": "books",
  "status": "cancelled",
  "amount": 150000,
  "quantity": 1,
  "created_at": "2026-01-06T12:00:00+07:00",
  "items": [
    { "sku": "bk-01", "quantity": 1, "line_total": 150000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-005?refresh=wait_for
{
  "order_id": "o-005",
  "customer_id": "c-04",
  "region": "north",
  "category": "home",
  "status": "paid",
  "amount": 600000,
  "quantity": 2,
  "created_at": "2026-02-02T13:00:00+07:00",
  "items": [
    { "sku": "hm-01", "quantity": 2, "line_total": 600000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-006?refresh=wait_for
{
  "order_id": "o-006",
  "customer_id": "c-02",
  "region": "east",
  "category": "electronics",
  "status": "paid",
  "amount": 1400000,
  "quantity": 1,
  "created_at": "2026-02-03T14:00:00+07:00",
  "items": [
    { "sku": "hp-01", "quantity": 1, "line_total": 1400000 }
  ]
}
```

Các ID cố định giúp chạy lại request ghi mà không tạo document trùng. `refresh=wait_for` giúp dữ liệu sẵn sàng cho bước search của lab; không nên ép refresh sau từng document trong ingest workload production.

### Bước 3 — Tạo aggregation tree theo category và status

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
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
        "average_order": {
          "avg": {
            "field": "amount"
          }
        },
        "by_status": {
          "terms": {
            "field": "status"
          },
          "aggs": {
            "status_revenue": {
              "sum": {
                "field": "amount"
              }
            }
          }
        }
      }
    }
  }
}
```

Kết quả kỳ vọng:

| Category | Số đơn | Tổng amount | Trung bình amount |
| --- | ---: | ---: | ---: |
| electronics | 3 | 3.400.000 | 1.133.333,33 |
| books | 2 | 400.000 | 200.000 |
| home | 1 | 600.000 | 600.000 |

`order_count` đếm giá trị `order_id`; do mỗi đơn hàng có đúng một ID, nó bằng số đơn trong lab. Trong trường hợp tổng quát, `doc_count` của bucket đã đếm document, không cần thêm `value_count` nếu chỉ muốn đếm document.

### Bước 4 — So sánh query scope và filter aggregation

Chỉ thống kê đơn đã thanh toán:

```http
GET /lab_basic_aggregations_001/_search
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
        "field": "category"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Kết quả chỉ tính 4 đơn paid:

- electronics: 2 đơn, 2.600.000.
- books: 1 đơn, 250.000.
- home: 1 đơn, 600.000.

Tiếp theo, bỏ top-level query và tạo hai filter bucket song song:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "paid": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    },
    "cancelled": {
      "filter": {
        "term": {
          "status": "cancelled"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Hai nhánh cùng bắt đầu từ toàn bộ sáu đơn, sau đó mỗi filter tạo phạm vi riêng. `paid` có 4 đơn; `cancelled` có 1 đơn với amount 150.000.

### Bước 5 — Dùng global để so sánh toàn index với query scope

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_scope": {
      "terms": {
        "field": "region"
      }
    },
    "all_orders": {
      "global": {},
      "aggs": {
        "by_status": {
          "terms": {
            "field": "status"
          }
        },
        "all_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

`paid_scope` chỉ nhận 4 đơn paid. `all_orders` bỏ qua query và nhận cả sáu đơn, có tổng amount 4.400.000. Hai nhánh trong cùng một aggregation tree có thể có phạm vi đầu vào khác nhau.

### Bước 6 — Dùng post_filter để làm facets

```http
GET /lab_basic_aggregations_001/_search
{
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "category": "electronics"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Hits chỉ còn ba đơn electronics, nhưng aggregation `categories` vẫn có bucket electronics, books và home vì `post_filter` không thu hẹp đầu vào aggregation.

### Bước 7 — Nhóm theo khoảng amount và tháng

Range:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "amount_ranges": {
      "range": {
        "field": "amount",
        "ranges": [
          { "key": "under_500k", "to": 500000 },
          { "key": "500k_to_1m", "from": 500000, "to": 1000000 },
          { "key": "at_least_1m", "from": 1000000 }
        ]
      }
    }
  }
}
```

Date histogram:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "monthly_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "+07:00"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Kỳ vọng tháng 01/2026 có 4 đơn với tổng 2.400.000; tháng 02/2026 có 2 đơn với tổng 2.000.000.

### Bước 8 — Aggregate nested line items và quay lại order

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "items_scope": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "by_sku": {
          "terms": {
            "field": "items.sku",
            "size": 10
          },
          "aggs": {
            "item_revenue": {
              "sum": {
                "field": "items.line_total"
              }
            },
            "parent_orders": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
```

Kỳ vọng:

| SKU | Nested line items | Tổng line_total | Root orders |
| --- | ---: | ---: | ---: |
| hp-01 | 2 | 2.600.000 | 2 |
| hp-02 | 1 | 800.000 | 1 |
| bk-01 | 2 | 300.000 | 2 |
| bk-02 | 1 | 100.000 | 1 |
| hm-01 | 1 | 600.000 | 1 |

`by_sku.doc_count` đếm line item; `parent_orders.doc_count` đếm order root có SKU tương ứng. Hai cấp này có đơn vị đếm khác nhau.

### Bước 9 — Kiểm tra và dọn lab

```http
GET /lab_basic_aggregations_001/_count
GET /lab_basic_aggregations_001/_mapping
```

Chỉ xóa khi đã xác nhận index chứa đúng dữ liệu thực hành của mình và không còn cần đối chiếu:

```http
DELETE /lab_basic_aggregations_001
```

Lệnh này xóa toàn bộ index, đơn hàng, nested items và mapping. Không dùng wildcard, không xóa index ứng dụng hoặc data directory/Docker volume để dọn bài học.

## 8. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `terms` báo field không aggregatable | Dùng `text` field không có fielddata | Dùng multi-field `keyword` hoặc field có kiểu phù hợp. |
| Chỉ thấy 10 bucket | `terms.size` mặc định là 10 | Tăng `size` có kiểm soát hoặc dùng `composite` khi cần phân trang bucket lớn. |
| Tổng số bucket thấp hơn dự kiến | `terms` chỉ trả top terms; dữ liệu phân tán có thể có count error | Kiểm tra `sum_other_doc_count`, `doc_count_error_upper_bound`, shard và tham số terms. |
| Metric trung bình thấp hoặc cao bất thường | Document thiếu giá trị bị bỏ qua khỏi metric | So sánh `doc_count`, `value_count` và số giá trị hợp lệ. |
| Cardinality không bằng số distinct chính xác | Đây là metric ước lượng | Điều chỉnh `precision_threshold` hoặc dùng cách đếm khác nếu cần chính xác tuyệt đối. |
| Bucket ngày lệch ngày/tháng | Chưa đặt `time_zone` phù hợp | Chọn múi giờ nghiệp vụ và interval đúng. |
| Histogram không có bucket rỗng mong muốn | Thiếu `min_doc_count: 0` hoặc bounds | Dùng `min_doc_count`, `extended_bounds` và khi cần `hard_bounds`. |
| Aggregation tính cả document không mong muốn | Top-level query chưa giới hạn scope hoặc đã dùng `global` | Kiểm tra query scope; thêm filter bucket bên trong global nếu cần. |
| Hits đã lọc nhưng facet không đổi | Đang dùng `post_filter` | Đây là hành vi dự kiến; aggregation không nhận post_filter. |
| Nested bucket count lớn hơn số order | `doc_count` đang đếm nested documents | Dùng `reverse_nested` để quay lại root document khi cần đếm order. |
| Tổng doanh thu bị nhân đôi | Metric được tính trên phạm vi nested/root không phù hợp hoặc field tổng bị lặp | Xác định rõ đơn vị dữ liệu và scope trước khi tính. |

## 9. Checklist thiết kế aggregation

Trước khi viết aggregation, trả lời lần lượt:

1. Người dùng cần danh sách document hay chỉ cần số liệu? Nếu chỉ cần số liệu, đặt `size: 0`.
2. Tập document đầu vào là toàn index hay chỉ kết quả match query?
3. Có cần `global`, `filter`, `filters` hoặc `post_filter` để tạo các scope khác nhau không?
4. Bucket chia theo giá trị rời rạc, khoảng số, thời gian hay điều kiện?
5. Field có kiểu aggregatable phù hợp không?
6. Mỗi bucket cần metric nào? `doc_count`, `sum`, `avg`, distinct count hay percentile?
7. Aggregation con có thực sự cần nằm dưới bucket cha không?
8. Có nguy cơ quá nhiều bucket, terms count error hoặc cardinality tốn bộ nhớ không?
9. Nếu dùng nested field, metric đang đếm nested item hay root document?
10. Múi giờ, ranh giới range và đơn vị metric có khớp nghiệp vụ không?

Tên aggregation nên mô tả rõ ý nghĩa, ví dụ `monthly_revenue`, `orders_by_region`, `paid_orders`, thay vì `agg1` hoặc `metric2`. Cấu trúc tên rõ giúp ứng dụng đọc response và bảo trì query template dễ hơn.

## 10. Bài tập củng cố

1. **Cây aggregation:** viết cây `category → status → region`, mỗi bucket có metric tổng amount và trung bình amount. Giải thích phạm vi của từng metric.
2. **Bucket và metric:** với sáu đơn hàng lab, tính số đơn theo category bằng `terms`, tổng amount bằng `sum` và giá trị trung bình bằng `avg`. Đối chiếu với bảng kết quả.
3. **Range boundary:** đặt amount đúng bằng 500.000 và 1.000.000. Xác định bucket nào nhận từng giá trị và giải thích quy tắc `from` inclusive, `to` exclusive.
4. **Histogram:** nhóm amount theo interval 250.000; thử `min_doc_count`, `extended_bounds` và `hard_bounds`.
5. **Date histogram:** so sánh `calendar_interval: month` với `fixed_interval: 30d`; giải thích vì sao hai loại bucket không tương đương.
6. **Scope:** dùng top-level query `status=paid`, sau đó dùng `global` để tính doanh thu toàn index. Giải thích vì sao hai nhánh trả số liệu khác nhau.
7. **Facets:** viết request dùng `post_filter` để hits chỉ còn category electronics trong khi aggregation vẫn đếm đủ category.
8. **Nested:** aggregate doanh thu theo SKU trong `items`, sau đó dùng `reverse_nested` để đếm số order root.
9. **Cardinality:** so sánh `value_count(customer_id)` và `cardinality(customer_id)`. Vì sao hai metric không cùng ý nghĩa?
10. **Tối ưu:** một index có hàng chục nghìn brand. Đánh giá rủi ro tăng `terms.size` và đề xuất cách phân trang bucket.

**Tiêu chí hoàn thành:** người học đọc được aggregation tree, phân biệt bucket và metric, dự đoán đúng phạm vi dữ liệu của query/filter/global/post_filter/nested, chọn đúng aggregation cho giá trị rời rạc/khoảng/thời gian và giải thích được `doc_count` so với các metric đếm giá trị.

## 11. Tài liệu tham khảo chính thức

- [Elastic — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elastic — Bucket aggregations](https://www.elastic.co/docs/reference/aggregations/bucket)
- [Elastic — Metric aggregations](https://www.elastic.co/docs/reference/aggregations/metrics)
- [Elastic — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elastic — Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation)
- [Elastic — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation)
- [Elastic — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation)
- [Elastic — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation)

Các tham số, giới hạn bucket, cách tính metric và cấu trúc response cần được đối chiếu với **phiên bản Elasticsearch đang chạy**. Hãy kiểm thử trên dữ liệu có phân bố gần production, nhất là khi dùng `terms`, `cardinality`, histogram hoặc nested aggregation với số lượng lớn.
