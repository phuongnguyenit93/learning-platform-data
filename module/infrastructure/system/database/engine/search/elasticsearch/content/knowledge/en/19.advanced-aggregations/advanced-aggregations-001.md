# Composite aggregation và phân trang tập bucket bằng after_key

## 1. Vì sao cần phân trang tập bucket?

Trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, Elasticsearch được dùng để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document. Aggregation giúp gom document thành bucket rồi tính các chỉ số như số đơn hàng, tổng doanh thu hoặc giá trung bình.

Một báo cáo bán hàng có thể cần liệt kê tất cả tổ hợp danh mục và tháng. Nếu index có hàng trăm nghìn hoặc hàng triệu tổ hợp, một request aggregation lớn có thể tạo response nặng, tốn tài nguyên và khó xử lý theo batch.

`terms` aggregation phù hợp để lấy một số bucket hàng đầu, nhưng không phải công cụ phân trang tuần tự toàn bộ tập bucket. Elasticsearch cung cấp **composite aggregation** để tạo bucket từ một hoặc nhiều nguồn giá trị và lấy chúng theo từng trang.

Composite aggregation trả về `after_key` làm cursor. Request tiếp theo gửi cursor đó trong thuộc tính `after` để lấy các bucket tiếp theo.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích bucket aggregation và composite bucket.
2. Phân biệt composite với terms, cardinality và các loại aggregation khác.
3. Kết hợp nhiều nguồn như keyword, histogram và date_histogram.
4. Chọn thứ tự nguồn và chiều sắp xếp của composite key.
5. Đọc `after_key` và gửi đúng giá trị vào `after`.
6. Phân trang tập bucket mà không tải tất cả bucket trong một response.
7. Dùng missing bucket, sub-aggregation và filter phù hợp.
8. Kết hợp PIT nếu cần giữ tập dữ liệu nhất quán giữa nhiều request.
9. Tối ưu bằng doc values, page size và index sorting.
10. Tích hợp composite aggregation trong Java hoặc Spring Data Elasticsearch.

## 2. Bucket aggregation và composite bucket

Aggregation có thể được chia thành hai nhóm khái quát:

- **Metric aggregation:** tính một giá trị trên tập document, ví dụ sum, avg, min, max và cardinality.
- **Bucket aggregation:** chia document thành các nhóm theo tiêu chí, ví dụ terms, date histogram, range hoặc composite.

Ví dụ terms aggregation theo category:

```http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Mỗi bucket có key và doc_count. Có thể thêm metric aggregation bên trong bucket để tính doanh thu hoặc giá trung bình.

### 2.1. Một bucket có thể được tạo từ nhiều nguồn

Composite aggregation tạo bucket key bằng cách kết hợp giá trị của nhiều nguồn. Ví dụ:

```json
{
  "category": "audio",
  "month": "2026-11",
  "sales_channel": "online"
}
```

Bucket đại diện cho tổ hợp category, month và sales_channel đó. Các document có cùng tổ hợp sẽ thuộc cùng bucket.

### 2.2. Composite key có thứ tự

Thứ tự các source trong mảng `sources` có ý nghĩa. Composite aggregation sắp xếp bucket theo thứ tự source, lần lượt từ source đầu tiên đến source cuối cùng; mỗi source có thể chọn chiều asc hoặc desc.

Nếu sources là category rồi month, thứ tự bucket được xác định theo category trước, sau đó tới month trong cùng category. Điều này quan trọng vì `after_key` là cursor trong thứ tự composite key.

## 3. Composite giải quyết bài toán nào?

Composite aggregation phù hợp khi cần duyệt tuần tự nhiều bucket, đặc biệt với các tổ hợp có cardinality cao.

Ví dụ:

- Xuất báo cáo từng khách hàng và tháng.
- Duyệt mọi cặp danh mục và thương hiệu.
- Tính số đơn theo tenant, ngày và trạng thái.
- Xử lý từng nhóm thiết bị và phiên bản ứng dụng.
- Đồng bộ danh sách các khóa duy nhất sang hệ thống khác.

Mỗi request trả về một số bucket được giới hạn bởi `composite.size`. Request kế tiếp dùng `after` để bắt đầu sau cursor trước đó.

### 3.1. Composite không chỉ là terms aggregation có size lớn

Terms aggregation thường lấy top bucket theo document count hoặc thứ tự được cấu hình. Composite aggregation duyệt bucket theo composite key và hỗ trợ cursor pagination.

Nếu tăng `terms.size` lên rất lớn để lấy mọi bucket, response có thể nặng và việc phân phối candidate bucket giữa shard trở nên tốn kém. Composite được thiết kế để lấy tập bucket theo nhiều trang.

### 3.2. Composite không phân trang document hits

`after_key` phân trang **bucket của aggregation**, không phải document trong `hits.hits`.

Search After dùng sort values của hit cuối trang. Composite dùng object `after_key` của bucket. Hai cursor có cấu trúc và mục đích khác nhau.

## 4. So sánh terms, cardinality và composite

| Nhu cầu | Aggregation phù hợp | Ý nghĩa |
| --- | --- | --- |
| Lấy 10 danh mục có nhiều document nhất | `terms` | Top buckets theo count |
| Đếm gần đúng số category duy nhất | `cardinality` | Một metric ước lượng số giá trị khác nhau |
| Duyệt tất cả tổ hợp category và month | `composite` | Bucket nhiều chiều và cursor pagination |
| Tính tổng doanh thu trên toàn bộ document | `sum` | Một metric |
| Tính doanh thu trong từng category | `terms` + `sum` | Bucket theo category, metric trong bucket |
| Duyệt các giá trị nhóm theo key ổn định | `composite` | Không tải toàn bộ bucket cùng lúc |

### 4.1. Terms aggregation thường trả top buckets

```http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
```

Request này ưu tiên 20 category có document count cao. Nó không có cursor chuẩn để tiếp tục lấy trang tiếp theo theo key của toàn bộ category.

### 4.2. Cardinality là ước lượng, không phải danh sách bucket

`cardinality` trả một con số ước lượng về số giá trị khác nhau. Nó không trả danh sách key để ứng dụng xử lý từng nhóm.

### 4.3. Composite không phải top-N theo metric

Composite sắp xếp bucket theo composite key. Nó không tự sắp xếp toàn bộ bucket theo `sum(revenue)` hoặc `doc_count` để trả top N toàn cục.

Nếu cần top bucket theo metric, cân nhắc terms aggregation với metric ordering khi số bucket và chi phí phù hợp. Nếu cần duyệt mọi key theo thứ tự xác định, dùng composite.

## 5. Các loại nguồn composite thường dùng

Composite aggregation có thể kết hợp nhiều loại value source:

| Source | Dữ liệu | Ví dụ sử dụng |
| --- | --- | --- |
| `terms` | Keyword hoặc giá trị field phù hợp | Category, tenant, brand |
| `histogram` | Numeric | Nhóm giá theo khoảng đều |
| `date_histogram` | Date | Nhóm theo ngày, tuần, tháng |
| `geotile_grid` | Geo point | Nhóm vị trí theo tile bản đồ |

Mỗi source có tên riêng trong mảng `sources`. Tên đó trở thành key tương ứng trong object bucket và `after_key`.

### 5.1. Terms source

```json
{
  "category": {
    "terms": {
      "field": "category",
      "order": "asc"
    }
  }
}
```

Dùng để nhóm theo giá trị keyword hoặc kiểu field phù hợp.

### 5.2. Histogram source

```json
{
  "price_band": {
    "histogram": {
      "field": "price",
      "interval": 500000,
      "order": "asc"
    }
  }
}
```

Với interval 500.000, giá được gom vào các khoảng số theo histogram. Key là giá trị bucket đã làm tròn theo interval.

### 5.3. Date histogram source

```json
{
  "month": {
    "date_histogram": {
      "field": "order_date",
      "calendar_interval": "month",
      "order": "asc",
      "format": "yyyy-MM"
    }
  }
}
```

Dùng để nhóm ngày theo tháng lịch. Có thể cấu hình timezone, offset và format khi nghiệp vụ cần.

### 5.4. Calendar interval và fixed interval

- `calendar_interval` tuân theo đơn vị lịch như day, week, month hoặc year.
- `fixed_interval` dùng khoảng thời gian cố định như 24h hoặc 30d.

Một tháng lịch không có độ dài cố định bằng 30 ngày. Báo cáo theo tháng thường phù hợp với calendar interval; phân tích theo khoảng thời gian cố định có thể phù hợp với fixed interval.

### 5.5. Geotile grid source

Nếu dữ liệu có field geo_point, composite source có thể kết hợp bucket địa lý với các chiều khác:

```json
{
  "tile": {
    "geotile_grid": {
      "field": "location",
      "precision": 5
    }
  }
}
```

Nguồn này hữu ích cho phân tích vị trí theo tile. Precision cao tạo nhiều bucket hơn, vì vậy cần chọn theo độ chi tiết bản đồ.

## 6. Chuẩn bị index lab

Ta xây dựng báo cáo đơn hàng theo category và tháng. Mỗi document là một dòng dữ liệu đơn hàng.

Tạo index `orders-composite-lab`:

```http
PUT /orders-composite-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "sales_channel": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "order_date": {
        "type": "date"
      },
      "amount": {
        "type": "long"
      },
      "quantity": {
        "type": "integer"
      }
    }
  }
}
```

Các field category, tenant, channel và status dùng keyword để giữ nguyên giá trị phân nhóm. Date dùng kiểu date, amount và quantity dùng kiểu số để tính metric.

### 6.1. Vì sao dùng keyword cho field nhóm?

Field text được analyzer tách thành token. Nếu muốn nhóm theo nguyên giá trị như `audio`, `home-appliance` hoặc `online-store`, keyword thường là lựa chọn phù hợp.

Keyword và numeric có doc values mặc định trong cấu hình thông thường, hỗ trợ aggregation hiệu quả. Hãy kiểm tra mapping nếu field được tùy chỉnh.

### 6.2. Index dữ liệu mẫu

Dùng Bulk API với NDJSON:

```http
POST /orders-composite-lab/_bulk?refresh=wait_for
{"index":{"_id":"o-001"}}
{"order_id":"O-001","tenant_id":"tenant-a","category":"audio","sales_channel":"online","status":"paid","order_date":"2026-01-05T10:00:00Z","amount":1490000,"quantity":1}
{"index":{"_id":"o-002"}}
{"order_id":"O-002","tenant_id":"tenant-a","category":"audio","sales_channel":"store","status":"paid","order_date":"2026-01-18T11:00:00Z","amount":2490000,"quantity":1}
{"index":{"_id":"o-003"}}
{"order_id":"O-003","tenant_id":"tenant-a","category":"home","sales_channel":"online","status":"paid","order_date":"2026-02-02T08:30:00Z","amount":3200000,"quantity":2}
{"index":{"_id":"o-004"}}
{"order_id":"O-004","tenant_id":"tenant-b","category":"audio","sales_channel":"online","status":"paid","order_date":"2026-02-12T09:15:00Z","amount":1790000,"quantity":1}
{"index":{"_id":"o-005"}}
{"order_id":"O-005","tenant_id":"tenant-b","category":"home","sales_channel":"store","status":"pending","order_date":"2026-02-20T13:00:00Z","amount":4100000,"quantity":1}
{"index":{"_id":"o-006"}}
{"order_id":"O-006","tenant_id":"tenant-a","category":"books","sales_channel":"online","status":"paid","order_date":"2026-03-03T15:00:00Z","amount":450000,"quantity":3}
{"index":{"_id":"o-007"}}
{"order_id":"O-007","tenant_id":"tenant-b","category":"audio","sales_channel":"store","status":"paid","order_date":"2026-03-11T10:20:00Z","amount":2190000,"quantity":1}
{"index":{"_id":"o-008"}}
{"order_id":"O-008","tenant_id":"tenant-a","category":"home","sales_channel":"online","status":"paid","order_date":"2026-03-25T16:45:00Z","amount":2800000,"quantity":1}
```

Bulk API yêu cầu mỗi action và source là một dòng NDJSON. Kiểm tra response có item lỗi hay không trước khi phân tích.

Xác minh:

```http
GET /orders-composite-lab/_count
GET /orders-composite-lab/_mapping
```

Nếu chỉ có tám document mẫu và mọi thao tác ghi thành công, count dự kiến là 8.

## 7. Composite aggregation cơ bản theo category

Bắt đầu với một chiều phân nhóm:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Ý nghĩa:

- `size: 0` ở cấp Search API không trả document hits.
- `composite.size: 2` yêu cầu tối đa hai bucket trong trang.
- `sources` khai báo cách tạo bucket.
- `category` là tên source và cũng là tên key trong bucket.
- Query chỉ lấy đơn hàng có status paid.

### 7.1. Đọc response

Response có thể chứa:

```json
{
  "hits": {
    "total": {
      "value": 7,
      "relation": "eq"
    },
    "hits": []
  },
  "aggregations": {
    "categories": {
      "after_key": {
        "category": "books"
      },
      "buckets": [
        {
          "key": {
            "category": "audio"
          },
          "doc_count": 4
        },
        {
          "key": {
            "category": "books"
          },
          "doc_count": 1
        }
      ]
    }
  }
}
```

Đây là response minh họa theo dữ liệu lab. Query đã loại đơn pending nên chỉ các đơn paid được tính.

`hits.total` là số document match query, còn `buckets` là trang bucket do composite aggregation trả về.

### 7.2. Lấy trang bucket tiếp theo

Trong request tiếp theo, dùng object `after_key` nhận được ở response trước trong thuộc tính `after`:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "categories": {
      "composite": {
        "size": 2,
        "after": {
          "category": "books"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Trong thực tế, hãy copy nguyên object `after_key` từ response. Không tự dựng cursor từ key cuối cùng trong mảng buckets.

### 7.3. Phân biệt after và after_key

- Request gửi `after` để nói bắt đầu sau composite key nào.
- Response trả `after_key` để client dùng cho request kế tiếp.

Tên hai thuộc tính khác nhau. Không gửi `after_key` ở vị trí của thuộc tính request.

## 8. Composite aggregation nhiều chiều

Báo cáo thực tế thường cần nhiều chiều. Ví dụ gom theo category và tháng:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 3,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "format": "yyyy-MM",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Mỗi bucket có key gồm hai thành phần:

```json
{
  "key": {
    "category": "audio",
    "month": "2026-01"
  },
  "doc_count": 2
}
```

Các bucket được sắp xếp theo category trước, sau đó theo month. Nếu category có nhiều tháng, các bucket tháng của category đó nằm cạnh nhau theo thứ tự đã chọn.

### 8.1. Thêm source thứ ba

Có thể thêm sales channel:

```json
{
  "sales_channel": {
    "terms": {
      "field": "sales_channel",
      "order": "asc"
    }
  }
}
```

Composite key lúc này gồm category, month và sales_channel. Mỗi tổ hợp riêng tạo một bucket.

### 8.2. Thứ tự source làm thay đổi thứ tự bucket

Hai cấu hình sau không tạo cùng thứ tự:

- category → month.
- month → category.

Nếu ứng dụng xử lý theo từng tháng trước, có thể đặt month làm source đầu tiên. Nếu muốn duyệt category rồi đến các tháng của category, đặt category trước.

Không thay đổi thứ tự sources sau khi đã phát hành cursor cho client.

## 9. after_key là cursor, không phải số trang

Composite aggregation không dùng page number. Nó dùng cursor dựa trên composite key.

- Trang 1 trả bucket đến một key nhất định.
- Response trả `after_key`.
- Trang 2 gửi `after` bằng object đó.
- Trang 2 tiếp tục sau key trước theo thứ tự composite.
- Quá trình lặp cho đến khi hết bucket.

### 9.1. Không tự lấy key cuối cùng làm after

`after_key` thường giống key của bucket cuối nhưng không được bảo đảm luôn như vậy. Vì vậy, luôn dùng chính object `after_key` do server trả về.

Không làm như sau:

```text
after = buckets[buckets.length - 1].key
```

Hãy làm:

```text
after = response.aggregations.category_month.after_key
```

### 9.2. Giữ nguyên toàn bộ cursor object

Với composite nhiều chiều, cursor cần đủ key của mọi source:

```json
{
  "category": "audio",
  "month": "2026-02",
  "sales_channel": "online"
}
```

Không bỏ một thuộc tính, đổi kiểu dữ liệu hoặc format ngày. Copy nguyên giá trị JSON do Elasticsearch trả về.

### 9.3. Cursor chỉ có ý nghĩa với cùng cấu hình aggregation

Giữa các trang, giữ nguyên:

- Query và filter.
- Danh sách source.
- Tên source và thứ tự source.
- Field và kiểu source.
- Order asc/desc.
- Interval, timezone, offset và format.
- Các thiết lập ảnh hưởng tập bucket.

Nếu thay cấu hình, cursor cũ không còn đại diện cho cùng một thứ tự.

## 10. Quy trình lặp qua tất cả bucket

Một vòng lặp phía ứng dụng có thể làm như sau:

```text
after = null

while true:
    request = buildCompositeRequest(
        size = pageSize,
        sources = fixedSources,
        after = after
    )

    response = executeSearch(request)
    buckets = response.aggregations.groups.buckets

    if buckets is empty:
        stop

    process(buckets)

    if response.aggregations.groups.after_key is absent:
        stop

    after = response.aggregations.groups.after_key
```

Đây là pseudocode, không phải cú pháp của một ngôn ngữ cụ thể.

### 10.1. Không dựa vào page number

Cursor pagination là tuần tự. Muốn đến trang thứ 20, ứng dụng cần đi qua cursor của các trang trước hoặc lưu cursor đã biết từ một phiên chạy trước còn hợp lệ.

Không thể tính after key bằng cách cộng số bucket vào page number.

### 10.2. Xử lý trang cuối

Dừng khi trang trả về mảng buckets rỗng hoặc response không còn `after_key`. Nếu trang cuối vẫn có after key, request kế tiếp có thể trả mảng rỗng; điều này không phải lỗi.

Không suy luận chỉ từ việc số bucket nhỏ hơn page size nếu ứng dụng cần tuân thủ chính xác hợp đồng cursor của phiên bản Elasticsearch đang dùng.

### 10.3. Lưu checkpoint cho batch job

Nếu đang xuất báo cáo hoặc đồng bộ dữ liệu, lưu after key sau khi xử lý thành công một trang. Khi tiến trình bị dừng, có thể tiếp tục từ checkpoint nếu index view và cấu hình vẫn tương thích.

Nếu yêu cầu snapshot consistency, lưu cả thông tin PIT và thời hạn; PIT đã hết hạn thì không thể giả định cursor cũ vẫn tiếp tục trên cùng snapshot.

## 11. Kết hợp metric sub-aggregations

Composite aggregation có thể chứa metric aggregation bên trong mỗi bucket.

Ví dụ tính doanh thu, số lượng đơn và giá trị trung bình theo category và tháng:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 3,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "format": "yyyy-MM",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        },
        "order_count": {
          "value_count": {
            "field": "order_id"
          }
        },
        "average_order_value": {
          "avg": {
            "field": "amount"
          }
        },
        "total_quantity": {
          "sum": {
            "field": "quantity"
          }
        }
      }
    }
  }
}
```

Mỗi bucket trả:

- `doc_count`: số document trong bucket.
- `revenue.value`: tổng amount.
- `order_count.value`: số giá trị order_id được đếm.
- `average_order_value.value`: amount trung bình.
- `total_quantity.value`: tổng quantity.

### 11.1. Metric trong bucket không thay đổi cursor

Sub-aggregation chỉ tính thêm chỉ số cho từng bucket. Cursor vẫn dựa trên composite key từ các sources, không dựa vào revenue hay average.

Vì vậy, composite pagination duyệt theo key chứ không tự sắp xếp toàn bộ bucket theo metric bên trong.

### 11.2. top_hits trong composite bucket

Có thể thêm `top_hits` nếu cần lấy một vài document đại diện trong từng bucket:

```json
{
  "sample_orders": {
    "top_hits": {
      "size": 2,
      "sort": [
        {
          "amount": {
            "order": "desc"
          }
        }
      ],
      "_source": [
        "order_id",
        "amount",
        "order_date"
      ]
    }
  }
}
```

Dùng giới hạn nhỏ. Nếu mỗi bucket lấy nhiều document, response có thể tăng nhanh khi page size lớn.

### 11.3. Pipeline aggregation cần cân nhắc riêng

Composite aggregation được thiết kế để trả từng trang bucket. Các phép tính pipeline cần nhìn nhiều bucket hoặc toàn bộ tập bucket có thể không phù hợp với việc xử lý từng trang độc lập.

Nếu cần xếp hạng tất cả bucket theo metric toàn cục, hãy cân nhắc terms aggregation theo metric khi tập bucket có giới hạn, hoặc đưa dữ liệu tổng hợp sang index báo cáo rồi truy vấn index đó.

Không giả định một pipeline chạy trên một trang composite đã nhìn thấy mọi bucket của toàn bộ tập dữ liệu.

## 12. Filter query và phạm vi bucket

Query ở cấp Search API xác định document nào được đưa vào aggregation.

Ví dụ chỉ lấy đơn paid trong quý đầu năm 2026:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2026-04-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
```

Các bucket chỉ chứa document thỏa cả status và date range.

### 12.1. Filter aggregation và query filter

- Query filter giới hạn toàn bộ tập document mà search và aggregation nhìn thấy.
- Filter aggregation tạo một phạm vi con riêng bên trong aggregation tree.
- Composite aggregation tạo bucket trên phạm vi document mà nó nhận.

Chọn vị trí filter theo phạm vi mong muốn. Nếu tất cả metric và bucket đều chỉ cần đơn paid, đặt filter ở query level thường rõ ràng.

### 12.2. Tenant filter là điều kiện dữ liệu bắt buộc

Nếu báo cáo thuộc một tenant, tenant filter phải được tạo ở backend từ identity đã xác thực. Không để client tự chọn tenant ID tùy ý nếu có thể đọc dữ liệu tenant khác.

Composite aggregation chỉ phân nhóm dữ liệu; nó không phải cơ chế authorization.

## 13. Missing bucket và giá trị null

Mặc định, document thiếu giá trị ở một source thường không tạo bucket cho source đó. Nếu muốn đưa document thiếu field vào một nhóm riêng với key null, có thể bật `missing_bucket`.

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "aggs": {
    "by_channel": {
      "composite": {
        "size": 20,
        "sources": [
          {
            "sales_channel": {
              "terms": {
                "field": "sales_channel",
                "missing_bucket": true,
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Khi có document thiếu sales_channel, composite aggregation có thể tạo bucket với key null cho source đó.

### 13.1. Missing không giống chuỗi rỗng

- Field không tồn tại hoặc không có indexed value: missing.
- Field có giá trị chuỗi rỗng: giá trị keyword rỗng.
- Field có chuỗi `unknown`: một giá trị bình thường.

Không đồng nhất các trường hợp này nếu báo cáo cần phân biệt dữ liệu chưa được cung cấp với dữ liệu được gán nhãn rõ ràng.

### 13.2. Missing bucket trong cursor

Nếu composite key có source null, after key có thể chứa giá trị null cho source đó. Hãy giữ nguyên object cursor do Elasticsearch trả về; không xóa key null.

### 13.3. Chuẩn hóa missing lúc ingest

Nếu nghiệp vụ cần một nhãn như `not_set`, có thể chuẩn hóa ở ứng dụng hoặc ingest pipeline. Chỉ làm vậy khi nhãn này không thể bị nhầm với giá trị hợp lệ do người dùng nhập.

## 14. Multi-valued field và số lượng tổ hợp

Composite source thường được dùng với field đơn trị như category hoặc tenant. Nếu source field có nhiều giá trị trong một document, document có thể đóng góp vào nhiều bucket key.

Ví dụ:

```json
{
  "category": ["audio", "electronics"],
  "sales_channel": ["online", "partner"]
}
```

Khi dùng hai field trên làm composite sources, một document có thể tạo ra các tổ hợp giá trị tương ứng. Số tổ hợp có thể tăng theo tích số lượng giá trị của các source.

### 14.1. Cẩn thận với combinatorial expansion

Nếu một document có 5 category và 4 channel, nó có thể đóng góp vào nhiều tổ hợp. Điều này làm tập bucket lớn hơn dự kiến và doc_count có thể phản ánh document trong nhiều bucket theo semantics multi-value.

Trước khi tạo composite trên multi-valued fields:

- Xác minh field thực sự cần multi-value.
- Định nghĩa rõ document có thể thuộc nhiều nhóm hay không.
- Kiểm tra số lượng giá trị trung bình và cực đại.
- Đánh giá số tổ hợp có thể phát sinh.
- Cân nhắc tạo document quan hệ riêng nếu cần semantics khác.

## 15. Date histogram: timezone, offset và calendar

Báo cáo tháng thường phải theo múi giờ nghiệp vụ. Một timestamp UTC có thể rơi vào ngày hoặc tháng khác khi nhìn theo timezone địa phương.

Ví dụ date_histogram theo múi giờ Việt Nam:

```json
{
  "month": {
    "date_histogram": {
      "field": "order_date",
      "calendar_interval": "month",
      "time_zone": "+07:00",
      "format": "yyyy-MM",
      "order": "asc"
    }
  }
}
```

### 15.1. Chọn timezone nhất quán

Nếu báo cáo theo giờ Việt Nam, hãy đặt timezone rõ ràng thay vì phụ thuộc timezone mặc định của client. Dùng cùng cấu hình timezone trong mọi trang composite.

### 15.2. Offset cho kỳ báo cáo đặc biệt

Một số doanh nghiệp có kỳ kế toán không bắt đầu vào ngày đầu tháng. Date histogram hỗ trợ offset để dịch ranh giới bucket. Hãy xác định rõ kỳ báo cáo và kiểm tra kết quả tại các thời điểm sát ranh giới.

### 15.3. Đổi timezone giữa các trang làm cursor mất ý nghĩa

Timezone và offset ảnh hưởng key bucket. Không thay đổi chúng khi đang tiếp tục cùng một after key.

## 16. Phân trang với after_key: ví dụ nhiều chiều

Request trang đầu:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2027-01-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "order": "asc"
              }
            }
          }
        ]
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
  }
}
```

Response có thể trả về một trang hai bucket và `after_key`:

```json
{
  "aggregations": {
    "category_month": {
      "after_key": {
        "category": "audio",
        "month": 1769904000000
      },
      "buckets": [
        {
          "key": {
            "category": "audio",
          "month": 1767225600000
          },
          "doc_count": 2,
          "revenue": {
            "value": 3980000
          },
          "orders": {
            "value": 2
          }
        },
        {
          "key": {
            "category": "audio",
            "month": "2026-02"
          },
          "doc_count": 1,
          "revenue": {
            "value": 1790000
          },
          "orders": {
            "value": 1
          }
        }
      ]
    }
  }
}
```

Dùng nguyên object after_key trong request trang kế tiếp:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2027-01-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 2,
        "after": {
          "category": "audio",
          "month": 1769904000000
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "order": "asc"
              }
            }
          }
        ]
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
  }
}
```

Hai request giữ nguyên query, source và sub-aggregation; chỉ bổ sung `after` cho request sau. Trong ứng dụng, lấy object cursor từ response thực tế thay vì chép cứng ví dụ.

## 17. Kết hợp Point In Time khi cần snapshot consistency

Nếu index tiếp tục nhận document mới hoặc update trong lúc job phân trang, tập bucket có thể thay đổi giữa các request. Một bucket mới có thể xuất hiện trước cursor hoặc metric trong bucket đã xử lý có thể thay đổi.

PIT giữ view ổn định của index trong thời gian xử lý. Composite aggregation có thể được gửi trong Search API request dùng PIT để các trang bucket nhìn cùng một snapshot.

### 17.1. Mở PIT

```http
POST /orders-composite-lab/_pit?keep_alive=2m
```

Lưu PIT ID trong response.

### 17.2. Gửi composite aggregation qua PIT

Khi dùng PIT, gửi request đến `/_search` và không chỉ định index trong path:

```http
POST /_search
{
  "size": 0,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

### 17.3. Kết hợp PIT ID mới nhất và after_key

Mỗi trang tiếp theo cần:

- PIT ID mới nhất nếu response trả PIT ID mới.
- after key mới nhất từ aggregation response.
- Cùng query và composite sources.
- keep_alive được gia hạn phù hợp.

PIT giữ snapshot của document; after_key giữ vị trí trong thứ tự bucket. Hai giá trị có vai trò khác nhau và cần được lưu cùng nhau trong checkpoint.

### 17.4. Đóng PIT sau khi hoàn tất

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Đóng PIT khi job hoàn tất hoặc bị hủy. Không giữ PIT lâu hơn cần thiết vì các segment cũ có thể phải tiếp tục tồn tại trong thời gian PIT còn mở.

### 17.5. PIT hết hạn

Nếu PIT hết hạn, không thể đảm bảo tiếp tục cùng snapshot chỉ bằng after_key cũ. Mở PIT mới có nghĩa là bắt đầu trên view mới; nếu cần kết quả chính xác cho một lần export, hãy khởi động lại job hoặc dùng checkpoint/dữ liệu staging được thiết kế riêng.

## 18. Tính nhất quán khi không dùng PIT

Nếu dữ liệu không thay đổi trong lúc phân trang, hoặc báo cáo chấp nhận số liệu gần realtime, có thể dùng composite aggregation mà không cần PIT.

Tuy nhiên, khi index thay đổi:

- Document mới có thể tạo bucket mới.
- Update có thể chuyển document từ bucket này sang bucket khác.
- Delete có thể làm doc_count và metric giảm.
- Giá trị metric của bucket đã xử lý có thể thay đổi.
- Cursor có thể bỏ qua key mới được chèn trước vị trí hiện tại.

Composite cursor không tự tạo snapshot. Hãy quyết định rõ yêu cầu consistency của báo cáo.

### 18.1. Chọn chiến lược theo use case

| Use case | Cách tiếp cận |
| --- | --- |
| Dashboard gần realtime, chấp nhận số liệu thay đổi | Composite không PIT có thể đủ |
| Export cần snapshot nhất quán | Composite + PIT |
| Job rất dài vượt tuổi thọ PIT | Tạo snapshot/index báo cáo hoặc chia batch theo thời gian |
| Tổng hợp định kỳ, dữ liệu đã đóng sổ | Chạy trên index dữ liệu bất biến hoặc PIT |
| Đồng bộ tăng dần | Dùng watermark/version nghiệp vụ và checkpoint riêng |

PIT có keep_alive hữu hạn và giữ tài nguyên. Với job kéo dài hàng giờ, không nên mặc định giữ một PIT lâu như vậy mà chưa đánh giá tác động cluster.

## 19. Hiệu năng và page size

Composite aggregation được thiết kế để duyệt bucket theo trang, nhưng mỗi trang vẫn tiêu thụ CPU, memory và network.

### 19.1. Chọn composite size

`composite.size` là số bucket tối đa trong một response, không phải số document và không phải top-level hit size.

- Page size nhỏ: response nhẹ hơn, nhiều request hơn.
- Page size lớn: ít round trip hơn, response lớn hơn và có thể tăng áp lực bộ nhớ.
- Có sub-aggregations: mỗi bucket mang thêm metric, làm response lớn hơn.
- Có top hits: payload và công việc fetch có thể tăng đáng kể.

Hãy benchmark page size theo kích thước bucket và sub-aggregation thực tế.

### 19.2. Dùng track_total_hits false nếu không cần đếm hits

Với aggregation-only request, thường đặt:

```json
{
  "size": 0,
  "track_total_hits": false
}
```

Nếu không cần tổng số document match, tắt đếm chính xác có thể giảm công việc. Composite bucket pagination không cần total hits để tiếp tục.

### 19.3. Ưu tiên field có doc values

Các source fields thường nên là keyword, numeric hoặc date có doc values. Tránh dùng script source nếu có thể biểu diễn cùng giá trị bằng field đã index.

Nếu phải dùng runtime field hoặc script, đo chi phí trên dữ liệu đại diện và kiểm soát độ phức tạp.

### 19.4. Index sorting có thể tối ưu composite

Nếu index sort được cấu hình theo cùng thứ tự field và chiều sort với các composite sources, Elasticsearch có thể tận dụng thứ tự index để giảm công việc duyệt bucket trong một số trường hợp.

Ví dụ tạo index được sort theo category và tenant:

```http
PUT /events-composite-sorted
{
  "settings": {
    "index": {
      "sort.field": [
        "category",
        "tenant_id"
      ],
      "sort.order": [
        "asc",
        "asc"
      ]
    }
  },
  "mappings": {
    "properties": {
      "category": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "event_type": {
        "type": "keyword"
      }
    }
  }
}
```

Composite sources tương ứng:

```json
{
  "sources": [
    {
      "category": {
        "terms": {
          "field": "category",
          "order": "asc"
        }
      }
    },
    {
      "tenant": {
        "terms": {
          "field": "tenant_id",
          "order": "asc"
        }
      }
    }
  ]
}
```

Để tối ưu có hiệu lực, thứ tự và chiều sort phải tương thích với index sort. Khả năng tận dụng còn phụ thuộc phiên bản và cấu trúc aggregation.

### 19.5. Đánh đổi của index sorting

Index sorting phải được cấu hình khi tạo index; không thể tùy ý bật cho index đã có dữ liệu như một thay đổi runtime đơn giản.

Nó có thể tăng chi phí ingest và merge vì document cần được sắp xếp khi tạo segment. Chỉ dùng khi workload query/aggregation đủ thường xuyên để bù chi phí ghi.

### 19.6. Tránh sub-aggregation quá nặng

Metric đơn giản như sum, avg, min, max và value_count thường dễ dự đoán hơn. Sub-aggregation phức tạp hoặc top_hits lớn có thể khiến từng trang bucket nặng.

Tối ưu bằng cách:

- Chỉ tính metric cần thiết.
- Giới hạn top_hits size.
- Dùng query filter để thu hẹp document.
- Giữ page size vừa đủ.
- Đo latency và response bytes.
- Tránh script không cần thiết.

## 20. Composite không phải top-N theo metric

Composite aggregation sắp xếp bucket theo composite key. Nó không tự sắp xếp toàn bộ bucket theo tổng doanh thu để trả top N toàn cục.

Nếu muốn 10 category có doanh thu cao nhất, có thể dùng terms aggregation với metric ordering khi số bucket và chi phí phù hợp:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "aggs": {
    "top_categories_by_revenue": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "revenue": "desc"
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

Với dữ liệu phân tán, ordering terms theo sub-aggregation có thể có chi phí và giới hạn chính xác riêng. Cần benchmark và kiểm tra distributed bucket selection.

Nếu cần tất cả category rồi sắp xếp toàn cục theo metric, một hướng khác là chạy composite để tạo bảng tổng hợp ở hệ thống ứng dụng hoặc index báo cáo, sau đó sort trên dữ liệu tổng hợp đó.

### 20.1. Chọn công cụ theo thứ tự mong muốn

- Muốn top bucket theo count: terms order by _count.
- Muốn top bucket theo metric: terms metric ordering khi phù hợp.
- Muốn duyệt mọi key theo thứ tự xác định: composite.
- Muốn đếm gần đúng key duy nhất: cardinality.
- Muốn xử lý bucket theo batch: composite after_key.

## 21. Xử lý lỗi và checkpoint

Một batch job nên chỉ cập nhật checkpoint sau khi trang đã được xử lý thành công.

### 21.1. Không cập nhật after_key khi request thất bại

Nếu request timeout, shard failure hoặc response bị lỗi, không advance cursor. Giữ after key cuối cùng đã xử lý thành công để retry.

### 21.2. Partial results

Nếu báo cáo cần đầy đủ, có thể đặt `allow_partial_search_results=false` cho Search API request. Khi shard không phục vụ được, request sẽ trả lỗi thay vì âm thầm xử lý một tập bucket thiếu.

Ngay cả khi cho phép partial results, hãy kiểm tra `_shards.failed` và `timed_out` trước khi ghi checkpoint.

### 21.3. Xử lý lỗi khi ghi kết quả downstream

Nếu trang bucket đã đọc thành công nhưng ghi vào database hoặc file thất bại, retry có thể xử lý lại cùng trang. Vì vậy, downstream nên idempotent, ví dụ upsert theo composite key thay vì append không kiểm soát.

Một khóa tổng hợp có thể tạo từ category + month + tenant. Dùng khóa đó để tránh ghi trùng khi retry.

### 21.4. Lưu checkpoint

Một checkpoint có thể gồm:

- Index hoặc alias.
- Query/filter version.
- Composite source definition/version.
- after_key mới nhất đã xử lý.
- PIT ID và thời hạn nếu có PIT.
- Thời điểm bắt đầu job.
- Số trang và trạng thái xử lý.
- Phiên bản schema dữ liệu tổng hợp.

Không lưu after_key đơn lẻ nếu không lưu cấu hình aggregation tương ứng.

## 22. Tích hợp Java và Spring Data Elasticsearch

Elasticsearch Java API Client có thể tạo composite aggregation bằng builder. Kiểu class và tên method thay đổi theo phiên bản thư viện, vì vậy ví dụ dưới đây mô tả cấu trúc.

Mã giả:

```java
// Pseudocode: builder cụ thể phụ thuộc phiên bản Java API Client.
Map<String, JsonData> after = null;

while (true) {
    CompositeAggregation composite =
        buildCompositeAggregation(
            pageSize,
            fixedSources,
            after
        );

    SearchResponse<Void> response =
        executeAggregationSearch(
            "orders-composite-lab",
            fixedQuery,
            composite
        );

    if (response.timedOut() || hasShardFailures(response)) {
        throw new IncompleteAggregationPageException();
    }

    List<CompositeBucket> buckets =
        readBuckets(response, "category_month");

    if (buckets.isEmpty()) {
        break;
    }

    processIdempotently(buckets);

    after = readAfterKey(response, "category_month");

    if (after == null) {
        break;
    }
}
```

Đây là pseudocode, không phải đoạn mã bảo đảm biên dịch nguyên trạng. Tên type và API đọc bucket/after key phụ thuộc phiên bản client.

### 22.1. Lưu after_key theo kiểu JSON

Composite key có thể chứa:

- String.
- Number.
- Date value được biểu diễn theo format hoặc epoch.
- Null khi dùng missing bucket.

Không ép tất cả giá trị thành string. Hãy giữ kiểu JSON và serialize/deserialize theo schema source.

### 22.2. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp abstraction như NativeQuery và ElasticsearchOperations để xây Search API request. Composite aggregation và after key có thể cần native aggregation builder hoặc API client trực tiếp tùy phiên bản.

Khi tích hợp:

- Kiểm tra phiên bản Spring Data và Elasticsearch Java API Client.
- Xác định cách lấy aggregation response và after key.
- Không dựa vào tên method của phiên bản khác.
- Lưu cursor có kiểu dữ liệu chính xác.
- Giữ query/sources ổn định giữa các trang.
- Đặt tenant filter ở backend.
- Dùng idempotent processing cho batch output.

Nếu abstraction không cung cấp đầy đủ after key, có thể gọi Java API Client trực tiếp cho luồng composite pagination và giữ các phần mapping/entity ở Spring Data.

## 23. Bài lab tổng hợp

Lab dùng index `orders-composite-lab` đã tạo ở mục 6.

### Bài A — Gom category và month

Chạy composite với hai source category và month, page size 2. Ghi lại bucket key và doc_count.

### Bài B — Tiếp tục bằng after_key

Lấy `after_key` từ response đầu và gửi trong `after` của request tiếp theo. Xác minh không có bucket trùng giữa các trang.

### Bài C — Thay đổi thứ tự source

Thử month trước category. So sánh thứ tự bucket. Giải thích vì sao after key cũ không dùng được với thứ tự source mới.

### Bài D — Thêm metric

Thêm sum amount, avg amount và sum quantity trong từng bucket. Xác minh metric được tính theo document thuộc bucket.

### Bài E — Thêm sales_channel

Thêm source thứ ba. Đếm số tổ hợp và kiểm tra page size có phù hợp không.

### Bài F — Missing bucket

Tạo một document thiếu sales_channel trong index lab mới hoặc cập nhật dữ liệu mẫu phù hợp. Bật missing_bucket và xác minh bucket null.

### Bài G — So sánh terms và composite

Chạy terms aggregation top categories theo count và composite aggregation duyệt category theo key. Ghi lại khác biệt mục tiêu và response.

### Bài H — Kết hợp PIT

Mở PIT, chạy composite trang đầu, lấy after_key, tiếp tục trang sau bằng PIT ID mới nhất. Trong lúc đó index thêm một document mới. Xác minh document mới không xuất hiện trong snapshot PIT cũ nhưng có thể xuất hiện khi mở PIT mới.

### Bài I — Kiểm tra checkpoint

Giả lập downstream xử lý lỗi sau một trang. Retry cùng after key đã xác nhận và bảo đảm kết quả ghi không bị nhân đôi.

### Bài J — Ghi kết quả

| Trang | Bucket count | after_key | Số document đã xử lý | Trạng thái |
| --- | ---: | --- | ---: | --- |
| 1 | … | … | … | … |
| 2 | … | … | … | … |
| 3 | … | … | … | … |

Ghi response thực tế từ cluster. Không tự đoán after key hoặc doc_count.

## 24. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng after_key trong request | Nhầm tên thuộc tính response/request | Gửi bằng after |
| Tự lấy key cuối bucket làm cursor | after_key không được bảo đảm luôn giống key cuối | Dùng nguyên after_key server trả |
| Thay source giữa các trang | Cursor không còn cùng thứ tự | Giữ nguyên source definitions |
| Nghĩ composite size là số document | Nhầm bucket page size với hits size | Hiểu composite.size là số bucket |
| Dùng terms để lấy mọi bucket | Terms hướng tới top buckets và bị giới hạn | Dùng composite khi cần duyệt tuần tự |
| Dùng composite để tìm top bucket theo revenue | Composite sắp theo key | Cân nhắc terms metric ordering hoặc index báo cáo |
| Bỏ qua giá trị null trong cursor | Missing bucket có thể tạo key null | Giữ nguyên toàn bộ after_key |
| Ép date key thành kiểu khác | Cursor không còn khớp giá trị server | Sao chép nguyên kiểu JSON |
| Dùng multi-valued fields không kiểm tra | Số tổ hợp bucket tăng mạnh | Chuẩn hóa dữ liệu hoặc đánh giá cardinality |
| Không dùng PIT khi cần snapshot | Bucket có thể thay đổi giữa trang | Kết hợp PIT hoặc chạy trên dữ liệu bất biến |
| Cập nhật checkpoint khi partial result | Job bỏ qua bucket chưa được trả | Chỉ commit checkpoint sau trang hoàn chỉnh |
| Retry downstream gây ghi trùng | Xử lý batch không idempotent | Upsert theo composite key |
| Page size quá lớn | Response nặng và tăng áp lực tài nguyên | Benchmark và điều chỉnh page size |
| Sub-aggregation quá nặng | Mỗi bucket tốn thêm CPU/memory | Chỉ tính metric cần thiết |
| Bỏ qua index sort | Không tận dụng được tối ưu có thể có | Căn chỉnh index sort và source order khi phù hợp |

## 25. Checklist triển khai production

- [ ] Xác định rõ các chiều dữ liệu cần tạo bucket.
- [ ] Chọn field có mapping phù hợp và doc values.
- [ ] Đặt tên source ổn định, dễ hiểu.
- [ ] Chọn thứ tự source và asc/desc có chủ đích.
- [ ] Đặt composite size phù hợp với payload.
- [ ] Gửi after bằng nguyên after_key response.
- [ ] Không tự suy cursor từ bucket cuối.
- [ ] Giữ query, filter, source và interval ổn định giữa các trang.
- [ ] Xử lý missing bucket và multi-valued fields.
- [ ] Dùng PIT khi cần snapshot consistency.
- [ ] Lưu PIT ID và after key trong checkpoint nếu cần.
- [ ] Chỉ advance checkpoint sau trang thành công.
- [ ] Làm downstream idempotent.
- [ ] Đóng PIT khi hoàn tất.
- [ ] Đo latency, CPU, heap và response size.
- [ ] Cân nhắc index sorting nếu workload phù hợp.
- [ ] Dùng terms nếu cần top buckets theo count/metric, composite nếu cần duyệt bucket theo key.
- [ ] Đặt authorization và tenant filter ở backend.

## 26. Câu hỏi tự kiểm tra

1. Composite aggregation giải quyết vấn đề gì so với terms aggregation?
2. Composite bucket key được tạo từ nhiều source như thế nào?
3. Composite size khác top-level Search API size ra sao?
4. Request dùng thuộc tính after hay after_key?
5. Vì sao phải dùng after_key server trả về thay vì tự lấy key cuối?
6. Thứ tự source ảnh hưởng thứ tự bucket như thế nào?
7. Terms source khác histogram source ra sao?
8. Calendar interval khác fixed interval ở điểm nào?
9. missing_bucket có tác dụng gì?
10. Một document có multi-valued fields có thể tạo nhiều tổ hợp bucket không?
11. Sub-aggregation có thay đổi after key không?
12. Vì sao composite không tự sắp xếp bucket theo tổng doanh thu?
13. Khi nào nên dùng terms aggregation thay composite?
14. Khi nào cardinality phù hợp hơn composite?
15. PIT giúp gì khi phân trang bucket?
16. Điều gì xảy ra nếu PIT hết hạn giữa batch job?
17. Vì sao phải giữ nguyên query và source definitions giữa các trang?
18. Index sorting có thể giúp composite aggregation như thế nào?
19. Vì sao cần checkpoint và idempotent processing?
20. Những metric nào cần đo khi chọn composite page size?

**Ghi nhớ:** Composite aggregation tạo bucket từ một hoặc nhiều source và duyệt chúng theo từng trang bằng cursor. Response trả `after_key`; request tiếp theo gửi object đó trong `after`. Luôn dùng đúng after_key do Elasticsearch trả, giữ nguyên query và source definitions, đồng thời kết hợp PIT nếu cần snapshot consistency. Composite phù hợp để duyệt nhiều bucket theo key; terms phù hợp hơn cho top buckets theo count hoặc metric. Hãy giới hạn page size, kiểm soát sub-aggregations và lưu checkpoint sau mỗi trang được xử lý thành công.
# Composite aggregation và phân trang tập bucket bằng after_key

## 1. Vì sao cần composite aggregation?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Các aggregation như `terms` rất hữu ích để lấy những nhóm phổ biến nhất. Nhưng một báo cáo có thể cần duyệt **toàn bộ tổ hợp bucket** của nhiều chiều dữ liệu, ví dụ:

- Doanh thu theo từng khu vực và danh mục.
- Số đơn theo từng ngày và cửa hàng.
- Số sự kiện theo tháng, loại sự kiện và ứng dụng.
- Số thiết bị theo khu vực địa lý và loại thiết bị.

Nếu có hàng nghìn hoặc hàng triệu tổ hợp, yêu cầu tất cả bucket trong một response có thể tạo áp lực lớn lên heap, mạng và coordinating node. `composite` aggregation giải quyết bài toán này bằng cách tạo bucket từ nhiều value source và cho phép lấy chúng theo từng trang.

Khác với `terms` thường trả về một nhóm top bucket theo document count, composite được thiết kế để **phân trang qua tập bucket theo khóa tổng hợp**. Cursor phân trang được trả về trong trường `after_key`.

Sau bài học, người học có thể:

1. Giải thích composite bucket và value source.
2. Kết hợp nhiều nguồn như `terms`, `histogram`, `date_histogram` và `geotile_grid`.
3. Hiểu thứ tự nguồn và cách composite key được sắp xếp.
4. Phân trang bằng `after` và `after_key` mà không bỏ sót hoặc lặp bucket do tự tạo cursor sai.
5. Dùng `missing_bucket` và `missing_order` cho document thiếu giá trị.
6. Kết hợp metric sub-aggregation với từng composite bucket.
7. Phân biệt composite với `terms`, `multi_terms` và phân trang document bằng `search_after`.
8. Đánh giá chi phí, index sorting và những giới hạn của composite aggregation.

## 2. Composite bucket là gì?

Composite aggregation tạo bucket từ **tổ hợp giá trị của nhiều nguồn**. Mỗi nguồn có một tên duy nhất và một kiểu value source. Một composite bucket có một key object chứa một giá trị cho mỗi nguồn.

Ví dụ dữ liệu bán hàng có hai chiều:

- `region`: khu vực bán hàng.
- `category`: danh mục sản phẩm.

Composite aggregation có thể tạo các tổ hợp:

| region | category | Ý nghĩa |
| --- | --- | --- |
| east | books | Đơn sách ở miền east |
| north | books | Đơn sách ở miền north |
| north | electronics | Đơn điện tử ở miền north |
| south | electronics | Đơn điện tử ở miền south |

Một bucket đại diện cho **một tổ hợp khóa**, không phải một field riêng lẻ. Nếu có 3 region và 5 category thực sự xuất hiện cùng nhau, số bucket là số tổ hợp có document, không nhất thiết bằng phép nhân 3 × 5 vì một số tổ hợp có thể không xuất hiện.

Composite key được xây dựng từ các giá trị được trích xuất cho từng document. Nếu một document có nhiều giá trị trong một hoặc nhiều source field, nó có thể đóng góp vào nhiều tổ hợp bucket. Điều này có thể làm số bucket tăng nhanh.

## 3. Cấu trúc request và value sources

Composite aggregation được khai báo trong phần `aggs`:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Các thành phần:

| Thành phần | Ý nghĩa |
| --- | --- |
| `sales_by_region_category` | Tên aggregation do ứng dụng đặt. |
| `composite` | Kiểu bucket aggregation tạo composite key. |
| `size` | Số composite bucket tối đa trả về trong một trang; mặc định là 10. |
| `sources` | Danh sách value source tạo thành composite key. |
| `region`, `category` | Tên duy nhất của từng source; chúng trở thành tên thuộc tính trong key và after_key. |
| `terms` | Kiểu value source lấy giá trị từ field. |
| `order` | Hướng sắp xếp của source, `asc` hoặc `desc`. |

Tên source phải duy nhất. Thứ tự phần tử trong mảng `sources` được giữ trong composite key và quyết định thứ tự so sánh các bucket.

### 3.1. Các loại value source được hỗ trợ

Composite hỗ trợ các loại value source sau:

| Value source | Dùng khi | Ví dụ |
| --- | --- | --- |
| `terms` | Nhóm theo giá trị rời rạc | region, category, status, product |
| `histogram` | Nhóm theo khoảng số đều nhau | amount theo interval 100.000 |
| `date_histogram` | Nhóm theo khoảng thời gian | ngày, tuần, tháng |
| `geotile_grid` | Nhóm vị trí địa lý thành tile | vị trí thiết bị theo zoom level |

Có thể trộn các loại source trong cùng một composite aggregation. Ví dụ nhóm theo tháng rồi theo cửa hàng:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "monthly_store_sales": {
      "composite": {
        "sources": [
          {
            "month": {
              "date_histogram": {
                "field": "created_at",
                "calendar_interval": "month",
                "time_zone": "+07:00",
                "order": "desc"
              }
            }
          },
          {
            "store": {
              "terms": {
                "field": "store_id",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Mỗi bucket có key gồm tháng và cửa hàng. Source đầu tiên là tháng nên tháng được so sánh trước; nếu hai bucket cùng tháng thì source cửa hàng được dùng để phân định thứ tự tiếp theo.

### 3.2. Terms source

`terms` source trích giá trị field tương tự terms aggregation:

```json
{
  "product": {
    "terms": {
      "field": "product.keyword",
      "order": "asc"
    }
  }
}
```

Nó không hỗ trợ toàn bộ tham số của `terms` aggregation độc lập. Không giả định có thể đặt `size`, `shard_size` hoặc sắp xếp bucket theo `_count` như một terms aggregation thông thường. Mục tiêu của composite là duyệt bucket theo khóa, không phải chọn top terms theo count.

Field thường cần kiểu có thể aggregate như `keyword` hoặc numeric. Với text field, hãy dùng multi-field keyword nếu phù hợp thay vì bật fielddata chỉ để tạo bucket.

### 3.3. Histogram source

Dùng `histogram` source để đưa giá trị số vào composite key theo interval:

```json
{
  "amount_band": {
    "histogram": {
      "field": "amount",
      "interval": 500000,
      "order": "asc"
    }
  }
}
```

Giá trị key là điểm bắt đầu bucket histogram. Ví dụ interval 500.000 có thể tạo các key 0, 500.000, 1.000.000 tùy dữ liệu. Có thể kết hợp amount band với category để phân tích doanh thu theo nhóm giá và danh mục.

### 3.4. Date histogram source

Dùng `date_histogram` source khi một chiều của composite key là thời gian:

```json
{
  "month": {
    "date_histogram": {
      "field": "created_at",
      "calendar_interval": "month",
      "time_zone": "+07:00",
      "format": "yyyy-MM",
      "order": "desc"
    }
  }
}
```

Có thể dùng `calendar_interval` hoặc `fixed_interval` theo ý nghĩa của báo cáo. `calendar_interval: month` đi theo ranh giới tháng theo lịch; `fixed_interval: 30d` là khoảng thời gian cố định, không tương đương tháng lịch. Múi giờ và format ảnh hưởng cách tạo/hiển thị key, vì vậy cần giữ ổn định khi phân trang.

### 3.5. Geotile grid source

Với dữ liệu có geo point, có thể tạo composite bucket theo tile địa lý:

```json
{
  "tile": {
    "geotile_grid": {
      "field": "location",
      "precision": 6,
      "order": "asc"
    }
  }
}
```

`precision` xác định mức chi tiết của lưới tile. Giá trị càng cao thì tile càng nhỏ và số bucket tiềm năng càng lớn. Nếu chỉ phân tích một khu vực, có thể giới hạn tile bằng bounds phù hợp để giảm phạm vi.

## 4. Thứ tự composite key

Composite bucket được sắp xếp theo thứ tự tự nhiên của các source. Mặc định mỗi source sắp xếp tăng dần. Khi có nhiều source, Elasticsearch so sánh giá trị source thứ nhất trước; nếu bằng nhau mới so sánh source tiếp theo.

Ví dụ:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "order": "asc"
        }
      }
    },
    {
      "created_day": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "order": "desc"
        }
      }
    }
  ]
}
```

Thứ tự được hiểu là:

1. So sánh region tăng dần.
2. Nếu cùng region, so sánh created_day giảm dần.

Đây là thứ tự theo **composite key**, không phải thứ tự theo `doc_count` hay metric con. Không thể dùng composite để lấy top 10 tổ hợp có doanh thu cao nhất bằng cách đặt `order` theo metric như terms aggregation. Nếu cần top bucket theo metric và số lượng bucket nhỏ, cân nhắc `terms` hoặc `multi_terms`; nếu cần duyệt toàn bộ tổ hợp theo khóa, dùng composite.

Thứ tự source có ý nghĩa đối với cả kết quả và cursor. Khi tiếp tục phân trang, giữ nguyên tên và thứ tự các source, field và kiểu value source, hướng `order`, cùng các tham số ảnh hưởng key như interval, timezone, format, offset và missing behavior.

## 5. Phân trang bucket bằng after_key

Đây là chức năng quan trọng nhất của composite aggregation. Thay vì yêu cầu tất cả bucket trong một response, ta yêu cầu một trang với `size` nhỏ, sau đó lấy cursor do Elasticsearch trả về.

### 5.1. Trang đầu tiên

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Với `size: 2`, response có tối đa hai composite bucket. Một response minh họa:

```json
{
  "aggregations": {
    "sales_by_region_category": {
      "after_key": {
        "region": "north",
        "category": "books"
      },
      "buckets": [
        {
          "key": {
            "region": "east",
            "category": "books"
          },
          "doc_count": 1
        },
        {
          "key": {
            "region": "north",
            "category": "books"
          },
          "doc_count": 1
        }
      ]
    }
  }
}
```

`after_key` là cursor để yêu cầu trang kế tiếp. Nó là object với tên source và giá trị tương ứng, không phải một số trang hay offset.

### 5.2. Gửi after_key cho trang kế tiếp

Lấy nguyên object `after_key` từ response trang trước và gắn vào tham số `after` của composite:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "region": "north",
          "category": "books"
        }
      }
    }
  }
}
```

Giá trị trong ví dụ là cursor minh họa từ response ở phần trước. Trong ứng dụng thực tế, phải chép chính xác object `after_key` mà Elasticsearch vừa trả về.

Trang tiếp theo chỉ chứa các bucket có composite key đứng sau cursor theo thứ tự đã khai báo. Không tự cộng thêm 1 vào key, không dùng offset và không tự dựng object `after` từ giá trị cuối trang.

### 5.3. Không tự suy ra after_key từ bucket cuối

`after_key` thường trùng key của bucket cuối cùng trong response, nhưng **không có bảo đảm luôn như vậy**. Vì thế:

- Luôn dùng trường `after_key` trong response.
- Không lấy `buckets[buckets.length - 1].key` làm cursor.
- Không tự đổi kiểu giá trị date hoặc number.
- Không đổi tên source hoặc thứ tự source giữa các trang.
- Không tạo cursor bằng cách tự tăng giá trị key.

Đây là quy tắc giúp tránh bỏ sót hoặc lặp bucket khi phân trang.

### 5.4. Khi nào dừng?

Tiếp tục request khi response có các bucket và có cursor `after_key` để đi tiếp. Dừng khi trang trả về không còn bucket. Ở trang cuối, số bucket có thể ít hơn `size`.

Một vòng lặp ứng dụng có thể mô tả như sau:

```text
after = null
do:
    request = composite_query(size, sources, after)
    response = search(request)
    process(response.buckets)
    after = response.after_key
while response.buckets is not empty
```

Đây là pseudocode mô tả luồng; ứng dụng cần kiểm tra response thực tế và xử lý lỗi mạng, retry hoặc checkpoint phù hợp.

### 5.5. Cursor là object nhiều chiều

Với ba source `month`, `region` và `category`, cursor có đủ ba giá trị:

```json
{
  "month": 1793491200000,
  "region": "north",
  "category": "electronics"
}
```

Giá trị ngày có thể được trả về dưới dạng epoch millis hoặc chuỗi tùy format/value source. Không chuyển đổi hoặc làm tròn cursor. Hãy lưu và gửi lại đúng JSON object được trả về.

## 6. Missing bucket

Mặc định, document không có giá trị cho một source sẽ bị bỏ qua khỏi composite buckets. Nếu muốn bao gồm document thiếu field, đặt `missing_bucket: true` bên trong value source:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "composite": {
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "missing_bucket": true,
                "missing_order": "last"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "missing_bucket": true
              }
            }
          }
        ]
      }
    }
  }
}
```

`missing_bucket: true` tạo key `null` cho document không có giá trị source tương ứng. Có thể điều khiển vị trí bucket null bằng `missing_order`:

| missing_order | Vị trí bucket null |
| --- | --- |
| `first` | Đầu tiên |
| `last` | Cuối cùng |
| `default` hoặc không khai báo | Theo thứ tự của source |

Nếu source `order` là `asc`, mặc định bucket null nằm đầu; nếu `desc`, bucket null nằm cuối. Nếu không cần phân tích document thiếu giá trị, để mặc định `missing_bucket: false` nhằm tránh tạo thêm tổ hợp null.

## 7. Sub-aggregation bên trong composite

Composite aggregation có thể chứa sub-aggregation để tính metric hoặc tạo bucket con cho từng composite bucket. Ví dụ tính tổng và trung bình doanh thu theo region/category:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Mỗi bucket trong trang có thêm `total_amount.value` và `average_amount.value`. Metric được tính trên document thuộc đúng composite bucket đó.

Sub-aggregation có thể giúp ứng dụng nhận số liệu cùng bucket trong một lượt search. Tuy nhiên, nếu một logic cần so sánh hoặc tích lũy trên **toàn bộ danh sách bucket**, cần chú ý rằng mỗi trang chỉ là một phần của tập bucket.

### 7.1. Pipeline aggregation hiện không tương thích

Composite aggregation hiện **không tương thích với pipeline aggregations**. Pipeline aggregation thường xử lý danh sách bucket sau khi bucket cha đã được tạo. Nhưng composite chia bucket thành nhiều trang; một nhóm logic có thể bị tách qua các trang, khiến pipeline chỉ nhìn thấy phần kết quả hiện có trong một trang và tính toán sai.

Ví dụ không nên đặt `derivative`, `moving_fn`, `cumulative_sum` hoặc pipeline khác bên trong composite để kỳ vọng chúng tính xuyên toàn bộ các trang.

Nếu cần tính toán trên toàn bộ bucket:

- Thu thập từng trang về ứng dụng và tính toán sau khi hoàn tất.
- Ghi kết quả bucket vào một nơi phù hợp rồi chạy phân tích tiếp.
- Thiết kế một histogram/date_histogram aggregation riêng nếu cần pipeline trên chuỗi bucket đầy đủ và số bucket nằm trong giới hạn phù hợp.

## 8. Composite so với terms, multi_terms và search_after

| Cơ chế | Đơn vị được phân trang/lấy | Mục đích |
| --- | --- | --- |
| `terms` | Một tập bucket top-N | Lấy các giá trị phổ biến nhất theo count hoặc metric hỗ trợ. |
| `multi_terms` | Bucket từ nhiều field | Lấy top tổ hợp theo thứ tự metric/count; phù hợp khi chỉ cần một số tổ hợp đứng đầu. |
| `composite` | Tập composite bucket theo key | Duyệt toàn bộ tổ hợp bucket qua nhiều trang. |
| `search_after` | Document hits | Phân trang danh sách document theo sort; không phân trang bucket aggregation. |
| Scroll/PIT | Document hits hoặc snapshot tìm kiếm | Duyệt document, không thay thế cursor của composite bucket. |

Chọn theo mục tiêu:

- Cần top 10 brand theo số sản phẩm: dùng `terms`.
- Cần top 20 cặp region/category có nhiều đơn nhất: cân nhắc `multi_terms`.
- Cần xuất toàn bộ tổ hợp region/category sang báo cáo: dùng `composite` và `after_key`.
- Cần xuất từng document: dùng `search_after` hoặc cơ chế duyệt document phù hợp.

Composite không sắp xếp bucket theo metric con hoặc document count. Thứ tự composite được xác định bởi các source trong key.

## 9. Hiệu năng và index sorting

Elastic cảnh báo composite aggregation là thao tác tốn chi phí. Hãy load test với dữ liệu, cardinality, số source và kích thước trang gần production trước khi triển khai.

### 9.1. Chọn page size

`size` quyết định số composite bucket trả về trong mỗi response; mặc định là 10. Nếu cần duyệt toàn bộ bucket, thường nên dùng trang vừa phải, chẳng hạn 100 hoặc 1.000 bucket, rồi đo:

- Thời gian search và tổng thời gian duyệt tất cả trang.
- Kích thước response và bộ nhớ phía ứng dụng.
- CPU, heap và tải coordinating node.
- Độ ổn định khi có nhiều request phân trang đồng thời.

Không chọn page size cực lớn chỉ để giảm số request. Trang lớn có thể làm response nặng và tăng áp lực bộ nhớ. Trang quá nhỏ lại làm tăng số lần round trip.

### 9.2. Giảm chi phí đếm total hits

Nếu không cần tổng số document match, đặt `track_total_hits: false`:

```http
GET /sales/_search
{
  "size": 0,
  "track_total_hits": false,
  "aggs": {
    "all_sales": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region"
              }
            }
          }
        ]
      }
    }
  }
}
```

Tổng số hit là thông tin riêng với số composite bucket. Nếu cần tổng số document match, có thể lấy ở lần request đầu và cân nhắc không tính lại ở các trang sau.

### 9.3. Index sorting có thể hỗ trợ early termination

Composite có thể tận dụng index sorting khi thứ tự field và chiều sort của index khớp với một phần đầu của danh sách composite sources. Khi khớp, Elasticsearch có thể dừng đọc sớm hơn trong một số trường hợp.

Ví dụ tạo index có sort theo region tăng dần rồi timestamp giảm dần:

```http
PUT /sales_sorted
{
  "settings": {
    "index": {
      "sort.field": [
        "region",
        "created_at"
      ],
      "sort.order": [
        "asc",
        "desc"
      ]
    }
  },
  "mappings": {
    "properties": {
      "region": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Composite sources tương ứng:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "order": "asc"
        }
      }
    },
    {
      "created_day": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "order": "desc"
        }
      }
    }
  ]
}
```

Trong ví dụ, source region và created_day theo đúng prefix và hướng sort của index. Để tối ưu:

- Giữ thứ tự source khớp index sort prefix.
- Giữ hướng `asc`/`desc` tương ứng.
- Nếu use case cho phép, đặt field có cardinality cao trước.
- Đặt field multi-valued ở cuối vì chúng không hỗ trợ cùng cách early termination.
- Cân nhắc `track_total_hits: false` nếu không cần tổng số hits.

Index sorting có thể làm chậm indexing vì document phải được sắp xếp trong lúc ghi/refresh/merge. Nó được quyết định khi tạo index và không phải công tắc có thể bật tùy ý sau khi index đã chứa dữ liệu. Chỉ sử dụng sau khi benchmark cả tốc độ ghi và tốc độ đọc trên workload thật.

## 10. Thực hành REST API: phân trang doanh thu theo khu vực và danh mục

Bài lab dùng index riêng `lab_composite_agg_001`. Chạy riêng request `HEAD` ở bước 1 trước. Chỉ chạy `PUT` nếu index chưa tồn tại; nếu tên đã được sử dụng bởi người khác, chọn tên khác và thay nhất quán trong mọi request. Các thao tác tạo/xóa chỉ dành cho môi trường học tập.

### Bước 1 — Kiểm tra và tạo index

```http
HEAD /lab_composite_agg_001
```

Nếu index chưa tồn tại:

```http
PUT /lab_composite_agg_001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Lab dùng một primary shard và không có replica để chạy trên môi trường một node. Production cần thiết kế shard/replica theo tải và yêu cầu sẵn sàng.

### Bước 2 — Index tám đơn hàng

```http
PUT /lab_composite_agg_001/_doc/o-001?refresh=wait_for
{
  "order_id": "o-001",
  "region": "north",
  "category": "electronics",
  "status": "paid",
  "amount": 1200000,
  "created_at": "2026-11-01T09:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-002?refresh=wait_for
{
  "order_id": "o-002",
  "region": "north",
  "category": "books",
  "status": "paid",
  "amount": 250000,
  "created_at": "2026-11-01T10:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-003?refresh=wait_for
{
  "order_id": "o-003",
  "region": "north",
  "category": "electronics",
  "status": "shipped",
  "amount": 800000,
  "created_at": "2026-11-02T11:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-004?refresh=wait_for
{
  "order_id": "o-004",
  "region": "north",
  "category": "home",
  "status": "paid",
  "amount": 600000,
  "created_at": "2026-11-03T12:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-005?refresh=wait_for
{
  "order_id": "o-005",
  "region": "south",
  "category": "books",
  "status": "paid",
  "amount": 150000,
  "created_at": "2026-11-04T13:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-006?refresh=wait_for
{
  "order_id": "o-006",
  "region": "south",
  "category": "electronics",
  "status": "paid",
  "amount": 1400000,
  "created_at": "2026-11-05T14:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-007?refresh=wait_for
{
  "order_id": "o-007",
  "region": "south",
  "category": "electronics",
  "status": "cancelled",
  "amount": 500000,
  "created_at": "2026-11-06T15:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-008?refresh=wait_for
{
  "order_id": "o-008",
  "region": "east",
  "category": "books",
  "status": "paid",
  "amount": 300000,
  "created_at": "2026-11-07T16:00:00+07:00"
}
```

Các ID cố định giúp chạy lại request ghi mà không tạo document trùng. `refresh=wait_for` giúp dữ liệu sẵn sàng cho bước search của lab; không nên ép refresh sau từng document trong ingest workload production.

### Bước 3 — Yêu cầu trang đầu tiên

Dùng hai source theo thứ tự region rồi category, page size bằng 2:

```http
GET /lab_composite_agg_001/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Thứ tự key tăng dần theo region, sau đó category. Với dữ liệu lab, các tổ hợp có document là:

1. east / books
2. north / books
3. north / electronics
4. north / home
5. south / books
6. south / electronics

Trang đầu trả tối đa hai bucket đầu. Ghi lại toàn bộ object `aggregations.sales_by_region_category.after_key` trong response.

### Bước 4 — Yêu cầu trang tiếp theo

Sao chép nguyên giá trị `after_key` vừa nhận vào `after`. Ví dụ nếu response trả:

```json
{
  "region": "north",
  "category": "books"
}
```

thì request trang tiếp theo là:

```http
GET /lab_composite_agg_001/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "region": "north",
          "category": "books"
        }
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Giá trị `after` trong ví dụ chỉ là minh họa; hãy dùng đúng `after_key` từ response thực tế. Trang tiếp theo dự kiến chứa north/electronics và north/home.

### Bước 5 — Tiếp tục tới hết bucket

Lặp lại quy trình:

1. Đọc `after_key` của trang hiện tại.
2. Gửi lại cùng search request và cùng composite sources.
3. Đặt object đó vào `after`.
4. Xử lý các bucket vừa nhận.
5. Dừng khi response không còn bucket.

Với dữ liệu lab, các trang dự kiến:

| Trang | Bucket |
| ---: | --- |
| 1 | east/books; north/books |
| 2 | north/electronics; north/home |
| 3 | south/books; south/electronics |

Các số liệu tổng hợp kỳ vọng:

| region | category | doc_count | total_amount |
| --- | --- | ---: | ---: |
| east | books | 1 | 300.000 |
| north | books | 1 | 250.000 |
| north | electronics | 2 | 2.000.000 |
| north | home | 1 | 600.000 |
| south | books | 1 | 150.000 |
| south | electronics | 2 | 1.900.000 |

### Bước 6 — Thêm missing bucket

Nếu document không có region hoặc category, mặc định nó không xuất hiện trong tổ hợp bucket yêu cầu cả hai source. Có thể thử:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "missing_bucket": true,
          "missing_order": "last"
        }
      }
    },
    {
      "category": {
        "terms": {
          "field": "category",
          "missing_bucket": true
        }
      }
    }
  ]
}
```

Để quan sát kết quả, có thể index thêm một document lab thiếu category hoặc region, sau đó chạy lại aggregation từ trang đầu. Khi thử nghiệm, giữ nguyên mapping và không thay đổi dữ liệu ứng dụng thật.

### Bước 7 — Kiểm tra và dọn lab

Kiểm tra số lượng và mapping:

```http
GET /lab_composite_agg_001/_count
GET /lab_composite_agg_001/_mapping
```

Chỉ xóa khi đã xác nhận index chứa đúng dữ liệu thực hành của mình và không còn cần đối chiếu:

```http
DELETE /lab_composite_agg_001
```

Lệnh này xóa toàn bộ index, đơn hàng và mapping. Không dùng wildcard, không xóa index ứng dụng hoặc data directory/Docker volume để dọn bài học.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chỉ nhận được một trang | Chưa dùng `after` hoặc chưa đọc `after_key` | Lặp request với cursor trả về. |
| Bucket bị lặp hoặc bỏ sót | Tự dựng cursor từ bucket cuối hoặc thay source order | Dùng nguyên `after_key`; giữ nguyên định nghĩa composite. |
| Request trang tiếp theo báo lỗi | Tên source hoặc kiểu dữ liệu trong `after` không khớp | Sao chép object cursor đúng nguyên dạng. |
| Một số document không xuất hiện | Source thiếu giá trị và `missing_bucket` đang false | Bật `missing_bucket` nếu cần bucket null. |
| Không sắp xếp theo doanh thu được | Composite sort theo key, không theo metric con | Dùng terms/multi_terms cho top metric hoặc xử lý metric sau khi duyệt bucket. |
| Pipeline aggregation báo không hỗ trợ | Composite hiện không tương thích pipeline aggregation | Tính sau khi thu thập bucket hoặc chọn aggregation khác. |
| Số bucket tăng ngoài dự kiến | Nhiều source, cardinality cao hoặc field multi-valued | Giảm chiều, lọc dữ liệu, đánh giá số tổ hợp và page size. |
| Query chậm hoặc response lớn | Page size quá lớn hoặc composite tốn tài nguyên | Benchmark và chọn page size vừa phải. |
| Kết quả trang sau khác với trang trước | Dữ liệu thay đổi trong lúc đang duyệt | Giữ ổn định tập dữ liệu hoặc dùng chiến lược snapshot phù hợp với yêu cầu nhất quán. |
| Index sorting không cải thiện | Source order hoặc sort direction không khớp prefix index sort | Kiểm tra mapping/index settings và benchmark; index sort cũng có chi phí ghi. |

## 12. Checklist thiết kế pagination

Trước khi đưa composite aggregation vào ứng dụng, kiểm tra:

1. Có thật sự cần duyệt toàn bộ bucket không, hay chỉ cần top-N bucket từ `terms`?
2. Các source có tên duy nhất và field aggregatable phù hợp không?
3. Source order có phản ánh thứ tự phân trang mong muốn không?
4. `size` có đủ nhỏ để response ổn định và đủ lớn để giảm round trip không?
5. Ứng dụng có lưu nguyên object `after_key` từ response không?
6. Mọi trang có giữ nguyên query, filter, sources, order, timezone và các tùy chọn tạo key không?
7. Có xử lý trang cuối, response rỗng, timeout và retry không?
8. Có cần bucket null và đã chọn `missing_order` rõ ràng chưa?
9. Có sub-aggregation nào cần tính trên từng bucket không?
10. Có vô tình dùng pipeline aggregation không tương thích không?
11. Có cần tổng số document match; nếu không, đã cân nhắc `track_total_hits: false` chưa?
12. Đã benchmark heap, CPU, latency, kích thước response và số trang trên dữ liệu gần production chưa?

Nếu dữ liệu thay đổi trong khi người dùng đang phân trang, tập bucket có thể thay đổi theo thời gian. Với báo cáo cần snapshot nhất quán, hãy thiết kế chiến lược đọc snapshot/PIT phù hợp với phiên bản Elasticsearch và thời gian sống của báo cáo; không giả định `after_key` tự đóng băng dữ liệu.

## 13. Bài tập củng cố

1. **Hai chiều:** tạo composite theo `region` và `category`, page size 2. Ghi lại bucket của từng trang và giải thích thứ tự key.
2. **Ba chiều:** thêm `date_histogram` theo tháng làm source đầu tiên. Dự đoán cấu trúc object `after_key` và thử phân trang.
3. **Đổi hướng sort:** đặt region desc và category asc. Giải thích vì sao thứ tự bucket thay đổi và cursor cũ không còn phù hợp.
4. **Missing bucket:** tạo document thiếu category; so sánh khi `missing_bucket` false và true, rồi thử `missing_order` first/last.
5. **Sub-aggregation:** thêm sum và avg cho từng bucket. Đối chiếu với tổng số liệu được tính thủ công từ document mẫu.
6. **Terms hay composite:** với yêu cầu top 5 category theo count, chọn aggregation nào? Với yêu cầu xuất mọi cặp region/category, chọn aggregation nào?
7. **Pipeline:** thử thêm derivative vào composite và ghi nhận giới hạn. Đề xuất cách tính trên toàn bộ bucket sau khi phân trang.
8. **Index sort:** thiết kế index sort khớp prefix composite sources; đo thời gian index và search trước/sau.
9. **Multi-valued source:** index document có nhiều tag và category; giải thích vì sao một document có thể xuất hiện trong nhiều composite bucket.
10. **Ứng dụng:** thiết kế vòng lặp phân trang có checkpoint cursor, retry và điều kiện dừng; giải thích cách tránh dùng lại cursor cũ sau khi thay đổi source definition.

**Tiêu chí hoàn thành:** người học tạo được composite key từ nhiều value source, phân trang hết bucket bằng `after_key` thực tế của response, giải thích đúng thứ tự nguồn, xử lý missing values, kết hợp metric sub-aggregation và nhận biết các giới hạn pipeline/performance.

## 14. Tài liệu tham khảo chính thức

- [Elastic — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elastic — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elastic — Index sorting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting)
- [Elastic — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)

Composite aggregation có chi phí đáng kể và hành vi phân trang phụ thuộc định nghĩa source. Hãy đối chiếu tài liệu theo **phiên bản Elasticsearch đang chạy**, giữ nguyên cursor do server trả về và load test trước khi sử dụng cho báo cáo lớn trong production.
