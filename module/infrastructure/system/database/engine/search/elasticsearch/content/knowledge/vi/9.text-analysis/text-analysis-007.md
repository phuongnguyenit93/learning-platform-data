# Lowercase, asciifolding, stop word và stemming

## 1. Vì sao cần các bước xử lý token?

Khi người dùng tìm **“RUNNING café”** nhưng tiêu đề sản phẩm lại là **“The Running Café”**, Elasticsearch phải quyết định những chuỗi nào được coi là tương đương. Chỉ lập chỉ mục nguyên văn và so sánh toàn bộ chuỗi sẽ bỏ sót nhiều kết quả. Ngược lại, chuẩn hóa quá mạnh có thể làm mất khác biệt quan trọng giữa các từ và giảm chất lượng tìm kiếm.

Trong Elasticsearch, field `text` thường được đưa qua một **analyzer** để tạo các **token** (đơn vị tra cứu trong Lucene). Bốn nhóm xử lý phổ biến là:

- **Lowercase:** đổi chữ hoa thành chữ thường, ví dụ `Running` → `running`.
- **Asciifolding:** chuyển một số ký tự Unicode có dấu hoặc dạng mở rộng sang chuỗi ASCII gần tương đương, ví dụ `café` → `cafe`.
- **Stop word filtering:** loại bỏ những token thuộc danh sách từ dừng đã chọn, ví dụ `the`, `a`, `in` trong một bộ stop word tiếng Anh.
- **Stemming:** biến các dạng biến tố thành dạng gốc gần đúng để khớp rộng hơn, ví dụ `running` → `run` với một English stemmer thích hợp.

Bài thuộc chương **Phân tích văn bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Việc hiểu bốn bộ lọc ảnh hưởng trực tiếp tới cách thiết kế mapping, dùng `match`, `match_phrase` và Query DSL, diễn giải relevance scoring và đo độ chính xác của kết quả. Khi tích hợp Java hoặc Spring Data Elasticsearch, phần lớn hành vi này do **mapping/analyzer ở Elasticsearch** quyết định; kiểu `String` trong Java không tự chọn cách tách từ.

Sau bài học, bạn có thể giải thích vai trò, giới hạn và thứ tự của từng bộ lọc; tự chạy `_analyze` để xem token; tạo index chứa nhiều analyzer để so sánh; thực hiện truy vấn và đánh giá tác động đến recall, precision, phrase matching, độ lớn index và chi phí reindex.

## 2. Analyzer gồm những thành phần nào?

Một **custom analyzer** thường xử lý văn bản theo chuỗi:

~~~mermaid
flowchart LR
    A["Input: The Running in a Café"] --> B["Character filters (nếu có)"]
    B --> C["Tokenizer: standard"]
    C --> D["lowercase"]
    D --> E["asciifolding"]
    E --> F["stop: English"]
    F --> G["stemmer: English"]
    G --> H["Terms: run, cafe"]
    H --> I["Lucene inverted index"]
~~~

Để phân biệt đúng các lớp:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Character filter** | Biến đổi chuỗi trước khi tokenizer chạy | Thay thế pattern/HTML entity trong cấu hình phù hợp |
| **Tokenizer** | Chia chuỗi thành các token theo ranh giới | `standard` tách `The Running in a Café` thành các token |
| **Token filter** | Thêm, bỏ hoặc thay token sau tokenizer | `lowercase`, `asciifolding`, `stop`, `stemmer` |
| **Analyzer** | Kết hợp tokenizer, char filter và token filter | `custom` analyzer do ứng dụng định nghĩa |
| **Normalizer** | Chuẩn hóa trường `keyword`, vẫn phải cho ra một token | `lowercase` + `asciifolding` trên mã/nhãn khi phù hợp |

**Token không chỉ là chuỗi.** Kết quả `_analyze` thường có `token`, `start_offset`, `end_offset`, `type`, `position`. Vị trí token quan trọng với phrase query; việc bỏ stop word có thể để lại **khoảng vị trí** giữa các token còn lại.

### 2.1. Hai thời điểm phân tích

- **Index-time analysis:** Khi ghi document, analyzer của field sinh term để lưu trong inverted index.
- **Search-time analysis:** Khi gửi truy vấn full-text như `match`, Elasticsearch phân tích văn bản truy vấn theo analyzer tìm kiếm của field (nếu có), rồi tạo truy vấn trên các term.

Ví dụ hai phía cùng dùng analyzer phù hợp:

~~~text
Index text:   "The Running Café"
  analyzer:   the -> [stop: bỏ]
              running -> run
              café -> cafe
  terms:      run, cafe

Search text:  "RUNNING cafe"
  analyzer:   running -> run
              cafe -> cafe
  terms:      run, cafe
~~~

Truy vấn có khả năng khớp vì index và search sinh ra các term tương thích. Nếu phía ghi dùng stemming mà phía tìm lại dùng một analyzer rất khác, hệ thống có thể bỏ sót document hoặc tăng false positive. Mục tiêu là thiết kế **tương thích**, không nhất thiết mọi trường hợp phải dùng đúng một analyzer cho cả hai thời điểm.

### 2.2. Thứ tự bộ lọc có ý nghĩa

Với một analyzer tiếng Anh thường dùng:

~~~text
standard tokenizer
  -> lowercase
  -> asciifolding
  -> stop
  -> stemmer
~~~

Đặt `lowercase` trước bước so sánh với danh sách stop word giúp xử lý chữ hoa/chữ thường nhất quán. Nếu dùng asciifolding trước stop filter, cần chú ý **danh sách stop word phải ở dạng phù hợp với token sau folding**. Sau cùng, stemming xử lý những token còn lại.

Không có một thứ tự duy nhất đúng cho mọi ngôn ngữ. Ví dụ ở hệ thống dùng synonym, elision, stop word có ngữ cảnh hoặc xử lý tiếng Việt, thứ tự analyzer cần được thử nghiệm và bảo đảm không phá vỡ hành vi của synonym/phrase query.

## 3. Lowercase: chuẩn hóa chữ hoa và chữ thường

Bộ lọc `lowercase` thay thế ký tự chữ hoa bằng chữ thường ở cấp token.

~~~text
Input:   "WiReLeSs HEADPHONES"
Tokens:  "wireless", "headphones"
~~~

Nhờ đó, `match title="WIRELESS"` có thể tìm document có `title="Wireless Headphones"` nếu cả index-time và search-time analyzer phù hợp.

### 3.1. Lowercase không đồng nghĩa bỏ dấu

~~~text
"CAFÉ" -> "café"     (lowercase)
"café" -> "cafe"     (asciifolding, nếu áp dụng)
~~~

Lowercase **không biến** `café` thành `cafe`. Đây là hai việc độc lập. Nó cũng không tự biến `running` thành `run`, không bỏ `the`, và không phân tích một tên sản phẩm thành các ý nghĩa nghiệp vụ.

### 3.2. Các trường hợp ngôn ngữ đặc biệt

Thao tác chữ hoa/chữ thường phụ thuộc quy tắc Unicode/ngôn ngữ. Elasticsearch có hỗ trợ cấu hình lowercase filter với những lựa chọn ngôn ngữ đặc biệt trong một số trường hợp (ví dụ tiếng Thổ Nhĩ Kỳ). Đừng tự giả định phép đổi chữ thường của mọi ngôn ngữ đều tương đương một phép đổi ASCII.

Nếu nghiệp vụ yêu cầu phân biệt chữ hoa/chữ thường (mã sản phẩm, mã định danh, token bảo mật), **không nên** áp dụng lowercasing một cách vô điều kiện. Các giá trị kiểu này thường dùng `keyword` không normalizer, hoặc normalizer có quy tắc nghiệp vụ được xác định rõ.

## 4. Asciifolding: chuẩn hóa dấu và ký tự Unicode

`asciifolding` là một **token filter** thay thế nhiều ký tự không thuộc ASCII bằng ký tự ASCII tương đương gần đúng.

~~~text
"café"    -> "cafe"
"résumé"  -> "resume"
"naïve"   -> "naive"
~~~

Trong ứng dụng tìm sản phẩm, người dùng có thể gõ `cafe` thay cho `café` hoặc ngược lại. Asciifolding thường làm tăng khả năng hai dạng nhập này khớp nhau.

**Lưu ý về ngữ nghĩa:** đó là **chuẩn hóa ký tự**, không phải dịch thuật, phiên âm chính xác cho mọi ngôn ngữ hay phân đoạn từ. Hai từ vốn khác nhau có thể cùng rơi vào một dạng ASCII, khiến precision giảm. Đặc biệt với tiếng Việt, bỏ dấu có thể hợp nhất các từ khác nghĩa; không nên coi asciifolding là giải pháp đầy đủ cho tìm kiếm tiếng Việt.

### 4.1. Khác biệt giữa lowercasing và folding

| Văn bản | Sau lowercase | Sau lowercase + asciifolding |
|---|---|---|
| `CAFÉ` | `café` | `cafe` |
| `RÉSUMÉ` | `résumé` | `resume` |
| `NAÏVE` | `naïve` | `naive` |
| `RUNNING` | `running` | `running` |

Chữ `RUNNING` không có dấu cần fold, và asciifolding không thực hiện stemming.

### 4.2. Giữ cả token gốc với `preserve_original`

Bộ lọc `asciifolding` có tùy chọn `preserve_original`. Khi bật, analyzer có thể sinh **cả token gốc và token đã fold**:

~~~json
{
  "type": "asciifolding",
  "preserve_original": true
}
~~~

Ví dụ `café` có thể góp cả `café` và `cafe` vào chuỗi token ở cùng vị trí. Cách này giữ thêm dấu vết từ gốc, nhưng cũng tăng số term và có thể tác động tới scoring/phrase query. Phải thử với `_analyze` và dữ liệu thực tế để tránh suy đoán.

**Khi nào cân nhắc?** Muốn hỗ trợ cả dạng có dấu và không dấu nhưng vẫn còn khả năng phân biệt để điều chỉnh relevance bằng field/subfield khác. Nếu chỉ cần exact match theo giá trị chuẩn hóa, `keyword` cùng normalizer phù hợp có thể đơn giản hơn.

## 5. Stop word: loại bỏ token theo danh sách

**Stop word** là token được coi là ít hữu ích đối với một loại truy vấn cụ thể và có thể loại bỏ trong analysis. Ví dụ bộ stop word tiếng Anh thông dụng chứa nhiều từ như `the`, `a`, `in`, `and`, `of`.

~~~text
Input:      "The Running in a Café"
Sau fold:   the, running, in, a, cafe
Sau stop:   running, cafe
~~~

### 5.1. Stop word do ai quyết định?

Không có danh sách từ dừng “đúng” cho mọi dữ liệu. Trong Elasticsearch, bạn có thể dùng:

- Một bộ có sẵn như `_english_` khi làm việc với tiếng Anh.
- Danh sách từ dừng tự khai báo bằng `stopwords`.
- Bộ được quản lý ngoài cấu hình analyzer (khi môi trường và cơ chế deployment hỗ trợ), với quy trình kiểm soát phiên bản.

Ví dụ filter cho một tập stop word nhỏ:

~~~json
{
  "type": "stop",
  "stopwords": ["the", "a", "and"]
}
~~~

**Không nên** sao chép stop list tiếng Anh sang văn bản tiếng Việt rồi kỳ vọng hợp lý. Một danh sách stop word tiếng Việt cũng phải được kiểm tra trên câu truy vấn thực tế; các từ chức năng đôi khi rất quan trọng để phân biệt ý nghĩa.

### 5.2. Điểm có lợi và cái giá của stop word

**Lợi ích có thể có:** giảm số term phổ biến trong inverted index, giảm nhiễu từ những từ quá thường gặp và thay đổi mức độ phân biệt của các truy vấn tìm kiếm.

**Rủi ro:** truy vấn chỉ có stop word có thể trở thành **zero-token query**; phrase query có thể bị ảnh hưởng bởi khoảng vị trí; việc loại bỏ một từ có ý nghĩa phủ định hoặc chỉ định có thể đổi ngữ nghĩa. Chẳng hạn các cụm tiếng Anh kiểu “to be or not to be” hoặc tên thương hiệu/tên tác phẩm phụ thuộc stop word có thể cần giữ nguyên.

Với `match`, khi tất cả token truy vấn bị loại, mặc định `zero_terms_query: none` thường dẫn tới **không có hit**. Có thể cấu hình `zero_terms_query: all` cho tình huống phù hợp, nhưng như vậy truy vấn bị phân tích rỗng có thể trả **toàn bộ document**, dễ tạo kết quả ngoài mong muốn. Hãy chọn theo hành vi ứng dụng thay vì bật toàn cục.

### 5.3. Stop filter và phrase matching

Stop filter thường giữ **thông tin khoảng cách vị trí** để một phrase query vẫn có thể phản ánh vị trí tương đối của các term còn lại. Ví dụ hai câu `"running in a cafe"` và `"running cafe"` có thể tạo hai đồ hình vị trí khác nhau sau khi bỏ stop words.

Không thể kết luận hai phrase này sẽ khớp giống nhau chỉ vì còn cùng tập token `run, cafe`. Cần kiểm tra `position` trong `_analyze` và thử `match_phrase`/`slop` trên chính mapping đang dùng.

## 6. Stemming: gom các dạng biến tố về một dạng chung

**Stemming** dùng thuật toán ngôn ngữ để biến các biến thể của từ về **stem** phục vụ khớp tìm kiếm. Với English stemmer thích hợp:

~~~text
running    -> run
connected  -> connect
connections -> connect
~~~

Mục đích không phải sinh ra một từ điển hoàn chỉnh. Stem có thể không phải từ đúng chính tả, và một số hình thái khác nhau vẫn không được gom về cùng stem. Điều này khác **lemmatization** (quy về dạng từ điển dựa trên hiểu biết hình thái/ngữ cảnh).

### 6.1. Khi nào stemming hữu ích?

Ứng dụng tìm kiếm bài viết hoặc sản phẩm bằng tiếng Anh thường muốn `running` và `run` liên quan nhau. Stemming có thể tăng **recall**: người dùng gõ một dạng nhưng tìm được document chứa dạng biến tố khác.

Đánh đổi là **over-stemming**: hai từ không nên đồng nhất bị gom về cùng stem, làm giảm precision; hoặc **under-stemming**: hai dạng đáng lẽ liên quan nhưng vẫn khác nhau. Thuật toán mạnh/yếu phải chọn theo mục tiêu relevance.

Ví dụ các stemmer tiếng Anh có thể bao gồm nhiều mức xử lý như `english`, `light_english`, `minimal_english` tùy những ngôn ngữ/biến thể được phiên bản Elasticsearch hỗ trợ. Không mặc định “stemming càng mạnh càng tốt”.

### 6.2. Stemming phụ thuộc ngôn ngữ

Một English stemmer **không phù hợp để áp trực tiếp cho tiếng Việt**. Tiếng Việt có đặc điểm hình thái, từ ghép và phân đoạn từ khác tiếng Anh. Các yêu cầu thường quan trọng hơn là xử lý dấu, tách từ tiếng Việt, tên riêng, cách viết tắt và synonym theo ngữ cảnh. Với dữ liệu đa ngôn ngữ, cân nhắc field/subfield hoặc index theo ngôn ngữ, hoặc chọn analyzer dựa trên metadata ngôn ngữ đã kiểm chứng.

### 6.3. Không stem những token cần giữ nguyên

Tên thương hiệu, mã sản phẩm, từ chuyên ngành và tên viết tắt đôi khi cần tránh stemming. Có thể thiết kế field `keyword` cho mã chính xác hoặc dùng **keyword marker token filter** ở các analyzer có stemming để bảo vệ token đã xác định trước.

Ví dụ khái niệm:

~~~json
{
  "type": "keyword_marker",
  "keywords": ["running"]
}
~~~

Trong một chain đặt `keyword_marker` **trước stemmer**, token `running` được đánh dấu để stemmer bỏ qua. Việc này không giống field `keyword`: đây chỉ là **một bộ lọc trong pipeline của field text** để bảo vệ một số token đặc biệt.

## 7. Thiết kế analyzer kết hợp bốn bộ lọc

Một pipeline phù hợp để **thử nghiệm với tiếng Anh**:

~~~json
{
  "settings": {
    "analysis": {
      "filter": {
        "english_stop": {
          "type": "stop",
          "stopwords": "_english_"
        },
        "english_stem": {
          "type": "stemmer",
          "language": "english"
        }
      },
      "analyzer": {
        "english_main": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "english_stop",
            "english_stem"
          ]
        }
      }
    }
  }
}
~~~

**Ý nghĩa từng dòng trong `filter`:**

1. `lowercase`: `The` → `the`; `Running` → `running`.
2. `asciifolding`: `Café` đã lowercase thành `café`, tiếp tục thành `cafe`.
3. `english_stop`: loại `the`, `in`, `a` nếu chúng thuộc bộ stop word.
4. `english_stem`: biến `running` thành `run`.

Với câu **“The Running in a Café”**, các token cuối mong đợi là **`run` và `cafe`**; số vị trí và offset phải đọc từ Analyze API. Đây là ví dụ mô tả pipeline; kết quả chính xác luôn phụ thuộc analyzer và phiên bản được dùng.

### 7.1. Vì sao không chỉ dùng analyzer `english` có sẵn?

Elasticsearch có analyzer ngôn ngữ tích hợp, trong đó có `english`, với pipeline xử lý phù hợp ngôn ngữ. Có thể dùng built-in analyzer thay vì tự xây khi hành vi đáp ứng nhu cầu. Nhưng bài này dùng custom analyzer để **nhìn rõ vai trò từng filter**, thay đổi một filter độc lập và phân tích tác động lên truy vấn.

Không mặc định pipeline mẫu `lowercase → asciifolding → stop → stemmer` **hoàn toàn giống** analyzer `english` built-in. Bộ dựng sẵn có thể có những bước khác như xử lý sở hữu cách hoặc danh sách stop/stem khác. Nếu muốn thay thế analyzer có sẵn, hãy so token thực nghiệm chứ không dựa vào tên.

### 7.2. Keyword field và normalizer khác custom analyzer text

Nếu `brand` là `keyword`, không dùng analyzer tách nhiều token như trên. Một normalizer có thể dùng các phép biến đổi được hỗ trợ như `lowercase` và `asciifolding`, nhưng **kết quả phải giữ một token**. Không đưa `stop` hoặc `stemmer` vào mọi keyword field với kỳ vọng sử dụng như text.

Ví dụ SKU `RU-001` và `ru-001` có thể là cùng mã hoặc hai mã riêng tùy nghiệp vụ. Quyết định chuẩn hóa là một **quy tắc dữ liệu**, không phải chỉ là lựa chọn tối ưu search.

## 8. Lab thực hành bằng REST API

Lab tạo một index với nhiều analyzer để so sánh từng bước và quan sát Query DSL. Cần Elasticsearch hỗ trợ tạo index/settings/analyze APIs; các dịch vụ managed hoặc Serverless có thể giới hạn setting, quyền hoặc API nên hãy đối chiếu theo môi trường thực tế.

### 8.1. Chuẩn bị

Ví dụ sử dụng **Bash và `curl`**. Với PowerShell, có thể chạy bằng WSL/Git Bash hoặc chuyển cú pháp biến môi trường, multiline và trích dẫn cho phù hợp.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_text_analysis_007"
~~~

Dùng endpoint HTTPS và API key quyền tối thiểu cần thiết. Không đưa secret thật vào Git, tài liệu, log hoặc màn hình chia sẻ. Index trong ví dụ chỉ dành cho lab; nếu đã có index trùng tên, hãy xác minh trước và chọn tên lab khác.

### 8.2. Bước 1 — tạo index gồm nhiều analyzer để đối chiếu

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "english_stop": {
            "type": "stop",
            "stopwords": "_english_"
          },
          "english_stem": {
            "type": "stemmer",
            "language": "english"
          },
          "fold_preserve": {
            "type": "asciifolding",
            "preserve_original": true
          }
        },
        "analyzer": {
          "only_lower": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          },
          "fold_only": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          },
          "fold_preserve_demo": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "fold_preserve"]
          },
          "english_main": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": [
              "lowercase",
              "asciifolding",
              "english_stop",
              "english_stem"
            ]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "english_main",
          "fields": {
            "folded": {
              "type": "text",
              "analyzer": "fold_only"
            },
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "category": { "type": "keyword" },
        "lang": { "type": "keyword" }
      }
    }
  }'
~~~

**Giải thích:**

- `only_lower`: tách từ + lowercase, giữ dấu, chưa bỏ stop word và chưa stemming.
- `fold_only`: thêm asciifolding, vẫn giữ stop word và dạng biến tố.
- `fold_preserve_demo`: giữ cả dạng gốc và dạng folded trong lúc phân tích.
- `english_main`: đủ bốn nhóm xử lý trong tiêu đề bài học.
- `title`: field `text` chính dùng `english_main`.
- `title.folded`: **multi-field** của cùng giá trị, chỉ lower + fold để so sánh và giữ nguyên dạng từ.
- `title.raw`: `keyword` giữ toàn chuỗi để làm exact match/sort khi cần.

`title.folded` và `title.raw` là subfield trong mapping; document JSON chỉ cần gửi `"title"` một lần. Elasticsearch tự tạo cấu trúc index khác nhau cho các subfield.

### 8.3. Bước 2 — chạy Analyze API từng analyzer

Trước hết, thử **only_lower**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "only_lower",
    "text": "The Running in a Café"
  }'
~~~

Khi đọc trường `tokens[*].token`, kết quả mong đợi:

~~~json
["the", "running", "in", "a", "café"]
~~~

Tiếp theo, thử **fold_only**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "fold_only",
    "text": "The Running in a Café"
  }'
~~~

Kết quả rút gọn:

~~~json
["the", "running", "in", "a", "cafe"]
~~~

Bây giờ, thử **english_main**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "english_main",
    "text": "The Running in a Café"
  }'
~~~

Kết quả rút gọn kỳ vọng:

~~~json
["run", "cafe"]
~~~

Để quan sát tác động của **`preserve_original`**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "fold_preserve_demo",
    "text": "Café"
  }'
~~~

Kỳ vọng có cả token **`café`** và **`cafe`**. Hãy so sánh `position` trong output: hai dạng này có thể nằm **cùng vị trí**, cho phép đối chiếu các cách viết của cùng một từ.

Bảng ghi nhận:

| Analyzer | Token đầu ra trên “The Running in a Café” | Điều gì đã thay đổi? |
|---|---|---|
| `only_lower` | `the, running, in, a, café` | Chỉ chuẩn hóa chữ thường |
| `fold_only` | `the, running, in, a, cafe` | `café` được fold thành `cafe` |
| `english_main` | `run, cafe` | Stop words được bỏ; `running` được stem |
| `fold_preserve_demo` với “Café” | `café, cafe` | Giữ cả bản gốc và bản fold |

Đừng chỉ so mảng token; đọc thêm `position` và `start_offset`/`end_offset` vì chúng liên quan tới phrase matching và highlight.

### 8.4. Bước 3 — kiểm tra analyzer theo field thực tế

Khi đã có mapping, có thể để Elasticsearch tự lấy analyzer của field:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Running in the Café"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title.folded",
    "text": "Running in the Café"
  }'
~~~

Trên `title`, stop/stem hoạt động; trên `title.folded`, token `running` và `the` vẫn được giữ. Đây là cách kiểm tra thực tế hữu ích khi một truy vấn cho kết quả không như kỳ vọng: nhìn vào **field mapping và token** trước khi điều chỉnh Query DSL.

### 8.5. Bước 4 — ghi document thử nghiệm

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "The Running Café",
    "category": "lifestyle",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Running without Shoes",
    "category": "sports",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Coffee at the Cafe",
    "category": "food",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "The Running Club",
    "category": "sports",
    "lang": "en"
  }'
~~~

Làm dữ liệu xuất hiện trong search bằng **một lần refresh**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu cả bốn PUT thành công và không có ghi khác, `_count=4`. Không dùng `refresh=true` trên từng document trong pipeline ghi lớn nếu chưa đánh giá chi phí refresh/segment.

### 8.6. Bước 5 — kiểm chứng lowercase và stemming

Tìm `RUNNING` trên field `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "RUNNING"
      }
    },
    "_source": ["title", "category"],
    "size": 10
  }'
~~~

Mong đợi **ID 1, 2 và 4**. Lúc ghi, `running` được stem thành `run`; lúc tìm, `RUNNING` cũng được lower rồi stem về `run`.

Thử `match` với `"run"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "run"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Kỳ vọng **cùng tập ID 1, 2, 4** trong lab này. Điểm `_score` và thứ tự có thể thay đổi do BM25 và chi tiết analyzer; quan sát **tập kết quả** là mục tiêu chính.

So với field `title.folded`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": "run"
      }
    },
    "size": 10
  }'
~~~

Mong đợi **không có hit**, vì `title.folded` giữ token `running`, không tạo term `run`. Cùng một `_source.title` nhưng analyzer khác làm thay đổi tập kết quả.

### 8.7. Bước 6 — kiểm chứng asciifolding

Tìm `cafe` không dấu:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "cafe"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Mong đợi **ID 1 và ID 3**: document 1 chứa `Café`, document 3 chứa `Cafe`, và cả hai tạo term `cafe`.

Thử tiếp `"CAFÉ"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "CAFÉ"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Mong đợi cùng tập ID 1 và 3, nhờ lowercasing kết hợp folding. Đây là ví dụ **hai hình thức chuẩn hóa cùng đóng góp** vào kết quả tìm kiếm.

### 8.8. Bước 7 — kiểm chứng tác dụng stop words

Gửi truy vấn chỉ có stop word:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "the"
      }
    },
    "size": 10
  }'
~~~

Kỳ vọng **0 hit** vì `the` được bỏ khỏi query analyzer, khiến truy vấn không còn term. Trên `title.folded`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": "the"
      }
    },
    "size": 10
  }'
~~~

Kỳ vọng **ID 1, 3 và 4**: cả ba tiêu đề chứa `the`, còn `fold_only` không có stop filter. Đây là ví dụ rõ ràng về **đánh đổi recall/precision và mục tiêu tìm kiếm**: với một số ứng dụng, truy vấn `the` không hữu ích; với tên bài hát/tựa sách, từ này lại có ý nghĩa.

Nếu cần `zero_terms_query: all`, hãy đặt có chủ đích cho một loại truy vấn và kiểm tra tác động lên phân trang/aggregation; không chọn mặc định mọi nơi.

### 8.9. Bước 8 — `term` query không thực hiện analysis như `match`

Thử `term` trên `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "running"
      }
    },
    "size": 10
  }'
~~~

Dự kiến **0 hit**, vì `title` chỉ có stem `run` cho từ `running`, trong khi `term` không đi qua analyzer để biến `running` thành `run`.

Thử đổi literal thành `run`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "run"
      }
    },
    "size": 10
  }'
~~~

Kỳ vọng **ID 1, 2, 4**, vì `run` đúng là term đã được lập chỉ mục.

**Không nên rút ra kết luận “term trên text luôn trả 0”.** Nó có thể khớp khi giá trị request đúng với term đã index. Tuy nhiên, trong nghiệp vụ tìm kiếm văn bản tự nhiên, `match` là lựa chọn phù hợp hơn vì thực hiện search-time analysis.

Muốn tìm nguyên chuỗi tiêu đề không phân tích, dùng field `title.raw` kiểu `keyword`:

~~~json
{
  "query": {
    "term": {
      "title.raw": "The Running Café"
    }
  }
}
~~~

Kết quả dự kiến chỉ **ID 1**. Việc khai báo một multi-field `keyword` có ích khi phải giữ khớp chính xác song song với full-text search.

### 8.10. Bước 9 — kết hợp tìm kiếm và filter trong Query DSL

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "running" } }
        ],
        "filter": [
          { "term": { "category": "sports" } },
          { "term": { "lang": "en" } }
        ]
      }
    },
    "_source": ["title", "category", "lang"],
    "size": 10
  }'
~~~

Mong đợi **ID 2 và ID 4**: `match title=running` tìm các term có stem `run`, còn `category=sports` và `lang=en` là bộ lọc chính xác trên `keyword`.

Trong `bool.must`, điều kiện full-text tham gia relevance scoring; `bool.filter` không góp `_score` vào cách tính điểm. Trong ứng dụng kết hợp tìm kiếm vector, analyzer vẫn quan trọng cho phần lexical/full-text và metadata filters nhưng **không thay thế** quy trình tạo embedding.

### 8.11. Bước 10 — kiểm tra mapping và dọn dữ liệu lab

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Khi nhận một kết quả khác dự kiến, hãy đọc `settings.analysis`, `mappings.properties.title`, thử `_analyze` với chính field và xác nhận count sau refresh.

Chỉ xóa khi index do bạn tạo cho lab và không có dữ liệu cần giữ:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh `DELETE /{index}` xóa **toàn bộ index**; không sử dụng với index nghiệp vụ.

## 9. Các biến thể và cạm bẫy cần chú ý

### 9.1. Đừng áp dụng một analyzer cho mọi field

| Trường | Mục tiêu truy vấn | Hướng thiết kế |
|---|---|---|
| `product_title_en` | Full-text tiếng Anh | Analyzer tiếng Anh có stop/stem đã được thử nghiệm |
| `product_title_vi` | Full-text tiếng Việt | Analyzer/tách từ tiếng Việt phù hợp; không gắn English stemmer |
| `brand` | Filter theo tên hãng chính xác | `keyword` hoặc normalizer theo chính sách |
| `sku` | Exact lookup, bảo toàn mã | `keyword` không chuẩn hóa nếu mã nhạy cảm |
| `description` | Full-text dài | Analyzer riêng; có thể khác title |
| `category_id` | Exact filter/aggregation | `keyword` |
| `synonym_expanded` | Kết quả có từ đồng nghĩa | Thiết kế synonym phù hợp index/search time |

Một số trường có thể dùng **multi-fields** để duy trì cả phiên bản phân tích mạnh và phiên bản giữ nguyên hơn. Điều này làm tăng công việc index/storage, vì vậy cần đo để biết có đáng giá hay không.

### 9.2. Đừng coi asciifolding là xử lý tiếng Việt hoàn chỉnh

Ví dụ các chuỗi `ma`, `má`, `mà` có thể mang nghĩa khác nhau. Nếu ánh xạ toàn bộ về một dạng không dấu, một truy vấn có thể khớp rộng hơn nhiều so với mong muốn. Với văn bản tiếng Việt còn cần quan tâm tới dấu thanh, ký tự `đ`, tách từ nhiều âm tiết, tên riêng, tiếng lóng và lỗi gõ. Kết quả của asciifolding đối với từng ký tự cụ thể phải **kiểm tra bằng Analyze API**.

Một phương án thường được cân nhắc là hai subfield:

~~~text
title.vi_strict  -> analyzer giữ dấu, tokenizer/tách từ phù hợp
title.vi_folded  -> analyzer phục vụ truy vấn không dấu, kiểm chứng token
~~~

Khi tìm, có thể boost field giữ dấu cao hơn để ưu tiên khớp chính xác; field folded giúp tăng recall. Quyết định này phải dựa trên bộ test relevance tiếng Việt, vì folding có thể tạo nhiều false positive.

### 9.3. Chú ý stop word trong domain đặc thù

Với email, mã y tế, pháp lý, tên bài hát, tên sản phẩm hoặc truy vấn có phủ định, stop word có thể cực kỳ quan trọng. Ví dụ một sản phẩm tên “The One” sẽ mất `the` nếu áp stop filter tương ứng. Không mặc định xóa stop word khi chưa có bằng chứng lợi ích.

Ngoài việc thay đổi hit, stop word ảnh hưởng **token position** và có thể thay đổi `match_phrase`, highlight, synonym hay phrase-based suggestions. Cần chạy test có expected results.

### 9.4. Stemming có thể gây over-stemming

Trong một catalog chuyên ngành, các từ hình thái tương tự có thể mang ý nghĩa kỹ thuật khác nhau. Nếu stemmer gom chúng vào cùng stem, kết quả tìm kiếm có thể tăng nhưng sai về nghĩa. Cân nhắc thuật toán nhẹ hơn, field không stem để đối chiếu, hoặc danh sách bảo vệ bằng `keyword_marker`.

Dùng `_analyze` với từ chính xác của domain, đừng chỉ kiểm tra ví dụ phổ thông `running`/`run`.

### 9.5. Thay analyzer có thể cần reindex

Các term đã được tạo **khi index document**. Việc sửa analyzer hoặc mapping về sau **không tự phân tích lại** document đã lưu. Đặc biệt, analyzer index-time của field hiện có thường không thể đổi tùy ý trên index đang mở và có dữ liệu.

Một lộ trình thực tế:

1. Tạo index mới `products-v2` với analyzer/mapping mong muốn.
2. Reindex từ dữ liệu nguồn đáng tin hoặc từ index cũ nếu phù hợp, kiểm tra các field cần thiết.
3. Chạy tập truy vấn chuẩn trên `products-v1` và `products-v2`, đo relevance, latency, throughput và dung lượng.
4. Chuyển alias tìm kiếm sang index mới khi đã xác minh.
5. Giữ phương án rollback/retention phù hợp; dọn index cũ sau khi không còn cần.

Một số cấu hình **search_analyzer** có thể điều chỉnh theo cơ chế Update Mapping ở phiên bản được hỗ trợ; điều đó chỉ ảnh hưởng **phân tích truy vấn**, không viết lại các term đã được index. Phải hiểu rõ tác động hai phía trước khi triển khai.

### 9.6. Kết quả Search API có thể không giống Analyze API từng từ

`_analyze` chứng minh **tokenization** và vị trí token; còn Search API còn phụ thuộc:

- Cấu trúc Query DSL (`match`, `match_phrase`, `multi_match`, `term`, `minimum_should_match`).
- `operator` và cách query tạo các điều kiện Boolean.
- BM25, độ dài field, tần suất term và `_score`.
- Filter, sort, index refresh, mapping và dữ liệu thực có trong index.
- Từ đồng nghĩa, phrase positions và cấu hình analyzer ở search-time.

Vì vậy **analyzer ra đúng token** là điều kiện cần để truy vấn hoạt động theo ý định, chưa đủ để kết luận relevance tốt.

## 10. Kiểm thử chất lượng và hiệu năng

Khi lựa chọn giữa pipeline ít chuẩn hóa và pipeline có đầy đủ bốn filter, hãy xây một bộ dữ liệu và truy vấn mẫu. Không chỉ kiểm chứng vài câu tiếng Anh dễ khớp.

| Nhóm kiểm thử | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Case variation | `RUNNING`, `Running`, `running` | Lowercase có giảm bỏ sót không? |
| Accent variation | `café`, `cafe` | Tăng recall thế nào, có false positive không? |
| Stop word only | `the`, `a` | Kết quả rỗng có đúng với sản phẩm không? |
| Stop word in phrase | `running in a cafe` | Phrase position/`slop` còn phù hợp? |
| Morphological variation | `running`, `run` | English stemmer có gom đúng các từ mong muốn? |
| Domain-specific terms | Tên hãng, thuật ngữ kỹ thuật, SKU | Có bị stem/fold sai không? |
| Vietnamese accent | Tên riêng và từ đồng âm khác dấu | Độ sai nghĩa sau folding |
| Mixed language | Câu tiếng Việt xen tên sản phẩm tiếng Anh | Có cần multi-field hoặc route theo ngôn ngữ? |
| Search workload | Top 20 hits + filter + sort | p95/p99 latency, throughput, heap, disk |
| Index workload | Bulk 100k document | Tốc độ ghi, index size, segment/merge cost |

Một cách đo có hệ thống:

- **Recall@k**: trong các document đúng được gán nhãn, tỷ lệ bao nhiêu xuất hiện trong top `k`.
- **Precision@k**: trong top `k`, có bao nhiêu kết quả thật sự liên quan.
- **MRR/NDCG**: đo chất lượng thứ hạng khi đã có đánh giá relevance.
- **Search p95/p99**: theo dõi hiệu năng thực tế, không chỉ thời gian trung bình.
- **Index size và ingest throughput**: phân tích ảnh hưởng của việc tăng term/subfield.
- **Zero-result rate** và lượng truy vấn chỉ gồm stop words: quan sát tác dụng phụ có hệ thống.

So sánh ít nhất hai analyzer trên **cùng tập dữ liệu và truy vấn**, lưu lại cấu hình, mapping, phiên bản và điều kiện đo. Nếu kết quả tốt hơn trên từ tiếng Anh nhưng kém hơn trên văn bản tiếng Việt, cần phân tách chính sách theo ngôn ngữ thay vì chọn một pipeline duy nhất.

## 11. Liên hệ với Java và Spring Data Elasticsearch

Ở tầng Java/Spring Boot, ứng dụng gửi document và Query DSL qua Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Analyzer được cấu hình trên **index mapping/settings**; một DTO:

~~~java
public record ArticleDocument(
    String title,
    String category,
    String language
) {}
~~~

không nói lên `title` đang được phân tích bằng `standard`, English stemmer hay analyzer khác. Điều đó phải được xác minh từ mapping thật.

Quy trình triển khai gợi ý:

1. Quản lý JSON index template/settings/analyzer cùng version ứng dụng.
2. Khi deploy schema mới, tạo index tương ứng và xác minh `_mapping`/`_settings`.
3. Dùng `_analyze` và bộ test tìm kiếm trên dữ liệu mẫu để bắt lỗi analyzer.
4. Trong ứng dụng, dùng `match`/`match_phrase` cho field text và `term` cho filter keyword.
5. Khi đổi analyzer index-time, xây index mới/reindex và chuyển alias có kiểm soát.
6. Giám sát truy vấn rỗng, query latency, indexing throughput và tính nhất quán của dữ liệu qua refresh.

Ví dụ Query DSL gửi từ Java vẫn có cùng ý nghĩa như REST API:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "RUNNING CAFE",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "lifestyle" } }
      ]
    }
  }
}
~~~

Index title kiểu `text` qua English pipeline có thể đưa `RUNNING CAFE` về các term `run` và `cafe`; filter category kiểu `keyword` yêu cầu khớp nguyên giá trị. Không để Java tự lower/stem giá trị theo một thuật toán khác nếu phía Elasticsearch đã phụ trách các bước ấy; xử lý phân tán không đồng nhất có thể làm sai truy vấn.

## 12. Câu hỏi tự kiểm tra và bài tập

1. Phân biệt tokenizer với token filter. Vì sao `lowercase`, `asciifolding`, `stop`, `stemmer` thường được đặt sau tokenizer?
2. Với chuỗi `"The Running in a Café"`, hãy liệt kê token sau từng filter và giải thích sự khác nhau.
3. Lowercase có tự bỏ dấu không? Asciifolding có tự stemming không? Cho ví dụ.
4. Vì sao `preserve_original: true` có thể tăng recall nhưng làm thay đổi dung lượng index/relevance?
5. Stop word chỉ có nghĩa với một ngôn ngữ hay domain nhất định. Hãy đề xuất hai tình huống không nên loại `the`.
6. Với mapping của lab, vì sao `match title="RUNNING"` có hit nhưng `term title="running"` có thể không có hit?
7. Tại sao `match title.folded="run"` không tìm được những document có từ `Running`?
8. Khi truy vấn chỉ chứa stop words, `zero_terms_query` ảnh hưởng điều gì?
9. Thử dùng `match_phrase` với `"running in a cafe"` và `"running cafe"`. So sánh token positions và lý do kết quả có thể khác nhau.
10. Vì sao không nên dùng English stemmer cho nội dung tiếng Việt? Hãy nêu thiết kế subfield để ưu tiên khớp có dấu nhưng vẫn cho phép tìm không dấu.
11. Nếu muốn sửa English stemmer cho một index đã chứa triệu document, vì sao cần kế hoạch tạo index mới và reindex?
12. Xây bộ test gồm ít nhất 15 câu truy vấn có gán nhãn kết quả đúng để đo precision@10 và recall@10 trước khi đổi analyzer.

## 13. Checklist áp dụng analyzer

- [ ] Xác định rõ **ngôn ngữ, kiểu nội dung, domain và mẫu truy vấn**.
- [ ] Có mục tiêu cụ thể cho mỗi filter: lowercase, asciifolding, stop hoặc stemmer.
- [ ] Không dùng English stop/stemming cho tiếng Việt chỉ vì chúng có sẵn.
- [ ] Đã kiểm tra token bằng `_analyze` trên field và analyzer thật.
- [ ] Đã kiểm tra token **position** sau stop filter nếu dùng phrase query.
- [ ] Có danh sách từ quan trọng không được fold/stem hoặc có subfield exact riêng.
- [ ] Đã xác minh `text` và `keyword` mapping, `match` so với `term`.
- [ ] Có bộ query relevance gồm trường hợp chữ hoa/thường, có/không dấu, từ dừng và dạng biến tố.
- [ ] Đã đo độ chính xác, số kết quả rỗng, indexing throughput, index size và search latency.
- [ ] Đã lên kế hoạch reindex/alias cutover nếu thay index-time analyzer.
- [ ] Đã kiểm tra giới hạn API và analyzer của môi trường Elasticsearch đang dùng.
- [ ] Đã đảm bảo Java/Spring Data Elasticsearch không áp thuật toán phân tích không nhất quán.

## 14. Tài liệu tham khảo chính thức

- [Elasticsearch — Custom analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-custom-analyzer): cách kết hợp tokenizer, character filter và token filter.
- [Elasticsearch — Lowercase token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-lowercase-tokenfilter): chuẩn hóa chữ thường.
- [Elasticsearch — ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): chuyển ký tự Unicode, `preserve_original`.
- [Elasticsearch — Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter): bộ stop word và cấu hình tùy chỉnh.
- [Elasticsearch — Stemmer token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stemmer-tokenfilter): stemming theo ngôn ngữ.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): kiểm tra token và vị trí.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): query-time analysis và zero terms.
- [Elasticsearch — Search analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer): chỉ định analyzer cho truy vấn khi cần.

**Ghi nhớ:** **lowercase** xử lý hoa/thường, **asciifolding** xử lý một phần khác biệt dấu/ký tự, **stop** bỏ token theo danh sách, và **stemming** gom một số biến tố về stem. Chúng là những bước có thể kết hợp nhưng không thay thế nhau. Hãy quan sát `_analyze` trước, kiểm chứng bằng Query DSL sau và chọn pipeline theo chất lượng tìm kiếm thực tế của ngôn ngữ/nghiệp vụ.
