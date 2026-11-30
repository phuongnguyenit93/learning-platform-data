# Kiểm tra truy vấn bằng Validate API và tập dữ liệu đối chứng

## Mục tiêu bài học

Trong chương **Truy vấn chính xác** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, một truy vấn có cú pháp hợp lệ chưa chắc trả về đúng document mà nghiệp vụ mong muốn. Khi xây dựng Query DSL, cần kiểm tra hai khía cạnh riêng:

- **Validate API** giúp xác nhận query có thể được Elasticsearch phân tích và kiểm tra theo mapping của index.
- **Tập dữ liệu đối chứng** (*golden test dataset*) giúp xác nhận query thực sự trả về đúng tập document mong đợi, kể cả các trường hợp phải không khớp.

Sau bài học, bạn có thể:

1. Gọi `_validate/query` để kiểm tra cấu trúc và khả năng thực thi của một Query DSL trước khi gửi search thật.
2. Sử dụng `explain`, `rewrite` và `all_shards` để xem cách query được diễn giải và kiểm tra trên shard.
3. Phân biệt **query hợp lệ** với **query đúng nghiệp vụ**, query trả kết quả với query trả đúng tập kết quả.
4. Thiết kế tập dữ liệu đối chứng có positive cases, negative cases, giá trị biên và ID kết quả kỳ vọng.
5. Viết các ca kiểm thử cho `term`, `terms`, `range`, `exists` và `bool`.
6. So sánh ID thực tế với expected IDs, kiểm tra thứ tự, số lượng và các trường hợp hồi quy.
7. Tổ chức quy trình kiểm tra Query DSL trong ứng dụng Java/Spring Data Elasticsearch và CI.

Các ví dụ sử dụng Elasticsearch REST API trong Kibana Dev Tools. Chi tiết phản hồi, khả năng rewrite và tham số hỗ trợ có thể khác theo phiên bản cluster; hãy kiểm tra API tương ứng với phiên bản đang vận hành.

## 1. Vì sao cần cả Validate API và dữ liệu đối chứng?

Giả sử ứng dụng cần tìm sản phẩm thuộc danh mục `search`, có trạng thái `published` và giá không quá 300.000 VND.

Query DSL:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Có ít nhất ba câu hỏi cần trả lời:

1. **Cú pháp có hợp lệ không?** JSON và Query DSL có được Elasticsearch chấp nhận không?
2. **Mapping có tương thích không?** Các field có tồn tại, kiểu dữ liệu có hỗ trợ cách truy vấn đang dùng không?
3. **Kết quả có đúng nghiệp vụ không?** Có trả đúng những sản phẩm được phép, và có loại đúng các sản phẩm không phù hợp không?

Validate API chủ yếu giải quyết câu hỏi thứ nhất và một phần câu hỏi thứ hai. Nó **không thực thi tìm kiếm để chứng minh tập hit đúng**. Câu hỏi thứ ba cần một tập dữ liệu có nhãn kỳ vọng và chạy Search API thật.

| Công cụ | Kiểm tra điều gì? | Không chứng minh được điều gì? |
|---|---|---|
| `_validate/query` | Query có hợp lệ theo parser/mapping và có thể được rewrite hay không | Không chứng minh có hit hoặc hit đúng nghiệp vụ |
| `_mapping` | Field type, analyzer và các thuộc tính mapping | Không chứng minh query builder tạo đúng điều kiện |
| `_analyze` | Token được tạo bởi analyzer | Không chứng minh query cuối cùng trả đúng document |
| Search API | Tập hit thực tế, tổng số, thứ tự, aggregation | Không tự biết tập kết quả nào là đúng theo nghiệp vụ |
| Golden dataset + assertions | So sánh kết quả thực tế với kết quả được định nghĩa trước | Không thay thế kiểm tra hiệu năng ở quy mô production |
| Integration test/CI | Kiểm tra hành vi query khi code hoặc mapping thay đổi | Không thay thế monitoring và đánh giá dữ liệu thật |

**Quy trình đúng:** validate cấu trúc query, chạy trên dữ liệu đối chứng, so sánh kết quả, sau đó mới đánh giá performance và triển khai.

## 2. Validate API là gì?

### 2.1. Endpoint

Validate API có endpoint:

```http
POST /products/_validate/query
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

API kiểm tra query trong ngữ cảnh index được chỉ định. Có thể dùng nó trước khi gọi `_search` để phát hiện lỗi cấu trúc hoặc vấn đề liên quan mapping/query.

Một phản hồi thành công có thể có dạng:

```json
{
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "valid": true
}
```

Các trường chi tiết phụ thuộc tham số request và phiên bản. Điểm cần quan sát là `valid`.

- `valid: true`: query được xác nhận hợp lệ theo phạm vi kiểm tra.
- `valid: false`: query không hợp lệ trong ngữ cảnh được kiểm tra; xem `explanations` khi bật explain.
- Lỗi HTTP/JSON hoặc lỗi phân tích request vẫn có thể được trả trực tiếp; cần đọc cả status code và response body.

**`valid: true` không có nghĩa query trả về document.** Một query tìm category không tồn tại vẫn có thể hợp lệ và trả zero hits.

### 2.2. Validate API không chạy search để lấy hits

Ví dụ:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "term": {
      "category": "category-does-not-exist"
    }
  }
}
```

Query này có thể hợp lệ dù không có document nào mang category đó. Validate API không trả danh sách hit để chứng minh category có tồn tại.

Muốn biết dữ liệu có khớp hay không, cần chạy:

```http
POST /products/_search
{
  "query": {
    "term": {
      "category": "category-does-not-exist"
    }
  }
}
```

Search API mới trả `hits.total` và `hits.hits` để bạn so sánh với kỳ vọng.

### 2.3. Validate API cũng không đánh giá relevance

Validate API không thay cho việc xem `_score`, thứ hạng hoặc chất lượng top-K. Query có thể hợp lệ nhưng:

- Dùng sai field.
- Dùng sai giá trị do khác chữ hoa/thường.
- Bỏ quên một filter bắt buộc.
- Dùng `should` nhưng cấu hình `minimum_should_match` không đúng.
- Trả về nhiều document hơn hoặc ít hơn mong đợi.
- Có query expansion làm thay đổi thứ hạng.

Những lỗi đó cần golden dataset và các phép assertion trên Search API.

## 3. Các tham số hữu ích của Validate API

### 3.1. `explain=true`

Thêm `explain=true`:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Response có thể bao gồm `explanations` cho biết query được diễn giải như thế nào ở shard được kiểm tra. Nội dung giải thích có thể hiển thị cấu trúc Lucene/query nội bộ sau khi chuyển đổi.

Sử dụng explain để:

- Xác minh query clause có được nhận diện.
- Quan sát cách query được chuyển đổi thành cấu trúc thực thi.
- Phát hiện query bị rewrite theo cách không dự kiến.
- Hỗ trợ debug khi mapping, field type hoặc query parser ảnh hưởng cách diễn giải.

Nội dung explanation là thông tin kỹ thuật để chẩn đoán; không nên phụ thuộc vào chuỗi nội bộ cụ thể như một API contract ổn định giữa các phiên bản.

### 3.2. `rewrite=true`

Thêm `rewrite=true` để yêu cầu Validate API hiển thị query sau khi rewrite:

```http
POST /products/_validate/query?explain=true&rewrite=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Rewrite hữu ích khi query có thể được chuyển thành một dạng primitive hoặc cấu trúc cụ thể hơn trước khi thực thi. Ví dụ, các query dùng prefix, wildcard, fuzzy hoặc multi-term có thể được rewrite tùy loại query, cấu hình và mapping.

Cần phân biệt:

- **Rewrite** là bước chuyển đổi biểu diễn query để thực thi.
- **Search execution** là bước chạy query trên dữ liệu và thu thập hits.
- **Scoring/explain của Search** là phân tích vì sao một document có điểm số nhất định.

`rewrite=true` không phải lệnh trả về kết quả search và cũng không phải công cụ benchmark.

### 3.3. `all_shards=true`

Mặc định, Validate API thường chỉ kiểm tra trên một shard được chọn. Có thể yêu cầu kiểm tra tất cả shard:

```http
POST /products/_validate/query?explain=true&all_shards=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Tham số này hữu ích khi target là alias hoặc tập index có nhiều mapping, hoặc khi cần quan sát kết quả validation trên nhiều shard. Response có thể có explanation tương ứng với shard/index được kiểm tra.

Không nên hiểu `all_shards=true` là kiểm thử toàn bộ dữ liệu nghiệp vụ. Nó mở rộng phạm vi **validation theo shard**, không thay thế chạy Search và so sánh expected IDs.

### 3.4. Kết hợp các tham số

Ví dụ request kiểm tra kỹ hơn:

```http
POST /products/_validate/query?explain=true&rewrite=true&all_shards=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Đọc response theo trình tự:

1. HTTP status và lỗi request nếu có.
2. `valid` tổng thể.
3. `_shards.successful` và `_shards.failed`.
4. `explanations[]` để xem cách từng shard diễn giải query.
5. Nếu query hợp lệ, chạy cùng query qua `_search` trên dataset đối chứng.

Nếu một shard validation thất bại, không nên bỏ qua chỉ vì những shard khác hợp lệ. Hãy kiểm tra mapping, trạng thái shard, target index/alias và lý do lỗi cụ thể.

## 4. Validate API và các công cụ debug khác

Elasticsearch có nhiều công cụ có tên gần giống nhau nhưng trả lời những câu hỏi khác nhau.

| Công cụ | Cách dùng | Câu hỏi |
|---|---|---|
| Validate API | `POST /index/_validate/query` | Query có hợp lệ theo ngữ cảnh index không? |
| Search API `explain` | `POST /index/_search` với `"explain": true` | Vì sao một hit cụ thể có `_score` như vậy? |
| Profile API | `"profile": true` trong Search request | Những phần nào của query tốn thời gian khi thực thi? |
| Analyze API | `POST /index/_analyze` | Chuỗi được tách và chuẩn hóa thành token nào? |
| Mapping API | `GET /index/_mapping` | Field có type và thuộc tính nào? |
| Field capabilities | `_field_caps` | Một field có type/capability nhất quán giữa nhiều index không? |

Ví dụ Search API giải thích điểm số:

```http
POST /products/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

`explain: true` ở Search response có thể kèm giải thích scoring theo từng hit. Đây **khác** với `explain=true` trong Validate API, vốn giải thích query ở cấp validation/rewrite.

Ví dụ Profile API:

```http
POST /products/_search
{
  "profile": true,
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Profile cung cấp thông tin thời gian thực thi chi tiết, nhưng bật profile có overhead và không nên mặc định bật cho mọi request production. Nó cũng không xác nhận query đúng về nghiệp vụ.

## 5. Tập dữ liệu đối chứng là gì?

### 5.1. Định nghĩa

Tập dữ liệu đối chứng là một tập document nhỏ, có cấu trúc và nội dung được kiểm soát để kiểm thử một truy vấn. Mỗi test case định nghĩa trước:

- **Input query:** Query DSL cần kiểm tra.
- **Expected IDs:** Danh sách document ID phải được trả về.
- **Forbidden IDs:** ID không được xuất hiện.
- **Expected count:** Tổng số hit kỳ vọng.
- **Boundary cases:** Các giá trị ở đúng ngưỡng, ngay dưới/ngay trên ngưỡng.
- **Reason:** Vì sao mỗi document phải khớp hoặc không khớp.

Một golden dataset tốt không cần lớn. Nó cần **phân biệt được những lỗi query có khả năng xảy ra**.

Ví dụ, để kiểm tra filter `price_vnd <= 300000`, cần có:

- Một document giá 300000: phải khớp.
- Một document giá 299999: phải khớp.
- Một document giá 300001: không được khớp.
- Một document thiếu field giá: phải có hành vi được xác định rõ.

Nếu chỉ có một document giá 100000, query dùng `lte`, `lt` hay thậm chí bỏ hẳn range vẫn có thể trả cùng kết quả. Dataset đó chưa đủ sức phân biệt lỗi.

### 5.2. Positive và negative cases

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Positive case | Document chắc chắn phải khớp | `category = search` trên sản phẩm thuộc search |
| Negative case | Document không được khớp | `category = database` |
| Boundary case | Giá trị đúng ngưỡng hoặc sát ngưỡng | `price_vnd = 300000` với `lte: 300000` |
| Missing-field case | Field bị thiếu hoặc null | Document không có `published_at` |
| Case-sensitivity case | Giá trị khác chữ hoa/thường | `Search` so với keyword `search` |
| Combined-condition case | Phải thỏa nhiều filter cùng lúc | Category search AND status published |
| Regression case | Kết quả đã từng đúng ở bản trước | Query được giữ lại sau khi sửa mapping |

**Đừng chỉ kiểm tra document phải có mặt.** Kiểm tra document không được phép xuất hiện mới giúp phát hiện query thiếu điều kiện, dùng sai field hoặc mở rộng kết quả quá mức.

### 5.3. Expected IDs phải ổn định

Nên sử dụng ID cố định trong dataset, ví dụ `p01` đến `p05`. Tránh dùng dữ liệu thay đổi theo thời gian như giá hiện tại, timestamp động hoặc random ID trong test cần kết quả lặp lại.

Nếu kiểm tra thứ tự, cần khai báo sort rõ ràng. Không dựa vào thứ tự mặc định của Search API hoặc thứ tự tình cờ của shard.

## 6. Thực hành: tạo golden dataset cho exact-match queries

Bài lab sử dụng Kibana Dev Tools Console hoặc HTTP client tương đương. Index riêng là `es-lab-validate-009`. Bạn cần quyền tạo index, index document và chạy validate/search.

Kiểm tra trước khi tạo:

```http
HEAD /es-lab-validate-009
```

Nếu index đã tồn tại, chọn tên khác chưa sử dụng và thay thống nhất trong các request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### Bước 1 — Tạo mapping có chủ đích

```http
PUT /es-lab-validate-009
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
      "status": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
```

Mapping được chọn theo ngữ nghĩa:

- `sku`, `category`, `status`, `tags` là `keyword` cho exact match/aggregation.
- `title` là `text` để dùng full-text query nếu cần; bài này không dùng nó cho exact-match assertions.
- `price_vnd` là `long` để range/sort số.
- `stock` là `integer`.
- `published_at` là `date` với format xác định.

Kiểm tra mapping sau khi tạo:

```http
GET /es-lab-validate-009/_mapping
```

Đừng tiếp tục nếu field type khác với dự kiến; khi đó các test sau có thể phản ánh mapping ngoài ý muốn.

### Bước 2 — Nạp năm document có ID cố định

Dữ liệu được thiết kế để có kết quả positive, negative và boundary:

```http
POST /es-lab-validate-009/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","category":"search","status":"published","price_vnd":250000,"stock":12,"published_at":"2026-10-10","tags":["elasticsearch","java"]}
{"index":{"_id":"p02"}}
{"sku":"ES-002","title":"Lucene thực hành","category":"search","status":"draft","price_vnd":300000,"stock":0,"published_at":"2026-10-11","tags":["lucene","search"]}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL và cơ sở dữ liệu","category":"database","status":"published","price_vnd":299999,"stock":8,"published_at":"2026-10-12","tags":["sql","database"]}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","category":"search","status":"published","price_vnd":450000,"stock":3,"published_at":"2026-10-13","tags":["elasticsearch","search"]}
{"index":{"_id":"p05"}}
{"sku":"API-005","title":"API tích hợp","category":"application","status":"archived","price_vnd":250000,"stock":5,"published_at":"2026-10-14"}

```

`_bulk` nhận NDJSON: mỗi dòng action đi kèm một dòng document và payload phải kết thúc bằng ký tự xuống dòng. HTTP 200 không đảm bảo tất cả item thành công; kiểm tra `errors: false` và từng `items[].index`. Nếu có lỗi, xem `items[].index.error` trước khi chạy test.

Refresh để Search thấy dữ liệu:

```http
POST /es-lab-validate-009/_refresh
GET /es-lab-validate-009/_count
```

Kỳ vọng `count: 5`. Nếu không bằng 5, sửa nguyên nhân trước; không dùng một dataset thiếu document làm golden dataset.

### Bước 3 — Lập bảng expected IDs trước khi chạy query

| Test | Điều kiện | Expected IDs | Forbidden IDs |
|---|---|---|---|
| T01 | `term category=search` | `p01, p02, p04` | `p03, p05` |
| T02 | `terms status in [published, draft]` | `p01, p02, p03, p04` | `p05` |
| T03 | Category search AND status published | `p01, p04` | `p02, p03, p05` |
| T04 | `price_vnd <= 300000` | `p01, p02, p03, p05` | `p04` |
| T05 | Category search AND price ≤ 300000 AND stock > 0 | `p01` | `p02, p03, p04, p05` |
| T06 | `exists(tags)` | `p01, p02, p03, p04` | `p05` |
| T07 | `term category=Search` | Rỗng | Tất cả document |
| T08 | `published_at >= 2026-10-12` | `p03, p04, p05` | `p01, p02` |

Bảng là **oracle** của bài lab: trước khi chạy truy vấn, đã xác định document nào đúng và vì sao. Nếu query trả tập ID khác, test phải thất bại dù query có `valid: true`.

## 7. Kiểm tra query bằng Validate API

### 7.1. T01 — Term query trên keyword

```http
POST /es-lab-validate-009/_validate/query?explain=true&rewrite=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Kỳ vọng `valid: true`. Explanation có thể hiển thị cách term query được diễn giải sau rewrite. Validate API chưa kiểm tra ba ID `p01`, `p02`, `p04`; bước đó sẽ được xác minh bằng Search API.

### 7.2. T02 — Terms query

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "terms": {
      "status": ["published", "draft"]
    }
  }
}
```

Kỳ vọng query hợp lệ. `terms` khớp document có **ít nhất một** giá trị nằm trong danh sách đã cung cấp. Với field `status` đơn trị trong lab, kết quả là các document có trạng thái published hoặc draft.

### 7.3. T03 — Bool filter nhiều điều kiện

```http
POST /es-lab-validate-009/_validate/query?explain=true&rewrite=true&all_shards=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Kỳ vọng `valid: true`. `filter` có semantics AND: cả category và status phải cùng thỏa trên document cha.

### 7.4. T04 — Range query trên field số

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  }
}
```

Kỳ vọng hợp lệ. Tuy nhiên, Validate API không chứng minh giá 300000 có được bao gồm đúng như ý định hay không; cần boundary case `p02` có giá đúng 300000 và `p04` có giá 450000 trong tập test.

### 7.5. T05 — Query kết hợp category, range và stock

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  }
}
```

Kỳ vọng hợp lệ. Test dataset có:

- `p01`: search, giá 250000, stock 12 → khớp.
- `p02`: search, giá 300000, stock 0 → không khớp vì hết hàng.
- `p04`: search, giá 450000, stock 3 → không khớp vì vượt giá.

Đây là ví dụ cho thấy một query đúng cú pháp vẫn cần **negative cases** để chứng minh tất cả điều kiện đã được đưa vào.

### 7.6. T06 — Exists query

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
```

Kỳ vọng hợp lệ. Query này sẽ kiểm tra indexed value của `tags`, không phải sự tồn tại key trong JSON theo nghĩa chung. Trong lab, `p05` không có field tags nên được dùng làm negative case.

### 7.7. T07 — Exact match khác chữ hoa/thường

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "term": {
      "category": "Search"
    }
  }
}
```

Query vẫn **hợp lệ** dù giá trị viết hoa `S` không khớp với keyword `search` đã lập chỉ mục. Đây là ca quan trọng nhất để hiểu sự khác biệt giữa validation và semantics:

- `valid: true`: cú pháp và cách tham chiếu field được chấp nhận.
- Search expected IDs: rỗng.
- Nếu ứng dụng mong đợi không phân biệt hoa/thường, phải thiết kế normalizer/analyzer/mapping tương ứng thay vì chờ Validate API phát hiện.

### 7.8. T08 — Range query trên date

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2026-10-12"
      }
    }
  }
}
```

Kỳ vọng query hợp lệ. Search test sẽ xác minh các document `p03`, `p04` và `p05` được trả về. Nếu format ngày không tương thích mapping, Validate API có thể báo lỗi parse tùy query và phiên bản.

### 7.9. Kiểm tra query không hợp lệ

Một query dùng tên query type không tồn tại:

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "unknown_query_type": {
      "field": "category"
    }
  }
}
```

Request này được kỳ vọng **không được xác nhận hợp lệ**. Tùy phiên bản và dạng lỗi, API có thể trả `valid: false` kèm explanation hoặc trả lỗi HTTP/parser trực tiếp. Hãy đọc cả status code và response body; không giả định mọi lỗi đều có cùng một schema response.

Sau đó sửa query thành `term` hợp lệ và chạy lại. Một quy trình kiểm thử tốt phải chứng minh cả khả năng nhận diện query sai lẫn chấp nhận query đúng.

## 8. Chạy Search API và đối chiếu expected IDs

Validate API đã xác nhận query có thể được diễn giải. Bây giờ gửi cùng query qua `_search` để kiểm tra dữ liệu thực tế.

Để thứ tự ổn định, các ví dụ dùng `sort` theo field `sku` kiểu `keyword`. Không dựa vào thứ tự mặc định của shard hoặc relevance khi bài test chỉ cần so sánh tập ID.

### 8.1. T01 — Category search

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "term": {
      "category": "search"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng ID theo thứ tự SKU: `p01`, `p02`, `p04`. Tổng số hit kỳ vọng: **3**.

### 8.2. T02 — Status published hoặc draft

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "status"],
  "query": {
    "terms": {
      "status": ["published", "draft"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng: `p01`, `p02`, `p03`, `p04`; tổng **4** hit. `p05` có status archived nên không được xuất hiện.

### 8.3. T03 — Category search và status published

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng: **`p01` và `p04`**; tổng 2 hit. `p02` là draft nên bị loại, `p03` published nhưng category database nên bị loại.

### 8.4. T04 — Giá không vượt 300000

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "price_vnd"],
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng: `p01`, `p02`, `p03`, `p05`; tổng 4 hit. `p02` chứng minh giá đúng 300000 được bao gồm bởi `lte`; `p04` với 450000 phải bị loại.

### 8.5. T05 — Search, giá hợp lệ và còn hàng

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd", "stock"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng duy nhất **`p01`**. `p02` bị loại do stock bằng 0; `p04` bị loại do giá vượt ngưỡng.

### 8.6. T06 — Document có tags

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "tags"],
  "query": {
    "exists": {
      "field": "tags"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng `p01`, `p02`, `p03`, `p04`; tổng 4 hit. `p05` không có tags.

### 8.7. T07 — Sai case trên keyword nhưng query vẫn hợp lệ

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category"],
  "query": {
    "term": {
      "category": "Search"
    }
  }
}
```

Kỳ vọng **0 hit**. Kết hợp với Validate API `valid: true` ở bước trước, đây là bằng chứng rõ rằng validation không kiểm tra kết quả nghiệp vụ.

### 8.8. T08 — Ngày xuất bản từ 12/10/2026

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "published_at"],
  "query": {
    "range": {
      "published_at": {
        "gte": "2026-10-12"
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Kỳ vọng `p03`, `p04`, `p05`; tổng 3 hit. `p01` và `p02` có ngày trước ngưỡng.

## 9. Định nghĩa assertion cho tập đối chứng

### 9.1. So sánh tập ID, không chỉ số hit

Một test chỉ kiểm tra `hits.total.value == 3` có thể vẫn bỏ sót lỗi: query trả `p01`, `p02`, `p03` thay vì `p01`, `p02`, `p04`. Số lượng bằng nhau nhưng nội dung sai.

Nên kiểm tra đồng thời:

1. `valid == true` từ Validate API.
2. `hits.total.value` bằng expected count.
3. Tập `_id` trả về bằng expected IDs.
4. Không có forbidden IDs.
5. Nếu cần thứ tự, so sánh thứ tự theo một sort ổn định.
6. Nếu có aggregation, so sánh bucket và count kỳ vọng.

Ví dụ test T01:

```text
Expected IDs = {p01, p02, p04}
Actual IDs   = {p01, p02, p04}

PASS khi:
- Validate API valid = true
- total hits = 3
- Actual IDs == Expected IDs
- Forbidden IDs {p03, p05} không xuất hiện
```

### 9.2. Tập hợp và thứ tự là hai assertion khác nhau

Nếu yêu cầu chỉ là “tìm đúng những document này”, thứ tự hit có thể không quan trọng. Có thể so sánh hai tập hợp ID sau khi chuẩn hóa thứ tự ở phía test runner.

Nếu yêu cầu là “sản phẩm rẻ nhất trước”, thứ tự là một phần của contract và cần kiểm tra chính xác. Khi đó query phải khai báo sort; test phải so sánh danh sách có thứ tự, không chuyển thành set rồi bỏ qua thứ tự.

### 9.3. Test số lượng và tổng hit

Với tập dữ liệu nhỏ, `hits.total` thường có thể so sánh trực tiếp. Trong môi trường thực, cần lưu ý cấu hình `track_total_hits` và quan hệ `eq`/`gte` trong response. Nếu chỉ cần biết có ít nhất một kết quả, không cần luôn yêu cầu đếm chính xác toàn bộ hit vì có thể tăng chi phí.

Đối với golden dataset, có thể đặt:

```json
{
  "track_total_hits": true,
  "size": 10
}
```

để nhận tổng hit chính xác cho bài test nhỏ. Đừng mặc định cấu hình này cần bật trong mọi truy vấn production.

### 9.4. Negative assertions

Với T05, không chỉ xác nhận `p01` có mặt; cần xác nhận:

- `p02` không xuất hiện vì `stock = 0`.
- `p03` không xuất hiện vì category không phải search.
- `p04` không xuất hiện vì giá vượt ngưỡng.
- `p05` không xuất hiện vì category không phải search.

Những negative assertions giúp phát hiện query bị thiếu một filter, dùng nhầm `should` hoặc vô tình thay đổi logic AND/OR.

## 10. Dùng Validate API khi target có nhiều shard/index

### 10.1. Vì sao một shard có thể chưa đủ?

Một index thông thường có mapping thống nhất trong toàn index, nhưng một alias có thể trỏ tới nhiều index được tạo ở các thời điểm khác nhau. Những index đó có thể có field cùng tên nhưng mapping không giống nhau.

Ví dụ:

- `catalog-v1` có `price_vnd` là `long`.
- `catalog-v2` có `price_vnd` là `keyword` do mapping lịch sử.
- Alias `catalog-read` trỏ tới cả hai.

Một query range trên `price_vnd` có thể được diễn giải khác nhau hoặc gặp lỗi trên một index/shard. Khi target có nhiều index, dùng `all_shards=true` để mở rộng phạm vi validation:

```http
POST /catalog-read/_validate/query?explain=true&all_shards=true
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 200000
      }
    }
  }
}
```

Kết quả cần được xem cùng mapping từng index. Validate API không thay thế việc thống nhất schema, dùng `_field_caps` hoặc thiết kế lại alias.

### 10.2. Kiểm tra field capabilities

Có thể xem capability của field trên nhiều index:

```http
POST /catalog-read/_field_caps?fields=price_vnd,category
```

API này cho biết các kiểu/capability của field trong target. Nếu cùng tên field có nhiều type, cần giải quyết mapping conflict trước khi kỳ vọng một query thống nhất.

### 10.3. Giới hạn của `all_shards=true`

`all_shards=true` giúp xác nhận query trên mọi shard thuộc target theo Validate API, nhưng:

- Không chứng minh mọi document trên mọi shard được tìm thấy đúng.
- Không thay thế test dữ liệu ở từng index có mapping khác nhau.
- Không kiểm tra latency thực tế dưới tải.
- Không đảm bảo alias/filter/routing của ứng dụng đã cấu hình đúng về nghiệp vụ.

Với alias nhiều index, nên có golden dataset đại diện cho từng schema/version và chạy Search API thật trên alias sau validation.

## 11. Tổ chức test suite cho Query DSL

### 11.1. Một test case nên chứa gì?

Có thể lưu test case trong mã ứng dụng hoặc hệ thống kiểm thử với cấu trúc khái niệm:

```json
{
  "id": "T05",
  "name": "Search products under price limit and in stock",
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "expected_ids": ["p01"],
  "forbidden_ids": ["p02", "p03", "p04", "p05"],
  "expected_total": 1
}
```

Đây là cấu trúc dữ liệu test do ứng dụng định nghĩa, không phải schema chính thức của Elasticsearch. Mục đích là tách **query**, **kỳ vọng** và **mô tả nghiệp vụ** để reviewer có thể hiểu test đang bảo vệ điều gì.

### 11.2. Pipeline kiểm thử gợi ý

```mermaid
flowchart TD
    A["Tạo index test với mapping cố định"] --> B["Nạp golden dataset"]
    B --> C["Refresh index"]
    C --> D["Validate API: query hợp lệ?"]
    D --> E{"valid = true?"}
    E -->|Không| F["Đánh dấu test fail, lưu explanation"]
    E -->|Có| G["Search API chạy query"]
    G --> H["Lấy IDs, count, order, aggregations"]
    H --> I["So sánh expected và forbidden"]
    I --> J{"Tất cả assertion đạt?"}
    J -->|Không| K["Fail, lưu request/response và test ID"]
    J -->|Có| L["Pass"]
```

Nên giữ request và response đã rút gọn cùng mã test khi thất bại. Điều này giúp xác định lỗi nằm ở validation, mapping, dữ liệu fixture, query builder hay assertion.

### 11.3. Test trước và sau khi thay mapping

Khi thay đổi:

- `keyword` sang `text` hoặc ngược lại.
- Analyzer hoặc normalizer.
- Field date/numeric.
- Multi-field.
- Nested path.
- Alias hoặc index template.

Hãy chạy lại test suite vì query cũ có thể vẫn hợp lệ nhưng trả kết quả khác. Validate API chỉ phát hiện một phần thay đổi; expected IDs mới là hợp đồng hành vi của ứng dụng.

### 11.4. Không để test phụ thuộc vào dữ liệu production thay đổi

Golden dataset nên:

- Được tạo riêng trong môi trường test hoặc index có tên cô lập.
- Có ID cố định.
- Có dữ liệu ngày/giá được cố định.
- Được làm sạch/tạo lại theo quy trình rõ ràng.
- Không dùng document thật chứa dữ liệu cá nhân hoặc bí mật.
- Không chạy lệnh xóa index nếu target không được xác nhận là index test thuộc suite.

Một test lặp lại phải cho kết quả giống nhau khi cùng mapping, fixture và phiên bản cluster.

## 12. Lưu ý khi tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, query thường được tạo từ Elasticsearch Java API Client, Spring Data Elasticsearch query abstraction hoặc repository method. Dù query được tạo theo cách nào, nên kiểm thử trên cluster với mapping tương ứng.

Một luồng test có thể gồm:

1. Tạo index test với mapping version được ứng dụng hỗ trợ.
2. Nạp fixture bằng Bulk API.
3. Chờ refresh hoặc chủ động refresh index test.
4. Gửi query qua Validate API nếu cần xác minh cấu trúc.
5. Gửi cùng query qua Search API.
6. Chuyển hits thành tập ID và so sánh với expected IDs.
7. Kiểm tra negative cases, count và sort order.
8. Hủy fixture/index test bằng cơ chế cleanup an toàn của test environment.

Các nguyên tắc:

- **Không chỉ unit test object query**: query JSON có thể đúng hình dạng nhưng sai mapping hoặc semantics.
- Unit test query builder vẫn hữu ích để kiểm tra code tạo đúng clause.
- Integration test mới xác minh hành vi thực tế giữa client, mapping, analyzer và cluster.
- Với repository method, xác nhận method phát sinh đúng loại query: `term`, `match`, `exists` hay `range`.
- Không dùng Validate API để khẳng định kết quả đúng; phải chạy Search API và assertions.
- Lưu ý version compatibility giữa Spring Data Elasticsearch, Elasticsearch Java Client và server cluster.

Nếu query builder có nhiều nhánh điều kiện tùy input, cần tạo test cho từng trạng thái: filter không có giá trị, một giá trị, nhiều giá trị, danh sách rỗng, giá trị sai định dạng và điều kiện phủ định. Những trạng thái này thường làm lộ lỗi logic hơn một query mẫu duy nhất.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Validate trả valid true nhưng Search không có hit | Query hợp lệ nhưng không có document phù hợp hoặc giá trị không tồn tại | Chạy trên golden dataset, kiểm tra expected IDs và mapping |
| Validate true nhưng kết quả sai nghiệp vụ | Thiếu filter, sai field/value, sai AND/OR | Thêm negative cases và assertions |
| Validate trả false | Query syntax/type/mapping không hợp lệ trong target | Bật explain, đọc explanation, kiểm tra mapping |
| Validate trả lỗi HTTP thay vì response valid false | Lỗi parse/request/endpoint hoặc lỗi theo phiên bản | Đọc status và body, sửa request trước khi kết luận |
| Query chỉ hợp lệ trên một shard | Mapping/index target khác nhau hoặc shard có vấn đề | Dùng all_shards, kiểm tra mapping và shard status |
| Explain khó hiểu | Query được rewrite thành cấu trúc Lucene nội bộ | Đối chiếu với DSL gốc, mapping và Search result |
| Rewrite khác kỳ vọng | Multi-term query hoặc cấu hình rewrite ảnh hưởng cách mở rộng | Kiểm tra query type, field mapping và phiên bản |
| Kết quả đúng số lượng nhưng sai ID | Chỉ assert count | So sánh tập IDs và forbidden IDs |
| Thứ tự hit không ổn định | Không khai báo sort hoặc sort không duy nhất | Thêm sort ổn định và kiểm tra danh sách có thứ tự |
| Boundary test sai | Dùng nhầm `lt`/`lte` hoặc `gt`/`gte` | Có fixture ngay tại ngưỡng và hai phía |
| Test thất bại ngẫu nhiên | Fixture bị trùng, refresh chưa hoàn tất, dữ liệu dùng chung | Index cô lập, ID cố định, refresh rõ ràng |
| Validate alias không kiểm tra toàn bộ target | Không bật all_shards hoặc hiểu sai phạm vi API | Dùng all_shards và kiểm tra từng index/mapping |
| Query test chạy lâu | Query thực thi nặng hoặc fixture không đại diện | Dùng Profile API, benchmark riêng; Validate không phải performance test |
| Integration test pass nhưng production sai | Dataset test thiếu trường hợp thực tế hoặc mapping production khác | Version hóa mapping, bổ sung edge cases và theo dõi production |

### Checklist trước khi merge query builder

```text
[ ] Query DSL được Validate API chấp nhận?
[ ] Đã kiểm tra mapping của tất cả field được query?
[ ] Đã có positive case?
[ ] Đã có negative case?
[ ] Đã có boundary case cho range?
[ ] Expected IDs được ghi trước khi chạy test?
[ ] So sánh tập IDs, không chỉ total hits?
[ ] Nếu cần thứ tự, query có sort ổn định?
[ ] Có kiểm tra alias/multi-index khi ứng dụng dùng alias?
[ ] Có kiểm thử mapping/version thay đổi?
[ ] Có kiểm tra latency bằng công cụ phù hợp nếu query phức tạp?
[ ] Test fixture được cô lập và tái lập?
```

## 14. Câu hỏi tự kiểm tra

1. Validate API giải quyết câu hỏi nào và không giải quyết câu hỏi nào?
2. Vì sao `valid: true` không chứng minh query trả về document?
3. `explain=true` của Validate API khác `"explain": true` trong Search API ở điểm nào?
4. `rewrite=true` cung cấp thông tin gì? Vì sao nó không thay thế Search API?
5. Khi nào nên dùng `all_shards=true`?
6. Vì sao query `term category=Search` có thể hợp lệ nhưng trả 0 hit khi field là keyword và dữ liệu lưu `search`?
7. Tập dữ liệu đối chứng cần có những loại test case nào?
8. Vì sao chỉ so sánh `hits.total.value` là chưa đủ?
9. Với query `price_vnd <= 300000`, cần những boundary values nào?
10. Vì sao phải có forbidden IDs trong test case?
11. Khi nào cần kiểm tra thứ tự hit thay vì chỉ so sánh tập ID?
12. `_analyze` và Validate API kiểm tra hai điều gì khác nhau?
13. Nếu alias trỏ tới nhiều index có mapping khác nhau, nên phối hợp Validate API với công cụ nào?
14. Vì sao integration test cần chạy trên mapping và cluster tương thích production?
15. Một query builder nhận danh sách filter rỗng cần những test case nào?
16. Nếu Validate API báo valid false trên một shard nhưng true trên shard khác, cần điều tra điều gì?
17. Vì sao không dùng Validate API làm benchmark hiệu năng?
18. Làm thế nào để giữ golden dataset ổn định và không phụ thuộc dữ liệu production?

**Đáp án định hướng:**

1. Kiểm tra query có hợp lệ trong ngữ cảnh target hay không; không xác minh tập hit đúng.
2. Query có thể hợp lệ nhưng giá trị không tồn tại hoặc điều kiện quá chặt.
3. Validate explain giải thích query/rewrite; Search explain giải thích điểm số của hit.
4. Query sau rewrite; nó không thực thi để trả danh sách hit.
5. Khi cần validation trên tất cả shard của target, đặc biệt alias/multi-index.
6. Keyword exact match phân biệt case; `Search` khác `search`.
7. Positive, negative, boundary, missing-field, case-sensitivity, combined-condition và regression.
8. Hai tập ID khác nhau có thể có cùng số lượng.
9. 299999, 300000 và 300001; có thể thêm missing/null.
10. Để phát hiện query trả thừa document.
11. Khi thứ tự là một phần contract, ví dụ giá thấp nhất trước.
12. `_analyze` xem token; Validate API xem query có hợp lệ/rewrite được không.
13. Mapping API, `_field_caps` và Search API trên golden dataset từng schema.
14. Vì client, mapping, analyzer và server version ảnh hưởng hành vi query.
15. Không có filter, một filter, nhiều filter, danh sách rỗng, giá trị sai và trạng thái không được phép.
16. Mapping từng index/shard, alias target, field type conflict và shard state.
17. Vì nó không thực hiện toàn bộ search workload và không đo latency thực tế của Search.
18. ID cố định, dữ liệu tĩnh, index cô lập, setup/cleanup rõ ràng và không lấy dữ liệu production biến động.

## 15. Ghi nhớ

**Validate API kiểm tra query có hợp lệ; golden dataset kiểm tra query có đúng.** Hai bước bổ sung cho nhau: một query có thể hợp lệ nhưng không có hit, trả thừa document hoặc bỏ sót document cần thiết. Vì thế, đừng dừng lại ở `valid: true`.

Khi phát triển Query DSL, hãy xác định trước expected IDs, positive/negative cases và boundary values; validate query bằng `_validate/query`, sau đó chạy Search API trên tập dữ liệu đối chứng và so sánh ID, count, thứ tự cùng aggregation nếu có. Trong ứng dụng Java/Spring Data Elasticsearch, giữ những test này cùng query builder và mapping version để mỗi thay đổi không âm thầm làm sai hành vi tìm kiếm.
