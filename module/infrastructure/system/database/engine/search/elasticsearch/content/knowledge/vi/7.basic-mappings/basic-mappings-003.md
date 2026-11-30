# Kiểu text và keyword: phân tích từ so với giá trị nguyên vẹn

## 1. Vì sao cùng là chuỗi nhưng phải chọn hai kiểu mapping?

Trong Elasticsearch, **mapping** mô tả cách một field được diễn giải, lập chỉ mục và truy vấn. Hai field đều chứa chuỗi JSON nhưng có thể phục vụ hai mục đích rất khác:

- **`text`** dành cho nội dung muốn **tìm kiếm toàn văn**: tiêu đề sản phẩm, mô tả, bài viết, nội dung trao đổi. Giá trị đi qua **analyzer**, thường được tách thành nhiều term có thể tra cứu độc lập.
- **`keyword`** dành cho chuỗi cần được xem như **một giá trị nguyên vẹn**: mã sản phẩm, nhãn, trạng thái, hostname, ID nghiệp vụ, tên hãng dùng để lọc chính xác, sắp xếp hoặc phân nhóm. Mặc định chuỗi không bị tách thành các từ; nếu cấu hình **normalizer**, một số ký tự có thể được chuẩn hóa nhưng đầu ra vẫn là **một term**.

Bài học thuộc chương **Mapping cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, nơi người học làm việc với lập chỉ mục document, analyzer, Query DSL, relevance scoring, aggregation, tìm kiếm vector và tối ưu truy vấn. Hiểu đúng `text` và `keyword` giúp tránh những lỗi rất phổ biến: tìm một từ không thấy dù chuỗi có chứa nó, phân nhóm theo từng từ thay vì từng tên hãng, hoặc cố sắp xếp trực tiếp trên field toàn văn.

**Mục tiêu:**

1. Giải thích được khác biệt giữa **phân tích thành term** và **lưu một term nguyên vẹn**.
2. Chọn đúng field cho truy vấn `match`, `match_phrase`, `term`, `terms`, `sort` và `terms aggregation`.
3. Viết mapping **multi-fields** để cùng một chuỗi có bản `text` và bản `keyword`.
4. Quan sát analyzer, normalizer và hành vi khi khác chữ hoa/chữ thường.
5. Đọc kết quả thực nghiệm bằng REST API, nhận biết lỗi mapping và biết khi nào cần reindex.

## 2. Bảng so sánh nhanh

| Khía cạnh | `text` | `keyword` |
|---|---|---|
| Mục đích chính | Tìm nội dung theo từ/cụm từ và relevance | So khớp giá trị, filter, group, sort |
| Cách lập chỉ mục mặc định | Chạy **analyzer** để tạo nhiều term | Giữ toàn bộ chuỗi như **một term** |
| Ví dụ giá trị | `Wireless Bluetooth Headphones` | `SP-001`, `SonicPro`, `paid` |
| Các term minh họa | `wireless`, `bluetooth`, `headphones` với analyzer `standard` | `Wireless Bluetooth Headphones` nếu không có normalizer |
| Query phù hợp | `match`, `match_phrase`, truy vấn full-text | `term`, `terms`, filter chính xác |
| Sort/terms aggregation | Thường không dùng trực tiếp; `fielddata` mặc định tắt | Dùng trực tiếp qua `doc_values` trong cấu hình phổ biến |
| Điểm relevance | Thường là trọng tâm, có thể dùng BM25 | Vẫn có thể có `_score` trong query context; thường dùng trong filter context |
| Chuẩn hóa chữ hoa/thường | Do analyzer ở lúc index/search | Do **normalizer** nếu được khai báo |
| Phân tích tiếng Việt | Cần lựa chọn analyzer/tokenizer thích hợp | Phù hợp với mã, nhãn, giá trị nguyên vẹn |
| Trường có thể đồng thời là cả hai? | Có, nhờ **multi-fields** | Có thể làm subfield của `text` hoặc một `keyword` khác |

**Không nên hiểu:** `keyword` là “chuỗi không tìm kiếm được” hoặc `text` là “chuỗi lúc nào cũng mất bản gốc”. Cả hai đều có thể được tìm kiếm; `_source` thông thường vẫn giữ giá trị JSON đã gửi. Khác biệt là **cấu trúc term dùng để tra cứu**, khả năng phân tích và chức năng phù hợp.

## 3. `text`: biến nội dung thành các term để tìm kiếm toàn văn

### 3.1. Analyzer hoạt động ở đâu?

Một analyzer thường có ba nhóm thành phần:

1. **Character filters** (tùy chọn): xử lý ký tự trước khi tách từ, ví dụ thay một dạng biểu diễn bằng dạng khác.
2. **Tokenizer**: chia chuỗi thành các token.
3. **Token filters**: biến đổi hoặc bỏ token, ví dụ lowercase, stem, synonym, stop words.

~~~mermaid
flowchart LR
    A["Chuỗi: Wireless Bluetooth Headphones"] --> B["Analyzer: standard"]
    B --> C["Token: wireless"]
    B --> D["Token: bluetooth"]
    B --> E["Token: headphones"]
    C --> F["Inverted index"]
    D --> F
    E --> F
~~~

Với analyzer `standard`, ví dụ này tạo các term viết thường:

~~~text
Giá trị gốc: "Wireless Bluetooth Headphones"
Terms:       ["wireless", "bluetooth", "headphones"]
~~~

Lucene xây **inverted index** để tra ngược một term tới các document có term đó. Tùy mapping, index còn giữ thông tin như tần suất, vị trí hoặc offset của token; chúng hỗ trợ tính điểm relevance và truy vấn phrase. Vì vậy một truy vấn từ `bluetooth` có thể tìm ra tiêu đề dài hơn chứa từ ấy.

**Quan trọng:** analyzer không “cắt mất” `_source.title` thành ba trường JSON. `_source.title` vẫn có thể là chuỗi gốc, trong khi cấu trúc inverted index chứa các term đã xử lý.

### 3.2. Index-time và search-time analysis

Có hai thời điểm:

- **Index-time analysis**: khi ghi document vào field `text`, Elasticsearch tạo term theo analyzer của mapping.
- **Search-time analysis**: khi dùng query phân tích như `match`, Elasticsearch phân tích câu tìm kiếm trước khi tạo truy vấn.

Với `standard`:

~~~text
Index:  "Wireless Bluetooth Headphones"
        -> wireless | bluetooth | headphones

Search: "WIRELESS headphones"
        -> wireless | headphones

match(..., operator="and") -> tìm document chứa cả hai term
~~~

Nếu analyzer lúc ghi và lúc tìm **không tương thích**, truy vấn có thể bỏ lỡ kết quả. Elasticsearch cho phép một số trường hợp dùng `search_analyzer` khác `analyzer`; điều đó phải có lý do rõ ràng, ví dụ cách xử lý synonym ở thời điểm truy vấn.

### 3.3. `match` khác `match_phrase`

Với field `title` kiểu `text`:

~~~json
{
  "query": {
    "match": {
      "title": {
        "query": "wireless headphones",
        "operator": "and"
      }
    }
  }
}
~~~

Truy vấn này yêu cầu **cả hai term** xuất hiện trong tiêu đề, nhưng không bắt buộc chúng đứng sát nhau.

~~~json
{
  "query": {
    "match_phrase": {
      "title": "Bluetooth Headphones"
    }
  }
}
~~~

Truy vấn phrase quan tâm tới **thứ tự/vị trí của term**, nên thường phù hợp khi người dùng nhập một cụm từ liên tiếp. Hành vi chính xác còn tùy analyzer, token position và tham số `slop`.

Với truy vấn `match`, `operator` mặc định là **`or`**. Nếu nhập nhiều từ mà không đặt `and` hoặc `minimum_should_match`, document chỉ chứa một phần các term vẫn có thể khớp; đây không nhất thiết là lỗi mapping.

### 3.4. Tác động lên relevance scoring

Truy vấn full-text thường tính `_score` theo cơ chế similarity, phổ biến là **BM25**. Số lần xuất hiện, độ phổ biến của term và chiều dài field có thể ảnh hưởng điểm. Hai document cùng chứa `bluetooth` không nhất thiết có điểm bằng nhau.

Điều này không có nghĩa `keyword` hoàn toàn không có `_score`; truy vấn `term` trong **query context** cũng có thể được tính điểm. Nhưng khi kiểm tra giá trị chính xác như `category=audio`, thường nên đặt điều kiện ở **`bool.filter`** để không làm thay đổi relevance của phần full-text.

### 3.5. Analyzer `standard` không phải bộ tách từ tiếng Việt chuyên dụng

Với chuỗi “Tai nghe Bluetooth chống ồn”, analyzer `standard` có thể chia theo ranh giới Unicode và lower-case token, nhưng **không tự động hiểu toàn bộ cụm từ ghép tiếng Việt** theo ý nghĩa nghiệp vụ. Hệ thống cần tìm kiếm tiếng Việt tốt nên kiểm tra token thực tế, đánh giá xử lý dấu, synonym, từ ghép, dữ liệu không dấu và các analyzer/plugin phù hợp môi trường.

Lựa chọn analyzer còn ảnh hưởng kích thước inverted index, tốc độ ghi, phrase matching và chất lượng relevance; đây là lý do phải kiểm chứng bằng dữ liệu thật.

## 4. `keyword`: giữ giá trị như một đơn vị để đối chiếu

Với field `sku` kiểu `keyword`:

~~~json
{
  "sku": "SP-001"
}
~~~

Elasticsearch mặc định lập chỉ mục **toàn bộ `SP-001` như một term**. Nó không tách thành `sp` và `001` để truy vấn full-text. Vì vậy:

~~~json
{
  "query": {
    "term": {
      "sku": "SP-001"
    }
  }
}
~~~

phù hợp để tìm đúng mã sản phẩm.

Ngược lại, cùng field đó:

~~~json
{
  "query": {
    "term": {
      "sku": "SP"
    }
  }
}
~~~

thông thường **không khớp** `SP-001`, vì `SP` là chuỗi khác. Nếu cần gợi ý theo tiền tố, phải thiết kế cơ chế phù hợp như `prefix`, n-gram hoặc trường chuyên dụng và đo chi phí; không kỳ vọng `keyword` tự tách từ.

### 4.1. Phân biệt exact match với tìm kiếm toàn văn

Xét các field:

| Giá trị nghiệp vụ | Mapping phù hợp | Vì sao |
|---|---|---|
| Mã SKU `SP-001` | `keyword` | Phải giữ cả dấu gạch và số 0 |
| Email định danh | `keyword` | Lọc nguyên giá trị; có thể cần chuẩn hóa chính sách riêng |
| Mã trạng thái `paid` | `keyword` | Dùng filter, aggregation |
| Tên thương hiệu để phân nhóm | `keyword` | Không muốn `SonicPro` bị chia thành các từ |
| Tên sản phẩm để người dùng gõ từ khóa | `text` | Cần tìm từng từ, phrase, relevance |
| Tên sản phẩm vừa search vừa sort | `text` + `keyword` subfield | Hai cấu trúc truy vấn từ một giá trị |
| Mô tả dài nhiều câu | `text` | Tìm toàn văn; thường không cần sort theo toàn bộ mô tả |

Đối với ID nghiệp vụ, `keyword` giữ được `"000123"` khác `"123"`. Dùng kiểu số nguyên cho chuỗi định danh có thể làm mất số 0 đầu và khiến so sánh sai.

### 4.2. Keyword mặc định phân biệt chữ hoa/chữ thường

Nếu index hai document:

~~~json
{"brand": "SonicPro"}
{"brand": "sonicpro"}
~~~

vào field `brand` kiểu `keyword` **không có normalizer**, thì về mặt term chúng là **hai giá trị khác nhau**. `term brand=SonicPro` và `term brand=sonicpro` có thể trả hai nhóm document khác nhau. Khi aggregation theo `brand`, chúng tạo ra hai bucket riêng.

Sự khác biệt này thường **đúng và có ích** đối với SKU hoặc mã nhạy cảm với chữ hoa; nhưng có thể không mong muốn với brand hoặc một trường nhập liệu không nhất quán.

### 4.3. Normalizer: chuẩn hóa mà vẫn giữ một term

`normalizer` áp dụng lên `keyword`. Khác với analyzer tạo nhiều token, normalizer phải trả về **một token duy nhất**. Một normalizer custom có thể kết hợp:

~~~json
{
  "normalizer": {
    "lower_ascii": {
      "type": "custom",
      "filter": ["lowercase", "asciifolding"]
    }
  }
}
~~~

Ví dụ `SonicPro` trở thành `sonicpro`; một số ký tự Latin có dấu có thể được chuyển về dạng không dấu nhờ `asciifolding`. Khi query trên `keyword` đã gắn normalizer, Elasticsearch cũng áp dụng chuẩn hóa phù hợp để đối chiếu.

**Không gắn normalizer vô điều kiện cho mọi keyword.** Với ID, serial number, mã phân biệt hoa/thường hoặc tên pháp lý cần hiển thị đúng, việc chuẩn hóa có thể làm mất sự phân biệt có ý nghĩa. Với tiếng Việt, bỏ dấu có thể khiến những từ khác nghĩa rơi vào cùng giá trị; cần lựa chọn theo nghiệp vụ.

## 5. Multi-fields: một chuỗi, nhiều cách lập chỉ mục

Trường `title` vừa cần tìm bằng từ khóa vừa cần sắp xếp theo toàn bộ tiêu đề. Thay vì gửi hai field trùng nhau trong document, định nghĩa **multi-fields**:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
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

Sơ đồ:

~~~mermaid
flowchart TD
    A["Một giá trị _source.title: Wireless Bluetooth Headphones"] --> B["title: text + standard analyzer"]
    A --> C["title.raw: keyword"]
    B --> D["wireless | bluetooth | headphones"]
    C --> E["Wireless Bluetooth Headphones"]
    D --> F["match / match_phrase / BM25"]
    E --> G["term / sort / terms aggregation"]
~~~

Với document:

~~~json
{
  "title": "Wireless Bluetooth Headphones"
}
~~~

có thể truy vấn:

~~~json
{
  "query": {
    "match": {
      "title": "bluetooth"
    }
  }
}
~~~

hoặc:

~~~json
{
  "query": {
    "term": {
      "title.raw": "Wireless Bluetooth Headphones"
    }
  }
}
~~~

**`title.raw` là subfield trong mapping; không phải object `title.raw` mới trong `_source`.** Thông thường GET document vẫn trả `"title": "Wireless Bluetooth Headphones"` một lần. Multi-fields tạo cấu trúc lập chỉ mục bổ sung và có chi phí storage/ingest, nhưng không buộc ứng dụng tự nhân đôi giá trị trong JSON nghiệp vụ.

Tên `raw` chỉ là quy ước. Có thể dùng `title.keyword`, `title.exact` hoặc tên khác do đội kỹ thuật chọn. Không được mặc định mọi field `text` trong mọi index đều có sẵn `.keyword`; hãy kiểm tra mapping thực.

### 5.1. `ignore_above` trên subfield keyword

Trong ví dụ, `ignore_above: 256` nghĩa là giá trị chuỗi quá dài so với ngưỡng sẽ **không được index vào `title.raw`**. Nó vẫn có thể tồn tại trong `_source.title` và được tìm bằng `title` kiểu `text`.

Hệ quả:

- Term query trên `title.raw` có thể không tìm thấy tiêu đề dài vượt ngưỡng.
- Sort/aggregation theo `title.raw` có thể coi document đó như **thiếu giá trị subfield**.
- Không nên nhầm việc keyword bị bỏ qua với việc toàn bộ document bị từ chối hoặc `_source.title` bị cắt ngắn.

Chọn ngưỡng theo dữ liệu thực tế; với identifier ngắn có thể phù hợp, với tên tài liệu dài cần đánh giá giới hạn và chi phí. Hành vi chi tiết còn tùy kiểu index, phiên bản và thiết lập `_source`.

### 5.2. Không dùng `fielddata=true` chỉ để chữa lỗi aggregation

Với `text`, `terms aggregation` và sort trực tiếp thường bị từ chối bởi vì **`fielddata` mặc định tắt**. Có thể bật `fielddata` trong những trường hợp chuyên biệt, nhưng cơ chế này nạp dữ liệu phục vụ truy vấn vào **JVM heap**, có thể gây tăng bộ nhớ và latency. Đặc biệt, aggregation trực tiếp trên `text` có thể phân nhóm theo **token sau phân tích**, không phải nguyên tên sản phẩm.

Cho nhu cầu phân nhóm và sắp xếp theo toàn bộ chuỗi, ưu tiên:

~~~text
title       -> text     -> match / match_phrase
title.raw   -> keyword  -> sort / terms aggregation
brand       -> keyword  -> exact filter / terms aggregation
brand.ci    -> keyword + normalizer -> filter/aggregation không phân biệt hoa thường
~~~

Trong một số phiên bản Elasticsearch mới, `text` có tùy chọn `doc_values` cho retrieval/ES|QL; điều đó **không biến text thành field sort/aggregation thông thường**. Hãy dựa vào API và phiên bản thực tế.

## 6. Thực hành REST API với sản phẩm

Bài lab dùng **một index thử nghiệm**, không yêu cầu thay đổi cluster hay xóa dữ liệu ứng dụng. Các ví dụ dùng Bash + `curl`. Với Windows PowerShell, điều chỉnh cú pháp biến môi trường hoặc chạy trong WSL/Git Bash. Trong Elastic Cloud Serverless, những tùy chọn index và quyền quản trị có thể bị giới hạn theo dịch vụ; nguyên tắc `text`/`keyword` vẫn giữ ý nghĩa, nhưng cần kiểm tra API hỗ trợ.

Chuẩn bị endpoint HTTPS và API key:

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_text_keyword_003"
~~~

Đây là placeholder. Không commit API key, nhúng key vào code, lưu trong log hay chia sẻ credential thật. Dùng tài khoản chỉ có quyền cần thiết để thao tác index lab.

### Bước 1. Tạo mapping có `text`, `keyword` và normalizer

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "normalizer": {
          "lower_ascii": {
            "type": "custom",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "standard",
          "fields": {
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "brand": {
          "type": "keyword",
          "fields": {
            "ci": {
              "type": "keyword",
              "normalizer": "lower_ascii"
            }
          }
        },
        "sku":       { "type": "keyword" },
        "category":  { "type": "keyword" },
        "available": { "type": "boolean" },
        "price":     { "type": "long" }
      }
    }
  }'
~~~

Giải thích mapping:

| Field | Kiểu | Vai trò |
|---|---|---|
| `title` | `text` với `standard` | Tìm kiếm từ/cụm từ |
| `title.raw` | `keyword` | Tên nguyên vẹn để sort/filter/aggregation |
| `brand` | `keyword` mặc định | So khớp tên hãng đúng chữ hoa/thường |
| `brand.ci` | `keyword` có `lower_ascii` | Chuẩn hóa brand để lọc hoặc phân nhóm |
| `sku` | `keyword` | Mã SKU nguyên vẹn |
| `category` | `keyword` | Bộ lọc danh mục |
| `available` | `boolean` | Bộ lọc tình trạng hàng |
| `price` | `long` | Khoảng giá, sắp xếp số |

Lệnh `PUT /{index}` khi index đã tồn tại sẽ không tự thay mapping. Nếu `lab_text_keyword_003` đã tồn tại, kiểm tra chủ sở hữu và chọn tên lab khác; **không xóa một index có sẵn chỉ để chạy lại ví dụ**.

### Bước 2. Dùng Analyze API để nhìn thấy token

Kiểm tra analyzer `standard` được gán cho field `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Wireless Bluetooth Headphones"
  }'
~~~

Quan sát mảng `tokens` trong JSON phản hồi. Với `standard`, các giá trị `token` mong đợi:

~~~json
["wireless", "bluetooth", "headphones"]
~~~

Đây là **danh sách token rút gọn** để học; response thật chứa object với `token`, `start_offset`, `end_offset`, `type` và `position`.

Để thấy cơ chế giữ nguyên cả chuỗi, dùng built-in `keyword` analyzer:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "keyword",
    "text": "Wireless Bluetooth Headphones"
  }'
~~~

Kết quả rút gọn chỉ có **một token**:

~~~json
["Wireless Bluetooth Headphones"]
~~~

`keyword` **analyzer** ở ví dụ này là công cụ minh họa việc không tách chuỗi, còn mapping `keyword` thường dùng cơ chế keyword field với `normalizer` tùy chọn.

Kiểm tra `normalizer` đã định nghĩa trong settings:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "normalizer": "lower_ascii",
    "text": "SonicPro"
  }'
~~~

Kết quả rút gọn:

~~~json
["sonicpro"]
~~~

So sánh `standard` **tách từ**, `keyword` analyzer **giữ nguyên chuỗi**, và normalizer `lower_ascii` **chuẩn hóa nhưng vẫn giữ một giá trị**.

### Bước 3. Ghi ba document với chữ hoa/thường khác nhau

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Wireless Bluetooth Headphones",
    "brand": "SonicPro",
    "sku": "SP-001",
    "category": "audio",
    "available": true,
    "price": 1290000
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Bluetooth Speaker Mini",
    "brand": "sonicpro",
    "sku": "SP-002",
    "category": "audio",
    "available": true,
    "price": 890000
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Noise Cancelling Headphones",
    "brand": "Acme",
    "sku": "AC-001",
    "category": "audio",
    "available": true,
    "price": 1790000
  }'
~~~

Các request cố ý dùng `refresh=false` để tránh ép refresh từng document. Trước khi chạy search, kích hoạt refresh **chỉ cho index lab**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Khi cả ba PUT và refresh thành công, `_count` mong đợi là **3**. Nếu khác, kiểm tra response ghi, index name và lỗi mapping trước khi làm tiếp.

### Bước 4. `match` trên text: tìm theo từng term

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "BLUETOOTH"
      }
    },
    "_source": ["title", "brand", "sku"]
  }'
~~~

Dù người dùng viết **`BLUETOOTH`** bằng chữ hoa, `standard` analyzer biến truy vấn thành `bluetooth` và đối chiếu term đã được lower-case khi index. Kỳ vọng tìm được **ID 1 và ID 2**. Thứ tự và giá trị `_score` có thể khác nhau; không dựa vào score cụ thể trong một ví dụ nhỏ.

Thử tìm hai term cùng lúc:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "WIRELESS headphones",
          "operator": "and"
        }
      }
    }
  }'
~~~

Kỳ vọng chỉ có **ID 1**, vì ID 3 chứa `headphones` nhưng không chứa `wireless`. Đây là tìm các **term**; không bắt buộc chúng đứng sát nhau.

### Bước 5. `term` trên keyword: khớp chuỗi nguyên vẹn

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title.raw": "Wireless Bluetooth Headphones"
      }
    }
  }'
~~~

Kỳ vọng chỉ có **ID 1**. Chuỗi `"Wireless"` hoặc `"Bluetooth"` đơn lẻ **không khớp** `title.raw` theo `term`, bởi subfield đó lưu toàn bộ tiêu đề dưới dạng một term.

Đối chiếu thêm:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "sku": "SP-001"
      }
    }
  }'
~~~

Kỳ vọng chỉ có **ID 1**. Điều này thể hiện `keyword` phù hợp với ID/mã chính xác.

### Bước 6. Cạm bẫy: `term` trên text và chữ hoa

Thử cố tình sử dụng `term` trên `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "Bluetooth"
      }
    }
  }'
~~~

Kỳ vọng **0 hit** với mapping hiện tại, vì `term` không phân tích truy vấn thành chữ thường trong trường hợp này, trong khi index chứa `bluetooth`.

Nếu thay bằng `"bluetooth"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "bluetooth"
      }
    }
  }'
~~~

thì có thể khớp **ID 1 và ID 2**, vì **`bluetooth` đúng là một term đã được lập chỉ mục**.

**Kết luận chính xác:** `term` trên `text` không phải “luôn luôn 0 hit”, nhưng **rất dễ sai** khi ứng dụng truyền câu tự nhiên và kỳ vọng phân tích văn bản. Dùng `match` cho full-text, `term` cho giá trị nguyên vẹn trên `keyword`.

### Bước 7. So sánh aggregation trên keyword và keyword đã normalizer

Đếm số sản phẩm theo hãng với `brand` **giữ nguyên chữ hoa/thường**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "brands_exact": {
        "terms": {
          "field": "brand",
          "size": 10
        }
      }
    }
  }'
~~~

Các bucket có dạng khái niệm:

~~~json
[
  { "key": "Acme", "doc_count": 1 },
  { "key": "SonicPro", "doc_count": 1 },
  { "key": "sonicpro", "doc_count": 1 }
]
~~~

Với `brand.ci` **có normalizer**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "brands_normalized": {
        "terms": {
          "field": "brand.ci",
          "size": 10
        }
      }
    }
  }'
~~~

Các bucket mong đợi:

~~~json
[
  { "key": "sonicpro", "doc_count": 2 },
  { "key": "acme", "doc_count": 1 }
]
~~~

**Thứ tự bucket** có thể dựa trên số lượng document và quy tắc sắp xếp tie-break của terms aggregation, nên các danh sách JSON trên chỉ minh họa **giá trị và số đếm**, không phải thứ tự bắt buộc. `_source.brand` của ID 1 vẫn là `"SonicPro"` khi dùng cách lưu `_source` thông thường.

### Bước 8. Sort theo keyword subfield

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "title.raw": "asc" }
    ],
    "_source": ["title", "sku"],
    "size": 10
  }'
~~~

Lệnh sắp xếp theo **toàn bộ giá trị `title.raw`**, không sắp xếp theo độ phù hợp của từng token. Nếu muốn xếp theo **relevance**, không nên chỉ định sort theo `title.raw` rồi kỳ vọng thứ tự `_score` vẫn được ưu tiên. Nếu muốn collation/so sánh không phân biệt hoa thường, thiết kế một subfield `keyword` có normalizer thích hợp.

Thử sort trên `title` trực tiếp thường gặp lỗi `fielddata is disabled` trong cấu hình này. Cách chữa đúng cho bài toán sort theo chuỗi nguyên vẹn là **`title.raw`**, không phải bật fielddata tùy tiện.

### Bước 9. Kết hợp search text và filter keyword

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "bluetooth" } }
        ],
        "filter": [
          { "term": { "category": "audio" } },
          { "term": { "available": true } }
        ]
      }
    },
    "size": 10,
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand.ci", "size": 10 }
      }
    }
  }'
~~~

Mong đợi:

- **ID 1 và ID 2** khớp `match title=bluetooth`.
- Điều kiện `category=audio` và `available=true` nằm trong **filter context**, không góp điểm vào `_score` của truy vấn full-text.
- Aggregation `by_brand` có bucket `sonicpro` với **`doc_count=2`**.
- Đây là mẫu Query DSL phổ biến của ứng dụng thương mại điện tử: **full-text search + filter chính xác + aggregation theo nhãn**.

### Bước 10. Kiểm tra mapping và khả năng của field

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_field_caps?fields=title,title.raw,brand,brand.ci,sku&pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`_field_caps` giúp xem **kiểu field**, `searchable` và `aggregatable` theo khả năng của index/mapping. Khi câu truy vấn bị lỗi, hãy **kiểm tra mapping thật** thay vì mặc định một field là keyword chỉ vì tên nó giống mã hoặc nhãn.

### Bước 11. Dọn index lab

Khi chắc chắn `lab_text_keyword_003` do bạn tạo và không còn cần dữ liệu:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` xóa **toàn bộ index**, không chỉ ba document. Đừng chạy nếu tên index bị đổi sang dữ liệu đang sử dụng.

## 7. Diễn giải kết quả: tại sao chọn sai field cho kết quả sai?

Bảng dự kiến cho **đúng ba document** và mapping của lab:

| Câu hỏi | Field + Query DSL | Kết quả kỳ vọng |
|---|---|---|
| Có tiêu đề chứa từ Bluetooth? | `match title="BLUETOOTH"` | ID 1, 2 |
| Có cả hai term wireless và headphones? | `match title`, `operator=and` | ID 1 |
| Tiêu đề nguyên văn bằng "Wireless Bluetooth Headphones"? | `term title.raw` | ID 1 |
| Tìm mã chính xác SP-001? | `term sku="SP-001"` | ID 1 |
| Dùng `term title="Bluetooth"`? | Truy vấn term không phân tích hoa/thường | 0 hit |
| Dùng `term title="bluetooth"`? | Đúng term đã index | ID 1, 2 |
| Đếm hãng theo giá trị gốc | `terms agg brand` | SonicPro:1; sonicpro:1; Acme:1 |
| Đếm hãng không phân biệt hoa/thường | `terms agg brand.ci` | sonicpro:2; acme:1 |
| Sắp xếp theo tiêu đề nguyên văn | `sort title.raw asc` | Thứ tự chuỗi của toàn tiêu đề |
| Lọc danh mục nhưng vẫn tính relevance theo title | `bool.must match title` + `bool.filter term category` | Hits được lọc; điểm chủ yếu do text query |

Nếu response khác, kiểm tra lần lượt: status các lệnh PUT, `_count`, hoạt động refresh, tên index, mapping, analyzer, danh sách token và filter. Không tự kết luận “Elasticsearch tìm sai” trước khi xác minh field type và query context.

## 8. Những bẫy mapping quan trọng

### 8.1. Dynamic mapping không thay thế thiết kế schema

Khi không khai báo mapping, Elasticsearch có cơ chế **dynamic mapping** để phát hiện field mới. Trong nhiều cấu hình phổ biến, một chuỗi có thể tạo field `text` kèm subfield `keyword`, nhưng **không nên dựa vào điều này trên mọi phiên bản, index mode và template**.

Ví dụ một index có sẵn template khai báo `status` là `text`, nhưng ứng dụng dùng `terms aggregation` trên `status` sẽ gặp lỗi hoặc hành vi không mong muốn. Định nghĩa schema tường minh cho những field nghiệp vụ quan trọng ngay từ đầu.

Dynamic mapping cũng có thể dẫn đến **mapping explosion** nếu document liên tục thêm field tên mới; số lượng field lớn ảnh hưởng bộ nhớ, vận hành và quản trị index.

### 8.2. Không thay đổi tùy ý kiểu `text` thành `keyword` trên field đã có dữ liệu

Một field đã map thành `text` thường **không thể đổi trực tiếp** thành `keyword` bằng Update Mapping API. Các bước an toàn khi cần thay đổi kiểu chính:

1. Xác định field cũ, các API/query đang phụ thuộc và mapping mới mong muốn.
2. Tạo index đích với mapping đúng (bao gồm analyzer/normalizer).
3. Dùng `_reindex` hoặc pipeline nạp dữ liệu phù hợp.
4. So sánh số document, chất lượng tìm kiếm, kết quả filter/sort/aggregation.
5. Chuyển alias hoặc endpoint theo kế hoạch cutover; giữ phương án rollback khi cần.

**Trường hợp nhẹ hơn:** có thể thêm một **multi-field** mới vào mapping của field hiện hữu trong những trường hợp được hỗ trợ. Tuy nhiên **document đã tồn tại không tự có index data cho subfield mới**; cần `_update_by_query` hoặc reindex phù hợp để điền giá trị. Lệnh tạo subfield không tự sửa toàn bộ dữ liệu quá khứ.

### 8.3. `_source` và term không giống nhau

`_source` là biểu diễn document được lưu/khôi phục theo cấu hình index; term là đơn vị tra cứu của Lucene. Việc thấy `"SonicPro"` trong `_source.brand` không có nghĩa chắc chắn `term brand.ci="SonicPro"` sẽ tìm theo đúng chữ hoa hay xuất hiện bucket `SonicPro`; `brand.ci` có normalizer làm thay đổi giá trị index.

Tương tự, không thể nhìn `_source.title` và đoán mọi token. Hãy dùng **`_analyze`** với field analyzer thực tế.

### 8.4. `keyword` không có nghĩa mọi kiểu fuzzy/full-text đều phù hợp

Có những Query DSL như `prefix`, `wildcard` hoặc `regexp` có thể áp dụng cho keyword trong những trường hợp được phép, nhưng hiệu năng và mức độ hỗ trợ phụ thuộc cấu hình. Truy vấn một đoạn bất kỳ trong chuỗi dài, gợi ý gõ từng ký tự hoặc tìm lỗi chính tả **không nên** chỉ giải quyết bằng cách gửi wildcard liên tục tới mọi keyword field.

Với nhu cầu autocomplete, cân nhắc cấu trúc chuyên dụng như n-gram, `search_as_you_type`, completion suggester hoặc index phụ, sau khi đo theo workload thật.

### 8.5. `keyword` và bảo mật

Field `tenant_id` kiểu `keyword` có thể lọc chính xác theo tenant, nhưng **lọc trên Query DSL không thay thế phân quyền**. Ứng dụng phải xác nhận tenant của người gọi, kiểm soát index/role và không cho phép người dùng tự bỏ filter để xem tài liệu của tenant khác.

## 9. Kiểm tra chất lượng tìm kiếm và hiệu năng

Để so sánh schema trong môi trường thực, xây một tập tài liệu và query mẫu đại diện:

| Phép kiểm | Mục tiêu | Mẫu đo |
|---|---|---|
| Search theo từ | `text` trả document liên quan | Precision/recall hoặc đánh giá relevance thủ công |
| Search theo cụm | `match_phrase` tôn trọng vị trí term | Số hit đúng/sai |
| Lookup theo mã | `keyword` giữ nguyên ký tự và số 0 | Tỷ lệ exact match |
| Filter theo category/brand | Không chọn nhầm giá trị | Correctness và latency |
| Aggregation theo brand | Không vỡ bucket do hoa/thường | Bucket count, doc_count |
| Sorting theo title | Dùng keyword subfield với thứ tự phù hợp | Kiểm tra thứ tự, giá trị thiếu |
| Tài nguyên | Chi phí multi-fields | Kích thước index, indexing throughput, heap, query latency |

Bật thêm subfield `keyword` có thể tăng dung lượng index và công việc ghi. Tuy nhiên đổi lại, sort và terms aggregation được phục vụ đúng cấu trúc. Ngược lại, bật `fielddata` trên text để “chữa tạm” có thể tạo chi phí heap không mong muốn và cho kết quả phân nhóm theo token.

Với hệ thống kết hợp **full-text và vector search**, `text` vẫn dùng cho truy vấn lexical, `keyword` thường dùng filter metadata, còn embedding thường có field `dense_vector` hoặc khả năng vector phù hợp phiên bản. Đừng lưu embedding trong `text` hay `keyword` rồi kỳ vọng tự có khả năng kNN.

## 10. Gợi ý cho Java và Spring Data Elasticsearch

Khi viết ứng dụng Java/Spring Boot, một lỗi phổ biến là dùng tên field Java để suy đoán mapping Elasticsearch. **Kiểu Java `String` không quyết định field Elasticsearch là `text` hay `keyword`**. Điều này do mapping/index template và cấu hình indexing quyết định.

Chẳng hạn một DTO nghiệp vụ có:

~~~java
public record ProductDocument(
    String title,
    String brand,
    String sku,
    String category,
    boolean available,
    long price
) {}
~~~

Cả `title`, `brand`, `sku`, `category` đều là `String` ở Java, nhưng chúng có những yêu cầu truy vấn khác nhau. Lớp quản lý index/schema phải thiết lập `title` là text với subfield keyword, còn `brand`, `sku`, `category` là keyword theo quyết định nghiệp vụ.

Khi dùng **Spring Data Elasticsearch**, có thể sử dụng mapping bằng annotation hoặc quản lý mapping tường minh bằng API/schema deployment. Hãy đối chiếu annotation và client API theo **phiên bản Spring Data Elasticsearch thực tế**; trước khi chạy ứng dụng, kiểm tra output của `GET /{index}/_mapping`. Không nên chỉ dựa vào việc code biên dịch thành công để kết luận mapping đúng.

Một repository search sản phẩm nên biểu đạt rõ nhu cầu:

~~~text
searchProducts(text, category, brand, page)
  -> match title [text]
  -> term  category [keyword]
  -> term  brand.ci [keyword đã chuẩn hóa] nếu yêu cầu không phân biệt hoa/thường
  -> sort  title.raw [keyword] nếu sắp theo tiêu đề
~~~

Phân tách rõ field truy vấn giúp dễ bảo trì khi thay analyzer hoặc thêm bộ lọc mới. Nếu cần migration schema, quản lý index version/alias và kế hoạch reindex riêng khỏi logic controller.

## 11. Câu hỏi tự kiểm tra và bài tập

1. Vì sao chuỗi `Wireless Bluetooth Headphones` tạo được nhiều term trong `text` nhưng chỉ một term trong `keyword` mặc định?
2. Khác nhau giữa **`analyzer`** và **`normalizer`** là gì? Cho ví dụ nào cần `lowercase` và ví dụ nào tuyệt đối phải giữ nguyên chữ hoa?
3. Truy vấn `term title="Bluetooth"` trả 0 hit, còn `term title="bluetooth"` trả 2 hit trong lab. Điều này nói gì về index-time analysis và query-time analysis?
4. Khi muốn vừa tìm sản phẩm theo từ khóa vừa sắp xếp theo tên đầy đủ, bạn sẽ thiết kế mapping `title` như thế nào?
5. Vì sao `terms aggregation` trực tiếp trên `text` thường không hợp lý, ngay cả khi có thể bật `fielddata`?
6. Hai document có `brand="SonicPro"` và `brand="sonicpro"`. Bạn sẽ chọn loại field nào để phân thành hai bucket riêng, và loại nào để gộp chung?
7. Với `title.raw` có `ignore_above:256`, document có title dài hơn ngưỡng còn tìm được trên `title` không? Vì sao aggregation theo `title.raw` có thể thiếu document đó?
8. Một hệ thống đã có hàng triệu document với field `status` kiểu text; đội ngũ muốn đổi thành keyword. Vì sao chỉ đổi mapping hiện có thường không đủ? Nêu phương án migration.
9. Hãy viết một Query DSL kết hợp `match title`, `term category`, `range price` và `terms aggregation brand.ci`. Giải thích phần nào đóng góp relevance và phần nào chỉ lọc.
10. Vì sao việc chọn `keyword` cho `tenant_id` không tự bảo đảm người dùng chỉ xem được dữ liệu của tenant mình?

## 12. Checklist lựa chọn mapping

- [ ] Biết field là **nội dung tìm theo từ/cụm** hay **giá trị nghiệp vụ nguyên vẹn**.
- [ ] Dùng `text` cho full-text; chọn analyzer phù hợp với ngôn ngữ và dữ liệu.
- [ ] Dùng `keyword` cho mã, nhãn, filter chính xác, terms aggregation và sort.
- [ ] Dùng **multi-fields** nếu cùng chuỗi cần cả full-text search lẫn exact/sort/aggregation.
- [ ] Quyết định rõ có hay không **normalizer** cho các field cần chuẩn hóa hoa/thường/dấu.
- [ ] Kiểm tra `ignore_above` và ảnh hưởng đến các giá trị dài.
- [ ] Không tùy tiện bật `fielddata` trên text để thay thế keyword subfield.
- [ ] Kiểm tra `_mapping`, `_analyze`, `_field_caps` và kết quả Query DSL thực tế.
- [ ] Có chiến lược **reindex/update_by_query** nếu mapping thay đổi trên index đã có document.
- [ ] Đánh giá dữ liệu tiếng Việt, từ đồng nghĩa, giá trị thiếu và các truy vấn truy cập thực.
- [ ] Đảm bảo schema được khai báo thống nhất giữa Elasticsearch và ứng dụng Java/Spring Data.

## 13. Tài liệu tham khảo chính thức

- [Elasticsearch — Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text): text, analyzer, fielddata và các giới hạn sort/aggregation.
- [Elasticsearch — Keyword type family](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): các trường keyword, normalizer, `ignore_above` và doc values.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): dùng một giá trị với nhiều cách index; lưu ý khi thêm subfield vào index đã có dữ liệu.
- [Elasticsearch — Normalizers](https://www.elastic.co/docs/reference/text-analysis/normalizers): cấu hình chuẩn hóa keyword với một token.
- [Elasticsearch — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer): tokenizer và lowercase của analyzer mặc định.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): kiểm tra token theo analyzer/normalizer.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text query, `operator` và analysis.
- [Elasticsearch — Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query): exact term query và cảnh báo đối với field text.
- [Elasticsearch — Manage mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): thiết kế mapping, giới hạn sửa kiểu field và nguy cơ mapping explosion.

**Ghi nhớ:** `text` phân tích chuỗi thành term để tìm kiếm theo nội dung và relevance. `keyword` giữ cả giá trị làm một term để đối chiếu, sắp xếp và phân nhóm; `normalizer` có thể chuẩn hóa nó mà không tách từ. Khi một giá trị cần cả hai hành vi, khai báo **multi-fields**, truy vấn đúng tên field và xác minh bằng `_analyze`, `_mapping` cùng các kết quả search thực tế.
