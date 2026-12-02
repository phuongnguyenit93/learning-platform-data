# Vai trò master-eligible, data, ingest và coordinating của node

Elasticsearch là một search engine phân tán: document được lập chỉ mục thành các **shard**, các shard được phân bố trên những **node**, và các node cùng phối hợp thành **cluster**. Muốn triển khai tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search, quản trị shard hay kết nối Java/Spring Data Elasticsearch hiệu quả, trước hết cần hiểu **mỗi node chịu trách nhiệm gì**.

Trong chương **Kiến trúc phân tán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bài này tập trung vào bốn nhóm vai trò quan trọng: **master-eligible**, **data**, **ingest** và **coordinating**. Một node có thể đảm nhiệm nhiều vai trò cùng lúc, hoặc được thiết kế chuyên trách trong cluster lớn.

## 1. Từ node đến cluster: những khái niệm nền tảng

- **Node:** một tiến trình Elasticsearch tham gia cluster, có tài nguyên CPU, heap, bộ nhớ, đĩa và mạng của máy/VM/container chạy nó.
- **Cluster:** tập hợp node có chung trạng thái cluster và phối hợp thực thi hoạt động tìm kiếm, lập chỉ mục, phân bổ shard.
- **Index:** tập document được quản lý dưới một tên logic, có mapping, settings và các shard.
- **Primary shard:** bản chính của một phần dữ liệu index; các document được phân bố vào primary shard theo quy tắc routing.
- **Replica shard:** bản sao của primary shard, giúp tăng khả năng sẵn sàng và có thể chia sẻ tải tìm kiếm.
- **Cluster state:** thông tin chung về node, index, mapping, routing và các thành phần quản trị cần thiết để các node phối hợp.

Vai trò node được khai báo qua setting `node.roles` trong cấu hình khởi động, ví dụ:

~~~yaml
node.name: es-01
node.roles: [ master, data, ingest ]
~~~

Đây là ví dụ một node **đa vai trò**, hữu ích khi học tập hoặc triển khai nhỏ. Khi bỏ hẳn `node.roles`, Elasticsearch dùng tập vai trò mặc định phù hợp với phiên bản. Khi khai báo danh sách tường minh, chỉ các vai trò trong danh sách đó được gán, ngoài khả năng phối hợp request vốn có ở mọi node.

## 2. Bản đồ vai trò trong cluster

| Vai trò | Setting thường gặp | Công việc chính | Dấu hiệu cần quan tâm |
| --- | --- | --- | --- |
| **Master-eligible** | `master` | Có thể tham gia bầu chọn master và công bố cluster state | Ổn định, đủ quorum, phản hồi cluster-state |
| **Elected master** | Một trong các node master-eligible được bầu | Điều phối metadata, thay đổi cluster state và các quyết định phân bổ shard | Cluster state và khả năng cluster xử lý thay đổi |
| **Data** | `data` hoặc các vai trò dữ liệu chuyên biệt như `data_hot`, `data_content` | Lưu primary/replica shard; index, search, aggregation trên shard | Dung lượng đĩa, I/O, CPU, heap, tải truy vấn |
| **Ingest** | `ingest` | Thực thi ingest pipeline trên document trước khi index | Tốc độ xử lý, CPU, thời gian processor, lỗi pipeline |
| **Coordinating** | Có ở **mọi node**, không có tên role riêng | Tiếp nhận request, định tuyến, tổng hợp kết quả | CPU, heap, mạng và tải request |
| **Coordinating-only** | `node.roles: []` | Chỉ làm nhiệm vụ điều phối request, không có các role liệt kê ở trên | Tài nguyên tổng hợp/gather, số lượng node cần thiết |

Sơ đồ sau minh họa cách các vai trò thường phối hợp; đường đi thực tế có thể đổi theo endpoint, pipeline, phiên bản và cách chọn node:

~~~mermaid
flowchart LR
    App["Ứng dụng / Java Client"] --> C["Coordinating node"]
    C -->|Ghi có pipeline| I["Ingest node"]
    I -->|Document đã xử lý| D1["Data node A: primary shard"]
    D1 -->|Sao chép thay đổi| D2["Data node B: replica shard"]
    C -->|Search trên shard| D1
    C -->|Search trên shard| D2
    D1 -->|Kết quả shard| C
    D2 -->|Kết quả shard| C
    M["Elected master"] -. "Cluster state / shard allocation" .-> D1
    M -. "Cluster state / shard allocation" .-> D2
~~~

Điểm dễ nhầm nhất: **master không phải máy chủ bắt buộc xử lý mọi truy vấn tìm kiếm**. Cluster master quản lý trạng thái và điều phối metadata; các data node thực thi phần lớn công việc trên shard; node nhận request phối hợp và tổng hợp kết quả.

## 3. Master-eligible node: tham gia quản trị cluster

Một **master-eligible node** có `master` trong `node.roles`. Nó có khả năng tham gia cơ chế bầu chọn; tại một thời điểm bình thường, chỉ **một node là elected master** của cluster.

Elected master điều phối những thay đổi quan trọng của cluster state, ví dụ:

1. Cập nhật metadata index và mapping khi có thay đổi hợp lệ.
2. Phối hợp quyết định phân bổ, di chuyển và phục hồi shard.
3. Xử lý sự kiện node tham gia hoặc rời cluster.
4. Công bố phiên bản cluster state mới cho những node liên quan.

Master-eligible node **không đồng nghĩa** với node đang làm master. Những node master-eligible còn lại cần sẵn sàng tham gia bầu chọn khi có sự cố và có thể tiếp nhận cluster state từ elected master.

### 3.1. Bầu chọn và quorum

Elasticsearch dùng cơ chế đồng thuận để duy trì một master được bầu hợp lệ. Việc bầu master phụ thuộc **đa số của voting configuration hiện hành**, không nên đơn giản hiểu là “bất kỳ hai node nào cũng lập cluster được”. Trong kiến trúc điển hình với **ba master-eligible node tham gia bỏ phiếu**, cluster có thể tiếp tục có quorum khi một trong ba node không khả dụng.

~~~mermaid
flowchart TD
    V["Voting configuration: 3 thành viên"] --> A["es-master-1"]
    V --> B["es-master-2"]
    V --> C["es-master-3"]
    A --> Q{"Có ít nhất 2 phiếu?"}
    B --> Q
    C --> Q
    Q -->|Có| H["Có thể duy trì / bầu master hợp lệ"]
    Q -->|Không| N["Không có quorum: không thể bầu master mới"]
~~~

Quorum giúp hạn chế hiện tượng hai phân vùng mạng đều tự nhận quyền master. Nếu cluster mất quorum, nhiều thao tác cần cập nhật cluster state sẽ không tiến hành được; không dùng thủ thuật khởi tạo cluster mới để che giấu sự cố quorum của cluster hiện hữu.

### 3.2. Dedicated master-eligible node

Trong cluster lớn, có thể dành một số node **chỉ** cho nhiệm vụ master-eligible:

~~~yaml
cluster.name: search-prod
node.name: es-master-1
node.roles: [ master ]
~~~

Những node này không giữ data shard và không thực thi ingest pipeline. Tuy nhiên, **chúng vẫn có khả năng coordinating** do mọi node Elasticsearch có thể phối hợp request. Vì master quan trọng đối với sự ổn định toàn cluster, nên **không cố ý đưa tải tìm kiếm, bulk indexing hoặc aggregation lớn qua dedicated master**. Ứng dụng và load balancer nên ưu tiên data node phù hợp hoặc dedicated coordinating node.

Không phải mọi cluster đều cần dedicated master. Với lab hoặc cụm rất nhỏ, node kiêm `master`, `data`, `ingest` thường đơn giản và tiết kiệm tài nguyên hơn.

### 3.3. Voting-only node là gì?

Một node có `master` và `voting_only` tham gia cơ chế bầu/chấp thuận cluster-state, nhưng **không đủ điều kiện trở thành elected master**:

~~~yaml
node.name: es-voter-3
node.roles: [ master, voting_only ]
~~~

Đây là lựa chọn có điều kiện khi thiết kế topology voting và khả năng chịu lỗi, không phải cách thay thế máy chủ “miễn phí”. Voting-only node vẫn phải đủ ổn định, có mạng và tài nguyên phù hợp để không làm chậm tiến trình xuất bản cluster state. Quyết định dùng nó cần dựa trên **voting configuration** thực tế, thay vì chỉ nhìn số node có vai trò master.

## 4. Data node: thực thi công việc trên shard

**Data node** giữ các shard của index và xử lý công việc dữ liệu: lập chỉ mục document, truy vấn, lọc, tính điểm liên quan, aggregation, đọc/ghi dữ liệu Lucene và phục hồi shard. Đây thường là nhóm node sử dụng phần lớn tài nguyên CPU, heap, I/O và đĩa trong hệ thống tìm kiếm.

Ví dụ một data node không kiêm master hay ingest:

~~~yaml
cluster.name: search-prod
node.name: es-data-1
node.roles: [ data ]
~~~

Khi ghi document, request được chuyển tới **primary shard** chịu trách nhiệm về document đó; thao tác được sao chép tới các bản replica tương ứng theo cơ chế replication của Elasticsearch. Khi tìm kiếm, mỗi shard liên quan thường được phục vụ bởi một bản sao shard thích hợp, sau đó node phối hợp tổng hợp kết quả.

### 4.1. Primary và replica phải được đặt hợp lý

Giả sử một index có **2 primary shard** và **1 replica cho mỗi primary**:

~~~text
Index: products
  Shard 0: primary P0, replica R0
  Shard 1: primary P1, replica R1

Data node A: P0, R1
Data node B: R0, P1
~~~

Primary và replica của **cùng một shard** không được đặt trên cùng node. Khi một node ngừng hoạt động, cluster có thể chuyển bản sao còn sống thành primary tùy trạng thái và điều kiện của cụm. Quá trình này khác với việc khôi phục dữ liệu từ snapshot: replica giúp nâng cao tính sẵn sàng, còn snapshot cần thiết để phục hồi trước nhiều dạng mất dữ liệu hoặc xóa nhầm.

Độ bền và khả năng sẵn sàng phụ thuộc cả vào tình trạng replica tại thời điểm lỗi, cấu hình phân bổ, số node và khả năng có đủ quorum cho quyết định cluster.

### 4.2. Vai trò data chuyên biệt theo tier

Trong những hệ thống lưu log, metric hoặc sự kiện theo thời gian, Elasticsearch còn hỗ trợ các **data tier roles** cho các chiến lược quản lý dữ liệu khác nhau:

| Role | Định hướng điển hình | Ví dụ sử dụng |
| --- | --- | --- |
| `data_content` | Dữ liệu nội dung ít phụ thuộc thời gian, thường phục vụ truy vấn ứng dụng | Danh mục sản phẩm, bài viết, tài liệu |
| `data_hot` | Dữ liệu mới, thường có hoạt động ghi và đọc nhiều | Log, sự kiện vừa đến |
| `data_warm` | Dữ liệu ít ghi hơn nhưng vẫn thường xuyên được truy vấn | Log lịch sử gần |
| `data_cold` | Dữ liệu ít truy cập, tối ưu chi phí lưu trữ | Log cũ cần tra cứu theo yêu cầu |
| `data_frozen` | Dữ liệu rất ít truy vấn, thường dùng searchable snapshots | Lưu giữ dài hạn với truy vấn không thường xuyên |

Ví dụ node chỉ có vai trò lưu data cho nội dung và dữ liệu mới:

~~~yaml
node.name: es-data-hot-1
node.roles: [ data_hot, data_content ]
~~~

Khi thiết kế tier, cần phân biệt `data` chung với các vai trò `data_*` chuyên biệt. Nếu muốn index tự phân bổ theo tier, phải đồng thời xây dựng quy tắc allocation và chính sách vòng đời phù hợp; **đặt tên role không tự chuyển shard theo thời gian**. Khả năng dùng cold/frozen, searchable snapshots và lựa chọn lưu trữ còn tùy phiên bản, bản quyền và hình thức triển khai.

## 5. Ingest node: xử lý document trước khi index

**Ingest node** có vai trò `ingest` và thực thi **ingest pipeline**: một chuỗi processor biến đổi document trước khi document được ghi vào shard.

Ứng dụng phổ biến:

- Chuẩn hóa tên field, thêm thông tin nguồn hay thời gian tiếp nhận.
- Tách hoặc chuyển đổi dữ liệu từ log và sự kiện.
- Chuẩn bị nội dung để lập chỉ mục theo mapping đã định.
- Làm giàu dữ liệu khi processor, kết nối hoặc khả năng triển khai hỗ trợ.

Ví dụ node chuyên ingest:

~~~yaml
cluster.name: search-prod
node.name: es-ingest-1
node.roles: [ ingest ]
~~~

Ingest node ở cấu hình trên không lưu data shard, nhưng vẫn có khả năng coordinating. Nó phù hợp khi pipeline sử dụng CPU đáng kể, chẳng hạn grok trên nhiều log, xử lý chuỗi phức tạp hoặc các processor làm giàu có chi phí lớn. Với workload nhỏ, `ingest` thường có thể ở chung với data node để giảm chi phí mạng và vận hành.

### 5.1. Minh họa một ingest pipeline

Pipeline minh họa bổ sung trường `ingest_source` để nhận biết document đã đi qua bước xử lý:

~~~http
PUT /_ingest/pipeline/mark-ingested
Content-Type: application/json

{
  "description": "Đánh dấu document đi qua pipeline",
  "processors": [
    {
      "set": {
        "field": "ingest_source",
        "value": "api"
      }
    }
  ]
}
~~~

Sử dụng pipeline trong thao tác ghi:

~~~http
PUT /products/_doc/p-1001?pipeline=mark-ingested
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth",
  "category": "audio"
}
~~~

Elasticsearch xử lý document bằng pipeline trước khi index. Nếu node đầu tiên nhận request không có vai trò `ingest` mà request cần pipeline, cluster phải chuyển công việc tới node có khả năng ingest. Cấu hình deployment phải bảo đảm có ingest node khả dụng cho những luồng bắt buộc xử lý pipeline.

**Ingest pipeline không giống Logstash**: Logstash là một thành phần xử lý dòng dữ liệu có thể chạy độc lập ở ngoài Elasticsearch; ingest pipeline được thực thi trong node Elasticsearch. Chọn nơi xử lý dựa trên nguồn dữ liệu, processor, chi phí CPU, độ phức tạp pipeline và khả năng mở rộng.

### 5.2. Bẫy thường gặp với ingest

1. Pipeline lỗi do trường thiếu, sai kiểu dữ liệu hoặc processor không hỗ trợ.
2. Processor đắt đỏ chạy trên data/master node có thể làm tăng độ trễ những công việc khác khi node kiêm nhiều role.
3. Ghi Bulk API với pipeline phức tạp có thể tiêu thụ CPU lớn ngay cả khi cluster còn nhiều dung lượng đĩa.
4. Pipeline chỉ xử lý dữ liệu **lúc đi vào**, không tự thay đổi những document đã được lập chỉ mục trước đó.

Có thể dùng `POST /_ingest/pipeline/mark-ingested/_simulate` để thử trước, và `GET /_nodes/stats/ingest` để quan sát thống kê pipeline theo node.

## 6. Coordinating node: điểm điều phối request

**Mọi node Elasticsearch đều có thể làm coordinating node** khi nhận yêu cầu từ client. Vai trò này **không được bật/tắt bằng một tên role**. Nó gồm các công việc như:

- Phân tích và định tuyến request tới các shard hoặc node cần thiết.
- Với search, thu thập và kết hợp kết quả từ các shard; áp dụng giai đoạn reduce.
- Với truy vấn trả nhiều hit hoặc aggregation lớn, quản lý chi phí kết hợp kết quả và bộ nhớ trên node tiếp nhận.
- Gửi phản hồi cuối cùng về ứng dụng, ví dụ Java API Client hoặc Spring Data Elasticsearch.

Node **coordinating-only** có danh sách role rỗng:

~~~yaml
cluster.name: search-prod
node.name: es-coord-1
node.roles: []
~~~

Node này không đảm nhiệm master, data hoặc ingest, nhưng vẫn nhận request, duy trì cluster state cần thiết và phối hợp các tác vụ phân tán. Việc dedicated coordinating node hữu ích khi có nhiều dịch vụ client, query fan-out cao hoặc cần tách tải tổng hợp khỏi data node.

Tuy nhiên, **thêm coordinating-only node không tự cải thiện hiệu năng**. Chúng cũng cần CPU, heap và băng thông mạng; quá nhiều node tạo thêm chi phí duy trì cluster state. Phải đo tải trước khi nhân rộng.

### 6.1. Luồng truy vấn tìm kiếm

Ví dụ ứng dụng gửi một Query DSL có `match` và `terms aggregation`:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": { "name": "tai nghe bluetooth" }
  },
  "aggs": {
    "categories": {
      "terms": { "field": "category.keyword", "size": 10 }
    }
  },
  "size": 10
}
~~~

Truy vấn giả định `name` được mapping kiểu `text` và `category.keyword` thực sự tồn tại, là trường `keyword`. Nếu index dùng `category` trực tiếp là `keyword`, hãy aggregation trên `category` thay vì `category.keyword`.

Luồng khái quát:

1. Client gửi request tới node A; A trở thành coordinating node của request.
2. A dùng cluster state và routing để xác định những shard liên quan.
3. A gửi công việc truy vấn tới một bản sao phù hợp của mỗi shard; data node thực hiện truy vấn Lucene, chấm điểm và tính phần aggregation của shard.
4. A **reduce/merge** các kết quả, xác định top hits hoặc tổng hợp aggregation, rồi thực hiện bước lấy document cần thiết khi phù hợp với kiểu search.
5. A trả response cho client.

~~~mermaid
sequenceDiagram
    participant App as Java / Spring App
    participant C as Coordinating node
    participant D1 as Data node A
    participant D2 as Data node B
    App->>C: GET /products/_search
    C->>D1: Query shard 0
    C->>D2: Query shard 1
    D1-->>C: Top hits + partial aggregations
    D2-->>C: Top hits + partial aggregations
    C->>C: Merge / reduce
    C-->>App: Search response
~~~

Sơ đồ đơn giản hóa các giai đoạn query/fetch. Search thực tế còn phụ thuộc vào routing, bản sao shard được chọn, loại truy vấn và các tối ưu trong phiên bản Elasticsearch. Điểm quan trọng là **coordinating node tập hợp kết quả** trong khi **data nodes thực thi tìm kiếm trên shard**.

### 6.2. Luồng ghi document

Đường đi khi ghi document có thể là:

~~~text
Java Client
  -> node nhận request (coordinating)
  -> ingest node (nếu cần pipeline)
  -> data node đang giữ primary shard
  -> các data node giữ replica tương ứng
  -> phản hồi ghi
~~~

Node nhận request không cần là node đang giữ shard. Điều này giải thích vì sao client có thể kết nối qua nhiều node mà vẫn ghi đúng document bằng cùng index và ID. Việc ghi hoàn thành, yêu cầu số bản sao hoạt động, refresh và thời điểm document có thể được tìm thấy là những khái niệm khác nhau; Elasticsearch có tính **near real-time search**.

## 7. Chọn vai trò theo quy mô triển khai

Không có một bố cục đúng cho tất cả cluster. Những mô hình dưới đây chỉ thể hiện nguyên tắc thiết kế:

| Mô hình | Phân vai tham khảo | Khi phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **Một node học tập** | `[master, data, ingest]` | Cài Elasticsearch, thử REST API, indexing, search | Không chịu lỗi mất node |
| **Cluster nhỏ** | Một số node kiêm `master, data, ingest` | Vừa cần phân tán vừa ưu tiên đơn giản | Master dễ chịu ảnh hưởng từ tải ghi/tìm kiếm |
| **Cluster lớn, chuyên trách** | Master-eligible riêng; data nodes riêng; ingest theo nhu cầu; coordinator theo tải | Nhiều shard, bulk indexing, pipeline và query lớn | Tốn tài nguyên và phức tạp vận hành |
| **Observability / dữ liệu theo thời gian** | Master riêng, data tiers, ingest nếu pipeline nặng, coordinator khi cần | Log, metric, trace và lifecycle | Cần kế hoạch retention, allocation và chi phí tier |

Ví dụ cấu hình vai trò **để đọc và so sánh**, không phải cả một cluster đã sẵn sàng cho production:

~~~yaml
# node 1, 2, 3: từng node có file và node.name riêng
node.roles: [ master ]

# data node phục vụ index nội dung và data mới
node.roles: [ data_content, data_hot ]

# ingest chuyên trách
node.roles: [ ingest ]

# coordinator chuyên trách
node.roles: []
~~~

Mỗi block nêu một **loại node khác nhau**; không dán cả bốn dòng `node.roles` vào một file. Cần cấu hình `cluster.name`, discovery, mạng, TLS, quyền truy cập, volume và dung lượng phù hợp cho từng node.

### 7.1. Quy tắc thiết kế thực tế

**Dành đủ master-eligible node cho quorum.** Master ổn định giúp cluster quản lý metadata và shard allocation. Trong các triển khai cần tính sẵn sàng cao, ba master-eligible node đủ ổn định và phân tán lỗi là lựa chọn phổ biến, nhưng vẫn phải kiểm tra voting configuration thật.

**Tách ingest khi pipeline gây nghẽn.** Nếu CPU của các data node tăng mạnh khi parse log hoặc xử lý sự kiện, cân nhắc dedicated ingest node. Chỉ tách khi số liệu cho thấy cần thiết.

**Tăng data node theo dữ liệu và truy vấn.** Chú ý dung lượng đĩa, số shard, heap, I/O, tải search và replica. Không coi việc thêm node là biện pháp sửa mọi mapping/query không hiệu quả.

**Tăng coordinating node theo tải fan-out và reduce.** Quan sát CPU/heap/mạng, số lượng request, aggregation và hiệu năng p95/p99. Không gửi ứng dụng tới dedicated master khi có lựa chọn phù hợp hơn.

**Tổ chức vùng lỗi.** Với nhiều máy, cân nhắc placement/awareness theo zone, phân tán master voters và shard replicas để tránh một lỗi máy hoặc zone làm mất quorum lẫn dữ liệu.

## 8. Xem vai trò đang chạy bằng Elasticsearch API

Sau khi xác thực đúng quyền và endpoint TLS/HTTP, có thể dùng các API read-only sau:

~~~http
# Danh sách node, role và node đang là elected master
GET /_cat/nodes?v&h=name,ip,node.role,master,heap.percent,cpu

# Cấu hình roles và tên node ở dạng JSON
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles

# Cluster health: tình trạng shard primary/replica
GET /_cluster/health

# Vị trí các shard và phân biệt primary/replica
GET /_cat/shards?v

# Thống kê ingest pipeline của các node
GET /_nodes/stats/ingest
~~~

Khi xem kết quả:

- Trong `_cat/nodes`, ký hiệu tại cột `master` cho biết node hiện là elected master; cột `node.role` cho biết các role nhưng ký hiệu có thể cần đối chiếu với phiên bản Elasticsearch.
- Trong `_nodes`, danh sách `roles` rõ ràng hơn để kiểm tra node dedicated master, ingest, data hoặc coordinating-only.
- `_cat/shards` giúp kiểm tra primary và replica được phân phối ra sao; replica không được bảo đảm có mặt nếu cluster thiếu node hoặc bị ràng buộc allocation.
- `_cluster/health` giúp xác định tình trạng cluster, nhưng màu `green` không tự chứng minh hiệu năng tìm kiếm tốt hay dữ liệu đã được backup.

Cần phân quyền đọc cluster monitoring phù hợp cho người dùng/ứng dụng vận hành. CAT API phù hợp cho kiểm tra của con người; hệ thống tự động nên ưu tiên JSON API và các chỉ số có cấu trúc.

## 9. Thực hành suy luận khi node lỗi

Giả sử cluster có ba master-eligible node, hai data node đang giữ primary và replica, cùng một ingest node chuyên trách. Xét từng tình huống:

| Sự cố | Hệ quả có thể xảy ra | Cần kiểm tra |
| --- | --- | --- |
| Elected master rời cluster | Các voter còn quorum có thể bầu master mới | Voting configuration, log election, ổn định mạng |
| Mất quorum của voting configuration | Không thể bầu master mới và nhiều thay đổi cluster state bị chặn | Kết nối giữa voter, node còn sống, tránh bootstrap sai |
| Một data node mất kết nối | Replica có thể được promote; một số shard có thể không sẵn sàng | Vị trí primary/replica, sức khỏe shard, storage |
| Ingest node chuyên trách duy nhất lỗi | Request cần ingest pipeline có thể thất bại hoặc không được xử lý | Khả năng ingest còn lại, thống kê và log pipeline |
| Coordinating-only node lỗi | Request đi qua node đó thất bại; client có thể chuyển sang node khác nếu được cấu hình | Endpoint, load balancer, retry/timeout của client |
| Data node CPU cao khi chạy aggregation | Tăng độ trễ từng shard, có thể kéo theo thời gian chờ trên coordinator | Profile query, shard layout, heap, CPU và slow logs |

Khả năng chịu lỗi của hệ thống không chỉ phụ thuộc vai trò: cùng lúc cần xem **quorum, shard replicas, hạ tầng mạng, routing client, dung lượng và chính sách phục hồi**.

## 10. Những nhầm lẫn phổ biến

**Nhầm 1: Mọi request đi qua elected master.** Thực tế request thường được gửi vào node phù hợp của cluster; node nhận request làm coordinating, data nodes thực thi shard work. Master điều phối cluster metadata.

**Nhầm 2: Node không có `data` thì không thể nhận request.** Mọi node đều phối hợp được request. Node `node.roles: []` là coordinating-only, vẫn tiêu thụ heap, mạng và duy trì thông tin cluster.

**Nhầm 3: `master-eligible` và `elected master` là một.** Nhiều node có thể đủ điều kiện được bầu, nhưng tại một thời điểm bình thường chỉ có một elected master.

**Nhầm 4: Có replica là đủ để thay snapshot.** Replica phục vụ sẵn sàng cao cho shard; xóa nhầm, lỗi logic hoặc sự cố diện rộng vẫn cần snapshot và quy trình khôi phục.

**Nhầm 5: Tách mọi role luôn nhanh hơn.** Chia nhỏ role có chi phí node, kết nối, truyền dữ liệu, cluster-state và vận hành. Với workload nhỏ, node đa vai trò thường hợp lý; với workload lớn, chuyên trách phải dựa vào đo lường.

**Nhầm 6: Đổi `node.roles` rồi restart luôn an toàn.** Khi repurpose node đang chứa dữ liệu hoặc metadata, Elasticsearch có các kiểm tra đường dẫn dữ liệu để ngăn khởi động với trạng thái không hợp lệ. Việc đổi từ data node sang master-only hoặc coordinating-only cần quy trình di chuyển shard và repurpose theo hướng dẫn phiên bản đang dùng; không chỉnh trực tiếp một cách tùy tiện trên cluster production.

## 11. Câu hỏi và bài tập tự luyện

1. **Một cluster chỉ có 1 master-eligible node và 5 data node.** Nếu node master-eligible dừng, vì sao 5 data node còn hoạt động không mặc nhiên bầu được master? Bạn sẽ bố trí vai trò thế nào để tăng sẵn sàng?
2. **Một ứng dụng có tốc độ ghi cao và ingest pipeline nhiều processor.** CPU tăng mạnh, heap data node bị áp lực. Bạn sẽ đo chỉ số gì trước khi quyết định tách ingest node?
3. **Một truy vấn aggregation cần đọc nhiều shard.** Hãy chỉ ra phần việc của data node và coordinating node, đồng thời giải thích vì sao coordinator cũng cần đủ tài nguyên.
4. **Một index có 2 primary, 1 replica mỗi primary và 2 data node.** Vẽ vị trí shard hợp lệ; mô tả điều kiện để cluster vẫn phục vụ dữ liệu khi mất một node.
5. **Một node có `node.roles: []`.** Nó có thể nhận `GET /_search` không? Vì sao node này vẫn cần heap và mạng?
6. **Một node có `[master, voting_only]`.** Node này có được bầu thành elected master không? Nó đóng góp gì cho cơ chế đồng thuận?

## 12. Tổng kết kiến thức

Khi thiết kế Elasticsearch phân tán, hãy gắn mỗi vai trò với đúng trách nhiệm:

- **Master-eligible:** tham gia quản trị và đồng thuận cluster; **elected master** điều phối cluster state.
- **Data:** lưu và xử lý primary/replica shard; thực hiện phần lớn indexing, search và aggregation.
- **Ingest:** xử lý document trong pipeline trước khi lập chỉ mục.
- **Coordinating:** có ở mọi node, nhận/định tuyến request và tổng hợp kết quả; `node.roles: []` tạo node chỉ điều phối.

Ranh giới này giúp phân tích đúng sự cố và lựa chọn topology theo tải thực. Nó cũng là nền tảng cho những chủ đề tiếp theo: shard allocation, Query DSL, tối ưu truy vấn, quản lý data tiers, sao lưu, bảo mật và tích hợp Elasticsearch vào ứng dụng Java/Spring Data Elasticsearch.
