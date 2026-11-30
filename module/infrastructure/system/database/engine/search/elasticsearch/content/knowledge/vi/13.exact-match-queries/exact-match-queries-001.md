# Cấu trúc Search API và Query DSL

## 1. Search API và Query DSL giải quyết việc gì?

Trong chương **Truy vấn chính xác** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta cần hiểu cách gửi một yêu cầu tìm kiếm và mô tả điều kiện bằng JSON. Elasticsearch cung cấp khả năng lập chỉ mục và tìm kiếm toàn văn, phân tích document, relevance scoring, aggregation, vector search, đồng thời hỗ trợ quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

Khi ứng dụng cần tìm một sản phẩm theo SKU, lấy đơn hàng theo trạng thái, lọc bản ghi theo khoảng thời gian hoặc tìm tên sản phẩm theo từ khóa, nó gửi một **Search API request** tới Elasticsearch. Phần body thường chứa một biểu thức **Query DSL** để mô tả điều kiện tìm kiếm.

Hai khái niệm có liên quan nhưng không đồng nhất:

- **Search API** là HTTP API nhận yêu cầu tìm kiếm, xác định index đích, các tùy chọn phân trang, sort, source filtering, timeout, aggregation và trả về response.
- **Query DSL** là ngôn ngữ truy vấn dạng JSON được đặt trong body của Search API. Nó mô tả document nào phù hợp và cách kết hợp điều kiện.
- **Term-level query** là nhóm query kiểm tra giá trị đã được lập chỉ mục theo các tiêu chí như term, danh sách term, ID, tồn tại trường hoặc khoảng giá trị. Đây là nhóm thường dùng cho exact lookup và filter.
- **Full-text query** như `match` phân tích văn bản theo analyzer để tìm nội dung gần với từ khóa người dùng nhập.

Ví dụ một ứng dụng cần tìm SKU chính xác `HP-0007/XL` trong index `products`:

```http
POST /products/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

HTTP endpoint `/_search` thuộc Search API; object `query` và `term` thuộc Query DSL. Việc query có thực sự khớp chính xác hay không còn phụ thuộc **mapping của field `sku`**, dữ liệu được gửi khi index và normalizer (nếu có).

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc cấu trúc một Search API request gồm HTTP method, path, query parameters và JSON body.
2. Phân biệt Search API với Query DSL và các nhóm query.
3. Viết query cho exact match bằng `term`, `terms`, `ids` và các filter cần thiết.
4. Kết hợp điều kiện bằng `bool` với `must`, `filter`, `should` và `must_not`.
5. Đọc response qua `hits`, `_score`, `_source`, `_shards`, `timed_out` và `aggregations`.
6. Sử dụng sort, source filtering và pagination đúng mục đích.
7. Biết cách kiểm tra mapping, validate query, explain và profile khi truy vấn không cho kết quả mong muốn.
8. Tránh nhầm lẫn giữa exact match, full-text search, query-string syntax và bảo mật truy vấn.

## 2. Cấu trúc một Search API request

Một yêu cầu tìm kiếm REST cơ bản có dạng:

```http
POST /<index-or-alias>/_search
{
  "query": {
    "...": {}
  }
}
```

Có thể phân tích thành bốn phần:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| HTTP method | `POST` hoặc `GET` | Gửi yêu cầu tìm kiếm |
| Endpoint | `/products/_search` | Chọn index, alias hoặc phạm vi index |
| Query parameters | `?routing=tenant-01`, `?allow_partial_search_results=false` | Điều chỉnh cách thực thi request |
| Request body | `{"query": {...}, "size": 10}` | Query DSL và các tùy chọn search |

Trong ví dụ thực tế:

```http
POST /products/_search?allow_partial_search_results=false
{
  "size": 10,
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

Request trên tìm tối đa 10 document có `category` khớp term `audio`. Tham số `allow_partial_search_results=false` yêu cầu request thất bại nếu không thể trả kết quả đầy đủ theo điều kiện shard; chính sách phù hợp tùy yêu cầu nghiệp vụ.

### 2.1. GET hay POST?

Search API hỗ trợ cả GET và POST trong nhiều trường hợp. POST là lựa chọn phổ biến khi query có JSON body vì tương thích tốt với HTTP client, proxy và công cụ kiểm thử. Một số client/proxy không xử lý GET body thống nhất, dù Elasticsearch có thể chấp nhận request GET có body.

Ví dụ POST:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

Ví dụ GET có body trong Dev Tools:

```http
GET /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

Đối với ứng dụng, ưu tiên HTTP method và cách gửi body được client/server/proxy hỗ trợ rõ ràng. Không nhét Query DSL phức tạp vào URL bằng cách tự nối chuỗi.

### 2.2. Chọn index đích

Search API có thể tìm trên một index:

```http
POST /products/_search
```

Hoặc nhiều index trong cùng cluster:

```http
POST /products-2025,products-2026/_search
```

Hoặc dùng wildcard:

```http
POST /products-*/_search
```

Hoặc alias:

```http
POST /products-read/_search
```

Index/alias được chọn trên URL xác định tập dữ liệu có thể được truy vấn. Một Query DSL giống nhau nhưng dùng index khác có thể trả kết quả khác do dữ liệu, mapping, analyzer, shard và quyền truy cập khác nhau.

**Không nhầm nhiều index với Multi Search API:** `/a,b/_search` chạy một search logic trên tập index đã chọn; `/_msearch` nhận nhiều cặp header/body và trả nhiều response search độc lập.

### 2.3. Endpoint không có index

```http
POST /_search
{
  "query": {
    "match_all": {}
  }
}
```

Khi không ghi index trong path, phạm vi index được quyết định theo quy tắc mặc định và quyền của user/request. Trong ứng dụng nghiệp vụ, nên chỉ định index hoặc alias rõ ràng để tránh truy vấn rộng ngoài dự kiến.

## 3. Cấu trúc request body: Query DSL nằm ở đâu?

Một Search API body có thể chứa nhiều nhóm tùy chọn ở cấp cao nhất:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  },
  "from": 0,
  "size": 10,
  "sort": [
    { "price": "asc" }
  ],
  "_source": ["sku", "name", "price"],
  "track_total_hits": true,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Các thành phần thường gặp:

| Thành phần cấp cao nhất | Mục đích |
| --- | --- |
| `query` | Điều kiện chọn document bằng Query DSL |
| `from` | Vị trí bắt đầu của phân trang offset |
| `size` | Số hit tối đa cần trả về |
| `sort` | Quy tắc sắp xếp kết quả |
| `_source` | Chọn trường source cần trả về |
| `track_total_hits` | Kiểm soát việc đếm tổng số hit |
| `aggs` / `aggregations` | Tính thống kê, bucket hoặc metric |
| `highlight` | Trả đoạn văn bản có đánh dấu phần khớp |
| `timeout` | Giới hạn thời gian thực thi search theo semantics của API |
| `post_filter` | Lọc hits sau khi aggregation đã được tính theo query context |
| `suggest` | Gợi ý hoàn thành/từ khóa theo cấu hình |

Không phải mọi request đều cần tất cả các phần. Hãy gửi những tùy chọn phục vụ yêu cầu cụ thể; body quá phức tạp có thể làm tăng tài nguyên và khó chẩn đoán.

### 3.1. Query object là một cây biểu thức

Query DSL có cấu trúc JSON lồng nhau. Mỗi query thường là một object có tên query làm key:

```json
{
  "term": {
    "category": "audio"
  }
}
```

Query phức hợp như `bool` chứa các query con:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "name": "tai nghe"
        }
      }
    ],
    "filter": [
      {
        "term": {
          "category": "audio"
        }
      }
    ]
  }
}
```

Có thể đọc từ ngoài vào trong:

1. `bool` là query kết hợp.
2. `must` chứa điều kiện full-text phải khớp và có thể đóng góp vào score.
3. `filter` chứa điều kiện category bắt buộc nhưng không đóng góp vào score.
4. Một document phải thỏa các điều kiện bắt buộc để xuất hiện trong kết quả.

### 3.2. Query DSL không phải SQL

Query DSL không dùng trực tiếp cú pháp `SELECT ... WHERE ...`. Thay vào đó, nó biểu diễn điều kiện dưới dạng object JSON. Ví dụ:

SQL tương đương về ý tưởng:

```sql
SELECT *
FROM products
WHERE category = 'audio'
  AND price <= 2000000;
```

Query DSL:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

Đây là so sánh về mục tiêu lọc dữ liệu, không phải khẳng định hai engine có cùng transaction, join, null semantics hay kế hoạch thực thi.

## 4. Chuẩn bị mapping để exact query hoạt động đúng

Exact query phụ thuộc mapping. Một chuỗi định danh thường cần `keyword`; tên/mô tả cần `text`; giá và tồn kho cần kiểu số; ngày cần `date`.

Tạo index lab:

```http
PUT /products-search-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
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
      "price": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Tạo document mẫu:

```http
PUT /products-search-lab/_doc/1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "brand": "Acme Audio",
  "price": 1490000,
  "stock": 12,
  "available": true,
  "created_at": "2026-11-01T09:00:00Z"
}

PUT /products-search-lab/_doc/2?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "name": "Tai nghe chụp tai",
  "category": "audio",
  "brand": "Sound Lab",
  "price": 990000,
  "stock": 8,
  "available": true,
  "created_at": "2026-11-02T09:00:00Z"
}

PUT /products-search-lab/_doc/3?refresh=wait_for
{
  "sku": "KB-0010",
  "name": "Bàn phím cơ không dây",
  "category": "accessories",
  "brand": "Key Works",
  "price": 890000,
  "stock": 5,
  "available": true,
  "created_at": "2026-11-03T09:00:00Z"
}

PUT /products-search-lab/_doc/4?refresh=wait_for
{
  "sku": "HP-0007/XL-B",
  "name": "Tai nghe Bluetooth phiên bản màu đen",
  "category": "audio",
  "brand": "Acme Audio",
  "price": 1590000,
  "stock": 0,
  "available": false,
  "created_at": "2026-11-04T09:00:00Z"
}
```

Trong lab, `refresh=wait_for` giúp document có thể tìm thấy ngay sau khi ghi. Khi ingest nhiều dữ liệu production, không nên ép refresh sau từng document.

### 4.1. Kiểm tra mapping trước khi viết query

```http
GET /products-search-lab/_mapping
```

Xác minh:

- `sku`, `category`, `brand` là `keyword`.
- `name` là `text`, còn `name.keyword` là subfield `keyword`.
- `price` là `long` và `stock` là `integer`.
- `available` là `boolean`.
- `created_at` là `date`.

Nếu `category` bị dynamic mapping thành `text`, query exact có thể cần dùng `category.keyword` (nếu mapping tạo subfield đó). Nhưng giải pháp tốt hơn cho schema nghiệp vụ ổn định là khai báo explicit mapping ngay từ đầu.

### 4.2. `_source` và indexed value là hai khái niệm

`_source` chứa nội dung document nguồn được lưu theo cấu hình index. Inverted index, doc values và các cấu trúc Lucene phục vụ query có cách biểu diễn riêng.

Ví dụ, một keyword field có normalizer có thể được lập chỉ mục dưới dạng lowercase trong khi `_source` vẫn giữ chữ hoa. Do đó, exact match là so khớp theo **term đã lập chỉ mục và quy tắc mapping**, không nhất thiết là so sánh byte-for-byte với JSON source.

## 5. Query context và filter context

Elasticsearch phân biệt hai ngữ cảnh quan trọng:

- **Query context:** đánh giá document phù hợp đến mức nào; kết quả có thể nhận `_score` để xếp hạng.
- **Filter context:** đánh giá document có thỏa điều kiện hay không; không tính điểm relevance từ điều kiện đó.

Ví dụ tìm tên có từ “tai nghe” và chỉ lấy sản phẩm thuộc category audio:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ]
    }
  }
}
```

`match` trong `must` tạo điều kiện full-text và tham gia tính score. `term` trong `filter` giới hạn kết quả theo category mà không cộng điểm relevance.

### 5.1. Khi nào nên dùng filter?

Các điều kiện như:

- `tenant_id` hoặc `customer_id`.
- `status` hoặc `category`.
- Khoảng giá, thời gian.
- Trạng thái còn hàng.
- Mã quốc gia hoặc loại document.

thường là điều kiện lọc bắt buộc, không phải tín hiệu relevance. Vì vậy, `filter` thường phù hợp.

Filter context có thể được cache khi điều kiện và workload đáp ứng các tiêu chí cache, nhưng **không bảo đảm mọi filter luôn được cache**. Không nên dùng `filter` chỉ với kỳ vọng một query chắc chắn nhanh hơn; hãy đo.

### 5.2. Khi nào nên dùng query context?

Dùng query context khi mức độ khớp có ý nghĩa xếp hạng:

- Tên sản phẩm khớp từ khóa.
- Mô tả chứa nội dung liên quan.
- Các từ xuất hiện gần nhau hoặc có trọng số khác nhau.
- Một tín hiệu tìm kiếm nên đóng góp vào `_score`.

Một exact term query vẫn có thể nằm trong query context, nhưng nếu chỉ cần điều kiện có/không và không cần score, đặt nó vào `filter` thường rõ nghĩa hơn.

## 6. `bool`: kết hợp các điều kiện

`bool` là query phức hợp quan trọng để ghép nhiều điều kiện.

| Mệnh đề | Ý nghĩa | Có ảnh hưởng score? |
| --- | --- | --- |
| `must` | Document phải khớp query con | Có |
| `filter` | Document phải khớp query con | Không |
| `should` | Query con nên khớp; có thể tăng score hoặc trở thành điều kiện tùy ngữ cảnh | Có thể |
| `must_not` | Document không được khớp query con | Không |

### 6.1. Ví dụ kết hợp must và filter

Tìm sản phẩm tên có từ “bluetooth”, category audio, giá không quá 2.000.000 và còn hàng:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2000000
            }
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
```

Kết quả phải thỏa cả ba filter và query full-text. Document `1` và `4` có tên khớp, category audio và giá trong ngưỡng; nhưng `4` không còn hàng nên bị loại. Kết quả dự kiến chỉ còn document `1`.

### 6.2. `should` và minimum_should_match

`should` có thể dùng để thể hiện các điều kiện ưu tiên:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": "Acme Audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1200000
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Với `minimum_should_match: 1`, document phải khớp ít nhất một query trong `should`. Nếu bỏ thiết lập này, mặc định phụ thuộc việc `bool` có `must`/`filter` hay không: khi có một trong các mệnh đề đó, `should` thường chỉ đóng vai trò tùy chọn tăng score; khi chỉ có `should`, ít nhất một điều kiện phải khớp.

Khi nghiệp vụ yêu cầu “phải thỏa một trong các điều kiện A/B”, hãy đặt `minimum_should_match` rõ ràng để tránh kết quả rộng hơn dự kiến.

### 6.3. `must_not` loại trừ document

Ví dụ tìm sản phẩm audio nhưng loại sản phẩm hết hàng:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "available": false
          }
        }
      ]
    }
  }
}
```

`must_not` hoạt động trong filter context. Nếu field có thể thiếu hoặc null, hãy xác định rõ nghiệp vụ: query `must_not term false` có thể bao gồm cả document không có field `available`.

## 7. Term-level query: tìm theo giá trị đã lập chỉ mục

**Term-level queries** phù hợp với các giá trị cần so khớp theo term như keyword, ID, trạng thái, mã hoặc số. Nhóm này không tự phân tích chuỗi thành từ theo cách full-text query thường làm.

### 7.1. `term`: một giá trị chính xác

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "HP-0007/XL"
      }
    }
  }
}
```

Kết quả dự kiến chỉ có document `1`. Dấu gạch nối, gạch chéo và số 0 đầu thuộc chuỗi SKU; mapping `keyword` giữ chúng như một giá trị.

Có thể viết ngắn:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

Dạng object `{"value": ...}` hữu ích khi cần thêm tùy chọn query như `boost`. Dạng ngắn phù hợp cho điều kiện đơn giản.

**Chú ý với `text`:** không dùng `term` để tìm một từ trên field `text` nếu không hiểu analyzer đã tạo term nào. Ví dụ `name` được phân tích thành token, còn `name.keyword` là toàn chuỗi keyword. Nếu cần full-text, dùng `match` trên `name`; nếu cần exact toàn tên, dùng `term` trên `name.keyword`.

### 7.2. `terms`: khớp một trong nhiều giá trị

```http
POST /products-search-lab/_search
{
  "query": {
    "terms": {
      "sku": [
        "HP-0007/XL",
        "KB-0010"
      ]
    }
  }
}
```

Query khớp document có SKU bằng một trong hai giá trị. `terms` là phép “OR” theo các term của cùng field; nó không phân tích mỗi giá trị thành từ.

Với danh sách lớn, cần giới hạn số phần tử và kích thước request theo nhu cầu. Nếu danh sách được lấy từ kết quả của một query khác, có thể nghiên cứu terms lookup theo API/phiên bản hỗ trợ, nhưng phải quản lý quyền và kích thước dữ liệu tham chiếu.

### 7.3. `terms_set`: yêu cầu một số lượng term tối thiểu

Khi document chứa một mảng keyword và nghiệp vụ yêu cầu khớp ít nhất N giá trị trong danh sách, `terms_set` có thể phù hợp. Ví dụ, một sản phẩm có danh sách tính năng:

```json
{
  "features": ["bluetooth", "noise-cancelling", "wireless"]
}
```

Query `terms_set` hỗ trợ kiểm tra số term khớp theo ngưỡng cố định hoặc ngưỡng lấy từ một field trong document. Cú pháp chi tiết cần được thiết kế theo mapping và yêu cầu cụ thể; không dùng `terms` nếu bài toán thực sự cần đếm số giá trị khớp.

### 7.4. `ids`: tìm theo Elasticsearch document ID

```http
POST /products-search-lab/_search
{
  "query": {
    "ids": {
      "values": ["1", "3"]
    }
  }
}
```

`ids` tìm theo `_id` của document. Cần phân biệt:

- `_id` là định danh document trong index.
- `sku` là mã sản phẩm trong dữ liệu nghiệp vụ.
- Hai document có thể có cùng SKU nếu ứng dụng không đặt quy tắc ngăn trùng, nhưng chúng vẫn có `_id` khác nhau.

Không mặc định `_id` chính là SKU hoặc primary key từ database. Quy ước đó phải do ứng dụng triển khai.

## 8. Những query hỗ trợ lọc chính xác khác

### 8.1. `exists`: field có giá trị được lập chỉ mục hay không?

```http
POST /products-search-lab/_search
{
  "query": {
    "exists": {
      "field": "brand"
    }
  }
}
```

`exists` kiểm tra field có giá trị hiện diện trong index theo semantics của Elasticsearch. Nó không chỉ đơn giản kiểm tra key có xuất hiện trong JSON nguồn hay không. Một field có thể không được xem là tồn tại trong index nếu giá trị null, mảng rỗng, bị bỏ qua bởi mapping hoặc không được lập chỉ mục.

Ví dụ lọc document có trường `stock`:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "stock"
          }
        }
      ]
    }
  }
}
```

### 8.2. `range`: lọc theo khoảng giá trị

```http
POST /products-search-lab/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 900000,
        "lte": 1500000
      }
    }
  }
}
```

Các toán tử thường dùng:

| Toán tử | Ý nghĩa |
| --- | --- |
| `gt` | Lớn hơn |
| `gte` | Lớn hơn hoặc bằng |
| `lt` | Nhỏ hơn |
| `lte` | Nhỏ hơn hoặc bằng |

Range query phù hợp với số, ngày và các kiểu field hỗ trợ range. Không so sánh số bằng cách lưu thành keyword rồi kỳ vọng thứ tự từ điển tương đương thứ tự số học.

Ví dụ lọc thời gian:

```http
POST /products-search-lab/_search
{
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  }
}
```

Dùng khoảng nửa mở `[gte, lt)` giúp tránh chồng lấn ranh giới khi phân chia theo tháng. Múi giờ và định dạng ngày phải nhất quán giữa ứng dụng và index.

### 8.3. `prefix`: giá trị bắt đầu bằng chuỗi

```http
POST /products-search-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-0007"
      }
    }
  }
}
```

`prefix` phù hợp khi người dùng nhập một phần đầu của mã. Nó không phải exact match toàn chuỗi. Trên dữ liệu lớn, prefix query có chi phí phụ thuộc index, term dictionary và thiết lập; cần benchmark, cân nhắc prefix optimization hoặc thiết kế autocomplete chuyên dụng.

### 8.4. `wildcard` và `regexp`: pattern query

```http
POST /products-search-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-0007*"
      }
    }
  }
}
```

Wildcard cho phép pattern như `*` và `?`. Pattern có wildcard ở đầu hoặc regexp phức tạp có thể phải xét rất nhiều term và tốn CPU. Một số query dạng này được coi là expensive query và có thể bị hạn chế theo cấu hình cluster.

Nếu yêu cầu chỉ là exact lookup, dùng `term`; không dùng wildcard chỉ vì nó “có thể tìm được” chuỗi.

## 9. Phân biệt exact match với full-text search

Hai loại truy vấn có semantics khác nhau:

| Yêu cầu | Mapping phù hợp | Query phù hợp |
| --- | --- | --- |
| SKU bằng đúng `HP-0007/XL` | `keyword` | `term` |
| Category thuộc `audio` hoặc `accessories` | `keyword` | `terms` |
| Tên có các từ liên quan đến “tai nghe” | `text` | `match` |
| Mô tả chứa cụm từ gần đúng | `text` | `match_phrase` |
| Giá từ 900.000 đến 1.500.000 | Kiểu số | `range` |
| Ngày tạo trong tháng 11 | `date` | `range` |
| Document có field `brand` | Field phù hợp | `exists` |

Ví dụ cùng một giá trị `name` có hai field:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "name.keyword": "Tai nghe Bluetooth chống ồn"
    }
  }
}
```

Query trên tìm toàn chuỗi keyword nếu field subfield tồn tại và giá trị được lập chỉ mục. Trong khi đó:

```http
POST /products-search-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

Query này dùng analyzer của `name` để phân tích văn bản. Nó có thể trả document có tên chứa các token phù hợp mà không yêu cầu toàn bộ chuỗi giống nhau.

### 9.1. Normalizer ảnh hưởng exact match như thế nào?

Một keyword field có normalizer có thể chuẩn hóa giá trị lúc index và khi xử lý truy vấn term-level phù hợp. Vì vậy exact match là so khớp theo **biểu diễn term đã chuẩn hóa**, không nhất thiết phân biệt mọi khác biệt chữ hoa/thường hoặc dấu.

Ví dụ, nếu `category` có lowercase normalizer, truy vấn `term` với `"AUDIO"` có thể khớp term đã index là `"audio"`. Nếu cần phân biệt chính xác giá trị gốc, hãy giữ một field không normalizer hoặc thiết kế field phụ phù hợp.

Đừng nhầm normalizer với analyzer: normalizer giữ toàn bộ keyword thành một token, còn analyzer cho text có thể tách thành nhiều token.

## 10. Sort và source filtering

Search API không chỉ chọn document. Nó còn cho phép kiểm soát cách kết quả được sắp xếp và trường nào được trả về.

### 10.1. Sắp xếp kết quả

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    },
    {
      "sku": {
        "order": "asc"
      }
    }
  ]
}
```

Kết quả được sắp xếp giá tăng dần; SKU làm khóa phụ để tạo thứ tự ổn định hơn giữa các document cùng giá.

Một số lưu ý:

- Field dùng sort cần kiểu và mapping phù hợp, thường là keyword, số hoặc date có doc values.
- Sort theo `text` thường không phù hợp; dùng subfield `keyword` nếu cần sắp xếp nguyên chuỗi.
- Sort theo điểm relevance dùng `"_score"`.
- Khi sort theo field, score có thể không được tính/trả theo cách bạn kỳ vọng; dùng `track_scores` nếu thực sự cần score cùng sort field.
- Nếu sort value trùng nhau, hãy có khóa phụ duy nhất/ổn định để phân trang không bị trùng hoặc bỏ sót kết quả.

### 10.2. Chỉ trả về trường cần thiết

```http
POST /products-search-lab/_search
{
  "_source": [
    "sku",
    "name",
    "price"
  ],
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

`_source` filtering giảm lượng JSON phải trả về khi document có nhiều trường. Nó không tự thay thế field-level security; user có quyền đọc index vẫn có thể truy vấn theo những field được phép qua các API khác nếu role không giới hạn phù hợp.

Có thể dùng `_source: false` khi chỉ cần metadata, hoặc include/exclude theo cú pháp được Search API hỗ trợ. Hãy cân nhắc nhu cầu hiển thị, debugging và bảo mật trước khi trả dữ liệu nhạy cảm.

## 11. Aggregation trong Search API

Search API có thể vừa trả hits vừa tính thống kê. Ví dụ tìm sản phẩm audio và đếm số document theo brand:

```http
POST /products-search-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

`size: 0` yêu cầu không trả danh sách hits, nhưng vẫn trả aggregation. Query lọc dữ liệu đầu vào cho cả hits và aggregation.

### 11.1. Query và post_filter khác nhau

`post_filter` lọc hits sau khi aggregation đã được tính theo query context. Điều này hữu ích trong một số giao diện faceted navigation: người dùng chọn một facet để lọc danh sách sản phẩm nhưng muốn giữ thống kê facet ban đầu.

Ví dụ:

```http
POST /products-search-lab/_search
{
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "all_categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Hits chỉ còn category audio, còn aggregation `all_categories` được tính trên tập document của query `match_all`. Nếu đặt filter category trong `query` thay vì `post_filter`, aggregation cũng sẽ chỉ thấy document audio.

Đây là khác biệt quan trọng khi xây trang tìm kiếm có bộ lọc và thống kê facet.

## 12. Đọc Search API response

Một response search thường có cấu trúc:

```json
{
  "took": 8,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "max_score": 0.0,
    "hits": [
      {
        "_index": "products-search-lab",
        "_id": "1",
        "_score": 0.0,
        "_source": {
          "sku": "HP-0007/XL",
          "name": "Tai nghe Bluetooth chống ồn",
          "category": "audio",
          "price": 1490000
        }
      }
    ]
  }
}
```

Đây là response minh họa rút gọn. Ý nghĩa các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `took` | Thời gian xử lý search ở phía Elasticsearch, đơn vị mili giây |
| `timed_out` | Cho biết request có bị timeout hay không |
| `_shards` | Tổng shard tham gia, thành công, bỏ qua và thất bại |
| `hits.total.value` | Số hit được báo cáo |
| `hits.total.relation` | `eq` nếu là số chính xác; `gte` nếu là cận dưới |
| `hits.max_score` | Điểm score cao nhất trong hits được trả |
| `hits.hits` | Mảng document phù hợp |
| `_index` | Index chứa document |
| `_id` | ID document trong index |
| `_score` | Điểm relevance nếu có |
| `_source` | Dữ liệu nguồn được trả về theo cấu hình |

### 12.1. Vì sao total có thể là gte?

Đếm tổng số hit chính xác có thể tốn thêm tài nguyên. Tùy cấu hình `track_total_hits`, Elasticsearch có thể trả một cận dưới thay vì tổng chính xác khi số lượng lớn. Nếu ứng dụng cần con số chính xác cho nghiệp vụ, hãy yêu cầu tracking phù hợp và đánh giá chi phí.

Đừng giả định `hits.total.value` luôn là tổng chính xác nếu không kiểm tra `relation`.

### 12.2. Score bằng 0 không có nghĩa query sai

Các query trong filter context không tính relevance score. Vì vậy response có thể có `_score: 0` hoặc score không mang ý nghĩa xếp hạng hữu ích. Nếu ứng dụng chỉ lọc exact, đó có thể là kết quả bình thường.

Ngược lại, full-text query trong query context thường tạo score để sắp xếp độ liên quan. Không dùng `_score` như xác suất hoặc điểm nghiệp vụ nếu chưa thiết kế một mô hình scoring riêng.

### 12.3. Kiểm tra partial results

Một request có thể trả kết quả trong khi shard bị lỗi nếu chính sách cho phép partial results. Kiểm tra `timed_out` và `_shards.failed`; nếu cần kết quả đầy đủ, cân nhắc `allow_partial_search_results=false` và xử lý lỗi ở ứng dụng.

HTTP success không đồng nghĩa mọi shard đều trả dữ liệu thành công.

## 13. Pagination: from/size và search_after

### 13.1. Phân trang đơn giản bằng from và size

```http
POST /products-search-lab/_search
{
  "from": 0,
  "size": 10,
  "sort": [
    { "created_at": "desc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Trang tiếp theo:

```json
{
  "from": 10,
  "size": 10
}
```

`from` là số hits bỏ qua ở đầu, `size` là số hits muốn nhận. Cách này đơn giản cho trang đầu và một số trang nông, nhưng trang rất sâu khiến shard phải thu thập và coordinator phải xử lý nhiều ứng viên hơn.

Elasticsearch có giới hạn sâu cho `from + size` (thường được kiểm soát bởi `index.max_result_window`). Không nên tăng giới hạn vô hạn chỉ để hỗ trợ pagination sâu.

### 13.2. Dùng search_after cho phân trang sâu

`search_after` tiếp tục từ giá trị sort của hit cuối trang trước. Query phải có sort ổn định và mỗi trang dùng đúng giá trị sort trả về.

Ví dụ trang đầu:

```http
POST /products-search-lab/_search
{
  "size": 2,
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Giả sử hit cuối trang trả `"sort": ["2026-11-02T09:00:00.000Z", "HP-0008/XL"]`. Trang tiếp theo:

```http
POST /products-search-lab/_search
{
  "size": 2,
  "search_after": [
    "2026-11-02T09:00:00.000Z",
    "HP-0008/XL"
  ],
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Giá trị `search_after` phải được lấy từ mảng `sort` của hit cuối cùng trong response thật, không tự tính từ `_source`. Trường sort cần tạo thứ tự đủ ổn định; nếu hai document có cùng mọi giá trị sort, cần thêm tie-breaker phù hợp.

### 13.3. Point in Time (PIT) khi dữ liệu thay đổi liên tục

Nếu dữ liệu thay đổi trong lúc client phân trang, kết quả các trang có thể bị dịch chuyển. **Point in Time (PIT)** giữ một góc nhìn nhất quán trong khoảng thời gian được cấp phép, kết hợp với `search_after` để phân trang ổn định hơn.

Mở PIT:

```http
POST /products-search-lab/_pit?keep_alive=1m
```

Sau đó dùng ID PIT được response trả về:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID_FROM_RESPONSE>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Các trang sau gửi tiếp `search_after` theo sort values của hit cuối. Nếu response cung cấp PIT ID mới, dùng ID mới nhất theo hướng dẫn API của phiên bản đang chạy. Khi hoàn thành, đóng PIT bằng Close Point in Time API:

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

PIT giữ tài nguyên liên quan tới các segment đang được tham chiếu; đặt `keep_alive` vừa đủ và luôn đóng khi xong. Cú pháp và khả năng kết hợp cần đối chiếu phiên bản Elasticsearch cụ thể.

## 14. Search API với routing và giới hạn phạm vi

Nếu index dùng custom routing, có thể chỉ định routing trong query parameter để Search API gửi request đến shard phù hợp:

```http
POST /orders/_search?routing=tenant-01
{
  "query": {
    "term": {
      "tenant_id": "tenant-01"
    }
  }
}
```

Routing có thể giảm số shard phải truy vấn, nhưng **không phải cơ chế phân quyền**. User vẫn cần role phù hợp; điều kiện tenant trong Query DSL cũng không thay thế kiểm soát bảo mật ở tầng server.

Nếu routing không khớp với cách document đã được index, kết quả có thể bị thiếu. Ứng dụng cần dùng cùng routing key ở cả thao tác ghi và tìm kiếm.

## 15. Phân biệt Query DSL với query string syntax

Search API có thể nhận tham số URL `q` hoặc dùng query `query_string` để parse một chuỗi biểu thức. Đây là cú pháp khác với Query DSL JSON.

Ví dụ query string:

```http
GET /products-search-lab/_search?q=category:audio
```

Tương đương ý tưởng bằng Query DSL:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

`query_string` hỗ trợ cú pháp nâng cao, nhưng ký tự như `:`, `+`, `-`, `(`, `)`, `"` và wildcard có thể mang ý nghĩa đặc biệt. Nếu ghép trực tiếp input người dùng vào chuỗi query, có thể gây lỗi cú pháp, mở rộng phạm vi tìm kiếm hoặc tạo query tốn tài nguyên.

Với SKU, email và ID, hãy dùng Query DSL có cấu trúc:

```json
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Giá trị được truyền như dữ liệu JSON thay vì ghép vào ngôn ngữ query text. Vẫn phải validate field được phép truy vấn, độ dài input và quyền truy cập.

## 16. Kiểm tra query khi không ra kết quả

Khi một truy vấn trả 0 hit, đừng lập tức kết luận dữ liệu không tồn tại. Hãy kiểm tra từ mapping đến request.

### 16.1. Kiểm tra document và mapping

```http
GET /products-search-lab/_doc/1
GET /products-search-lab/_mapping
```

Xác nhận document đã được ghi và field có kiểu mong đợi. Nếu `sku` là `text` trong khi bạn dùng exact term, cần xem analyzer/subfield hoặc mapping.

### 16.2. Kiểm tra Analyze API

Đối với field text hoặc keyword có normalizer, dùng `_analyze` để xem chuỗi được biến đổi ra sao:

```http
POST /products-search-lab/_analyze
{
  "field": "name",
  "text": "Tai nghe Bluetooth"
}
```

Với keyword `sku` không normalizer:

```http
POST /products-search-lab/_analyze
{
  "field": "sku",
  "text": "HP-0007/XL"
}
```

Kết quả mong đợi cho keyword là một token giữ nguyên giá trị. Nếu field có normalizer, token có thể được chuẩn hóa theo cấu hình.

### 16.3. Validate query trước khi chạy

```http
POST /products-search-lab/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  }
}
```

Validate API giúp kiểm tra tính hợp lệ và có thể giải thích cách query được hiểu. Một query hợp lệ vẫn có thể trả 0 hit nếu giá trị không tồn tại hoặc mapping/data khác kỳ vọng.

### 16.4. Explain một document cụ thể

```http
GET /products-search-lab/_explain/1
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

Explain giúp hiểu vì sao document cụ thể match hoặc không match và score được tính thế nào. Nó không phải công cụ chạy hàng loạt cho toàn bộ traffic.

### 16.5. Profile truy vấn chậm

```http
POST /products-search-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  }
}
```

Profile cho thông tin thực thi query ở các shard, hữu ích khi điều tra query phức tạp. Nó có overhead và không đại diện đầy đủ cho latency end-to-end như network, queue, fetch và serialization. Không bật profile cho mọi request production.

## 17. Những lỗi thường gặp khi dùng Search API và Query DSL

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `term` không khớp giá trị nhìn thấy trong `_source` | Field là text, normalizer, ignore_above hoặc field không được index | Kiểm tra mapping, settings và _analyze |
| Query trả 0 hit | Sai index, sai field/value, chưa refresh hoặc filter khác loại hết kết quả | Thử query tối giản và kiểm tra document |
| `match` trả nhiều document hơn mong muốn | Analyzer tách chuỗi thành token | Dùng keyword/term nếu cần exact |
| `term` trên text không khớp | Giá trị query không phải token đã index | Dùng match hoặc keyword subfield |
| Bool query trả quá nhiều kết quả | `should` đang là tùy chọn khi có must/filter | Đặt `minimum_should_match` phù hợp |
| Score không như kỳ vọng | Điều kiện nằm trong filter hoặc sort không dùng score | Xem query context và `track_scores` |
| Tổng hit chỉ là cận dưới | Total-hit tracking không yêu cầu exact count | Kiểm tra `hits.total.relation` và `track_total_hits` |
| Search response có hits nhưng thiếu dữ liệu | Timeout hoặc shard failure/partial results | Kiểm tra `timed_out` và `_shards` |
| Pagination sâu chậm | from/size buộc xử lý nhiều kết quả | Dùng search_after và PIT khi phù hợp |
| Sort sai thứ tự số | Field được map thành keyword | Sửa mapping sang kiểu số qua migration |
| Wildcard query làm cluster chậm | Pattern rộng, leading wildcard, nhiều term | Thiết kế prefix/search field hoặc giới hạn query |
| URL query bị parse sai | Ký tự đặc biệt và encoding | Dùng POST body Query DSL có cấu trúc |
| Routing search không thấy document | Routing key khác routing khi index | Đồng nhất routing trong write và search |

## 18. Thực hành tổng hợp: exact lookup, filter và aggregation

Lab sử dụng index `products-search-lab` ở mục 4. Nếu đã tạo index, kiểm tra mapping trước khi chạy lại.

### Bài A — Tìm SKU chính xác

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Kỳ vọng một hit có `_id` là `1`. Thay bằng `HP-0007` và quan sát kết quả: exact term không phải prefix.

### Bài B — Lọc nhiều giá trị category

```http
POST /products-search-lab/_search
{
  "query": {
    "terms": {
      "category": ["audio", "accessories"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng cả bốn document vì mỗi document có một trong hai category. Giải thích vì sao `terms` trên `category` khác với `match` trên `name`.

### Bài C — Kết hợp điều kiện

Tìm sản phẩm audio, giá tối đa 1.500.000 và còn hàng:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 1500000 } } },
        { "term": { "available": true } }
      ]
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "_source": ["sku", "name", "price", "stock"]
}
```

Kỳ vọng document `1` và `2`. Document `4` bị loại vì `available=false` và giá vượt ngưỡng. Hãy thử bỏ từng filter để thấy tác động của mỗi điều kiện.

### Bài D — Full-text kết hợp exact filter

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
```

Quan sát `_score` và `highlight`. Thay `must` bằng `filter` rồi so sánh: khi không cần relevance scoring, điều kiện có thể đặt vào filter context.

### Bài E — Aggregation theo category và brand

```http
POST /products-search-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Kỳ vọng category audio có ba document, accessories có một document; brand Acme Audio có hai document. Kết quả average price được tính trên bốn document. Nếu dữ liệu đã thay đổi trong lab, hãy đối chiếu theo trạng thái thực tế thay vì mặc định số liệu này.

### Bài F — Đọc response và đánh giá tính đầy đủ

Với mỗi request, ghi lại:

| Thuộc tính | Câu hỏi |
| --- | --- |
| `took` | Server mất bao lâu để xử lý? |
| `timed_out` | Request có bị timeout không? |
| `_shards.failed` | Có shard thất bại không? |
| `hits.total.relation` | Tổng hit chính xác hay chỉ là cận dưới? |
| `hits.hits` | Document trả về có đúng index/ID/source không? |
| `_score` | Query có dùng relevance scoring hay chỉ filter? |
| `aggregations` | Thống kê có được tính trên đúng tập document không? |

Không chỉ ghi số hit; hãy giải thích vì sao tập document đó khớp với mapping và Query DSL.

## 19. Tích hợp Search API trong Java và Spring Data Elasticsearch

Trong Java, ứng dụng có thể dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Cả hai hướng đều xây dựng Search API request và Query DSL; khác nhau ở cách biểu diễn builder, mapping entity và quản lý vòng đời index.

Một ví dụ định hướng với Spring Data Elasticsearch:

```java
@Document(indexName = "products-search-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long price;

    @Field(type = FieldType.Boolean)
    private Boolean available;

    // Constructor/getter/setter theo thiết kế ứng dụng.
}
```

Ví dụ sử dụng query builder theo ý tưởng:

```java
// Pseudocode: tên builder/API phụ thuộc phiên bản Spring Data Elasticsearch.
Criteria criteria = new Criteria("sku").is("HP-0007/XL");
Query query = new CriteriaQuery(criteria);

// Gửi query qua ElasticsearchOperations phù hợp phiên bản.
SearchHits<ProductDocument> hits =
    operations.search(query, ProductDocument.class);
```

Đây là ví dụ định hướng, cần đối chiếu imports và API với phiên bản thư viện thực tế. Ý nghĩa quan trọng là field `sku` phải được mapping thành `keyword` để exact lookup có semantics mong muốn.

### 19.1. Nguyên tắc tích hợp

- Dùng builder/serializer để tạo JSON, không nối chuỗi Query DSL từ input người dùng.
- Tách phương thức exact lookup khỏi full-text search để tránh nhầm semantics.
- Xác minh mapping thực tế trên server sau khi khởi tạo index.
- Đặt giới hạn `size`, timeout và độ sâu pagination phù hợp.
- Dùng `_source` filtering để giảm dữ liệu trả về khi cần.
- Kiểm tra timeout, shard failure và total-hit relation.
- Phân quyền index/field ở server; filter tenant trong query không thay thế authorization.
- Log metadata cần thiết nhưng tránh ghi dữ liệu nhạy cảm từ `_source`.

## 20. Quy trình thiết kế một Search API request

Khi xây một endpoint tìm kiếm trong ứng dụng, có thể đi theo trình tự:

1. **Xác định index/alias:** dữ liệu nằm ở đâu và user được phép truy cập phạm vi nào?
2. **Đọc mapping:** field là keyword, text, số, date, nested hay vector?
3. **Chọn loại query:** exact term-level, full-text, range, existence, prefix hay kết hợp?
4. **Chọn context:** điều kiện nào cần scoring, điều kiện nào chỉ là filter?
5. **Kết hợp bool:** xác định rõ must/filter/should/must_not và minimum_should_match.
6. **Giới hạn kết quả:** size, sort, source filtering và pagination.
7. **Thêm aggregation/highlight nếu cần:** chỉ yêu cầu phần phục vụ giao diện/nghiệp vụ.
8. **Đánh giá tính đầy đủ:** timeout, partial shard results, total hits.
9. **Kiểm thử và quan sát:** validate, explain, profile, latency client và tài nguyên cluster.
10. **Bảo mật:** xác thực, phân quyền, kiểm soát field/query, bảo vệ dữ liệu nhạy cảm.

Không phải mọi request đều cần query phức tạp. Một exact lookup SKU thường chỉ cần một `term` query trên field `keyword` và giới hạn `size` phù hợp. Một trang tìm kiếm sản phẩm có thể cần kết hợp full-text, filter, sort, pagination và aggregation.

## 21. Câu hỏi tự kiểm tra

1. Search API và Query DSL khác nhau ở điểm nào?
2. Vì sao body của Search API có thể chứa cả `query`, `sort`, `aggs` và `_source`?
3. Khi nào dùng `term` thay cho `match`?
4. Vì sao mapping `keyword` quan trọng với SKU và trạng thái?
5. `must` và `filter` khác nhau về scoring thế nào?
6. Khi `bool` có `filter`, `should` mặc định có bắt buộc khớp không?
7. `terms` khác `ids` ở loại giá trị mà chúng kiểm tra thế nào?
8. `exists` kiểm tra field trong index hay chỉ kiểm tra key trong JSON source?
9. Tại sao `range` cần field có kiểu số/ngày phù hợp?
10. `hits.total.relation = gte` có ý nghĩa gì?
11. Vì sao HTTP success và có hits không bảo đảm mọi shard thành công?
12. Khi nào dùng `search_after` thay vì `from/size`?
13. PIT giúp gì khi phân trang trên dữ liệu đang thay đổi?
14. Vì sao `query_string` không nên dùng để ghép trực tiếp SKU từ input người dùng?
15. Vì sao filter tenant trong Query DSL không thay thế phân quyền?
16. `_source` filtering có làm dữ liệu nhạy cảm biến mất khỏi index không?
17. Khi nào nên dùng `profile` và vì sao không bật liên tục?

**Ghi nhớ:** Search API là cổng HTTP nhận yêu cầu tìm kiếm; Query DSL là cây biểu thức JSON mô tả document cần tìm và cách kết hợp điều kiện. Với truy vấn chính xác, mapping phải phù hợp với ý nghĩa dữ liệu: dùng `keyword` cho SKU/trạng thái/ID, số và date cho các phép so sánh tương ứng, rồi chọn `term`/`terms`/`ids` trong filter context khi chỉ cần xác định document có khớp hay không. Luôn đọc response và kiểm tra mapping, shard, timeout, pagination cùng quyền truy cập để Search API trả kết quả đúng và an toàn.
