# Lập bản đồ thành phần, đường gọi và đường đi dữ liệu

## Mục tiêu bài học

Kiểm thử độ tin cậy cần biết một chức năng được tạo nên từ những thành phần nào, chúng gọi nhau theo thứ tự nào và dữ liệu đi qua hệ thống ra sao. Một API có thể chỉ là điểm vào của một luồng dài gồm gateway, dịch vụ nghiệp vụ, cơ sở dữ liệu, message broker và các dịch vụ phụ thuộc. Nếu chỉ kiểm thử từng thành phần riêng lẻ, nhóm có thể bỏ sót điểm lỗi đơn, đường gọi dễ nghẽn, dữ liệu bị mất hoặc trạng thái không nhất quán giữa các hệ thống.

Sau bài học, bạn có thể:

- Lập bản đồ các thành phần trong phạm vi một chức năng và xác định ranh giới trách nhiệm của chúng.
- Mô tả đường gọi đồng bộ, luồng bất đồng bộ và các dependency trực tiếp/gián tiếp.
- Theo dõi đường đi dữ liệu từ lúc tiếp nhận đến khi lưu, truyền, đọc và đối soát.
- Nhận diện điểm lỗi đơn, miền lỗi, dependency quan trọng và đường lan truyền sự cố.
- Kết hợp sơ đồ kiến trúc với log, metric, trace và cấu hình để xác minh bản đồ phản ánh hệ thống đang chạy.
- Dùng bản đồ thành phần, đường gọi và dữ liệu để chọn điểm fault injection, thiết kế failover và xác minh phục hồi.

## 1. Vì sao cần lập bản đồ kiến trúc khi kiểm thử độ tin cậy?

Một chức năng hiếm khi nằm trong một tiến trình duy nhất. Ví dụ, thao tác đặt hàng có thể đi qua API gateway, dịch vụ đơn hàng, dịch vụ tồn kho, cơ sở dữ liệu, broker và dịch vụ kho. Một thành phần chậm hoặc không sẵn sàng có thể làm toàn bộ thao tác thất bại, ngay cả khi các thành phần còn lại vẫn khỏe.

Bản đồ kiến trúc giúp trả lời những câu hỏi thiết yếu:

- Người dùng hoặc hệ thống khác bắt đầu luồng ở đâu?
- Những thành phần nào tham gia để hoàn tất chức năng?
- Thành phần nào gọi thành phần nào, theo thứ tự nào và bằng giao thức gì?
- Dữ liệu được tạo, đọc, cập nhật, phát sự kiện và sao chép ở đâu?
- Thành phần nào là bắt buộc, thành phần nào có thể suy giảm hoặc dùng fallback?
- Một lỗi tại một điểm có thể lan sang những thành phần nào?
- Có điểm lỗi đơn, miền lỗi chung hoặc đường đi dữ liệu chưa được bảo vệ không?

Kết quả lập bản đồ không chỉ là hình vẽ. Nó phải giúp nhóm xác định được điểm gây lỗi, phạm vi ảnh hưởng, chỉ số cần quan sát và bằng chứng cần thu thập cho từng kịch bản kiểm thử.

## 2. Phân biệt thành phần, dependency và ranh giới

### 2.1. Thành phần là gì?

Thành phần (*component*) là một đơn vị có trách nhiệm xác định trong kiến trúc. Tùy mức độ chi tiết, thành phần có thể là:

- Một hệ thống bên ngoài hoặc nền tảng của bên thứ ba.
- Một ứng dụng hoặc dịch vụ triển khai độc lập.
- Một module, worker, tiến trình hoặc job nền.
- Một cơ sở dữ liệu, cache, message broker hoặc kho đối tượng.
- Một gateway, load balancer, service mesh hoặc thành phần định tuyến.

Không nên trộn mọi loại thành phần ở cùng một mức chi tiết. Một sơ đồ tổng quan có thể biểu diễn “Order Service” như một khối; sơ đồ chi tiết hơn có thể tách API handler, worker, repository và database adapter. Chọn mức chi tiết theo câu hỏi kiểm thử.

### 2.2. Dependency là gì?

Dependency là thành phần mà một thành phần khác cần đến để hoàn thành công việc. Dependency có thể là:

- **Trực tiếp:** Order API gọi Inventory Service.
- **Gián tiếp:** Order API gọi Pricing Service; Pricing Service lại gọi Promotion Service.
- **Hạ tầng:** DNS, mạng, identity provider, secret store, storage hoặc broker.
- **Dữ liệu:** database, cache, replica, search index hoặc kho phân tích.
- **Vận hành:** scheduler, hệ thống cấu hình, dịch vụ cấp chứng thư hoặc nền tảng quan sát.

Dependency không nhất thiết là một API call. Một dịch vụ có thể phụ thuộc vào khả năng phân giải DNS, thời gian hệ thống, chứng thư TLS, quyền truy cập storage hoặc lịch chạy của worker.

### 2.3. Ranh giới cần thể hiện

Khi vẽ bản đồ, hãy phân biệt:

- Ranh giới tổ chức hoặc hệ thống: nội bộ, đối tác, nhà cung cấp bên ngoài.
- Ranh giới triển khai: process, container, node, cluster, vùng hoặc availability zone.
- Ranh giới mạng và bảo mật: subnet, firewall, ingress/egress, trust boundary.
- Ranh giới dữ liệu: database, schema, partition, tenant và quyền sở hữu dữ liệu.
- Ranh giới đồng bộ/bất đồng bộ: request-response so với message/event/job.

Ranh giới giúp hiểu lỗi nào có thể cô lập. Hai dịch vụ có tên và tiến trình riêng vẫn có thể cùng nằm trên một node, một vùng hoặc một database duy nhất. Khi đó, chúng chưa chắc là hai miền lỗi độc lập.

## 3. Các góc nhìn của bản đồ kiến trúc

Không có một sơ đồ duy nhất thể hiện tốt mọi thông tin. Nên dùng một số góc nhìn bổ trợ, mỗi sơ đồ trả lời một câu hỏi cụ thể.

### 3.1. Sơ đồ ngữ cảnh hệ thống

Sơ đồ ngữ cảnh (*system context*) thể hiện hệ thống đang xét, người dùng và các hệ thống bên ngoài tương tác với nó. Sơ đồ này giúp xác định phạm vi và các phụ thuộc nằm ngoài quyền kiểm soát trực tiếp.

Ví dụ, với nền tảng đặt hàng, các bên có thể gồm người mua, hệ thống thanh toán, dịch vụ vận chuyển, dịch vụ danh tính và hệ thống kho. Không cần thể hiện mọi module nội bộ ở mức này.

### 3.2. Sơ đồ container/dịch vụ

Sơ đồ container hoặc service thể hiện các ứng dụng, dịch vụ, database, broker và cách chúng giao tiếp. Đây thường là góc nhìn hữu ích để lập kế hoạch kiểm thử độ tin cậy vì nó cho thấy dependency và ranh giới triển khai chính.

### 3.3. Sơ đồ thành phần

Sơ đồ component phân rã một dịch vụ thành các phần như API handler, domain service, adapter, worker và repository. Dùng góc nhìn này khi cần xác định điểm fault injection bên trong một dịch vụ hoặc kiểm tra xử lý lỗi giữa các module.

### 3.4. Sơ đồ triển khai và miền lỗi

Sơ đồ deployment thể hiện nơi các thành phần chạy: node, cluster, vùng, availability zone, replica và các kết nối mạng. Đây là góc nhìn cần thiết để kiểm tra failover, khả năng chịu lỗi hạ tầng và nguy cơ nhiều replica cùng bị ảnh hưởng bởi một sự cố.

### 3.5. Sơ đồ luồng dữ liệu

Sơ đồ data flow mô tả dữ liệu được tạo, biến đổi, lưu, phát, nhận, sao chép và đọc ở đâu. Nó giúp xác định nguồn dữ liệu chuẩn, các bản sao, điểm commit, cơ chế retry và nơi cần đối soát sau phục hồi.

## 4. Lập danh mục thành phần

Trước khi vẽ đường gọi, hãy lập danh mục thành phần theo một chức năng hoặc hành trình nghiệp vụ cụ thể. Danh mục nên có các thông tin tối thiểu sau:

| Trường | Ý nghĩa |
|---|---|
| Tên/ID | Tên duy nhất để tham chiếu trong sơ đồ, log và test case |
| Vai trò | Thành phần thực hiện trách nhiệm gì trong luồng |
| Loại | API, worker, database, cache, broker, gateway, external service... |
| Owner | Nhóm chịu trách nhiệm vận hành hoặc xử lý sự cố |
| Vị trí triển khai | Cluster, vùng, zone, node hoặc nhà cung cấp |
| Giao diện | API, topic, queue, protocol, port hoặc cơ chế truy cập |
| Dữ liệu sở hữu | Loại dữ liệu hoặc aggregate mà thành phần chịu trách nhiệm |
| Mức quan trọng | Critical, important, optional hoặc mức phân loại nội bộ |
| Cơ chế dự phòng | Replica, vùng dự phòng, cache, queue hoặc fallback |
| Telemetry | Dashboard, metric, log, trace hoặc health check liên quan |

Ví dụ danh mục rút gọn:

| Thành phần | Vai trò | Loại | Mức quan trọng | Ghi chú độ tin cậy |
|---|---|---|---|---|
| API Gateway | Xác thực, định tuyến request | Gateway | Critical | Có nhiều instance; cần kiểm tra cấu hình và vùng |
| Order Service | Điều phối nghiệp vụ đặt hàng | Service | Critical | Ghi order và phát sự kiện |
| Inventory Service | Kiểm tra/giữ tồn kho | Dependency | Critical với bước xác nhận | Có timeout và giới hạn retry |
| Order DB | Lưu trạng thái đơn hàng | Database | Critical | Cần kiểm tra replication và backup/restore |
| Message Broker | Truyền sự kiện đơn hàng | Broker | Important | Có retry, dead-letter và backlog |
| Warehouse Consumer | Cập nhật hệ thống kho | Worker | Important | Có thể xử lý bất đồng bộ |
| Notification Service | Gửi thông báo | Service | Optional với xác nhận đơn | Có thể retry sau khi đơn đã commit |

Mức quan trọng phụ thuộc vào định nghĩa chức năng. Notification có thể không chặn việc tạo đơn, nhưng vẫn quan trọng với một cam kết khác. Hãy gắn mức quan trọng với từng luồng nghiệp vụ, không chỉ gán một nhãn cố định cho cả thành phần.

## 5. Lập bản đồ đường gọi (call path)

Đường gọi là chuỗi tương tác mà request đi qua để hoàn thành một thao tác. Với mỗi đường gọi, cần xác định thứ tự, giao thức, timeout, retry, fan-out và điểm trả kết quả cho caller.

### 5.1. Đường gọi đồng bộ

Trong luồng đồng bộ, caller chờ phản hồi từ thành phần được gọi. Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    actor User as Người mua
    participant GW as API Gateway
    participant Order as Order Service
    participant Inv as Inventory Service
    participant DB as Order DB
    User->>GW: POST /orders
    GW->>Order: Tạo đơn
    Order->>Inv: Kiểm tra và giữ tồn kho
    Inv-->>Order: Kết quả giữ hàng
    Order->>DB: Commit đơn hàng
    DB-->>Order: Commit thành công
    Order-->>GW: Trả mã đơn
    GW-->>User: 201 Created
```

Trong ví dụ này, đường gọi chính có thể bị ảnh hưởng bởi cả Gateway, Order Service, Inventory Service và Order DB. Nếu Inventory Service chậm, thời gian chờ của Order Service tăng. Nếu DB commit thất bại sau khi tồn kho đã được giữ, hệ thống cần có hành vi bù trừ hoặc quy trình xử lý trạng thái chưa hoàn tất.

### 5.2. Fan-out và fan-in

Một thành phần có thể gọi nhiều dependency song song (*fan-out*) rồi tổng hợp kết quả (*fan-in*). Nếu một request cần tất cả dependency, độ tin cậy đầu-cuối có thể thấp hơn độ tin cậy của từng dependency riêng lẻ.

Ví dụ, trang tổng quan gọi Profile, Balance và Transaction Service. Nếu cả ba đều bắt buộc, chỉ cần một dependency lỗi là toàn bộ trang có thể thất bại. Nếu Balance là bắt buộc còn Transaction có thể hiển thị dữ liệu gần nhất, hệ thống có thể suy giảm có kiểm soát.

Khi lập bản đồ fan-out, ghi rõ:

- Các lời gọi chạy tuần tự hay song song.
- Dependency nào bắt buộc và dependency nào có thể bỏ qua.
- Deadline tổng và timeout từng lời gọi.
- Quy tắc tổng hợp khi một hoặc nhiều dependency lỗi.
- Giới hạn đồng thời và tác động khi một nhánh chậm.

### 5.3. Đường gọi gián tiếp và chuỗi dependency

Đừng chỉ ghi dependency trực tiếp. Một request có thể gọi dịch vụ A, A gọi B, B truy cập C. Khi C chậm, triệu chứng xuất hiện tại A dù A vẫn khỏe.

Với mỗi luồng quan trọng, cần mở rộng bản đồ đến độ sâu đủ để thấy các dependency có thể làm hỏng chức năng. Nếu một dịch vụ bên ngoài không thể quan sát nội bộ, ghi rõ điểm bắt đầu/kết thúc hợp đồng và telemetry mà hệ thống của mình có thể thu thập.

### 5.4. Đường gọi vòng và phụ thuộc ngược

Các lời gọi vòng hoặc phụ thuộc ngược có thể làm tăng độ phức tạp khi phục hồi. Ví dụ, A gọi B để xử lý request, trong khi B lại gọi A để lấy trạng thái. Khi một bên chậm, cả hai có thể giữ tài nguyên và chờ nhau.

Hãy tìm chu trình trong sơ đồ dependency, xác định timeout/deadline và kiểm tra liệu các luồng có thể bị deadlock, retry vòng lặp hoặc tạo tải khuếch đại hay không.

## 6. Lập bản đồ luồng dữ liệu (data flow)

Đường gọi mô tả ai gọi ai; đường đi dữ liệu mô tả dữ liệu được tạo và biến đổi như thế nào. Hai sơ đồ liên quan nhưng không giống nhau. Một request có thể trả về thành công trước khi dữ liệu được chuyển đến các hệ thống downstream.

### 6.1. Xác định nguồn dữ liệu chuẩn và điểm commit

Với mỗi loại dữ liệu, ghi rõ:

- Thành phần nào là chủ sở hữu (*system of record*).
- Thao tác nào tạo hoặc cập nhật dữ liệu.
- Điểm nào xác nhận commit bền vững.
- Thành phần nào chỉ giữ bản sao, cache, projection hoặc chỉ mục tìm kiếm.
- Cách phát hiện và xử lý dữ liệu chưa đồng bộ.

Không coi cache hoặc read replica là nguồn dữ liệu chuẩn nếu kiến trúc không quy định như vậy. Sau failover, cần biết bản ghi nào đã được commit, bản ghi nào mới chỉ nằm trong buffer hoặc message chưa được ack.

### 6.2. Luồng ghi và luồng đọc

Luồng ghi có thể bao gồm validation, transaction, commit, phát event và đồng bộ downstream. Luồng đọc có thể đi qua cache, replica, search index hoặc read model.

Một sơ đồ dữ liệu cần phân biệt:

- Dữ liệu đồng bộ ngay trong transaction.
- Dữ liệu được truyền bất đồng bộ qua message/event.
- Dữ liệu được sao chép theo replication.
- Dữ liệu được tạo lại từ nguồn chuẩn bằng projection/rebuild.

Sự khác nhau này ảnh hưởng trực tiếp đến consistency và RPO. Ví dụ, Order DB đã commit nhưng event chưa được consumer xử lý thì đơn hàng đã tồn tại, còn trạng thái kho có thể chưa cập nhật.

### 6.3. Luồng message/event

Với message broker, cần lập bản đồ producer, topic/queue, partition, consumer group, ack, retry và dead-letter queue. Ghi rõ:

- Khi nào producer coi message đã được chấp nhận bền vững.
- Message được phân vùng và sắp thứ tự theo khóa nào.
- Consumer ack trước hay sau khi commit dữ liệu.
- Khi consumer lỗi, message được retry, giữ lại hay chuyển dead-letter.
- Cơ chế chống xử lý trùng và xử lý message đến sai thứ tự.
- Cách phát hiện message bị thiếu và cách replay an toàn.

Một lỗi thường gặp là consumer ghi dữ liệu xong nhưng crash trước khi ack. Broker có thể gửi lại message, vì vậy consumer cần idempotent hoặc có cơ chế deduplication. Ngược lại, nếu ack trước khi ghi dữ liệu bền vững, crash có thể làm mất công việc.

### 6.4. Replication, cache và dữ liệu dẫn xuất

Với mỗi bản sao hoặc dữ liệu dẫn xuất, ghi rõ nguồn, độ trễ đồng bộ dự kiến, quy tắc invalidation và cách tái tạo. Cần biết replica nào có quyền ghi, replica nào chỉ đọc và cách xử lý khi replication lag tăng.

Cache có thể cải thiện khả năng phục vụ khi dependency chậm, nhưng dữ liệu cũ có thể không phù hợp với mọi thao tác. Hãy ghi TTL, stale-while-revalidate nếu có, điều kiện fallback và hành vi khi cache không thể cập nhật.

## 7. Phân tích dependency theo mức quan trọng

Không phải dependency nào cũng có cùng mức ảnh hưởng. Đánh giá dependency theo chức năng mà nó hỗ trợ và cách hệ thống phản ứng khi dependency không sẵn sàng.

| Loại dependency | Câu hỏi phân tích | Ví dụ hành vi khi lỗi |
|---|---|---|
| Bắt buộc (hard dependency) | Nếu thiếu nó, thao tác có thể hoàn tất an toàn không? | Từ chối request trong deadline hoặc failover |
| Có thể suy giảm (degradable) | Có thể bỏ qua một phần chức năng không? | Trả trang tổng quan thiếu một widget |
| Có thể dùng cache/fallback | Dữ liệu gần nhất có chấp nhận được không? | Trả dữ liệu cache kèm thời điểm cập nhật |
| Bất đồng bộ (async dependency) | Có thể hoàn tất thao tác chính trước không? | Lưu event bền vững rồi xử lý downstream sau |
| Vận hành (operational dependency) | Lỗi có ảnh hưởng triển khai, cấu hình hoặc phục hồi không? | Không thể lấy secret mới hoặc không thể điều phối failover |

Với mỗi dependency, ghi thêm timeout, deadline, retry policy, circuit breaker, bulkhead, fallback, giới hạn đồng thời và owner. Những thông tin này cho biết lỗi sẽ được khuếch đại, cô lập hay chuyển thành suy giảm có kiểm soát.

## 8. Xác định miền lỗi và điểm lỗi đơn

### 8.1. Miền lỗi (failure domain)

Miền lỗi là phạm vi thành phần có thể cùng bị ảnh hưởng bởi một sự cố chung. Ví dụ, nhiều replica chạy trên cùng một node hoặc cùng một availability zone có thể cùng mất khả năng phục vụ khi node/zone gặp sự cố.

Khi lập bản đồ deployment, kiểm tra:

- Nhiều replica có nằm trên cùng node hoặc cùng rack không?
- Các vùng có dùng chung network gateway, DNS, identity provider hoặc control plane không?
- Các database replica có dùng chung storage hoặc đường mạng không?
- Các worker có dùng chung broker, credential hoặc secret store không?
- Failover có phụ thuộc vào chính thành phần đang bị lỗi không?

Hai replica chỉ tạo dự phòng thực sự nếu các failure domain của chúng đủ độc lập đối với loại sự cố đang xét.

### 8.2. Điểm lỗi đơn (single point of failure)

Điểm lỗi đơn là thành phần mà khi mất nó, một chức năng quan trọng không còn đường thay thế khả dụng. Có thể phát hiện bằng cách đi theo đường từ điểm vào đến điểm hoàn tất và tìm thành phần bắt buộc không có dự phòng.

Ví dụ: hai Order Service instance cùng ghi vào một database đơn không có failover. Dù tầng ứng dụng có hai replica, database vẫn có thể là điểm lỗi đơn của thao tác đặt hàng.

Không kết luận có dự phòng chỉ từ số lượng instance. Cần kiểm tra cả định tuyến, cấu hình, dữ liệu, quyền truy cập, capacity của replica dự phòng và khả năng chuyển tải thực tế.

### 8.3. Phân tích ảnh hưởng lan truyền

Với mỗi thành phần, hỏi:

1. Nếu thành phần dừng hoàn toàn, chức năng nào thất bại?
2. Nếu chỉ 10% request lỗi, chỉ số tổng hợp có che giấu được không?
3. Nếu thành phần chậm gấp 5 lần, caller giữ tài nguyên trong bao lâu?
4. Nếu mất kết nối giữa hai vùng, quyền ghi và dữ liệu được xử lý thế nào?
5. Khi thành phần hồi phục, backlog và trạng thái dở dang được xử lý ra sao?

Kết quả là một danh sách rủi ro có thể chuyển thành kịch bản fault injection cụ thể.

## 9. Ví dụ tổng hợp: bản đồ kiến trúc dịch vụ đặt hàng

Giả sử hệ thống có các thành phần: API Gateway, Order Service, Inventory Service, Order DB, Message Broker, Warehouse Consumer và Notification Service.

### 9.1. Sơ đồ thành phần và tương tác

```mermaid
flowchart LR
    U[Người mua] -->|HTTPS request| GW[API Gateway]
    GW -->|REST/gRPC| O[Order Service]
    O -->|Kiểm tra/giữ hàng| I[Inventory Service]
    O -->|Transaction| DB[(Order DB)]
    O -->|Phát OrderCreated| B[(Message Broker)]
    B -->|Consume| W[Warehouse Consumer]
    B -->|Consume| N[Notification Service]
    W --> WH[(Warehouse System)]
```

Sơ đồ thể hiện cả đường gọi đồng bộ và đường sự kiện bất đồng bộ. Khi dùng trong tài liệu thực tế, cần chú thích giao thức, timeout, retry, topic/queue và ranh giới triển khai.

### 9.2. Luồng dữ liệu tạo đơn

1. Người mua gửi yêu cầu đến Gateway.
2. Gateway xác thực và chuyển request đến Order Service.
3. Order Service gọi Inventory Service để kiểm tra hoặc giữ hàng.
4. Order Service ghi đơn vào Order DB và xác nhận transaction.
5. Sau khi commit, sự kiện `OrderCreated` được phát bền vững qua cơ chế phù hợp, chẳng hạn transactional outbox.
6. Warehouse Consumer nhận sự kiện, cập nhật hệ thống kho và ack sau khi xử lý thành công.
7. Notification Service gửi thông báo theo chính sách retry riêng.

Điểm cần làm rõ là thứ tự commit đơn và phát sự kiện. Nếu database commit thành công nhưng tiến trình crash trước khi publish event, hệ thống có thể có đơn hàng nhưng không có sự kiện downstream. Transactional outbox có thể giảm khoảng trống này bằng cách ghi đơn và outbox record trong cùng transaction, sau đó publisher chuyển outbox thành message. Consumer vẫn cần xử lý idempotent vì message có thể được gửi lại.

### 9.3. Bảng dependency và rủi ro

| Điểm | Kiểu phụ thuộc | Rủi ro khi lỗi | Phép thử gợi ý |
|---|---|---|---|
| Gateway → Order Service | Đồng bộ, bắt buộc | Người mua không tạo được đơn | Dừng một instance, kiểm tra routing và availability |
| Order → Inventory | Đồng bộ, quan trọng | Timeout hoặc giữ hàng không xác định | Tăng latency, trả lỗi một phần, kiểm tra deadline và idempotency |
| Order → Order DB | Đồng bộ, bắt buộc | Không commit được đơn | Ngắt kết nối có kiểm soát, kiểm tra transaction và failover |
| Order → Broker | Phát sự kiện | Downstream không nhận cập nhật | Broker unavailable, kiểm tra outbox và backlog |
| Broker → Warehouse Consumer | Bất đồng bộ | Kho cập nhật trễ hoặc message lặp | Pause consumer, phát lại message, kiểm tra deduplication |
| Broker → Notification | Bất đồng bộ, có thể trì hoãn | Thông báo trễ hoặc gửi trùng | Làm chậm provider, kiểm tra retry và dead-letter |

### 9.4. Bằng chứng cần thu thập

- Trace ID nối request từ Gateway qua Order và Inventory.
- Operation ID hoặc idempotency key cho từng ý định tạo đơn.
- Transaction ID, trạng thái commit và outbox sequence.
- Message ID, partition/offset, số lần giao và trạng thái ack.
- Queue depth, tuổi message cũ nhất và replication lag.
- Số đơn đã xác nhận so với số sự kiện đã publish và số bản ghi kho đã cập nhật.
- Timestamp bắt đầu sự cố, phát hiện, failover, phục hồi và thời điểm backlog được xử lý hết.

## 10. Xác minh bản đồ bằng dữ liệu thực tế

Sơ đồ tĩnh thường không phản ánh hết hành vi runtime. Cấu hình có thể đã thay đổi, routing có thể phụ thuộc feature flag và một dependency có thể chỉ được gọi trong một nhánh nghiệp vụ. Hãy kiểm chứng bản đồ bằng nhiều nguồn.

### 10.1. Đọc cấu hình và hợp đồng

Kiểm tra API specification, service configuration, deployment manifest, routing rule, topic/queue definition, schema và tài liệu vận hành. Xác định endpoint, timeout, retry, pool, replica, vùng, quyền truy cập và owner.

### 10.2. Dùng distributed tracing

Trace cho biết request thực tế đi qua những span nào, thời gian mỗi span, dependency được gọi và nơi phát sinh lỗi. Dùng trace để phát hiện dependency ẩn, fan-out, retry và đường gọi khác với sơ đồ thiết kế.

Trace không thay thế sơ đồ dữ liệu: một span có thể cho biết service gọi database nhưng không nhất thiết mô tả đầy đủ transaction, replication, outbox hoặc consumer xử lý sau đó.

### 10.3. Đối chiếu log và metric

Log giúp xác định sự kiện, trạng thái và operation ID. Metric giúp thấy tỷ lệ lỗi, độ trễ, throughput, số kết nối và backlog theo thời gian. Đối chiếu cả ba nguồn để xác định một cạnh trong sơ đồ có thực sự được sử dụng và lỗi tại đâu.

### 10.4. Xác minh theo hành trình nghiệp vụ

Chạy một giao dịch thử từ đầu đến cuối, theo dõi cùng correlation ID qua các thành phần và kiểm tra kết quả ở nguồn dữ liệu chuẩn lẫn hệ thống downstream. Với luồng bất đồng bộ, cần chờ điều kiện hội tụ hoặc hết backlog theo giới hạn đã định, không chỉ kiểm tra response ban đầu.

## 11. Chuyển bản đồ thành kế hoạch kiểm thử độ tin cậy

Sau khi lập bản đồ, có thể xây ma trận kiểm thử theo thành phần và dependency:

| Đối tượng | Fault có thể mô phỏng | Chỉ số quan sát | Bằng chứng phục hồi |
|---|---|---|---|
| Service instance | Crash, CPU pressure, restart | Availability, request error, latency | Routing ổn định, request đầu-cuối thành công |
| Synchronous dependency | Latency, timeout, lỗi một phần | p95/p99, retry, circuit breaker | Caller phục hồi, không còn request treo |
| Database | Mất kết nối, failover, replication lag | Commit rate, connection pool, replication lag | Đối soát bản ghi, RTO/RPO |
| Message broker | Unavailable, chậm ack, backlog | Queue depth, message age, publish/consume rate | Backlog drain, message không thiếu/trùng ngoài chính sách |
| Consumer | Pause, crash, xử lý chậm | Consumer lag, retry, dead-letter | Replay an toàn, dữ liệu downstream hội tụ |
| External provider | Timeout, 5xx, rate limit | Error rate, latency, fallback | Retry có giới hạn, tác vụ chờ được xử lý |

Với từng kịch bản, ghi rõ điểm fault, phạm vi, cường độ, thời lượng, trigger, tải nền, điều kiện dừng và cách gỡ lỗi. Không nên gây lỗi nhiều thành phần cùng lúc khi chưa hiểu tác động riêng lẻ của từng dependency.

### 11.1. Ưu tiên kiểm thử

Có thể ưu tiên theo các yếu tố:

- Dependency nằm trên đường đi bắt buộc của chức năng quan trọng.
- Không có replica hoặc fallback đủ điều kiện.
- Nhiều chức năng cùng phụ thuộc vào một thành phần.
- Dependency có tail latency cao hoặc tỷ lệ lỗi biến động.
- Luồng dữ liệu có nhiều bước bất đồng bộ, khó đối soát hoặc có nguy cơ xử lý trùng.
- Miền lỗi chung có thể làm nhiều replica mất khả năng phục vụ cùng lúc.

Đây là cách xếp thứ tự kiểm thử, không phải thay thế cho đánh giá rủi ro định lượng. Cần ghi lý do ưu tiên và mức độ không chắc chắn của bản đồ.

## 12. Mẫu tài liệu hóa kiến trúc

Có thể dùng mẫu sau cho từng chức năng quan trọng:

```text
Tên chức năng/hành trình:
Điểm bắt đầu và kết quả mong đợi:
Phạm vi người dùng/tenant/vùng:

Thành phần tham gia:
- ID / tên:
- Vai trò:
- Vị trí triển khai / failure domain:
- Owner:
- Dữ liệu sở hữu:
- Telemetry:

Đường gọi đồng bộ:
- Caller -> Callee:
- Giao thức / endpoint:
- Timeout / deadline:
- Retry / circuit breaker / fallback:

Luồng bất đồng bộ:
- Producer / topic hoặc queue / consumer:
- Partition key / thứ tự:
- Ack / retry / dead-letter:
- Idempotency / deduplication:

Đường đi dữ liệu:
- Nguồn dữ liệu chuẩn:
- Điểm commit:
- Bản sao / cache / projection:
- Replication lag / consistency expectation:
- Cách đối soát và replay:

Rủi ro độ tin cậy:
- Điểm lỗi đơn:
- Miền lỗi chung:
- Dependency bắt buộc:
- Hành vi suy giảm/fallback:
- Tác động nếu lỗi hoàn toàn/một phần/chậm:

Kịch bản kiểm thử:
- Fault point / blast radius:
- Intensity / duration / trigger:
- SLI/SLO:
- Điều kiện dừng:
- RTO/RPO:
- Bằng chứng phục hồi:
```

## 13. Những sai lầm thường gặp

- **Chỉ vẽ các dịch vụ chính:** bỏ sót DNS, identity, broker, scheduler, storage hoặc dependency vận hành.
- **Chỉ thể hiện đường gọi đồng bộ:** không thấy message, event, worker và dữ liệu cập nhật muộn.
- **Nhầm số replica với mức dự phòng:** các replica có thể cùng nằm trong một miền lỗi.
- **Không xác định nguồn dữ liệu chuẩn:** khó biết bản ghi nào là đúng sau failover hoặc replay.
- **Không ghi timeout và retry:** không dự đoán được thời gian giữ tài nguyên và tải khuếch đại.
- **Chỉ dựa vào sơ đồ thiết kế:** không phát hiện routing, dependency hoặc nhánh xử lý chỉ xuất hiện lúc runtime.
- **Không nối trace với operation ID:** khó theo dõi một giao dịch qua nhiều dịch vụ và dữ liệu.
- **Coi publish message là downstream đã hoàn tất:** bỏ qua consumer lag, retry và dead-letter.
- **Không kiểm tra dữ liệu sau phục hồi:** chức năng có thể hoạt động lại trong khi trạng thái vẫn chưa hội tụ.

## 14. Checklist hoàn thành

- [ ] Đã xác định phạm vi chức năng và mức chi tiết của bản đồ.
- [ ] Đã lập danh mục thành phần, vai trò, owner và vị trí triển khai.
- [ ] Đã phân biệt dependency trực tiếp, gián tiếp, hạ tầng và dữ liệu.
- [ ] Đã vẽ đường gọi đồng bộ, fan-out/fan-in và luồng bất đồng bộ.
- [ ] Đã ghi timeout, deadline, retry, circuit breaker và fallback quan trọng.
- [ ] Đã xác định producer, broker, consumer, ack, retry và dead-letter.
- [ ] Đã ghi nguồn dữ liệu chuẩn, điểm commit, replica, cache và dữ liệu dẫn xuất.
- [ ] Đã xác định failure domain, điểm lỗi đơn và dependency bắt buộc.
- [ ] Đã đối chiếu sơ đồ với cấu hình, trace, log và metric runtime.
- [ ] Đã chọn được điểm fault injection và bằng chứng phục hồi cho các rủi ro ưu tiên.

Bản đồ thành phần, đường gọi và đường đi dữ liệu cho biết một chức năng thực sự phụ thuộc vào những gì. Khi sơ đồ được xác minh bằng telemetry và dữ liệu runtime, nhóm có thể chọn điểm kiểm thử đúng, dự đoán phạm vi lan truyền và chứng minh hệ thống phục hồi đầy đủ sau lỗi.
