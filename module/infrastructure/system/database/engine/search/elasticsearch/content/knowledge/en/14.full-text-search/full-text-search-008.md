# Kết hợp tiếng Việt, từ đồng nghĩa và lỗi chính tả

## 1. Bài toán tìm kiếm tiếng Việt trong dữ liệu thực tế

Một người dùng có thể nhập **“dien thoai samsung”**, **“điện thoại Samsung”**, **“smart phone samsung”** hoặc gõ nhầm **“samsng”** nhưng vẫn muốn tìm cùng một nhóm sản phẩm. Với nội dung hỗn hợp, tiêu đề còn có tiếng Anh, mã model, chữ viết tắt và số như **“Tai nghe Bluetooth ANC S24”**. Hệ thống chỉ so khớp nguyên văn sẽ bỏ sót nhiều kết quả liên quan; hệ thống mở rộng mọi truy vấn quá rộng lại trả về nhiều kết quả sai.

Để xử lý tốt, cần phối hợp ba cơ chế có mục tiêu khác nhau:

- **Phân tích tiếng Việt và dữ liệu đa ngôn ngữ:** tạo token nhất quán từ văn bản có dấu, không dấu, từ ghép và nội dung xen tiếng Anh.
- **Từ đồng nghĩa (synonyms):** mở rộng một khái niệm sang cách gọi khác, ví dụ “điện thoại” và “smartphone”.
- **Chịu lỗi chính tả (fuzzy matching):** tìm các term gần giống khi người dùng gõ nhầm một vài ký tự, ví dụ “bluetooh” thay cho “bluetooth”.

Ba cơ chế này **không thay thế nhau**. Bỏ dấu là chuẩn hóa ký tự; synonym là quan hệ ngữ nghĩa do nghiệp vụ định nghĩa; fuzzy là phép so sánh khoảng cách chỉnh sửa. Không nên dùng fuzzy để thay từ đồng nghĩa hoặc coi việc bỏ dấu là hiểu ngữ nghĩa.

Bài thuộc chương **Tìm kiếm toàn văn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối analyzer, mapping, Query DSL, relevance scoring, tìm kiếm hỗn hợp và vận hành index với ứng dụng Java/Spring Data Elasticsearch.

Trong phạm vi module, lexical search có thể kết hợp với vector search để tạo trải nghiệm hybrid; analyzer, synonym và fuzzy trong bài này xử lý nhánh tìm kiếm theo term. Khi đưa vào vận hành, cần tính đến tải trên shard, quyền truy cập ở backend, sao lưu index có thể tái tạo và cách ứng dụng Java/Spring gửi query. Các yếu tố đó ảnh hưởng độ tin cậy của hệ thống tìm kiếm dù không làm thay đổi quy tắc token hóa.

Sau bài học, bạn có thể:

1. Chọn analyzer phù hợp với tiếng Việt và dữ liệu có nhiều ngôn ngữ.
2. Kiểm tra token thực tế bằng Analyze API thay vì suy đoán cách tách từ.
3. Khai báo synonym rules một chiều hoặc tương đương, gồm cả cụm nhiều từ.
4. Dùng **synonym_graph** đúng vị trí trong search analyzer.
5. Kết hợp synonym, trường folded và typo-tolerant query mà không làm chúng triệt tiêu nhau.
6. Giới hạn fuzzy expansions và đánh giá ảnh hưởng tới độ chính xác, latency.
7. Xây bộ test cho truy vấn có dấu, không dấu, từ đồng nghĩa, lỗi gõ và trường hợp không được khớp.
8. Cập nhật synonym set và analyzer an toàn trong môi trường đang phục vụ tìm kiếm.

## 2. Phân tích tiếng Việt: token là gì và tokenizer không làm gì?

### 2.1. Tiếng Việt có khoảng trắng giữa âm tiết

Trong tiếng Việt, nhiều từ có thể gồm nhiều âm tiết cách nhau bằng khoảng trắng:

- **điện thoại**
- **máy tính xách tay**
- **bất động sản**
- **trí tuệ nhân tạo**
- **cà phê**

Tokenizer **standard** thường tách chuỗi theo ranh giới từ Unicode. Với ví dụ “điện thoại”, ta thường nhận được token tương ứng với từng âm tiết, không tự động biến cả cụm thành một đơn vị từ vựng. Vì thế, **tokenization theo ranh giới khoảng trắng không đồng nghĩa với phân đoạn từ tiếng Việt**.

Ví dụ khái niệm:

~~~text
Input: "Tôi muốn mua điện thoại thông minh"

Một analyzer theo ranh giới token có thể tạo:
["tôi", "muốn", "mua", "điện", "thoại", "thông", "minh"]

Một bộ phân đoạn từ có từ điển có thể biểu diễn:
["tôi", "muốn", "mua", "điện_thoại", "thông_minh"]
~~~

Đây là hai **chiến lược biểu diễn**. Kết quả thực tế phụ thuộc tokenizer/plugin cụ thể; không dùng ví dụ khái niệm này làm golden output cho một analyzer chưa chạy thử.

### 2.2. Chọn chiến lược theo dữ liệu và môi trường

| Chiến lược | Điểm mạnh | Giới hạn cần kiểm tra |
|---|---|---|
| **standard + lowercase** | Có sẵn, đơn giản, xử lý ranh giới Unicode phổ biến | Không phải bộ tách từ vựng tiếng Việt chuyên dụng |
| **standard + lowercase + asciifolding** | Hỗ trợ một số truy vấn không dấu | Có thể gộp các từ tiếng Việt khác nghĩa; phải test từng trường hợp |
| **Whitespace tokenizer** | Dễ dự đoán, phù hợp baseline kiểm thử | Giữ dấu câu gắn với token và không hiểu từ ghép |
| **Plugin phân đoạn tiếng Việt** | Có thể nhận diện từ ghép theo từ điển/thuật toán riêng | Tương thích phiên bản, chất lượng từ điển, license và khả năng triển khai |
| **Multi-fields strict/folded** | Giữ đường tìm có dấu và đường tìm mở rộng | Tăng dung lượng index và chi phí ghi |

Elasticsearch có các analysis plugin chính thức như ICU, Kuromoji, Nori, SmartCN và một số plugin khác; danh sách plugin cộng đồng có đề cập **Vietnamese Analysis Plugin**. Điều đó không có nghĩa plugin này được tích hợp sẵn trong mọi cluster hoặc được mọi dịch vụ managed hỗ trợ. Phải kiểm tra phiên bản, nhà cung cấp, cài đặt trên mọi node và khả năng tương thích trước khi chọn. [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins).

ICU bổ sung xử lý Unicode, chuẩn hóa và hỗ trợ một số ngôn ngữ châu Á. Tuy nhiên ICU tokenizer không nên được mô tả là bộ phân đoạn từ tiếng Việt hoàn chỉnh; tài liệu liệt kê các ngôn ngữ dùng từ điển như Thai, Lao, Chinese, Japanese và Korean. Hãy thử đúng bộ dữ liệu của mình. [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu).

### 2.3. Không gộp mọi từ có dấu thành từ không dấu một cách mù quáng

Các chuỗi **ma**, **má**, **mà**, **mã**, **mạ** có thể khác nghĩa. Asciifolding có thể tăng recall cho truy vấn gõ không dấu nhưng cũng có thể làm precision giảm nếu các từ khác nghĩa bị quy về cùng một dạng.

Vì vậy, thường nên giữ ít nhất hai đường tìm:

- **Strict field:** giữ dấu và phân tích theo analyzer ngôn ngữ đã chọn.
- **Folded field:** chuẩn hóa một số dấu/ký tự để hỗ trợ người dùng gõ không dấu.

Khi xếp hạng, có thể boost strict field cao hơn folded field. Với tên riêng, SKU và mã định danh, giữ thêm exact keyword field nếu cần.

### 2.4. Luôn kiểm tra analyzer trên field thật

Analyze API giúp nhìn thấy token sau từng bước:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Điện thoại Samsung Galaxy S24"
}
~~~

Hoặc gọi một analyzer được đặt tên:

~~~json
{
  "analyzer": "vi_index",
  "text": "CÀ PHÊ sữa đá"
}
~~~

Đọc **tokens[*].token**, **position**, **start_offset** và **end_offset**. Nếu dùng plugin phân đoạn từ, lưu output đã được review thành golden fixture. Khi thay phiên bản Elasticsearch, Lucene, ICU hoặc plugin, chạy lại bộ test để phát hiện thay đổi token.

## 3. Từ đồng nghĩa: mô hình quan hệ ngôn ngữ và nghiệp vụ

### 3.1. Từ đồng nghĩa không phải phép đoán

Synonym rules biểu diễn những cách gọi mà **nghiệp vụ xác nhận là tương đương trong ngữ cảnh tìm kiếm**.

Ví dụ catalog thiết bị:

| Khái niệm | Cách gọi có thể tương đương |
|---|---|
| Điện thoại | **điện thoại**, **smartphone**, **smart phone** |
| Máy tính xách tay | **máy tính xách tay**, **laptop**, **notebook** |
| Tai nghe | **tai nghe**, **headphone**, **headphones**, **headset** |
| Cà phê | **cà phê**, **coffee** trong catalog phù hợp |

Không phải mọi từ gần nghĩa đều thay thế được nhau. Ví dụ “máy tính” không phải lúc nào cũng là “laptop”; “tai nghe” và “loa” cùng thuộc nhóm audio nhưng không phải synonyms. Nếu đưa chúng vào một rule tương đương, truy vấn sẽ mở rộng sai.

### 3.2. Hai kiểu rule thường dùng

**Equivalent synonyms** dùng dấu phẩy, các biểu thức được coi là tương đương và mặc định có thể mở rộng hai chiều:

~~~text
điện thoại, smartphone, smart phone
máy tính xách tay, laptop, notebook
tai nghe, headphone, headphones, headset
~~~

Với rule đầu, truy vấn một cách gọi có thể mở rộng sang những cách gọi còn lại.

**Explicit mapping** dùng ký hiệu **=>** để ánh xạ từ bên trái sang dạng bên phải:

~~~text
điện thoại cũ, máy cũ => điện thoại đã qua sử dụng
~~~

Đây là hướng ánh xạ; không mặc định chiều ngược lại cũng được mở rộng. Chọn kiểu rule dựa trên câu hỏi nghiệp vụ: các từ có thực sự thay thế hai chiều được không, hay chỉ muốn chuẩn hóa một số cách nhập về một thuật ngữ chuẩn?

### 3.3. Synonym nhiều từ

Một rule có thể gồm cụm nhiều token:

~~~text
điện thoại, smartphone, smart phone
máy tính xách tay, laptop
chống ồn, noise cancelling
~~~

Nếu dùng synonym filter thông thường, xử lý các synonym nhiều từ có thể không giữ đúng quan hệ vị trí. Với search analyzer, **synonym_graph được thiết kế để xử lý synonym nhiều từ bằng token graph**. Ví dụ query “smart phone” có thể được mở rộng thành đường token tương ứng với “điện thoại”. [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

Khi dùng **match**, Elasticsearch mặc định có thể tạo phrase query cho các synonym nhiều từ thông qua **auto_generate_synonyms_phrase_query: true**. Nếu tắt tùy chọn này, cách diễn giải nhiều token thay thế sẽ khác. [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).

### 3.4. Synonym graph nên dùng ở search time

Một kiến trúc phổ biến:

~~~text
Index-time:
  document title
    -> tokenizer
    -> lowercase
    -> inverted index

Search-time:
  query
    -> tokenizer
    -> lowercase
    -> synonym_graph
    -> query graph
    -> search inverted index
~~~

Ưu điểm:

- Có thể thay synonym rules mà không phải lập chỉ mục lại toàn bộ document khi dùng synonym set/search analyzer được hỗ trợ.
- Không nhân bản mọi biến thể synonym thành term trong inverted index.
- Quy tắc nghiệp vụ được quản lý riêng với dữ liệu gốc.
- Dễ thử nghiệm và rollback bộ synonym.

Elasticsearch khuyến nghị **synonym_graph** cho search analyzer; nếu muốn áp dụng synonyms ở index time thì dùng filter **synonym** theo cơ chế tương ứng, không dùng **synonym_graph** như một index-time filter. Thay đổi synonym index-time thường đòi hỏi reindex để cập nhật term cũ. [Search with synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

### 3.5. Thứ tự token filter có ảnh hưởng tới synonym rules

Ví dụ analyzer:

~~~json
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "vi_synonyms"
  ]
}
~~~

Các filter đứng trước synonym filter cũng được áp dụng khi Elasticsearch phân tích synonym rules. Vì vậy:

- Nếu đặt **lowercase** trước, rule có thể viết hoa/thường không nhất quán mà vẫn được chuẩn hóa theo cùng pipeline.
- Nếu đặt **asciifolding** trước, cần kiểm tra cách rule có dấu được chuyển đổi; synonym entries cũng được xử lý theo filter đứng trước.
- Nếu đặt stop filter trước synonym, một số từ trong rule có thể bị loại bỏ và gây lỗi hoặc thay đổi nghĩa.
- Stemmer trước synonym sẽ stem cả token của rule; chỉ làm vậy nếu synonym dictionary được xây cho cùng dạng stem.
- Một số token filter sinh nhiều token có thể không tương thích khi parse synonym map; đọc tài liệu và thử Analyze API trước khi triển khai.

Đặc biệt, không xếp **ngram**, **word_delimiter_graph** hoặc các filter sinh nhiều biến thể trước synonym graph một cách tùy tiện. Khi cần kết hợp nhánh xử lý phức tạp, xem xét **multiplexer** và test graph đầy đủ. [Synonym graph: token filter ordering](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

## 4. Chịu lỗi chính tả: fuzzy matching làm gì?

### 4.1. Edit distance

Fuzzy matching tìm term gần giống dựa trên khoảng cách chỉnh sửa. Một edit có thể là:

- **Substitution:** thay một ký tự, ví dụ **cat → bat**.
- **Insertion:** thêm một ký tự, ví dụ **bluetooth → bluetoooth**.
- **Deletion:** bỏ một ký tự, ví dụ **bluetooth → bluetooh**.
- **Transposition:** đảo hai ký tự liền kề, ví dụ **samsnug → samsung**.

Elasticsearch dùng khoảng cách chỉnh sửa để tạo các biến thể term. Đây là tìm gần đúng về mặt ký tự; nó không hiểu người dùng định nói khái niệm gì. [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query).

### 4.2. Dùng fuzziness trong match query cho full-text

**match** phân tích văn bản truy vấn trước khi tạo query và hỗ trợ tùy chọn **fuzziness**. Ví dụ:

~~~json
{
  "query": {
    "match": {
      "title.typo": {
        "query": "bluetooh",
        "fuzziness": "AUTO",
        "prefix_length": 1,
        "max_expansions": 25,
        "fuzzy_transpositions": true
      }
    }
  }
}
~~~

Ý nghĩa:

- **fuzziness: AUTO:** Elasticsearch chọn edit distance theo độ dài term.
- **prefix_length: 1:** giữ ký tự đầu tiên nguyên vẹn khi sinh biến thể.
- **max_expansions: 25:** giới hạn số term mở rộng được xét.
- **fuzzy_transpositions: true:** cho phép tính một lần đảo vị trí hai ký tự kề nhau.

Không tăng **max_expansions** vô hạn. Số biến thể lớn, đặc biệt khi **prefix_length=0**, có thể làm truy vấn tốn tài nguyên. Fuzzy matching cũng bị coi là truy vấn expensive; nếu **search.allow_expensive_queries=false**, Elasticsearch từ chối chạy fuzzy query. [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query).

### 4.3. Fuzziness không phải spell correction

Fuzzy query **tìm document có term gần giống**; nó không tự sửa câu nhập của người dùng thành một chuỗi chính tả đúng để hiển thị lại. Nếu giao diện cần gợi ý “Có phải bạn muốn tìm …?”, cần thiết kế chức năng suggestion riêng và chỉ đề xuất khi confidence đủ tốt.

Không nên tự động thay query gốc bằng một term fuzzy đầu tiên mà không xét ngữ cảnh. Một từ sai chính tả có thể gần với nhiều từ khác nhau; kết quả fuzzy chỉ là một tập candidate.

### 4.4. Fuzziness không thay synonym graph

Giả sử người dùng nhập **smartphone**, còn document có **điện thoại**. Hai từ không gần nhau về edit distance, nên fuzzy không giải quyết được. Cần synonym rule.

Ngược lại, người dùng nhập **bluetooh** và document có **bluetooth**: hai term khác nhau một phép xóa/chèn, nên fuzzy có thể giúp; synonym dictionary không nên phải chứa mọi lỗi gõ có thể có.

### 4.5. Fuzzy không áp dụng cho mọi token trong synonym query

Một chi tiết quan trọng: khi **match** phân tích truy vấn và tạo synonym query cho token có synonym hoặc nhiều token ở cùng vị trí, **fuzzy expansion không được áp dụng cho những term đó**. Vì vậy, không nên trộn synonym graph và fuzziness vào một analyzer rồi kỳ vọng mọi synonym đều được fuzzy mở rộng.

Giải pháp thực tế là tạo **một subfield typo riêng** có analyzer bình thường, không có synonym graph, rồi dùng một query branch riêng cho lỗi gõ. Subfield chính dùng synonym graph để giải quyết cách gọi khác nhau; subfield typo dùng fuzzy để chịu lỗi ký tự. [Match query — Fuzziness and synonyms](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).

## 5. Tách các mục tiêu tìm kiếm thành các field

Một document sản phẩm có thể có mapping:

| Field | Mục đích |
|---|---|
| **title** | Full-text search có synonym graph ở search time |
| **title.typo** | Full-text analyzer bình thường, dùng fuzzy fallback |
| **title.folded** | Hỗ trợ truy vấn không dấu sau khi kiểm chứng folding |
| **title.exact** | Exact match/sort trên toàn chuỗi |
| **sku** | Lookup mã nguyên vẹn bằng keyword |
| **category** | Filter/aggregation chính xác |

Cùng một giá trị **title** trong **_source** có thể được index qua nhiều subfield. Không cần gửi nhiều bản title trong JSON nghiệp vụ; multi-fields tạo nhiều cách lập chỉ mục.

### 5.1. Vì sao tách field typo?

Nếu dùng synonym graph cho **title** và bật **fuzziness** trên chính query đó, fuzzy expansion không chạy trên các nhánh synonym theo quy tắc của match query. Tách **title.typo** cho phép:

- **title:** tìm khái niệm qua synonym.
- **title.typo:** tìm term sai chính tả gần giống.
- **title.folded:** hỗ trợ dạng không dấu.
- **title.exact:** so sánh chuỗi nguyên vẹn.

Không phải ứng dụng nào cũng cần cả bốn field. Mỗi subfield tăng chi phí index, storage và ghi. Chỉ thêm khi có query pattern rõ ràng và benchmark cho thấy lợi ích.

### 5.2. Thiết kế chiến lược xếp hạng

Có thể ưu tiên kết quả theo thứ tự:

1. Khớp strict title theo token và synonym.
2. Khớp folded title nếu truy vấn thiếu dấu.
3. Khớp fuzzy title nếu truy vấn có lỗi gõ.
4. Dùng category/brand/availability làm filter, không để metadata không liên quan chi phối relevance.

Một chiến lược thường dùng là **search hai lượt**:

- Lượt đầu dùng strict + synonym + folded với giới hạn latency bình thường.
- Nếu không có kết quả hoặc số kết quả quá ít, chạy lượt fallback có fuzzy với **max_expansions** nhỏ.
- Gộp hoặc hiển thị kết quả fallback với nhãn phù hợp, tránh làm giảm chất lượng kết quả chính.

Có thể kết hợp nhiều nhánh trong một **bool.should**, nhưng phải kiểm tra boost và relevance để fuzzy không lấn át kết quả khớp chính xác.

## 6. Lab REST API: tạo synonym set và index thử nghiệm

Lab sử dụng dữ liệu giả về sản phẩm. Cần một Elasticsearch cluster hỗ trợ Synonyms API, tạo index, Analyze API và Search API. Một số deployment managed/Serverless giới hạn cách nạp synonyms; kiểm tra tài liệu dịch vụ trước khi dùng file-based hoặc inline rules.

### 6.1. Chuẩn bị endpoint

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_vi_synonyms_typo_008"
export SYNONYM_SET="vi-catalog-synonyms-008"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL, log hay tài liệu công khai. Nếu index hoặc synonym set trùng tên đã tồn tại, xác minh quyền sở hữu và chọn tên lab khác; không xóa dữ liệu không rõ nguồn gốc.

### 6.2. Tạo synonym set trước khi tạo index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_synonyms/$SYNONYM_SET" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "synonyms_set": [
      {
        "id": "phone",
        "synonyms": "điện thoại, dien thoai, smartphone, smart phone"
      },
      {
        "id": "laptop",
        "synonyms": "máy tính xách tay, may tinh xach tay, laptop, notebook"
      },
      {
        "id": "headphones",
        "synonyms": "tai nghe, headphone, headphones, headset"
      },
      {
        "id": "coffee",
        "synonyms": "cà phê, ca phe, coffee"
      }
    ]
  }'
~~~

Đây là các rule tương đương hai chiều. Các biến thể không dấu được khai báo rõ để query không dấu có thể mở rộng sang dạng có dấu trong rule. Trong production, chỉ giữ các cặp đã được xác nhận theo catalog; không thêm từ chung chung chỉ vì chúng có liên quan lỏng lẻo.

**Tạo synonym set trước index.** Index tham chiếu một **synonyms_set** không tồn tại có thể rơi vào trạng thái tạo dở và không hoạt động bình thường; phải bảo đảm set có trước khi tạo mapping. [Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

### 6.3. Tạo index với analyzer riêng cho index time và search time

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "vi_synonyms": {
            "type": "synonym_graph",
            "synonyms_set": "vi-catalog-synonyms-008",
            "updateable": true
          }
        },
        "analyzer": {
          "vi_index": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          },
          "vi_search_synonyms": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "vi_synonyms"]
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
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "analyzer": "vi_index",
          "search_analyzer": "vi_search_synonyms",
          "fields": {
            "typo": {
              "type": "text",
              "analyzer": "vi_index",
              "search_analyzer": "vi_index"
            },
            "folded": {
              "type": "text",
              "analyzer": "vi_folded",
              "search_analyzer": "vi_folded"
            },
            "exact": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "sku": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "category": { "type": "keyword" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

Giải thích:

- **vi_index:** index-time analyzer, dùng standard tokenizer và lowercase.
- **vi_search_synonyms:** search-time analyzer, thêm synonym graph để mở rộng query.
- **vi_folded:** subfield chuẩn hóa lowercase/asciifolding, không có synonym và không có fuzzy.
- **title.typo:** subfield dùng analyzer bình thường để fuzzy matching có thể áp dụng cho token.
- **title.exact:** giữ toàn bộ tiêu đề dưới dạng keyword.
- **sku**, **brand**, **category:** metadata chính xác, không dùng full-text synonym.

Synonym set được tạo qua API chỉ dùng cho search-time analyzer. Cấu hình **updateable: true** cho phép analyzer nhận cập nhật của synonym set theo cơ chế được hỗ trợ. [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

**Lưu ý về folding:** asciifolding là phép biến đổi ký tự, không phải bộ xử lý ngữ nghĩa tiếng Việt. Chạy Analyze API cho từng chữ có dấu, đặc biệt **đ**, tên riêng và từ dễ đồng âm, rồi xác định field folded có phù hợp hay không. Không mặc định mọi chữ tiếng Việt đều có dạng ASCII mong muốn.

### 6.4. Kiểm tra token ở field chính

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "ĐIỆN THOẠI Samsung"
  }'
~~~

Field **title** dùng analyzer index-time **vi_index** khi gọi theo mapping field; nó cho biết token lưu trong index, không áp synonym graph ở search time.

Để kiểm tra analyzer synonym search trực tiếp:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_search_synonyms",
    "text": "smart phone"
  }'
~~~

Khi synonym graph tạo nhiều đường token, xem cả **position**, **positionLength** và thông tin graph nếu response cung cấp. Đừng chỉ so mảng token phẳng rồi kết luận phrase query chắc chắn đúng; kiểm tra Search API bằng **match** và document thật.

### 6.5. Kiểm tra folded analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_folded",
    "text": "Cà phê sữa đá"
  }'
~~~

Ghi lại token thực tế. Với các ký tự được ASCII folding hỗ trợ, dạng có dấu có thể được chuyển sang dạng ASCII. Nếu một ký tự như **đ** không được chuyển theo kỳ vọng của ứng dụng, xử lý riêng bằng quy tắc đã kiểm chứng hoặc synonym variants; không tự đoán.

## 7. Nạp corpus thử nghiệm và truy vấn

### 7.1. Ghi document mẫu

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "title": "Điện thoại Samsung Galaxy S24",
    "sku": "SS-S24-001",
    "brand": "Samsung",
    "category": "phones",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "title": "Smartphone Samsung Galaxy S24 Ultra",
    "sku": "SS-S24U-002",
    "brand": "Samsung",
    "category": "phones",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "title": "Tai nghe Bluetooth chống ồn",
    "sku": "AU-BT-003",
    "brand": "AudioLab",
    "category": "audio",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-104?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-104",
    "title": "Headphones Bluetooth noise cancelling",
    "sku": "AU-BT-004",
    "brand": "SoundLab",
    "category": "audio",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-105?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-105",
    "title": "Cà phê sữa đá rang xay",
    "sku": "CF-005",
    "brand": "RoastHouse",
    "category": "coffee",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-106?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-106",
    "title": "Máy tính xách tay Lenovo ThinkPad",
    "sku": "LN-TP-006",
    "brand": "Lenovo",
    "category": "computers",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-107?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-107",
    "title": "Laptop Lenovo ThinkPad",
    "sku": "LN-TP-007",
    "brand": "Lenovo",
    "category": "computers",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-108?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-108",
    "title": "Điện thoại cũ đã qua sử dụng",
    "sku": "USED-008",
    "brand": "Generic",
    "category": "phones",
    "available": false
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Sau refresh, **_count** dự kiến là 8 nếu tất cả thao tác ghi thành công.

### 7.2. Tìm synonym: “điện thoại” khớp “smartphone”

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "điện thoại",
          "operator": "and",
          "auto_generate_synonyms_phrase_query": true
        }
      }
    },
    "_source": ["product_id", "title", "category"],
    "size": 10
  }'
~~~

Kỳ vọng tìm được **p-101, p-102 và p-108**:

- p-101 chứa đúng cụm “điện thoại”.
- p-102 có “Smartphone”, được mở rộng qua synonym rule.
- p-108 có cụm “Điện thoại”.

Nếu muốn chỉ lấy sản phẩm đang bán, thêm **term available=true** trong **bool.filter**; không thay đổi synonym rule để giải quyết điều kiện nghiệp vụ đó.

### 7.3. Tìm bằng cách gọi tiếng Anh

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "smart phone",
          "operator": "and"
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Kỳ vọng có **p-101 và p-102** nhờ rule nhiều từ **smart phone** tương đương với **điện thoại**. Elasticsearch có thể tạo phrase path cho synonym nhiều từ. Nếu thay **auto_generate_synonyms_phrase_query** thành **false**, cách query được tạo thay đổi; hãy đo lại tập hit thay vì giả định kết quả giống nhau.

### 7.4. Tìm máy tính xách tay bằng “notebook”

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "notebook"
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Kỳ vọng **p-106 và p-107** theo rule **máy tính xách tay, may tinh xach tay, laptop, notebook**. Synonym chỉ hoạt động trong search analyzer của field **title**; field **title.typo** không có synonym graph.

### 7.5. Tìm lỗi gõ “bluetooh” bằng fuzzy fallback

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.typo": {
          "query": "bluetooh",
          "fuzziness": "AUTO",
          "prefix_length": 1,
          "max_expansions": 25,
          "fuzzy_transpositions": true
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Kỳ vọng có **p-103 và p-104**, vì cả hai tiêu đề chứa term **bluetooth** gần với lỗi gõ **bluetooh**. Fuzzy query không dùng synonym graph ở **title.typo**, do đó tránh giới hạn fuzzy expansion trên các synonym token.

### 7.6. Tìm không dấu bằng folded field

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Với các token được folding tương ứng, kỳ vọng tìm **p-105**. Hãy xác minh output Analyze API của **vi_folded** trước khi dùng expected result này làm regression contract; nếu ký tự cụ thể không được folding như mong muốn, cần rule hoặc analyzer riêng đã kiểm chứng.

### 7.7. Kết hợp strict, folded và metadata filter

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "should": [
          {
            "match": {
              "title": {
                "query": "dien thoai",
                "boost": 4
              }
            }
          },
          {
            "match": {
              "title.folded": {
                "query": "dien thoai",
                "boost": 2
              }
            }
          }
        ],
        "minimum_should_match": 1,
        "filter": [
          { "term": { "category": "phones" } },
          { "term": { "available": true } }
        ]
      }
    },
    "_source": ["product_id", "title", "category", "available"],
    "size": 10
  }'
~~~

Mẫu này cho phép khớp qua synonym ở field chính và qua dạng folded ở field phụ, đồng thời lọc đúng category và trạng thái. Boost **4** và **2** chỉ là giá trị khởi đầu minh họa; cần đánh giá relevance trên tập truy vấn gán nhãn. Không nên mặc định điểm cao hơn luôn là kết quả tốt hơn.

### 7.8. Khi nào chạy fuzzy fallback?

Một ứng dụng có thể chạy fuzzy sau khi lượt search bình thường trả quá ít kết quả. Ví dụ luồng:

~~~mermaid
flowchart TD
    A["Query người dùng"] --> B["Search strict + synonyms + folded"]
    B --> C{"Đủ kết quả theo UX?"}
    C -->|Có| D["Trả kết quả"]
    C -->|Không| E["Fuzzy fallback trên title.typo"]
    E --> F["Gộp candidate, loại trùng và xếp hạng"]
    F --> D
~~~

Không phải mọi query đều cần fuzzy. Tên thương hiệu, SKU, mã model và truy vấn rất ngắn có thể tạo nhiều false positives; cân nhắc chỉ bật fallback khi query đủ dài, không phải mã định danh và kết quả strict chưa đủ.

## 8. Search-as-you-type khác typo tolerance

Người dùng gõ **sams** và muốn gợi ý **Samsung** là use case **prefix completion**. Người dùng gõ **samsnug** và muốn tìm **Samsung** là **typo tolerance**. Hai trường hợp cần kỹ thuật khác nhau.

Elasticsearch có field type **search_as_you_type**, tạo các subfield shingles và prefix index để phục vụ completion. Query thường dùng **multi_match** kiểu **bool_prefix** trên field gốc và các subfield **_2gram**, **_3gram**. Cơ chế này không tự sửa lỗi chính tả. [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type).

Ví dụ mapping bổ sung:

~~~json
{
  "mappings": {
    "properties": {
      "title_suggest": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      }
    }
  }
}
~~~

Query prefix:

~~~json
{
  "query": {
    "multi_match": {
      "query": "sams g",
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

Đây là ví dụ autocomplete; nếu cần đồng thời hỗ trợ tiếng Việt có dấu/không dấu, hãy kiểm tra analyzer được gán cho field search-as-you-type và kết quả prefix thực tế.

## 9. Thiết kế bộ kiểm thử cho tiếng Việt, synonyms và typo

### 9.1. Golden test cho analyzer

Với mỗi analyzer, lưu:

- ID test và nhóm ngôn ngữ.
- Input chính xác, gồm Unicode code point nếu cần.
- Tên analyzer và version/config hash.
- Danh sách token theo đúng thứ tự.
- Position/positionLength khi có synonym graph.
- Offset khi chức năng highlight phụ thuộc.
- Các trường hợp được phép thay đổi theo phiên bản.

Ví dụ fixture:

~~~yaml
id: VI-SYN-01
field: title
analyzer: vi_search_synonyms
input: "smart phone"
expected_semantics:
  equivalent_phrases:
    - "điện thoại"
    - "dien thoai"
assert:
  query_matches:
    - "p-101"
    - "p-102"
severity: high
~~~

Đây là ví dụ đặc tả ngữ nghĩa. Output token graph chính xác phải được lấy từ Analyze API trên analyzer thật rồi review, không tự dựng snapshot dựa trên ví dụ.

### 9.2. Ma trận truy vấn cần có

| Nhóm | Query | Kết quả cần kiểm chứng |
|---|---|---|
| Tiếng Việt có dấu | **điện thoại** | Tìm title tiếng Việt và synonym đã khai báo |
| Không dấu | **dien thoai** | Tìm theo rule không dấu/folded đã xác nhận |
| Synonym tiếng Anh | **smartphone** | Tìm document có cụm **điện thoại** |
| Synonym nhiều từ | **smart phone** | Phrase expansion giữ đúng vị trí |
| Từ ghép | **máy tính xách tay** | Khớp rule **laptop/notebook** |
| Lỗi xóa ký tự | **bluetooh** | Fuzzy fallback tìm **bluetooth** |
| Lỗi đảo ký tự | Một biến thể đảo hai chữ cạnh nhau | Kiểm tra transpositions |
| Sai nhiều ký tự | Chuỗi rất khác term | Không trả quá nhiều false positives |
| Từ ngắn | **tv**, **pc** | Hạn chế fuzzy vì dễ trùng term |
| SKU | **SS-S24-001** | Exact keyword, không fuzzy tùy tiện |
| Từ không liên quan | **xe đạp** | Không khớp do synonym quá rộng |
| Truy vấn toàn stop word | Theo analyzer có stop filter | Zero terms có hành vi đã định nghĩa |
| Mixed language | **tai nghe noise cancelling** | Kiểm tra token và synonym ở cả hai ngôn ngữ |
| Tên riêng | Tên thương hiệu có dấu/viết hoa | Không bị folding/stemming làm sai |

### 9.3. Đánh giá chất lượng, không chỉ đếm số hit

Một synonym rule tốt có thể tăng recall nhưng cũng làm kết quả kém chính xác nếu từ tương đương không đúng ngữ cảnh. Fuzzy cũng có thể tìm nhiều term gần nhau nhưng sai ý định.

Đo trên một tập query có gán nhãn:

- **Precision@k:** trong top k kết quả, bao nhiêu kết quả có liên quan?
- **Recall@k:** trong số tài liệu liên quan đã gán nhãn, bao nhiêu tài liệu xuất hiện trong top k?
- **NDCG@k/MRR:** kết quả liên quan có nằm ở vị trí phù hợp không?
- **Zero-result rate:** tỷ lệ truy vấn không tìm được kết quả.
- **False-positive rate:** truy vấn không liên quan nhưng lại khớp do synonym/folding/fuzzy.
- **Fallback rate:** bao nhiêu truy vấn phải dùng fuzzy.
- **Latency p95/p99:** fuzzy và synonym có làm truy vấn chậm hơn không?

So sánh ít nhất ba cấu hình: strict baseline, baseline + synonyms, baseline + synonyms + fuzzy fallback. Giữ corpus, shard, mapping và tập query tương đương để phân tích nguyên nhân thay đổi.

## 10. Cập nhật synonym và vận hành an toàn

### 10.1. Synonym set qua API

Synonym set quản lý qua API/Kibana là cách linh hoạt để cập nhật search-time synonyms. Với synonym sets API, các analyzer liên quan có thể tự reload theo cơ chế hỗ trợ. Kiểm thử lại các query chính sau mỗi lần cập nhật, vì thay đổi rule có thể thay đổi tập hit và thứ hạng ngay cả khi document không đổi. [Configure synonyms in Elasticsearch](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

Cập nhật một rule:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_synonyms/$SYNONYM_SET" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "synonyms_set": [
      {
        "id": "phone",
        "synonyms": "điện thoại, dien thoai, smartphone, smart phone"
      },
      {
        "id": "laptop",
        "synonyms": "máy tính xách tay, may tinh xach tay, laptop, notebook"
      },
      {
        "id": "headphones",
        "synonyms": "tai nghe, headphone, headphones, headset"
      },
      {
        "id": "coffee",
        "synonyms": "cà phê, ca phe, coffee"
      },
      {
        "id": "television",
        "synonyms": "tivi, tv, television"
      }
    ]
  }'
~~~

Ví dụ này gửi lại toàn bộ synonym set với một rule mới; không hiểu nó là thao tác append tự động. Hãy đọc API contract của phiên bản triển khai và giữ bản rule source có version trong quy trình quản trị.

### 10.2. File-based synonyms

Nếu dùng **synonyms_path**, file phải được triển khai đồng nhất trên các node liên quan. Với search analyzer có **updateable: true**, sau khi cập nhật file trên mọi node, gọi Reload Search Analyzers API:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_reload_search_analyzers" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Sau reload, tài liệu Elastic lưu ý cần clear request cache để tránh dùng response sinh ra từ phiên bản analyzer cũ. Cách reload này áp dụng cho synonym file đủ điều kiện trong search analyzer; không dùng để cập nhật index-time synonym đã tạo term trong Lucene. [Reload search analyzers API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-reload-search-analyzers).

### 10.3. Kiểm tra synonym rule trước khi phát hành

- Xác nhận mọi synonym set được tham chiếu đã tồn tại.
- Kiểm tra rule có parse được với tokenizer/filter chain.
- Không đưa stop filter trước synonym graph mà chưa kiểm tra tác động.
- Không chain nhiều synonym graph filter; dùng một filter với nhiều sets nếu cần.
- Review các rule tương đương hai chiều và rule ánh xạ một chiều.
- Kiểm tra truy vấn multi-word và negative cases.
- Chạy relevance suite trước và sau thay đổi.
- Có version, audit trail, người duyệt và phương án rollback.

Synonym set có giới hạn rule theo cấu hình cluster; tập quá lớn có thể làm tăng bộ nhớ và gây áp lực khi nạp. Không tạo một synonym set khổng lồ chứa mọi lĩnh vực nếu có thể tách theo domain/index.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Analyze API báo synonym rule parse error | Rule không phù hợp tokenizer/filter đứng trước | Xem analyzer chain, đơn giản hóa rule, kiểm tra từ điển |
| Index tạo dở hoặc không mở được | Tham chiếu synonym set chưa tồn tại | Tạo set trước rồi tạo lại hoặc close/open theo hướng dẫn Elastic |
| **điện thoại** không tìm **smartphone** | Search analyzer chưa dùng synonym graph hoặc mapping sai | Kiểm tra search_analyzer và Analyze API |
| Synonym nhiều từ khớp sai thứ tự | Dùng synonym filter không phù hợp hoặc phrase positions sai | Dùng synonym_graph, kiểm tra graph và match query |
| Fuzzy không tìm được term có synonym | Fuzziness không áp dụng cho synonym query branch | Dùng subfield typo không có synonym graph |
| Fuzzy trả quá nhiều kết quả | Term ngắn, max expansions cao, prefix length thấp | Giới hạn query, tăng prefix length, giảm expansions |
| Truy vấn không dấu vẫn không tìm thấy | Folding không xử lý ký tự cụ thể như kỳ vọng | Chạy Analyze API, thêm synonym variant hoặc field chuyên biệt |
| Tiếng Việt bị tách sai từ ghép | Analyzer không có phân đoạn từ vựng phù hợp | Đánh giá plugin/segmenter, tạo golden fixtures |
| Search latency tăng | Synonym set quá rộng, fuzzy expansions lớn, nhiều field | Profile query, giảm rules/expansions, benchmark |
| Synonym mới chưa thấy tác dụng | Reload chưa đúng, cache cũ, filter không updateable | Kiểm tra cấu hình, reload đủ điều kiện, clear request cache |
| SKU khớp sai do fuzzy | Fuzzy áp dụng lên mã định danh | Dùng keyword exact, tách query path |
| Từ khác nghĩa bị gộp | Folding hoặc synonym quá rộng | Thêm negative tests, thu hẹp rules, boost strict field |

### 11.1. Trình tự chẩn đoán

1. Đọc **GET /{index}/_mapping** để xác nhận field và search analyzer.
2. Đọc **GET /{index}/_settings** để xác nhận tokenizer/filter và synonym set.
3. Chạy Analyze API trên field index-time và search analyzer.
4. Kiểm tra token positions/graph cho synonym nhiều từ.
5. Chạy query match không fuzzy trước.
6. Chạy query fuzzy riêng trên field typo.
7. Kiểm tra **search.allow_expensive_queries**, **max_expansions**, prefix length và latency.
8. Đối chiếu hit IDs với golden query cases và negative tests.
9. Chỉ đổi analyzer hoặc synonym rules sau khi xác định đúng nguồn lỗi.

## 12. Tích hợp Java và Spring Data Elasticsearch

Ở tầng ứng dụng, tách trách nhiệm:

- **Search document/mapping:** xác định field strict, folded, typo, exact và analyzer tương ứng.
- **Synonym management:** quản lý rules theo version, cập nhật qua Synonyms API hoặc cơ chế file được triển khai.
- **Query builder:** tạo nhánh strict/synonym, folded và fuzzy fallback có giới hạn.
- **Relevance evaluation:** theo dõi query ID, hit IDs, latency và feedback.
- **API layer:** không cho client tự gửi synonym rules hoặc bật fuzziness không giới hạn.

Ví dụ DTO:

~~~java
public record ProductSearchDocument(
    String productId,
    String title,
    String sku,
    String brand,
    String category,
    boolean available
) {}
~~~

DTO không thể hiện hết analyzer của Elasticsearch. Mapping phải được quản lý ở index template/schema deployment và kiểm tra bằng **GET /{index}/_mapping**.

### 12.1. Pseudocode chiến lược tìm kiếm

~~~java
SearchResult search(String userQuery, SearchFilters filters) {
    // Lượt 1: full-text với synonym graph + folded field.
    SearchResult primary = searchStrictAndFolded(userQuery, filters);

    if (primary.hasEnoughResults()) {
        return primary;
    }

    // Lượt 2: chỉ khi cần, chạy fuzzy trên field typo riêng.
    SearchResult fallback = searchWithLimitedFuzziness(
        userQuery,
        filters,
        "AUTO",
        1,   // prefix_length
        25   // max_expansions
    );

    return mergeDeduplicateAndRank(primary, fallback);
}
~~~

Đây là **pseudocode**, không phải API Java biên dịch trực tiếp. Cần giới hạn độ dài query, loại trừ SKU/ID, đặt timeout và ghi metric fallback. Không chạy fuzzy fallback cho mọi request nếu không cần thiết.

### 12.2. Những điểm cần xác minh với Spring Data

- Annotation mapping có khớp index template thực tế không?
- Search request đang query field **title**, **title.typo** hay **title.folded**?
- Query builder có truyền **fuzziness**, **prefix_length**, **max_expansions** đúng không?
- Synonym graph chỉ nằm trong search analyzer?
- Khi thay synonym set, ứng dụng có cần clear cache ở tầng riêng không?
- Có integration test gửi request tới đúng phiên bản Elasticsearch/client đang chạy không?

API Java/Spring Data thay đổi theo phiên bản; dùng REST request trong lab làm contract dễ kiểm chứng trước khi bọc bằng repository hoặc query builder.

## 13. Hiệu năng, bảo mật và giới hạn

### 13.1. Kiểm soát fuzzy

Fuzzy query tạo nhiều term expansion; chi phí tăng theo độ rộng từ điển, độ dài query, **max_expansions**, **prefix_length** và số shard. Hãy:

- Giới hạn độ dài query và số token fuzzy.
- Không fuzzy trên SKU, email, ID hoặc mã có quy tắc exact.
- Dùng max_expansions bảo thủ.
- Đặt prefix_length phù hợp với dữ liệu.
- Chỉ bật fallback khi strict search thiếu kết quả.
- Đo p95/p99 và theo dõi tỷ lệ fallback.
- Kiểm tra search.allow_expensive_queries của cluster.

### 13.2. Kiểm soát synonym

- Không nhận synonym rule tùy ý trực tiếp từ request người dùng.
- Quản lý rule qua pipeline có review, version và audit.
- Giới hạn số rule và kích thước mỗi set.
- Tránh synonym quá rộng làm thay đổi ý nghĩa hoặc tạo nhiều nhánh query.
- Không dùng dữ liệu riêng tư hoặc thông tin nhạy cảm làm synonym dictionary.
- Tách set theo lĩnh vực khi cần để dễ kiểm soát.

### 13.3. Không nhầm query parser với full-text search

**query_string** cho phép cú pháp toán tử, dấu ngoặc và field syntax; không nên đưa nguyên văn input người dùng vào query_string nếu không có parser/escaping phù hợp. Với search box thông thường, **match**, **multi_match**, **bool** và các filter được xây từ tham số đã xác thực thường dễ kiểm soát hơn.

### 13.4. Fuzzy và synonym không thay bảo mật

Filter **tenant_id**, **owner_id** và quyền truy cập phải được backend tin cậy áp dụng. Người dùng không được tự bỏ filter hoặc chỉ định field nội bộ. Search relevance và typo tolerance không phải cơ chế phân quyền.

## 14. Bài tập tự kiểm tra

1. Vì sao tokenizer standard không tự bảo đảm coi “điện thoại” là một từ duy nhất?
2. Khác nhau giữa equivalent synonym rule **A, B** và explicit mapping **A => B** là gì?
3. Vì sao synonym_graph phù hợp hơn synonym filter thường khi rule chứa cụm nhiều từ?
4. Vì sao synonym graph thường được đặt ở search analyzer thay vì index analyzer?
5. Nếu đặt stop filter trước synonym graph, rule có thể bị ảnh hưởng thế nào?
6. Tại sao thay đổi synonym set search-time có thể không cần reindex, còn thay index-time synonym thường cần reindex?
7. Vì sao fuzzy matching không giải quyết được query “smartphone” khi document chỉ chứa “điện thoại”?
8. Vì sao fuzzy expansion không áp dụng cho những token được phân tích thành synonym query?
9. Thiết kế mapping multi-fields gồm **title**, **title.typo**, **title.folded** và **title.exact**; giải thích nhiệm vụ từng field.
10. Viết Query DSL tìm “bluetooh” với fuzziness AUTO, prefix_length 1 và max_expansions 25.
11. Vì sao không nên bật fuzzy trên SKU **SS-S24-001**?
12. Tạo ba negative test cho synonym “điện thoại” để bảo đảm nó không mở rộng thành “máy tính”, “máy tính bảng” hoặc “loa”.
13. Với dữ liệu tiếng Việt, làm thế nào xác minh chữ **đ** có được folding thành **d** trong analyzer cụ thể?
14. Phân biệt autocomplete prefix “sams” với lỗi chính tả “samsnug”; công nghệ nào phù hợp?
15. Đề xuất cách đo precision@10, recall@10, NDCG, fallback rate và p95 latency trước/sau khi bật synonyms/fuzzy.

## 15. Checklist trước khi phát hành

- [ ] Đã xác định analyzer/tokenizer phù hợp với tiếng Việt và dữ liệu hỗn hợp.
- [ ] Đã kiểm tra token trên dữ liệu có dấu, không dấu, từ ghép, tiếng Anh, số và mã.
- [ ] Đã phân biệt strict, folded, typo và exact fields.
- [ ] Synonym rules được review về ý nghĩa hai chiều/một chiều.
- [ ] Rule nhiều từ dùng synonym_graph trong search analyzer.
- [ ] Synonym set tồn tại trước khi tạo index tham chiếu.
- [ ] Filter order được kiểm tra; đặc biệt lowercase, folding, stop và stemming.
- [ ] Fuzzy chạy trên field không có synonym graph khi cần fuzzy expansion.
- [ ] Có giới hạn max_expansions, prefix_length, query length và timeout.
- [ ] SKU/ID/email không bị fuzzy hoặc folding ngoài chính sách.
- [ ] Có positive và negative tests cho synonyms/folding/fuzzy.
- [ ] Có golden analyzer tests và search integration tests.
- [ ] Đã đánh giá precision, recall, NDCG, zero-result và false positives.
- [ ] Đã đo p95/p99 và tỷ lệ fallback khi tải đại diện.
- [ ] Synonym update có version, audit, validation và rollback.
- [ ] Đã kiểm tra khả năng hỗ trợ plugin trên deployment thật.
- [ ] Đã có kế hoạch reindex nếu thay đổi index-time analyzer hoặc plugin.
- [ ] Tenant/permission filters được backend thực thi độc lập với search query.

## 16. Tài liệu tham khảo chính thức

- [Elasticsearch — Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins): plugin phân tích văn bản chính thức và cộng đồng.
- [Elasticsearch — ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): hỗ trợ Unicode, normalization và phân tích đa ngôn ngữ.
- [Elasticsearch — Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter): synonym nhiều từ, graph, rule parsing và token filter ordering.
- [Elasticsearch — Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms): tạo synonym sets, search-time/index-time và cách cập nhật.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text analysis, synonym expansion và fuzziness.
- [Elasticsearch — Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query): edit distance, expansions, prefix length và chi phí.
- [Elasticsearch — Search-as-you-type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): prefix/infix completion và bool_prefix.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): kiểm tra token stream.
- [Elasticsearch — Reload search analyzers](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-reload-search-analyzers): reload synonym files đủ điều kiện.

**Ghi nhớ:** tìm kiếm tiếng Việt tốt cần tách rõ ba việc: analyzer xử lý token, synonym mở rộng cách gọi theo nghiệp vụ, và fuzzy chịu lỗi ký tự. Dùng synonym graph ở search time cho cụm nhiều từ, tách field typo để fuzzy không bị giới hạn bởi synonym query, giữ exact field cho mã và đo relevance trên bộ query có gán nhãn. Đừng chọn analyzer chỉ vì tên nghe phù hợp; hãy xác minh token, hit IDs và chất lượng xếp hạng trên dữ liệu thật.
