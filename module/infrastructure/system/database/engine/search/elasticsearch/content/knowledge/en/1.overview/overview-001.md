# Elasticsearch là gì và bài toán tìm kiếm mà nó giải quyết

## 1. Bối cảnh: vì sao ứng dụng cần một công cụ tìm kiếm chuyên dụng?

Giả sử một cửa hàng trực tuyến lưu hàng triệu sản phẩm. Người dùng gõ **“tai nghe bluetooth chống ồn”** và mong hệ thống trả về các sản phẩm phù hợp nhất, kể cả khi tên sản phẩm không chứa nguyên văn cả cụm từ. Họ còn muốn lọc theo mức giá, thương hiệu, tình trạng còn hàng và xem số lượng sản phẩm ở từng nhóm. Tất cả phải diễn ra đủ nhanh để phục vụ trải nghiệm tìm kiếm tương tác.

Một câu SQL như `WHERE name LIKE '%tai nghe bluetooth chống ồn%'` chỉ tìm chuỗi con theo cách tương đối cứng nhắc. Nó không tự giải quyết việc tách từ, đánh giá độ liên quan, kết hợp nhiều trường nội dung hay tổng hợp kết quả theo các bộ lọc. Cơ sở dữ liệu quan hệ vẫn có các khả năng *full-text search* riêng (ví dụ PostgreSQL), nhưng khi nhu cầu tìm kiếm và phân tích trở nên phức tạp, một công cụ chuyên dụng thường thuận tiện hơn.

**Elasticsearch** là công cụ tìm kiếm và phân tích dữ liệu phân tán, xây dựng trên Apache Lucene. Nó lưu và lập chỉ mục các **document** dạng JSON, cung cấp API để tìm kiếm toàn văn, lọc dữ liệu có cấu trúc, xếp hạng kết quả, tổng hợp số liệu và thực hiện một số kiểu tìm kiếm vector. Elasticsearch thường được dùng như một **hệ thống chỉ mục phục vụ tìm kiếm** bên cạnh cơ sở dữ liệu nghiệp vụ, chứ không mặc nhiên thay thế cơ sở dữ liệu giao dịch.

Trong phạm vi module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta sẽ đi từ khái niệm document, mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Bài này tạo nền tảng để hiểu **Elasticsearch giải quyết vấn đề gì, bằng cơ chế nào và khi nào nên chọn nó**.

### Sau bài học, bạn có thể

- Phân biệt tìm kiếm toàn văn với so khớp chuỗi hoặc lọc chính xác.
- Giải thích vai trò của document, index, mapping, analyzer, inverted index, Query DSL và `_score`.
- Đọc một truy vấn tìm kiếm có lọc, sắp xếp và aggregation cơ bản.
- Nhận diện các tình huống Elasticsearch phù hợp, cùng chi phí vận hành và ràng buộc dữ liệu cần tính đến.

## 2. Những bài toán Elasticsearch giải quyết

| Bài toán | Mong muốn của người dùng | Khả năng liên quan trong Elasticsearch |
| --- | --- | --- |
| Tìm kiếm toàn văn | Tìm “tai nghe chống ồn” trong tên và mô tả dù không trùng nguyên văn | `match`, `multi_match`, phân tích văn bản bằng analyzer |
| Xếp hạng độ liên quan | Sản phẩm khớp sát ý định xuất hiện trước kết quả chỉ trùng vài từ | Relevance scoring, BM25, boost theo trường, điều chỉnh truy vấn |
| Tìm kiếm kèm điều kiện | Chỉ xem sản phẩm còn hàng, giá dưới 2 triệu | `bool.filter`, `term`, `range` |
| Bộ lọc nhiều chiều | Hiển thị số lượng theo danh mục, khoảng giá hoặc thương hiệu | Aggregations (thường dùng cho faceted search) |
| Dữ liệu nhật ký/sự kiện | Tra cứu sự kiện theo nội dung, thời gian, dịch vụ và thống kê | Lập chỉ mục document, lọc thời gian, aggregations |
| Tìm theo ý nghĩa | Tìm sản phẩm có nội dung gần nghĩa với câu hỏi | Vector embeddings, kNN và kết hợp tìm kiếm từ vựng với vector |
| Lượng dữ liệu và truy vấn tăng | Phân tán dữ liệu, phục vụ tải đọc lớn hơn | Shard, replica, cluster nhiều node; phải thiết kế và đo hiệu năng thực tế |

Elasticsearch **không mặc nhiên** hiểu từ đồng nghĩa, dấu tiếng Việt, lỗi chính tả hay ý định ngữ nghĩa. Các hành vi đó cần analyzer, synonym, fuzzy query, mô hình embedding và chiến lược xếp hạng thích hợp. Việc “đã dùng Elasticsearch” tự nó không bảo đảm tìm kiếm tốt.

### Ví dụ: cùng một yêu cầu, nhiều lớp xử lý

Với truy vấn **“tai nghe chống ồn dưới 2 triệu”**, ứng dụng thường cần tách ý định thành:

1. **Nội dung cần tìm:** “tai nghe chống ồn” → truy vấn toàn văn vào `name`, `description`.
2. **Điều kiện cứng:** `price <= 2000000`, `stock > 0` → bộ lọc chính xác.
3. **Thứ tự kết quả:** ưu tiên sản phẩm khớp tên hơn mô tả, có thể dùng thêm tín hiệu kinh doanh phù hợp.
4. **Thông tin hỗ trợ:** số kết quả, nhóm danh mục, phân bố giá → aggregation.

Sự phân tách này quan trọng: **một điều kiện lọc** quyết định document có được xuất hiện hay không; **điểm liên quan** quyết định thứ tự ưu tiên giữa các document đáp ứng điều kiện.

## 3. Mô hình dữ liệu và cách tìm kiếm hoạt động

### 3.1. Document, index và mapping

Một **document** là bản ghi JSON có thể chứa văn bản, số, ngày giờ, mảng và đối tượng lồng nhau. Chẳng hạn:

```json
{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây, pin 30 giờ, phù hợp đi làm",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "created_at": "2026-11-01"
}
```

Một **index** là tập hợp document được lập chỉ mục theo quy tắc chung; có thể hình dung gần với một tập dữ liệu để tìm kiếm, nhưng không đồng nhất với “table” trong SQL. Document có `_id`, các trường nguồn thường được lưu trong `_source`, còn cấu trúc phục vụ tìm kiếm được Lucene xây dựng riêng.

**Mapping** mô tả cách các trường được xử lý:

| Kiểu trường | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| `text` | Phân tích thành token để tìm kiếm toàn văn | `name`, `description` |
| `keyword` | Giá trị nguyên khối để lọc, nhóm, sắp xếp chính xác | `category`, mã sản phẩm |
| `integer`, `long`, `float`, `scaled_float` | Dữ liệu số và phép lọc/tổng hợp phù hợp | `stock`, `price` |
| `date` | Tìm theo khoảng thời gian, sắp xếp và thống kê | `created_at` |
| `boolean` | Điều kiện đúng/sai | `active` |
| `dense_vector` | Biểu diễn embedding phục vụ tìm kiếm tương tự | `embedding` |

Kiểu trường ảnh hưởng trực tiếp đến cách truy vấn. Ví dụ, với `name` kiểu `text`, ta thường dùng `match` để tìm sản phẩm theo từ; với `category` kiểu `keyword`, dùng `term` để lọc danh mục chính xác. Gán sai kiểu ngay từ đầu có thể khiến truy vấn kém hiệu quả hoặc không đáp ứng được nhu cầu; một số thay đổi mapping/analyzer cần tạo index mới và **reindex** dữ liệu.

### 3.2. Analyzer và inverted index

Khi lập chỉ mục một trường `text`, Elasticsearch dùng **analyzer** để biến văn bản thành các token có thể tra cứu. Các bước có thể bao gồm tách token, chuyển chữ thường, chuẩn hóa và các bộ lọc khác tùy cấu hình. Ví dụ đơn giản hóa:

```text
Văn bản:  "Tai nghe Bluetooth chống ồn"
Token:    ["tai", "nghe", "bluetooth", "chống", "ồn"]
```

Đây chỉ là minh họa: token thực tế phụ thuộc analyzer và phiên bản/cấu hình. Đặc biệt với tiếng Việt, chất lượng tách từ và xử lý có dấu/không dấu cần được kiểm thử trên ngữ liệu thực tế.

Lucene xây dựng **inverted index** (chỉ mục đảo), tức là từ token có thể tra về những document chứa nó. Minh họa:

| Token | Danh sách document |
| --- | --- |
| `tai` | 101, 103 |
| `nghe` | 101, 103 |
| `bluetooth` | 101 |
| `chống` | 101, 103 |
| `ồn` | 101, 103 |

Khi tìm kiếm, truy vấn cũng được phân tích theo quy tắc tương ứng; hệ thống tìm các document ứng viên qua chỉ mục đảo, áp dụng điều kiện lọc và tính điểm. Đây là một lý do tìm kiếm toàn văn thường hiệu quả hơn việc quét mọi nội dung để kiểm tra chuỗi con.

```mermaid
flowchart LR
    A["Document JSON"] --> B["Mapping + analyzer"]
    B --> C["Inverted index"]
    Q["Câu truy vấn"] --> D["Query DSL + phân tích truy vấn"]
    C --> E["Tìm ứng viên, lọc, tính điểm"]
    D --> E
    E --> R["Hits + aggregations"]
```

### 3.3. Độ liên quan và BM25

Kết quả tìm kiếm toàn văn thường có `_score`: điểm được tính từ truy vấn và nội dung document. Trong nhiều truy vấn toàn văn, Elasticsearch sử dụng mô hình độ liên quan **BM25** theo cấu hình mặc định. Các yếu tố như độ phổ biến của từ trong tập document, tần suất từ trong document và độ dài trường góp phần xác định điểm; ứng dụng cũng có thể boost một trường hoặc bổ sung tín hiệu xếp hạng.

Ví dụ, nếu từ “tai nghe” xuất hiện trực tiếp trong `name`, ta có thể boost `name` cao hơn `description`. Tuy nhiên `_score` **không phải xác suất đúng** và không mang ý nghĩa tuyệt đối giữa những truy vấn khác nhau. Muốn đánh giá chất lượng, cần bộ truy vấn và kết quả mong đợi để đo độ liên quan thực tế.

### 3.4. Near real-time, shard và replica

Elasticsearch là hệ thống **near real-time** đối với tìm kiếm: document đã được ghi thành công chưa chắc xuất hiện ngay trong kết quả `_search`; nó thường cần một lần **refresh** trước khi có thể tìm thấy. `refresh` khác với việc bảo đảm bền vững dữ liệu và khác với `flush`.

Mỗi index có thể chia thành các **primary shard** để phân phối phần dữ liệu; **replica shard** giữ bản sao và có thể hỗ trợ truy vấn lẫn khả năng sẵn sàng khi node lỗi. Nhiều node tạo thành cluster. Việc tăng số shard/node có thể giúp mở rộng nhưng cũng phát sinh chi phí bộ nhớ, điều phối và truyền dữ liệu; số shard phải dựa trên kích thước dữ liệu và tải thực tế, không phải càng nhiều càng tốt.

## 4. Ví dụ API: xây dựng tìm kiếm sản phẩm cơ bản

Các ví dụ dưới đây dùng cú pháp HTTP/JSON của Elasticsearch (có thể thực hiện trong Kibana Dev Tools hoặc HTTP client được cấu hình phù hợp). Chúng minh họa một index mới có tên `products`.

### Bước 1: tạo index và mapping

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "stock": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}
```

`name` hỗ trợ cả tìm kiếm toàn văn (`name`) và các thao tác chính xác trên biến thể `name.keyword`. `price` dùng `long` để lưu số tiền nguyên theo đơn vị đồng trong ví dụ, tránh sai số do số thực nhị phân.

### Bước 2: thêm dữ liệu

```http
PUT /products/_doc/101
{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây, pin 30 giờ, phù hợp đi làm",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "created_at": "2026-11-01"
}

PUT /products/_doc/102
{
  "name": "Ốp lưng điện thoại",
  "description": "Ốp bảo vệ mỏng nhẹ cho điện thoại",
  "category": "accessories",
  "price": 180000,
  "stock": 30,
  "created_at": "2026-11-02"
}

PUT /products/_doc/103
{
  "name": "Tai nghe chụp tai cho văn phòng",
  "description": "Nghe nhạc và gọi điện với micro chống ồn",
  "category": "audio",
  "price": 990000,
  "stock": 7,
  "created_at": "2026-11-03"
}
```

Để bài thực hành có kết quả tìm kiếm ngay sau khi ghi, có thể gọi:

```http
POST /products/_refresh
```

**Lưu ý:** gọi refresh thủ công liên tục sau mỗi lần ghi trong ứng dụng thật có thể gây tốn tài nguyên. Thường nên để cơ chế refresh tự động hoạt động hoặc chọn chính sách refresh phù hợp với yêu cầu nghiệp vụ.

### Bước 3: tìm toàn văn, lọc và xếp hạng

```http
GET /products/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ]
}
```

Trong truy vấn này:

- `multi_match` tìm trên `name` và `description`; `name^3` tăng trọng số khớp tên so với mô tả. Đây là hệ số boost, không có nghĩa điểm sẽ tăng đúng ba lần trong mọi trường hợp.
- `bool.must` chứa điều kiện toàn văn tham gia tính `_score`; `bool.filter` áp điều kiện chính xác và không đóng góp điểm liên quan.
- `term` trên trường `keyword` lọc danh mục `audio`; `range` lọc theo giá và số hàng còn lại.
- `_score` giảm dần giúp ưu tiên độ liên quan, còn `price` tăng dần dùng để phân định thứ tự khi điểm bằng nhau.

Phản hồi `_search` có `hits.total` (thông tin tổng số kết quả theo cách Elasticsearch báo cáo) và `hits.hits` chứa các document, thường gồm `_id`, `_score` và `_source`. Không nên dựa vào một thứ tự cụ thể giữa document 101 và 103 khi chưa chạy trên dữ liệu và analyzer thực tế.

### Bước 4: thống kê bằng aggregation

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "so_luong_theo_danh_muc": {
      "terms": { "field": "category", "size": 10 }
    },
    "gia_trung_binh": {
      "avg": { "field": "price" }
    }
  }
}
```

`size: 0` yêu cầu không trả danh sách hits trong ví dụ thống kê. `terms` tạo nhóm theo danh mục và `avg` tính giá trung bình. Theo dữ liệu mẫu ở trên, `audio` có 2 document và `accessories` có 1 document, giả sử không có document nào khác trong index.

Khi ghép aggregation với `query`, aggregation thường áp trên tập document khớp truy vấn; điều này cần cân nhắc khi xây bộ lọc nhiều chiều. Các kiểu aggregation khác như `date_histogram`, `range`, `sum` và `cardinality` mở rộng khả năng phân tích, nhưng không thay thế mọi nhu cầu tính toán giao dịch hay báo cáo phức tạp trong hệ thống dữ liệu khác.

## 5. Elasticsearch khác gì so với SQL và các hướng tìm kiếm khác?

| Khía cạnh | Cơ sở dữ liệu quan hệ | Elasticsearch |
| --- | --- | --- |
| Mục tiêu chính | Lưu trữ nghiệp vụ có ràng buộc, quan hệ và giao dịch | Lập chỉ mục, truy vấn tìm kiếm và phân tích document |
| Toàn vẹn dữ liệu | Giao dịch, khóa và ràng buộc toàn vẹn theo hệ quản trị | Không cung cấp cùng mô hình giao dịch nhiều bản ghi và quan hệ như RDBMS |
| Tìm kiếm văn bản | Có thể dùng `LIKE` hoặc full-text search riêng của hệ quản trị | Analyzer, chỉ mục đảo, Query DSL, relevance scoring là năng lực trọng tâm |
| Truy vấn kết hợp | SQL, join, index B-tree/GIN/... tùy hệ | Truy vấn document, filter, aggregation; mô hình dữ liệu thường phi chuẩn hóa |
| Đồng bộ và cập nhật | Thường là dữ liệu nguồn nghiệp vụ | Có thể là bản sao phục vụ tìm kiếm; cần cơ chế đồng bộ, xử lý độ trễ/lỗi |
| Vận hành | Tùy hệ CSDL, tối ưu giao dịch và cấu trúc dữ liệu | Cần quan tâm shard, replica, heap, disk, refresh, merge và snapshot |

Ví dụ kiến trúc cho thương mại điện tử:

```mermaid
flowchart LR
    U["Người dùng"] --> API["Ứng dụng / Search API"]
    API --> ES["Elasticsearch index"]
    DB["CSDL nghiệp vụ"] --> SYNC["Luồng đồng bộ / indexer"]
    SYNC --> ES
    API --> DB
```

CSDL nghiệp vụ có thể là nguồn sự thật cho tồn kho và đơn hàng; Elasticsearch phục vụ truy vấn tìm kiếm sản phẩm. Dữ liệu đồng bộ có thể qua sự kiện, CDC, hàng đợi hoặc tác vụ định kỳ. Cần quy định cách xử lý ghi trùng, ghi lệch thứ tự, thất bại và độ trễ để kết quả tìm kiếm không khiến người dùng hiểu sai trạng thái giao dịch. Với nghiệp vụ quan trọng, giá hoặc tồn kho có thể cần được xác nhận lại từ nguồn dữ liệu chính trước khi đặt hàng.

Nếu ứng dụng nhỏ, lượng dữ liệu vừa phải và chức năng tìm kiếm đơn giản, full-text search tích hợp sẵn trong PostgreSQL hoặc hệ quản trị hiện dùng có thể đáp ứng tốt với chi phí thấp hơn. Elasticsearch phù hợp hơn khi ứng dụng cần phối hợp nhiều kiểu truy vấn, điều chỉnh relevance, faceted search, thống kê và quy mô truy cập đủ lớn để biện minh cho hạ tầng chuyên dụng. Lựa chọn nên dựa trên thử nghiệm chất lượng tìm kiếm và tải thật.

## 6. Tìm kiếm vector nằm ở đâu trong bức tranh tổng thể?

Tìm kiếm toàn văn theo **từ vựng** mạnh ở các tên riêng, mã sản phẩm và từ khóa xuất hiện rõ trong tài liệu. Nhưng người dùng có thể tìm **“thiết bị giúp tập trung khi làm việc ở nơi ồn ào”**, trong khi mô tả sản phẩm là **“tai nghe chống ồn chủ động”**. Hai câu liên quan về nghĩa nhưng không nhất thiết trùng nhiều token.

Với **vector search**, nội dung sản phẩm và câu hỏi có thể được một mô hình biến thành các *embedding* (vector số). Elasticsearch hỗ trợ lưu và tìm các vector gần nhau, thường sử dụng tìm kiếm lân cận gần đúng (ANN/kNN) để truy hồi hiệu quả. Embedding phải được tạo từ mô hình hoặc quy trình thích hợp; chỉ khai báo `dense_vector` không khiến hệ thống tự hiểu ngữ nghĩa tiếng Việt.

Trong ứng dụng thực, **hybrid search** kết hợp tín hiệu từ khóa và vector có thể hữu ích: từ khóa giúp giữ độ chính xác cho tên/mã, còn vector mở rộng khả năng tìm theo ý nghĩa. Chất lượng vẫn phụ thuộc embedding, dữ liệu, cách kết hợp điểm và đánh giá bằng truy vấn thực tế. Vector search bổ sung một cách truy hồi, không tự động thay thế analyzer hay bộ lọc có cấu trúc.

## 7. Những giới hạn và quyết định thiết kế phải biết sớm

**Tính nhất quán và thời điểm hiển thị.** Refresh khiến tìm kiếm có độ trễ so với thao tác ghi. Nếu dữ liệu nguồn nằm ở hệ khác, còn có độ trễ đồng bộ. Trước khi dùng kết quả tìm kiếm để ra quyết định giao dịch, cần xác định trường nào yêu cầu đọc lại từ nguồn chính.

**Mapping, analyzer và chất lượng nội dung.** Các loại trường, tokenization, từ đồng nghĩa, dấu tiếng Việt, đơn vị số và định dạng ngày tháng cần được thiết kế có chủ đích. Tăng số lượng trường tùy tiện dẫn tới khó quản lý mapping và tốn tài nguyên. Khi thay đổi cách lập chỉ mục, thường cần xây index mới, reindex và chuyển alias để giảm gián đoạn.

**Tài nguyên và tính phân tán.** Elasticsearch tiêu thụ CPU, RAM, dung lượng đĩa và băng thông cho lập chỉ mục, refresh, merge, tìm kiếm và replica. Aggregation có cardinality lớn, truy vấn wildcard quá rộng, phân trang quá sâu hoặc quá nhiều shard đều có thể gây chậm. Cần đo latency, throughput, dung lượng và tài nguyên dưới tải thực tế trước khi kết luận hệ thống đáp ứng yêu cầu.

**Bảo mật và phục hồi.** Triển khai thực tế cần xác thực, phân quyền, mã hóa kết nối, giới hạn quyền ứng dụng và quản lý bí mật. Replica giúp tăng tính sẵn sàng nhưng **không phải bản sao lưu**; phải có snapshot, lưu trữ snapshot phù hợp và định kỳ thử khôi phục.

**Kết nối ứng dụng.** Trong Java/Spring Boot có thể dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Cần kiểm tra tương thích phiên bản client/server, cấu hình kết nối an toàn và xác định rõ việc ánh xạ document, cập nhật chỉ mục, xử lý lỗi/timeout và kiểm thử truy vấn. Chi tiết sẽ được học ở các phần tích hợp của module.

## 8. Tình huống áp dụng và bài thực hành tư duy

| Tình huống | Có nên cân nhắc Elasticsearch? | Lý do |
| --- | --- | --- |
| Danh mục sản phẩm lớn, tìm kiếm nhiều trường, lọc đa chiều, xếp hạng | Có | Kết hợp full-text search, relevance và aggregation |
| Tra cứu log/sự kiện theo từ khóa và thời gian ở quy mô đáng kể | Có | Index document, filter và phân tích theo thời gian |
| Trang quản trị vài nghìn bản ghi, chỉ tìm chính xác mã/ID | Thường chưa cần | Index truyền thống trong CSDL chính có thể đơn giản và đủ nhanh |
| Xử lý chuyển tiền, kiểm tra số dư có tính giao dịch mạnh | Không dùng làm hệ lưu trữ giao dịch chính | Không thay được các bảo đảm giao dịch và ràng buộc của hệ quản trị phù hợp |
| Tìm tài liệu theo ngữ nghĩa và từ khóa kết hợp | Có thể | Kết hợp lexical search, embedding/vector và bộ lọc |

Thử trả lời ba câu hỏi sau trước khi chuyển sang chủ đề mapping và Query DSL:

1. Với tìm kiếm “áo khoác đen dưới 800 nghìn”, thành phần nào nên là truy vấn toàn văn, thành phần nào nên là filter? Nếu cần đếm số mặt hàng theo thương hiệu, dùng cơ chế gì?
2. Một sản phẩm vừa được cập nhật giá trong CSDL chính nhưng kết quả tìm kiếm vẫn hiển thị giá cũ. Có những nguồn độ trễ nào và cần kiểm tra đâu trước?
3. Khi người dùng tìm “máy tính xách tay” nhưng dữ liệu chỉ chứa “laptop”, việc chỉ dùng `match` có đảm bảo trả kết quả mong muốn không? Bạn có thể thử nghiệm cách nào với synonym hoặc vector search?

**Ghi nhớ:** Elasticsearch tạo ra giá trị khi ứng dụng cần tìm và xếp hạng document theo nội dung, lọc dữ liệu có cấu trúc và phân tích tập kết quả. Chất lượng tìm kiếm phụ thuộc cả thiết kế dữ liệu, cấu hình truy vấn, quy trình đồng bộ và phép đo trên dữ liệu thực, không chỉ ở việc cài đặt một cluster.
