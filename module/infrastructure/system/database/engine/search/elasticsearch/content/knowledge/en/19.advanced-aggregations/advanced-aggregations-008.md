# Giới hạn bucket, bộ nhớ và lỗi circuit breaker

## 1. Vì sao aggregation có thể làm Elasticsearch thiếu bộ nhớ?

Aggregation giúp trả lời câu hỏi như doanh thu theo ngày, số sản phẩm theo thương hiệu, số khách hàng duy nhất hoặc phân bố đơn hàng theo nhiều chiều. Một truy vấn có thể tạo ra nhiều bucket, và mỗi bucket có thể chứa các sub-aggregation để tính thêm số liệu.

Ví dụ, một dashboard muốn thống kê:

- 2.000 thương hiệu.
- Mỗi thương hiệu chia theo 365 ngày.
- Mỗi ngày tiếp tục chia theo 20 khu vực.
- Mỗi bucket tính thêm average price và top documents.

Số bucket có thể tăng theo tích của các chiều phân nhóm. Dù request chỉ đặt size bằng 0 và không trả search hits, Elasticsearch vẫn phải tạo cấu trúc dữ liệu để tính aggregation. Một request như vậy có thể tiêu thụ nhiều heap, CPU, network và thời gian reduce giữa các shard.

Elasticsearch có hai lớp bảo vệ quan trọng:

- **search.max_buckets:** giới hạn tổng số aggregation buckets được phép xuất hiện trong một search response.
- **Circuit breakers:** theo dõi ước lượng bộ nhớ của một số hoạt động và từ chối thao tác khi vượt giới hạn để bảo vệ JVM heap.

Hai cơ chế này có liên quan nhưng không thay thế nhau. Một request có thể vượt bucket limit dù heap vẫn còn; ngược lại, một request có ít bucket vẫn có thể tiêu tốn nhiều bộ nhớ do fielddata, cardinality, sub-aggregations, concurrent requests hoặc dữ liệu trung gian.

Bài thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối bucket aggregations, terms, date histogram, cardinality, composite pagination, JVM heap, shard, circuit breaker và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Ước lượng cách số bucket tăng khi lồng nhiều bucket aggregations.
2. Giải thích giới hạn search.max_buckets và lỗi too_many_buckets_exception.
3. Chọn size và shard_size hợp lý cho terms aggregation.
4. Dùng composite aggregation để duyệt tập bucket lớn theo từng trang.
5. Giới hạn date histogram, histogram và các bucket rỗng.
6. Phân biệt fielddata, global ordinals và request memory.
7. Nhận biết fielddata, request và parent circuit breakers.
8. Đọc circuit_breaking_exception và thống kê breaker.
9. Xử lý aggregation memory pressure mà không tùy tiện tăng breaker limit.
10. Thiết kế REST API, benchmark và kiểm thử aggregation có giới hạn.

**Nguyên tắc chính:** kiểm soát số bucket trước khi request chạy, giới hạn phạm vi document và cardinality, phân trang bucket khi cần duyệt nhiều giá trị, đồng thời theo dõi heap và breaker. Đừng dùng circuit breaker như cơ chế kiểm soát workload duy nhất.

## 2. Bucket là gì và vì sao số lượng tăng nhanh?

### 2.1. Bucket aggregation tạo tập document

Bucket aggregation chia document thành các nhóm theo một tiêu chí. Mỗi bucket thường có key và doc_count; có thể chứa sub-aggregations để tính thêm metric hoặc tạo bucket con.

Ví dụ terms aggregation theo category:

~~~json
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
~~~

Nếu có 6 category phù hợp, aggregation có thể trả 6 buckets. Mỗi bucket có key category và doc_count.

Một số aggregation tạo một bucket duy nhất, như filter, nested hoặc global. Một số aggregation tạo nhiều bucket, như terms, filters, date_histogram, histogram, range, significant_terms và composite.

Metric aggregation như sum, avg, min, max, stats và cardinality không tạo bucket con theo cùng cách, nhưng vẫn có thể dùng bộ nhớ để tích lũy hoặc ước lượng giá trị.

### 2.2. Sub-aggregations nhân số bucket

Giả sử mỗi category có một terms aggregation theo brand:

~~~json
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 100
      },
      "aggs": {
        "brands": {
          "terms": {
            "field": "brand",
            "size": 50
          }
        }
      }
    }
  }
}
~~~

Nếu có 100 category và mỗi category có 50 brand, riêng bucket brand con có thể lên tới 5.000. Cộng thêm các bucket category cha và những sub-aggregation khác, tổng bucket response còn cao hơn.

Nếu thêm date histogram 365 ngày bên dưới mỗi brand, số bucket có thể tăng theo nhiều bậc:

~~~text
100 category
  × 50 brand mỗi category
  × 365 ngày mỗi brand
  = 1.825.000 bucket ngày
~~~

Đây là ước lượng worst-case để nhận diện nguy cơ. Số bucket thực tế phụ thuộc document có dữ liệu cho từng tổ hợp, cách aggregation tạo bucket và giới hạn từng nhánh.

### 2.3. Bucket count khác document count

Một document có thể thuộc nhiều bucket nếu field là multi-valued. Ví dụ một sản phẩm có tags audio, sale và bluetooth có thể được tính trong ba bucket tag.

Vì vậy:

- Tổng doc_count của các bucket có thể lớn hơn số document.
- Bucket count là số nhóm được tạo, không phải số document.
- Sub-aggregation tạo bucket riêng bên trong từng bucket cha.
- Một aggregation response nhỏ về hits vẫn có thể chứa hàng nghìn buckets.

Không cộng doc_count của các bucket rồi mặc định đó là số document duy nhất.

### 2.4. Bucket count và memory không tỷ lệ tuyệt đối

Hai request cùng tạo 10.000 buckets có thể dùng bộ nhớ khác nhau vì:

- Key dài hay ngắn.
- Cardinality và kiểu field.
- Có sub-aggregations hay không.
- Có top_hits, scripted_metric hoặc cardinality hay không.
- Có bao nhiêu shard tham gia và lượng dữ liệu trung gian cần reduce.
- Số request chạy đồng thời.
- Segment count, global ordinals và cache state.

Do đó, search.max_buckets là giới hạn cấu trúc response, không phải một công thức dự đoán chính xác heap.

## 3. search.max_buckets

### 3.1. Giới hạn tổng bucket trong một response

Elasticsearch có cluster setting:

~~~http
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Tìm setting:

~~~text
search.max_buckets
~~~

Trong Elasticsearch hiện hành, giá trị mặc định là **65.536 buckets** cho một response. Setting này là dynamic và có thể được điều chỉnh ở cấp cluster. Request cố gắng trả nhiều bucket hơn giới hạn sẽ bị từ chối.

Ví dụ cấu hình minh họa:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.max_buckets": 20000
  }
}
~~~

Ví dụ trên giảm giới hạn xuống 20.000 để minh họa cách cấu hình. Giá trị phù hợp phụ thuộc heap, số node, shard, concurrency và workload. Không sao chép một con số vào production mà không benchmark.

### 3.2. Lỗi too_many_buckets_exception

Khi aggregation tạo quá nhiều buckets, request có thể bị từ chối với lỗi có dạng:

~~~json
{
  "error": {
    "type": "too_many_buckets_exception",
    "reason": "Trying to create too many buckets. Must be less than or equal to: [65536] but was [70000]."
  },
  "status": 400
}
~~~

Thông điệp thực tế có thể khác theo phiên bản và cấu hình, nhưng loại lỗi cho biết request vượt giới hạn bucket.

Đây là lỗi thiết kế hoặc giới hạn request. Nó khác với circuit_breaking_exception:

- too_many_buckets_exception: số bucket vượt giới hạn response.
- circuit_breaking_exception: ước lượng bộ nhớ của hoạt động vượt giới hạn breaker.

Tăng search.max_buckets có thể làm request được chấp nhận nhưng cũng cho phép response tạo nhiều cấu trúc hơn. Nếu heap không đủ, request sau đó vẫn có thể gặp circuit breaker hoặc gây áp lực JVM.

### 3.3. Đếm cả bucket cha và bucket con

Khi đánh giá giới hạn, không chỉ nhìn size của aggregation ngoài cùng. Cần tính:

- Bucket cha.
- Bucket con trong từng bucket cha.
- Các nhánh aggregation song song.
- Bucket do filters hoặc range tạo ra.
- Bucket rỗng được tạo bởi date histogram/histogram khi cấu hình min_doc_count và bounds.
- Bucket nested trong nhiều tầng.

Ví dụ 3 nhánh terms độc lập với size 10.000 không có nghĩa mỗi nhánh được phép 65.536 buckets; tổng số buckets của toàn response vẫn phải nằm trong giới hạn.

### 3.4. Giới hạn bucket không giới hạn mọi bộ nhớ nội bộ

search.max_buckets bảo vệ số bucket được trả trong response. Nó không trực tiếp giới hạn:

- Số giá trị global ordinals được tải lên heap.
- Mọi cấu trúc trung gian trên từng shard.
- Memory của mọi concurrent requests.
- Toàn bộ fielddata cache.
- Kích thước _source được đọc ở fetch phase.
- Mọi object do script hoặc runtime field tạo ra.

Vì vậy, request dưới bucket limit vẫn có thể tiêu thụ nhiều memory. Cần quan sát breaker stats và workload thực tế.

## 4. Thiết kế terms aggregation để kiểm soát cardinality

### 4.1. size là số bucket trả về

Terms aggregation mặc định trả tối đa 10 term buckets. Có thể tăng size:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 50
      }
    }
  }
}
~~~

size lớn hơn tạo nhiều bucket trong response và thường tăng bộ nhớ để thu thập, reduce và giữ dữ liệu cho các sub-aggregations.

Không đặt size bằng một con số cực lớn chỉ để “lấy tất cả”. Nếu cần duyệt mọi giá trị cardinality cao, composite aggregation thường phù hợp hơn.

### 4.2. shard_size là số candidate mỗi shard gửi lên

Terms aggregation chạy phân tán. Mỗi shard chọn các term candidate cục bộ rồi gửi về coordinating node để reduce.

- size: số bucket cuối cùng muốn nhận trong response.
- shard_size: số candidate term mỗi shard thu thập/gửi để hỗ trợ chọn top buckets toàn cục.

Mặc định shard_size thường được tính theo công thức:

~~~text
shard_size = size × 1.5 + 10
~~~

Giá trị thực tế có thể thay đổi theo phiên bản hoặc cấu hình. shard_size lớn hơn có thể cải thiện độ chính xác top buckets, đặc biệt khi phân bố term khác nhau giữa các shard. Nhưng nó cũng tăng dữ liệu trung gian, network và memory trên shard/coordinating node.

Ví dụ:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_size": 60,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Chỉ tăng shard_size khi có bằng chứng count/top terms đang thiếu chính xác. Đừng tăng cả size và shard_size một cách đồng thời mà không biết phần nào đang gây chi phí.

### 4.3. Vì sao terms count có thể xấp xỉ?

Mỗi shard chỉ gửi một tập candidate. Một term có thể có tần suất trung bình trên từng shard nên không lọt top local, nhưng khi cộng toàn cluster lại đáng lẽ thuộc top global. Nếu shard không gửi term đó, coordinating node không thể cộng đầy đủ count.

Các trường cần quan sát:

- doc_count: số document được báo cho bucket.
- doc_count_error_upper_bound: cận trên sai số count trong những trường hợp Elasticsearch có thể tính.
- sum_other_doc_count: số document thuộc những bucket không được trả trong top size.
- show_term_doc_count_error: bật thông tin sai số theo bucket trong trường hợp hỗ trợ.

Không mặc định mọi terms doc_count là exact. Đặc biệt, thứ tự bucket theo sub-aggregation hoặc metric có thể có semantics và sai số riêng; đọc tài liệu về order trước khi dựa vào top bucket cho báo cáo.

### 4.4. Giảm candidate bằng query và filter

Nếu dashboard chỉ thống kê một tenant, trạng thái và khoảng thời gian cụ thể, hãy giới hạn document nền trước:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "paid" } },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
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
        "size": 30
      }
    }
  }
}
~~~

Filter context không đóng góp vào relevance score nhưng thu hẹp tập document mà aggregation xử lý. Điều kiện tenant và quyền truy cập phải được xây ở backend.

### 4.5. Chọn aggregation đúng với cardinality

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Top 10 thương hiệu phổ biến | terms size nhỏ |
| Top category trong một tenant | Query filter + terms |
| Danh sách trạng thái cố định | filters aggregation |
| Nhóm giá cố định | range hoặc filters aggregation |
| Số giá trị customer_id duy nhất ước lượng | cardinality |
| Duyệt toàn bộ tổ hợp category + brand | composite |
| Tổng doanh thu theo category | terms + sum |
| Lấy vài document đại diện mỗi bucket | top_hits giới hạn nhỏ hoặc top_metrics |

Nếu danh sách giá trị đã biết và nhỏ, filters aggregation có thể rõ nghĩa hơn terms. Nếu cần mọi tổ hợp nhiều field, composite giúp duyệt bucket theo trang.

## 5. Cardinality aggregation và ngân sách bộ nhớ

### 5.1. Cardinality là distinct count ước lượng

Cardinality aggregation ước lượng số giá trị duy nhất của một field:

~~~json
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
~~~

Elasticsearch sử dụng HyperLogLog++ để ước lượng distinct count. Cơ chế này tiết kiệm bộ nhớ hơn cách giữ một hash set đầy đủ của mọi giá trị duy nhất, nhưng kết quả là xấp xỉ.

Không dùng cardinality nếu nghiệp vụ yêu cầu exact distinct count. Hãy cân nhắc cách đếm chính xác phù hợp, ví dụ composite pagination trên các giá trị duy nhất hoặc một nguồn dữ liệu/warehouse chuyên cho báo cáo.

### 5.2. precision_threshold

Có thể điều chỉnh precision_threshold:

~~~json
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 3000
      }
    }
  }
}
~~~

precision_threshold điều khiển trade-off giữa bộ nhớ và độ chính xác. Mặc định hiện hành là 3.000; giá trị tối đa được hỗ trợ là 40.000. Tăng threshold có thể cải thiện độ chính xác cho cardinality thấp/trung bình nhưng tiêu thụ nhiều bộ nhớ hơn.

Tài liệu Elasticsearch mô tả mức tiêu thụ bộ nhớ gần đúng tỷ lệ với threshold, khoảng threshold × 8 bytes cho cấu trúc tương ứng. Đây là ước lượng triển khai, không phải cam kết tổng heap cho toàn request; shard, số aggregation và phiên bản ảnh hưởng thực tế.

Không đặt threshold 40.000 cho mọi request theo thói quen. Chọn threshold dựa trên độ chính xác nghiệp vụ và benchmark.

### 5.3. Không nhầm cardinality với terms size

- terms tạo bucket cho từng giá trị được trả.
- cardinality trả một số ước lượng distinct count, không tạo một bucket cho mỗi giá trị.
- composite tạo các bucket theo từng trang để có thể duyệt nhiều giá trị/tổ hợp.

Nếu chỉ cần số khách hàng duy nhất, cardinality thường nhẹ hơn việc trả hàng trăm nghìn terms buckets. Nếu cần danh sách từng khách hàng, cardinality không thay thế composite.

## 6. Date histogram và histogram có thể tạo bucket rỗng

### 6.1. Khoảng thời gian quyết định số bucket

Date histogram chia thời gian thành các khoảng:

~~~json
{
  "size": 0,
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day"
      }
    }
  }
}
~~~

Một ngày tạo một bucket cho mỗi ngày có dữ liệu. Nếu query bao phủ nhiều năm, số bucket có thể lên tới hàng nghìn. Khi lồng thêm category hoặc brand, số bucket tăng theo từng nhóm.

Chọn interval phù hợp với màn hình:

- Dashboard 7 ngày: theo giờ hoặc ngày.
- Dashboard 90 ngày: theo ngày hoặc tuần.
- Báo cáo nhiều năm: theo tháng hoặc quý.
- Phân tích tổng quan: interval thô hơn trước, drill-down khi người dùng chọn phạm vi nhỏ.

### 6.2. min_doc_count và extended_bounds

min_doc_count = 0 có thể yêu cầu trả cả bucket rỗng trong phạm vi bounds. extended_bounds có thể mở rộng phạm vi bucket được tạo, kể cả khi không có document ở các khoảng đó.

~~~json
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
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01T00:00:00Z",
          "max": "2026-11-30T00:00:00Z"
        }
      }
    }
  }
}
~~~

Request này dự kiến tạo 30 bucket ngày kể cả ngày không có đơn. Nếu extended_bounds kéo dài nhiều năm ở interval nhỏ, bucket count có thể tăng mạnh.

### 6.3. hard_bounds để giới hạn phạm vi bucket

hard_bounds có thể giới hạn bucket được tạo trong một khoảng cứng:

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "day",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-30T00:00:00Z"
    },
    "hard_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-30T00:00:00Z"
    }
  }
}
~~~

extended_bounds giúp tạo đủ bucket ở hai đầu phạm vi; hard_bounds ngăn tạo bucket ngoài phạm vi được phép. Chúng phục vụ hai mục đích khác nhau.

### 6.4. Histogram số cũng cần interval hợp lý

~~~json
{
  "histogram": {
    "field": "price_minor",
    "interval": 100000
  }
}
~~~

Interval nhỏ tạo nhiều bucket. Với giá trị trải từ 0 đến 100 triệu, interval 1.000 có thể tạo khoảng 100.000 khoảng giá trước khi tính các chiều khác. Dùng range aggregation với các dải giá nghiệp vụ cố định nếu không cần histogram chi tiết.

## 7. Composite aggregation: phân trang bucket cardinality cao

### 7.1. Khi nào cần composite?

Terms aggregation phù hợp lấy top buckets. Nếu cần duyệt tất cả giá trị hoặc mọi tổ hợp nhiều field, tăng terms size lên hàng trăm nghìn không phải chiến lược tốt.

Composite aggregation tạo bucket từ nhiều value sources và hỗ trợ phân trang bằng after_key. Mỗi response chỉ trả số bucket theo size đã chọn.

Composite aggregation có chi phí riêng và cần load test trước khi triển khai production. Phân trang giúp kiểm soát kích thước mỗi response, nhưng không biến việc duyệt toàn bộ cardinality thành công việc miễn phí.

### 7.2. Trang đầu

Ví dụ nhóm theo category rồi brand:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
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
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

size = 100 yêu cầu tối đa 100 composite buckets trong response. Mỗi bucket có key gồm category và brand cùng doc_count.

### 7.3. Trang tiếp theo dùng after_key

Response có thể trả:

~~~json
{
  "aggregations": {
    "category_brand": {
      "after_key": {
        "category": "electronics",
        "brand": "delta"
      },
      "buckets": [
        {
          "key": {
            "category": "electronics",
            "brand": "acme"
          },
          "doc_count": 12
        },
        {
          "key": {
            "category": "electronics",
            "brand": "beta"
          },
          "doc_count": 9
        },
        {
          "key": {
            "category": "electronics",
            "brand": "delta"
          },
          "doc_count": 5
        }
      ]
    }
  }
}
~~~

Request kế tiếp gửi lại cùng sources và size, thêm after bằng đúng object after_key:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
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
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "category": "electronics",
          "brand": "delta"
        }
      }
    }
  }
}
~~~

Luôn dùng after_key do Elasticsearch trả về. Nó thường là key của bucket cuối nhưng không được bảo đảm luôn trùng; không tự suy ra after từ bucket cuối.

### 7.4. Chọn page size

- Bắt đầu với 100 hoặc 500 buckets mỗi page.
- Đo latency, memory, response bytes và số page.
- Chỉ tăng size khi page hiện tại ổn định và workload cần giảm round trips.
- Tránh page size cực lớn.
- Giữ nguyên sources, thứ tự, query và các tham số trong toàn bộ lượt duyệt.
- Nếu dữ liệu thay đổi trong khi duyệt và cần snapshot nhất quán, đánh giá PIT cùng search request theo khả năng hỗ trợ của phiên bản đang dùng.

Composite aggregation hỗ trợ sub-aggregations, nhưng các sub-aggregations vẫn tạo thêm công việc và dữ liệu trên từng bucket. Không đặt thêm terms size lớn bên dưới composite mà không tính tổng bucket và memory.

### 7.5. Composite không phải terms có after

Composite có semantics riêng:

| Terms | Composite |
|---|---|
| Tập trung vào top buckets theo order | Tập trung duyệt bucket theo key |
| size chọn số bucket top | size chọn số bucket của trang |
| shard_size ảnh hưởng candidate từ shard | after_key dùng tiếp tục trang |
| Có thể có doc_count error phân tán | Được thiết kế để phân trang bucket |
| Phù hợp facet top N | Phù hợp export/scan các tổ hợp |

Không dùng composite chỉ vì muốn top 10 brand; terms đơn giản hơn. Không dùng terms size cực lớn để export mọi brand; composite phù hợp hơn.

## 8. Pipeline aggregations không xóa chi phí bucket cha

### 8.1. bucket_sort chỉ xử lý buckets đã được tạo

Ví dụ:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 1000
      },
      "aggs": {
        "sales": {
          "sum": {
            "field": "revenue_minor"
          }
        },
        "top_five": {
          "bucket_sort": {
            "sort": [
              { "sales": { "order": "desc" } }
            ],
            "size": 5
          }
        }
      }
    }
  }
}
~~~

bucket_sort chạy sau các non-pipeline aggregations. Nó chỉ sắp xếp và cắt các bucket mà parent aggregation đã trả. Trong ví dụ, terms vẫn phải tìm và xử lý tối đa 1.000 bucket trước khi bucket_sort giữ lại 5 bucket.

Do đó, không đặt terms size = 50.000 rồi nghĩ bucket_sort size = 10 sẽ chỉ tốn tài nguyên cho 10 bucket.

### 8.2. bucket_selector cũng là post-processing

bucket_selector lọc buckets theo điều kiện pipeline sau khi parent buckets và các metric liên quan đã được tính. Nó có thể làm response gọn nhưng không ngăn parent aggregation tạo bucket ban đầu.

Nếu mục tiêu là giảm công việc, hãy giảm candidate, cardinality hoặc số khoảng; đừng dựa vào pipeline filter để tiết kiệm toàn bộ chi phí.

### 8.3. Sub-aggregation nặng

Một terms aggregation có 100 bucket cha, mỗi bucket chứa top_hits size 10 và thêm nested terms size 50 có thể tạo lượng dữ liệu lớn. Cân nhắc:

- Chỉ dùng top_hits khi thật sự cần full document hits trong mỗi bucket.
- Dùng top_metrics nếu chỉ cần vài giá trị field từ document đứng đầu.
- Giới hạn size của top_hits và _source.
- Không lồng terms aggregation lớn ở nhiều tầng.
- Tính số buckets dự kiến trước khi triển khai.

## 9. Fielddata, global ordinals và memory của aggregation

### 9.1. Keyword field và global ordinals

Terms aggregation trên keyword field thường sử dụng global ordinals để nhóm giá trị hiệu quả. Global ordinals là cấu trúc ánh xạ term qua các segment của shard và có thể được giữ trong heap.

Fielddata cache bao gồm fielddata và global ordinals. Việc xây global ordinals trên field có cardinality lớn có thể tạo chi phí heap và refresh latency đáng kể.

Để theo dõi, dùng:

~~~http
GET /_cat/fielddata?v&bytes=mb
~~~

Hoặc:

~~~http
GET /_nodes/stats/indices/fielddata?fields=brand,category,customer_id
~~~

Không phải cứ field keyword có cardinality cao là sai; nhưng cần biết aggregation có thực sự cần field đó và chi phí global ordinals ra sao.

### 9.2. Text field và fielddata

Terms aggregation trên text field thường bị vô hiệu theo mặc định. Nếu bật fielddata, Elasticsearch có thể nạp các analyzed terms vào heap.

Ví dụ mapping:

~~~json
{
  "title": {
    "type": "text",
    "fielddata": true
  }
}
~~~

Cấu hình này có thể làm heap tăng mạnh, nhất là field có nhiều token và document lớn. Với facet theo giá trị nguyên vẹn như brand, category, SKU, nên dùng keyword field hoặc keyword multi-field thay vì bật fielddata cho text.

### 9.3. eager_global_ordinals là trade-off

Có thể bật eager_global_ordinals trên field keyword để xây global ordinals trong quá trình refresh thay vì đợi truy vấn đầu tiên cần dùng. Điều này có thể giảm độ trễ search đầu tiên sau refresh nhưng chuyển chi phí sang refresh/indexing và vẫn cần memory để giữ ordinals.

Không bật cho mọi field. Chỉ cân nhắc trên field có aggregation thường xuyên và đo refresh latency, heap và search latency.

## 10. Circuit breakers trong Elasticsearch

### 10.1. Circuit breaker là gì?

Circuit breaker theo dõi ước lượng memory của một số hoạt động. Nếu thao tác mới có nguy cơ vượt giới hạn, Elasticsearch từ chối request thay vì tiếp tục sử dụng heap và có thể làm node gặp OutOfMemoryError.

Circuit breakers không theo dõi mọi allocation trong JVM. Chúng là cơ chế bảo vệ có giới hạn, không phải cam kết node sẽ không bao giờ thiếu bộ nhớ.

Các breaker quan trọng khi xử lý aggregation:

- **Request breaker:** theo dõi cấu trúc bộ nhớ theo request, ví dụ một số cấu trúc dùng để tính aggregation.
- **Fielddata breaker:** theo dõi ước lượng bộ nhớ cần để nạp fielddata/global ordinals.
- **Parent breaker:** giới hạn tổng bộ nhớ được theo dõi bởi các breaker con hoặc mức sử dụng bộ nhớ thực tùy cấu hình.
- **In-flight requests breaker:** theo dõi bộ nhớ cho request đang được đọc từ network layer; có liên quan tới payload lớn.

### 10.2. Request circuit breaker

Request breaker bảo vệ các cấu trúc dữ liệu tồn tại trong quá trình xử lý một request, chẳng hạn memory để tính một số aggregations.

Setting chính:

~~~text
indices.breaker.request.limit
indices.breaker.request.overhead
~~~

Giới hạn mặc định hiện hành thường là 60% JVM heap. Đây là giá trị cấu hình mặc định của Elasticsearch, không phải quota riêng cho mỗi request và không có nghĩa một request luôn được phép sử dụng 60% heap. Nhiều request đồng thời có thể cùng gây áp lực lên parent breaker.

Nếu một aggregation request cần quá nhiều memory, request breaker có thể từ chối nó.

### 10.3. Fielddata circuit breaker

Fielddata breaker bảo vệ memory cần thiết để nạp fielddata vào cache:

~~~text
indices.breaker.fielddata.limit
indices.breaker.fielddata.overhead
~~~

Giới hạn mặc định hiện hành thường là 40% JVM heap. Nếu việc nạp fielddata/global ordinals làm vượt ngưỡng ước lượng, thao tác bị từ chối.

Đây là lý do không nên bật fielddata trên text field chỉ để tiện làm terms aggregation hoặc sort.

### 10.4. Parent circuit breaker

Parent breaker kiểm soát tổng mức memory được theo dõi. Khi use_real_memory = true, default limit hiện hành thường là 95% JVM heap; khi false, default thường là 70%.

Setting:

~~~text
indices.breaker.total.use_real_memory
indices.breaker.total.limit
~~~

Parent breaker là lớp bảo vệ tổng thể. Các breaker con không phải các phần heap được chia cứng và độc lập; tổng hoạt động trên node có thể khiến parent breaker trip ngay cả khi một breaker con riêng lẻ chưa đạt giới hạn của nó.

### 10.5. In-flight requests breaker

In-flight requests breaker bảo vệ memory dùng để đọc request từ network:

~~~text
network.breaker.inflight_requests.limit
network.breaker.inflight_requests.overhead
~~~

Payload search hoặc bulk rất lớn có thể góp phần gây áp lực ở tầng này. Giảm request body, giới hạn số document/field, batch nhỏ hơn và kiểm soát concurrency là các cách xử lý thực tế.

### 10.6. Các giá trị mặc định chỉ là điểm khởi đầu

Các giá trị breaker có thể thay đổi theo phiên bản, cấu hình và môi trường managed. Hãy kiểm tra cluster thực tế bằng Cluster Settings API và tài liệu của phiên bản đang chạy.

Không cộng 60% request + 40% fielddata + 95% parent rồi kết luận tổng heap được cấp phát như vậy. Các breaker có phạm vi theo dõi khác nhau và parent breaker kiểm soát mức tổng.

## 11. Nhận biết circuit_breaking_exception

### 11.1. Response lỗi thường gặp

Khi breaker trip, Elasticsearch thường từ chối request với HTTP 429 và error type circuit_breaking_exception.

Ví dụ:

~~~json
{
  "error": {
    "type": "circuit_breaking_exception",
    "reason": "[parent] Data too large, data for [<request>] would be [123848638/118.1mb], which is larger than the limit of [123273216/117.5mb], real usage: [120182112/114.6mb], new bytes reserved: [3666526/3.4mb]",
    "bytes_wanted": 123848638,
    "bytes_limit": 123273216
  },
  "status": 429
}
~~~

Tên breaker trong reason có thể là parent, request, fielddata hoặc loại khác. Các trường và cách trình bày cụ thể phụ thuộc phiên bản.

Thông tin hữu ích:

- Breaker nào đã trip.
- Ước lượng memory sau thao tác.
- Giới hạn memory.
- Real usage nếu breaker có theo dõi.
- Bytes mới được reserve.
- Node và request pattern tại thời điểm lỗi.

### 11.2. Không retry vô hạn

Nếu một request aggregation quá lớn bị từ chối, gửi lại y nguyên ngay lập tức thường tạo cùng lỗi và làm tải tăng thêm.

Ứng dụng nên:

1. Nhận diện circuit_breaking_exception.
2. Ghi log request fingerprint, aggregation shape và node/breaker nếu có.
3. Trả lỗi có thể xử lý cho client hoặc chuyển sang truy vấn ít tốn kém hơn.
4. Không tự động retry liên tục.
5. Chỉ retry có giới hạn và backoff khi có cơ sở cho rằng áp lực tạm thời đã giảm.
6. Theo dõi tỷ lệ breaker trip và heap pressure.

### 11.3. Circuit breaker khác too_many_buckets_exception

| Lỗi | Nguyên nhân | Hướng xử lý chính |
|---|---|---|
| too_many_buckets_exception | Vượt search.max_buckets | Giảm số bucket hoặc phân trang composite |
| circuit_breaking_exception | Ước lượng memory vượt breaker | Giảm memory/request pressure và concurrency |
| search_phase_execution_exception | Lỗi trong query/aggregation phase | Đọc root cause và shard failures |
| timeout | Không hoàn tất trong thời gian cho phép | Tối ưu query, giới hạn phạm vi, điều chỉnh deadline có chủ đích |
| rejected_execution_exception | Thread pool/queue từ chối công việc | Giảm concurrency, xử lý backpressure và kiểm tra cluster load |

Đừng thay đổi breaker limit để chữa too_many_buckets_exception. Đừng chỉ giảm search.max_buckets nếu lỗi thật sự là fielddata hoặc request memory.

## 12. Chẩn đoán memory và breaker

### 12.1. Xem breaker statistics

~~~http
GET /_nodes/stats/breaker
~~~

Các trường quan trọng trong từng breaker:

- estimated_size_in_bytes: memory đang được ước lượng.
- limit_size_in_bytes: giới hạn của breaker.
- overhead: hệ số nhân ước lượng.
- tripped: số lần breaker đã từ chối thao tác.

So sánh giữa các node để tìm node chịu áp lực cao. Một node có nhiều shard hoặc dữ liệu skew có thể trip thường xuyên hơn node khác.

### 12.2. Xem JVM heap

~~~http
GET /_nodes/stats/jvm
~~~

Theo dõi:

- heap_used_percent.
- heap_used_in_bytes.
- heap_max_in_bytes.
- Garbage collection count/time.
- Các chỉ số JVM liên quan theo phiên bản.

Heap pressure tăng kéo dài có thể làm search latency tăng, GC liên tục và breaker trip. Đừng chỉ nhìn một snapshot; theo dõi chuỗi thời gian trong lúc chạy workload đại diện.

### 12.3. Xem fielddata và global ordinals

~~~http
GET /_cat/fielddata?v&bytes=mb
~~~

~~~http
GET /_nodes/stats/indices/fielddata?fields=*
~~~

Tìm field có memory cao bất thường. Đối chiếu với mapping và query aggregation đang sử dụng field đó.

### 12.4. Xem cluster settings

~~~http
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Kiểm tra các setting như:

- search.max_buckets.
- indices.breaker.request.limit.
- indices.breaker.fielddata.limit.
- indices.breaker.total.limit.
- indices.breaker.total.use_real_memory.
- network.breaker.inflight_requests.limit.

Một số setting là static, một số dynamic; không thay đổi bằng API nếu tài liệu phiên bản hoặc quyền triển khai không cho phép.

### 12.5. Theo dõi node và shard

~~~http
GET /_cat/nodes?v&h=name,heap.percent,ram.percent,cpu,load_1m
~~~

~~~http
GET /_cat/shards?v
~~~

Đánh giá:

- Heap trên từng node.
- Số shard trên node.
- Shard lớn hoặc lệch dữ liệu.
- Search queue và rejections qua node stats/thread pool.
- Indexing/merge activity cùng thời điểm aggregation chạy.
- Request fan-out tới bao nhiêu shard.

Một aggregation query gửi tới nhiều shard có thể cần reduce nhiều dữ liệu trung gian ở coordinating node. Thiết kế shard và concurrency ảnh hưởng trực tiếp tới chi phí.

## 13. Cách giảm bucket và memory pressure

### 13.1. Giảm cardinality ở đầu vào

- Filter theo tenant, status, thời gian và loại document.
- Chỉ aggregate trên field có ý nghĩa cho dashboard.
- Tránh bucket theo ID ngẫu nhiên hoặc giá trị gần như duy nhất nếu không cần.
- Chuẩn hóa dữ liệu trước khi index.
- Dùng keyword/numeric/date field đúng mục đích.
- Giữ danh sách dimension hiển thị ở UI có giới hạn.

### 13.2. Giảm kích thước bucket tree

- Giảm terms.size.
- Chỉ thêm sub-aggregation thật sự cần.
- Không lồng nhiều terms size lớn.
- Dùng range hoặc filters cho các nhóm nghiệp vụ cố định.
- Dùng date interval thô hơn ở dashboard tổng quan.
- Giới hạn extended_bounds và hard_bounds.
- Không tạo hàng nghìn bucket rỗng khi UI chỉ hiển thị vài tuần.

### 13.3. Phân trang thay vì lấy toàn bộ

Dùng composite khi cần duyệt toàn bộ giá trị/tổ hợp. Chọn page size nhỏ vừa phải, copy after_key và giữ query/sources cố định. Đừng giữ tất cả buckets trong memory của ứng dụng nếu có thể xử lý/ghi từng trang theo luồng.

Composite vẫn tốn tài nguyên; load test và giới hạn concurrency cho export.

### 13.4. Chọn metric phù hợp

- Dùng cardinality cho distinct count ước lượng khi sai số được chấp nhận.
- Dùng sum/avg/min/max thay vì scripted_metric nếu công thức đơn giản.
- Dùng top_metrics thay top_hits khi chỉ cần vài field metric từ document đại diện.
- Tránh lưu toàn bộ document vào state của scripted_metric.
- Đặt precision_threshold hợp lý.
- Không bật fielddata trên text nếu keyword subfield đáp ứng yêu cầu.

### 13.5. Giới hạn concurrency

Ngay cả khi một request đơn lẻ nằm dưới breaker limit, nhiều aggregation requests đồng thời có thể làm tổng memory vượt ngưỡng.

Ứng dụng nên:

- Giới hạn số dashboard/export requests đồng thời.
- Dùng queue hoặc semaphore cho tác vụ analytics nặng.
- Đặt timeout và cancellation.
- Áp rate limit theo tenant/user.
- Tách workload search tương tác khỏi batch analytics nếu cần.
- Giới hạn kích thước request và số aggregation branches.
- Dùng backpressure khi cluster bắt đầu trả 429/rejections.

### 13.6. Không tăng breaker limit như bước đầu tiên

Tăng request/fielddata/parent breaker limit có thể cho phép thao tác sử dụng thêm heap và làm giảm khoảng an toàn trước OutOfMemoryError.

Trước khi thay đổi limit, phải xác định:

- Loại breaker trip.
- Request và aggregation gây lỗi.
- Heap usage trong thời gian dài.
- Số request đồng thời.
- Số shard tham gia.
- Global ordinals/fielddata đang dùng.
- Node có đủ RAM và heap sizing phù hợp không.
- Workload có thể giảm bucket hoặc phân trang không.

Nếu workload hợp lệ nhưng cluster thiếu capacity, giải pháp có thể là tăng tài nguyên/nodes hoặc điều chỉnh kiến trúc. Không che giấu query không giới hạn bằng cách tăng breaker.

## 14. REST lab: kiểm soát bucket và quan sát breaker

Lab dùng index riêng với dữ liệu giả. Cần Elasticsearch endpoint HTTPS và API key có quyền tạo index, bulk index, search và đọc node stats/cluster settings nếu muốn làm phần chẩn đoán. Không cố tình gây OutOfMemoryError hoặc làm breaker trip trên cluster dùng chung.

### 14.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_agg_limits_008"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Nếu index trùng tên đã tồn tại, chọn tên khác; không xóa index không rõ quyền sở hữu.

### 14.2. Tạo mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "category": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "customer_id": { "type": "keyword" },
        "status": { "type": "keyword" },
        "created_at": { "type": "date" },
        "price_minor": { "type": "long" },
        "tags": { "type": "keyword" }
      }
    }
  }'
~~~

### 14.3. Nạp dữ liệu mẫu

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"o-001"}}
{"order_id":"o-001","tenant_id":"tenant-a","category":"electronics","brand":"acme","customer_id":"c-001","status":"paid","created_at":"2026-11-01T10:00:00Z","price_minor":120000,"tags":["audio","sale"]}
{"index":{"_id":"o-002"}}
{"order_id":"o-002","tenant_id":"tenant-a","category":"electronics","brand":"acme","customer_id":"c-002","status":"paid","created_at":"2026-11-02T10:00:00Z","price_minor":180000,"tags":["audio"]}
{"index":{"_id":"o-003"}}
{"order_id":"o-003","tenant_id":"tenant-a","category":"electronics","brand":"beta","customer_id":"c-001","status":"paid","created_at":"2026-11-03T10:00:00Z","price_minor":220000,"tags":["mobile"]}
{"index":{"_id":"o-004"}}
{"order_id":"o-004","tenant_id":"tenant-a","category":"electronics","brand":"beta","customer_id":"c-003","status":"refunded","created_at":"2026-11-04T10:00:00Z","price_minor":90000,"tags":["mobile","sale"]}
{"index":{"_id":"o-005"}}
{"order_id":"o-005","tenant_id":"tenant-a","category":"electronics","brand":"delta","customer_id":"c-004","status":"paid","created_at":"2026-11-05T10:00:00Z","price_minor":310000,"tags":["computer"]}
{"index":{"_id":"o-006"}}
{"order_id":"o-006","tenant_id":"tenant-a","category":"home","brand":"acme","customer_id":"c-002","status":"paid","created_at":"2026-11-06T10:00:00Z","price_minor":450000,"tags":["home"]}
{"index":{"_id":"o-007"}}
{"order_id":"o-007","tenant_id":"tenant-a","category":"home","brand":"beta","customer_id":"c-005","status":"paid","created_at":"2026-11-07T10:00:00Z","price_minor":520000,"tags":["home","sale"]}
{"index":{"_id":"o-008"}}
{"order_id":"o-008","tenant_id":"tenant-a","category":"sports","brand":"acme","customer_id":"c-006","status":"paid","created_at":"2026-11-08T10:00:00Z","price_minor":650000,"tags":["sport"]}
{"index":{"_id":"o-009"}}
{"order_id":"o-009","tenant_id":"tenant-a","category":"sports","brand":"delta","customer_id":"c-001","status":"paid","created_at":"2026-11-09T10:00:00Z","price_minor":720000,"tags":["sport","sale"]}
{"index":{"_id":"o-010"}}
{"order_id":"o-010","tenant_id":"tenant-b","category":"electronics","brand":"zenith","customer_id":"c-007","status":"paid","created_at":"2026-11-10T10:00:00Z","price_minor":880000,"tags":["audio"]}
{"index":{"_id":"o-011"}}
{"order_id":"o-011","tenant_id":"tenant-a","category":"sports","brand":"delta","customer_id":"c-006","status":"paid","created_at":"2026-11-11T10:00:00Z","price_minor":930000,"tags":["sport"]}
{"index":{"_id":"o-012"}}
{"order_id":"o-012","tenant_id":"tenant-a","category":"electronics","brand":"zenith","customer_id":"c-008","status":"paid","created_at":"2026-11-12T10:00:00Z","price_minor":990000,"tags":["computer","sale"]}
NDJSON
~~~

Nếu bulk response không có lỗi và cả 12 thao tác thành công, _count dự kiến là 12.

### 14.4. Terms aggregation có giới hạn

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "paid" } }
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
          "by_brand": {
            "terms": {
              "field": "brand",
              "size": 10
            }
          }
        }
      }
    }
  }'
~~~

Kết quả chỉ có document tenant-a và paid. Category dự kiến gồm electronics, home và sports. Sub-aggregation brand được tính trong từng category. Vì corpus nhỏ nên số bucket thấp.

### 14.5. So sánh cardinality với terms

Cardinality:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "unique_customers_estimate": {
        "cardinality": {
          "field": "customer_id",
          "precision_threshold": 1000
        }
      }
    }
  }'
~~~

Kết quả ước lượng distinct customer_id trong tenant-a. Trong fixture nhỏ, kết quả có thể trùng chính xác với số khách hàng duy nhất, nhưng API vẫn có semantics ước lượng.

Nếu dùng terms để trả mọi customer_id, request sẽ tạo một bucket cho mỗi giá trị và có thể không phù hợp khi dữ liệu lớn.

### 14.6. Composite pagination theo category + brand

Trang đầu:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "category_brand": {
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
              "brand": {
                "terms": {
                  "field": "brand",
                  "order": "asc"
                }
              }
            }
          ]
        }
      }
    }
  }'
~~~

Với fixture này, trang đầu bắt đầu từ các tổ hợp theo thứ tự key category rồi brand. Copy object after_key trong response vào request sau:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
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
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "category": "electronics",
          "brand": "delta"
        }
      }
    }
  }
}
~~~

after trong ví dụ minh họa trang tiếp theo sau key electronics/delta. Trong thực hành, dùng đúng after_key của response trước; không suy ra giá trị từ bucket cuối nếu response cung cấp after_key khác.

### 14.7. Date histogram giới hạn một tháng

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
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
      "daily_orders": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "min_doc_count": 0,
          "extended_bounds": {
            "min": "2026-11-01T00:00:00Z",
            "max": "2026-11-30T00:00:00Z"
          },
          "hard_bounds": {
            "min": "2026-11-01T00:00:00Z",
            "max": "2026-11-30T00:00:00Z"
          }
        }
      }
    }
  }'
~~~

Response có thể chứa 30 daily buckets, kể cả ngày không có document. Thử mở rộng bounds thành nhiều năm và quan sát bucket count; không tạo workload lớn trên cluster dùng chung.

### 14.8. Đọc breaker stats và fielddata

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/breaker" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/fielddata?v&bytes=mb" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/jvm" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

So sánh estimated_size_in_bytes với limit_size_in_bytes và quan sát tripped. Không cố tình hạ breaker limit hoặc tạo hàng trăm nghìn buckets để làm cluster trip.

### 14.9. Đọc search.max_buckets

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/settings?include_defaults=true&flat_settings=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Tìm search.max_buckets và đối chiếu với thiết kế aggregation. Setting có thể nằm trong defaults nếu chưa được ghi thành persistent/transient override.

### 14.10. Dọn index lab

Chỉ chạy khi xác nhận index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh này xóa toàn bộ index. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 15. Java và Spring Data Elasticsearch

### 15.1. Thiết kế aggregation request theo ngân sách

Ở tầng ứng dụng, không nhận tùy ý terms size, composite page size, precision_threshold hoặc số tầng aggregation từ client. Định nghĩa giới hạn theo endpoint:

~~~java
public record AggregationLimits(
    int maxTermsBuckets,
    int compositePageSize,
    int maxDateBuckets,
    int maxFacetDimensions
) {}
~~~

Ví dụ validation:

~~~java
public void validate(AggregationRequest request, AggregationLimits limits) {
    if (request.termsSize() > limits.maxTermsBuckets()) {
        throw new IllegalArgumentException("terms size exceeds endpoint limit");
    }

    if (request.compositePageSize() > limits.compositePageSize()) {
        throw new IllegalArgumentException("composite page size exceeds endpoint limit");
    }

    if (request.facetDimensions().size() > limits.maxFacetDimensions()) {
        throw new IllegalArgumentException("too many aggregation dimensions");
    }
}
~~~

Đây là pseudocode minh họa. API cụ thể phụ thuộc DTO và Elasticsearch Java API Client version. Backend cần validate trước khi gửi request tới cluster.

### 15.2. Tách interactive analytics và export

Một endpoint dashboard thường cần top 10 category và vài metric. Một job export có thể cần duyệt hàng trăm nghìn tổ hợp category/brand.

Không nên dùng cùng một request shape:

- Dashboard: terms size nhỏ, date range ngắn, timeout ngắn và response gọn.
- Export: composite pagination, page size giới hạn, checkpoint after_key, concurrency thấp và thời gian chạy có kiểm soát.
- Báo cáo chính xác: xác định semantics count, tránh metric ước lượng nếu không được chấp nhận.

### 15.3. Xử lý breaker exception

Ứng dụng cần nhận diện:

- HTTP 429 và error type circuit_breaking_exception.
- HTTP 400 và too_many_buckets_exception.
- Timeout và shard failures.
- Rejected execution hoặc overload.

Không catch tất cả thành response rỗng. Log có cấu trúc gồm endpoint, aggregation type, bucket limits, page size, tenant scope và error type; tránh log dữ liệu nhạy cảm.

Với breaker exception, không retry ngay cùng payload vô hạn. Có thể trả lỗi tạm thời hoặc chuyển sang truy vấn đơn giản hơn theo chính sách sản phẩm.

### 15.4. Composite cursor trong Java

Lưu after_key nguyên vẹn từ response để dùng cho trang tiếp theo:

~~~java
public record AggregationCursor(
    String queryFingerprint,
    Map<String, Object> afterKey,
    String tenantId,
    Instant expiresAt
) {}
~~~

Cursor cần được ký hoặc mã hóa nếu gửi cho client. Backend xác minh query fingerprint, tenant, quyền và thời hạn trước khi dùng after_key.

Không tự dựng after_key từ bucket cuối. Không cho client sửa nguồn bucket, thứ tự hoặc tenant filter giữa các trang.

### 15.5. Spring Data Elasticsearch

Spring Data có các abstraction cho aggregation, nhưng khả năng biểu diễn composite, after_key và một số aggregation nâng cao phụ thuộc phiên bản. Khi cần kiểm soát chi tiết, có thể dùng Elasticsearch Java API Client trong repository adapter hoặc native query API tương thích.

Kiểm tra request JSON thực tế:

- terms size và shard_size.
- composite sources, size và after.
- date histogram interval/bounds.
- precision_threshold.
- size=0 nếu không cần hits.
- filter tenant/time range.
- response buckets và after_key.
- lỗi breaker và timeout.

Không giả định repository abstraction tự áp giới hạn bucket theo chính sách ứng dụng.

## 16. Benchmark và vận hành

### 16.1. Ma trận benchmark

| Run | Aggregation | Mục tiêu |
|---|---|---|
| A | terms size 10 | Baseline top buckets |
| B | terms size 100 | Tác động tăng bucket response |
| C | terms size 100 + shard_size tăng | Độ chính xác và chi phí candidate |
| D | cardinality threshold 1000 | Distinct count với memory có giới hạn |
| E | cardinality threshold 10000 | Đánh đổi precision và memory |
| F | composite size 100 | Chi phí phân trang bucket |
| G | date_histogram day trong 30 ngày | Bucket count theo thời gian |
| H | date_histogram hour trong 365 ngày | Tình huống bucket explosion |
| I | terms + top_hits | Tác động fetch và sub-aggregation |
| J | cùng request với concurrency tăng | Tác động parent/request breaker |

Giữ nguyên corpus, mapping, shard count và query nền khi so sánh. Chạy warm-up, lặp nhiều lần và ghi median/p95/p99.

### 16.2. Metrics cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Search took và client latency | Thời gian xử lý và thời gian người dùng chờ |
| Buckets returned | Kích thước bucket response |
| Request breaker estimated/limit | Áp lực memory theo request |
| Fielddata breaker estimated/limit | Áp lực fielddata/global ordinals |
| Parent breaker estimated/limit | Áp lực memory tổng |
| Breaker tripped count | Số lần thao tác bị từ chối |
| JVM heap used percent | Áp lực heap tổng |
| GC count/time | Chi phí thu gom rác |
| Fielddata/global ordinals memory | Field nào chiếm heap |
| Response bytes | Chi phí serialize/network |
| Shard count/fan-out | Công việc phân tán |
| Query concurrency | Tác động của nhiều request cùng lúc |
| Rejections | Dấu hiệu queue/thread pool quá tải |

Không chỉ benchmark request đơn lẻ. Production thường có nhiều user chạy dashboard, export và search đồng thời.

### 16.3. Slow logs và Profile API

Search slow logs có thể giúp tìm request aggregation tốn thời gian. Profile API có thể phân tích chi tiết query/aggregation execution trong một request, nhưng profiling có overhead và không phải công cụ đo production latency đại diện.

Dùng Profile để xác định nhánh aggregation nào tốn thời gian; dùng node stats và breaker stats để quan sát memory; sau đó benchmark lại không bật profile.

### 16.4. Ngưỡng vận hành

Không có một ngưỡng breaker hoặc heap chung cho mọi cluster. Thiết lập cảnh báo dựa trên:

- Heap pressure tăng kéo dài.
- Breaker trip tăng theo thời gian.
- Request breaker gần limit trong giờ cao điểm.
- Fielddata/global ordinals tăng đột biến sau mapping hoặc query change.
- Search latency p95/p99 vượt SLO.
- Rejections và thread pool queue tăng.
- Node mất cân bằng shard hoặc tải.

Nếu heap pressure cao kéo dài, ưu tiên tìm workload và memory source trước khi thay breaker limit.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| too_many_buckets_exception | Tổng bucket vượt search.max_buckets | Giảm size, bớt tầng, giới hạn interval hoặc composite |
| circuit_breaking_exception từ request breaker | Cấu trúc aggregation/request quá lớn | Giảm cardinality, sub-aggregations và concurrency |
| fielddata breaker trip | Text fielddata hoặc global ordinals lớn | Dùng keyword field, giảm field cardinality hoặc cache pressure |
| parent breaker trip | Tổng heap pressure từ nhiều hoạt động | Tìm node/workload, giảm concurrency và memory |
| terms count thiếu chính xác | shard_size/candidate local không đủ | Tăng shard_size có kiểm soát hoặc đổi cách đếm |
| terms response quá lớn | size quá cao | Giảm size hoặc dùng composite |
| date histogram tạo hàng chục nghìn bucket | Interval quá nhỏ, bounds quá rộng | Tăng interval, giới hạn range và bounds |
| cardinality tiêu thụ nhiều memory | precision_threshold cao hoặc nhiều agg đồng thời | Giảm threshold và số aggregation |
| aggregation text field chậm | Fielddata phải nạp vào heap | Dùng keyword subfield |
| bucket_sort không giảm memory | Parent buckets đã được tạo trước pipeline | Giảm parent size |
| size=0 vẫn circuit breaker | Aggregation vẫn tạo bucket và cấu trúc memory | Giảm aggregation complexity |
| request đơn chạy được nhưng concurrent request lỗi | Tổng memory vượt parent breaker | Giới hạn concurrency và backpressure |
| composite export quá chậm | Quá nhiều page hoặc page size không phù hợp | Benchmark page size, query filter và index design |
| heap tăng sau refresh | Global ordinals được xây lại hoặc fielddata tăng | Theo dõi refresh, field usage và eager ordinals |

### 17.1. Trình tự chẩn đoán

1. Phân loại lỗi: too_many_buckets_exception hay circuit_breaking_exception.
2. Xem search.max_buckets và tổng bucket tree dự kiến.
3. Kiểm tra terms size, shard_size và số tầng sub-aggregations.
4. Kiểm tra date histogram interval, min_doc_count và bounds.
5. Kiểm tra cardinality precision_threshold và số aggregation đồng thời.
6. Đọc _nodes/stats/breaker để xác định breaker trip.
7. Đọc JVM stats, fielddata stats và heap pressure.
8. Xác định node/shard và query pattern gây áp lực.
9. Giảm bucket, candidate, sub-aggregation hoặc concurrency.
10. Benchmark lại trên workload đại diện trước khi thay cluster settings.

## 18. Bài tập tự kiểm tra

1. Phân biệt bucket count với document count.
2. Nếu terms size=100, mỗi bucket có date_histogram 365 ngày, số bucket ngày tối đa theo ước lượng là bao nhiêu?
3. search.max_buckets giới hạn điều gì và mặc định hiện hành là bao nhiêu?
4. Vì sao size=0 không làm aggregation miễn phí?
5. Phân biệt terms size và shard_size.
6. Vì sao terms doc_count có thể xấp xỉ khi chạy trên nhiều shard?
7. sum_other_doc_count và doc_count_error_upper_bound cho biết điều gì?
8. Khi nào nên dùng filters aggregation thay terms?
9. Vì sao cardinality là lựa chọn tốt hơn terms khi chỉ cần distinct count ước lượng?
10. precision_threshold ảnh hưởng memory và accuracy như thế nào?
11. extended_bounds và hard_bounds khác nhau thế nào?
12. Vì sao date_histogram theo giờ trên nhiều năm có thể gây bucket explosion?
13. Composite aggregation giải quyết use case nào mà terms size lớn không phù hợp?
14. Vì sao phải dùng after_key trả về thay vì key của bucket cuối?
15. bucket_sort có giảm công việc tạo parent buckets không?
16. Phân biệt request, fielddata và parent circuit breakers.
17. circuit_breaking_exception thường trả HTTP status nào?
18. Vì sao không nên retry ngay cùng một aggregation request sau breaker trip?
19. Cách theo dõi breaker và fielddata memory bằng Node Stats API là gì?
20. Thiết kế chính sách giới hạn aggregation cho dashboard và export khác nhau như thế nào?

## 19. Checklist trước khi phát hành aggregation nặng

- [ ] Đã ước lượng số bucket cha, con và các nhánh song song.
- [ ] Tổng bucket dự kiến nằm dưới search.max_buckets với headroom.
- [ ] Terms size chỉ đủ số bucket UI cần.
- [ ] shard_size chỉ tăng khi cần cải thiện độ chính xác.
- [ ] Đã đánh giá doc_count_error_upper_bound và sum_other_doc_count.
- [ ] Query nền lọc tenant, trạng thái và khoảng thời gian phù hợp.
- [ ] Không aggregate trên text field bằng fielddata nếu keyword phù hợp.
- [ ] Cardinality precision_threshold được chọn theo yêu cầu accuracy.
- [ ] Date histogram interval, min_doc_count và bounds được giới hạn.
- [ ] Composite dùng page size vừa phải và after_key nguyên vẹn.
- [ ] Không dựa vào bucket_sort/bucket_selector để tránh tạo parent buckets.
- [ ] top_hits và nested sub-aggregations có giới hạn.
- [ ] Đã benchmark nhiều request đồng thời.
- [ ] Đã theo dõi request, fielddata và parent breaker stats.
- [ ] Đã theo dõi JVM heap, GC và shard skew.
- [ ] Có xử lý riêng cho too_many_buckets_exception và circuit_breaking_exception.
- [ ] Không retry vô hạn cùng request khi breaker trip.
- [ ] Không tăng breaker limits trước khi hiểu memory source và capacity.
- [ ] Export lớn được phân trang và có concurrency limit.
- [ ] Có regression tests cho bucket counts, after_key và error paths.

## 20. Tài liệu tham khảo chính thức

- [Elasticsearch — Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): search.max_buckets và các giới hạn search.
- [Elasticsearch — Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings): parent, request, fielddata và các breaker settings.
- [Elasticsearch — Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors): error response và cách chẩn đoán.
- [Elasticsearch — High JVM memory pressure](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure): xử lý heap pressure và query aggregation nặng.
- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): size, shard_size, count accuracy và fielddata.
- [Elasticsearch — Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation): HyperLogLog++, precision_threshold và memory trade-off.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): bucket pagination, sources và after_key.
- [Elasticsearch — Bucket sort aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-pipeline-bucket-sort-aggregation): pipeline execution sau parent buckets.
- [Elasticsearch — Field data cache settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings): fielddata/global ordinals cache.
- [Elasticsearch — Get node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): breaker, JVM và fielddata metrics.

**Ghi nhớ:** search.max_buckets giới hạn số bucket của response; circuit breakers bảo vệ memory được ước lượng ở các hoạt động khác nhau. Hãy giảm cardinality, size và số tầng bucket, giới hạn date ranges, dùng composite để duyệt bucket lớn, theo dõi fielddata/global ordinals và breaker stats, rồi mới cân nhắc thay đổi capacity của cluster.
