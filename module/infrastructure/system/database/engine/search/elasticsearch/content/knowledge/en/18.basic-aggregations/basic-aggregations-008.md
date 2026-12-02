# Filter, Filters, Global và Missing aggregation

## 1. Bối cảnh và mục tiêu

Khi xây trang tìm kiếm hoặc dashboard, ứng dụng thường cần thống kê số document theo điều kiện: bao nhiêu sản phẩm còn hàng, bao nhiêu sản phẩm hết hàng, có bao nhiêu mặt hàng thuộc từng nhóm trạng thái, hoặc bao nhiêu document chưa có thương hiệu. Đôi khi người dùng đang tìm một cụm từ cụ thể nhưng dashboard vẫn cần một con số tổng quan trên toàn bộ index, không bị giới hạn bởi cụm từ đó.

Elasticsearch cung cấp bốn bucket aggregation hữu ích cho các trường hợp này:

- **Filter aggregation:** tạo một bucket chứa các document thỏa một query/filter duy nhất; có thể đặt metric hoặc bucket aggregation con bên trong.
- **Filters aggregation:** tạo nhiều bucket theo nhiều điều kiện độc lập, có thể đặt tên cho từng bucket và gom document không khớp điều kiện nào vào bucket **other**.
- **Global aggregation:** tạo bucket ở phạm vi toàn bộ document trong search context của index, bỏ qua query ở cấp search request.
- **Missing aggregation:** tạo bucket chứa document không có giá trị được index cho một field cụ thể.

Các aggregation này đều thuộc nhóm **bucket aggregation**. Chúng phân nhóm document và trả về `doc_count`; nếu cần tính trung bình, tổng, min/max hoặc phân phối giá trị, có thể đặt metric aggregation làm aggregation con.

Bài thuộc chương **Aggregation cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Dùng `filter` để thống kê một tập con của kết quả query.
2. Dùng `filters` để tạo nhiều bucket có tên theo các điều kiện khác nhau.
3. Hiểu document có thể xuất hiện trong nhiều bucket khi các filter chồng lấn.
4. Dùng `other_bucket` để gom document không khớp filter nào.
5. Dùng `global` để thống kê trên phạm vi bỏ qua top-level query, rồi lọc lại trong aggregation con khi cần.
6. Dùng `missing` để kiểm tra document không có giá trị được index cho một field.
7. Phân biệt field bị thiếu, `null`, empty array và empty string theo mapping/analyzer.
8. Kết hợp bucket aggregation với metric aggregation và kiểm thử response qua REST API.

> **Phạm vi:** Ví dụ dùng Elasticsearch Query DSL và Kibana Dev Tools Console. Các tên index và document trong lab là dữ liệu giả lập. `doc_count` đếm document trong bucket, không phải số lần xuất hiện của một term trong nội dung.

## 2. Nền tảng: bucket aggregation và query scope

### 2.1. Aggregation không thay đổi tập hit trả về

Một search request có thể trả cả hits và aggregations:

~~~http
GET /products/_search
{
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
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
~~~

- `query` chọn document phù hợp cho hits.
- `size` điều khiển số hit trả về, không điều khiển số document được aggregation xét.
- `aggs` tính thống kê trên tập document mà query chọn.
- `doc_count` của bucket cho biết có bao nhiêu document rơi vào bucket đó.

Nếu mục tiêu chỉ là dashboard thống kê, có thể đặt `"size": 0` để không trả hits, giảm payload:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

`size: 0` không có nghĩa aggregation chỉ xét 0 document. Nó chỉ tắt phần hits trong response; aggregation vẫn chạy trên tập document được xác định bởi query.

### 2.2. Top-level query xác định phạm vi mặc định của aggregation

Với các aggregation thông thường như `filter`, `filters`, `missing`, `terms` hoặc `avg`, Elasticsearch chạy aggregation trên tập document đã qua top-level query.

Ví dụ:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    }
  }
}
~~~

`missing_brand.doc_count` chỉ đếm sản phẩm đang hoạt động mà không có giá trị được index trong field `brand`. Sản phẩm không hoạt động đã bị top-level query loại khỏi phạm vi aggregation.

Đây là quy tắc quan trọng để đọc dashboard: aggregation thông thường không tự chạy trên toàn index nếu search request có query giới hạn tập document.

### 2.3. Bucket aggregation và metric aggregation

Bucket aggregation phân document vào các nhóm. Metric aggregation tính toán trên document thuộc bucket:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "active_products": {
      "filter": {
        "term": {
          "is_active": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

`active_products.doc_count` là số sản phẩm hoạt động; `active_products.average_price.value` là giá trung bình của những document trong bucket đó có giá trị số hợp lệ ở field `price_vnd`.

Metric con không tạo thêm bucket. Nó tổng hợp các document mà bucket cha đã chọn. Có thể lồng nhiều cấp aggregation khi cần phân tích theo nhóm rồi tính chỉ số trong từng nhóm.

## 3. `filter` aggregation: một bucket theo một điều kiện

### 3.1. Cú pháp cơ bản

`filter` aggregation tạo một bucket đơn, chỉ chứa document thỏa query được khai báo:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      }
    }
  }
}
~~~

Response rút gọn:

~~~json
{
  "aggregations": {
    "in_stock": {
      "doc_count": 42
    }
  }
}
~~~

Bucket `in_stock` có `doc_count` bằng 42, nghĩa là có 42 document thuộc phạm vi aggregation ban đầu và thỏa điều kiện `in_stock=true`.

### 3.2. Filter aggregation kết hợp với top-level query

Giả sử top-level query giới hạn sản phẩm theo từ khóa `coffee grinder`, còn aggregation chỉ đếm sản phẩm còn hàng:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "matching_in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      }
    }
  }
}
~~~

Phạm vi của bucket là giao giữa hai điều kiện:

\[
\text{bucket} = \text{top-level query} \cap \text{filter aggregation}
\]

Nói cách khác, document phải vừa khớp `coffee grinder`, vừa có `in_stock=true`.

Nếu muốn lấy sản phẩm còn hàng trong toàn bộ index bất kể title, không thể chỉ bỏ điều kiện trong filter con mà vẫn giữ query top-level; cần cân nhắc `global` aggregation ở phần sau.

### 3.3. Đặt metric aggregation bên trong filter bucket

Ví dụ tính số sản phẩm còn hàng và giá trung bình:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "price_range": {
          "stats": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Response có cấu trúc:

~~~json
{
  "aggregations": {
    "in_stock": {
      "doc_count": 42,
      "average_price": {
        "value": 1250000.0
      },
      "price_range": {
        "count": 42,
        "min": 250000.0,
        "max": 4800000.0,
        "avg": 1250000.0,
        "sum": 52500000.0
      }
    }
  }
}
~~~

Các con số response chỉ minh họa. Trong dữ liệu thật, `avg` và `stats` chỉ tính các document có giá trị phù hợp với field số; document thiếu `price_vnd` vẫn có thể nằm trong `doc_count` của bucket nhưng không đóng góp vào metric `avg`.

### 3.4. Khi nào dùng `filter`?

Dùng `filter` khi cần một nhóm con duy nhất, chẳng hạn:

- Đếm sản phẩm còn hàng trong kết quả tìm kiếm.
- Tính doanh thu trung bình trên đơn hàng đã thanh toán.
- Đếm tài liệu đang hoạt động trong một danh mục.
- Tính metric trên nhóm thỏa điều kiện nghiệp vụ bổ sung.

Nếu cần nhiều nhóm điều kiện song song, `filters` aggregation thường gọn hơn việc tạo nhiều `filter` aggregation riêng.

## 4. `filters` aggregation: nhiều bucket theo nhiều điều kiện

### 4.1. Named filters

`filters` aggregation nhận một tập query/filter và tạo một bucket cho mỗi điều kiện. Có thể dùng object có tên để response dễ đọc:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          },
          "premium": {
            "term": {
              "brand_tier": "premium"
            }
          }
        }
      }
    }
  }
}
~~~

Response rút gọn:

~~~json
{
  "aggregations": {
    "availability": {
      "buckets": {
        "in_stock": {
          "doc_count": 42
        },
        "out_of_stock": {
          "doc_count": 8
        },
        "premium": {
          "doc_count": 15
        }
      }
    }
  }
}
~~~

Tên bucket là key do bạn đặt trong request. Chúng xuất hiện trong response để client có thể ánh xạ vào label như “Còn hàng”, “Hết hàng” hoặc “Cao cấp”.

### 4.2. Các bucket có thể chồng lấn

Mỗi filter được đánh giá độc lập trên tập document đầu vào. Một document có thể thỏa nhiều filter và xuất hiện trong nhiều bucket.

Ví dụ, một sản phẩm premium đang còn hàng sẽ được đếm trong cả `in_stock` và `premium`. Vì vậy:

- Không giả định tổng `doc_count` các bucket bằng số document đầu vào.
- Không cộng các bucket để tính tổng unique document nếu filter có thể chồng lấn.
- Nếu cần nhóm loại trừ lẫn nhau, hãy thiết kế điều kiện rõ ràng, ví dụ `premium` và `standard` phải là hai giá trị khác nhau của cùng field.

Đây là khác biệt quan trọng giữa `filters` aggregation và một phép chia nhóm loại trừ lẫn nhau.

### 4.3. `other_bucket` gom document không khớp filter nào

Có thể bật `other_bucket` để tạo bucket bổ sung cho document không thỏa bất kỳ filter đã khai báo:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        },
        "other_bucket": true,
        "other_bucket_key": "unclassified"
      }
    }
  }
}
~~~

`unclassified` sẽ chứa document không match `in_stock=true` cũng không match `in_stock=false`, ví dụ document thiếu field `in_stock` hoặc có giá trị khác. Nó không phải bucket “không có category” trừ khi các filter được thiết kế xoay quanh category.

`other_bucket` mặc định tắt. `other_bucket_key` cho phép đặt tên bucket bổ sung; nếu không đặt, Elasticsearch dùng tên mặc định là `other`.

### 4.4. Dạng mảng filter không đặt tên

`filters` aggregation cũng có thể nhận mảng filter:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_groups": {
      "filters": {
        "filters": [
          {
            "range": {
              "price_vnd": {
                "lt": 500000
              }
            }
          },
          {
            "range": {
              "price_vnd": {
                "gte": 500000,
                "lt": 2000000
              }
            }
          },
          {
            "range": {
              "price_vnd": {
                "gte": 2000000
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Với dạng mảng, response dùng tên bucket dạng vị trí như `0`, `1`, `2` thay vì nhãn nghiệp vụ. Nếu API cần trả nhãn dễ hiểu, named filters thường thuận tiện hơn.

### 4.5. `filters` có thể chứa sub-aggregations

Mỗi bucket có thể tính metric riêng. Ví dụ:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Trong response, mỗi bucket có `doc_count` và `average_price`. Ví dụ này hữu ích khi dashboard cần so sánh giá trung bình giữa nhóm còn hàng và hết hàng.


## 5. `global` aggregation: bỏ qua top-level query

### 5.1. Phạm vi của global bucket

`global` aggregation tạo một bucket chứa tất cả document trong phạm vi index được search request nhắm tới, không áp dụng top-level query của request đó. Vì vậy, hits và global aggregation có thể đếm hai tập document khác nhau:

- `hits` vẫn tuân theo query.
- Bucket `global` bỏ qua query đó và bắt đầu từ phạm vi document của index/search context.
- Các aggregation con bên trong global bucket có thể lọc lại tập document theo điều kiện cần thống kê.

Ví dụ, người dùng đang tìm “coffee grinder”, nhưng dashboard muốn so sánh số sản phẩm đang hoạt động trên toàn bộ index:

~~~http
GET /products/_search
{
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "active_products": {
          "filter": {
            "term": {
              "is_active": true
            }
          }
        }
      }
    }
  }
}
~~~

Trong response:

- `hits.total` đếm document khớp “coffee grinder”.
- `aggregations.all_products.doc_count` đếm toàn bộ document trong phạm vi global.
- `aggregations.all_products.active_products.doc_count` đếm toàn bộ sản phẩm hoạt động, kể cả sản phẩm không khớp từ khóa “coffee grinder”.

Đây là cách dùng hữu ích khi cùng một trang vừa hiển thị kết quả search, vừa có widget thống kê tổng quan rộng hơn.

### 5.2. Global không tự giữ lại filter của query

Giả sử top-level query có cả từ khóa và điều kiện tenant:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

Một global aggregation bỏ qua toàn bộ top-level query, bao gồm các filter trong bool query. Nếu cần thống kê trong tenant hiện tại hoặc chỉ tính sản phẩm đang hoạt động, phải đặt lại các điều kiện này trong aggregation con:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "tenant_products": {
          "filter": {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
          "aggs": {
            "active_products": {
              "filter": {
                "term": {
                  "is_active": true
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

Nếu dùng multi-tenant, không được dựa vào top-level tenant filter để bảo vệ global aggregation: global bỏ qua filter đó. Backend phải tái áp dụng tenant/ACL scope trong aggregation con, hoặc không cung cấp global aggregation cho request đó. Đây là yêu cầu bảo mật quan trọng.

### 5.3. Global chỉ dùng ở cấp aggregation gốc

`global` aggregation là bucket cấp cao nhất và chỉ có thể được khai báo ở cấp root của `aggs`. Không đặt `global` bên trong một bucket như `filter`, `filters` hoặc `terms`.

Cấu trúc hợp lệ:

~~~json
{
  "aggs": {
    "all_documents": {
      "global": {},
      "aggs": {
        "active_only": {
          "filter": {
            "term": {
              "is_active": true
            }
          }
        }
      }
    }
  }
}
~~~

Nếu đã có một bucket cha và muốn tính trên tập document khác, hãy xem lại cấu trúc aggregation hoặc tách thành một aggregation root độc lập; `global` không phải cách thoát khỏi bucket cha ở mọi cấp.

### 5.4. Khi nào dùng global?

- Hiển thị số lượng toàn bộ catalog cạnh kết quả search bị giới hạn bởi query.
- So sánh số hit của query hiện tại với tổng document toàn index.
- Tính baseline toàn bộ index rồi đặt các bucket filter bên trong để so sánh.
- Dashboard cần chỉ số toàn cục nhưng vẫn trả hits theo từ khóa.

Không dùng global một cách tùy tiện. Vì nó bỏ qua top-level query, aggregation có thể đọc nhiều document hơn và có thể bỏ qua các filter nghiệp vụ nếu không được áp dụng lại. Đặc biệt, phải xem xét tenant/ACL trước khi trả số liệu.

## 6. `missing` aggregation: đếm document không có giá trị field

### 6.1. Cú pháp cơ bản

`missing` aggregation tạo một bucket đơn cho các document không có giá trị được index trong field đã chọn:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    }
  }
}
~~~

Response rút gọn:

~~~json
{
  "aggregations": {
    "missing_brand": {
      "doc_count": 12
    }
  }
}
~~~

`doc_count` là số document trong phạm vi aggregation không có giá trị được index cho `brand`. Nếu top-level query đang giới hạn document, missing bucket cũng chỉ xét các document trong tập đó, trừ khi aggregation nằm bên trong global bucket.

### 6.2. Missing field, null và empty array

Aggregation dựa trên giá trị được index, không đơn thuần kiểm tra JSON `_source` có key hay không. Các trường hợp thường gặp:

| Dữ liệu trong `_source` | Hành vi thường gặp với `keyword` |
|---|---|
| Không có thuộc tính `brand` | Không có indexed value; được tính vào missing bucket |
| `"brand": null` | Mặc định không index giá trị; được tính vào missing bucket |
| `"brand": []` | Không có phần tử để index; được tính vào missing bucket |
| `"brand": ""` | Empty string là một term keyword hợp lệ; không được tính là missing |
| `"brand": ["Acme", "RoastCo"]` | Có giá trị; document không thuộc missing bucket |

Điểm dễ nhầm là empty string không giống null. Với `keyword`, chuỗi rỗng có thể được index như một term; nếu cần xem nó là “chưa nhập”, hãy xử lý ở ingestion hoặc dùng filter riêng cho empty string.

Với field `text`, analyzer có thể không tạo token từ chuỗi rỗng hoặc chuỗi chỉ có khoảng trắng. Vì vậy, hãy kiểm tra analyzer và mapping thực tế; bảng trên mô tả hành vi điển hình của `keyword`.

### 6.3. `null_value` thay đổi cách xử lý explicit null

Có thể khai báo `null_value` trong mapping để thay giá trị null tường minh bằng một term thay thế:

~~~http
PUT /products_null_demo
{
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      }
    }
  }
}
~~~

Index document:

~~~http
POST /products_null_demo/_bulk?refresh=wait_for
{ "index": { "_id": "1" } }
{ "brand": "Acme" }
{ "index": { "_id": "2" } }
{ "brand": null }
{ "index": { "_id": "3" } }
{}
~~~

Kết quả theo semantics:

- Document 1 có term `Acme`.
- Document 2 có term `UNKNOWN` do mapping thay explicit null.
- Document 3 không có field `brand`, vẫn là missing.

Truy vấn đếm missing:

~~~http
GET /products_null_demo/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "explicit_null_replaced": {
      "filter": {
        "term": {
          "brand": "UNKNOWN"
        }
      }
    }
  }
}
~~~

Ở ví dụ này, missing bucket đếm document 3; bucket `explicit_null_replaced` đếm document 2. `null_value` chỉ thay explicit null, không tự điền giá trị cho document không có thuộc tính.

### 6.4. Missing aggregation và exists query

Có thể dùng `exists` query trong `must_not` để chọn document không có indexed value:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "brand"
          }
        }
      ]
    }
  }
}
~~~

Hai cách phục vụ mục tiêu khác nhau:

- `missing` aggregation trả một bucket `doc_count` và có thể có sub-aggregation.
- `must_not exists` query lọc chính tập hits và phạm vi của các aggregation thông thường.

Nếu cần thống kê số document thiếu field mà vẫn giữ hits theo query ban đầu, dùng `missing` aggregation. Nếu cần chỉ trả các document thiếu field, dùng `exists` trong query.

### 6.5. Khi nào dùng missing?

- Theo dõi tỷ lệ sản phẩm chưa có thương hiệu hoặc mô tả.
- Phát hiện document thiếu timestamp, mã phân loại hoặc thuộc tính bắt buộc.
- Tạo dashboard chất lượng dữ liệu theo nguồn ingest.
- Đặt metric con để phân tích document thiếu field theo danh mục hoặc trạng thái.

Missing aggregation không tự phát hiện “giá trị không hợp lệ” theo nghĩa nghiệp vụ. Ví dụ `UNKNOWN`, `N/A` hoặc chuỗi rỗng vẫn có thể là giá trị đã index. Nếu muốn xem chúng là thiếu dữ liệu, phải định nghĩa filter/normalization rõ ràng.


## 7. Lab REST API: filter, filters, global và missing

Lab tạo index `basic_aggregations_scope_demo` với sáu sản phẩm để quan sát query scope, bucket overlap, `other_bucket`, global scope và các trường hợp thiếu dữ liệu. Dùng Kibana Dev Tools Console trên cluster thực hành. Nếu index đã tồn tại, hãy chọn tên mới và thay nhất quán trong các request; không xóa index có dữ liệu thật.

### 7.1. Bước 1 — Tạo mapping

~~~http
PUT /basic_aggregations_scope_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      },
      "is_active": { "type": "boolean" },
      "in_stock": { "type": "boolean" },
      "price_vnd": { "type": "long" }
    }
  }
}
~~~

`brand` là keyword và thay explicit null bằng `UNKNOWN`. `in_stock` là boolean để có thể phân nhóm true/false; document không có field này sẽ được đưa vào bucket other nếu bật `other_bucket`.

### 7.2. Bước 2 — Nạp document mẫu

~~~http
POST /basic_aggregations_scope_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "coffee-grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 950000 }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "coffee-grinder", "brand": null, "is_active": true, "in_stock": false, "price_vnd": 1750000 }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee beans roasted", "category": "coffee-beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 180000 }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee grinder archived", "category": "coffee-grinder", "is_active": false, "in_stock": false, "price_vnd": 500000 }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee grinder travel", "category": "coffee-grinder", "brand": "", "is_active": true, "price_vnd": 680000 }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee grinder artisan", "category": "coffee-grinder", "brand": [], "is_active": true, "in_stock": true, "price_vnd": 1100000 }
~~~

Dữ liệu có chủ đích:

- P-102 gửi `brand: null`, mapping index thành `UNKNOWN`.
- P-104 không có `brand`.
- P-105 có empty string cho `brand`; với keyword, đây là term rỗng đã index.
- P-106 có `brand: []`, không tạo indexed value cho field.
- P-105 không có `in_stock`, để kiểm tra `other_bucket`.
- P-103 là coffee beans, không khớp cụm “coffee grinder” nhưng vẫn đang hoạt động.

### 7.3. Bước 3 — Đếm một bucket bằng filter aggregation

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "aggs": {
    "matching_in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Top-level query chọn P-101, P-102, P-105 và P-106. Filter aggregation chỉ đếm P-101 và P-106 vì hai document này có `in_stock=true`. P-103 không được tính vì không khớp title; P-104 không được tính vì inactive.

### 7.4. Bước 4 — Tạo nhiều bucket bằng filters aggregation

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        },
        "other_bucket": true,
        "other_bucket_key": "unknown_stock"
      }
    }
  }
}
~~~

Với dữ liệu mẫu, kỳ vọng:

- `in_stock`: P-101 và P-106, `doc_count` bằng 2.
- `out_of_stock`: P-102, `doc_count` bằng 1.
- `unknown_stock`: P-105 thiếu field `in_stock`, `doc_count` bằng 1.

Ba bucket trong ví dụ này loại trừ nhau vì hai filter boolean true/false và bucket other nhận document không khớp cả hai. Nếu thêm filter `premium` vào cùng filters aggregation, bucket đó có thể chồng lấn với `in_stock` hoặc `out_of_stock`.

### 7.5. Bước 5 — Dùng global để thống kê vượt query

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "active_products": {
          "filter": {
            "term": {
              "is_active": true
            }
          },
          "aggs": {
            "availability": {
              "filters": {
                "filters": {
                  "in_stock": {
                    "term": {
                      "in_stock": true
                    }
                  },
                  "out_of_stock": {
                    "term": {
                      "in_stock": false
                    }
                  }
                },
                "other_bucket": true,
                "other_bucket_key": "unknown_stock"
              }
            }
          }
        }
      }
    }
  }
}
~~~

`hits` chỉ có các sản phẩm active khớp “coffee grinder” (P-101, P-102, P-105, P-106). Bucket `all_products` có cả sáu document vì global bỏ qua query. Bucket con `active_products` đếm năm document đang hoạt động, trong đó có P-103 (coffee beans) vốn không khớp title search. Đây là điểm cốt lõi cần quan sát trong response.

Trong bucket availability nằm dưới active_products, kỳ vọng in_stock có ba document (P-101, P-103, P-106), out_of_stock có một document (P-102) và unknown_stock có một document (P-105).

### 7.6. Bước 6 — Đếm document thiếu brand

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "explicit_null_replaced": {
      "filter": {
        "term": {
          "brand": "UNKNOWN"
        }
      }
    },
    "empty_brand": {
      "filter": {
        "term": {
          "brand": ""
        }
      }
    }
  }
}
~~~

Trong tập document khớp title:

- `missing_brand` đếm P-104 và P-106.
- `explicit_null_replaced` đếm P-102 vì explicit null được mapping thay bằng `UNKNOWN`.
- `empty_brand` đếm P-105 vì empty string là một keyword term.

Do đó missing_brand.doc_count bằng 2 trong request này.

P-104 không có thuộc tính brand; P-106 có mảng rỗng; cả hai không có indexed value.

### 7.7. Bước 7 — Đặt metric con trong missing bucket

Có thể phân tích document thiếu brand theo category:

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          }
        }
      }
    }
  }
}
~~~

Bucket `missing_brand` chứa P-104 và P-106; aggregation con `by_category` chia hai document đó theo category. Cấu trúc này hữu ích cho dashboard chất lượng dữ liệu.

### 7.8. Bước 8 — Đối chiếu bằng exists query

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "brand"
          }
        }
      ]
    }
  }
}
~~~

Query trả về các document không có indexed value cho brand. So sánh tập hits với `missing_brand.doc_count` trong request trước; nhớ rằng nếu top-level query khác nhau, phạm vi đếm cũng khác nhau.


## 8. Chọn aggregation và tổ chức query scope

### 8.1. So sánh bốn aggregation

| Aggregation | Số bucket | Phạm vi document | Dùng khi |
|---|---:|---|---|
| **filter** | Một | Top-level query ∩ filter con | Cần thống kê một nhóm bổ sung |
| **filters** | Một bucket cho mỗi filter, có thể thêm other | Top-level query ∩ từng filter | Cần so sánh nhiều điều kiện song song |
| **global** | Một bucket gốc | Bỏ qua top-level query trong search request | Cần baseline rộng hơn tập hits |
| **missing** | Một | Top-level query ∩ document thiếu indexed value | Kiểm tra độ đầy đủ của field |

Câu hỏi chọn nhanh:

- Có đúng một điều kiện bổ sung? Dùng filter.
- Có nhiều điều kiện cần thống kê cùng lúc? Dùng filters.
- Cần bỏ qua query hiện tại để thống kê phạm vi rộng hơn? Dùng global, sau đó áp dụng lại filter cần thiết.
- Cần đếm document không có giá trị ở một field? Dùng missing.

### 8.2. Dùng top-level query khi mọi aggregation cùng chung điều kiện

Nếu tất cả aggregation đều chỉ cần document đang hoạt động, đặt điều kiện is_active=true ở top-level query thường rõ ràng và hiệu quả hơn:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        }
      }
    }
  }
}
~~~

Cả missing_brand và availability đều tự động chỉ xét document đang hoạt động. Nếu mỗi aggregation cần một điều kiện khác nhau, giữ query chung ở top-level rồi thêm filter/filters con cho từng mục tiêu.

### 8.3. Tránh lặp lại cùng một filter không cần thiết

Nếu top-level query đã giới hạn is_active=true, không cần lặp lại filter này trong mọi aggregation con trừ khi bạn cố ý tạo một phạm vi khác. Lặp lại không nhất thiết làm kết quả sai, nhưng khiến DSL dài và dễ tạo khác biệt ngoài ý muốn khi một nơi được cập nhật mà nơi khác không đổi.

Ngược lại, trong global aggregation, top-level query bị bỏ qua; các điều kiện cần giữ như tenant, ACL trong query, trạng thái hoặc danh mục phải được đặt lại bên trong global bucket.

### 8.4. Filter query và filter aggregation không phải cùng một vị trí

Cùng một loại query filter có thể xuất hiện ở hai nơi:

- bool.filter nằm trong query: loại document khỏi hits và khỏi phạm vi các aggregation thông thường.
- filter aggregation nằm trong aggs: tạo một bucket con trong khi vẫn giữ phạm vi search rộng hơn cho hits hoặc aggregation khác.

Ví dụ, nếu hits cần tất cả sản phẩm khớp title nhưng dashboard cần thêm số lượng còn hàng, hãy dùng filter aggregation. Nếu cả hits và mọi aggregation chỉ cần sản phẩm còn hàng, đưa điều kiện vào top-level bool.filter.

### 8.5. Kiểm soát chi phí aggregation

- Dùng size: 0 nếu chỉ cần aggregation, tránh serialize hits không cần thiết.
- Thu hẹp phạm vi bằng top-level query khi tất cả aggregation dùng chung điều kiện.
- Không tạo quá nhiều named filters có logic phức tạp nếu dashboard chỉ cần vài nhóm.
- Hạn chế lồng bucket sâu và số lượng bucket sinh ra; số bucket lớn làm tăng bộ nhớ và thời gian xử lý.
- Chỉ dùng global khi thực sự cần vượt qua top-level query.
- Dùng missing trên field có mapping và semantics rõ; không dùng nó thay kiểm tra chất lượng toàn bộ document.
- Theo dõi search latency, aggregation time, heap và kích thước response trên dữ liệu gần production.

## 9. Lỗi thường gặp và cách chẩn đoán

### 9.1. doc_count thấp hơn tổng hits

**Nguyên nhân:** filter aggregation có điều kiện bổ sung, hoặc aggregation đang nằm trong một phạm vi đã bị top-level query giới hạn.

**Cách kiểm tra:** so sánh query, filter con và doc_count; xác nhận document có thực sự thỏa điều kiện của bucket không.

### 9.2. Tổng các bucket lớn hơn tổng document

**Nguyên nhân:** các filter trong filters aggregation chồng lấn; một document có thể được đếm ở nhiều bucket.

**Cách xử lý:** kiểm tra các filter có loại trừ nhau hay không. Nếu cần tổng unique, thiết kế nhóm loại trừ lẫn nhau hoặc thống kê unique theo logic phù hợp.

### 9.3. other_bucket bằng 0 dù có document thiếu field

**Nguyên nhân có thể:** top-level query đã loại các document đó; một filter khác vẫn match; hoặc field có giá trị được index theo mapping/normalizer.

**Cách kiểm tra:** chạy request trên toàn bộ tập cần xét, kiểm tra exists và mapping, rồi so sánh với các filter trong filters aggregation.

### 9.4. Global aggregation cho số lớn hơn dự kiến

**Nguyên nhân:** global bỏ qua top-level query, kể cả query filter được dùng để giới hạn tenant hoặc trạng thái.

**Cách xử lý:** thêm các điều kiện cần thiết vào aggregation con bên trong global bucket. Với dữ liệu multi-tenant, kiểm tra ACL và tenant scope trước khi trả thống kê.

### 9.5. Missing aggregation không đếm explicit null như mong đợi

**Nguyên nhân:** mapping có null_value, khiến explicit null được index dưới giá trị thay thế; hoặc field thực tế có giá trị từ pipeline ingest.

**Cách xử lý:** kiểm tra mapping và document _source, truy vấn term thay thế, rồi phân biệt field absent với explicit null. null_value không tự áp dụng cho document không có thuộc tính.

### 9.6. Empty string không xuất hiện trong missing bucket

**Nguyên nhân:** với keyword, empty string có thể là một term đã index nên document không được xem là missing.

**Cách xử lý:** dùng filter riêng cho giá trị rỗng hoặc chuẩn hóa chuỗi rỗng thành null/missing trong pipeline nếu đó là quy tắc dữ liệu mong muốn. Với text, kiểm tra analyzer vì chuỗi rỗng có thể không tạo token.

### 9.7. Metric con không có giá trị

**Nguyên nhân:** document thuộc bucket nhưng thiếu field metric, field không có kiểu phù hợp hoặc không có giá trị được index.

**Cách xử lý:** so sánh doc_count của bucket với count của metric như avg/stats; kiểm tra mapping và dữ liệu số. Bucket có document không có nghĩa mọi metric con đều có mẫu số.

## 10. Bài tập tự kiểm tra

### Bài 1 — Chọn filter hay filters?

Dashboard cần đếm số sản phẩm còn hàng và hết hàng trong kết quả tìm kiếm.

**Đáp án:** Dùng filters aggregation với hai named filters in_stock và out_of_stock. Nếu chỉ cần đếm một nhóm con như còn hàng, dùng filter aggregation.

### Bài 2 — Vì sao bucket count khác hits total?

Top-level query tìm “coffee grinder”; filter aggregation chỉ đếm document in_stock=true.

**Đáp án:** Bucket chỉ đếm giao giữa tập query và điều kiện filter. Những document khớp title nhưng hết hàng hoặc thiếu in_stock không nằm trong bucket.

### Bài 3 — Các bucket filters có cộng thành tổng không?

Một sản phẩm premium cũng đang còn hàng. Hai named filters premium và in_stock cùng match document đó.

**Đáp án:** Document được đếm ở cả hai bucket. Tổng doc_count có thể lớn hơn số document unique.

### Bài 4 — other_bucket chứa gì?

Hai filter lần lượt là in_stock=true và in_stock=false.

**Đáp án:** other_bucket chứa document không match cả hai filter, chẳng hạn document thiếu in_stock hoặc có giá trị khác boolean nếu mapping cho phép.

### Bài 5 — Global có bỏ qua query filter không?

Top-level query lọc tenant_id=tenant-a, nhưng aggregation dùng global.

**Đáp án:** Global bỏ qua top-level query, bao gồm tenant filter trong request. Phải tái áp dụng tenant scope bên trong global aggregation hoặc không dùng global cho request đó.

### Bài 6 — null_value ảnh hưởng missing thế nào?

Mapping keyword có null_value: "UNKNOWN". Document A có brand: null; document B không có field brand.

**Đáp án:** A được index với term UNKNOWN nên không thuộc missing bucket; B không có indexed value nên thuộc missing bucket.

### Bài 7 — Empty string có phải missing?

Document có brand: "" với mapping keyword.

**Đáp án:** Không. Empty string là keyword term hợp lệ; cần filter riêng nếu muốn đếm giá trị rỗng như dữ liệu chưa nhập.

### Bài 8 — Missing aggregation hay exists query?

Bạn muốn giữ hits theo từ khóa tìm kiếm, nhưng bổ sung một con số đếm document thiếu brand.

**Đáp án:** Giữ top-level query tìm kiếm và thêm missing aggregation. Nếu muốn hits chỉ chứa document thiếu brand, dùng must_not với exists.

### Bài 9 — Metric count khác bucket doc_count?

Bucket có 20 document nhưng metric avg(price_vnd) có count bằng 17.

**Đáp án:** Có 3 document thuộc bucket nhưng không có giá trị số được index trong price_vnd; bucket count và metric count có phạm vi đếm khác nhau.

## 11. Checklist triển khai

- [ ] Đã xác định aggregation cần một bucket, nhiều bucket, global scope hay missing field.
- [ ] Đã hiểu top-level query giới hạn phạm vi các aggregation thông thường.
- [ ] filter aggregation chỉ chứa điều kiện bổ sung cần thiết.
- [ ] filters aggregation có tên bucket rõ ràng và filter được kiểm tra độc lập.
- [ ] Đã xác nhận các filters có chồng lấn hay loại trừ nhau.
- [ ] Chỉ bật other_bucket khi cần gom document không khớp filter nào.
- [ ] Global aggregation nằm ở root của aggs.
- [ ] Global aggregation được kiểm tra lại tenant/ACL và filter nghiệp vụ cần thiết.
- [ ] missing được diễn giải theo indexed value, mapping và analyzer.
- [ ] Đã kiểm tra null_value, empty array, empty string và field absent.
- [ ] Đã so sánh bucket doc_count với metric count khi có field thiếu.
- [ ] Dùng size: 0 khi chỉ cần aggregation.
- [ ] Đã kiểm tra response JSON và số liệu kỳ vọng bằng REST API lab.
- [ ] Đã đo chi phí aggregation với dữ liệu và concurrency gần production.

## 12. Ghi nhớ trọng tâm

filter tạo một bucket cho document thỏa một điều kiện bổ sung trong phạm vi top-level query. filters tạo nhiều bucket song song; các bucket có thể chồng lấn, còn other_bucket gom document không match filter nào.

global tạo bucket ở cấp root và bỏ qua top-level query, vì vậy mọi tenant/ACL hoặc điều kiện nghiệp vụ cần giữ phải được áp dụng lại bên trong aggregation con. missing đếm document không có indexed value ở field; explicit null, empty array và empty string có thể có hành vi khác nhau tùy mapping và analyzer. null_value thay explicit null nhưng không điền field bị thiếu.

Chọn aggregation theo phạm vi dữ liệu cần thống kê, đọc doc_count trong đúng query scope, kiểm tra mapping và xác nhận bằng REST API trước khi dùng số liệu cho dashboard hoặc quyết định nghiệp vụ.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): tạo một bucket theo filter và sub-aggregations.
- [Elasticsearch — Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): named filters, array filters và other bucket.
- [Elasticsearch — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation): aggregation bỏ qua top-level query và giới hạn ở cấp root.
- [Elasticsearch — Missing aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-missing-aggregation): bucket document thiếu indexed value.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): query, hits, aggregations và response.
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): xác định field có indexed value hay không.
- [Elasticsearch — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): keyword values, normalizer và null_value.
