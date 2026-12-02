# Match All, Match None và truy vấn tồn tại trường

## Mục tiêu bài học

Trong chương **Truy vấn chính xác** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, không phải truy vấn nào cũng cần tìm một từ khóa cụ thể. Có lúc ứng dụng cần lấy mọi document trong phạm vi index, có lúc cần chủ động trả về tập rỗng, và có lúc cần kiểm tra một field **có giá trị được lập chỉ mục hay không**.

Sau bài học, bạn có thể:

1. Giải thích `match_all`, `match_none` và `exists` query giải quyết những nhu cầu nào.
2. Kết hợp `match_all` với `bool.filter` để lấy toàn bộ document thỏa điều kiện cấu trúc.
3. Dùng `match_none` để biểu diễn một truy vấn chắc chắn không khớp document nào.
4. Dùng `exists` để kiểm tra field có giá trị mà Elasticsearch có thể truy vấn hay không.
5. Phân biệt field bị thiếu, `null`, mảng rỗng, chuỗi rỗng và giá trị bị bỏ qua do mapping.
6. Kết hợp `exists` với `bool.must_not` để tìm document thiếu một field.
7. Xử lý đúng field trong `nested` object và nhận diện giới hạn của `_source` khi kiểm tra sự tồn tại.
8. Kiểm chứng bằng REST API và áp dụng vào bộ lọc, API tìm kiếm, báo cáo và Java/Spring Data Elasticsearch.

Bài sử dụng Elasticsearch REST API trong Kibana Dev Tools. Các hành vi được giải thích theo mapping và khả năng lập chỉ mục của field; một số kiểu field và chi tiết triển khai có thể khác theo phiên bản Elasticsearch.

## 1. Ba loại truy vấn và ba mục đích khác nhau

### 1.1. `match_all` — khớp mọi document trong phạm vi tìm kiếm

`match_all` không yêu cầu điều kiện trên field. Nó khớp tất cả document có thể tìm kiếm trong index, alias hoặc data stream mà request nhắm tới, theo phạm vi quyền truy cập, routing và các tham số của request.

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  }
}
```

Ví dụ sử dụng:

- Trang quản trị cần liệt kê document trong một index.
- Muốn phân trang toàn bộ dữ liệu trong phạm vi được phép.
- Cần kết hợp một query nền với các filter tùy chọn.
- Muốn chạy aggregation trên toàn bộ document mà không giới hạn bởi điều kiện tìm kiếm.

Mặc định, `match_all` có `_score` bằng 1.0 cho các hit. Nếu chỉ cần duyệt dữ liệu theo thứ tự xác định, nên chọn sort phù hợp và phân trang theo cơ chế phù hợp với quy mô; không dựa vào thứ tự ngẫu nhiên của kết quả.

### 1.2. `match_none` — không khớp document nào

`match_none` luôn trả về tập kết quả rỗng:

```http
GET /products/_search
{
  "query": {
    "match_none": {}
  }
}
```

Nó hữu ích khi logic ứng dụng xác định rằng không có điều kiện nào được phép trả kết quả, ví dụ:

- Người dùng chưa chọn tenant hợp lệ.
- Bộ lọc bắt buộc không có giá trị hợp lệ.
- Một nhánh query builder cần biểu diễn trạng thái “không có kết quả”.
- Kiểm thử hoặc debug một query phức tạp bằng cách tạm thay query con thành query không khớp.

`match_none` không phải câu lệnh xóa document và cũng không thay đổi dữ liệu trong index. Nó chỉ điều khiển tập hit của request search hiện tại.

### 1.3. `exists` — field có giá trị được lập chỉ mục

`exists` kiểm tra document có **giá trị được Elasticsearch lập chỉ mục cho field** hay không:

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "sku"
    }
  }
}
```

Đây không đơn thuần là kiểm tra xem tên thuộc tính có xuất hiện trong JSON nguồn hay không. Mapping và các tùy chọn lập chỉ mục quyết định một giá trị có thể được truy vấn hay không.

Ví dụ, một field có thể vẫn xuất hiện trong `_source` nhưng không được lập chỉ mục vì:

- Giá trị là `null` và mapping không khai báo `null_value`.
- Giá trị là mảng rỗng `[]`.
- Giá trị bị bỏ qua do `ignore_above`.
- Giá trị không hợp lệ bị bỏ qua bởi `ignore_malformed`.
- Field bị cấu hình không có cả inverted index lẫn doc values.

Vì thế, hãy hiểu `exists` là **tồn tại giá trị có thể truy vấn theo mapping**, không phải phép kiểm tra thuộc tính JSON theo nghĩa thuần túy.

### 1.4. Bảng so sánh

| Query | Điều kiện khớp | Kết quả điển hình | Mục đích |
|---|---|---|---|
| `match_all` | Không có điều kiện lọc | Mọi document trong phạm vi search | Liệt kê, nền cho filter/aggregation |
| `match_none` | Luôn sai | Không có hit | Biểu diễn trạng thái không kết quả |
| `exists` | Field có giá trị được lập chỉ mục | Những document có giá trị field | Kiểm tra field có thể truy vấn |
| `bool.must_not + exists` | Field không có giá trị được lập chỉ mục | Những document thiếu giá trị theo mapping | Tìm dữ liệu thiếu/chưa hoàn thiện |

## 2. `match_all` trong Query DSL

### 2.1. Lấy toàn bộ document

Request cơ bản:

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  }
}
```

Một phản hồi minh họa:

```json
{
  "hits": {
    "total": {
      "value": 3,
      "relation": "eq"
    },
    "hits": [
      {
        "_index": "products",
        "_id": "p01",
        "_score": 1.0,
        "_source": {
          "sku": "ES-001",
          "title": "Elasticsearch căn bản"
        }
      }
    ]
  }
}
```

Đây chỉ là phần trích phản hồi minh họa; số document, thứ tự và nội dung thực tế phụ thuộc index.

Nếu không chỉ định `size`, Elasticsearch dùng kích thước trang mặc định của Search API. Vì vậy, “khớp mọi document” không có nghĩa một response sẽ trả toàn bộ hàng triệu document. `hits.total` mô tả tổng số hit theo chế độ đếm, còn `hits.hits` chỉ chứa trang kết quả được yêu cầu.

### 2.2. Dùng `size: 0` khi chỉ cần aggregation

Nếu không cần danh sách document mà chỉ muốn tính thống kê:

```http
GET /products/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
```

`size: 0` không làm query ngừng chạy; nó chỉ yêu cầu không trả danh sách hit trong response. Aggregation vẫn được thực thi trên tập document khớp `match_all`.

### 2.3. Kết hợp `match_all` với `bool.filter`

Một query có thể dùng `match_all` làm điều kiện nền và thêm filter:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

Về logic, query này tương đương việc lấy document thỏa:

```text
category = "search"
AND price_vnd <= 300000
```

Trong nhiều trường hợp, bạn có thể viết trực tiếp các filter trong `bool.filter` mà không cần `match_all`. Giữ `match_all` bên trong `must` có thể hữu ích khi query builder cần một clause nền thống nhất, nhưng không phải yêu cầu bắt buộc của Query DSL.

### 2.4. `match_all` và điểm số

`match_all` gán điểm số mặc định bằng 1.0 cho mọi document khớp. Nếu ứng dụng không cần relevance scoring mà chỉ cần lọc, nên đặt các điều kiện trong `filter`. Nếu cần xếp hạng theo một giá trị nghiệp vụ, có thể dùng sort theo field hoặc cơ chế scoring có chủ đích.

Ví dụ sort theo giá:

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "price_vnd": "asc"
    }
  ]
}
```

Nếu nhiều document có cùng giá, thêm tiêu chí sort phụ ổn định, chẳng hạn `sku` hoặc `_id` nếu phù hợp với mapping và yêu cầu phân trang. Điều này giúp kết quả giữa các trang dễ dự đoán hơn.

### 2.5. Phạm vi của `match_all` không phải mọi dữ liệu trong cluster

Request `GET /products/_search` chỉ tìm trong target `products`, không tự động tìm tất cả index của cluster. Các giới hạn khác cũng có thể ảnh hưởng tập kết quả:

- Alias có filter hoặc routing.
- Data stream và backing indices.
- Routing được truyền trong request.
- Document-level security hoặc quyền truy cập.
- Tham số `pre_filter_shard_size`, preference và trạng thái shard có liên quan đến thực thi, không làm query trở thành truy vấn toàn cluster.

Vì thế, khi số hit thấp hơn mong đợi, hãy xác minh target index/alias, routing và quyền trước khi kết luận dữ liệu bị mất.

## 3. `match_none` trong Query DSL

### 3.1. Cú pháp và hành vi

```http
GET /products/_search
{
  "query": {
    "match_none": {}
  }
}
```

Kết quả không có hit. `hits.total.value` bằng 0 nếu total hits được trả về theo chế độ đếm của request.

`match_none` không cần biết field, analyzer hay giá trị document. Nó là query luôn không khớp.

### 3.2. Khi nào dùng trong query builder?

Giả sử API nhận một danh sách category được phép. Nếu danh sách rỗng và nghiệp vụ quy định không được xem dữ liệu nào, query builder có thể tạo `match_none`:

```json
{
  "query": {
    "match_none": {}
  }
}
```

Điều này giúp biểu diễn rõ trạng thái “không có điều kiện hợp lệ, không trả dữ liệu”.

**Cần phân biệt với danh sách filter rỗng:** tùy cách code tạo `bool`, một bool query không có clause có thể có semantics khác với mong đợi. Nếu logic nghiệp vụ yêu cầu chắc chắn không có kết quả, dùng `match_none` tường minh thay vì dựa vào hành vi mặc định của query rỗng.

### 3.3. Dùng `match_none` trong một nhánh `bool`

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "match_none": {}
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Nhánh `match_none` không đóng góp hit nào. Query vẫn có thể trả document thuộc category `search` từ nhánh `term`.

Trong thực tế, không cần thêm `match_none` vào mọi bool query. Nó hữu ích hơn khi query builder cần thay thế một nhánh có điều kiện hoặc giữ cấu trúc query thống nhất giữa nhiều trạng thái.

### 3.4. `match_none` không xóa hoặc sửa dữ liệu

Những thao tác sau có mục đích hoàn toàn khác:

- `match_none` trong `_search`: không trả hit.
- `DELETE /index/_doc/id`: xóa document theo ID.
- `_delete_by_query`: xóa document khớp một query.

Không dùng `match_none` để suy luận dữ liệu đã bị xóa. Nếu request search trả rỗng, dữ liệu có thể vẫn tồn tại và Get API theo ID vẫn đọc được.

## 4. `exists`: field có giá trị được lập chỉ mục hay không?

### 4.1. Cú pháp

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "published_at"
    }
  }
}
```

Query trả về document có giá trị `published_at` được lập chỉ mục. Field có thể là `keyword`, `text`, số, ngày, boolean hoặc một kiểu hỗ trợ khả năng kiểm tra tồn tại.

`exists` không phân tích chuỗi query như `match`. Nó không tìm từ khóa bên trong text; nó kiểm tra sự hiện diện của giá trị field theo mapping.

### 4.2. Field bị thiếu và field có `null`

Xét ba document:

```json
{ "sku": "A-001" }

{ "sku": "A-002", "optional_note": null }

{ "sku": "A-003", "optional_note": "Giao hàng buổi sáng" }
```

Nếu `optional_note` không khai báo `null_value`, hai document đầu thường không có giá trị được lập chỉ mục cho field này:

- `A-001`: field bị thiếu.
- `A-002`: field hiện diện trong JSON nhưng giá trị là `null`; mặc định không tạo indexed value.
- `A-003`: có chuỗi nên có indexed value.

Query `exists` trên `optional_note` thường chỉ trả `A-003`.

**Đây là điểm khác biệt quan trọng với kiểm tra JSON:** `_source` của `A-002` có thể chứa key `optional_note`, nhưng `exists` vẫn xem field không có giá trị được lập chỉ mục.

### 4.3. Mảng rỗng, chuỗi rỗng và mảng có giá trị

| Giá trị trong `_source` | `exists` mặc định | Lý do |
|---|---|---|
| Field không xuất hiện | Không | Không có giá trị |
| `"note": null` | Không | `null` mặc định không được lập chỉ mục như giá trị |
| `"note": []` | Không | Mảng không có phần tử |
| `"note": [null, null]` | Không | Không có giá trị thực để lập chỉ mục |
| `"note": ""` | **Có** | Chuỗi rỗng vẫn là một giá trị |
| `"note": " "` | **Có** | Chuỗi chứa khoảng trắng là giá trị |
| `"note": ["", "ghi chú"]` | **Có** | Có ít nhất một giá trị được lập chỉ mục |
| `"note": ["ghi chú", null]` | **Có** | Có ít nhất một giá trị hợp lệ |

Với field `text`, analyzer có thể không sinh term hữu ích từ một số chuỗi đầu vào, tùy tokenizer/filter. Với field `keyword`, chuỗi rỗng là một giá trị có thể lập chỉ mục. Khi cần kiểm thử chính xác, phải xem kiểu field và analyzer thực tế.

### 4.4. `null_value` làm thay đổi kết quả `exists`

Mapping có thể cấu hình `null_value` cho những kiểu field hỗ trợ, ví dụ:

```json
{
  "properties": {
    "optional_tag": {
      "type": "keyword",
      "null_value": "__NULL__"
    }
  }
}
```

Khi document có `"optional_tag": null`, Elasticsearch dùng giá trị thay thế `__NULL__` để lập chỉ mục. Vì vậy:

- `exists` trên `optional_tag` có thể khớp document đó.
- `term` với `optional_tag: "__NULL__"` có thể tìm giá trị thay thế.
- `_source` vẫn giữ giá trị JSON gốc là `null`; `null_value` không viết lại nguồn.

`null_value` chỉ xử lý giá trị null tường minh theo quy tắc field; nó không biến field bị thiếu hoặc mảng rỗng thành một giá trị. Hãy kiểm tra hỗ trợ của từng field type và tránh dùng chuỗi sentinel có thể trùng dữ liệu nghiệp vụ thật.

### 4.5. Giá trị bị bỏ qua do mapping

Một field có thể xuất hiện trong `_source` nhưng không có indexed value nếu mapping bỏ qua giá trị đó.

| Cấu hình | Ví dụ | Tác động đến `exists` |
|---|---|---|
| `ignore_above` trên `keyword` | Chuỗi vượt giới hạn ký tự | Giá trị đó không được lập chỉ mục cho field |
| `ignore_malformed` trên field số/ngày | Giá trị không parse được nhưng được phép bỏ qua | Giá trị sai có thể không tạo indexed value |
| `index: false` và `doc_values: false` | Field chỉ còn trong nguồn, không có cấu trúc truy vấn | `exists` không thể tìm thấy indexed value |
| `index: false` nhưng `doc_values: true` (nếu kiểu hỗ trợ) | Không có inverted index nhưng vẫn có doc values | Exists có thể vẫn hoạt động qua doc values |

Vì vậy, không nên kết luận “`exists` luôn tương đương với `index: true`”. Elasticsearch có thể kiểm tra giá trị thông qua các cấu trúc hỗ trợ khác như doc values, tùy kiểu field và mapping.

### 4.6. Field không có indexed value nhưng vẫn còn trong `_source`

Ví dụ mapping:

```json
{
  "properties": {
    "external_payload": {
      "type": "keyword",
      "index": false,
      "doc_values": false
    }
  }
}
```

Document:

```json
{
  "sku": "ES-900",
  "external_payload": "RAW-REFERENCE-001"
}
```

Nếu `_source` được giữ, `GET /index/_doc/ES-900` có thể trả `external_payload`. Nhưng field không có inverted index hoặc doc values, nên `exists` không có indexed value để tìm.

**Không dùng `exists` như một phép xác thực payload JSON.** Nếu cần kiểm tra key có xuất hiện trong dữ liệu gốc, hãy xử lý bằng validation ở ứng dụng, ingest pipeline hoặc một mô hình field được lập chỉ mục phù hợp.

## 5. Kết hợp `exists` với `bool`

### 5.1. Tìm document có field

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "sku"
    }
  }
}
```

Đây là cách phổ biến để chỉ lấy document có giá trị định danh được lập chỉ mục.

### 5.2. Tìm document thiếu field bằng `must_not`

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "published_at"
          }
        }
      ]
    }
  }
}
```

Query này trả document **không có indexed value** cho `published_at`. Tùy mapping, tập kết quả có thể gồm field bị thiếu, field null mặc định, mảng rỗng hoặc giá trị bị bỏ qua.

Nếu field có `null_value`, explicit null có thể được xem là tồn tại. Vì vậy, hãy đọc mapping trước khi diễn giải kết quả thành “JSON không có key”.

### 5.3. Kết hợp có field và điều kiện khác

Ví dụ tìm sản phẩm đã có ngày phát hành và đang còn hàng:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "published_at"
          }
        },
        {
          "term": {
            "in_stock": true
          }
        }
      ]
    }
  }
}
```

Đặt điều kiện trong `filter` khi chúng chỉ quyết định document được chọn hay không, không cần đóng góp vào relevance score.

### 5.4. Tìm document thiếu nhiều field bắt buộc

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "bool": {
            "must_not": [
              {
                "exists": {
                  "field": "sku"
                }
              }
            ]
          }
        },
        {
          "bool": {
            "must_not": [
              {
                "exists": {
                  "field": "category"
                }
              }
            ]
          }
        },
        {
          "bool": {
            "must_not": [
              {
                "exists": {
                  "field": "price_vnd"
                }
              }
            ]
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

`minimum_should_match: 1` yêu cầu ít nhất một nhánh “thiếu field” đúng. Kết quả là document thiếu ít nhất một trong ba field. Nếu nghiệp vụ yêu cầu **thiếu tất cả** các field, logic phải thay đổi; không dùng nhầm OR thành AND.

### 5.5. Kết hợp `match_all` và `exists`

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "exists": {
            "field": "sku"
          }
        },
        {
          "exists": {
            "field": "price_vnd"
          }
        }
      ]
    }
  }
}
```

Đây là query “lấy tất cả document có cả SKU và giá”. Trong nhiều query builder, có thể bỏ clause `match_all` và chỉ giữ các filter. Ví dụ được viết tường minh để thấy vai trò của query nền.

## 6. `exists` với object, nested và multi-field

### 6.1. Field con trong `object` thông thường

Với mapping:

```json
{
  "supplier": {
    "type": "object",
    "properties": {
      "name": { "type": "keyword" },
      "country": { "type": "keyword" }
    }
  }
}
```

Có thể kiểm tra field con:

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "supplier.name"
    }
  }
}
```

Đây là kiểm tra indexed value của `supplier.name`. Nó không yêu cầu mọi field con khác của `supplier` cũng tồn tại.

### 6.2. Field bên trong `nested` phải dùng nested query

Nếu `offers` được mapping là `nested`, các phần tử được lưu như nested Lucene documents. Muốn tìm document cha có ít nhất một offer chứa field `seller`, phải đặt `exists` trong `nested` query:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "exists": {
          "field": "offers.seller"
        }
      },
      "score_mode": "none"
    }
  }
}
```

Kết quả là document cha có ít nhất một nested offer có indexed value cho `offers.seller`. Nếu đặt `exists` trên nested field trực tiếp ở root context, nó không thực hiện phép join từ nested document về parent theo ngữ nghĩa mong muốn.

Nếu cần tìm document cha **không có bất kỳ nested offer nào chứa seller**, dùng `bool.must_not` ở cấp cha bọc nested query dương:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "exists": {
                "field": "offers.seller"
              }
            }
          }
        }
      ]
    }
  }
}
```

### 6.3. Multi-field: field cha có thể tồn tại nhưng subfield không tồn tại

Giả sử mapping:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword",
        "ignore_above": 10
      }
    }
  }
}
```

Document có `title` là `"Elasticsearch căn bản"`. Giá trị gốc vẫn tồn tại và field `title` có thể được phân tích thành term, nhưng chuỗi dài vượt `ignore_above` nên `title.keyword` có thể không có indexed value.

Vì thế:

- `exists` trên `title` có thể khớp.
- `exists` trên `title.keyword` có thể không khớp.
- `_source.title` vẫn giữ nguyên chuỗi ban đầu.

Hãy chỉ định đúng tên field đầy đủ khi kiểm tra, đặc biệt với multi-field, field alias và các cấu trúc mapping nhiều tầng.

## 7. Thực hành: kiểm chứng Match All, Match None và Exists

Bài lab sử dụng Kibana Dev Tools Console. Index riêng có tên `es-lab-exact-003`; bạn cần quyền tạo index, ghi document và search. Trước khi tạo, kiểm tra:

```http
HEAD /es-lab-exact-003
```

Nếu index đã tồn tại, chọn một tên mới và thay nhất quán trong các request. Không xóa hoặc ghi đè dữ liệu không thuộc bài lab.

### Bước 1 — Tạo mapping thể hiện các trường hợp tồn tại khác nhau

```http
PUT /es-lab-exact-003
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
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "optional_note": {
        "type": "keyword"
      },
      "explicit_null": {
        "type": "keyword",
        "null_value": "__NULL__"
      },
      "long_code": {
        "type": "keyword",
        "ignore_above": 5
      },
      "unindexed_code": {
        "type": "keyword",
        "index": false,
        "doc_values": false
      },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {
            "type": "keyword"
          },
          "price_vnd": {
            "type": "long"
          }
        }
      }
    }
  }
}
```

Các field đặc biệt được thiết kế để kiểm chứng:

- `optional_note`: không có `null_value`; thiếu, null, mảng rỗng và chuỗi rỗng sẽ cho kết quả `exists` khác nhau.
- `explicit_null`: dùng `null_value: "__NULL__"` để explicit null được lập chỉ mục dưới dạng sentinel.
- `long_code`: `ignore_above: 5` bỏ qua chuỗi dài hơn 5 ký tự khi lập chỉ mục.
- `unindexed_code`: tắt cả inverted index và doc values; giá trị vẫn có thể nằm trong `_source`.
- `offers`: nested field để thực hành kiểm tra tồn tại trong nested context.

Kiểm tra mapping sau khi tạo:

```http
GET /es-lab-exact-003/_mapping
GET /es-lab-exact-003/_settings
```

### Bước 2 — Nạp năm document đại diện

`_bulk` nhận NDJSON: mỗi dòng action theo sau bởi một dòng document. Ký tự xuống dòng cuối payload cần được giữ nguyên.

```http
POST /es-lab-exact-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","category":"search","price_vnd":250000,"explicit_null":null,"long_code":"TOO-LONG-CODE","unindexed_code":"SRC-1","offers":[{"seller":"alpha","price_vnd":100000},{"seller":"beta","price_vnd":300000}]}
{"index":{"_id":"p02"}}
{"sku":"DB-002","title":"SQL thực chiến","category":"database","price_vnd":180000,"optional_note":"","explicit_null":"ready","long_code":"A12","unindexed_code":"SRC-2","offers":[]}
{"index":{"_id":"p03"}}
{"sku":"ES-003","title":"Elasticsearch nâng cao","category":"search","price_vnd":390000,"optional_note":null,"explicit_null":null,"long_code":"XYZ","unindexed_code":"SRC-3","offers":[{"seller":"gamma","price_vnd":260000}]}
{"index":{"_id":"p04"}}
{"sku":"JV-004","title":"Java và Spring Data","category":"application","price_vnd":310000,"optional_note":["","ghi chú"],"long_code":"C44","unindexed_code":"SRC-4"}
{"index":{"_id":"p05"}}
{"sku":"TS-005","title":"Thiết kế hệ thống","category":"architecture","price_vnd":220000,"optional_note":[],"explicit_null":[],"unindexed_code":"SRC-5","offers":[]}

```

Kiểm tra `errors` trong phản hồi Bulk và từng `items[].index`. HTTP 200 ở cấp request không bảo đảm tất cả năm document thành công. Nếu có lỗi, đọc `items[].index.error` trước khi tiếp tục.

Refresh để Search nhìn thấy dữ liệu:

```http
POST /es-lab-exact-003/_refresh
GET /es-lab-exact-003/_count
```

Nếu index mới và cả năm thao tác thành công, `count` kỳ vọng là **5**.

### Bước 3 — Dùng `match_all` để lấy toàn bộ document

```http
GET /es-lab-exact-003/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  }
}
```

Kỳ vọng có năm hit: `p01`, `p02`, `p03`, `p04` và `p05`. Mỗi hit thường có `_score: 1.0` vì query `match_all` không phân biệt mức độ liên quan.

Thử chỉ đếm mà không trả hit:

```http
GET /es-lab-exact-003/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  }
}
```

Tổng số hit vẫn dự kiến là 5; `hits.hits` là mảng rỗng do `size: 0`.

### Bước 4 — Dùng `match_none` để trả tập rỗng

```http
GET /es-lab-exact-003/_search
{
  "query": {
    "match_none": {}
  }
}
```

Kỳ vọng `hits.total.value` bằng 0 và không có hit. Chạy lại `match_all` để xác nhận document vẫn tồn tại; `match_none` không xóa dữ liệu.

### Bước 5 — Tìm field `optional_note` có indexed value

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "optional_note"],
  "query": {
    "exists": {
      "field": "optional_note"
    }
  }
}
```

Kết quả kỳ vọng:

- `p02` có chuỗi rỗng `""` — vẫn được xem là giá trị.
- `p04` có mảng chứa chuỗi rỗng và `"ghi chú"` — có ít nhất một giá trị được lập chỉ mục.

**Kết quả mong đợi: `p02` và `p04`.**

Các document không khớp:

- `p01`: field bị thiếu.
- `p03`: field là `null` và không có `null_value`.
- `p05`: field là mảng rỗng `[]`.

Đây là phép kiểm chứng trực tiếp rằng `exists` không tương đương với “key xuất hiện trong JSON”.

### Bước 6 — Tìm document thiếu `optional_note`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "optional_note"],
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "optional_note"
          }
        }
      ]
    }
  }
}
```

Kết quả dự kiến: **`p01`, `p03` và `p05`**. Chúng lần lượt minh họa field bị thiếu, null mặc định và mảng rỗng.

### Bước 7 — Kiểm tra tác dụng của `null_value`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "explicit_null"],
  "query": {
    "exists": {
      "field": "explicit_null"
    }
  }
}
```

Kết quả dự kiến có **`p01`, `p02` và `p03`**:

- `p01`, `p03`: giá trị nguồn là `null`, nhưng mapping thay bằng `__NULL__` khi lập chỉ mục.
- `p02`: có giá trị `ready`.
- `p04`: field bị thiếu.
- `p05`: mảng rỗng, không tạo indexed value.

Kiểm tra sentinel:

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "explicit_null"],
  "query": {
    "term": {
      "explicit_null": "__NULL__"
    }
  }
}
```

Kỳ vọng `p01` và `p03`. Trong `_source`, giá trị của chúng vẫn là `null`; sentinel chỉ là cách biểu diễn khi lập chỉ mục.

### Bước 8 — Kiểm tra `ignore_above`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "long_code"],
  "query": {
    "exists": {
      "field": "long_code"
    }
  }
}
```

Kết quả dự kiến có **`p02`, `p03` và `p04`**:

- `p01` có `"TOO-LONG-CODE"` dài hơn 5 ký tự, nên giá trị không được lập chỉ mục vào `long_code`.
- `p02` có `"A12"`, `p03` có `"XYZ"`, `p04` có `"C44"`, đều nằm trong giới hạn.
- `p05` không có field.

Dù `p01` có giá trị `long_code` trong `_source`, `exists` không khớp field đó do giá trị bị bỏ qua khi lập chỉ mục.

### Bước 9 — Field chỉ còn trong `_source`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "unindexed_code"],
  "query": {
    "exists": {
      "field": "unindexed_code"
    }
  }
}
```

Với mapping đã tắt cả `index` và `doc_values`, không document nào có indexed value có thể được truy vấn qua field này. Kết quả dự kiến **rỗng**, dù cả năm document đều chứa `unindexed_code` trong `_source`.

Lấy trực tiếp document theo ID:

```http
GET /es-lab-exact-003/_doc/p01
```

Phản hồi Get vẫn có thể hiển thị `_source.unindexed_code = "SRC-1"`. Đây là minh họa vì sao không dùng `exists` để kiểm tra sự xuất hiện của key trong JSON nguồn.

### Bước 10 — Kiểm tra tồn tại field trong nested path

Tìm document cha có ít nhất một offer chứa `seller`:

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "offers"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "exists": {
          "field": "offers.seller"
        }
      },
      "score_mode": "none"
    }
  }
}
```

Kết quả dự kiến:

- `p01`: có hai offer, đều có seller.
- `p03`: có một offer với seller gamma.

**Kết quả đúng: `p01` và `p03`.** Các document `p02`, `p05` có mảng rỗng; `p04` không có offers.

### Bước 11 — Kết hợp `match_all`, `exists` và filter nghiệp vụ

Ví dụ lấy mọi sản phẩm thuộc category `search`, có giá không quá 300000 và có `explicit_null` được lập chỉ mục:

```http
GET /es-lab-exact-003/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd", "explicit_null"],
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        },
        {
          "exists": {
            "field": "explicit_null"
          }
        }
      ]
    }
  }
}
```

Trong bộ dữ liệu lab:

- `p01` thuộc category search, giá 250000 và có indexed value `__NULL__` cho `explicit_null`.
- `p03` thuộc category search nhưng giá 390000, không thỏa range.
- Những document khác không thuộc category search.

Kết quả dự kiến chỉ có **`p01`**.

## 8. Bảng tổng hợp kết quả kỳ vọng của lab

| Truy vấn | Document ID dự kiến | Ý nghĩa |
|---|---|---|
| `match_all` | `p01, p02, p03, p04, p05` | Tất cả document |
| `match_none` | Rỗng | Không document nào |
| `exists(optional_note)` | `p02, p04` | Chuỗi rỗng vẫn là giá trị |
| `must_not exists(optional_note)` | `p01, p03, p05` | Thiếu, null mặc định hoặc mảng rỗng |
| `exists(explicit_null)` | `p01, p02, p03` | Null được thay bằng sentinel |
| `term(explicit_null = "__NULL__")` | `p01, p03` | Tìm giá trị null thay thế đã index |
| `exists(long_code)` | `p02, p03, p04` | p01 bị bỏ qua do `ignore_above` |
| `exists(unindexed_code)` | Rỗng | Không có index và doc values |
| `nested + exists(offers.seller)` | `p01, p03` | Có nested offer chứa seller |
| `match_all + category/search + price + exists` | `p01` | Kết hợp query nền và filter |

Nếu kết quả khác bảng, kiểm tra theo thứ tự:

1. Bulk có `errors: false` không?
2. `_count` có bằng 5 không?
3. Mapping có đúng `null_value`, `ignore_above`, `index` và `doc_values` không?
4. Đã refresh index sau Bulk chưa?
5. Tên field và nested path có đúng không?
6. Request có dùng đúng index và quyền truy cập không?

## 9. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| `match_all` lấy mọi document trong cluster | Nó chỉ lấy document trong target index/alias/data stream của request và trong phạm vi truy cập |
| `match_all` luôn trả mọi document trong một response | `size` và cơ chế phân trang vẫn giới hạn số hit trả về |
| `match_none` xóa dữ liệu | Nó chỉ làm query không trả hit |
| `exists` kiểm tra key có trong `_source` | Nó kiểm tra field có indexed value theo mapping |
| Field `null` luôn tồn tại đối với `exists` | Mặc định null không tạo indexed value; `null_value` có thể thay đổi điều đó |
| Chuỗi rỗng tương đương null | Chuỗi rỗng là một giá trị và thường được lập chỉ mục với `keyword` |
| Mảng rỗng là field tồn tại | Mảng rỗng không tạo giá trị để lập chỉ mục |
| `index: false` luôn làm `exists` không khớp | Nếu doc values còn bật và field hỗ trợ, exists có thể dùng doc values |
| `ignore_above` xóa giá trị khỏi JSON nguồn | Nó bỏ qua giá trị ở field index tương ứng; `_source` vẫn có thể giữ chuỗi |
| `must_not exists` tìm đúng những JSON không có key | Nó tìm document không có indexed value; có thể gồm null/mảng rỗng/giá trị bị bỏ qua |
| `exists` trên nested field có thể đặt trực tiếp ở root | Cần `nested` query để kiểm tra nested document và join về parent |
| `exists` thay thế validation ở ứng dụng | Nó chỉ phản ánh khả năng truy vấn theo mapping, không xác thực quy tắc nghiệp vụ |

## 10. Khi nào dùng từng query trong ứng dụng?

### 10.1. Dùng `match_all`

- Trang quản trị có danh sách mặc định chưa nhập từ khóa.
- Báo cáo tổng hợp toàn bộ document trong một index/tenant.
- Query builder cần lấy toàn bộ tập document rồi áp dụng filter cấu trúc.
- Kiểm tra nhanh số lượng hoặc nội dung dữ liệu trong index lab.

Với index lớn, không dùng `match_all` cùng `size` lớn để tải toàn bộ dữ liệu một lần. Sử dụng phân trang theo nhu cầu, `search_after` với sort ổn định hoặc cơ chế export phù hợp.

### 10.2. Dùng `match_none`

- Không có tenant/role/điều kiện hợp lệ.
- Bộ lọc bắt buộc không có lựa chọn.
- Query builder muốn biểu diễn một nhánh không thể khớp.
- Kiểm thử response rỗng mà không cần tạo dữ liệu giả.

Nếu hệ thống có yêu cầu phân quyền, không được dựa vào việc client tự gửi `match_none` để bảo vệ dữ liệu. Quyền truy cập phải được thực thi ở server/Elasticsearch security; người dùng có thể thay đổi request nếu có quyền truy vấn trực tiếp.

### 10.3. Dùng `exists` và `must_not exists`

- Lọc sản phẩm có ảnh, có ngày xuất bản, có mã định danh hoặc có metadata.
- Tìm document thiếu trường bắt buộc để làm sạch dữ liệu.
- Phát hiện bản ghi chưa hoàn thiện trước khi chuyển trạng thái.
- Xác định tài liệu có giá trị phân tích trước khi aggregation.
- Kiểm tra nested item có field cần thiết.

Nếu mục tiêu là “JSON có key hay không”, cần thiết kế validation hoặc lưu thêm field cờ rõ ràng; không suy luận từ `exists` khi mapping chủ động bỏ qua giá trị.

## 11. Lưu ý khi tích hợp Java / Spring Data Elasticsearch

Các query này có thể được xây bằng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Dù API phía Java khác nhau, semantics cuối cùng vẫn do Query DSL và mapping trên cluster quyết định.

- `match_all` thường tương ứng query lấy toàn bộ document trong phạm vi index, có thể kết hợp filter và sort.
- `match_none` nên được tạo rõ ràng khi logic nghiệp vụ xác định không có kết quả.
- `exists` dùng tên field theo mapping Elasticsearch, không nhất thiết trùng với tên thuộc tính Java nếu có custom field name.
- `must_not exists` hữu ích cho truy vấn dữ liệu chưa hoàn thiện, nhưng phải hiểu `null_value`, `ignore_above` và các cấu hình bỏ qua giá trị.
- Với `nested`, query builder phải tạo nested query và path tương ứng; chỉ tạo exists query ở root không giữ đúng ngữ nghĩa.
- Nếu cần phân biệt field bị thiếu và field explicit null, hãy lưu thêm trạng thái hoặc kiểm tra dữ liệu nguồn; mapping `null_value` có thể khiến chúng cùng tạo một indexed value sentinel nếu được cấu hình như vậy.
- Viết integration test cho trường hợp field missing, null, empty string, empty array và giá trị bị bỏ qua do mapping.

Không nên coi annotation/entity Java là bằng chứng duy nhất cho hành vi của `exists`. Hãy đọc mapping thực tế và kiểm tra request/response ở cluster.

## 12. Câu hỏi tự kiểm tra

1. `match_all` và `match_none` khác nhau thế nào về tập document khớp?
2. Vì sao `match_all` không đảm bảo mọi document được trả về trong một response?
3. `match_none` có xóa document khỏi index không?
4. `exists` kiểm tra thuộc tính trong `_source` hay indexed value?
5. Field bị thiếu và field có `null` có cùng kết quả `exists` mặc định không?
6. Vì sao chuỗi rỗng `""` thường được xem là tồn tại, còn mảng `[]` thì không?
7. `null_value` ảnh hưởng thế nào tới `exists` và `_source`?
8. Một keyword field có `ignore_above: 5` nhận chuỗi dài 10 ký tự. Giá trị còn trong `_source` không? `exists` có khớp không?
9. Nếu `index: false` nhưng `doc_values: true`, có thể kết luận `exists` luôn false không?
10. Vì sao `index: false` kết hợp `doc_values: false` làm field không thể được tìm bằng `exists`?
11. Query nào tìm document thiếu `published_at`?
12. Khi kiểm tra field `offers.seller` trong mapping nested, cần bọc query bằng cấu trúc nào?
13. Trong lab, vì sao `p02` và `p04` khớp `exists(optional_note)`?
14. Vì sao `p01` và `p03` khớp `term(explicit_null = "__NULL__")` dù `_source` chứa null?
15. Khi cần lấy toàn bộ document nhưng chỉ trả kết quả thuộc category search và có SKU, nên kết hợp những query nào?
16. Khi nào nên dùng validation ở ứng dụng thay cho `exists`?

**Đáp án định hướng:**

1. `match_all` khớp mọi document trong phạm vi request; `match_none` không khớp document nào.
2. Vì `size`, phân trang và giới hạn response vẫn áp dụng.
3. Không, nó chỉ điều khiển kết quả của request search.
4. Indexed value theo mapping.
5. Không nhất thiết; mặc định cả missing và null không tạo indexed value.
6. Chuỗi rỗng vẫn là một giá trị; mảng rỗng không có phần tử để lập chỉ mục.
7. Null được thay bằng sentinel khi index; `_source` vẫn giữ null.
8. Chuỗi còn trong `_source` nhưng bị bỏ qua ở field keyword; exists không khớp field đó.
9. Không; doc values có thể cung cấp giá trị cho exists nếu field type hỗ trợ.
10. Vì không có inverted index hoặc doc values để truy vấn giá trị.
11. `bool.must_not` chứa `exists(published_at)`.
12. `nested` query với `path: offers`.
13. `p02` có chuỗi rỗng; `p04` có mảng chứa giá trị rỗng và ghi chú.
14. Mapping `null_value` lập chỉ mục sentinel `__NULL__` cho explicit null.
15. `match_all` kết hợp `bool.filter` gồm `term(category)` và `exists(sku)`.
16. Khi cần xác nhận key có trong JSON nguồn, phân biệt null/missing hoặc áp dụng quy tắc nghiệp vụ ngoài semantics lập chỉ mục.

## 13. Ghi nhớ

**`match_all` chọn toàn bộ document trong phạm vi search; `match_none` chọn không document nào; `exists` chọn document có indexed value cho field được chỉ định.** Đây là ba công cụ đơn giản nhưng quan trọng khi xây query builder, bộ lọc dữ liệu, trang quản trị và quy trình kiểm tra chất lượng document.

Khi dùng `exists`, luôn đọc mapping trước khi diễn giải kết quả: missing, null, mảng rỗng, chuỗi rỗng, `null_value`, `ignore_above`, `ignore_malformed`, `index` và `doc_values` có thể làm thay đổi tập document khớp. Với nested field, đặt exists trong đúng `nested` query. Khi tích hợp Java/Spring Data Elasticsearch, kiểm thử các trường hợp biên này giúp API trả kết quả đúng với dữ liệu thực tế thay vì chỉ đúng với cấu trúc JSON nhìn thấy.
