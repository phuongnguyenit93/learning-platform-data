# Explain API và diễn giải vì sao tài liệu đứng trước

## 1. Khi kết quả tìm kiếm có vẻ không đúng thứ tự

Một người dùng tìm `"elasticsearch scoring"` trong kho tài liệu kỹ thuật. Search trả về ba bài:

- Bài A có tiêu đề “Elasticsearch Scoring Explained” và phần thân tập trung vào BM25.
- Bài B có tiêu đề “Search Performance” nhưng chỉ nhắc scoring một lần trong phần nội dung.
- Bài C có tiêu đề “Elasticsearch” và lặp từ “scoring” nhiều lần trong một bài rất dài.

Người dùng kỳ vọng bài A đứng đầu. Nhưng nếu bài C hoặc B lại xuất hiện trước, đội phát triển cần trả lời được:

- Document có thật sự khớp query không?
- Term nào tạo ra điểm và term nào không khớp?
- Điểm đến từ field nào: title, summary hay body?
- Field boost có được áp dụng không?
- BM25 đánh giá term frequency, IDF và độ dài field ra sao?
- Một nhánh `bool.should`, phrase query hay `function_score` có làm thay đổi thứ hạng?
- Search đang sort theo `_score` hay theo một field nghiệp vụ khác?

**Explain API** giúp phân tích lý do một document khớp query và cách Elasticsearch tính điểm cho document đó. Đây là công cụ chẩn đoán relevance, đặc biệt hữu ích khi điều chỉnh BM25, multi-field search, boost và ranking.

Bài thuộc chương **Điểm và xếp hạng** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module này hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search, shard, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Explain API cho một document với `explain: true` trên Search API.
2. Đọc cấu trúc `matched`, `value`, `description` và `details`.
3. Diễn giải các thành phần BM25 như term frequency, IDF, field length và boost.
4. Tìm ra clause hoặc field khiến một document được xếp cao hơn.
5. Phân biệt score từ `must`/`should` với điều kiện lọc trong `filter`.
6. Nhận biết khi sort, shard statistics, analyzer hoặc function score làm thay đổi thứ hạng.
7. Dùng `_explain`, Profile API và các bước kiểm tra có hệ thống.
8. Tích hợp chẩn đoán relevance vào công cụ nội bộ bằng Java/Spring.

## 2. Explain API trả lời câu hỏi gì?

Explain API trả lời câu hỏi:

**“Nếu chạy query này trên document có ID đã biết, Elasticsearch có match không và vì sao nó có score như vậy?”**

Request có ba thành phần: index hoặc target chứa document, document ID cần kiểm tra và Query DSL muốn giải thích.

```http
GET /<index>/_explain/<document-id>
{
  "query": {
    "match": {
      "title": "elasticsearch scoring"
    }
  }
}
```

Response thường có:

- `matched`: document có khớp query hay không.
- `explanation.value`: giá trị score được tính.
- `explanation.description`: mô tả phép tính ở nút hiện tại.
- `explanation.details`: các thành phần con tạo nên phép tính.

`details` là một cây giải thích. Một nút có thể chứa các nút con cho từng term, field, boost, similarity hoặc query clause.

### 2.1. Explain không phải công cụ xếp hạng toàn bộ index

Explain API giải thích **một document tại một thời điểm**. Nó không tự trả về danh sách các document đứng trước hoặc sau document đó, không thay thế Search API và không giải thích đầy đủ mọi quyết định của UI.

Muốn so sánh hai document:

1. Chạy cùng một query trên Search API để quan sát thứ tự và `_score`.
2. Gọi Explain API cho document A.
3. Gọi Explain API cho document B.
4. So sánh các nhánh explanation và xác định tín hiệu tạo chênh lệch.

Nếu cần explanation cho nhiều hit trong một lần search, dùng `explain: true` trên Search API. Tính năng này làm response lớn hơn và tăng chi phí; chỉ bật cho tập kết quả nhỏ trong quá trình điều tra.

### 2.2. Explain không trả lời mọi nguyên nhân của thứ tự hiển thị

Document có score cao hơn chưa chắc xuất hiện trước nếu Search request sắp xếp theo field khác. Thứ tự còn có thể chịu ảnh hưởng của:

- `sort` theo giá, thời gian, popularity hoặc field khác.
- `search_after`, PIT và quy tắc phân trang.
- Collapse hoặc các bước xử lý kết quả ở ứng dụng.
- Rescore hoặc tầng reranking riêng.
- Filter, alias, routing và target index.

Vì vậy, hãy xem Explain cùng request Search thực tế. Không kết luận thứ hạng chỉ từ một con số score.

## 3. Hai cách sử dụng Explain

### 3.1. Explain API cho một document

```http
GET /articles/_explain/a-1001
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Có thể dùng `POST` thay cho `GET` khi client hoặc proxy không xử lý GET body tốt:

```http
POST /articles/_explain/a-1001
{
  "query": {
    "match": {
      "title": "elasticsearch scoring"
    }
  }
}
```

Hai request là hai ví dụ riêng. Trong thực tế, phần `query` phải giống phần query của Search request mà bạn đang điều tra.

### 3.2. Explain trên Search API

```http
GET /articles/_search
{
  "size": 5,
  "explain": true,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Mỗi hit có thể chứa trường `_explanation` cùng score. Đây là cách thuận tiện để so sánh một nhóm nhỏ kết quả bằng cùng một request.

### 3.3. Khi nào dùng cách nào?

| Nhu cầu | Cách phù hợp |
|---|---|
| Kiểm tra một document cụ thể có match hay không | Explain API |
| Hiểu vì sao một document có score nhất định | Explain API |
| So sánh explanation của 3–5 hit trong cùng query | Search API với `explain: true` |
| Tìm query nào tốn thời gian thực thi | Profile API |
| Xem query được rewrite như thế nào | Validate Query API với `explain=true` |
| Đánh giá chất lượng ranking trên tập query có nhãn | Rank Evaluation API |

Các API này bổ sung cho nhau; chúng không cùng giải quyết một câu hỏi.

## 4. Chuẩn bị REST lab

Các lệnh trong bài chạy trên Kibana Dev Tools hoặc REST client của cluster thử nghiệm. Tạo index `explain-ranking-lab` riêng để tránh ảnh hưởng dữ liệu hiện có.

### Bước 1 — Tạo mapping

```http
PUT /explain-ranking-lab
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
    "properties": {
      "title": { "type": "text", "analyzer": "article_text" },
      "summary": { "type": "text", "analyzer": "article_text" },
      "body": { "type": "text", "analyzer": "article_text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "popularity": { "type": "integer" },
      "published_at": { "type": "date" }
    }
  }
}
```

Index một primary shard giúp lab dễ diễn giải thống kê BM25 hơn. `number_of_replicas: 0` chỉ dành cho cluster một node; production cần replica theo yêu cầu sẵn sàng.

### Bước 2 — Nạp document có mức độ liên quan khác nhau

```http
POST /explain-ranking-lab/_bulk?refresh=wait_for
{"index":{"_id":"a-1001"}}
{"title":"Elasticsearch scoring explained","summary":"Understand BM25 and relevance ranking","body":"This article explains term frequency, inverse document frequency, field length normalization and how Elasticsearch calculates scores.","category":"search","status":"published","popularity":90,"published_at":"2026-11-20T09:00:00Z"}
{"index":{"_id":"a-1002"}}
{"title":"Search performance tips","summary":"Improve query latency and cluster throughput","body":"Elasticsearch is mentioned as one tool in a broader discussion about performance. The article focuses on monitoring and infrastructure.","category":"operations","status":"published","popularity":95,"published_at":"2026-11-25T09:00:00Z"}
{"index":{"_id":"a-1003"}}
{"title":"Elasticsearch guide","summary":"A general introduction","body":"Elasticsearch scoring search relevance Elasticsearch scoring search relevance Elasticsearch scoring search relevance Elasticsearch search performance and query tuning.","category":"search","status":"published","popularity":70,"published_at":"2026-10-10T09:00:00Z"}
{"index":{"_id":"a-1004"}}
{"title":"Database backup strategies","summary":"Backup and recovery for relational databases","body":"Plan retention, snapshots, recovery tests and disaster recovery procedures.","category":"database","status":"published","popularity":80,"published_at":"2026-11-01T09:00:00Z"}
{"index":{"_id":"a-1005"}}
{"title":"Elasticsearch scoring explained","summary":"A duplicate title with a shorter body","body":"BM25 scoring.","category":"search","status":"draft","popularity":20,"published_at":"2026-11-28T09:00:00Z"}
```

Bulk body dùng NDJSON, không phải JSON array. Mỗi action và source nằm trên một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng phần tử `items`. `refresh=wait_for` giúp các document searchable trong lab.

### Bước 3 — Chạy truy vấn cơ sở

```http
GET /explain-ranking-lab/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Quan sát:

- Document nào khớp cả hai term?
- Document nào có title/summary phù hợp nhưng body ít khớp?
- Document nào lặp term nhiều lần?
- Document nào có body ngắn hoặc dài?

Không đặt trước thứ tự hoặc `_score` cố định. Điểm phụ thuộc analyzer, dữ liệu, thống kê field, shard và phiên bản.

## 5. Đọc response của Explain API

Gọi Explain cho document A:

```http
GET /explain-ranking-lab/_explain/a-1001
{
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Response có cấu trúc minh họa:

```json
{
  "_index": "explain-ranking-lab",
  "_id": "a-1001",
  "matched": true,
  "explanation": {
    "value": 1.23,
    "description": "sum of:",
    "details": [
      {
        "value": 0.61,
        "description": "weight(body:elasticsearch in ...), result of:",
        "details": []
      },
      {
        "value": 0.62,
        "description": "weight(body:scoring in ...), result of:",
        "details": []
      }
    ]
  }
}
```

Các số trong JSON chỉ minh họa hình dạng response. Không dùng các con số này để so sánh với cluster thực tế; nội dung `description` và độ sâu `details` thay đổi theo query, similarity và phiên bản Lucene/Elasticsearch.

### 5.1. `matched`

- `true`: document thỏa query.
- `false`: document tồn tại nhưng không thỏa query.

Nếu ID không tồn tại, Explain API trả lỗi document không tìm thấy thay vì một kết quả `matched: false`.

### 5.2. `explanation.value`

Đây là giá trị score được giải thích ở nút hiện tại. Ở nút gốc, nó thường tương ứng với score của document đối với query được gửi trong Explain request.

Score là giá trị phục vụ sắp hạng, không phải xác suất, phần trăm đúng hoặc mức độ liên quan tuyệt đối. Một document có score 8 không thể mặc định “liên quan gấp đôi” document có score 4.

### 5.3. `explanation.description`

Chuỗi mô tả phép tính ở nút đó. Ví dụ có thể cho biết tổng điểm của các clause, kết quả Boolean query, trọng số term trong field, phép tính BM25 hoặc boost/function score.

Không nên viết chương trình production phụ thuộc vào việc parse chính xác chuỗi description. Đây là thông tin phục vụ người đọc và có thể thay đổi theo phiên bản.

### 5.4. `explanation.details`

Đây là danh sách các thành phần con. Mỗi thành phần lại có thể có `value`, `description` và `details` riêng, tạo thành cây.

Hãy đọc từ gốc xuống lá:

1. Nút gốc nói tổng score được tạo như thế nào.
2. Nút con cho biết clause hoặc field nào đóng góp.
3. Nút sâu hơn mô tả BM25, term frequency, IDF, norm hoặc boost.
4. So sánh các nhánh để tìm tín hiệu khiến document này cao hơn document khác.

Không phải mọi query đều tạo cây có cùng cấu trúc. Một `match`, `multi_match`, `bool`, `function_score` hoặc query có synonym có thể tạo các dạng explanation khác nhau.

## 6. Diễn giải BM25 trong explanation

Với full-text query trên field `text`, BM25 thường là similarity mặc định. Explain có thể cho thấy các thành phần tương ứng với term frequency trong document, inverse document frequency, độ dài field, tham số BM25 và boost.

Một dạng công thức BM25 cho term \(t\) và document \(d\):

\[
score(t,d)=IDF(t)\cdot
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

Trong đó:

- \(f(t,d)\): số lần term xuất hiện trong field.
- \(IDF(t)\): độ hiếm của term trong tập document của field.
- \(dl\): độ dài field của document.
- \(avgdl\): độ dài trung bình field.
- \(k_1\): mức bão hòa của term frequency.
- \(b\): mức chuẩn hóa theo độ dài.

### 6.1. Term frequency

Nếu một document lặp term query nhiều lần, TF có thể tăng điểm. Nhưng BM25 dùng saturation, nên lần lặp tiếp theo đóng góp ít dần. Explain giúp xem term frequency có thực sự là nguyên nhân document được xếp cao hay không.

Nếu document C lặp `elasticsearch scoring` rất nhiều lần nhưng vẫn đứng sau document A, hãy kiểm tra:

- A có khớp thêm term khác hoặc khớp ở field được boost không?
- C có field dài hơn đáng kể và bị length normalization không?
- Query có `minimum_should_match`, phrase hoặc các điều kiện Boolean khác không?
- A có được boost qua `function_score` hoặc query clause khác không?

### 6.2. Inverse document frequency

IDF thường cao hơn với term hiếm. Một từ như `elasticsearch` có thể xuất hiện ở nhiều tài liệu kỹ thuật, trong khi một cụm chuyên biệt chỉ xuất hiện trong một số ít document.

Explain có thể cho thấy thành phần IDF. Khi một term hiếm kéo document lên cao, hãy kiểm tra term đó có thực sự mang ý nghĩa phân biệt hay chỉ là một mã/chuỗi ngẫu nhiên.

### 6.3. Field length normalization

BM25 điều chỉnh TF dựa trên độ dài field. Hai document cùng có term xuất hiện 3 lần nhưng document A có body 40 token, còn document B có body 2.000 token, thì 3 lần xuất hiện trong body ngắn có thể là tín hiệu nổi bật hơn. Explain có thể thể hiện các giá trị liên quan đến field length và norm; cách mô tả chính xác phụ thuộc Lucene version.

### 6.4. Boost

Boost có thể được đưa vào từ field boost như `title^4`, query boost trong một clause, hoặc boost của Boolean/dis_max/function score.

Nếu explanation có nhánh cho biết boost được áp dụng, hãy xác định nó thuộc field hay query clause nào. Không suy ra score cuối cùng bằng cách nhân score hiển thị với một hệ số duy nhất nếu query có nhiều tầng kết hợp.

## 7. Vì sao document A đứng trước document B?

Hãy chạy cùng query trên Search API để biết thứ tự thực tế:

```http
GET /explain-ranking-lab/_search
{
  "size": 10,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Giả sử kết quả cho thấy A đứng trước B. Điều tra:

```http
GET /explain-ranking-lab/_explain/a-1001
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}

GET /explain-ranking-lab/_explain/a-1002
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

So sánh cây explanation:

| Thành phần | Câu hỏi cần đặt ra |
|---|---|
| Field match | A khớp title trong khi B chỉ khớp body? |
| Field boost | A có đóng góp từ `title^4` hoặc `summary^2`? |
| Term frequency | Một document có term lặp nhiều hơn? |
| IDF | Term nào hiếm và đóng góp mạnh? |
| Field length | Body dài có bị chuẩn hóa nhiều hơn? |
| Boolean logic | Có clause bắt buộc hoặc tùy chọn nào chỉ A khớp? |
| Function score | Popularity/freshness có thay đổi điểm cuối? |

Không nên dừng ở kết luận “A có score cao hơn”. Mục tiêu là tìm **nguyên nhân có thể điều chỉnh** và kiểm tra xem nguyên nhân đó có phù hợp ý định tìm kiếm hay không.

## 8. Đọc explanation của Boolean query

Một query thực tế thường dùng `bool`:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "body": "elasticsearch scoring"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "elasticsearch scoring",
              "boost": 3
            }
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "category": "deprecated"
          }
        }
      ]
    }
  }
}
```

### 8.1. `must`

Document phải khớp clause. Các query scoring trong `must` đóng góp vào `_score`. Explain có thể hiển thị các thành phần score của từng clause.

### 8.2. `should`

Clause `should` thường là tín hiệu bổ sung. Khi `bool` đã có `must` hoặc `filter`, `should` mặc định không bắt buộc phải khớp. Nó có thể tăng score cho document khớp.

Nếu nghiệp vụ yêu cầu ít nhất một `should` phải khớp, dùng `minimum_should_match`. Khi đọc explanation, hãy kiểm tra clause đó đang chỉ boost hay thực sự ảnh hưởng điều kiện match.

### 8.3. `filter`

Filter quyết định document có được giữ lại hay không nhưng không đóng góp relevance score. Ví dụ `status=published`, `active=true`, tenant hoặc khoảng giá thường thuộc filter context.

Nếu một document bị loại bởi filter, nó không trở thành kết quả chỉ vì có BM25 cao. Explain cho một document không match có thể giúp xác định query không thỏa điều kiện; cần đọc `matched` và phần explanation tương ứng.

### 8.4. `must_not`

Loại document khớp clause. Nó không được dùng để cộng điểm relevance. Khi document không xuất hiện, kiểm tra cả `must_not` thay vì chỉ xem các nhánh full-text.

## 9. Diễn giải multi-field query và field boost

Với query:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "type": "best_fields",
      "fields": [
        "title^5",
        "summary^2",
        "body"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

hãy kiểm tra field nào có điểm cao nhất, field nào được boost, các field phụ có đóng góp qua `tie_breaker` không và query có khớp ở nhiều field hay chỉ một field.

### 9.1. `best_fields`

`best_fields` ưu tiên field có score cao nhất; `tie_breaker` cho phép các field còn lại đóng góp thêm. Nếu title khớp tốt, nó có thể quyết định điểm chính.

### 9.2. `most_fields`

`most_fields` kết hợp điểm từ nhiều field. Nếu các field là các biểu diễn gần trùng nhau, có thể có hiện tượng cùng một tín hiệu được tính nhiều lần. Explain giúp xác định field nào đang đóng góp.

### 9.3. `cross_fields`

`cross_fields` phù hợp khi nhiều field là các phần của cùng một thuộc tính logic, thường cần analyzer tương thích. Ví dụ first name và last name có thể cùng tạo thành tên người. Không nên mặc định dùng cross_fields cho title và body dài có vai trò khác nhau.

### 9.4. Cẩn thận khi thay đổi query type

Khi chuyển từ `best_fields` sang `most_fields` hoặc `cross_fields`, cấu trúc cây explanation và cách kết hợp điểm có thể thay đổi. Hãy so sánh tập document match, thứ tự top-k, điểm/các nhánh explanation và độ trễ query.

## 10. Explain với exact match, phrase và synonym

Không phải mọi clause đều dùng BM25 giống full-text.

### 10.1. Exact keyword match

```http
GET /products/_explain/p-1001
{
  "query": {
    "term": {
      "sku": {
        "value": "KB-1001",
        "boost": 10
      }
    }
  }
}
```

`term` trên `keyword` là exact matching. Explain giúp xác nhận clause có match và boost có tham gia. Không diễn giải nó như full-text BM25 trên một field `text`.

### 10.2. Phrase query

```http
GET /articles/_explain/a-1001
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "elasticsearch scoring",
        "slop": 0,
        "boost": 3
      }
    }
  }
}
```

Phrase query quan tâm thứ tự và vị trí token. Nếu phrase không match, kiểm tra analyzer, token positions, stop words và synonym graph. Explain có thể cho biết document không match, nhưng `_analyze` thường là bước bổ sung để xem query và source đã biến thành token nào.

### 10.3. Synonym graph

Khi search analyzer dùng `synonym_graph`, query có thể được mở rộng thành nhiều đường đi token. Explain sẽ phản ánh query đã được xây dựng từ analyzer và có thể có nhiều nhánh term/phrase. Đừng cố đọc một chuỗi description duy nhất để suy ra toàn bộ synonym rule; hãy kiểm tra `_analyze` trước, sau đó đối chiếu cây explanation.

## 11. Explain khi dùng function_score

Giả sử hệ thống cần kết hợp relevance văn bản với popularity:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "body": "elasticsearch scoring"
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

Khi dùng Explain API với cùng query, cây giải thích có thể cho biết score query gốc, giá trị từ `field_value_factor`, kết quả biến đổi như `log1p` và cách kết hợp theo `score_mode`/`boost_mode`.

Nếu document phổ biến đứng trước dù text relevance thấp hơn, hãy kiểm tra nhánh popularity có đóng góp quá lớn hay không.

### 11.1. Phân biệt `score_mode` và `boost_mode`

- `score_mode`: kết hợp nhiều function score nếu có nhiều function.
- `boost_mode`: kết hợp score từ function với score của query gốc.

Các mode như `sum`, `multiply`, `avg`, `max`, `min` hoặc `replace` tạo hành vi khác nhau. Explain giúp nhìn thấy thành phần, nhưng cần hiểu cấu hình request để giải thích phép kết hợp.

### 11.2. Script score và decay

`script_score` và các decay function có thể đưa tín hiệu nghiệp vụ vào score. Chúng cũng làm explanation phức tạp hơn và có thể tăng chi phí CPU. Chỉ dùng khi tín hiệu có giá trị rõ ràng, giới hạn phạm vi document và đo hiệu năng.

Không nên cho client truyền Painless script tùy ý. Script nên do service sở hữu, được review và kiểm thử.

## 12. Sort có thể làm thứ tự khác với score

Giả sử Search request:

```http
GET /explain-ranking-lab/_search
{
  "sort": [
    { "popularity": "desc" }
  ],
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Kết quả được sắp theo popularity, không phải theo `_score` làm tiêu chí chính. Khi sort theo field, Elasticsearch không nhất thiết phải theo dõi score nếu request không yêu cầu; có thể dùng `track_scores: true` nếu cần score trong hit, nhưng nó **không thay đổi thứ tự sort**.

Nếu muốn relevance trước, popularity chỉ phá hòa:

```http
GET /explain-ranking-lab/_search
{
  "track_scores": true,
  "sort": [
    { "_score": "desc" },
    { "popularity": "desc" }
  ],
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Khi người dùng báo “document có điểm thấp nhưng vẫn đứng trước”, kiểm tra `sort` trước khi chỉnh BM25. Có thể thứ tự hiển thị đang được quyết định bởi field sort chứ không phải relevance.

## 13. Analyzer và mapping: nguồn gốc của nhiều bất ngờ

Explain chỉ giải thích query đã được phân tích và thực thi. Nếu token đầu vào không như mong đợi, cần kiểm tra analyzer.

### 13.1. Dùng `_analyze`

```http
POST /explain-ranking-lab/_analyze
{
  "field": "body",
  "text": "Elasticsearch scoring"
}
```

Kiểm tra query được tách thành token nào, chữ hoa/thường và dấu được xử lý ra sao, có stop word/stemming/synonym filter hay không và search analyzer có khác index analyzer không.

### 13.2. Kiểm tra mapping

```http
GET /explain-ranking-lab/_mapping

GET /explain-ranking-lab/_settings
```

Xác minh field đang query có đúng là `text` không, analyzer/search analyzer có đúng tên không, similarity nào được gán, norms có bị tắt không và field boost có áp dụng lên đúng field không.

### 13.3. Khi cần Term Vectors

```http
GET /explain-ranking-lab/_termvectors/a-1001
{
  "fields": ["body"],
  "term_statistics": true,
  "field_statistics": true,
  "positions": true,
  "offsets": true
}
```

Term Vectors giúp quan sát token, tần suất trong document và một số thống kê term/field. Đây là công cụ bổ trợ, không thay thế Explain. Thống kê trả về có thể theo shard chứa document và không phải lúc nào cũng đại diện thống kê toàn cluster.

## 14. Shard statistics và sự khác biệt giữa Explain với Search

Trong distributed search, score có thể chịu ảnh hưởng của thống kê term trên shard. Với `query_then_fetch`, mỗi shard thường tính điểm dựa trên thống kê cục bộ. Nếu phân bố document giữa các shard lệch, IDF có thể khác nhau.

### 14.1. Khi nào điều này đáng chú ý?

- Index có nhiều shard nhỏ.
- Một term phổ biến trên shard này nhưng hiếm trên shard khác.
- Custom routing tạo phân bố tenant hoặc loại document không đồng đều.
- Search chạy qua nhiều index có corpus khác nhau.

### 14.2. Thử `dfs_query_then_fetch`

```http
GET /explain-ranking-lab/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

DFS thu thập thống kê term từ các shard liên quan trước khi tính score, có thể làm điểm nhất quán hơn khi thống kê cục bộ lệch. Nó thêm một lượt trao đổi và có thể tăng latency.

Khi điều tra một document, Explain API và Search request cần được so sánh trong cùng điều kiện target, routing và search type. Nếu Search đang dùng DFS còn Explain chạy theo ngữ cảnh shard thông thường, đừng mặc định mọi giá trị score phải giống tuyệt đối.

### 14.3. Không so sánh `_score` như thang đo toàn cục

Score phụ thuộc query và term đã phân tích, index/shard/thống kê corpus, similarity/mapping/analyzer, boost/Boolean và function score/rescore.

Vì vậy, không nên đặt ngưỡng như `_score > 5` để khẳng định một kết quả “chắc chắn liên quan” trên mọi query/index. Nếu cần ngưỡng nghiệp vụ, phải hiệu chuẩn theo tập query và use case cụ thể.

## 15. Explain, Profile và Validate Query khác nhau thế nào?

| Công cụ | Câu hỏi chính | Không dùng để |
|---|---|---|
| Explain API | Vì sao document này match và có score này? | Đo chính xác thời gian thực thi query toàn cluster. |
| Search `explain: true` | Vì sao từng hit trong search response có score như vậy? | Bật mặc định cho mọi request production. |
| Profile API | Query chạy qua các thành phần nào và tốn thời gian ở đâu? | Thay thế giải thích relevance. |
| Validate Query API | Query có hợp lệ và được rewrite như thế nào? | Giải thích score của một document cụ thể. |
| Rank Evaluation API | Thay đổi query có cải thiện ranking trên tập nhãn không? | Thay thế phân tích từng document trong một lỗi cụ thể. |

### 15.1. Profile API

```http
GET /explain-ranking-lab/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"]
    }
  }
}
```

Profile trả chi tiết thời gian thực thi query trên shard. Nó hữu ích khi search chậm, nhưng profiling thêm overhead và tạo response lớn. Dùng trong môi trường điều tra hoặc với một số request đại diện.

### 15.2. Validate Query API

```http
GET /explain-ranking-lab/_validate/query?explain=true
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"]
    }
  }
}
```

Validate giúp xác định query có hợp lệ và xem query rewrite. Nó không cho biết document cụ thể nào đứng trước.

### 15.3. Rank Evaluation API

Khi thay đổi boost hoặc query type, cần đánh giá trên tập query có relevance labels. Rank Eval giúp tính các metric như DCG/NDCG hoặc precision/recall tùy cấu hình metric. Explain dùng để hiểu một trường hợp; Rank Eval dùng để đánh giá thay đổi trên một tập trường hợp.

## 16. Quy trình điều tra “vì sao tài liệu đứng trước”

Khi nhận báo cáo ranking bất thường, đi theo thứ tự:

1. **Chụp lại Search request thực tế:** query, target, routing, sort, search type, rescore, collapse và pagination.
2. **Xác nhận tập kết quả:** kiểm tra document có thật sự match và thứ tự được quyết định bởi `_score` hay field sort.
3. **Chạy Explain cho document đứng trước:** xem clause, field và thành phần score.
4. **Chạy Explain cho document đứng sau:** dùng cùng query và cùng điều kiện target/routing.
5. **Kiểm tra analyzer:** `_analyze` query và mapping field.
6. **Kiểm tra BM25:** TF, IDF, norms, độ dài field và similarity.
7. **Kiểm tra Boolean:** `must`, `should`, `filter`, `must_not`, `minimum_should_match`.
8. **Kiểm tra boost/function score:** field boost, query boost, popularity, freshness hoặc script score.
9. **Kiểm tra shard statistics:** cân nhắc `dfs_query_then_fetch` nếu có dấu hiệu thống kê lệch.
10. **Đề xuất thay đổi nhỏ:** chỉ thay một biến mỗi lần, ví dụ boost title hoặc điều kiện should.
11. **Đánh giá lại:** chạy query set, Rank Eval và benchmark latency.
12. **Ghi lại nguyên nhân:** lưu request, document IDs, explanation và thay đổi đã thử để tái hiện.

### Bảng ghi nhận chẩn đoán

| Trường | Nội dung cần lưu |
|---|---|
| Query ID | Tên truy vấn hoặc request correlation ID |
| Query DSL | Body search đã chuẩn hóa |
| Target | Index/alias và routing |
| Document A/B | `_index`, `_id`, score và thứ tự |
| Match status | `matched` true/false |
| Main explanation | Các nhánh đóng góp lớn |
| Analyzer | Token của query và field |
| Sort | `_score` hay field khác |
| Root cause | Field boost, TF, IDF, norms, filter, function score... |
| Change | Thay đổi query/mapping/similarity |
| Evaluation | Metric relevance và latency trước/sau |

## 17. Tích hợp Java API Client

### 17.1. Explain một document

Ví dụ dùng Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ExplainResponse;
import java.io.IOException;

public class SearchDiagnostics {
    private final ElasticsearchClient client;

    public SearchDiagnostics(ElasticsearchClient client) {
        this.client = client;
    }

    public void explainArticle(String articleId) throws IOException {
        ExplainResponse<Article> response = client.explain(e -> e
            .index("explain-ranking-lab")
            .id(articleId)
            .query(q -> q.match(m -> m
                .field("body")
                .query("elasticsearch scoring")
            ))
        , Article.class);

        System.out.println("matched=" + response.matched());
        if (response.matched() && response.explanation() != null) {
            System.out.println("score=" + response.explanation().value());
            System.out.println("reason=" + response.explanation().description());
        }
    }
}
```

Ví dụ minh họa typed client. Tên builder hoặc kiểu response có thể thay đổi theo phiên bản Java API Client; cần dùng đúng dependency tương thích với Elasticsearch server của dự án.

### 17.2. Search với explain

```java
var response = client.search(s -> s
        .index("explain-ranking-lab")
        .size(5)
        .explain(true)
        .query(q -> q.match(m -> m
            .field("body")
            .query("elasticsearch scoring")
        )),
    Article.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id() + " score=" + hit.score());
    System.out.println(hit.explanation());
});
```

Search với explain thích hợp cho công cụ debug nội bộ. Không nên bật cho mọi truy vấn công khai vì response có thể lớn và chứa thông tin chi tiết về ranking.

## 18. Spring Data Elasticsearch

Spring Data Elasticsearch có thể chạy search qua `ElasticsearchOperations` hoặc Java API Client. Khi cần Explain API chuyên biệt, có thể gọi Java API Client được cấu hình trong ứng dụng; abstraction repository không nhất thiết phơi bày mọi endpoint chẩn đoán của Elasticsearch.

Ví dụ service dùng Java API Client trong ứng dụng Spring:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ExplainResponse;
import org.springframework.stereotype.Service;
import java.io.IOException;

@Service
public class SearchExplainService {
    private final ElasticsearchClient client;

    public SearchExplainService(ElasticsearchClient client) {
        this.client = client;
    }

    public ExplainResponse<Article> explain(String index, String id)
            throws IOException {
        return client.explain(e -> e
            .index(index)
            .id(id)
            .query(q -> q.match(m -> m
                .field("body")
                .query("elasticsearch scoring")
            ))
        , Article.class);
    }
}
```

Trong production, không nên nhận `index`, field hoặc raw Query DSL tùy ý từ caller. Hãy whitelist các index được phép debug, giới hạn quyền và ghi audit. Explain có thể tiết lộ field, cấu trúc query và các tín hiệu ranking nội bộ.

## 19. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Explain trả `matched: false` | Document không thỏa query | Kiểm tra query, filter, `must_not` và analyzer. |
| Explain báo document không tồn tại | Sai index/ID hoặc thiếu routing | Xác minh `_index`, `_id` và custom routing. |
| Score Explain khác score Search | Query/target/routing/search type khác hoặc shard statistics khác | Dùng cùng query và cùng điều kiện; kiểm tra DFS và shard. |
| Document đứng đầu dù text ít liên quan | Sort field, function score hoặc boost khác | Kiểm tra Search request, sort và các nhánh score. |
| Field boost không có tác dụng như mong đợi | Query type, field mapping hoặc field không match | Dùng Explain và `_analyze`; xác nhận đúng field. |
| Một term không xuất hiện trong explanation | Analyzer loại/biến đổi term hoặc document không chứa token | Chạy `_analyze`, xem mapping và Term Vectors. |
| Explanation quá dài | Query nhiều field/clause hoặc synonym expansion lớn | Thu nhỏ query và số document cần debug. |
| Query chậm nhưng Explain không cho biết thời gian | Explain giải thích score, không profile hiệu năng | Dùng Profile API và metrics. |
| Profile chậm hơn bình thường | Profiling tạo overhead | Chỉ bật cho request điều tra, không bật đại trà. |
| Điểm dao động giữa shard | Term statistics cục bộ hoặc phân bố dữ liệu lệch | Kiểm tra routing/shards; thử DFS nếu có căn cứ. |
| `filter` không làm score tăng | Filter context không đóng góp score | Đặt tín hiệu cần boost trong scoring clause, giữ điều kiện bắt buộc trong filter. |
| `_score` không khớp thứ tự UI | UI sort theo field khác hoặc tự rerank | Kiểm tra sort và logic sau Elasticsearch. |

## 20. Checklist trước khi thay đổi ranking

**Request**

- Đã lưu đúng Search request thực tế chưa?
- Target có đúng index/alias không?
- Routing, search type và sort có giống production không?
- Có rescore, collapse hoặc logic reranking sau search không?

**Document**

- Đã xác nhận `_index` và `_id`?
- Explain có `matched: true`?
- Có chạy cùng query cho document đứng trước và document đứng sau?

**Scoring**

- Field nào đóng góp score?
- TF/IDF/norms có giải thích được chênh lệch?
- Boost, `should`, phrase và function score có đúng mục tiêu?
- Filter có đang bị hiểu nhầm là tín hiệu scoring?

**Mapping và phân tán**

- Analyzer có tạo đúng token?
- Similarity/norms đúng cấu hình?
- Shard statistics hoặc routing có tạo khác biệt?

**Thay đổi và đánh giá**

- Chỉ thay một biến trong mỗi thử nghiệm?
- Có query set và relevance labels?
- Đã so sánh Rank Eval và latency?
- Có ghi lại cấu hình cũ để rollback?

## 21. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Giải thích hai document

Trong `explain-ranking-lab`, chạy cùng query `elasticsearch scoring` cho `a-1001` và `a-1002`.

1. So sánh `matched`.
2. So sánh `explanation.value`.
3. Tìm nhánh term frequency và IDF.
4. Xác định field nào tạo phần lớn score.
5. Viết một đoạn giải thích vì sao document đứng trước.

### Bài tập 2 — Boost title

Chạy multi_match với `title^1`, sau đó `title^5`. Dùng Explain cho cùng document trước và sau. Ghi lại thay đổi score và thứ hạng top-k.

### Bài tập 3 — Filter hay should?

Tạo hai query:

- `active=true` trong `filter`.
- Một nhánh `should` có boost cho `active=true`.

So sánh tập hit và score. Giải thích vì sao điều kiện trạng thái thường phải là filter thay vì chỉ là boost.

### Bài tập 4 — Function score

Thêm `field_value_factor` theo popularity. Explain hai document có text relevance khác nhau và popularity khác nhau. Xác định lúc nào popularity lấn át BM25.

### Bài tập 5 — Sort và score

Chạy một query sort theo popularity, rồi chạy lại sort `_score` trước popularity. Giải thích vì sao thứ tự thay đổi dù query không đổi.

### Câu hỏi

1. Explain API khác `explain: true` trên Search API như thế nào?
2. `matched: false` khác lỗi document không tồn tại ra sao?
3. `explanation.value`, `description` và `details` thể hiện điều gì?
4. Vì sao không nên parse chuỗi description để tạo logic production?
5. BM25 đóng góp TF, IDF và field length vào score như thế nào?
6. Vì sao filter không làm tăng `_score`?
7. Khi nào `should` là tùy chọn và khi nào cần `minimum_should_match`?
8. Vì sao Explain không nhất thiết giải thích thứ tự hiển thị nếu có sort field?
9. Profile API khác Explain API ở mục đích nào?
10. Khi nào nên thử `dfs_query_then_fetch`?
11. Vì sao phải kiểm tra analyzer trước khi thay boost?
12. Vì sao Explain/Profile nên được giới hạn trong công cụ chẩn đoán nội bộ?

## 22. Tài liệu tham khảo chính thức

- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): giải thích việc một document có match query hay không và cách tính score.
- [Explain search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/explain-search-results): bật explanation trên các hit của Search API.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): phân tích thời gian thực thi query.
- [BM25 similarity](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity): `k1`, `b` và cấu hình similarity.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): cách tìm nhiều field và kết hợp score.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): `must`, `should`, `filter`, `must_not`.
- [Rank Evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval): đánh giá chất lượng ranking theo tập query và relevance labels.
- [Consistent scoring](https://www.elastic.co/docs/solutions/search/full-text/search-relevance/consistent-scoring): ảnh hưởng của thống kê shard và DFS.

**Ghi nhớ:** Explain API giúp trả lời vì sao một document khớp và nhận điểm như vậy. Hãy đọc cây `explanation` từ nút gốc xuống các term, field, boost và function; so sánh hai document bằng cùng một query; đồng thời kiểm tra analyzer, filter, sort và shard statistics. Explain giải thích relevance, Profile phân tích chi phí thực thi, còn Rank Evaluation đo chất lượng trên tập truy vấn có nhãn. Dùng đúng công cụ cho đúng câu hỏi sẽ giúp điều chỉnh ranking có căn cứ thay vì tăng boost theo cảm tính.
