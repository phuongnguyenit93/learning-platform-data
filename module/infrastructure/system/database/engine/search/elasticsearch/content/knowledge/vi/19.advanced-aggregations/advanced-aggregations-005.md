# Top Hits, Top Metrics và lấy đại diện cho từng nhóm

**Chương:** Aggregation nâng cao  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Chọn document đại diện trong từng bucket aggregation bằng top_hits hoặc top_metrics; hiểu cách sort, tie-break, source filtering và chi phí fetch; kết hợp với terms, date_histogram và composite; phân biệt bucket aggregation với field collapse/inner hits; áp dụng vào catalog, đơn hàng và log vận hành qua REST API và Java/Spring Data Elasticsearch.

## 1. Bài toán: mỗi nhóm cần một document đại diện

Một catalog có hàng nghìn sản phẩm thuộc nhiều category. Trang tổng quan cần hiển thị:

- Mỗi category có bao nhiêu sản phẩm?
- Sản phẩm mới cập nhật nhất trong từng category là sản phẩm nào?
- Giá và rating của sản phẩm mới nhất là bao nhiêu?
- Có thể lấy ba sản phẩm tiêu biểu trong mỗi category không?

Một hệ thống vận hành có hàng triệu event theo service. Dashboard cần:

- Mỗi service có bao nhiêu event?
- Event mới nhất của từng service có trạng thái gì?
- Thời điểm cuối cùng service báo lỗi và latency tương ứng?

Ta có thể dùng terms aggregation để chia document thành bucket theo category hoặc service. Nhưng bucket aggregation mặc định chỉ trả key, document count và các sub-aggregation; nó không tự trả một document đầy đủ làm đại diện.

Elasticsearch có hai metric aggregation thường dùng cho nhu cầu này:

- **top_hits:** trả về các search hits đứng đầu trong từng bucket. Có thể lấy _source, highlight, sort nhiều trường, script fields và nhiều metadata giống Search API.
- **top_metrics:** lấy một số metric/doc-value fields từ document đứng đầu theo một sort field. Nhẹ hơn khi chỉ cần vài giá trị, không cần toàn bộ search hit.

Ngoài aggregation, Search API còn có **field collapse** để trả một hit đại diện cho mỗi giá trị field ngay ở danh sách hits cấp cao nhất. Đây là lựa chọn khác khi mục tiêu là kết quả search đã khử trùng theo nhóm thay vì cần bucket counts/metrics.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao cần top document trong từng bucket.
- Dùng top_hits để lấy document đầy đủ hoặc nhiều document đầu mỗi nhóm.
- Dùng top_metrics khi chỉ cần một số trường doc values từ document đứng đầu.
- Chọn sort field và tie-break để kết quả ổn định.
- Kết hợp top hits/metrics với terms, date histogram và composite aggregation.
- Sắp xếp bucket theo metric mà không nhầm thứ tự bucket với thứ tự hit trong bucket.
- Phân biệt aggregation với field collapse và inner hits.
- Kiểm soát số bucket, số hit, source payload và chi phí fetch.
- Tích hợp query/response vào Java và Spring Data Elasticsearch.

## 2. Nhìn tổng thể: bucket aggregation và document đại diện

Một bucket aggregation chia tập document đã match query thành các nhóm. Mỗi bucket có thể chứa:

- key: giá trị đại diện cho nhóm.
- doc_count: số document thuộc nhóm.
- Sub-aggregation: metric hoặc bucket con.

Để lấy document đại diện, đặt top_hits hoặc top_metrics bên trong bucket:

~~~mermaid
flowchart TD
    A["Query chọn tập document"] --> B["Bucket aggregation: terms/date_histogram"]
    B --> C["Bucket category A"]
    B --> D["Bucket category B"]
    B --> E["Bucket category C"]
    C --> F["top_hits hoặc top_metrics"]
    D --> G["top_hits hoặc top_metrics"]
    E --> H["top_hits hoặc top_metrics"]
    F --> I["Document/metrics đại diện"]
    G --> I
    H --> I
~~~

Ví dụ cấu trúc:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "representative": {
          "top_hits": {
            "size": 1
          }
        }
      }
    }
  }
}
~~~

Trong ví dụ, mỗi category có một bucket và mỗi bucket trả một hit đứng đầu. Sort mặc định của top hits là theo score giảm dần; nếu mục tiêu là document mới nhất, cần khai báo sort theo timestamp.

**Phân biệt hai cấp sort:**

- Sort của bucket aggregation quyết định bucket nào đứng trước bucket nào.
- Sort bên trong top_hits quyết định document nào đứng đầu trong từng bucket.

Hai thứ tự này độc lập. Muốn category có doanh thu cao đứng trước và trong mỗi category lấy sản phẩm mới nhất, cần cấu hình cả hai phần.

## 3. Chuẩn bị dữ liệu lab

Tạo index catalog có category, brand, SKU, thời điểm cập nhật, giá và rating:

~~~http
PUT /products-top-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "updated_at": {
        "type": "date"
      },
      "price": {
        "type": "double"
      },
      "rating": {
        "type": "float"
      },
      "stock": {
        "type": "integer"
      }
    }
  }
}
~~~

Nạp dữ liệu:

~~~http
POST /products-top-lab/_bulk
{"index":{"_id":"p-101"}}
{"sku":"SKU-101","name":"Laptop Pro 14","category":"laptop","brand":"Acme","status":"active","updated_at":"2026-11-20T10:00:00Z","price":1899.0,"rating":4.8,"stock":12}
{"index":{"_id":"p-102"}}
{"sku":"SKU-102","name":"Laptop Air 13","category":"laptop","brand":"North","status":"active","updated_at":"2026-11-22T09:00:00Z","price":1299.0,"rating":4.6,"stock":20}
{"index":{"_id":"p-103"}}
{"sku":"SKU-103","name":"Laptop Work 15","category":"laptop","brand":"Acme","status":"draft","updated_at":"2026-11-22T09:00:00Z","price":1599.0,"rating":4.7,"stock":0}
{"index":{"_id":"p-201"}}
{"sku":"SKU-201","name":"Monitor Ultra 27","category":"monitor","brand":"North","status":"active","updated_at":"2026-11-21T08:00:00Z","price":499.0,"rating":4.5,"stock":8}
{"index":{"_id":"p-202"}}
{"sku":"SKU-202","name":"Monitor Office 24","category":"monitor","brand":"Acme","status":"active","updated_at":"2026-11-23T12:00:00Z","price":199.0,"rating":4.2,"stock":35}
{"index":{"_id":"p-301"}}
{"sku":"SKU-301","name":"Keyboard Mechanical","category":"keyboard","brand":"North","status":"active","updated_at":"2026-11-19T07:00:00Z","price":129.0,"rating":4.9,"stock":15}
~~~

Kiểm tra Bulk response, sau đó refresh:

~~~http
POST /products-top-lab/_refresh
GET /products-top-lab/_count
~~~

Kỳ vọng sáu document nếu mọi item Bulk thành công.

## 4. Top Hits: lấy search hit đầy đủ trong từng bucket

top_hits là metric aggregation trả về một tập search hits trong từng bucket. Nó phù hợp khi ứng dụng cần nhiều thông tin của document:

- _source hoặc một phần _source.
- Sort theo nhiều field.
- Highlight.
- Stored fields, doc value fields, script fields.
- Metadata của hit như score hoặc version khi được yêu cầu.

### 4.1. Lấy document mới nhất trong mỗi category

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": {
                  "order": "desc"
                }
              },
              {
                "sku": {
                  "order": "asc"
                }
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "brand",
                "updated_at",
                "price",
                "rating"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

Giải thích:

- size: 0 ở cấp Search API không trả hits toàn cục; aggregation vẫn trả kết quả.
- terms tạo bucket theo category.
- top_hits.size: 1 lấy một hit trong mỗi category.
- sort.updated_at desc ưu tiên document mới cập nhật.
- sku asc làm tie-break khi hai document có cùng timestamp.
- _source.includes giảm payload bằng cách chỉ trả các field cần cho card.

Trong dữ liệu lab:

- Category laptop có hai document active/draft; nếu không filter status, p-102 và p-103 cùng timestamp nên SKU quyết định tie-break.
- Category monitor chọn p-202 vì thời điểm cập nhật mới hơn.
- Category keyboard chỉ có p-301.

Nếu nghiệp vụ chỉ hiển thị sản phẩm đang bán, thêm query filter status=active ở cấp request. Không dùng sort để thay cho filter trạng thái.

### 4.2. Lấy nhiều document đầu trong mỗi nhóm

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "top_products": {
          "top_hits": {
            "size": 3,
            "sort": [
              {
                "rating": {
                  "order": "desc"
                }
              },
              {
                "sku": {
                  "order": "asc"
                }
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "rating",
                "price"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

Mỗi category trả tối đa ba sản phẩm theo rating giảm dần. Đây là top 3 **trong từng bucket**, không phải top 3 toàn index.

### 4.3. Lọc document trước khi lấy top hit

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "range": {
            "stock": {
              "gt": 0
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
        "latest_available": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "updated_at",
                "stock"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

Query filter chọn tập document hợp lệ trước khi aggregation chạy. Mọi bucket và top hit đều được tính trên tập document đã lọc. Đây là cách đặt điều kiện nghiệp vụ như trạng thái, tenant hoặc quyền truy cập ở server.

### 4.4. Top hits theo score

Nếu không khai báo sort, top hits mặc định xếp theo _score giảm dần. Có thể khai báo rõ:

~~~json
{
  "top_hits": {
    "size": 2,
    "sort": [
      {
        "_score": {
          "order": "desc"
        }
      }
    ]
  }
}
~~~

Khi sort theo field như timestamp hoặc price, Elasticsearch không cần dùng relevance score làm thứ tự chính. Nếu muốn giữ score để hiển thị/điều tra khi sort theo field, cân nhắc track_scores: true và kiểm tra chi phí.

### 4.5. Highlight trong top hits

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "laptop"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "matching_examples": {
          "top_hits": {
            "size": 2,
            "highlight": {
              "fields": {
                "name": {}
              }
            },
            "_source": {
              "includes": ["sku", "name", "category"]
            }
          }
        }
      }
    }
  }
}
~~~

Query match chọn document có tên phù hợp. Top hits trả một số ví dụ và highlight phần văn bản khớp. Highlight chỉ có ý nghĩa trên field hỗ trợ phù hợp và phụ thuộc analyzer/query; không phải bằng chứng rằng toàn bộ document liên quan.

## 5. Top Metrics: chỉ lấy vài trường từ document đứng đầu

top_metrics phù hợp khi cần giá trị của một hoặc một vài field trong document đứng đầu theo sort, không cần toàn bộ search hit.

Ví dụ:

- Giá và rating của sản phẩm mới cập nhật nhất.
- Trạng thái và latency của event mới nhất.
- Giá trị counter tại lần ghi gần nhất.
- Một vài doc-value fields từ document mới nhất trong mỗi service.

### 5.1. Cú pháp cơ bản

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product_metrics": {
          "top_metrics": {
            "metrics": {
              "field": "price"
            },
            "sort": {
              "updated_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

Ở mỗi category, Elasticsearch chọn document có updated_at lớn nhất rồi trả metric price từ document đó.

### 5.2. Lấy nhiều metric fields

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product_metrics": {
          "top_metrics": {
            "metrics": [
              {
                "field": "price"
              },
              {
                "field": "rating"
              },
              {
                "field": "stock"
              }
            ],
            "sort": {
              "updated_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

Một sort xác định document đứng đầu; các metric fields lấy giá trị từ document đó. Chúng không phải ba phép tính độc lập trên toàn bucket.

### 5.3. Giới hạn size và sort

top_metrics được tối ưu cho một số lượng rất nhỏ các document đứng đầu:

- Mặc định size là 1.
- Có thể yêu cầu nhiều top metric entries bằng size, nhưng giới hạn tối đa nhỏ (hiện thường tối đa 10; kiểm tra phiên bản Elasticsearch đang chạy).
- Chỉ hỗ trợ một sort value/field trong cấu hình top metrics; nếu cần sort nhiều field để tie-break, dùng top_hits.
- Nếu nhiều document có cùng sort value, thứ tự giữa chúng không được đảm bảo. Hãy dùng sort field có giá trị duy nhất nếu cần kết quả xác định, hoặc chọn top_hits để khai báo nhiều trường sort.

Ví dụ khai báo hai entries:

~~~json
{
  "top_metrics": {
    "metrics": {
      "field": "price"
    },
    "sort": {
      "updated_at": "desc"
    },
    "size": 2
  }
}
~~~

Nếu hai sản phẩm có cùng updated_at, top metrics có thể chọn một trong hai theo cách không xác định. Đừng dùng kết quả này để quyết định SKU thắng khi timestamp trùng; dùng top_hits với sort thêm SKU.

### 5.4. Sort field và metric fields phải phù hợp mapping

Top metrics đọc giá trị từ doc values. Các field keyword, numeric và date thường có doc values mặc định; text field thường không có doc values.

Không chọn name kiểu text làm sort field hoặc metric field nếu mapping không hỗ trợ. Nếu cần sort theo tên, dùng multi-field keyword như name.raw. Nếu cần trả toàn bộ nội dung text, dùng top hits với _source.

### 5.5. Response top metrics

Response rút gọn có dạng:

~~~json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "monitor",
          "doc_count": 2,
          "latest_product_metrics": {
            "top": [
              {
                "sort": [
                  1795435200000
                ],
                "metrics": {
                  "price": 199.0,
                  "rating": 4.2,
                  "stock": 35
                }
              }
            ]
          }
        }
      ]
    }
  }
}
~~~

Số liệu chỉ minh họa cấu trúc. Phần top chứa danh sách kết quả; sort chứa giá trị sort đã chọn và metrics chứa các field yêu cầu. Response không có _source, _id hay toàn bộ hit như top_hits; nếu UI cần ID/tên document, hãy thêm field phù hợp vào metrics nếu mapping cho phép hoặc chọn top_hits.

## 6. Chọn Top Hits hay Top Metrics?

| Nhu cầu | Nên dùng | Lý do |
|---|---|---|
| Trả card sản phẩm có tên, SKU, ảnh URL, giá | top_hits | Cần document fields và source |
| Chỉ cần giá của sản phẩm mới nhất | top_metrics | Chỉ lấy doc-value metric |
| Lấy ba document mới nhất mỗi nhóm | top_hits hoặc top_metrics.size | Chọn theo mức thông tin cần trả |
| Sort theo timestamp rồi SKU để ổn định | top_hits | Hỗ trợ nhiều sort fields |
| Highlight nội dung khớp | top_hits | Có Search hit features |
| Lấy một số numeric/date/keyword fields từ top document | top_metrics | Nhẹ hơn khi không cần full hit |
| Cần _source, _id, _score, highlight | top_hits | Trả regular search hits |
| Cần sort theo relevance score | top_hits | Top metrics hướng tới sort theo field |

Quy tắc thực tế:

1. Nếu cần document đầy đủ hoặc tính năng Search API, dùng top_hits.
2. Nếu chỉ cần một vài field có doc values từ document đứng đầu, cân nhắc top_metrics.
3. Nếu cần tie-break nhiều field, ưu tiên top_hits.
4. Nếu cần danh sách lớn hoặc phân trang document trong nhóm, thiết kế query riêng; đừng tăng top hits vô hạn.

## 7. Sắp xếp bucket khác với sắp xếp top document

Giả sử cần:

- Category có tổng doanh thu cao nhất đứng trước.
- Trong mỗi category, lấy sản phẩm cập nhật mới nhất.

Ta cần hai cấu hình độc lập:

1. Sub-aggregation sum tính doanh thu; terms.order sắp xếp bucket theo metric.
2. top_hits.sort sắp xếp document trong từng bucket theo updated_at.

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "category_revenue": "desc"
        }
      },
      "aggs": {
        "category_revenue": {
          "sum": {
            "field": "price"
          }
        },
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

Trong ví dụ, category_revenue là tổng giá các document trong category, không nhất thiết là doanh thu thực tế nếu domain chưa có quantity/order amount. Trong sản phẩm thật, dùng metric phản ánh đúng doanh thu, ví dụ sum(total_amount) trên order documents.

### 7.1. Bucket order không tự sort theo top hit

Không thể giả định category có sản phẩm mới nhất sẽ tự đứng đầu chỉ vì sub-aggregation top_hits sort theo timestamp. top_hits.sort chỉ quyết định document đại diện bên trong bucket.

Nếu muốn sắp xếp bucket theo timestamp mới nhất, tạo metric max(updated_at) rồi dùng metric đó trong terms.order:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "latest_update": "desc"
        }
      },
      "aggs": {
        "latest_update": {
          "max": {
            "field": "updated_at"
          }
        },
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ]
          }
        }
      }
    }
  }
}
~~~

Đối với distributed terms aggregation, ordering theo một số metric như max descending hoặc min ascending có đặc tính an toàn hơn các kiểu order khác; tuy nhiên vẫn cần hiểu shard candidate selection và kiểm tra kết quả ở dữ liệu phân tán. Không tùy tiện sort terms theo sub-aggregation bất kỳ rồi giả định top buckets toàn cục luôn chính xác.

### 7.2. Bucket sort là bước sau khi bucket đã được chọn

bucket_sort pipeline aggregation có thể sắp xếp, giới hạn hoặc phân trang các bucket mà parent aggregation đã trả. Nó không thể phục hồi những bucket đã bị parent terms loại khỏi tập candidate do size hoặc shard candidate selection.

Khi cần duyệt tất cả nhóm, cân nhắc composite aggregation thay vì đặt terms.size cực lớn.

## 8. Kết hợp với date histogram

Có thể lấy event mới nhất trong từng khoảng thời gian:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "by_hour": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h",
        "time_zone": "UTC"
      },
      "aggs": {
        "latest_event": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "@timestamp": "desc"
              },
              {
                "event_id": "asc"
              }
            ],
            "_source": {
              "includes": ["event_id", "service", "level", "message", "@timestamp"]
            }
          }
        },
        "latest_event_time": {
          "max": {
            "field": "@timestamp"
          }
        }
      }
    }
  }
}
~~~

Mỗi bucket giờ có số event, event mới nhất và thời điểm cuối cùng. Nếu cần báo cáo theo ngày địa phương, chọn calendar interval và timezone phù hợp; khi DST đổi, ngày có thể 23/25 giờ như bài date histogram.

### 8.1. Top hit trong từng ngày và từng category

Aggregation có thể lồng nhiều cấp:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "latest_order": {
              "top_hits": {
                "size": 1,
                "sort": [
                  {
                    "created_at": "desc"
                  },
                  {
                    "order_id": "asc"
                  }
                ],
                "_source": {
                  "includes": ["order_id", "customer_id", "total_amount", "created_at"]
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Kết quả là một document đại diện cho mỗi cặp ngày/category. Số bucket có thể tăng nhanh theo số ngày và số category; cần giới hạn range và kích thước bucket.

## 9. Composite aggregation: phân trang qua nhiều nhóm

terms aggregation thường trả top bucket theo document count và có giới hạn size. Nếu cần duyệt toàn bộ giá trị category/service theo từng trang, dùng composite aggregation với after_key.

Ví dụ:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

Response có thể chứa:

~~~json
{
  "aggregations": {
    "category_brand": {
      "after_key": {
        "category": "laptop",
        "brand": "North"
      },
      "buckets": [
        {
          "key": {
            "category": "keyboard",
            "brand": "North"
          },
          "doc_count": 1
        },
        {
          "key": {
            "category": "laptop",
            "brand": "Acme"
          },
          "doc_count": 2
        }
      ]
    }
  }
}
~~~

Các key và after_key trên chỉ minh họa. Để lấy trang tiếp theo, gửi đúng giá trị after_key Elasticsearch trả về:

~~~json
{
  "composite": {
    "size": 2,
    "after": {
      "category": "laptop",
      "brand": "North"
    },
    "sources": [
      {
        "category": {
          "terms": {
            "field": "category"
          }
        }
      },
      {
        "brand": {
          "terms": {
            "field": "brand"
          }
        }
      }
    ]
  }
}
~~~

Không tự dựng after bằng cách lấy key cuối cùng nếu API đã trả after_key; dùng giá trị server cung cấp để tiếp tục đúng thứ tự composite.

Composite aggregation hữu ích cho việc export/scan nhóm lớn. Nó không thay thế mọi kiểu aggregation và việc phân trang nhiều trang trên index thay đổi liên tục cần có chiến lược nhất quán dữ liệu phù hợp.

## 10. Field collapse: một hit cho mỗi giá trị field

Nếu mục tiêu là trả search hits đã gom một hit đại diện cho mỗi giá trị field, có thể dùng **collapse** ở cấp Search API:

~~~http
POST /products-top-lab/_search
{
  "query": {
    "match": {
      "name": "laptop monitor"
    }
  },
  "collapse": {
    "field": "brand"
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "updated_at": "desc"
    }
  ],
  "size": 10
}
~~~

Search response trả một hit đại diện cho mỗi giá trị brand theo thứ tự sort của query. Collapse field phải là field phù hợp cho grouping, thường là keyword hoặc numeric có doc values và giá trị đơn (single-valued).

### 10.1. Collapse khác terms + top_hits

| Tiêu chí | Terms + top_hits | Field collapse |
|---|---|---|
| Kết quả chính | Bucket aggregation | Search hits |
| Có doc_count cho từng nhóm | Có | Không trực tiếp trong hits |
| Có sub-aggregation theo nhóm | Có | Không theo cùng mô hình bucket |
| Sort document đại diện | Trong top_hits | Sort của Search API |
| Trả một hit mỗi nhóm | Có thể | Có |
| Lấy thêm hit trong nhóm | Tăng top_hits size | inner_hits |
| Dùng khi | Dashboard, facet, group metrics | Search results cần khử trùng theo field |

Aggregations được tính trên tập document match query, không tự chuyển thành bucket của collapse. Collapse chỉ thay đổi danh sách hits trả về; không coi nó là thay thế cho terms aggregation khi cần group counts hoặc sub-aggregations.

### 10.2. Lấy thêm kết quả trong mỗi nhóm bằng inner_hits

~~~http
POST /products-top-lab/_search
{
  "query": {
    "match": {
      "name": "laptop"
    }
  },
  "collapse": {
    "field": "brand",
    "inner_hits": {
      "name": "other_products",
      "size": 2,
      "sort": [
        {
          "updated_at": "desc"
        }
      ]
    },
    "max_concurrent_group_searches": 4
  },
  "sort": [
    {
      "_score": "desc"
    }
  ],
  "size": 10
}
~~~

inner_hits yêu cầu thêm các truy vấn cho từng nhóm để lấy document bên trong; nếu số nhóm lớn và inner size lớn, chi phí có thể tăng đáng kể. max_concurrent_group_searches kiểm soát số group search chạy đồng thời, không làm mất chi phí tổng.

### 10.3. Collapse và pagination

Collapse hỗ trợ pagination hits với các giới hạn riêng. Nếu dùng search_after, sort phải theo cùng field collapse; không thể kết hợp search_after với inner_hits. Vì vậy, nếu cần vừa phân trang vừa lấy thêm document trong từng nhóm, hãy chọn composite aggregation hoặc một quy trình truy vấn nhiều bước phù hợp. Kiểm tra tài liệu/version trước khi thiết kế deep pagination.

Nếu cần phân trang toàn bộ group keys và lấy sub-aggregation theo từng nhóm, composite aggregation thường phù hợp hơn.

## 11. Top hits trong nested aggregation

Với dữ liệu nested, có thể gom theo một field nested và lấy nested document đại diện:

~~~http
POST /offers/_search
{
  "size": 0,
  "aggs": {
    "offer_documents": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller_id",
            "size": 20
          },
          "aggs": {
            "latest_offer": {
              "top_hits": {
                "size": 1,
                "sort": [
                  {
                    "offers.updated_at": "desc"
                  }
                ],
                "_source": {
                  "includes": [
                    "offers.seller_id",
                    "offers.price",
                    "offers.updated_at"
                  ]
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Ví dụ này giả định offers được mapping kiểu nested. Khi ở nested aggregation context, top hits đại diện cho nested documents và response có cấu trúc nested hit; không nhầm nó với root parent document. Nếu cần quay về parent, dùng reverse_nested phù hợp.

## 12. Tối ưu hiệu năng và payload

### 12.1. Số bucket nhân với số top hits

Giả sử:

- 500 category buckets.
- Mỗi bucket lấy 5 top hits.
- Mỗi hit trả 20 KB _source.

Payload lý thuyết có thể lên đến khoảng 50 MB chỉ riêng source hits (chưa tính metadata/JSON overhead). Nếu thêm nhiều tầng bucket, số hit có thể nhân lên theo từng cấp.

Hãy:

- Giảm số bucket bằng query filter và terms size phù hợp.
- Chỉ lấy số top hits cần hiển thị.
- Dùng _source.includes hoặc _source.excludes.
- Dùng top_metrics khi chỉ cần một vài doc-value fields.
- Tránh nhiều nested top_hits nếu không thực sự cần.
- Đo response bytes và latency trên dữ liệu gần production.

### 12.2. Top hits có fetch phase

top_hits trả search hits nên có chi phí thu thập document fields/source cho mỗi hit được chọn. Khi có hàng nghìn bucket và nhiều hit trong mỗi bucket, fetch phase có thể trở thành phần tốn kém.

top_metrics thường hiệu quả hơn khi chỉ cần doc values từ top document vì không phải trả toàn bộ hit và source. Tuy nhiên, hãy đo thực tế; mapping, số shard, bucket count và sort field đều ảnh hưởng.

### 12.3. Chỉ lấy fields cần thiết

Với top hits:

~~~json
{
  "top_hits": {
    "size": 1,
    "_source": {
      "includes": ["sku", "name", "price"]
    }
  }
}
~~~

Nếu field có doc values và không cần _source, cân nhắc docvalue_fields để lấy dữ liệu có cấu trúc. Không phải field nào cũng có doc values; text thường không có mặc định.

### 12.4. Chọn sort field có ý nghĩa

Sort theo date/numeric/keyword doc values thường phù hợp. Tránh sort theo field text không có keyword subfield. Nếu sort theo nhiều field, hãy thêm tie-breaker ổn định như SKU hoặc ID duy nhất.

Không dựa vào thứ tự ngẫu nhiên khi hai document bằng sort value. Kết quả có thể thay đổi giữa shard/refresh hoặc lần chạy.

### 12.5. Giới hạn bucket và composite

Terms aggregation có thể chỉ trả top buckets. Đừng tăng size lên hàng trăm nghìn mà không đánh giá memory/response. Khi cần duyệt nhiều bucket, dùng composite với after_key.

Pipeline bucket_sort chỉ sắp xếp các bucket parent đã tạo; nó không biến một terms agg giới hạn thành phép duyệt toàn bộ group.

### 12.6. Không dùng top hits để thay đổi query semantics

Top hits chỉ chọn các document đã thuộc bucket. Nó không:

- Tạo thêm document chưa match query.
- Thay filter bảo mật.
- Tự lọc status/availability.
- Thay thế ranking metric hoặc aggregation count.

Đặt query filter đúng ở cấp request hoặc filter aggregation trước khi chọn đại diện.

## 13. Java và Spring Data Elasticsearch

### 13.1. Entity và mapping

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.time.Instant;

@Document(indexName = "products-top-lab")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Date)
    private Instant updatedAt;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Float)
    private Float rating;

    // constructors/getters/setters omitted
}
~~~

Mapping thực tế phải bảo đảm category, brand, sku có kiểu keyword và field sort/metrics có doc values phù hợp. Kiểm tra mapping trên index thật thay vì chỉ dựa vào annotation.

### 13.2. Query DSL với top_hits

REST JSON là biểu diễn dễ kiểm tra nhất:

~~~json
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              { "updated_at": "desc" },
              { "sku": "asc" }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

Với Elasticsearch Java API Client, cấu trúc builder có thể tạo bucket aggregation và top hits sub-aggregation. Pseudocode:

~~~java
// PSEUDOCODE: tên builder và kiểu response phụ thuộc Java API Client version.
TopHitsAggregation latestHit = TopHitsAggregation.of(t -> t
    .size(1)
    .sort(List.of(
        SortOptions.of(o -> o.field(f -> f.field("updated_at").order(SortOrder.Desc))),
        SortOptions.of(o -> o.field(f -> f.field("sku").order(SortOrder.Asc)))
    ))
);

SearchRequest request = SearchRequest.of(s -> s
    .index("products-top-lab")
    .size(0)
    .aggregations("by_category", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(10))
        .aggregations("latest_product", Aggregation.of(x -> x.topHits(latestHit)))
    ))
);
~~~

Đây là pseudocode mô tả cấu trúc. Tên generated builder, cách tạo SortOptions, overload aggregations và cách đọc TopHitsAggregate có thể khác giữa các version. Kiểm tra dependency đang dùng và JSON request được serialize.

### 13.3. Top metrics trong Java

Pseudocode:

~~~java
// PSEUDOCODE: kiểm tra API builder cụ thể theo Java API Client version.
TopMetricsAggregation latestMetrics = TopMetricsAggregation.of(t -> t
    .metrics(List.of(
        TopMetricsValue.of(v -> v.field("price")),
        TopMetricsValue.of(v -> v.field("rating"))
    ))
    .sort(SortOptions.of(s -> s.field(f -> f
        .field("updated_at")
        .order(SortOrder.Desc)
    )))
);
~~~

Đoạn code chỉ minh họa ý tưởng: sort theo updated_at, lấy price và rating từ document đứng đầu. Các lớp/overload generated có thể khác; nếu builder API không thuận tiện, gửi REST JSON bằng Elasticsearch client/transport tương ứng.

### 13.4. Đọc aggregation response

Response aggregation là cấu trúc lồng nhau:

1. Lấy aggregation by_category.
2. Đọc danh sách buckets.
3. Với mỗi bucket, đọc key và doc_count.
4. Đọc top hits hoặc top metrics theo tên sub-aggregation.
5. Chuyển thành DTO rõ ràng cho controller/UI.

Pseudocode:

~~~java
// PSEUDOCODE: kiểu Aggregate/TopHitsAggregate thay đổi theo client version.
for (Bucket bucket : categoryBuckets) {
    String category = bucket.key();
    long count = bucket.docCount();
    ProductDocument representative = extractFirstTopHit(
        bucket.aggregations().get("latest_product")
    );
    result.add(new CategorySummary(category, count, representative));
}
~~~

Không serialize trực tiếp toàn bộ response Elasticsearch ra API public nếu UI chỉ cần một phần. Tạo DTO để kiểm soát payload và hợp đồng response.

### 13.5. Spring Data Elasticsearch

Spring Data Elasticsearch có ElasticsearchOperations, NativeQuery và aggregation abstractions. Việc tạo top hits/top metrics và parse bucket response phụ thuộc version Spring Data cùng Elasticsearch Java API Client.

Một cấu trúc service phù hợp:

- Repository/operations thực hiện query và aggregation.
- Query builder nhận filter, bucket size, top size và sort từ service đã validate.
- Response mapper trích top hit hoặc top metrics.
- DTO layer chỉ trả field cần thiết.

Không nhận tên field sort, index, kích thước bucket hoặc số top hits tùy ý từ client mà không allowlist/giới hạn.

## 14. Lab thực hành: top document trong mỗi nhóm

**Môi trường:** Elasticsearch development/staging có quyền tạo index và search. Dùng Kibana Dev Tools hoặc REST client. Chỉ sử dụng index lab.

### Bước 1 — Tạo và nạp dữ liệu

Chạy mapping và bulk data ở mục 3. Kiểm tra _count trả sáu document.

### Bước 2 — Lấy sản phẩm mới nhất mỗi category bằng top_hits

Chạy request ở mục 4.1. Kiểm tra:

- Có một bucket cho mỗi category.
- Mỗi bucket có tối đa một hit.
- Monitor trả p-202.
- Keyboard trả p-301.
- Laptop dùng updated_at và SKU để xác định document đứng đầu.

### Bước 3 — Thêm filter availability

Chạy request ở mục 4.3. Kiểm tra sản phẩm draft hoặc stock bằng 0 không được chọn làm đại diện.

### Bước 4 — Lấy giá/rating từ top_metrics

Chạy request ở mục 5.2. Đọc top, sort và metrics. So sánh document được chọn với top hit của cùng bucket.

### Bước 5 — Tạo tie để quan sát khác biệt

Hai sản phẩm p-102 và p-103 có cùng updated_at. Top hits có thể sắp xếp thêm SKU để tạo thứ tự xác định:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "laptops": {
      "filter": {
        "term": {
          "category": "laptop"
        }
      },
      "aggs": {
        "deterministic_top": {
          "top_hits": {
            "size": 2,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": ["sku", "updated_at", "status"]
          }
        }
      }
    }
  }
}
~~~

Nếu dùng top metrics sort chỉ theo updated_at, không có tie-break SKU; khi timestamp trùng, document đứng đầu không được bảo đảm. Đây là khác biệt cần ghi nhớ.

### Bước 6 — Sắp xếp category theo metric

Chạy ví dụ ở mục 7 để sort bucket theo tổng giá và đồng thời lấy sản phẩm mới nhất trong bucket. Quan sát rằng bucket order và top hit order là hai kết quả khác nhau.

### Bước 7 — Dùng composite để phân trang nhóm

Chạy composite aggregation ở mục 9 với size: 2. Sao chép chính xác after_key trả về vào request tiếp theo. Lặp đến khi response không còn after key/bucket tiếp theo.

### Bước 8 — Dọn index lab

~~~http
DELETE /products-top-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển sau khi xác nhận không còn dữ liệu cần giữ.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Top hit không phải document mới nhất | Quên sort theo timestamp | Khai báo sort rõ ràng |
| Hai lần chạy chọn document khác nhau | Nhiều document trùng sort value | Thêm tie-break duy nhất với top_hits |
| Bucket category đứng sai thứ tự mong muốn | Chỉ sort top hit, chưa sort bucket | Dùng metric sub-aggregation và terms.order |
| Response quá lớn | Nhiều bucket nhân với top_hits size và source lớn | Giảm bucket/top size, source filtering hoặc top_metrics |
| Không có tên/text trong top_metrics | Top metrics trả doc-value metrics, không trả full source | Dùng top_hits hoặc lưu field phù hợp |
| Top metrics chọn document không ổn định | Sort value trùng | Dùng sort field duy nhất hoặc top_hits multi-sort |
| Top hits chỉ trả một vài category | Terms aggregation size giới hạn số bucket | Tăng size có kiểm soát hoặc composite pagination |
| Bucket sort không thấy mọi nhóm | Parent terms đã loại bucket trước pipeline | Dùng composite nếu cần duyệt tất cả |
| Sản phẩm draft được chọn | Chưa filter status trước aggregation | Thêm bool filter |
| Collapse không có doc_count | Collapse trả hits, không phải bucket aggregation | Dùng terms + top_hits nếu cần counts |
| Inner hits làm query chậm | Mỗi group cần truy vấn bổ sung | Giảm group count/inner size và concurrency |
| Sort field text báo lỗi hoặc không đúng | Field không có doc values | Dùng keyword multi-field hoặc numeric/date |
| Nested top hit không phải parent doc | Đang ở nested aggregation context | Hiểu nested response hoặc dùng reverse_nested |

## 16. Checklist thiết kế

- [ ] Đã xác định cần full document hay chỉ vài doc-value fields?
- [ ] Dùng top_hits khi cần _source, highlight, score hoặc multi-field sort?
- [ ] Dùng top_metrics khi chỉ cần metric fields từ top document?
- [ ] Sort field có mapping phù hợp và có doc values?
- [ ] Có tie-break ổn định nếu cần kết quả xác định?
- [ ] Query filter đã loại document không hợp lệ trước aggregation?
- [ ] Đã phân biệt bucket order với document order trong bucket?
- [ ] Terms size có phù hợp số nhóm cần trả?
- [ ] Dùng composite nếu cần phân trang qua nhiều group?
- [ ] Có source filtering và giới hạn top hits size?
- [ ] Collapse có thực sự phù hợp hơn bucket aggregation?
- [ ] Inner hits có bị nhân chi phí theo số nhóm?
- [ ] Đã đo payload, latency và heap trên dữ liệu gần production?
- [ ] Java/Spring DTO chỉ expose các field cần thiết?

## 17. Câu hỏi tự kiểm tra

1. Vì sao terms aggregation không tự trả một document đại diện?
2. top_hits và top_metrics khác nhau ở dữ liệu trả về nào?
3. Khi nào top_metrics tiết kiệm tài nguyên hơn top_hits?
4. Vì sao top_metrics không phù hợp khi cần sort theo nhiều field?
5. Điều gì xảy ra nếu nhiều document có cùng sort value trong top_metrics?
6. Vì sao nên thêm SKU hoặc ID làm tie-break cho top_hits?
7. Sort bucket và sort top hit có tác dụng ở cấp nào?
8. Làm sao sort category theo tổng doanh thu nhưng lấy sản phẩm mới nhất trong mỗi category?
9. Vì sao bucket_sort không thể khôi phục bucket bị parent terms loại?
10. Khi nào composite aggregation phù hợp hơn terms aggregation?
11. Field collapse khác terms + top_hits như thế nào?
12. Collapse ảnh hưởng aggregation như thế nào?
13. inner_hits giúp gì và có chi phí gì?
14. Vì sao top_hits trong nested aggregation có thể trả nested hit thay vì root document?
15. Khi nào dùng _source filtering và khi nào cân nhắc docvalue_fields?
16. Vì sao không nên tăng top_hits size lớn trên hàng nghìn bucket?

### Bài tập tình huống

Một marketplace có 20 triệu listing, hàng nghìn category và hàng triệu seller. Trang landing cần một listing mới nhất mỗi category; trang tìm kiếm cần một hit mỗi seller; dashboard cần số listing và giá đại diện mới nhất theo category/seller.

Hãy thiết kế:

1. Mapping cho category, seller_id, listing_id, updated_at, price và status.
2. Terms + top_hits cho landing page.
3. Terms + top_metrics cho dashboard chỉ cần giá và timestamp.
4. Field collapse + inner_hits cho search result một hit mỗi seller.
5. Composite aggregation cho export toàn bộ category/seller group.
6. Sort tie-break và cách xử lý listing có timestamp trùng.
7. Filter status/tenant trước khi chọn đại diện.
8. Giới hạn bucket, top size, inner hits và source payload.
9. Kế hoạch benchmark latency/heap và kiểm tra response DTO Java/Spring.

Giải thích vì sao một truy vấn duy nhất với hàng nghìn bucket và nhiều top hits có thể không phù hợp cho mọi màn hình.

## 18. Tài liệu tham khảo

- [Top hits aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-hits-aggregation) — lấy search hits đứng đầu trong mỗi bucket.
- [Top metrics aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-metrics) — lấy doc-value metrics từ document đứng đầu.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation) — tạo bucket theo giá trị và sắp xếp bucket.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation) — phân trang qua nhiều bucket bằng after_key.
- [Collapse search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results) — một hit đại diện cho mỗi giá trị field và inner_hits.
- [Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values) — cấu trúc truy cập field cho sort/aggregation.

**Tiêu chí hoàn thành:** Người học chọn đúng top_hits khi cần document/hit đầy đủ và top_metrics khi chỉ cần một số doc-value fields; thiết kế được sort/tie-break ổn định; kết hợp đại diện với terms/date_histogram/composite; phân biệt bucket aggregation và field collapse; đồng thời kiểm soát số bucket, source payload và chi phí inner hits trong REST API và Java/Spring Data Elasticsearch.
