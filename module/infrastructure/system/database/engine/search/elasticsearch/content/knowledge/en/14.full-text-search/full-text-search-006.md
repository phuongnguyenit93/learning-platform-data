# Query String, Simple Query String và xử lý cú pháp người dùng

**Chương:** Tìm kiếm toàn văn  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Cho phép người dùng tìm kiếm bằng biểu thức có cú pháp; phân biệt `query_string` với `simple_query_string`; hiểu toán tử, dấu ngoặc, cụm từ, wildcard, fuzzy, range và escaping; giới hạn field được truy vấn; xử lý cú pháp sai và nguy cơ query tốn tài nguyên. Bài học kết nối analyzer, Query DSL, relevance scoring và cách tích hợp REST API/Java/Spring Data Elasticsearch.

## 1. Bài toán: người dùng muốn tìm kiếm linh hoạt hơn một ô nhập văn bản

Một cổng tài liệu kỹ thuật lưu hàng nghìn bài viết. Người dùng có thể chỉ nhập:

- `elasticsearch java`
- `"spring boot"`
- `title:elasticsearch AND status:published`
- `(java OR kotlin) AND spring`
- `title:elast* AND category:search`

Các biểu thức này thể hiện những nhu cầu khác nhau: tìm nhiều từ, tìm đúng cụm từ, giới hạn field, kết hợp điều kiện, tìm tiền tố và loại trừ kết quả. Nếu ứng dụng chỉ gửi một chuỗi vào `match`, nó không tự hiểu toàn bộ cú pháp nâng cao đó.

Elasticsearch có hai query thường được dùng cho kiểu tìm kiếm này:

- **`query_string`**: phân tích chuỗi theo cú pháp Query String dựa trên Lucene; mạnh và linh hoạt, nhưng cú pháp sai có thể khiến toàn query thất bại.
- **`simple_query_string`**: cung cấp một tập cú pháp đơn giản hơn; bỏ qua phần cú pháp không hợp lệ thay vì báo lỗi parse theo cách nghiêm ngặt như `query_string`.

Lựa chọn query phải phù hợp với giao diện:

| Loại giao diện | Hướng phù hợp |
|---|---|
| Ô tìm kiếm phổ thông, người dùng nhập văn bản tự nhiên | `match` hoặc `multi_match` |
| Ô tìm kiếm có hỗ trợ một số toán tử cơ bản | `simple_query_string` với field allowlist và flags giới hạn |
| Advanced search cho người dùng hiểu cú pháp Lucene | `query_string` với cú pháp được tài liệu hóa, validate và giới hạn |
| Bộ lọc form như trạng thái, ngày, giá, tenant | Query DSL có cấu trúc: `term`, `terms`, `range`, `bool` |

**Không nên mặc định biến mọi input của người dùng thành `query_string`.** Một truy vấn linh hoạt có thể giúp người dùng chuyên sâu, nhưng cũng mở ra khả năng nhập cú pháp sai, truy vấn field không mong muốn hoặc tạo query tốn tài nguyên.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích `query_string` và `simple_query_string` khác nhau thế nào.
- Đọc và viết biểu thức tìm kiếm có AND, OR, NOT, phrase, grouping, range, boost, wildcard và fuzzy.
- Biết những toán tử nào được hỗ trợ bởi simple query syntax và cách giới hạn chúng bằng `flags`.
- Escape ký tự đặc biệt ở đúng tầng JSON và query parser.
- Giới hạn field, operator, wildcard, fuzzy và kích thước input.
- Chọn `match`, `multi_match`, `term`, `range` hoặc `bool` khi query DSL cấu trúc an toàn và rõ nghĩa hơn.
- Kiểm tra analyzer, lỗi parse và hiệu năng bằng `_analyze`, `_validate/query`, `_explain` và `profile`.
- Thiết kế advanced search trong Java/Spring Data Elasticsearch mà không để người dùng tự điều khiển quyền truy cập.

## 2. Hai query cùng đọc chuỗi, nhưng có hợp đồng khác nhau

| Đặc điểm | `query_string` | `simple_query_string` |
|---|---|---|
| Bộ cú pháp | Rộng, theo Query String/Lucene syntax | Tập con đơn giản hơn |
| Cú pháp không hợp lệ | Có thể trả lỗi parse và làm request thất bại | Bỏ qua phần cú pháp không hợp lệ theo cách parser hỗ trợ |
| Field selector trong biểu thức | Hỗ trợ dạng `field:value` và nhóm field | Thường nên chỉ định field qua thuộc tính `fields`, không cho input điều khiển field |
| Toán tử | AND, OR, NOT, dấu `+`, `-`, ngoặc, range, wildcard, fuzzy, regex và các dạng khác | Các toán tử đơn giản được bật qua `flags`, ví dụ `+`, `|`, `-`, phrase, prefix, fuzzy và grouping |
| Mức linh hoạt | Cao | Có kiểm soát hơn |
| Xử lý lỗi cú pháp | Nghiêm ngặt | Khoan dung hơn |
| Use case | Advanced search với người dùng hiểu cú pháp | Search box có một tập toán tử được hỗ trợ |

**"Khoan dung" không đồng nghĩa "an toàn tuyệt đối".** `simple_query_string` vẫn có thể tạo wildcard/fuzzy query hoặc truy vấn trên nhiều field; cần kiểm soát fields, flags, độ dài và chi phí.

### Sơ đồ chọn query

~~~mermaid
flowchart TD
    A["Nhận input tìm kiếm"] --> B{"Người dùng cần cú pháp nâng cao?"}
    B -- "Không" --> C["match / multi_match"]
    B -- "Một số toán tử đơn giản" --> D["simple_query_string"]
    B -- "Cú pháp Lucene đầy đủ" --> E["query_string"]
    C --> F["Fields và filters do server kiểm soát"]
    D --> G["Whitelist fields + flags + giới hạn input"]
    E --> H["Validate cú pháp + whitelist + giới hạn chi phí"]
    F --> I["Query DSL và thực thi"]
    G --> I
    H --> I
~~~

## 3. Mapping và analyzer quyết định cách chuỗi được hiểu

Query String parser không thay thế mapping. Sau khi parse biểu thức, Elasticsearch vẫn phải phân tích giá trị theo field và analyzer thích hợp.

Ví dụ mapping:

~~~http
PUT /fulltext-query-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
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
        "analyzer": "article_text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      },
      "price_cents": {
        "type": "long"
      }
    }
  }
}
~~~

Ở đây:

- `title` và `body` là `text`, phù hợp full-text query và analyzer.
- `title.raw` là multi-field `keyword`, dùng cho exact match/sort nếu cần.
- `category`, `status` là keyword để lọc theo giá trị chính xác.
- `published_at` là date, `price_cents` là số.

Ví dụ `query_string` có thể tìm `title:elasticsearch`, nhưng từ `elasticsearch` vẫn được phân tích theo cấu hình của field `title`. Query trên `status:published` được xử lý theo mapping keyword.

Kiểm tra analyzer:

~~~http
POST /fulltext-query-lab/_analyze
{
  "field": "title",
  "text": "Elasticsearch Query String"
}
~~~

Đầu ra của analyzer quyết định term nào có thể khớp. Nếu analyzer lowercase, query term được xử lý phù hợp với cấu hình field; nếu mapping đổi, cùng một biểu thức có thể cho kết quả khác.

## 4. Cú pháp thường gặp của `query_string`

Query String syntax là một ngôn ngữ biểu thức. Cần hiểu mỗi ký hiệu có nghĩa gì trước khi cho phép người dùng nhập.

### 4.1. Toán tử AND, OR và NOT

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| `AND` | Cả hai vế phải khớp | `java AND spring` |
| `OR` | Một trong hai vế khớp | `java OR kotlin` |
| `NOT` | Loại trừ vế sau | `java NOT legacy` |
| `+` | Term/vế sau là bắt buộc | `+java +spring` |
| `-` | Term/vế sau bị loại trừ | `java -legacy` |
| `&&` | Dạng AND khác | `java && spring` |
| `||` | Dạng OR khác | `java || kotlin` |

Ví dụ:

~~~text
java AND spring
~~~

Tìm document chứa cả hai khái niệm theo analyzer của field được truy vấn.

~~~text
java OR kotlin
~~~

Tìm document chứa ít nhất một trong hai.

~~~text
+java -legacy
~~~

Yêu cầu term `java` và loại document khớp `legacy`.

**Lưu ý về độ ưu tiên:** Khi biểu thức có nhiều toán tử, hãy dùng ngoặc để thể hiện ý định rõ ràng thay vì dựa vào quy tắc ưu tiên mà người dùng có thể không nhớ.

### 4.2. Nhóm điều kiện bằng ngoặc

~~~text
(java OR kotlin) AND spring
~~~

Tìm tài liệu có `spring` và có ít nhất một trong `java` hoặc `kotlin`.

Có thể giới hạn field:

~~~text
title:(java OR kotlin) AND body:spring
~~~

Vế đầu tìm trong title; vế sau tìm trong body. Field selector cần nằm trong danh sách field được ứng dụng cho phép. Không nên để người dùng tự truy vấn các field nội bộ hoặc nhạy cảm.

### 4.3. Tìm cụm từ chính xác theo vị trí

~~~text
"spring boot"
~~~

Dấu ngoặc kép yêu cầu phrase query trên token stream sau analyzer. Đây không phải so sánh nguyên chuỗi JSON từng byte; analyzer vẫn có thể lowercase, bỏ stop word hoặc biến đổi token.

Có thể cho phép một khoảng cách vị trí:

~~~text
"spring boot"~2
~~~

Đây là phrase slop, cho phép các token nằm gần nhau trong phạm vi phù hợp. Nó không có nghĩa chuỗi ký tự phải cách nhau đúng hai dấu cách.

### 4.4. Wildcard và prefix

~~~text
elast*
~~~

Khớp các term có tiền tố `elast`, chẳng hạn `elasticsearch` nếu term đã index phù hợp.

~~~text
te?t
~~~

Ký tự `?` đại diện một ký tự trong term theo wildcard syntax.

Wildcard query có thể tốn tài nguyên, đặc biệt khi:

- Dùng wildcard ở đầu term như `*search`.
- Field có cardinality cao hoặc có rất nhiều term.
- Query mở rộng trên nhiều field.
- Người dùng gửi nhiều wildcard trong cùng biểu thức.

Không bật leading wildcard cho ô tìm kiếm phổ thông nếu không có nhu cầu rõ ràng. Có thể đặt `allow_leading_wildcard: false` trong `query_string`.

### 4.5. Fuzzy query

~~~text
elastisearch~1
~~~

Tìm term gần giống `elastisearch` với mức sai khác cho phép. Fuzzy thường hữu ích cho lỗi gõ, nhưng có thể mở rộng thành nhiều term và tăng chi phí. Không xem fuzzy là giải pháp sửa lỗi chính tả hoàn chỉnh cho tiếng Việt.

Các tham số như `fuzziness`, `fuzzy_prefix_length` và `fuzzy_max_expansions` cần được giới hạn phù hợp khi dùng Query String API.

### 4.6. Range query

Query String hỗ trợ range theo cú pháp:

| Cú pháp | Ý nghĩa |
|---|---|
| `price_cents:[100000 TO 500000]` | Hai biên bao gồm |
| `price_cents:{100000 TO 500000}` | Hai biên không bao gồm |
| `price_cents:[100000 TO 500000}` | Bao gồm biên dưới, loại biên trên |
| `published_at:[2026-01-01 TO 2026-12-31]` | Khoảng ngày theo mapping date |

Ví dụ:

~~~text
price_cents:[100000 TO 500000] AND status:published
~~~

Với form lọc giá/ngày do ứng dụng tạo, thường nên dùng Query DSL `range` thay vì bắt người dùng viết range trong chuỗi:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "range": {
      "price_cents": {
        "gte": 100000,
        "lte": 500000
      }
    }
  }
}
~~~

DSL rõ kiểu dữ liệu hơn và tránh lỗi parse ngày/số từ biểu thức tự do.

### 4.7. Boost term và phrase proximity

~~~text
title:elasticsearch^3
~~~

Boost tăng trọng số của nhánh `title:elasticsearch` so với nhánh không được boost, nhưng không phải bảo đảm document đứng đầu tuyệt đối.

~~~text
"distributed search"~3
~~~

Cho phép phrase match có slop. Giá trị slop càng lớn có thể mở rộng nhiều kết quả hơn và làm tăng chi phí.

### 4.8. Regex

Query String có hỗ trợ regex term theo cú pháp dấu gạch chéo:

~~~text
title:/elastic.*/
~~~

Regex trên term dictionary có thể rất tốn tài nguyên, đặc biệt với biểu thức phức tạp hoặc có thể mở rộng tới nhiều term. Không nên cung cấp regex tùy ý cho người dùng phổ thông. Nếu cần, chỉ cho phép tập pattern được kiểm soát và đánh giá trên staging.

## 5. Escape ký tự đặc biệt đúng cách

Query String parser dành một số ký tự cho cú pháp. Khi muốn tìm chính ký tự đó, cần escape ở **tầng query parser**.

Các ký tự đặc biệt thường gặp:

~~~text
+ - = && || > < ! ( ) { } [ ] ^ " ~ * ? : \ /
~~~

Ví dụ muốn tìm mã có dấu cộng:

~~~text
C\+\+
~~~

Muốn tìm chuỗi chứa dấu hai chấm:

~~~text
sku\:SKU-001
~~~

Khi biểu thức nằm trong JSON, dấu backslash lại là ký tự escape của JSON. Do đó JSON body phải chứa **hai backslash** để Query String parser nhận được một backslash:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "C\\+\\+",
      "fields": ["title", "body"]
    }
  }
}
~~~

Đây là hai lớp escape:

1. JSON parser biến hai dấu gạch chéo ngược trong chuỗi JSON thành một dấu gạch chéo ngược.
2. Query String parser dùng dấu gạch chéo ngược đó để escape dấu `+`.

Nếu ứng dụng serialize JSON bằng thư viện, hãy truyền **chuỗi biểu thức đã escape cho Query String parser** vào object rồi để JSON serializer xử lý lớp JSON. Không tự nối chuỗi JSON thủ công.

### 5.1. Escape không phải là cách duy nhất để xử lý mã định danh

Nếu người dùng cần tìm `C++`, `node.js`, `SKU:001`, email hoặc URL, hãy cân nhắc field keyword riêng và `term` query. Dùng Query String để tìm mọi ký tự đặc biệt thường phức tạp hơn một field chuyên biệt.

### 5.2. Không được nhầm JSON injection với query syntax injection

JSON serializer bảo vệ cấu trúc JSON, nhưng **không làm mất ý nghĩa cú pháp Lucene** của chuỗi. Ví dụ input `foo OR status:private` vẫn có thể được parser hiểu thành biểu thức nếu đưa nguyên văn vào `query_string`.

Vì vậy:

- Serialize JSON đúng cách để tránh hỏng payload.
- Chọn query type phù hợp để tránh cho input văn bản thường điều khiển cấu trúc query.
- Giới hạn fields và toán tử.
- Nếu chỉ cần tìm từ người dùng nhập, dùng `match`/`multi_match`.

## 6. `query_string`: cấu hình và ví dụ thực tế

### 6.1. Truy vấn trên danh sách field được chỉ định

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "(elasticsearch OR opensearch) AND java",
      "fields": [
        "title^3",
        "body",
        "category"
      ],
      "default_operator": "OR",
      "allow_leading_wildcard": false,
      "lenient": false
    }
  }
}
~~~

Giải thích:

- `query`: biểu thức Query String người dùng/ứng dụng đã xác thực và kiểm tra.
- `fields`: field được phép tìm; `title^3` được boost.
- `default_operator`: toán tử mặc định giữa các term không có toán tử tường minh. Giá trị mặc định thường là OR; ở đây khai báo rõ để dễ đọc.
- `allow_leading_wildcard: false`: chặn wildcard bắt đầu bằng `*` hoặc `?`.
- `lenient: false`: không bỏ qua một số lỗi parse/format; lỗi dữ liệu cần được phát hiện.

Vì biểu thức đã dùng AND/OR tường minh, `default_operator` không thay thế ý nghĩa các toán tử đó.

### 6.2. Field selector trong biểu thức

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "title:(elasticsearch OR lucene) AND status:published",
      "fields": ["title", "body", "category", "status"]
    }
  }
}
~~~

Field selector `title:` và `status:` trong biểu thức cần được giới hạn bởi `fields` và mapping. Không cho phép người dùng tự do truy cập field nhạy cảm như `internal_notes`, `tenant_secret`, hoặc field metadata không dành cho tìm kiếm.

Nếu advanced search cần trường lọc riêng, cân nhắc xây UI filter thành DSL có cấu trúc thay vì yêu cầu người dùng gõ `status:published`.

### 6.3. `default_field` và `fields`

Nếu không chỉ định `fields`, `query_string` dùng cấu hình `index.query.default_field`; giá trị mặc định trong nhiều cấu hình là wildcard `*`. Điều này có thể khiến một biểu thức được mở rộng trên nhiều field hơn ứng dụng dự định.

Best practice:

- Chỉ định `fields` rõ ràng cho search endpoint.
- Đặt boost theo mục tiêu relevance, ví dụ title cao hơn body.
- Tránh wildcard field expansion trên index có nhiều field.
- Không dùng field động do client gửi nếu chưa kiểm tra allowlist.

### 6.4. Analyzer và query parser

`query_string` có thể nhận `analyzer` để chỉ định analyzer phân tích chuỗi truy vấn. Nếu không ghi, Elasticsearch dùng analyzer phù hợp theo cấu hình field/default field. Cần kiểm tra mapping thực tế để không tạo bất đối xứng giữa index-time và search-time.

Ví dụ:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"spring boot\"",
      "fields": ["title", "body"],
      "analyzer": "article_text",
      "phrase_slop": 1
    }
  }
}
~~~

`phrase_slop` cho phép một mức sai khác vị trí trong phrase. Chỉ đặt nếu sản phẩm cần; slop lớn có thể mở rộng kết quả và ảnh hưởng hiệu năng.

### 6.5. `minimum_should_match`

Với query nhiều term theo OR, có thể yêu cầu một tỷ lệ/số lượng clause phải khớp:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "java spring elasticsearch",
      "fields": ["title", "body"],
      "default_operator": "OR",
      "minimum_should_match": "2"
    }
  }
}
~~~

Ví dụ yêu cầu tối thiểu hai phần trong các term/clause được sinh phải khớp. Ngữ nghĩa chính xác phụ thuộc cách parser tạo clause và cấu trúc biểu thức; nếu cần logic bắt buộc chính xác cho form, hãy tạo `bool` query thay vì dựa vào một biểu thức tự do.

### 6.6. `lenient` không phải chế độ "sửa mọi lỗi"

`lenient: true` có thể bỏ qua một số lỗi chuyển đổi kiểu dữ liệu, ví dụ query value không parse được cho field số/ngày. Nó không làm cho mọi cú pháp Lucene sai trở nên hợp lệ và cũng có thể che giấu lỗi mapping hoặc input mà ứng dụng nên báo cho người dùng.

Giữ `lenient: false` khi cần phát hiện vấn đề rõ ràng; nếu bật lenient, phải có lý do, log và kiểm thử.

## 7. `simple_query_string`: tập cú pháp đơn giản hơn

### 7.1. Các toán tử cơ bản

Simple Query String hỗ trợ một tập toán tử đơn giản. Các toán tử thường dùng:

| Ký hiệu | Ý nghĩa |
|---|---|
| `+` | AND / term bắt buộc |
| `|` | OR |
| `-` | NOT / loại trừ term |
| `"` | Cụm từ |
| `*` | Prefix wildcard ở cuối term |
| `~N` | Fuzzy term hoặc phrase proximity |
| `()` | Nhóm biểu thức |
| Backslash (dấu gạch chéo ngược) | Escape ký tự đặc biệt |

Ví dụ:

~~~text
java +spring -legacy
~~~

Yêu cầu `spring`, tìm `java` theo logic biểu thức và loại `legacy` theo toán tử được bật. Khi thiết kế search box, hãy ghi rõ trong hướng dẫn người dùng ý nghĩa chính xác của `+`, `|` và `-`.

~~~text
"spring boot" | "quarkus"
~~~

Tìm một trong hai cụm từ.

~~~text
(java | kotlin) + backend
~~~

Tìm backend và ít nhất một trong hai term java/kotlin.

### 7.2. Ví dụ REST API

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "\"spring boot\" | elasticsearch -legacy",
      "fields": ["title^3", "body"],
      "default_operator": "or",
      "flags": "AND|OR|NOT|PREFIX|PHRASE|PRECEDENCE|ESCAPE|FUZZY|NEAR"
    }
  }
}
~~~

Trong ví dụ, `fields` xác định phạm vi tìm kiếm; `flags` giới hạn những toán tử được phép dùng. Danh sách flags cần đối chiếu theo phiên bản Elasticsearch và tính năng cụ thể; không bật `ALL` chỉ vì tiện nếu UI chỉ cần một tập toán tử nhỏ.

### 7.3. `flags` giúp giới hạn ngôn ngữ biểu thức

`simple_query_string` có thuộc tính `flags` để chọn toán tử được bật. Một số flags có tên như:

- `AND`, `OR`, `NOT`: các phép logic.
- `PREFIX`: prefix wildcard.
- `PHRASE`: phrase.
- `PRECEDENCE`: grouping bằng ngoặc.
- `ESCAPE`: escape ký tự đặc biệt.
- `FUZZY`, `NEAR`: fuzzy và phrase proximity.

Chỉ bật những toán tử mà giao diện thực sự hỗ trợ. Khi flags bị giới hạn, người dùng có thể nhập ký hiệu không được hỗ trợ; parser không nhất thiết báo lỗi giống `query_string`. Cần mô tả hành vi đó trong UI và test trường hợp đầu vào.

### 7.4. Default operator và minimum_should_match

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "java spring elasticsearch",
      "fields": ["title^3", "body"],
      "default_operator": "and",
      "minimum_should_match": "2"
    }
  }
}
~~~

`default_operator: "and"` yêu cầu các term mặc định kết hợp theo AND. Khi đã dùng AND, `minimum_should_match` không phải cách thay thế để nới điều kiện; hãy hiểu cấu trúc query được tạo và kiểm tra bằng validate/explain. Trong UI, thường chọn một chính sách rõ ràng (OR hoặc AND) để người dùng dự đoán kết quả.

### 7.5. Cú pháp không hợp lệ

`simple_query_string` được thiết kế để không thất bại chỉ vì một phần cú pháp sai; parser có thể bỏ qua phần không hợp lệ và tiếp tục phần còn lại. Điều này hữu ích cho search box, nhưng có rủi ro: người dùng tưởng toàn bộ điều kiện được áp dụng trong khi một phần đã bị bỏ qua.

Vì vậy:

- Có thể hiển thị gợi ý cú pháp và ví dụ.
- Nên ghi nhận input đã được chuẩn hóa/kiểm tra mà không log dữ liệu nhạy cảm.
- Nếu một filter bắt buộc cho bảo mật/nghiệp vụ, xây filter đó bằng Query DSL riêng, **không đặt trong chuỗi người dùng**.
- Với advanced search cần báo lỗi chính xác cho người dùng, có thể validate biểu thức và trả thông báo phù hợp.

## 8. Chọn giữa Query String và Query DSL có cấu trúc

Query String tiện cho người dùng nhập biểu thức, nhưng không phải mọi filter nên được viết trong một chuỗi.

### 8.1. Cùng một yêu cầu bằng Query String

~~~text
title:(elasticsearch OR lucene) AND status:published AND price_cents:[100000 TO 500000]
~~~

### 8.2. Cùng yêu cầu bằng Query DSL

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "query_string": {
            "query": "elasticsearch OR lucene",
            "fields": ["title^3", "body"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price_cents": {
              "gte": 100000,
              "lte": 500000
            }
          }
        }
      ]
    }
  }
}
~~~

Đây thường là thiết kế tốt hơn cho sản phẩm:

- Người dùng điều khiển phần văn bản tự do.
- Ứng dụng kiểm soát trạng thái, quyền truy cập, ngày, giá và tenant bằng các clause riêng.
- Không cho chuỗi query sửa hoặc loại bỏ filter bảo mật.
- Có thể đo/boost phần full-text độc lập với filter.

### 8.3. Dùng `simple_query_string` cho phần văn bản

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "simple_query_string": {
            "query": "\"distributed search\" | elasticsearch",
            "fields": ["title^3", "body"],
            "default_operator": "and",
            "flags": "AND|OR|PHRASE|PREFIX|PRECEDENCE|ESCAPE"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
~~~

Trong ví dụ, filter `status=published` do server tạo và không thể bị chuỗi query người dùng loại bỏ bằng `-status:published`.

## 9. Analyzer, phrase query và field multi-field

### 9.1. Phrase query vẫn dùng analyzer

Biểu thức:

~~~text
title:"spring boot"
~~~

Yêu cầu phrase theo token stream của field. Nếu analyzer lowercase và chuẩn hóa, cụm từ được phân tích tương ứng. Nếu analyzer loại stop word hoặc sinh synonym, vị trí token có thể ảnh hưởng phrase matching.

Không hiểu phrase query là so sánh nguyên chuỗi ký tự. Nếu cần exact title, dùng `title.raw` (keyword) và term-level query phù hợp.

### 9.2. Quoted field suffix

Trong một số thiết kế multi-field, `quote_field_suffix` có thể chỉ định hậu tố field được dùng cho cụm từ đặt trong dấu ngoặc kép. Ví dụ field `title` có subfield `title.exact`; có thể cấu hình quoted search hướng đến field đó khi mapping và use case phù hợp.

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"Elasticsearch Search\"",
      "fields": ["title", "body"],
      "quote_field_suffix": ".exact"
    }
  }
}
~~~

Ví dụ này chỉ hữu ích nếu các field liên quan có subfield hậu tố `.exact` và mapping phù hợp. Không có field đó thì không tự sinh ra một exact field.

### 9.3. Trường nested

`query_string` không tự thay thế `nested` query cho dữ liệu được mapping là `nested`. Khi cần tìm trong object lồng nhau mà các thuộc tính phải thuộc cùng một nested object, hãy dùng `nested` Query DSL và đặt query con bên trong.

Ví dụ cấu trúc:

~~~http
GET /orders/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "must": [
            { "term": { "items.sku": "SKU-001" } },
            { "range": { "items.quantity": { "gte": 2 } } }
          ]
        }
      }
    }
  }
}
~~~

Index `orders` và mapping nested phải tồn tại. Đây là ví dụ về lựa chọn Query DSL khi yêu cầu cấu trúc quan trọng hơn một chuỗi biểu thức.

## 10. Xử lý input người dùng: cú pháp, bảo mật và hiệu năng

### 10.1. Không cho người dùng điều khiển toàn bộ query

Người dùng không nên tự chọn:

- Field nội bộ hoặc field nhạy cảm.
- Index/alias cần truy vấn.
- Tenant ID hoặc security filter.
- Script, runtime field hay tùy chọn cluster.
- Số lượng field, wildcard và regex không giới hạn.

Ứng dụng nên tạo query với field allowlist cố định và áp dụng filter phân quyền độc lập.

### 10.2. Dùng query phù hợp với loại input

| Input | Query đề xuất |
|---|---|
| Chuỗi văn bản bình thường | `match` / `multi_match` |
| Cụm từ | `match_phrase` |
| Một mã chính xác | `term` trên keyword |
| Một danh sách giá trị | `terms` |
| Khoảng ngày/giá | `range` |
| Biểu thức đơn giản có toán tử | `simple_query_string` |
| Biểu thức Lucene nâng cao | `query_string` với validation/limits |

Đừng bắt người dùng gõ `price_cents:[100000 TO 500000]` nếu UI có hai ô giá thấp/cao; Query DSL range rõ ràng và an toàn hơn.

### 10.3. Giới hạn input

Đặt chính sách ở tầng ứng dụng:

- Giới hạn độ dài chuỗi, số term và số field.
- Giới hạn số wildcard, fuzzy, regex và phrase slop.
- Cấm leading wildcard ở giao diện phổ thông.
- Giới hạn số lượng kết quả, timeout và concurrency.
- Kiểm tra cú pháp trước khi gửi nếu advanced search cần thông báo lỗi rõ.
- Không gửi query rỗng hoặc chỉ gồm ký hiệu.
- Chỉ cho phép flags phù hợp với chức năng sản phẩm.

### 10.4. Wildcard, fuzzy và regex có thể đắt

Các truy vấn như:

~~~text
*search
title:/.*elastic.*/
elasticsearch~2
~~~

có thể mở rộng nhiều term. Chi phí phụ thuộc từ điển term, field, shard và cách rewrite. `allow_leading_wildcard: false` là một hàng rào hữu ích cho `query_string`, nhưng không thay thế mọi biện pháp giới hạn.

Setting `search.allow_expensive_queries` có thể ảnh hưởng việc thực thi một số loại query đắt tùy tính năng/phiên bản; không nên dựa vào setting này như cơ chế bảo vệ duy nhất. Thiết kế endpoint, whitelist, rate limit và quan sát vẫn cần thiết.

### 10.5. Không dùng lenient để che lỗi mapping

Nếu field số nhận query text không parse được, `lenient: true` có thể khiến phần điều kiện đó bị bỏ qua. Người dùng có thể nhận kết quả rộng hơn mong muốn. Với filter quan trọng, hãy parse kiểu ở ứng dụng và tạo Query DSL typed.

### 10.6. Xử lý cú pháp sai và phản hồi UI

Với `query_string`:

- Bắt lỗi parse từ Elasticsearch.
- Trả thông báo dễ hiểu, ví dụ vị trí/ký hiệu không hợp lệ nếu response cho phép trích xuất an toàn.
- Không trả nguyên stack trace hoặc thông tin cluster.
- Có thể gợi ý cú pháp được hỗ trợ.

Với `simple_query_string`:

- Không mặc định request lỗi khi có cú pháp không hợp lệ.
- Có thể phần sai bị bỏ qua; ghi rõ trong UI rằng đây là parser đơn giản.
- Nếu điều kiện phải được thực thi, tách nó thành filter riêng do server tạo.

## 11. Kiểm tra và chẩn đoán query

### 11.1. Validate query

~~~http
GET /fulltext-query-lab/_validate/query?explain=true
{
  "query": {
    "query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

Biểu thức cố ý thiếu dấu ngoặc đóng để minh họa kiểm tra cú pháp. API validate giúp phát hiện query không hợp lệ trước khi thực thi search đầy đủ. Hành vi/chi tiết response cần đối chiếu phiên bản; đừng dùng validate thay cho kiểm thử quyền và hiệu năng.

### 11.2. So sánh với simple query string

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

`simple_query_string` được thiết kế để bỏ qua phần cú pháp không hợp lệ và tiếp tục xử lý phần hợp lệ theo parser. Kết quả không nên được hiểu là toàn bộ ý định ban đầu của người dùng đã được áp dụng.

### 11.3. Explain và profile

`_explain`:

~~~http
GET /fulltext-query-lab/_explain/article-1
{
  "query": {
    "query_string": {
      "query": "elasticsearch AND java",
      "fields": ["title^3", "body"]
    }
  }
}
~~~

Giải thích điểm của một document cụ thể, hữu ích khi điều tra vì sao document được/không được match hoặc có score như vậy.

`profile`:

~~~http
GET /fulltext-query-lab/_search
{
  "profile": true,
  "query": {
    "simple_query_string": {
      "query": "elasticsearch java",
      "fields": ["title", "body"]
    }
  }
}
~~~

Profile cung cấp thông tin thời gian thực thi các phần query trên shard. Nó có overhead và response lớn; dùng trong điều tra có mục đích, không bật cho mọi request production.

### 11.4. Kiểm tra analyzer độc lập

~~~http
POST /fulltext-query-lab/_analyze
{
  "field": "title",
  "text": "Elasticsearch Java Search"
}
~~~

Nếu query string không tìm được kết quả, hãy so token của document và query. Đặc biệt kiểm tra lowercase, stemming, synonym, stop word, Unicode và multi-field.

## 12. Lab thực hành: xây advanced search cho bài viết kỹ thuật

**Điều kiện:** Chạy trên Elasticsearch development/staging, có quyền tạo index và search. Tên `fulltext-query-lab` chỉ dùng cho bài thực hành.

### Bước 1 — Tạo index và mapping

~~~http
PUT /fulltext-query-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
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
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" },
      "price_cents": { "type": "long" }
    }
  }
}
~~~

### Bước 2 — Nạp document mẫu

~~~http
POST /fulltext-query-lab/_bulk
{"index":{"_id":"article-1"}}
{"title":"Elasticsearch Query String","body":"Hướng dẫn tìm kiếm toàn văn bằng Lucene syntax trong Java.","category":"search","status":"published","published_at":"2026-11-01T10:00:00Z","price_cents":120000}
{"index":{"_id":"article-2"}}
{"title":"Spring Boot Search","body":"Tích hợp Spring Data Elasticsearch và multi_match query.","category":"java","status":"published","published_at":"2026-10-15T10:00:00Z","price_cents":150000}
{"index":{"_id":"article-3"}}
{"title":"Kotlin Backend","body":"Xây dựng backend service và REST API.","category":"java","status":"draft","published_at":"2026-09-10T10:00:00Z","price_cents":90000}
{"index":{"_id":"article-4"}}
{"title":"Lucene and Distributed Search","body":"Phrase query, wildcard, fuzzy matching và relevance scoring.","category":"search","status":"published","published_at":"2026-11-10T10:00:00Z","price_cents":200000}
~~~

Kiểm tra Bulk response, sau đó refresh:

~~~http
POST /fulltext-query-lab/_refresh
GET /fulltext-query-lab/_count
~~~

Kỳ vọng bốn document nếu tất cả item Bulk thành công.

### Bước 3 — Thử query_string AND/OR

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "(elasticsearch OR lucene) AND java",
      "fields": ["title^3", "body"]
    }
  }
}
~~~

Quan sát document khớp, field nào chứa term và score. Không chỉ nhìn số hit; hãy giải thích vì sao mỗi document khớp.

### Bước 4 — Thử phrase

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"spring data\"",
      "fields": ["title", "body"]
    }
  }
}
~~~

Thử thay bằng `"distributed search"` và quan sát khác biệt. Phrase dùng token position, không so nguyên văn bản.

### Bước 5 — Thử wildcard và fuzzy

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "elast*",
      "fields": ["title", "body"],
      "allow_leading_wildcard": false
    }
  }
}
~~~

Fuzzy:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "elastisearch~1",
      "fields": ["title", "body"],
      "fuzziness": "AUTO",
      "fuzzy_max_expansions": 25
    }
  }
}
~~~

So sánh số hit, thời gian và kết quả. Không mở rộng fuzzy/wildcard vô hạn chỉ để làm query có thêm hit.

### Bước 6 — Thử simple_query_string

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "\"spring data\" | elasticsearch -legacy",
      "fields": ["title^3", "body"],
      "default_operator": "or",
      "flags": "AND|OR|NOT|PREFIX|PHRASE|PRECEDENCE|ESCAPE|FUZZY|NEAR"
    }
  }
}
~~~

Thử thêm một biểu thức sai cú pháp có chủ đích và so sánh với `query_string`. Ghi nhận phần nào bị bỏ qua và vì sao UI cần mô tả rõ tập cú pháp hỗ trợ.

### Bước 7 — Tách full-text khỏi filter bảo mật/nghiệp vụ

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "simple_query_string": {
            "query": "java | kotlin",
            "fields": ["title", "body"],
            "default_operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "terms": { "category": ["java", "search"] } },
        {
          "range": {
            "published_at": {
              "gte": "2026-10-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

Document draft bị loại bởi filter do server tạo. Nếu ứng dụng có tenant hoặc ACL, thêm các filter tương ứng dựa trên identity đã xác thực, không nhận chúng từ query string của người dùng.

### Bước 8 — Validate cú pháp

~~~http
GET /fulltext-query-lab/_validate/query?explain=true
{
  "query": {
    "query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

Quan sát kết quả validate. Sau đó sửa dấu ngoặc và chạy lại. Đây là cách thực hành phân biệt cú pháp strict parser và simple parser.

### Bước 9 — Dọn index lab

~~~http
DELETE /fulltext-query-lab
~~~

Chỉ xóa index lab do bạn tạo trong môi trường phát triển, sau khi xác nhận không có dữ liệu cần giữ.

## 13. Tích hợp Java/Spring Data Elasticsearch

### 13.1. Khi nào dùng repository query?

Với tìm kiếm văn bản phổ thông, repository method hoặc query annotation có thể đủ. Với advanced search, cần quyết định rõ:

- Cho phép người dùng nhập cú pháp hay chỉ văn bản?
- Có dùng `simple_query_string` hay `query_string`?
- Field list, flags, boost và filter nào do server quản lý?
- Làm sao validate và xử lý lỗi parse?

Không để repository nhận một chuỗi JSON/DSL hoàn toàn tự do từ client HTTP.

### 13.2. Ví dụ query annotation (phụ thuộc phiên bản)

~~~java
import org.springframework.data.elasticsearch.annotations.Query;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ArticleRepository
        extends ElasticsearchRepository<ArticleDocument, String> {

    @Query("""
        {
          "query": {
            "simple_query_string": {
              "query": "?0",
              "fields": ["title^3", "body"],
              "default_operator": "and"
            }
          }
        }
        """)
    List<ArticleDocument> searchSimpleExpression(String expression);
}
~~~

Đây là **ví dụ phụ thuộc phiên bản Java/Spring Data** về annotation và cách thay tham số. Cần kiểm tra cách framework escape/serialize tham số `?0` trong bản đang dùng; không giả định placeholder bảo vệ cú pháp Query String. Nếu nhận input từ người dùng, vẫn phải kiểm soát expression và fields trước khi gọi repository.

### 13.3. Khi cần kiểm soát rõ hơn

Với Elasticsearch Java API Client, có thể tạo `SearchRequest` bằng query builder. Pseudocode:

~~~java
// PSEUDOCODE: cấu trúc minh họa, không phải API builder đảm bảo biên dịch mọi version.
SearchRequest request = SearchRequest.of(s -> s
    .index("fulltext-query-lab")
    .query(q -> q
        .bool(b -> b
            .must(m -> m
                .simpleQueryString(sq -> sq
                    .query(validatedExpression)
                    .fields("title^3", "body")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("status")
                    .value("published")
                )
            )
        )
    )
);
~~~

`validatedExpression` phải được kiểm tra theo cú pháp UI cho phép; `status=published` và field list do server quyết định. Tên builder/overload có thể thay đổi theo phiên bản Java API Client. Kiểm tra generated API và JSON cuối cùng được gửi tới cluster.

### 13.4. Tách parser khỏi lớp HTTP controller

Một cấu trúc ứng dụng rõ ràng:

1. Controller nhận chuỗi tìm kiếm và giới hạn độ dài.
2. Search expression validator kiểm tra ký tự/toán tử theo grammar được công bố.
3. Search service chọn query type và field allowlist.
4. Query builder tạo Query DSL có cấu trúc.
5. Security layer thêm tenant/ACL filters.
6. Repository/client thực thi, bắt lỗi parse/timeout và trả kết quả an toàn.

Không nên để một chuỗi raw từ URL đi thẳng tới Elasticsearch mà không có chính sách.

## 14. Checklist thiết kế Advanced Search

Trước khi đưa tính năng vào production, xác nhận:

- [ ] Người dùng có biết các toán tử được hỗ trợ và ví dụ cú pháp không?
- [ ] Dùng `match`/`multi_match` cho văn bản phổ thông?
- [ ] Nếu dùng `simple_query_string`, flags có giới hạn đúng nhu cầu?
- [ ] Nếu dùng `query_string`, đã xử lý parse error và escaping?
- [ ] Field allowlist rõ ràng, không mở wildcard field expansion tùy tiện?
- [ ] Filter tenant/ACL/status do server áp dụng độc lập?
- [ ] Có giới hạn input length, số term, wildcard, fuzzy, regex, phrase slop?
- [ ] Có deadline, rate limit và giới hạn concurrency?
- [ ] Có test analyzer và query trên dữ liệu tiếng Việt, Unicode, ký tự đặc biệt?
- [ ] Có theo dõi query latency, timeout, lỗi parse và tỷ lệ không kết quả?
- [ ] Có regression test khi mapping/analyzer/Elasticsearch version thay đổi?

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Query String trả lỗi parse | Thiếu ngoặc, dấu quote, ký tự đặc biệt chưa escape | Validate expression và trả lỗi cú pháp thân thiện |
| Simple query string trả kết quả rộng | Parser bỏ qua phần cú pháp sai | Giới hạn grammar và thông báo phần syntax hỗ trợ |
| `title:...` không hoạt động | Field không có trong allowlist/mapping hoặc cú pháp không phù hợp | Kiểm tra fields và mapping |
| Query tìm trên quá nhiều field | Không chỉ định `fields`, default field expansion rộng | Đặt fields rõ ràng |
| `term`/range trong Query String lỗi kiểu | Giá trị không parse theo mapping | Dùng DSL typed cho filter |
| Phrase query không ra kết quả | Token position/analyzer không khớp | Kiểm tra `_analyze`, phrase slop và mapping |
| Wildcard query chậm | Leading wildcard hoặc expansion lớn | Chặn leading wildcard, giới hạn pattern, cân nhắc prefix/ngram field |
| Fuzzy query quá nhiều kết quả | Fuzziness/expansions rộng | Giới hạn fuzziness và fuzzy max expansions |
| Input `C++` bị parse sai | Dấu `+` là toán tử | Escape đúng tầng hoặc dùng keyword exact field |
| User bỏ filter status/tenant | Filter được nhúng trong chuỗi người dùng | Tách filter bảo mật do server tạo |
| `lenient=true` che lỗi | Giá trị không parse được bị bỏ qua | Dùng typed Query DSL và log validation |
| Query String trên nested field sai | Query không đặt trong nested context | Dùng `nested` query |

## 16. Câu hỏi tự kiểm tra

1. Vì sao `query_string` có thể thất bại khi cú pháp sai còn `simple_query_string` thường bỏ qua phần sai?
2. Khi nào nên dùng `match` thay vì một trong hai query string?
3. Ý nghĩa của AND, OR, NOT, `+`, `-` và ngoặc trong Query String là gì?
4. Phrase query với `"spring boot"~2` khác exact string match như thế nào?
5. Wildcard `elast*` khác fuzzy `elastisearch~1` như thế nào?
6. Vì sao leading wildcard và regex có thể tạo query tốn tài nguyên?
7. Ký tự `+` trong `C++` cần escape thế nào trong query parser và JSON?
8. Tại sao chỉ định `fields` rõ ràng tốt hơn để default field wildcard trên index lớn?
9. `simple_query_string.flags` dùng để làm gì?
10. Vì sao `lenient=true` không nên được dùng như cách sửa lỗi mapping?
11. Vì sao tenant/ACL filters phải được xây ở server thay vì nằm trong chuỗi query?
12. Khi nào dùng Query DSL `range` thay cho range syntax trong query string?
13. `query_string` có tự giải quyết nested object semantics không?
14. Khi điều tra query sai, bạn sẽ dùng `_analyze`, `_validate/query`, `_explain` và `profile` vào lúc nào?

### Bài tập tình huống

Một cổng kiến thức cho phép hai nhóm người dùng: người đọc phổ thông và quản trị viên kỹ thuật. Người đọc chỉ nhập từ khóa/cụm từ; quản trị viên muốn dùng toán tử AND/OR, field selector và wildcard. Mọi tài liệu còn phải tuân theo tenant và ACL.

Hãy thiết kế:

1. Hai endpoint search với query type phù hợp cho từng nhóm.
2. Danh sách fields và boost cho title/body/tags.
3. Grammar/flags mà advanced search được phép dùng.
4. Cách escape các mã như `C++`, `node.js`, `SKU:001`.
5. Cách áp dụng tenant/ACL filters mà người dùng không thể loại bỏ.
6. Giới hạn wildcard/fuzzy/regex, input length, timeout và concurrency.
7. Test cú pháp sai, query rỗng, Unicode tiếng Việt, field không hợp lệ, truy vấn đắt và dữ liệu nested.
8. Dashboard theo dõi parse error, query latency, timeout, hit count và query bị từ chối.

Giải thích vì sao một query có cú pháp hợp lệ vẫn có thể không phù hợp để thực thi trong production.

## 17. Tài liệu tham khảo

- [Query string query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-query-string-query) — cú pháp Lucene, field, operator, wildcard, fuzzy, range và các tham số.
- [Simple query string query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-simple-query-string) — tập cú pháp đơn giản, flags và hành vi bỏ qua lỗi cú pháp.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — tìm kiếm toàn văn phổ thông.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query) — tìm trên nhiều field và boost.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — kết hợp must/filter/should/must_not.
- [Validate query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-validate-query) — kiểm tra query trước khi search.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — phân tích chi phí thực thi query.

**Tiêu chí hoàn thành:** Người học phân biệt được `query_string` và `simple_query_string`, viết và đọc được biểu thức tìm kiếm, escape ký tự đặc biệt đúng tầng, chọn fields/flags có kiểm soát, xử lý cú pháp sai và tách filter bảo mật khỏi input người dùng. Một advanced search chỉ sẵn sàng production khi cú pháp, quyền truy cập, giới hạn chi phí và chất lượng kết quả đều được kiểm thử.
