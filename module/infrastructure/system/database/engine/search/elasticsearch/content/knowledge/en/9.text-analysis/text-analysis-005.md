# Tạo custom analyzer và cấu hình search_analyzer

## Mục tiêu bài học

Trong chương **Phân tích văn bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, analyzer quyết định chuỗi văn bản được biến thành những **term** nào trước khi đưa vào chỉ mục Lucene và trước khi thực thi phần lớn truy vấn toàn văn. Cấu hình đúng analyzer ảnh hưởng trực tiếp tới khả năng tìm thấy document, tính phù hợp của kết quả, lượng dữ liệu chỉ mục và hành vi Query DSL.

Sau bài học, bạn có thể:

1. Mô tả pipeline **character filter → tokenizer → token filters** và phân biệt token với văn bản nguồn.
2. Tạo một **custom analyzer** bằng `settings.analysis`, kết hợp các thành phần có sẵn của Elasticsearch.
3. Gán `analyzer` cho field `text` khi lập chỉ mục và `search_analyzer` cho field đó khi phân tích truy vấn.
4. Giải thích khi nào index-time analyzer và search-time analyzer nên giống nhau, khi nào có lý do để khác nhau.
5. Tạo `synonym_graph` dùng ở **search time** để mở rộng từ đồng nghĩa mà không thêm từ đồng nghĩa vào mọi document lúc index.
6. Kiểm chứng từng bước bằng `_analyze`, `_mapping`, `_search` và phân biệt `match` với `term`.
7. Nhận diện các lỗi thường gặp với dấu tiếng Việt, vị trí token, field `keyword`, thay đổi analyzer và quản lý synonym.

Bài dùng Elasticsearch REST API trong Kibana Dev Tools. Kiến thức có thể áp dụng khi phát triển Java hoặc Spring Data Elasticsearch và làm nền cho Query DSL, relevance scoring, aggregation, vector search và tối ưu truy vấn. Bài không giả định một phiên bản cụ thể; khi dùng plugin tokenizer hoặc tính năng quản lý synonym đặc thù, cần kiểm tra tài liệu cho phiên bản Elasticsearch thực tế.

## 1. Vì sao không tìm trực tiếp trên chuỗi JSON?

Giả sử ứng dụng lập chỉ mục document:

```json
{
  "sku": "BOOK-001",
  "title": "Học Elasticsearch Căn Bản",
  "category": "search"
}
```

Người dùng lại tìm:

- `elasticsearch`, viết thường.
- `ES`, tên viết tắt trong ngữ cảnh sản phẩm của ứng dụng.
- `hoc elasticsearch`, không dấu.
- `Elasticsearch căn bản`, một cụm từ.

Nếu chỉ so sánh nguyên chuỗi, nhiều truy vấn sẽ thất bại mặc dù người dùng muốn tìm cùng một nội dung. Elasticsearch hỗ trợ **text analysis** để chuẩn hóa văn bản thành term có thể tra cứu qua chỉ mục đảo.

Ví dụ, với analyzer có chuẩn hóa chữ thường và bỏ dấu, giá trị `"Học Elasticsearch Căn Bản"` có thể thành:

```text
Input:  Học Elasticsearch Căn Bản
Terms: hoc | elasticsearch | can | ban
```

Đây là minh họa từ một pipeline cụ thể; không phải cam kết mọi analyzer đều tạo ra danh sách này. Tokenizer và token filter được chọn sẽ quyết định term thực tế.

Khi index, những term trên được lưu vào cấu trúc tìm kiếm của Lucene. Khi truy vấn `match`, Elasticsearch cũng phân tích chuỗi người dùng theo analyzer thích hợp rồi tìm những term phù hợp.

**Điểm then chốt:** analyzer tạo **cách biểu diễn phục vụ tìm kiếm**; nó không nhất thiết thay đổi chuỗi gốc trong `_source`. Ứng dụng có thể tìm theo `hoc` nhưng vẫn hiển thị `"Học"` có dấu trong kết quả.

## 2. Cấu trúc một analyzer

Một analyzer kết hợp các bước theo thứ tự:

1. **Character filters (tùy chọn):** xử lý chuỗi ký tự trước khi tách token, chẳng hạn loại markup HTML hoặc thay một mẫu ký tự bằng chuỗi khác.
2. **Tokenizer (bắt buộc với analyzer dạng custom thông thường):** chia chuỗi thành token, đồng thời xác lập vị trí và offset của token.
3. **Token filters (tùy chọn):** biến đổi, lọc hoặc thêm token sau bước tokenize, ví dụ `lowercase`, `asciifolding`, stopwords, stemming hoặc synonyms.

```mermaid
flowchart LR
    INPUT["Chuỗi nguồn"] --> CHAR["Character filters (tùy chọn)"]
    CHAR --> TOK["Tokenizer"]
    TOK --> FIL["Token filters theo thứ tự cấu hình"]
    FIL --> TERM["Term, position, offset"]
    TERM --> IDX["Lucene inverted index / truy vấn tìm kiếm"]
```

| Thành phần | Ví dụ | Tác dụng | Điều cần tránh hiểu nhầm |
|---|---|---|---|
| Character filter | `html_strip`, `mapping` | Làm sạch/chuyển chuỗi trước tokenize | Không tạo token độc lập |
| Tokenizer | `standard`, `whitespace`, `keyword` | Chia văn bản thành token theo quy tắc | Tokenizer `keyword` tạo một token cho toàn input |
| Token filter | `lowercase` | Chuyển token về chữ thường | Không phải stemming hay phân đoạn từ tiếng Việt |
| Token filter | `asciifolding` | Chuyển nhiều ký tự có dấu sang dạng ASCII | Có thể gộp các từ vốn có ý nghĩa khác nhau |
| Token filter | `stop` | Loại những stopword được cấu hình | Có thể thay đổi kết quả tìm kiếm/cụm từ |
| Token filter | `stemmer` | Chuyển về dạng gốc theo thuật toán/ngôn ngữ cụ thể | Không phải bộ xử lý mọi ngôn ngữ |
| Token filter | `synonym_graph` | Mở rộng/thay thế token với quan hệ đồng nghĩa, hỗ trợ chuỗi nhiều token | Thường dùng ở query-time; có ràng buộc với thứ tự filter |

### 2.1. Vì sao thứ tự các token filter quan trọng?

Ví dụ:

```text
Input:           "HỌC Elasticsearch"
standard:        ["HỌC", "Elasticsearch"]
lowercase:       ["học", "elasticsearch"]
asciifolding:    ["hoc", "elasticsearch"]
```

Nếu đặt bộ lọc đồng nghĩa sau `lowercase` và `asciifolding`, các từ đồng nghĩa trong danh sách nên được so khớp trên dạng token đã được chuẩn hóa. Nếu đổi thứ tự hoặc thêm filter loại token, bộ quy tắc synonym có thể được diễn giải khác, phát sinh lỗi cấu hình hoặc tạo truy vấn không như mong muốn.

Elasticsearch xử lý analyzer theo **pipeline đã khai báo**. Hai analyzer chứa cùng danh sách thành phần nhưng thứ tự khác nhau chưa chắc có hành vi tương đương.

### 2.2. Token, term, position và offset

Một token có thể chứa:

- `token`: chuỗi sau phân tích, ví dụ `elasticsearch`.
- `position`: vị trí logic của token trong câu, dùng bởi phrase query.
- `start_offset` và `end_offset`: khoảng ký tự liên quan tới input, hữu ích cho highlighting và chẩn đoán.
- `type`: loại token do tokenizer/filter cung cấp.

Các giá trị này có thể xem trực tiếp qua `_analyze`. Một token filter như synonym có thể tạo nhiều đường đi token tại cùng vị trí hoặc nhiều vị trí; khi đó không thể giải thích kết quả bằng một danh sách từ tuyến tính đơn giản.

## 3. Phân biệt `analyzer` và `search_analyzer`

Trong mapping của field `text`, Elasticsearch cho phép định nghĩa:

```json
{
  "title": {
    "type": "text",
    "analyzer": "title_index_analyzer",
    "search_analyzer": "title_search_analyzer"
  }
}
```

Hai tham số đảm nhiệm các thời điểm khác nhau.

| Tham số | Thời điểm sử dụng | Nội dung được phân tích | Mục đích |
|---|---|---|---|
| `analyzer` | Khi lập chỉ mục field `text` | Giá trị document được gửi vào | Quyết định term và thông tin vị trí được ghi vào chỉ mục |
| `search_analyzer` | Khi query toàn văn cần phân tích chuỗi | Chuỗi tìm kiếm của người dùng | Quyết định token/term mà query cố gắng tìm |
| `search_quote_analyzer` | Khi cần analyzer riêng cho các đoạn trích dẫn trong những kiểu query có xử lý quoted text | Chuỗi được xem là đoạn trích dẫn | Tinh chỉnh phân tích các cụm từ được trích dẫn trong ngữ cảnh hỗ trợ |

`search_analyzer` không thay đổi cấu trúc những document đã được lập chỉ mục. Nó ảnh hưởng **cách diễn giải truy vấn**. Ngược lại, đổi `analyzer` của field đã có dữ liệu thường yêu cầu lập chỉ mục lại trong một index có mapping phù hợp.

### 3.1. Mặc định được chọn như thế nào?

Ở mức khái niệm:

- Nếu field có `search_analyzer`, Elasticsearch dùng giá trị đó khi query cần phân tích ở search time.
- Nếu không có `search_analyzer`, thông thường search dùng analyzer của field được đặt trong `analyzer`.
- Nếu field không khai báo analyzer riêng, nó dùng analyzer mặc định hiệu lực trong ngữ cảnh index/field.
- Một số query có thể chỉ rõ analyzer riêng ngay trong DSL; analyzer hiệu lực khi đó cần xem theo quy tắc của đúng loại query.

Điều quan trọng là **kiểm tra analyzer đang được áp dụng**, không đoán từ tên field hoặc từ việc document có dấu hay không.

### 3.2. Khi nào nên dùng cùng một analyzer?

Với phần lớn trường hợp tìm kiếm toàn văn cơ bản, cấu hình index và search dùng cùng quy tắc chuẩn hóa là lựa chọn dễ dự đoán:

```text
Document: "Cà phê Việt Nam"
Index:    ca | phe | viet | nam

Query:    "ca phe"
Search:   ca | phe
→ Có khả năng so khớp các term đã được lập chỉ mục.
```

Nếu index giữ dấu nhưng search loại dấu, query đã chuẩn hóa có thể không tìm thấy term có dấu đã được ghi. Ngược lại, nếu index loại dấu nhưng search giữ dấu, query có dấu có thể không tìm thấy term không dấu.

### 3.3. Khi nào nên dùng khác nhau?

Một ứng dụng có thể có lý do chủ động phân tích truy vấn khác document:

- **Synonyms chỉ ở search time:** người dùng gõ tên viết tắt `ES`, query mở rộng thêm `elasticsearch` mà không cần lập chỉ mục nhiều từ đồng nghĩa vào mọi document.
- **Autocomplete với n-gram/edge n-gram:** index cần lưu những token tiền tố, còn search thường dùng analyzer đơn giản hơn để không cắt query thành quá nhiều tiền tố.
- **Một số chính sách stopword hoặc phrase search:** yêu cầu phân biệt cách xử lý câu người dùng nhập với nội dung nguồn.

Tuy nhiên, **khác nhau là một quyết định có chủ đích**. Mỗi khác biệt cần có ví dụ phản chứng và kiểm thử cả recall (tìm đủ) lẫn precision (trả đúng).

## 4. Thiết kế ví dụ: chuẩn hóa dấu lúc index, đồng nghĩa lúc search

Giả sử ứng dụng quản lý sách kỹ thuật:

- Người dùng gõ `elasticsearch` hoặc `ES` đều muốn xem những sách có nội dung Elasticsearch.
- Người dùng gõ `ca phe` muốn tìm được tiêu đề chứa `Cà phê`.
- Trường `sku` cần so khớp nguyên mã, không tách thành từ.
- Trường `category` dùng filter/aggregation theo nhãn chính xác.

Ta tạo **hai analyzer** cho field `title`:

**Index analyzer** — `title_index_analyzer`:

- Tokenizer: `standard`.
- Token filters: `lowercase`, rồi `asciifolding`.
- Kết quả dự kiến: văn bản được chuẩn hóa để tạo term phục vụ tìm kiếm.

**Search analyzer** — `title_search_analyzer`:

- Tokenizer: `standard`.
- Token filters: `lowercase`, `asciifolding`, rồi `title_synonyms` kiểu `synonym_graph`.
- Khi người dùng tìm `ES`, analyzer có thể tạo các lựa chọn `es` và `elasticsearch` cho truy vấn.

```mermaid
flowchart TD
    DOC["Title trong document: Học Elasticsearch căn bản"] --> INDEX["title_index_analyzer"]
    INDEX --> IT["hoc, elasticsearch, can, ban"]
    IT --> LUCENE["Lucene index"]
    Q["Query: ES"] --> SEARCH["title_search_analyzer"]
    SEARCH --> QT["es OR elasticsearch (các nhánh đồng nghĩa)"]
    QT --> MATCH["match query"]
    LUCENE --> MATCH
    MATCH --> HITS["Document phù hợp"]
```

Sơ đồ biểu diễn **ý nghĩa truy vấn**. `synonym_graph` có thể tạo graph token; nội dung JSON và thứ tự nhánh trong phản hồi `_analyze` không nhất thiết giống dòng chữ `es OR elasticsearch`.

### 4.1. Vì sao dùng `synonym_graph` ở search time?

Synonym có thể là một từ hoặc một cụm nhiều từ, ví dụ `"ny"` và `"new york"` trong ứng dụng địa danh. Với các cụm nhiều token, bộ lọc `synonym_graph` biểu diễn được quan hệ đồng nghĩa dạng token graph, giúp những truy vấn có nhận thức về vị trí/cụm từ xử lý đúng hơn so với việc chỉ xem token như một danh sách.

Thông thường nên dùng `synonym_graph` để xử lý đồng nghĩa trong **search analyzer**. Lucene index không giữ tùy ý mọi nhánh của token graph khi ghi theo cùng cách như search query. Các bộ lọc synonym ở index time và search time có đánh đổi khác nhau; cần chọn rõ chiến lược.

Trong bài lab, ta chỉ dùng một cặp đồng nghĩa đơn giản `"es, elasticsearch"` để thấy cơ chế mà không cần xử lý thêm nhiều cụm từ.

### 4.2. Giới hạn của ví dụ tiếng Việt

`standard` tokenizer có thể tách câu thành các đơn vị token và `asciifolding` hỗ trợ nhiều phép chuẩn hóa dấu, nhưng **không có nghĩa nó hiểu hoàn chỉnh từ ghép tiếng Việt**. Ví dụ “cơ sở dữ liệu” có thể được tách thành các token riêng lẻ, trong khi ứng dụng có thể muốn hiểu nó như một khái niệm. Phân đoạn từ, dấu câu, tên riêng, đồng nghĩa chuyên ngành và cách gõ sai cần được thiết kế, đo kiểm riêng.

Bỏ dấu làm tăng khả năng tìm kiếm không dấu nhưng có thể gộp từ khác nghĩa. Ví dụ những từ có dấu khác nhau đôi khi trở thành cùng dạng ASCII. Với lĩnh vực mà dấu là thông tin phân biệt quan trọng, nên cân nhắc nhiều field hoặc chiến lược tìm kiếm kết hợp có dấu và không dấu.

## 5. Thực hành: tạo custom analyzer từ đầu

Bài thực hành dùng **Kibana Dev Tools Console**; có thể chuyển các request sang HTTP client/cURL khi đã cấu hình endpoint, TLS và quyền truy cập. Không cần cài thêm plugin để chạy các thành phần chuẩn được dùng trong bài.

Tên index lab: `es-lab-analysis-005`. Trước khi tạo:

```http
HEAD /es-lab-analysis-005
```

Nếu index đã tồn tại, chọn một tên thực hành khác và thay nhất quán trong mọi lệnh. Không xóa index đang chứa dữ liệu của người khác.

### Bước 1 — Tạo index và hai analyzer

```http
PUT /es-lab-analysis-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "title_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "es, elasticsearch"
          ]
        }
      },
      "analyzer": {
        "title_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "title_search_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "title_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "title_index_analyzer",
        "search_analyzer": "title_search_analyzer",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "title_index_analyzer"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      }
    }
  }
}
```

Giải thích các lựa chọn:

- `analysis.filter.title_synonyms` định nghĩa bộ lọc có tên để tái sử dụng.
- `synonyms: ["es, elasticsearch"]` là một nhóm từ tương đương: khi search theo một trong các từ, analyzer có thể mở rộng sang từ còn lại.
- `title_index_analyzer` lưu các term đã lower-case và folding dấu, **không nạp thêm đồng nghĩa vào index**.
- `title_search_analyzer` thêm bước `synonym_graph` ở cuối pipeline để mở rộng truy vấn.
- `title.keyword` dành cho exact match, sort hoặc aggregation theo nguyên tiêu đề khi giá trị được lập chỉ mục; nó không dùng analyzer của `title`.
- `description` dùng cùng quy tắc chuẩn hóa ở index và search vì không khai báo `search_analyzer` riêng.
- `category` và `sku` dùng `keyword`, phù hợp với `term` và aggregation chính xác.

Nếu request tạo index thất bại, hãy đọc mã lỗi và thông điệp, nhất là nếu cấu hình tokenizer/filter không được nhận diện. Không bỏ qua lỗi rồi tiếp tục nạp dữ liệu; khi đó những lệnh sau có thể chạy trên index khác hoặc tự động sinh mapping không như dự kiến.

### Bước 2 — Đọc lại cấu hình được áp dụng

```http
GET /es-lab-analysis-005/_settings
GET /es-lab-analysis-005/_mapping
```

Cần xác minh:

| Vị trí | Giá trị cần thấy |
|---|---|
| `settings.index.analysis.analyzer.title_index_analyzer` | Custom analyzer có `standard`, `lowercase`, `asciifolding` |
| `settings.index.analysis.analyzer.title_search_analyzer` | Có thêm `title_synonyms` |
| `settings.index.analysis.filter.title_synonyms.type` | `synonym_graph` |
| `mappings.properties.title.type` | `text` |
| `mappings.properties.title.analyzer` | `title_index_analyzer` |
| `mappings.properties.title.search_analyzer` | `title_search_analyzer` |
| `mappings.properties.title.fields.keyword.type` | `keyword` |

Các API có thể trả thêm setting mặc định hoặc những trường do Elasticsearch tự sinh. Hãy kiểm tra các giá trị liên quan thay vì so sánh toàn bộ JSON theo thứ tự dòng.

## 6. Kiểm tra từng analyzer bằng `_analyze`

**`_analyze` là công cụ quan trọng nhất trước khi đổ dữ liệu hàng loạt.** Nó cho biết analyzer tạo token nào, ở vị trí nào và kèm offset nào. Có thể chạy với một analyzer do index định nghĩa hoặc với cấu hình tokenizer/filter truyền trực tiếp cho request.

### 6.1. Kiểm tra index analyzer

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "Học Elasticsearch Căn Bản"
}
```

Với analyzer đã khai báo, phần `tokens[].token` dự kiến gồm:

```text
hoc
elasticsearch
can
ban
```

Các trường `position`, `start_offset`, `end_offset` cũng được trả về. Giá trị chính xác của offset/loại token nên lấy từ phản hồi thực tế, nhất là khi dùng char filter hoặc analyzer phức tạp.

Bạn cũng có thể chỉ rõ **field** để kiểm tra analyzer gắn với field lúc index:

```http
GET /es-lab-analysis-005/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch Căn Bản"
}
```

Trong bài lab này, cách gọi theo `field` cho thấy cách phân tích của field tại thời điểm lập chỉ mục. Để kiểm tra chính xác pipeline **search-time**, hãy chỉ định `"analyzer": "title_search_analyzer"` như ví dụ tiếp theo; không giả định request theo field tự kiểm thử toàn bộ quy tắc đồng nghĩa của search analyzer.

### 6.2. Kiểm tra search analyzer với từ viết tắt

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_search_analyzer",
  "text": "ES"
}
```

Với bộ synonym `"es, elasticsearch"`, phản hồi token dự kiến thể hiện được cả dạng `es` và `elasticsearch` (có thể cùng vị trí, với thông tin graph/position tùy token stream). Đây là điểm khác biệt so với index analyzer:

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "ES"
}
```

Index analyzer không chứa synonym nên chỉ chuẩn hóa thành term `es`. Search analyzer mở rộng lựa chọn để tìm được nội dung mà title gốc dùng từ `Elasticsearch`.

### 6.3. Kiểm tra tìm kiếm không dấu

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "Cà phê và dữ liệu"
}
```

Trong ví dụ này, token dự kiến gồm `ca`, `phe`, `va`, `du`, `lieu`. Giải thích đơn giản: `asciifolding` chuyển nhiều ký tự có dấu sang dạng ASCII sau khi tokenizer và lowercase xử lý văn bản.

Kiểm tra tiếp:

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_search_analyzer",
  "text": "ca phe"
}
```

Query có thể tạo `ca` và `phe`, phù hợp với term đã index từ `Cà phê`. Kết quả thực tế cần đối chiếu qua `_analyze`; không suy rằng tất cả tên riêng hoặc tổ hợp âm tiết tiếng Việt đều khớp theo đúng nghĩa mong muốn chỉ vì đã bật `asciifolding`.

### 6.4. Kiểm tra đầu vào HTML bằng ví dụ độc lập

Nếu dữ liệu nguồn có markup HTML, có thể dùng character filter `html_strip`. Ví dụ kiểm thử tạm bằng cấu hình trong request:

```http
GET /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<p>Learn <b>Elasticsearch</b></p>"
}
```

Kết quả token mong đợi có `learn` và `elasticsearch` thay vì các thẻ `p`, `b`. Đây chỉ là **demo một pipeline khác**; index lab `es-lab-analysis-005` ở trên chưa cấu hình `html_strip`. Nếu dữ liệu sản xuất thực sự có HTML, hãy thêm character filter vào analyzer đã được thiết kế ở thời điểm tạo index và kiểm tra tác động tới offsets/highlighting.

## 7. Nạp document mẫu và quan sát kết quả search

### Bước 1 — Nạp bốn document có ID cố định

```http
POST /es-lab-analysis-005/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Học Elasticsearch căn bản","description":"Tìm kiếm toàn văn và Lucene","category":"search","price_vnd":250000}
{"index":{"_id":"p02"}}
{"sku":"JV-002","title":"Java và Spring Data","description":"Tích hợp ứng dụng Java","category":"application","price_vnd":310000}
{"index":{"_id":"p03"}}
{"sku":"LF-003","title":"Cà phê và dữ liệu","description":"Phân tích dữ liệu sản phẩm","category":"lifestyle","price_vnd":180000}
{"index":{"_id":"p04"}}
{"sku":"SR-004","title":"Kiến trúc tìm kiếm","description":"Mô hình tìm kiếm phân tán","category":"search","price_vnd":420000}

```

`_bulk` sử dụng **NDJSON**: mỗi action và document ở một dòng riêng, payload có ký tự xuống dòng cuối. Không đổi ví dụ thành một JSON array.

**Điều kiện thành công:** phản hồi Bulk có `errors: false` và từng `items[].index` thành công. HTTP 200 của request không bảo đảm mọi item đều thành công; hãy xem `items[].index.error` nếu có lỗi.

Với index hoàn toàn mới, bốn ID này tương ứng bốn document logic. Gửi lại thao tác `index` với cùng ID cập nhật document hiện có. Để nhìn thấy dữ liệu qua search ngay trong lab:

```http
POST /es-lab-analysis-005/_refresh
GET /es-lab-analysis-005/_count
```

Kỳ vọng `count: 4`. Trong ứng dụng ghi tải lớn, refresh cưỡng bức sau từng lần ghi có thể làm tăng chi phí segment; chỉ sử dụng ở bài thực hành để dễ tái hiện kết quả.

### Bước 2 — Tìm với tên đầy đủ

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Với bộ dữ liệu mẫu, kết quả dự kiến có **`p01`**. `match` phân tích query qua `title_search_analyzer` rồi đối chiếu với term đã lập chỉ mục ở field `title`.

### Bước 3 — Tìm với từ viết tắt `ES`

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "ES"
    }
  }
}
```

Kỳ vọng vẫn tìm thấy **`p01`**, dù chuỗi `ES` không xuất hiện trong title của `p01`. Lý do: query được chuẩn hóa `ES → es` và mở rộng đồng nghĩa để bao gồm `elasticsearch`, term đã có trong chỉ mục.

Không nên coi mọi sản phẩm có chuỗi `es` bên trong một từ dài là kết quả tự động. Đây là phân tích **token** theo tokenizer, không phải phép tìm chuỗi con tùy ý.

### Bước 4 — Tìm theo chữ không dấu

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": {
        "query": "ca phe",
        "operator": "and"
      }
    }
  }
}
```

Kỳ vọng **`p03`**. `operator: "and"` yêu cầu cả hai term `ca` và `phe` phù hợp theo cách tạo query; nó giúp test chắc rằng cả hai âm tiết cần tìm có mặt trong kết quả. Với analyzer chuẩn hóa dấu trên cả hai phía, `Cà phê` trong title có thể được tìm bởi `ca phe`.

**Không nhầm với phrase matching.** Với `operator: "and"`, hai term không nhất thiết đứng sát nhau hoặc cùng một thứ tự. Muốn tìm cụm từ theo vị trí, dùng `match_phrase` và phân tích kỹ các position trong token stream.

### Bước 5 — So sánh `match` và `term`

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "title": "ES"
    }
  }
}
```

Truy vấn `term` không phân tích `"ES"` qua `title_search_analyzer` như `match`. Chỉ mục của `title` không có term `ES` nguyên dạng nên với bộ dữ liệu mẫu, truy vấn này **không** tìm thấy `p01`.

Ngay cả:

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "title": "Elasticsearch"
    }
  }
}
```

cũng không phải lựa chọn phù hợp: term đã được lowercase thành `elasticsearch` trong chỉ mục. Nếu dùng term đúng dạng `elasticsearch`, có thể khớp `p01`, nhưng đó vẫn là truy vấn ở cấp term, không thực hiện pipeline phân tích query.

Khi muốn tìm mã sản phẩm chính xác:

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "sku": "ES-001"
    }
  }
}
```

`sku` là `keyword`, nên `term` phù hợp và dự kiến tìm thấy `p01`. Tìm nguyên tiêu đề có thể dùng `title.keyword` khi giá trị đã được lập chỉ mục, nhưng `title.keyword` không dùng synonym và không hoạt động như `match` toàn văn.

### Bước 6 — Tìm cụm từ và kiểm tra vị trí token

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "match_phrase": {
      "title": "Học Elasticsearch"
    }
  }
}
```

Với `p01`, query được chuẩn hóa và các term nằm cạnh nhau trong title nên dự kiến khớp. Phrase query nhạy với vị trí token hơn phép kết hợp term thông thường; khi thêm stopword, stemming, synonyms nhiều từ hoặc token graph, hãy kiểm tra behavior của phrase query riêng.

Để khảo sát term đã được lập chỉ mục trong một document:

```http
GET /es-lab-analysis-005/_termvectors/p01
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": false,
  "field_statistics": false
}
```

API `_termvectors` giúp xem các term và một số thông tin của document; dữ liệu có thể được lấy từ term vectors lưu sẵn hoặc sinh lại từ nguồn tùy mapping và khả năng của field. Đây là công cụ chẩn đoán ở lab, không phải thao tác cần gọi cho mỗi truy vấn ở production.

### Bước 7 — Kiểm tra aggregation không bị analyzer text ảnh hưởng

```http
GET /es-lab-analysis-005/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Với bốn document mẫu, các bucket dự kiến:

| `category` | `doc_count` |
|---|---:|
| `search` | 2 |
| `application` | 1 |
| `lifestyle` | 1 |

`category` là `keyword`; aggregation hoạt động trên giá trị category đã được lập chỉ mục theo mapping của field này, không dùng `title_search_analyzer`. Điều đó cho thấy analyzer được gắn **theo field và mục đích truy vấn**, chứ không phải áp một analyzer của title cho toàn document.

## 8. Quy tắc thiết kế search analyzer trong hệ thống thực

### 8.1. Tách semantic của index và query

Khi thiết kế một field, hãy ghi rõ hai câu hỏi:

- **Index time:** muốn lưu term nào để có thể tra cứu ổn định? Có cần phân biệt dấu, case, từ ghép hay nhãn định danh không?
- **Search time:** muốn người dùng nhập theo các cách nào? Có mở rộng từ đồng nghĩa, xử lý viết tắt hoặc loại token riêng cho truy vấn không?

Với trường tên sản phẩm trong lab, index-time chỉ chuẩn hóa chữ thường/dấu. Search-time thêm từ đồng nghĩa để người dùng tìm `ES` được tài liệu về `Elasticsearch`. Nếu thêm hàng trăm synonym vào index-time analyzer, kích thước chỉ mục và cách đánh điểm có thể thay đổi và sẽ cần reindex để áp dụng nhất quán.

### 8.2. Quản lý synonym như dữ liệu có phiên bản

Danh sách inline `synonyms` phù hợp cho ví dụ nhỏ. Trong production, khi có hàng nghìn từ đồng nghĩa, cần có quy trình:

1. Xác định synonym thuộc miền nghiệp vụ nào, tránh những từ viết tắt mơ hồ.
2. Kiểm tra các quy tắc trước khi áp dụng: tokenization, thứ tự filter, từ đồng nghĩa một chiều/hai chiều, stopword, dấu và chữ hoa.
3. Dùng cách quản lý synonym phù hợp với phiên bản Elasticsearch và hạ tầng: synonym set API hoặc file đồng nghĩa trên node nếu chức năng tương ứng được hỗ trợ.
4. Thử `_analyze`, truy vấn thực tế và các trường hợp không được khớp trước khi phát hành.
5. Kiểm soát việc cập nhật và reload search analyzer theo tài liệu phiên bản; không mặc định sửa file là mọi shard tự nhận quy tắc mới ngay.

Các cơ chế đồng bộ/reload synonym phụ thuộc cách khai báo filter và phiên bản. Với một số cấu hình có thể sử dụng những tính năng updateable search analyzer; với cấu hình khác cần tạo index mới hoặc thao tác quản lý phù hợp. Không sửa trực tiếp setting analyzer ở index đang mở và giả định hiệu lực ngay cho mọi document.

### 8.3. Đồng nghĩa không phải lúc nào cũng “càng nhiều càng tốt”

Nếu `ES` trong bộ sách có nghĩa Elasticsearch, quy tắc `"es, elasticsearch"` hợp lý cho riêng trường/sản phẩm đó. Nhưng ở dữ liệu khác, `ES` có thể là mã thị trường, tên người hay từ thông dụng. Mở rộng quá rộng có thể làm tăng recall nhưng giảm precision: truy vấn tìm thêm nhiều document không liên quan.

Có thể tạo những field chuyên biệt hoặc analyzer theo ngữ cảnh, kết hợp boost/relevance scoring để kiểm soát chất lượng kết quả. Cần đánh giá bằng tập truy vấn và kết quả chuẩn được người dùng kỳ vọng.

### 8.4. Khi nào cần nhiều field?

Nếu người dùng cần cả tìm **nhạy dấu** và **không nhạy dấu**, một phương án là tạo multi-field có analyzer khác nhau thay vì folding mọi dữ liệu vào cùng một field.

Ví dụ về mô hình (chỉ là phần mapping khái niệm; các analyzer phải được định nghĩa trước trong settings):

```json
{
  "title": {
    "type": "text",
    "analyzer": "vi_sensitive_analyzer",
    "fields": {
      "folded": {
        "type": "text",
        "analyzer": "vi_folded_analyzer"
      },
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Khi search, có thể dùng `multi_match` để tìm cả `title` và `title.folded` với mức boost khác nhau, tùy cách xếp hạng mong muốn. Mẫu này minh họa kiến trúc, **không chạy trực tiếp** nếu chưa định nghĩa hai analyzer trong `settings.analysis`.

### 8.5. Stopwords và phrase queries

Nếu bỏ stopwords ở index time, từ bị loại có thể không còn ở term index, gây ra những khác biệt khi cần match phrase chứa stopword. Nếu chỉ bỏ ở query time, query sau lọc có thể rỗng hoặc mang khoảng cách vị trí khác mong đợi. Vì thế:

- Test cả truy vấn từ đơn lẫn cụm từ.
- Kiểm tra position increment khi lọc từ.
- Dùng `match_phrase`/query có quoted text để phát hiện tác dụng phụ.
- Chỉ thêm stopword filter khi có bộ kiểm thử cụ thể cho ngôn ngữ và lĩnh vực.

Không mặc định có một danh sách stopword tốt cho mọi corpus tiếng Việt.

### 8.6. Autocomplete là trường hợp dùng analyzer khác một cách có chủ đích

Autocomplete dựa trên prefix thường dùng index-time `edge_ngram` để lưu các phần đầu của token, còn search analyzer có thể chỉ tách và chuẩn hóa query. Dùng edge n-gram ở cả hai phía đôi khi làm query bị chia quá nhiều token và tạo những kết quả khó hiểu.

Khi thử `edge_ngram`, cần kiểm tra `min_gram`, `max_gram` và giới hạn cấu hình như `index.max_ngram_diff`; max prefix quá ngắn có thể khiến query dài không khớp như kỳ vọng. Đây là chủ đề nâng cao, không thay thế phần tìm kiếm toàn văn và synonym của lab chính.

## 9. Thay đổi analyzer sau khi index đã có dữ liệu

### 9.1. Thay index analyzer ảnh hưởng dữ liệu cũ

Giả sử một index cũ lưu term có dấu và ứng dụng muốn chuyển sang index analyzer có `asciifolding`. Các document đã lập chỉ mục sẽ **không tự đổi term** khi bạn chỉ sửa cấu hình của analyzer ở tương lai.

Thông thường cần:

1. Tạo index mới với settings, mapping và analyzer đã thiết kế.
2. Nạp lại từ nguồn dữ liệu hoặc dùng `_reindex` khi `_source` và quyền truy cập phù hợp.
3. Đối chiếu `_analyze`, số document, truy vấn có dấu/không dấu và chất lượng kết quả.
4. Chuyển alias hoặc luồng ứng dụng sang index mới có kiểm soát.
5. Xử lý dữ liệu ghi phát sinh trong thời gian di trú; một lần `_reindex` không tự bắt được mọi thay đổi đồng thời.

```mermaid
flowchart LR
    OLD["Index v1: analyzer cũ"] --> NEW["Tạo index v2: analyzer mới"]
    NEW --> RE["Reindex dữ liệu"]
    RE --> TEST["So sánh token, queries, relevance"]
    TEST --> CUT["Chuyển alias/ứng dụng"]
```

Elasticsearch không có thao tác update mapping đơn giản để đổi trực tiếp mọi analyzer của field đã tồn tại và tự viết lại dữ liệu trong chỉ mục. Đặc biệt, `_reindex` không tự copy settings/mapping; phải tạo đích trước.

### 9.2. Chỉ thay `search_analyzer` có cần reindex?

Về nguyên tắc, thay đổi cách **phân tích query** không bắt buộc viết lại các term đã index, miễn analyzer mới tạo query phù hợp với term hiện có. Elasticsearch cho phép cập nhật tham số `search_analyzer` của một field hiện hữu qua update mapping trong điều kiện được hỗ trợ; analyzer được chỉ định cần tồn tại và hợp lệ.

Tuy nhiên, đừng nhầm điều đó với tự do sửa bất kỳ thành phần analyzer nào khi index đang hoạt động. Việc tạo/sửa định nghĩa analyzer hoặc synonym filter chịu ràng buộc riêng của index settings và phiên bản. Các thay đổi search-time cũng có thể làm kết quả tìm kiếm khác đi rõ rệt, nên luôn cần regression test.

### 9.3. Khi nào cần kiểm tra lại relevance?

Thêm synonym có thể mở rộng tập kết quả, thay đổi term nào tham gia scoring và làm biến động `_score`/thứ hạng. Với multi-term synonyms, các phrase/graph query có thể làm chi phí truy vấn tăng. Tăng recall không đồng nghĩa chất lượng tìm kiếm tăng.

Nên chuẩn bị một bộ đo có:

- Những truy vấn **phải khớp**, ví dụ `ES` → sách Elasticsearch, `ca phe` → sách Cà phê.
- Những truy vấn **không được khớp** do synonym gây hiểu nhầm.
- Những truy vấn cụm từ với dấu câu, chữ hoa và từ ghép.
- Thống kê latency, số hit và thứ hạng ở các trường hợp đại diện.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `match` không tìm ra document dù nhìn thấy chữ trong `_source` | Index/search analyzer tạo term không tương thích, field hoặc path sai | `_mapping`, `_analyze` cả hai phía, `_termvectors` và `_source` |
| Truy vấn không dấu không khớp văn bản có dấu | Chỉ một phía được folding hoặc tokenizer không như giả định | Chạy `_analyze` với giá trị index và query |
| `ES` không mở rộng sang `Elasticsearch` | `search_analyzer` không được áp cho field, synonym sai chuẩn hóa hoặc query không phân tích | Kiểm tra mapping, search analyzer bằng `_analyze`, dùng `match` |
| Query `term` không dùng synonyms | `term` không thực hiện phân tích như `match` | Dùng `match` cho full-text; `term` cho `keyword` |
| Sort/aggregation trên `title` kiểu `text` báo lỗi hoặc tốn heap | Field `text` không có doc values thông thường | Dùng `title.keyword` hoặc field `keyword` riêng |
| Tạo analyzer báo lỗi token filter không tồn tại | Sai tên filter/plugin chưa cài hoặc settings sai | Đọc lỗi create index, kiểm tra analysis settings và plugin thực sự dùng |
| Synonym nhiều từ hoạt động sai với phrase query | Token graph/positions hoặc filter order không phù hợp | Dùng `synonym_graph` ở search-time, test `_analyze` và `match_phrase` |
| Một query rỗng sau stopword filtering | Tất cả token của query đã bị loại | Xem `_analyze`, cấu hình stopwords và hành vi `zero_terms_query` khi áp dụng |
| Bỏ dấu làm tìm nhầm document | Những từ khác nghĩa bị fold về cùng dạng | Dùng thêm field có dấu, điều chỉnh boost, đo precision |
| Đổi analyzer settings nhưng document cũ vẫn mang term cũ | Dữ liệu cũ chưa reindex | Tạo index mới và reindex/backfill phù hợp |
| Bộ synonym thay đổi nhưng kết quả vẫn cũ | Quy tắc chưa được áp dụng/reload đúng cách | Kiểm tra cách khai báo, cơ chế reload và analyzer hiệu lực theo phiên bản |
| Search latency tăng sau khi mở rộng synonyms | Tạo nhiều nhánh query và tăng số term cần xét | Giới hạn synonyms, profile query, benchmark |
| Tìm kiếm tiếng Việt “từ ghép” thiếu chính xác | Tokenizer chuẩn chỉ tách token, chưa phân đoạn ngôn ngữ chuyên dụng | Đánh giá tokenizer/plugin/ngôn ngữ, cải thiện bộ từ điển và test |

### Trình tự chẩn đoán đề xuất

```mermaid
flowchart TD
    A["Query sai hoặc thiếu kết quả"] --> B["GET /index/_mapping"]
    B --> C["Xác định field là text hay keyword"]
    C --> D["GET /index/_analyze với index analyzer"]
    D --> E["GET /index/_analyze với search analyzer"]
    E --> F{"Term/tokens có giao nhau đúng mong đợi?"}
    F -->|Không| G["Xem tokenizer, filter order, synonym, dấu"]
    F -->|Có| H["Kiểm tra Query DSL, refresh, dữ liệu và scoring"]
    G --> I["Sửa thiết kế và kiểm thử trên index lab"]
    H --> I
```

Khi dữ liệu hoặc query không như mong đợi, **chụp lại token stream thực tế** thường hữu ích hơn việc thử ngẫu nhiên các query khác nhau. Dù có token chung, document vẫn có thể không khớp nếu query yêu cầu đủ term, cụm từ/position hoặc các filter khác.

## 11. Câu hỏi tự kiểm tra

1. Một custom analyzer gồm những giai đoạn nào? Character filter và token filter khác nhau ra sao?
2. Với pipeline `standard → lowercase → asciifolding`, dự kiến chuỗi `"Học Elasticsearch"` tạo những term nào?
3. Vì sao `analyzer` ở index time và `search_analyzer` ở search time cần tương thích?
4. Trong lab, vì sao query `match` với `"ES"` có thể tìm `p01` dù title không chứa nguyên chuỗi “ES”?
5. Vì sao query `term` trên field `title` với giá trị `"ES"` không tương đương `match`?
6. Trong lab, muốn tìm đúng SKU `ES-001` nên query trên field nào và dùng truy vấn gì?
7. Nếu `category` cần terms aggregation, có nên dùng analyzer `title_search_analyzer` cho `category` không?
8. Vì sao `synonym_graph` được đặt ở cuối pipeline của search analyzer trong ví dụ?
9. Nếu index giữ dấu nhưng search bỏ dấu, vấn đề gì có thể xuất hiện? Bật folding cả hai phía có đánh đổi gì?
10. `match` với `operator: "and"` và `match_phrase` có cùng nghĩa không?
11. Khi đổi index-time analyzer sau khi đã nạp một triệu document, phải làm gì để term của dữ liệu cũ nhất quán?
12. Đổi `search_analyzer` của field có nhất thiết phải lập chỉ mục lại mọi document không? Tại sao?
13. Khi thêm synonym `es, elasticsearch`, chất lượng relevance có chắc luôn cải thiện không?
14. `_analyze` và `_termvectors` giúp chẩn đoán hai khía cạnh nào khác nhau?
15. Vì sao analyzer dùng `standard` và `asciifolding` chưa phải giải pháp hoàn chỉnh cho tìm kiếm tiếng Việt?

**Đáp án định hướng:**

1. Character filters (tùy chọn), tokenizer, token filters; character filter xử lý chuỗi trước tokenization, token filter xử lý token sau đó.
2. `hoc` và `elasticsearch`.
3. Vì query phải tạo term phù hợp với term đã lập chỉ mục; lệch chuẩn hóa dễ gây thiếu kết quả.
4. Search analyzer có synonym expansion từ `es` sang `elasticsearch`.
5. `term` không chạy analysis query như `match`; nó so khớp term được cung cấp.
6. Dùng `term` trên `sku: keyword`.
7. Không; dùng `keyword` phù hợp cho exact match và aggregation.
8. Để synonym xử lý các token đã được lowercase/folding, đồng thời hoạt động ở query-time.
9. Query không dấu có thể không khớp term có dấu; folding cả hai phía tăng recall nhưng có thể giảm precision.
10. Không; `and` yêu cầu sự có mặt của các term, `match_phrase` xét thêm vị trí/thứ tự phù hợp.
11. Tạo index mới có analyzer đúng rồi reindex/nhập lại và kiểm thử.
12. Không nhất thiết; search-time analyzer thay cách diễn giải truy vấn, không tự đổi term đã index. Cần bảo đảm analyzer hợp lệ và query vẫn tương thích.
13. Không; synonym có thể gây khớp nhầm, thay thứ hạng và tăng chi phí.
14. `_analyze` cho biết cách biến chuỗi thành token; `_termvectors` cho biết term của một document/field khi được lưu hoặc tái tạo theo API.
15. Vì việc tách token cơ bản và folding dấu chưa hiểu đầy đủ từ ghép/ngữ nghĩa tiếng Việt.

## 12. Ghi nhớ

**Custom analyzer** cho phép quyết định cách Elasticsearch tách và chuẩn hóa văn bản thành term. Trên field `text`, `analyzer` điều khiển cách lập chỉ mục, còn `search_analyzer` điều khiển cách phân tích những query cần analysis. Dùng hai pipeline giống nhau khi cần đối chiếu term đơn giản; dùng pipeline tìm kiếm khác khi có mục đích rõ như mở rộng synonym ở search time, đồng thời đo tác động tới độ chính xác và relevance.

Trước khi đưa dữ liệu lớn vào Elasticsearch, hãy kiểm tra **mapping → settings.analysis → `_analyze` ở cả hai phía → nạp document nhỏ → `match` / `match_phrase` / `term` → kết quả kỳ vọng**. Khi tích hợp Java/Spring Data Elasticsearch, các API client vẫn dựa vào mapping và analyzer trên cluster; logic phía Java không thay thế nhu cầu kiểm chứng token stream thực tế. Những nguyên tắc này cũng hỗ trợ bài học sâu hơn về Query DSL, BM25, aggregation, tối ưu hiệu năng, bảo mật, vận hành shard và tìm kiếm kết hợp vector.
