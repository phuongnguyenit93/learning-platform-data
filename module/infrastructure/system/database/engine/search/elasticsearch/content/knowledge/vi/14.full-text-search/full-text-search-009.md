# Thiết kế truy vấn nhiều trường cho tìm kiếm sản phẩm hoặc bài viết

## 1. Vì sao cần tìm kiếm trên nhiều trường?

Một cửa hàng trực tuyến có document sản phẩm gồm tên, thương hiệu, mô tả, danh mục và mã SKU. Người dùng có thể nhập “bàn phím cơ”, “Logitech”, hoặc “KB-1001”. Họ mong đợi:

- Tên sản phẩm khớp tốt được xếp cao hơn mô tả chỉ nhắc đến từ khóa.
- Thương hiệu và danh mục vẫn đóng góp vào kết quả.
- Mã SKU khớp chính xác được ưu tiên mạnh.
- Sản phẩm đang bán được hiển thị, sản phẩm ngừng kinh doanh bị lọc.
- Cụm từ gần như nguyên văn có thể được ưu tiên hơn kết quả chỉ chứa các từ rời rạc.

Một hệ thống quản lý bài viết có nhu cầu tương tự: tìm trong tiêu đề, tóm tắt, nội dung, tác giả và tag; tiêu đề thường quan trọng hơn phần thân bài.

Đây là bài toán **multi-field full-text search**. Thay vì chỉ gọi `match` trên một field, ứng dụng phối hợp nhiều field, analyzer và chiến lược relevance để vừa tăng khả năng tìm thấy tài liệu, vừa giữ thứ hạng hợp lý.

Bài thuộc chương **Tìm kiếm toàn văn** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Nội dung liên kết mapping, analyzer, Query DSL, relevance scoring, synonym, exact match, aggregation và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế mapping cho sản phẩm hoặc bài viết có nhiều trường văn bản.
2. Chọn giữa `best_fields`, `most_fields`, `cross_fields` và truy vấn phrase.
3. Kết hợp full-text query với `bool`, exact filter và điều kiện nghiệp vụ.
4. Dùng field boost, phrase boost và exact identifier để điều khiển relevance.
5. Thiết kế truy vấn gợi ý khi người dùng đang gõ, fuzzy matching và highlighting.
6. Phân tích thứ hạng bằng `_explain`, `profile` và tập truy vấn đánh giá.
7. Gọi truy vấn bằng REST, Java API Client và Spring Data Elasticsearch.

## 2. Bắt đầu từ cấu trúc dữ liệu và mục đích của từng field

Không nên chọn multi-field query trước khi hiểu dữ liệu nào được lưu trong từng field và field đó phục vụ mục đích gì.

### 2.1. Ví dụ document sản phẩm

```json
{
  "product_id": "p-1001",
  "sku": "KB-1001",
  "name": "Bàn phím cơ không dây Logitech",
  "brand": "Logitech",
  "category": "keyboard",
  "description": "Bàn phím cơ kết nối Bluetooth, thiết kế gọn nhẹ cho văn phòng",
  "tags": ["bluetooth", "mechanical", "wireless"],
  "active": true,
  "price_vnd": 1290000,
  "popularity": 850
}
```

Các field không có cùng vai trò:

| Field | Vai trò tìm kiếm | Mapping thường dùng |
|---|---|---|
| `name` | Nội dung quan trọng nhất, full-text | `text`; có thể thêm subfield `keyword` |
| `brand` | Có thể tìm toàn văn hoặc lọc chính xác | `keyword`, hoặc multi-field nếu cần cả hai |
| `category` | Lọc theo danh mục | `keyword` |
| `description` | Full-text, thường trọng số thấp hơn tên | `text` |
| `tags` | Lọc/tag exact, hoặc tìm toàn văn tùy yêu cầu | `keyword` hoặc mô hình riêng |
| `sku` | Mã định danh cần exact match | `keyword` |
| `active` | Lọc sản phẩm đang bán | `boolean` |
| `price_vnd` | Range, sort và aggregation | `long` |
| `popularity` | Tín hiệu xếp hạng phụ | `integer`/`long` |

Một truy vấn tốt không nhất thiết tìm trên mọi field. SKU, trạng thái và giá có ý nghĩa khác với tên/mô tả. Nếu đưa mọi field vào `multi_match`, truy vấn có thể rộng, score khó kiểm soát và kết quả sai mục tiêu.

### 2.2. Ví dụ document bài viết

```json
{
  "article_id": "a-2001",
  "title": "Thiết kế truy vấn nhiều trường trong Elasticsearch",
  "summary": "Kết hợp match, multi_match và bool query để cải thiện tìm kiếm",
  "body": "Elasticsearch hỗ trợ full-text search qua analyzer và Query DSL...",
  "author_name": "Nguyen An",
  "tags": ["elasticsearch", "search", "query-dsl"],
  "status": "published",
  "published_at": "2026-11-20T09:00:00Z"
}
```

Với bài viết:

- `title` thường có trọng số cao nhất.
- `summary` giúp xác định nội dung tổng quát.
- `body` rộng hơn và thường có trọng số thấp hơn.
- `author_name` có thể được tìm theo tên, nhưng không nên lấn át nội dung.
- `tags` và `status` thường dùng filter chính xác.

Thiết kế query phải phản ánh thứ tự quan trọng này, không chỉ đơn giản cộng tất cả field vào một danh sách.

## 3. Mapping và analyzer cho tìm kiếm nhiều trường

### 3.1. Tạo index sản phẩm mẫu

Ví dụ sau tạo index có field full-text, exact, sort/filter và gợi ý khi nhập:

```http
PUT /products-multifield-search-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "catalog_keyword_lower": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "sku": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "normalizer": "catalog_keyword_lower",
            "ignore_above": 256
          }
        },
        "copy_to": "name_suggest"
      },
      "name_suggest": {
        "type": "search_as_you_type"
      },
      "brand": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "category": {
        "type": "keyword"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "tags": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "active": {
        "type": "boolean"
      },
      "price_vnd": {
        "type": "long"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

Giải thích:

- `name` và `description` là `text` để phân tích thành token và phục vụ full-text.
- `name.raw` là multi-field `keyword` để exact match, sort hoặc aggregation theo toàn bộ tên.
- `sku` là `keyword`; normalizer giúp so khớp không phân biệt chữ hoa/thường và dấu theo bộ filter được khai báo.
- `brand` và `tags` dùng `keyword` vì ví dụ ưu tiên filter và exact match.
- `name_suggest` dùng `search_as_you_type`; `copy_to` đưa nội dung từ `name` vào field gợi ý mà không cần lặp key này trong JSON nguồn.
- `dynamic: strict` giúp phát hiện field ngoài schema. Nó không kiểm tra quyền truy cập hoặc quy tắc nghiệp vụ.

`number_of_replicas: 0` chỉ dành cho lab một node. Production cần chọn replica theo yêu cầu chịu lỗi và khả năng cluster.

### 3.2. Analyzer ảnh hưởng kết quả ở cả index và search time

Analyzer `catalog_text` dùng tokenizer standard, lowercase và asciifolding. Ví dụ tên:

```text
Bàn phím cơ không dây Logitech
```

có thể được phân tích thành các token dạng:

```text
ban, phim, co, khong, day, logitech
```

Đây là minh họa; token thực tế phụ thuộc analyzer và phiên bản. `asciifolding` giúp xử lý khác biệt dấu ở mức ký tự, **không phải bộ phân tích tiếng Việt chuyên sâu** và không giải quyết đầy đủ từ ghép, lỗi chính tả hay đồng nghĩa.

Kiểm tra bằng:

```http
POST /products-multifield-search-lab/_analyze
{
  "analyzer": "catalog_text",
  "text": "Bàn phím cơ không dây Logitech"
}
```

Đối với field `keyword`, normalizer tạo một giá trị token chuẩn hóa, không chia câu thành các từ như analyzer của `text`.

### 3.3. Nạp dữ liệu mẫu

```http
POST /products-multifield-search-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","sku":"KB-1001","name":"Bàn phím cơ không dây Logitech","brand":"Logitech","category":"keyboard","description":"Bàn phím cơ kết nối Bluetooth, thiết kế gọn nhẹ cho văn phòng","tags":["bluetooth","mechanical","wireless"],"active":true,"price_vnd":1290000,"popularity":850}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","sku":"KB-1002","name":"Bàn phím văn phòng có dây","brand":"Keychron","category":"keyboard","description":"Bàn phím nhỏ gọn phù hợp làm việc tại văn phòng","tags":["office","wired"],"active":true,"price_vnd":590000,"popularity":620}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","sku":"MS-1003","name":"Chuột không dây Logitech","brand":"Logitech","category":"mouse","description":"Chuột Bluetooth dùng cho máy tính xách tay và máy tính để bàn","tags":["bluetooth","wireless"],"active":true,"price_vnd":490000,"popularity":910}
{"index":{"_id":"p-1004"}}
{"product_id":"p-1004","sku":"KB-1004","name":"Bàn phím cơ gaming RGB","brand":"HyperX","category":"keyboard","description":"Bàn phím cơ chơi game với đèn RGB và switch tactile","tags":["gaming","mechanical"],"active":false,"price_vnd":1890000,"popularity":780}
{"index":{"_id":"p-1005"}}
{"product_id":"p-1005","sku":"MN-1005","name":"Màn hình 27 inch","brand":"Dell","category":"monitor","description":"Màn hình độ phân giải cao dành cho văn phòng","tags":["display","office"],"active":true,"price_vnd":3690000,"popularity":700}
```

Bulk body là NDJSON, không phải JSON array. Mỗi action và source là một dòng riêng; HTTP request thật cần newline cuối. Kiểm tra `errors` và từng `items`. `refresh=wait_for` giúp kết quả search lab nhìn thấy các document sau khi ghi.

## 4. Multi-field query với `multi_match`

`multi_match` tìm cùng một chuỗi trên nhiều field. Nó là một trong những query quan trọng nhất khi xây tìm kiếm sản phẩm hoặc bài viết.

Ví dụ cơ bản:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": [
        "name",
        "description"
      ]
    }
  }
}
```

Nếu không khai báo `fields`, query có thể dùng default field theo cấu hình cluster/index; không nên dựa vào mặc định này cho API nghiệp vụ quan trọng. Khai báo tường minh giúp kiểm soát field và relevance ổn định hơn.

### 4.1. Boost field bằng ký hiệu `^`

Ví dụ:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": [
        "name^4",
        "description"
      ]
    }
  }
}
```

`name^4` tăng trọng số đóng góp từ field `name` so với field mô tả. Hệ số boost là một phần của scoring, **không có nghĩa kết quả chắc chắn có điểm gấp đúng bốn lần**; điểm còn phụ thuộc BM25, term frequency, inverse document frequency, độ dài field và loại multi-match query.

Thông thường:

- `name^4`: tên sản phẩm là tín hiệu mạnh.
- `brand^2`: thương hiệu có trọng số trung bình nếu tìm kiếm thương hiệu là use case phổ biến.
- `description^1`: mô tả đóng góp bổ sung.

Không nên chọn boost chỉ theo cảm tính. Dùng bộ query đánh giá, quan sát top-k và điều chỉnh theo chất lượng relevance.

### 4.2. Các loại `multi_match` quan trọng

`multi_match` có nhiều `type`, mỗi loại kết hợp score của field khác nhau.

| Type | Cách hiểu | Dùng khi |
|---|---|---|
| `best_fields` | Tìm field khớp tốt nhất, các field khác có thể đóng góp qua `tie_breaker` | Một field đơn lẻ thường chứa đủ cụm truy vấn, ví dụ tên hoặc mô tả. |
| `most_fields` | Kết hợp điểm từ nhiều field khớp | Cùng nội dung được index nhiều cách, ví dụ `title` và các subfield analyzer khác. |
| `cross_fields` | Xem nhiều field như các phần của một nội dung; term có thể xuất hiện ở các field khác nhau | Trường dữ liệu được tách thành nhiều phần như first name/last name hoặc tên và thương hiệu trong mô hình phù hợp. |
| `phrase` | Tìm cụm từ trên từng field | Muốn ưu tiên cụm từ xuất hiện liên tiếp. |
| `phrase_prefix` | Tìm cụm từ có token cuối là prefix | Gợi ý tìm kiếm khi người dùng đang gõ; cần kiểm soát mở rộng. |
| `bool_prefix` | Kết hợp bool matching và prefix cho token cuối | Tìm kiếm tức thời với `search_as_you_type`. |

### 4.3. `best_fields`: ưu tiên field khớp tốt nhất

Đây là type mặc định của `multi_match`. Nó sử dụng cách kết hợp gần với `dis_max`: field có score cao nhất là tín hiệu chính, các field khác có thể đóng góp thêm qua `tie_breaker`.

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim co",
      "type": "best_fields",
      "fields": [
        "name^4",
        "description"
      ],
      "tie_breaker": 0.2
    }
  }
}
```

`tie_breaker` từ 0 đến 1 điều chỉnh mức đóng góp của các field không có điểm cao nhất. Giá trị lớn hơn làm nhiều field cùng khớp đóng góp nhiều hơn. Nếu muốn chỉ lấy field tốt nhất, giá trị mặc định 0 thường phù hợp.

Dùng `best_fields` khi một sản phẩm có thể được nhận diện bởi tên hoặc mô tả, nhưng khớp tốt trong tên quan trọng hơn nhiều field cùng nhắc một từ.

### 4.4. `most_fields`: kết hợp nhiều biểu diễn của cùng nội dung

Ví dụ một tiêu đề có các biểu diễn:

- `title`: analyzer chuẩn.
- `title.folded`: bỏ dấu.
- `title.stemmed`: analyzer stemming cho ngôn ngữ phù hợp.

Query:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch search",
      "type": "most_fields",
      "fields": [
        "title^3",
        "title.folded^2",
        "title.stemmed"
      ]
    }
  }
}
```

`most_fields` cộng/kết hợp tín hiệu từ nhiều field khớp. Cách này có thể tăng điểm khi nhiều cách phân tích cùng hỗ trợ truy vấn, nhưng cũng có nguy cơ **tính lặp tín hiệu** nếu các field chỉ là những bản sao gần như giống nhau. Cần đo kết quả thực tế.

### 4.5. `cross_fields`: một truy vấn trải trên nhiều field

Giả sử tên sản phẩm được lưu trong hai field:

```json
{
  "brand": "Logitech",
  "name": "Bàn phím cơ không dây"
}
```

Người dùng nhập `"logitech ban phim"`. Nếu dùng `best_fields`, một field riêng lẻ có thể không chứa đủ các term. `cross_fields` phù hợp với trường hợp các field là những phần của một nội dung cần được xem xét cùng nhau:

Ví dụ phù hợp hơn là hồ sơ tác giả có hai field `first_name` và `last_name`, đều là `text` và dùng cùng search analyzer:

```http
GET /authors/_search
{
  "query": {
    "multi_match": {
      "query": "nguyen an",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

Một document có `first_name: "Nguyen"` và `last_name: "An"` có thể khớp vì các term được tìm xuyên qua nhóm field tương thích. Ví dụ này giả định mapping của cả hai field dùng cùng analyzer. Không nên lấy `brand` dạng `keyword` và `name` dạng `text` ở index sản phẩm làm một nhóm cross-fields tương đương; analyzer khác nhau có thể khiến Elasticsearch chia chúng thành các nhóm riêng.

Với `cross_fields`:

- Các field có cùng search analyzer thường được nhóm để xử lý theo hướng term-centric.
- Từng term có thể được tìm trên một trong các field trong nhóm.
- Nếu analyzer khác nhau, các field có thể được tách thành những nhóm khác nhau, làm hành vi không còn như một field hợp nhất.
- `operator` và `minimum_should_match` có ý nghĩa theo nhóm field, cần đọc kết quả thực tế.

Đừng dùng `cross_fields` chỉ vì có nhiều field. Nó phù hợp nhất khi các field đại diện cho **các phần của cùng một thuộc tính logic**. Với tên sản phẩm và mô tả dài có vai trò khác nhau, `best_fields` thường dễ kiểm soát hơn.

## 5. Phrase matching và ưu tiên cụm từ chính xác

### 5.1. `match_phrase`

`match_phrase` yêu cầu token khớp theo thứ tự/vị trí gần nhau theo cách query định nghĩa:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match_phrase": {
      "name": {
        "query": "ban phim co",
        "slop": 0
      }
    }
  }
}
```

`slop: 0` yêu cầu phrase liền nhau theo vị trí token. Tăng `slop` cho phép một số khoảng cách/hoán vị nhất định; không nên tăng quá lớn nếu cụm từ cần chính xác.

### 5.2. `multi_match` kiểu phrase

Khi cần tìm phrase trên nhiều field:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "type": "phrase",
      "fields": [
        "name^4",
        "description"
      ],
      "slop": 0
    }
  }
}
```

Phrase query thường nên dùng như tín hiệu bổ sung trong `bool.should` để tăng điểm kết quả có cụm khớp tốt, trong khi `match` bình thường vẫn cung cấp recall rộng hơn.

### 5.3. Phrase prefix

`phrase_prefix` hỗ trợ query trong đó token cuối là prefix. Ví dụ:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim kh",
      "type": "phrase_prefix",
      "fields": ["name"],
      "max_expansions": 20
    }
  }
}
```

`max_expansions` giới hạn số prefix expansion ở token cuối. Dạng này có thể hữu ích cho gợi ý cụm từ, nhưng cần giới hạn expansion và đánh giá hiệu năng. Với search-as-you-type, `bool_prefix` thường là lựa chọn phù hợp hơn.

## 6. Kết hợp multi-field query với bool

Một truy vấn sản phẩm thực tế thường gồm:

- Điều kiện full-text bắt buộc.
- Điều kiện lọc nghiệp vụ.
- Các tín hiệu boost tùy chọn.
- Có thể có exact match SKU hoặc phrase match.

### 6.1. Phân biệt must, should và filter

| Clause | Ảnh hưởng tập kết quả | Ảnh hưởng score |
|---|---|---|
| `must` | Document phải khớp | Có |
| `filter` | Document phải khớp | Không |
| `should` | Tùy `minimum_should_match`; thường là tín hiệu tùy chọn khi có must/filter | Có |
| `must_not` | Loại document khớp | Không |

Điều kiện như `active=true`, category, khoảng giá hoặc tenant thường đặt trong `filter`. Tìm kiếm văn bản đặt trong `must` hoặc `should` tùy nghiệp vụ.

### 6.2. Truy vấn sản phẩm tổng hợp

```http
GET /products-multifield-search-lab/_search
{
  "size": 20,
  "track_total_hits": true,
  "_source": [
    "product_id",
    "sku",
    "name",
    "brand",
    "category",
    "price_vnd",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "ban phim khong day",
            "type": "best_fields",
            "fields": [
              "name^4",
              "description"
            ],
            "operator": "or",
            "minimum_should_match": "75%"
          }
        }
      ],
      "filter": [
        { "term": { "active": true } },
        { "term": { "category": "keyboard" } },
        {
          "range": {
            "price_vnd": {
              "lte": 2000000
            }
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "name": {
              "query": "ban phim khong day",
              "boost": 3
            }
          }
        },
        {
          "term": {
            "sku": {
              "value": "KB-1001",
              "boost": 8
            }
          }
        },
        {
          "term": {
            "brand": {
              "value": "Logitech",
              "boost": 1.5
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "popularity": "desc" }
  ]
}
```

Phân tích:

1. `must` yêu cầu sản phẩm khớp full-text trên tên hoặc mô tả.
2. `name^4` ưu tiên tên hơn mô tả.
3. `minimum_should_match: "75%"` yêu cầu một tỷ lệ term phù hợp theo semantics của query type.
4. `filter` loại sản phẩm không active, sai category hoặc vượt giá; các filter không làm tăng relevance score.
5. `should` tăng điểm nếu tên khớp phrase, SKU khớp chính xác hoặc thương hiệu khớp.
6. Sort theo `_score` trước, popularity sau; popularity chỉ được dùng làm tiêu chí tiếp theo khi giá trị sort trước đó bằng nhau.

**Lưu ý:** `should` ở cấp `bool` là tùy chọn mặc định khi cùng query có `must` hoặc `filter`. Ở ví dụ này nó chỉ boost. Nếu muốn ít nhất một tín hiệu should phải khớp, thêm `minimum_should_match: 1` ở cấp bool; điều này thay đổi tập kết quả.

### 6.3. Tìm SKU mà không bắt buộc full-text match

Truy vấn ở trên đặt full-text trong `must`, nên một SKU exact match nhưng không khớp tên/mô tả vẫn không được trả về. Nếu nghiệp vụ muốn SKU chính xác có thể tự nó đủ điều kiện, chuyển các tín hiệu tìm kiếm vào `should` và yêu cầu tối thiểu một nhánh:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        {
          "term": {
            "sku": {
              "value": "KB-1001",
              "boost": 10
            }
          }
        },
        {
          "multi_match": {
            "query": "ban phim khong day",
            "fields": ["name^4", "description"],
            "type": "best_fields"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Đây là một quyết định nghiệp vụ quan trọng: **SKU exact match có phải một đường tìm kiếm độc lập hay chỉ là tín hiệu boost cho kết quả full-text?** Chọn cấu trúc bool theo câu trả lời đó.

## 7. Thiết kế truy vấn nhiều trường cho bài viết

Với bài viết, tiêu đề và tóm tắt thường có trọng số cao hơn nội dung dài.

### 7.1. Mapping minh họa

```http
PUT /articles-multifield-search-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "article_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "article_text"
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "author_name": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 128 }
        }
      },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" },
      "view_count": { "type": "long" }
    }
  }
}
```

### 7.2. Query ưu tiên title, summary và body

```http
GET /articles-multifield-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "elasticsearch multi field query",
            "type": "best_fields",
            "fields": [
              "title^5",
              "summary^3",
              "body"
            ],
            "minimum_should_match": "75%"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "elasticsearch multi field",
              "boost": 4
            }
          }
        },
        {
          "term": {
            "tags": {
              "value": "elasticsearch",
              "boost": 1.5
            }
          }
        }
      ]
    }
  }
}
```

Ở đây:

- `title^5` ưu tiên tiêu đề.
- `summary^3` có vai trò hỗ trợ.
- `body` cung cấp recall rộng.
- `status=published` nằm trong filter, không làm tăng score.
- Phrase match trên title và tag là tín hiệu boost.

Nếu người dùng tìm theo tác giả, nên thêm một nhánh query có chủ đích cho `author_name` hoặc một search mode riêng. Đưa mọi field vào cùng một `multi_match` có thể khiến bài viết được xếp cao chỉ vì tên tác giả trùng từ khóa trong khi nội dung không liên quan.

## 8. Hiểu các tham số ảnh hưởng số term phải khớp

### 8.1. `operator`

`operator` có thể là `or` hoặc `and`:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match": {
      "name": {
        "query": "ban phim khong day",
        "operator": "and"
      }
    }
  }
}
```

- `or` cho phép document chứa một hoặc nhiều term phù hợp; recall cao hơn.
- `and` yêu cầu mọi term sau phân tích đều phù hợp; precision có thể cao hơn nhưng dễ bỏ sót nếu query dài hoặc người dùng gõ thừa từ.

Với `best_fields`, `operator` thường áp dụng trong từng field; không nên giả định nó tự chia các term tùy ý giữa mọi field. Nếu cần term-centric matching qua nhiều field, xem `cross_fields` hoặc `combined_fields` tùy phiên bản và use case.

### 8.2. `minimum_should_match`

Cho phép yêu cầu một số lượng/tỷ lệ term tối thiểu khớp:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "ban phim co khong day logitech",
        "minimum_should_match": "60%"
      }
    }
  }
}
```

Giá trị có thể là số tuyệt đối, phần trăm hoặc biểu thức phức tạp. Tỷ lệ được tính trên số clause/term sau quá trình phân tích theo semantics của query. Cần thử với truy vấn ngắn và dài, vì một ngưỡng quá cao có thể làm mất recall, còn quá thấp có thể trả nhiều kết quả nhiễu.

### 8.3. Field boost và query boost khác nhau

- **Field boost**: `name^4` ưu tiên một field trong `multi_match`.
- **Query boost**: `"boost": 3` tăng trọng số của một nhánh query cụ thể.
- **Function score**: kết hợp score văn bản với tín hiệu bên ngoài như popularity, freshness hoặc rating.

Boost không phải xác suất và không có đơn vị kinh doanh. Không nên diễn giải `_score=12` là sản phẩm “liên quan gấp đôi” sản phẩm có `_score=6`.

## 9. Tìm kiếm khi người dùng đang nhập

Full-text search cho chuỗi hoàn chỉnh và typeahead có mục tiêu khác nhau. Khi người dùng mới nhập `ban phi`, token cuối chưa hoàn chỉnh; query thường cần prefix matching.

### 9.1. `search_as_you_type` và `bool_prefix`

Index lab đã có field `name_suggest` dạng `search_as_you_type`. Query:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phi",
      "type": "bool_prefix",
      "fields": [
        "name_suggest",
        "name_suggest._2gram",
        "name_suggest._3gram"
      ]
    }
  }
}
```

`search_as_you_type` tạo các subfield phục vụ prefix và shingles. Query `bool_prefix` phân tích query, dùng term matching cho các token trước và prefix matching cho token cuối theo cơ chế query type.

Lợi ích:

- Hỗ trợ tìm khi người dùng chưa nhập xong từ cuối.
- Có thể tận dụng subfield shingle để ưu tiên cụm liền nhau.
- Không cần tự xây nhiều truy vấn prefix riêng lẻ cho mọi vị trí.

Đổi lại, field này có chi phí index bổ sung. Chỉ bật cho các field cần typeahead, không áp dụng tràn lan cho toàn bộ text.

### 9.2. Prefix và phrase_prefix

`prefix` trên keyword field phù hợp khi tìm prefix của một mã hoặc giá trị keyword. `phrase_prefix` trên text query phù hợp gợi ý cụm từ, nhưng số expansion cần được giới hạn. Đừng dùng wildcard `*term*` trên mọi field cho mỗi ký tự người dùng gõ; truy vấn có thể tốn tài nguyên.

### 9.3. Fuzzy matching cho lỗi gõ

Nếu người dùng gõ `logiteh` thay vì `logitech`, fuzzy matching có thể tìm các term gần nhau:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "logiteh",
      "fields": ["name", "description"],
      "fuzziness": "AUTO",
      "prefix_length": 2,
      "max_expansions": 20
    }
  }
}
```

Fuzzy matching dùng khoảng cách chỉnh sửa ký tự (edit distance) và có thể tăng số term expansion. Hãy giới hạn:

- Dùng fuzzy cho field text thích hợp, không dùng cho SKU/mã cần exact.
- Đặt `prefix_length` để giữ một phần đầu term chính xác.
- Giới hạn `max_expansions`.
- Không mặc định kết hợp fuzzy với mọi loại multi-match; một số query type như phrase không hỗ trợ `fuzziness`.
- Cân nhắc chỉ bật fuzzy khi truy vấn bình thường không có kết quả hoặc khi độ dài term đủ lớn.

Fuzzy không hiểu đồng nghĩa. `laptop` và `máy tính xách tay` cần synonym hoặc semantic search, không phải fuzzy.

## 10. Highlight kết quả

Highlight giúp UI hiển thị đoạn văn bản có term khớp:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"]
    }
  },
  "highlight": {
    "pre_tags": ["<mark>"],
    "post_tags": ["</mark>"],
    "fields": {
      "name": {
        "number_of_fragments": 0
      },
      "description": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

`number_of_fragments: 0` yêu cầu trả toàn bộ field trong highlight theo cách phù hợp; với description dài, fragment giúp giới hạn đoạn trích. Highlight:

- Không thay đổi tập hit hoặc relevance score.
- Có thể khác nhau theo highlighter type và analyzer.
- Có thể trả nội dung source đã được đánh dấu; UI phải escape/hiển thị an toàn, không chèn HTML tùy ý vào DOM.
- Không phải bằng chứng đầy đủ rằng mọi từ trong query đều khớp ở đúng vị trí.

## 11. Kết hợp relevance với popularity hoặc freshness

BM25 là cơ chế scoring mặc định thường gặp cho text fields. Nhưng hệ thống sản phẩm/bài viết đôi khi cần thêm tín hiệu nghiệp vụ:

- Popularity/view count.
- Ngày xuất bản hoặc độ mới.
- Rating/quality score.
- Tồn kho hoặc trạng thái ưu tiên.

Không nên sort hoàn toàn theo popularity nếu mục tiêu là relevance; một sản phẩm nổi tiếng nhưng không liên quan có thể vượt lên trên kết quả đúng.

### 11.1. Function score

Ví dụ kết hợp text relevance với tín hiệu popularity:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "multi_match": {
          "query": "ban phim",
          "fields": ["name^4", "description"]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 0.2,
        "missing": 0
      },
      "boost_mode": "sum",
      "score_mode": "sum"
    }
  }
}
```

`log1p` giúp giảm ảnh hưởng quá lớn của popularity khi giá trị tăng cao. `factor` và `boost_mode` quyết định mức độ tín hiệu này kết hợp với score văn bản. Cần hiệu chỉnh bằng đánh giá offline và A/B test; một công thức score đẹp về mặt kỹ thuật chưa chắc cải thiện conversion hoặc satisfaction.

### 11.2. Sort và score là hai mục tiêu khác nhau

Nếu request có:

```json
{
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

thì kết quả được sắp xếp theo giá, không còn ưu tiên `_score` như thứ tự chính. Nếu muốn relevance trước, thêm `"_score": "desc"` trước field sort. Nếu mục tiêu thật sự là giá thấp nhất, hãy chấp nhận đó là một chế độ sắp xếp nghiệp vụ khác.

## 12. Debug relevance: explain và profile

### 12.1. Explain cho một document

Khi một document được xếp quá cao hoặc quá thấp:

```http
GET /products-multifield-search-lab/_explain/p-1001
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"],
      "type": "best_fields"
    }
  }
}
```

`_explain` giúp phân rã lý do một document khớp và các thành phần đóng góp vào score. Dùng nó để hiểu:

- Field nào khớp query.
- Term nào đóng góp điểm.
- Boost tác động thế nào.
- Vì sao một document được đánh giá cao/thấp.

Không nên bật explain cho toàn bộ kết quả production vì response lớn và chi phí cao.

### 12.2. Profile query

```http
GET /products-multifield-search-lab/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"],
      "type": "best_fields"
    }
  }
}
```

`profile` cung cấp thông tin thời gian thực thi nội bộ của query trên shard. Nó hữu ích để điều tra query tốn tài nguyên, nhưng bản thân profiling thêm overhead và response phức tạp. Không dùng `profile:true` mặc định cho mọi request người dùng.

### 12.3. Bộ truy vấn đánh giá relevance

Nên lưu một bộ truy vấn đại diện:

| Query | Kết quả mong đợi | Điều cần kiểm tra |
|---|---|---|
| `ban phim` | Sản phẩm bàn phím lên cao | Tên có boost hơn mô tả không? |
| `logitech` | Sản phẩm Logitech | Brand exact/filter có hoạt động? |
| `KB-1001` | SKU tương ứng đứng đầu | Exact identifier có được ưu tiên? |
| `ban phim khong day` | Tên khớp cụm lên cao | Phrase boost có hữu ích? |
| `logiteh` | Kết quả gần đúng nếu fuzzy bật | Fuzzy có sinh false positive? |
| `man hinh` | Màn hình, không phải bàn phím | Query có đủ precision? |

Đo các chỉ số như Precision@k, Recall@k, MRR hoặc NDCG khi có tập nhãn relevance. Nếu chưa có nhãn, bắt đầu bằng đánh giá thủ công có tiêu chí và log truy vấn thực tế.

## 13. Tối ưu hiệu năng cho multi-field search

### 13.1. Không tìm trên mọi field

Mỗi field bổ sung có thể tăng công việc query và scoring. Chỉ đưa vào `fields` những field có giá trị tìm kiếm rõ ràng. Không thêm:

- Các field số/boolean vào multi_match text.
- Field metadata hoặc mã cần exact vào full-text query.
- Field body rất dài với boost cao nếu title/summary đã đủ phân biệt.
- Hàng loạt subfield gần như trùng nhau chỉ để tăng số lần match.

### 13.2. Dùng filter cho điều kiện không cần score

Đưa active/category/tenant/status/range vào `bool.filter` để không tính relevance cho điều kiện cấu trúc. Filter context có thể tận dụng cơ chế cache phù hợp, nhưng không nên giả định mọi filter luôn được cache hoặc làm query nhanh hơn trong mọi tình huống.

### 13.3. Giới hạn kết quả và payload

- Chọn `size` phù hợp.
- Dùng `_source` filtering để chỉ lấy field UI cần.
- Giới hạn total hit tracking khi không cần tổng chính xác.
- Dùng PIT + `search_after` cho phân trang sâu thay vì tăng `from` vô hạn.
- Tránh highlight body dài với quá nhiều fragment nếu không cần.

### 13.4. Tối ưu mapping trước khi tối ưu query

Nếu query cần exact match, hãy dùng keyword subfield thay vì bật fielddata trên text. Nếu cần autocomplete, dùng search_as_you_type hoặc mô hình prefix đã đánh giá thay vì wildcard tràn lan. Nếu cần synonym, cân nhắc search-time synonym graph và kiểm tra query expansion.

## 14. Java API Client: truy vấn nhiều trường

Ví dụ Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.List;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> search(String text)
            throws IOException {
        return client.search(s -> s
            .index("products-multifield-search-lab")
            .size(20)
            .query(q -> q.bool(b -> b
                .must(m -> m.multiMatch(mm -> mm
                    .query(text)
                    .type(TextQueryType.BestFields)
                    .fields(List.of("name^4", "description"))
                ))
                .filter(f -> f.term(t -> t
                    .field("active")
                    .value(true)
                ))
            )),
            Product.class
        );
    }
}
```

Ví dụ trên thể hiện query text và filter active. Trong code thật, nên kiểm tra chuỗi query rỗng, giới hạn độ dài, thêm filter tenant từ identity đã xác thực, kiểm soát size và xử lý timeout/partial shard failure.

### 14.1. Exact SKU cùng full-text

Có thể thêm nhánh should trong builder:

```java
.should(sq -> sq.term(t -> t
    .field("sku")
    .value(text)
    .boost(8.0f)
))
```

Đoạn builder này là một phần bổ sung trong lambda `bool` ở ví dụ trên. Nếu muốn exact SKU tự nó đủ điều kiện trả kết quả, cần đặt full-text và exact branch trong `should` với `minimum_should_match(1)`; nếu không, `must` full-text vẫn bắt buộc.

## 15. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository và `ElasticsearchOperations` để thực hiện search. Có thể dùng `@Query` với JSON Query DSL cho truy vấn đơn giản:

```java
import org.springframework.data.elasticsearch.annotations.Query;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;
import java.util.List;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    @Query("""
      {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "?0",
                "type": "best_fields",
                "fields": ["name^4", "description"]
              }
            }
          ],
          "filter": [
            { "term": { "active": true } }
          ]
        }
      }
      """)
    List<Product> searchCatalog(String text);
}
```

Ví dụ minh họa cách khai báo JSON query trong annotation. Cú pháp text block yêu cầu Java hỗ trợ text blocks; cách bind tham số và giới hạn annotation cần đối chiếu đúng phiên bản Spring Data Elasticsearch của dự án.

Khi query có nhiều điều kiện động, sort, highlight, aggregations hoặc multi-tenant filters, nên xây query ở service bằng `NativeQuery`/`ElasticsearchOperations` hoặc dùng Java API Client. Tránh nối chuỗi JSON thủ công từ input vì dễ lỗi escaping và có thể mở ra truy vấn ngoài phạm vi dự kiến.

### 15.1. Tách query builder khỏi controller

Một kiến trúc hợp lý:

```text
HTTP Controller
     |
     v
Search Service
     |
     +--> Validate query text
     +--> Resolve authorized tenant
     +--> Build multi_match
     +--> Add filters and sort
     +--> Add highlight/source fields
     |
     v
Spring Data Elasticsearch / Java API Client
     |
     v
Elasticsearch index
```

Controller chỉ nhận tham số người dùng và trả response; service quyết định field nào được tìm, tenant nào được phép truy cập và trọng số relevance. Điều này giúp tránh việc client gửi tên field, index hoặc Painless script tùy ý.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tìm thấy trong description nhưng title match không nổi bật | Boost field chưa phù hợp hoặc query type không như dự kiến | Đo relevance, tăng/giảm field boost và dùng explain. |
| Query nhiều từ không khớp khi từ nằm ở nhiều field | Dùng best_fields với operator and khiến từng field phải chứa đủ term | Xem cross_fields/combined_fields nếu các field cùng logic; hoặc điều chỉnh query. |
| Kết quả lặp điểm bất thường với nhiều subfield | most_fields cộng tín hiệu từ nhiều biểu diễn tương tự | Giảm số subfield, điều chỉnh boost hoặc dùng best_fields. |
| SKU không được ưu tiên | SKU được đưa vào text query thay vì exact keyword branch | Dùng term query trên keyword field và boost. |
| Bài viết cũ đứng trên bài mới dù relevance tương đương | Chưa đưa freshness vào score/sort | Thêm tín hiệu freshness có kiểm soát hoặc sort theo score rồi ngày. |
| Typeahead chậm | Prefix expansion quá rộng, query trên nhiều field hoặc batch size lớn | Dùng search_as_you_type, giới hạn fields/size và benchmark. |
| Fuzzy trả quá nhiều kết quả | Fuzziness/max_expansions quá rộng hoặc áp dụng lên field không phù hợp | Giới hạn fuzziness, prefix_length và chỉ bật khi cần. |
| Highlight không giống kết quả match | Highlighter và analyzer/field mapping khác nhau, fragment giới hạn | Kiểm tra field highlight, analyzer và highlighter type. |
| Sort theo tên không theo thứ tự mong muốn | Sort trên keyword không áp dụng collation nghiệp vụ | Tạo sort key/normalizer phù hợp và test dữ liệu ngôn ngữ. |
| Query chỉ trả active nhưng không đúng tenant | Thiếu tenant filter hoặc tenant lấy từ client | Gắn tenant filter từ identity đã xác thực; dùng DLS nếu phù hợp. |
| Query builder Java lỗi compile | Version Java API Client khác ví dụ | Dùng API đúng dependency, kiểm tra generated builder/enum. |

## 17. Checklist thiết kế truy vấn sản phẩm hoặc bài viết

**Dữ liệu và mapping**

- Field nào là full-text? Field nào chỉ exact/filter?
- Có analyzer phù hợp ngôn ngữ, dấu và synonym không?
- Có keyword subfield cho sort/exact/aggregation không?
- Có field typeahead riêng khi cần autocomplete không?

**Query và relevance**

- Chọn `best_fields`, `most_fields` hay `cross_fields` theo cấu trúc dữ liệu?
- Field boost phản ánh đúng tầm quan trọng nghiệp vụ?
- Phrase và exact match được dùng làm tín hiệu bổ sung hay nhánh tìm độc lập?
- Filter có được tách khỏi score trong `bool.filter`?
- `minimum_should_match` có hợp lý với query ngắn/dài?

**Hiệu năng và vận hành**

- Có giới hạn size, fields, highlight và fuzzy expansion?
- Có benchmark với truy vấn đại diện và tập relevance?
- Có dùng explain/profile khi điều tra và tắt ở luồng thông thường?
- Có xử lý phân trang sâu bằng PIT + `search_after`?
- Tenant filter/authorization được áp dụng ở server?

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Thiết kế search cho catalog

Với index `products-multifield-search-lab`:

1. Tạo query tìm `logitech ban phim khong day` trên name, description và brand.
2. Ưu tiên name hơn description.
3. Chỉ trả active products, category keyboard và giá dưới 2 triệu.
4. Boost SKU exact match nếu query trùng SKU.
5. Bổ sung phrase boost và highlight name/description.

Giải thích vì sao mỗi clause nằm trong must, should hay filter.

### Bài tập 2 — Thiết kế search cho bài viết

Tạo query trên title, summary và body với trọng số 5:3:1. Chỉ trả bài published, ưu tiên phrase trong title và tag exact. Đánh giá kết quả với ít nhất năm truy vấn đại diện.

### Bài tập 3 — So sánh multi_match type

Với cùng bộ document và query:

- Chạy `best_fields`.
- Chạy `most_fields` trên các subfield khác analyzer.
- Chạy `cross_fields` trên những field đại diện cùng nội dung.

Ghi lại top 10, score và giải thích thay đổi thứ hạng.

### Bài tập 4 — Typeahead và fuzzy

Thử `bool_prefix` cho `name_suggest` với query chưa hoàn chỉnh. So sánh với fuzzy query cho lỗi gõ. Đo p95 latency và số false positives.

### Câu hỏi

1. Khi nào nên dùng best_fields thay cho most_fields?
2. Vì sao cross_fields phù hợp với field là các phần của cùng một nội dung?
3. Field boost có phải score cuối cùng nhân đúng hệ số boost không?
4. Vì sao điều kiện active/category nên đặt trong filter?
5. `should` có mặc định bắt buộc khớp khi bool đã có must không?
6. Khi nào exact SKU phải là nhánh độc lập thay vì chỉ boost?
7. Search_as_you_type khác fuzzy matching thế nào?
8. Highlight có làm thay đổi score hoặc tập hit không?
9. Vì sao cần explain và bộ truy vấn đánh giá relevance?
10. Khi nào sort theo popularity/price làm mất ưu tiên relevance?

## 19. Tài liệu tham khảo chính thức

- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): các type `best_fields`, `most_fields`, `cross_fields`, phrase và bool prefix.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text query, analyzer, operator và minimum_should_match.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): must, should, filter và must_not.
- [Search as you type field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): mapping và query cho typeahead.
- [Highlighting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/highlighting): hiển thị đoạn văn bản khớp.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): phân tích score của một document.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): điều tra chi phí thực thi query.
- [Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query): kết hợp text score với tín hiệu nghiệp vụ.

**Ghi nhớ:** Tìm kiếm nhiều trường không chỉ là thêm nhiều tên field vào `multi_match`. Hãy chọn đúng field type và analyzer, xác định field nào quan trọng hơn, chọn `best_fields`/`most_fields`/`cross_fields` theo quan hệ giữa dữ liệu, rồi kết hợp full-text với exact query và filter bằng `bool`. Đánh giá relevance trên truy vấn thực tế, dùng phrase/boost có chủ đích và theo dõi chi phí khi thêm fuzzy, typeahead hoặc nhiều subfield. Một thiết kế tốt giúp sản phẩm hoặc bài viết liên quan xuất hiện đúng vị trí, đồng thời giữ truy vấn dễ hiểu, dễ tối ưu và dễ bảo trì.
