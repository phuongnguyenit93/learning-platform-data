# Vai trò của Elasticsearch trong Elastic Stack và hệ thống ứng dụng

Elasticsearch là công cụ tìm kiếm và phân tích dữ liệu tài liệu (document) phân tán, xây dựng trên Apache Lucene. Trong **Elastic Stack**, Elasticsearch là nơi lưu trữ chỉ mục, thực thi truy vấn và tổng hợp dữ liệu; các thành phần xung quanh giúp thu thập, biến đổi, quan sát và khai thác dữ liệu đó. Trong **hệ thống ứng dụng**, Elasticsearch thường phục vụ các nhu cầu đọc chuyên biệt như tìm kiếm toàn văn, lọc kết hợp, xếp hạng kết quả, phân tích sự kiện, tìm kiếm địa lý hoặc tìm kiếm vector.

Bài học này giải thích Elasticsearch đứng ở đâu trong kiến trúc tổng thể, quan hệ của nó với các thành phần Elastic Stack, cách ứng dụng tích hợp và các đánh đổi cần biết trước khi đưa vào vận hành.

## 1. Elasticsearch giải quyết bài toán nào?

Xét một sàn thương mại điện tử với hàng triệu sản phẩm. Người dùng có thể gõ “tai nghe bluetooth chống ồn”, lọc thương hiệu và khoảng giá, sau đó sắp xếp theo mức độ liên quan. Một truy vấn SQL lọc chính xác vẫn hữu ích, nhưng khi cần đồng thời **phân tích văn bản, tính điểm liên quan, lọc, tổng hợp và phản hồi nhanh** trên một tập dữ liệu lớn, một công cụ tìm kiếm chuyên dụng phù hợp hơn.

Elasticsearch tổ chức dữ liệu dưới dạng **document**, thường được gửi và nhận dưới dạng JSON. Các document cùng mục đích nằm trong một **index**; mỗi trường có kiểu dữ liệu và cách lập chỉ mục do **mapping** quyết định. Sau khi nhận document, Elasticsearch tạo các cấu trúc phục vụ truy vấn:

- **Inverted index (chỉ mục đảo):** cho biết thuật ngữ xuất hiện trong những document nào, giúp tìm kiếm văn bản hiệu quả.
- **Doc values:** cấu trúc lưu trữ theo cột cho nhiều kiểu trường, hỗ trợ sắp xếp và aggregation.
- **Cấu trúc chuyên dụng:** chẳng hạn cấu trúc phục vụ truy vấn địa lý và tìm kiếm vector, tùy loại trường.

Nhờ đó, Elasticsearch hỗ trợ các nhóm nhu cầu chính:

| Nhu cầu | Khả năng Elasticsearch | Ví dụ |
| --- | --- | --- |
| Tìm kiếm toàn văn | Analyzer, truy vấn toàn văn, tính điểm liên quan | Tìm bài viết theo nội dung và từ khóa |
| Tìm kiếm có cấu trúc | Lọc theo giá trị, khoảng số/ngày, trạng thái | Lọc sản phẩm còn hàng dưới một mức giá |
| Phân tích dữ liệu | Aggregation đếm, thống kê, nhóm, phân bố theo thời gian | Số lỗi HTTP theo dịch vụ mỗi 5 phút |
| Quan sát hệ thống | Lập chỉ mục và tra cứu log, metric, trace | Tìm các request lỗi theo trace ID |
| Tìm kiếm ngữ nghĩa | Trường vector, tìm kiếm láng giềng gần, kết hợp lexical search | Tìm tài liệu có ý nghĩa tương tự câu hỏi |

Khả năng nổi bật của Elasticsearch là **kết hợp** các phép tìm kiếm và lọc trên cùng tập document. Tuy nhiên, nó không tự hiểu nghiệp vụ hoặc bảo đảm dữ liệu luôn được đồng bộ tức thời với cơ sở dữ liệu gốc.

## 2. Elasticsearch đứng ở đâu trong Elastic Stack?

**Elastic Stack** là hệ sinh thái các thành phần phục vụ thu thập, xử lý, lưu trữ, tìm kiếm, phân tích và trực quan hóa dữ liệu. Tên gọi lịch sử **ELK Stack** bắt nguồn từ Elasticsearch, Logstash và Kibana; hệ sinh thái hiện đại còn có các tác nhân thu thập và nhiều tích hợp khác.

| Thành phần | Vai trò chính | Quan hệ với Elasticsearch |
| --- | --- | --- |
| **Elasticsearch** | Lưu chỉ mục document; tìm kiếm, lọc, chấm điểm và aggregation | Thành phần trung tâm xử lý dữ liệu và truy vấn |
| **Kibana** | Giao diện khám phá dữ liệu, dashboard, quản trị, quan sát và phân tích | Gửi truy vấn đến Elasticsearch rồi trình bày kết quả |
| **Logstash** | Pipeline nhận, lọc, biến đổi và chuyển tiếp sự kiện | Có thể chuẩn hóa dữ liệu trước khi ghi vào Elasticsearch |
| **Elastic Agent / Beats** | Thu thập và chuyển tiếp log, metric và dữ liệu từ nguồn | Gửi dữ liệu qua các tuyến thu thập được cấu hình |
| **Ingest pipeline của Elasticsearch** | Xử lý document phía máy chủ bằng các processor trước khi lập chỉ mục | Biến đổi document ngay trên tuyến ghi vào Elasticsearch |

Không phải hệ thống nào cũng cần toàn bộ thành phần. Ứng dụng có thể gọi REST API của Elasticsearch trực tiếp; Logstash không phải tầng bắt buộc. Ngược lại, một nền tảng quan sát hệ thống có thể cần các agent, pipeline, Elasticsearch và Kibana phối hợp với nhau.

~~~mermaid
flowchart LR
    A["Ứng dụng, CSDL, log, metric"] --> B["Agent, CDC, ETL hoặc Logstash"]
    A -->|Ghi trực tiếp khi phù hợp| C
    B --> C["Elasticsearch: index, search, aggregation"]
    C --> D["API tìm kiếm của ứng dụng"]
    C --> E["Kibana: khám phá và dashboard"]
    D --> F["Web / Mobile / Dịch vụ khác"]
~~~

Sơ đồ thể hiện hai cách đưa dữ liệu vào Elasticsearch: qua tầng thu thập/xử lý hoặc trực tiếp từ ứng dụng. Ở chiều đọc, dịch vụ tìm kiếm phục vụ giao diện người dùng, còn Kibana hỗ trợ khám phá và vận hành. Một cluster Elasticsearch có thể phục vụ nhiều loại workload, nhưng nhu cầu tài nguyên và chính sách quản trị của chúng có thể khác nhau.

## 3. Bốn vai trò kỹ thuật cốt lõi

### 3.1. Lập chỉ mục để dữ liệu có thể được tìm thấy

Khi lập chỉ mục một document, Elasticsearch dùng **mapping** để xác định kiểu trường và dùng **analyzer** để xử lý nội dung các trường văn bản. Ví dụ, tên sản phẩm phù hợp với kiểu **text** để tìm toàn văn, mã sản phẩm phù hợp với **keyword** để so khớp chính xác, giá phù hợp với kiểu số và thời điểm tạo phù hợp với **date**.

Phân biệt hai nhóm trường rất quan trọng:

- Trường **text** được phân tích thành các token, phục vụ tìm kiếm theo từ/ngữ và tính điểm liên quan.
- Trường **keyword** giữ giá trị cho so khớp chính xác, lọc, nhóm và sắp xếp; không dùng cơ chế phân tích văn bản toàn phần như text.

Một trường có thể có **multi-field** để vừa tìm toàn văn vừa sắp xếp hoặc nhóm theo giá trị nguyên bản. Chất lượng kết quả phụ thuộc cách phân tích ngôn ngữ, dữ liệu đầu vào và cấu hình truy vấn. Với tiếng Việt, cần thử nghiệm khả năng tách từ, dấu, cách viết biến thể và từ đồng nghĩa; analyzer mặc định chưa chắc đáp ứng trải nghiệm tìm kiếm mong muốn.

### 3.2. Truy vấn và xếp hạng theo mức độ liên quan

Elasticsearch cung cấp **Query DSL**, một cấu trúc truy vấn JSON, để phối hợp tìm kiếm và điều kiện lọc. Một truy vấn có thể đồng thời:

- Tìm “tai nghe bluetooth” trong tên và mô tả.
- Ưu tiên kết quả khớp trong tên bằng cách tăng trọng số cho trường đó.
- Chỉ lấy sản phẩm đang bán, còn hàng và thuộc khoảng giá yêu cầu.
- Phân trang, sắp xếp và chỉ trả về các trường cần cho giao diện.

Trong ngữ cảnh văn bản, Elasticsearch thường dùng **BM25** để tính điểm liên quan mặc định. Điều kiện trong ngữ cảnh **filter** giúp quyết định document có thỏa điều kiện hay không và thông thường không đóng góp vào điểm liên quan. Điểm số là tín hiệu xếp hạng trong ngữ cảnh truy vấn, không phải xác suất tuyệt đối rằng kết quả “đúng”.

### 3.3. Phân tích dữ liệu bằng aggregation

Ngoài danh sách kết quả tìm kiếm, Elasticsearch có thể tính **aggregation** ngay trên các document đã lập chỉ mục: nhóm theo danh mục, đếm theo mã lỗi, tính trung bình giá hoặc tạo histogram theo thời gian. Chẳng hạn, trang tìm kiếm sản phẩm có thể hiển thị số kết quả theo từng thương hiệu bên cạnh danh sách sản phẩm; dashboard vận hành có thể hiển thị số lỗi 5xx theo thời điểm.

Aggregation đặc biệt phù hợp với các trường được mapping đúng kiểu và với nhu cầu phân tích tương tác. Nó không tự thay thế kho dữ liệu hay hệ thống xử lý giao dịch khi bài toán đòi hỏi phép nối phức tạp, đối soát kế toán hoặc giao dịch nhiều bước.

### 3.4. Mở rộng khả năng xử lý bằng kiến trúc phân tán

Một index được chia thành các **primary shard**, mỗi shard là một phần của chỉ mục và được thực thi bằng các cấu trúc Lucene. Các **replica shard** có thể hỗ trợ sẵn sàng cao và một phần tải truy vấn. Cluster phân phối shard lên các node để khai thác thêm tài nguyên.

Khả năng phân tán không có nghĩa hiệu năng tự tăng vô hạn: số shard quá nhiều, truy vấn quá rộng, aggregation có số lượng nhóm lớn hoặc mapping không hợp lý đều làm tăng chi phí CPU, RAM, đĩa và mạng. Lựa chọn số shard, phân bổ node và vòng đời dữ liệu phải dựa trên khối lượng thực tế.

## 4. Ví dụ: chức năng tìm kiếm sản phẩm

Giả sử ứng dụng có dữ liệu sản phẩm trong một cơ sở dữ liệu giao dịch. Elasticsearch giữ **bản biểu diễn phục vụ tìm kiếm** của sản phẩm, gồm các trường mà người dùng cần tra cứu và lọc.

### Bước 1: Tạo index với mapping rõ ràng

Các ví dụ dưới đây thể hiện HTTP method, đường dẫn và JSON body theo REST API của Elasticsearch. Chúng lược bỏ địa chỉ cluster và thông tin xác thực.

~~~http
PUT /products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "double" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Ở đây, **name** hỗ trợ tìm kiếm toàn văn; **name.raw** dùng khi cần thao tác trên tên nguyên bản; **category** phục vụ lọc hoặc nhóm; **price** hỗ trợ truy vấn khoảng. Trong hệ thống tiền tệ thật, cần chọn cách lưu tiền chính xác theo yêu cầu nghiệp vụ, ví dụ số nguyên đơn vị nhỏ nhất hoặc kiểu số có tỷ lệ phù hợp, thay vì mặc nhiên dùng số thực.

### Bước 2: Ghi một document

~~~http
PUT /products/_doc/p-1001?refresh=wait_for
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "price": 1290000,
  "in_stock": true,
  "updated_at": "2026-11-29T08:30:00Z"
}
~~~

ID ổn định **p-1001** giúp luồng đồng bộ cập nhật đúng document khi sản phẩm thay đổi. Tham số **refresh=wait_for** chỉ dùng ở đây để dễ quan sát kết quả tìm kiếm ngay sau khi ghi: Elasticsearch đợi một lần refresh phù hợp trước khi hoàn tất yêu cầu. Trong tải ghi lớn, nên cân nhắc Bulk API, batching và chiến lược refresh thay vì gắn tham số này vào mọi thao tác.

**Lưu ý về tính thời gian thực:** một yêu cầu ghi thành công không đồng nghĩa document đã hiển thị tức thì trong mọi truy vấn tìm kiếm. Elasticsearch là công cụ tìm kiếm **near real-time**; khả năng nhìn thấy dữ liệu mới phụ thuộc các lần refresh. Đây là điểm khác với kỳ vọng nhất quán tức thời của nhiều hệ thống giao dịch.

### Bước 3: Tìm kiếm, tăng trọng số và lọc

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 10,
  "_source": ["name", "category", "price", "in_stock"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 1500000 } } }
      ]
    }
  }
}
~~~

Khối **multi_match** tìm trong tên và mô tả; **name^3** tăng ảnh hưởng của trường tên tới xếp hạng. Các điều kiện **term** và **range** giới hạn tập document đáp ứng nhu cầu nghiệp vụ. Phản hồi chứa danh sách **hits** cùng metadata, trong đó có điểm **_score** khi truy vấn có tính điểm. Dịch vụ ứng dụng thường chuyển đổi kết quả này thành định dạng API riêng trước khi trả cho giao diện.

Để hiển thị bộ lọc dạng “12 sản phẩm âm thanh, 8 sản phẩm phụ kiện”, có thể bổ sung **terms aggregation** trên trường **category**. Khi làm việc với tập dữ liệu lớn, cần giới hạn kích thước kết quả và chọn chiến lược phân trang phù hợp.

## 5. Elasticsearch trong kiến trúc ứng dụng

Một cách triển khai phổ biến là giữ hệ quản trị cơ sở dữ liệu giao dịch làm **nguồn dữ liệu chuẩn (system of record)**, còn Elasticsearch là **read model / search index** phục vụ truy vấn. Ví dụ:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Product Service
    participant DB as CSDL giao dịch
    participant SYNC as Outbox / CDC / Consumer
    participant ES as Elasticsearch
    U->>S: Cập nhật sản phẩm
    S->>DB: Ghi giao dịch
    DB-->>S: Commit thành công
    DB-->>SYNC: Phát hiện thay đổi đã commit
    SYNC->>ES: Index / Update / Delete document
    U->>S: Tìm kiếm sản phẩm
    S->>ES: Query DSL
    ES-->>S: Các document phù hợp
    S-->>U: Kết quả tìm kiếm
~~~

Ở đây, người dùng vẫn tạo hoặc thay đổi sản phẩm thông qua **Product Service** và cơ sở dữ liệu nguồn. Luồng **outbox, CDC hoặc consumer sự kiện** đưa thay đổi đã commit sang Elasticsearch. Luồng này có thể chạy không đồng bộ, vì vậy kết quả tìm kiếm đôi lúc chậm hơn dữ liệu giao dịch một khoảng ngắn.

Có ba lựa chọn tích hợp thường gặp:

| Mô hình | Khi nào phù hợp | Đánh đổi cần xử lý |
| --- | --- | --- |
| Ứng dụng gọi Elasticsearch trực tiếp | Dịch vụ tìm kiếm đơn giản, dữ liệu được tạo ngay trong dịch vụ | Phụ thuộc Elasticsearch và cần kiểm soát việc ghi dữ liệu |
| Đồng bộ sau giao dịch qua sự kiện / outbox / CDC | Có CSDL chuẩn và cần chỉ mục tìm kiếm tách biệt | Độ trễ đồng bộ, xử lý trùng lặp, mất thứ tự và retry |
| Pipeline thu thập (Agent, Logstash, ingest pipeline) | Log, metric, trace hoặc luồng sự kiện từ nhiều nguồn | Chi phí vận hành pipeline và chuẩn hóa định dạng dữ liệu |

**Không nên xem hai thao tác ghi cơ sở dữ liệu và ghi Elasticsearch là một giao dịch nguyên tử** chỉ vì chúng cùng được gọi trong một request. Nếu ghi DB thành công nhưng ghi chỉ mục thất bại, hệ thống cần cơ chế phát lại sự kiện, retry và đối soát. Document ID nên ổn định, thao tác cập nhật nên chịu được việc nhận lại cùng sự kiện, và sự kiện xóa cũng phải được phản ánh vào chỉ mục. Khi thứ tự sự kiện quan trọng, cần thiết kế versioning hoặc cơ chế bảo vệ trước cập nhật cũ.

Từ phía Java/Spring, có thể tích hợp qua **Elasticsearch Java API Client**, hoặc dùng **Spring Data Elasticsearch** để quản lý document, repository và truy vấn theo mức trừu tượng của Spring. Dù dùng client nào, các nguyên tắc về mapping, độ trễ đồng bộ và Query DSL vẫn là trách nhiệm thiết kế của ứng dụng.

## 6. Elasticsearch trong quan sát hệ thống và phân tích sự kiện

Ngoài tìm kiếm sản phẩm, Elasticsearch thường là tầng truy vấn cho dữ liệu vận hành:

1. **Elastic Agent / Beats hoặc nguồn phát sự kiện** thu thập log, metric, trace.
2. **Pipeline thu thập** có thể gắn timestamp, chuẩn hóa field, loại bỏ dữ liệu nhạy cảm hoặc làm giàu ngữ cảnh.
3. **Elasticsearch** lập chỉ mục dữ liệu, cho phép tìm sự kiện theo thời gian, dịch vụ, mã lỗi, trace ID và phân tích theo nhóm.
4. **Kibana** cung cấp giao diện khám phá, dashboard, biểu đồ và các tính năng theo giải pháp được cấu hình.

Chẳng hạn, khi API thanh toán tăng lỗi 500, nhóm vận hành có thể lọc sự kiện theo service và khoảng thời gian, nhóm số lỗi theo từng phút, rồi tra cứu log liên quan đến một trace ID. Với dữ liệu liên tục theo thời gian, **data stream** và chính sách vòng đời dữ liệu giúp tổ chức quá trình ghi, lưu giữ và tối ưu chi phí.

Tương tự, Elasticsearch có thể lưu chỉ mục vector để tìm các document gần nhau trong không gian embedding. Trong ứng dụng hỏi đáp tài liệu, một mô hình embedding tạo vector cho đoạn văn và câu hỏi; Elasticsearch tìm các đoạn liên quan rồi dịch vụ ứng dụng cung cấp chúng cho mô hình ngôn ngữ. Elasticsearch đảm nhiệm **truy xuất**, còn việc tạo embedding, kiểm soát quyền truy cập và sinh câu trả lời là trách nhiệm của các thành phần khác. Khi cần, có thể kết hợp truy vấn vector với truy vấn từ khóa để tận dụng cả tương đồng ngữ nghĩa và so khớp thuật ngữ.

## 7. Khi nào nên và không nên chọn Elasticsearch?

| Tiêu chí | CSDL giao dịch, ví dụ PostgreSQL | Elasticsearch |
| --- | --- | --- |
| Mục tiêu chính | Ghi/đọc dữ liệu nghiệp vụ và bảo toàn ràng buộc | Tìm kiếm, xếp hạng, lọc đa chiều, phân tích document |
| Giao dịch | Hỗ trợ giao dịch và ràng buộc dữ liệu mạnh | Không phải nơi thay thế giao dịch ACID nhiều document của CSDL quan hệ |
| Truy vấn | SQL, join, ràng buộc quan hệ; có thể hỗ trợ full-text | Query DSL, relevance, aggregation, truy vấn địa lý/vector |
| Mô hình dữ liệu | Bảng, quan hệ, chuẩn hóa khi phù hợp | Document, thường phi chuẩn hóa cho nhu cầu tìm kiếm |
| Đồng bộ | Dữ liệu nguồn được cập nhật trong giao dịch | Có thể là bản sao tìm kiếm với độ trễ và cơ chế rebuild |
| Chi phí | Tùy workload và thiết kế truy vấn | Phải quản trị mapping, shard, tài nguyên cluster, lifecycle |

**Nên cân nhắc Elasticsearch** khi sản phẩm có nhu cầu tìm kiếm văn bản và xếp hạng phức tạp, nhiều bộ lọc, analytics trên dữ liệu sự kiện, log/metric/trace tập trung hoặc tìm kiếm vector ở quy mô đủ lớn để lợi ích vượt chi phí triển khai.

**Chưa chắc cần Elasticsearch** nếu ứng dụng chỉ tra cứu chính xác theo khóa chính, vài điều kiện đơn giản, dữ liệu nhỏ và cơ sở dữ liệu hiện tại đã đáp ứng tốt. Các hệ quản trị như PostgreSQL cũng có khả năng tìm kiếm văn bản; quyết định cần dựa vào mức độ liên quan, độ trễ, quy mô, ngân sách vận hành và đặc điểm dữ liệu thực tế.

## 8. Các nguyên tắc cần nhớ khi đưa vào production

- **Thiết kế mapping và analyzer trước khi nạp dữ liệu lớn.** Sai kiểu trường có thể khiến filter, sort hoặc aggregation không hoạt động như kỳ vọng. Một số thay đổi mapping cần tạo index mới, reindex và chuyển alias.
- **Đo chất lượng tìm kiếm bằng truy vấn thật.** Đánh giá độ liên quan, từ đồng nghĩa, dấu tiếng Việt, tiêu chí lọc, tỷ lệ kết quả không mong muốn; không chỉ đo thời gian phản hồi.
- **Phân biệt indexing với khả năng nhìn thấy trong search.** Thiết kế UX chấp nhận độ trễ phù hợp; với luồng đồng bộ bất đồng bộ, giám sát cả độ trễ consumer và số sự kiện lỗi.
- **Quản lý tải và tài nguyên.** Dùng batching/Bulk API phù hợp, thiết kế shard và replica theo khối lượng dữ liệu, giới hạn truy vấn đắt đỏ, theo dõi tài nguyên và điều chỉnh chính sách lưu giữ.
- **Bảo vệ dữ liệu.** Sử dụng TLS, xác thực, phân quyền tối thiểu, quản lý bí mật truy cập và tránh đưa dữ liệu nhạy cảm vào chỉ mục không cần thiết.
- **Chuẩn bị khôi phục.** Replica tăng tính sẵn sàng khi node lỗi, nhưng không thay thế **snapshot và phương án phục hồi** trước xóa nhầm hoặc sự cố dữ liệu.
- **Tách API tìm kiếm khỏi hạ tầng lưu trữ khi có thể.** Dịch vụ ứng dụng nên kiểm soát cấu trúc truy vấn, phân trang, quyền truy cập tài liệu và định dạng phản hồi thay vì để trình duyệt truy cập cluster tự do.

## 9. Tự kiểm tra hiểu biết

**Tình huống A:** Một cửa hàng lưu đơn hàng trong CSDL quan hệ và muốn tìm sản phẩm theo mô tả, có bộ lọc giá, thương hiệu và gợi ý từ khóa. Elasticsearch nên đóng vai trò gì?  
**Gợi ý:** Là chỉ mục chuyên phục vụ tìm kiếm; CSDL giao dịch vẫn quản lý dữ liệu nguồn. Cần luồng đồng bộ thay đổi, mapping phù hợp và chiến lược xử lý độ trễ.

**Tình huống B:** Dashboard Kibana không hiển thị log mới, dù dịch vụ vẫn ghi log ra file. Nên khảo sát những tầng nào?  
**Gợi ý:** Nguồn log → agent/collector → pipeline → ghi và refresh chỉ mục → quyền truy cập và truy vấn theo thời gian trong Kibana; không mặc định kết luận Elasticsearch đã mất dữ liệu.

**Tình huống C:** Cluster có replica, vậy có thể bỏ snapshot không?  
**Gợi ý:** Không. Replica phục vụ tính sẵn sàng của bản sao shard, còn snapshot là một cơ chế cho sao lưu và khôi phục khi xảy ra các dạng mất dữ liệu khác.

Điểm cốt lõi là: **Elasticsearch cung cấp tầng chỉ mục, tìm kiếm và phân tích document; Elastic Stack tổ chức đường đi của dữ liệu vào và cách khai thác dữ liệu ra; ứng dụng chịu trách nhiệm giữ đúng dữ liệu nghiệp vụ, đồng bộ và trải nghiệm người dùng.** Hiểu ranh giới trách nhiệm này giúp chọn đúng kiến trúc trước khi đi sâu vào mapping, analyzer, Query DSL, aggregation, vector search, bảo mật và vận hành cluster.
