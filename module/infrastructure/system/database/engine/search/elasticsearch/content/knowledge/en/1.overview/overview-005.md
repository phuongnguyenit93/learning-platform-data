# Mối liên hệ giữa Elasticsearch, Apache Lucene và chỉ mục đảo

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt vai trò của **Elasticsearch**, **Apache Lucene** và **chỉ mục đảo (inverted index)**.
- Giải thích vì sao tìm kiếm toàn văn thường nhanh hơn việc quét từng document.
- Mô tả một document đi qua analyzer, Lucene segment, shard và truy vấn tìm kiếm như thế nào.
- Hiểu sự khác nhau giữa tìm theo từ khóa, tìm chính xác, sắp xếp, aggregation, truy vấn khoảng và vector search.
- Thử lập chỉ mục, xem token được phân tích và chạy một số truy vấn bằng Elasticsearch REST API.

Phạm vi của bài nằm trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`: học lập chỉ mục và tìm kiếm document, làm nền tảng cho mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard và tích hợp Java/Spring Data Elasticsearch ở các bài tiếp theo.

## 1. Ba khái niệm nằm ở ba tầng khác nhau

| Thành phần | Bản chất | Trách nhiệm chính | Ví dụ |
|---|---|---|---|
| **Elasticsearch** | Hệ thống tìm kiếm và phân tích dữ liệu phân tán, cung cấp REST API | Tiếp nhận document, quản lý mapping/index/shard/replica, điều phối truy vấn, bảo mật và vận hành cụm | `PUT /books`, `GET /books/_search` |
| **Apache Lucene** | Thư viện Java phục vụ lập chỉ mục và tìm kiếm | Phân tích nội dung, tổ chức dữ liệu trên đĩa, duyệt chỉ mục, chấm điểm và lấy kết quả trong từng shard | `IndexWriter`, `IndexSearcher`, segment, posting list |
| **Chỉ mục đảo (inverted index)** | Cấu trúc dữ liệu bên trong công cụ tìm kiếm | Ánh xạ từ **term** sang danh sách document có chứa term đó | `lucene → {doc 1, doc 2}` |

**Quan hệ cốt lõi:** Elasticsearch sử dụng Lucene làm nền tảng tìm kiếm trong từng shard; Lucene dùng chỉ mục đảo làm một trong các cấu trúc chủ lực để tìm kiếm theo term. Lucene còn sử dụng các cấu trúc khác cho các kiểu dữ liệu và thao tác khác, nên không thể đồng nhất Lucene với chỉ mục đảo.

Có thể hình dung bằng các lớp:

```mermaid
flowchart TD
    App["Ứng dụng / Java / Spring Data Elasticsearch"] --> ES["Elasticsearch: REST API, mapping, điều phối truy vấn"]
    ES --> S1["Primary shard 0"]
    ES --> S2["Primary shard 1"]
    S1 --> L1["Một Lucene index"]
    S2 --> L2["Một Lucene index"]
    L1 --> SG1["Các Lucene segment"]
    L2 --> SG2["Các Lucene segment"]
    SG1 --> INV1["Term dictionary và postings"]
    SG1 --> OTH1["Doc values, points, stored fields, ..."]
    SG2 --> INV2["Term dictionary và postings"]
```

Sơ đồ giản lược cho hai primary shard; khi cấu hình replica, Elasticsearch còn duy trì bản sao của từng primary shard trên những shard copy riêng. Số primary shard được quyết định lúc tạo index, tùy phiên bản và cấu hình. Không nên mặc định mọi Elasticsearch index đều có hai shard.

### Elasticsearch bổ sung điều gì ngoài Lucene?

Lucene là **thư viện**: lập trình viên có thể nhúng trực tiếp vào ứng dụng Java để tạo, đọc và tìm kiếm một Lucene index. Thư viện này không tự cung cấp toàn bộ trải nghiệm cụm Elasticsearch gồm REST API, phân bổ shard, replica, cơ chế điều phối truy vấn trên nhiều node, quản trị cluster và các tính năng bảo mật.

Elasticsearch cung cấp những khả năng đó bên trên Lucene. Vì vậy, phần lớn ứng dụng nghiệp vụ thao tác với Elasticsearch API thay vì trực tiếp quản lý `IndexWriter`, `DirectoryReader` hay `IndexSearcher`.

> **Lưu ý thuật ngữ:** `index` trong Elasticsearch là tập hợp document logic được chia thành shard. Một **Lucene index** là cấu trúc tìm kiếm nằm trong *một* shard. Hai cách dùng từ “index” liên quan nhưng không cùng cấp độ.

## 2. Vì sao cần chỉ mục đảo?

Giả sử hệ thống lưu ba tài liệu sau:

| Document minh họa | Tiêu đề |
|---|---|
| D1 | Elasticsearch dùng Lucene |
| D2 | Lucene tạo chỉ mục đảo |
| D3 | Elasticsearch hỗ trợ tìm kiếm |

Cách đơn giản nhất để tìm document chứa “Lucene” là đọc mọi document và kiểm tra chuỗi. Khi dữ liệu lớn, thao tác quét toàn bộ này thường tốn thời gian và I/O.

Với chỉ mục đảo, công cụ lập chỉ mục phân tích nội dung thành những **term** có thể tra cứu. Giả sử analyzer trong ví dụ chỉ tách các từ và chuẩn hóa chữ thường, ta có bảng khái niệm:

| Term | Danh sách document chứa term (posting list) |
|---|---|
| `elasticsearch` | D1, D3 |
| `lucene` | D1, D2 |
| `dùng` | D1 |
| `tạo` | D2 |
| `tìm` | D3 |
| `kiếm` | D3 |

Khi tìm term `lucene`, Lucene tra term dictionary, sau đó chỉ truy cập posting list tương ứng để tìm các document ứng viên. Khi truy vấn có nhiều term, Lucene có thể kết hợp các posting list theo toán tử và cấu trúc truy vấn. Khả năng này giảm rất nhiều công việc so với quét nội dung tất cả document trong các trường hợp tìm kiếm toàn văn điển hình.

```mermaid
flowchart LR
    A["Document D1, D2, D3"] --> B["Analyzer: chuẩn hóa, tách token"]
    B --> C["Các term theo field"]
    C --> D["Term dictionary"]
    D --> P["Posting lists: term → document"]
    Q["Truy vấn Lucene"] --> D
    P --> R["Document ứng viên"]
    R --> S["Chấm điểm / lọc / trả kết quả"]
```

Bảng trên chỉ dùng ID dễ đọc để giải thích. **Document ID nội bộ của Lucene không phải trường `_id` của Elasticsearch.** ID nội bộ mang tính cục bộ trong segment, có thể thay đổi sau khi merge và không nên dùng làm khóa nghiệp vụ.

### Posting list thực tế lưu những gì?

Tùy cấu hình field và cách lập chỉ mục, mỗi posting có thể chứa:

- ID nội bộ của document đang có term.
- **Term frequency**: số lần term xuất hiện trong field của document.
- **Positions**: vị trí token, hữu ích cho phrase query và các truy vấn gần nhau.
- **Offsets**: khoảng ký tự gốc, có thể hỗ trợ một số cách đánh dấu kết quả tìm kiếm.

Các metadata này có chi phí lưu trữ. Không phải mọi field đều ghi đủ frequency, position hay offset; chính sách `index_options` và kiểu field ảnh hưởng dữ liệu được lưu.

Ví dụ, truy vấn “`lucene` và `elasticsearch`” có thể tìm giao của hai posting list để lấy D1. Truy vấn cụm từ “`dùng Lucene`” cần thêm thông tin vị trí, vì chỉ biết hai term cùng xuất hiện chưa đủ để khẳng định chúng đứng cạnh nhau.

## 3. Analyzer quyết định nội dung được lập chỉ mục

Chỉ mục đảo chứa **term sau phân tích**, không nhất thiết chứa nguyên văn câu người dùng nhập. Trong Elasticsearch, field kiểu `text` thường đi qua analyzer; một analyzer có thể gồm:

1. **Character filter**: xử lý văn bản đầu vào trước khi tách token (nếu được cấu hình).
2. **Tokenizer**: chia văn bản thành token.
3. **Token filter**: chuẩn hóa hoặc biến đổi token, ví dụ lowercase, stopword hoặc stemming (tùy cấu hình).

Ví dụ với analyzer đơn giản:

```text
Input:  "Searching with LUCENE"
Tokens: ["searching", "with", "lucene"]
```

Nếu có stemming filter phù hợp, `searching` có thể được biến đổi thành một dạng gốc khác. Kết quả cụ thể tùy analyzer đã dùng, nên không suy luận rằng mọi analyzer đều loại stopword hay stem từ.

Với tiếng Việt, việc phân đoạn từ ghép, dấu thanh, đồng nghĩa và lỗi gõ cần thiết kế analyzer riêng theo nhu cầu. Không nên mặc định `standard` analyzer tự hiểu chính xác mọi từ ghép tiếng Việt.

| Kiểu field | Cách dùng điển hình | Điểm cần chú ý |
|---|---|---|
| `text` | Tên sản phẩm, mô tả, nội dung bài viết | Thường phân tích thành nhiều term; thích hợp cho `match` / `match_phrase` |
| `keyword` | Mã hàng, trạng thái, loại hàng | Lập chỉ mục giá trị như một term chính xác (trừ khi có normalizer); hợp với `term`, lọc và aggregation |
| `date` / `long` / `float` | Thời gian, số lượng, giá tiền | Dùng cách lập chỉ mục chuyên biệt phục vụ truy vấn số/khoảng |
| `dense_vector` | Embedding phục vụ truy vấn tương đồng | Dựa vào cấu trúc tìm kiếm vector; không thể mô tả chỉ bằng posting list của văn bản |

Một field có thể được định nghĩa thành **multi-field**: ví dụ `title` là `text` để tìm toàn văn và `title.keyword` là `keyword` để khớp nguyên chuỗi hoặc sắp xếp.

### Index-time analysis và search-time analysis

Khi lập chỉ mục, analyzer biến giá trị field thành các term được lưu trong cấu trúc tìm kiếm. Khi chạy truy vấn `match`, Elasticsearch cũng phân tích chuỗi truy vấn theo analyzer được chọn cho search. Nếu hai phía không tương thích (ví dụ một phía bỏ dấu, một phía giữ dấu), kết quả có thể thiếu hoặc không như mong đợi.

Truy vấn `term` **không phân tích** giá trị truy vấn như `match`. Vì vậy, `term` thường phù hợp hơn với `keyword` hoặc với một term đã biết chính xác trong `text`; không dùng `term` để thay thế tùy tiện cho truy vấn toàn văn.

## 4. Elasticsearch index → shard → Lucene index → segment

Dữ liệu được Elasticsearch tổ chức theo nhiều tầng:

1. **Elasticsearch index**: namespace logic cho document, mapping và các thiết lập liên quan.
2. **Primary shard**: phân vùng dữ liệu của index, mỗi primary shard có một Lucene index bên dưới.
3. **Replica shard**: bản sao của primary shard, giúp tăng khả năng sẵn sàng và có thể tham gia phục vụ truy vấn tìm kiếm.
4. **Lucene segment**: đơn vị lưu trữ và tìm kiếm chủ yếu bên trong Lucene index. Mỗi segment có các cấu trúc riêng như term dictionary và postings.

Ví dụ, một index có 2 primary shard và 1 replica cho mỗi primary sẽ có **4 shard copy** (2 primary + 2 replica) khi tất cả bản sao đã được phân bổ. Mỗi copy có Lucene index của riêng nó. Replica giữ cùng dữ liệu logic nhưng chi tiết file/segment nội bộ không nhất thiết luôn giống tuyệt đối primary.

Elasticsearch thường dùng giá trị định tuyến (`routing`) để xác định primary shard của document. Trong tình huống mặc định, routing gắn với `_id`; nếu ứng dụng sử dụng custom routing, đường đi sẽ phụ thuộc giá trị đó. Một document không được “rải đều” vào mọi primary shard trong cùng index.

### Segment và tính chất gần thời gian thực

Lucene tổ chức dữ liệu thành nhiều segment; segment đã được ghi thường có tính **bất biến** về nội dung chỉ mục. Document mới và các bản cập nhật tạo ra dữ liệu mới, còn bản cũ có thể được đánh dấu đã xóa rồi dọn trong quá trình merge.

Với Elasticsearch, cần tách ba khái niệm:

| Hoạt động | Tác dụng | Điều không nên hiểu nhầm |
|---|---|---|
| **Index request** | Ghi nhận thay đổi document theo cơ chế lưu trữ/nhật ký giao dịch của Elasticsearch | Thành công không luôn có nghĩa document đã xuất hiện ngay trong search |
| **Refresh** | Mở khả năng tìm kiếm đối với các thay đổi mới, thường bằng cách công bố segment mới cho search | Không đồng nghĩa với một Lucene commit bền vững trên đĩa |
| **Flush** | Liên quan tới việc commit Lucene và quản lý translog cho khả năng khôi phục | Không phải API cần gọi sau mỗi document để “bật” search |
| **Merge** | Hợp nhất những segment phù hợp, dọn một phần dữ liệu đã xóa và giảm chi phí truy vấn | Không làm thay đổi ý nghĩa logic của kết quả tìm kiếm |

Đây là lý do Elasticsearch được gọi là hệ thống **near real-time search**: có khoảng trễ giữa ghi nhận cập nhật và nhìn thấy cập nhật qua search. Chu kỳ refresh mặc định hoặc tự động có thể phụ thuộc tình trạng hoạt động và thiết lập của index; hãy kiểm tra `index.refresh_interval` trong môi trường thực tế thay vì giả định mọi index đều refresh liên tục theo một nhịp cố định.

Khi bài thực hành cần thấy document ngay, có thể gọi refresh thủ công hoặc dùng lựa chọn phù hợp như `refresh=wait_for`. Trong hệ thống ghi nhiều, refresh ép buộc sau mỗi request thường làm tăng chi phí tạo segment và làm chậm indexing.

## 5. Một truy vấn tìm kiếm đi qua các tầng như thế nào?

Giả sử ứng dụng gửi một `match` query tìm “Lucene index” ở trường `title`.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant E as Elasticsearch coordinating node
    participant S as Các shard copy được chọn
    participant L as Lucene trong từng shard

    A->>E: GET /books/_search
    E->>S: Phân phối truy vấn tới các shard liên quan
    S->>L: Phân tích query và thực thi tìm kiếm
    L-->>S: Top hits, score, metadata
    S-->>E: Kết quả từng shard
    E->>E: Kết hợp và sắp xếp kết quả
    E-->>A: Hits và dữ liệu được yêu cầu
```

Diễn biến chính:

1. **Nhận truy vấn**: Elasticsearch đọc Query DSL, mapping và xác định các shard cần tham gia.
2. **Thực thi trên shard**: Lucene phân tích chuỗi tìm kiếm khi loại truy vấn yêu cầu, tra cấu trúc chỉ mục của từng segment để tìm các document phù hợp, rồi áp dụng điều kiện và chấm điểm.
3. **Tổng hợp kết quả**: Elasticsearch kết hợp top hits từ các shard, xử lý sắp xếp và các phần như aggregation nếu được yêu cầu.
4. **Trả document**: hệ thống lấy dữ liệu cần trả về, thường từ `_source` nếu được lưu/bật và truy vấn yêu cầu nó.

Một truy vấn có thể chạy trên primary hoặc replica shard copy thích hợp. Không cần tìm đồng thời trên cả primary và mọi replica của cùng phân vùng dữ liệu vì những bản sao đó biểu diễn cùng tập document logic.

### Chấm điểm liên quan nằm ở đâu?

Lucene cung cấp các cơ chế tính điểm, trong đó **BM25** thường là thuật toán similarity mặc định của field `text` trong Elasticsearch nếu không cấu hình khác. Trực giác của BM25 gồm:

- Term xuất hiện trong document có giúp document phù hợp với truy vấn.
- Term xuất hiện trong ít document hơn có thể mang tính phân biệt cao hơn.
- Tần suất term trong field và độ dài field ảnh hưởng điểm, nhưng không tuyến tính đơn giản.

`_score` phản ánh cách truy vấn và similarity tính độ liên quan, không phải “số lần từ khóa xuất hiện”. Cấu trúc `bool.filter` dùng để giới hạn tập document nhưng thông thường không đóng góp vào relevance score; các clause thuộc `must` hoặc `should` có thể đóng góp tùy loại truy vấn.

Trong truy vấn phân tán, thống kê term thường được tính trong phạm vi shard ở pha tìm kiếm thông thường; vì vậy điểm số đôi khi khác với một chỉ mục hợp nhất toàn cục, nhất là khi dữ liệu giữa shard lệch nhiều. Đây là chi tiết hữu ích khi nghiên cứu relevance ở mức sâu.

## 6. Thực hành nhỏ với Elasticsearch REST API

Giả sử bạn đã có một Elasticsearch cluster chạy được và có quyền tạo index. Dùng Kibana Dev Tools hoặc HTTP client tương đương để thực hiện từng lệnh sau. Với hệ thống có xác thực, client cần cấu hình thông tin đăng nhập tương ứng.

### Bước 1 — Tạo mapping phù hợp hai nhu cầu tìm kiếm

```http
PUT /books
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "integer"
      }
    }
  }
}
```

- `title` được phân tích cho tìm kiếm toàn văn.
- `title.keyword` giữ nguyên giá trị tiêu đề cho thao tác cần khớp hoặc sắp xếp nguyên chuỗi.
- `category` là nhãn chính xác; `price` là số nguyên để lọc khoảng hoặc tổng hợp.

Nếu index `books` đã tồn tại, lệnh `PUT /books` có thể báo lỗi vì không thể tạo lại index cùng tên; hãy dùng một tên thử nghiệm mới thay vì xóa dữ liệu đang dùng.

### Bước 2 — Ghi document

```http
PUT /books/_doc/1
{
  "title": "Học Elasticsearch cho người mới",
  "category": "search",
  "price": 199000
}

PUT /books/_doc/2
{
  "title": "Tìm kiếm dữ liệu với Lucene",
  "category": "search",
  "price": 179000
}

PUT /books/_doc/3
{
  "title": "Cơ sở dữ liệu quan hệ",
  "category": "database",
  "price": 159000
}
```

Nếu chạy lệnh nhiều lần với cùng `_id`, Elasticsearch sẽ ghi phiên bản document mới theo thao tác index; đây không phải thao tác thêm vô hạn các document có cùng ID.

Để nhìn thấy kết quả ngay trong bài thực hành:

```http
POST /books/_refresh
```

### Bước 3 — Quan sát analyzer tạo token nào

```http
GET /books/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch cho người mới"
}
```

Phản hồi có danh sách `tokens` với `token`, `start_offset`, `end_offset`, `position`, ... Kết quả phụ thuộc analyzer thực tế của `title`; đây là cách kiểm chứng thay vì tự dự đoán việc tách từ tiếng Việt.

### Bước 4 — Tìm toàn văn bằng `match`

```http
GET /books/_search
{
  "_source": ["title", "category"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Document `1` là ứng viên phù hợp nếu analyzer tạo term tương ứng. Kết quả trả về bao gồm `hits`, `_id`, `_score` và phần dữ liệu được yêu cầu. Thứ tự phụ thuộc truy vấn, dữ liệu và cách chấm điểm; không nên coi một số `_score` cụ thể là kết quả cố định.

### Bước 5 — Lọc chính xác bằng `term`

```http
GET /books/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price": { "lte": 200000 } } }
      ]
    }
  }
}
```

Điều kiện `category = search` khớp trên field `keyword`, còn điều kiện giá dùng khả năng truy vấn số. Cả document `1` và `2` thỏa các điều kiện của dữ liệu ví dụ. Query này chủ yếu lọc, không cần chấm điểm mức độ phù hợp từ khóa.

### Bước 6 — Tìm toàn văn kết hợp lọc

```http
GET /books/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Lucene" } }
      ],
      "filter": [
        { "term": { "category": "search" } }
      ]
    }
  }
}
```

Với dữ liệu trên, document `2` phù hợp vì tiêu đề chứa term cần tìm sau khi được phân tích và category khớp. `must` tham gia xác định document và có thể đóng góp `_score`; `filter` giới hạn kết quả mà không chấm điểm theo term.

### Bước 7 — Quan sát shard

```http
GET /_cat/shards/books?v=true
```

Bảng kết quả cho biết các shard copy, vai trò primary/replica và node phân bổ. Số hàng phụ thuộc cấu hình và trạng thái cluster của bạn. Đây là cách nối khái niệm “Elasticsearch index” với những đơn vị Lucene thực thi truy vấn.

> **Gợi ý thực hành:** Đối chiếu `match` trên `title` với `term` trên `title.keyword` và thử thay đổi chữ hoa/thường trong truy vấn. Hãy giải thích khác biệt bằng analyzer/normalizer thay vì coi đó là lỗi tìm kiếm.

## 7. Không phải mọi thao tác đều dựa vào chỉ mục đảo

Gọi Elasticsearch là “cơ sở dữ liệu dùng inverted index” chỉ đúng như một mô tả sơ bộ. Các cấu trúc hỗ trợ những nhu cầu khác nhau:

| Nhu cầu | Cấu trúc hoặc cơ chế liên quan | Ý nghĩa |
|---|---|---|
| Tìm từ và cụm từ trong `text` | Term dictionary, posting lists, positions của Lucene | Tìm các document có term phù hợp và tính relevance |
| Lọc chính xác `keyword` | Chỉ mục các term của field | Tìm theo giá trị định danh, loại hoặc trạng thái |
| Truy vấn khoảng trên số, ngày tháng, tọa độ | Cấu trúc dạng point/BKD tree cùng cơ chế liên quan | Hỗ trợ tìm kiếm theo khoảng và không gian hiệu quả |
| Sắp xếp, tính toán aggregation | `doc_values` và các cơ chế aggregation | Đọc giá trị theo document/column, thuận lợi cho thống kê |
| Trả lại nội dung document | `_source` hoặc các trường được lưu và cơ chế truy xuất thích hợp | Cung cấp nội dung phục vụ hiển thị hoặc xử lý tiếp |
| Tìm kiếm vector gần đúng | Vector index/đồ thị lân cận, tùy phiên bản, cấu hình và kiểu truy vấn | Tìm embedding tương đồng theo metric đã chọn |

**Doc values** thường là cấu trúc theo cột, thích hợp cho sort và aggregation; chúng có mục đích khác với posting list dạng “term → document”. Một field có thể dùng nhiều cấu trúc song song, tùy mapping và tính năng.

Tương tự, **vector search** trong Elasticsearch vẫn được thực thi dựa trên Lucene và những thành phần Elasticsearch liên quan, nhưng cơ chế tìm hàng xóm gần trong không gian vector khác với việc tìm posting list chứa một từ khóa.

## 8. Quyết định thiết kế nào ảnh hưởng hiệu quả tìm kiếm?

### Chọn mapping trước khi nạp dữ liệu

Hãy xác định field nào để tìm toàn văn (`text`), field nào để lọc/nhóm (`keyword`), field nào là số/ngày tháng và có cần vector hay không. Nếu đổi loại dữ liệu hoặc analyzer lúc index đã có document, bạn có thể cần tạo index mới và **reindex** để xây dựng lại cấu trúc phù hợp; thay mapping không tự động viết lại toàn bộ dữ liệu đã được phân tích trước đó.

### Chọn analyzer từ hành vi tìm kiếm mong muốn

Đối với dữ liệu tiếng Việt, cần thử các truy vấn thực tế: có dấu/không dấu, tên riêng, từ ghép, viết tắt, ký hiệu kỹ thuật. Dùng `_analyze` và test chất lượng tìm kiếm trên bộ dữ liệu đại diện trước khi chốt analyzer. Analyzer mạnh hơn không mặc nhiên có chất lượng cao hơn; mỗi quy tắc có thể làm tăng recall nhưng giảm precision.

### Hiểu giá của shard và segment

- Nhiều primary shard cho phép phân tán dữ liệu và tính toán, nhưng tăng chi phí quản lý và phối hợp.
- Quá nhiều shard nhỏ hoặc segment nhỏ có thể tăng chi phí tài nguyên và độ trễ tìm kiếm.
- Replica cải thiện tính sẵn sàng và có thể tăng năng lực phục vụ truy vấn; đồng thời tiêu tốn lưu trữ và tài nguyên để duy trì dữ liệu.
- Refresh quá thường xuyên có thể làm tăng chi phí indexing và số segment cần xử lý.

Không có một số shard “chuẩn” cho mọi index. Quyết định nên dựa vào dung lượng, tốc độ ghi/đọc, số node, mục tiêu độ trễ và kết quả đo tải.

### Đo thay vì phỏng đoán

Khi kết quả chậm hoặc thiếu chính xác, bắt đầu bằng việc xem mapping, analyzer, Query DSL và số shard. Sau đó có thể dùng `profile` API để khảo sát chi phí thực thi truy vấn, cùng metrics về shard, segment, heap và I/O. Chỉ mục đảo thường giúp giảm công việc tìm term, nhưng query vẫn có thể chậm vì kết hợp nhiều điều kiện, lấy `_source`, sort/aggregation nặng hoặc phân tán trên quá nhiều shard.

## 9. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| “Elasticsearch và Lucene là hai sản phẩm tìm kiếm độc lập, cạnh tranh trực tiếp ở cùng một tầng.” | Elasticsearch sử dụng Lucene bên trong; Elasticsearch thêm API, phân tán và vận hành cluster. |
| “Một Elasticsearch index tương ứng một Lucene index.” | Một **shard copy** có Lucene index; một Elasticsearch index có thể gồm nhiều primary và replica shard copy. |
| “Chỉ mục đảo lưu nguyên cả câu để tìm chuỗi.” | Nó tổ chức term đã lập chỉ mục và posting lists; analyzer quyết định term nào được tạo. |
| “`_id` là ID được ghi trong posting list của Lucene.” | Lucene dùng document ID nội bộ theo segment; `_id` là định danh logic ở tầng Elasticsearch. |
| “Ghi thành công thì luôn search thấy ngay.” | Có độ trễ refresh; cần phân biệt khả năng tìm thấy qua search với xác nhận ghi. |
| “Mọi kiểu tìm kiếm đều dùng posting list.” | Truy vấn số/khoảng, aggregation và vector sử dụng thêm các cấu trúc chuyên biệt. |
| “`match` và `term` tương đương.” | `match` phân tích text theo cơ chế truy vấn; `term` tìm đúng giá trị term được cung cấp. |
| “BM25 chỉ đếm từ xuất hiện bao nhiêu lần.” | Điểm liên quan còn phụ thuộc mức phổ biến term, độ dài field và thiết lập similarity. |

## 10. Tự kiểm tra

1. Vì sao không thể nói Lucene và inverted index là cùng một khái niệm?
2. Nếu index có 3 primary shard, 1 replica cho mỗi primary và đủ node phân bổ, sẽ có bao nhiêu shard copy? Có bao nhiêu Lucene index trong các shard copy này?
3. Khi query `match` không tìm thấy một tên sản phẩm tiếng Việt, bạn sẽ kiểm tra analyzer ở thời điểm nào và bằng công cụ nào?
4. Vì sao `term` trên `category: keyword` phù hợp để lọc, còn `match` trên `title: text` phù hợp hơn để tìm kiếm toàn văn?
5. Refresh khác flush ở điểm nào? Vì sao gọi refresh sau mọi lần ghi thường không có lợi?
6. Khi cần sort theo giá, dữ liệu từ posting list của `title` có đủ không? Cấu trúc nào có thể hỗ trợ việc sort?

**Đáp án gợi ý:** (1) Lucene là thư viện tìm kiếm, inverted index chỉ là một cấu trúc dữ liệu; (2) 6 shard copy, tương ứng 6 Lucene index nếu tất cả copy đều được phân bổ; (3) kiểm tra cả index-time và search-time analyzer bằng `_analyze`; (4) do cách phân tích term và mục đích của từng kiểu field; (5) refresh giúp dữ liệu nhìn thấy qua search, flush liên quan commit/translog; (6) không, có thể cần `doc_values` trên field số `price`.

## 11. Ghi nhớ để học phần tiếp theo

Đường đi cốt lõi của tìm kiếm toàn văn là **document → mapping/analyzer → term → chỉ mục đảo trong Lucene segment → truy vấn tại shard → Elasticsearch hợp nhất kết quả**. Nắm đường đi này giúp bạn lý giải được vì sao thay analyzer phải cân nhắc reindex, vì sao shard và refresh ảnh hưởng hiệu năng, và vì sao relevance khác với lọc chính xác.

Ở các bài tiếp theo, hãy dùng mô hình này khi học **mapping và analyzer**, **Query DSL và BM25**, **aggregation/doc values**, **vector search** và **quản trị shard/replica**. Khi tích hợp Java hoặc Spring Data Elasticsearch, ứng dụng sẽ gọi các API ở tầng Elasticsearch; những cơ chế Lucene ở bên dưới vẫn quyết định phần lớn khả năng tìm kiếm và chi phí thực thi.
