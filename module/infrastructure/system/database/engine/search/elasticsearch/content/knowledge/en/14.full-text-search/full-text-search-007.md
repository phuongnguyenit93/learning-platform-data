# Chọn analyzer cho truy vấn và phát hiện lệch token

Elasticsearch không tìm kiếm trực tiếp trên toàn bộ chuỗi văn bản như cách mắt người đọc. Với trường `text`, nội dung thường được đưa qua một **analyzer** để chuyển thành các token, sau đó Lucene xây dựng inverted index từ những token đó. Khi người dùng tìm kiếm, query cũng có thể được phân tích thành token trước khi đối chiếu với index. Nếu hai quá trình này tạo ra các token không tương thích, document có thể không được tìm thấy dù chuỗi gốc trông giống nhau.

Bài học thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung tập trung vào cách chọn **index analyzer**, **search analyzer** và **search quote analyzer**, cách kiểm tra token bằng **Analyze API**, cách phát hiện lệch token và xử lý những khác biệt do tokenizer, lowercase, dấu tiếng Việt, stop words, stemming và synonym. Đây là nền tảng để thiết kế Query DSL, relevance scoring, tìm kiếm đa ngôn ngữ và tích hợp Elasticsearch với Java hoặc Spring Data Elasticsearch.

## 1. Analyzer ảnh hưởng đến kết quả tìm kiếm như thế nào?

Một analyzer thường gồm ba thành phần theo thứ tự:

1. **Character filters** (không bắt buộc): biến đổi văn bản trước khi tách token, ví dụ loại HTML tag hoặc thay thế một số ký tự.
2. **Tokenizer**: chia chuỗi thành các token ban đầu, ví dụ theo ranh giới từ hoặc khoảng trắng.
3. **Token filters**: chuẩn hóa, loại bỏ hoặc mở rộng token, ví dụ `lowercase`, `asciifolding`, `stop`, `stemmer`, `synonym_graph`.

~~~mermaid
flowchart LR
    A["Chuỗi đầu vào"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Danh sách token"]
    E --> F["Inverted index hoặc query"]
~~~

Ví dụ với chuỗi `The QUICK Foxes`:

| Giai đoạn | Kết quả minh họa |
| --- | --- |
| Input | `The QUICK Foxes` |
| Standard tokenizer | `The`, `QUICK`, `Foxes` |
| Lowercase | `the`, `quick`, `foxes` |
| English stop filter | `quick`, `foxes` |
| English stemmer | Có thể chuẩn hóa `foxes` về dạng gốc `fox` |

Token thực tế phụ thuộc analyzer, thứ tự filter và phiên bản Lucene. Không nên đoán kết quả chỉ từ tên filter; hãy dùng Analyze API để quan sát.

### 1.1. Index analyzer và search analyzer

Hai thời điểm phân tích văn bản có mục đích khác nhau:

| Thành phần | Thời điểm sử dụng | Mục đích |
| --- | --- | --- |
| **Index analyzer** (`analyzer`) | Khi lập chỉ mục document | Tạo token được lưu trong inverted index |
| **Search analyzer** (`search_analyzer`) | Khi phân tích input của query trên field | Tạo token để đối chiếu với token đã index |
| **Search quote analyzer** (`search_quote_analyzer`) | Khi phân tích query dạng cụm từ như phrase query | Có thể dùng quy tắc riêng cho tìm kiếm theo cụm |

Nếu không cấu hình `search_analyzer`, Elasticsearch thường dùng analyzer của field làm search analyzer. Nếu cấu hình riêng, query và document có thể được chuẩn hóa khác nhau một cách có chủ đích, nhưng phải bảo đảm token đầu ra vẫn có khả năng khớp.

Ví dụ:

~~~json
{
  "type": "text",
  "analyzer": "catalog_index",
  "search_analyzer": "catalog_search",
  "search_quote_analyzer": "catalog_phrase_search"
}
~~~

Không phải mọi field đều cần ba analyzer khác nhau. Hãy bắt đầu với một analyzer nhất quán cho index và search; chỉ tách search analyzer khi có yêu cầu rõ như synonym search-time, chuẩn hóa query hoặc xử lý phrase.

### 1.2. Vì sao cần analyzer khác nhau ở hai thời điểm?

Một số trường hợp thường gặp:

- **Autocomplete:** index tạo tiền tố bằng edge n-gram, search analyzer giữ query ngắn gọn.
- **Synonym:** index lưu token gốc, search analyzer mở rộng từ đồng nghĩa khi query.
- **Stop words:** có thể bỏ từ dừng ở index và search, hoặc giữ lại ở phrase query tùy yêu cầu vị trí/ngữ nghĩa.
- **Chuẩn hóa dấu và chữ hoa:** cần áp dụng quy tắc tương thích cho cả document lẫn query.
- **Stemming:** index và search thường cần cùng họ quy tắc để `running` và `run` có thể đối chiếu.

Analyzer khác nhau không tự động là lỗi. **Lệch token là vấn đề khi sự khác nhau làm mất khả năng khớp mà nghiệp vụ mong muốn.**

## 2. Query nào phân tích input, query nào không?

Một trong những nguyên nhân phổ biến khiến người học nghĩ analyzer bị lỗi là dùng sai loại Query DSL.

| Query | Có phân tích chuỗi đầu vào bằng search analyzer của field? | Dùng khi |
| --- | --- | --- |
| `match` | Có | Full-text search |
| `match_phrase` | Có | Tìm cụm từ theo vị trí token |
| `multi_match` | Có, theo analyzer của các field liên quan hoặc cấu hình query | Tìm nhiều trường text |
| `query_string` / `simple_query_string` | Có phân tích các phần văn bản theo cấu hình tương ứng, đồng thời có cú pháp riêng | Query có toán tử/cú pháp |
| `term` | **Không** | So khớp chính xác giá trị đã được index |
| `terms` | **Không** | So khớp một trong các giá trị chính xác |
| `prefix` | Không phân tích input thành token như `match` | So khớp tiền tố trên term đã index |
| `wildcard` | Không chạy full-text analyzer trên pattern | Pattern ký tự với field thích hợp |

Ví dụ, nếu field `title` là `text` và index analyzer chuyển `Bluetooth` thành `bluetooth`, query `match` với `"BLUETOOTH"` có thể khớp vì search analyzer lowercase query. Nhưng `term` với `"BLUETOOTH"` không tự lowercase; nó so khớp term chính xác `"BLUETOOTH"` với term đã index.

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

Đối chiếu với:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

Truy vấn `term` trên field `text` thường không phải lựa chọn phù hợp cho tìm kiếm từ ngữ thông thường. Nếu cần exact match, hãy dùng field `keyword` hoặc multi-field như `title.raw`; nếu cần full-text, dùng `match`.

## 3. Chọn analyzer dựa trên ngôn ngữ và mục tiêu tìm kiếm

Không có một analyzer tốt nhất cho mọi loại nội dung. Cần xét ngôn ngữ, định dạng văn bản, loại query và mức độ chấp nhận chuẩn hóa.

| Dữ liệu | Hướng chọn analyzer | Điều cần kiểm tra |
| --- | --- | --- |
| Tiếng Anh thông thường | `english` analyzer hoặc custom analyzer | Stop words, stemming, tên riêng và từ chuyên ngành |
| Tiếng Việt | `standard` kết hợp quy tắc chuẩn hóa phù hợp; cân nhắc phân đoạn từ chuyên biệt | Dấu, chữ `đ`, từ ghép nhiều âm tiết và cách người dùng nhập không dấu |
| Mã sản phẩm/SKU | Thường dùng `keyword`, có thể dùng normalizer | Dấu nối, chữ hoa/thường, số 0 đầu và quy tắc exact match |
| Log và chuỗi máy sinh | `keyword`, `wildcard` hoặc analyzer riêng theo format | Ký tự phân cách, đường dẫn, IP, timestamp và pattern |
| Văn bản nhiều ngôn ngữ | Field riêng theo ngôn ngữ hoặc multi-field | Ngôn ngữ từng document và analyzer tương ứng |
| Autocomplete | `search_as_you_type`, edge n-gram hoặc completion suggester | Thứ tự từ, tiền tố, kích thước index và độ trễ |
| Synonym search | Search-time `synonym_graph` hoặc giải pháp phù hợp | Từ đồng nghĩa, phrase và vị trí token |

### 3.1. Analyzer theo ngôn ngữ có thể stemming và stop words

Elasticsearch cung cấp các analyzer ngôn ngữ dựng sẵn cho nhiều ngôn ngữ. Ví dụ:

~~~http
POST /_analyze
Content-Type: application/json

{
  "analyzer": "english",
  "text": "The foxes are running quickly"
}
~~~

Analyzer `english` kết hợp tokenizer và các filter ngôn ngữ như lowercase, stop words và stemming. Tên và chuỗi token cụ thể cần được kiểm tra qua response.

**Không chọn analyzer chỉ vì tên ngôn ngữ nghe gần đúng.** Analyzer `english` không phù hợp để xử lý văn bản tiếng Việt; một analyzer ngôn ngữ khác cũng không tự động hiểu mọi tên riêng, thuật ngữ sản phẩm hoặc nội dung trộn nhiều ngôn ngữ.

### 3.2. Tiếng Việt: dấu, chữ đ và phân đoạn từ

Tiếng Việt có những đặc điểm cần kiểm thử riêng:

- Chữ hoa/thường: `ĐIỆN THOẠI` và `điện thoại`.
- Dấu thanh và nguyên âm: `dien thoai` và `điện thoại`.
- Chữ `đ`/`Đ`: không nên mặc định mọi bước ASCII folding đều chuyển đổi chúng theo quy tắc ứng dụng mong muốn.
- Cụm nhiều âm tiết: `máy tính xách tay`, `điện thoại di động`.
- Từ viết tắt, mã SKU, tên thương hiệu và từ tiếng Anh xen trong câu tiếng Việt.

Standard tokenizer tách văn bản theo quy tắc Unicode và dấu phân cách; nó **không phải bộ phân đoạn từ vựng tiếng Việt theo từ điển**. Ví dụ, các âm tiết cách nhau bằng dấu cách có thể trở thành token riêng. Nếu ứng dụng cần xem một cụm như `máy tính` là một đơn vị từ vựng, cần đánh giá bộ phân đoạn từ ở tầng ingest/search hoặc plugin phân tích phù hợp.

Một hướng chuẩn hóa không dấu có thể gồm:

1. Giữ một field gốc có dấu để bảo toàn dữ liệu và hỗ trợ tìm kiếm chính xác.
2. Tạo multi-field đã chuẩn hóa để hỗ trợ truy vấn không dấu nếu nghiệp vụ cần.
3. Áp dụng **cùng quy tắc chuẩn hóa** khi index và search.
4. Kiểm thử riêng chữ `đ`, `Đ`, ký tự Unicode tổ hợp, dấu thanh, tên riêng và các từ có thể va chạm khi bỏ dấu.

Ví dụ, `asciifolding` xử lý nhiều ký tự có dấu bằng cách chuyển chúng về dạng ASCII tương ứng, nhưng không nên giả định nó giải quyết mọi quy tắc tiếng Việt như mong muốn. Có thể cần mapping char filter rõ ràng cho `đ`/`Đ`; ví dụ ở phần lab.

**Chuẩn hóa không dấu làm tăng recall nhưng có thể tạo va chạm.** Không nên xóa dấu khỏi dữ liệu gốc hoặc chỉ giữ field folded nếu nghiệp vụ cần phân biệt tên riêng và giá trị chính xác.

## 4. Những dạng lệch token thường gặp

Lệch token là tình huống document và query được biến đổi thành các token không tương thích. Dưới đây là những nguyên nhân cần kiểm tra.

### 4.1. Lệch chữ hoa/thường

Index analyzer:

~~~text
Input: "Bluetooth"
lowercase
Token: "bluetooth"
~~~

Search analyzer không lowercase:

~~~text
Input: "BLUETOOTH"
Token: "BLUETOOTH"
~~~

Term `BLUETOOTH` không giống term `bluetooth`, nên query có thể không match. Cách sửa là dùng lowercase tương thích ở search analyzer, hoặc giữ một field keyword có normalizer nếu exact matching cần không phân biệt hoa thường.

### 4.2. Lệch dấu/ASCII folding

Index analyzer có `asciifolding`:

~~~text
Input: "café"
Token: "cafe"
~~~

Search analyzer không folding:

~~~text
Input: "café"
Token: "café"
~~~

Query tìm `café` có thể không khớp term `cafe` đã index. Nếu muốn hỗ trợ cả có dấu và không dấu, hãy áp dụng chuẩn hóa tương thích cho hai thời điểm hoặc giữ các field riêng với mục đích rõ ràng.

### 4.3. Lệch stop words

Index analyzer bỏ từ `the`, nhưng search analyzer giữ lại:

~~~text
Index:  "the quick fox" -> quick, fox
Search: "the quick fox" -> the, quick, fox
~~~

Với `match` dùng OR mặc định, document vẫn có thể match nhờ `quick` và `fox`; với `operator: and`, query có thể yêu cầu cả token `the` vốn không tồn tại trong index. Với phrase query, stop-word positions còn ảnh hưởng cách tính khoảng cách token. Vì vậy không thể kết luận mọi khác biệt stop-word đều làm mất kết quả; phải xét query type, operator và vị trí token.

### 4.4. Lệch stemming

Index analyzer dùng stemmer:

~~~text
running -> run
foxes   -> fox
~~~

Search analyzer không dùng stemmer:

~~~text
running -> running
foxes   -> foxes
~~~

Query term `running` có thể không tìm thấy term `run` nếu search analyzer không đưa nó về cùng dạng. Stemming không phải lúc nào cũng mong muốn cho tên riêng, SKU hoặc từ chuyên ngành; hãy dùng field/multi-field riêng nếu cần vừa exact vừa linguistic search.

### 4.5. Lệch tokenizer và ranh giới từ

Ví dụ một analyzer dùng `standard` tokenizer tách:

~~~text
wi-fi -> wi, fi
~~~

Trong khi analyzer khác giữ cả chuỗi `wi-fi` như một token hoặc tách theo dấu nối khác. Query phrase, `match` và exact term có thể cho kết quả khác nhau.

Những trường hợp cần kiểm tra:

- Dấu nối: `wi-fi`, `x-100`, `node.js`.
- Email và URL.
- Số có dấu chấm/phẩy: `1.250,50`, `1,250.50`.
- Mã định danh có dấu `/`, `_`, `-`.
- Tiếng Trung, Nhật, Hàn hoặc văn bản không có khoảng trắng giữa từ.

### 4.6. Lệch synonym

Nếu index analyzer mở rộng synonym nhưng search analyzer không làm điều tương ứng, query dùng từ đồng nghĩa có thể không khớp như kỳ vọng. Một chiến lược thường dùng là giữ token gốc trong index và áp dụng `synonym_graph` tại search time để hỗ trợ cụm từ đồng nghĩa, nhưng phải kiểm tra query phrase và token graph.

Synonym không đơn giản chỉ là thêm một từ thay thế. Các rule có thể là tương đương hai chiều hoặc ánh xạ một chiều; cấu hình sai có thể làm mở rộng query quá rộng hoặc thay đổi thứ tự/cụm từ.

### 4.7. Lệch n-gram và độ dài token

Nếu index analyzer dùng edge n-gram từ 2 đến 10 ký tự nhưng search analyzer tạo một token dài 12 ký tự, token query có thể không tồn tại trong index. Đây là giới hạn do cách sinh gram, không nhất thiết là lỗi lowercase hay tokenizer.

Khi dùng n-gram, cần kiểm tra `min_gram`, `max_gram`, token đầu vào và loại query. Xem thêm bài về n-gram/edge n-gram trong chương Phân tích văn bản.

## 5. Analyze API: công cụ đầu tiên để kiểm tra token

**Analyze API** cho phép gửi văn bản vào một analyzer và xem danh sách token đầu ra. Đây là cách nhanh nhất để xác nhận analyzer thực sự đang làm gì.

Cú pháp với analyzer dựng sẵn:

~~~http
POST /_analyze
Content-Type: application/json

{
  "analyzer": "standard",
  "text": "Tai nghe Bluetooth chống ồn"
}
~~~

Hoặc với analyzer đã khai báo trong một index:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "TAI NGHE Bluetooth"
}
~~~

Phản hồi trả về danh sách `tokens`, thường gồm:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `token` | Chuỗi token |
| `start_offset` | Vị trí bắt đầu của token trong chuỗi đầu vào |
| `end_offset` | Vị trí kết thúc |
| `position` | Vị trí token trong luồng token |
| `type` | Loại token do tokenizer/filter cung cấp |

Khi dùng `explain: true`, API có thể trả thêm chi tiết từng giai đoạn character filter, tokenizer và token filter. Cấu trúc chi tiết phụ thuộc phiên bản, nhưng rất hữu ích để xác định bước nào làm mất hoặc thay đổi token.

### 5.1. So sánh index analyzer và search analyzer bằng Analyze API

Đừng chỉ kiểm tra một analyzer. Hãy gửi **cùng một input** tới cả hai analyzer:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_index",
  "text": "Café BLUETOOTH"
}
~~~

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "Café BLUETOOTH"
}
~~~

Đối chiếu:

- Token có cùng nội dung không?
- Có token nào bị bỏ bởi stop filter?
- Có token nào bị biến đổi bởi stemming hoặc folding?
- Số lượng token có khác nhau không?
- `position` và `position_increment` có làm phrase semantics thay đổi không?
- Token graph có được mở rộng bởi synonym filter không?

Nếu hai analyzer được thiết kế khác nhau có chủ ý, hãy ghi lại **khác biệt nào được chấp nhận** và query nào cần tương thích với khác biệt đó.

### 5.2. Dùng explain để thấy từng bước

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "Café BLUETOOTH",
  "explain": true
}
~~~

Đầu ra chi tiết có thể giúp phát hiện:

1. Character filter đã thay thế hoặc loại ký tự nào.
2. Tokenizer tạo ranh giới từ ở đâu.
3. Lowercase/asciifolding/stemmer thay đổi token như thế nào.
4. Stop filter loại token nào.
5. Synonym filter mở rộng token hoặc token graph ra sao.

Nếu không dùng analyzer đã đăng ký trong index, hãy chắc chắn request mô tả đúng các thành phần và thứ tự filter cần kiểm tra. Không dùng `explain` thay cho việc kiểm tra mapping thực tế của field.

## 6. Kiểm tra analyzer thực tế gắn với field

Một analyzer tên đúng nhưng chưa chắc field đang dùng analyzer đó. Hãy đọc mapping:

~~~http
GET /products/_mapping
~~~

Tìm field cần kiểm tra:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "product_index",
      "search_analyzer": "product_search"
    }
  }
}
~~~

Đồng thời xem settings của index để xác nhận analyzer và filter có tồn tại:

~~~http
GET /products/_settings?filter_path=*.settings.index.analysis
~~~

Các điểm cần xác minh:

- Field thực sự có type `text` hay `keyword`.
- Có khai báo `analyzer`, `search_analyzer`, `search_quote_analyzer` hay không.
- Analyzer tham chiếu có đúng tên trong `index.analysis` không.
- Multi-field có analyzer riêng không; query có đang gọi nhầm field `.raw`, `.folded` hoặc `.autocomplete` không.
- Index alias có trỏ đến index phiên bản khác với index bạn đang kiểm tra không.
- Document đã được lập chỉ mục vào đúng index, đúng mapping và đã refresh nếu đang dùng Search API để kiểm tra.

**Tên field giống nhau không bảo đảm mapping giống nhau giữa nhiều index.** Khi search qua alias chứa nhiều index, mapping/analyzer có thể khác; cần kiểm tra tất cả index đích và cân nhắc field capabilities.

## 7. Phân biệt lỗi analyzer với lỗi Query DSL

Một truy vấn không trả kết quả có thể do nhiều lớp:

| Lớp | Câu hỏi cần kiểm tra | Công cụ |
| --- | --- | --- |
| Dữ liệu nguồn | Document có được ghi đúng và đúng index không? | Get API, `_source` |
| Mapping | Field có đúng type và analyzer không? | `_mapping`, `_settings` |
| Index analysis | Document được biến thành token nào? | `_analyze` với index analyzer |
| Search analysis | Query được biến thành token nào? | `_analyze` với search analyzer |
| Query semantics | `match`, `term`, `phrase`, `operator` có đúng không? | Query DSL, `_validate/query` |
| Search visibility | Document đã được refresh để search thấy chưa? | `_refresh`, refresh interval |
| Relevance | Document có match nhưng xếp hạng thấp không? | `_explain`, Profile API |

### 7.1. Match query không trả hit

Quy trình kiểm tra:

1. Get document theo ID để xác nhận source có chứa nội dung dự kiến.
2. Đọc mapping của field.
3. Chạy Analyze API với analyzer index trên nội dung document.
4. Chạy Analyze API với search analyzer trên chuỗi query.
5. So sánh token, position và các bước filter.
6. Thử một query `match` đơn giản trên đúng field.
7. Nếu vẫn không match, dùng `_explain` hoặc `_validate/query?explain=true` để phân tích điều kiện.

Ví dụ `_validate/query`:

~~~http
GET /products/_validate/query?explain=true
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

Validate API giúp xác nhận query hợp lệ và cung cấp phần giải thích query đã được chuyển đổi. Nó **không thay thế Analyze API** khi cần xem token đầu ra cụ thể.

### 7.2. Match có hit nhưng kết quả không nằm trong top

Đây có thể không phải lỗi analyzer. Nếu document match nhưng score thấp, kiểm tra:

- Query có nhiều clause `must`/`should` và boost như thế nào?
- Có field khác được boost quá mạnh không?
- Search analyzer có tạo thêm synonym hoặc token khiến tập match rộng hơn?
- BM25 term statistics và field length có làm thay đổi điểm?
- Có sort theo field thay vì `_score` không?
- Có `post_filter`, filter hoặc `minimum_should_match` loại document sau khi match không?

Dùng `_explain` cho document cụ thể và Profile API khi cần phân tích query execution. Đừng thay analyzer chỉ vì document đứng thấp trong kết quả; trước tiên xác định lỗi là **không match** hay **match nhưng xếp hạng thấp**.

## 8. Lab: cấu hình analyzer nhất quán và tái tạo lệch token

Ta tạo index thử nghiệm gồm:

- `title`: index và search cùng chuẩn hóa lowercase + asciifolding.
- `title_mismatch`: index dùng asciifolding nhưng search không dùng, để cố tình minh họa lỗi.
- `title_synonym`: index giữ token gốc, search mở rộng synonym bằng `synonym_graph`.
- `title.raw`: keyword multi-field cho exact match.

### Bước 1. Tạo index và custom analyzer

~~~http
PUT /fulltext-analyzer-lab
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "char_filter": {
        "vietnamese_d_mapping": {
          "type": "mapping",
          "mappings": [
            "đ => d",
            "Đ => D"
          ]
        }
      },
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "tv, television",
            "laptop, notebook"
          ]
        }
      },
      "analyzer": {
        "catalog_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "catalog_search_no_fold": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        },
        "catalog_search_synonym": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonyms"
          ]
        },
        "vietnamese_folded": {
          "type": "custom",
          "char_filter": [
            "vietnamese_d_mapping"
          ],
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "title_mismatch": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search_no_fold"
      },
      "title_synonym": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search_synonym"
      },
      "title_vi_folded": {
        "type": "text",
        "analyzer": "vietnamese_folded",
        "search_analyzer": "vietnamese_folded"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}
~~~

Lab này dùng `synonym_graph` ở search time. Khi dùng synonym filter trong môi trường thực, hãy kiểm tra cú pháp rule, ngôn ngữ và khả năng mở rộng; bộ synonym lớn có thể ảnh hưởng thời gian phân tích query và việc reload cấu hình.

### Bước 2. Kiểm tra token của index và search analyzer

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_index",
  "text": "Café BLUETOOTH"
}
~~~

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search",
  "text": "Café BLUETOOTH"
}
~~~

Hai analyzer được thiết kế tương thích nên các token chính dự kiến là `cafe` và `bluetooth`. Nếu kết quả thực tế khác, hãy kiểm tra cấu hình analyzer và phiên bản.

### Bước 3. Cố tình tái tạo lỗi lệch token

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_index",
  "text": "Café"
}
~~~

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search_no_fold",
  "text": "Café"
}
~~~

Kết quả minh họa:

| Analyzer | Token dự kiến |
| --- | --- |
| `catalog_index` | `cafe` |
| `catalog_search_no_fold` | `café` |

Hai token không giống nhau. Điều này có thể làm query trên `title_mismatch` không match dù input giống nhau về mặt hiển thị. Đó là ví dụ của **lệch chuẩn hóa**, không phải document chưa được ghi.

### Bước 4. Lập chỉ mục document

~~~http
PUT /fulltext-analyzer-lab/_doc/p-1?refresh=wait_for
Content-Type: application/json

{
  "title": "Café Bluetooth tai nghe",
  "title_mismatch": "Café Bluetooth tai nghe",
  "title_synonym": "Smart television and laptop accessories",
  "title_vi_folded": "Đặng bán điện thoại",
  "sku": "AUD-001"
}
~~~

### Bước 5. So sánh query trên field đúng và field bị lệch

Field đúng:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "CAFÉ"
    }
  }
}
~~~

Field cố tình lệch:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title_mismatch": "CAFÉ"
    }
  }
}
~~~

Trên field `title`, search analyzer áp dụng folding giống index analyzer nên query có thể khớp `cafe`. Trên `title_mismatch`, query analyzer chỉ lowercase và có thể tạo `café`, trong khi index đã lưu `cafe`; kết quả có thể không match. Hãy xác nhận bằng Analyze API và response thực tế.

### Bước 6. Thử synonym ở search time

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search_synonym",
  "text": "TV laptop"
}
~~~

Analyzer mở rộng token theo rule đã khai báo. Thử query:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title_synonym": "TV"
    }
  }
}
~~~

Với document mẫu có từ `television`, query `TV` có thể match nhờ synonym search-time. Đây là ví dụ minh họa synonym tương đương; synonym một chiều hoặc phrase cần kiểm tra riêng.

### Bước 7. Kiểm tra chuẩn hóa tiếng Việt

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "vietnamese_folded",
  "text": "Đặng bán điện thoại"
}
~~~

Analyzer áp dụng char filter chuyển `đ`/`Đ`, sau đó lowercase và asciifolding. Kết quả dự kiến cho các token gần với `dang`, `ban`, `dien`, `thoai`; kiểm tra token thực tế thay vì phụ thuộc mô tả này. Trong hệ thống thực, giữ field gốc và đánh giá va chạm trước khi dùng field folded cho mọi truy vấn.

## 9. Phrase query và vị trí token

`match_phrase` không chỉ kiểm tra token có xuất hiện mà còn xét **vị trí và thứ tự token**. Vì vậy, hai analyzer tạo cùng tập token nhưng vị trí khác nhau vẫn có thể tạo kết quả phrase khác nhau.

Ví dụ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match_phrase": {
      "description": "tai nghe bluetooth"
    }
  }
}
~~~

Nếu index analyzer loại stop words, nó có thể giữ khoảng cách vị trí tùy cấu hình position increment của filter. Search analyzer cũng phải xử lý stop words và vị trí tương thích. Khi debug phrase query, hãy xem `position`, `position_increment` trong Analyze API explain, không chỉ so sánh chuỗi token.

`search_quote_analyzer` có thể được dùng để áp dụng analyzer riêng cho phrase query, ví dụ không loại một số stop words để giữ chính xác cụm từ. Nhưng nếu cấu hình khác index analyzer không phù hợp, phrase query có thể mất khả năng khớp. Luôn tạo bộ test cho `match`, `match_phrase` và các cụm có stop word.

## 10. Synonym graph và đồng nghĩa

Với synonym nhiều từ như:

~~~text
tv, television
wireless headset, bluetooth headset
~~~

Không nên chỉ nối các token bằng synonym filter đơn giản mà bỏ qua thứ tự và vị trí. **`synonym_graph`** được thiết kế để biểu diễn các lựa chọn synonym dạng token graph, đặc biệt hữu ích cho synonym search-time và phrase query.

Một số lưu ý:

- Đặt lowercase/normalization phù hợp trước synonym filter để rule và query cùng dạng.
- Rule tương đương (`a, b`) khác rule ánh xạ một chiều (`a => b`).
- Synonym nhiều từ có thể tạo các đường token khác nhau; kiểm tra `explain: true` và phrase behavior.
- Không nên mở rộng synonym quá rộng vì có thể tăng recall nhưng làm precision giảm.
- Thay đổi synonym có thể cần reload search analyzers hoặc cập nhật index/config theo cách hỗ trợ của phiên bản và loại filter.

Nếu synonym được áp dụng ở **index time**, thay đổi rule không tự biến đổi token cũ trong inverted index; muốn có kết quả mới thường cần reindex. Dùng search-time synonym thường linh hoạt hơn nhưng cần quản lý độ trễ và tính nhất quán giữa các node.

## 11. Multi-field: một nội dung, nhiều cách tìm kiếm

Một field không nhất thiết phải phục vụ mọi mục đích bằng một analyzer. Multi-field cho phép lập chỉ mục cùng giá trị theo nhiều cách:

~~~json
{
  "title": {
    "type": "text",
    "analyzer": "product_text",
    "fields": {
      "raw": {
        "type": "keyword"
      },
      "folded": {
        "type": "text",
        "analyzer": "product_folded"
      },
      "autocomplete": {
        "type": "text",
        "analyzer": "product_edge_index",
        "search_analyzer": "product_search"
      }
    }
  }
}
~~~

| Field | Mục tiêu | Query thường dùng |
| --- | --- | --- |
| `title` | Full-text relevance | `match`, `match_phrase` |
| `title.raw` | Exact match, sort, aggregation | `term`, `terms`, sort |
| `title.folded` | Tìm kiếm không phân biệt một số dấu/biến thể | `match` |
| `title.autocomplete` | Tiền tố/autocomplete | `match` hoặc query được thiết kế cho edge n-gram |

Đây là các inverted index riêng cho cùng dữ liệu nguồn, do đó **tăng dung lượng và chi phí indexing**. Chỉ tạo multi-field khi có nhu cầu thực tế và benchmark phù hợp.

## 12. Thay đổi analyzer sau khi đã có dữ liệu

Analyzer là một phần của schema tìm kiếm. Nếu thay index analyzer, các token đã tạo trong inverted index không tự thay đổi. Cập nhật cấu hình không tự phân tích lại những document cũ.

~~~mermaid
flowchart LR
    A["Index v1 + analyzer cũ"] --> B["Tạo index v2 + analyzer mới"]
    B --> C["Analyze API và kiểm thử query"]
    C --> D["Reindex dữ liệu"]
    D --> E["Đồng bộ thay đổi phát sinh"]
    E --> F["Đối soát relevance và dữ liệu"]
    F --> G["Chuyển alias đọc/ghi"]
~~~

Lưu ý:

- **Index analyzer** đã dùng cho dữ liệu cũ không thể chỉ đổi cấu hình rồi mong token cũ được tạo lại; cần reindex để xây inverted index mới.
- Một số thuộc tính search-time có thể điều chỉnh độc lập theo API/phiên bản, nhưng cần xác minh khả năng cập nhật và kiểm thử query trước khi triển khai.
- Reindex không tự sao chép đầy đủ mapping, settings và alias; phải tạo index đích với analyzer mới trước.
- Trong khi reindex, các thao tác create/update/delete phát sinh cần được đồng bộ bằng cửa sổ tạm dừng ghi, CDC/outbox hoặc dual-write có kiểm soát.
- Chỉ chuyển alias sau khi đã kiểm tra số document, ID, delta, kết quả query và độ trễ.

## 13. Quy trình phát hiện lệch token trong môi trường thực tế

Khi người dùng báo “chuỗi này có trong document nhưng tìm không ra”, làm theo trình tự:

**Bước 1 — Xác minh document và index.**

~~~http
GET /products/_doc/p-1001
~~~

Kiểm tra `_index`, `_id`, `_source`, routing và trạng thái document. Nếu Get không tìm thấy, điều tra ID/index/routing trước khi kết luận analyzer lỗi.

**Bước 2 — Đọc mapping và settings.**

~~~http
GET /products/_mapping
GET /products/_settings?filter_path=*.settings.index.analysis
~~~

Xác định đúng field, multi-field, analyzer và search analyzer. Nếu alias trỏ nhiều index, kiểm tra mapping của các index liên quan.

**Bước 3 — Chạy Analyze API cho nội dung document.**

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_index",
  "text": "Nội dung nguyên bản trong document"
}
~~~

**Bước 4 — Chạy Analyze API cho query.**

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "Nội dung người dùng nhập"
}
~~~

**Bước 5 — So sánh token.**

Lập bảng:

| Token index | Token query | Nhận xét |
| --- | --- | --- |
| `bluetooth` | `bluetooth` | Khớp |
| `cafe` | `café` | Lệch folding |
| `run` | `running` | Lệch stemming |
| Không có `the` | Có `the` | Lệch stop words; xét operator/phrase |

**Bước 6 — Kiểm tra loại query.**

Nếu đang dùng `term` trên field `text`, thử `match` để xác nhận full-text semantics. Nếu dùng `match_phrase`, kiểm tra token positions và stop-word behavior. Nếu dùng `prefix` hoặc wildcard, kiểm tra field type và term đã index.

**Bước 7 — Kiểm tra visibility và relevance.**

Nếu document vừa được ghi, Search API có thể cần refresh. Nếu query có hit nhưng document không nằm trong top, dùng `_explain`, kiểm tra sort/boost/filter thay vì tiếp tục sửa analyzer.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `match` không tìm được chuỗi có dấu | Index và search folding khác nhau | So sánh Analyze API hai phía |
| Chữ hoa không khớp | Thiếu lowercase ở một analyzer | Chuẩn hóa đồng nhất |
| Từ số nhiều/biến thể không khớp | Stemming chỉ chạy ở một phía hoặc sai ngôn ngữ | Kiểm tra stemmer và field type |
| Phrase query không khớp | Token position/stop word khác nhau | Kiểm tra position và `search_quote_analyzer` |
| `term` không tìm được từ trên field text | Query không được phân tích | Dùng `match` hoặc exact keyword field đúng mục đích |
| Synonym không có tác dụng | Filter không gắn vào search analyzer hoặc rule sai | Analyze với synonym analyzer và kiểm tra mapping |
| Query tìm được nhưng top result kém | Relevance/boost/sort, không phải lỗi token | Dùng `_explain`, đánh giá ranking |
| Query vừa ghi chưa tìm thấy | Search chưa refresh | Kiểm tra refresh và near real-time semantics |
| Tiếng Việt không dấu vẫn miss | Chuẩn hóa `đ`, dấu hoặc segmentation chưa đầy đủ | Kiểm thử Unicode và chuẩn hóa riêng |
| Mapping đúng nhưng alias trả kết quả khác | Alias trỏ nhiều index có analyzer/mapping không đồng nhất | Kiểm tra từng index và chuẩn hóa schema |

## 15. Bài thực hành tự kiểm tra

1. Tạo hai analyzer: index dùng `lowercase` + `asciifolding`, search chỉ dùng `lowercase`. Chạy cùng input `Café BLUETOOTH` và ghi lại token khác nhau.
2. Dùng `match` và `term` để truy vấn cùng field `text` với chuỗi chữ hoa. Giải thích vì sao kết quả khác nhau.
3. Cấu hình stop filter chỉ ở index analyzer, sau đó thử `match` với operator OR, operator AND và `match_phrase`. Điều gì thay đổi?
4. Tạo analyzer có stemmer ở index nhưng không có ở search. Thử cặp `running`/`run` và giải thích token mismatch.
5. Tạo `synonym_graph` cho `tv, television`, index document chứa `television` và query `TV`. Kiểm tra token graph bằng Analyze API.
6. Dùng `explain: true` để xác định filter nào làm mất token hoặc thay đổi vị trí.
7. Thử tiếng Việt với `Đặng`, `đặng`, `dang`, `điện thoại`, `dien thoai`. Xây test case cho chữ `đ` và dấu thanh.
8. Tạo field `title` dạng text cùng multi-field `title.raw` dạng keyword. So sánh `match` và `term` theo đúng mục đích.
9. Một alias trỏ hai index có search analyzer khác nhau. Giải thích vì sao cùng một query có thể cho kết quả không đồng nhất và đề xuất cách chuẩn hóa schema.
10. Viết checklist debug khi người dùng báo document có trong `_source` nhưng không tìm thấy bằng `match_phrase`.

## 16. Tổng kết

**Index analyzer** quyết định token được ghi vào inverted index; **search analyzer** quyết định token được tạo từ query; **search quote analyzer** có thể áp dụng quy tắc riêng cho phrase query. Analyzer không cần giống nhau tuyệt đối, nhưng khác biệt phải được thiết kế và kiểm thử để token query vẫn tương thích với token document.

Khi gặp lỗi tìm kiếm, hãy kiểm tra theo thứ tự **document → mapping → index tokens → query tokens → query semantics → refresh → relevance**. Analyze API, đặc biệt với `explain: true`, là công cụ trung tâm để tìm ra bước làm token thay đổi. Với tiếng Việt, cần kiểm tra dấu, chữ `đ`, Unicode và phân đoạn từ; với synonym, stop words, stemming và n-gram, cần kiểm tra cả vị trí token lẫn ngữ nghĩa của query.

Chọn analyzer đúng giúp kết quả full-text ổn định, dễ giải thích và phù hợp hơn với yêu cầu sản phẩm. Đây cũng là nền tảng để xây dựng relevance scoring, tìm kiếm đa ngôn ngữ, autocomplete và tích hợp Elasticsearch trong Java/Spring Data Elasticsearch.

### Tài liệu tham khảo

- [Elasticsearch – Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elasticsearch – Analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/analyzer)
- [Elasticsearch – Search analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer)
- [Elasticsearch – Search quote analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-quote-analyzer)
- [Elasticsearch – Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elasticsearch – Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter)
- [Elasticsearch – Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query)
- [Elasticsearch – Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query)
