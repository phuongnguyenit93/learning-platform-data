# Xây tìm kiếm sản phẩm với tiếng Việt, bộ lọc và aggregation

Bài thực hành xây dựng một chức năng tìm kiếm sản phẩm cho cửa hàng trực tuyến bằng Elasticsearch. Người dùng có thể tìm theo tên hoặc mô tả tiếng Việt, nhập từ có hoặc không có dấu, dùng từ đồng nghĩa, lọc theo danh mục/thương hiệu/khoảng giá và xem facet để thu hẹp kết quả.

Lab sử dụng một index sản phẩm duy nhất với mapping có chủ đích, analyzer riêng cho lúc index và lúc search, multi-field giữ cả văn bản có dấu lẫn phiên bản bỏ dấu, cùng các aggregation phục vụ bộ lọc. Cuối lab, bạn sẽ kiểm tra kết quả bằng các query mẫu và đánh giá chất lượng xếp hạng bằng dữ liệu có nhãn.

## 1. Mục tiêu và kiến trúc

Sau khi hoàn thành, bạn có thể:

- Tạo index có mapping rõ ràng cho tên, mô tả, SKU, thương hiệu, danh mục, giá, tồn kho và rating.
- Phân tích tiếng Việt theo token, chuẩn hóa chữ thường và hỗ trợ truy vấn không dấu.
- Mở rộng truy vấn bằng synonym graph ở search time.
- Kết hợp full-text search với filter không ảnh hưởng điểm relevance.
- Tạo facet theo thương hiệu, danh mục và khoảng giá.
- Phân biệt filter trong query với `post_filter` để hiểu cách chúng tác động tới aggregation.
- Phân trang kết quả và dùng PIT + `search_after` khi cần duyệt sâu, ổn định.
- Kiểm tra chất lượng ranking với `_rank_eval` và một bộ relevance judgments nhỏ.

Luồng dữ liệu của lab:

~~~mermaid
flowchart LR
    U["Người dùng"] --> Q["Query tiếng Việt"]
    Q --> A["Search analyzer"]
    A --> S["Query DSL"]
    D["Catalog JSON"] --> I["Index analyzer"]
    I --> ES[("Elasticsearch products-vi-lab")]
    S --> ES
    ES --> H["Hits đã xếp hạng"]
    ES --> F["Facet / Aggregations"]
    H --> UI["Trang kết quả"]
    F --> UI
~~~

## 2. Kịch bản và dữ liệu

Cửa hàng có các nhóm sản phẩm: điện thoại, laptop, thời trang và phụ kiện. Một document sản phẩm có các thuộc tính:

| Field | Ý nghĩa | Dùng trong tìm kiếm |
|---|---|---|
| `sku` | Mã sản phẩm duy nhất | Exact match |
| `name` | Tên sản phẩm tiếng Việt | Full-text, exact sort |
| `description` | Mô tả sản phẩm | Full-text |
| `brand` | Thương hiệu | Filter, terms aggregation |
| `category_id` | Mã danh mục ổn định | Filter, terms aggregation |
| `category_name` | Tên danh mục | Hiển thị và phân tích |
| `price_vnd` | Giá bán theo VND | Range filter, range aggregation, sort |
| `rating` | Điểm đánh giá trung bình | Sort hoặc thống kê |
| `in_stock` | Còn hàng hay không | Filter |
| `is_active` | Sản phẩm có được phép hiển thị | Filter bắt buộc |
| `tags` | Nhãn sản phẩm | Filter hoặc terms aggregation |
| `created_at` | Thời điểm tạo/cập nhật | Filter theo thời gian |

Giá được lưu bằng số nguyên VND để tránh sai số số thực khi lọc khoảng giá. Nếu nghiệp vụ có đơn vị tiền tệ nhỏ hơn VND hoặc nhiều currency, hãy lưu amount và currency riêng, hoặc dùng kiểu số có scale được quy định.

## 3. Chuẩn bị môi trường

Cần có Elasticsearch đang chạy và quyền tạo index, ghi/đọc document, search và gọi Rank Evaluation API. Có thể thao tác bằng Kibana Dev Tools hoặc gửi HTTP request bằng curl.

Đặt endpoint và API key trong biến môi trường của terminal:

~~~bash
export ES_URL="https://localhost:9200"
export ES_API_KEY="REPLACE_WITH_API_KEY"
export ES_CA_CERT="/path/to/http_ca.crt"
~~~

Ví dụ gọi API có xác thực TLS:

~~~bash
curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  "$ES_URL/"
~~~

Nếu dùng Kibana Dev Tools trên cluster đã đăng nhập, có thể chạy trực tiếp các request Console bên dưới. Không đưa API key vào file lab, source control hoặc command history dùng chung. Không tắt xác minh TLS trong môi trường thật để xử lý lỗi certificate.

Lab dùng API Elasticsearch phổ biến trong nhánh 8.x/9.x. Hãy dùng cú pháp phù hợp với major version của cluster; kiểm tra tài liệu API của đúng phiên bản khi có khác biệt.

## 4. Thiết kế analyzer cho tiếng Việt

Elasticsearch không tự hiểu mọi đặc điểm từ vựng tiếng Việt chỉ bằng cách đặt tên analyzer là `vietnamese`. Lab dùng một cấu hình nền tảng, dễ kiểm tra và không cần plugin:

- `standard` tokenizer tách token theo ranh giới từ và dấu câu.
- `lowercase` chuẩn hóa chữ hoa/thường.
- `asciifolding` tạo biến thể bỏ dấu để người dùng gõ không dấu vẫn tìm được nội dung có dấu.
- `synonym_graph` mở rộng từ đồng nghĩa nhiều từ ở search time.

Ví dụ, `điện thoại` và `smartphone` được xem là các cách gọi tương đương trong bộ từ đồng nghĩa. Synonym graph phù hợp với search analyzer vì xử lý được synonym nhiều token. Không cần đưa synonym vào index analyzer; cách làm này giúp cập nhật quy tắc synonym mà không phải reindex toàn bộ document.

### Giới hạn tokenization tiếng Việt

Tiếng Việt viết các âm tiết cách nhau bằng khoảng trắng; một khái niệm có thể gồm nhiều âm tiết. Standard tokenizer tách theo khoảng trắng, vì vậy `điện thoại` trở thành hai token. Cấu hình này đủ để thực hành full-text và synonym phrase, nhưng không phải bộ phân đoạn từ tiếng Việt chuyên sâu.

Với sản phẩm thực tế, hãy kiểm tra các query quan trọng bằng Analyze API. Nếu cần nhận diện từ ghép, biến thể ngữ nghĩa hoặc phân đoạn từ chuyên ngành, cân nhắc tiền xử lý bằng Vietnamese word segmenter ở tầng ingest/query hoặc một analyzer/plugin đã được kiểm chứng. Giữ nhất quán quy tắc tiền xử lý giữa index time và search time.

### Tạo analyzer và mapping

Tạo index `products-vi-lab`:

~~~http
PUT /products-vi-lab
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "điện thoại, smartphone",
            "máy tính xách tay, laptop",
            "áo thun, áo phông"
          ]
        }
      },
      "analyzer": {
        "vi_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        },
        "vi_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "vi_synonyms"
          ]
        },
        "vi_folded_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "vi_folded_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "vi_synonyms"
          ]
        }
      },
      "normalizer": {
        "vi_keyword": {
          "type": "custom",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "normalizer": "vi_keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded_index",
            "search_analyzer": "vi_folded_search"
          },
          "keyword": {
            "type": "keyword",
            "normalizer": "vi_keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded_index",
            "search_analyzer": "vi_folded_search"
          }
        }
      },
      "brand": {
        "type": "keyword",
        "fields": {
          "normalized": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "category_id": {
        "type": "keyword"
      },
      "category_name": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "keyword": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "price_vnd": {
        "type": "long"
      },
      "rating": {
        "type": "half_float"
      },
      "in_stock": {
        "type": "boolean"
      },
      "is_active": {
        "type": "boolean"
      },
      "tags": {
        "type": "keyword",
        "fields": {
          "normalized": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Giải thích các quyết định:

- `name` giữ token có dấu; `name.folded` phục vụ truy vấn không dấu.
- `name.keyword` là subfield cho sort hoặc exact match, không dùng cho full-text.
- `description` dùng cùng cặp index/search analyzer với tên và có subfield `description.folded` để tìm mô tả khi người dùng nhập không dấu.
- `brand` giữ nguyên nhãn hiển thị; subfield `brand.normalized` phục vụ filter không phân biệt chữ hoa/thường và dấu. Terms aggregation trên `brand` giữ được nhãn gốc.
- `tags` giữ nhãn gốc để hiển thị facet; subfield `tags.normalized` dùng cho filter không phân biệt dấu/chữ hoa-thường.
- `category_id` dùng mã ổn định, không phụ thuộc cách viết tên danh mục.
- `price_vnd` là `long` để lọc và tính khoảng giá.
- `dynamic: strict` từ chối field ngoài schema, giúp phát hiện payload sai ngay khi ingest.

`asciifolding` có thể làm các chuỗi khác dấu trở nên giống nhau. Vì vậy, giữ field `name` có dấu song song với `name.folded` giúp query ưu tiên bản có dấu nhưng vẫn có đường fallback không dấu. Với SKU và brand, normalizer giúp tìm kiếm không phụ thuộc chữ hoa/thường và dấu trong keyword đã cấu hình.

Nếu synonym rule sai cú pháp, analyzer có thể không tạo được hoặc index không mở được. Hãy kiểm tra rule trong môi trường thử nghiệm trước khi đưa vào index production. Bộ synonym của lab chỉ là ví dụ nhỏ; danh sách thực tế cần được quản lý và review theo ngữ cảnh ngành hàng.

## 5. Kiểm tra analyzer trước khi ingest

Analyze API cho biết chuỗi được tách thành token như thế nào. Kiểm tra cả analyzer index và search:

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_index",
  "text": "Điện thoại thông minh Nova X"
}
~~~

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_search",
  "text": "smartphone"
}
~~~

Kiểm tra biến thể không dấu:

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_folded_search",
  "text": "dien thoai thong minh"
}
~~~

Kết quả mong đợi về mặt khái niệm:

- Token được chuẩn hóa về chữ thường.
- Analyzer folded tạo token không dấu tương ứng với nội dung tiếng Việt.
- Analyzer search có synonym graph có thể tạo thêm token synonym cùng vị trí/đường token phù hợp.
- Chuỗi nhiều từ vẫn được phân tích theo token, không biến thành một token duy nhất.

Không cố định một output token cụ thể khi chưa chạy trên đúng phiên bản cluster. Khi debug query không match, so sánh output của analyzer lúc index và analyzer lúc search trước khi thay đổi boost hoặc viết query phức tạp.


## 6. Nạp dữ liệu sản phẩm bằng Bulk API

Bulk API nhận NDJSON: mỗi action metadata và mỗi source document nằm trên một dòng riêng. Dòng cuối cùng của request cũng phải kết thúc bằng newline.

~~~http
POST /_bulk?refresh=wait_for
{ "index": { "_index": "products-vi-lab", "_id": "p-001" } }
{ "sku": "NV-X100", "name": "Điện thoại thông minh Nova X100", "description": "Điện thoại 5G màn hình OLED, camera độ phân giải cao và pin dùng cả ngày.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 15990000, "rating": 4.7, "in_stock": true, "is_active": true, "tags": ["smartphone", "5g", "android"], "created_at": "2026-10-10T08:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-002" } }
{ "sku": "NV-LITE5", "name": "Điện thoại Nova Lite 5G", "description": "Smartphone phổ thông, hỗ trợ 5G, camera kép và sạc nhanh.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 8990000, "rating": 4.4, "in_stock": true, "is_active": true, "tags": ["smartphone", "5g", "budget"], "created_at": "2026-10-15T09:30:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-003" } }
{ "sku": "OR-GAME16", "name": "Laptop Orion Gaming 16", "description": "Máy tính xách tay chơi game, GPU rời, RAM 32GB và màn hình tần số quét cao.", "brand": "Orion", "category_id": "laptops", "category_name": "Laptop", "price_vnd": 32990000, "rating": 4.8, "in_stock": true, "is_active": true, "tags": ["laptop", "gaming", "32gb"], "created_at": "2026-09-21T10:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-004" } }
{ "sku": "OR-AIR14", "name": "Máy tính xách tay Orion Air 14", "description": "Laptop văn phòng mỏng nhẹ, SSD 1TB và pin thời lượng dài.", "brand": "Orion", "category_id": "laptops", "category_name": "Laptop", "price_vnd": 21990000, "rating": 4.6, "in_stock": true, "is_active": true, "tags": ["laptop", "office", "lightweight"], "created_at": "2026-09-25T11:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-005" } }
{ "sku": "MO-TEE01", "name": "Áo thun cotton Basic", "description": "Áo thun cotton mềm, thoáng khí, phù hợp mặc hằng ngày.", "brand": "Mộc", "category_id": "fashion", "category_name": "Thời trang", "price_vnd": 199000, "rating": 4.3, "in_stock": true, "is_active": true, "tags": ["áo thun", "cotton", "basic"], "created_at": "2026-08-12T07:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-006" } }
{ "sku": "RW-SPORT", "name": "Áo phông thể thao Runway", "description": "Áo phông nhẹ, co giãn và thoát mồ hôi cho hoạt động ngoài trời.", "brand": "Runway", "category_id": "fashion", "category_name": "Thời trang", "price_vnd": 349000, "rating": 4.5, "in_stock": true, "is_active": true, "tags": ["áo phông", "sport", "running"], "created_at": "2026-08-20T07:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-007" } }
{ "sku": "WV-BT01", "name": "Tai nghe Bluetooth Wave Pro", "description": "Tai nghe không dây chống ồn, pin 30 giờ và kết nối Bluetooth.", "brand": "Wave", "category_id": "accessories", "category_name": "Phụ kiện", "price_vnd": 1290000, "rating": 4.2, "in_stock": true, "is_active": true, "tags": ["bluetooth", "audio", "wireless"], "created_at": "2026-07-10T06:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-008" } }
{ "sku": "NV-X100-BL", "name": "Điện thoại Nova X100 màu xanh", "description": "Phiên bản màu xanh của điện thoại Nova X100, hiện tạm hết hàng.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 16190000, "rating": 4.6, "in_stock": false, "is_active": true, "tags": ["smartphone", "5g", "blue"], "created_at": "2026-10-18T12:00:00Z" }
~~~

Dữ liệu có 8 sản phẩm ở 4 danh mục, gồm một sản phẩm hết hàng để kiểm tra filter. Sau khi chạy Bulk API, kiểm tra response:

- `errors` phải là `false`.
- Mỗi item phải có status 2xx.
- Nếu `errors` là `true`, đọc lỗi từng item; Bulk HTTP 200 không có nghĩa mọi document đều được index thành công.

Tham số `refresh=wait_for` giúp dữ liệu vừa ghi trở nên searchable sau lần refresh tiếp theo. Chỉ dùng trong lab để kết quả query xuất hiện ngay; không nên thêm `refresh=true` cho mọi batch ingest production vì refresh thường xuyên làm giảm hiệu năng indexing.

Kiểm tra số lượng:

~~~http
GET /products-vi-lab/_count
~~~

Kết quả mong đợi là 8 document. Kiểm tra mapping thực tế:

~~~http
GET /products-vi-lab/_mapping
~~~

Nếu một field không có trong mapping hoặc payload chứa field thừa, kiểm tra lỗi từ Bulk response. Vì index đặt `dynamic: strict`, document có field ngoài schema sẽ bị từ chối thay vì tự sinh mapping.

## 7. Tìm kiếm full-text và từ đồng nghĩa

Bắt đầu với truy vấn `smartphone`. Search analyzer sẽ mở rộng từ đồng nghĩa sang cụm `điện thoại`, giúp tìm document có tên chứa cách viết tiếng Việt.

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "multi_match": {
      "query": "smartphone",
      "type": "best_fields",
      "fields": [
        "name^4",
        "name.folded^2",
        "description",
        "description.folded"
      ]
    }
  },
  "highlight": {
    "fields": {
      "name": {},
      "description": {}
    }
  }
}
~~~

Giải thích:

- `multi_match` tìm trên nhiều field text.
- `name^4` tăng trọng số tên sản phẩm so với mô tả.
- `name.folded^2` hỗ trợ người dùng nhập không dấu.
- `description` giúp tìm sản phẩm khi từ khóa chỉ xuất hiện trong phần mô tả.
- `highlight` đánh dấu đoạn text khớp để giao diện hiển thị.

Thử truy vấn có dấu:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "multi_match": {
      "query": "điện thoại",
      "fields": [
        "name^4",
        "name.folded^2",
        "description",
        "description.folded"
      ],
      "type": "best_fields"
    }
  }
}
~~~

Thử truy vấn không dấu:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "multi_match": {
      "query": "dien thoai",
      "fields": [
        "name.folded^2",
        "description.folded"
      ],
      "type": "best_fields"
    }
  }
}
~~~

Hai truy vấn có thể trả về cùng nhóm sản phẩm điện thoại. Điểm `_score` không nhất thiết giống nhau vì analyzer, số field khớp và thống kê term có thể khác.

### Tìm SKU chính xác

SKU là mã định danh, nên dùng term query trên keyword thay vì match query trên text:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "term": {
      "sku": "nv-x100"
    }
  }
}
~~~

Normalizer `vi_keyword` được áp dụng cho keyword field khi index và khi truy vấn, nên truy vấn chữ thường có thể khớp SKU đã index bằng chữ hoa. Với mã có quy tắc ký tự đặc biệt, hãy kiểm thử normalizer để bảo đảm nó không làm mất khác biệt có ý nghĩa.

## 8. Kết hợp full-text với bộ lọc

Full-text query quyết định mức độ phù hợp; filter quyết định document có thỏa điều kiện nghiệp vụ hay không. Điều kiện như còn hàng, danh mục và khoảng giá nên nằm trong `bool.filter` vì không cần tính điểm relevance.

Ví dụ tìm điện thoại còn hàng trong khoảng 8–18 triệu VND:

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "điện thoại",
            "fields": [
              "name^4",
              "name.folded^2",
              "description",
              "description.folded"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "is_active": true
          }
        },
        {
          "term": {
            "in_stock": true
          }
        },
        {
          "term": {
            "category_id": "phones"
          }
        },
        {
          "range": {
            "price_vnd": {
              "gte": 8000000,
              "lte": 18000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "rating": "desc" },
    { "price_vnd": "asc" }
  ]
}
~~~

Với dữ liệu lab, kết quả phải loại sản phẩm hết hàng `NV-X100-BL`, sản phẩm ngoài danh mục điện thoại và sản phẩm ngoài khoảng giá. `is_active` và `in_stock` nên được đưa vào filter ở mọi truy vấn sản phẩm dành cho người mua nếu đó là quy tắc hiển thị của ứng dụng.

Không đặt các điều kiện filter trong `must` nếu chúng không cần đóng góp vào score. Filter context không tính relevance score và có thể tận dụng cache khi phù hợp.

### Filter theo nhiều giá trị

Dùng `terms` khi người dùng chọn nhiều danh mục hoặc thương hiệu:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "terms": {
            "category_id": ["phones", "laptops"]
          }
        },
        {
          "terms": {
            "brand.normalized": ["nova", "orion"]
          }
        },
        {
          "term": {
            "is_active": true
          }
        }
      ]
    }
  }
}
~~~

`terms` khớp nếu field có ít nhất một giá trị trong danh sách. Với keyword có normalizer, Elasticsearch chuẩn hóa giá trị truy vấn theo mapping của field.

## 9. Aggregations để tạo facet

Facet giúp người dùng thu hẹp kết quả theo thương hiệu, danh mục và khoảng giá. Aggregation chạy trên tập document được xác định bởi query/filter, sau đó trả về bucket hoặc metric.

Ví dụ lấy số lượng theo brand/category, phân bố giá và rating trung bình:

~~~http
POST /products-vi-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "is_active": true } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "categories": {
      "terms": {
        "field": "category_id",
        "size": 10
      }
    },
    "price_bands": {
      "range": {
        "field": "price_vnd",
        "ranges": [
          { "to": 1000000 },
          { "from": 1000000, "to": 10000000 },
          { "from": 10000000, "to": 20000000 },
          { "from": 20000000 }
        ]
      }
    },
    "average_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

`size: 0` yêu cầu chỉ trả aggregation, không cần danh sách hits. Terms aggregation phải chạy trên field có doc values như `keyword`, không chạy trực tiếp trên `text` field nếu chưa chủ động bật fielddata. Với lab, dùng `brand` và `category_id`.

### Query filter và post_filter

Một khác biệt quan trọng:

- Filter trong `query.bool.filter` áp dụng cho cả hits lẫn aggregations.
- `post_filter` chỉ lọc hits sau khi aggregation đã được tính.

Dùng `post_filter` khi muốn facet vẫn hiển thị số lượng của các lựa chọn khác sau khi người dùng chọn một facet. Ví dụ, người dùng đang xem catalog và chọn brand Nova; danh sách hits chỉ còn Nova, nhưng facet brand vẫn hiển thị số lượng sản phẩm của Orion, Wave, Mộc và các brand khác trong tập kết quả nền.

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        { "term": { "is_active": true } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "post_filter": {
    "term": {
      "brand.normalized": "nova"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "price_bands": {
      "range": {
        "field": "price_vnd",
        "ranges": [
          { "to": 10000000 },
          { "from": 10000000, "to": 20000000 }
        ]
      }
    }
  }
}
~~~

Kết quả hits chỉ chứa brand Nova, còn aggregation `brands` và `price_bands` được tính trên tất cả sản phẩm khớp query nền và filter active/in-stock. Nếu đưa brand Nova vào `bool.filter`, aggregation cũng chỉ còn dữ liệu của Nova.

`post_filter` không phải cách thay thế mọi filter. Hãy dùng filter trong query cho điều kiện luôn phải áp dụng; dùng `post_filter` cho lựa chọn giao diện mà bạn muốn giữ facet rộng hơn.


## 10. Phân trang và sắp xếp

Với trang đầu và các trang gần đầu, có thể dùng `from` và `size`:

~~~http
POST /products-vi-lab/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "name": "điện thoại"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "rating": "desc" },
    { "sku": "asc" }
  ]
}
~~~

`from` là offset bắt đầu, `size` là số hit cần trả. Cách này đơn giản cho phân trang nông, nhưng chi phí tăng khi offset sâu vì mỗi shard phải giữ và xử lý nhiều hit hơn. Elasticsearch mặc định giới hạn result window ở 10.000 hit; không nên tăng giới hạn lớn chỉ để hỗ trợ nút “trang cuối”.

### Duyệt sâu bằng search_after

Khi cần duyệt nhiều trang ổn định, dùng `search_after` với sort có thứ tự xác định. Search request tiếp theo truyền đúng mảng `sort` của hit cuối trang trước.

Ví dụ mở Point in Time:

~~~http
POST /products-vi-lab/_pit?keep_alive=1m
~~~

Response trả về PIT ID. Dùng PIT ID đó trong request search:

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "name": "điện thoại"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_shard_doc": "asc" }
  ]
}
~~~

Giả sử hit cuối trang đầu có trường `sort` là `[4.82, 17]`, request trang tiếp theo thêm:

~~~json
{
  "search_after": [4.82, 17]
}
~~~

Giá trị minh họa phải được thay bằng đúng mảng `sort` trả về từ hit cuối của trang trước. Không tự tính lại hoặc chỉ truyền `_score`; tie-breaker cũng cần được giữ.

Khi dùng PIT, không truyền index, routing hoặc preference trong request search tiếp theo vì các thông tin này đã được lưu trong PIT. Gia hạn `keep_alive` khi cần tiếp tục phân trang, và đóng PIT sau khi hoàn tất:

~~~http
DELETE /_pit
{
  "id": "PIT_ID_FROM_RESPONSE"
}
~~~

PIT giữ một view dữ liệu ổn định trong khoảng thời gian tồn tại. Không mở PIT rồi để quên; đặt thời hạn vừa đủ cho thao tác và đóng khi hoàn tất.

## 11. Kiểm thử chất lượng ranking bằng nhãn

Sau khi query trả kết quả đúng về mặt kỹ thuật, cần đánh giá thứ tự kết quả theo intent người dùng. `_rank_eval` nhận query và danh sách document đã được gán rating cho từng query.

Với truy vấn điện thoại, bộ nhãn nhỏ có thể là:

| Document | Rating | Giải thích |
|---|---:|---|
| `p-001` | 3 | Sản phẩm điện thoại phù hợp trực tiếp |
| `p-002` | 2 | Điện thoại phổ thông phù hợp |
| `p-008` | 1 | Điện thoại nhưng hiện hết hàng, ít phù hợp với mục tiêu mua ngay |

Gọi Ranking Evaluation API:

~~~http
POST /products-vi-lab/_rank_eval
{
  "requests": [
    {
      "id": "vi-phone-search",
      "request": {
        "query": {
          "multi_match": {
            "query": "smartphone",
            "fields": [
              "name^4",
              "name.folded^2",
              "description",
              "description.folded"
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products-vi-lab",
          "_id": "p-001",
          "rating": 3
        },
        {
          "_index": "products-vi-lab",
          "_id": "p-002",
          "rating": 2
        },
        {
          "_index": "products-vi-lab",
          "_id": "p-008",
          "rating": 1
        }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
~~~

`dcg.normalize: true` yêu cầu tính NDCG. Thang rating càng cao nghĩa là document càng phù hợp. Nếu cần metric nhị phân, dùng Precision@K hoặc MRR với `relevant_rating_threshold` phù hợp.

Đọc các trường quan trọng:

- `metric_score`: điểm tổng thể của phép đánh giá.
- `details`: kết quả theo từng request ID.
- `hits`: các document được truy xuất cùng rating nếu đã được gán nhãn.
- `unrated_docs`: document xuất hiện trong kết quả nhưng chưa có judgment.
- `failures`: query không thực thi được.

Document chưa có rating không đồng nghĩa với rating 0. Với Precision, `ignore_unlabeled: false` mặc định xem document chưa nhãn là không liên quan; `true` loại chúng khỏi phép tính. Hãy bổ sung qrels nếu `unrated_docs` nhiều, thay vì dùng tùy chọn bỏ qua nhãn để che độ phủ thấp.

Khi thay đổi boost, analyzer hoặc synonym, chạy lại cùng query set và qrels trên cùng index snapshot. So sánh baseline với candidate theo metric tổng thể và theo từng query. Không kết luận query mới tốt hơn chỉ vì `_score` cao hơn; `_score` không phải metric chất lượng độc lập.

## 12. Ma trận kiểm thử và tiêu chí hoàn thành

Chạy các kịch bản sau sau khi tạo index và nạp đủ 8 document:

| # | Kịch bản | Request / thao tác | Kết quả mong đợi |
|---:|---|---|---|
| 1 | Kiểm tra dữ liệu | `GET /products-vi-lab/_count` | Count bằng 8 |
| 2 | Tìm có dấu | Search `điện thoại` | Có các document p-001, p-002, p-008 |
| 3 | Tìm không dấu | Search `dien thoai` trên field folded | Tìm được nhóm điện thoại |
| 4 | Từ đồng nghĩa | Search `smartphone` | Tìm được sản phẩm có tên `Điện thoại` |
| 5 | Từ đồng nghĩa nhiều âm tiết | Search `laptop` | Có thể tìm document `Máy tính xách tay` qua synonym |
| 6 | Exact SKU | Term query `nv-x100` | Chỉ trả document p-001 |
| 7 | Filter còn hàng | `in_stock=true` | Loại p-008 |
| 8 | Filter danh mục và giá | `category_id=phones`, 8–18 triệu | Còn p-001 và p-002 |
| 9 | Brand facet | Terms aggregation trên `brand` | Bucket giữ nhãn gốc như Nova, Orion, Mộc |
| 10 | Price facet | Range aggregation trên `price_vnd` | Có bucket theo các khoảng giá |
| 11 | Facet sau lựa chọn | Brand trong `post_filter` | Hits lọc theo brand nhưng aggregation vẫn rộng |
| 12 | Deep pagination | PIT + `search_after` | Các trang không lặp hoặc bỏ hit trong cùng PIT |
| 13 | Ranking evaluation | `POST /products-vi-lab/_rank_eval` | Có metric score, details và không có failures |

Nếu một kết quả không như mong đợi, kiểm tra theo thứ tự:

1. Document có thực sự được index và `is_active`/`in_stock` có đúng không?
2. Field có mapping đúng type không?
3. Analyze API tạo ra token nào ở index time và search time?
4. Query có dùng đúng field (text, folded, keyword hoặc normalized) không?
5. Filter có vô tình loại document không?
6. Aggregation có bị giới hạn bởi query filter hoặc `post_filter` không?
7. Qrels có trỏ tới đúng index và document ID không?

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Query có dấu tìm thấy nhưng không dấu không thấy | Query không tìm qua `name.folded` hoặc analyzer không có `asciifolding` | Kiểm tra mapping và `_analyze` với `vi_folded_search` |
| `smartphone` không tìm thấy `điện thoại` | Synonym graph không được gắn vào search analyzer hoặc rule sai | Kiểm tra `vi_search` bằng Analyze API; tìm token synonym |
| Index tạo lỗi liên quan synonym | Rule không hợp lệ hoặc filter không parse được | Kiểm tra từng rule và thứ tự token filter |
| Field mới bị reject | `dynamic: strict` từ chối field ngoài mapping | Bổ sung mapping có kiểm soát hoặc sửa payload |
| Terms aggregation báo lỗi trên text | Aggregation dùng field text | Dùng keyword field hoặc subfield |
| Facet brand hiển thị chữ thường/bỏ dấu | Aggregation chạy trên field đã normalize | Aggregate trên `brand` gốc, filter trên `brand.normalized` |
| Chọn brand làm facet khác biến mất | Brand filter đặt trong `query.bool.filter` | Dùng `post_filter` nếu muốn giữ aggregation rộng |
| Hết hàng vẫn xuất hiện | Thiếu `in_stock` trong filter | Thêm filter bắt buộc theo nghiệp vụ |
| Search không trả document mới | Document chưa refresh hoặc Bulk item thất bại | Kiểm tra item response và refresh visibility |
| Bulk trả HTTP 200 nhưng dữ liệu thiếu | Một số item có lỗi | Kiểm tra `errors` và lỗi từng item |
| `search_after` bị lặp hoặc bỏ hit | Sort không ổn định hoặc không dùng cùng PIT | Dùng PIT, tie-breaker và copy `sort` từ hit cuối |
| NDCG hoặc Precision thấp | Query, rubric hoặc qrels chưa phù hợp | Xem `hits`, `unrated_docs`, ratings và query theo từng intent |

## 14. Tối ưu và đưa lab vào ứng dụng

Khi chuyển từ lab sang hệ thống thật:

- Giữ mapping ổn định và quản lý thay đổi bằng index version + alias. Không đổi type field trực tiếp trên index đang chứa dữ liệu.
- Đo analyzer và synonym trên tập query thực tế; không mở rộng synonym quá rộng làm tăng false positive.
- Giữ filter nghiệp vụ như active, stock, tenant hoặc visibility trong filter context.
- Chỉ aggregation trên keyword/numeric/date field phù hợp; đặt size cho terms bucket theo nhu cầu giao diện.
- Dùng Bulk API theo batch có kích thước phù hợp; kiểm tra item-level error và retry có giới hạn.
- Dùng `search_after` + PIT cho phân trang sâu; tránh tăng `index.max_result_window` nếu chưa có lý do.
- Theo dõi query latency, rejected requests, heap, refresh và số lượng bucket aggregation.
- Bảo vệ endpoint bằng API key/service account có quyền tối thiểu; dùng HTTPS và CA trust.
- Khi cập nhật synonym set ở production, quản lý version, kiểm thử thay đổi và dùng cơ chế reload được tài liệu phiên bản cluster hỗ trợ.
- Kết hợp `_rank_eval` với search analytics hoặc A/B test; offline metric không thay thế hành vi người dùng thực tế.

### Gợi ý cải tiến tiếp theo

Sau khi hoàn thành lab cơ bản, có thể mở rộng theo từng hướng:

1. **Autocomplete:** thêm subfield edge n-gram riêng cho prefix search; giữ analyzer search thông thường cho truy vấn hoàn chỉnh.
2. **Synonym quản trị tập trung:** dùng synonym sets được quản lý qua API/Kibana thay vì inline list khi danh sách lớn và cần cập nhật độc lập.
3. **Vietnamese segmentation:** tiền xử lý từ ghép tiếng Việt bằng segmenter phù hợp và đồng bộ cùng pipeline index/query.
4. **Relevance tuning:** thử `minimum_should_match`, phrase boost, function score hoặc rescore trên top N.
5. **Alias và reindex:** tạo `products-v2`, nạp lại dữ liệu, kiểm tra mapping/analyzer rồi chuyển alias.
6. **Ứng dụng Java/Spring:** đóng gói query builder và mapping vào repository/service; giữ filter, facet và sort trong một contract rõ ràng.

## 15. Dọn dẹp môi trường lab

Sau khi hoàn thành và lưu lại kết quả cần thiết, có thể xóa index thử nghiệm:

~~~http
DELETE /products-vi-lab
~~~

Chỉ chạy lệnh này trên index lab. Nếu đã dùng dữ liệu hoặc endpoint cho môi trường khác, xác minh tên index trước khi xóa.

## 16. Checklist hoàn thành

- [ ] Cluster kết nối được qua HTTPS và credential có quyền phù hợp.
- [ ] Index `products-vi-lab` được tạo với `dynamic: strict`.
- [ ] Analyzer index/search và normalizer tạo thành công.
- [ ] Analyze API kiểm tra được query tiếng Việt có dấu, không dấu và synonym.
- [ ] Bulk API nạp đủ 8 sản phẩm, không có item error.
- [ ] Full-text query tìm được tên và mô tả sản phẩm.
- [ ] SKU exact match dùng keyword field.
- [ ] Bool filter loại sản phẩm inactive/hết hàng và áp dụng category/price.
- [ ] Terms và range aggregations trả về facet đúng.
- [ ] `post_filter` chỉ lọc hits, không thu hẹp aggregation.
- [ ] PIT + `search_after` phân trang sâu ổn định.
- [ ] `_rank_eval` chạy được với qrels mẫu và không có failures.
- [ ] Đã xem xét độ phủ nhãn, query regression và giới hạn analyzer tiếng Việt.
- [ ] Đã ghi lại query, mapping và kết quả cần thiết trước khi dọn index lab.

## Tài liệu tham khảo

- [Elastic: Text analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis)
- [Elastic: Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elastic: Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms)
- [Elastic: Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter)
- [Elastic: ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter)
- [Elastic: Keyword normalizer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/normalizer)
- [Elastic: Filter search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results)
- [Elastic: Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elastic: Point in time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time)
- [Elastic: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic: Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)

