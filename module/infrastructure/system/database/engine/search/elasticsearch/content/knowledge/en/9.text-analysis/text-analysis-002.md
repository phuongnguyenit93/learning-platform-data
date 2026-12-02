# Phân tích lúc lập chỉ mục và lúc tìm kiếm trong Elasticsearch

Khi người dùng nhập từ khóa **“laptop”**, ứng dụng mong muốn tìm cả sản phẩm có tiêu đề **“Notebook dành cho sinh viên”**. Ngược lại, với mã SKU `LT-001`, ứng dụng thường cần đối sánh chính xác và không muốn từ khóa bị tách hoặc mở rộng. Sự khác nhau nằm ở **cách Elasticsearch phân tích văn bản** (*text analysis*) và **thời điểm phân tích**.

Trong Elasticsearch, phân tích văn bản chủ yếu diễn ra ở hai thời điểm: **index time** (khi document được lập chỉ mục) và **search time** (khi người dùng gửi truy vấn). Một hệ thống tìm kiếm chính xác và có chất lượng cần chủ động thiết kế hai quá trình này, thay vì mặc định dữ liệu gốc và câu truy vấn sẽ được so sánh nguyên chuỗi.

Bài thuộc chương **Phân tích văn bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi module bao gồm lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Nội dung dưới đây tập trung vào **phân tích lúc lập chỉ mục và lúc tìm kiếm**, rồi liên hệ với mapping, relevance, cập nhật cấu hình và ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả đường đi của văn bản từ JSON đến token trong inverted index, và từ query đến các token dùng để tra cứu.
2. Phân biệt **character filter**, **tokenizer**, **token filter** và **analyzer**.
3. Giải thích ý nghĩa của `analyzer`, `search_analyzer`, `search_quote_analyzer` trong mapping kiểu `text`.
4. Quan sát token, vị trí (*position*), độ lệch ký tự (*offset*) bằng `_analyze` và kiểm tra term của document bằng `_termvectors`.
5. Phân biệt `match`/`match_phrase` với `term` trên `text` và cách dùng `keyword`/`normalizer` cho định danh.
6. Cấu hình từ đồng nghĩa **ở search time** bằng `synonym_graph`; hiểu lợi ích và giới hạn của từ đồng nghĩa ở index time.
7. Nhận diện các vấn đề với tiếng Việt, dấu, stopword, phrase query, zero-token query và thứ tự các bước phân tích.
8. Chọn chiến lược thay đổi analyzer, thử nghiệm và reindex có kiểm soát khi index đang phục vụ ứng dụng.

## 2. Vì sao không thể chỉ so sánh văn bản gốc?

Document:

```json
{
  "title": "Notebook dành cho sinh viên",
  "description": "Máy tính xách tay gọn nhẹ",
  "sku": "LT-001"
}
```

Và truy vấn của người dùng:

```text
laptop
```

Nếu so sánh chuỗi ký tự nguyên vẹn, truy vấn không khớp tiêu đề. Nếu chỉ chuyển sang chữ thường, kết quả vẫn không thay đổi. Hệ thống cần xác định các quy tắc phân tích phù hợp: tách từ, chuẩn hóa, mở rộng từ đồng nghĩa, xử lý dấu, có hay không loại bỏ từ thường gặp.

Không phải trường nào cũng nên làm như nhau:

| Trường | Kiểu dữ liệu điển hình | Ý định |
|---|---|---|
| `title` | `text` | Tìm theo từ/cụm từ, tính mức độ liên quan |
| `description` | `text` | Tìm nội dung tự nhiên |
| `sku` | `keyword` | Khớp nguyên mã sản phẩm |
| `category` | `keyword` | Lọc theo nhãn có kiểm soát |
| `price_vnd` | `long` | Lọc/sắp xếp theo số |
| `created_at` | `date` | Lọc theo thời gian |

**Text analysis là cơ chế cho trường văn bản phục vụ tìm kiếm**, không phải lý do để chuyển mọi dữ liệu sang `text`. Với mã định danh, ngày, giá hoặc tọa độ, việc tách từ thường không phù hợp.

## 3. Cấu tạo analyzer: ba giai đoạn cơ bản

Một custom analyzer có thể gồm:

1. **Character filters:** xử lý chuỗi ký tự đầu vào *trước* khi tách token, ví dụ thay thế mẫu ký tự hoặc bỏ markup HTML khi có cấu hình thích hợp.
2. **Tokenizer:** phân tách chuỗi thành token, gắn thông tin vị trí và offset; ví dụ `standard` tokenizer.
3. **Token filters:** biến đổi, bổ sung hoặc loại bỏ token *sau* khi tách, chẳng hạn `lowercase`, `asciifolding`, `stop`, `stemmer` và `synonym_graph`.

```text
               INPUT
       "Notebook Cho Sinh Viên"
                  |
                  v
           Character filter
      (nếu có, chạy theo thứ tự)
                  |
                  v
             Tokenizer
     ["Notebook","Cho","Sinh","Viên"]
                  |
                  v
          Token filter: lowercase
     ["notebook","cho","sinh","viên"]
                  |
                  v
          Token filter bổ sung
     (ví dụ mở rộng từ đồng nghĩa)
                  |
                  v
           OUTPUT TOKENS
```

Không phải mọi analyzer đều có đầy đủ ba loại thành phần: char filter và token filter có thể không được khai báo; tokenizer là thành phần bắt buộc của custom analyzer. Elasticsearch cũng có các analyzer dựng sẵn như `standard` hoặc `whitespace`.

### 3.1. Token không chỉ là một chuỗi

Trong kết quả phân tích, mỗi token có thể đi kèm:

- **token:** chuỗi đã được phân tích, ví dụ `notebook`.
- **position:** vị trí trong chuỗi token; quan trọng khi tìm theo cụm từ.
- **start_offset / end_offset:** vị trí ký tự trong văn bản đầu vào; hữu ích cho một số cơ chế highlight và phân tích.
- **type:** phân loại token phụ thuộc tokenizer/filter.
- **position length:** khi token graph biểu diễn cụm nhiều token, chiều dài vị trí giúp mô tả các đường đi trong graph.

Hai analyzer có thể tạo cùng tập **chuỗi token** nhưng tạo **vị trí** khác nhau, dẫn tới khác biệt khi chạy phrase query. Vì vậy, khi thử analyzer chỉ nhìn danh sách từ là chưa đủ.

### 3.2. Inverted index nhận gì?

Với trường `title` kiểu `text`, các token từ index analyzer được ghi vào cấu trúc tìm kiếm của Lucene. Mô hình đơn giản:

```text
Document 1: "Notebook dành cho sinh viên"
      |
      v
Index analyzer (standard tokenizer + lowercase)
      |
      +--> notebook --> doc 1
      +--> dành     --> doc 1
      +--> cho      --> doc 1
      +--> sinh     --> doc 1
      +--> viên     --> doc 1

Inverted index:
  term       -> postings (doc IDs và có thể positions/frequencies)
  notebook   -> [doc 1]
  sinh       -> [doc 1]
  viên       -> [doc 1]
```

Khi tìm kiếm, query analyzer tạo token dùng để tra vào inverted index. Elasticsearch không nhất thiết đọc toàn bộ `_source` để so sánh từng chuỗi ký tự ở mỗi lượt tìm kiếm.

## 4. Hai thời điểm phân tích: index time và search time

### 4.1. Phân tích tại index time

Khi nhận một document chứa trường `text`, Elasticsearch dùng **index analyzer** của trường để biến đầu vào thành token được lưu trong chỉ mục.

```text
PUT /products/_doc/1
             |
             v
  title: "Notebook Cho Sinh Viên"
             |
             v
     INDEX ANALYZER
        tokenizer
       + filters
             |
             v
    notebook / cho / sinh / viên ...
             |
             v
  Lucene postings và vị trí token
```

Đây là **quá trình ghi**. Nếu đã lập chỉ mục term theo một cách, thay đổi cấu hình tìm kiếm sau đó không tự biến các term đã lưu thành cách viết khác.

### 4.2. Phân tích tại search time

Khi người dùng gọi truy vấn full-text như `match`, Elasticsearch dùng **search analyzer** của trường (hoặc analyzer được chỉ định phù hợp trong query) để tạo các token truy vấn.

```text
GET /products/_search
 query: match title = "laptop"
             |
             v
     SEARCH ANALYZER
        tokenizer
       + filters
       + synonyms?
             |
             v
       laptop / notebook
             |
             v
       Tra inverted index
             |
             v
     Tập document phù hợp
             |
             v
     Tính _score và trả hits
```

Search analyzer có thể khác index analyzer. Ví dụ, ta lưu term `notebook` ở index time và **chỉ mở rộng “laptop” thành “laptop hoặc notebook” khi tìm**, giúp tìm tài liệu cũ bằng từ đồng nghĩa mới mà chưa cần lập chỉ mục lại toàn bộ dữ liệu.

### 4.3. So sánh trực tiếp

| Khía cạnh | Index time | Search time |
|---|---|---|
| Khi nào chạy | Khi thêm/thay đổi document và lập chỉ mục lại | Khi thực thi full-text query |
| Đầu vào | Giá trị trường trong document | Văn bản người dùng gửi trong query |
| Đầu ra chính | Token được đưa vào cấu trúc tìm kiếm | Token/graph query dùng tra cấu trúc tìm kiếm |
| Cấu hình chính | `analyzer` | `search_analyzer`, hoặc analyzer query khi được hỗ trợ |
| Chi phí | Phát sinh khi ghi/reindex | Phát sinh theo lượt tìm |
| Đổi cấu hình có ảnh hưởng tài liệu cũ? | Muốn thay term đã index thường cần reindex | Có thể đổi cách phân tích query mà không viết lại postings, tùy cách cấu hình |
| Từ đồng nghĩa | Có thể làm tăng term được ghi và cần reindex khi thay quy tắc | Có thể mở rộng query linh hoạt; cần kiểm soát scoring và graph |

**Hai bên phải tương thích về token được sinh.** Nếu index lưu `notebook` nhưng query chỉ sinh `laptop` thì dù hai từ gần nghĩa, postings vẫn không khớp. Ngược lại, index và search analyzer không bắt buộc giống hệt nhau: search-time synonyms là một trường hợp thiết kế khác biệt có chủ đích.

## 5. Cấu hình mapping cho hai analyzer riêng

Ta xây dựng một index thực hành `text_analysis_demo`:

- Index analyzer chỉ tách token và chuyển về chữ thường.
- Search analyzer làm tương tự, sau đó dùng `synonym_graph` để mở rộng `laptop` và `notebook`.
- Search quote analyzer giữ cách phân tích cơ bản cho chuỗi được đặt trong dấu nháy kép của `query_string`.
- Mã SKU vẫn là `keyword` để tra đúng mã.

### 5.1. Tạo index

```http
PUT /text_analysis_demo
{
  "settings": {
    "analysis": {
      "filter": {
        "laptop_equivalence": {
          "type": "synonym_graph",
          "synonyms": [
            "laptop, notebook"
          ]
        }
      },
      "analyzer": {
        "catalog_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "laptop_equivalence"]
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
        "search_quote_analyzer": "catalog_index",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search"
      },
      "sku": {
        "type": "keyword"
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

Đây là ví dụ trong Elasticsearch hỗ trợ `synonym_graph` và khai báo analyzer tùy chỉnh. Trong bài, quy tắc chỉ có một cặp từ một token nên dễ quan sát. Với tập từ đồng nghĩa lớn, một hệ thống thực tế có thể dùng cơ chế quản lý synonym set phù hợp phiên bản và triển khai.

**Vai trò của ba thuộc tính:**

| Thuộc tính | Sử dụng |
|---|---|
| `analyzer` | Chỉ định analyzer dùng **khi lập chỉ mục** trường `text`, đồng thời là mặc định cho search nếu không cấu hình override. |
| `search_analyzer` | Override analyzer dùng cho **truy vấn toàn văn** trên trường đó. |
| `search_quote_analyzer` | Override riêng cho **văn bản trích dẫn** ở các truy vấn có ngữ nghĩa quote, đặc biệt `query_string` với dấu nháy kép. |

`search_quote_analyzer` không nên được hiểu là “mọi truy vấn `match_phrase` luôn chạy một analyzer khác”: mỗi loại truy vấn có cách dùng analyzer và ngữ nghĩa riêng. Trong thực hành dưới đây, ta dùng `query_string` để quan sát rõ sự khác biệt.

### 5.2. Index ba document

```http
PUT /text_analysis_demo/_doc/1
{
  "title": "Notebook dành cho sinh viên",
  "description": "Máy tính xách tay nhỏ gọn",
  "sku": "LT-001",
  "category": "may-tinh",
  "price_vnd": 13900000
}

PUT /text_analysis_demo/_doc/2
{
  "title": "Laptop gaming mạnh mẽ",
  "description": "Máy tính chơi game với màn hình lớn",
  "sku": "LT-002",
  "category": "may-tinh",
  "price_vnd": 24900000
}

PUT /text_analysis_demo/_doc/3
{
  "title": "Tai nghe không dây",
  "description": "Phụ kiện âm thanh di động",
  "sku": "AUDIO-001",
  "category": "phu-kien",
  "price_vnd": 790000
}

POST /text_analysis_demo/_refresh
```

`_refresh` cuối cùng chỉ phục vụ việc nhìn thấy document ngay trong bài thực hành. Elasticsearch có cơ chế tìm kiếm gần thời gian thực (*near real-time*); trên hệ thống nhiều ghi, không nên tự động refresh sau từng document vì có chi phí về segment và searcher.

## 6. Kiểm chứng bằng Analyze API

Không cần đoán analyzer đã làm gì. API `_analyze` cho phép quan sát token và các thông tin như vị trí/offset.

### 6.1. Quan sát index analyzer

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "Notebook Cho Sinh Viên"
}
```

Với analyzer mẫu, các token kỳ vọng là:

```text
notebook
cho
sinh
viên
```

Ví dụ minh họa này dùng `standard` tokenizer và `lowercase` filter, vì vậy chữ hoa ở đầu các từ được đưa về chữ thường. Vị trí và offset cần đọc trực tiếp trong response nếu dùng để phân tích phrase query hoặc highlighting.

Có thể dùng `field` để yêu cầu index analyzer đang gắn trên một trường:

```http
POST /text_analysis_demo/_analyze
{
  "field": "title",
  "text": "Notebook Cho Sinh Viên"
}
```

Đây là cách kiểm tra cấu hình phân tích gắn với `title` ở index time. Nếu cung cấp trực tiếp một analyzer cụ thể, hãy kiểm tra đúng nó thay vì suy ra từ tên field.

### 6.2. Quan sát search analyzer

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_search",
  "text": "laptop"
}
```

Với quy tắc `"laptop, notebook"`, output dự kiến chứa các đường biểu diễn của hai từ tương đương, bao gồm `laptop` và `notebook`. Chúng có thể cùng vị trí logic; chi tiết thứ tự token, thuộc tính type/position length phụ thuộc bộ lọc và phiên bản. Mục tiêu là **quan sát sự mở rộng ở search time**, không dựa vào một đoạn output được hard-code.

Đối chiếu với:

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "laptop"
}
```

Index analyzer không có synonym filter, nên chỉ tạo `laptop`. Nếu muốn kiểm tra `notebook`, chạy cùng hai analyzer trên văn bản `"notebook"`.

### 6.3. Quan sát term đã index bằng Term Vectors API

```http
GET /text_analysis_demo/_termvectors/1
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": false,
  "field_statistics": false
}
```

Response có thể cho thấy những term như `notebook`, `dành`, `cho`, `sinh`, `viên` được liên kết với document 1. Mặc định, term vectors **có thể được tính lại khi được yêu cầu** nếu field không lưu sẵn term vectors; không đồng nghĩa mapping đã bật lưu `term_vector` trên đĩa.

Đây là điểm quan sát hữu ích: document 1 không cần có term `laptop` trong inverted index để được match query `laptop` **nếu query time tạo thêm nhánh `notebook`**.

## 7. Thực hành: truy vấn giống nhau nhưng phân tích khác nhau

### 7.1. `match` dùng search analyzer của trường

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Do `title.search_analyzer = catalog_search` và có synonym_graph, truy vấn `laptop` có thể khớp:

- Document 2, vì `title` chứa term `laptop`.
- Document 1, vì `title` chứa term `notebook` được search analyzer mở rộng từ `laptop`.

Document 3 không có hai term đó nên không được đưa vào kết quả theo truy vấn minh họa.

**Không suy luận thứ tự hoặc điểm `_score` cố định**: relevance còn phụ thuộc BM25, thống kê term, cách viết synonym query, số document, boost và phiên bản. Việc mở rộng query thay đổi tập ứng viên và có thể thay đổi thứ hạng; phải đánh giá bằng bộ test nghiệp vụ.

### 7.2. `term` không phân tích văn bản truy vấn như `match`

```http
GET /text_analysis_demo/_search
{
  "query": {
    "term": {
      "title": "laptop"
    }
  }
}
```

Với index analyzer mẫu đã lưu token `laptop` cho document 2 và `notebook` cho document 1, truy vấn `term` này chỉ khớp document 2. `term` tìm theo term đầu vào thay vì đi qua search analyzer để mở rộng synonym.

Nếu đổi truy vấn thành `"Laptop"` với chữ hoa, nó có thể không khớp do token trong inverted index đã lowercase. Đây là lý do thông thường không nên dùng `term` để tìm câu/từ tự nhiên trên trường `text`, dù đôi khi nó phù hợp cho một kiểm tra term kỹ thuật có chủ đích.

### 7.3. Truy vấn quoted phrase với `query_string`

```http
GET /text_analysis_demo/_search
{
  "query": {
    "query_string": {
      "default_field": "title",
      "query": "\"laptop\""
    }
  }
}
```

Đoạn này đưa chữ `laptop` vào **dấu nháy kép của ngôn ngữ truy vấn `query_string`**. Khi `search_quote_analyzer = catalog_index` được dùng cho phần quoted text, từ đồng nghĩa không mở rộng; truy vấn quoted `"laptop"` dự kiến khớp document 2, không khớp document 1 thông qua synonym.

Đối chiếu với:

```http
GET /text_analysis_demo/_search
{
  "query": {
    "query_string": {
      "default_field": "title",
      "query": "laptop"
    }
  }
}
```

Ở truy vấn không quote, search analyzer áp dụng quy tắc synonym, nên có thể trả cả hai document. Ví dụ cho thấy sự khác biệt giữa **ngữ nghĩa quote** và **mở rộng query**; nó không chứng minh rằng mọi nơi có dấu nháy đều tự động bỏ synonym.

**Cẩn thận:** `query_string` có cú pháp riêng, gồm ký tự điều khiển và toán tử. Với đầu vào tự do của người dùng, thường ưu tiên `match`/`multi_match` hoặc một cấu trúc query được ứng dụng xây dựng, thay vì ghép chuỗi đầu vào chưa được xử lý vào biểu thức `query_string`.

### 7.4. `match_phrase` dùng vị trí token

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match_phrase": {
      "description": "máy tính"
    }
  }
}
```

Cả hai mô tả document 1 và 2 đều có cụm `máy tính`. Với analyzer mẫu, các token liên tiếp của cụm này có vị trí phù hợp nên `match_phrase` có thể khớp.

`match_phrase` là đối sánh **vị trí token sau phân tích**, không phải phép so sánh toàn bộ chuỗi ký tự hoặc byte. Khi thay đổi tokenizer, stop filter, synonym_graph hoặc tham số `slop`, ý nghĩa và tập kết quả phrase query có thể thay đổi. Với trường yêu cầu khớp nguyên giá trị, cân nhắc `keyword`/multi-field.

### 7.5. `operator`, `minimum_should_match` và zero terms

Một truy vấn `match` với nhiều token thường dùng ngữ nghĩa OR mặc định, ví dụ:

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match": {
      "title": {
        "query": "notebook sinh viên",
        "operator": "and"
      }
    }
  }
}
```

`operator: "and"` yêu cầu các thành phần truy vấn phù hợp sau quá trình phân tích; `minimum_should_match` cho phép cấu hình ngưỡng với những kiểu query tương thích. Khi có synonym graph, biểu thức cuối cùng có thể gồm nhiều nhánh đồng nghĩa, vì vậy cách hiểu “AND từng từ thô trong input” không đủ.

Nếu analyzer loại bỏ tất cả token (ví dụ do stopword), `match` mặc định có thể không trả tài liệu nào. Tùy nghiệp vụ có thể cấu hình `zero_terms_query`, nhưng **`zero_terms_query: "all"` có thể biến truy vấn thành match-all**, rất dễ gây bất ngờ và tốn tài nguyên nếu dùng tùy tiện.

## 8. Synonyms ở index time và search time

Từ đồng nghĩa là ví dụ rõ nhất cho việc index analyzer và search analyzer khác nhau.

### 8.1. Index-time synonyms

Nếu mở rộng từ đồng nghĩa **khi lập chỉ mục**, document có `notebook` có thể sinh cả `notebook` lẫn `laptop` để ghi vào inverted index, tùy cấu hình filter và kiểu synonym.

Ưu điểm:

- Query time có thể đơn giản hơn cho một số loại từ đồng nghĩa.
- Có thể phù hợp nếu quy tắc ổn định và muốn tính toán một phần mở rộng khi ingest.

Nhược điểm:

- Khi thêm hoặc sửa cặp từ đồng nghĩa, **term cũ không tự thay đổi**; phải reindex dữ liệu bị ảnh hưởng.
- Tăng số term/postings lưu trữ và có thể thay đổi tín hiệu scoring.
- Đồng nghĩa nhiều từ dễ làm phức tạp positions/graph ở index time.

### 8.2. Search-time synonyms

Nếu mở rộng từ đồng nghĩa **khi tìm kiếm**, dữ liệu được index với token gốc; query được mở rộng để truy cập nhiều cách gọi tương đương.

Ưu điểm:

- Không nhất thiết cần reindex document khi điều chỉnh cách viết truy vấn hoặc từ đồng nghĩa, nếu cơ chế cập nhật analyzer/search synonym được cấu hình và triển khai phù hợp.
- Có thể tách các quy tắc phục vụ từng chức năng tìm kiếm hoặc từng nhóm người dùng.
- `synonym_graph` hỗ trợ biểu diễn đồng nghĩa nhiều token ở search time tốt hơn bộ lọc đồng nghĩa không nhận thức graph.

Nhược điểm:

- Query có thể mở rộng thành nhiều nhánh, tốn tài nguyên, làm tăng recall nhưng cũng có thể giảm precision.
- Một đồng nghĩa quá rộng như “điện thoại = thiết bị” có thể đưa vào nhiều kết quả không mong muốn.
- Cần kiểm thử scoring và các kiểu query: match, phrase, query_string, autocomplete.

### 8.3. Vì sao `synonym_graph` thường đặt ở search analyzer?

Đồng nghĩa có thể là cụm nhiều từ, chẳng hạn trong ngữ cảnh một ứng dụng bán hàng:

```text
fast charger <=> quick charger
```

Hai cụm gồm nhiều token. Một analyzer cần biểu diễn được **các đường đi hợp lệ qua vị trí token**, thay vì chỉ coi mỗi từ là một phần tử độc lập. `synonym_graph` phục vụ loại biểu diễn này ở search time. Không nên đưa `synonym_graph` trực tiếp vào index analyzer và mặc định rằng token graph được Lucene lưu nguyên vẹn để phrase query vận hành như lúc phân tích.

Trong ví dụ của bài, `"laptop, notebook"` gồm từ đơn nên hành vi dễ thấy. Muốn mở rộng sang nhiều từ, hãy kiểm tra Analyze API với `explain` và thử query thực, đặc biệt với phrase và độ liên quan.

### 8.4. Thay đổi tập synonyms mà không phá chỉ mục

Có các cơ chế cấu hình synonyms bằng nội dung inline, file hoặc synonym set API tùy phiên bản/cách triển khai Elasticsearch. Một số cơ chế cho phép **reload search analyzers** hoặc cập nhật synonym set để quy tắc tìm kiếm có hiệu lực mà không reindex. Tuy nhiên:

- Không phải mọi analyzer/filter đều reloadable.
- Cách đặt synonym filter và cấu hình `updateable`/synonym set khác nhau theo phiên bản.
- Một quy tắc synonym không hợp lệ có thể làm analyzer hoặc index không khởi tạo như mong muốn; cần validate, triển khai và rollback.
- Cập nhật synonyms ở search time không thay thế việc reindex nếu **index analyzer đã sinh sai term** hoặc cần thay cách xử lý văn bản gốc.

Với môi trường production, hãy quản lý phiên bản bộ từ đồng nghĩa, bộ truy vấn đánh giá kết quả và kế hoạch khôi phục cấu hình trước khi triển khai.

## 9. Tiếng Việt: tách từ, dấu và cách viết

Tiếng Việt có đặc trưng nhiều từ gồm nhiều âm tiết cách nhau bằng dấu cách, ví dụ **“điện thoại”**, **“máy tính”**, **“công nghệ thông tin”**. Một tokenizer dựa trên dấu cách hoặc quy tắc tổng quát có thể coi các âm tiết là các token riêng, chưa biểu diễn đầy đủ ranh giới từ theo ngữ nghĩa tiếng Việt.

Ví dụ thử analyzer mặc định:

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "Điện thoại thông minh, máy tính xách tay"
}
```

Trong analyzer mẫu, các token thường tương ứng các âm tiết như `điện`, `thoại`, `thông`, `minh`, `máy`, `tính`, `xách`, `tay`. Điều đó vẫn có thể phục vụ nhiều truy vấn, nhưng cũng có thể tạo false positive hoặc giảm chất lượng scoring khi người dùng mong muốn tìm theo *từ ghép*.

### 9.1. Không mặc định bỏ dấu là luôn tốt

`asciifolding` có thể chuẩn hóa nhiều ký tự có dấu thành dạng Latin không dấu. Nó hữu ích nếu người dùng thường gõ không dấu, nhưng có thể làm nhập nhằng:

- `ma`, `má`, `mã` có thể liên hệ tới những nghĩa khác nhau.
- Tên người, tên thương hiệu và địa danh có thể cần giữ dấu.
- Một số ký tự hoặc quy tắc biến đổi cần được kiểm chứng bằng `_analyze` thay vì giả định chỉ cần bật filter là mọi trường hợp tiếng Việt đều đúng.

Một hướng thiết kế là giữ **trường chính có dấu** để ranking chính xác, đồng thời lập thêm **multi-field** hoặc dùng một nhánh truy vấn có chuẩn hóa dành cho tìm không dấu. Khi đó phải đánh giá precision/recall của hai nhánh và cân nhắc boost, tránh làm trường không dấu lấn át kết quả đúng chính tả.

### 9.2. Từ đồng nghĩa trong ngữ cảnh tiếng Việt

Ví dụ “điện thoại” và “smartphone” có thể gần nghĩa trong một số danh mục, nhưng không phải mọi nơi. Một ứng dụng thương mại cần xác định phạm vi synonym theo loại hàng, ngữ cảnh và ý định tìm kiếm. Nếu một synonym áp dụng cho mọi trường, nó có thể làm kết quả sai khi tìm SKU, thương hiệu hoặc tên kỹ thuật.

Một bộ test tiếng Việt tối thiểu nên bao gồm:

| Nhóm | Ví dụ query | Điều cần quan sát |
|---|---|---|
| Có dấu / không dấu | `dien thoai`, `điện thoại` | Recall và precision |
| Từ ghép | `máy tính xách tay` | Tách token và phrase |
| Viết hoa / thường | `GALAXY`, `Galaxy` | Lowercase và tên riêng |
| Đồng nghĩa | `laptop`, `notebook` | Mở rộng hợp lý |
| Từ ngắn/stopword | `cho`, `của` | Query có bị loại hết token không? |
| Dấu câu | `USB-C`, `S24/256GB` | Tách mã và ký hiệu kỹ thuật |
| Sai chính tả | `laptpo` | Cần fuzzy hay gợi ý sửa lỗi riêng |

**Analyzer không phải mô hình hiểu ngữ nghĩa đầy đủ.** Nếu cần tìm tài liệu diễn đạt khác từ vựng nhưng cùng ý nghĩa, có thể tìm hiểu lexical search kết hợp semantic/vector search; hai kỹ thuật có vai trò bổ sung.

## 10. Normalizer cho `keyword`: khác analyzer cho `text`

Một trường `keyword` giữ nguyên giá trị để đối sánh và gom nhóm theo giá trị. Đối với các yêu cầu chuẩn hóa chữ hoa/thường nhưng vẫn giữ **một token**, dùng **normalizer** thay vì full-text analyzer.

Ví dụ một index riêng:

```http
PUT /keyword_normalizer_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      }
    }
  }
}

PUT /keyword_normalizer_demo/_doc/1?refresh=wait_for
{
  "sku": "LT-001"
}

GET /keyword_normalizer_demo/_search
{
  "query": {
    "term": {
      "sku": "lt-001"
    }
  }
}
```

Với normalizer lowercase, `lt-001` có thể khớp `LT-001` do quy tắc chuẩn hóa của trường. Normalizer hoạt động với giá trị nguyên khối kiểu `keyword` và có giới hạn để kết quả vẫn là **một token**, trong khi analyzer của `text` có thể tạo nhiều token.

Trường con `title.raw` ở ví dụ phần 5 vẫn là `keyword` **không khai báo normalizer**; nó dùng để khớp nguyên giá trị hoặc sort. Không nên kỳ vọng truy vấn trên `title.raw` tự dùng synonym của `title`.

## 11. Stopwords, phrase positions và thứ tự filter

Thêm hoặc bỏ token không phải chỉnh sửa vô hại. Ví dụ một analyzer có filter loại bỏ từ phổ biến, và câu `"điện thoại cho sinh viên"` được biến thành dãy token ngắn hơn.

Nếu stop filter bỏ `cho`, cần xem **position increments**: từ còn lại có thể giữ thông tin khoảng trống vị trí. Điều này ảnh hưởng `match_phrase`, `slop` và nhận diện cụm chính xác. Việc loại stopword ở index time và không loại ở search time (hoặc ngược lại) có thể làm truy vấn phrase cho kết quả khó hiểu.

Một số nguyên tắc:

- Dùng stopwords theo **ngôn ngữ và ngữ cảnh**; không lấy nguyên danh sách tiếng Anh áp dụng cho mọi nội dung tiếng Việt.
- Cấu hình filter theo **đúng thứ tự** vì bước trước ảnh hưởng token đầu vào của bước sau. Ví dụ quy tắc synonym dùng chữ thường cần tương thích với lowercase filter.
- Với synonym nhiều từ và stopword, kiểm tra kết quả graph; loại bỏ một thành phần trong cụm có thể làm quy tắc synonym thay đổi.
- Giữ một bộ test cho các câu có dấu câu, tên riêng và query chỉ gồm stopword.
- Với autocomplete hoặc edge n-gram, thường tách analyzer lập chỉ mục và tìm kiếm để query không bị cắt thành nhiều tiền tố một cách không cần thiết.

Ví dụ thử nhanh:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase", "stop"],
  "text": "The laptop is on the desk"
}
```

Ví dụ trên dùng stop filter mặc định phù hợp để quan sát cơ chế, **không dùng làm quy tắc tiếng Việt**. Hãy xem token và vị trí thực tế trong response để hiểu từ nào bị loại. Việc đổi analyzer có thể cải thiện một nhóm query nhưng làm hỏng nhóm khác; chỉ nên thay dựa trên đánh giá.

## 12. Analyzer và relevance scoring liên hệ ra sao?

Elasticsearch thường dùng **BM25** để xếp hạng kết quả tìm kiếm từ vựng trên trường `text`. Analyzer ảnh hưởng tập term được lưu và term dùng khi truy vấn; từ đó tác động đến:

1. **Recall:** truy vấn có tìm được những document liên quan hay không?
2. **Precision:** trong những document được tìm, có bao nhiêu kết quả thực sự đúng?
3. **Term frequency/field length:** tokenization và việc thêm/bớt token có thể thay đổi tín hiệu BM25.
4. **Document frequency:** mở rộng synonyms hoặc gộp nhiều cách viết có thể thay đổi độ phổ biến của term.
5. **Phrase proximity:** vị trí token và synonym graph ảnh hưởng việc khớp cụm.

Nếu bổ sung synonym rộng hơn, có thể tăng recall nhưng cũng đưa thêm document ít liên quan. Một tìm kiếm **khớp nhiều hơn** chưa chắc **tốt hơn**. Cần đo chất lượng ranking bằng tập query có kỳ vọng rõ ràng, ví dụ:

| Query | Kỳ vọng tối thiểu | Nguy cơ |
|---|---|---|
| `laptop` | Tìm sản phẩm có `laptop` hoặc `notebook` | Synonym quá rộng kéo phụ kiện vào top |
| `LT-001` | Đúng SKU | Chuỗi bị tách hoặc case làm mất exact match |
| `tai nghe không dây` | Ưu tiên sản phẩm đúng loại | Bỏ stopword hoặc phrase sai làm match rộng |
| `máy tính xách tay` | Có kết quả thực sự liên quan | Token hóa âm tiết tạo false positive |
| `"laptop"` trong query_string | Áp dụng chính sách quoted text rõ ràng | Người dùng nghĩ quote nghĩa là exact string tuyệt đối |

Khi thay analyzer, ghi nhận tập hits, thứ tự kết quả, điểm tương đối và các query có thể bị suy giảm. Có thể dùng `_explain`/`explain: true` để phân tích một hit, nhưng không nên lấy score tuyệt đối làm tiêu chí duy nhất giữa các tập index hoặc cấu hình khác nhau.

## 13. Thay analyzer trên index đã có dữ liệu

Đây là chỗ cần phân biệt rõ: **thay cách phân tích truy vấn** và **thay token đã được lập chỉ mục** không giống nhau.

### 13.1. Thay index analyzer thường cần tạo index mới/reindex

Nếu index đã lưu token theo `catalog_index`, thay mapping/analyzer mong muốn cho trường `title` không biến đổi các postings đã tồn tại. Với thay đổi index analyzer thực chất, quy trình an toàn thường là:

1. Tạo **index phiên bản mới** với analyzer/mapping mục tiêu.
2. Index lại dữ liệu từ nguồn chuẩn hoặc `_reindex` nếu nguồn có `_source` đầy đủ và logic phù hợp.
3. Kiểm tra số document, analyzer, kết quả tìm kiếm và regression queries.
4. Đồng bộ dữ liệu phát sinh trong lúc chuyển đổi.
5. Chuyển **alias** ứng dụng sang index mới, giữ khả năng rollback.

### 13.2. Thay search analyzer có thể linh hoạt hơn

Một số thay đổi `search_analyzer` của field hiện có có thể thực hiện bằng **Update Mapping API** khi analyzer được tham chiếu đã tồn tại và các quy tắc cập nhật mapping cho phép. Một số search-time synonym mechanism có khả năng reload/update theo phiên bản.

Nhưng:

- Đổi `search_analyzer` không tạo lại index term cũ.
- Thêm một analyzer mới hoặc sửa một số analyzer/filter setting có thể bị giới hạn bởi trạng thái index và khả năng thay đổi settings.
- Bộ lọc không reloadable không tự cập nhật chỉ vì file cấu hình bên ngoài đổi.
- Không nên thay đổi production trực tiếp nếu chưa có regression test và rollback.

**Nguyên tắc:** nếu muốn thay những term đã index, cần reindex. Nếu chỉ muốn thay cách diễn giải query, có thể xem xét chiến lược search analyzer/synonym linh hoạt, nhưng phải kiểm tra giới hạn phiên bản và triển khai.

### 13.3. Ví dụ chuyển alias để thử analyzer mới

Giả sử hệ thống hiện có `catalog-v1` và alias `catalog-search`. Khi cần thay analyzer, tạo `catalog-v2` với mapping mới, chuyển dữ liệu và kiểm tra trước khi đổi alias:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
```

Lệnh này **chỉ là bước sao chép document**, giả định cả hai index đã tồn tại và index đích có mapping/analyzer đúng. Nó không tự sao chép mapping/settings của index nguồn, không tự điều phối writer đang chạy và không giải quyết chênh lệch sự kiện trong lúc reindex.

Sau khi kiểm thử và chốt dữ liệu, cập nhật alias trong một request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-v1",
        "alias": "catalog-search"
      }
    },
    {
      "add": {
        "index": "catalog-v2",
        "alias": "catalog-search"
      }
    }
  ]
}
```

Trong môi trường thực, cần kiểm tra alias đã tồn tại, quyền, tính đầy đủ của dữ liệu, các ứng dụng dùng concrete index, và kế hoạch rollback. **Không xóa `catalog-v1` ngay** nếu còn cần đối chiếu hoặc khôi phục.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/xử lý |
|---|---|---|
`match` không tìm được từ đồng nghĩa | Search analyzer không mở rộng, hoặc index lưu term khác | Dùng `_analyze` cho cả hai analyzer; kiểm tra mapping |
`term` trên `text` trả ít kết quả | Không chạy text analysis trên query input | Dùng `match` hoặc field `keyword` cho exact match |
Tra SKU bị khớp quá rộng | Dùng field `text` hoặc synonym cho mã định danh | Dùng `keyword`/normalizer theo chính sách mã |
Truy vấn phrase khớp sai | Token positions, stopword, graph/quote analyzer | Đọc position/position length và thử `match_phrase`/`query_string` |
Query chỉ có stopword không có kết quả | Analyzer loại sạch token | Kiểm tra `_analyze` và hành vi `zero_terms_query` |
Thay synonyms nhưng kết quả không đổi | Search analyzer chưa reload, hoặc synonyms nằm ở index time | Kiểm tra cơ chế update/reload và dữ liệu đã index |
Tìm tiếng Việt không dấu kém | Không có chính sách chuẩn hóa dấu | Thử `_analyze`, multi-field/boost có đo kiểm |
Từ ghép tiếng Việt bị tách lẻ | Tokenizer tổng quát không hiểu từ ghép | Đánh giá tokenizer/analyzer tiếng Việt và tập query test |
Thay index analyzer nhưng tài liệu cũ vẫn khác | Token đã nằm trong postings trước đó | Tạo index mới và reindex |
Kết quả relevance giảm sau mở rộng synonym | Synonym quá rộng, thay query graph/statistics | Chạy bộ đánh giá precision/recall, xét lại quy tắc |
Query tăng độ trễ | Mở rộng nhiều nhánh term/phrase, quá nhiều clause | Profile query, giới hạn số quy tắc hợp lý |
Không thể thay mapping analyzer trực tiếp | Ràng buộc field mapping/settings hiện có | Lập kế hoạch index mới và alias cutover |

### 14.1. Bộ ba công cụ chẩn đoán

```http
GET /text_analysis_demo/_mapping

POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_search",
  "text": "laptop"
}

GET /text_analysis_demo/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

**Mapping** cho biết field đang dùng analyzer nào; **Analyze API** cho biết query/document được tách thành token gì; **explain** giúp xem tại sao một document khớp và được tính điểm. Trong hệ thống lớn, dùng explain có chủ đích vì kết quả dài và có thêm chi phí; không bật tràn lan trong đường nóng production.

## 15. Thực hành có kiểm chứng

### Bài 1 — Quan sát hai thời điểm phân tích

**Yêu cầu:** với `text_analysis_demo`, chạy `_analyze` cho `catalog_index` và `catalog_search` trên hai chuỗi `laptop`, `notebook`. Ghi lại token, position và những chỗ phát sinh synonym.

**Kỳ vọng:** index analyzer chỉ lowercase và tách từ; search analyzer còn mở rộng tương đương `laptop/notebook`.

### Bài 2 — So sánh `match`, `term` và quoted `query_string`

**Yêu cầu:** tìm `laptop` ở `title` bằng ba truy vấn, ghi nhận danh sách `_id` và `_score` (nếu có). Giải thích tại sao document 1 được trả bởi full-text query mở rộng đồng nghĩa nhưng không bởi `term title=laptop`.

**Kỳ vọng:** hiểu cách loại query và analyzer lựa chọn tokens; không dự đoán score bằng một hằng số.

### Bài 3 — Thử phrase query

**Yêu cầu:** thử `match_phrase` trên `description` với `máy tính`, sau đó đổi thứ tự thành `tính máy` và thử với `slop` khác nhau. Dùng `_analyze` xem positions.

**Kỳ vọng:** biết phrase query dựa trên vị trí token sau phân tích và các điều kiện khoảng cách.

### Bài 4 — Thiết kế tìm kiếm tiếng Việt không dấu

**Yêu cầu:** đề xuất cách tìm `điện thoại` khi người dùng nhập `dien thoai`, nhưng hạn chế nhầm lẫn đối với tên riêng hoặc từ khác nghĩa. Có thể dùng multi-field chuẩn hóa như một nhánh ranking riêng; so sánh phương án index-time và search-time normalization.

**Kỳ vọng:** nêu được tác động lên precision, recall, scoring và yêu cầu reindex khi đổi term đã lưu.

### Bài 5 — Synonym thay đổi theo thời gian

**Yêu cầu:** thêm một cặp synonym kỹ thuật mới vào search analyzer ở **index test riêng/phiên bản mới** (hoặc cơ chế synonym set update nếu môi trường hỗ trợ). Kiểm tra document cũ có thể được tìm bằng từ mới không và trường hợp nào vẫn cần reindex.

**Kỳ vọng:** phân biệt khả năng cập nhật cách diễn giải query với việc thay đổi các term đã lập chỉ mục.

### Bài 6 — Tạo regression dataset

**Yêu cầu:** xây ít nhất 20 câu tìm kiếm thực tế chia thành nhóm tiếng Việt có dấu, không dấu, từ ghép, mã SKU, quote, đồng nghĩa và lỗi gõ. Với mỗi query, ghi danh sách top hits mong muốn và những kết quả bắt buộc loại trừ. Đánh giá lại trước/sau khi thay analyzer.

**Kỳ vọng:** quyết định thay analyzer dựa trên tập query có thể kiểm chứng thay vì một ví dụ duy nhất.

## 16. Câu hỏi ôn tập

1. Index analyzer và search analyzer chạy vào thời điểm nào, đầu vào và đầu ra khác nhau ra sao?
2. Thứ tự character filter, tokenizer, token filter có ý nghĩa gì?
3. Vì sao `match` có thể tìm `notebook` khi người dùng nhập `laptop` nhưng `term` thì không?
4. Field `text` khác `keyword` như thế nào trong việc phân tích và đối sánh?
5. `analyzer`, `search_analyzer` và `search_quote_analyzer` giải quyết ba nhu cầu nào?
6. Vì sao quoted query không nhất thiết có nghĩa khớp toàn bộ chuỗi byte?
7. Vị trí token ảnh hưởng thế nào đến `match_phrase`?
8. Tại sao `synonym_graph` phù hợp với search-time synonyms, đặc biệt khi có cụm nhiều từ?
9. Tại sao thay synonym ở index time thường đòi reindex tài liệu cũ?
10. Vì sao bỏ dấu tiếng Việt có thể vừa tăng recall vừa giảm precision?
11. Với query chỉ gồm stopwords, tại sao `zero_terms_query: "all"` có thể nguy hiểm?
12. Khi nào dùng normalizer cho `keyword` thay vì analyzer cho `text`?
13. Analyzer ảnh hưởng BM25 và xếp hạng theo các cách nào?
14. Bộ API nào giúp kiểm tra mapping, token và lý do match một hit?
15. Vì sao đổi index analyzer của trường đã có dữ liệu cần kế hoạch index mới, reindex và alias cutover?

## 17. Ghi nhớ và hướng học tiếp

**Index time quyết định những term nào được ghi vào chỉ mục; search time quyết định văn bản truy vấn được biến thành những term hay token graph nào để tra cứu.** Chúng có thể dùng cùng analyzer nhưng cũng có thể khác có chủ đích, như trường hợp mở rộng từ đồng nghĩa ở search time. Hiểu analyzer nghĩa là hiểu cả token string, positions và ngữ nghĩa của từng loại Query DSL.

Khi phát triển tìm kiếm trong Java hoặc Spring Data Elasticsearch, ứng dụng thường chỉ gửi `match`, `multi_match`, `match_phrase` hoặc các filter. Mapping và analyzer ở Elasticsearch quyết định cách các câu query đó được diễn giải. Từ nền tảng này, có thể học sâu hơn về custom analyzer tiếng Việt, synonyms, autocomplete, multi-fields, relevance tuning, BM25, n-gram, semantic/vector search, reindex/alias và kiểm thử chất lượng truy vấn. Việc chọn analyzer nên gắn với **ngôn ngữ dữ liệu, ý định truy vấn và bộ đánh giá kết quả thực tế**.
