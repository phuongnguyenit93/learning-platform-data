# Kiểm tra tương thích analyzer trước khi thay đổi và reindex trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được sử dụng để lập chỉ mục document, tìm kiếm toàn văn, điều chỉnh relevance scoring, thực hiện aggregation, kết hợp vector search và vận hành một hệ thống phân tán. **Analyzer** là một trong những quyết định quan trọng nhất của thiết kế tìm kiếm: nó quyết định chuỗi ký tự nào sẽ trở thành term trong inverted index và cách câu truy vấn được phân tích trước khi tìm kiếm.

Bài thuộc chương **Phân tích văn bản** và giải quyết đề bài **“Kiểm tra tương thích analyzer trước khi thay đổi và reindex”**. Một thay đổi có vẻ nhỏ như thêm `asciifolding`, đổi tokenizer, xóa stopword hoặc mở rộng synonym có thể làm tăng số kết quả được tìm thấy, nhưng cũng làm xuất hiện kết quả sai, thay đổi xếp hạng, phá tìm kiếm theo cụm từ hoặc làm mất tính tương thích giữa index cũ và index mới.

Sau bài học, bạn có thể:

1. Phân biệt **index-time analyzer**, **search-time analyzer**, `search_quote_analyzer` và `normalizer`.
2. Đánh giá tương thích theo **term, position, offset, graph token**, Query DSL và yêu cầu nghiệp vụ.
3. Dùng `_analyze`, `_termvectors`, `_mapping` và `_settings` để kiểm tra dữ liệu đang được xử lý thế nào.
4. Viết bộ test tiếng Việt có dấu/không dấu, cụm từ, synonym, từ viết tắt, lỗi gõ và các trường hợp không được phép khớp.
5. Nhận biết lúc nào cần **reindex** vì cách lập chỉ mục đã thay đổi và khi nào thử điều chỉnh ở thời điểm tìm kiếm là đủ.
6. Triển khai index phiên bản mới, backfill, catch-up thay đổi, kiểm chứng chất lượng rồi chuyển read/write alias có kiểm soát.
7. Đánh giá tác động đến Java/Spring Data Elasticsearch, độ trễ, chi phí, tính nhất quán và quy trình rollback.

> **Nguyên tắc cốt lõi:** Analyzer là một phần của **hợp đồng dữ liệu tìm kiếm**. Đổi analyzer không chỉ đổi cấu hình: nó có thể đổi biểu diễn được lập chỉ mục, định nghĩa thế nào là “khớp” và thứ tự kết quả mà người dùng thấy.

## 2. Analyzer làm gì với một chuỗi văn bản?

Một custom analyzer thường gồm ba nhóm thành phần thực hiện theo trình tự:

```mermaid
flowchart LR
    IN["Chuỗi đầu vào"] --> CF["Char filters"]
    CF --> TK["Tokenizer"]
    TK --> TF["Token filters"]
    TF --> OUT["Tokens: term, position, offsets"]
    OUT --> IDX["Inverted index hoặc query"]
```

- **Character filter (`char_filter`)** biến đổi ký tự trước khi tách token, ví dụ bỏ dấu HTML hoặc thay một chuỗi ký tự theo mapping.
- **Tokenizer** phân tách luồng ký tự thành các token, ví dụ `standard` hoặc `whitespace`; mỗi analyzer có một tokenizer chính.
- **Token filter** biến đổi, thêm hoặc loại token: `lowercase`, `asciifolding`, stopword, stemming, synonym, `synonym_graph` và nhiều bộ lọc khác.

Ví dụ một chuỗi:

```text
"Điện thoại Bluetooth chống ồn"
```

Một pipeline sử dụng `standard`, `lowercase` và `asciifolding` có thể tạo các term dạng đã chuyển chữ thường và bỏ dấu. Nhưng **không nên đoán chính xác token từ tên analyzer**: hành vi với chữ tiếng Việt, chữ `đ`, dấu câu, emoji, từ ghép và thư viện Lucene phụ thuộc cấu hình/phiên bản. Hãy kiểm tra bằng `_analyze`.

### 2.1. Index-time và search-time

| Thành phần | Thời điểm | Vai trò |
|---|---|---|
| `analyzer` của field `text` | Lúc lập chỉ mục | Tạo term và vị trí được lưu trong cấu trúc tìm kiếm |
| `search_analyzer` | Lúc phân tích query dạng full-text | Phân tích văn bản người dùng trước khi so với term đã index |
| `search_quote_analyzer` | Trong các ngữ cảnh truy vấn cụm từ được hỗ trợ | Có thể giữ các từ quan trọng cho phrase query theo thiết kế |
| `analyzer` khai báo riêng trong query | Lúc thực thi query hỗ trợ tham số này | Thử một cách phân tích query khác với mặc định của field |
| `normalizer` trên field `keyword` | Chuẩn hóa giá trị keyword trong các thao tác tương ứng | Khác analyzer vì không được tạo nhiều token như text |

Nếu index-time analyzer tạo term `"điện"` và query-time analyzer tạo `"dien"`, hai chuỗi này **không tự được xem là cùng một term**. Ngược lại, nếu cùng quy tắc chuẩn hóa được áp dụng cả khi index lẫn khi query, cơ hội khớp thường tốt hơn.

**Điểm dễ nhầm:** Search-time analyzer **không đọc lại `_source` rồi phân tích lại toàn bộ document**. Nó xử lý câu truy vấn; những term đã lưu vào inverted index từ trước vẫn giữ nguyên cho đến khi document được lập chỉ mục lại.

### 2.2. `text` và `keyword` cần chiến lược khác nhau

`text` phù hợp full-text như `match`, `multi_match` và `match_phrase`. `keyword` phù hợp mã định danh, trạng thái, category, filter chính xác và nhiều aggregation. Ví dụ:

```json
{
  "title": {
    "type": "text",
    "analyzer": "vi_literal",
    "fields": {
      "raw": { "type": "keyword" }
    }
  }
}
```

`title` có thể bị tách thành nhiều token; `title.raw` giữ toàn bộ chuỗi như một giá trị keyword (trừ cấu hình normalizer hoặc giới hạn riêng). Việc thêm `asciifolding` cho field `text` **không tự chuẩn hóa** `title.raw`. Nếu yêu cầu filter không dấu trên keyword, cần thiết kế `normalizer` hoặc field khác phù hợp và cân nhắc reindex dữ liệu hiện có.

## 3. “Tương thích analyzer” nghĩa là gì?

Không nên định nghĩa tương thích chỉ bằng việc hai analyzer có cùng tên hay cùng tokenizer. Cần kiểm tra ít nhất ba lớp:

1. **Tương thích token:** Dữ liệu đã index và câu truy vấn có tạo ra những term đủ để khớp theo ý định không?
2. **Tương thích hành vi Query DSL:** Phrase, khoảng cách từ (`slop`), prefix, autocomplete, synonym và operator `and`/`or` có cho kết quả đúng không?
3. **Tương thích sản phẩm:** Chất lượng kết quả, thời gian phản hồi, khả năng giải thích kết quả, bảo mật và độ ổn định có đáp ứng SLO không?

Bảng kiểm:

| Thay đổi | Tác động có thể xảy ra | Điều bắt buộc kiểm thử |
|---|---|---|
| Thêm `lowercase` | Thống nhất khác biệt chữ hoa/thường | Khớp tên riêng, mã phân biệt chữ hoa, query thường |
| Thêm `asciifolding` | Tăng recall cho không dấu, có thể ghép các từ khác nghĩa | “ca” với “cá”, “ma” với “má”, tên riêng, từ chuyên ngành |
| Thay `standard` bằng tokenizer tách từ tiếng Việt | Thay term và vị trí token, ảnh hưởng full-text/phrase | Từ ghép, dấu, từ hiếm, phrase, relevance |
| Thêm/xóa stopword | Đổi số lượng term và vị trí; ảnh hưởng query và phrase | Query ngắn, phrase, từ phủ định, tiêu đề đặc biệt |
| Thêm synonym hoặc `synonym_graph` | Mở rộng cách diễn đạt, có thể tăng recall nhưng sai ngữ cảnh | Synonym nhiều từ, phrase, tên sản phẩm/đơn vị |
| Stemming | Gom các biến thể hình thái | Từ đồng hình, tên riêng, lĩnh vực, false positive |
| Thay `char_filter` | Đổi chuỗi trước tokenizer | HTML, ký tự Unicode, URL, dấu gạch nối, offsets |
| Thay `normalizer` keyword | Đổi biểu diễn giá trị cho exact match/filter | Terms query, sort, aggregation, uniqueness nghiệp vụ |

### 3.1. Term trùng chưa chắc phrase giống nhau

Token thường có các thuộc tính:

- `token`: nội dung term.
- `position`: vị trí tương đối trong chuỗi token; là tín hiệu quan trọng cho phrase/proximity query.
- `start_offset` và `end_offset`: vùng ký tự của token trong văn bản; có thể liên quan đến highlighting và phân tích.
- `type` hoặc metadata khác: tùy tokenizer/filter và cách API giải thích.

Một analyzer loại bỏ stopword có thể giữ tập term tương tự nhưng thay cách tính khoảng cách vị trí; một synonym nhiều từ có thể tạo **token graph**. Nếu chỉ lấy tập term để so sánh, ta có thể bỏ sót lỗi trong `match_phrase` hoặc các query cần vị trí.

### 3.2. Analyzer có thể làm thay đổi relevance scoring

Elasticsearch thường dùng BM25 cho nhiều trường hợp tìm kiếm văn bản. Analyzer tác động đến:

- Số lượng và phân bố term trong mỗi field.
- Document frequency và thống kê phục vụ scoring.
- Độ dài field sau phân tích, số lượng token được index.
- Tập document khớp query, dẫn đến thay đổi các tín hiệu xếp hạng.

Vì vậy sau reindex, `_score` có thể khác dù text gốc trong `_source` không đổi. **Không dùng chênh lệch `_score` thô của hai index như thước đo duy nhất.** So sánh thứ tự top-k, sự phù hợp với ý định tìm kiếm và metrics đánh giá relevance.

## 4. Khi nào thay đổi analyzer cần reindex?

### 4.1. Index-time analyzer thay đổi: gần như luôn cần lập chỉ mục lại

Giả sử index hiện tại dùng:

```text
standard tokenizer → lowercase
```

Thiết kế mới muốn:

```text
standard tokenizer → lowercase → asciifolding
```

Document cũ đã được phân tích theo pipeline đầu. **Đổi cấu hình tìm kiếm không biến những term cũ thành term đã bỏ dấu.** Nếu yêu cầu tất cả document có biểu diễn index mới, cần **lập chỉ mục lại dữ liệu**: thường là tạo index phiên bản mới với mapping mới rồi `_reindex` hoặc nạp lại từ nguồn.

Elasticsearch **không cho phép tùy ý đổi `analyzer` của một field `text` đã được lập chỉ mục** rồi mong index cũ được cập nhật. Mapping/analysis settings có phần bất biến vì inverted index đã tồn tại.

### 4.2. Thay `search_analyzer` không nhất thiết yêu cầu reindex, nhưng chưa chắc đủ

Nếu chỉ cần thay đổi cách **phân tích truy vấn**, có thể đánh giá khả năng cập nhật `search_analyzer` của field và các cơ chế cấu hình được phiên bản triển khai hỗ trợ, hoặc truyền `analyzer` trong những full-text query cho phép.

Điều kiện: **term ở query mới phải tương thích với term đã lập chỉ mục**. Ví dụ muốn synonym ở thời điểm search mở rộng từ “máy tính xách tay” sang “laptop”, có thể xử lý ở search-time nếu những term mục tiêu đã tồn tại trong index. Cần thử phrase và synonym nhiều từ bằng analyzer phù hợp.

Ngược lại, nếu field đã lưu token **có dấu**, chỉ đổi search analyzer để tạo token **không dấu** thường không khiến các term cũ tự khớp. Khi đó nên reindex hoặc bổ sung field được phân tích lại.

### 4.3. Thay analyzer qua close/open index?

Một số cấu hình analysis có thể được **định nghĩa thêm** trên index đã đóng rồi mở lại theo khả năng của Elasticsearch phiên bản đang sử dụng. Nhưng điều này **không sửa lại token của document đã index** và không đồng nghĩa có thể thay index-time analyzer của field đang tồn tại theo cách an toàn.

Trong sản phẩm thực tế, lựa chọn dễ kiểm thử và dễ rollback hơn khi đổi index-time analysis thường là:

- Tạo index mới với **mapping, analyzer và số shard** mong muốn.
- Kiểm thử bằng tập tài liệu/Query DSL đã chuẩn bị.
- Nạp lại dữ liệu, đồng bộ cập nhật và chuyển alias khi đạt tiêu chí chấp nhận.

Việc đóng index đang phục vụ có thể làm gián đoạn search; không dùng close/open như giải pháp thay thế mặc định cho kế hoạch migration.

### 4.4. Thêm multi-field mới

Ví dụ bổ sung `title.folded` vào mapping để hỗ trợ tìm không dấu bên cạnh `title` hiện có:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "folded": {
        "type": "text",
        "analyzer": "vi_folded"
      }
    }
  }
}
```

Với cấu hình được phép bổ sung field, **document cũ không tự có token ở multi-field mới**. Cần reindex hoặc cập nhật/lập chỉ mục lại document hiện có (chẳng hạn qua `_update_by_query` nếu phù hợp). Nếu thêm multi-field sau khi production đã có dữ liệu, query vào field mới có thể tìm thấy chỉ dữ liệu mới và tạo lỗi khó phát hiện.

Ngoài ra, không nhầm các cách thay đổi:

| Thay đổi | Cần xử lý dữ liệu đã index? | Ghi chú |
|---|---|---|
| Đổi index-time analyzer trên field hiện có | **Có** | Thường tạo index mới rồi reindex |
| Chỉ đổi search-time analyzer | Không nhất thiết | Phải kiểm tra term compatibility, Query DSL và hỗ trợ phiên bản |
| Thêm field/multi-field dùng analyzer mới | **Có, để document cũ được tìm thấy trên field mới** | Reindex hoặc update lại document |
| Đổi normalizer của keyword đã có giá trị | **Có nếu muốn dữ liệu cũ được chuẩn hóa lại** | Thường dùng index mới |
| Thay danh sách synonym ở search-time | Không nhất thiết | Phụ thuộc cách cung cấp synonym và khả năng reload/update của phiên bản |
| Thay tokenizer/stopword/synonym ở index-time | **Có** | Đổi term/position đã lưu |
| Chỉ thay boost hoặc operator trong query | Không | Nhưng cần kiểm tra relevance và hiệu năng |

## 5. Xây dựng baseline trước khi thay đổi

Mục tiêu của baseline là biết **điều gì đang chạy thật** trước khi đo giải pháp mới. Không dựa vào tên analyzer như `"vi_standard"` vì tên có thể không phản ánh định nghĩa đang có trong cluster.

### 5.1. Ghi nhận mapping và settings hiện tại

Ví dụ index `vi-documents-v1`:

```http
GET /vi-documents-v1/_mapping
```

```http
GET /vi-documents-v1/_settings?include_defaults=true
```

Cần lưu và đối chiếu:

- `analysis.analyzer.*`: tokenizer, char filter, token filter được khai báo.
- `analysis.filter.*` và `analysis.char_filter.*`: thành phần tùy chỉnh.
- Mapping của field `title`, `body`, multi-fields, `analyzer`, `search_analyzer`, `search_quote_analyzer`.
- `index.number_of_shards`, `number_of_replicas`, `refresh_interval` và điều kiện allocation.
- Index template có thể áp dụng khi tạo index mới; cần **mô phỏng template** và kiểm tra index đích thực tế vì template không tự đổi index cũ.

Ví dụ kiểm tra cấu hình template cho tên index tương lai:

```http
POST /_index_template/_simulate_index/vi-documents-v2
```

Nếu template hoặc plugin dùng trong v1 không còn tồn tại ở v2, việc tạo index có thể thất bại hoặc kết quả phân tích có thể khác. Ghi nhận cả **phiên bản Elasticsearch và plugin analyzer** nếu có sử dụng thành phần không phải built-in.

### 5.2. Chuẩn bị bộ câu hỏi và document chuẩn

Tạo bảng gold set với các trường:

| Query | Tài liệu kỳ vọng | Tài liệu không được khớp | Hành vi cần kiểm tra |
|---|---|---|---|
| `dien thoai` | “Điện thoại thông minh” | Tài liệu không liên quan | Truy vấn không dấu |
| `điện thoại` | “Điện thoại thông minh” | Tài liệu nói chủ đề khác | Truy vấn có dấu |
| `"máy tính xách tay"` | Nội dung có cụm từ đó | Văn bản có các từ rời rạc không tạo cụm | `match_phrase`, position |
| `laptop` | Tài liệu laptop/máy tính xách tay theo chính sách synonym | Tài liệu không liên quan | Synonym, ranking |
| `ca` | Tài liệu “ca khúc” | “cá cảnh” tùy định nghĩa sản phẩm | False positive khi bỏ dấu |
| `c++` | Tài liệu về C++ | Tài liệu chỉ nói C hoặc các ký hiệu khác | Ký hiệu đặc thù |
| `java spring` | Tài liệu Spring cho Java | Tài liệu chỉ nói JavaScript | Phân tách token, relevance |
| Một truy vấn dài có stopword | Văn bản liên quan và đúng cụm từ | Tài liệu khớp từ rời rạc | Stopword và phrase |

Gold set phải do domain và sản phẩm xác nhận. Không đặt kỳ vọng “không dấu luôn tìm ra mọi kết quả có dấu” nếu dữ liệu chứa những từ chỉ khác nhau bằng dấu nhưng có nghĩa khác: đánh đổi recall và precision cần được quyết định rõ.

### 5.3. Baseline kết quả và hiệu năng

Trước khi thay đổi, ghi lại:

1. Số document và mẫu `_id`/`_source`, schema phiên bản và nguồn dữ liệu.
2. Những query quan trọng, top-10/top-20, hit count, thứ tự kết quả và phân bố score.
3. Tỷ lệ **zero-result**, tỷ lệ tìm đúng, các false positive, `Precision@k`, `Recall@k`, `MRR` hoặc `nDCG@k` nếu có nhãn.
4. P50/P95/P99 search, throughput indexing, kích thước index, CPU, heap, merge/refresh.
5. Tình huống lỗi shard và timeout; `HTTP 200` chưa đủ nếu `timed_out:true` hoặc `_shards.failed>0`.

Khi so sánh v1/v2, giữ **cùng tập dữ liệu**, cùng mapping không liên quan đến analyzer, cấu hình shard/replica gần tương đương và mức tải kiểm thử. Nếu đồng thời thay quá nhiều biến, sẽ khó biết tác động nào đến từ analyzer.

## 6. Dùng `_analyze` để kiểm tra tương thích token

API `_analyze` là công cụ đầu tiên nên dùng trong mọi thay đổi analyzer. Nó giúp quan sát token tại từng giai đoạn tùy tham số và phiên bản.

### 6.1. Thử analyzer tích hợp

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

Response thường có mảng `tokens` gồm `token`, `start_offset`, `end_offset`, `type` và `position`. Không đọc `tokens.length` rồi suy mọi token đều là từ có nghĩa; một tiếng Việt gồm nhiều âm tiết có thể bị tách khác cách hiểu ngôn ngữ.

### 6.2. Thử pipeline tùy chỉnh mà không cần ghi dữ liệu

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "asciifolding"
  ],
  "text": "Điện thoại Bluetooth chống ồn"
}
```

Cách thử này hữu ích khi đánh giá các thành phần tích hợp. Nhưng một analyzer thực tế có thể có **char filter, synonym, stopword hoặc tokenizer plugin**; khi cần so sánh chính xác với index hiện tại, hãy gọi `_analyze` trong **ngữ cảnh index** với analyzer/field đã định nghĩa.

### 6.3. Phân tích theo field của một index

```http
POST /vi-documents-v1/_analyze
{
  "field": "title",
  "text": "Điện thoại thông minh"
}
```

Khi chỉ định `field`, Elasticsearch sử dụng cấu hình phân tích phù hợp của field theo API. Muốn khảo sát bộ xử lý ở mức sâu hơn có thể thử `"explain": true` trong những trường hợp được hỗ trợ và đọc phần `detail`/token attributes tương ứng.

**Quan trọng:** `_analyze` kiểm tra cách phân tích **đầu vào hiện tại**, không chứng minh các document cũ đã được index bằng đúng pipeline nếu index từng thay đổi cấu hình hoặc data pipeline. Hãy xác minh trên dữ liệu đã index và query thực tế.

### 6.4. Kiểm tra term thực sự đã index

`_termvectors` cho phép quan sát thông tin term, frequency, vị trí hoặc offset theo khả năng của field và API. Ví dụ:

```http
GET /vi-documents-v1/_termvectors/doc-001
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": true
}
```

Response có thể cung cấp danh sách term dưới `term_vectors.title.terms` và metadata tương ứng. Nếu term vectors không được lưu sẵn theo mapping, Elasticsearch có thể tính một số dữ liệu theo `_source` tùy điều kiện; kết quả và chi phí cần được hiểu theo tài liệu phiên bản.

Nên dùng `_termvectors` để điều tra từng document/field, còn đánh giá chất lượng tìm kiếm phải dựa trên **câu truy vấn thực**, không chỉ inspection token.

## 7. Lab: so sánh analyzer cũ và mới trên cùng dữ liệu

Mục tiêu lab: phiên bản v1 dùng `standard + lowercase`, phiên bản v2 dùng `standard + lowercase + asciifolding`. Ta kiểm tra khả năng tìm kiếm tên tài liệu có dấu bằng câu hỏi không dấu, đồng thời quan sát rủi ro khớp quá rộng.

> Các request sau tạo và cập nhật index thật. Hãy chạy trong **cluster thực hành**, dùng tên dành riêng cho lab, tránh thao tác trên index production. Ví dụ đặt `number_of_replicas=0` để cluster học tập một data node không bị `yellow` do thiếu node; môi trường production cần đánh giá replica theo SLO.

### 7.1. Tạo v1 với analyzer cũ

```http
PUT /vi-documents-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "vi_literal": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "doc_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_literal",
        "search_analyzer": "vi_literal",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_literal"
      },
      "language": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "vi-docs-read": {},
    "vi-docs-write": { "is_write_index": true }
  }
}
```

Ở v1 có **hai analyzer được định nghĩa**, nhưng `title` và `body` thực sự dùng `vi_literal` để index. Việc khai báo `vi_folded` sẵn cho phép kiểm tra query-time thử nghiệm **không đồng nghĩa** những document đã có token bỏ dấu trong inverted index.

### 7.2. Nạp document mẫu

```http
PUT /vi-docs-write/_doc/doc-001?refresh=wait_for
{
  "doc_id": "doc-001",
  "title": "Điện thoại thông minh",
  "body": "Hướng dẫn chọn điện thoại mới",
  "language": "vi",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /vi-docs-write/_doc/doc-002?refresh=wait_for
{
  "doc_id": "doc-002",
  "title": "Ca khúc thiếu nhi",
  "body": "Tài liệu về ca hát",
  "language": "vi",
  "updated_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /vi-docs-write/_doc/doc-003?refresh=wait_for
{
  "doc_id": "doc-003",
  "title": "Cá cảnh nước ngọt",
  "body": "Hướng dẫn chăm sóc cá cảnh",
  "language": "vi",
  "updated_at": "2026-11-29T09:10:00Z"
}
```

Ba document này chưa thể dùng để benchmark chất lượng tổng thể; chúng minh họa sự khác biệt giữa truy vấn có dấu, không dấu và một trường hợp có nguy cơ false positive.

### 7.3. Quan sát token từ v1

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_literal",
  "text": "Điện thoại thông minh"
}
```

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_folded",
  "text": "Điện thoại thông minh"
}
```

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_literal",
  "text": "dien thoai thong minh"
}
```

Ghi nhận bảng term/position thực tế cho từng cách. Với cơ chế đang minh họa, v1 lưu các term gắn với chữ có dấu trong title, còn câu hỏi không dấu tạo các term có biểu diễn khác. Đừng chỉ dựa trên tên analyzer: phải kiểm chứng output, nhất là với chữ `đ` và chữ cái Unicode tổ hợp.

### 7.4. Query có dấu và không dấu trên v1

Query có dấu:

```http
GET /vi-documents-v1/_search
{
  "query": {
    "match": {
      "title": {
        "query": "điện thoại",
        "operator": "and"
      }
    }
  }
}
```

Query không dấu:

```http
GET /vi-documents-v1/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

Theo cấu hình v1, truy vấn không dấu có thể **không khớp doc-001** do khác term đã index. Cách xác nhận là xem token và kết quả thực tế thay vì coi đó là một khẳng định bất biến cho mọi phiên bản/tokenizer.

Thử đổi analyzer **chỉ ở query**:

```http
GET /vi-documents-v1/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "analyzer": "vi_folded",
        "operator": "and"
      }
    }
  }
}
```

Nếu `title` đã index chỉ với `vi_literal`, việc phân tích lại query thành term bỏ dấu **không làm xuất hiện term bỏ dấu trong index**. Kết quả trên là một bằng chứng thực hành cho giới hạn của search-time override.

### 7.5. Tạo v2 với analyzer được thay đổi

```http
PUT /vi-documents-v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "vi_literal": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "doc_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_folded",
        "search_analyzer": "vi_folded",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_folded"
      },
      "language": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Để cô lập tác động analyzer, v2 giữ nguyên số shard, schema các field khác và định nghĩa `title.raw`. Khi lên production có thể đồng thời cần thiết kế replica/capacity khác, nhưng nên đo riêng các biến để xác định tác động.

### 7.6. So sánh token trong v2 trước khi reindex

```http
POST /vi-documents-v2/_analyze
{
  "field": "title",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh",
    "Cá cảnh nước ngọt",
    "Ca khúc thiếu nhi"
  ]
}
```

Đây là bước **preflight tương thích**: nếu term từ “Điện thoại” và “dien thoai” tiến tới biểu diễn chung, recall của query không dấu có thể tăng. Nhưng nếu “Cá” và “Ca” cùng trở thành term tương đương, nguy cơ tìm thấy hai tài liệu khác ý nghĩa cũng tăng.

**Đối với tiếng Việt:** `standard` + `lowercase` + `asciifolding` chỉ là cách thử nghiệm chuẩn hóa đơn giản. Nó **không tự giải quyết** tách từ đa âm tiết, từ đồng nghĩa chuyên ngành, lỗi gõ và ngữ nghĩa. Nếu sản phẩm cần tokenizer tiếng Việt hoặc từ điển đặc thù, phải kiểm tra plugin/phần mềm cung cấp analyzer, phiên bản, tính tương thích và chất lượng thực tế.

### 7.7. Reindex từ v1 sang v2

```http
POST /_reindex
{
  "source": {
    "index": "vi-documents-v1"
  },
  "dest": {
    "index": "vi-documents-v2"
  }
}
```

Khi nạp document vào **destination**, Elasticsearch dùng mapping/analyzer của v2 để tạo những term mới. Đây là nội dung cốt lõi của reindex: cùng `_source` có thể tạo ra inverted index khác.

Điều cần nhớ:

- `_reindex` **không tự sao chép settings và mapping** từ nguồn; ta đã chủ động tạo index v2 trước.
- `_reindex` xử lý dữ liệu khả dụng của nguồn, nhưng **không phải cơ chế đồng bộ liên tục** với create/update/delete phát sinh sau.
- Cần đủ dung lượng lưu cả v1 và v2, overhead segment merge, replica, recovery và tải cluster.
- Với index có custom routing, parent-child hoặc alias phức tạp, phải kiểm tra **routing, `_id` và quan hệ document** ở đích; không tự suy destination routing theo trường `tenant_id`.
- Nếu `_source` bị vô hiệu hóa hoặc không đủ dữ liệu để tái tạo document, cần xem phương án nạp lại từ source of truth.

Để thử với tập dữ liệu lớn mà không chặn client, có thể dùng dạng async theo API phù hợp:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "vi-documents-v1"
  },
  "dest": {
    "index": "vi-documents-v2"
  }
}
```

Response trả về thông tin task; sau đó theo dõi task bằng ID cụ thể:

```http
GET /_tasks/<task-id>
```

Dấu `<task-id>` là **placeholder** lấy từ response thực, cần thay bằng giá trị thật trước khi gọi. Khi dùng async, không chuyển alias ngay chỉ vì request khởi chạy trả thành công; phải đợi task hoàn tất, kiểm tra `failures` và số document thực tế.

### 7.8. Refresh và đo kết quả v2

Sau khi reindex hoàn tất trong lab:

```http
POST /vi-documents-v2/_refresh
```

Đối chiếu truy vấn không dấu:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

Và truy vấn có dấu:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match": {
      "title": {
        "query": "điện thoại",
        "operator": "and"
      }
    }
  }
}
```

Để nhận diện false positive do mất dấu:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match": {
      "title": "ca"
    }
  }
}
```

Kiểm tra `doc-002` và `doc-003`. Trong cấu hình bỏ dấu, các từ khác nghĩa chỉ khác dấu có thể trở nên khó phân biệt. Đây là lý do không thể đánh giá cải tiến analyzer chỉ bằng tăng số kết quả tìm thấy.

## 8. Đọc kết quả: điều gì phải được so sánh giữa v1 và v2?

### 8.1. Khác biệt trong search result

Với mỗi query trong gold set, lưu:

| Thuộc tính | Cách dùng trong so sánh |
|---|---|
| `hits.total.value` và `relation` | Thấy mức tăng/giảm số kết quả; `gte` không phải tổng tuyệt đối |
| `hits.hits[]._id` | So tập document được trả về |
| Thứ tự top-k | Đánh giá thứ hạng theo nghiệp vụ |
| `_score` | Gợi ý điều tra scoring; không so tuyệt đối khác index/query |
| `highlight` | Kiểm tra các vị trí trích dẫn khi UI dùng highlighting |
| `timed_out` và `_shards.failed` | Loại bỏ kết quả không đầy đủ khỏi đánh giá chất lượng |
| `took` và latency end-to-end | Tách thời gian xử lý Elasticsearch với độ trễ client/network |
| Aggregation nếu có | Xác định tập document được chọn có làm thay đổi facet hoặc thống kê không |

Một query `match` trả nhiều hit hơn không mặc nhiên tốt hơn. Nếu số false positive tăng nhiều, người dùng có thể khó tìm được kết quả đúng trong top-10.

### 8.2. Đo relevance với nhãn kỳ vọng

Các metric phù hợp:

- **Precision@k:** trong top-k, bao nhiêu kết quả được đánh giá là liên quan.
- **Recall@k:** trong tập tài liệu liên quan đã biết, top-k lấy được bao nhiêu.
- **MRR@k:** kết quả liên quan đầu tiên nằm ở vị trí nào.
- **nDCG@k:** thứ tự kết quả có ưu tiên tài liệu liên quan hơn khi nhãn có mức độ liên quan khác nhau.
- **Zero-result rate:** tỷ lệ query không trả hit; cần phân loại query thật sự không có nội dung và query bị analyzer làm rớt.
- **False-positive rate theo nhóm:** ví dụ từ không dấu và tên riêng tiếng Việt có phân biệt dấu.

Nếu chưa có gold labels, có thể bắt đầu bằng tập truy vấn do chuyên gia tuyển chọn rồi bổ sung annotation; không tự dùng số lượng hit làm metric relevance chính.

### 8.3. Phrase, autocomplete và synonym

Không chỉ kiểm tra `match`. Bộ hồi quy nên có:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "điện thoại thông minh",
        "slop": 0
      }
    }
  }
}
```

Ngoài ra, thử `multi_match` có boost giữa title/body, phrase query có stopword, autocomplete qua các field được thiết kế riêng, synonym một từ/nhiều từ và query có dấu câu.

Nếu đang dùng `edge_ngram` cho autocomplete, cần **phân biệt analyzer lúc index và analyzer lúc query**. Áp cùng ngram analyzer vào query có thể tạo rất nhiều term không mong đợi. Với synonym nhiều từ, `synonym_graph` thường phù hợp ở search-time trong các thiết kế hỗ trợ, nhưng phải kiểm tra graph/position và giới hạn của bộ lọc khi triển khai.

### 8.4. Kiểm tra khả năng giải thích truy vấn

`_explain` giúp giải thích cách một document được chấm điểm cho một query:

```http
GET /vi-documents-v2/_explain/doc-001
{
  "query": {
    "match": {
      "title": "dien thoai"
    }
  }
}
```

Có thể dùng `profile` trong search để điều tra những pha xử lý tốn thời gian:

```http
GET /vi-documents-v2/_search
{
  "profile": true,
  "query": {
    "match": {
      "title": "dien thoai"
    }
  }
}
```

Profile thích hợp để điều tra kỹ thuật, **không thay thế benchmark latency end-to-end**; profiling có overhead và thay đổi điều kiện đo. Chỉ bật trong môi trường hoặc truy vấn kiểm soát được.

## 9. Checklist kỹ thuật trước khi triển khai reindex thật

### 9.1. Điều kiện dữ liệu và schema

- Đã chụp/ghi nhận `_mapping`, `_settings`, template và định nghĩa analyzer của index đang hoạt động.
- Đã tạo destination index trước, với mapping đầy đủ, đúng tokenizer/filter, normalizer và plugin.
- Biết rõ `_source` và dữ liệu nguồn có đủ để reindex hay phải nạp lại từ PostgreSQL/object store.
- Đã quyết định số shard, replica, refresh và dung lượng đủ cho giai đoạn hai index cùng tồn tại.
- Đã xác định field nào thay index-time analyzer, field nào chỉ thay search analyzer, field nào giữ nguyên keyword.
- Đã kiểm tra custom routing, join/nested, `_id`, upsert/delete, tránh thay đổi ngữ nghĩa của document ngoài dự kiến.
- Đã kiểm thử các query/filter/aggregation quan trọng và trường hợp thiếu field hoặc mapping conflict.

### 9.2. Điều kiện vận hành

- Có snapshot/restore phù hợp và xác nhận khả năng truy cập nguồn dữ liệu có thẩm quyền.
- Có kế hoạch chạy reindex theo batch/throttle nếu cluster đang chịu tải.
- Có dashboard theo dõi tốc độ reindex, lỗi parse/mapping, CPU, heap, merge, disk watermark và latency search production.
- Có số liệu baseline và ngưỡng chấp nhận về precision, recall, nDCG, zero-result rate và P95/P99.
- Có phương án cho **sự kiện mới, update và delete** phát sinh trong khi copy dữ liệu.
- Có cách dừng triển khai khi validation thất bại và cơ chế kiểm tra sau chuyển alias.
- Có phương án rollback thực tế nếu dữ liệu đã bắt đầu ghi vào v2.

### 9.3. Tiêu chí chất lượng trước cutover

Không chuyển alias chỉ vì `_reindex` trả HTTP `200`. Cần kiểm tra ít nhất:

1. Tác vụ reindex đã hoàn tất, không có `failures` chưa xử lý.
2. Document count nguồn/đích được đối chiếu; biết rõ trường hợp hợp lệ khác nhau do filtering hoặc xóa.
3. Kiểm tra ngẫu nhiên và theo lớp rủi ro các `_id`, `_source`, routing và dữ liệu mới cập nhật.
4. Query gold set không có hồi quy vượt ngưỡng chấp nhận.
5. Search và aggregation không có shard failure/timeout bất thường.
6. Tài nguyên và latency thỏa SLO trong một giai đoạn chạy thử đủ đại diện.
7. Luồng đồng bộ thay đổi mới đã bắt kịp **checkpoint/watermark** cuối cùng theo cơ chế ứng dụng.

**Cảnh báo:** `_count` v1 = `_count` v2 là điều kiện tham khảo, **không chứng minh cùng tập ID hay cùng nội dung**. Có thể vừa thiếu document A vừa thừa document B mà tổng vẫn bằng nhau.

## 10. Chuyển read/write alias với dữ liệu đang thay đổi

### 10.1. Vì sao alias hữu ích?

Ứng dụng Java/Spring Boot nên truy cập qua tên logic, ví dụ:

```text
vi-docs-read  -> vi-documents-v1
vi-docs-write -> vi-documents-v1
```

Sau khi index v2 được nạp và kiểm thử, alias có thể chuyển sang v2 mà không cần thay mọi endpoint trong ứng dụng.

Tuy nhiên, **chuyển alias chỉ thay metadata định tuyến request**, không tự đồng bộ document giữa v1 và v2.

### 10.2. Luồng dữ liệu trong giai đoạn chuyển đổi

```mermaid
flowchart LR
    APP["Java/Spring Boot"] --> DB[("RDBMS / nguồn dữ liệu gốc")]
    DB --> EVT["Outbox / CDC"]
    EVT --> IDX["Indexer + analyzer-compatible document"]
    IDX --> V1[("vi-documents-v1")]
    IDX -. "Catch-up / dual-index có kiểm soát" .-> V2[("vi-documents-v2")]
    APP --> RA["Read alias"]
    RA --> V1
    RA -. "Cutover" .-> V2
```

Các tình huống phải có lời giải:

- **Create mới trong lúc reindex:** v2 có nhận document đó không?
- **Update trong lúc reindex:** v2 có thể bị bản dữ liệu cũ ghi đè lên thay đổi mới không?
- **Delete trong lúc reindex:** v2 có bị reindex một document vừa được xóa từ nguồn không?
- **Sự kiện đến sai thứ tự:** cần sequence/version và xử lý idempotent như thế nào?
- **Write vào alias khi chuyển:** request đang bay có thể hoàn tất trên v1; làm thế nào bắt lại thay đổi đó?
- **Rollback sau cutover:** dữ liệu phát sinh ở v2 sẽ được đưa trở lại v1 thế nào?

Đây là vấn đề đồng bộ dữ liệu, **không thể giải quyết chỉ bằng một request `_aliases`**.

### 10.3. Chuyển alias sau khi đã giải quyết write race

Nếu v1 đã có aliases `vi-docs-read` và `vi-docs-write` như phần lab, và v2 đã được xác minh đầy đủ, có thể chuyển trong một thao tác:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "vi-documents-v1",
        "alias": "vi-docs-read"
      }
    },
    {
      "add": {
        "index": "vi-documents-v2",
        "alias": "vi-docs-read"
      }
    },
    {
      "remove": {
        "index": "vi-documents-v1",
        "alias": "vi-docs-write"
      }
    },
    {
      "add": {
        "index": "vi-documents-v2",
        "alias": "vi-docs-write",
        "is_write_index": true
      }
    }
  ]
}
```

Các alias actions trong request này được áp dụng như một cập nhật metadata có tính nguyên tử. **Chúng không bảo đảm transaction xuyên RDBMS, event queue, index v1/v2 hoặc các request đang xử lý.** Hãy dùng một cơ chế cutover và checkpoint rõ ràng, theo dõi traffic cũ, rồi kiểm tra đồng bộ sau chuyển.

Đọc lại:

```http
GET /_alias/vi-docs-read
GET /_alias/vi-docs-write
GET /vi-documents-v2/_settings
GET /vi-documents-v2/_mapping
```

Nếu một read alias trỏ đồng thời v1/v2 trong giai đoạn thử nghiệm, **query có thể thu được cả bản document từ hai index**, dẫn tới đếm trùng hoặc ranking lạ. Với cùng `_id` trên hai index, đây vẫn là hai hit thuộc hai index khác nhau. Chỉ thực hiện cách so sánh này nếu tầng ứng dụng biết cách xử lý và chủ đích đánh giá.

### 10.4. Chiến lược rollback thực tế

Rollback không chỉ là chuyển alias trở lại v1. Nếu v2 đã nhận ghi mới, v1 có thể thiếu dữ liệu. Một quy trình rollback cần:

1. Tiêu chí rõ khi nào dừng rollout hoặc quay lại.
2. Nguồn sự kiện/snapshot/checkpoint để dựng lại thay đổi phát sinh sau cutover.
3. Cách đồng bộ hoặc tái lập v1 trước khi chuyển alias trở lại.
4. Kiểm tra rằng analyzer v1 vẫn đáp ứng yêu cầu tối thiểu trong thời gian rollback.
5. Lưu v1 đủ lâu cho đến khi đã xác minh v2 ổn định, phù hợp với retention và chi phí.

Không xóa v1 ngay sau khi v2 có một vài request thành công.

## 11. Tương thích analyzer trong Java và Spring Data Elasticsearch

Các ứng dụng Java/Spring Boot thường khai báo model search qua Spring Data Elasticsearch hoặc dùng **Elasticsearch Java API Client**. Analyzer thuộc **mapping/settings của index**, nhưng cấu hình truy vấn và serialization trong ứng dụng cũng phải đồng nhất.

### 11.1. Tách cấu hình schema và logic truy vấn

Một số sai lầm phổ biến:

- Code khởi tạo index với mapping cũ mỗi lần deploy, trong khi Elasticsearch có index mới dùng analyzer khác.
- Repository chỉ dùng index vật lý `vi-documents-v1` trong annotation/cấu hình, khiến chuyển alias không có tác dụng.
- Query `match` và `term` bị dùng lẫn lộn; `term` trên field `text` không phân tích văn bản như `match`.
- DTO chỉ giữ `title` mà mất field hoặc thông tin routing bắt buộc, làm reindex/catch-up sai.
- Dùng `_score` để quyết định nghiệp vụ có tính pháp lý mà không đánh giá relevance/sai số.
- Thay analyzer trong config Java nhưng **không tạo index mới** hoặc không chạy migration dữ liệu tương ứng.

Một cấu trúc hợp lý:

```mermaid
flowchart TD
    API["REST Controller"] --> SRV["Search Service"]
    SRV --> Q["Query builder (match, phrase, filters)"]
    Q --> G["Elasticsearch Gateway / Java Client"]
    G --> ALIAS["Read alias"]
    ALIAS --> V2["Index versioned + analyzer"]
    SRC["Nguồn dữ liệu"] --> IDX["Indexer / CDC worker"]
    IDX --> WRITE["Write alias"]
    WRITE --> V2
```

Ứng dụng nên quản lý tên alias và versioned schema qua cấu hình triển khai, có startup/health checks để báo mapping không tương thích, thay vì ngầm giả định index có sẵn luôn đúng.

### 11.2. Mẫu mã kiểm tra analyzer bằng Java HTTP Client

Ví dụ đơn giản bằng **Java 17 `HttpClient`**, dùng `ObjectMapper` của Jackson để đọc danh sách term. Đây là ví dụ minh họa lớp HTTP trong môi trường học tập; ứng dụng thực có thể dùng client Elasticsearch chính thức tương thích phiên bản.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class AnalyzerInspection {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String baseUrl = System.getenv("ES_BASE_URL");
        String apiKey = System.getenv("ES_API_KEY");

        if (baseUrl == null || apiKey == null) {
            throw new IllegalStateException("Missing Elasticsearch settings");
        }

        List<String> before = tokens(
            baseUrl, apiKey, "vi-documents-v1", "title",
            "Điện thoại thông minh"
        );
        List<String> after = tokens(
            baseUrl, apiKey, "vi-documents-v2", "title",
            "Điện thoại thông minh"
        );

        System.out.println("v1 terms: " + before);
        System.out.println("v2 terms: " + after);
    }

    private static List<String> tokens(
        String baseUrl, String apiKey, String index, String field,
        String sample
    ) throws Exception {
        String body = JSON.writeValueAsString(
            java.util.Map.of("field", field, "text", sample)
        );

        // baseUrl ví dụ https://your-es-host:9200 ; không kết thúc bằng /
        URI uri = URI.create(baseUrl + "/" + index + "/_analyze");

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .build();

        HttpResponse<String> response = HttpClient.newHttpClient().send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Analyze failed with HTTP " + response.statusCode()
            );
        }

        JsonNode json = JSON.readTree(response.body());
        List<String> result = new ArrayList<>();
        for (JsonNode token : json.path("tokens")) {
            result.add(token.path("token").asText());
        }
        return result;
    }
}
```

**Giới hạn ví dụ:** nó chỉ so sánh **nội dung term**, chưa so sánh position, offset, token graph, relevance, phrase hoặc trường hợp query không được tìm thấy. Production cần timeout, TLS/trust store, giới hạn concurrency, phân loại lỗi HTTP/transport và tránh ghi API key/text nhạy cảm vào log. Đường dẫn và quyền truy cập phải được quản lý từ cấu hình tin cậy.

### 11.3. Làm gì khi cần thay analyzer nhưng chưa thể reindex toàn bộ?

Có thể thử các giải pháp tạm thời sau **khi đã kiểm chứng**:

- Dùng query-time synonym hoặc query-time analyzer khi term đích đã có trong index.
- Bổ sung field/multi-field mới, rồi **backfill các document cũ** bằng update/reindex phù hợp.
- Tạo index mới cho nội dung mới và triển khai chiến lược tìm kiếm xuyên phiên bản trong thời gian ngắn, có xử lý deduplication và khác biệt relevance.
- Tách luồng dữ liệu theo phiên bản và đưa alias về một target ổn định khi đã hoàn tất migration.

Không biến biện pháp tạm thời thành mặc định dài hạn khi hai index dùng analyzer khác nhau: việc gộp score, ranking, aggregation và hành vi người dùng có thể không nhất quán.

## 12. Lỗi thường gặp khi thay analyzer

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi tên analyzer rồi tưởng dữ liệu cũ đã đổi | Inverted index giữ term cũ | Reindex khi index-time analysis đổi |
| Chỉ đổi `search_analyzer` từ có dấu sang bỏ dấu | Term mới không tồn tại trong index cũ | Đối chiếu token hai phía, thiết kế analyzer đồng bộ |
| Dùng `asciifolding` mà không test từ khác nghĩa | Tăng false positive, giảm precision | Gold set có ca/cá và từ chuyên ngành |
| Thay stopword mà không test phrase | Sai match_phrase và khoảng cách token | Kiểm tra position, `match_phrase` và synonym graph |
| Thêm multi-field nhưng không backfill | Document cũ không có indexed terms ở field mới | Reindex hoặc cập nhật lại document cũ |
| Chỉ dựa vào `_analyze` để tuyên bố thành công | Token đúng nhưng ranking/query thật còn sai | Query regression, gold labels, P95/P99 |
| Reindex chưa xong đã chuyển alias | Mất hit và dữ liệu không đầy đủ | Theo dõi task, failure, count và kiểm tra ID |
| Chỉ kiểm tra count v1/v2 | Có thể thiếu document và thừa document cùng lúc | So ID, source, update/delete và các truy vấn |
| Bỏ qua dữ liệu ghi trong lúc backfill | V2 có thể thiếu hoặc ghi đè bản mới | CDC/outbox, checkpoint, version/idempotency |
| Cho read alias cùng trỏ v1/v2 không có kiểm soát | Hit trùng, score không so sánh trực tiếp | Giữ riêng môi trường/alias thử nghiệm |
| Bật analyzer plugin trên một node nhưng thiếu ở node khác | Shard/index không thể xử lý đồng nhất, lỗi tạo/mở index | Đảm bảo plugin và version trên mọi node liên quan |
| Quên thay cấu hình Java/repository | Code vẫn truy cập index v1 hoặc query sai field | Config theo alias, test tích hợp mapping/query |
| Xóa index v1 ngay khi chuyển alias | Không có đường rollback an toàn | Giữ index cũ trong thời gian xác minh, có snapshot |
| Bỏ qua `timed_out` hoặc shard failures khi benchmark | Tưởng analyzer trả ít hit trong khi search không đầy đủ | Đọc response đầy đủ, đo lại trên kết quả hợp lệ |
| Log nguyên query và tài liệu chứa dữ liệu cá nhân | Rủi ro lộ thông tin khi điều tra | Giới hạn/ẩn dữ liệu nhạy cảm và quản lý quyền log |

## 13. Bài tập thực hành

### Bài 1 — Giải thích analyzer compatibility

Index v1 dùng `standard + lowercase`; người dùng tìm `dien thoai` cho tài liệu `Điện thoại thông minh`.

1. Dùng `_analyze` lấy term từ title ở v1 và từ query.
2. Giải thích vì sao một `match` có thể không tìm thấy document.
3. Thử `analyzer: vi_folded` chỉ ở query. Điều gì không thay đổi trong index v1?
4. Đề xuất index v2 để xử lý bài toán và rủi ro false positive.

### Bài 2 — Thiết kế bộ regression test tiếng Việt

Tạo ít nhất 20 query gồm: có dấu/không dấu, từ ghép, một từ đa nghĩa khi bỏ dấu, tên công nghệ, chuỗi có ký hiệu, synonym một từ, synonym nhiều từ, phrase và query có stopword.

Ghi rõ **tài liệu cần có trong top-k**, tài liệu **không nên khớp**, cách tính Precision@10 và điểm chấp nhận để rollback khi chất lượng giảm.

### Bài 3 — Kiểm tra token/position

Dùng `_analyze` trên các chuỗi:

```text
"Học lập trình Java với Spring Boot"
"Máy tính xách tay siêu nhẹ"
"Điện thoại và phụ kiện"
```

So sánh một analyzer chỉ lowercase với một analyzer có stopword hoặc synonym giả định. Ghi term, position và tác động dự kiến đến `match_phrase`. Nếu dùng synonym nhiều từ, giải thích vì sao cần quan sát token graph.

### Bài 4 — Reindex có thay đổi khi nguồn đang ghi

Giả sử 1 triệu document ở v1, quá trình `_reindex` mất nhiều giờ; trong thời gian đó có create/update/delete. Hãy thiết kế:

1. Cách tạo v2 và backfill mà không làm quá tải cluster.
2. Cơ chế lấy lại sự kiện đến sau và xử lý sai thứ tự.
3. Điều kiện kiểm tra v2 đã đủ dữ liệu.
4. Cách chuyển read/write alias.
5. Phương án rollback nếu sau cutover phát hiện thiếu document.

### Bài 5 — Thêm field mới

Một index đang có `title` kiểu `text`; nhóm muốn bổ sung `title.folded` để tìm không dấu, nhưng không thay `title`.

- Nêu mapping bổ sung phù hợp.
- Vì sao document cũ có thể chưa tìm được qua `title.folded`?
- Nêu hai cách backfill và cách chọn theo dung lượng/tải.
- Đề xuất query `multi_match` có boost hợp lý cho title gốc và title.folded.

### Bài 6 — Đọc số liệu sau rollout

Sau khi đổi analyzer, zero-result rate giảm từ 18% xuống 9%, nhưng Precision@10 của nhóm truy vấn tên riêng giảm từ 0,90 xuống 0,65. P95 search cũng tăng 25%.

Đánh giá ưu/nhược, đề xuất nhóm query cần điều tra, các phép kiểm tra token/phrase và điều kiện dừng rollout. Giải thích vì sao giảm zero-result **chưa đủ** chứng minh analyzer mới tốt hơn.

### Bài 7 — Tích hợp Java/Spring Boot

Thiết kế một `SearchGateway` truy vấn qua `vi-docs-read`, một `Indexer` ghi qua `vi-docs-write`. Nêu cách quản lý:

- Schema/mapping version và analyzer name.
- DTO/serializer.
- Timeout, retry và theo dõi shard failures.
- Kiểm thử kết quả Search API trước/sau alias cutover.
- Kiểm soát log dữ liệu nhạy cảm và quyền truy cập.

### Bài 8 — Truy hồi hybrid sau thay analyzer

Hệ thống đang kết hợp **BM25 full-text search** với **vector kNN** để tìm tài liệu hướng dẫn. Khi đổi analyzer tiếng Việt:

1. Vì sao nhánh full-text có thể thay kết quả dù embedding chưa đổi?
2. Kết quả hợp nhất (fusion/reranking) có thể thay thế nào?
3. Có cần tạo lại embedding không nếu chỉ đổi analyzer text? Điều kiện nào khiến câu trả lời khác?
4. Thiết kế benchmark so sánh retrieval quality, latency và chi phí trước/sau reindex.

## 14. Tổng kết kiến thức

Một thay đổi analyzer an toàn nên đi theo luồng:

```mermaid
flowchart TD
    A["Chụp mapping/settings và baseline"] --> B["Thiết kế analyzer mới"]
    B --> C["So sánh _analyze: term, position, offsets"]
    C --> D["Gold set: match, phrase, relevance, false positive"]
    D --> E{"Đạt tiêu chí?"}
    E -->|Chưa| B
    E -->|Đạt| F["Tạo index versioned"]
    F --> G["Reindex + catch-up create/update/delete"]
    G --> H["Đối chiếu ID/source, quality, P95/P99"]
    H --> I{"Dữ liệu đủ và SLO đạt?"}
    I -->|Chưa| G
    I -->|Đạt| J["Chuyển alias có kiểm soát"]
    J --> K["Giám sát, duy trì đường rollback"]
```

- **Tương thích analyzer** phải được kiểm tra ở cả **token** và **kết quả truy vấn**.
- **Search analyzer mới không sửa được term đã index bằng analyzer cũ**.
- **Reindex** là cách thông dụng để áp dụng index-time analyzer mới cho dữ liệu hiện có; destination cần mapping/settings được định nghĩa trước.
- **Alias migration** giúp đổi tên logic mà ứng dụng sử dụng, nhưng phải quản lý dữ liệu phát sinh trong khi backfill.
- **Elasticsearch tiếng Việt** cần đánh giá cẩn thận trade-off giữa tìm không dấu và false positive, chất lượng tách từ, phrase và synonym.
- **Java/Spring Data Elasticsearch** cần triển khai alias, analyzer và contract query nhất quán với index version.

Khi đề xuất thay analyzer, hãy trả lời được ba câu hỏi trước khi triển khai: **Các term được lưu và truy vấn sẽ thay đổi ra sao? Kết quả của người dùng tốt hơn theo thước đo nào? Làm thế nào đưa toàn bộ dữ liệu sang index mới và quay lại an toàn nếu phát hiện hồi quy?** 
