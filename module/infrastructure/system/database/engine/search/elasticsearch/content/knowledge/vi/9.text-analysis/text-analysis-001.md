# Analyzer gồm character filter, tokenizer và token filter

**Chương:** Phân tích văn bản  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Bối cảnh:** Elasticsearch sử dụng Apache Lucene để lập chỉ mục document, tìm kiếm toàn văn và chấm điểm độ liên quan. Analyzer là cầu nối giữa chuỗi văn bản của ứng dụng và các term mà Query DSL thực sự đối chiếu. Hiểu analyzer giúp thiết kế mapping, cải thiện relevance, kiểm soát chi phí index/search và tích hợp ổn định qua REST API, Java API Client hoặc Spring Data Elasticsearch.

## 1. Từ câu người dùng nhập đến term được tìm kiếm

Giả sử hệ thống tìm kiếm bài học nhận một document:

~~~json
{
  "id": "article-101",
  "title": "<h2>Học Elasticsearch: Tìm kiếm Toàn Văn</h2>",
  "category": "search"
}
~~~

Người dùng nhập **"tìm kiếm elasticsearch"**, trong khi tiêu đề chứa thẻ HTML, chữ viết hoa và dấu câu. Nếu so sánh hai chuỗi nguyên vẹn, chúng không giống nhau. Để tìm kiếm toàn văn hiệu quả, Elasticsearch thường dùng **analyzer** biến văn bản thành chuỗi token theo quy tắc đã định. Những token đó được dùng để xây dựng inverted index và phân tích truy vấn.

Một analyzer tùy biến thường có cấu trúc:

~~~mermaid
flowchart LR
    A["Chuỗi gốc: <h2>Học Elasticsearch: Tìm kiếm</h2>"] --> B["Character filter: bỏ thẻ HTML"]
    B --> C["Tokenizer: tách thành các token"]
    C --> D["Token filter: lowercase, chuẩn hóa, lọc token"]
    D --> E["Token stream"]
    E --> F["Lucene inverted index / phân tích câu truy vấn"]
~~~

Các giai đoạn luôn cần hiểu theo thứ tự:

1. **Character filters** xử lý **chuỗi ký tự trước khi tách từ**. Có thể không có bộ nào hoặc có nhiều bộ; chúng được áp dụng theo thứ tự khai báo.
2. **Tokenizer** biến chuỗi đã xử lý thành các token. Một analyzer dạng `custom` có **một tokenizer**.
3. **Token filters** xử lý **dòng token sau tokenizer**: đổi chữ hoa/thường, gộp hoặc bỏ dấu, xóa stop word, sinh synonym, stemming, v.v. Chúng cũng được áp dụng theo thứ tự.

**Kết quả cuối cùng không phải bản sao của chuỗi gốc**. Analyzer có thể thay đổi chữ, bỏ token, sinh nhiều token mới hoặc điều chỉnh vị trí token. Phải quan sát bằng `_analyze` để biết cấu hình cụ thể làm gì.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao character filter, tokenizer và token filter là ba giai đoạn riêng.
- So sánh `standard`, `whitespace`, `keyword` tokenizer và lựa chọn phù hợp với bài toán.
- Tạo analyzer tùy biến, gắn vào mapping `text`, sử dụng `_analyze` để xem token, position và offset.
- Phân biệt `analyzer` dùng lúc lập chỉ mục với `search_analyzer` dùng lúc chạy full-text query.
- Giải thích vai trò của `synonym_graph`, `asciifolding`, stop word, stemming và ảnh hưởng thứ tự token filter.
- Nhận ra giới hạn của các analyzer cơ bản với tiếng Việt; xác định cách kiểm thử chất lượng trên dữ liệu thật.
- Liên hệ analyzer với Query DSL, BM25, phrase search, highlight, kích thước index và chiến lược reindex.

## 2. Phân biệt rõ ba thành phần

| Thành phần | Nhận đầu vào | Tạo đầu ra | Ví dụ | Điều không phụ trách |
|---|---|---|---|---|
| **Character filter** | Chuỗi ký tự | Chuỗi đã biến đổi, có khả năng hiệu chỉnh offset | `html_strip`, `mapping`, `pattern_replace` | Không trực tiếp tạo danh sách token theo từ |
| **Tokenizer** | Chuỗi sau character filters | Chuỗi các token với metadata | `standard`, `whitespace`, `keyword`, `pattern` | Không phải bộ đồng nghĩa/stemming |
| **Token filter** | Token stream | Token stream đã xử lý, có thể thêm/bỏ token | `lowercase`, `asciifolding`, `stop`, `stemmer`, `synonym_graph` | Không xử lý văn bản theo cơ chế chuỗi trước tokenizer |

**Ví dụ trực giác:** Với `"<b>Café Search</b>"`, character filter `html_strip` có thể loại thẻ HTML; `standard` tokenizer tách văn bản thành hai token; `lowercase` biến chữ hoa thành chữ thường; `asciifolding` có thể biến `café` thành `cafe`.

Kết quả token ví dụ với pipeline đó có thể là:

~~~text
cafe
search
~~~

Đây là ví dụ cho một cấu hình cụ thể, không phải định nghĩa rằng mọi analyzer Elasticsearch đều tách và chuẩn hóa giống nhau.

## 3. Character filter: làm sạch chuỗi trước tokenizer

### 3.1. `html_strip`

Khi tài liệu đến từ CMS, mô tả sản phẩm hoặc bài học có thể chứa HTML. Character filter `html_strip` loại bỏ thẻ đánh dấu và xử lý một số HTML entity để tokenizer nhận phần văn bản.

~~~http
POST /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<p>Search <strong>Elasticsearch</strong> &amp; Lucene</p>"
}
~~~

Hãy kiểm tra `tokens[].token` trong response. Với ví dụ cơ bản, các token trọng tâm sẽ gồm `search`, `elasticsearch`, `lucene`; không nên dựa vào số lượng token chính xác của các dấu câu/entity nếu chưa quan sát kết quả trên phiên bản sử dụng.

**Lưu ý:** `html_strip` chỉ ảnh hưởng đến **văn bản dùng trong analysis**. Nó không tự làm sạch `_source`; ứng dụng vẫn cần cân nhắc việc làm sạch HTML để hiển thị an toàn và xử lý nội dung dữ liệu nguồn.

### 3.2. `mapping` character filter

`mapping` thay một chuỗi ký tự bằng một chuỗi khác **trước khi tokenizer chạy**. Nó có ích khi cần chuẩn hóa một số ký hiệu theo quy ước dữ liệu.

~~~http
POST /_analyze
{
  "char_filter": [
    {
      "type": "mapping",
      "mappings": [
        "æ => ae"
      ]
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Encyclopædia Elasticsearch"
}
~~~

Với phép thay này, từ chứa `æ` được đưa về dạng có `ae` trước khi tách token. Cấu hình mapping phải thể hiện rõ các phép biến đổi được phép; thay thế quá nhiều ký tự có thể làm mất sự khác biệt quan trọng giữa các mã, tên riêng hoặc thuật ngữ kỹ thuật.

### 3.3. `pattern_replace` character filter

`pattern_replace` sử dụng biểu thức chính quy để thay chuỗi trước tokenizer. Ví dụ thay dấu gạch dưới thành khoảng trắng:

~~~http
POST /_analyze
{
  "char_filter": [
    {
      "type": "pattern_replace",
      "pattern": "_",
      "replacement": " "
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Spring_Data Elasticsearch"
}
~~~

Mục đích là cho `Spring_Data` được phân tích theo quy ước cách từ của ứng dụng. Hãy thử chuỗi đầu vào có dấu gạch nối, dấu gạch dưới và mã kỹ thuật khác nhau rồi kiểm tra token thực tế.

Regex phức tạp có thể tiêu tốn CPU hoặc làm thay đổi **offset** ngoài ý muốn, ảnh hưởng highlight. Chỉ dùng các phép thay chuỗi thật cần thiết; thử với văn bản dài, Unicode và trường hợp biên.

### 3.4. Một analyzer có nhiều character filter

Character filters chạy tuần tự. Ví dụ:

~~~text
Input
  → html_strip
  → mapping
  → tokenizer
  → token filters
~~~

Thứ tự có thể ảnh hưởng kết quả: một phép mapping có thể tạo chuỗi mà bộ lọc sau nhận diện khác đi. Không coi character filter là bước “trang trí”; nó có thể thay đổi tập token được index và tìm kiếm.

## 4. Tokenizer: quyết định ranh giới giữa các token

Tokenizer là giai đoạn bắt buộc của analyzer tùy biến. Nó thường tạo mỗi token cùng với các metadata như **position**, **start_offset**, **end_offset**. Lucene dùng metadata này trong những thao tác như phrase/proximity search và highlight.

### 4.1. So sánh các tokenizer thường gặp

| Tokenizer | Tư duy hoạt động | Tình huống phù hợp | Rủi ro nếu chọn sai |
|---|---|---|---|
| `standard` | Phân đoạn Unicode theo quy tắc từ/chữ; xử lý dấu câu theo thuật toán | Văn bản tự nhiên nói chung | Không đồng nghĩa với tách từ ngữ nghĩa chuyên sâu cho mọi ngôn ngữ |
| `whitespace` | Tách tại khoảng trắng; phần lớn dấu câu còn nằm trong token | Dữ liệu đã chuẩn hóa khoảng trắng | `"search,"` có thể khác `"search"` |
| `keyword` | Giữ toàn bộ chuỗi thành một token | Trường hợp muốn xử lý nguyên chuỗi trong một analyzer | Không phù hợp nếu cần tìm từng từ riêng |
| `pattern` | Dùng regex để chọn ranh giới token | Mã hoặc định dạng có delimiter rõ ràng | Regex hoặc cách phân đoạn sai làm mất token mong muốn |
| `ngram` / `edge_ngram` | Tạo chuỗi con hoặc tiền tố tại tokenizer | Autocomplete và tìm một phần từ, sau khi cân nhắc thiết kế | Làm số token/index size tăng mạnh; không dùng vô điều kiện |

**Không nhầm `keyword` tokenizer với mapping field kiểu `keyword`.** Tokenizer là thành phần bên trong một analyzer; `keyword` field là kiểu mapping phục vụ so khớp chính xác và thường không chạy analyzer toàn văn theo cách `text` field làm.

### 4.2. Quan sát trực tiếp bằng Analyze API

Với cùng một chuỗi, đổi tokenizer:

~~~http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}

POST /_analyze
{
  "tokenizer": "whitespace",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}

POST /_analyze
{
  "tokenizer": "keyword",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}
~~~

Kết quả nên so theo **token text và số token**, sau đó kiểm tra position/offset:

- `standard` thường tách theo ranh giới từ và dấu câu phù hợp chuẩn Unicode.
- `whitespace` chỉ dựa trên khoảng trắng, nên những phần có dấu `-` hoặc `:` có thể giữ nguyên.
- `keyword` tạo một token chứa toàn bộ chuỗi, sau đó `lowercase` có thể đổi chữ hoa trong cả token đó.

Điểm quan trọng là **cùng input nhưng tokenizer khác có thể dẫn đến inverted index khác**. Nếu analyzer chỉ thay token ở bước token filter, không thể “sửa” một ranh giới từ bị tách sai theo mọi cách; cần xem lựa chọn tokenizer hoặc kiến trúc field.

### 4.3. Token không chỉ có phần `token`

Response mẫu rút gọn của `_analyze`:

~~~json
{
  "tokens": [
    {
      "token": "spring",
      "start_offset": 0,
      "end_offset": 6,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "data",
      "start_offset": 7,
      "end_offset": 11,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
~~~

Đây là **response minh họa cấu trúc metadata** của hai token, không gắn với ba request tokenizer phía trên. Ý nghĩa các trường:

- `token`: term được tạo.
- `position`: vị trí logic trong token stream, đặc biệt quan trọng với phrase và proximity query.
- `start_offset`, `end_offset`: vị trí ký tự của vùng văn bản liên quan, hỗ trợ highlight và các thao tác khác.
- `type`: loại token theo tokenizer.

Character filter có thể hiệu chỉnh offset để giữ liên hệ với văn bản gốc. Một token filter như stop word remover có thể bỏ token nhưng để lại khoảng cách position. Vì vậy nhìn mỗi `tokens[].token` có thể chưa đủ khi điều tra lỗi phrase/highlight.

## 5. Token filter: biến đổi dòng token sau khi tách

Sau tokenizer, token filters chạy theo thứ tự khai báo. Một số filter chỉ biến đổi văn bản token; một số xóa hoặc thêm token; một số tạo token graph nhiều nhánh. Đây là nơi quyết định các quy tắc chuẩn hóa của nhiều analyzer.

| Token filter | Hành vi điển hình | Tác động khi dùng |
|---|---|---|
| `lowercase` | Đưa token về chữ thường | `Search` và `search` thường trở thành cùng dạng |
| `asciifolding` | Quy đổi nhiều ký tự Latin có dấu sang dạng ASCII | Có thể tăng khả năng khớp không dấu nhưng làm mất khác biệt về dấu |
| `stop` | Bỏ những stop words đã định nghĩa | Giảm token thông dụng, nhưng có thể mất nghĩa hoặc ảnh hưởng phrase |
| `stemmer` | Biến đổi hình thái từ theo một ngôn ngữ | Có thể nối các biến thể từ; không đồng nghĩa với tách từ tiếng Việt |
| `synonym_graph` | Mở rộng/ánh xạ synonym trong token graph | Hỗ trợ các synonym nhiều từ trong search-time analysis |
| `unique` | Loại token trùng theo cách cấu hình | Giảm một số token trùng, nhưng cần xét vị trí và ngữ nghĩa |
| `edge_ngram` | Sinh các tiền tố của token | Hữu ích cho một số cách autocomplete nhưng tăng index size |

### 5.1. Thứ tự token filter tạo khác biệt

Ví dụ một pipeline:

~~~text
Input text: "Café AND Search"
→ standard tokenizer
→ lowercase
→ asciifolding
→ stop filter (giả sử khai báo stopword "and")
→ tokens: "cafe", "search"
~~~

Nếu đặt stop filter với danh sách từ chữ thường **trước** `lowercase`, `"AND"` có thể không bị loại theo danh sách `"and"`. Tương tự, synonym rules cần được chuẩn hóa nhất quán với token đầu vào. Vì thế cấu hình token filter nên được xem như một pipeline có thứ tự, không phải một tập cờ độc lập.

### 5.2. Bỏ dấu và hệ quả với tiếng Việt

Với từ như `"café"`, `asciifolding` thường tạo `"cafe"`. Nhưng tiếng Việt có những dấu và ký tự đặc thù, cách dùng từ ghép và nhiều cặp từ đổi nghĩa khi bỏ dấu. Không giả định `asciifolding` là giải pháp tìm kiếm tiếng Việt hoàn chỉnh.

Thực hành nên kiểm tra các cặp như:

| Đầu vào | Mục đích kiểm tra |
|---|---|
| `"cà phê"` / `"ca phe"` | Bỏ dấu và tính tương đương của câu hỏi |
| `"Đà Nẵng"` / `"Da Nang"` | Chuẩn hóa ký tự và tên riêng |
| `"lập trình"` / `"lap trinh"` | Từ ghép nhiều âm tiết |
| `"má"` / `"ma"` | Rủi ro mất phân biệt ý nghĩa khi bỏ dấu |
| `"Spring Boot"` / `"springboot"` | Từ kỹ thuật có/không có khoảng trắng |

Đối với ứng dụng có yêu cầu chất lượng cao, cần đánh giá bộ tokenizer/phân tích ngôn ngữ phù hợp, synonym domain-specific, ranking và dữ liệu mẫu của người dùng. Elasticsearch `standard` analyzer không mặc định có mô hình tách từ tiếng Việt theo nghĩa ngôn ngữ học.

### 5.3. Synonym và token graph

Giả sử người dùng gõ `"ES"` nhưng tài liệu lưu `"Elasticsearch"`. Một `synonym_graph` token filter ở **search analyzer** có thể giúp mở rộng truy vấn. Với synonym nhiều từ, token graph còn giúp giữ quan hệ vị trí cần thiết cho phrase query.

Không mở rộng synonym bằng cách biến mọi từ thành mọi từ gần nghĩa. `"java"` có thể là ngôn ngữ lập trình, đảo Java hoặc cà phê; synonym quá rộng có thể gây kết quả sai. Bộ synonym phải có chủ sở hữu, version, quy trình kiểm thử và cách cập nhật rõ ràng.

**Khuyến nghị thực hành:** Dùng `synonym_graph` khi phân tích truy vấn, đặc biệt với synonym nhiều token. Không tự áp dụng `synonym_graph` vào index analyzer nếu chưa hiểu giới hạn của token graph tại thời điểm lập chỉ mục.

## 6. Thiết kế analyzer tùy biến và mapping cho một index

Dự án lab là dịch vụ tìm bài viết kỹ thuật. Yêu cầu:

- `title` và `body` dùng tìm kiếm toàn văn.
- `category` dùng filter/aggregation chính xác.
- `title.raw` giữ nguyên chuỗi để so khớp hoặc sắp xếp theo nhu cầu.
- Tên viết hoa/thường và một số dấu tiếng Latin được chuẩn hóa khi search.
- Search chấp nhận viết tắt `es` như một synonym của `elasticsearch`.

### 6.1. Khai báo custom analyzer

~~~http
PUT /text-analysis-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "tech_synonyms_v1": {
          "type": "synonym_graph",
          "synonyms": [
            "es, elasticsearch"
          ]
        }
      },
      "analyzer": {
        "article_index_v1": {
          "type": "custom",
          "char_filter": ["html_strip"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "article_search_v1": {
          "type": "custom",
          "char_filter": ["html_strip"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding", "tech_synonyms_v1"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "article_index_v1",
        "search_analyzer": "article_search_v1",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_index_v1",
        "search_analyzer": "article_search_v1"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

**Giải thích:**

- `article_index_v1` chạy `html_strip → standard → lowercase → asciifolding`; dùng khi index các field `text`.
- `article_search_v1` thêm `tech_synonyms_v1` sau các bước chuẩn hóa để các biến thể `es` và `elasticsearch` có thể được mở rộng khi tìm kiếm.
- `search_analyzer` được dùng ở lúc phân tích truy vấn toàn văn thích hợp. `analyzer` là analyzer dùng cho indexing (và mặc định có thể được dùng cho search nếu không khai báo `search_analyzer`).
- `category` là `keyword`, thuận tiện cho `term`, filter và `terms` aggregation; không cần custom analyzer toàn văn.
- `title.raw` là multi-field `keyword`, có cách biểu diễn khác với `title`: thẻ HTML hoặc dấu trong chuỗi nguyên gốc có thể vẫn ảnh hưởng phép so khớp chính xác ở `title.raw`.
- `number_of_shards: 1`, `number_of_replicas: 0` chỉ phù hợp môi trường lab một node; thiết kế production cần tính đến khả năng chịu lỗi và dung lượng.

Tên analyzer `article_index_v1` và `article_search_v1` được version hóa có chủ đích để việc đổi quy tắc phân tích sau này dễ quản lý. Chúng không phải tên analyzer có sẵn của Elasticsearch.

### 6.2. Tại sao tạo analyzer trong settings trước?

Field `title` tham chiếu hai analyzer bằng tên. Khi index được tạo, Elasticsearch cần phân giải được cấu hình analyzer/token filter đã tham chiếu. Nếu tên không tồn tại hoặc cấu hình synonym không hợp lệ, yêu cầu tạo index có thể thất bại.

Cấu hình index template hoặc component template ở hệ thống thật nên đảm bảo **analysis settings và mapping liên quan được áp dụng cùng nhau** khi index mới được tạo.

## 7. Dùng `_analyze` để kiểm chứng từng tầng

API `_analyze` là công cụ quan trọng nhất trong giai đoạn thiết kế analyzer. Nó cho phép dùng một analyzer hiện có, analyzer được khai báo trên field, hoặc thử trực tiếp sự kết hợp character filter/tokenizer/token filter.

### 7.1. Kiểm tra index analyzer

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_index_v1",
  "text": "<h2>Café Elasticsearch &amp; Lucene</h2>",
  "explain": true
}
~~~

Kiểm tra:

1. Các thẻ HTML có được loại khỏi token text?
2. Từ viết hoa có thành chữ thường?
3. `Café` có thành `cafe`?
4. Có đúng ranh giới token bạn muốn? Token nào đã bị loại?
5. `start_offset`/`end_offset` và `position` có hợp lý?

`explain: true` giúp xem chi tiết hơn về quá trình phân tích theo khả năng API/phiên bản đang sử dụng, nhưng không tự bảo đảm analyzer phù hợp nghiệp vụ.

### 7.2. Kiểm tra search analyzer

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_search_v1",
  "text": "ES",
  "explain": true
}
~~~

Khi `lowercase` xử lý `ES` thành `es`, `synonym_graph` có thể bổ sung tuyến token tương đương với `elasticsearch`. Hãy đọc response thực tế để xác minh token và position graph, không chỉ suy từ cấu hình.

Đối chiếu với:

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_index_v1",
  "text": "ES"
}
~~~

Index analyzer không có synonym filter nên chỉ phản ánh các bước cơ bản. Sự khác biệt này là chủ đích: dữ liệu index giữ tập term đơn giản hơn, còn truy vấn có thể mở rộng theo từ đồng nghĩa.

### 7.3. Kiểm tra theo field mapping

~~~http
POST /text-analysis-lab/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch"
}
~~~

Khi chỉ định `field` trong index, Analyze API có thể dựa vào analyzer của field đã khai báo. Đối với hệ thống có cả `analyzer` và `search_analyzer`, nên **gọi rõ tên analyzer** như hai ví dụ trên khi cần so sánh chính xác index-time và search-time behavior.

### 7.4. So sánh thiết kế trên cùng một bộ input

| Input cần thử | Index analyzer | Search analyzer | Điều cần kiểm chứng |
|---|---|---|---|
| `"<p>Elasticsearch</p>"` | Bỏ HTML, tạo token từ text | Tương tự rồi xử lý synonym | Không tạo token từ tên thẻ HTML |
| `"Café"` | Chuẩn hóa chữ và dấu | Tương tự | Đánh đổi giữa tìm có/không dấu |
| `"ES"` | Token dạng `es` | `es` và tuyến synonym | Query viết tắt có thể tìm đúng tài liệu |
| `"Spring Boot"` | Phân tách theo tokenizer | Phân tách tương tự | Hai token không tự khớp `springboot` |
| `"Đà Nẵng"` | Phụ thuộc Unicode tokenizer/filter | Tương tự | Thực nghiệm trên tiếng Việt, không đoán trước |
| `"R&D"` | Ranh giới tùy tokenizer | Tương tự | Không vô tình đánh mất mã thuật ngữ |

Mỗi lần thay filter cần lưu kết quả phân tích của các truy vấn mẫu để so sánh. Một thay đổi làm tốt case `"Café"` nhưng làm hỏng mã sản phẩm có dấu hoặc tên riêng cũng cần được ghi nhận.

## 8. Quan sát tác động đến index và Query DSL

### 8.1. Tạo một số document

~~~http
PUT /text-analysis-lab/_doc/article-101
{
  "title": "<h2>Học Elasticsearch Cơ Bản</h2>",
  "body": "Tìm hiểu cách xây dựng index và sử dụng Query DSL.",
  "category": "search",
  "published_at": "2026-11-10T10:00:00Z"
}

PUT /text-analysis-lab/_doc/article-102
{
  "title": "Café và tìm kiếm toàn văn",
  "body": "Phân tích văn bản giúp xử lý chữ hoa, dấu và token.",
  "category": "analysis",
  "published_at": "2026-11-11T10:00:00Z"
}

POST /text-analysis-lab/_refresh
~~~

Gọi `_refresh` ở đây nhằm làm lab dễ tái hiện. Trong production, không ép refresh sau từng document vì có thể làm giảm throughput và tạo nhiều segment nhỏ.

### 8.2. `match` dùng analyzer của field

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "ES"
      }
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
~~~

Vì `title` có search analyzer chứa synonym `es, elasticsearch`, query `"ES"` có thể tìm tài liệu `article-101` chứa `Elasticsearch`. Nếu kết quả khác kỳ vọng, cần kiểm tra output của `_analyze`, mapping hiệu lực và query được thực thi.

### 8.3. `term` trên `keyword` khác `match` trên `text`

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "term": {
      "category": {
        "value": "search"
      }
    }
  }
}
~~~

Query trên lọc theo keyword chính xác. Không dùng `term` trực tiếp trên `title` để thay thế `match` một cách tùy tiện, vì `term` không phân tích chuỗi truy vấn theo cách của full-text `match`. Ví dụ, `term` với `"Elasticsearch"` có thể không khớp term `"elasticsearch"` trong field text đã lowercase.

Nếu muốn đối sánh nguyên vẹn một tiêu đề, có thể truy vấn `title.raw` như keyword (với các điều kiện `ignore_above` phù hợp):

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "term": {
      "title.raw": {
        "value": "<h2>Học Elasticsearch Cơ Bản</h2>"
      }
    }
  }
}
~~~

`title.raw` lưu giá trị keyword nguyên chuỗi; vì thế mẫu có thẻ HTML được dùng ở đây để minh họa sự khác biệt giữa text analysis và exact match. Để không phụ thuộc vào HTML người dùng nhập, ứng dụng thực tế thường có bước chuẩn hóa dữ liệu nguồn/field riêng trước khi index.

### 8.4. Analyzer ảnh hưởng đến scoring như thế nào?

BM25 và các thuật toán relevance dùng thông tin thuật ngữ, tần suất và độ dài field. Khi analyzer gộp nhiều biến thể thành một term, **document frequency** và **term frequency** của những term đó có thể khác; kết quả ranking có thể thay đổi.

Ví dụ, nếu analyzer loại từ `"java"` như stop word trong một hệ thống tìm kiếm lập trình, query về Java có thể mất tín hiệu quan trọng. Nếu synonym biến `"spring"` thành nhiều nghĩa không liên quan, tập kết quả mở rộng quá mức.

Vì vậy chất lượng analyzer phải được đo bằng bộ truy vấn đại diện và nhãn liên quan, cùng các chỉ số như Precision@k/NDCG@k khi có dữ liệu đánh giá. **Không thể kết luận analyzer tốt chỉ vì một ví dụ `_analyze` trả token hợp lệ.**

## 9. Analyzer khi lập chỉ mục và khi tìm kiếm

Hai thời điểm này không giống nhau:

~~~mermaid
flowchart TB
    subgraph INDEX["Index time"]
      I1["Document JSON"] --> I2["Field mapping: analyzer"]
      I2 --> I3["Token stream"]
      I3 --> I4["Lucene inverted index"]
    end
    subgraph SEARCH["Search time"]
      S1["Người dùng nhập query"] --> S2["Query DSL: search_analyzer"]
      S2 --> S3["Query terms / token graph"]
      S3 --> S4["So khớp với inverted index"]
    end
    I4 --> S4
    S4 --> R["Hits + _score"]
~~~

| Khía cạnh | Index-time analyzer | Search-time analyzer |
|---|---|---|
| Nguồn văn bản | Giá trị field của document | Chuỗi query, tùy loại Query DSL |
| Nơi khai báo | `analyzer` trên field `text` và settings index | `search_analyzer` trên field hoặc một số tùy chọn query |
| Đầu ra | Term được đưa vào cấu trúc chỉ mục | Term/graph dùng để tìm trong chỉ mục |
| Thay đổi sau khi đã có document | Thường cần index mới và reindex để thay token cũ | Một số cấu hình có thể đổi bằng mapping/update hoặc cơ chế synonym phù hợp, nhưng cần kiểm tra phiên bản |
| Rủi ro | Bỏ hoặc gộp từ làm mất dữ liệu tìm kiếm đã lưu | Mở rộng truy vấn quá nhiều làm giảm precision hoặc tăng chi phí |

**Điều kiện cốt lõi:** Cần có cách để term mà search analyzer tạo ra khớp với term đã index. Nếu index analyzer bỏ dấu nhưng search analyzer giữ nguyên dấu, hoặc một bên stem và bên kia không, có thể phát sinh truy vấn không tìm được dữ liệu.

### Index analyzer khác search analyzer khi nào?

Các trường hợp có chủ đích thường gặp:

- **Synonym lúc search:** muốn cập nhật bộ đồng nghĩa theo truy vấn mà không lập lại toàn bộ dữ liệu, nếu cách quản lý synonym/version cho phép.
- **Autocomplete:** một field có thể sinh edge n-gram khi index nhưng search analyzer chỉ phân tích từ nhập bình thường, tránh tiếp tục sinh mọi tiền tố lúc tìm kiếm.
- **Điều chỉnh chuẩn hóa:** cần chọn mức chuẩn hóa phù hợp giữa tài liệu và câu truy vấn, nhưng phải kiểm tra tính tương thích term.

Không nên tạo hai analyzer khác nhau chỉ vì có hai thuộc tính trong mapping. Nếu không có lý do rõ, dùng cùng analyzer ở hai phía giúp giảm rủi ro mất recall.

### Thay index analyzer và chuyện reindex

Các token đã được ghi vào Lucene không tự thay đổi khi sửa cấu hình. Với field đã tồn tại, việc thay đổi analyzer dùng cho indexing thường đòi tạo index mới, thiết lập mapping/analyzer mới, reindex và chuyển alias ứng dụng. Một số setting hoặc search analyzer có cơ chế cập nhật riêng nhưng phải đối chiếu tài liệu của phiên bản đang chạy.

Quy trình tổng quát:

1. Xây `article_index_v2` và `article_search_v2` trên một index thử.
2. Chạy `_analyze` với tập case tiếng Việt, từ viết tắt, lỗi gõ, câu có HTML.
3. Reindex dữ liệu vào index phiên bản mới, đồng bộ thay đổi phát sinh.
4. So sánh các query `match`, `match_phrase`, filter, aggregation, ranking và độ trễ.
5. Chuyển alias đọc khi index mới đủ dữ liệu, kiểm chứng quyền truy cập, có kế hoạch quay lui.

## 10. Normalizer của keyword khác analyzer của text

Field `text` cần tokenizer và thường tạo nhiều term để tìm toàn văn. Field `keyword` dùng nguyên giá trị để filter, sort và aggregation. Nếu muốn keyword không phân biệt chữ hoa/thường, Elasticsearch cung cấp **normalizer** cho các loại keyword phù hợp.

Ví dụ trong một index khác:

~~~http
PUT /text-normalizer-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_norm": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "code": {
        "type": "keyword",
        "normalizer": "lowercase_norm"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
~~~

**Normalizer không có tokenizer** và phải tạo ra một token cho giá trị keyword. Nó có thể sử dụng một số character/token filter được hỗ trợ, nhưng không phải mọi token filter của analyzer đều hợp lệ với normalizer. Ví dụ `stop` hoặc graph synonym không thể tùy tiện thêm vào normalizer của keyword.

Khác biệt:

| Yêu cầu | Thiết kế thường phù hợp |
|---|---|
| Tìm các từ trong tiêu đề, mô tả | `text` + analyzer |
| Đối chiếu ID hoặc mã phân biệt hoa/thường | `keyword` |
| So khớp code không phân biệt hoa/thường theo quy tắc chuẩn | `keyword` + normalizer |
| Một field vừa full-text vừa sort/aggregate | Multi-field `text` và `keyword` |
| Tìm tiền tố hoặc gợi ý khi nhập | Thiết kế autocomplete có kiểm thử, không lạm dụng analyzer toàn văn |

Không dùng `fielddata=true` trên mọi field text để giải quyết một nhu cầu sort/aggregation thông thường; cấu hình đó có thể tạo áp lực heap. Multi-field keyword/doc values thường phù hợp hơn cho exact sort/aggregation.

## 11. Analyzer và tiếng Việt: những quyết định cần thử nghiệm

Tiếng Việt có dấu thanh, dấu phụ, từ ghép gồm nhiều âm tiết và từ chuyên môn pha tiếng Anh. Phép tách khoảng trắng có thể cho các token khác với đơn vị từ có ý nghĩa.

Ví dụ query `"cơ sở dữ liệu"` có thể được tách thành nhiều âm tiết riêng; việc cần khớp như một khái niệm hay cần phân tích rộng phụ thuộc sản phẩm. Tương tự, `"bảo mật"`, `"lập trình"`, `"Đà Nẵng"` và các tên sản phẩm có mã `"AB-123"` cần được đối chiếu bằng dữ liệu thực.

Các câu hỏi nên trả lời trước khi chọn analyzer:

- Có cần hỗ trợ **truy vấn không dấu** nhưng vẫn giữ khả năng phân biệt từ có dấu?
- Những cụm từ chuyên ngành nào nên được coi là đơn vị, có synonym hoặc cần boost khi tìm chính xác?
- Dữ liệu có chứa nhiều tên tiếng Anh, Java package/class, URL, mã sản phẩm hay log?
- Có cần bắt lỗi gõ sai, autocomplete, tìm tiền tố hay chỉ tìm văn bản đầy đủ?
- Các phép filter/aggregation cần theo giá trị gốc hay một dạng đã chuẩn hóa?

### Thiết kế multi-field để giữ nhiều dạng tín hiệu

Một cách tiếp cận là dùng field gốc cho tín hiệu văn bản và field phụ cho phiên bản đã chuẩn hóa. Ví dụ minh họa mappings của một index **mới** có định nghĩa `article_index_v1`:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "article_index_v1"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

`article_index_v1` phải được định nghĩa trong `settings.analysis` của index mới; đây chỉ là trích đoạn mapping, không phải request tạo index độc lập đã đầy đủ.

Khi tìm kiếm, có thể thử:

~~~http
GET /your-index-with-multifield/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

Tên `your-index-with-multifield` là placeholder: chỉ chạy khi bạn đã tạo index đúng mapping. `title` giữ tín hiệu được phân tích bằng `standard`, `title.folded` phục vụ tìm không dấu theo analyzer tùy biến và `title.raw` phục vụ exact match/sort. Boost `title^3` chỉ là một thử nghiệm; cần đánh giá chất lượng trước khi đưa vào production.

**Không có analyzer tiếng Việt “đúng cho mọi sản phẩm”.** Hãy xây bộ query có nhãn, đo recall/precision, kiểm tra tokenizer/plugin theo version và xác minh tính ổn định khi nâng cấp Elasticsearch.

## 12. Chi phí vận hành và bảo mật liên quan đến analyzer

Analyzer ảnh hưởng trực tiếp đến số term trong inverted index, kích thước segment và số lượng token phải xử lý khi search. Khi thiết kế, cần quan sát:

| Thay đổi | Lợi ích dự kiến | Rủi ro / cần đo |
|---|---|---|
| Bỏ HTML bằng character filter | Term phản ánh nội dung người đọc thấy | Offset/highlight, text bị thay đổi ngoài ý muốn |
| `lowercase` | Tăng khả năng khớp khác chữ hoa/thường | Mất phân biệt nếu có mã phân biệt case |
| `asciifolding` | Hỗ trợ nhiều biến thể không dấu | Gộp các từ khác nghĩa, tăng false positives |
| `stop` | Loại bớt từ rất thường gặp | Mất các từ mang nghĩa trong truy vấn ngắn; phrase/proximity chịu ảnh hưởng |
| `stemmer` | Gộp một số biến thể hình thái từ | Gộp sai nghĩa, đặc biệt khi chọn sai ngôn ngữ |
| `synonym_graph` lúc search | Mở rộng truy vấn với viết tắt/đồng nghĩa | Nhiều đường token graph, query phức tạp và giảm precision |
| `edge_ngram` lúc index | Autocomplete theo tiền tố | Tăng số term, đĩa và thời gian indexing |

Đo đạc cần bao gồm:

1. **Chất lượng:** Các truy vấn thật có kết quả liên quan ở top-k? Có thêm false positive?
2. **Hiệu năng:** p50/p95/p99 search latency, tốc độ indexing, bulk throughput và CPU?
3. **Lưu trữ:** Dung lượng index, số term/segment và ảnh hưởng merge?
4. **Tính đúng dữ liệu:** Analyzer có tương thích với mapping, synonym, các phiên bản index và alias đang đọc?
5. **Bảo mật:** Nội dung nguồn có thể chứa dữ liệu nhạy cảm; `_analyze` và log debug không nên ghi lại toàn bộ văn bản nhạy cảm. Việc strip HTML không phải cơ chế phân quyền hay lọc nội dung độc hại trong ứng dụng.

Không thay analyzer để “chữa” mọi truy vấn chậm. Một search có thể chậm vì Query DSL, số shard, pagination sâu, heap, I/O hoặc điều kiện cluster dù analyzer được cấu hình hợp lý.

## 13. Quy trình chẩn đoán khi kết quả tìm kiếm sai

Khi người dùng báo “nhập không dấu không thấy bài có dấu” hoặc “tìm viết tắt không ra tài liệu”, phân tích theo thứ tự:

1. **Xác minh concrete index và alias** ứng dụng đang truy vấn. Alias có thể đang trỏ index v1 thay vì v2 đã đổi analyzer.
2. **Đọc mapping thực tế** bằng `GET /{index}/_mapping` để biết field là `text`, `keyword`, analyzer và search analyzer.
3. **Đọc settings thực tế** bằng `GET /{index}/_settings` để xác minh tên analyzer và filter.
4. **Gọi `_analyze`** với văn bản được index và chuỗi truy vấn, so token, position và offset.
5. **Kiểm tra document trong `_source`** và quá trình ingest có chuẩn hóa, bỏ HTML hoặc đổi encoding trước khi index không.
6. **Kiểm tra Query DSL**: `match`, `multi_match`, `match_phrase`, `term` khác nhau; xem field nào được query và boost nào được áp dụng.
7. **Đo và so sánh relevance** bằng `_explain` hoặc profile khi cần, đồng thời đánh giá bộ câu hỏi có nhãn.
8. **Kiểm tra lifecycle index**: nếu mapping/analyzer thay đổi, các document cũ đã được reindex chưa; đã refresh và alias switch đúng chưa?

Các lệnh hữu ích:

~~~http
GET /text-analysis-lab/_mapping
GET /text-analysis-lab/_settings

GET /text-analysis-lab/_termvectors/article-101
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": true
}

GET /text-analysis-lab/_explain/article-101
{
  "query": {
    "match": {
      "title": "ES"
    }
  }
}
~~~

`_termvectors` có thể giúp xem term và metadata của một document theo khả năng lưu/tạo term vectors trên field; `_explain` giải thích cách query tính điểm cho một document cụ thể. Các API này có chi phí; dùng để điều tra có mục đích, không chạy cho mọi yêu cầu người dùng.

### Bảng lỗi điển hình

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh |
|---|---|---|
| Query không dấu không khớp text có dấu | Index/search analyzer chuẩn hóa khác nhau | `_analyze` hai phía, mapping và dữ liệu thực |
| Query viết tắt không ra kết quả | Chưa có synonym, synonym filter sai thứ tự hoặc query không dùng search analyzer | `_analyze` search analyzer và query `match` |
| `term` trên field text trả rỗng | Query term chưa được phân tích; term index đã lowercase/stem | Thử `match` trên text hoặc `term` trên keyword |
| Phrase query sai | Token position bị thay đổi bởi stop/synonym hoặc tokenizer | Xem position graph và `match_phrase` |
| Highlight đoạn lạ | Character filter thay offsets hoặc source chứa HTML | So `start_offset`/`end_offset` và nội dung gốc |
| Aggregation trên `title` lỗi/tốn RAM | Field text không phù hợp làm facet/sort trực tiếp | Dùng `title.raw` hoặc field keyword riêng |
| Sau khi sửa analyzer, kết quả không đổi | Index cũ chưa reindex; ứng dụng vẫn trỏ alias cũ | Kiểm tra settings/mapping trên index thật |
| Index tăng dung lượng quá nhanh | Ngram, synonym ở indexing hoặc dữ liệu dư thừa | Đo số term, index size, tốc độ ghi/merge |

## 14. Bài thực hành củng cố

Thực hiện trên `text-analysis-lab` đã tạo ở mục 6:

1. Gọi `_analyze` với `"Café"`, `"Đà Nẵng"`, `"Spring-Boot"`, `"ES"` và chuỗi HTML; ghi lại token, position và offset của hai analyzer.
2. Thay tokenizer trong một yêu cầu `/_analyze` **tạm thời** từ `standard` thành `whitespace` rồi `keyword`. Giải thích vì sao tập token thay đổi.
3. Thử thêm một `stop` token filter trong yêu cầu inline analyzer, không thay mapping của index, để thấy token bị bỏ và position có thể thay đổi.
4. Chạy `match` cho `title: "ES"`; giải thích vai trò của `synonym_graph` trong search analyzer.
5. So sánh `match` trên `title` với `term` trên `title.raw`. Tại sao `<h2>...</h2>` có thể ảnh hưởng kết quả exact match?
6. Tạo một bộ 10–20 truy vấn kỹ thuật/tiếng Việt có kết quả mong đợi và ghi lại ít nhất ba trường hợp analyzer hiện tại chưa đáp ứng.
7. Thiết kế `article_index_v2` trên index riêng, thử thay đổi folding hoặc cách tách từ, so sánh ranking và độ trễ trước/sau thay đổi.

**Điều kiện đạt:** Không chỉ nhìn thấy vài hit. Người học cần chỉ rõ token nào được index, token nào được tạo lúc search, vì sao chúng khớp hoặc không khớp, và các hệ quả đối với relevance, dung lượng và khả năng thay mapping.

### Dọn dữ liệu thử

~~~http
DELETE /text-analysis-lab
DELETE /text-normalizer-lab
~~~

Chỉ chạy trên **index lab do bạn tạo** trong môi trường thử nghiệm, sau khi kiểm tra tên và chắc chắn không còn dữ liệu cần giữ. Đây không phải quy trình xóa index production.

## 15. Câu hỏi tự kiểm tra

1. Thứ tự của ba giai đoạn trong custom analyzer là gì? Có thể thay tokenizer bằng hai tokenizer nối tiếp không?
2. Character filter `html_strip` và token filter `lowercase` khác nhau ở dữ liệu đầu vào và đầu ra như thế nào?
3. Tại sao cùng chuỗi `"Spring-Boot: Search API"` lại có token khác với `standard`, `whitespace` và `keyword` tokenizer?
4. `position` và `offset` được dùng để giải quyết những loại truy vấn/trình bày nào?
5. Vì sao `stop` đặt trước `lowercase` có thể cho kết quả khác khi stopword được khai báo ở chữ thường?
6. Vì sao không thể mặc định `asciifolding` là lời giải toàn diện cho tìm kiếm tiếng Việt?
7. Khi nào dùng `synonym_graph` trong search analyzer? Điểm rủi ro khi mở rộng đồng nghĩa quá rộng là gì?
8. Field `text` với analyzer và field `keyword` với normalizer khác nhau ra sao?
9. Nếu thay analyzer index-time của `title`, vì sao document đã có thường cần reindex?
10. Query `term` không khớp `"Elasticsearch"` trên field đã index term `"elasticsearch"`. Nguyên nhân có thể là gì?
11. Analyzer ảnh hưởng BM25 và độ lớn index qua những cơ chế nào?
12. Bạn sẽ kiểm tra các API và chỉ số gì trước khi kết luận analyzer là nguyên nhân khiến search chậm?

### Bài tập tình huống

Một website học lập trình có 200.000 bài, dữ liệu chứa tiếng Việt, tên công nghệ tiếng Anh, đoạn HTML và các từ viết tắt như `ES`, `JVM`, `API`. Người dùng hay gõ không dấu, và nhóm phát triển muốn thêm autocomplete. Sau khi thử bật `edge_ngram` rộng trên mọi field, index tăng dung lượng đáng kể và một số truy vấn ngắn cho thứ hạng kém.

Hãy viết đề xuất thiết kế gồm: analyzer index/search cho `title`, `body` và một multi-field dành riêng autocomplete; chiến lược đồng nghĩa có kiểm soát; cách kiểm tra tiếng Việt có/không dấu; bộ query đánh giá trước/sau; các số liệu index size, merge, p95 search và indexing throughput; quy trình thử index v2, reindex và chuyển alias. Giải thích vì sao tạo quá nhiều token hoặc gộp tất cả biến thể vào cùng một field có thể làm giảm chất lượng kết quả.

**Tiêu chí hoàn thành bài học:** Tự tạo được custom analyzer gồm **character filter → tokenizer → token filter**, xác minh bằng `_analyze`, giải thích đúng sự khác nhau giữa index analyzer và search analyzer, và áp dụng mapping/Query DSL có kiểm chứng trên bộ dữ liệu thử. Hiệu quả của bất kỳ chiến lược analyzer nào phải được đánh giá trên phiên bản Elasticsearch, ngôn ngữ và dữ liệu nghiệp vụ cụ thể trước khi đưa vào production.
