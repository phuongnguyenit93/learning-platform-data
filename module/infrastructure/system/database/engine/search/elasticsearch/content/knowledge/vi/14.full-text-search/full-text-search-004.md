# Multi Match với `best_fields`, `most_fields` và `cross_fields` trong Elasticsearch

Một khách hàng tìm **“wireless noise cancelling headphones”**. Thông tin sản phẩm có thể nằm ở tiêu đề, mô tả và tên danh mục. Một khách hàng khác tìm **“Will Smith”**, trong khi document lưu `Will` ở trường `first_name` và `Smith` ở `last_name`. Cả hai đều là tìm kiếm nhiều từ trên nhiều trường, nhưng cách kết hợp kết quả phù hợp không giống nhau.

Elasticsearch cung cấp truy vấn **`multi_match`** để tìm một chuỗi trên nhiều trường. Ba kiểu thường gặp là **`best_fields`**, **`most_fields`** và **`cross_fields`**. Điểm khác biệt cốt lõi nằm ở cách chúng kết hợp điều kiện và điểm số:

- `best_fields` hỏi: *Trường nào khớp tốt nhất với truy vấn?*
- `most_fields` hỏi: *Có bao nhiêu biểu diễn/trường cùng khớp và tổng tín hiệu của chúng là bao nhiêu?*
- `cross_fields` hỏi: *Các từ trong truy vấn có thể phân bố trên nhiều trường như những phần của cùng một thực thể hay không?*

Bài học thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào lựa chọn đúng kiểu `multi_match`, hiểu cách tính điểm và đánh giá kết quả bằng dữ liệu thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `multi_match` và mối quan hệ của nó với `match` trên từng trường.
2. Phân biệt **field-centric** của `best_fields`/`most_fields` với **term-centric** của `cross_fields`.
3. Mô tả `best_fields` dùng logic gần với `dis_max` và tác động của `tie_breaker`.
4. Giải thích vì sao `most_fields` cộng tín hiệu từ nhiều field, phù hợp với multi-fields của cùng một nội dung.
5. Dùng `cross_fields` khi các từ của một tên hoặc thực thể được chia qua nhiều trường, với analyzer tương thích.
6. Hiểu tác động của `fields`, field boost, `operator`, `minimum_should_match` và analyzer.
7. Tránh những lỗi như dùng `best_fields` + `operator: and` cho các trường thành phần tên, hoặc dùng `most_fields` trên những trường mang ý nghĩa không tương đương.
8. Đo chất lượng tìm kiếm bằng tập query, expected hits, relevance, latency và `_explain`/Profile API.

## 2. `multi_match` là gì?

`multi_match` là một full-text query cho phép chạy cùng một nội dung tìm kiếm trên **nhiều trường**. Về khái niệm, truy vấn:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "fields": ["title", "description"]
    }
  }
}
```

có thể được hiểu như nhiều truy vấn `match` được tạo cho từng trường, sau đó kết hợp theo kiểu `type` đã chọn. Điều quan trọng là **cách kết hợp**: một kiểu ưu tiên trường tốt nhất, kiểu khác cộng điểm các biểu diễn, còn kiểu thứ ba cho phép từ khóa được phân bố giữa các trường.

### 2.1. Cấu trúc cơ bản

```json
{
  "query": {
    "multi_match": {
      "query": "nội dung tìm kiếm",
      "type": "best_fields",
      "fields": [
        "title^3",
        "description",
        "brand"
      ],
      "operator": "or"
    }
  }
}
```

| Thuộc tính | Vai trò |
|---|---|
| `query` | Chuỗi văn bản người dùng muốn tìm |
| `fields` | Danh sách trường được tìm; có thể gắn boost như `title^3` |
| `type` | Chọn chiến lược kết hợp, ví dụ `best_fields`, `most_fields` hoặc `cross_fields` |
| `operator` | Điều kiện OR/AND giữa các term theo ngữ nghĩa của kiểu query |
| `minimum_should_match` | Ngưỡng số/tỷ lệ term cần khớp, với phạm vi áp dụng phụ thuộc kiểu query |
| `tie_breaker` | Điều chỉnh mức đóng góp của các field ngoài field tốt nhất trong những kiểu dùng dis_max |
| `analyzer` | Có thể chỉ định analyzer dùng cho truy vấn thay vì chỉ dựa vào cấu hình field |
| `boost` | Tăng/giảm đóng góp điểm số của toàn query |

Không phải mọi thuộc tính đều có cùng ý nghĩa với mọi `type`. Đặc biệt, `operator` và `minimum_should_match` có thể tạo ra kết quả khác biệt lớn giữa kiểu field-centric và term-centric.

### 2.2. Field-centric và term-centric

Đây là cách phân biệt dễ nhớ nhất:

**Field-centric:** mỗi trường nhận truy vấn, áp dụng điều kiện lên các term trong trường đó, rồi mới kết hợp điểm/kết quả của các trường.

```text
query: "Will Smith"
       |
       +--> match(first_name, "Will Smith")
       |
       +--> match(last_name, "Will Smith")
       |
       +--> kết hợp các kết quả theo type
```

**Term-centric:** mỗi term được tìm trên tập trường đã chọn, rồi kết hợp điều kiện theo từng term.

```text
query: "Will Smith"
       |
       +--> term "Will" khớp first_name hoặc last_name
       |
       +--> term "Smith" khớp first_name hoặc last_name
       |
       +--> kết hợp các term theo operator
```

`best_fields` và `most_fields` thuộc nhóm field-centric. `cross_fields` được thiết kế theo hướng term-centric để xử lý trường hợp một thực thể bị chia thành nhiều field.

## 3. So sánh ba kiểu

| Kiểu | Cách kết hợp | Tình huống phù hợp | Rủi ro chính |
|---|---|---|---|
| `best_fields` | Ưu tiên điểm của field khớp tốt nhất; có thể cộng một phần field khác qua `tie_breaker` | Một trường thường chứa phần lớn nội dung liên quan, ví dụ tiêu đề hoặc mô tả | `operator: and` có thể đòi mọi term nằm trong cùng một field |
| `most_fields` | Cộng điểm từ nhiều field khớp | Nhiều biểu diễn của cùng nội dung, ví dụ text gốc, stemmed, folded | Trùng tín hiệu có thể làm score tăng và lệch ranking |
| `cross_fields` | Kết hợp term qua nhiều field như một tập trường | Tên người, địa chỉ hoặc thực thể được chia thành các field thành phần | Cần analyzer tương thích; nhóm analyzer khác nhau có thể được xử lý riêng |

### 3.1. Ví dụ chọn nhanh

- Tìm sản phẩm: từ khóa thường nằm nhiều nhất ở `title` hoặc `description` → bắt đầu với `best_fields`.
- Tìm cùng một tiêu đề qua các analyzer khác nhau như `title`, `title.english`, `title.folded` → cân nhắc `most_fields`.
- Tìm người có `first_name = Will` và `last_name = Smith` bằng query `"Will Smith"` → cân nhắc `cross_fields`.

Không chọn kiểu chỉ dựa trên tên gọi. Hãy kiểm tra cách dữ liệu thực tế được chia field, analyzer và điều kiện truy vấn.

## 4. Chuẩn bị index thực hành

Ta tạo một index có cả trường thành phần tên và multi-fields của tiêu đề để dùng xuyên suốt các ví dụ. Các lệnh dành cho **Kibana Dev Tools/Elasticsearch Console** trên cluster dev/test.

### 4.1. Mapping

```http
PUT /multimatch_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "person_id": { "type": "keyword" },
      "first_name": { "type": "text", "analyzer": "standard" },
      "middle_name": { "type": "text", "analyzer": "standard" },
      "last_name": { "type": "text", "analyzer": "standard" },
      "display_name": { "type": "text", "analyzer": "standard" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          },
          "folded": {
            "type": "text",
            "analyzer": "folded_text"
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          }
        }
      },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" }
    }
  }
}
```

Các field `first_name`, `middle_name`, `last_name` đều dùng analyzer `standard`. Điều này quan trọng khi thử `cross_fields`: các trường cần được nhóm và kết hợp như một tập từ tương thích.

`title` là trường text chính. `title.english` là biểu diễn phụ dùng English analyzer (có thể stemming/stopword theo cấu hình dựng sẵn), còn `title.folded` là biểu diễn lowercase + ASCII folding. Các subfield nhận cùng giá trị nguồn `title` nhưng tạo term khác nhau trong inverted index.

### 4.2. Thêm document người

```http
PUT /multimatch_demo/_doc/person-1
{
  "person_id": "person-1",
  "first_name": "Will",
  "middle_name": "James",
  "last_name": "Smith",
  "display_name": "Will James Smith",
  "title": "Actor and producer",
  "description": "Performer known for action comedy films",
  "brand": "n/a",
  "category": "person"
}

PUT /multimatch_demo/_doc/person-2
{
  "person_id": "person-2",
  "first_name": "Will",
  "middle_name": "Robert",
  "last_name": "Jones",
  "display_name": "Will Robert Jones",
  "title": "Smith machine operator",
  "description": "Works with industrial equipment",
  "brand": "n/a",
  "category": "person"
}

PUT /multimatch_demo/_doc/person-3
{
  "person_id": "person-3",
  "first_name": "Mary Smith",
  "middle_name": "",
  "last_name": "Brown",
  "display_name": "Mary Smith Brown",
  "title": "Researcher",
  "description": "Studies language and information retrieval",
  "brand": "n/a",
  "category": "person"
}
```

Document person-1 có `Will` và `Smith` ở hai field khác nhau. Person-2 có `Will` ở `first_name` và `Smith` trong `title`, còn person-3 có `Mary Smith` ở `first_name` và `Brown` ở `last_name`. Dữ liệu này giúp phân biệt việc tìm từ phân bố trong **các trường tên** với việc tình cờ có từ ở một trường không liên quan.

### 4.3. Thêm document sản phẩm

```http
PUT /multimatch_demo/_doc/product-1
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Premium over-ear headphones with long battery life and comfortable fit",
  "brand": "acme-audio",
  "category": "headphones"
}

PUT /multimatch_demo/_doc/product-2
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Wireless Headphones",
  "description": "Noise cancelling audio for travel and daily listening",
  "brand": "sound-lab",
  "category": "headphones"
}

PUT /multimatch_demo/_doc/product-3
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Noise Cancelling Earbuds",
  "description": "Compact wireless audio with a charging case",
  "brand": "acme-audio",
  "category": "earbuds"
}

POST /multimatch_demo/_refresh
```

Trong ứng dụng thật, thường không cần đưa trường người và sản phẩm vào cùng index; chúng được đặt cạnh nhau ở đây để minh họa. Với hệ thống thực tế, nên tách index theo mapping, vòng đời và nhu cầu truy vấn nếu hai loại document có schema khác biệt đáng kể.

## 5. `best_fields`: ưu tiên trường khớp tốt nhất

`best_fields` là kiểu mặc định của `multi_match` nếu không chỉ định `type`. Về logic, nó tạo một `match` cho từng field và kết hợp bằng cơ chế gần với `dis_max` (*disjunction max*).

### 5.1. Cú pháp và ví dụ

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless noise cancelling headphones",
      "type": "best_fields",
      "fields": [
        "title^4",
        "description^1.5"
      ],
      "operator": "or",
      "tie_breaker": 0.1
    }
  }
}
```

Ý nghĩa:

- `title^4` làm tín hiệu khớp ở tiêu đề quan trọng hơn.
- `description^1.5` vẫn có thể đóng góp, nhưng thấp hơn.
- `operator: or` cho phép match một phần các term theo logic của từng field.
- `tie_breaker: 0.1` cho phép những field khác ngoài field có score cao nhất đóng góp một phần nhỏ.

### 5.2. DisMax và `tie_breaker`

Với cách diễn giải đơn giản, nếu một document khớp nhiều field có điểm lần lượt `S1`, `S2`, `S3` và `S1` là lớn nhất, điểm kết hợp gần với:

\[
Score \approx S_1 + tie\_breaker \times (S_2 + S_3)
\]

Đây là công thức trực quan để hiểu vai trò của `tie_breaker`; điểm thực tế còn chịu ảnh hưởng field boost, query rewrite và các chi tiết scoring của Elasticsearch/Lucene.

- `tie_breaker = 0`: chủ yếu lấy điểm cao nhất; các field còn lại không cộng thêm theo thành phần tie breaker.
- `tie_breaker > 0`: các field khác cùng khớp có thể bổ sung điểm.
- `tie_breaker = 1`: các điểm của các nhánh được cộng theo cách gần với tổng, dù vẫn cần nhớ query rewrite và cấu trúc score.

Không tăng `tie_breaker` chỉ để “nhiều kết quả hơn”. Nó tác động **xếp hạng**, không làm thay đổi trực tiếp điều kiện match của từng nhánh.

### 5.3. Vì sao phù hợp với tiêu đề và mô tả?

Trong tìm sản phẩm, một tài liệu có thể khớp mạnh ở tiêu đề nhưng mô tả không chứa đủ mọi từ; một tài liệu khác có thể chứa nhiều từ trong mô tả. `best_fields` cho phép ưu tiên trường thể hiện nội dung chính xác nhất, ví dụ tiêu đề.

Nếu query là `"wireless noise cancelling headphones"`:

- product-1 có gần như toàn bộ nội dung ngay trong title.
- product-2 có “Wireless Headphones” trong title và các từ còn lại trong description.
- product-3 có “Noise Cancelling” trong title và “wireless” trong description.

Điểm số cụ thể phụ thuộc corpus và analyzer. Hãy dùng query trên để quan sát, không giả định product-1 luôn đứng đầu ở mọi dataset nếu mapping, boost hoặc term statistics khác.

### 5.4. Pitfall với `operator: and`

Xét:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "best_fields",
      "fields": [
        "first_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

Với `best_fields`, mỗi field nhận một query match riêng. `operator: and` yêu cầu các term của query khớp trong **cùng field** đó. Person-1 có `Will` ở `first_name` và `Smith` ở `last_name`; không field nào riêng lẻ chứa cả hai, nên document có thể không khớp như người dùng mong đợi.

Đây không phải lỗi dữ liệu; đó là ngữ nghĩa field-centric của kiểu query. Nếu yêu cầu là ghép các trường thành phần tên, hãy xem `cross_fields`.

## 6. `most_fields`: cộng tín hiệu từ nhiều biểu diễn

`most_fields` cũng tạo query trên từng field, nhưng kết hợp điểm theo kiểu cộng tín hiệu của các field khớp. Nó hữu ích khi **các field chứa những biểu diễn khác nhau của cùng một nội dung**.

Ví dụ `title` là văn bản gốc, `title.english` có stemming/stopword, `title.folded` bỏ dấu để tăng khả năng tìm:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "most_fields",
      "fields": [
        "title^2",
        "title.english",
        "title.folded^0.5"
      ],
      "operator": "or"
    }
  }
}
```

### 6.1. Vì sao cộng điểm có ích?

Một document có thể:

- Khớp tốt ở field gốc với đúng cách viết.
- Khớp ở field đã stemming dù query dùng biến thể từ khác.
- Khớp ở field folded khi người dùng nhập khác dấu.

Nếu các nhánh này đại diện cho **những tín hiệu bổ sung có ý nghĩa**, tổng điểm có thể phản ánh mức độ phù hợp toàn diện hơn một field đơn lẻ.

### 6.2. Vì sao không dùng `most_fields` cho mọi trường?

Giả sử truy vấn trên `first_name`, `last_name` và `description` với `most_fields`. Nếu cùng từ xuất hiện ở nhiều nơi không liên quan, score được cộng có thể làm tài liệu tăng hạng dù người dùng muốn một thực thể tên chính xác. Các trường không cùng ý nghĩa hoặc không phải biểu diễn của cùng nội dung không nên được cộng điểm một cách tùy tiện.

`most_fields` cũng không tự bảo đảm một document khớp **tất cả** các term. Với `operator: or`, mỗi nhánh có thể chỉ match một phần. Nếu cần điều kiện nhiều term, hãy thiết kế `operator`/`minimum_should_match` theo ý định và hiểu chúng được áp dụng theo từng field trong kiểu field-centric.

### 6.3. Multi-fields không phải các document khác nhau

`title` và `title.english` thường là các subfield của **cùng một giá trị `_source.title`**. Khi dùng `most_fields`, Elasticsearch tìm trên các trường đó trong cùng document; nó không tạo một hit cho mỗi subfield. Điểm số của các nhánh được kết hợp vào score của document.

Các multi-fields có thể tăng chi phí indexing và dung lượng vì mỗi analyzer tạo cấu trúc term riêng. Chỉ thêm subfield nếu có query pattern cụ thể và có thể đo lợi ích.

## 7. `cross_fields`: kết hợp term trên nhiều trường thành phần

`cross_fields` dành cho tình huống các từ trong query có thể nằm ở **những field khác nhau của cùng document**, như `first_name`, `middle_name` và `last_name`. Nó dùng cách kết hợp term-centric, và với các field có cùng analyzer, Elasticsearch có thể kết hợp thống kê term (blended term frequencies) để chúng hoạt động gần như một nhóm trường.

### 7.1. Ví dụ tìm người

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

Với `operator: and`, mỗi term cần khớp trong **ít nhất một field của nhóm**:

- `Will` có thể khớp `first_name`.
- `Smith` có thể khớp `last_name`.

Person-1 vì vậy có thể khớp dù không có trường đơn nào chứa nguyên chuỗi “Will Smith”. Đây là khác biệt quan trọng với ví dụ `best_fields` + AND ở phần trước.

### 7.2. Blended term statistics giúp điều gì?

Nếu dùng từng field riêng lẻ, term `Will` ở `first_name` và term `Smith` ở `last_name` có thể có thống kê tần suất khác nhau do mỗi field chỉ chứa một phần dữ liệu. `cross_fields` nhóm các field có analyzer tương thích và kết hợp thống kê term để scoring bớt bị méo bởi việc chia schema thành nhiều trường.

Đây không phải phép nối dữ liệu như SQL JOIN. Nó không ghép document khác nhau, không tìm term trên index khác và không tạo quan hệ cha/con. Tất cả field được tìm vẫn thuộc **cùng document** đang được truy vấn.

### 7.3. Điều kiện analyzer tương thích

`cross_fields` hoạt động hiệu quả nhất khi các field được nhóm dùng cùng analyzer. Nếu một số field dùng analyzer khác, Elasticsearch xử lý chúng thành các nhóm analyzer riêng; truy vấn không còn là một tập field hợp nhất duy nhất như mong đợi. Điều này có thể thay đổi ngữ nghĩa của `operator`, scoring và kết quả.

Kiểm tra mapping:

```http
GET /multimatch_demo/_mapping
```

Kiểm tra analyzer thực tế:

```http
POST /multimatch_demo/_analyze
{
  "field": "first_name",
  "text": "Will Smith"
}

POST /multimatch_demo/_analyze
{
  "field": "last_name",
  "text": "Will Smith"
}
```

Nếu các trường tên cần kết hợp như một nhóm, nên thiết kế analyzer thống nhất ngay từ mapping. Không dựa vào việc chúng đều có kiểu `text` rồi mặc định analyzer chắc chắn giống nhau.

### 7.4. Dùng `minimum_should_match`

Ví dụ:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will James Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "or",
      "minimum_should_match": "2"
    }
  }
}
```

Query này cho phép ít nhất hai term được đáp ứng trong nhóm trường theo semantics term-centric. Nếu dùng `operator: and`, mọi term phải được thỏa; `minimum_should_match` thường không còn là cách nới điều kiện theo ý muốn trong cùng cách đó. Hãy chọn một chính sách rõ ràng và test với tên có middle name, tên nhiều token trong một field và từ trùng lặp.

## 8. Phân tích sâu `operator` và `minimum_should_match`

Hai tham số này thường là nguồn gây hiểu nhầm nhất.

### 8.1. Với `best_fields` và `most_fields`

Đây là kiểu field-centric. Với query `"Will Smith"` và `operator: and`, điều kiện AND được áp dụng bên trong từng truy vấn match của từng field. Kết quả không tự ghép `Will` từ field này và `Smith` từ field khác.

Với `minimum_should_match`, ngưỡng được áp dụng trong từng field query. Ví dụ query có ba term và `minimum_should_match: 2` có thể yêu cầu ít nhất hai term xuất hiện trong cùng field để nhánh đó match.

### 8.2. Với `cross_fields`

Đây là kiểu term-centric. Điều kiện được xét trên nhóm field tương thích: một term có thể được đáp ứng ở field này, term khác ở field kia. Đây là lý do `operator: and` phù hợp với các trường thành phần.

### 8.3. Bảng minh họa

| Document | first_name | last_name | Query `Will Smith` + AND field-centric | Query `Will Smith` + AND cross-fields |
|---|---|---|---|---|
| person-1 | `Will` | `Smith` | Không khớp vì mỗi field thiếu một term | Khớp vì hai term phân bố qua nhóm field |
| person-2 | `Will` | `Jones` | Không khớp | Không khớp nếu Smith không có trong nhóm tên |
| person-3 | `Mary Smith` | `Brown` | Không khớp vì field first_name thiếu Will và last_name thiếu cả hai | Không khớp vì Will không có trong nhóm |

Bảng minh họa giả định analyzer tạo token như mong đợi và chỉ xét hai field tên. Khi dữ liệu thực tế có dấu câu, tên kép, alias hoặc từ lặp, cần mở rộng test.

## 9. Field boost và cách thiết kế `fields`

Field boost là cách biểu đạt tầm quan trọng tương đối của một field:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "best_fields",
      "fields": [
        "title^5",
        "description^2",
        "brand"
      ]
    }
  }
}
```

`title^5` làm điểm của nhánh title được nhân hệ số boost theo quy tắc query scoring. Boost không phải xác suất và không có nghĩa title quan trọng gấp chính xác năm lần trong mọi tình huống. Nó là tham số ranking cần tune bằng dữ liệu đánh giá.

### 9.1. Chọn field rõ ràng

Ưu tiên danh sách field cụ thể:

```json
{
  "fields": [
    "title^4",
    "subtitle^2",
    "description",
    "brand"
  ]
}
```

Wildcard field pattern có thể thuận tiện khi schema có nhiều field, nhưng có rủi ro mở rộng thành nhiều field ngoài dự kiến khi mapping thay đổi. Trong production, kiểm soát danh sách field và kiểm tra field caps/mapping trước khi thêm pattern rộng.

### 9.2. Boost không thay thế filter

Nếu sản phẩm phải thuộc category `headphones`, hãy dùng `filter`:

```http
GET /multimatch_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless headphones",
            "type": "best_fields",
            "fields": ["title^4", "description"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "headphones"
          }
        }
      ]
    }
  }
}
```

Boost chỉ điều chỉnh điểm xếp hạng của các document đã match. Nó không loại bỏ những document sai category; filter mới là điều kiện giới hạn kết quả.

## 10. Chọn analyzer và xử lý khác biệt giữa field

`multi_match` dùng quá trình phân tích query tương ứng với field/analyzer được cấu hình. Nếu các field có analyzer khác nhau, cùng một query string có thể tạo ra các term khác nhau.

Ví dụ:

- `title` dùng standard analyzer: tách từ và lowercase.
- `title.english` dùng English analyzer: có thể loại stopword và stemming.
- `title.folded` dùng analyzer lowercase + asciifolding.

Với `most_fields`, điều này thường là chủ đích: cùng nội dung được biểu diễn theo nhiều cách để truy vấn có thể khớp linh hoạt. Với `cross_fields`, analyzer khác nhau có thể tạo thành các nhóm riêng, làm thay đổi cách kết hợp term.

### 10.1. Không đưa field exact vào nhóm full-text tùy tiện

Trường `sku` kiểu `keyword` phù hợp với exact lookup. Không nên thêm `sku` vào `multi_match` tìm tự nhiên chỉ vì muốn query một lần trên mọi field; analyzer keyword có ngữ nghĩa khác, mã có dấu gạch nối hoặc chữ số có thể tạo kết quả không mong muốn.

Tương tự, field giá, ngày, boolean và geo không phải nội dung full-text. Dùng `bool.filter`, `range`, `term` hoặc truy vấn chuyên biệt tương ứng.

### 10.2. Nested field cần nested query

`multi_match` không tự vượt qua ranh giới nested object như thể chúng là field cấp cha. Nếu các trường cần tìm nằm trong một object mapping `nested`, hãy đặt `multi_match` bên trong `nested query` với đúng `path`.

Ví dụ cấu trúc:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "multi_match": {
          "query": "seller premium",
          "type": "best_fields",
          "fields": [
            "offers.seller_name",
            "offers.description"
          ]
        }
      }
    }
  }
}
```

Đây là ví dụ minh họa cú pháp lồng query. Cần bảo đảm mapping `offers` là `nested` và field thực tế tồn tại. Nếu `offers` là object thường, không thể dùng nested query như trên.

## 11. `cross_fields` không phải JOIN và không hợp với mọi schema

Một số hiểu nhầm cần tránh:

1. `cross_fields` chỉ tìm trên các field của **cùng document**; không kết hợp từ document A với document B.
2. Nó không nối hai index, không thay thế SQL JOIN và không xử lý quan hệ cha/con.
3. Nó không tự nhận biết trường nào là first name, last name hoặc địa chỉ; người thiết kế phải chọn field có ngữ nghĩa phù hợp.
4. Nó không tự chuẩn hóa dữ liệu thiếu nhất quán. Nếu `first_name` có cả họ tên đầy đủ, `last_name` cũng lặp lại tên, kết quả có thể tăng tín hiệu không mong muốn.
5. Các field dùng analyzer khác nhau có thể thành các nhóm riêng; không mặc định mọi field được gộp chung.

Nếu một người có nhiều tên hiển thị hoặc alias, cân nhắc một field tổng hợp `full_name` được xây dựng có kiểm soát, bên cạnh các field thành phần. Có thể dùng `best_fields` trên `full_name` và `cross_fields` trên các field thành phần, sau đó kết hợp hai nhánh trong `bool.should` với boost đã đánh giá.

## 12. Kết hợp nhiều chiến lược trong một truy vấn

Một ứng dụng có thể cần vừa tìm tên đầy đủ vừa cho phép người dùng gõ các phần tên:

```http
GET /multimatch_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "multi_match": {
            "query": "Will Smith",
            "type": "best_fields",
            "fields": [
              "display_name^5"
            ]
          }
        },
        {
          "multi_match": {
            "query": "Will Smith",
            "type": "cross_fields",
            "fields": [
              "first_name^2",
              "middle_name",
              "last_name^2"
            ],
            "operator": "and"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Ví dụ này giả định mapping có `display_name`; index lab ở phần trước chưa khai báo field đó. Trong một index thực tế, cần bổ sung mapping trước khi index dữ liệu. Nhánh đầu ưu tiên tên hiển thị nguyên cụm; nhánh sau cho phép term phân bố qua các field tên.

`minimum_should_match: 1` ở cấp bool yêu cầu ít nhất một nhánh should khớp. Nó khác với `minimum_should_match` đặt bên trong từng `multi_match`, nơi điều khiển số term trong truy vấn của nhánh.

## 13. Đọc điểm số bằng `_explain`

Đừng chỉ xem thứ tự kết quả rồi đoán vì sao một document đứng đầu. Dùng `explain` để quan sát cách query tạo điểm cho một document cụ thể:

```http
GET /multimatch_demo/_explain/product-1
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "best_fields",
      "fields": [
        "title^4",
        "description^1.5"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Đọc response theo thứ tự:

1. `matched` cho biết document có khớp query hay không.
2. `value` và `description` của các node explain cho biết thành phần điểm.
3. Xác định field/term nào tạo đóng góp chính.
4. Kiểm tra boost và tie breaker đã áp dụng đúng chưa.
5. So sánh với một document khác để thấy tại sao thứ hạng khác nhau.

`_explain` có thể tạo response dài và thêm chi phí; dùng trên một số ID trong môi trường test hoặc chẩn đoán, không bật cho mọi hit ở đường nóng.

## 14. Đánh giá relevance: không chọn kiểu chỉ bằng cảm giác

Hãy tạo một tập query có kỳ vọng:

| Query | Kiểu cần thử | Câu hỏi đánh giá |
|---|---|---|
| `wireless noise cancelling headphones` | best_fields | Tiêu đề khớp mạnh có được ưu tiên? |
| `wireless headphones` | most_fields | Các biến thể analyzer có bổ sung tín hiệu hữu ích? |
| `Will Smith` | cross_fields | Term có thể phân bố đúng qua first/last name? |
| `Will Jones` | cross_fields | Hệ thống có tránh ghép nhầm người? |
| `noise cancelling` | best_fields / most_fields | Cụm trong title hay description nên đứng trước? |
| `wireless` | cả ba trong bối cảnh phù hợp | Có quá nhiều kết quả và ranking có ổn định? |

### 14.1. Các chỉ số nên theo dõi

- **Precision@K:** trong top K kết quả, có bao nhiêu kết quả liên quan.
- **Recall@K:** trong các kết quả liên quan đã biết, có bao nhiêu xuất hiện trong top K.
- **MRR:** vị trí của kết quả liên quan đầu tiên.
- **nDCG@K:** đánh giá thứ hạng khi relevance có nhiều mức.
- **Latency p50/p95/p99:** thời gian query trong điều kiện tải đại diện.
- **Index size và indexing throughput:** chi phí thêm multi-fields/analyzer.

### 14.2. Benchmark công bằng

1. Dùng cùng một corpus, cùng mapping và cùng tập query khi so sánh kiểu query.
2. Chọn relevance judgments trước khi xem kết quả để tránh điều chỉnh theo cảm tính.
3. Ghi lại cấu hình `fields`, boost, operator, minimum_should_match, analyzer và tie_breaker.
4. Đo nhiều lần sau warm-up và ở tải đại diện.
5. Kiểm tra query dễ, query khó, query không có kết quả và query có nhiều từ.
6. Không so sánh score tuyệt đối giữa corpus khác nhau như thể chúng là xác suất.

## 15. Hiệu năng và giới hạn vận hành

Mỗi field trong `fields` có thể tạo thêm query clause. Nếu ứng dụng dùng wildcard rộng trên nhiều field hoặc tạo hàng trăm subfield, query có thể tăng chi phí rewrite, scoring và merge. Các yếu tố cần theo dõi:

| Yếu tố | Ảnh hưởng |
|---|---|
| Số lượng field | Nhiều nhánh match hơn, nhiều công việc query hơn |
| Analyzer khác nhau | Có thể tạo nhiều nhóm phân tích, đặc biệt đáng lưu ý với cross_fields |
| Field boost | Thay đổi ranking; không tự giảm số clause |
| `most_fields` | Cộng nhiều tín hiệu; có thể tốn scoring hơn khi nhiều subfield |
| `cross_fields` | Cần nhóm analyzer tương thích và blended statistics |
| Document dài | Ảnh hưởng term frequency, field length và scoring |
| Nested | Cần query trong đúng nested scope; có thêm chi phí so với field cấp cha |
| Wildcard field list | Có thể mở rộng bất ngờ khi mapping phát triển |

Profile API trong môi trường test:

```http
GET /multimatch_demo/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

Profile giúp thấy query được thực thi như thế nào theo shard và thành phần nào tiêu tốn thời gian. Nó có overhead và không đại diện hoàn toàn cho latency của request production; dùng để phân tích, sau đó benchmark bình thường.

## 16. Các lỗi thường gặp

**Lỗi 1 — Dùng `best_fields` cho tên chia nhiều field với `operator: and`.** Mỗi field bị yêu cầu chứa đủ term; dùng `cross_fields` nếu term được phép nằm ở các field tên khác nhau.

**Lỗi 2 — Dùng `most_fields` cho các trường khác ngữ nghĩa.** Điểm được cộng từ nhiều field có thể tạo ranking sai; chỉ dùng khi các field là những biểu diễn liên quan của cùng nội dung hoặc tín hiệu có chủ đích.

**Lỗi 3 — Nghĩ `cross_fields` là JOIN.** Nó không kết hợp document khác nhau hoặc index khác nhau.

**Lỗi 4 — Không kiểm tra analyzer.** Các field cùng kiểu `text` vẫn có thể dùng analyzer khác nhau, dẫn tới cross_fields bị chia nhóm.

**Lỗi 5 — Nghĩ `tie_breaker` làm query match rộng hơn.** Nó điều chỉnh đóng góp điểm từ field phụ; điều kiện match đến từ các nhánh query.

**Lỗi 6 — Tăng boost quá cao.** Boost là tham số ranking, cần đánh giá với corpus thật; không phải trọng số nghiệp vụ có ý nghĩa tuyệt đối.

**Lỗi 7 — Nhầm `minimum_should_match` cấp bool với cấp multi_match.** Một cái yêu cầu số nhánh should; cái kia điều khiển số term trong query nhánh theo semantics của type.

**Lỗi 8 — Đưa keyword, date, number vào multi_match text.** Dùng query phù hợp kiểu dữ liệu và kết hợp qua bool/filter.

**Lỗi 9 — Dùng quá nhiều wildcard fields.** Mapping thay đổi có thể khiến truy vấn tự động tìm thêm field ngoài dự kiến.

**Lỗi 10 — Chỉ kiểm tra một query thành công.** Một kiểu query có thể tốt cho tên người nhưng không tốt cho tiêu đề/mô tả; cần bộ query đại diện.

**Lỗi 11 — So sánh score giữa index khác corpus.** BM25 và term statistics thay đổi theo corpus, shard và nội dung.

**Lỗi 12 — Không dùng Explain/Profile khi kết quả bất ngờ.** Thứ tự hits không tự giải thích được field nào đã đóng góp điểm.

## 17. Java API Client và Spring Data Elasticsearch

Ở tầng ứng dụng, có thể tạo `multi_match` qua Elasticsearch Java API Client. Ví dụ minh họa dòng client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> searchProducts(String text)
            throws IOException {
        return client.search(s -> s
                .index("multimatch_demo")
                .size(20)
                .query(q -> q.multiMatch(m -> m
                        .query(text)
                        .type(TextQueryType.BestFields)
                        .fields("title^4", "description^1.5")
                        .operator(Operator.Or)
                        .tieBreaker(0.1))),
                ProductDocument.class);
    }
}
```

`ProductDocument` là DTO do ứng dụng định nghĩa theo cấu trúc `_source`. Ví dụ tập trung vào cách cấu hình query; cần đối chiếu enum/package và builder với đúng phiên bản Java API Client trong dự án.

### 17.1. Chọn type theo use case

- Service tìm sản phẩm có thể dùng `best_fields` với title boost cao hơn description.
- Service tìm theo tên người có thể dùng `cross_fields` trên first/middle/last name nếu mapping/analyzer tương thích.
- Service tìm tiêu đề qua các analyzer khác nhau có thể dùng `most_fields`.

Với Spring Data Elasticsearch, có thể tạo native query hoặc query builder phù hợp phiên bản thư viện để gửi cấu trúc `multi_match`. Không nên buộc logic nghiệp vụ vào một type cố định cho mọi màn hình; mỗi use case nên có query và test relevance tương ứng.

### 17.2. Kiểm soát đầu vào và field list

- Giới hạn độ dài query và số lượng field được tìm.
- Dùng danh sách field do ứng dụng quản lý, không nhận field name tùy ý từ client.
- Không nối trực tiếp đầu vào không tin cậy vào `query_string` khi không cần cú pháp query đặc biệt.
- Tách điều kiện quyền/tenant/status vào filter có kiểm soát.
- Ghi log cấu hình query và latency cần thiết để đánh giá, nhưng không lưu nội dung nhạy cảm trái chính sách.

## 18. Bài tập thực hành

### Bài 1 — So sánh `best_fields` và `cross_fields`

Chạy query `"Will Smith"` trên `first_name` và `last_name` với `best_fields + operator: and`, sau đó chạy `cross_fields + operator: and`. Ghi các document khớp và giải thích khác biệt.

**Kết quả mong đợi:** hiểu term-centric cho phép các term phân bố qua nhóm field.

### Bài 2 — Thử `tie_breaker`

Chạy query sản phẩm với `best_fields` ở các giá trị `tie_breaker = 0`, `0.1` và `0.5`. Quan sát document khớp nhiều field có thay đổi thứ hạng ra sao.

**Kết quả mong đợi:** giải thích tie breaker ảnh hưởng điểm, không phải điều kiện match.

### Bài 3 — So sánh `most_fields` với multi-fields

Dùng `title`, `title.english` và `title.folded`. Chạy query có biến thể từ hoặc khác dấu, so sánh top hits khi chỉ dùng title với khi dùng most_fields.

**Kết quả mong đợi:** xác định tín hiệu bổ sung nào hữu ích và khi nào điểm bị cộng quá mức.

### Bài 4 — `minimum_should_match`

Tạo query ba term trên ba field tên; thử `operator: or` kết hợp `minimum_should_match: 2` với best_fields và cross_fields.

**Kết quả mong đợi:** giải thích phạm vi áp dụng của ngưỡng trong hai chiến lược.

### Bài 5 — Analyzer groups

Thay analyzer của `last_name` trong một index test mới, sau đó chạy `cross_fields`. Quan sát cách kết quả thay đổi; khôi phục mapping dùng chung analyzer và so sánh.

**Kết quả mong đợi:** hiểu cross_fields hoạt động tốt nhất khi các field có analyzer tương thích.

### Bài 6 — Đánh giá ranking

Chuẩn bị ít nhất 20 query và relevance judgments cho tìm sản phẩm. So sánh ba kiểu query, các boost và tie breaker. Tính Precision@5 hoặc MRR, đo p95 latency.

**Kết quả mong đợi:** chọn chiến lược theo chất lượng và hiệu năng có thể đo lường.

### Bài 7 — Xây dựng service Java

Viết một phương thức tìm sản phẩm với `best_fields` và một phương thức tìm người với `cross_fields`. Thêm giới hạn input, filter theo category và test response.

**Kết quả mong đợi:** tách query theo mục đích nghiệp vụ và không để client điều khiển tùy ý field list.

## 19. Câu hỏi tự kiểm tra

1. `multi_match` giải quyết nhu cầu gì mà `match` đơn trường không đáp ứng trực tiếp?
2. Ba kiểu `best_fields`, `most_fields` và `cross_fields` khác nhau ở đơn vị kết hợp nào?
3. Vì sao `best_fields` được xem là field-centric?
4. `dis_max` kết hợp điểm từ các field như thế nào?
5. `tie_breaker` thay đổi score hay điều kiện match?
6. Khi nào `most_fields` phù hợp với multi-fields?
7. Vì sao không nên cộng điểm tùy tiện giữa title, SKU và description?
8. Tại sao `best_fields + operator: and` có thể không tìm được người có first/last name ở hai field?
9. `cross_fields` xử lý các term phân bố qua field ra sao?
10. Blended term statistics có ý nghĩa gì?
11. Điều gì xảy ra khi field trong cross_fields dùng analyzer khác nhau?
12. `operator` và `minimum_should_match` có phạm vi áp dụng giống nhau ở mọi type không?
13. `bool.minimum_should_match` khác `multi_match.minimum_should_match` thế nào?
14. Tại sao `cross_fields` không phải SQL JOIN?
15. Vì sao keyword/date/number thường không nên đưa vào full-text multi_match?
16. Khi nào nên dùng `nested query` chứa `multi_match`?
17. Field boost có ý nghĩa xác suất hay chỉ là hệ số ranking?
18. `_explain` và Profile API giúp chẩn đoán vấn đề gì?
19. Những chỉ số nào có thể dùng để so sánh relevance và hiệu năng?
20. Vì sao nên có query riêng cho tìm sản phẩm, tên người và tiêu đề đa analyzer?

## 20. Ghi nhớ

Hãy chọn `multi_match.type` theo cách dữ liệu được tổ chức: **`best_fields`** khi một field nên chứa phần lớn tín hiệu và cần ưu tiên field tốt nhất; **`most_fields`** khi nhiều field là những biểu diễn bổ sung của cùng nội dung và điểm cần được cộng; **`cross_fields`** khi các term có thể nằm ở những field thành phần của cùng một thực thể. Field boost, `operator`, `minimum_should_match` và analyzer quyết định kết quả thực tế, vì vậy cần được kiểm thử cùng nhau.

Trong module Elasticsearch, `multi_match` là một phần của Query DSL và relevance scoring. Khi kết hợp với mapping, analyzer, nested data, filter, aggregation và Java/Spring Data Elasticsearch, hãy bắt đầu từ mẫu truy vấn người dùng, chọn đúng field, đo chất lượng kết quả và theo dõi chi phí trên corpus đại diện. **Không có một type tốt nhất cho mọi truy vấn; type đúng là type phản ánh đúng cấu trúc dữ liệu và ý định tìm kiếm.**
