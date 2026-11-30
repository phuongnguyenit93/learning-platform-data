# Combined Fields và ý nghĩa tìm kiếm trên nhiều trường

## 1. Khi một câu tìm kiếm trải trên nhiều field

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Một document thường chia nội dung thành nhiều field: `title`, `abstract`, `body`, `author`, `tags` hoặc `summary`. Người dùng lại nhập một câu tìm kiếm duy nhất và kỳ vọng các từ trong câu có thể xuất hiện ở những field khác nhau.

Ví dụ bài viết:

| Field | Nội dung |
| --- | --- |
| `title` | `database` |
| `abstract` | `systems` |
| `body` | `Reliable storage for applications` |

Người dùng tìm `database systems`. Nếu yêu cầu là **cả hai từ đều phải xuất hiện ở đâu đó trong nhóm field**, document này cần được tìm thấy dù không field riêng lẻ nào chứa đủ cả cụm từ. Đây là bài toán mà **Combined Fields query** giải quyết.

`combined_fields` xem nhiều field văn bản như thể nội dung của chúng thuộc về một field tổng hợp. Query được phân tích thành các term; từng term có thể khớp ở bất kỳ field nào trong danh sách. Đây là cách tiếp cận **term-centric** (lấy term làm trung tâm), khác với các kiểu `multi_match` phổ biến như `best_fields` và `most_fields`, vốn đánh giá theo từng field.

Sau bài học, người học có thể:

1. Giải thích ý nghĩa term-centric của `combined_fields`.
2. Phân biệt `combined_fields` với `multi_match` kiểu `best_fields`, `most_fields` và `cross_fields`.
3. Chọn đúng `operator`, `minimum_should_match` và field boost.
4. Hiểu yêu cầu về kiểu field, search analyzer và BM25/BM25F.
5. Dùng `combined_fields` cùng filter, phrase query và các điều kiện nghiệp vụ.
6. Kiểm thử kết quả bằng REST API và biết khi nào nên dùng một kiểu query khác.

## 2. Combined Fields hoạt động như thế nào?

### 2.1. Từ câu query đến các term

Giả sử query là `database systems`, analyzer tạo ra hai term:

```text
database
systems
```

Với `operator: "and"`, `combined_fields` yêu cầu **mỗi term** phải xuất hiện trong ít nhất một field được chỉ định. Ví dụ:

```mermaid
flowchart TD
    Q["Query: database systems"] --> T1["Term: database"]
    Q --> T2["Term: systems"]
    T1 --> A["title OR abstract OR body"]
    T2 --> B["title OR abstract OR body"]
    A --> C{"Term database có mặt?"}
    B --> D{"Term systems có mặt?"}
    C --> E["Cả hai điều kiện phải thỏa"]
    D --> E
    E --> F["Document được trả về"]
```

Một term có thể xuất hiện ở `title`, term còn lại ở `abstract`. Không cần một field riêng lẻ chứa toàn bộ câu tìm kiếm.

Ví dụ DSL:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

`operator` mặc định là `or`. Khi không chỉ định, document chỉ cần khớp một trong các term để đủ điều kiện. Chọn `and` khi mọi term đều quan trọng; chọn `or` khi muốn mở rộng recall và để điểm liên quan quyết định thứ hạng.

### 2.2. Đây là hợp nhất logic và thống kê, không phải nối chuỗi _source

`combined_fields` không sửa document, không nối giá trị trong `_source` và không tạo field vật lý mới. Nó tạo cách truy vấn và tính điểm trên nhiều field như một field tổng hợp ở thời điểm search.

Vì vậy:

- Không cần thay đổi mapping để tạo field combined.
- Không cần reindex chỉ để thử query này.
- Các field vẫn độc lập trong mapping và `_source`.
- Query không biến nhiều field thành một chuỗi có vị trí token liên tục; không nên suy ra rằng phrase có thể chạy xuyên ranh giới field.

Nếu cần tìm một cụm từ chính xác trong một field, dùng `match_phrase` trên field đó hoặc `multi_match` kiểu `phrase` trên những field phù hợp. `combined_fields` chủ yếu giải quyết việc các **term riêng lẻ** có thể nằm rải trên nhiều field.

## 3. Vì sao cần term-centric search?

Một câu truy vấn thường được nhập như một đơn vị, trong khi nội dung được chia thành nhiều field để lưu trữ và hiển thị. Với ví dụ `database systems`, có ba document:

| Document | `title` | `abstract` |
| --- | --- | --- |
| A | `database` | `systems` |
| B | `database systems` | `query planning` |
| C | `distributed systems` | `database engines` |

Nếu yêu cầu là `database AND systems` trên cả nhóm field, cả A, B và C đều hợp lệ:

- A có `database` trong `title`, `systems` trong `abstract`.
- B có cả hai term trong `title`.
- C có `systems` trong `title`, `database` trong `abstract`.

Điểm quan trọng là **điều kiện AND áp dụng trên tập field đã kết hợp**, không áp dụng riêng rẽ trên từng field.

## 4. So sánh với các kiểu multi_match

`multi_match` có nhiều mode vì các bài toán tìm kiếm nhiều field không giống nhau. Cần chọn theo ý nghĩa nghiệp vụ.

| Query | Cách nhìn | Khi nào phù hợp? |
| --- | --- | --- |
| `combined_fields` | Term-centric; mỗi term có thể khớp ở bất kỳ field nào trong nhóm; tính điểm theo mô hình kết hợp BM25F | Một câu tìm kiếm có thể trải trên `title`, `abstract`, `body`. |
| `multi_match` + `best_fields` | Field-centric; tìm từng field rồi ưu tiên field có điểm tốt nhất (thường qua dis_max) | Muốn một field riêng lẻ chứa phần lớn/nhiều term của query; ví dụ tiêu đề hoặc nội dung mô tả. |
| `multi_match` + `most_fields` | Field-centric; tìm trên nhiều field và cộng điểm các field phù hợp | Cùng nội dung được index ở nhiều field với analyzer khác nhau hoặc nhiều biến thể của một trường. |
| `multi_match` + `cross_fields` | Term-centric; nhóm field có cùng analyzer và phân phối term giữa các field | Truy vấn có thể trải qua nhiều field ngắn như `first_name` và `last_name`. |
| `multi_match` + `phrase` | Tìm cụm từ theo từng field | Cần thứ tự từ và khoảng cách token trong một field. |

### 4.1. best_fields: điều kiện thường được áp dụng theo từng field

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "best_fields",
      "fields": ["title", "abstract"],
      "operator": "and"
    }
  }
}
```

Với `operator: "and"`, một field phải đáp ứng các term của query để tạo match trong field đó. Document A có `database` ở `title` và `systems` ở `abstract`, nhưng không field nào có đủ hai từ; vì vậy nó không match theo cách term-centric mà người dùng có thể mong đợi.

`best_fields` thích hợp khi muốn ưu tiên một field hoàn chỉnh, chẳng hạn tên sản phẩm khớp tốt hơn phần mô tả. Tham số `tie_breaker` có thể cộng thêm một phần điểm từ các field khác, nhưng không biến điều kiện match thành logic term-centric.

### 4.2. most_fields: cộng điểm từ nhiều cách biểu diễn

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "most_fields",
      "fields": ["title", "title.stemmed", "title.synonyms"]
    }
  }
}
```

Mode này phù hợp khi cùng một giá trị được index nhiều lần qua các multi-field có analyzer khác nhau. Mỗi field đóng góp điểm vào kết quả. Nó không nhằm mục đích kết hợp `title` và `body` như một field logic duy nhất.

### 4.3. cross_fields: cũng term-centric nhưng cách tính điểm khác

`cross_fields` trong `multi_match` cũng cho phép term xuất hiện ở những field khác nhau. Các field có cùng analyzer được nhóm lại; nếu có nhiều nhóm analyzer, query có thể chọn điểm tốt nhất giữa các nhóm. Cách kết hợp thống kê và điểm số của nó khác `combined_fields`.

`combined_fields` đưa ra cách tính điểm rõ ràng hơn theo mô hình BM25F và thường là lựa chọn nên thử đầu tiên cho bài toán kết hợp nhiều field văn bản có cùng search analyzer. `cross_fields` vẫn hữu ích trong những trường hợp cần các tính năng hoặc hành vi của `multi_match` mà `combined_fields` không cung cấp.

### 4.4. Bảng kết quả dự kiến với ví dụ A/B/C

Với query `database systems`, `operator: and`:

| Document | `combined_fields` | `best_fields` với `operator: and` |
| --- | --- | --- |
| A: term nằm ở hai field khác nhau | Match | Không match |
| B: hai term cùng ở `title` | Match | Match |
| C: term nằm ở hai field khác nhau | Match | Không match |

Đây là khác biệt quan trọng nhất cần kiểm chứng khi chọn query. Đừng chọn `best_fields` chỉ vì nó cũng cho phép khai báo nhiều field; số lượng field giống nhau nhưng ngữ nghĩa match khác nhau.

## 5. Điều kiện mapping và analyzer

`combined_fields` có những yêu cầu cụ thể:

1. Chỉ hỗ trợ field kiểu **`text`**.
2. Tất cả field trong `fields` phải có **cùng search analyzer**.
3. Query string được phân tích trước khi tìm kiếm.
4. Query hiện chỉ hỗ trợ similarity BM25; không hỗ trợ custom similarity hoặc similarity riêng theo từng field.

### 5.1. Cùng search analyzer là điều kiện bắt buộc

Ví dụ hợp lệ:

```json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "standard"
    },
    "abstract": {
      "type": "text",
      "analyzer": "standard"
    },
    "body": {
      "type": "text",
      "analyzer": "standard"
    }
  }
}
```

Nếu `title` dùng search analyzer `standard`, còn `body` dùng search analyzer `english`, `combined_fields` không thể coi chúng là một nhóm tương thích. Elasticsearch sẽ trả lỗi khi query sử dụng các field không thỏa điều kiện.

Không nhất thiết chỉ nhìn tên `analyzer` trong mapping rồi kết luận: field có thể khai báo `search_analyzer` khác với index-time analyzer. Hãy kiểm tra analyzer **dùng ở search-time** của tất cả field. Đồng thời, thiết kế index-time analyzer sao cho term đã lập chỉ mục tương thích với term do search analyzer tạo ra.

Nếu các field có ngôn ngữ khác nhau, ví dụ `title.vi` dùng analyzer tiếng Việt còn `title.en` dùng `english`, không nên gộp chúng vào cùng một `combined_fields` query. Hãy chọn nhóm field theo locale hoặc dùng một query phù hợp với analyzer khác nhau.

### 5.2. Không đưa keyword, số hoặc ngày vào fields

Ví dụ không hợp lệ về ý nghĩa:

```json
{
  "combined_fields": {
    "query": "database 2026",
    "fields": ["title", "category", "published_at"]
  }
}
```

Nếu `category` là `keyword` và `published_at` là `date`, chúng không thuộc nhóm field mà `combined_fields` hỗ trợ. Hãy kết hợp truy vấn:

- `combined_fields` cho các field văn bản.
- `term` hoặc `terms` cho category, trạng thái, mã.
- `range` cho ngày, số hoặc khoảng giá trị.

Ví dụ kết hợp full-text và filter:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        }
      ]
    }
  }
}
```

Điều này giữ vai trò rõ ràng: `combined_fields` tìm nội dung, còn filter áp dụng điều kiện cấu trúc và không đóng góp relevance score như clause trong `must`.

## 6. Điều khiển số term phải khớp

### 6.1. operator

`operator` quyết định cách diễn giải các term trong query:

| Giá trị | Ý nghĩa |
| --- | --- |
| `or` (mặc định) | Chỉ cần một term xuất hiện trong nhóm field. |
| `and` | Tất cả term phải xuất hiện, mỗi term có thể ở field khác nhau. |

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

Document cần có cả `distributed`, `database` và `systems` ở đâu đó trong ba field. Không yêu cầu cả ba cùng nằm trong `title`.

### 6.2. minimum_should_match

Nếu query có nhiều term nhưng không muốn bắt buộc tất cả, dùng `minimum_should_match`:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed database systems search",
      "fields": ["title", "abstract", "body"],
      "minimum_should_match": 3
    }
  }
}
```

Trong ví dụ, document cần khớp ít nhất ba trong bốn term. Tham số này hữu ích khi query dài, có từ ít quan trọng hoặc người dùng thường nhập từ khóa rộng.

Có thể dùng dạng phần trăm như `75%` hoặc biểu thức nâng cao được Elasticsearch hỗ trợ. Hãy kiểm tra kết quả trên query có số term khác nhau vì cách làm tròn phần trăm có thể ảnh hưởng số term tối thiểu. Tránh dùng một tỷ lệ quá cao cho câu query ngắn, vì có thể khiến người dùng không nhận được kết quả.

`operator` và `minimum_should_match` cùng tác động lên điều kiện term-centric. Khi `operator: and` thì mọi term đã được yêu cầu; đặt `minimum_should_match` thấp hơn không nên được xem là cách nới lỏng AND. Nếu muốn một phần term là đủ, dùng `minimum_should_match` với logic OR phù hợp.

### 6.3. Stop words và zero_terms_query

Nếu search analyzer loại tất cả term trong query, ví dụ query chỉ chứa stop words, mặc định `zero_terms_query: "none"` trả về không document. Có thể đặt `"all"` để hành vi giống `match_all`, nhưng điều đó dễ làm một query rỗng trả về toàn bộ dữ liệu. Chỉ bật khi nghiệp vụ thực sự muốn hành vi này và đã có giới hạn phân trang/quyền truy cập phù hợp.

## 7. Relevance scoring và ý nghĩa field boost

`combined_fields` không chỉ hợp nhất điều kiện match. Nó còn kết hợp thống kê term và collection trên các field để tính điểm như thể các field thuộc một field tổng hợp. Cách tính dựa trên công thức đơn giản của **BM25F**.

### 7.1. BM25F theo trực giác

BM25F mở rộng ý tưởng BM25 sang nhiều field. Khi tính độ liên quan, hệ thống xem xét:

- Term xuất hiện bao nhiêu lần trong từng field.
- Term phổ biến hay hiếm trong tập document.
- Độ dài field và chuẩn hóa độ dài.
- Trọng số khác nhau giữa title, abstract và body.

Ví dụ một term xuất hiện trong `title` thường có giá trị tín hiệu khác với term xuất hiện nhiều lần trong `body`. `combined_fields` có thể kết hợp thống kê để tránh việc field ngắn và field dài được đánh giá hoàn toàn tách biệt.

Tuy nhiên, đây là cách tính **xấp xỉ** theo BM25F; điểm số không bảo đảm tuân theo hoàn hảo mô hình BM25F lý thuyết. Hãy đánh giá thứ hạng trên tập query thực tế thay vì xem `_score` là xác suất đúng.

### 7.2. Field boost

Có thể tăng trọng số field bằng ký hiệu `^`:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed consensus",
      "fields": ["title^2", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

Boost `title^2` làm term trong title đóng góp mạnh hơn vào field tổng hợp. Đây không phải phép nhân toàn bộ `_score` của một field riêng lẻ sau khi query chạy; boost được diễn giải trong mô hình kết hợp field.

**Giới hạn:** field boost trong `combined_fields` phải lớn hơn hoặc bằng `1.0`. Có thể dùng boost phân số nhưng vẫn phải từ `1.0` trở lên (ví dụ `1.2`). Nếu muốn giảm trọng số một field xuống dưới 1, hãy cân nhắc cấu trúc query `bool`/`should` phù hợp thay vì dùng boost nhỏ hơn 1 trong `combined_fields`.

Không đặt boost quá cao chỉ vì title có vẻ quan trọng. Hãy tạo tập truy vấn có nhãn, so sánh top-k, precision/recall hoặc nDCG trước và sau khi điều chỉnh.

### 7.3. Giới hạn clause

Số clause của `combined_fields` được tính theo **số field nhân với số term** trong query. Elasticsearch có giới hạn clause của Boolean query, mặc định `indices.query.bool.max_clause_count` thường là 4096. Một query dài kết hợp hàng trăm field có thể vượt giới hạn.

Không mở rộng wildcard field một cách vô hạn. Chỉ tìm trong các field có ý nghĩa, tránh query trên toàn bộ mapping hoặc field phát sinh động không kiểm soát.

## 8. Thực hành: tìm term trải trên title, abstract và body

Bài lab sử dụng index riêng `lab_combined_fields_005`. Chạy riêng request `HEAD` ở bước 1 trước. Chỉ chạy request `PUT` nếu `HEAD` xác nhận index chưa tồn tại; nếu tên đã được sử dụng bởi người khác, chọn tên khác và thay nhất quán mọi request. Các lệnh tạo/xóa chỉ chạy trong môi trường học tập.

### Bước 1 — Tạo mapping

```http
HEAD /lab_combined_fields_005

PUT /lab_combined_fields_005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "article_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "abstract": {
        "type": "text",
        "analyzer": "standard"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
```

Ba field văn bản cùng dùng analyzer `standard`, đáp ứng điều kiện search analyzer của `combined_fields`. `article_id` và `status` là keyword để định danh và lọc, không đưa chúng vào danh sách `fields`.

### Bước 2 — Ghi ba document

```http
PUT /lab_combined_fields_005/_doc/a?refresh=wait_for
{
  "article_id": "a",
  "status": "published",
  "title": "database",
  "abstract": "systems",
  "body": "Reliable storage for applications"
}

PUT /lab_combined_fields_005/_doc/b?refresh=wait_for
{
  "article_id": "b",
  "status": "published",
  "title": "database systems",
  "abstract": "query planning",
  "body": "Storage engines for modern applications"
}

PUT /lab_combined_fields_005/_doc/c?refresh=wait_for
{
  "article_id": "c",
  "status": "draft",
  "title": "distributed systems",
  "abstract": "database engines",
  "body": "Consensus and replication"
}
```

Document A và C cố ý chia hai term qua hai field. Document B có cả hai term trong cùng `title`.

### Bước 3 — Chạy combined_fields với AND

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  },
  "sort": [
    { "article_id": "asc" }
  ]
}
```

Kỳ vọng cả ba document A, B và C đều được trả về:

- A: `database` trong title, `systems` trong abstract.
- B: cả hai term trong title.
- C: `systems` trong title, `database` trong abstract.

Thứ tự `_score` có thể khác nhau theo thống kê và độ dài field; điều quan trọng ở bước này là cả ba thỏa điều kiện match.

### Bước 4 — So sánh với best_fields

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "best_fields",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  },
  "sort": [
    { "article_id": "asc" }
  ]
}
```

Kỳ vọng chỉ document B match vì một field phải chứa đủ cả hai term. A và C có term phân tán qua các field nên không thỏa AND theo từng field.

### Bước 5 — Dùng OR và minimum_should_match

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems replication",
      "fields": ["title", "abstract", "body"],
      "operator": "or",
      "minimum_should_match": 2
    }
  }
}
```

Document phải khớp ít nhất hai trong ba term ở bất kỳ field nào. Dựa trên ba document mẫu:

- A có `database` và `systems`.
- B có `database` và `systems`.
- C có `database`, `systems` và `replication`.

Do đó cả ba có thể match. Thử thay `minimum_should_match` thành `3` để quan sát chỉ document có đủ cả ba term được giữ lại.

### Bước 6 — Thêm boost cho title và filter trạng thái

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title^2", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "explain": true
}
```

Filter loại document C vì trạng thái là `draft`. Boost title ảnh hưởng cách tính điểm; `explain: true` giúp xem lý do tính `_score`, nhưng tạo response lớn hơn và không nên bật thường xuyên trên truy vấn production.

### Bước 7 — Kiểm tra mapping và dọn lab

```http
GET /lab_combined_fields_005/_mapping
GET /lab_combined_fields_005/_count
```

Khi đã xác nhận index chỉ chứa dữ liệu bài thực hành và không còn cần sử dụng:

```http
DELETE /lab_combined_fields_005
```

Lệnh này xóa toàn bộ index lab. Không dùng wildcard, không xóa index ứng dụng và không xóa data directory/Docker volume để dọn bài thử.

## 9. Phrase search và kết hợp điều kiện nâng cao

### 9.1. Tìm cụm từ trong một field

`combined_fields` yêu cầu các term có thể phân bố trên nhiều field, nhưng không tạo một chuỗi vị trí token vật lý để phrase query chạy qua ranh giới field. Nếu người dùng cần cụm từ `database systems` theo đúng thứ tự trong `title` hoặc `abstract`, dùng `multi_match` kiểu `phrase`:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "phrase",
      "fields": ["title^3", "abstract", "body"]
    }
  }
}
```

Mỗi field được kiểm tra cụm từ riêng. Nếu term đầu ở `title` và term sau ở `abstract`, query phrase này không coi chúng là một cụm từ liên tục.

Có thể kết hợp `combined_fields` trong `must` và phrase query trong `should` để vừa yêu cầu các term, vừa ưu tiên cụm từ xuất hiện nguyên vẹn:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "should": [
        {
          "multi_match": {
            "query": "database systems",
            "type": "phrase",
            "fields": ["title^3", "abstract^2", "body"]
          }
        }
      ]
    }
  }
}
```

Trong cấu trúc có `must`, `should` mặc định chỉ đóng góp điểm nếu không đặt `minimum_should_match` cho bool ở mức tương ứng. Vì vậy, phrase là tín hiệu ưu tiên; nó không loại document chỉ match term phân tán. Nếu muốn phrase là điều kiện bắt buộc, đưa phrase vào `must` hoặc đặt điều kiện `minimum_should_match` thích hợp.

### 9.2. Kết hợp exact filter, range và full-text

Không đưa keyword, numeric hoặc date vào `combined_fields`. Dùng `bool` để kết hợp:

- `must`: nội dung văn bản cần match và đóng góp điểm.
- `filter`: category, trạng thái, ngày, quyền truy cập; không cần tính điểm.
- `should`: tín hiệu tăng điểm hoặc lựa chọn thay thế.
- `must_not`: loại nội dung không được trả về.

Ví dụ:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "distributed database",
            "fields": ["title^2", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "term": { "category": "engineering" } },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        }
      ],
      "must_not": [
        { "term": { "visibility": "private" } }
      ]
    }
  }
}
```

## 10. Giới hạn và lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Lỗi khi query nhiều field | Có field không phải `text` | Chỉ đưa text field vào `fields`; chuyển keyword/date/number sang filter riêng. |
| Lỗi analyzer không tương thích | Các field không có cùng search analyzer | Tách query theo nhóm analyzer hoặc thiết kế mapping thống nhất nếu nội dung cùng ngôn ngữ. |
| Query không trả kết quả dù mỗi từ có ở đâu đó | Đã dùng `best_fields` với `operator: and` | Dùng `combined_fields` hoặc `cross_fields` nếu mục tiêu là term-centric. |
| Kết quả quá rộng | `operator: or` mặc định hoặc `minimum_should_match` quá thấp | Tăng yêu cầu term, thử AND hoặc tỷ lệ minimum phù hợp. |
| Không có kết quả | Analyzer loại hết token | Kiểm tra analyzer/stop words; xem xét `zero_terms_query`, tránh đặt `all` thiếu kiểm soát. |
| Điểm số bất ngờ | Field length, term statistics hoặc boost | Dùng `explain`, so tập truy vấn có nhãn và điều chỉnh boost. |
| Query quá nhiều field/term | Vượt giới hạn Boolean clause | Giảm field, giới hạn query length và tránh wildcard mapping rộng. |
| `combined_fields` báo lỗi similarity | Custom similarity hoặc similarity riêng field | Dùng BM25 mặc định theo yêu cầu query hoặc chọn kiểu query khác. |
| Cần phrase trải trên nhiều field | `combined_fields` không tạo vị trí liên tục qua field | Dùng phrase query trên từng field hoặc thiết kế field nội dung tổng hợp lúc ingest. |

### 10.1. Field boost nhỏ hơn 1

`combined_fields` yêu cầu field boost từ `1.0` trở lên. Một giá trị như `title^0.5` không hợp lệ cho query này. Nếu cần giảm ảnh hưởng của một field, có thể:

- Bỏ field ít quan trọng ra khỏi danh sách.
- Tách query thành nhiều clause `should` trong `bool` và đặt boost ở clause phù hợp.
- Xây dựng tập query đánh giá để xác định field nào thực sự cải thiện thứ hạng.

### 10.2. Custom similarity

`combined_fields` hiện chỉ hỗ trợ BM25 và không hỗ trợ per-field similarity. Nếu index cấu hình custom similarity hoặc field được gán similarity riêng, query có thể lỗi. Trước khi chọn `combined_fields`, kiểm tra similarity của các field và yêu cầu scoring trong index.

## 11. Tiêu chí lựa chọn trong hệ thống thực tế

| Tình huống | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Người dùng nhập một cụm từ, các term có thể nằm ở title/abstract/body | `combined_fields` | Term-centric; AND áp dụng trên nhóm field. |
| Cần một field đơn lẻ chứa phần lớn câu query | `best_fields` | Field-centric; ưu tiên field khớp tốt nhất. |
| Cùng văn bản được index bằng nhiều analyzer | `most_fields` | Có thể cộng tín hiệu từ các cách phân tích khác nhau. |
| Tìm tên người từ first_name và last_name có cùng analyzer | `cross_fields` hoặc `combined_fields` | Cả hai term-centric; so sánh khả năng scoring và tính năng cần dùng. |
| Các field có search analyzer khác nhau | `multi_match` phù hợp hoặc query riêng theo nhóm analyzer | `combined_fields` yêu cầu cùng search analyzer. |
| Cần match cả văn bản và mã/category | `bool` kết hợp `combined_fields` với term/filter | `combined_fields` chỉ nhận text field. |
| Cần cụm từ chính xác | `match_phrase` hoặc `multi_match` kiểu `phrase` | Phrase được đánh giá trong từng field. |

Một quy trình chọn query hợp lý:

1. Xác định người dùng muốn mỗi từ xuất hiện ở bất kỳ field nào hay cần một field đơn lẻ chứa cụm từ.
2. Kiểm tra mapping và search analyzer của các field.
3. Dùng ba document thử nghiệm có term phân tán giữa các field để phân biệt term-centric và field-centric.
4. So sánh `combined_fields`, `best_fields` và `cross_fields` trên cùng tập truy vấn.
5. Đo precision@k, recall, nDCG/MRR hoặc chỉ số phù hợp với sản phẩm.
6. Kiểm tra score, query latency, số field và số term; tránh tăng field chỉ để làm query phức tạp hơn.

## 12. Bài tập củng cố

1. **Dự đoán match:** tạo ba field `title`, `abstract`, `body`; đặt term `distributed` ở title, `database` ở abstract, `systems` ở body. So sánh `combined_fields` AND với `best_fields` AND.
2. **Điều chỉnh recall:** dùng query bốn term, thử `operator: or`, `operator: and`, `minimum_should_match: 2` và `75%`. Ghi lại số document và giải thích khác biệt.
3. **Field boost:** so sánh `title^1`, `title^2` và `title^4`; xem `_score` và top-k thay đổi ra sao. Vì sao boost không phải xác suất liên quan?
4. **Analyzer mismatch:** tạo một field có `search_analyzer` khác nhóm còn lại. Thử `combined_fields`, ghi lỗi và đề xuất tách query theo analyzer.
5. **Phrase:** đặt `database` ở title và `systems` ở abstract. So sánh `combined_fields` với `multi_match` kiểu `phrase`; vì sao query phrase không match chỉ vì hai từ cùng xuất hiện ở document?
6. **Similarity:** kiểm tra mapping có custom similarity, mô tả vì sao `combined_fields` yêu cầu BM25 và chọn phương án khác nếu scoring tùy chỉnh là bắt buộc.
7. **Thiết kế production:** với index bài viết có title, subtitle, summary, body, tags và published_at, phân loại field nào vào `combined_fields`, field nào dùng filter/phrase query và field nào cần multi-field.

**Tiêu chí hoàn thành:** người học giải thích được term-centric matching, dự đoán chính xác khác biệt với `best_fields`, chọn đúng analyzer-compatible text fields, điều khiển `operator`/`minimum_should_match`, hiểu BM25F/boost và biết kết hợp query này với phrase/filter mà không đưa field sai kiểu vào danh sách.

## 13. Tài liệu tham khảo chính thức

- [Elastic — Combined fields query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-combined-fields-query)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Full text queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/full-text-queries)
- [Elastic — Text field mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Elastic — Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)

Các điều kiện về field type, analyzer, similarity, clause limit và hành vi tính điểm cần được đối chiếu với **phiên bản Elasticsearch đang chạy**. Hãy kiểm thử query trên dữ liệu đại diện trước khi áp dụng boost hoặc thay đổi cách tìm kiếm trong production.
