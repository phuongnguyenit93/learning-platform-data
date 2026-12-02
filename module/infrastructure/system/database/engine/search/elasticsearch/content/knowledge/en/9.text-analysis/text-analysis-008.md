# N-gram, edge n-gram và đánh đổi kích thước chỉ mục

Elasticsearch sử dụng Apache Lucene để xây dựng **inverted index** và tìm kiếm trên các trường `text`. Trước khi lưu vào inverted index, nội dung được **analyzer** biến thành các token. Hai kỹ thuật phân tích văn bản thường được nhắc đến khi xây dựng tìm kiếm gõ đến đâu gợi ý đến đó hoặc tìm theo một phần từ là **n-gram** và **edge n-gram**.

Chúng có điểm chung là tạo **nhiều token từ một từ ban đầu**, nhưng khác nhau về vị trí ký tự được lấy, kiểu truy vấn phù hợp và chi phí lưu trữ. Nếu cấu hình quá rộng, một trường văn bản ngắn cũng có thể sinh hàng chục token; với hàng triệu document và nhiều field, chỉ mục tăng đáng kể, việc ghi/merge chậm hơn và relevance scoring khó kiểm soát hơn.

Bài học thuộc chương **Phân tích văn bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, gắn với hành trình học mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn và tích hợp Java/Spring Data Elasticsearch. Mục tiêu là **biết chọn n-gram, edge n-gram hay giải pháp khác theo nhu cầu**, tự cấu hình, thử nghiệm và đánh giá bằng số liệu.

## 1. Tóm tắt khác biệt

| Tiêu chí | N-gram | Edge n-gram |
| --- | --- | --- |
| Cách tạo token | Các **đoạn con liên tiếp ở nhiều vị trí** trong từ | Các **đoạn tiền tố** bắt đầu từ một mép từ |
| Ví dụ với `"search"`, gram 2–3 | `se`, `ea`, `ar`, `rc`, `ch`, `sea`, `ear`, `arc`, `rch` | `se`, `sea` |
| Nhu cầu phù hợp | Tìm một đoạn **ở giữa từ** (*infix/substring*) | Tìm **tiền tố của từ**, autocomplete |
| Số token khi từ dài | Thường nhiều hơn rõ rệt | Thường ít hơn |
| Điểm yếu | Chỉ mục lớn, nhiễu kết quả, chấm điểm phức tạp | Không tự giải quyết tìm đoạn ở giữa từ; phụ thuộc `max_gram` |
| Có phải fuzzy search? | **Không** | **Không** |
| Có phải semantic/vector search? | **Không** | **Không** |

Ví dụ `"bluetooth"`:

- Người dùng nhập `"blu"`: **edge n-gram** có thể giúp tìm `"bluetooth"` vì `blu` là tiền tố.
- Người dùng nhập `"tooth"`: **n-gram** có thể giúp tìm `"bluetooth"` nếu gram có độ dài chứa `tooth` (5 ký tự).
- Người dùng nhập sai `"blutooth"`: không nên giả định n-gram tự giải quyết đúng toàn bộ lỗi chính tả; **fuzzy query** là cơ chế khác.
- Người dùng muốn tìm `"tai nghe không dây"` với ngữ nghĩa tương tự `"Bluetooth headset"`: cần nghiên cứu analyzer/ngôn ngữ, synonym hoặc semantic/vector search, không chỉ tăng gram.

## 2. N-gram nằm ở đâu trong quá trình text analysis?

Một **analyzer** thường gồm ba giai đoạn:

1. **Character filters** (không bắt buộc): biến đổi chuỗi đầu vào trước khi token hóa, chẳng hạn xử lý ký tự hoặc markup.
2. **Tokenizer** (bắt buộc): tách chuỗi thành các token ban đầu.
3. **Token filters** (có thể nhiều): biến đổi, loại bỏ hoặc tạo thêm token, ví dụ `lowercase`, `asciifolding`, `ngram`, `edge_ngram`.

~~~mermaid
flowchart LR
    A["Văn bản: Tai nghe Bluetooth"] --> B["Character filters (tùy chọn)"]
    B --> C["Tokenizer: standard"]
    C --> D["Tai | nghe | Bluetooth"]
    D --> E["Token filter: lowercase"]
    E --> F["tai | nghe | bluetooth"]
    F --> G{"Token filter cuối?"}
    G -->|"edge_ngram"| H["ta, tai | ng, ngh, ... | bl, blu, ..."]
    G -->|"ngram"| I["ta, ai, tai | ng, gh, ... | bl, lu, ue, ..."]
    H --> J["Inverted index"]
    I --> J
~~~

**Quan trọng:** Lucene lập chỉ mục **token**, không trực tiếp lưu “các chuỗi con của mọi document” dưới dạng một bảng tách rời. Token được đưa vào inverted index cùng metadata cần thiết cho truy vấn. Càng nhiều token và unique term, cấu trúc từ điển/postings/positions càng tốn tài nguyên.

### 2.1. Tokenizer và token filter: hai cách cấu hình

Elasticsearch hỗ trợ cả:

- **`ngram` tokenizer** và **`edge_ngram` tokenizer**: tự tách chuỗi thành các gram, với những lựa chọn như `token_chars` để xác định ký tự được coi là thành phần token.
- **`ngram` token filter** và **`edge_ngram` token filter**: tạo gram trên những token đã được tokenizer trước đó sinh ra.

Ví dụ, với `standard` tokenizer rồi mới dùng `edge_ngram` filter, mỗi **từ** như `"tai"`, `"nghe"`, `"bluetooth"` nhận một dãy tiền tố. Cấu hình này thường dễ giải thích khi giữ nguyên một trường `text` thông thường cho tìm kiếm đầy đủ.

Không được kết luận tokenizer và filter là tương đương trong mọi tình huống: **ranh giới token, vị trí, dấu câu và quy tắc ký tự** có thể khác. Hãy chọn theo dữ liệu và kiểm tra đầu ra thực tế bằng **Analyze API**.

## 3. Cơ chế sinh token và công thức chi phí

Giả sử một token có độ dài \(L\) và ta sinh các gram có độ dài từ \(m\) tới \(M\), với \(1 \le m \le M\).

### 3.1. Edge n-gram

Edge n-gram sinh một tiền tố cho mỗi độ dài hợp lệ:

~~~text
Từ gốc:  search
min_gram = 2, max_gram = 5

se
sea
sear
searc
~~~

Số tiền tố được tạo, nếu không dùng tùy chọn giữ thêm token gốc:

\[
E(L,m,M)=\max\left(0,\min(M,L)-m+1\right)
\]

Ví dụ một từ dài **10 ký tự**, `min_gram=2`, `max_gram=5`: sinh \(E=4\) gram cho từ đó.

### 3.2. N-gram

N-gram lấy mọi đoạn liên tiếp có độ dài nằm trong khoảng:

~~~text
Từ gốc:  search
min_gram = 2, max_gram = 3

Độ dài 2: se  ea  ar  rc  ch
Độ dài 3: sea ear arc rch
~~~

Số gram được tạo theo mô hình đơn giản (trước khi xét token trùng, vị trí và chi tiết implementation):

\[
N(L,m,M)=\sum_{k=m}^{\min(M,L)}(L-k+1)
\]

Với một từ dài **10 ký tự**, `min_gram=2`, `max_gram=5`:

\[
N=(10-2+1)+(10-3+1)+(10-4+1)+(10-5+1)
=9+8+7+6=30
\]

**So sánh minh họa:** cùng token dài 10 ký tự, edge n-gram tạo **4** gram còn n-gram tạo **30** gram — **7,5 lần** về số gram ở ví dụ này.

| Độ dài token | `min_gram` | `max_gram` | Edge n-gram | N-gram |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 2 | 5 | 4 | 10 |
| 10 | 2 | 5 | 4 | 30 |
| 20 | 2 | 5 | 4 | 70 |
| 10 | 3 | 5 | 3 | 21 |

**Không suy ra trực tiếp chỉ mục lớn gấp 7,5 lần.** Dung lượng đĩa còn phụ thuộc việc các gram trùng nhau, nén postings, số document, phân bố từ, positions, doc values, `_source`, segment merge, số replica và metadata Lucene. Công thức chỉ cho thấy **xu hướng mở rộng token**, không phải mô hình dự báo số byte chính xác.

### 3.3. Vì sao `min_gram=1` thường nhiều nhiễu?

N-gram một ký tự tạo các term như `a`, `b`, `c`. Các term này xuất hiện trong rất nhiều document, có độ phân biệt thấp và dễ khớp quá rộng. Trong ứng dụng autocomplete, thường nên bắt đầu với `min_gram=2` hoặc cao hơn **khi nghiệp vụ cho phép**; riêng ngôn ngữ, từ viết tắt, tên thương hiệu ngắn hoặc mã sản phẩm cần được đánh giá bằng dữ liệu thực.

Tăng `max_gram` giúp hỗ trợ truy vấn dài hơn, nhưng làm tăng lượng token và công việc indexing. Với một từ rất dài và gram range rộng, chi phí có thể tăng đáng kể.

## 4. Index analyzer khác search analyzer

Một thiết kế thường dùng là:

- **Lúc index:** tạo token tiền tố/đoạn con bằng n-gram hoặc edge n-gram.
- **Lúc search:** phân tích đầu vào theo tokenizer và chuẩn hóa thông thường, **không** tiếp tục biến toàn bộ query thành hàng chục gram.

Lý do: nếu cùng mở rộng cả tài liệu và query thành rất nhiều token, một truy vấn đơn giản có thể khớp một số gram rời rạc, làm nhiễu kết quả và khó kiểm soát Boolean logic, phrase semantics hoặc `_score`.

Elasticsearch cho phép chọn **`analyzer`** cho quá trình lập chỉ mục và **`search_analyzer`** cho quá trình tìm kiếm trên trường `text`.

~~~json
{
  "type": "text",
  "analyzer": "title_edge_index",
  "search_analyzer": "title_search"
}
~~~

Thiết kế này **không bắt buộc** cho mọi hệ thống. Với tìm kiếm đoạn giữa từ dài hơn `max_gram`, đôi khi cần query analyzer n-gram, mô hình khác hoặc kết hợp nhiều trường; nhưng phải thử nghiệm tính đúng đắn và chi phí. Đừng cho rằng `search_analyzer` không n-gram sẽ tự tìm được một đoạn dài bất kỳ trong field n-gram.

### 4.1. Chuẩn hóa phải nhất quán

Nếu index dùng `lowercase`, search cũng nên dùng `lowercase`. Nếu cần bỏ dấu tiếng Việt, việc dùng `asciifolding` phải được đánh giá trên cả hai hướng phân tích và dữ liệu nghiệp vụ. Bỏ dấu có thể làm tăng recall nhưng cũng hợp nhất những từ có ý nghĩa khác nhau; không phải mọi sản phẩm tìm kiếm tiếng Việt đều nên bỏ dấu hoàn toàn.

Với Unicode tiếng Việt, ví dụ `"điện thoại"`, tokenization, dấu thanh, chuỗi ở dạng NFC/NFD và các quy tắc normalizer có thể ảnh hưởng kết quả. **Không dự đoán chính xác token chỉ bằng mắt**; dùng Analyze API với dữ liệu thực tế, kể cả dấu, số, dấu nối và từ viết tắt.

## 5. Lab: tạo ba trường cho ba nhu cầu tìm kiếm

Thực hành trên một index thử nghiệm tên `catalog-grams-lab`. Ta giữ:

1. `title`: văn bản thông thường cho tìm kiếm toàn văn và chấm điểm.
2. `title.prefix`: multi-field dùng **edge n-gram** cho autocomplete theo tiền tố của từ.
3. `title.contains`: multi-field dùng **n-gram** cho tìm đoạn nằm bên trong một từ.

Như vậy ứng dụng có thể lựa chọn trường theo **ý định của người tìm kiếm** thay vì thay toàn bộ việc phân tích title bằng n-gram.

### Bước 1. Tạo index với custom analyzer

~~~http
PUT /catalog-grams-lab
Content-Type: application/json

{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "max_ngram_diff": 8
    },
    "analysis": {
      "filter": {
        "title_edge_filter": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 10
        },
        "title_middle_filter": {
          "type": "ngram",
          "min_gram": 3,
          "max_gram": 5
        }
      },
      "analyzer": {
        "title_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "title_edge_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "title_edge_filter"]
        },
        "title_ngram_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "title_middle_filter"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "title_search",
        "fields": {
          "prefix": {
            "type": "text",
            "analyzer": "title_edge_index",
            "search_analyzer": "title_search"
          },
          "contains": {
            "type": "text",
            "analyzer": "title_ngram_index",
            "search_analyzer": "title_search"
          }
        }
      },
      "category": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

**Giải thích cấu hình:**

- `title_edge_filter`: tạo các tiền tố từ 2 đến 10 ký tự cho **mỗi token đã được `standard` tokenizer tách ra**.
- `title_middle_filter`: tạo các n-gram từ 3 đến 5 ký tự trên các token, có thể khớp đoạn bên trong một từ.
- `title_search`: chuẩn hóa tìm kiếm ở mức từ thông thường và chuyển chữ về thường.
- `title.prefix` và `title.contains`: là **hai multi-field của cùng dữ liệu `title`**, mỗi field có inverted index riêng; không phải hai trường JSON bắt buộc phải gửi trong document.
- `number_of_replicas: 0`: chỉ phù hợp với lab một node, **không phải lựa chọn mặc định cho production**.
- `index.max_ngram_diff: 8`: cho phép chênh lệch `10-2=8` của edge n-gram filter. Nếu bỏ qua và chênh lệch vượt giới hạn mặc định của phiên bản, cấu hình analyzer có thể bị từ chối khi tạo index.

Tránh tăng `max_ngram_diff` lên rất lớn chỉ để bỏ qua cảnh báo: phạm vi gram càng rộng thì lượng token và chi phí càng tăng. Trên hệ thống thực, nên thử với dữ liệu nhỏ trước khi tạo index lớn.

### Bước 2. Xem token thực tế bằng Analyze API

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_edge_index",
  "text": "Tai nghe Bluetooth"
}
~~~

Một số tiền tố dự kiến cho `Tai`, `nghe`, `Bluetooth`:

~~~text
tai       -> ta, tai
nghe      -> ng, ngh, nghe
bluetooth -> bl, blu, blue, bluet, blueto, ...
~~~

Với n-gram:

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_ngram_index",
  "text": "Bluetooth"
}
~~~

Các đoạn có thể xuất hiện gồm `blu`, `lue`, `uet`, `eto`, `too`, `oot`, `oth`, `blue`, `toot`, `tooth`, v.v. Chúng không nhất thiết được trả về theo thứ tự mà mắt thường liệt kê; hãy xem `token`, `position`, `start_offset` và `end_offset` của API để hiểu chính xác.

Kiểm tra analyzer dành cho tìm kiếm:

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_search",
  "text": "Tai ng"
}
~~~

Kết quả mong đợi gồm `tai` và `ng`, thay vì một tập nhiều gram của cả query. Đây là nguyên nhân truy vấn `match` có thể tìm các tiền tố đã được index.

### Bước 3. Lập chỉ mục dữ liệu mẫu

~~~http
PUT /catalog-grams-lab/_doc/p-1?refresh=wait_for
Content-Type: application/json

{
  "title": "Tai nghe Bluetooth",
  "category": "audio",
  "updated_at": "2026-11-29T10:00:00Z"
}
~~~

~~~http
PUT /catalog-grams-lab/_doc/p-2?refresh=wait_for
Content-Type: application/json

{
  "title": "Bàn phím không dây",
  "category": "accessory",
  "updated_at": "2026-11-29T10:01:00Z"
}
~~~

~~~http
PUT /catalog-grams-lab/_doc/p-3?refresh=wait_for
Content-Type: application/json

{
  "title": "Loa Bluetooth mini",
  "category": "audio",
  "updated_at": "2026-11-29T10:02:00Z"
}
~~~

`refresh=wait_for` chỉ giúp lab có thể tìm ngay sau khi ghi. Với bulk indexing lớn, không nên chờ refresh trên từng document mà hãy điều chỉnh theo nhu cầu của workload.

### Bước 4. Autocomplete bằng edge n-gram

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title.prefix": {
        "query": "tai ng",
        "operator": "and"
      }
    }
  }
}
~~~

Ở dữ liệu mẫu, kết quả kỳ vọng chứa `p-1` vì analyzer tìm kiếm tạo `tai` và `ng`, đều có trong những token tiền tố đã index.

**Giới hạn cần biết:** `match` với `operator: "and"` chỉ yêu cầu các term cùng xuất hiện, **không bảo đảm thứ tự từ hoặc một cụm từ liên tục**. Nếu autocomplete phải bảo đảm phần đầu của toàn bộ câu, hoặc có ràng buộc thứ tự nhiều từ, cần thử `match_phrase_prefix`, `search_as_you_type` hoặc thiết kế truy vấn riêng.

### Bước 5. Tìm đoạn ở giữa từ bằng n-gram

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title.contains": {
        "query": "tooth"
      }
    }
  }
}
~~~

Do `tooth` là đoạn dài 5 ký tự nằm trong `Bluetooth` và index đã tạo n-gram tối đa 5 ký tự, truy vấn trên có thể trả về `p-1` và `p-3`.

**Thử ngược lại:** query `"etooth"` dài 6 ký tự, trong khi `max_gram=5`. Với `search_analyzer: title_search`, term `etooth` không có trong inverted index do n-gram sinh ra, nên truy vấn `match` đơn giản trên `title.contains` **không tự tìm thấy** dù chuỗi gốc chứa đoạn đó.

Đó là một đánh đổi quan trọng: muốn hỗ trợ substring dài bất kỳ, cần thiết kế lại analyzer/query, dùng chiến lược khác hoặc kết hợp một trường tìm kiếm bổ sung. Tăng `max_gram` vô hạn không phải giải pháp hiệu năng tốt.

### Bước 6. Kết hợp full-text và autocomplete để kiểm soát score

Thường nên ưu tiên những document khớp full-text/term trọn vẹn, rồi mới dùng prefix field để tăng recall:

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "multi_match": {
      "query": "bluetooth",
      "fields": [
        "title^4",
        "title.prefix"
      ],
      "type": "best_fields"
    }
  }
}
~~~

Đây chỉ là **mô hình boosting ban đầu**: `^4` là trọng số minh họa, không phải giá trị tối ưu chung. Vì n-gram/edge n-gram thay đổi thống kê term và độ dài field, BM25 score giữa các multi-field **không trực tiếp đồng nghĩa với độ liên quan nghiệp vụ**. Cần đánh giá bằng tập truy vấn, click/relevance labels, chất lượng top-k và độ trễ thực tế.

## 6. Tại sao nhiều gram làm tăng kích thước chỉ mục?

Mỗi gram có thể tạo thêm dữ liệu ở một hoặc nhiều cấu trúc:

- **Term dictionary:** nhiều term phân biệt hơn cần được quản lý.
- **Postings:** term xuất hiện trong document nào; có thể kèm frequency, positions và offsets theo cấu hình field.
- **Segment files:** lượng dữ liệu để Lucene ghi, refresh, đọc và merge.
- **Bộ nhớ/cache:** các truy vấn lớn, searcher, cấu trúc segment và thông tin liên quan có thể tăng áp lực heap/bộ nhớ hệ điều hành.
- **Indexing CPU và I/O:** từ ít token đầu vào thành nhiều token đầu ra; tăng công việc phân tích và ghi inverted index.

~~~mermaid
flowchart TD
    A["Nhiều document với title"] --> B["Analyzer ngram / edge_ngram"]
    B --> C["Nhiều token trên mỗi title"]
    C --> D["Term dictionary + postings lớn hơn"]
    D --> E["Segment, disk, snapshot và merge tăng"]
    C --> F["CPU indexing / refresh tăng"]
    D --> G["Chi phí search / cache / relevance thay đổi"]
~~~

Số byte cuối cùng không nhất thiết tăng theo tỷ lệ số token vì Lucene nén và chia sẻ thông tin giữa các term/posting. Mặt khác, n-gram của cùng một tên sản phẩm có thể tạo **nhiều vị trí xuất hiện, token giống nhau và trường phụ**, khiến mức tăng thực tế tùy phân bố dữ liệu. **Phải đo, không suy luận giá thành production chỉ từ một công thức token.**

### 6.1. Multi-field có chi phí thật

Trong lab, `title`, `title.prefix` và `title.contains` là ba **đường lập chỉ mục khác nhau** từ cùng một giá trị JSON. Dù document chỉ gửi `title` một lần, Elasticsearch có thể tạo ba tập token/index structures theo analyzer tương ứng.

Multi-field là công cụ mạnh để hỗ trợ nhiều cách tìm kiếm, nhưng **không phải tính năng miễn phí về lưu trữ và CPU**. Nếu nghiệp vụ chỉ cần prefix autocomplete, đừng tự động thêm cả `title.contains` cho tất cả index.

### 6.2. Vì sao n-gram có thể làm kết quả nhiễu?

Ví dụ từ `"camera"` và `"camper"` có thể chia sẻ một số gram ngắn dù ý nghĩa khác nhau. Một query khớp một vài gram chưa chắc là kết quả đúng. Nếu search analyzer cũng sinh nhiều gram và truy vấn dùng chế độ OR, document có thể khớp một số đoạn nhỏ rời rạc, làm precision thấp.

Các vấn đề ranking khác:

1. Gram phổ biến có **IDF thấp** và làm thay đổi độ phân biệt term.
2. Một từ dài tạo nhiều token, ảnh hưởng field length/frequency và BM25 theo cách khác trường `text` bình thường.
3. Các gram ở vị trí khác nhau có thể dẫn đến match không bảo đảm **substring liên tiếp** nếu query tạo nhiều token.
4. Kết quả top-k có thể bị lấn bởi các document chứa nhiều đoạn trùng mà không thực sự phù hợp ý định người dùng.

Do đó nên tách **retrieval** (lấy candidate) và **ranking** (chọn kết quả có ích). Có thể dùng prefix/ngram field để tăng recall, kết hợp full-text field và các tín hiệu nghiệp vụ cho xếp hạng.

## 7. Đo chi phí: so sánh index chuẩn, edge và n-gram

Muốn đánh giá đáng tin cậy, hãy chạy ba cấu hình trên **cùng bộ document và cùng tải truy vấn**:

| Cấu hình A | Cấu hình B | Cấu hình C |
| --- | --- | --- |
| `title` với analyzer bình thường | `title` + `title.prefix` edge n-gram | `title` + `title.contains` n-gram |
| Baseline về index size, search latency và relevance | Đo chi phí thêm cho autocomplete | Đo chi phí thêm cho infix search |

Thử nghiệm nên cố định:

- Cùng phiên bản Elasticsearch/Lucene, hardware, số shard, replica, môi trường và dataset.
- Cùng trường `_source` và những settings không liên quan; tránh trộn khác biệt compression/replica vào kết quả.
- Cùng luồng Bulk API, batch size, refresh interval và thời điểm đo.
- Cùng tập query đại diện: từ ngắn, tiền tố dài, giữa từ, tiếng Việt có dấu/không dấu, sản phẩm phổ biến và hiếm.
- Cùng phương pháp đo p50, p95, p99 latency, indexing throughput, heap, CPU, disk và độ chính xác top-k.

### 7.1. API quan sát

~~~http
# Thông tin dung lượng primary store (không cộng replica)
GET /_cat/indices/catalog-grams-lab?v&h=index,docs.count,pri.store.size,store.size

# Thống kê segments, index và store
GET /catalog-grams-lab/_stats/store,segments,indexing,merge,refresh

# Kiểm tra các field, analyzer được khai báo
GET /catalog-grams-lab/_mapping
GET /catalog-grams-lab/_settings?filter_path=*.settings.index.analysis,*.settings.index.max_ngram_diff

# Phân tích các token của câu cụ thể
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_edge_index",
  "text": "Tai nghe Bluetooth"
}
~~~

`pri.store.size` hữu ích khi cần so sánh một bản dữ liệu primary; `store.size` tính cả bản sao nếu có. Trong lab đang để `number_of_replicas=0`, nhưng production thường có replica và mức lưu trữ khác. Các chỉ số có thể thay đổi khi segment merge diễn ra, nên đo sau khi việc nhập dữ liệu/merge nền đạt trạng thái ổn định tương đối.

### 7.2. Đọc kết quả đo đúng cách

Không chỉ nhìn một con số MB:

1. **Dung lượng:** tính `primary_store_bytes / document`, so với baseline và các trường phụ.
2. **Throughput ghi:** document/giây và CPU/đĩa trong quá trình nạp.
3. **Độ trễ tìm kiếm:** p95/p99 cho prefix, substring và full-text query.
4. **Chất lượng:** bao nhiêu query cho kết quả phù hợp trong top 5/top 10.
5. **Hoạt động nền:** refresh, merge, shard recovery và thời gian snapshot.
6. **Tính vận hành:** số shard, replica, retention và dữ liệu tăng trưởng theo tháng.

Chỉ cần vài truy vấn chạy nhanh trên 10 document là **chưa đủ** để kết luận n-gram phù hợp với vài chục triệu document.

## 8. Tối ưu cấu hình để giảm chi phí

| Quyết định | Tác động tốt | Nguy cơ / đánh đổi |
| --- | --- | --- |
| Dùng **edge n-gram** nếu chỉ cần tìm tiền tố | Ít gram hơn n-gram toàn bộ | Không tìm được infix tùy ý |
| Tăng `min_gram` | Giảm token ngắn, giảm nhiễu | Bỏ lỡ query 1–2 ký tự |
| Giảm `max_gram` | Giảm token dài và chi phí index | Query token dài hơn giới hạn có thể không khớp trên field gram |
| Chỉ thêm gram ở field cần thiết | Giảm tổng dung lượng và CPU | Cần thiết kế đường query theo field |
| Giữ trường `text` gốc | Giữ full-text/relevance bình thường | Có thêm chi phí multi-field |
| Dùng search analyzer không sinh gram | Query ít token hơn, dễ kiểm soát | Không tự hỗ trợ đoạn dài bất kỳ trên field n-gram giới hạn |
| Giới hạn query và input người dùng | Tránh tìm quá rộng/đắt | Phải cân bằng UX và yêu cầu tìm kiếm |
| Đo trên dữ liệu thật | Ra quyết định dựa trên số liệu | Tốn công xây dựng benchmark |

### 8.1. `max_gram` và truy vấn dài hơn giới hạn

Một bẫy phổ biến: index tạo gram dài tối đa 5 ký tự, nhưng search analyzer gửi token `"bluetooth"` dài 9 ký tự. Nếu field chỉ chứa các gram 3–5 và **không giữ term gốc**, truy vấn token dài 9 **không có term tương ứng** để khớp theo cách tìm `match` thông thường.

Các lựa chọn cần đánh giá:

- Giữ **multi-field `text` chuẩn** để tìm đủ từ dài.
- Tăng `max_gram` có giới hạn và đo lại dung lượng.
- Cân nhắc một analyzer ở search có cơ chế cắt/ngữ nghĩa khác, nhưng phải tránh false positive và kiểm tra ranking.
- Dùng truy vấn `prefix`, `match_phrase_prefix` hoặc kiểu field chuyên dụng nếu nhu cầu thực tế chỉ là tiền tố.

**Đừng xem `max_gram` đơn thuần là “độ dài query lớn nhất” trong mọi trường hợp:** việc khớp còn phụ thuộc tokenizer, analyzer, loại query và những field khác có tham gia.

### 8.2. Normalization và dấu tiếng Việt

Người dùng có thể nhập `"dien thoai"` nhưng dữ liệu index là `"điện thoại"`. Nếu cần tìm không dấu, có thể thử một multi-field phân tích với các bước chuẩn hóa nhất quán như `lowercase` và `asciifolding`. Tuy nhiên:

- Chuẩn hóa dấu có thể tạo **va chạm ngữ nghĩa**: những từ khác nhau chỉ bởi dấu trở thành cùng term.
- Từ viết tắt, tên hãng, mã SKU, số phiên bản và dấu nối có quy tắc khác nhau.
- N-gram được sinh **sau bước chuẩn hóa** sẽ khác n-gram trước chuẩn hóa; thứ tự filter cần được thiết kế chủ ý.
- Bộ test phải có từ có dấu, không dấu, sai dấu, viết hoa, ký tự Unicode chuẩn hóa khác nhau và từ ghép nhiều âm tiết.

Nên kiểm tra `_analyze` cho từng trường hợp và cân nhắc giữ cả field phân tích chính xác lẫn field hỗ trợ recall.

### 8.3. Thời điểm nào nên thêm n-gram cho một field?

Chỉ thêm sau khi có câu trả lời rõ cho các câu hỏi:

1. Người dùng cần tìm **đầu từ**, **đầu cụm**, **đoạn giữa từ**, hay **gợi ý theo danh sách có sẵn**?
2. Có thể dùng full-text/`match_phrase_prefix` hoặc `search_as_you_type` trước không?
3. Có yêu cầu hỗ trợ query 1 ký tự? Có thể đặt độ dài tối thiểu trước khi gửi request không?
4. Field nào phải được gram hóa? Có cần mọi field của mọi index không?
5. Hệ thống chấp nhận bao nhiêu phần trăm tăng disk/indexing latency so với baseline?

Quy tắc thực dụng: **dùng phương án ít tạo token nhất mà vẫn đáp ứng mục tiêu search**.

## 9. Những giải pháp thay thế

N-gram và edge n-gram không phải hai công cụ duy nhất cho autocomplete hoặc substring retrieval.

| Nhu cầu | Cân nhắc trước hoặc cùng n-gram | Ghi chú |
| --- | --- | --- |
| Gõ đầu từ / đầu cụm | `search_as_you_type`, `match_phrase_prefix`, edge n-gram | Khác nhau về cấu trúc index, thứ tự từ và chi phí |
| Gợi ý danh sách cụm từ đã chuẩn bị | **Completion suggester** | Phù hợp suggestion có trọng số, không phải search substring chung |
| Tìm tiền tố của một keyword ngắn | `prefix` query, `index_prefixes` khi phù hợp | Cần benchmark, không tự thay phân tích nhiều từ |
| Truy vấn wildcard trên log/mã máy sinh | `wildcard` field hoặc truy vấn wildcard có giới hạn | Chi phí theo pattern, phân bố dữ liệu và mapping |
| Sai chính tả một vài ký tự | **Fuzzy query** hoặc match có `fuzziness` | N-gram không tương đương khoảng cách chỉnh sửa |
| Tìm đồng nghĩa/ngữ nghĩa | Synonym, semantic/vector search hoặc hybrid | Không phải tác vụ chính của n-gram |
| Tìm chính xác mã SKU/ID | `keyword`, normalizer hoặc nhánh riêng | Tránh làm nát mã định danh thành gram khi không cần |

### 9.1. `search_as_you_type` cho nhiều từ

Kiểu mapping **`search_as_you_type`** có thể tự tạo các subfield hỗ trợ truy vấn theo kiểu gõ dở một cụm. Ví dụ:

~~~http
PUT /catalog-sayt-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type"
      }
    }
  }
}
~~~

Sau khi index document vào field `title`, có thể tìm bằng `bool_prefix`:

~~~http
GET /catalog-sayt-lab/_search
Content-Type: application/json

{
  "query": {
    "multi_match": {
      "query": "tai ng",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
~~~

Ở đây `_2gram` và `_3gram` là những subfield phục vụ **shingle** (cụm token), không giống trực tiếp với việc lấy mọi ký tự con 2/3 ký tự. `search_as_you_type` còn có cơ chế hỗ trợ index prefix cho truy vấn thích hợp. Cần thực hành với dữ liệu và yêu cầu về thứ tự từ thay vì suy ra nó tương đương một analyzer edge n-gram tự viết.

### 9.2. `match_phrase_prefix` không cần tự tạo hàng loạt gram

Với title đã được phân tích bằng analyzer thông thường:

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "tai ng"
      }
    }
  }
}
~~~

Truy vấn này yêu cầu prefix ở token cuối của cụm tìm kiếm, dựa trên cấu trúc term của trường `title`. Nó có những đặc điểm riêng về thứ tự từ và mở rộng prefix lúc query time; **không mặc định** nhanh hơn edge n-gram với mọi tải, nhưng là baseline hữu ích trước khi chấp nhận chi phí index lớn.

## 10. Vận hành, tuning và tích hợp Java/Spring Data

### 10.1. Analyzer là một phần của schema

Mapping và analyzer là lựa chọn thiết kế cần quản lý theo phiên bản. Khi đã index dữ liệu, **đổi index analyzer của một field hiện hữu thường không thể tái tạo token cũ tại chỗ**. Nếu cần thay `min_gram`, `max_gram`, thứ tự filter hoặc cách chuẩn hóa, phương án an toàn thường là:

~~~mermaid
flowchart LR
    A["Index v1: analyzer cũ"] --> B["Tạo index v2 với analyzer mới"]
    B --> C["Reindex dữ liệu và kiểm tra _analyze"]
    C --> D["So sánh relevance, store size, latency"]
    D --> E["Đồng bộ delta ghi trong lúc reindex"]
    E --> F["Chuyển alias read/write có kiểm soát"]
~~~

Lưu ý `_reindex` **không tự sao chép đầy đủ settings, mappings hoặc alias** của nguồn sang đích; tạo index mới với schema đúng trước. Alias giúp đổi đích logic một cách nguyên tử, nhưng **không tự đồng bộ các document thay đổi đồng thời**. Phải có chiến lược tạm dừng ghi ngắn, CDC/outbox hoặc dual-write có kiểm soát để tránh mất cập nhật.

### 10.2. Tuning không chỉ là kích thước index

Khi đưa n-gram vào hệ thống, quan sát:

- **Indexing throughput** và độ trễ bulk request.
- **Refresh/merge** time, số segments và áp lực I/O.
- **Dung lượng primary/replica**, thời gian snapshot, thời gian shard recovery.
- **Heap, CPU, filesystem cache**, tốc độ query và số request chờ.
- **Truy vấn do người dùng tạo**: độ dài, query rate, p95/p99 latency, lỗi/timeout.
- **Relevance**: precision/recall, click-through hoặc nhãn đánh giá chất lượng kết quả.

Nếu lượng gram lớn khiến shard rất nặng, đừng chỉ tăng số shard mà bỏ qua vấn đề. Cần giải quyết nguyên nhân từ analyzer và field trước; thêm shard tạo thêm chi phí cluster metadata và phối hợp query.

### 10.3. Đặt ngữ nghĩa rõ trong ứng dụng Java/Spring

Ứng dụng Java hoặc Spring Data Elasticsearch nên tách API theo mục đích:

- **Full-text search:** gọi `title` với query phân tích văn bản thông thường.
- **Autocomplete:** gọi `title.prefix` hoặc field `search_as_you_type` theo thiết kế.
- **Substring search:** chỉ gọi `title.contains` khi thật sự cần và có giới hạn về độ dài/chất lượng.
- **Filter/aggregation:** dùng các field kiểu `keyword`, numeric hoặc date thích hợp; không tự động aggregation trên trường n-gram.

Ví dụ dùng **Elasticsearch Java API Client** (giả sử `client` và DTO `ProductDoc` đã được tạo):

~~~java
var result = client.search(s -> s
        .index("catalog-grams-lab")
        .query(q -> q.match(m -> m
            .field("title.prefix")
            .query("tai ng")
            .operator(co.elastic.clients.elasticsearch._types.query_dsl.Operator.And)
        )),
    ProductDoc.class
);
~~~

Đoạn code minh họa một truy vấn `match` trên multi-field; phụ thuộc version Java API Client và import tương ứng. Khi sử dụng Spring Data Elasticsearch, có thể xây dựng Query DSL qua API của phiên bản đang dùng rồi gửi qua `ElasticsearchOperations`/client. **Không đổi tên field trong mapping mà quên cập nhật các query, DTO hoặc báo cáo liên quan.**

Nhập liệu UI nên có giới hạn độ dài, debounce, hủy request cũ khi người dùng gõ tiếp và cache hợp lý. Đây là biện pháp giảm tải query, **không thay thế** việc chọn analyzer và index structure đúng.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Tạo index lỗi liên quan chênh lệch gram | `max_gram - min_gram` vượt `index.max_ngram_diff` | Điều chỉnh dải gram hoặc setting có kiểm soát |
| Query một từ dài không match field edge/n-gram | Index chỉ có gram tối đa `max_gram`; query analyzer giữ token dài | Giữ full-text field hoặc thiết kế query/analyzer khác |
| Gõ một ký tự trả quá nhiều kết quả | `min_gram=1`, term quá phổ biến | Tăng min length UI và `min_gram` nếu phù hợp |
| Chỉ mục tăng mạnh sau khi thêm autocomplete | Tạo gram cho quá nhiều field hoặc dải gram rộng | Giới hạn field, giảm `max_gram`, đo lại |
| Tìm đoạn giữa từ không khớp | Đang dùng `edge_ngram` thay cho `ngram` | Dùng field infix riêng hoặc chiến lược khác |
| Query không dấu không tìm được từ có dấu | Chuẩn hóa index/search không thống nhất | Kiểm tra `_analyze`, thử folded field có kiểm soát |
| Kết quả có nhiều document không liên quan | Gram ngắn, query phân tích thành nhiều term rời | Tuning query, tăng độ dài tối thiểu, boost full-text |
| Autocomplete sai thứ tự từ | Dùng `match` với `operator: and` | Dùng phương án có semantics về thứ tự/cụm từ |
| Search chậm dù số document không lớn | Nhiều multi-field/gram, merge hoặc query mở rộng | Quan sát segment stats, profile query và kích thước primary store |
| Analyzer mới không áp dụng cho document cũ | Mapping/analyzer thay đổi nhưng chưa reindex | Tạo index mới, reindex và chuyển alias |

### 11.1. Quy trình debug ngắn

1. **Kiểm tra mapping:** field đang có analyzer/search_analyzer nào?
2. **Gọi `_analyze`:** token ở index time và search time thực sự là gì?
3. **Kiểm tra truy vấn:** `match`, `term`, `prefix`, `bool_prefix` hay `match_phrase_prefix`?
4. **Kiểm tra giới hạn gram:** token query có dài hơn `max_gram` không?
5. **Quan sát hệ thống:** dung lượng, segments, index/search latency và tải CPU.
6. **Đối chiếu relevance:** ví dụ thực tế nào trượt khỏi top-k, vì sao?

Tránh khắc phục bằng cách thêm gram mới khi chưa xác định lỗi nằm ở **index analysis**, **query analysis**, dữ liệu nguồn hay cách đánh giá độ liên quan.

## 12. Bài tập tự kiểm tra

1. Với token `"search"`, `min_gram=2`, `max_gram=3`, hãy liệt kê tất cả n-gram và edge n-gram. Vì sao số lượng khác nhau?
2. Tính số gram theo công thức khi token dài 12 ký tự, `min_gram=3`, `max_gram=6`. So sánh với edge n-gram cùng dải.
3. Ứng dụng bán hàng chỉ cần gõ `"blu"` để tìm `"bluetooth"`. Nên bắt đầu bằng edge n-gram hay n-gram? Có giải pháp nào không cần tự cấu hình gram?
4. Tại sao query `"tooth"` trên `title.contains` có thể match `"Bluetooth"`, nhưng `"etooth"` lại không match với `max_gram=5` và search analyzer thông thường?
5. Dùng Analyze API với `"Điện thoại"`, `"dien thoai"`, `"USB-C"` và `"X100"`. Hãy nhận xét tokenization, dấu tiếng Việt và lựa chọn chuẩn hóa.
6. Vì sao cấu hình n-gram cả lúc index và search có thể làm tăng false positives? Tìm ví dụ hai từ khác nhau cùng chia sẻ một số gram.
7. Một index 20 triệu sản phẩm tăng dung lượng mạnh sau khi thêm ba multi-field n-gram. Đề xuất quy trình benchmark để phân tách tác động của `_source`, shard/replica, segment merge và inverted index.
8. Khi đổi `min_gram/max_gram` trong production, vì sao chỉ sửa file settings và gọi refresh không đủ để viết lại các token cũ?
9. So sánh `match_phrase_prefix`, `search_as_you_type`, edge n-gram và completion suggester theo ngữ nghĩa truy vấn, kích thước index và cách dùng thực tế.
10. Một trang tìm kiếm cần đồng thời full-text, autocomplete và tìm SKU chính xác. Hãy thiết kế các field mapping và query riêng thay vì dùng n-gram cho mọi trường.

## 13. Tổng kết

**N-gram** tạo các đoạn ký tự liên tiếp ở nhiều vị trí, phù hợp cho một số bài toán tìm đoạn nằm **bên trong từ**, nhưng làm số token tăng nhanh. **Edge n-gram** chỉ tạo tiền tố của token nên thường hiệu quả hơn nếu mục tiêu là **autocomplete đầu từ**. Cả hai đều ảnh hưởng tới indexing, kích thước inverted index, merge, tìm kiếm và relevance scoring.

Thiết kế tốt cần tách **index analyzer** khỏi **search analyzer**, thử token bằng `_analyze`, đặt `min_gram`/`max_gram` có chủ đích, giữ trường full-text chuẩn khi cần, đồng thời so sánh với `search_as_you_type`, `match_phrase_prefix` hoặc completion suggester. Quyết định cuối cùng nên dựa trên **chất lượng kết quả, p95/p99 latency và mức tăng dung lượng thực tế**, không chỉ dựa trên việc một truy vấn lab có trả kết quả.

### Tài liệu tham khảo

- [Elasticsearch – N-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-ngram-tokenizer)
- [Elasticsearch – Edge n-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenizer)
- [Elasticsearch – N-gram token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-ngram-tokenfilter)
- [Elasticsearch – Edge n-gram token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenfilter)
- [Elasticsearch – Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elasticsearch – Search-as-you-type field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type)
- [Elasticsearch – Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
