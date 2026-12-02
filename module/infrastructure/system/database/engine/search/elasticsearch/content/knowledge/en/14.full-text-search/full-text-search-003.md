# Match Phrase Prefix và tìm kiếm khi người dùng đang nhập

## 1. Bối cảnh và mục tiêu

Khi người dùng nhập vào ô tìm kiếm, họ thường chưa gõ xong câu truy vấn. Họ có thể mới nhập “máy xay cà…”, “wireless head…” hoặc một phần mã sản phẩm. Hệ thống cần phản hồi nhanh, gợi ý tài liệu liên quan và vẫn giữ đúng ý nghĩa của cụm từ khi người dùng hoàn tất.

Elasticsearch cung cấp nhiều cách truy vấn có vẻ giống nhau nhưng có semantics khác nhau:

- **`match_phrase`** tìm một chuỗi token theo thứ tự trong nội dung đã phân tích; mặc định các token phải ở vị trí liền kề.
- **`match_phrase_prefix`** tìm một cụm từ theo thứ tự, trong đó token cuối cùng được xem là tiền tố để mở rộng thành các term phù hợp.
- **`prefix`** là term-level query tìm term bắt đầu bằng một chuỗi ký tự; nó không tự phân tích câu truy vấn như `match`.
- **`search_as_you_type`** là field type hỗ trợ tìm kiếm khi người dùng đang nhập, kết hợp các subfield được tạo tự động với truy vấn `multi_match` kiểu `bool_prefix`.

Chọn sai loại query có thể khiến kết quả thiếu, quá rộng hoặc tốn tài nguyên. Ví dụ, dùng `prefix` để tìm một cụm từ nhiều từ không tương đương với tìm phrase prefix; dùng `match_phrase_prefix` trên chuỗi rất ngắn có thể mở rộng nhiều term và làm tăng chi phí.

Bài thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module học lập chỉ mục, full-text search và phân tích document với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; đồng thời thực hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt phrase search, phrase-prefix search và term-prefix search.
2. Giải thích token, vị trí (position), analyzer và vai trò của `slop`.
3. Dùng `match_phrase_prefix` đúng với trường hợp token cuối chưa hoàn tất.
4. Dùng `search_as_you_type` và `multi_match` kiểu `bool_prefix` để xây ô tìm kiếm gợi ý khi nhập.
5. Thiết kế debounce, giới hạn số hit, minimum input length và xử lý truy vấn ngắn.
6. Đánh giá relevance, latency và chi phí index của từng lựa chọn bằng REST API.

> **Phạm vi:** Ví dụ dùng Elasticsearch Query DSL và Kibana Dev Tools Console. Analyzer trong bài là cấu hình minh họa cho dữ liệu tiếng Việt/Latin; tokenizer mặc định không thay thế bộ phân tích ngôn ngữ chuyên biệt. Cần kiểm thử trên dữ liệu và phiên bản Elasticsearch thực tế trước khi triển khai.

## 2. Nền tảng: term, token và vị trí

### 2.1. Full-text field không lưu nguyên câu như một term duy nhất

Giả sử document có:

~~~json
{
  "title": "The quick brown fox jumps"
}
~~~

Với analyzer chuẩn đơn giản, field `title` có thể được phân tích thành các token:

~~~text
position 0: the
position 1: quick
position 2: brown
position 3: fox
position 4: jumps
~~~

Inverted index lưu quan hệ giữa term và document; thông tin vị trí giúp phrase query xác định thứ tự và khoảng cách giữa token. Vì vậy, query phrase không chỉ hỏi “document có đủ các từ này không?” mà còn xét chúng xuất hiện gần nhau như thế nào.

Một analyzer thường gồm:

1. **Character filters:** biến đổi văn bản trước khi tokenizer xử lý, nếu được cấu hình.
2. **Tokenizer:** tách chuỗi thành token.
3. **Token filters:** lowercase, asciifolding, stemming, synonym hoặc các phép biến đổi khác.

Cùng một chuỗi có thể tạo term khác nhau nếu analyzer lúc index và search khác nhau. Full-text query như `match`, `match_phrase` và `match_phrase_prefix` phân tích văn bản truy vấn theo search analyzer thích hợp. Term-level query như `prefix` không phân tích câu truy vấn thành token theo cách đó.

### 2.2. Kiểm tra analyzer bằng Analyze API

Trước khi suy luận vì sao một phrase query khớp hay không, hãy xem token thật:

~~~http
POST /_analyze
{
  "analyzer": "standard",
  "text": "The quick brown fox"
}
~~~

Response rút gọn có thể chứa:

~~~json
{
  "tokens": [
    { "token": "the", "position": 0 },
    { "token": "quick", "position": 1 },
    { "token": "brown", "position": 2 },
    { "token": "fox", "position": 3 }
  ]
}
~~~

Đây là ví dụ minh họa. Analyzer, token offsets và positions thực tế phụ thuộc cấu hình. Có thể gọi Analyze API trên một index và field cụ thể để dùng đúng analyzer được mapping chọn:

~~~http
POST /products_suggest_demo/_analyze
{
  "field": "title",
  "text": "Máy xay cà phê"
}
~~~

Nếu kết quả khác kỳ vọng, kiểm tra mapping, analyzer, normalizer và dữ liệu đã được index. Đừng chỉ đổi Query DSL để bù cho một analyzer không phù hợp.

### 2.3. Vì sao position quan trọng?

Giả sử các token của document là:

~~~text
quick(0) brown(1) fox(2)
brown(4) quick(5) fox(6)
~~~

- `match` thường phù hợp khi các từ xuất hiện ở bất kỳ vị trí nào theo semantics Boolean/operator.
- `match_phrase` yêu cầu chuỗi token theo thứ tự và vị trí tương ứng.
- `match_phrase_prefix` cũng xét phrase order, nhưng token cuối là tiền tố.
- `slop` cho phép một khoảng lệch vị trí nhất định, với semantics riêng của phrase query.

Một document có tất cả từ “quick”, “brown”, “fox” chưa chắc khớp phrase “quick brown fox”. Thứ tự và khoảng cách mới là điểm khác biệt.

## 3. `match_phrase`: tìm cụm từ theo thứ tự

### 3.1. Cú pháp cơ bản

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": "quick brown fox"
    }
  }
}
~~~

Elasticsearch phân tích chuỗi query thành token rồi tìm các document có chuỗi token phù hợp theo thứ tự và vị trí. Với slop mặc định bằng 0, phrase cần khớp liền kề theo vị trí sau phân tích.

Ví dụ:

| Nội dung title | `match_phrase: "quick brown fox"` |
|---|---|
| `The quick brown fox jumps` | Khớp |
| `A quick brown fox` | Khớp |
| `The brown quick fox` | Không khớp |
| `The quick agile brown fox` | Không khớp với slop 0 |
| `The quick brown animal and fox` | Không khớp |

Phrase query tìm chuỗi token, không nhất thiết là chuỗi ký tự nguyên văn giống hệt trong `_source`. Punctuation, lowercase, stop words, synonyms và tokenizer có thể làm thay đổi biểu diễn được so khớp.

### 3.2. `slop` cho phép khoảng cách

Ví dụ:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
~~~

`slop` cho phép các token lệch vị trí so với chuỗi phrase. Có thể hiểu đơn giản là ngân sách di chuyển vị trí token; với một số kiểu hoán đổi thứ tự, chi phí slop lớn hơn một bước. Vì vậy, không nên diễn giải `slop: 2` thành “được chèn chính xác tối đa hai từ” cho mọi trường hợp.

Ví dụ minh họa:

| Document | Slop 0 | Slop lớn hơn |
|---|---:|---:|
| `quick fox` | Khớp | Khớp |
| `quick brown fox` | Không | Có thể khớp |
| `fox quick` | Không | Có thể khớp nếu ngân sách đủ cho đổi vị trí |
| `quick agile brown fast fox` | Không | Cần slop lớn hơn |

Tăng slop làm phrase linh hoạt hơn nhưng có thể tăng lượng ứng viên và giảm độ chính xác ngữ nghĩa. Chọn giá trị theo hành vi người dùng cần, không đặt cao mặc định.

### 3.3. Phrase query với analyzer và tiếng Việt

Ví dụ dữ liệu sản phẩm:

~~~json
{
  "title": "Máy xay cà phê mini"
}
~~~

Nếu search analyzer có lowercase và asciifolding, query “may xay ca phe” có thể được chuẩn hóa tương ứng với token index của “Máy xay cà phê”. Tuy nhiên, `asciifolding` chỉ xử lý dấu theo cách chuyển đổi ký tự; nó không giải quyết mọi vấn đề phân đoạn từ tiếng Việt, từ ghép, synonym hoặc dấu câu.

Khi cần tìm phrase chính xác theo ngữ nghĩa tiếng Việt, hãy:

- Chọn analyzer phù hợp với dữ liệu thật.
- Kiểm tra token bằng `_analyze` cho cả index và search analyzer.
- Test phrase có dấu/không dấu, dấu câu, số, mã sản phẩm và từ dừng.
- Cân nhắc synonym graph và tác động lên phrase positions nếu có synonym.
- Giữ một bộ query mẫu có kết quả mong muốn để regression.

### 3.4. Khi nào nên dùng `match_phrase`?

- Tìm tên bài viết/sản phẩm theo cụm từ quan trọng.
- Tìm tiêu đề hoặc cụm thuật ngữ có thứ tự từ đáng kể.
- Tăng mức liên quan cho các từ xuất hiện sát nhau.
- Xây query phụ để ưu tiên phrase match trong một `bool` query, kết hợp các query rộng hơn.

Không nên dùng phrase query cho mọi từ khóa tìm kiếm: người dùng có thể đảo thứ tự, bỏ từ hoặc nhập thiếu. Thường có thể kết hợp phrase query như một tín hiệu boost với `match` hoặc `multi_match` để cân bằng độ chính xác và độ bao phủ.

## 4. `match_phrase_prefix`: phrase có token cuối chưa hoàn chỉnh

### 4.1. Cơ chế

`match_phrase_prefix` gần với `match_phrase`, nhưng **token cuối của query được xem là prefix**. Elasticsearch tìm các term trong index bắt đầu bằng tiền tố đó, đồng thời giữ ràng buộc phrase order cho các token trước.

Ví dụ query:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": "quick brown f"
    }
  }
}
~~~

Có thể khớp:

- `quick brown fox`
- `quick brown frog`
- `quick brown forest`

Không nên kỳ vọng khớp `quick fox brown` chỉ vì đủ từ; thứ tự phrase vẫn quan trọng.

Đây là lựa chọn tự nhiên khi người dùng nhập lần lượt “quick”, “quick brown”, “quick brown f”. Với query chỉ có một token, phrase-prefix gần như trở thành việc mở rộng tiền tố term cuối, nên có thể tạo tập ứng viên rộng nếu prefix ngắn.

### 4.2. `max_expansions` giới hạn mở rộng

Query có thể cấu hình:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "quick brown f",
        "max_expansions": 25,
        "slop": 0
      }
    }
  }
}
~~~

`max_expansions` giới hạn số term được xem xét khi mở rộng prefix cuối. Giá trị mặc định của Elasticsearch là hữu hạn (thường là 50); hãy kiểm tra tài liệu theo phiên bản. Giới hạn thấp có thể bỏ lỡ term mong muốn nếu nhiều term khác đứng trước theo thứ tự term dictionary; tăng quá cao làm tăng chi phí.

Lưu ý: giới hạn này **không phải** số hit trả về cho người dùng. `size` điều khiển số hit trong response; `max_expansions` điều khiển mở rộng term prefix trong query.

### 4.3. `slop` trong phrase-prefix

`match_phrase_prefix` cũng hỗ trợ `slop` để cho phép khoảng cách giữa các token. Ví dụ:

~~~json
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "quick bro",
        "slop": 1,
        "max_expansions": 20
      }
    }
  }
}
~~~

Các token trước prefix cuối vẫn được so theo phrase semantics. Tăng slop có thể mở rộng tập kết quả và làm giảm mức chặt chẽ của cụm từ.

### 4.4. Những giới hạn cần biết

- Chỉ **token cuối** được prefix-expand; đây không phải query “mọi từ đều là prefix”.
- Prefix rất ngắn như `a` hoặc `m` có thể khớp nhiều term và tốn tài nguyên.
- `max_expansions` thấp có thể khiến một số term không được xét.
- Kết quả phụ thuộc analyzer và term đã được index.
- Query không tự hiểu typo/fuzzy; người dùng gõ sai chữ cần một chiến lược fuzzy hoặc suggester riêng.
- Khi cần search-as-you-type ổn định ở quy mô lớn, nên đánh giá field type `search_as_you_type` thay vì tự mở rộng prefix trên một field text lớn cho mọi request.

### 4.5. Khi nào dùng `match_phrase_prefix`?

- Autocomplete theo **cụm từ có thứ tự**, token cuối chưa hoàn tất.
- Tìm tiêu đề/tên theo thứ tự từ.
- Query ngắn có ngữ nghĩa phrase rõ ràng.
- Khi cần phrase-prefix đơn giản mà chưa cần nhiều subfield phục vụ search-as-you-type.

Nếu người dùng nhập “brown qu”, phrase-prefix phù hợp với cụm “brown quick…” theo thứ tự. Nếu họ nhập một danh sách từ có thể đảo thứ tự, `bool_prefix` hoặc `match` với logic phù hợp thường thích hợp hơn.


## 5. `prefix`: tìm term bắt đầu bằng một chuỗi ký tự

### 5.1. Đây là term-level query

Ví dụ:

~~~http
GET /articles/_search
{
  "query": {
    "prefix": {
      "title": {
        "value": "quic"
      }
    }
  }
}
~~~

`prefix` tìm các **term đã được index** bắt đầu bằng chuỗi `quic`. Với field text đã phân tích, term dictionary có thể chứa `quick`, nên prefix `quic` khớp term ấy.

Khác biệt quan trọng: `prefix` không chạy search analyzer để phân tích câu query. Vì thế chữ hoa/thường, dấu tiếng Việt và chuẩn hóa phải phù hợp với term đã index. Nếu term trong index là `quick` mà query prefix gửi `Quic`, đừng mặc định query tự lowercase.

### 5.2. Prefix trên text và keyword có ý nghĩa khác nhau

| Field | Giá trị nguồn | Term đã index | Prefix query | Ý nghĩa |
|---|---|---|---|---|
| `title: text` | `The quick brown fox` | `the`, `quick`, `brown`, `fox` | `quic` | Tìm token bắt đầu bằng quic |
| `title.raw: keyword` | `The quick brown fox` | Toàn bộ chuỗi như một term | `the quick` | Tìm chuỗi nguồn bắt đầu bằng “the quick” |
| `sku: keyword` | `SKU-100-A` | `SKU-100-A` | `SKU-100` | Tìm mã bắt đầu bằng tiền tố SKU-100 |

Với `keyword`, prefix query có thể phù hợp cho mã định danh hoặc tên chuẩn hóa. Với `text`, nó tìm prefix của **một token**, không phải phrase gồm nhiều token. Nếu cần cụm từ theo thứ tự và token cuối chưa hoàn tất, `match_phrase_prefix` diễn đạt ý định rõ hơn.

### 5.3. Mapping keyword với normalizer

Nếu muốn prefix không phân biệt chữ hoa/thường trên mã hoặc tên chuẩn hóa, có thể khai báo normalizer cho keyword:

~~~http
PUT /catalog_prefix_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}
~~~

Sau đó query:

~~~http
GET /catalog_prefix_demo/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "sku-10"
      }
    }
  }
}
~~~

Normalizer áp dụng khi index và khi xử lý term-level query theo hỗ trợ của field/query; hãy kiểm tra bằng dữ liệu thực và phiên bản. Không dùng normalizer để biến keyword thành full-text field: nó không tách câu thành token.

### 5.4. Tối ưu prefix trên text bằng `index_prefixes`

Prefix query có thể phải duyệt term dictionary để tìm các term bắt đầu bằng prefix. Với field text có workload prefix rõ ràng, mapping có thể cấu hình `index_prefixes`:

~~~http
PUT /articles_prefix_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 5
        }
      }
    }
  }
}
~~~

`index_prefixes` tạo cấu trúc prefix bổ sung trong index cho khoảng ký tự được cấu hình, giúp prefix query phù hợp được thực hiện hiệu quả hơn. Đánh đổi là tăng dung lượng index và chi phí indexing. Query prefix quá ngắn/dài ngoài khoảng cấu hình vẫn cần xử lý theo cơ chế phù hợp, nên không phải “mọi prefix đều miễn phí”.

`index_prefixes` là tùy chọn của field `text`; nó khác với subfield `._index_prefix` được tạo tự động bởi `search_as_you_type`.

### 5.5. Khi nào dùng `prefix`?

- Mã SKU, mã đơn hàng hoặc mã định danh có cấu trúc.
- Một token trong tiêu đề bắt đầu bằng phần người dùng đã gõ.
- Field keyword đã chuẩn hóa, cần tìm chuỗi bắt đầu bằng tiền tố.
- Trường text có prefix workload cụ thể và mapping được tối ưu bằng `index_prefixes`.

Tránh dùng prefix ngắn trên field có vocabulary rất lớn nếu chưa đo chi phí. Prefix query không có semantics phrase, không tự xử lý typo và không phải giải pháp autocomplete đầy đủ cho mọi loại nội dung.

## 6. Tìm kiếm khi người dùng đang nhập với `search_as_you_type`

### 6.1. Vì sao có field type riêng?

Một ô tìm kiếm gợi ý thường cần đáp ứng các truy vấn tăng dần:

~~~text
m
ma
may
may x
may xa
may xay
may xay ca
~~~

Nếu chỉ dùng `match_phrase_prefix`, ta phải quản lý prefix cuối và các giới hạn mở rộng; nếu chỉ dùng `prefix`, ta không tự có logic tìm cụm từ nhiều token. Field type `search_as_you_type` được thiết kế cho kiểu truy vấn này, tạo các subfield phục vụ token/shingle và prefix cuối.

Khai báo:

~~~http
PUT /products_suggest_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "description": {
        "type": "text"
      },
      "sku": {
        "type": "keyword"
      },
      "is_active": {
        "type": "boolean"
      }
    }
  }
}
~~~

Với `title`, Elasticsearch tự tạo các subfield như:

- `title`: field gốc với analyzer của search_as_you_type.
- `title._2gram`: shingle hai token.
- `title._3gram`: shingle ba token khi cấu hình max shingle size cho phép.
- `title._index_prefix`: cấu trúc prefix phục vụ token cuối.

Không tự khai báo thủ công các subfield được tạo tự động này. Có thể cấu hình analyzer/search analyzer và `max_shingle_size` theo yêu cầu; shingle lớn hơn có thể tăng dung lượng và chi phí index.

### 6.2. Index document mẫu

~~~http
POST /products_suggest_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "title": "Máy xay cà phê mini", "description": "Thiết bị xay hạt tại nhà", "sku": "MAY-101", "is_active": true }
{ "index": { "_id": "P-102" } }
{ "title": "Máy pha cà phê tự động", "description": "Pha espresso và cappuccino", "sku": "MAY-102", "is_active": true }
{ "index": { "_id": "P-103" } }
{ "title": "Cà phê rang mộc", "description": "Hạt cà phê nguyên chất", "sku": "CAFE-103", "is_active": true }
{ "index": { "_id": "P-104" } }
{ "title": "Máy xay sinh tố", "description": "Máy xay trái cây", "sku": "MAY-104", "is_active": false }
~~~

Trong ứng dụng thực tế, document có thể được index qua pipeline và alias; ví dụ này tạo một tập dữ liệu nhỏ để thử query. Analyzer mặc định của field có thể xử lý chữ hoa/thường, nhưng việc bỏ dấu tiếng Việt cần cấu hình analyzer phù hợp nếu sản phẩm yêu cầu.

### 6.3. Query khuyến nghị: `multi_match` với `bool_prefix`

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "multi_match": {
      "query": "máy xay cà",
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

`bool_prefix` tạo logic match cho các token truy vấn: các token hoàn chỉnh được match, token cuối được xử lý như prefix. Trên các shingle field, query có thể tận dụng thứ tự và cụm từ để cải thiện relevance. Tuy nhiên, **đây không phải strict phrase query**: các token hoàn chỉnh có thể khớp theo semantics Boolean và không nhất thiết giữ nguyên thứ tự giống `match_phrase_prefix`.

Thực tế:

- `match_phrase_prefix`: giữ thứ tự phrase, token cuối là prefix.
- `multi_match` kiểu `bool_prefix`: phù hợp với search-as-you-type, linh hoạt hơn khi từ khóa được gõ theo thứ tự khác hoặc thiếu token.
- Shingle subfields giúp các cụm token đúng thứ tự có thể được đánh giá nổi bật hơn trong scoring.

Nếu sản phẩm yêu cầu cụm từ chặt chẽ, có thể kết hợp phrase query như một nhánh boost. Nếu muốn người dùng gõ từ theo thứ tự bất kỳ, `bool_prefix` thường phù hợp hơn.

### 6.4. Chỉ trả về trường cần thiết và giới hạn số hit

Gợi ý khi gõ thường chỉ cần một số kết quả:

~~~http
GET /products_suggest_demo/_search
{
  "size": 8,
  "_source": ["title", "sku"],
  "query": {
    "multi_match": {
      "query": "máy xay cà",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
~~~

`size` giới hạn số hit trả về, không giới hạn số term được mở rộng trong phrase-prefix. `_source` filtering giúp response nhỏ hơn; highlight hữu ích để UI đánh dấu đoạn khớp, nhưng cần kiểm tra output theo analyzer và nội dung HTML an toàn trước khi render.

Có thể thêm filter nghiệp vụ như `is_active=true` hoặc tenant scope vào `bool.filter`. Điều kiện bảo mật phải được áp dụng ở backend đáng tin cậy, không phụ thuộc client tự gửi tenant ID.

### 6.5. So sánh với `match_bool_prefix`

Nếu chỉ tìm trên một field, có thể dùng query:

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "match_bool_prefix": {
      "title": {
        "query": "máy xay cà"
      }
    }
  }
}
~~~

`match_bool_prefix` phân tích query, tạo match query cho các token trước và prefix query cho token cuối. Nó phù hợp với truy vấn tăng dần trên một field. `multi_match` kiểu `bool_prefix` mở rộng ý tưởng đó qua nhiều field, đặc biệt hữu ích với các subfield shingle của `search_as_you_type`.

## 7. UX và vận hành ô tìm kiếm khi người dùng đang nhập

### 7.1. Debounce để không gửi request cho mọi phím bấm

Nếu người dùng gõ nhanh 10 ký tự, gửi 10 request đồng thời có thể tạo tải không cần thiết và khiến response cũ đến sau response mới. UI nên:

1. Chờ một khoảng ngắn sau lần nhập cuối (**debounce**).
2. Bỏ qua query quá ngắn hoặc chỉ gồm khoảng trắng theo chính sách sản phẩm.
3. Hủy request cũ nếu client hỗ trợ, hoặc đánh dấu request sequence để bỏ response đã lỗi thời.
4. Giới hạn số hit và field trả về.
5. Chỉ render kết quả của query mới nhất.

Ví dụ debounce 150–300 ms thường là điểm bắt đầu để thử nghiệm, không phải ngưỡng cố định. Với mobile, mạng chậm hoặc dữ liệu lớn, cần đo latency và cảm nhận người dùng để điều chỉnh.

### 7.2. Minimum input length

Prefix một ký tự thường có quá nhiều ứng viên. Một số chiến lược:

- Chỉ bật search-as-you-type từ 2 hoặc 3 ký tự trở lên.
- Với SKU hoặc mã có prefix đặc trưng, có thể cho phép ít ký tự hơn.
- Với tiếng Việt, cần xem cách tokenizer tạo term và việc người dùng nhập có dấu/không dấu.
- Với truy vấn rất ngắn, hiển thị lịch sử/popular searches hoặc danh mục gợi ý thay vì truy vấn toàn index.

Đây là quyết định theo ngôn ngữ, độ lớn vocabulary, shard count và SLA; không áp dụng cùng một số ký tự cho mọi field.

### 7.3. Giới hạn response và filter

Autocomplete thường chỉ cần 5–10 gợi ý. Nên:

- Đặt `size` nhỏ.
- Dùng `_source` filtering chỉ trả title, ID, ảnh hoặc field UI cần.
- Thêm `bool.filter` cho trạng thái hiển thị, tenant hoặc phạm vi danh mục.
- Đặt timeout phù hợp cho request gợi ý.
- Không yêu cầu `track_total_hits` chính xác nếu UI chỉ cần vài hit đầu.
- Tránh aggregation nặng, script sort và highlight trên toàn bộ field lớn nếu không cần.

Ví dụ:

~~~http
GET /products_suggest_demo/_search
{
  "size": 6,
  "track_total_hits": false,
  "timeout": "150ms",
  "_source": ["title", "sku"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "máy xay",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

Trường `is_active` phải được khai báo và nạp dữ liệu trong mapping tương ứng nếu dùng ví dụ này. `timeout` không đảm bảo mọi hoạt động dừng đúng tức thì; hãy theo dõi timeout/partial result và quyết định cách UI phản hồi.

### 7.4. Xử lý response đến sai thứ tự

Ví dụ:

~~~text
Request #10: query "may"
Request #11: query "may x"
Request #12: query "may xay"

Response #12 đến trước.
Response #10 đến sau.
~~~

Nếu UI render tất cả response theo thứ tự đến, kết quả cũ của “may” có thể ghi đè gợi ý mới cho “may xay”. Client nên giữ request ID/sequence hoặc so sánh query hiện tại trước khi render. Hủy request cũ giảm công việc nhưng không thay thế kiểm tra response vì hủy ở client không nhất thiết dừng xử lý phía server.

### 7.5. Search-as-you-type và completion suggester

| Tiêu chí | `search_as_you_type` | Completion suggester |
|---|---|---|
| Mục tiêu | Tìm document theo text đang gõ | Gợi ý các mục/suggestion được chuẩn bị trước |
| Nội dung | Field text trong document, hỗ trợ nhiều từ | Input/output suggestion, thường theo cấu trúc gợi ý riêng |
| Query | `multi_match` với `bool_prefix` | `suggest` với completion field |
| Tìm nhiều từ/ngữ cảnh document | Phù hợp hơn | Phù hợp gợi ý điều hướng ngắn |
| Tài nguyên | Inverted index, shingle và prefix subfield | Cấu trúc completion riêng, thường tiêu thụ heap |
| Khi dùng | Search box sản phẩm/bài viết | Tên danh mục, thương hiệu, query phổ biến đã biên soạn |

Không xem completion suggester là bản thay thế trực tiếp cho full-text search; cũng không cần dùng completion chỉ vì UI có ô nhập. Chọn theo cách tạo suggestion, yêu cầu ranking và dữ liệu cần trả về.

## 8. Kết hợp phrase và prefix để xếp hạng
### 8.1. Phrase match làm tín hiệu boost

Search-as-you-type có thể ưu tiên kết quả chứa cụm từ hoàn chỉnh hơn. Ví dụ:

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "máy xay cà phê",
              "boost": 4
            }
          }
        },
        {
          "multi_match": {
            "query": "máy xay cà",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ],
            "boost": 1
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Nhánh phrase boost giúp tài liệu có cụm từ đúng thứ tự được ưu tiên khi query đã đủ từ. Nhánh bool-prefix vẫn mở rộng kết quả khi token cuối chưa hoàn chỉnh. Giá trị `boost` chỉ là ví dụ; cần đánh giá relevance với tập query có nhãn.

Nếu thêm `filter` hoặc `must`, hiểu rõ `minimum_should_match`: trong bool query có must/filter, các should clause mặc định có thể không bắt buộc. Đặt rõ `minimum_should_match` khi muốn ít nhất một nhánh gợi ý phải khớp.

### 8.2. Tránh mở rộng query quá mức

Một số kỹ thuật có thể kết hợp nhưng không nên bật tất cả cùng lúc:

- `match_phrase_prefix` với `max_expansions` giới hạn.
- `prefix` trên mã hoặc keyword.
- `search_as_you_type` cho title/name.
- `fuzzy` cho lỗi gõ, nếu query đủ dài và đã đánh giá chi phí.
- Synonym cho thuật ngữ cùng nghĩa.
- Completion suggester cho các suggestion biên tập sẵn.

Nếu cùng lúc chạy nhiều nhánh rộng trên mọi phím bấm, query latency và số ứng viên có thể tăng. Bắt đầu từ query đơn giản đáp ứng tốt phần lớn tình huống, sau đó thêm nhánh boost dựa trên dữ liệu đo được.

### 8.3. Fuzzy không giống prefix

Prefix xử lý trường hợp người dùng **chưa nhập xong token**: `coff` có thể mở rộng thành `coffee`. Fuzzy xử lý trường hợp người dùng nhập sai một số ký tự: `cofee` có thể tìm `coffee` tùy cấu hình fuzziness.

Hai nhu cầu khác nhau:

- Gõ dở: prefix query, phrase-prefix hoặc search-as-you-type.
- Gõ sai: fuzzy query, spell correction hoặc suggester.
- Đổi thứ tự từ: bool-prefix hoặc query Boolean phù hợp.
- Cần cụm từ đúng thứ tự: phrase/phrase-prefix.

Không dùng fuzzy để thay thế prefix vì có thể tạo thêm ứng viên và chi phí tính toán không cần thiết.
## 9. Lab REST API: so sánh bốn kiểu truy vấn

Lab tạo một index với field phrase, prefix và search-as-you-type để bạn chạy các query theo thứ tự. Dùng Kibana Dev Tools Console trên cluster thực hành; tên index `full_text_typeahead_demo` cần chưa tồn tại.

### 9.1. Bước 1 — Tạo analyzer và mapping

~~~http
PUT /full_text_typeahead_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "normalizer": "folded_keyword",
            "ignore_above": 256
          }
        }
      },
      "title_suggest": {
        "type": "search_as_you_type",
        "analyzer": "folded_text",
        "max_shingle_size": 3
      },
      "sku": {
        "type": "keyword",
        "normalizer": "folded_keyword"
      },
      "is_active": { "type": "boolean" }
    }
  }
}
~~~

Analyzer `folded_text` giúp query có/không dấu tương thích tốt hơn ở mức ký tự. Nó vẫn dùng standard tokenizer, nên không giải quyết đầy đủ phân đoạn từ ghép tiếng Việt. Lab nhằm so sánh Query DSL; nếu dùng production, hãy thay analyzer sau khi đánh giá bộ query tiếng Việt thực tế.

### 9.2. Bước 2 — Index document mẫu

~~~http
POST /full_text_typeahead_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Máy xay cà phê mini", "title_suggest": "Máy xay cà phê mini", "sku": "MAY-101", "is_active": true }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Máy pha cà phê tự động", "title_suggest": "Máy pha cà phê tự động", "sku": "MAY-102", "is_active": true }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Cà phê rang mộc", "title_suggest": "Cà phê rang mộc", "sku": "CAFE-103", "is_active": true }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Máy xay sinh tố", "title_suggest": "Máy xay sinh tố", "sku": "MAY-104", "is_active": false }
~~~

Lặp nội dung vào `title` và `title_suggest` có chủ đích: `title` phục vụ phrase/prefix demo, `title_suggest` phục vụ search-as-you-type. Trong ứng dụng, hai field có thể được sinh từ cùng một thuộc tính nguồn trong pipeline.

### 9.3. Bước 3 — Phrase query

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match_phrase": {
      "title": "may xay ca phe"
    }
  }
}
~~~

Kỳ vọng P-101. Vì analyzer bỏ dấu và giữ token order, query không dấu vẫn có thể khớp phrase có dấu theo token sau phân tích.

### 9.4. Bước 4 — Phrase-prefix query

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "may xay ca",
        "max_expansions": 20
      }
    }
  }
}
~~~

Kỳ vọng P-101 vì token cuối `ca` là prefix của `cafe` sau analyzer. P-104 có “may xay” nhưng token kế tiếp là “sinh”, nên không khớp cụm prefix “may xay ca”.

### 9.5. Bước 5 — Prefix query trên text term

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "prefix": {
      "title": {
        "value": "may"
      }
    }
  }
}
~~~

Kỳ vọng các document có token bắt đầu bằng `may`, chẳng hạn P-101, P-102 và P-104. Đây là prefix của token trong field text, không phải chuỗi phrase “máy xay”.

### 9.6. Bước 6 — Prefix query trên keyword SKU

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "sku"],
  "query": {
    "prefix": {
      "sku": {
        "value": "MAY-10"
      }
    }
  }
}
~~~

Kỳ vọng P-101, P-102 và P-104 vì SKU gốc bắt đầu bằng `MAY-10`. Đây là tìm tiền tố của toàn bộ keyword term, hữu ích cho mã có cấu trúc.

### 9.7. Bước 7 — Search-as-you-type bằng bool_prefix

~~~http
GET /full_text_typeahead_demo/_search
{
  "size": 10,
  "_source": ["product_id", "title"],
  "query": {
    "multi_match": {
      "query": "may xay ca",
      "type": "bool_prefix",
      "fields": [
        "title_suggest",
        "title_suggest._2gram",
        "title_suggest._3gram"
      ]
    }
  }
}
~~~

Kỳ vọng P-101 là kết quả liên quan nhất cho chuỗi “máy xay cà”. P-104 có thể xuất hiện do các token “máy” và “xay” đã khớp dù token cuối “cà” không khớp; kiểm tra scoring và query thực tế. Đây là ví dụ cho thấy bool-prefix linh hoạt hơn strict phrase-prefix.

### 9.8. Bước 8 — Thêm filter trạng thái

~~~http
GET /full_text_typeahead_demo/_search
{
  "size": 5,
  "_source": ["product_id", "title"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "may xay",
            "type": "bool_prefix",
            "fields": [
              "title_suggest",
              "title_suggest._2gram",
              "title_suggest._3gram"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

P-104 bị loại khỏi kết quả vì `is_active=false`. Trong hệ thống multi-tenant, thêm filter tenant/ACL do backend kiểm soát; không lấy giá trị client gửi làm căn cứ duy nhất để phân quyền.

### 9.9. Bước 9 — Quan sát token và mapping

~~~http
POST /full_text_typeahead_demo/_analyze
{
  "field": "title",
  "text": "Máy xay cà phê"
}
~~~

~~~http
GET /full_text_typeahead_demo/_mapping
~~~

Kiểm tra field `title_suggest` và các subfield được tạo tự động. So sánh token output với cụm từ người dùng gõ; nếu kết quả khác mong đợi, xem lại analyzer trước khi tăng `max_expansions` hoặc slop.


## 10. Lỗi thường gặp và cách chẩn đoán

### 10.1. `match_phrase` không khớp dù document có đủ từ

Nguyên nhân có thể là:

- Các từ xuất hiện sai thứ tự.
- Có token khác nằm giữa các từ trong khi `slop=0`.
- Analyzer index và search tạo token khác nhau.
- Stop word bị loại bỏ hoặc synonym làm thay đổi position.
- Dữ liệu chưa refresh nên search chưa thấy document mới.

Cách kiểm tra: GET document để xác nhận source, gọi `_analyze` với đúng field analyzer, xem mapping và thử phrase query tối giản trước khi tăng slop.

### 10.2. `match_phrase_prefix` trả quá nhiều hoặc quá ít

**Quá nhiều:** prefix cuối quá ngắn, vocabulary có nhiều term bắt đầu bằng prefix ấy hoặc `max_expansions`/slop quá rộng.

**Quá ít:** giới hạn expansion thấp, token query sai do analyzer, từ người dùng gõ chưa tạo token như kỳ vọng hoặc thứ tự phrase không khớp.

Cách xử lý: yêu cầu thêm ký tự trước khi gọi query, kiểm tra token, điều chỉnh `max_expansions` có đo lường và so sánh với `search_as_you_type`.

### 10.3. `prefix` không tự bỏ dấu hoặc lowercase

`prefix` là term-level query. Nếu term index được lưu ở dạng lowercase/asciifolding nhưng query value chưa được chuẩn hóa phù hợp, kết quả có thể không khớp. Kiểm tra analyzer/normalizer và dùng `_analyze` hoặc mapping inspection để biết term thực tế.

Đừng giả định `prefix` trên field `text` hoạt động như `match`; nó không tự tokenize một câu query thành nhiều từ.

### 10.4. `search_as_you_type` không có subfield như mong đợi

Kiểm tra:

- Field có đúng type `search_as_you_type` hay không.
- Tên subfield là `field._2gram`, `field._3gram` và `field._index_prefix` theo mapping.
- `max_shingle_size` được cấu hình bao nhiêu.
- Query fields có trỏ đúng tên subfield không.
- Document đã được index sau khi mapping được tạo/chỉnh chưa.

Thêm field/subfield vào mapping không tự sinh dữ liệu đã index ngược thời gian. Nếu thay analyzer hoặc mapping có ảnh hưởng tới cấu trúc index, có thể cần reindex document cũ.

### 10.5. Gõ càng nhiều chữ nhưng kết quả càng kém

Có thể do UI gửi request quá dày, response cũ ghi đè response mới, query bool-prefix rộng, scoring chưa được tinh chỉnh hoặc prefix cuối quá ngắn. Kiểm tra query sequence, debounce, filter, field boosts và bộ query đại diện.

### 10.6. Dùng nhầm `size` và `max_expansions`

- `size` giới hạn số hit trả về.
- `max_expansions` giới hạn số term prefix được mở rộng trong `match_phrase_prefix`.

Hai tham số giải quyết hai vấn đề khác nhau. Tăng `size` không làm query xét thêm term prefix; tăng `max_expansions` không đồng nghĩa trả nhiều hit hơn.

### 10.7. Prefix query chậm trên vocabulary lớn

Prefix query rộng có thể tốn tài nguyên. Xem xét:

- Có thật sự cần tìm prefix trên field này không?
- Field nên là `keyword` hay `text`?
- Có thể dùng `index_prefixes` cho text field không?
- `search_as_you_type` có phù hợp hơn không?
- Có thể tăng minimum input length hoặc giảm tần suất request không?

Đo latency trên dữ liệu đại diện. Không dùng wildcard có dấu sao ở đầu như `*coffee` để thay prefix; truy vấn leading wildcard có đặc tính chi phí khác và thường không phù hợp autocomplete.

## 11. Bài tập tự kiểm tra

### Bài 1 — Phrase hay phrase-prefix?

Document:

~~~json
{ "title": "the quick brown fox" }
~~~

Dự đoán kết quả:

1. `match_phrase` query `quick brown`.
2. `match_phrase` query `brown quick`.
3. `match_phrase_prefix` query `quick bro`.
4. `match_phrase_prefix` query `quick fox` với slop mặc định.

**Đáp án:** (1) khớp; (2) không khớp do sai thứ tự; (3) khớp vì `bro` là prefix của `brown`; (4) không khớp vì token brown nằm giữa quick và fox trong khi slop mặc định là 0.

### Bài 2 — Prefix query tìm cái gì?

Field `title` là text, document có `"The quick brown fox"` và analyzer tạo token `the`, `quick`, `brown`, `fox`.

- Prefix `qui` trên `title` tìm token `quick`.
- Prefix `the qui` không tương đương phrase prefix vì đây là term-level query, không tokenize thành hai term theo phrase semantics.
- Nếu cần cả cụm “the quick” theo thứ tự và token cuối có thể chưa hoàn chỉnh, hãy cân nhắc `match_phrase_prefix`.

### Bài 3 — Chọn query cho ô tìm kiếm

Người dùng gõ lần lượt `"máy"`, `"máy xay"`, `"máy xay cà"`. Hãy chọn giữa `match_phrase_prefix` và `search_as_you_type`.

**Gợi ý:** Nếu yêu cầu phrase order chặt chẽ, phrase-prefix có thể phù hợp. Nếu muốn search-as-you-type nhiều từ linh hoạt và dùng shingle subfields để cải thiện scoring, chọn `search_as_you_type` + `multi_match bool_prefix`. Kiểm tra cả thứ tự từ và false positives.

### Bài 4 — Tại sao query không dấu không tìm được?

Mapping có `title: text` nhưng không có analyzer/normalizer xử lý dấu. Người dùng gõ `ca phe` còn document chứa `cà phê`.

**Đáp án:** Analyzer có thể tạo term khác nhau; cần thiết kế analyzer phù hợp cho cả index và search, sau đó kiểm tra token bằng `_analyze`. Chỉ đổi query sang prefix không giải quyết khác biệt term.

### Bài 5 — Phân biệt `size` và `max_expansions`

Một `match_phrase_prefix` trả ít kết quả hơn mong đợi dù `size=100`.

**Đáp án:** Có thể giới hạn term expansion ở `max_expansions` hoặc do analyzer/phrase semantics. `size` chỉ điều khiển số hit tối đa trả về; nó không mở rộng thêm term prefix.

### Bài 6 — Thiết kế UX autocomplete

Hãy đề xuất debounce, minimum input length, max suggestions, filter trạng thái và cách bỏ response cũ khi người dùng nhập nhanh.

**Tiêu chí:** không gửi request cho mọi phím bấm; chỉ render kết quả query mới nhất; giới hạn hit/field; đo latency và tỷ lệ truy vấn rỗng.

## 12. Checklist triển khai

- [ ] Đã xác định người dùng cần phrase order hay chỉ token prefix.
- [ ] Đã kiểm tra analyzer/index analyzer/search analyzer bằng `_analyze`.
- [ ] Đã phân biệt `match_phrase`, `match_phrase_prefix` và term-level `prefix`.
- [ ] Đã chọn slop phù hợp, tránh mở rộng phrase quá mức.
- [ ] Đã đặt `max_expansions` có chủ đích cho phrase-prefix.
- [ ] Nếu dùng `search_as_you_type`, đã kiểm tra mapping và subfields tự tạo.
- [ ] Đã đánh giá `multi_match` kiểu `bool_prefix` với query có đảo thứ tự và token thiếu.
- [ ] Đã đặt debounce, minimum input length, size và source filtering.
- [ ] Đã xử lý response đến sai thứ tự và timeout ở UI/API.
- [ ] Đã thêm filter trạng thái/tenant/ACL ở backend đáng tin cậy.
- [ ] Đã benchmark prefix workload và chi phí index bổ sung.
- [ ] Đã có golden queries cho tiếng Việt có dấu/không dấu, mã sản phẩm và phrase.
- [ ] Đã đo latency và chất lượng relevance trước khi phát hành.

## 13. Ghi nhớ trọng tâm

`match_phrase` tìm các token theo thứ tự và vị trí; `slop` cho phép độ lệch nhưng làm query linh hoạt hơn. `match_phrase_prefix` giữ semantics phrase và mở rộng **token cuối** thành prefix; `max_expansions` kiểm soát số term được xét. `prefix` là term-level query tìm term bắt đầu bằng chuỗi ký tự, không phân tích câu thành token như full-text query.

Với ô tìm kiếm tăng dần nhiều từ, `search_as_you_type` kết hợp `multi_match` kiểu `bool_prefix` là lựa chọn chuyên biệt đáng đánh giá. Các subfield shingle và prefix hỗ trợ matching/scoring, trong khi UI vẫn cần debounce, giới hạn hit, filter và xử lý response lỗi thời.

Chọn query dựa trên **ý định tìm kiếm**: cụm từ đúng thứ tự, token cuối chưa hoàn tất, prefix của một term hay suggestion điều hướng. Sau đó xác minh analyzer, mapping, relevance và latency bằng dữ liệu thật.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Match phrase query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase): phrase order, positions và slop.
- [Elasticsearch — Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix): token cuối dạng prefix và max expansions.
- [Elasticsearch — Prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-prefix-query): term-level prefix query và tối ưu.
- [Elasticsearch — Search as you type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): subfields, shingle và query bool-prefix.
- [Elasticsearch — Match bool prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-bool-prefix-query): semantics của token cuối dạng prefix.
- [Elasticsearch — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): truy vấn nhiều field.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): kiểm tra token và analyzer.
- [Elasticsearch — Index prefixes](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-prefixes): tối ưu prefix trên text field.
- [Elasticsearch — Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): autocomplete theo suggestion input.

