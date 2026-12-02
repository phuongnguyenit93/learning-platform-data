# Cardinality, độ chính xác xấp xỉ và precision_threshold trong Elasticsearch

Một hệ thống thương mại điện tử có thể lưu hàng triệu đơn hàng, nhưng báo cáo kinh doanh thường cần biết **có bao nhiêu khách hàng khác nhau** đã mua hàng, có bao nhiêu khách hàng riêng biệt theo thương hiệu, hoặc số người dùng duy nhất trong từng khu vực. Đếm tổng document không trả lời được câu hỏi này vì một khách hàng có thể xuất hiện trong nhiều document.

Elasticsearch cung cấp **Cardinality aggregation** để ước lượng số giá trị khác nhau của một field. Aggregation này sử dụng thuật toán **HyperLogLog++ (HLL++)**, vì vậy kết quả là xấp xỉ và có thể có sai số. Tham số **precision_threshold** cho phép điều chỉnh sự đánh đổi giữa độ chính xác và bộ nhớ.

Bài học thuộc chương **Aggregation cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào distinct count, bản chất xấp xỉ của Cardinality aggregation và cách chọn precision_threshold theo workload.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt số document, số lần xuất hiện và số giá trị duy nhất.
2. Viết Cardinality aggregation để đếm distinct value của một field.
3. Giải thích ở mức thực hành cách HyperLogLog++ ước lượng cardinality.
4. Hiểu vì sao kết quả không được bảo đảm chính xác tuyệt đối.
5. Dùng precision_threshold và nắm giá trị mặc định 3.000, giới hạn tối đa 40.000.
6. Đánh giá sự đánh đổi giữa độ chính xác, bộ nhớ và số bucket.
7. Kết hợp cardinality với terms, filter và query context.
8. Xử lý field thiếu, field nhiều giá trị và composite key.
9. Phân biệt Cardinality aggregation với Terms và Composite aggregation.
10. Đo sai số trên dữ liệu đại diện và chọn cấu hình phù hợp cho production.

## 2. Cardinality là gì?

Cardinality là số lượng giá trị khác nhau trong một tập dữ liệu. Ví dụ:

| Document | customer_id |
|---|---|
| order-1 | c-01 |
| order-2 | c-02 |
| order-3 | c-01 |
| order-4 | c-03 |
| order-5 | c-02 |

Có 5 document, 5 lần xuất hiện của customer_id, nhưng chỉ có **3 customer_id duy nhất**: c-01, c-02 và c-03.

Đây là các câu hỏi khác nhau:

- Số đơn hàng: đếm document.
- Số lần khách hàng xuất hiện trong dữ liệu: đếm giá trị được ghi nhận.
- Số khách hàng duy nhất: đếm distinct value.

Cardinality aggregation giải quyết câu hỏi thứ ba.

### 2.1. Phân biệt với doc_count

Trong response của một bucket aggregation, Elasticsearch thường trả doc_count. Đây là số document thuộc bucket. Cardinality aggregation trả value, là ước lượng số giá trị duy nhất của field trong phạm vi bucket đó.

```json
{
  "aggregations": {
    "by_brand": {
      "buckets": [
        {
          "key": "acme-audio",
          "doc_count": 1200,
          "unique_customers": {
            "value": 730
          }
        }
      ]
    }
  }
}
```

Trong ví dụ này:

- doc_count: 1200 nghĩa là có 1.200 document thuộc bucket thương hiệu.
- unique_customers.value: 730 là ước lượng có 730 customer_id khác nhau trong bucket.

Không thể lấy doc_count thay cho distinct count vì cùng một customer có thể tạo nhiều document.

## 3. Cú pháp Cardinality aggregation

Truy vấn cơ bản:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

Các phần chính:

- size: 0 không yêu cầu danh sách hits; response tập trung vào aggregation.
- aggs khai báo các phép tổng hợp.
- unique_customers là tên do ứng dụng đặt cho aggregation.
- cardinality chọn loại aggregation.
- field chỉ định field cần đếm giá trị khác nhau.

Response có dạng:

```json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  },
  "aggregations": {
    "unique_customers": {
      "value": 18234
    }
  }
}
```

Giá trị hits.total.value là tổng document khớp query; aggregations.unique_customers.value là cardinality estimate. Hai số đo có ý nghĩa khác nhau.

## 4. Vì sao Elasticsearch dùng kết quả xấp xỉ?

Nếu cần đếm chính xác mọi giá trị duy nhất trên hàng triệu hoặc hàng tỷ document, hệ thống phải theo dõi tập giá trị đã gặp. Một cách trực tiếp là lưu một cấu trúc chứa từng giá trị duy nhất, nhưng chi phí bộ nhớ có thể tăng theo cardinality và số nhóm cần tính.

Cardinality aggregation dùng thuật toán **HyperLogLog++** để ước lượng số phần tử khác nhau bằng một cấu trúc thống kê nhỏ gọn hơn nhiều so với lưu toàn bộ tập giá trị. Thuật toán dựa trên hash và các thống kê của hash để suy ra quy mô tập hợp.

Đặc tính quan trọng:

- Có thể xử lý tập dữ liệu lớn mà không cần giữ toàn bộ giá trị duy nhất trong một tập chính xác ở coordinator.
- Các sketch trên shard có thể được kết hợp để tạo kết quả toàn index.
- Kết quả có thể lệch so với số đếm chính xác.
- Độ chính xác có thể được điều chỉnh bằng precision_threshold, đổi lại cần thêm bộ nhớ.

Đây là lựa chọn phù hợp cho dashboard, báo cáo xu hướng, phân tích hành vi và các chỉ số distinct count cần hiệu quả trên tập dữ liệu lớn. Nếu nghiệp vụ yêu cầu một con số kiểm toán chính xác tuyệt đối, cần chọn chiến lược khác hoặc đối chiếu bằng nguồn dữ liệu chính xác.

### 4.1. Hình dung HLL++

Thay vì ghi nhớ từng customer_id đã thấy, thuật toán băm các giá trị rồi cập nhật các thống kê vào sketch. Sketch đại diện cho tập giá trị và được dùng để ước lượng kích thước tập hợp.

```mermaid
flowchart TD
    A["Các document trong index"] --> B["Đọc giá trị field"]
    B --> C["Hash giá trị"]
    C --> D["Cập nhật HLL++ sketch trên shard"]
    D --> E["Kết hợp sketch từ các shard"]
    E --> F["Ước lượng số giá trị duy nhất"]
    F --> G["Cardinality value"]
```

Sơ đồ mô tả luồng khái niệm. Chi tiết nội bộ của HLL++ phức tạp hơn; không cần tự triển khai thuật toán để sử dụng Cardinality aggregation.

### 4.2. Không nhầm xấp xỉ với ngẫu nhiên tùy ý

Kết quả có sai số thống kê có kiểm soát theo đặc tính thuật toán và cấu hình. Nó không phải số đo ngẫu nhiên hoàn toàn. Tuy nhiên, không nên giả định một query luôn trả đúng một giá trị cố định hoặc luôn sai theo cùng một tỷ lệ trên mọi cardinality, mapping và phân bố dữ liệu.

Khi cần biết sai số thực tế, hãy so sánh với một phép đếm chính xác trên tập dữ liệu kiểm thử có thể đối soát.

## 5. precision_threshold điều khiển điều gì?

precision_threshold là tham số của Cardinality aggregation để điều chỉnh mức chính xác mong muốn so với chi phí bộ nhớ.

Quy tắc thường dùng:

| Thuộc tính | Giá trị |
|---|---:|
| Mặc định | 3.000 |
| Tối đa | 40.000 |
| Giá trị vượt 40.000 | Được giới hạn ở mức tối đa 40.000 |
| Mục đích | Điều chỉnh độ chính xác xấp xỉ và bộ nhớ |

Các giá trị cardinality thấp hơn ngưỡng được kỳ vọng cho kết quả gần chính xác. Đây là **kỳ vọng về độ chính xác**, không phải cam kết rằng mọi kết quả dưới ngưỡng đều luôn chính xác tuyệt đối.

### 5.1. Cú pháp

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    }
  }
}
```

Trong ví dụ, ứng dụng yêu cầu mức precision threshold 10.000 cho phép tính distinct customer_id. Điều này không có nghĩa kết quả bị giới hạn ở 10.000; cardinality thực tế có thể lớn hơn ngưỡng, nhưng độ chính xác tương đối sẽ giảm theo đặc tính thuật toán.

### 5.2. precision_threshold không phải giới hạn kết quả

Một số cách hiểu sai:

- Không phải size: không giới hạn số hit.
- Không phải số bucket: không quyết định có bao nhiêu bucket được trả.
- Không phải ngưỡng lọc: không loại document có ID vượt giá trị.
- Không phải cam kết exact count dưới ngưỡng.
- Không phải số lượng giá trị tối đa mà aggregation có thể đếm.

Đây là tham số cấu hình độ chính xác của ước lượng cardinality.

### 5.3. Chọn giá trị nào?

Có thể bắt đầu từ:

- 3000 cho trường hợp thông thường, phù hợp giá trị mặc định.
- 10000 khi distinct count quan trọng hơn và workload cho phép dùng thêm bộ nhớ.
- 40000 khi cần độ chính xác cao hơn trong giới hạn hỗ trợ và đã benchmark chi phí.

Không nên đặt 40.000 cho mọi aggregation chỉ vì đó là mức cao nhất. Hãy cân nhắc số bucket, số request đồng thời, kích thước shard và giới hạn bộ nhớ của cluster.

## 6. Độ chính xác và bộ nhớ

Tăng precision_threshold thường cải thiện độ chính xác của ước lượng, nhưng đồng thời tăng bộ nhớ cần cho sketch. Mức tiêu thụ còn phụ thuộc số lượng aggregation/bucket đang hoạt động và cách query được phân phối trên shard.

Ví dụ, một cardinality aggregation toàn cục chỉ cần một phép ước lượng. Nhưng nếu đặt cardinality bên trong terms aggregation tạo ra hàng nghìn bucket, mỗi bucket có một phép distinct count riêng. Chi phí có thể tăng đáng kể.

### 6.1. Cardinality toàn cục và cardinality theo bucket

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 100
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id",
            "precision_threshold": 10000
          }
        }
      }
    }
  }
}
```

Query có:

- Một sketch distinct customer ở cấp toàn cục.
- Một sketch distinct customer cho mỗi bucket brand.

Nếu có nhiều brand hoặc nhiều tầng bucket, số sketch cần quản lý tăng lên. Không chỉ nhìn vào precision_threshold của một aggregation đơn lẻ; hãy nhìn toàn bộ cây aggregation.

### 6.2. Tác động của số bucket

| Cấu hình | Rủi ro chi phí |
|---|---|
| Một cardinality toàn cục | Thường dễ kiểm soát hơn |
| Cardinality bên trong vài chục bucket | Có thêm sketch theo bucket |
| Cardinality bên trong hàng nghìn bucket | Bộ nhớ và CPU có thể tăng đáng kể |
| Nhiều cardinality agg trong một request | Tăng tổng tài nguyên của request |
| Nhiều request đồng thời | Tăng áp lực tài nguyên trên cluster |

Giảm số bucket không cần thiết, giới hạn kích thước terms, và chỉ dùng precision threshold cao ở những metric thực sự cần.

### 6.3. Không có một con số bộ nhớ cố định cho mọi query

Không nên suy ra bộ nhớ thực tế chỉ từ phép nhân precision_threshold với số bucket. Cách biểu diễn sketch, trạng thái cardinality, shard, phiên bản Elasticsearch và các chi tiết thực thi ảnh hưởng chi phí. Hãy dùng con số threshold như một nút điều chỉnh, rồi đo heap, circuit breaker, latency và tải khi chạy trên dữ liệu đại diện.

## 7. Chuẩn bị index thực hành

Ta tạo index cardinality_demo để minh họa distinct customer toàn cục, theo brand và theo region.

### 7.1. Mapping

```http
PUT /cardinality_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "amount_vnd": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Các field dùng để distinct count như customer_id, brand, region và tags được khai báo là keyword, phù hợp với việc đếm giá trị nguyên vẹn.

### 7.2. Index dữ liệu mẫu

```http
PUT /cardinality_demo/_doc/o-001
{
  "order_id": "o-001",
  "customer_id": "c-01",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "north",
  "tags": ["wireless", "bluetooth"],
  "amount_vnd": 2500000,
  "created_at": "2026-11-01T09:00:00Z"
}

PUT /cardinality_demo/_doc/o-002
{
  "order_id": "o-002",
  "customer_id": "c-02",
  "brand": "acme-audio",
  "category": "earbuds",
  "region": "north",
  "tags": ["wireless", "portable"],
  "amount_vnd": 1200000,
  "created_at": "2026-11-02T10:00:00Z"
}

PUT /cardinality_demo/_doc/o-003
{
  "order_id": "o-003",
  "customer_id": "c-01",
  "brand": "sound-lab",
  "category": "headphones",
  "region": "south",
  "tags": ["noise-cancelling", "wireless"],
  "amount_vnd": 3100000,
  "created_at": "2026-11-03T11:00:00Z"
}

PUT /cardinality_demo/_doc/o-004
{
  "order_id": "o-004",
  "customer_id": "c-03",
  "brand": "sound-lab",
  "category": "speakers",
  "region": "south",
  "tags": ["bluetooth", "portable"],
  "amount_vnd": 1800000,
  "created_at": "2026-11-04T12:00:00Z"
}

PUT /cardinality_demo/_doc/o-005
{
  "order_id": "o-005",
  "customer_id": "c-04",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "north",
  "tags": ["studio", "wired"],
  "amount_vnd": 2200000,
  "created_at": "2026-11-05T13:00:00Z"
}

PUT /cardinality_demo/_doc/o-006
{
  "order_id": "o-006",
  "customer_id": "c-02",
  "brand": "sound-lab",
  "category": "earbuds",
  "region": "north",
  "tags": ["wireless", "travel"],
  "amount_vnd": 1500000,
  "created_at": "2026-11-06T14:00:00Z"
}

PUT /cardinality_demo/_doc/o-007
{
  "order_id": "o-007",
  "customer_id": "c-05",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "south",
  "tags": ["noise-cancelling", "travel"],
  "amount_vnd": 2700000,
  "created_at": "2026-11-07T15:00:00Z"
}

PUT /cardinality_demo/_doc/o-008
{
  "order_id": "o-008",
  "brand": "sound-lab",
  "category": "headphones",
  "region": "south",
  "tags": ["wireless"],
  "amount_vnd": 1900000,
  "created_at": "2026-11-08T16:00:00Z"
}

POST /cardinality_demo/_refresh
```

Dữ liệu có 8 đơn hàng, 5 customer_id khác nhau được ghi nhận. Document o-008 không có customer_id để minh họa hành vi field thiếu. Khách hàng c-01 và c-02 xuất hiện ở cả hai brand; c-01 xuất hiện ở cả hai region.

## 8. Đếm khách hàng duy nhất toàn index

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

Với dữ liệu lab, số customer_id hiện diện thực tế là 5: c-01, c-02, c-03, c-04 và c-05. Do tập dữ liệu nhỏ, kết quả thường cho thấy con số này; về nguyên tắc, Cardinality aggregation vẫn là aggregation xấp xỉ và không phải hợp đồng exact count.

### 8.1. Đếm nhiều field trong một request

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    },
    "unique_orders": {
      "cardinality": {
        "field": "order_id"
      }
    },
    "unique_regions": {
      "cardinality": {
        "field": "region"
      }
    }
  }
}
```

Các aggregation độc lập và có thể được thực hiện trong cùng request. Với dữ liệu lab:

- Có 5 customer_id không thiếu.
- Có 8 order_id.
- Có 2 region.

Không cần chạy ba search request riêng nếu chúng dùng cùng tập document và cùng query context.

## 9. Cardinality theo từng bucket

Một báo cáo thường cần biết số khách hàng riêng biệt theo từng thương hiệu, danh mục hoặc khu vực. Đặt Cardinality aggregation bên trong bucket aggregation để tính distinct count cho từng nhóm.

### 9.1. Distinct customer theo brand

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id",
            "precision_threshold": 3000
          }
        }
      }
    }
  }
}
```

Kết quả dự kiến theo dữ liệu lab:

| Brand | Số order (doc_count) | Customer duy nhất |
|---|---:|---:|
| acme-audio | 4 | 4 |
| sound-lab | 4 | 3 |

Ở bucket sound-lab, document o-008 thiếu customer_id nên mặc định không đóng góp giá trị vào cardinality. Ba giá trị còn lại là c-01, c-02 và c-03.

### 9.2. Distinct customer theo region

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 10
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    }
  }
}
```

Kết quả theo dữ liệu lab:

- north có c-01, c-02, c-04: 3 khách hàng.
- south có c-01, c-03, c-05: 3 khách hàng.

Nếu cộng 3 + 3 = 6, ta không thu được số khách hàng duy nhất toàn hệ thống vì c-01 xuất hiện ở cả hai region. Cardinality toàn cục là 5. **Distinct count của các bucket có thể chồng lấp; không được cộng các bucket để suy ra distinct count toàn cục.**

### 9.3. Nhiều tầng bucket

Có thể lồng thêm category hoặc date histogram:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "unique_customers": {
              "cardinality": {
                "field": "customer_id",
                "precision_threshold": 5000
              }
            }
          }
        }
      }
    }
  }
}
```

Mỗi tổ hợp brand/category có một cardinality estimate riêng. Khi số bucket tăng theo tích của nhiều chiều, hãy đánh giá kỹ bộ nhớ và thời gian thực thi.

## 10. Kết hợp query và filter

Aggregation mặc định hoạt động trên tập document đã được query chọn. Ví dụ chỉ đếm khách hàng trong tháng 11:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  },
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

Nếu query có nhiều điều kiện như tenant, status và thời gian, mọi aggregation thông thường đều tính trên tập document khớp query đó.

### 10.1. Filter aggregation cho từng nhóm điều kiện

Nếu cần so sánh khách hàng duy nhất giữa các nhóm điều kiện trong cùng request:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "headphones_only": {
      "filter": {
        "term": {
          "category": "headphones"
        }
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    },
    "sound_lab_only": {
      "filter": {
        "term": {
          "brand": "sound-lab"
        }
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    }
  }
}
```

Filter aggregation tạo phạm vi riêng cho aggregation con. Đây là cách hữu ích để so sánh nhiều phân đoạn dữ liệu mà không phải gửi nhiều request.

### 10.2. Query filter và aggregation filter khác nhau

- query giới hạn tập document cho hits và các aggregation thông thường.
- filter aggregation tạo một bucket riêng với điều kiện của nó.
- global aggregation (nếu sử dụng) là aggregation cấp cao nhất, có thể tính trên toàn bộ index scope và bỏ qua query ở cấp search; khi đó cần thêm filter con nếu muốn áp dụng lại điều kiện.

Không đặt điều kiện tenant hoặc quyền truy cập chỉ bên trong một aggregation filter rồi nghĩ hits cũng được bảo vệ. Điều kiện phân quyền phải được áp dụng ở query/server-side phù hợp.

## 11. Field thiếu và tham số missing

Mặc định, document không có giá trị cho field được đếm sẽ không đóng góp một giá trị distinct. Trong dữ liệu lab, o-008 thiếu customer_id nên không được tính trong kết quả unique customer mặc định.

Có thể cung cấp giá trị thay thế bằng missing:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "unique_customers_including_missing": {
      "cardinality": {
        "field": "customer_id",
        "missing": "UNKNOWN"
      }
    }
  }
}
```

Khi có document thiếu customer_id, Elasticsearch dùng giá trị thay thế UNKNOWN cho các document đó. Nếu có nhiều document thiếu field, chúng cùng đại diện một giá trị UNKNOWN, không phải mỗi document tạo ra một giá trị khác nhau.

### 11.1. Tránh va chạm với giá trị thật

Nếu dữ liệu hợp lệ đã có customer_id bằng UNKNOWN, giá trị thay thế sẽ trùng với giá trị thật và cardinality chỉ đếm một giá trị. Hãy chọn sentinel được bảo đảm không xuất hiện trong dữ liệu, hoặc xử lý dữ liệu thiếu bằng một field chuẩn hóa riêng.

### 11.2. Missing khác null và chuỗi rỗng

Phân biệt các trường hợp:

- Field không xuất hiện trong document.
- Field có giá trị null.
- Field có chuỗi rỗng.
- Field có giá trị placeholder như UNKNOWN.

Mapping, ingest pipeline và cách index JSON quyết định những trường hợp này có tạo indexed value hay không. Hãy chuẩn hóa quy ước dữ liệu trước khi diễn giải distinct count.

## 12. Field nhiều giá trị và kiểu field

Cardinality aggregation xét các giá trị được index cho field. Nếu một document có nhiều giá trị, từng giá trị có thể tham gia vào tập distinct.

Ví dụ một document:

```json
{
  "order_id": "o-100",
  "tags": ["wireless", "bluetooth", "travel"]
}
```

Cardinality trên tags đếm các tag khác nhau trong toàn bộ tập document. Nó không đếm số document có tag và cũng không chỉ chọn một tag đầu tiên.

### 12.1. Ưu tiên keyword cho giá trị cần distinct

Với dữ liệu text:

```json
{
  "product_name": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Nếu cần đếm tên sản phẩm nguyên văn, dùng product_name.keyword thay vì field text đã phân tích. Nếu đếm trên text field, bạn có thể gặp fielddata limitation hoặc đếm các token đã phân tích thay vì giá trị gốc như mong muốn.

### 12.2. Không bật fielddata chỉ để đếm chuỗi gốc

Fielddata trên text có thể tiêu thụ đáng kể heap và thường không phải lựa chọn phù hợp cho distinct count của giá trị nguyên văn. Dùng keyword multi-field hoặc một field keyword được chuẩn hóa rõ ràng.

### 12.3. Chuẩn hóa trước khi đếm

Nếu ACME, Acme và acme cần được xem là cùng một thương hiệu, hãy chuẩn hóa dữ liệu bằng ingest pipeline, application hoặc normalizer phù hợp trên keyword field. Cardinality đếm các term được index; nó không tự hiểu các biến thể chữ hoa/chữ thường là cùng một thực thể nếu mapping không chuẩn hóa chúng.

## 13. Đếm duy nhất trên nhiều field

Cardinality aggregation nhận một field làm đầu vào. Nếu muốn đếm số cặp duy nhất như (customer_id, brand) hoặc (country, device_type), cần tạo một khóa đại diện cho tổ hợp.

### 13.1. Tạo composite key khi ingest

Ví dụ thêm field customer_brand_key:

```json
{
  "customer_id": "c-01",
  "brand": "acme-audio",
  "customer_brand_key": "c-01|acme-audio"
}
```

Mapping:

```json
"customer_brand_key": {
  "type": "keyword"
}
```

Aggregation:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customer_brand_pairs": {
      "cardinality": {
        "field": "customer_brand_key",
        "precision_threshold": 10000
      }
    }
  }
}
```

Khóa phải được mã hóa không nhập nhằng. Nếu dùng ký tự phân cách đơn giản, cần bảo đảm giá trị thành phần không chứa delimiter theo cách gây collision; tốt hơn là dùng encoding có quy tắc hoặc tạo key ổn định trong ứng dụng.

### 13.2. Script và runtime field

Có thể tạo giá trị tổng hợp bằng script/runtime field rồi đếm cardinality, nhưng script thường tốn chi phí CPU hơn field đã được index sẵn và có thể tạo nhiều allocation. Nếu đây là metric chạy thường xuyên, cân nhắc materialize composite key khi ingest để giảm công việc mỗi lần query.

Không ghép chuỗi tùy tiện nếu hai bộ giá trị khác nhau có thể tạo ra cùng chuỗi kết quả. Một composite key sai sẽ làm distinct count thấp hơn thực tế.

## 14. Cardinality và Terms/Composite aggregation

Ba loại aggregation phục vụ các mục đích khác nhau:

| Aggregation | Kết quả | Đặc điểm |
|---|---|---|
| cardinality | Một số ước lượng distinct count | Gọn, phù hợp metric distinct count quy mô lớn |
| terms | Các bucket theo giá trị phổ biến | Trả top buckets theo size/order; có giới hạn và phân phối shard cần cân nhắc |
| composite | Các bucket theo key, có thể phân trang bằng after_key | Có thể duyệt toàn bộ key nếu đọc hết các trang; tốn nhiều request/công việc |

### 14.1. Vì sao không cộng bucket của Terms?

terms thường chỉ trả số bucket giới hạn bởi size và có thể bị ảnh hưởng bởi shard-level candidate selection. Nếu cardinality của field rất cao, response không nhất thiết chứa tất cả term. Cộng số bucket trả về không phải cách đáng tin cậy để lấy tổng số giá trị duy nhất.

### 14.2. Khi cần liệt kê tất cả giá trị duy nhất

Dùng Composite aggregation để duyệt key theo từng trang:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "all_customers": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

Nếu response có after_key, gửi trang tiếp theo với giá trị đó trong thuộc tính after. Lặp lại cho tới khi không còn trang tiếp theo. Khi đã duyệt hết các key trong cùng một tập dữ liệu ổn định, có thể đếm số bucket để có số distinct chính xác theo các giá trị được index.

Ví dụ request trang tiếp theo (giá trị minh họa; trong thực tế phải dùng nguyên after_key nhận từ response):

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "all_customers": {
      "composite": {
        "size": 500,
        "after": {
          "customer": "c-0500"
        },
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

Không tự tạo after từ key của bucket cuối cùng; hãy truyền đúng đối tượng after_key do Elasticsearch trả về, vì giá trị này mới là cursor hợp lệ cho trang kế tiếp.

Composite aggregation có thể tốn nhiều request và công việc hơn Cardinality aggregation. Nếu dữ liệu thay đổi trong khi duyệt, cần cân nhắc cơ chế đọc nhất quán phù hợp với phiên bản Elasticsearch và yêu cầu báo cáo.

### 14.3. Chọn theo yêu cầu nghiệp vụ

- Dashboard cần metric nhanh, chấp nhận sai số nhỏ: Cardinality.
- Cần top 10 brand hoặc top 20 category: Terms.
- Cần xuất toàn bộ danh sách giá trị duy nhất: Composite với pagination đầy đủ.
- Cần số liệu kiểm toán chính xác: dùng cách enumerate/đối soát chính xác và quản lý tính nhất quán dữ liệu.

## 15. Đo sai số và chọn precision_threshold

Không chọn threshold bằng cảm giác. Hãy lập một tập dữ liệu có thể tính distinct count chính xác ở ngoài Elasticsearch hoặc bằng cách enumerate toàn bộ key.

### 15.1. Công thức sai số tương đối

Gọi:

- exact là số giá trị duy nhất được xác định chính xác.
- estimate là kết quả Cardinality aggregation.

Sai số tương đối phần trăm:

\[
RelativeError(\%) =
\frac{|estimate - exact|}{exact} \times 100
\]

Nếu exact = 0, không áp dụng phép chia; so sánh trực tiếp hai kết quả.

### 15.2. Thử nhiều threshold

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "threshold_3000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 3000
      }
    },
    "threshold_10000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "threshold_40000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 40000
      }
    }
  }
}
```

So sánh các estimate trên cùng một snapshot/tập document. Ghi lại:

- Giá trị estimate.
- Sai số so với exact count.
- Latency của request.
- Heap/circuit breaker và tải cluster.
- Số bucket nếu cardinality nằm trong bucket aggregation.

### 15.3. Ma trận thử nghiệm

| Thử nghiệm | Cardinality thực tế | Threshold | Sai số | Latency | Bộ nhớ/tải |
|---|---:|---:|---:|---:|---|
| A | 2.000 | 3.000 | Đo | Đo | Đo |
| B | 2.000 | 10.000 | Đo | Đo | Đo |
| C | 20.000 | 3.000 | Đo | Đo | Đo |
| D | 20.000 | 10.000 | Đo | Đo | Đo |
| E | 100.000 | 40.000 | Đo | Đo | Đo |

Không điền số liệu giả vào bảng. Chạy trên dữ liệu đại diện của hệ thống để xác định cấu hình đạt yêu cầu nghiệp vụ với chi phí chấp nhận được.

### 15.4. Chú ý phân bố dữ liệu

Hai tập dữ liệu có cùng số giá trị duy nhất nhưng phân bố khác nhau vẫn nên được đưa vào benchmark nếu chúng đại diện cho workload thực tế. Hãy thử cả:

- Cardinality thấp và cao.
- Phân bố đều và phân bố lệch.
- Nhiều giá trị lặp lại và nhiều giá trị gần như duy nhất.
- Một shard và nhiều shard.
- Cardinality toàn cục và cardinality lồng trong nhiều bucket.

## 16. Những lỗi thường gặp

**Lỗi 1 — Nhầm doc_count với cardinality value.** doc_count đếm document trong bucket; cardinality ước lượng số giá trị khác nhau.

**Lỗi 2 — Coi cardinality là exact count.** Đây là aggregation xấp xỉ dùng HLL++; cần đối soát nếu nghiệp vụ yêu cầu chính xác tuyệt đối.

**Lỗi 3 — Nghĩ precision_threshold là giới hạn số kết quả.** Nó điều chỉnh độ chính xác và bộ nhớ, không giới hạn cardinality đầu ra.

**Lỗi 4 — Nghĩ threshold dưới 40.000 bảo đảm exact.** Các giá trị dưới threshold được kỳ vọng gần chính xác, không phải cam kết tuyệt đối.

**Lỗi 5 — Đặt threshold tối đa cho mọi query.** Sketch theo bucket và request đồng thời có thể làm chi phí tăng; chỉ tăng khi benchmark chứng minh cần thiết.

**Lỗi 6 — Cộng distinct count của các bucket.** Một giá trị có thể xuất hiện trong nhiều bucket, nên tổng bucket có thể đếm trùng.

**Lỗi 7 — Dùng Terms aggregation rồi cộng số bucket trả về.** Terms có giới hạn bucket và shard candidate selection; không phải công cụ đếm toàn bộ distinct key.

**Lỗi 8 — Đếm text field không đúng ý nghĩa.** Text được analyzer tách thành token; dùng keyword field/multi-field để đếm giá trị nguyên vẹn.

**Lỗi 9 — Bỏ qua field thiếu.** Mặc định document thiếu field không đóng góp giá trị; nếu cần tính nhóm missing, dùng missing có kiểm soát.

**Lỗi 10 — Dùng missing sentinel có thể xuất hiện trong dữ liệu thật.** Giá trị thay thế va chạm với giá trị hợp lệ sẽ làm số distinct bị gộp.

**Lỗi 11 — Ghép composite key không an toàn.** Delimiter collision khiến hai cặp khác nhau thành một key; dùng encoding không nhập nhằng.

**Lỗi 12 — Không tính số bucket.** Một cardinality aggregation toàn cục khác đáng kể về tài nguyên so với hàng nghìn cardinality sub-aggregation.

**Lỗi 13 — So sánh kết quả trên các snapshot khác nhau.** Document mới/xóa giữa các lần chạy có thể làm sai lệch đánh giá threshold.

**Lỗi 14 — Dùng cardinality để liệt kê từng giá trị.** Cardinality chỉ trả số ước lượng; dùng Terms/Composite khi cần key và bucket.

## 17. Tích hợp Java API Client và Spring Data Elasticsearch

Ở tầng Java, Elasticsearch Java API Client hỗ trợ khai báo Cardinality aggregation trong Search request. Ví dụ minh họa cho client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class CustomerMetricsService {
    private final ElasticsearchClient client;

    public CustomerMetricsService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Void> countUniqueCustomers() throws IOException {
        Aggregation uniqueCustomers = Aggregation.of(a -> a
                .cardinality(c -> c
                        .field("customer_id")
                        .precisionThreshold(10000L)));

        return client.search(s -> s
                .index("cardinality_demo")
                .size(0)
                .aggregations("unique_customers", uniqueCustomers),
                Void.class);
    }
}
```

Đoạn code minh họa cách dựng aggregation; tên builder và kiểu dữ liệu cần đối chiếu với phiên bản Java API Client được khai báo trong dự án. Kết quả nằm trong aggregation map của response và được đọc theo tên unique_customers; nó không phải danh sách hit.

Với Spring Data Elasticsearch, có thể dùng NativeQuery/NativeSearchQuery hoặc builder tương ứng phiên bản để tạo aggregation. Nên tách DTO kết quả metric khỏi entity document và viết integration test xác nhận response JSON/kiểu số.

### 17.1. Đưa metric vào API

Khi trả distinct count cho dashboard:

- Ghi rõ đây là estimate nếu sử dụng Cardinality aggregation.
- Tránh đặt tên field response như exactCustomerCount.
- Có thể ghi nhận precision threshold cùng metadata metric để dễ vận hành.
- Không dùng estimate làm số quyết toán nếu yêu cầu nghiệp vụ đòi hỏi số chính xác.
- Kiểm soát quyền truy cập theo tenant và thời gian ở query context.

## 18. Bài tập thực hành

### Bài 1 — Đếm distinct customer

Chạy Cardinality aggregation trên customer_id của index cardinality_demo. So sánh kết quả với danh sách giá trị customer_id khác nhau trong tám document.

**Kết quả mong đợi:** phân biệt số order và số customer duy nhất; hiểu document thiếu field không được tính mặc định.

### Bài 2 — So sánh doc_count và cardinality

Chạy Terms aggregation theo brand, đặt Cardinality sub-aggregation theo customer_id. So sánh doc_count với unique_customers.value.

**Kết quả mong đợi:** giải thích một khách hàng có thể tạo nhiều order trong cùng brand.

### Bài 3 — Distinct theo region

Tính unique customer theo north và south. Cộng hai kết quả rồi so với cardinality toàn cục.

**Kết quả mong đợi:** nhận ra khách hàng c-01 xuất hiện ở hai region nên tổng bucket có thể đếm trùng.

### Bài 4 — Missing value

Chạy query mặc định, sau đó thêm missing: UNKNOWN. So sánh kết quả và giải thích vì sao o-008 tạo một giá trị thay thế duy nhất.

**Kết quả mong đợi:** hiểu missing không có nghĩa mỗi document thiếu field được tính là một distinct value riêng.

### Bài 5 — precision_threshold

Tạo dữ liệu lớn hơn với số customer_id đã biết. Chạy cùng query ở threshold 3000, 10000 và 40000; so sánh estimate, exact count, latency và tài nguyên.

**Kết quả mong đợi:** lựa chọn threshold dựa trên độ chính xác và chi phí.

### Bài 6 — Composite key

Tạo field customer_brand_key khi ingest, rồi đếm cardinality trên field này. Kiểm tra key có collision không với dữ liệu có delimiter trong thành phần.

**Kết quả mong đợi:** đếm distinct pair bằng một field đã chuẩn hóa và không nhập nhằng.

### Bài 7 — Cardinality hay Composite?

Dùng Cardinality để lấy số unique customer; dùng Composite để phân trang toàn bộ customer key. Đo số request, thời gian và tài nguyên.

**Kết quả mong đợi:** phân biệt metric ước lượng với nhu cầu liệt kê/đếm chính xác toàn bộ key.

### Bài 8 — Viết service Java

Tạo service trả unique customer theo brand với threshold cấu hình được. Viết integration test kiểm tra aggregation name, response value và query filter tenant.

**Kết quả mong đợi:** tích hợp metric vào ứng dụng mà không nhầm estimate với exact count.

## 19. Câu hỏi tự kiểm tra

1. Cardinality là gì?
2. Số document và số giá trị duy nhất khác nhau thế nào?
3. Cardinality aggregation dùng thuật toán nào?
4. Vì sao HyperLogLog++ phù hợp với distinct count quy mô lớn?
5. Vì sao kết quả Cardinality là xấp xỉ?
6. precision_threshold điều khiển điều gì?
7. Giá trị mặc định và tối đa của precision_threshold là bao nhiêu?
8. Threshold có phải giới hạn cardinality output không?
9. Vì sao tăng threshold có thể làm tăng bộ nhớ?
10. Tại sao cardinality sub-aggregation trong nhiều bucket có thể tốn tài nguyên?
11. doc_count trong bucket khác unique_customers.value thế nào?
12. Vì sao không thể cộng distinct count của các region để ra distinct count toàn cục?
13. Document thiếu field được xử lý thế nào mặc định?
14. missing thay thế field thiếu ra sao?
15. Vì sao missing sentinel có thể tạo collision?
16. Tại sao nên dùng keyword thay vì text cho distinct count của giá trị nguyên vẹn?
17. Làm sao đếm cặp customer_id và brand?
18. Khi nào Terms aggregation không phù hợp để đếm toàn bộ unique key?
19. Composite aggregation giúp liệt kê distinct key như thế nào?
20. Nên đo những yếu tố nào trước khi chọn precision_threshold cho production?

## 20. Ghi nhớ

Cardinality aggregation dùng **HyperLogLog++** để ước lượng số giá trị khác nhau của một field. Kết quả trả về trong value là distinct count estimate; doc_count vẫn chỉ là số document trong bucket. Tham số precision_threshold điều chỉnh độ chính xác mong muốn và chi phí bộ nhớ, mặc định là **3.000**, tối đa **40.000**. Giá trị thấp hơn ngưỡng được kỳ vọng gần chính xác, nhưng không phải cam kết exact.

Hãy dùng Cardinality cho metric distinct count quy mô lớn khi chấp nhận sai số có kiểm soát. Dùng Terms để xem top bucket và Composite để duyệt key theo trang khi cần liệt kê toàn bộ. Khi đặt cardinality bên trong nhiều bucket, tăng threshold, xử lý missing hoặc đếm composite key, hãy kiểm tra chi phí và khả năng collision. Chọn cấu hình bằng benchmark trên dữ liệu đại diện và ghi rõ với người dùng dashboard rằng đây là một ước lượng.
