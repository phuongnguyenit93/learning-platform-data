# Synonym, synonym_graph và quản lý tập từ đồng nghĩa

## 1. Vì sao Elasticsearch cần từ đồng nghĩa trong tìm kiếm?

Một cửa hàng có document tên **“Máy tính xách tay văn phòng”**, nhưng người dùng lại nhập **“laptop”**. Một khách khác nhập “tai nghe BT” trong khi tên sản phẩm là “Tai nghe Bluetooth”. Nếu analyzer chỉ tách từ, chuyển chữ thường hoặc bỏ dấu, các từ khác nhau về mặt ký tự vẫn có thể không khớp nhau. Kết quả là hệ thống bỏ sót tài liệu có liên quan mặc dù người dùng và người bán đang nói về cùng một loại sản phẩm.

**Synonym (từ đồng nghĩa)** là quy tắc giúp analyzer chuyển hoặc mở rộng một cách diễn đạt sang những cách diễn đạt khác. Nó có thể xử lý viết tắt, thuật ngữ chuyên ngành, biến thể cách viết hoặc cụm nhiều từ. Trong Elasticsearch, các quy tắc này thường được thực thi thông qua **token filter** trong quá trình phân tích văn bản.

Ví dụ theo ngữ cảnh catalog máy tính:

| Người dùng nhập | Cách gọi trong tài liệu | Quy tắc có thể khai báo |
|---|---|---|
| `laptop` | `máy tính xách tay` | `laptop, may tinh xach tay` |
| `tai nghe bt` | `tai nghe bluetooth` | `tai nghe bt, tai nghe bluetooth` |
| `smartphone` | `điện thoại thông minh` | `smartphone, dien thoai thong minh` |
| `pc` | `personal computer` | `pc, personal computer` |

Các quy tắc trên **phụ thuộc domain**. Chẳng hạn, “pc” có thể mang nghĩa khác ngoài lĩnh vực máy tính; “điện thoại” và “smartphone” không phải lúc nào cũng tương đương. Không nên coi danh sách từ đồng nghĩa là từ điển ngôn ngữ tổng quát có thể áp dụng nguyên xi cho mọi ứng dụng.

Bài thuộc chương **Phân tích văn bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Kiến thức liên kết trực tiếp với mappings, analyzer, Query DSL, relevance scoring và khả năng tìm kiếm trong ứng dụng Java/Spring Data Elasticsearch. Từ đồng nghĩa cũng có tác động vận hành vì tập quy tắc có thể cần thay đổi mà không làm gián đoạn hệ thống.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa token filter `synonym` và `synonym_graph`.
2. Phân biệt từ đồng nghĩa một token và nhiều token, quy tắc hai chiều và quy tắc có hướng.
3. Chọn mở rộng synonym ở **search time** hoặc **index time** theo nhu cầu.
4. Tạo và cập nhật synonym set bằng Elasticsearch API, hoặc quản lý qua file và reload search analyzer.
5. Cấu hình analyzer đúng thứ tự token filter, kiểm chứng với `_analyze` và Query DSL.
6. Quản lý chất lượng relevance, phiên bản bộ từ, lỗi rule và rủi ro vận hành.

## 2. Synonym nằm ở đâu trong pipeline phân tích văn bản?

Elasticsearch xử lý văn bản bằng một **analyzer**, thường gồm các thành phần:

1. **Character filters (tùy chọn):** biến đổi chuỗi ký tự trước khi tách token.
2. **Tokenizer:** phân chia văn bản thành token.
3. **Token filters:** chuẩn hóa hoặc biến đổi chuỗi token, ví dụ `lowercase`, `asciifolding`, `stop` và `synonym_graph`.

```text
                Chuỗi đầu vào
                       |
                char filters
                       |
                  tokenizer
                       |
                  lowercase
                       |
                 asciifolding
                       |
                 synonym_graph
                       |
              Chuỗi / đồ thị token
                       |
             Query DSL sử dụng token
```

Ví dụ với câu `"Máy tính xách tay"`, một analyzer dùng tokenizer `standard`, `lowercase` và `asciifolding` có thể tạo các token tương đương dạng không dấu `may`, `tinh`, `xach`, `tay`. Nếu có quy tắc `laptop, may tinh xach tay`, analyzer dùng synonym ở lúc search có thể diễn giải `laptop` tương ứng với một **đường đi nhiều token**. Điều này rất quan trọng với truy vấn cụm từ.

Phần `settings.analysis.filter` dùng để khai báo token filter; phần `settings.analysis.analyzer` dùng để kết hợp chúng thành analyzer; phần `mappings.properties.<field>` chọn analyzer cho từng field.

Không phải mọi loại truy vấn đều dùng analyzer. `match` và `match_phrase` trên field `text` thường phân tích chuỗi truy vấn, còn `term` không phân tích lại giá trị như `match`. Vì vậy, thêm synonym không có nghĩa mọi `term` query hoặc filter trên `keyword` tự động nhận diện các biến thể.

## 3. Phân biệt `synonym` và `synonym_graph`

Elasticsearch cung cấp hai token filter liên quan:

| Tiêu chí | `synonym` | `synonym_graph` |
|---|---|---|
| Mục đích | Xử lý quy tắc từ đồng nghĩa trong chuỗi token thông thường | Xử lý từ đồng nghĩa và **cụm nhiều token** bằng đồ thị token |
| Một từ ↔ một từ | Có thể dùng | Có thể dùng |
| Một từ ↔ nhiều từ | Có thể khai báo nhưng có giới hạn biểu diễn cấu trúc token | Thiết kế để biểu diễn đúng đường đi nhiều token |
| Vị trí phù hợp | Có thể dùng khi lập chỉ mục, hoặc cho trường hợp search tương ứng | **Nên dùng trong search analyzer** |
| Độ chính xác với phrase query | Có thể không bảo toàn đầy đủ quan hệ vị trí của cụm nhiều từ | Có thể bảo toàn nhiều đường đi và độ dài token để hỗ trợ phrase query |
| Khi cần thay đổi rule thường xuyên | Ưu tiên search-time, tránh reindex | Thường là lựa chọn ưu tiên cho search-time synonyms |

**Điểm phân biệt quan trọng:** `synonym_graph` tạo ra một **token graph**, trong đó một cách diễn đạt có thể đi qua nhiều token tương đương với một cách diễn đạt khác. Elasticsearch có thể tận dụng thông tin graph khi xây dựng truy vấn. `synonym_graph` được thiết kế để dùng **ở search time**; khi chủ ý áp dụng đồng nghĩa trong quá trình index, tài liệu Elasticsearch hướng dẫn dùng `synonym`.

Ví dụ quy tắc:

```text
laptop, may tinh xach tay
```

Một truy vấn `laptop` có thể mở rộng sang đường đi:

```text
       +-------- laptop ---------+
START -+                         +-> END
       +-- may -- tinh -- xach -- tay --+
```

Đây là hình khái niệm, **không phải ảnh chụp token output chính xác** từ một phiên bản Elasticsearch cụ thể. Những trường như `position` và `positionLength` giúp diễn giải graph. Nếu ứng dụng có synonym nhiều từ, chỉ nhìn danh sách token dạng phẳng có thể khiến bạn bỏ sót lỗi về vị trí và phrase matching.

### Có phải cứ dùng `synonym_graph` thì mọi query đều nhận đúng cụm từ?

Không. Tác dụng của graph còn phụ thuộc **kiểu truy vấn**, analyzer thực sự dùng ở query time, filter đứng trước/sau synonym và cách Elasticsearch xây dựng truy vấn. Ví dụ `match_phrase` có thể sử dụng đường đi token thích hợp, trong khi `term` trên field `keyword` vẫn xử lý theo giá trị nguyên. Phải kiểm tra đúng truy vấn người dùng sẽ chạy, không dừng lại ở việc `_analyze` trả nhiều token.

## 4. Cú pháp tập từ đồng nghĩa

Elasticsearch hỗ trợ các dạng quy tắc, phổ biến nhất là **Solr format**; một số nơi còn sử dụng **WordNet format**. Với catalog sản phẩm và nhiều ứng dụng nghiệp vụ, Solr format thường dễ quản lý và review hơn.

### 4.1. Equivalent synonyms: những cách diễn đạt tương đương

Các cách diễn đạt được phân tách bằng dấu phẩy:

```text
laptop, may tinh xach tay
pc, personal computer
tai nghe bt, tai nghe bluetooth
```

Với `expand: true` (giá trị mặc định thông dụng), quy tắc tương đương có thể tạo các hướng mở rộng giữa những mục trong cùng nhóm. Điều đó giúp query dùng bất kỳ cách diễn đạt nào có cơ hội khớp các cách còn lại.

Tuy nhiên, mở rộng hai chiều có thể giảm **precision** nếu hai khái niệm chỉ tương tự, không thực sự đồng nghĩa. Chẳng hạn, không nên gộp `laptop`, `computer` và `server` thành một nhóm tương đương chỉ vì đều thuộc nhóm thiết bị tin học.

### 4.2. Explicit synonyms: thay thế có hướng

Dấu mũi tên `=>` biểu diễn ánh xạ có hướng:

```text
notebook pc => laptop
dien thoai di dong => dien thoai
tai nghe bt => tai nghe bluetooth
```

Quy tắc `notebook pc => laptop` nói rằng cụm bên trái được ánh xạ sang cụm bên phải theo cơ chế của filter. **Không tự suy ra chiều ngược lại**. Nếu cần hai chiều, phải thiết kế rule hoặc nhóm tương đương phù hợp.

Quy tắc có hướng thường hữu ích khi:

- Chuyển viết tắt hoặc cách viết lỗi về thuật ngữ chuẩn.
- Giữ thương hiệu/model và các mã riêng biệt không bị mở rộng quá mức.
- Kiểm soát những truy vấn nào được phép mở rộng để giảm false positives.

### 4.3. `expand`, `lenient` và định dạng rule

| Thuộc tính | Ý nghĩa thực tế |
|---|---|
| `expand: true` | Mở rộng các nhóm equivalent synonyms theo nhiều hướng. |
| `expand: false` | Chọn mục đầu làm biểu diễn chuẩn cho nhóm tương đương; phù hợp cách chuẩn hóa nhưng ảnh hưởng hành vi truy vấn. |
| `lenient: true` | Bỏ qua một số rule không parse được thay vì làm quá trình nạp lỗi; có thể khiến rule quan trọng bị bỏ sót âm thầm. |
| `lenient: false` | Báo lỗi khi gặp rule không hợp lệ theo cơ chế parser; phù hợp với validation nghiêm ngặt. |

Mặc định của `lenient` liên quan tới giá trị `updateable` và phiên bản; nên khai báo rõ trong cấu hình khi cần vận hành dự đoán được. Với workflow có test rule trước khi xuất bản, thường nên ưu tiên phát hiện lỗi sớm thay vì lặng lẽ bỏ rule.

Đừng để một dòng rule chứa nhiều ánh xạ `=>` liên tiếp theo cú pháp không hợp lệ, ví dụ `a => b => c`. Đối với từ điển lớn, hãy quản lý mỗi rule với **ID ổn định**, người sở hữu và test case đi kèm.

## 5. Search-time synonyms hay index-time synonyms?

Việc áp dụng đồng nghĩa ở giai đoạn nào quyết định khả năng cập nhật và ý nghĩa của dữ liệu đã index.

### 5.1. Index-time: mở rộng khi ghi document

```text
Nguồn: "Laptop học tập"
   |
Index analyzer + synonym
   |
Lucene index lưu token đã mở rộng/chuẩn hóa
   |
Search analyzer phân tích query
```

Ưu điểm có thể gồm việc các truy vấn đơn giản khớp những token đã mở rộng mà không cần query analyzer mở rộng tiếp. Nhưng nó mang nhiều đánh đổi:

- Mở rộng token làm tăng footprint và có thể làm phức tạp scoring.
- Đổi rule **không tự sửa token của document đã index**.
- Muốn toàn bộ dữ liệu cũ tuân theo bộ rule mới, thường phải **reindex** hoặc lập chỉ mục lại document.
- Đối với synonym nhiều token, `synonym` ở index time không biểu diễn đầy đủ graph như `synonym_graph` trong search analyzer.

Đây thường không phải lựa chọn mặc định cho từ điển nghiệp vụ liên tục thay đổi.

### 5.2. Search-time: mở rộng khi phân tích truy vấn

```text
Index document:
  title = "Máy tính xách tay"
       |
  index analyzer cơ bản
       |
  tokens: may, tinh, xach, tay

Search:
  query = "laptop"
       |
  search analyzer + synonym_graph
       |
  graph có nhánh "laptop" / "may tinh xach tay"
       |
  Query DSL tìm trên token đã index
```

Search-time synonyms thường phù hợp hơn khi:

1. Tập từ đồng nghĩa được cải thiện thường xuyên dựa trên log tìm kiếm, sản phẩm mới hoặc thuật ngữ ngành.
2. Cần hỗ trợ nhiều từ trong một cụm.
3. Muốn thay đổi rule mà **không reindex toàn bộ document**.
4. Muốn áp dụng chiến lược synonym khác nhau cho các field/query trong cùng index.

Nhược điểm là query có thể nở thành nhiều nhánh, tăng chi phí phân tích, xây query, CPU hoặc ảnh hưởng relevance. Cần giới hạn expansion và đo p95/p99 thay vì thêm vô hạn rule để tối ưu recall.

### Bảng quyết định

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Từ viết tắt và cụm nhiều từ trong ô search | `synonym_graph` ở search analyzer | Giữ thông tin graph và dễ cập nhật. |
| Từ điển thay đổi hàng tuần | Managed synonym set + search analyzer | Thay đổi mà không cần reindex dữ liệu đã lưu. |
| Bộ từ bất biến, yêu cầu index-time đặc biệt | `synonym` ở index analyzer sau khi cân nhắc | Chấp nhận chi phí reindex khi thay đổi. |
| Exact filter theo SKU, ID, category | `keyword`/`term`, không mở rộng synonym tùy tiện | Tránh match sai mã và giá trị cấu trúc. |
| Tìm tương đồng ngữ nghĩa ngoài phạm vi thuật ngữ cố định | Vector/semantic search hoặc hybrid search | Synonym rules không hiểu mọi ý định và ngữ cảnh. |

## 6. Ba cách quản lý nguồn rule

Elasticsearch có thể lấy rule từ **inline definition**, **file** hoặc **Synonyms Management API**.

| Cách | Ví dụ cấu hình | Ưu điểm | Hạn chế |
|---|---|---|---|
| Inline | `"synonyms": ["pc, personal computer"]` | Dễ làm lab/POC | Rule gắn vào cấu hình analyzer, khó quản lý thay đổi lớn. |
| File | `"synonyms_path": "analysis/catalog.txt"` | Có thể quản lý file qua quy trình triển khai | Phải phân phối file đúng các node, reload search analyzer; tùy cách triển khai cloud. |
| Synonym set API | `"synonyms_set": "catalog-vi"` | Quản trị qua API/Kibana, cập nhật rule và reload tự động cho search analyzers dùng set | Phụ thuộc phiên bản, quyền quản trị và trạng thái synonym set. |

### 6.1. Inline rule

Ví dụ khai báo filter đơn giản:

```json
{
  "analysis": {
    "filter": {
      "catalog_synonyms": {
        "type": "synonym_graph",
        "synonyms": [
          "laptop, may tinh xach tay",
          "tai nghe bt, tai nghe bluetooth"
        ]
      }
    }
  }
}
```

Đây là phần `settings.analysis` trong cấu hình index, không phải một REST request độc lập. Ví dụ phù hợp khi học, test hoặc bộ rule nhỏ hầu như không thay đổi.

### 6.2. File rule

Ví dụ file cấu hình trên data node có đường dẫn tương đối từ thư mục config của Elasticsearch:

```text
analysis/catalog-synonyms.txt
```

Nội dung file:

```text
laptop, may tinh xach tay
tai nghe bt, tai nghe bluetooth
smartphone, dien thoai thong minh
```

Và filter:

```json
{
  "type": "synonym_graph",
  "synonyms_path": "analysis/catalog-synonyms.txt",
  "updateable": true
}
```

File phải sẵn có ở **mọi data node liên quan** và nên được đồng bộ cả đến node có thể nhận shard sau relocation. Khi sửa file, cần thực hiện reload search analyzers theo quy trình ở mục 10. Không suy từ việc file được thay trên một máy rằng toàn cluster đã nạp phiên bản mới.

### 6.3. Synonym set API

Từ Elasticsearch 8.10, Synonyms Management API cho phép tạo và sửa tập rule; khả năng và giới hạn cụ thể phải được đối chiếu theo phiên bản triển khai. Với dòng Elasticsearch hiện đại, cách này thường thuận tiện nhất cho synonym ở search time.

Tài khoản quản trị cần quyền cluster `manage_search_synonyms`. Tài khoản ứng dụng tìm kiếm thông thường không cần và thường không nên được cấp quyền sửa synonym.

**Thứ tự thực hiện bắt buộc trong lab dùng managed set:** tạo synonym set **trước**, sau đó mới tạo index/analyzer tham chiếu nó. Tham chiếu set không tồn tại có thể khiến index ở trạng thái tạo dở và không hoạt động, cần xử lý phục hồi riêng.

## 7. Thực hành REST: tạo synonym set và analyzer tìm kiếm

Ví dụ minh họa một catalog tiếng Việt. Chạy trong Kibana Dev Tools ở cluster thử nghiệm có hỗ trợ Synonyms API (Elasticsearch 8.10+). Các tên `catalog-synonym-lab` và `catalog-vi-synonyms-lab` dùng riêng để tránh đụng tài nguyên hiện có.

### Bước 1 — Tạo managed synonym set

```http
PUT /_synonyms/catalog-vi-synonyms-lab
{
  "synonyms_set": [
    {
      "id": "computer-laptop",
      "synonyms": "laptop, may tinh xach tay"
    },
    {
      "id": "headphone-bluetooth",
      "synonyms": "tai nghe bt, tai nghe bluetooth"
    },
    {
      "id": "smartphone",
      "synonyms": "smartphone, dien thoai thong minh"
    }
  ]
}
```

Các rule được viết dạng không dấu để dễ quan sát, còn analyzer bên dưới đặt `asciifolding` **trước** synonym filter. Trong thực tế, có thể lưu rule có dấu nếu pipeline phân tích rule và query được thiết kế/kiểm tra tương ứng.

Khi chạy lại `PUT /_synonyms/<set-id>` để cập nhật một set, chú ý ngữ nghĩa thay thế toàn bộ tập quy tắc theo mặc định của API hiện hành. Đừng gửi chỉ một rule nếu bạn muốn giữ nguyên các rule còn lại; dùng API cập nhật rule theo ID khi cần chỉnh riêng một quy tắc.

### Bước 2 — Tạo index và hai analyzer khác nhau

```http
PUT /catalog-synonym-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "catalog_synonym_graph": {
          "type": "synonym_graph",
          "synonyms_set": "catalog-vi-synonyms-lab",
          "updateable": true,
          "lenient": false
        }
      },
      "analyzer": {
        "catalog_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "catalog_search_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonym_graph"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "catalog_index_analyzer",
        "search_analyzer": "catalog_search_analyzer",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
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

Giải thích:

- `catalog_index_analyzer` chỉ tách từ, chuyển chữ thường và bỏ dấu. **Không mở rộng synonym lúc index**.
- `catalog_search_analyzer` dùng thêm `synonym_graph`, xử lý các cách diễn đạt ở query time.
- `search_analyzer` trên field `title` quyết định analyzer mặc định cho phần lớn full-text queries tìm trong field ấy.
- `title.raw` phục vụ exact match/aggregation, không cần synonym.
- `updateable: true` nằm trong filter dùng **chỉ ở search analyzer**.
- `lenient: false` giúp phát hiện rule không hợp lệ khi parse/reload theo ngữ nghĩa tương ứng; các rule lab phải hợp lệ.
- `number_of_replicas: 0` chỉ dành cho môi trường học tập một node.

### Bước 3 — Kiểm tra từng analyzer với `_analyze`

```http
POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_index_analyzer",
  "text": "laptop"
}

POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "laptop",
  "explain": true
}
```

Kỳ vọng analyzer đầu chỉ cho token dạng `laptop`. Analyzer search có thể biểu diễn thêm đường đi `may tinh xach tay` theo synonym graph, cùng metadata vị trí/độ dài token. Cần quan sát cấu trúc phản hồi thay vì giả định output giống một danh sách phẳng với thứ tự cố định.

Thử thêm:

```http
POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "tai nghe bt"
}

POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "máy tính xách tay"
}
```

Trong cấu hình trên, `asciifolding` đặt trước synonym graph nên dữ liệu có dấu và rule không dấu được xử lý theo một chiến lược chuẩn hóa thống nhất. `_analyze` kiểm tra pipeline; bước tiếp theo phải kiểm tra Query DSL để biết kết quả tìm kiếm có thật sự khớp theo mục tiêu hay không.

### Bước 4 — Index document mẫu

```http
POST /catalog-synonym-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"sku":"LP-1001","title":"Máy tính xách tay văn phòng","category":"computer","price_vnd":14900000}
{"index":{"_id":"p-1002"}}
{"sku":"HP-1002","title":"Tai nghe Bluetooth chống ồn","category":"headphone","price_vnd":1290000}
{"index":{"_id":"p-1003"}}
{"sku":"PH-1003","title":"Điện thoại thông minh màn hình lớn","category":"phone","price_vnd":7990000}
{"index":{"_id":"p-1004"}}
{"sku":"MS-1004","title":"Chuột có dây","category":"accessory","price_vnd":250000}
```

`_bulk` nhận **NDJSON**: mỗi dòng action và document là một JSON object; body gửi thật cần newline cuối. Phản hồi phải được kiểm tra `errors` và từng phần tử `items`, vì một item lỗi không khiến tất cả item khác bị rollback. `refresh=wait_for` giúp bài lab tìm thấy các ghi thành công sau khi request hoàn tất.

### Bước 5 — Search bằng từ tương đương

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Document `p-1001` có tên “Máy tính xách tay văn phòng” là ứng viên được mong đợi, mặc dù không chứa chữ `laptop` trong `_source.title`. Điều này xảy ra vì query được phân tích bằng `catalog_search_analyzer` và có thể mở rộng sang cụm `may tinh xach tay` đã index.

Thử tìm bằng một cụm nhiều token:

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "match_phrase": {
      "title": "tai nghe bt"
    }
  }
}
```

Với `synonym_graph`, truy vấn phrase có cơ sở để khớp cụm tương đương “tai nghe bluetooth”. Mức độ phù hợp và cách tạo query có thể chịu ảnh hưởng của analyzer, position và phiên bản; chạy lệnh thật và kiểm tra hit là bước xác minh cuối.

### Bước 6 — So sánh với exact match

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "term": {
      "title.raw": "laptop"
    }
  }
}
```

Truy vấn trên `title.raw` **không được mở rộng** theo synonym search analyzer của `title`. Vì các document mẫu không có tên nguyên vẹn bằng `"laptop"`, thường sẽ trả 0 hit. Đây là một phép thử hữu ích để phân biệt **full-text query analysis** và **exact keyword filter**.

### Bước 7 — Kiểm tra phần mapping và settings

```http
GET /catalog-synonym-lab/_mapping

GET /catalog-synonym-lab/_settings

GET /_synonyms/catalog-vi-synonyms-lab
```

Từ phản hồi, kiểm tra `search_analyzer`, tên `synonyms_set` và các rule thực tế. Đừng đoán rằng một tên filter đang được dùng chỉ vì nó xuất hiện trong settings; phải xem field/query trỏ đến analyzer nào.

## 8. Thứ tự token filters quyết định nghĩa của rule

Analyzer áp dụng filter **theo thứ tự** trong danh sách. Elasticsearch cũng sử dụng các filter đứng trước synonym filter khi phân tích các vế của rule. Vì vậy, đặt `lowercase`, `asciifolding`, `stemmer`, `stop`, `ngram` hoặc `word_delimiter_graph` ở đâu là một quyết định thực sự ảnh hưởng đến kết quả.

### 8.1. Lowercase và asciifolding trước synonym

Ví dụ:

```json
{
  "filter": [
    "lowercase",
    "asciifolding",
    "catalog_synonym_graph"
  ]
}
```

Ưu điểm: query `"Laptop"` được chuẩn hóa thành `laptop`; rule có thể viết ở dạng chữ thường; từ tiếng Việt có dấu có thể được chuẩn hóa tương ứng. Tuy nhiên, chuẩn hóa quá mạnh có thể gộp hai từ khác nghĩa hoặc làm giảm precision. Hãy đánh giá trên tập truy vấn thực tế.

### 8.2. Stop words đứng trước hoặc sau synonym

Nếu đặt `stop` **trước** synonym filter, các stop word có thể bị loại ngay cả khi chúng là thành phần của rule nhiều token. Một rule như `"state of the art"` có thể bị thay đổi cấu trúc hoặc trở thành không hợp lệ khi các từ `of`, `the` bị xóa.

Nếu đặt `stop` **sau** synonym filter, những token được sinh ra từ việc mở rộng có thể lại bị xóa, làm thay đổi kết quả truy vấn. Với `lenient:false`, rule không hợp lệ có thể gây lỗi reload hoặc lỗi mở index; với `lenient:true`, một số rule bị bỏ qua làm recall giảm ngoài dự kiến.

**Không có một thứ tự stop/synonym đúng cho mọi domain.** Cần thử `_analyze` và các truy vấn quan trọng, đặc biệt khi rule chứa cụm nhiều từ hoặc tên thương hiệu.

### 8.3. Multi-token filters và lỗi stacked positions

Một số token filter như `ngram`, `word_delimiter_graph` hoặc `multiplexer` có thể tạo nhiều token ở cùng vị trí; khi được áp dụng trước synonym filter, quá trình parse các rule có thể thất bại hoặc hoạt động không như kỳ vọng. Không nên xếp toàn bộ filter có sẵn vào cùng một analyzer rồi hy vọng chúng cộng tác đúng.

Nếu cần cả synonym và biến thể n-gram/ngắt từ, có thể thiết kế **nhiều field hoặc subfield với analyzer khác nhau**, hoặc xem giải pháp phân nhánh như `multiplexer` theo hướng dẫn phiên bản đang dùng. Cần đánh giá kết quả query và chi phí index/search cho từng nhánh.

## 9. Phân biệt synonym với stemming, typo tolerance và semantic search

| Kỹ thuật | Vấn đề chính | Ví dụ |
|---|---|---|
| Lowercase/asciifolding | Khác biệt chữ hoa/thường và dấu | `Laptop` ↔ `laptop`; `phím` ↔ `phim` |
| Stemming/lemmatization | Các dạng hình thái của một từ | `running` ↔ `run` trong ngữ cảnh tiếng Anh |
| Synonym rules | Khác cách gọi, viết tắt, thuật ngữ tương đương | `laptop` ↔ `máy tính xách tay` |
| Fuzzy query | Sai khác ký tự do gõ nhầm | `lapotp` gần với `laptop` |
| Prefix/edge n-gram | Tìm kiếm khi nhập chưa hết từ | `lap` gợi ý `laptop` |
| Vector/semantic search | Ý nghĩa gần nhau vượt khỏi những rule tường minh | “máy dành cho làm việc di động” gần tài liệu laptop |

Không nên tạo hàng nghìn synonym rules chỉ để sửa lỗi chính tả hoặc để thay thế semantic search. Các kỹ thuật có thể kết hợp trong một chiến lược hybrid, nhưng cần phân biệt **mở rộng recall có kiểm soát** với **suy luận ngữ nghĩa**.

## 10. Cập nhật và reload synonym trong production

### 10.1. Synonym set quản lý qua API

Sau khi index lab dùng set `catalog-vi-synonyms-lab`, có thể cập nhật **một rule** bằng ID:

```http
PUT /_synonyms/catalog-vi-synonyms-lab/computer-laptop
{
  "synonyms": "laptop, may tinh xach tay, notebook pc"
}
```

Với Synonyms Management API trên các phiên bản được hỗ trợ, khi update set/rule, **search analyzers tham chiếu set được reload tự động**. Ở các bản API hiện đại có tham số `refresh`, mặc định thường yêu cầu reload trước khi phản hồi, nhưng chi tiết phụ thuộc phiên bản. Kiểm tra kết quả API và thực hiện `_analyze`/search để xác minh; đừng suy từ HTTP success rằng mọi truy vấn ứng dụng đã đạt chất lượng mong muốn.

Khi cập nhật **toàn bộ set** với `PUT /_synonyms/catalog-vi-synonyms-lab`, phải gửi cả những rule cần giữ nếu API đang dùng có ngữ nghĩa thay thế set. Tên/ID rule ổn định cho phép review thay đổi và rollback dễ hơn.

### 10.2. File-based synonyms cần reload rõ ràng

Nếu dùng `synonyms_path`, quy trình thông dụng là:

1. Chỉnh sửa và validate nội dung file trong version control.
2. Phân phối cùng phiên bản file tới **mọi data node**, kể cả node có thể nhận shard sau này.
3. Đảm bảo synonym filter thuộc **search analyzer** và có `updateable: true`.
4. Gọi Reload Search Analyzers API.
5. Xóa request cache liên quan khi cần để tránh phản hồi lấy từ cấu hình cũ.
6. Thử `_analyze`, các query regression và theo dõi lỗi/latency.

```http
POST /catalog-synonym-lab/_reload_search_analyzers

POST /catalog-synonym-lab/_cache/clear?request=true
```

Hai lệnh này minh họa cho **kịch bản file-based**; với lab dùng managed set, việc cập nhật qua Synonyms API đã hỗ trợ reload tự động. Chúng không thay thế việc phân phối file đúng trước đó.

Reload Search Analyzers API hoạt động trên các node liên quan đến index; số lượng trong response không nhất thiết tương ứng từng primary/replica shard theo cách dễ đoán. Hãy kiểm tra `reload_details` và các lỗi thay vì chỉ nhìn số shard.

### 10.3. Vì sao không cần reindex ở search time?

Khi chỉ đổi rule của `search_analyzer`, document đã có vẫn được index bằng cùng `index_analyzer` như trước. Truy vấn mới có thể được mở rộng theo rule mới, nên **không cần reindex chỉ để thay synonym search-time**.

Ngược lại, nếu đồng nghĩa đã được áp dụng ở **index analyzer**, token trong Lucene index của document cũ không tự thay đổi khi file/set đổi. Muốn dữ liệu cũ áp dụng cấu hình index-time mới, phải có kế hoạch lập chỉ mục lại.

### 10.4. Quản lý phiên bản và rollback

Nên lưu mỗi bản cập nhật như một thay đổi có review:

```text
synonym-set: catalog-vi
revision: 2026-11-29-r3
owner: search-team
changes:
  - thêm notebook pc vào nhóm laptop
validation:
  - query "laptop" phải tìm sản phẩm máy tính xách tay
  - query "notebook pc" phải tìm cùng nhóm
  - query "điện thoại" không được mở rộng sang laptop
rollout:
  - test -> staging -> canary -> production
rollback:
  - phục hồi phiên bản rule đã kiểm chứng
```

Đây là **mẫu ghi chú quy trình**, không phải body cho Elasticsearch API. Khi rollout gặp regression, khôi phục các rule đã kiểm chứng và xác minh analyzer sau rollback. Tránh xóa hẳn một synonym set còn đang được index tham chiếu; cần kiểm tra phụ thuộc trước khi dọn dẹp tài nguyên.

## 11. Thiết kế bộ từ đồng nghĩa có chất lượng

Tạo synonym là công việc **sản phẩm và dữ liệu**, không chỉ là sửa JSON:

1. **Thu thập tín hiệu:** search logs, query không có kết quả, ticket hỗ trợ, taxonomy sản phẩm, tên viết tắt nội bộ.
2. **Gắn phạm vi:** ngành hàng, ngôn ngữ, quốc gia, loại field, mô hình khách hàng, phiên bản catalog.
3. **Phân loại rule:** tương đương hai chiều, chuyển chuẩn một chiều, biệt danh của thương hiệu, biến thể lỗi chính tả.
4. **Tránh false equivalence:** không gộp các khái niệm “gần giống” khi điều đó có thể kéo theo document sai.
5. **Tạo test cases:** mỗi rule cần query mong đợi khớp và một số query **không nên** khớp.
6. **Đo trước/sau:** zero-result rate, recall, precision@k, NDCG/MRR nếu có nhãn relevance, conversion hoặc click-through theo cách đo phù hợp.
7. **Theo dõi vận hành:** query latency, số nhánh expansion, lỗi analyzer/reload và ổn định search cache.

### Mẫu đánh giá trước/sau

| Truy vấn | Trước cập nhật | Sau cập nhật mong đợi | Rủi ro cần kiểm tra |
|---|---|---|---|
| `laptop` | Chỉ tài liệu chứa token laptop | Có thêm “máy tính xách tay” | Có kéo cả phụ kiện laptop không liên quan? |
| `tai nghe bt` | Có thể ít kết quả | Có thêm “tai nghe Bluetooth” | Có mở rộng quá mức sang loa Bluetooth? |
| `notebook pc` | Ít hoặc không có kết quả | Nhóm máy tính xách tay | “notebook” trong sách/văn phòng phẩm có bị ảnh hưởng? |
| `smartphone` | Chỉ tài liệu có từ smartphone | Có thêm “điện thoại thông minh” | Có ảnh hưởng đến điện thoại phổ thông? |

Tăng số hit không đồng nghĩa chất lượng tăng. Nếu expansion làm query rộng quá mức, người dùng có thể thấy nhiều sản phẩm kém liên quan hơn.

### Khi có nhiều tenant hoặc nhiều domain

Đừng gộp tất cả từ điển riêng của mọi tenant vào một synonym set dùng chung nếu nghĩa thuật ngữ giữa tenant khác nhau. Có thể tách analyzer/subfield, synonym set hoặc index theo domain và áp dụng chính sách tìm kiếm phù hợp. Nhưng số lượng analyzer/set càng nhiều cũng tăng độ phức tạp vận hành, cần hệ thống quản lý version và phân quyền rõ ràng.

## 12. Hiệu năng và giới hạn mở rộng

Synonym graph giúp recall nhưng có thể tăng chi phí tìm kiếm:

- Một query được mở rộng nhiều cách diễn đạt có thể sinh nhiều nhánh Boolean/phrase.
- Synonym nhiều token có thể tạo graph phức tạp, đặc biệt khi kết hợp các bộ lọc khác.
- Các truy vấn `match_phrase` và truy vấn xếp hạng có thể thực hiện thêm công việc.
- Bộ từ điển lớn làm tăng chi phí quản lý, kiểm tra, nạp lại và vận hành.
- Một số quy tắc có thể thay đổi score vì số token, term statistics và kiểu truy vấn được xây dựng khác trước.

Không nên đưa hàng trăm biến thể vào một nhóm tương đương chỉ để “khớp càng nhiều càng tốt”. Giới hạn số nhánh theo mục tiêu chất lượng và benchmark trên dữ liệu thật.

Giới hạn số rule của managed set có thể khác giữa các phiên bản Elasticsearch; các bản v9 hiện đại mô tả giới hạn mặc định lớn hơn một số bản v8 trước đây. Đối chiếu API docs đúng server trước khi thiết kế một bộ từ rất lớn, và cân nhắc chia theo domain nếu cần.

Khi đo:

| Chỉ số | Lý do theo dõi |
|---|---|
| Zero-result rate | Synonym có giúp người dùng tìm được tài liệu không? |
| Precision@k / NDCG hoặc đánh giá thủ công | Các hit mới có thực sự liên quan không? |
| p50/p95/p99 search latency | Expansion có làm query chậm hơn không? |
| Query volume theo loại rule | Rule có được sử dụng hay chỉ tăng chi phí quản lý? |
| Query profile và slow logs | Thành phần query nào đang tiêu tốn tài nguyên? |
| Reload failures | Có rule lỗi hoặc node chưa nhận cấu hình mới không? |
| Số lượng rule và phiên bản set | Có thể kiểm soát thay đổi và rollback hay không? |

## 13. Tích hợp Java và Spring Data Elasticsearch

Synonym được cấu hình **ở server trong index settings/mappings**. Java API Client và Spring Data Elasticsearch không tự tạo logic synonym chỉ vì ứng dụng sử dụng `match` query. Client cần gửi truy vấn tới đúng **field** và analyzer được khai báo.

### Java API Client: search theo từ đồng nghĩa

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

// client là ElasticsearchClient đã được cấu hình và Product
// là class phù hợp với _source của catalog-synonym-lab.
SearchResponse<Product> response = client.search(s -> s
        .index("catalog-synonym-lab")
        .size(10)
        .query(q -> q.match(m -> m
            .field("title")
            .query("laptop"))),
    Product.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id() + " score=" + hit.score());
    System.out.println(hit.source());
});
```

Đoạn code sử dụng `match` trên `title`, vì field này đã được khai báo `search_analyzer: catalog_search_analyzer`. Nếu đổi truy vấn sang `term` trên `title.raw`, không thể kỳ vọng tương tự về synonym expansion.

### Spring Data Elasticsearch

Với Spring Data Elasticsearch, ứng dụng có thể dùng `ElasticsearchOperations` hoặc repository để chạy truy vấn. Mapping annotation như `@Field` có thể biểu diễn một phần analyzer settings, nhưng bộ từ đồng nghĩa, set được quản lý, lifecycle và quyền quản trị nên thuộc quy trình provisioning/migration có kiểm soát.

Ví dụ entity minh họa:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "catalog-synonym-lab", createIndex = false)
public class Product {
    @Id
    private String id;

    @Field(
        type = FieldType.Text,
        analyzer = "catalog_index_analyzer",
        searchAnalyzer = "catalog_search_analyzer"
    )
    private String title;

    // Các field, constructor, getter và setter khác
}
```

Ví dụ dùng `createIndex = false` vì index và Synonyms API đã được thiết lập trước bằng REST. Nếu ứng dụng tự tạo index trước khi managed synonym set tồn tại, có thể gặp lỗi index không hoạt động. Nên để quy trình deployment tạo set, analyzer và index đúng thứ tự; sau đó ứng dụng mới chạy.

Trong các hệ thống có alias đọc/ghi, app nên cấu hình tên logic của index riêng; việc update synonym set vẫn diễn ra ở Elasticsearch và các analyzer của những index tham chiếu set có thể được nạp lại mà không cần triển khai lại bản Java.

## 14. Lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `_analyze` chỉ có token gốc | Dùng nhầm index analyzer, filter không gắn vào search analyzer hoặc tên set sai | Chỉ định analyzer search trong `_analyze`, xem settings và mapping. |
| `match` không nhận synonym | Field dùng analyzer khác hoặc query chạy trên `keyword` | Xem `search_analyzer`, field được query và pipeline thực tế. |
| `term` không mở rộng | `term` không phân tích query như `match` | Dùng full-text query phù hợp hoặc chuẩn hóa từ khóa trước khi exact filter. |
| Cụm nhiều từ khớp sai thứ tự | Dùng `synonym` hoặc pipeline làm mất quan hệ graph | Ưu tiên `synonym_graph` ở search time và thử `match_phrase`. |
| Index tạo lỗi khi tham chiếu set | Synonym set chưa tồn tại | Tạo set trước; làm theo quy trình phục hồi index nếu tạo dở. |
| Reload không thấy thay đổi file | Node thiếu file mới, filter chưa `updateable`, dùng index analyzer hoặc API reload lỗi | Phân phối file đến mọi data node, xem `reload_details`. |
| Update set thành công nhưng thiếu rule cũ | Thay thế cả set khi chỉ gửi rule mới | Khôi phục bộ rule đầy đủ hoặc cập nhật theo rule ID. |
| Rule bị bỏ qua âm thầm | `lenient:true` hoặc rule/token filters không tương thích | Kiểm tra parse/log, thử `lenient:false` trong CI/staging. |
| Stop words làm mất một phần cụm | `stop` filter đặt trước/sau synonym không phù hợp | Kiểm tra token thực tế và thiết kế lại thứ tự. |
| Search nhiều hit nhưng relevance giảm | Expansion quá rộng, từ không thật đồng nghĩa | Thu hẹp rule, dùng hướng một chiều, đo precision@k. |
| Đổi rule index-time nhưng document cũ không đổi | Token đã được lưu trong Lucene | Reindex/lập chỉ mục lại nếu thực sự cần đổi index-time. |

### Quy trình chẩn đoán có thể lặp lại

1. **Kiểm tra settings/mappings**: analyzer nào được dùng lúc index, analyzer nào lúc search?
2. **Kiểm tra rule đã tải**: `GET /_synonyms/<set>` hoặc file deployment đúng phiên bản chưa?
3. **Phân tích từng bước**: `_analyze` với query gốc, query thay thế và cụm nhiều từ.
4. **Thử đúng Query DSL**: `match`, `match_phrase`, field `text` và `keyword` cho kết quả khác nhau ra sao?
5. **Kiểm tra dữ liệu/refresh**: document đã index thành công và search thấy được chưa?
6. **Đo relevance/latency**: không chỉ xem có hit mà còn xem thứ hạng và số false positives.
7. **Xác minh rollout**: managed set có tự reload thành công hoặc file-based reload đã hoàn tất trên node chưa?

## 15. Tình huống thiết kế

Một dịch vụ tìm kiếm có 2 triệu sản phẩm trong ba danh mục: máy tính, âm thanh và điện thoại. Đội chăm sóc khách hàng thường nhận khiếu nại về các truy vấn:

- “laptop” không tìm thấy các tên “máy tính xách tay”;
- “tai nghe bt” không tìm thấy “tai nghe Bluetooth”;
- “notebook” lại trả các loại sổ tay khi mục tiêu là máy tính;
- sau khi thêm đồng nghĩa cho “phone”, nhiều phụ kiện và sản phẩm không liên quan xuất hiện.

Phương án thiết kế có thể là:

1. **Tách scope rule theo catalog/domain:** “notebook” không nhất thiết đồng nghĩa laptop trong ngành văn phòng phẩm.
2. **Dùng search-time `synonym_graph`:** giải quyết cụm nhiều từ và cập nhật mà không phải reindex toàn bộ 2 triệu document.
3. **Dùng rule có hướng khi cần:** chuyển viết tắt rõ nghĩa sang dạng chuẩn, tránh mở rộng hai chiều những từ nhập nhằng.
4. **Áp dụng query filter theo category khi nghiệp vụ biết phạm vi:** không dùng một synonym “phone” để sửa mọi vấn đề taxonomy.
5. **Thử nghiệm relevance:** xây tập truy vấn/hit mẫu và theo dõi recall, precision, zero-result rate, p95 latency trước/sau rollout.
6. **Quản lý phiên bản và rollback:** cập nhật từng rule bằng ID trong managed set, có người duyệt và bảng kiểm trường hợp không nên khớp.

Đây là ví dụ cho thấy **chất lượng synonym phụ thuộc hiểu đúng ý nghĩa nghiệp vụ**, ngoài việc cấu hình token filter chính xác.

## 16. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi kiến thức

1. `synonym` và `synonym_graph` khác nhau ở điểm nào khi gặp cụm nhiều token?
2. Vì sao `synonym_graph` thường đặt trong `search_analyzer` và nên tách khỏi analyzer lúc index?
3. Quy tắc `laptop, may tinh xach tay` khác gì `laptop => may tinh xach tay`?
4. Trong `_search`, vì sao `match` trên `title` có thể dùng synonym nhưng `term` trên `title.raw` không?
5. Vì sao chỉ đổi synonym rule ở index time không làm document đã index có thêm token mới?
6. Vì sao `stop` hoặc `ngram` đặt sai vị trí so với synonym filter có thể gây lỗi?
7. Lợi ích của managed synonym set so với file là gì? File-based cần làm gì để reload đồng bộ?
8. Một rule làm tăng 30% số hit nhưng precision@10 giảm. Bạn sẽ đánh giá và chỉnh rule thế nào?
9. Tại sao phải tạo synonym set trước khi tạo index dùng `synonyms_set`?
10. Cập nhật toàn set khác cập nhật một rule theo ID về nguy cơ mất quy tắc như thế nào?

### Bài tập thực hành

**Bài 1 — Phân tích token:** chạy `_analyze` cho `laptop`, `máy tính xách tay` và `tai nghe bt` với index/search analyzers trong lab. Ghi lại token, vị trí và kết luận về đường đi synonym.

**Bài 2 — Kiểm tra phrase:** chạy `match_phrase` với các cách diễn đạt tương đương; thử đổi một rule sang dạng có hướng, dự đoán chiều khớp trước khi chạy.

**Bài 3 — Cập nhật có kiểm soát:** thêm rule ID riêng cho một viết tắt mới bằng Synonyms API, xác minh analyzer đã reload, chạy một query positive case và một negative case.

**Bài 4 — So sánh hiệu năng:** trên dataset đại diện, so p95 latency của search analyzer không có synonym với analyzer có synonym; theo dõi số hit, relevancy và mức tăng CPU/query complexity.

**Bài 5 — Vận hành:** mô tả cách rollback khi có rule sai dẫn tới nhiều false positives; phân biệt hướng rollback managed set và file-based.

## 17. Tài liệu tham khảo chính thức

- [Synonym token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-tokenfilter) — cú pháp rule, `synonym` và các tham số.
- [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter) — token graph, multi-word synonyms và giới hạn search-time.
- [Create or update a synonym set](https://www.elastic.co/docs/api/elasticsearch/operation/operation-synonyms-put-synonym) — quản lý tập rule qua API.
- [Create or update a synonym rule](https://www.elastic.co/docs/api/elasticsearch/operation/operation-synonyms-put-synonym-rule) — cập nhật một rule theo ID.
- [Reload search analyzers](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-reload-search-analyzers) — nạp lại từ điển file khi filter hỗ trợ reload.
- [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze) — quan sát token và pipeline.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — cách full-text query dùng analyzer.

**Ghi nhớ:** `synonym` và `synonym_graph` đều mở rộng các cách diễn đạt, nhưng **`synonym_graph` phù hợp hơn cho cụm nhiều từ và được thiết kế cho search analyzer**. Với từ điển nghiệp vụ thay đổi thường xuyên, hãy tách index analyzer và search analyzer, sử dụng managed synonym set hoặc file có quy trình reload, kiểm tra thứ tự token filters, đánh giá cả recall lẫn precision và lưu phiên bản có thể rollback. Bộ từ đồng nghĩa tốt giúp Elasticsearch tìm đúng document mà người dùng muốn, đồng thời vẫn kiểm soát được relevance, hiệu năng và rủi ro vận hành.
