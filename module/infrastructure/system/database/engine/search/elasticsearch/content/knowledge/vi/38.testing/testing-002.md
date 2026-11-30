# Kiểm thử analyzer, normalizer và tập từ đồng nghĩa

Analyzer, normalizer và synonym quyết định Elasticsearch hiểu nội dung document và truy vấn như thế nào. Một thay đổi nhỏ trong tokenizer, token filter hoặc quy tắc đồng nghĩa có thể làm thay đổi token được index, tập document match, vị trí từ trong phrase query và relevance score. Nếu chỉ kiểm tra request có trả HTTP 200, nhiều lỗi tìm kiếm vẫn có thể lọt vào production.

Cần kiểm thử ở nhiều lớp: xem token đầu ra bằng Analyze API, xác minh normalizer giữ một token, kiểm tra synonym graph và vị trí token, sau đó chạy truy vấn trên document mẫu để xác nhận hành vi tìm kiếm thực tế. Bộ test nên có dữ liệu tiếng Việt hoặc ngôn ngữ mục tiêu, dấu Unicode, dấu câu, chữ hoa/thường, từ ghép, từ đồng nghĩa một chiều và hai chiều, cùng các trường hợp biên.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Kiểm thử**, bài này tập trung vào cách kiểm thử analyzer, normalizer và tập từ đồng nghĩa để bảo vệ chất lượng tìm kiếm qua các lần thay đổi mapping và cấu hình phân tích.

## 1. Mục tiêu và phạm vi kiểm thử

Ba thành phần có vai trò khác nhau:

- **Analyzer** biến văn bản thành chuỗi token. Nó có thể gồm character filter, tokenizer và token filter.
- **Normalizer** chuẩn hóa một giá trị keyword thành đúng một token, thường dùng cho exact match không phân biệt chữ hoa/thường hoặc dấu.
- **Synonym** mở rộng hoặc thay thế từ/cụm từ tương đương để truy vấn có thể tìm được tài liệu dùng cách diễn đạt khác.

Một analyzer thường có ba giai đoạn:

~~~mermaid
flowchart LR
    INPUT[Input text] --> CHAR[Character filters]
    CHAR --> TOKEN[Tokenizer]
    TOKEN --> FILTER[Token filters]
    FILTER --> OUTPUT[Token stream]
~~~

Ví dụ đầu vào:

**CAFÉ Laptop, wireless keyboard!**

Một analyzer có lowercase và asciifolding có thể tạo token:

**cafe**, **laptop**, **wireless**, **keyboard**

Normalizer không thực hiện tách từ như analyzer. Với keyword **ÉLECTRO-ÉLITE**, normalizer lowercase và asciifolding có thể tạo một token **electro-elite**, giữ dấu gạch nối trong cùng giá trị.

Synonym filter có thể bổ sung token thay thế. Nếu quy tắc là **laptop, notebook**, truy vấn chứa laptop có thể được mở rộng để match tài liệu chứa notebook và ngược lại.

### Các câu hỏi cần trả lời bằng test

1. Text đầu vào được tách thành những token nào?
2. Token có đúng thứ tự và position không?
3. Offset có trỏ về đúng đoạn văn bản gốc không?
4. Chữ hoa/thường, dấu Unicode và dấu câu được xử lý đúng không?
5. Normalizer có luôn tạo một token duy nhất không?
6. Synonym có mở rộng đúng chiều và đúng cụm từ không?
7. Search analyzer có khớp với index analyzer theo thiết kế không?
8. Truy vấn thực tế có trả về đúng document và không tạo false positive ngoài ý muốn không?
9. Thay đổi synonym có được áp dụng mà không cần reindex trong trường hợp search-time synonym không?
10. Thay đổi index-time analyzer có được xử lý bằng quy trình tạo index mới và reindex không?

## 2. Chuẩn bị index kiểm thử

Dùng một index riêng cho test để không làm thay đổi analyzer hoặc dữ liệu production. Ví dụ tạo index **catalog-analysis-test** với:

- **title:** text, dùng analyzer khi index và search analyzer có synonym.
- **description:** text, dùng analyzer cơ bản.
- **sku:** keyword, dùng normalizer để exact match không phân biệt dấu và chữ hoa/thường.

Tạo index:

~~~json
PUT catalog-analysis-test
{
  "settings": {
    "analysis": {
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "laptop, notebook",
            "television, tv",
            "ny, new york"
          ],
          "updateable": true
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
            "asciifolding",
            "catalog_synonyms"
          ]
        }
      },
      "normalizer": {
        "sku_normalizer": {
          "type": "custom",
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
      "sku": {
        "type": "keyword",
        "normalizer": "sku_normalizer"
      },
      "title": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
~~~

Trong ví dụ, **synonym_graph** nằm ở search analyzer. Đây là cách thường dùng cho synonym nhiều từ vì token graph giữ được thông tin vị trí cần thiết cho phrase query. **updateable: true** cho phép search analyzer được reload theo cơ chế hỗ trợ của Elasticsearch khi synonym rules thay đổi.

Không dùng synonym_graph trong index analyzer như thể nó là token filter thông thường để index mọi biến thể. Với synonym graph, cách dùng phổ biến là ở search time; nếu chọn index-time synonym, phải hiểu hệ quả đối với token đã lưu và quy trình reindex khi đổi rules.

### Index dữ liệu mẫu

~~~json
POST catalog-analysis-test/_bulk?refresh=true
{"index":{"_id":"1"}}
{"sku":"ÉLECTRO-ÉLITE","title":"Portable laptop","description":"Lightweight computer for travel"}
{"index":{"_id":"2"}}
{"sku":"TV-900","title":"Television display","description":"Large screen for home entertainment"}
{"index":{"_id":"3"}}
{"sku":"NY-TRAVEL","title":"New York city guide","description":"Travel guide for the city"}
{"index":{"_id":"4"}}
{"sku":"COFFEE-01","title":"Coffee maker","description":"Kitchen appliance"}
~~~

**refresh=true** phù hợp với dữ liệu nhỏ trong test để document có thể tìm kiếm ngay sau bulk. Không nên bật refresh sau từng document trong luồng indexing production.

## 3. Kiểm thử analyzer bằng Analyze API

Analyze API là cách nhanh nhất để xem một chuỗi văn bản được phân tích thành token như thế nào. Có thể kiểm tra analyzer theo tên hoặc analyzer đang gắn với field.

### Kiểm tra analyzer được gắn với field

~~~json
POST catalog-analysis-test/_analyze
{
  "field": "title",
  "text": "CAFÉ LAPTOP"
}
~~~

Khi dùng **field**, Elasticsearch lấy cấu hình analyzer tương ứng với field trong mapping. Trong ví dụ, đây là index analyzer **catalog_index**, vì vậy kết quả dự kiến gồm token **cafe** và **laptop**.

Dùng field trong test giúp phát hiện trường hợp mapping field trỏ nhầm analyzer hoặc template không áp dụng như mong đợi.

### Kiểm tra analyzer cụ thể

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "CAFÉ LAPTOP"
}
~~~

Search analyzer gồm lowercase, asciifolding và synonym_graph. Kết quả có thể chứa các token **cafe**, **laptop** và **notebook**. Các token thay thế có thể dùng chung position với token gốc; không chỉ kiểm tra danh sách term mà cần xem position và positionLength.

### Bật explain để xem từng giai đoạn

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "CAFÉ LAPTOP",
  "explain": true
}
~~~

Khi bật **explain**, response cung cấp thông tin chi tiết hơn về các thành phần analyzer và kết quả qua từng giai đoạn. Cấu trúc chi tiết phụ thuộc phiên bản, nhưng thường giúp xác định token bị thêm, bỏ hoặc biến đổi ở character filter, tokenizer hay token filter nào.

### Các thuộc tính token cần kiểm tra

| Thuộc tính | Ý nghĩa | Lỗi có thể phát hiện |
|---|---|---|
| token | Giá trị token | Sai lowercase, folding, stemming hoặc synonym |
| position | Vị trí token trong stream | Phrase query match sai hoặc graph bị lệch |
| positionLength | Độ dài đường đi của token trong token graph | Synonym nhiều từ không giữ đúng cấu trúc |
| start_offset | Offset bắt đầu trong văn bản gốc | Highlight hoặc offset bị lệch |
| end_offset | Offset kết thúc trong văn bản gốc | Highlight cắt sai đoạn |
| type | Loại token | Tokenizer phân loại không như kỳ vọng |

Không nên chỉ assert số lượng token. Hai analyzer có thể trả cùng số token nhưng thứ tự, position hoặc offset khác nhau, dẫn đến hành vi truy vấn khác.

## 4. Xây dựng bộ test analyzer theo dữ liệu thực tế

Một bộ test tốt dùng corpus nhỏ nhưng đại diện cho dữ liệu production. Mỗi test case có input và kết quả mong đợi rõ ràng.

Ví dụ corpus cho analyzer cơ bản:

| Nhóm | Input | Điều cần xác minh |
|---|---|---|
| Chữ hoa | ELASTICSEARCH | lowercase thành elasticsearch |
| Dấu tiếng Pháp | café | asciifolding thành cafe |
| Dấu câu | search, engine! | dấu câu được tokenizer xử lý đúng |
| Dấu nối | Wi-Fi | tokenization phù hợp quy tắc sản phẩm |
| Số và chữ | Model X200 | giữ token chữ và số như mong đợi |
| Khoảng trắng | nhiều khoảng trắng | không tạo token rỗng |
| Unicode | cộng hòa | không làm mất hoặc biến đổi sai ký tự |
| Chuỗi rỗng | chuỗi rỗng | không tạo token |
| Chỉ dấu câu | !!! | không tạo token không mong muốn |
| Văn bản dài | mô tả sản phẩm dài | số token và thời gian phân tích nằm trong giới hạn |

Đối với tiếng Việt, không giả định analyzer standard tự động tách từ đúng theo ngữ nghĩa tiếng Việt. Ví dụ **máy tính xách tay** có thể được tách thành các token theo ranh giới tokenizer, nhưng không đồng nghĩa Elasticsearch đã hiểu các từ ghép hoặc đồng nghĩa nghiệp vụ. Nếu cần phân tích ngôn ngữ chuyên sâu, phải chọn analyzer/plugin phù hợp với phiên bản và kiểm thử trên corpus tiếng Việt thật.

Đặc biệt, không mặc định áp dụng asciifolding cho mọi field tiếng Việt. Bỏ dấu có thể làm nhiều từ khác nghĩa trở thành cùng một dạng token. Hãy xác định sản phẩm có thực sự cần tìm kiếm không dấu hay không, rồi đo false positive trên các cặp từ có dấu khác nhau. Có thể dùng subfield riêng cho tìm kiếm không dấu, giữ field gốc có dấu cho truy vấn chính xác hơn và so sánh relevance trước khi triển khai.

### Kiểm thử character filter

Nếu dùng **html_strip**, kiểm tra HTML được loại bỏ trước tokenization:

~~~json
POST _analyze
{
  "char_filter": [
    "html_strip"
  ],
  "tokenizer": "standard",
  "filter": [
    "lowercase"
  ],
  "text": "<p>Wireless <b>Keyboard</b></p>"
}
~~~

Kết quả mong đợi là token từ nội dung văn bản, không có tag HTML. Nên thêm test cho entity như **&amp;**, tag lồng nhau và nội dung chỉ chứa markup.

Nếu dùng **pattern_replace**, kiểm tra cả chuỗi phù hợp, không phù hợp và regex có thể ảnh hưởng nhiều ký tự hơn dự kiến. Regex quá rộng có thể làm mất ký tự phân biệt SKU hoặc mã sản phẩm.

### Kiểm thử tokenizer

Tokenizer quyết định ranh giới token. Dùng cùng input với nhiều tokenizer để hiểu khác biệt:

- **standard:** phù hợp nhiều loại văn bản thông thường.
- **keyword:** giữ toàn bộ input thành một token.
- **whitespace:** tách theo khoảng trắng.
- **ngram** hoặc **edge_ngram:** tạo token con phục vụ autocomplete, cần kiểm tra min_gram/max_gram và số token tăng thêm.

Với autocomplete, nên kiểm tra các prefix đầu vào, từ rất ngắn, từ dài, Unicode và giới hạn số token. Không dùng cùng analyzer ngram ở search time nếu không có chủ đích, vì query có thể bị mở rộng quá mức.

### Kiểm thử token filter

Kiểm tra từng filter độc lập trước khi kiểm tra cả chuỗi analyzer:

- **lowercase:** chữ hoa/thường.
- **asciifolding:** ký tự có dấu và không dấu.
- **stop:** từ dừng bị loại ở đúng giai đoạn.
- **stemmer:** từ biến thể được rút gọn đúng ngôn ngữ.
- **trim:** khoảng trắng ở token được xử lý.
- **synonym_graph:** từ/cụm từ được mở rộng và giữ position graph.

Khi có nhiều filter, thứ tự rất quan trọng. Ví dụ lowercase và asciifolding thường nên chạy trước synonym_graph để cả văn bản lẫn quy tắc đồng nghĩa được chuẩn hóa nhất quán. Stop filter đặt trước synonym có thể làm mất một số từ trong rule; kiểm tra kỹ khi rule chứa stopword.

## 5. Kiểm thử normalizer

Normalizer được khai báo cho field keyword. Nó chuẩn hóa toàn bộ giá trị thành một token và không thực hiện tokenization thành nhiều token.

Trong index mẫu, **sku** sử dụng **sku_normalizer**. Kiểm tra trực tiếp:

~~~json
POST catalog-analysis-test/_analyze
{
  "normalizer": "sku_normalizer",
  "text": "ÉLECTRO-ÉLITE"
}
~~~

Kết quả dự kiến là một token **electro-elite**. Test cần xác nhận:

- Có đúng một token.
- Giá trị token bằng kết quả chuẩn hóa mong đợi.
- Dấu nối hoặc ký tự có ý nghĩa trong mã vẫn được giữ.
- Giá trị null/empty được xử lý theo quy tắc ứng dụng.
- Các chuỗi Unicode tương đương được xử lý theo thiết kế.

### Kiểm tra normalizer qua truy vấn thực tế

Sau khi index document mẫu, tìm bằng giá trị có chữ hoa và dấu:

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "term": {
      "sku": "ÉLECTRO-ÉLITE"
    }
  }
}
~~~

Với keyword field có normalizer, giá trị term query được chuẩn hóa theo normalizer của field. Kết quả cần chứa document có SKU đã index thành **electro-elite**.

Test này xác minh cả mapping lẫn cách query hoạt động. Nếu chỉ gọi Analyze API với tên normalizer, chưa chứng minh field trong index thật sự gắn normalizer đó.

### Những giới hạn cần nhớ

- Normalizer phải tạo đúng một token.
- Không dùng tokenizer hoặc token filter tạo nhiều token.
- Không dùng synonym hoặc stemming như một cách thay thế analyzer.
- Không áp dụng normalizer cho field text.
- Nếu thay đổi normalizer của field đã tồn tại, thường cần tạo index mới và reindex để chuẩn hóa lại dữ liệu đã index.

Với SKU, email, mã quốc gia hoặc identifier, normalizer cần bảo toàn ký tự có ý nghĩa. Không bỏ dấu hoặc dấu phân cách nếu chúng phân biệt hai mã nghiệp vụ khác nhau.

## 6. Kiểm thử synonym và synonym_graph

Synonym cho phép truy vấn một từ hoặc cụm từ tìm được document sử dụng cách diễn đạt khác. Ví dụ:

- **laptop, notebook:** hai chiều, tìm laptop có thể match notebook và ngược lại.
- **television, tv:** hai chiều.
- **laptop => notebook:** một chiều, laptop được thay bằng notebook theo rule; không tự suy ra chiều ngược lại.

Cần phân biệt **equivalent rules** dùng dấu phẩy và **explicit mapping rules** dùng dấu mũi tên. Test cả chiều được phép và chiều không được phép.

### Kiểm tra synonym một từ

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "notebook"
}
~~~

Với rule **laptop, notebook**, token graph cần có các lựa chọn tương đương tại vị trí tương ứng. Kiểm tra token term và position để xác nhận rule được áp dụng.

### Kiểm tra synonym nhiều từ

Với rule **ny, new york**, analyzer có thể tạo token graph có nhiều đường đi tương đương. Position và positionLength rất quan trọng vì cụm **new york** gồm hai token trong khi **ny** là một token.

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "ny travel"
}
~~~

Khi test phrase query, không chỉ assert có token **new** và **york**; cần xác minh cấu trúc graph để query builder có thể tạo phrase alternatives đúng. **synonym_graph** được thiết kế để giữ cấu trúc này ở search time.

### Kiểm tra truy vấn match

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match": {
      "title": "notebook"
    }
  }
}
~~~

Với search analyzer đã cấu hình, truy vấn notebook có thể match document có title chứa laptop. Test nên xác minh đúng document ID và kiểm tra không match những document không liên quan.

### Kiểm tra phrase query

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match_phrase": {
      "title": "new york"
    }
  }
}
~~~

Kiểm tra phrase query với cụm đồng nghĩa nhiều từ để bảo đảm token graph được diễn giải đúng. Có thể kiểm tra thêm **auto_generate_synonyms_phrase_query** của match query nếu ứng dụng dùng tùy chọn đó; hành vi phải khớp phiên bản Elasticsearch và loại query.

### Kiểm tra chiều của synonym

Với rule một chiều **laptop => notebook**, xây dựng hai test:

1. Query laptop được mở rộng/thay thế theo rule để tìm document chứa notebook.
2. Query notebook không tự động tìm document chỉ chứa laptop nếu rule không định nghĩa chiều ngược lại.

Đây là test quan trọng vì một rule bị viết nhầm chiều có thể làm tăng hoặc giảm đáng kể tập kết quả.

## 7. Quản lý synonym set và kiểm thử cập nhật rules

Khi tập synonym được dùng bởi nhiều index, có thể quản lý chúng tập trung bằng Synonyms API nếu phiên bản Elasticsearch hỗ trợ. Tạo synonym set trước khi tạo analyzer tham chiếu tới set đó.

Ví dụ:

~~~json
PUT _synonyms/catalog-synonyms
{
  "synonyms_set": [
    {
      "id": "laptop-notebook",
      "synonyms": "laptop, notebook"
    },
    {
      "id": "tv-television",
      "synonyms": "tv, television"
    },
    {
      "id": "ny-new-york",
      "synonyms": "ny, new york"
    }
  ]
}
~~~

Analyzer có thể tham chiếu synonym set:

~~~json
PUT catalog-synonym-set-test
{
  "settings": {
    "analysis": {
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms_set": "catalog-synonyms",
          "updateable": true
        }
      },
      "analyzer": {
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "search_analyzer": "catalog_search"
      }
    }
  }
}
~~~

Cú pháp và khả năng Synonyms API phụ thuộc phiên bản Elasticsearch. Nếu cluster chưa hỗ trợ synonym sets, có thể dùng inline synonyms hoặc file-based synonyms theo cơ chế được phiên bản đó hỗ trợ.

### Test sau khi cập nhật synonym set

Sau khi cập nhật rules:

1. Đọc lại synonym set để xác nhận nội dung và ID rule.
2. Chạy Analyze API bằng analyzer tham chiếu set.
3. Xác minh token graph cho các từ mới và từ cũ.
4. Chạy truy vấn trên tập document cố định.
5. Kiểm tra các rule cũ vẫn hoạt động.
6. Kiểm tra metric lỗi synonym parsing và search latency.
7. Xác nhận mọi node/shard đã dùng analyzer mới theo cơ chế reload của phiên bản.

Search analyzer dùng synonym set có thể được cập nhật mà không cần reindex document vì synonym được áp dụng lúc query. Cơ chế tự reload hoặc yêu cầu reload phụ thuộc loại synonym source và phiên bản; với file-based synonyms, thường cần gọi reload search analyzers sau khi cập nhật file:

~~~http
POST catalog-synonym-set-test/_reload_search_analyzers
~~~

Không giả định request cập nhật synonym đã được áp dụng ngay ở mọi node. Hãy kiểm tra Analyze API và hành vi search sau thay đổi trước khi kết thúc rollout.

### Inline synonyms và file-based synonyms

| Cách quản lý | Ưu điểm | Điều cần kiểm thử |
|---|---|---|
| Inline rules trong index settings | Đơn giản, dễ tái lập trong test | Thay đổi settings thường cần index mới hoặc quy trình phù hợp |
| Synonyms API set | Quản lý tập trung, cập nhật rules thuận tiện | Phiên bản hỗ trợ, reload behavior và rule ID |
| File-based synonyms | Có thể quản lý file ngoài index config | Đồng bộ file trên node, quyền đọc, reload và tính nhất quán |

Dù chọn cách nào, cần version hóa synonym rules trong quy trình triển khai. Một thay đổi từ đồng nghĩa có thể ảnh hưởng ranking, số lượng hit và trải nghiệm tìm kiếm như một thay đổi code.

## 8. Kiểm thử search behavior end-to-end

Analyze API kiểm tra token stream, nhưng test quan trọng cuối cùng là truy vấn trả về document nào.

Với index mẫu:

- Query **notebook** phải tìm được document có title **Portable laptop**.
- Query **tv** phải tìm được document có title **Television display**.
- Query **ny** phải tìm được document có title **New York city guide**.
- Query **coffee** phải tìm document máy pha cà phê.
- Query không liên quan không được match các document trên.

Test request:

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match": {
      "title": {
        "query": "notebook",
        "operator": "and"
      }
    }
  }
}
~~~

Dùng **operator: and** để yêu cầu các token trong truy vấn phải cùng match theo semantics của match query. Khi synonym tạo nhiều lựa chọn token, xác minh kết quả trên dữ liệu mẫu để tránh giả định AND/OR theo cách diễn đạt thông thường.

### Test false positive và false negative

**False negative:** document đáng lẽ phải tìm được nhưng không xuất hiện. Nguyên nhân có thể do rule thiếu chiều, analyzer index/search không tương thích hoặc filter làm mất token.

**False positive:** document không liên quan vẫn xuất hiện. Nguyên nhân có thể do synonym quá rộng, rule một chiều bị đảo, stopword hoặc tokenization làm truy vấn trở nên quá dễ match.

Mỗi synonym quan trọng nên có ít nhất:

- Test dương cho mỗi cách diễn đạt hợp lệ.
- Test âm cho từ gần giống nhưng không tương đương.
- Test chiều của rule.
- Test phrase nếu có cụm nhiều từ.
- Test Unicode/case nếu rule chứa ký tự đặc biệt.
- Test regression cho các truy vấn phổ biến đã tồn tại.

### Kiểm tra mapping thực tế

Lấy mapping để xác nhận field đang dùng đúng analyzer và normalizer:

~~~http
GET catalog-analysis-test/_mapping
~~~

Đừng chỉ kiểm tra file cấu hình trong source code. Index đã tồn tại có thể được tạo từ template cũ hoặc mapping cũ. Integration test phải xác minh mapping thực tế trong cluster test.

## 9. Kiểm thử thứ tự filter và tương tác analyzer

Các filter không độc lập nếu thứ tự thay đổi. Ví dụ:

- lowercase trước synonym giúp rule không phân biệt chữ hoa/thường.
- asciifolding trước synonym giúp quy tắc có dấu và input không dấu được chuẩn hóa nhất quán.
- stop trước synonym có thể loại token xuất hiện trong rule.
- stemmer trước synonym có thể làm thay đổi dạng từ mà synonym parser nhận được.

Nên test từng cấu hình nhỏ trước, sau đó test analyzer tổng hợp. Nếu synonym rules chứa nhiều từ, phải xem token graph thay vì chỉ xem tập token cuối.

Một ma trận test thứ tự:

| Chuỗi filter | Điều cần xác minh |
|---|---|
| lowercase → asciifolding | Chuẩn hóa chữ và dấu |
| lowercase → asciifolding → synonym_graph | Rule synonym nhận token đã chuẩn hóa |
| lowercase → stop → synonym_graph | Rule có stopword có bị biến đổi ngoài ý muốn |
| lowercase → stemmer | Từ biến thể được rút gọn đúng ngôn ngữ |
| lowercase → asciifolding → stemmer | Tương tác giữa folding và stemming |

Không có một thứ tự filter đúng cho mọi ngôn ngữ. Chọn thứ tự theo semantics dữ liệu và kiểm tra bằng corpus thực tế.

## 10. Thiết kế golden test corpus

Golden corpus là tập input cố định cùng kết quả mong đợi, dùng để phát hiện regression khi analyzer hoặc synonym thay đổi.

Một record có thể chứa:

- ID test case.
- Analyzer hoặc normalizer cần kiểm tra.
- Input text.
- Danh sách token mong đợi.
- Position/offset quan trọng.
- Query mong đợi.
- Document ID phải match.
- Document ID không được match.
- Version của synonym rules.

Ví dụ bảng test:

| Case | Input/query | Kết quả mong đợi |
|---|---|---|
| A01 | CAFÉ | token cafe |
| A02 | Wireless Keyboard | token wireless, keyboard |
| N01 | SKU ÉLECTRO-ÉLITE | một token electro-elite |
| S01 | query notebook | match document có laptop |
| S02 | query tv | match document có television |
| S03 | query ny | match document có new york |
| S04 | query chiều ngược với explicit rule | không match nếu rule không định nghĩa chiều đó |
| P01 | phrase new york | phrase semantics giữ đúng token graph |

Golden corpus nên được quản lý như test data có version. Khi thay đổi synonym có chủ đích, cập nhật expected output trong cùng pull request và ghi rõ lý do nghiệp vụ. Không sửa expected output chỉ để làm test pass khi chưa kiểm tra ảnh hưởng tới người dùng.

## 11. Tự động hóa kiểm thử

Có thể chia test thành ba lớp:

### Unit test cho cấu hình và quy tắc

Kiểm tra cấu hình analyzer, danh sách synonym rules, mapping model và dữ liệu test. Unit test có thể phát hiện cấu hình thiếu hoặc sai format trước khi gọi Elasticsearch, nhưng không thay thế kiểm thử analyzer thật vì tokenization được thực hiện ở server.

### Integration test với Elasticsearch thật

Dùng một Elasticsearch instance cô lập, có version được pin theo môi trường triển khai. Test cần:

1. Khởi tạo cluster test.
2. Tạo index và analyzer.
3. Chạy Analyze API.
4. Index golden documents.
5. Refresh index trong test.
6. Chạy match, phrase và term query.
7. Kiểm tra IDs, token positions và kết quả.
8. Xóa index sau test.

Có thể chạy bằng Testcontainers, Docker Compose hoặc một cluster test dùng riêng. Không chạy test destructive trên index production.

### Regression test khi nâng phiên bản

Analyzer behavior, plugin và synonym parsing có thể thay đổi theo phiên bản Elasticsearch hoặc plugin. Trước khi nâng cấp:

- Chạy golden corpus trên phiên bản hiện tại.
- Chạy lại trên phiên bản đích.
- So sánh token stream, position và search result.
- Kiểm tra plugin tương thích.
- Kiểm tra synonym set và reload behavior.
- Đo search latency với corpus đại diện.
- Chỉ rollout sau khi sai khác được giải thích và chấp nhận.

Không dùng mock Elasticsearch để xác minh tokenization. Mock có thể kiểm tra ứng dụng gửi đúng request, nhưng không thực thi analyzer thật.

## 12. Khi nào cần reindex?

Phân biệt thay đổi ở thời điểm index và thời điểm search:

| Thay đổi | Ảnh hưởng | Hành động thường cần |
|---|---|---|
| Index analyzer | Token đã lưu trong inverted index | Tạo index mới và reindex |
| Normalizer của keyword field | Giá trị keyword đã chuẩn hóa khi index | Tạo index mới và reindex |
| Search analyzer | Phân tích query lúc tìm kiếm | Kiểm tra khả năng cập nhật mapping/settings theo phiên bản |
| Search-time synonym set | Mở rộng query lúc search | Cập nhật set và xác minh reload; thường không cần reindex |
| Index-time synonym | Token đã lưu trong index | Reindex khi thay rules |
| Character filter/tokenizer dùng khi index | Ranh giới token đã lưu | Tạo index mới và reindex |

Thay đổi search-time synonym thường tránh được reindex vì document vẫn lưu token gốc. Nhưng nếu thay đổi index analyzer hoặc normalizer, token/term đã index không tự được tạo lại. Phải tạo index mới với settings mới, reindex dữ liệu và chuyển alias sau khi kiểm tra.

## 13. Đo tác động hiệu năng

Analyzer và synonym có thể làm tăng chi phí xử lý query hoặc indexing.

Theo dõi:

- Số token trung bình trên mỗi field.
- Kích thước inverted index.
- Indexing throughput và ingest latency.
- Search latency p50/p95/p99.
- Số query clauses sau synonym expansion nếu có thể quan sát.
- Heap, CPU và search thread pool.
- Tỷ lệ lỗi synonym parsing hoặc reload.
- Tỷ lệ kết quả và click-through theo truy vấn nếu sản phẩm có telemetry.

Synonym nhiều chiều hoặc nhiều cụm từ có thể mở rộng query đáng kể. Tránh rule quá rộng như đưa các từ chỉ gần nghĩa vào cùng một nhóm nếu người dùng mong đợi kết quả chính xác.

Benchmark cần dùng cùng index, dữ liệu, query set và tải. Đo cả query phổ biến lẫn query có nhiều synonym expansion. Không chỉ đo một từ đơn giản rồi suy ra hiệu năng cho toàn bộ search workload.

## 14. Các lỗi kiểm thử thường gặp

- **Chỉ kiểm tra HTTP 200:** request thành công không chứng minh token và kết quả tìm kiếm đúng.
- **Chỉ assert danh sách token:** bỏ qua position, positionLength và offset có thể làm phrase query sai.
- **Test analyzer tự định nghĩa nhưng bỏ qua mapping field:** field thực tế có thể dùng analyzer khác.
- **Dùng synonym_graph ở sai thời điểm:** token graph nhiều từ cần được xử lý đúng ở search time.
- **Đảo chiều explicit synonym rule:** tạo false positive hoặc false negative.
- **Không kiểm tra rule sau lowercase/folding:** synonym parser có thể nhận dạng khác với mong đợi.
- **Cập nhật synonym nhưng không xác minh reload:** các node có thể chưa dùng cùng rules.
- **Thay index analyzer mà không reindex:** dữ liệu cũ vẫn giữ token stream cũ.
- **Dùng normalizer để tách từ:** normalizer chỉ tạo một token.
- **Dùng corpus quá nhỏ:** bỏ sót Unicode, dấu câu, từ ghép và dữ liệu xấu.
- **Chỉ test dương:** không phát hiện synonym quá rộng.
- **Mock Elasticsearch để test analyzer:** mock không chạy analyzer server-side.
- **Không pin phiên bản Elasticsearch/plugin:** kết quả test không tái lập giữa các môi trường.

## 15. Quy trình kiểm thử trước khi phát hành

1. Chốt mục tiêu nghiệp vụ của analyzer, normalizer và từng nhóm synonym.
2. Tạo index kiểm thử có mapping giống cấu hình dự kiến.
3. Chạy Analyze API cho từng analyzer và normalizer.
4. Kiểm tra token, position, positionLength, offset và explain.
5. Kiểm tra synonym đơn từ, nhiều từ, hai chiều và một chiều.
6. Index golden documents và chạy match/phrase/term query.
7. Kiểm tra false positive, false negative và thứ tự filter.
8. Cập nhật synonym set thử nghiệm, xác minh reload behavior.
9. Đo latency và số token với dữ liệu đại diện.
10. Chạy regression trên phiên bản Elasticsearch đích.
11. Xác định thay đổi nào cần reindex và chuẩn bị alias cutover nếu cần.
12. Lưu kết quả test cùng phiên bản mapping, analyzer và synonym rules.

## 16. Checklist regression analyzer, normalizer và synonym

- [ ] Analyzer được gắn đúng field trong mapping.
- [ ] Character filter và tokenizer xử lý đúng dữ liệu đại diện.
- [ ] Lowercase và asciifolding cho kết quả đúng.
- [ ] Stopword và stemmer được kiểm tra theo ngôn ngữ.
- [ ] Token, position, positionLength và offset khớp expected output.
- [ ] Normalizer luôn tạo một token và giữ ký tự nghiệp vụ cần thiết.
- [ ] Term query trên keyword field được chuẩn hóa đúng.
- [ ] Synonym hai chiều và explicit một chiều có test riêng.
- [ ] Synonym nhiều từ được kiểm tra bằng token graph và phrase query.
- [ ] Thứ tự filter không làm biến đổi synonym rules ngoài ý muốn.
- [ ] Synonym set được version hóa và kiểm tra sau cập nhật.
- [ ] Search analyzer reload behavior được xác minh trên phiên bản chạy thật.
- [ ] Search result được kiểm tra bằng document IDs dương và âm.
- [ ] Golden corpus bao gồm Unicode, dấu câu, từ ghép và trường hợp biên.
- [ ] Integration test chạy với Elasticsearch thật, không chỉ mock.
- [ ] Thay đổi index analyzer/normalizer có kế hoạch reindex.
- [ ] Hiệu năng và search relevance được so sánh trước/sau thay đổi.

Kiểm thử analyzer, normalizer và synonym cần xác minh cả token stream lẫn kết quả truy vấn thực tế. Analyze API giúp nhìn rõ từng bước phân tích; golden corpus bảo vệ các trường hợp ngôn ngữ quan trọng; integration test xác nhận mapping và search behavior hoạt động cùng nhau. Khi quản lý synonym theo version, đo hiệu năng và phân biệt rõ thay đổi search-time với index-time, đội ngũ có thể cải thiện chất lượng tìm kiếm mà vẫn kiểm soát được regression và kế hoạch reindex.

