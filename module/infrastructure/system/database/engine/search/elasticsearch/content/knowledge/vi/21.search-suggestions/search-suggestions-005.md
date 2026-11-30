# Search-as-you-type field và truy vấn bool_prefix

## 1. Bài toán gợi ý khi người dùng đang nhập

Trong ô tìm kiếm của một cửa hàng, người dùng có thể nhập từng phần: `wire`, `wireless`, `wireless key` rồi `wireless keyb`. Ở mỗi lần nhập, hệ thống cần tìm sản phẩm phù hợp mà không bắt người dùng nhập xong toàn bộ cụm từ.

Một kết quả tốt thường có các đặc điểm:

- Những từ đã nhập được tìm thấy trong tiêu đề hoặc nội dung.
- Phần cuối cùng người dùng đang gõ được hiểu là tiền tố của một từ.
- Kết quả có các từ liền kề hoặc đúng thứ tự được xếp cao hơn khi phù hợp.
- Có thể tìm trong nhiều field, ví dụ title và description.
- Thời gian phản hồi đủ thấp để giao diện cập nhật liên tục.

Elasticsearch cung cấp field type **`search_as_you_type`** và query type **`bool_prefix`** để giải quyết nhóm nhu cầu này. Field tạo các subfield phục vụ tìm kiếm theo tiền tố và chuỗi token liền kề. Query `multi_match` với `type: bool_prefix` chạy logic prefix-aware trên các field đó và kết hợp điểm để xếp hạng.

Bài thuộc chương **Gợi ý tìm kiếm** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách `search_as_you_type` tạo root field và các subfield.
2. Phân biệt `_2gram`, `_3gram` và `_index_prefix`.
3. Dùng `multi_match` với `bool_prefix` để tìm kiếm khi người dùng đang nhập.
4. Hiểu vì sao token cuối được xử lý như prefix.
5. Điều chỉnh `operator`, `minimum_should_match` và field boost.
6. Phân biệt tìm kiếm không cần đúng thứ tự với tìm kiếm theo phrase.
7. Kiểm tra analyzer, mapping, relevance và chi phí index.
8. Chọn giữa `search_as_you_type`, edge n-gram và completion suggester.
9. Tích hợp vào REST API, Java API Client và Spring service.

## 2. Hai thành phần phối hợp với nhau

### 2.1. Search-as-you-type field

Khai báo một field:

```json
{
  "title": {
    "type": "search_as_you_type"
  }
}
```

Elasticsearch tự tạo một số subfield:

| Field | Vai trò |
|---|---|
| `title` | Field text gốc, lưu các token đã phân tích |
| `title._2gram` | Shingle field chứa cụm hai token liền kề |
| `title._3gram` | Shingle field chứa cụm ba token liền kề |
| `title._index_prefix` | Field nội bộ lưu tiền tố của token trong shingle field lớn nhất |

Với cấu hình mặc định, `max_shingle_size` là 3 nên có các subfield `_2gram` và `_3gram`. Có thể cấu hình kích thước shingle tối đa theo đặc điểm dữ liệu; tăng kích thước có thể làm index lớn hơn.

Không cần tự khai báo từng subfield này trong mapping. Chúng được tạo tự động từ field `search_as_you_type`.

### 2.2. Bool-prefix query

`match_bool_prefix` phân tích chuỗi tìm kiếm thành các token. Các token trước token cuối được dùng làm term query; token cuối được dùng làm prefix query.

Ví dụ người dùng nhập:

```text
wireless key
```

Ý nghĩa truy vấn gần tương đương:

```text
wireless AND key*
```

Trong đó `key*` biểu diễn tiền tố bắt đầu bằng `key`. Cấu trúc thực tế là Boolean query được tạo từ analyzer và các tham số như `operator`.

`multi_match` với `type: bool_prefix` chạy dạng truy vấn này trên nhiều field. Khi dùng với `search_as_you_type`, thường đưa field gốc cùng các shingle field vào danh sách:

```json
{
  "multi_match": {
    "query": "wireless key",
    "type": "bool_prefix",
    "fields": [
      "title",
      "title._2gram",
      "title._3gram"
    ]
  }
}
```

Field gốc giúp tìm các term trong nội dung; shingle fields bổ sung tín hiệu cho các cụm từ liền kề. Kết quả có cụm từ đúng thứ tự có thể được xếp cao hơn kết quả chỉ chứa các term ở vị trí xa nhau.

### 2.3. Vai trò của `_index_prefix`

`_index_prefix` là subfield được tạo tự động từ shingle field lớn nhất. Nó index các tiền tố của token để hỗ trợ thực thi prefix query hiệu quả hơn trong các trường hợp được tối ưu, đặc biệt là phrase-prefix matching trên field gốc.

Trong mẫu `multi_match bool_prefix` thông dụng, danh sách field thường gồm field gốc, `_2gram` và `_3gram`. Không cần tự thêm `_index_prefix` vào danh sách chỉ vì nó xuất hiện trong mapping.

## 3. Tạo index và mapping thực hành

Ta xây dựng index catalog với title, category, brand và description. Người dùng có thể tìm kiếm theo tên sản phẩm khi đang gõ.

### Bước 1 — Tạo mapping

```http
PUT /catalog-suggest-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price": { "type": "long" },
      "available": { "type": "boolean" }
    }
  }
}
```

`number_of_replicas: 0` chỉ dành cho lab một node. Production cần cấu hình replica phù hợp yêu cầu sẵn sàng.

`title` là field dành cho search-as-you-type. `description` dùng text analyzer thông thường trong ví dụ này; nếu muốn prefix search trong description, có thể khai báo field riêng theo cùng chiến lược sau khi đo chi phí index.

### Bước 2 — Xem mapping được tạo

```http
GET /catalog-suggest-lab/_mapping
```

Kiểm tra mapping trả về có `title`, `title._2gram`, `title._3gram` và `title._index_prefix`. Các subfield do Elasticsearch sinh tự động. Không tạo thêm field thủ công có tên trùng với các subfield này.

### Bước 3 — Nạp dữ liệu mẫu

```http
POST /catalog-suggest-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-001"}}
{"product_id":"p-001","tenant_id":"tenant-a","title":"Logitech wireless keyboard","description":"Compact wireless keyboard for office work","category":"keyboard","brand":"Logitech","price":1290000,"available":true}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","tenant_id":"tenant-a","title":"Keychron mechanical keyboard","description":"Mechanical keyboard with hot swap switches","category":"keyboard","brand":"Keychron","price":2890000,"available":true}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","tenant_id":"tenant-a","title":"Wireless gaming mouse","description":"Wireless mouse with optical sensor","category":"mouse","brand":"Generic","price":890000,"available":true}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","tenant_id":"tenant-a","title":"Dell ultrawide monitor","description":"Wide display for design and productivity","category":"monitor","brand":"Dell","price":7990000,"available":true}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","tenant_id":"tenant-a","title":"Wireless keyboard compact","description":"Portable keyboard for travel","category":"keyboard","brand":"Generic","price":990000,"available":false}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","tenant_id":"tenant-b","title":"Logitech wireless keyboard","description":"Wireless keyboard for another tenant","category":"keyboard","brand":"Logitech","price":1190000,"available":true}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","tenant_id":"tenant-a","title":"Wireless mechanical keyboard","description":"Mechanical keyboard with wireless connectivity","category":"keyboard","brand":"Generic","price":2190000,"available":true}
```

Bulk body dùng NDJSON, không phải JSON array. Mỗi action và source nằm trên một dòng riêng; request thực tế cần newline cuối. Kiểm tra `errors` và từng `items`. `refresh=wait_for` giúp document searchable sau khi nạp dữ liệu lab.

## 4. Truy vấn bool_prefix đầu tiên

Người dùng nhập `wireless key`. Chạy:

```http
GET /catalog-suggest-lab/_search
{
  "size": 10,
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Elasticsearch tìm các document có thể khớp các term đã nhập và phần prefix của token cuối. Với dữ liệu lab, những title như `Logitech wireless keyboard` và `Wireless keyboard compact` là ứng viên phù hợp.

Không nên giả định thứ tự kết quả cố định trong ví dụ. `_score` phụ thuộc term statistics, độ dài field, shingle match, analyzer và dữ liệu index.

### 4.1. Vì sao dùng nhiều field?

- Field gốc `title` giữ khả năng match các term đã phân tích.
- `title._2gram` cung cấp tín hiệu cụm hai token liền kề.
- `title._3gram` cung cấp tín hiệu cụm ba token liền kề.

Các field này không phải ba bản sao hoàn toàn giống nhau. Shingle fields bổ sung thông tin về sự liền kề của token để scoring có thể ưu tiên kết quả phù hợp với cụm người dùng đang gõ.

### 4.2. Prefix nằm ở token cuối

Với query `wireless key`, token `wireless` là term query và token `key` là prefix query. Với query `wire keyb`, token `wire` là term query và token `keyb` là prefix query.

Vì thế, `bool_prefix` phù hợp với kiểu input mà token cuối còn đang được gõ. Nếu muốn mọi token đều được tìm như prefix, cần một chiến lược khác; không nên cho rằng `bool_prefix` biến tất cả token thành prefix.

## 5. match_bool_prefix và multi_match bool_prefix

Hai query liên quan nhưng dùng trong phạm vi khác nhau.

### 5.1. `match_bool_prefix` trên một field

Khi chỉ cần tìm trong một field:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "match_bool_prefix": {
      "title": {
        "query": "wireless key"
      }
    }
  }
}
```

Query này phân tích input bằng search analyzer của field và tạo Boolean query với prefix ở token cuối.

### 5.2. `multi_match` với type `bool_prefix`

Khi muốn phối hợp field gốc và shingle fields:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Đây là mẫu thường dùng với `search_as_you_type`. Mỗi field được truy vấn bằng logic bool-prefix tương ứng; điểm từ các field được kết hợp để xếp hạng.

### 5.3. Chọn đúng query

| Nhu cầu | Query phù hợp |
|---|---|
| Prefix-aware trên một field | `match_bool_prefix` |
| Prefix-aware trên root và shingle subfields | `multi_match` với `type: bool_prefix` |
| Cụm từ đúng thứ tự và token cuối là prefix | `match_phrase_prefix` |
| Tìm kiếm văn bản hoàn chỉnh, không cần prefix | `match` hoặc `multi_match` thông thường |
| Gợi ý theo danh sách phrase đã chuẩn bị, có trọng số/context riêng | Completion suggester |

## 6. Operator và minimum_should_match

`bool_prefix` xây dựng Boolean query từ các token sau khi phân tích. Cần quyết định các token trước token cuối có bắt buộc cùng xuất hiện hay không.

### 6.1. Operator mặc định OR

Nếu không khai báo, operator mặc định là OR. Với input có nhiều token, document có thể match một phần các term theo Boolean semantics. Điều này hữu ích khi muốn mở rộng kết quả, nhưng có thể làm gợi ý quá rộng khi người dùng đã nhập nhiều từ.

### 6.2. Dùng operator AND

Nếu muốn tất cả token phải khớp, đặt:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "operator": "and",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Trong trường hợp này, các term trước token cuối đều phải khớp và prefix của token cuối cũng phải khớp theo logic query.

### 6.3. Dùng minimum_should_match

`minimum_should_match` cho phép đặt tỷ lệ hoặc số lượng clause cần khớp trong Boolean query. Ví dụ:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless mechanical key",
      "type": "bool_prefix",
      "operator": "or",
      "minimum_should_match": "2",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Giá trị `"2"` là ví dụ minh họa. Chọn ngưỡng theo số token, UX và dữ liệu thực tế. Khi dùng nhiều field, hãy kiểm tra kết quả để bảo đảm ngưỡng đáp ứng đúng ý nghĩa sản phẩm; không nên chọn ngưỡng chỉ dựa vào một query ngắn.

## 7. Boost shingle fields để ưu tiên cụm từ liền kề

Một mục tiêu thường gặp là ưu tiên kết quả có các từ đứng gần nhau và theo đúng thứ tự người dùng nhập.

Có thể tăng trọng số cho shingle fields:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title^3",
        "title._2gram^2",
        "title._3gram"
      ]
    }
  }
}
```

Field gốc vẫn đóng góp score; `_2gram` có thể được boost để cụm hai từ liền kề có trọng số cao hơn; `_3gram` bổ sung tín hiệu cho cụm dài hơn. Các hệ số 3 và 2 chỉ là điểm khởi đầu cho thử nghiệm, không phải cấu hình chuẩn cho mọi index.

### 7.1. Boost không thay thế query semantics

Boost chỉ thay đổi điểm của các document đã match. Nó không biến một query OR thành AND, không làm token cuối thành một kiểu khác và không bảo đảm một document cụ thể luôn đứng đầu.

Nếu cần mọi token phải xuất hiện, cấu hình operator/minimum_should_match trước, sau đó mới tuning boost.

### 7.2. Dùng Explain để xem đóng góp

Khi kết quả không như mong muốn, gọi Explain API cho một document:

```http
GET /catalog-suggest-lab/_explain/p-001
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title^3",
        "title._2gram^2",
        "title._3gram"
      ]
    }
  }
}
```

Đọc các nhánh explanation để hiểu field nào đóng góp score. Score là tín hiệu xếp hạng tương đối trong ngữ cảnh query/index, không phải xác suất kết quả đúng.

## 8. Bool-prefix không đồng nghĩa phrase-prefix

Hai loại query có semantics khác nhau.

### 8.1. Bool-prefix cho phép term xuất hiện không theo thứ tự

Với query `wireless key`, bool-prefix có thể tìm document có các term cần thiết ở vị trí khác nhau. Shingle fields giúp tăng điểm cho các cụm liền kề, nhưng bản thân bool-prefix không phải điều kiện phrase nghiêm ngặt.

| Title | Ý nghĩa |
|---|---|
| `Wireless keyboard compact` | Có các term đúng thứ tự |
| `Keyboard for wireless setup` | Có term nhưng thứ tự khác |
| `Wireless mouse` | Chỉ có một phần term |

Kết quả thực tế phụ thuộc operator, analyzer và score.

### 8.2. Phrase-prefix yêu cầu thứ tự

Nếu yêu cầu các từ phải theo đúng thứ tự, dùng `match_phrase_prefix`:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "wireless key",
        "max_expansions": 50
      }
    }
  }
}
```

Query này tìm phrase theo thứ tự và cho phép token cuối là prefix. `max_expansions` giới hạn số term mở rộng cho prefix cuối; tăng giá trị có thể tăng chi phí.

### 8.3. Chọn theo trải nghiệm

- Dùng bool-prefix khi người dùng có thể nhập từ theo thứ tự linh hoạt.
- Dùng phrase-prefix khi thứ tự từ là quan trọng, ví dụ tên riêng hoặc cụm tiêu đề.
- Có thể kết hợp nhiều nhánh trong bool query, boost phrase-prefix cao hơn và giữ bool-prefix làm nhánh mở rộng.

## 9. Analyzer và tokenization

Search-as-you-type phụ thuộc analyzer ở cả lúc index và lúc search. Nếu analyzer biến đổi từ theo cách không phù hợp, prefix cuối có thể không khớp như mong muốn.

### 9.1. Kiểm tra token với _analyze

Kiểm tra field gốc:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title",
  "text": "Wireless Mechanical Keyboard"
}
```

Kiểm tra shingle subfield:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title._2gram",
  "text": "Wireless Mechanical Keyboard"
}
```

Và:

```http
POST /catalog-suggest-lab/_analyze
{
  "field": "title._3gram",
  "text": "Wireless Mechanical Keyboard"
}
```

Quan sát token output và vị trí token. Shingle filter tạo token ghép từ các token liền kề; token đầu vào vẫn được xử lý theo analyzer của field.

### 9.2. Search analyzer

Mapping có thể cấu hình analyzer và search analyzer. Search analyzer phải tạo token tương thích với token đã index.

Trước khi dùng stemming, synonym hoặc stop-word filters:

- Kiểm tra token của nội dung index.
- Kiểm tra token của query đang gõ.
- Kiểm tra từ ngắn hoặc token cuối có bị loại bỏ không.
- Kiểm tra synonym graph có làm thay đổi cấu trúc phrase/prefix không.

Autocomplete thường cần cân nhắc kỹ stop words. Nếu analyzer loại token cuối, query có thể không còn prefix như người dùng kỳ vọng.

### 9.3. Ngôn ngữ tiếng Việt

Với dữ liệu tiếng Việt, cần thử nghiệm analyzer phù hợp với cách tách từ và dấu tiếng Việt. Không mặc định một token tương đương một từ theo khoảng trắng trong mọi trường hợp. Có thể dùng analyzer phù hợp hoặc một field autocomplete riêng được chuẩn hóa theo yêu cầu tìm kiếm.

Giữ một field search-as-you-type riêng nếu chiến lược analyzer cho gợi ý khác với field full-text chính. Kiểm tra query có dấu/không dấu và cách chuẩn hóa trước khi quyết định dùng asciifolding hoặc bộ lọc tùy chỉnh.

## 10. Search-as-you-type và các chiến lược autocomplete khác

Không phải mọi hệ thống gợi ý đều nên dùng cùng một kỹ thuật.

| Chiến lược | Cách hoạt động | Phù hợp khi | Đánh đổi |
|---|---|---|---|
| `search_as_you_type` | Root text + shingle fields + prefix subfield | Tìm kiếm nhiều từ, prefix ở token cuối, cần relevance theo nội dung | Tăng dung lượng index và số field được query |
| Edge n-gram | Index nhiều tiền tố của từng token qua analyzer | Cần kiểm soát độ dài prefix, analyzer hoặc quy tắc token riêng | Tăng số term, phải tự thiết kế min/max gram và query analyzer |
| Completion suggester | Dùng cấu trúc completion chuyên dụng để trả phrase gợi ý | Gợi ý tên/phrase đã chuẩn bị, cần độ trễ thấp và trọng số/context | Cần quản lý input suggestion; không thay thế full-text search tổng quát |
| Prefix query trên keyword | Tìm prefix trên một giá trị keyword | Mã, SKU hoặc tên ngắn có semantics prefix đơn giản | Có thể kém phù hợp với nội dung nhiều token; cần chú ý hiệu năng |
| Wildcard query | Pattern matching có wildcard | Trường hợp pattern đặc biệt, nhu cầu tìm kiếm cụ thể | Wildcard bắt đầu bằng `*` có thể tốn kém; không phải lựa chọn mặc định cho autocomplete |

### 10.1. Khi nào chọn search_as_you_type?

Chọn khi dữ liệu là title/name hoặc nội dung ngắn nhiều từ, người dùng gõ dần từ khóa và token cuối chưa hoàn chỉnh, cần kết hợp full-text relevance với prefix matching và muốn Elasticsearch tạo sẵn các shingle/prefix subfields.

### 10.2. Khi nào chọn completion suggester?

Completion suggester phù hợp với danh sách gợi ý đã được chuẩn bị, ví dụ tên sản phẩm phổ biến, tên địa điểm hoặc cụm tìm kiếm được biên tập. Nó có thể hỗ trợ weight và context, nhưng dữ liệu gợi ý cần được nạp và cập nhật theo mô hình riêng.

Nếu yêu cầu là tìm document bất kỳ trong catalog theo nội dung, search-as-you-type thường tự nhiên hơn.

### 10.3. Khi nào dùng edge n-gram?

Dùng edge n-gram khi cần kiểm soát chính xác prefix length, cách token hóa hoặc muốn áp dụng chiến lược autocomplete tùy biến. Phải thiết kế index analyzer tạo n-gram và search analyzer chỉ phân tích token bình thường; nếu dùng cùng n-gram analyzer ở cả hai phía, query có thể bị mở rộng không mong muốn.

## 11. Thiết kế API cho ô tìm kiếm

Một endpoint gợi ý có thể nhận:

```http
GET /api/catalog/suggest?q=wireless%20key&limit=8
```

Backend thực hiện:

1. Chuẩn hóa và validate query.
2. Lấy tenant/authorization scope từ security context.
3. Kiểm tra độ dài tối thiểu và giới hạn query.
4. Chạy multi_match bool_prefix.
5. Áp dụng filter availability/category nếu sản phẩm yêu cầu.
6. Trả về danh sách gọn gồm id, title, category, brand và URL điều hướng.

Ví dụ REST request:

```http
GET /catalog-suggest-lab/_search
{
  "size": 8,
  "_source": [
    "product_id",
    "title",
    "category",
    "brand",
    "price"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless key",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

Tenant filter phải được áp dụng ở server, lấy từ danh tính đã xác thực. Không để người dùng truyền tenant tùy ý để truy cập dữ liệu khác.

### 11.1. Giới hạn kết quả

Autocomplete thường chỉ cần một số ít kết quả đầu:

- Đặt Search `size` nhỏ, ví dụ 5–10.
- Chỉ trả các field cần hiển thị bằng `_source`.
- Không trả toàn bộ description hoặc payload lớn nếu dropdown chỉ hiển thị title.
- Có thể thêm tie-breaker ổn định như product_id khi dùng sort phù hợp; cần cân nhắc vì sort theo field có thể thay đổi thứ tự relevance.

### 11.2. Minimum query length

Query một ký tự có thể tạo nhiều kết quả và gây tải lớn. Ứng dụng có thể yêu cầu tối thiểu 2 hoặc 3 ký tự tùy ngôn ngữ, dữ liệu và UX. Đây là quyết định sản phẩm; cần đo thay vì coi một ngưỡng là đúng cho mọi trường hợp.

## 12. Debounce, cancellation và request race

Nếu frontend gửi request cho mọi phím bấm, một người dùng nhập 10 ký tự có thể tạo nhiều request liên tiếp. Điều này tăng tải và khiến response đến sai thứ tự.

Một luồng phù hợp:

```text
Người dùng nhập ký tự
        |
        v
   Cập nhật input
        |
        v
   Debounce ngắn
        |
        v
  Gửi request mới
        |
        v
  Nhận response
        |
        v
Kiểm tra request còn mới?
     /       \
   Có         Không
   |            |
   v            v
Render list   Bỏ response cũ
```

Frontend nên debounce input trong một khoảng ngắn theo UX, hủy request trước nếu client/network stack hỗ trợ cancellation, gắn request sequence để bỏ response cũ đến muộn, xóa dropdown khi input rỗng, xử lý loading/empty/error states và hỗ trợ keyboard navigation cùng ARIA semantics.

## 13. Tối ưu relevance và chất lượng gợi ý

Search-as-you-type tạo được kết quả, nhưng thứ tự có hợp ý người dùng hay không cần được đánh giá.

### 13.1. Field boost

Nếu title quan trọng hơn description, tăng boost cho title. Với search-as-you-type, ưu tiên root và shingle fields theo mục tiêu:

```json
{
  "multi_match": {
    "query": "wireless key",
    "type": "bool_prefix",
    "fields": [
      "title^4",
      "title._2gram^3",
      "title._3gram^2"
    ]
  }
}
```

Các giá trị chỉ là ví dụ. Tuning bằng dữ liệu query thực tế, không chọn boost chỉ theo cảm giác.

### 13.2. Kết hợp exact phrase boost

Có thể thêm nhánh phrase-prefix để tăng ưu tiên kết quả theo đúng thứ tự:

```http
GET /catalog-suggest-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "multi_match": {
            "query": "wireless key",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        },
        {
          "match_phrase_prefix": {
            "title": {
              "query": "wireless key",
              "boost": 3
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Nhánh bool-prefix mở rộng khả năng match; phrase-prefix tạo thêm tín hiệu cho cụm đúng thứ tự. Cần kiểm tra score để tránh phrase boost lấn át các kết quả phù hợp khác.

### 13.3. Dùng Explain và query set

Khi kết quả không hợp lý:

1. Lưu query input và document IDs.
2. Chạy Explain với query thực tế.
3. Kiểm tra token bằng `_analyze`.
4. Xác nhận mapping và các subfield được tạo.
5. Điều chỉnh operator, minimum_should_match hoặc boost.
6. Đánh giá trên tập query có expected results.

Đo các metric như precision@k, recall@k, MRR hoặc NDCG khi có relevance labels. Đồng thời đo latency p50/p95 và tỷ lệ request rỗng để cân bằng chất lượng với trải nghiệm.

## 14. Chi phí index và giới hạn vận hành

`search_as_you_type` tạo nhiều subfield và nhiều term hơn một field text thông thường. Khi thêm field này vào nhiều thuộc tính, dung lượng index và chi phí indexing tăng.

### 14.1. Giới hạn field cần autocomplete

- Chỉ dùng cho title/name hoặc field thực sự cần tìm khi đang nhập.
- Không mặc định chuyển mọi field text sang search_as_you_type.
- Cân nhắc field riêng cho description nếu yêu cầu rõ ràng.
- Chọn max shingle size theo độ dài query phổ biến.

### 14.2. Đo workload

Đo ít nhất:

- Indexing throughput và thời gian refresh.
- Dung lượng index trước/sau khi thêm search-as-you-type.
- Search latency p50/p95.
- CPU, heap và cache behavior.
- Số request mỗi phiên gõ và tỷ lệ query không có hit.

### 14.3. Không dùng prefix/wildcard bừa bãi

Prefix query trên keyword có thể phù hợp cho mã hoặc một token. Wildcard bắt đầu bằng dấu `*` có thể buộc hệ thống xét nhiều term và làm truy vấn tốn kém. Với nhu cầu nhiều token và token cuối đang nhập, dùng search-as-you-type cùng bool-prefix thường có cấu trúc phù hợp hơn.

## 15. Tích hợp Java API Client

Ví dụ gọi multi_match bool_prefix bằng Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSuggestService {
    private final ElasticsearchClient client;

    public ProductSuggestService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> suggest(
            String text,
            String tenantId) throws IOException {

        return client.search(s -> s
            .index("catalog-suggest-lab")
            .size(8)
            .source(src -> src.filter(f -> f
                .includes(
                    "product_id",
                    "title",
                    "category",
                    "brand",
                    "price"
                )
            ))
            .query(q -> q.bool(b -> b
                .must(m -> m.multiMatch(mm -> mm
                    .query(text)
                    .type(TextQueryType.BoolPrefix)
                    .fields(
                        "title^3",
                        "title._2gram^2",
                        "title._3gram"
                    )
                    .operator(Operator.And)
                ))
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                ))
                .filter(f -> f.term(t -> t
                    .field("available")
                    .value(true)
                ))
            )),
            Product.class
        );
    }
}
```

Đây là ví dụ typed client. Enum package, builder và source filtering có thể thay đổi theo phiên bản Java API Client; dùng dependency tương thích với server của dự án. Validate `text` và lấy `tenantId` từ security context trước khi gọi service.

## 16. Spring Data Elasticsearch

Trong Spring Boot, có thể inject `ElasticsearchClient` vào service như ví dụ trên hoặc xây query bằng abstraction `NativeQuery`/`ElasticsearchOperations`. Với tính năng search-as-you-type, Java API Client trực tiếp thường giúp biểu diễn đầy đủ các tham số multi-match, field boost và filter.

Ví dụ cấu trúc service:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class CatalogSuggestionService {
    private final ElasticsearchClient client;

    public CatalogSuggestionService(ElasticsearchClient client) {
        this.client = client;
    }

    // Validate input length and normalize the query.
    // Resolve tenant from the authenticated security context.
    // Execute multi_match with type bool_prefix.
    // Map a small set of hits to a suggestion DTO.
}
```

Controller chỉ nên nhận input cần thiết như query string và limit đã giới hạn. Service chịu trách nhiệm tạo Query DSL, áp dụng tenant filter, timeout và mapping response.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy subfield `_2gram`/`_3gram` | Field không map kiểu `search_as_you_type` hoặc max shingle size khác | Kiểm tra mapping và `max_shingle_size`. |
| Query chỉ khớp một phần từ | Operator mặc định OR | Thử `operator: and` hoặc điều chỉnh `minimum_should_match`. |
| Token cuối không được match như prefix | Analyzer biến đổi hoặc loại token cuối | Kiểm tra `_analyze` với search analyzer. |
| Query đảo thứ tự vẫn match | Bool-prefix không yêu cầu phrase order | Dùng `match_phrase_prefix` hoặc boost phrase branch. |
| Kết quả đúng nhưng thứ tự kém | Boost shingle/root fields chưa phù hợp | Dùng Explain và tuning trên query set. |
| Prefix quá ngắn tạo nhiều kết quả | Thiếu giới hạn độ dài input hoặc limit | Đặt minimum query length, size nhỏ và debounce. |
| Tiêu đề match nhưng description không match | Chỉ query search-as-you-type title | Thêm field phù hợp vào query hoặc tạo autocomplete field riêng. |
| Index tăng mạnh sau khi thêm field | Shingle và prefix subfields tạo thêm terms | Chỉ áp dụng cho field cần thiết, đo max shingle size. |
| Phrase-prefix trả quá nhiều candidate | Prefix cuối mở rộng quá rộng | Điều chỉnh `max_expansions`, query length và field scope. |
| Tiếng Việt có dấu/không dấu không đồng nhất | Analyzer chưa chuẩn hóa phù hợp | Kiểm tra token, thử analyzer/normalization riêng. |
| Response cũ ghi đè gợi ý mới | Request bất đồng bộ về sai thứ tự | Dùng cancellation hoặc request sequence. |
| Gợi ý lộ sản phẩm tenant khác | Thiếu mandatory tenant filter | Áp dụng tenant filter ở server cho mọi request. |
| Query chậm khi gõ liên tục | Gửi request cho từng phím và query quá rộng | Debounce, giới hạn size, giảm field và đo latency. |

## 18. Checklist trước khi phát hành

**Mapping**

- Field cần autocomplete có dùng `search_as_you_type`?
- Các subfield được tạo đúng?
- `max_shingle_size` có phù hợp độ dài query?
- Analyzer/index analyzer/search analyzer có tương thích?

**Query**

- Dùng `multi_match` với `type: bool_prefix` trên root và shingle fields?
- Token cuối được xử lý như prefix đúng kỳ vọng?
- OR hay AND đã được xác định?
- Có cần phrase-prefix boost?
- Field boost có được đánh giá trên query set?

**API và UX**

- Query có giới hạn độ dài và số kết quả?
- Có debounce và xử lý request race?
- Response chỉ chứa field cần thiết?
- Dropdown hỗ trợ keyboard navigation và accessibility?
- Empty/loading/error states đã rõ?

**Vận hành và bảo mật**

- Tenant filter do server áp dụng?
- Đã đo index size và indexing throughput?
- Đã đo p50/p95 search latency?
- Có giới hạn query ngắn và field scope?
- Có log/metric để theo dõi zero-result và lỗi?

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Mapping search-as-you-type

Trong `catalog-suggest-lab`:

1. Tạo field `title` kiểu `search_as_you_type`.
2. Đọc mapping và xác nhận các subfield.
3. Nạp dữ liệu mẫu.
4. Chạy `_analyze` trên root, `_2gram`, `_3gram`.
5. Ghi lại sự khác nhau giữa token gốc và shingle tokens.

### Bài tập 2 — Bool-prefix query

Thử lần lượt `wire`, `wireless`, `wireless key`, `wireless keyb` và `key wireless`.

So sánh hits và score. Giải thích vì sao token cuối được xử lý như prefix và vì sao thứ tự từ có thể ảnh hưởng scoring.

### Bài tập 3 — OR và AND

Chạy query với operator OR và AND. Ghi lại document nào biến mất khi chuyển sang AND. Chọn semantics phù hợp với UX của catalog.

### Bài tập 4 — Boost shingle

Thử field boosts khác nhau cho root, `_2gram` và `_3gram`. Dùng Explain để xác định field nào đóng góp nhiều nhất vào score của từng document.

### Bài tập 5 — Bool-prefix và phrase-prefix

So sánh `multi_match bool_prefix` với `match_phrase_prefix` trên các title có cùng term nhưng khác thứ tự. Chọn query cho một dropdown tên sản phẩm.

### Bài tập 6 — Đo chi phí

So sánh index chỉ có text title với index có search-as-you-type title. Đo dung lượng, indexing throughput và p95 search latency trên cùng dataset.

### Câu hỏi

1. `search_as_you_type` tự tạo những subfield nào?
2. `_2gram` và `_3gram` lưu thông tin gì?
3. `_index_prefix` phục vụ mục đích nào?
4. `match_bool_prefix` xử lý token cuối ra sao?
5. `multi_match bool_prefix` khác `match_bool_prefix` thế nào?
6. Vì sao nên query cả root field và shingle fields?
7. `operator: and` thay đổi semantics thế nào?
8. Bool-prefix khác phrase-prefix ở điểm nào?
9. Khi nào nên chọn completion suggester thay cho search-as-you-type?
10. Vì sao cần kiểm tra analyzer với tiếng Việt?
11. Những yếu tố nào làm index lớn hơn?
12. Làm sao tránh response cũ ghi đè gợi ý mới?

## 20. Tài liệu tham khảo chính thức

- [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): mapping, shingle subfields và index prefix.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): `bool_prefix` và tìm kiếm nhiều field.
- [Match bool prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-bool-prefix-query): cách phân tích term và prefix cuối.
- [Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix): tìm phrase có token cuối là prefix.
- [Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): gợi ý phrase bằng completion field.
- [Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): kiểm tra analyzer và token output.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): gọi Search API từ Java.

**Ghi nhớ:** `search_as_you_type` tạo root text field cùng các shingle và prefix subfields để hỗ trợ gợi ý khi người dùng đang nhập. `multi_match` với `type: bool_prefix` tìm các term đã nhập và xử lý token cuối như prefix; root field và shingle fields bổ sung tín hiệu cho relevance. Hãy chọn OR/AND theo UX, dùng phrase-prefix khi thứ tự từ bắt buộc, kiểm tra analyzer, boost bằng dữ liệu thực tế và giới hạn số field/kết quả để giữ latency thấp.
