# Khi nên dùng Elasticsearch và khi cần giữ dữ liệu gốc ở hệ thống khác

## Mục tiêu và bối cảnh

Elasticsearch là công cụ lập chỉ mục, tìm kiếm và phân tích dữ liệu dạng document được xây dựng trên Apache Lucene. Khi xây dựng ứng dụng, câu hỏi quan trọng không chỉ là **"Elasticsearch tìm được gì?"** mà còn là **"Elasticsearch có nên là nơi ghi nhận sự thật nghiệp vụ hay chỉ phục vụ một cách đọc dữ liệu chuyên biệt?"**. Quyết định này ảnh hưởng trực tiếp đến tính đúng đắn, độ trễ cập nhật, chi phí vận hành và khả năng khôi phục dữ liệu khi gặp sự cố.

Trong phạm vi **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bài học đặt Elasticsearch vào kiến trúc ứng dụng thực tế: dùng inverted index, analyzer, Query DSL, relevance scoring, aggregation và vector search đúng chỗ; đồng thời nhận biết lúc nào vẫn cần cơ sở dữ liệu giao dịch, kho dữ liệu phân tích hoặc object storage. Các bài tiếp theo có thể đi sâu vào mapping, shard, tối ưu truy vấn, bảo mật, snapshot và tích hợp Java/Spring Data Elasticsearch.

Sau bài này, người học có thể:

- Nhận diện các yêu cầu mà Elasticsearch tạo ra lợi thế thực sự.
- Phân biệt **dữ liệu gốc (system of record)**, **chỉ mục tìm kiếm (search index)** và **bản sao phục vụ đọc (read model)**.
- Chọn cách kết hợp Elasticsearch với PostgreSQL, MySQL, hệ thống sự kiện hoặc kho lưu trữ khác.
- Phác thảo luồng ghi, đồng bộ, tìm kiếm, xử lý lỗi và tái lập chỉ mục.
- Đánh giá giới hạn nhất quán, vận hành và bảo mật trước khi đưa hệ thống vào production.

## 1. Elasticsearch giải quyết tốt kiểu bài toán nào?

### 1.1. Tìm kiếm toàn văn có đánh giá độ liên quan

Một truy vấn như "tai nghe khử ồn dùng họp online" không đơn thuần là phép so sánh bằng với tên sản phẩm. Người dùng có thể gõ sai chính tả, thiếu dấu, đảo thứ tự từ, dùng từ gần nghĩa hoặc muốn kết quả phù hợp nhất xuất hiện trước.

Elasticsearch thường phù hợp khi ứng dụng cần phối hợp nhiều khả năng:

- **Full-text search:** phân tích văn bản thành token, tìm theo nhiều trường, cụm từ hoặc biến thể.
- **Relevance scoring:** xếp hạng kết quả dựa trên mức độ khớp và các tín hiệu bổ sung; trong truy vấn từ vựng, thuật toán phổ biến là BM25.
- **Highlighting:** hiển thị phần văn bản liên quan đến từ khóa.
- **Autocomplete / search-as-you-type:** gợi ý trong lúc nhập, được thiết kế qua mapping và analyzer phù hợp.
- **Fuzzy search:** chịu lỗi gõ trong giới hạn và với chi phí truy vấn cần kiểm soát.
- **Filtering và sorting:** kết hợp từ khóa với trạng thái, nhãn, khoảng giá, thời gian hay thuộc tính khác.

Cơ chế inverted index giúp truy xuất các document chứa token phù hợp hiệu quả hơn việc liên tục dùng biểu thức tìm chuỗi trên một bảng dữ liệu lớn. Tuy nhiên, lợi thế thực tế phải đo bằng workload cụ thể; cơ sở dữ liệu quan hệ cũng có full-text search và index hữu ích, đủ tốt trong nhiều hệ thống nhỏ hoặc vừa.

**Ví dụ:** một sàn thương mại điện tử cần tìm "cà phê rang mộc", ưu tiên tên sản phẩm, lọc theo thương hiệu và khoảng giá, phân trang và hiển thị số lượng sản phẩm theo loại. Elasticsearch là ứng viên đáng thử nghiệm vì tập hợp các yêu cầu này phù hợp với cơ chế tìm kiếm của nó.

### 1.2. Lọc và tổng hợp nhanh trên dữ liệu đã lập chỉ mục

Elasticsearch hỗ trợ aggregation: đếm theo nhóm, histogram theo thời gian, thống kê giá trị và nhiều kiểu phân tích trong cùng request tìm kiếm.

Ví dụ giao diện lọc sản phẩm có thể hiển thị:

- Có bao nhiêu sản phẩm ở từng danh mục?
- Khoảng giá của tập kết quả đang tìm?
- Phân bố số bản ghi theo ngày cập nhật?
- Số sự kiện lỗi theo dịch vụ trong khoảng thời gian được chọn?

Các trường dành cho lọc, sắp xếp và aggregation thường dùng kiểu như **keyword**, số, ngày, boolean và được tổ chức phù hợp với truy cập cột qua **doc values**. Một trường văn bản kiểu **text** phục vụ phân tích token không tự động là lựa chọn đúng cho mọi yêu cầu group/sort.

**Giới hạn cần nhớ:** không phải mọi aggregation đều chính xác tuyệt đối hoặc rẻ. Ví dụ, cardinality aggregation tính số giá trị phân biệt theo hướng xấp xỉ; terms aggregation phân tán có thể có sai số hoặc giới hạn bucket tùy cách truy vấn. Thống kê tài chính hoặc số liệu cần đối soát chính xác vẫn phải được xác minh bằng nguồn dữ liệu chuẩn và thuật toán tương ứng.

### 1.3. Tra cứu log, sự kiện và dữ liệu quan sát hệ thống

Khi lượng log lớn, người vận hành muốn lọc theo thời gian, service, trace ID, mức độ lỗi, thông điệp và phân tích xu hướng. Elasticsearch có thể trở thành tầng tìm kiếm của một pipeline observability.

Điều đó không bắt buộc mọi log phải được lưu vô thời hạn trong Elasticsearch. Một kiến trúc thường gặp là giữ bản gốc hoặc dữ liệu lưu trữ dài hạn trong object storage, còn Elasticsearch lưu tập dữ liệu phục vụ truy vấn theo thời gian lưu giữ, phân tầng lưu trữ và ngân sách.

### 1.4. Tìm kiếm theo vị trí và tìm kiếm ngữ nghĩa

Elasticsearch có kiểu dữ liệu địa lý và truy vấn theo khoảng cách, vùng hoặc quan hệ không gian. Với dữ liệu biểu diễn bằng vector, nó cũng hỗ trợ các cách truy xuất dựa trên độ gần trong không gian vector, kể cả tìm kiếm lân cận gần đúng khi tính năng và cấu hình phù hợp.

Ví dụ:

- Tìm cửa hàng trong bán kính được chỉ định rồi lọc theo danh mục.
- Truy xuất đoạn tài liệu liên quan tới câu hỏi bằng embedding.
- Kết hợp tín hiệu từ khóa, điều kiện lọc và điểm tương đồng vector trong một hệ thống tìm kiếm.

**Vector search không đồng nghĩa với câu trả lời chính xác về nghiệp vụ.** Chất lượng phụ thuộc embedding, dữ liệu, quyền truy cập, phương pháp kết hợp và bộ đánh giá relevance. Một vector index không tự động thay thế cơ sở dữ liệu gốc hoặc kiểm tra quyền đọc tài liệu.

## 2. Khi nào Elasticsearch không nên là nơi giữ sự thật nghiệp vụ?

Hãy phân biệt hai nhiệm vụ:

- **System of record:** nơi được ủy quyền quyết định trạng thái đúng của thực thể theo luật nghiệp vụ, như số dư, đơn hàng đã thanh toán, số lượng tồn kho được chốt hoặc quan hệ sở hữu.
- **Search index / read model:** cách biểu diễn dữ liệu được tối ưu hóa cho tìm kiếm và đọc, có thể tạo lại từ system of record và thường được cập nhật bất đồng bộ.

Elasticsearch là một hệ thống lưu trữ có khả năng ghi, đọc, replication, optimistic concurrency và snapshot. Nó **không chỉ là cache**. Tuy nhiên, khi ứng dụng cần ràng buộc quan hệ, giao dịch phối hợp nhiều bản ghi hoặc kiểm soát trạng thái nghiệp vụ chặt chẽ, cơ sở dữ liệu chuyên cho giao dịch thường phù hợp hơn làm nguồn chính.

### 2.1. Giao dịch nhiều thực thể và ràng buộc nghiệp vụ

Xét việc đặt hàng: cần xác nhận đơn, trừ tồn kho, ghi thanh toán và bảo đảm không bán vượt số lượng. Một thay đổi có thể liên quan nhiều bảng và nhiều quy tắc nhất quán.

Elasticsearch có tính nguyên tử ở phạm vi thao tác document riêng lẻ và hỗ trợ cơ chế kiểm soát xung đột cập nhật, nhưng **không cung cấp giao dịch ACID đa document tương đương một giao dịch quan hệ** để bảo đảm tất cả bước nghiệp vụ trên cùng commit hoặc cùng rollback.

Vì vậy:

- Ghi đơn hàng, thanh toán, hạn mức, tồn kho chuẩn: dùng hệ thống giao dịch có ràng buộc phù hợp.
- Tìm sản phẩm, lọc trạng thái đang bán, gợi ý gần đúng: có thể dùng Elasticsearch.
- Khi người dùng bấm "Đặt hàng": xác minh lại giá, tồn kho và điều kiện mua trong nguồn giao dịch; không lấy kết quả tìm kiếm làm quyết định cuối.

### 2.2. Quan hệ phức tạp và dữ liệu thay đổi liên tục

Elasticsearch xử lý document tốt nhưng không phải trình thay thế trực tiếp cho mọi phép join, khóa ngoại, unique constraint hay cập nhật phân tán nhiều bảng. Dữ liệu tìm kiếm thường được **denormalize**: đưa các thuộc tính cần hiển thị hoặc lọc vào cùng một document.

Ví dụ thông tin sản phẩm tìm kiếm có tên thương hiệu và tên danh mục. Khi thương hiệu đổi tên, nhiều document liên quan có thể cần cập nhật. Đây là một chi phí của việc tối ưu cho đọc.

Trong hệ thống nhiều quan hệ và nhiều cập nhật nhỏ, chi phí đồng bộ, cập nhật chỉ mục và xử lý trường hợp dữ liệu không nhất quán có thể vượt lợi ích tìm kiếm.

### 2.3. Yêu cầu "đọc ngay giá trị vừa ghi" bằng truy vấn tìm kiếm

Elasticsearch có mô hình **near real-time search**: một thay đổi đã được xác nhận ghi chưa nhất thiết lập tức hiển thị trong kết quả **_search**; document thường trở nên tìm được sau một lần refresh phù hợp. Một số API đọc document theo ID có đặc tính realtime khác với search, nhưng điều này không biến toàn bộ hệ thống thành cơ sở dữ liệu giao dịch đồng bộ.

Có thể yêu cầu chờ refresh trong một số thao tác khi thật cần, đổi lại độ trễ và chi phí tài nguyên. Cách đó cũng không giải quyết giao dịch nguyên tử giữa Elasticsearch và một database khác.

Nếu màn hình xác nhận thanh toán phải phản ánh ngay trạng thái vừa commit, nên lấy trạng thái từ nguồn giao dịch. Một trang kết quả tìm kiếm có thể chấp nhận việc cập nhật xuất hiện muộn hơn vài giây theo SLA được thiết kế.

### 2.4. Dữ liệu chuẩn cần lưu dài hạn, đối soát hoặc tái xử lý

Các ví dụ thường cần nguồn khác:

- **Sổ cái, thanh toán và hồ sơ giao dịch:** ưu tiên tính đúng đắn, kiểm toán và ràng buộc.
- **Sự kiện thô dùng để replay:** có thể giữ trong hệ thống sự kiện hoặc object storage với chính sách retention thích hợp.
- **Phân tích lịch sử và BI quy mô lớn:** một data warehouse hoặc lakehouse có thể phù hợp hơn cho join, ETL, phân tích cột và báo cáo chuẩn.
- **File gốc, ảnh, video, PDF:** thường lưu ở object storage; Elasticsearch giữ metadata, nội dung trích xuất và đường dẫn hoặc định danh tham chiếu.
- **Dữ liệu cá nhân nhạy cảm:** cần xét quyền truy cập, mục đích sử dụng, vòng đời xóa và phạm vi sao chép; không tự động đưa tất cả trường vào index.

### 2.5. Bảng quyết định nhanh

| Nhu cầu chính | Cách tiếp cận nên đánh giá đầu tiên | Vai trò Elasticsearch |
|---|---|---|
| Tra cứu theo khóa chính, cập nhật CRUD đơn giản, dữ liệu không lớn | Database hiện có và index chuẩn | Có thể chưa cần |
| Tìm toàn văn nhiều trường, xếp hạng, gợi ý, lọc linh hoạt | Elasticsearch hoặc công cụ search chuyên dụng | Tầng tìm kiếm |
| Đặt hàng, trừ tồn kho, thanh toán, tính số dư | RDBMS hoặc hệ thống giao dịch thích hợp | Bản sao hỗ trợ tìm kiếm, không quyết định giao dịch |
| Dashboard log/sự kiện theo thời gian | Pipeline sự kiện, lưu trữ phù hợp, search/analytics engine | Truy vấn nóng theo retention |
| Truy xuất văn bản qua embedding | Vector-capable search engine được benchmark | Lập chỉ mục và tìm vector, có thể kết hợp từ khóa |
| Tổng hợp BI phức tạp, đối soát lịch sử chuẩn | Data warehouse / lakehouse hoặc DB chuyên phân tích | Có thể hỗ trợ một tập truy vấn vận hành |
| Tìm kiếm metadata của file lớn | Object storage + nguồn metadata | Lưu index và tham chiếu tới file |
| Dữ liệu search-centric tự quản, không có giao dịch phức tạp | Cân nhắc Elasticsearch làm nguồn chính sau đánh giá | Có thể làm nơi lưu chính nếu chấp nhận đầy đủ ràng buộc vận hành |

Bảng này định hướng lựa chọn, không thay benchmark thực tế. Quy mô nhỏ và truy vấn đơn giản thường nên thử khả năng index/full-text search của database hiện tại trước khi vận hành thêm một hệ thống phân tán.

## 3. Kiến trúc kết hợp: database là nguồn chính, Elasticsearch là mô hình tìm kiếm

Giả sử hệ thống bán hàng có:

- PostgreSQL lưu sản phẩm, biến thể, giá, tồn kho và trạng thái phát hành.
- Elasticsearch lưu một document tìm kiếm đã được làm phẳng cho mỗi sản phẩm hoặc biến thể tùy cách hiển thị.
- API tìm kiếm gọi Elasticsearch để lấy các kết quả liên quan.
- API xác nhận đơn hàng đọc dữ liệu chuẩn và thực hiện giao dịch tại PostgreSQL.

### 3.1. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    U["Người dùng"] --> API["Ứng dụng / Search API"]
    API -->|"Lệnh ghi nghiệp vụ"| DB[("PostgreSQL<br/>Nguồn dữ liệu gốc")]
    DB -->|"Cùng transaction"| OUT[("Outbox sự kiện")]
    OUT -->|"CDC / publisher"| C["Worker lập chỉ mục"]
    C -->|"Upsert / Delete"| ES[("Elasticsearch<br/>Search read model")]
    API -->|"Tìm kiếm / lọc / xếp hạng"| ES
    ES -->|"ID và dữ liệu tìm kiếm"| API
    API -->|"Kiểm tra trạng thái / quyền / giá khi cần"| DB
    DB -.->|"Đọc lại toàn bộ để reindex / đối soát"| C
~~~

**Ý nghĩa của hai đường đọc:** khi người dùng gõ từ khóa, Elasticsearch trả kết quả và điểm relevance. Khi giao dịch cần thông tin chính xác tức thời, ứng dụng kiểm tra hoặc đọc lại từ PostgreSQL. Nếu yêu cầu bảo mật hoặc trạng thái hiện hành không thể chấp nhận dữ liệu cũ, bước kiểm tra nguồn gốc là bắt buộc trước khi trả dữ liệu nhạy cảm hoặc thực hiện hành động.

### 3.2. Thiết kế document tìm kiếm theo nhu cầu đọc

Một bảng quan hệ có thể có product, category, brand và inventory. Search index có thể gom các trường cần tra cứu vào một document:

~~~json
{
  "productId": "P-123",
  "name": "Máy pha cà phê tự động",
  "description": "Có chế độ xay và pha espresso",
  "categoryId": "coffee-machine",
  "categoryName": "Máy pha cà phê",
  "brandName": "Acme",
  "price": 2450000,
  "isActive": true,
  "updatedAt": "2026-11-29T09:00:00Z",
  "sourceVersion": 42
}
~~~

Document này tối ưu cho tìm kiếm, khác với cấu trúc dữ liệu gốc. **sourceVersion** giúp theo dõi phiên bản nghiệp vụ đã được phản ánh trong index. Các thuộc tính thường xuyên thay đổi như tồn kho tức thời cần xem xét kỹ: có thể lập chỉ mục để lọc gần đúng, nhưng kết quả cuối phải xác thực ở database trước khi mua.

Thiết kế một document cho mỗi sản phẩm hoặc mỗi biến thể là lựa chọn nghiệp vụ. Nếu người dùng cần lọc theo kích thước, màu, tồn kho của từng biến thể, chỉ tạo document ở cấp sản phẩm mà không quan tâm quan hệ giữa thuộc tính có thể trả kết quả sai. Khi đó cần thiết kế document hoặc cấu trúc nested phù hợp và đo chi phí truy vấn.

### 3.3. Mapping minh họa

API dưới đây minh họa một index sản phẩm tối giản. Dùng kiểu **text** cho tên/mô tả và **keyword** cho ID/danh mục; trường **name.raw** phục vụ mục đích so sánh/sort chính xác nếu nghiệp vụ thực sự cần.

~~~http
PUT products_search_v1
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "productId": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text", "analyzer": "folded_text" },
      "categoryId": { "type": "keyword" },
      "categoryName": { "type": "keyword" },
      "brandName": { "type": "keyword" },
      "price": { "type": "long" },
      "isActive": { "type": "boolean" },
      "updatedAt": { "type": "date" },
      "sourceVersion": { "type": "long" }
    }
  }
}
~~~

Ở ví dụ này giá được lưu theo **đơn vị tiền nguyên** (không có phần thập phân). Với đơn vị khác, phải thống nhất biểu diễn tiền tệ và quy tắc làm tròn; không chọn kiểu số chỉ dựa vào ví dụ.

**Lưu ý tiếng Việt:** analyzer **standard** cộng **lowercase/asciifolding** là một baseline minh họa khả năng tìm không dấu; nó **không bảo đảm tách từ hoặc hiểu ngữ nghĩa tiếng Việt tốt**. Cần thử nghiệm tập truy vấn thực, xem xét bộ tách từ tiếng Việt tương thích phiên bản hoặc thiết kế analyzer phù hợp. Việc đổi analyzer/index mapping có thể yêu cầu tạo index mới và reindex.

### 3.4. Truy vấn tìm kiếm ví dụ

~~~http
GET products_search_read/_search
Content-Type: application/json

{
  "_source": ["productId", "name", "price", "categoryId"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "máy pha cà phê",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "isActive": true } },
        { "term": { "categoryId": "coffee-machine" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "productId": "asc" }
  ],
  "aggs": {
    "by_category": {
      "terms": { "field": "categoryId", "size": 10 }
    }
  }
}
~~~

Trong ví dụ:

- **multi_match** tìm theo tên và mô tả; **name^3** tăng trọng số cho tên.
- **filter** áp điều kiện chính xác mà không cần tham gia tính điểm relevance.
- **_score** ưu tiên mức độ liên quan; **productId** giúp bổ sung thứ tự ổn định giữa các kết quả bằng điểm.
- **aggregation** đếm số lượng kết quả theo danh mục trong phạm vi truy vấn và filter đang áp dụng.
- **_source** giới hạn dữ liệu trả về, nhưng không thay thế phân quyền tại ứng dụng.

Tên **products_search_read** ở đây giả định là alias trỏ tới index vật lý. Khi cần thay mapping, có thể tạo index phiên bản mới, nạp dữ liệu và chuyển alias theo kế hoạch; hệ thống gọi API không cần đổi tên index trong từng điểm tích hợp.

### 3.5. Một ví dụ luồng ghi an toàn hơn dual-write trực tiếp

Giả sử ứng dụng sửa tên và giá sản phẩm.

1. Trong **một transaction tại PostgreSQL**, cập nhật bản ghi sản phẩm và thêm bản ghi **outbox** chứa ID, version, loại sự kiện và dữ liệu cần đồng bộ.
2. Khi transaction commit, worker đọc outbox qua polling hoặc một giải pháp CDC được vận hành và cấu hình phù hợp.
3. Worker chuyển đổi sang search document, lập chỉ mục/upsert theo một **document ID ổn định** (ví dụ P-123) hoặc xóa document khi sản phẩm không còn được phép tìm.
4. Chỉ đánh dấu sự kiện đã được xử lý sau khi Elasticsearch xác nhận thao tác thành công theo chính sách retry và độ bền đã chọn.
5. Khi xảy ra lỗi mạng hoặc Elasticsearch gián đoạn, worker retry. Việc ghi ở database vẫn có thể thành công độc lập với việc cập nhật chỉ mục tìm kiếm.

Một bản ghi outbox tối giản:

~~~json
{
  "eventId": "evt-9001",
  "aggregateType": "Product",
  "aggregateId": "P-123",
  "aggregateVersion": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:00:00Z"
}
~~~

Nếu worker đọc dữ liệu mới nhất từ database thay vì snapshot trong sự kiện, cần xác định rõ semantics của đồng bộ: một sự kiện cũ có thể được xử lý sau khi thực thể đã thay đổi. Mục tiêu thường là index phản ánh **trạng thái nguồn mới nhất**, không nhất thiết tạo lại mọi trạng thái trung gian.

Không nên thực hiện lần lượt hai lệnh "ghi PostgreSQL rồi ghi Elasticsearch" trong một request và coi như giao dịch nguyên tử. Nếu database commit thành công nhưng ghi Elasticsearch lỗi, hai hệ thống đã lệch nhau. Nếu đảo thứ tự, người dùng có thể nhìn thấy dữ liệu chưa được commit ở database.

### 3.6. Chống ghi đè dữ liệu mới bởi sự kiện cũ

Hệ thống sự kiện thường phải chấp nhận giao hàng ít nhất một lần, retry và sự kiện đến không đúng thứ tự. Vì vậy mỗi entity nên có phiên bản tăng đơn điệu hoặc một cơ chế xác định phiên bản nguồn.

Ví dụ:

~~~text
DB Product P-123: version 42
Event A (version 41): đến muộn
Event B (version 42): đã được lập chỉ mục

Yêu cầu: Event A không được ghi đè version 42.
~~~

Có thể áp dụng logic kiểm tra version ở worker, hoặc cơ chế kiểm soát phiên bản được Elasticsearch hỗ trợ khi phù hợp. Cần thiết kế cẩn thận cả trường hợp **DELETE**, vì xóa rồi tạo lại cùng ID, retry trễ và metadata tombstone có thể gây hồi sinh dữ liệu cũ nếu không có quy tắc xử lý.

**Idempotency** là thuộc tính cốt lõi: xử lý một sự kiện hai lần không được tạo hai document hoặc làm sai trạng thái. Dùng ID ổn định và quy tắc phiên bản là hai công cụ phổ biến, nhưng phải xác thực bằng các trường hợp retry, out-of-order và xóa.

## 4. Độ nhất quán và cách xử lý khi hai hệ thống lệch nhau

Khi dùng database và Elasticsearch cùng lúc, độ lệch dữ liệu cần được định nghĩa thành hành vi có thể quan sát và khôi phục.

| Tình huống | Hệ quả có thể thấy | Cách xử lý thiết kế |
|---|---|---|
| Database ghi xong, sự kiện chưa được index | Kết quả tìm kiếm chưa có dữ liệu mới | Đặt SLA độ trễ index, theo dõi backlog |
| Elasticsearch tạm ngừng hoạt động | Search lỗi hoặc chậm, database vẫn hoạt động | Retry có giới hạn, dead-letter queue, cảnh báo và phương án giảm cấp phù hợp |
| Cùng một sự kiện đến nhiều lần | Có nguy cơ cập nhật hoặc phát sinh bản sao không mong muốn | Document ID ổn định, idempotency |
| Sự kiện cũ đến sau sự kiện mới | Search document có thể bị lùi phiên bản | Kiểm tra sourceVersion, sắp xếp hoặc kiểm soát version |
| Document bị xóa trong nguồn | Search có thể tiếp tục trả tài liệu cũ | Phát sự kiện xóa, cơ chế tombstone/version và đối soát |
| Thay đổi mapping/analyzer | Index cũ không phản ánh cấu trúc mới | Index phiên bản mới, backfill, alias cutover |
| Chỉ mục hỏng hoặc thiếu nhiều bản ghi | Kết quả tìm kiếm không đầy đủ | Reindex từ nguồn chuẩn, có kiểm tra tính toàn vẹn |
| Người dùng cập nhật giá rồi mở kết quả search | Giá hiển thị có thể cũ | Đọc lại từ nguồn giao dịch trong bước xác nhận mua |
| Quyền truy cập vừa bị thu hồi | Index chưa cập nhật ACL có thể trả tài liệu cũ | Thiết kế lọc quyền bắt buộc, kiểm tra ở nguồn tin cậy trước khi tiết lộ nội dung nhạy cảm |

Hai chỉ số rất quan trọng là **indexing lag** (chênh lệch giữa thay đổi ở nguồn và thời điểm dữ liệu có thể tìm thấy) và **consistency drift** (sự khác biệt thực tế giữa các bản ghi trong index và dữ liệu nguồn). Nếu chỉ đo request latency của Elasticsearch, ta có thể bỏ sót lỗi vận hành nghiêm trọng: truy vấn rất nhanh nhưng trả kết quả cũ hoặc thiếu.

### 4.1. Phân biệt độ trễ đồng bộ và refresh

Có ít nhất hai khoảng trễ khác nhau:

1. **Độ trễ pipeline:** sự kiện từ database đến worker và được ghi vào Elasticsearch.
2. **Độ trễ hiển thị qua search:** document đã ghi vào Elasticsearch nhưng cần quá trình refresh trước khi xuất hiện trong truy vấn tìm kiếm thông thường.

Giảm refresh interval hoặc yêu cầu refresh quá mức để "đảm bảo realtime" có thể làm tăng chi phí CPU, I/O và ảnh hưởng throughput. Cần bắt đầu từ trải nghiệm người dùng và SLA, sau đó đo thực tế thay vì luôn tìm độ trễ nhỏ nhất.

### 4.2. Reindex là tính năng vận hành phải có

Khi mapping sai, pipeline bỏ lỡ sự kiện hoặc muốn đổi cách phân tích từ tiếng Việt, cần tái lập dữ liệu từ nguồn gốc có thể tin cậy.

Một quy trình phổ biến:

1. Tạo **index mới** theo mapping đã kiểm tra, ví dụ products_search_v2.
2. Đọc snapshot dữ liệu chuẩn và **backfill** document vào index mới, theo lô có kiểm soát.
3. Trong thời gian backfill, vẫn thu nhận các thay đổi mới; xử lý ranh giới snapshot và stream để không bỏ sót hoặc ghi lùi phiên bản.
4. Kiểm tra count, tập ID, phiên bản, truy vấn mẫu, tính đúng đắn của quyền truy cập và các metric hiệu năng.
5. Chuyển **read alias** sang index mới khi sẵn sàng; chuyển writer/consumer theo giao thức tương thích để tránh ghi nhầm index cũ.
6. Giữ phương án rollback và chỉ xóa index cũ sau khi đã đạt điều kiện an toàn theo vận hành.

Reindex trực tiếp trên cùng index đang phục vụ mà không có phương án chuyển đổi rõ ràng dễ gây kết quả không đồng nhất trong giai đoạn chuyển.

## 5. Dùng Elasticsearch một mình: khi nào có thể cân nhắc?

Không có nguyên tắc tuyệt đối rằng mọi ứng dụng Elasticsearch đều phải có một database khác. Elasticsearch có thể là nơi lưu chính khi bài toán chủ yếu là lưu và tìm document, không yêu cầu giao dịch đa thực thể, và đội ngũ chấp nhận quản lý đầy đủ tính bền vững, backup, phục hồi và nhất quán ở mức hệ thống.

Ví dụ có thể cân nhắc:

- Kho document tìm kiếm độc lập, có thể nhập lại từ file/nguồn dữ liệu khác và không có quy tắc nghiệp vụ phức tạp.
- Một ứng dụng thu thập dữ liệu chỉ nhằm tìm kiếm, với mức mất mát hoặc độ trễ đã được định nghĩa và chấp nhận.
- Hệ thống nội bộ có nghiệp vụ đơn giản, nơi chi phí thêm cơ sở dữ liệu vượt lợi ích và các giới hạn của Elasticsearch đã được kiểm chứng.

Nhưng trước khi chọn, cần trả lời cụ thể:

- Nếu index bị xóa nhầm hoặc cluster mất dữ liệu, khôi phục từ đâu và mất bao lâu?
- Snapshot có chạy đều đặn, được lưu ở vị trí độc lập phù hợp và đã **thử restore** chưa?
- Khi cập nhật đồng thời, cơ chế chống xung đột và xóa dữ liệu là gì?
- Cần unique constraint, quan hệ, transaction nhiều document hoặc báo cáo đối soát không?
- Có chấp nhận near real-time search và thay đổi schema phải reindex không?
- Dữ liệu nào phải giữ dài hạn hoặc được xóa đúng hạn theo yêu cầu bảo mật?

Ngay cả khi Elasticsearch là system of record, replica **không thay thế** bản sao lưu: replication có thể sao chép cả thao tác xóa sai hoặc hỏng logic. Snapshot, diễn tập khôi phục và khả năng tái dựng dữ liệu phải là một phần của thiết kế.

## 6. Ví dụ lựa chọn theo bối cảnh nghiệp vụ

### Trường hợp A: trang quản trị chỉ tìm theo mã sản phẩm

Ứng dụng có vài chục nghìn sản phẩm; thao tác tìm chủ yếu là tìm chính xác mã hàng, lọc theo trạng thái và phân trang. Database đang có index đúng trên mã và các trường lọc; truy vấn đáp ứng p95 mong muốn.

**Khuyến nghị:** giữ truy vấn ở database. Thêm Elasticsearch lúc này tạo thêm luồng đồng bộ, độ trễ và công việc vận hành mà chưa có giá trị rõ ràng.

### Trường hợp B: thương mại điện tử tìm hàng theo ngôn ngữ tự nhiên

Người dùng cần tìm tên và mô tả, lọc nhiều tiêu chí, xếp hạng sản phẩm có liên quan, gợi ý khi gõ và thống kê facet. Bộ dữ liệu lớn, truy vấn quan hệ hiện tại khó đáp ứng yêu cầu chất lượng và độ trễ.

**Khuyến nghị:** dùng Elasticsearch làm search read model và giữ database giao dịch là system of record. Định nghĩa nguồn chuẩn cho giá, khuyến mại, tồn kho, trạng thái công khai; kết quả tìm kiếm là gợi ý đầu vào, giao dịch cuối xác nhận ở nguồn tin cậy.

### Trường hợp C: hệ thống theo dõi log ứng dụng

Có hàng triệu sự kiện/ngày, cần lọc theo thời gian, service, trace ID, lỗi và vẽ biểu đồ theo phút. Log được giữ nóng trong một khoảng thời gian; phần dữ liệu cần lưu lâu hơn được chuyển sang hệ thống lưu trữ thích hợp.

**Khuyến nghị:** Elasticsearch có thể phục vụ truy vấn nhanh trên dữ liệu đã index. Thiết kế pipeline, lifecycle/retention, dung lượng shard, phân tầng lưu trữ và đường khôi phục. Đừng dùng nó làm lý do để bỏ nguồn log thô nếu có yêu cầu replay hoặc lưu trữ lâu dài.

### Trường hợp D: sổ cái thanh toán và báo cáo đối soát

Mỗi giao dịch phải được ghi duy nhất theo quy tắc nghiệp vụ; báo cáo chốt kỳ phải kiểm tra chính xác các bút toán và số dư. Có thể muốn tìm nhanh ghi chú giao dịch.

**Khuyến nghị:** hệ thống giao dịch/sổ cái giữ dữ liệu chuẩn, Elasticsearch chỉ bổ sung tìm kiếm nội dung. Con số quyết toán hoặc trạng thái tiền phải xác định từ nguồn được kiểm soát, không từ tập kết quả index có độ trễ.

### Trường hợp E: tìm kiếm tài liệu hỏi đáp bằng vector

Hệ thống có hàng trăm nghìn tài liệu trong object storage, metadata/quyền đọc được quản lý ở nơi khác. Cần tìm đoạn liên quan để hỗ trợ tìm kiếm ngữ nghĩa.

**Khuyến nghị:** lập chỉ mục chunk, metadata và vector vào Elasticsearch khi kết quả benchmark đạt yêu cầu; lưu file gốc ở object storage, lưu nguồn quyền/phiên bản tài liệu trong hệ thống quản lý tài liệu. Xóa hoặc thu hồi quyền phải được phản ánh ở đường truy vấn, không chỉ ở lịch đồng bộ.

## 7. Các đánh đổi vận hành hay bị bỏ qua

### 7.1. Dung lượng và chi phí không chỉ là kích thước JSON

Dữ liệu lập chỉ mục có chi phí cho inverted index, doc values, metadata, segment, replica và quá trình merge. Thực tế dung lượng phụ thuộc mapping, số trường, độ lớn document, mức trùng lặp, shard, replica và retention.

Không nên định cỡ cluster bằng cách nhân kích thước JSON thô với một hệ số cố định mà chưa benchmark. Tạo một mẫu chỉ mục đại diện, đo kích thước trên đĩa, tốc độ index, p95/p99 truy vấn và khả năng phục hồi khi node gặp sự cố.

### 7.2. Shard là đơn vị phân phối công việc

Shard giúp chia dữ liệu và xử lý truy vấn trên nhiều tài nguyên, nhưng shard quá nhiều tạo thêm overhead cho heap, metadata, scheduling và quản lý. Shard quá lớn làm việc di chuyển và khôi phục khó khăn hơn. Replica nâng khả năng sẵn sàng và có thể hỗ trợ truy vấn đọc, nhưng tăng dung lượng và chi phí ghi.

Không có một con số shard tối ưu dùng cho mọi hệ thống. Kích thước index, tốc độ ghi, pattern tìm kiếm, node, latency và khả năng recovery phải được đánh giá cùng nhau.

### 7.3. Mapping và analyzer là quyết định sản phẩm

Chọn kiểu trường sai có thể làm các tính năng sort, aggregation hoặc full-text hoạt động không như dự kiến. Analyzer áp dụng khi index và analyzer áp dụng khi search cần tương thích với nhau; xử lý tiếng Việt, dấu, từ ghép, đồng nghĩa và gõ sai nên kiểm tra bằng danh sách truy vấn thực tế.

Cần phân biệt:

- **text:** phục vụ tìm kiếm toàn văn qua token.
- **keyword:** phục vụ so khớp chính xác, lọc, sắp xếp và nhóm.
- **numeric/date/boolean:** hỗ trợ điều kiện và thống kê theo kiểu.
- **dense_vector:** biểu diễn vector khi cần truy xuất tương đồng, với các giới hạn/tùy chọn cụ thể của phiên bản.

Đừng bật mapping động tự do trên mọi dữ liệu đầu vào chưa được kiểm soát: số lượng field bùng nổ có thể gây áp lực tài nguyên và vận hành. Định nghĩa mapping chủ động cho những luồng quan trọng.

### 7.4. Bảo mật phải được triển khai dọc cả pipeline

Chỉ mục tìm kiếm là một **bản sao của dữ liệu**. Khi nguồn chứa thông tin nhạy cảm, sao chép thêm có thể mở rộng phạm vi truy cập ngoài ý muốn.

Nên làm rõ: trường nào thực sự cần index, ai có quyền tìm và xem kết quả, tài liệu thuộc tenant nào, dữ liệu có được đưa vào highlight hoặc log truy vấn hay không, quyền xóa/retention áp dụng ở đâu và chính sách snapshot là gì. Áp dụng quyền trên API, index và kênh tích hợp tương ứng; tránh xem filter do client gửi lên là một cơ chế phân quyền tin cậy.

Đặc biệt, việc ẩn trường bằng **_source filtering** chỉ ảnh hưởng payload trả về cho request; nó không thay thế cấu hình quyền, nguyên tắc tối thiểu dữ liệu hoặc giới hạn truy cập trực tiếp vào cluster.

### 7.5. Aggregation và vector search cần đánh giá đúng metric

Đối với search toàn văn: đo relevance qua tập truy vấn có nhãn hoặc đánh giá thực tế người dùng (ví dụ precision@k, NDCG), cùng latency và tỷ lệ tìm thấy kết quả. Với vector search: đánh giá recall, chất lượng embedding và chi phí. Với aggregation: kiểm tra sai số chấp nhận được, độ sâu bucket và tải khi nhiều người truy cập đồng thời.

Một câu truy vấn chạy nhanh trên 1.000 bản ghi không đủ chứng minh cluster sẽ đáp ứng khi dữ liệu và tần suất tăng lên.

## 8. Quy trình quyết định trước khi đưa Elasticsearch vào kiến trúc

Có thể sử dụng quy trình sau trong buổi thiết kế kỹ thuật.

**Bước 1 — Phân loại thao tác.** Liệt kê từng API là giao dịch ghi, tra cứu theo ID, tìm toàn văn, lọc, tổng hợp hay truy xuất vector. Xác định nhu cầu đọc vừa ghi và giao dịch đa thực thể. Không gộp mọi loại API vào cùng một công nghệ chỉ để thống nhất stack.

**Bước 2 — Xác định system of record.** Với mỗi thực thể, ghi rõ nơi có thẩm quyền quyết định dữ liệu đúng, nơi áp dụng unique constraint/rule nghiệp vụ và nơi dùng để khôi phục chỉ mục. Nếu không có nguồn nào khác, coi Elasticsearch là nguồn chính thì phải thiết kế backup, version, consistency và recovery tương ứng.

**Bước 3 — Đặt mục tiêu đo được.** Ví dụ: truy vấn p95 dưới ngưỡng đã thống nhất ở tải dự kiến; sự kiện sản phẩm xuất hiện trong tìm kiếm trong một khoảng trễ cho phép; tỷ lệ sai khác so với nguồn gốc dưới mức chấp nhận; tìm tiếng Việt đạt ngưỡng relevance trên bộ test.

**Bước 4 — So sánh giải pháp đơn giản hơn.** Thử index và full-text search có sẵn của database trước, nếu dữ liệu và nghiệp vụ cho phép. So sánh cả độ chính xác, độ khó phát triển và chi phí vận hành, không chỉ tốc độ một truy vấn mẫu.

**Bước 5 — Thiết kế đồng bộ và khôi phục.** Nếu chọn hai hệ thống, chốt chiến lược outbox/CDC hoặc phương án khác có độ tin cậy tương đương; thiết kế retry, idempotency, out-of-order, delete, reindex và phương án khi Elasticsearch unavailable.

**Bước 6 — Benchmark đúng workload.** Tạo dataset có phân bố trường, ngôn ngữ, số lượng bản ghi, tần suất cập nhật và quyền truy cập gần thực tế. Kiểm tra độ trễ đọc, throughput ghi, merge, shard, bộ nhớ, dung lượng, recovery, index lag và drift.

**Bước 7 — Chuẩn bị vận hành production.** Cấu hình authentication/authorization, network, TLS phù hợp, snapshot và thử restore, giám sát, cảnh báo, giới hạn truy vấn, retention, runbook và phương án cutover/rollback. Tính tổng chi phí hạ tầng và nhân lực vận hành.

### Bộ tiêu chí kiến trúc cần được chốt

| Câu hỏi | Dấu hiệu nghiêng về Elasticsearch | Dấu hiệu nghiêng về nguồn khác |
|---|---|---|
| Chất lượng tìm kiếm | Cần scoring, analyzer, fuzzy, highlight, facet, vector | Chủ yếu tìm theo ID/điều kiện chính xác |
| Nhất quán | Cho phép độ trễ hiển thị đã định nghĩa | Phải đọc đúng giá trị mới commit trong giao dịch |
| Mô hình dữ liệu | Document phục vụ đọc, có thể denormalize | Nhiều quan hệ/ràng buộc cần giao dịch đồng bộ |
| Tái lập dữ liệu | Có nguồn chuẩn và quy trình reindex tin cậy | Dữ liệu chỉ tồn tại ở một nơi và thiếu khả năng khôi phục |
| Vận hành | Có năng lực quản lý cluster, shard, snapshot, bảo mật | Muốn tối giản số hệ thống phải trực tiếp vận hành |
| Hiệu năng | Benchmark cho thấy lợi ích rõ ở workload mục tiêu | DB hiện tại đã đáp ứng SLA với chi phí thấp hơn |

## 9. Những hiểu lầm cần tránh

**"Elasticsearch nhanh hơn SQL trong mọi truy vấn."** Sai. Truy vấn theo primary key hoặc join/giao dịch được index đúng trong RDBMS có thể là lựa chọn tốt hơn. Cần so sánh trên truy vấn và dữ liệu thật.

**"Đã index thành công thì mọi _search lập tức thấy document."** Sai. Near real-time search phụ thuộc refresh và cả pipeline đồng bộ từ nguồn.

**"Chỉ cần dual-write từ ứng dụng là hai bên luôn giống nhau."** Sai. Lỗi mạng, timeout, retry và thay đổi bất đồng bộ gây lệch dữ liệu; phải có chiến lược phục hồi.

**"Dùng replica rồi thì không cần backup."** Sai. Replica cung cấp bản sao để phục vụ sẵn sàng, không thay thế snapshot/restore hoặc nguồn để reindex.

**"Dữ liệu ở Elasticsearch chỉ dùng đọc nên không cần kiểm soát bảo mật."** Sai. Search index có thể chứa nội dung nhạy cảm, thông tin tenant, thuộc tính phục vụ suy luận và dữ liệu được đưa vào log truy vấn.

**"Kết quả tìm kiếm là trạng thái cuối cùng để tính tiền."** Sai trong kiến trúc có dữ liệu gốc ở hệ thống giao dịch: cần xác nhận nguồn chuẩn ở thời điểm thực hiện hành động.

## 10. Kết luận thiết kế

Elasticsearch phát huy giá trị khi ứng dụng thực sự cần **tìm kiếm nội dung và xếp hạng độ liên quan**, **lọc/tổng hợp trên tập dữ liệu đã lập chỉ mục**, hoặc **tìm kiếm địa lý/vector** với hiệu năng và chất lượng đã được kiểm chứng. Đây là lựa chọn mạnh cho mô hình đọc được tối ưu cho truy vấn tìm kiếm.

Khi nghiệp vụ đòi hỏi giao dịch đa thực thể, ràng buộc chặt, ghi nhận tài chính, tính đúng đắn tức thời hoặc khả năng đối soát, cần giữ dữ liệu gốc tại hệ thống có trách nhiệm bảo đảm các thuộc tính đó. Elasticsearch khi ấy là **search read model có thể tái tạo**. Luồng đồng bộ đáng tin cậy, kiểm soát phiên bản, quan sát độ trễ, reindex, phân quyền và phục hồi là những phần không thể tách rời của giải pháp.

Tiêu chí chọn công nghệ là **đặc tính workload và yêu cầu nhất quán**, sau đó là chi phí phát triển, vận hành và khả năng khôi phục; sự hiện diện của một công cụ tìm kiếm mạnh tự nó không phải lý do để chuyển toàn bộ dữ liệu nghiệp vụ vào công cụ đó.
