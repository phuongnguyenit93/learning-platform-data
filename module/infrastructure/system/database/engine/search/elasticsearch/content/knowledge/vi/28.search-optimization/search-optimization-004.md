# Tối ưu filter, số field tìm kiếm và truy vấn wildcard

## 1. Vì sao cần tối ưu ba thành phần này?

Một truy vấn Elasticsearch có thể chậm dù index không quá lớn nếu ứng dụng:

- Đưa các điều kiện lọc vào query context khiến Elasticsearch phải tính điểm relevance cho những điều kiện không cần xếp hạng.
- Tìm trên quá nhiều field bằng `multi_match` hoặc wildcard field expansion.
- Dùng wildcard bắt đầu bằng `*`, buộc hệ thống xem xét một phạm vi term rất rộng.
- Dùng field sai kiểu, ví dụ tìm chính xác trên `text` thay vì `keyword`.
- Trả quá nhiều field và quá nhiều hit trong response.

Ba nhóm tối ưu trong bài có liên quan chặt chẽ:

1. **Filter:** thu hẹp tập document theo điều kiện chính xác mà không tính điểm relevance cho điều kiện đó.
2. **Số field tìm kiếm:** kiểm soát số field được mở rộng thành query clause, analyzer, boost và cách kết hợp điểm.
3. **Wildcard:** chọn đúng kiểu field và chiến lược tìm chuỗi để tránh quét quá nhiều term.

Không có một cú pháp nhanh nhất cho mọi dữ liệu. Tối ưu phải dựa trên mapping, phân bố dữ liệu, tỷ lệ tái sử dụng filter, số shard, loại truy vấn và latency thực tế.

Bài thuộc chương **Tối ưu tìm kiếm** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `filter` hoặc `must` đúng với mục tiêu của từng điều kiện.
2. Dùng `term`, `terms`, `range` và `exists` theo mapping phù hợp.
3. Hiểu query cache, request cache và các giới hạn của cache.
4. Tránh `post_filter` khi mục tiêu là giảm chi phí aggregation.
5. Giảm số field tìm kiếm và kiểm soát field expansion.
6. Chọn `multi_match` type hoặc `combined_fields` theo semantics tìm kiếm.
7. Dùng `copy_to` khi muốn tạo một field search tổng hợp.
8. Hiểu vì sao leading wildcard tốn kém.
9. Chọn `prefix`, `index_prefixes`, `edge_ngram`, `search_as_you_type` hoặc `wildcard` field type.
10. Đo hiệu năng bằng Profile API, slow log và benchmark có kiểm soát.

## 2. Filter context và query context

Elasticsearch phân biệt hai ngữ cảnh thực thi:

| Ngữ cảnh | Mục đích | Tính relevance score? | Ví dụ |
|---|---|---|---|
| Query context | Tìm mức độ phù hợp của document | Có | `match`, `multi_match` |
| Filter context | Kiểm tra document có thỏa điều kiện không | Không | `term`, `range`, `exists` bên trong `filter` |

Khi một điều kiện chỉ quyết định document có được xuất hiện hay không, đặt nó trong `bool.filter`. Khi điều kiện cần ảnh hưởng thứ hạng, đặt vào `must` hoặc `should` ở query context.

### 2.1. Query DSL cơ bản

Ví dụ tìm sản phẩm theo nội dung, đồng thời giới hạn trạng thái, danh mục, giá và tồn kho:

```http
GET products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "wireless keyboard"
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "accessories" } },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 100
            }
          }
        },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
```

Trong ví dụ:

- `match` tìm nội dung và đóng góp relevance score.
- Các điều kiện `filter` chỉ loại document không hợp lệ.
- Document phải thỏa tất cả filter mới được đưa vào kết quả.

Nếu chuyển `status`, `category`, `price` và `in_stock` sang `must`, Elasticsearch phải tính score cho các điều kiện đó dù ứng dụng không cần chúng quyết định thứ hạng. Điều này làm query phức tạp hơn và score khó giải thích hơn.

### 2.2. Khi nào dùng must, filter và should?

- `must`: điều kiện bắt buộc, có tính relevance.
- `filter`: điều kiện bắt buộc, không tính relevance.
- `should`: điều kiện tăng điểm hoặc điều kiện thay thế tùy `minimum_should_match`.
- `must_not`: loại document, không tính relevance.

Một lỗi thường gặp là thêm `should` vào bool query đã có `must`/`filter` rồi kỳ vọng ít nhất một should phải khớp. Khi bool query đã có `must` hoặc `filter`, mặc định `minimum_should_match` thường là `0`. Nếu cần một trong các nhánh `should` phải khớp, hãy đặt `minimum_should_match` tường minh.

Ví dụ:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } }
    ],
    "should": [
      { "term": { "brand": "acme" } },
      { "term": { "brand": "contoso" } }
    ],
    "minimum_should_match": 1
  }
}
```

### 2.3. Filter-only search

Nếu chỉ cần lọc mà không cần relevance ranking, có thể dùng `constant_score`:

```http
GET products/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "status": "active" } },
            { "term": { "category": "accessories" } },
            { "range": { "price": { "lte": 50 } } }
          ]
        }
      },
      "boost": 1
    }
  }
}
```

`constant_score` cho các document khớp cùng một score. Cách này hữu ích khi kết quả chỉ cần thỏa điều kiện, ví dụ chọn danh sách thiết bị đang hoạt động hoặc lọc theo trạng thái xử lý.

## 3. Chọn mapping đúng cho filter

Filter hiệu quả bắt đầu từ mapping phù hợp. Elasticsearch không tự hiểu mọi field string là một giá trị chính xác.

| Kiểu dữ liệu | Dùng cho | Query thường dùng |
|---|---|---|
| `keyword` | ID, trạng thái, mã, danh mục, tag | `term`, `terms`, `prefix`, `wildcard` |
| `text` | Nội dung ngôn ngữ tự nhiên | `match`, `match_phrase`, `multi_match` |
| `integer`, `long`, `double`, `scaled_float` | Số lượng, giá, điểm | `term`, `range` |
| `date` | Thời điểm, khoảng thời gian | `range` |
| `boolean` | Cờ bật/tắt | `term` |
| `ip` | Địa chỉ IP và subnet | `term`, `range` |

### 3.1. Không dùng term query để tìm văn bản đã phân tích

Field `text` được analyzer tách thành token. Với nội dung `Wireless Keyboard`, analyzer có thể tạo token `wireless` và `keyboard`. `term` query không phân tích chuỗi đầu vào, vì vậy:

```http
GET products/_search
{
  "query": {
    "term": {
      "title": "Wireless Keyboard"
    }
  }
}
```

thường không khớp như người viết query mong đợi. Dùng `match` cho full-text:

```http
GET products/_search
{
  "query": {
    "match": {
      "title": "Wireless Keyboard"
    }
  }
}
```

Nếu cần exact match, tạo multi-field `keyword`:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Khi đó:

- `title` dùng cho full-text.
- `title.raw` dùng cho sort, aggregation và exact filter.

### 3.2. Normalizer cho keyword

Nếu muốn exact match không phân biệt chữ hoa/thường, có thể dùng keyword normalizer:

```http
PUT products-normalized
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_normalizer": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "normalizer": "lowercase_normalizer"
      }
    }
  }
}
```

Query:

```http
GET products-normalized/_search
{
  "query": {
    "term": {
      "brand": "ACME"
    }
  }
}
```

Normalizer được áp dụng lúc index và khi xử lý query term trên field đó. Nếu thay đổi analyzer/normalizer của field đã có dữ liệu, thường cần tạo index mới và reindex để dữ liệu cũ được chuẩn hóa nhất quán.

## 4. Tối ưu term, terms, range và exists filter

### 4.1. Term filter

Dùng `term` cho một giá trị chính xác:

```json
{
  "term": {
    "status": "published"
  }
}
```

Các giá trị như trạng thái, tenant ID, mã sản phẩm và loại sự kiện thường nên là `keyword`.

### 4.2. Terms filter

Dùng `terms` khi chấp nhận một trong nhiều giá trị:

```json
{
  "terms": {
    "category": ["keyboard", "mouse", "monitor"]
  }
}
```

Đừng tạo nhiều `should` term clause riêng lẻ nếu semantics chỉ là phép OR trên cùng một field. `terms` diễn đạt ý định rõ ràng và tránh tạo một cây query không cần thiết.

Danh sách terms quá lớn vẫn có chi phí truyền request, xây dựng query và xử lý. Giữ danh sách ở mức cần thiết, loại giá trị trùng và xem giới hạn `index.max_terms_count` của cluster. Với danh sách rất lớn hoặc thay đổi liên tục, cân nhắc mô hình dữ liệu khác hoặc terms lookup nếu phù hợp.

### 4.3. Range filter

Ví dụ lọc theo ngày và giá:

```http
GET products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "price": {
              "gte": 50,
              "lt": 200
            }
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-01-01T00:00:00Z",
              "lt": "2027-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Ưu tiên khoảng nửa mở (`gte` + `lt`) cho ranh giới thời gian để tránh trùng giữa hai cửa sổ liền nhau. Chuẩn hóa timezone ở ứng dụng và dùng kiểu `date` thay vì lưu timestamp như chuỗi `text`.

### 4.4. Exists filter

`exists` kiểm tra field có giá trị được index hay không:

```json
{
  "exists": {
    "field": "description"
  }
}
```

Một field có trong JSON nguồn chưa chắc được xem là tồn tại trong index: giá trị `null`, mảng rỗng hoặc field bị loại bởi mapping có thể không tạo indexed value.

### 4.5. Kết hợp filter trong bool

Ví dụ:

```http
GET products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "region": ["vn", "sg"] } },
        { "range": { "price": { "gte": 10, "lte": 500 } } },
        { "exists": { "field": "sku" } }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Không cần sắp xếp filter theo một thứ tự thủ công với giả định điều kiện đầu tiên luôn chạy trước. Elasticsearch/Lucene có thể tối ưu execution plan. Hãy viết query đúng semantics, rồi đo hiệu năng trên dữ liệu thực.

## 5. Query cache và request cache

Cache có thể giúp truy vấn lặp lại nhanh hơn, nhưng không phải mọi filter đều được cache và không nên coi cache là cách chữa một query thiết kế kém.

### 5.1. Node query cache

Query cache lưu kết quả của một số query trong filter context ở cấp shard/segment theo cơ chế quản lý cache của Elasticsearch. Cache:

- Được quản lý tự động theo node và segment.
- Dùng chính sách loại bỏ khi cần dung lượng.
- Chỉ cache query phù hợp với heuristic của engine.
- Có thể bị invalidated khi segment thay đổi hoặc merge.
- Không bảo đảm mọi filter sẽ được cache.

Filter có khả năng tái sử dụng cao như `status=active` hoặc `tenant_id` phổ biến có thể hưởng lợi. Filter chứa giá trị thay đổi liên tục hoặc gần như duy nhất cho từng request có thể ít tái sử dụng.

Không nên cố ép cache một filter có cardinality cao và gần như không bao giờ lặp lại. Chi phí lookup/cache management có thể không mang lại lợi ích.

### 5.2. Request cache

Request cache lưu kết quả của search request ở cấp shard. Nó thường hữu ích cho aggregation/search request lặp lại, đặc biệt request không trả hit (`size: 0`). Request cache khác node query cache:

| Cache | Cache cái gì? | Thường hữu ích khi |
|---|---|---|
| Node query cache | Kết quả filter query trên segment | Cùng filter được dùng lại qua nhiều request |
| Shard request cache | Kết quả toàn bộ search request ở shard | Aggregation/dashboard query lặp lại trên dữ liệu ít thay đổi |

Request cache có thể invalidated khi shard data thay đổi. Request có nội dung động như `now` thường khó tận dụng cache vì mỗi request có giá trị khác.

### 5.3. Kiểm tra cache statistics

```http
GET _nodes/stats/indices/query_cache,request_cache
```

Theo dõi hit, miss, memory size, eviction và số cache. Cache hit rate thấp không tự động có nghĩa cần tăng cache; trước hết xem query có tính lặp lại và dữ liệu có thay đổi liên tục không.

### 5.4. Không nhầm cache với filter context

Đặt query trong `filter` giúp bỏ scoring. Nó không cam kết kết quả được cache. Query cache có heuristic riêng, còn request cache phụ thuộc đặc điểm request và shard.

## 6. Filter trước aggregation và post_filter

Filter trong top-level `query` giới hạn tập document được dùng cho cả hits và aggregations. `post_filter` chỉ lọc hits sau khi aggregation đã tính trên tập query ban đầu.

Ví dụ dashboard cần aggregation theo toàn bộ sản phẩm active, nhưng hits chỉ hiển thị danh mục keyboard:

```http
GET products/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "post_filter": {
    "term": {
      "category": "keyboard"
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

Aggregation `categories` vẫn tính trên tất cả sản phẩm active; danh sách hits mới bị lọc theo category keyboard.

Nếu mục tiêu là giảm công việc cho cả hits và aggregations, đưa điều kiện vào top-level `query.bool.filter`. Dùng `post_filter` chỉ khi cần semantics khác nhau giữa tập aggregation và tập hits.

## 7. Tối ưu số field tìm kiếm

Số field trong `multi_match` ảnh hưởng đến số query clause, công việc phân tích và cách tổng hợp relevance score. Tìm trên 50 field không tự động tốt hơn tìm trên 5 field được chọn đúng.

### 7.1. Vì sao field expansion tốn kém?

Khi query dùng:

```json
{
  "multi_match": {
    "query": "wireless keyboard",
    "fields": ["*"]
  }
}
```

Elasticsearch phải mở rộng pattern thành các field phù hợp. Nếu mapping có nhiều field, multi-fields, nested properties hoặc dynamic fields, số field được tìm có thể tăng ngoài dự kiến.

Hệ quả:

- Query tree lớn hơn.
- Nhiều field analyzer phải xử lý.
- Nhiều score contribution cần kết hợp.
- Khó kiểm soát boost và semantics giữa title, description, SKU, metadata.
- Query dễ chạm giới hạn tài nguyên hoặc clause complexity.

### 7.2. Khai báo field tường minh

Thay vì wildcard field expansion, liệt kê những field thực sự cần tìm:

```http
GET products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless keyboard",
      "type": "best_fields",
      "fields": [
        "title^4",
        "brand^2",
        "description"
      ]
    }
  }
}
```

Ví dụ:

- `title^4`: title có trọng số cao.
- `brand^2`: brand quan trọng nhưng thấp hơn title.
- `description`: field nội dung hỗ trợ.

Không thêm `sku`, `status`, `category` vào full-text query nếu chúng cần exact filtering. Giữ từng field đúng vai trò giúp query gọn và score dễ dự đoán.

### 7.3. Field wildcard khác wildcard query

Hai khái niệm dễ bị nhầm:

- `fields: ["title", "description"]` là danh sách field được tìm.
- `fields: ["*_text"]` là pattern mở rộng tên field.
- `wildcard` query với `value: "*phone*"` là pattern khớp term trong một field.

Giảm số field tìm kiếm giải quyết field expansion; tối ưu wildcard query giải quyết việc tìm pattern trên term. Chúng có thể cùng xuất hiện nhưng là hai vấn đề khác nhau.

## 8. Chọn multi_match type theo ý nghĩa tìm kiếm

`multi_match` có nhiều type vì cách kết hợp term và field khác nhau. Chọn type sai có thể làm kết quả thiếu hoặc score khó dự đoán.

| Type | Cách kết hợp | Dùng khi |
|---|---|---|
| `best_fields` | Tạo query trên từng field, ưu tiên field khớp tốt nhất | Một field riêng lẻ nên chứa phần lớn nội dung query |
| `most_fields` | Kết hợp điểm từ nhiều field | Một nội dung được index nhiều cách phân tích |
| `cross_fields` | Xử lý term-centric trên các field có analyzer tương thích | Các term của query có thể nằm rải trên nhiều field |
| `phrase` | Phrase query trên từng field | Cần cụm từ liền nhau |
| `phrase_prefix` | Phrase prefix query | Autocomplete cụm từ ở cuối |
| `bool_prefix` | Match bool prefix trên các field | Search-as-you-type |

### 8.1. best_fields

`best_fields` phù hợp khi muốn một field khớp query tốt hơn các field khác. Ví dụ query có thể khớp title hoặc description, nhưng title nên có ưu tiên cao:

```http
GET products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless mechanical keyboard",
      "type": "best_fields",
      "fields": ["title^4", "description"],
      "tie_breaker": 0.2
    }
  }
}
```

`tie_breaker` cho phép một phần điểm từ field khác cũng đóng góp. Không tăng tie_breaker tùy tiện; đo thứ hạng trên query set đại diện.

### 8.2. most_fields

Dùng `most_fields` khi cùng nội dung được index vào nhiều field với analyzer khác nhau, ví dụ một field chuẩn và một field không dấu hoặc synonym-expanded. Điểm từ nhiều field có thể cộng lại.

Không dùng `most_fields` chỉ vì có nhiều field metadata. Các field khác nhau về ý nghĩa không nhất thiết nên cộng score.

### 8.3. cross_fields và combined_fields

Giả sử dữ liệu có:

- `first_name`: An
- `last_name`: Nguyen

Người dùng tìm `An Nguyen`. Nếu query yêu cầu tất cả term trong cùng một field, kết quả có thể không khớp vì mỗi term nằm ở field khác nhau. `cross_fields` hoặc `combined_fields` giải quyết kiểu tìm kiếm term-centric này.

`combined_fields` kết hợp nhiều text field thành một trường logic để tìm theo AND/OR và BM25. Các field cần có analyzer tương thích:

```http
GET people/_search
{
  "query": {
    "combined_fields": {
      "query": "an nguyen",
      "fields": ["first_name^2", "last_name^2", "nickname"],
      "operator": "and"
    }
  }
}
```

Chọn `combined_fields` khi semantics là các term có thể nằm ở bất kỳ field nào trong nhóm. Chọn `best_fields` khi cần một field riêng lẻ chứa phần lớn cụm tìm kiếm. Kiểm tra analyzer và relevance trước khi đổi type.

## 9. Dùng copy_to để giới hạn số field query

Nếu ứng dụng luôn tìm cùng một nhóm field, có thể tạo một field tổng hợp bằng `copy_to`. Elasticsearch index giá trị từ các field nguồn vào field đích để query một field duy nhất.

Ví dụ:

```http
PUT products-search
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "copy_to": "search_text"
      },
      "brand": {
        "type": "keyword",
        "copy_to": "search_text"
      },
      "description": {
        "type": "text",
        "copy_to": "search_text"
      },
      "sku": {
        "type": "keyword"
      },
      "search_text": {
        "type": "text"
      }
    }
  }
}
```

Query:

```http
GET products-search/_search
{
  "query": {
    "match": {
      "search_text": {
        "query": "wireless acme compact keyboard",
        "operator": "and"
      }
    }
  }
}
```

`copy_to` giúp query chỉ cần target field. Giá trị nguồn vẫn nằm trong field gốc; `copy_to` không tạo một thuộc tính tổng hợp trong `_source`.

### 9.1. Trade-off của copy_to

- Giảm số field phải query và làm query đơn giản hơn.
- Có thể làm mất khả năng boost từng field nguồn nếu chỉ query target field.
- Cần xác định analyzer của field đích.
- Dữ liệu được index thêm một lần vào target, làm tăng index size.
- Khi highlight hoặc giải thích kết quả, cần biết nội dung đến từ field nguồn nào.

Nếu title cần boost cao hơn description, dùng `multi_match` tường minh hoặc thiết kế thêm field/strategy phù hợp. `copy_to` không phải tối ưu mặc định cho mọi trường hợp.

### 9.2. Giữ field chính xác tách khỏi search_text

Không copy các field trạng thái, tenant, timestamp hoặc ID vào field full-text chỉ để giảm số field query. Chúng vẫn nên được filter bằng field typed phù hợp. Tách search semantics khỏi filter semantics giúp relevance và mapping rõ ràng.

## 10. Wildcard query hoạt động thế nào?

Wildcard query tìm term theo pattern:

- `*`: khớp không hoặc nhiều ký tự.
- `?`: khớp đúng một ký tự.

Ví dụ:

```http
GET products/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "KB-10*"
      }
    }
  }
}
```

Query trên tìm SKU bắt đầu bằng `KB-10`. Wildcard query không phân tích văn bản như `match`; nó so pattern với term được index trong field.

### 10.1. Prefix wildcard và leading wildcard

Hai pattern có chi phí khác nhau:

| Pattern | Ý nghĩa | Nhận xét |
|---|---|---|
| `KB-10*` | Bắt đầu bằng KB-10 | Có prefix cố định, thường dễ tối ưu hơn |
| `*keyboard` | Kết thúc bằng keyboard | Không có prefix cố định |
| `*board*` | Chứa board ở bất kỳ vị trí nào | Có thể cần xét phạm vi term rất rộng |
| `K?B-10*` | Ký tự thứ hai bất kỳ | Pattern phức tạp hơn prefix thuần |

Leading wildcard như `*phone` hoặc `*board*` thường đắt vì không thể bắt đầu từ một prefix term hẹp. Với index lớn, latency có thể tăng đáng kể.

### 10.2. Wildcard query không thay thế full-text search

Không dùng wildcard query để tìm nội dung ngôn ngữ tự nhiên trên field `text` như cách thay thế `match`. Wildcard làm việc với term đã index; nó không hiểu từ đồng nghĩa, stemming, tokenization hay ngữ nghĩa câu.

Nếu mục tiêu là tìm `wireless keyboard` theo ngôn ngữ, dùng `match`/`multi_match`. Wildcard phù hợp hơn với mã, định danh hoặc pattern ký tự.

### 10.3. Expensive query setting

Cluster có thể đặt `search.allow_expensive_queries: false` để chặn một số loại query tốn kém, trong đó có wildcard query. Đây là hàng rào vận hành hữu ích nhưng không thay thế thiết kế query tốt.

Nếu ứng dụng nhận wildcard từ người dùng, giới hạn pattern length, số wildcard, phạm vi index và timeout ở tầng ứng dụng. Không mở lại expensive queries trên toàn cluster chỉ để phục vụ một endpoint chưa được tối ưu.

## 11. Dùng prefix thay cho wildcard khi có thể

Nếu yêu cầu chỉ là “bắt đầu bằng chuỗi X”, dùng `prefix`:

```http
GET products/_search
{
  "query": {
    "prefix": {
      "sku": "KB-10"
    }
  }
}
```

Prefix query diễn đạt chính xác semantics hơn wildcard `KB-10*`. Với keyword field, prefix có thể tận dụng term dictionary và prefix optimization của Lucene; hiệu năng vẫn phụ thuộc cardinality, số term và mapping.

Không dùng prefix nếu nghiệp vụ cần substring hoặc suffix matching. Thay đổi semantics chỉ để làm query nhanh sẽ trả kết quả sai.

### 11.1. Index prefixes cho text field

Với một số use case prefix search trên text, mapping hỗ trợ `index_prefixes`:

```http
PUT product-suggest-prefix
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 10
        }
      }
    }
  }
}
```

Sau đó có thể dùng prefix query trên `title`. Elasticsearch index thêm cấu trúc prefix để tăng tốc trong phạm vi cấu hình, đổi lại index size và chi phí ingest lớn hơn.

Chọn `min_chars`/`max_chars` dựa trên độ dài prefix thực tế người dùng nhập. Đừng mở phạm vi lớn hơn nhu cầu nếu dữ liệu nhiều.

## 12. Autocomplete bằng edge_ngram hoặc search_as_you_type

Nếu người dùng cần gõ vài ký tự đầu rồi nhận gợi ý, wildcard không phải lựa chọn đầu tiên. Hãy index prefix ngay từ đầu bằng một field phục vụ autocomplete.

### 12.1. edge_ngram

`edge_ngram` tạo token prefix ở đầu mỗi token. Ví dụ token `keyboard` với min_gram 2 và max_gram 5 tạo các prefix như `ke`, `key`, `keyb`, `keybo`.

Mapping ví dụ:

```http
PUT products-autocomplete
{
  "settings": {
    "analysis": {
      "filter": {
        "title_edge_ngrams": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 15
        }
      },
      "analyzer": {
        "title_autocomplete_index": {
          "tokenizer": "standard",
          "filter": ["lowercase", "title_edge_ngrams"]
        },
        "title_autocomplete_search": {
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "autocomplete": {
            "type": "text",
            "analyzer": "title_autocomplete_index",
            "search_analyzer": "title_autocomplete_search"
          }
        }
      }
    }
  }
}
```

Query:

```http
GET products-autocomplete/_search
{
  "query": {
    "match": {
      "title.autocomplete": {
        "query": "wireless key"
      }
    }
  }
}
```

Field autocomplete tăng số token được index, nên tăng index size và chi phí ingest. `max_gram` cần phù hợp với độ dài prefix tối đa. Nếu search term dài hơn `max_gram`, token có thể không khớp như mong đợi; không tăng max_gram vô hạn mà hãy thiết kế UX và analyzer phù hợp.

### 12.2. search_as_you_type

`search_as_you_type` là field type dành cho tìm kiếm khi người dùng đang nhập. Elasticsearch tạo các subfield hỗ trợ prefix và shingle.

```http
PUT products-sayt
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type"
      }
    }
  }
}
```

Query:

```http
GET products-sayt/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Dùng `search_as_you_type` khi cần autocomplete theo từ và thứ tự cụm từ. Dùng `edge_ngram` khi cần kiểm soát chi tiết analyzer, min/max gram hoặc muốn tái sử dụng cách index prefix trên field riêng.

### 12.3. Chọn giải pháp autocomplete

| Nhu cầu | Hướng tiếp cận |
|---|---|
| SKU bắt đầu bằng prefix | `prefix` trên keyword |
| Prefix của từng từ trong tiêu đề | `search_as_you_type` hoặc `edge_ngram` |
| Tìm substring bất kỳ trong chuỗi dài | Xem xét `wildcard` field type |
| Tìm nội dung theo ngôn ngữ | `match`/`multi_match` |
| Exact ID hoặc mã | `term` trên keyword |

## 13. Wildcard field type cho chuỗi dài và nhiều pattern

Cần phân biệt:

- `wildcard` query là loại query dùng pattern.
- `wildcard` field type là kiểu mapping tối ưu cho một số use case tìm pattern trên chuỗi.

Field type `wildcard` được thiết kế cho các chuỗi dài, cardinality cao và truy vấn grep-like với wildcard/regexp. Ví dụ log path, machine identifier hoặc chuỗi định danh có nhiều pattern.

Mapping:

```http
PUT machine-events
{
  "mappings": {
    "properties": {
      "machine_id": {
        "type": "wildcard"
      },
      "message": {
        "type": "text"
      },
      "event_time": {
        "type": "date"
      }
    }
  }
}
```

Query substring:

```http
GET machine-events/_search
{
  "query": {
    "wildcard": {
      "machine_id": {
        "value": "*sensor-42*"
      }
    }
  }
}
```

### 13.1. Khi nào wildcard field hữu ích?

- Chuỗi có thể dài và có nhiều giá trị khác nhau.
- Người dùng cần tìm pattern ở giữa hoặc cuối chuỗi.
- Dữ liệu mang tính định danh/log hơn là ngôn ngữ tự nhiên.
- Wildcard/regexp query là use case quan trọng và đã được benchmark.

### 13.2. Khi nào không nên dùng?

- Exact match là truy vấn chính: `keyword` thường phù hợp hơn.
- Cần sort hoặc aggregation trên giá trị: kiểm tra khả năng field type và cân nhắc multi-field keyword riêng.
- Nội dung cần full-text analysis: dùng `text`.
- Chỉ cần prefix: dùng `prefix` hoặc autocomplete field.

Wildcard field không miễn phí. Nó dùng cấu trúc index khác và có trade-off về storage, indexing và query. Không thay tất cả keyword field bằng wildcard type.

## 14. Tối ưu truy vấn wildcard

Khi wildcard là yêu cầu nghiệp vụ thật, hãy giảm phạm vi công việc:

1. Đưa các điều kiện selective như tenant, trạng thái và thời gian vào `bool.filter`.
2. Chỉ truy vấn đúng field cần pattern.
3. Giới hạn `size` và `_source`.
4. Giới hạn độ dài pattern và số wildcard ở tầng API.
5. Ưu tiên prefix cố định nếu nghiệp vụ cho phép.
6. Cân nhắc wildcard field cho chuỗi dài/high-cardinality.
7. Đo với phân bố term và dữ liệu gần production.

Ví dụ kết hợp filter với wildcard:

```http
GET machine-events/_search
{
  "size": 20,
  "_source": ["machine_id", "event_time"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "production" } },
        {
          "range": {
            "event_time": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        },
        {
          "wildcard": {
            "machine_id": {
              "value": "*sensor-42*"
            }
          }
        }
      ]
    }
  }
}
```

Các filter khác thu hẹp tập document cần xét trong query. Tuy nhiên, không nên giả định thứ tự khai báo filter đảm bảo wildcard luôn chạy cuối hoặc được short-circuit theo đúng thứ tự JSON; engine tự tối ưu execution.

### 14.1. Giới hạn pattern từ người dùng

Endpoint tìm wildcard cần validation:

- Từ chối pattern rỗng hoặc chỉ có wildcard.
- Giới hạn chiều dài pattern.
- Giới hạn số ký tự `*` và `?`.
- Bắt buộc prefix cố định nếu use case không cần substring.
- Giới hạn index/tenant/time range.
- Dùng timeout và rate limit ở tầng ứng dụng.

Không ghép trực tiếp chuỗi tùy ý từ người dùng vào Query DSL mà không kiểm tra. Một pattern quá rộng có thể tiêu tốn tài nguyên của cluster.

## 15. Tối ưu response và phân trang

Chi phí search không chỉ nằm ở query. Fetch phase và serialization có thể chiếm nhiều thời gian khi response chứa nhiều hit hoặc source lớn.

### 15.1. Giới hạn _source

Chỉ trả field ứng dụng cần:

```http
GET products/_search
{
  "size": 20,
  "_source": [
    "sku",
    "title",
    "price",
    "brand"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Source filtering giảm payload trả về và lượng dữ liệu cần serialize. Nếu ứng dụng chỉ cần vài scalar field, có thể cân nhắc `docvalue_fields` cho field có doc values; không phải mọi field đều phù hợp.

### 15.2. track_total_hits

Mặc định Elasticsearch có thể dừng đếm chính xác total hits sau một ngưỡng để tiết kiệm công việc. Nếu giao diện chỉ cần hiển thị vài trang đầu, không nhất thiết yêu cầu đếm chính xác toàn bộ kết quả:

```json
{
  "track_total_hits": false
}
```

Nếu nghiệp vụ cần biết chính xác tổng số document, bật tracking phù hợp. `track_total_hits: true` có thể làm query tốn kém hơn với tập kết quả lớn.

### 15.3. Tránh deep pagination bằng from/size

`from` và `size` phù hợp với trang đầu và một số trang nông. Khi offset lớn, Elasticsearch phải giữ nhiều kết quả từ các shard rồi loại phần đầu, làm tăng memory và CPU.

Với phân trang sâu, dùng `search_after` kết hợp sort ổn định. Nếu cần snapshot nhất quán trong khi dữ liệu thay đổi, dùng Point in Time (PIT):

```http
POST products/_pit?keep_alive=1m
```

Sau đó:

```http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "PIT_ID",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "desc" },
    { "_shard_doc": "asc" }
  ],
  "search_after": [
    "2026-11-20T10:00:00Z",
    12345
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Giá trị `search_after` của trang tiếp theo phải lấy từ sort values của hit cuối trang trước. Không tự tính offset. Đóng PIT khi không còn dùng:

```http
DELETE /_pit
{
  "id": "PIT_ID"
}
```

## 16. Đo và giải thích chi phí query

Không kết luận query nhanh hơn chỉ bằng cách nhìn JSON ngắn hơn. Cần đo trên cùng dữ liệu và cùng tải.

### 16.1. Profile API

Bật `profile` để xem thời gian thực thi query trên từng shard:

```http
GET products/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless keyboard" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "accessories" } }
      ]
    }
  }
}
```

Profile cho biết breakdown của query components, rewrite và collectors tùy query. Nó hữu ích để xác định thành phần nào chiếm nhiều thời gian, nhưng có overhead đáng kể và không phải phép đo end-to-end latency. Nó không đại diện đầy đủ cho network, queueing, coordination, fetch serialization và client processing.

Chỉ bật Profile khi điều tra và tắt sau khi thu thập đủ bằng chứng.

### 16.2. Search slow log

Slow log ghi các query hoặc fetch vượt ngưỡng cấu hình ở cấp index:

```http
PUT products/_settings
{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.query.info": "1s",
  "index.search.slowlog.threshold.fetch.warn": "1s"
}
```

Chọn threshold theo latency SLO và workload. Nếu đặt quá thấp, log có thể tăng nhanh và tạo thêm IO. Slow log hỗ trợ xác định request chậm trong vận hành thực; cần ghép với trace/correlation ID ở ứng dụng để tìm nguồn request.

### 16.3. Benchmark có kiểm soát

Khi so sánh hai query hoặc hai mapping:

1. Dùng cùng snapshot dữ liệu và cùng số shard/replica.
2. Giữ nguyên hardware, JVM, refresh interval và concurrency.
3. Warm up trước khi đo nếu mục tiêu là steady-state.
4. Chạy đủ số vòng và nhiều query đại diện.
5. So sánh p50, p95, p99, throughput, CPU, heap và cache statistics.
6. Đo cả trường hợp cache nóng và workload ít lặp nếu production có cả hai.
7. Đổi một yếu tố mỗi lần để biết nguyên nhân cải thiện.

Elasticsearch Rally có thể dùng để tạo benchmark lặp lại, lưu track và so sánh các cấu hình. Tránh chỉ đo một request đơn lẻ rồi kết luận cho toàn hệ thống.

## 17. Mẫu truy vấn tổng hợp đã tối ưu

Ví dụ một endpoint tìm sản phẩm cần:

- Tìm nội dung trong title/brand/description.
- Ưu tiên title hơn brand và description.
- Chỉ lấy sản phẩm active trong vùng VN/SG.
- Lọc theo giá và thời điểm cập nhật.
- Chỉ trả một số field cần cho trang kết quả.

```http
GET products/_search
{
  "size": 20,
  "track_total_hits": false,
  "_source": [
    "sku",
    "title",
    "brand",
    "price"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless compact keyboard",
            "type": "best_fields",
            "fields": [
              "title^4",
              "brand^2",
              "description"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "region": ["vn", "sg"] } },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 150
            }
          }
        },
        {
          "range": {
            "updated_at": {
              "gte": "2026-01-01T00:00:00Z"
            }
          }
        }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Vì sao cấu trúc này hợp lý:

- Full-text chỉ chạy trên ba field có ý nghĩa tìm kiếm.
- Boost thể hiện mức ưu tiên của title và brand.
- Trạng thái, vùng, giá và ngày là filter không scoring.
- Điều kiện loại sản phẩm đã xóa nằm trong must_not.
- Response chỉ chứa field cần thiết.
- Không đếm chính xác toàn bộ hits nếu giao diện không cần.

Đây là điểm bắt đầu để benchmark, không phải cấu hình tối ưu cho mọi catalog. Cần điều chỉnh field, boost, filter và k theo dữ liệu thực.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Filter exact match không có kết quả | Query term trên field text đã analyze | Dùng keyword subfield hoặc mapping keyword |
| Query có score khó giải thích | Điều kiện trạng thái/range nằm trong must | Chuyển điều kiện không scoring sang filter |
| Cache hit thấp | Filter thay đổi liên tục hoặc query không đủ điều kiện cache | Kiểm tra reuse pattern; không ép cache |
| Aggregation vẫn chạy trên nhiều document | Dùng post_filter thay top-level query filter | Đưa filter vào query.bool.filter nếu muốn giảm cả aggregation |
| Search chậm khi thêm nhiều field | multi_match mở rộng quá nhiều field | Khai báo field tường minh, xem xét copy_to |
| Term nằm ở nhiều field nhưng query không khớp | Dùng best_fields với operator AND | Xem cross_fields hoặc combined_fields |
| Wildcard *text* rất chậm | Leading wildcard mở rộng phạm vi term | Dùng prefix/ngram/wildcard field hoặc thu hẹp tập dữ liệu |
| Wildcard query bị từ chối | search.allow_expensive_queries đang false | Thiết kế lại query; chỉ thay setting khi đã đánh giá rủi ro |
| Autocomplete không khớp từ dài | edge_ngram.max_gram thấp hơn search term | Điều chỉnh max_gram và analyzer theo UX |
| Prefix query vẫn chậm | Cardinality cao hoặc thiếu index strategy | Benchmark index_prefixes, autocomplete field hoặc wildcard field |
| Response chậm dù query profile nhanh | Fetch, source serialization, network hoặc coordination | Giảm _source, size; xem slow log và application trace |
| Trang sâu tốn nhiều tài nguyên | Offset from lớn | Dùng search_after và PIT |
| Query profile báo thời gian lớn nhưng user latency khác | Profile có overhead và không đo toàn bộ request | Dùng benchmark end-to-end/slow log để đối chiếu |

## 19. Checklist tối ưu trước production

**Filter và mapping**

- Exact value có dùng keyword hoặc kiểu dữ liệu phù hợp?
- Full-text có dùng match/multi_match thay term?
- Điều kiện không cần scoring đã ở bool.filter?
- Danh sách terms có bị quá lớn?
- Range date có timezone và boundary rõ?
- Có tránh post_filter nếu muốn giảm aggregation work?

**Số field tìm kiếm**

- Field list có tường minh và ngắn gọn?
- Có tránh fields: ["*"] khi mapping lớn?
- Boost có phản ánh ý nghĩa nghiệp vụ?
- multi_match type có phù hợp với cách term phân bố giữa các field?
- Có cân nhắc combined_fields hoặc copy_to khi phù hợp?
- Các field filter có tách khỏi full-text fields?

**Wildcard và autocomplete**

- Có thể dùng exact term hoặc prefix thay wildcard?
- Pattern có leading wildcard không?
- Wildcard field type có phù hợp với chuỗi dài/high-cardinality?
- Autocomplete có phù hợp hơn bằng search_as_you_type hoặc edge_ngram?
- Có giới hạn pattern đầu vào, size và query scope?

**Hiệu năng và vận hành**

- Đã xem query cache/request cache stats?
- Đã đo profile khi điều tra và slow log khi vận hành?
- Đã benchmark p50/p95/p99 dưới concurrency gần production?
- Đã giới hạn _source, size và total hit tracking?
- Phân trang sâu có dùng search_after/PIT?
- Có kiểm tra CPU, heap, segment, shard và fetch cost?

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Chuyển query scoring sang filter

Tạo index sản phẩm với title là text và status, category, price là các field có kiểu phù hợp. Viết một query đưa tất cả điều kiện vào must, sau đó chuyển điều kiện trạng thái/danh mục/giá sang filter. So sánh score và Profile API.

### Bài tập 2 — So sánh cache

Chạy cùng một filter phổ biến nhiều lần, sau đó chạy filter với user ID ngẫu nhiên mỗi lần. Theo dõi node query cache hit/miss/evictions. Giải thích vì sao hai loại filter có reuse khác nhau.

### Bài tập 3 — Giảm field expansion

Tạo query multi_match trên nhiều field, sau đó giới hạn còn title, brand và description. So sánh query profile và relevance. Thử best_fields, most_fields và combined_fields với query có term nằm rải giữa first_name/last_name.

### Bài tập 4 — Wildcard và prefix

Index một tập SKU lớn. So sánh prefix với wildcard KB-10*, rồi so sánh *10* trên keyword và wildcard field type. Ghi nhận latency, CPU và index size.

### Bài tập 5 — Autocomplete

Tạo hai index: một dùng edge_ngram, một dùng search_as_you_type. Chạy cùng tập prefix query, đo tốc độ, độ chính xác và dung lượng index.

### Bài tập 6 — Benchmark có kiểm soát

Dùng Elasticsearch Rally hoặc script benchmark để chạy tập query đại diện. Giữ nguyên hardware, dataset và concurrency. Báo cáo p50/p95/p99 trước và sau tối ưu.

### Câu hỏi

1. Filter context khác query context ở điểm nào?
2. Vì sao filter không scoring không có nghĩa mọi filter đều được cache?
3. Node query cache khác shard request cache thế nào?
4. Khi nào nên dùng post_filter?
5. Vì sao term trên text field thường không cho kết quả mong đợi?
6. best_fields khác combined_fields thế nào?
7. Khi nào nên dùng copy_to?
8. Vì sao wildcard bắt đầu bằng * thường đắt?
9. prefix khác edge_ngram và search_as_you_type ở đâu?
10. Khi nào wildcard field type phù hợp?
11. Vì sao không nên dùng profile làm benchmark end-to-end?
12. Vì sao search_after phù hợp với phân trang sâu hơn from/size?

## 21. Tài liệu tham khảo chính thức

- [Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context): phân biệt scoring và filter.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): kết hợp must/filter/should/must_not.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): các chiến lược tìm trên nhiều field.
- [Combined fields query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-combined-fields-query): tìm term trên nhóm text field.
- [copy_to](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/copy-to): index nhiều field nguồn vào một field đích.
- [Wildcard query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-wildcard-query): pattern matching và chi phí query.
- [Wildcard field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword#wildcard-field-type): mapping cho chuỗi pattern/high-cardinality.
- [Index prefixes](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-prefixes): tăng tốc prefix query trên text.
- [Search as you type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): autocomplete field type.
- [Edge n-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenizer): tạo prefix token.
- [Node query cache](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-query-cache-settings): cache filter query.
- [Shard request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache): cache kết quả search request.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): phân tích query execution.
- [Search slow log](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log): ghi nhận query/fetch chậm.
- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): from/size, search_after và PIT.

**Ghi nhớ:** Đặt điều kiện không cần xếp hạng vào filter context, chọn mapping đúng cho exact/full-text/range, và chỉ tìm trên các field thật sự cần thiết. Dùng prefix hoặc autocomplete index khi nghiệp vụ cho phép; giữ wildcard cho pattern matching cần thiết và kiểm soát leading wildcard. Đo query bằng profile để điều tra, slow log và benchmark để đánh giá vận hành. Mỗi thay đổi phải được so sánh trên cùng dữ liệu, cùng workload và cả chất lượng kết quả.
