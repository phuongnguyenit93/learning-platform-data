# Cập nhật dependency map khi kiến trúc thay đổi

Dependency map là bản mô tả có cấu trúc về những thành phần mà một dịch vụ cần để hoạt động, cách chúng giao tiếp và tác động khi một thành phần gặp sự cố. Bản đồ này giúp nhóm hiểu luồng request, luồng dữ liệu, miền lỗi và đường phục hồi. Tuy nhiên, kiến trúc thay đổi liên tục: một dịch vụ được tách nhỏ, cơ sở dữ liệu được thay thế, một hàng đợi mới được thêm vào, nhà cung cấp bên ngoài đổi endpoint hoặc một luồng đồng bộ chuyển sang bất đồng bộ. Nếu dependency map không được cập nhật cùng thay đổi đó, các quyết định kiểm thử độ tin cậy và xử lý sự cố sẽ dựa trên một mô hình sai.

Vì vậy, cập nhật dependency map là một phần của quy trình thay đổi kiến trúc và bảo trì. Bản đồ cần phản ánh cả phụ thuộc trực tiếp lẫn gián tiếp, luồng dữ liệu và quyền truy cập, chế độ lỗi, phương án dự phòng, chủ sở hữu và bằng chứng xác minh. Bài học này hướng dẫn cách duy trì bản đồ như một tài sản vận hành có thể kiểm tra, dùng nó để phân tích ảnh hưởng và thiết kế kiểm thử fault injection, failover, phục hồi theo SLI/SLO và RTO/RPO.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dependency map dùng để làm gì và phân biệt nó với sơ đồ triển khai hoặc danh sách package.
- Xác định các loại phụ thuộc trong kiến trúc dịch vụ, dữ liệu, mạng, định danh và nhà cung cấp bên ngoài.
- Mô hình hóa node, edge, hướng phụ thuộc, giao thức, tính quan trọng và chế độ lỗi.
- Cập nhật bản đồ có kiểm soát khi thêm, xóa, thay thế hoặc thay đổi cách giao tiếp giữa các thành phần.
- Phát hiện dependency ẩn, bản đồ lỗi thời và các đường phụ thuộc tạo ra miền lỗi chung.
- Dùng bản đồ để phân tích blast radius, thiết kế fault injection, kiểm thử failover và lập kế hoạch khôi phục.
- Đo độ đầy đủ, độ mới và mức độ được xác minh của dependency map.

## 1. Dependency map là gì?

Dependency map biểu diễn các thành phần và quan hệ cần thiết để một năng lực hoặc dịch vụ hoạt động. Một node có thể là ứng dụng, microservice, cơ sở dữ liệu, cache, message broker, hệ thống định danh, DNS, dịch vụ lưu trữ, nền tảng quan sát hoặc nhà cung cấp bên ngoài. Một edge mô tả một thành phần phụ thuộc vào thành phần khác để thực hiện một chức năng.

Ví dụ, dịch vụ Đơn hàng có thể phụ thuộc vào Dịch vụ Khách hàng để xác thực tài khoản, Cơ sở dữ liệu Đơn hàng để lưu trạng thái, Dịch vụ Thanh toán để thu tiền và Message Broker để phát sự kiện. Dịch vụ Thanh toán lại phụ thuộc vào Secret Manager, DNS và cổng thanh toán bên ngoài. Nếu chỉ vẽ các kết nối trực tiếp từ Đơn hàng, ta có thể bỏ sót các phụ thuộc gián tiếp quyết định khả năng hoạt động và phục hồi.

```text
Client
  |
  v
API Gateway ----> Identity Provider
  |
  v
Order Service ----> Order Database
  |
  +---------------> Payment Service ----> External Payment Provider
  |                       |
  |                       +-------------> Secret Manager
  v
Message Broker ----> Notification Worker
```

Mũi tên trong sơ đồ biểu diễn hướng phụ thuộc: thành phần ở bên trái cần thành phần ở bên phải để hoàn thành một hoạt động. Trong thực tế, một hệ thống có thể có nhiều loại edge khác nhau; không nên gộp mọi kết nối thành một đường chung nếu cách xử lý lỗi khác nhau.

### 1.1. Dependency map khác gì sơ đồ kiến trúc?

Sơ đồ kiến trúc thường giúp giải thích cấu trúc tổng thể, ranh giới hệ thống và các khối chức năng. Sơ đồ triển khai mô tả instance, cluster, vùng, mạng và nơi chạy workload. Dependency map tập trung vào câu hỏi vận hành: thành phần nào cần thành phần nào, cho chức năng gì, trong điều kiện nào, và khi dependency không khả dụng thì hành vi của consumer ra sao.

Ba loại tài liệu có thể dùng chung một nguồn dữ liệu hoặc liên kết với nhau, nhưng mục đích không giống nhau. Một kết nối xuất hiện trên sơ đồ triển khai chưa chắc là phụ thuộc bắt buộc của mọi request. Ngược lại, một dependency như DNS, KMS hoặc dịch vụ cấp chứng thư có thể không nằm trong luồng nghiệp vụ chính nhưng lại là điều kiện cần để khởi động hoặc phục hồi.

### 1.2. Những loại phụ thuộc cần ghi nhận

| Loại phụ thuộc | Ví dụ | Câu hỏi độ tin cậy |
|---|---|---|
| Đồng bộ qua request | HTTP/gRPC giữa hai dịch vụ | Timeout, retry, circuit breaker và fallback hoạt động ra sao? |
| Bất đồng bộ qua message | Broker, topic, queue, event stream | Queue lag, redelivery, thứ tự và dead-letter được xử lý thế nào? |
| Lưu trữ dữ liệu | Database, object storage, file system | Có replica, backup, consistency và quy trình restore nào? |
| Cache/session | Redis, distributed cache, session store | Mất cache có làm sai dữ liệu hay chỉ giảm hiệu năng? |
| Định danh và bảo mật | Identity Provider, KMS, Secret Manager, PKI | Dịch vụ có thể tiếp tục hoặc phục hồi khi hệ thống cấp quyền lỗi không? |
| Mạng và phân giải tên | DNS, load balancer, service mesh, firewall | Có miền lỗi chung hoặc đường truy cập dự phòng không? |
| Hạ tầng chạy ứng dụng | Cluster, node pool, container runtime | Failover sang vùng hoặc node khác có khả thi không? |
| Bên ngoài | Payment gateway, email, SaaS, API đối tác | Có giới hạn lưu lượng, SLA, phương án thay thế và chế độ suy giảm không? |
| Vận hành | CI/CD, artifact registry, monitoring, backup catalog | Khi sự cố xảy ra, nhóm có thể triển khai và phục hồi không? |

Đừng chỉ ghi những dependency xuất hiện trong code. Một dịch vụ có thể không gọi trực tiếp DNS hoặc KMS nhưng vẫn không thể phục hồi nếu những hệ thống đó mất khả năng cung cấp. Hãy xem cả phụ thuộc lúc runtime, lúc khởi động, lúc triển khai và lúc phục hồi.

## 2. Mô hình hóa node và edge

Một dependency map hữu ích cần có dữ liệu đủ rõ để người khác hiểu, kiểm tra và dùng cho phân tích. Tên node và edge phải ổn định qua các lần cập nhật; tránh tạo nhiều tên cho cùng một thành phần.

### 2.1. Thuộc tính của node

Mỗi node nên có tối thiểu:

- **ID ổn định:** mã định danh không đổi chỉ vì tên hiển thị hoặc vị trí triển khai thay đổi.
- **Tên và loại:** ví dụ `order-api`, loại `service`; hoặc `orders-db`, loại `database`.
- **Môi trường/phạm vi:** production, staging, vùng, cluster hoặc tenant nếu có ý nghĩa.
- **Chủ sở hữu:** nhóm chịu trách nhiệm vận hành và kênh liên hệ trực ca.
- **Mức độ quan trọng:** phân loại theo tác động nghiệp vụ và mức ưu tiên phục hồi.
- **Trạng thái vòng đời:** active, planned, deprecated hoặc retired.
- **Nguồn và thời điểm xác minh:** khai báo của nhóm, cấu hình triển khai, telemetry hoặc kiểm thử thực tế.

Có thể bổ sung service tier, SLO, RTO/RPO, data classification, runbook, dashboard và repository. Chỉ thêm thuộc tính khi có người chịu trách nhiệm duy trì và thuộc tính đó giúp đưa ra quyết định.

### 2.2. Thuộc tính của edge

Edge cần diễn đạt quan hệ cụ thể, không chỉ cho biết hai node có kết nối. Nên ghi:

- Consumer và provider theo hướng phụ thuộc.
- Chức năng hoặc luồng nghiệp vụ sử dụng dependency.
- Kiểu giao tiếp: đồng bộ, bất đồng bộ, đọc/ghi dữ liệu, control plane hoặc bootstrap.
- Giao thức và điểm kết nối logic: API, topic, schema, database role hoặc storage bucket.
- Tính bắt buộc: hard dependency, soft dependency hoặc optional.
- Timeout, retry, circuit breaker, bulkhead, queue retention hoặc cache TTL khi có liên quan.
- Chế độ suy giảm và fallback nếu provider không khả dụng.
- Yêu cầu dữ liệu nhất quán, thứ tự hoặc idempotency.
- Chủ sở hữu hợp đồng và nguồn bằng chứng.

Ví dụ, Order Service có thể phụ thuộc vào Payment Service theo hai cách khác nhau: kiểm tra hạn mức đồng bộ trước khi xác nhận đơn và phát yêu cầu thu tiền bất đồng bộ sau đó. Hai edge có chế độ lỗi, thời gian chờ và tác động nghiệp vụ khác nhau nên cần được mô tả riêng.

### 2.3. Phụ thuộc bắt buộc và tùy chọn

Một dependency bắt buộc khiến chức năng không thể hoàn tất nếu provider không khả dụng. Một dependency tùy chọn có thể mất mà dịch vụ vẫn cung cấp một phần chức năng. Dependency mềm có thể trở thành bắt buộc ở một số luồng hoặc thời điểm; ví dụ cache là tùy chọn đối với dữ liệu có thể đọc từ database, nhưng một hệ thống có thể phụ thuộc vào cache để đáp ứng mục tiêu latency.

Hãy ghi rõ phạm vi của nhãn. Tránh đánh dấu toàn bộ một dịch vụ là “optional” nếu chỉ một tính năng phụ thuộc vào nó. Nên liên kết edge với capability hoặc operation để phân tích chính xác ảnh hưởng khi provider gặp lỗi.

### 2.4. Ví dụ cấu trúc dữ liệu

Một biểu diễn đơn giản có thể dùng YAML hoặc JSON. Ví dụ dưới đây chỉ minh họa các trường; hệ thống thực tế nên dùng schema và quy ước ID thống nhất.

```yaml
nodes:
  - id: order-api
    name: Order API
    type: service
    owner: team-orders
    criticality: critical
    lifecycle: active
  - id: orders-db
    name: Orders Database
    type: database
    owner: team-data-platform
    criticality: critical
    lifecycle: active
  - id: payment-api
    name: Payment API
    type: external-service
    owner: team-payments
    criticality: high
    lifecycle: active
edges:
  - id: order-to-db-write
    from: order-api
    to: orders-db
    operation: persist-order
    mode: synchronous
    required: true
    evidence: integration-test
  - id: order-to-payment-charge
    from: order-api
    to: payment-api
    operation: charge-payment
    mode: synchronous
    required: true
    timeout_ms: 1500
    fallback: keep-order-pending
    evidence: runtime-telemetry
```

Không đưa secret, token, password hoặc dữ liệu cá nhân vào dependency map. Bản đồ cần tham chiếu đến nơi quản lý an toàn thông tin xác thực nếu nhóm cần biết dependency sử dụng danh tính nào.

## 3. Phát hiện dependency khi kiến trúc thay đổi

Một thay đổi kiến trúc có thể làm thay đổi node, edge, thuộc tính hoặc phạm vi lỗi. Trước khi sửa bản đồ, cần xác định thay đổi đã xảy ra ở đâu và có bằng chứng gì.

### 3.1. Các thay đổi thường làm dependency map lỗi thời

- Tách một monolith thành nhiều dịch vụ hoặc gộp các dịch vụ trở lại.
- Thay database, chuyển dữ liệu sang cluster khác hoặc thay đổi mô hình đọc/ghi.
- Thêm cache, queue, stream processor hoặc một lớp API gateway.
- Chuyển một lời gọi đồng bộ thành event hoặc ngược lại.
- Thay nhà cung cấp SaaS, endpoint đối tác hoặc vùng lưu trữ.
- Thay đổi service discovery, DNS, service mesh, network policy hoặc load balancer.
- Thêm KMS, Secret Manager, Identity Provider hoặc thay đổi cách xác thực.
- Thay đổi topology failover, replica, backup hoặc đường restore.
- Loại bỏ một thành phần, nhưng vẫn còn consumer, job hoặc dashboard sử dụng nó.

Một thay đổi nhỏ trong code có thể tạo ra thay đổi lớn trong dependency graph. Ví dụ, thêm một bước gọi KMS khi khởi động có thể khiến một dịch vụ trước đây hoạt động độc lập khi KMS gián đoạn nay không thể khởi động instance mới. Hãy phân tích hành vi thực tế thay vì chỉ dựa trên số dòng code hoặc tên ticket.

### 3.2. Nguồn phát hiện

Không có một nguồn duy nhất luôn đầy đủ. Hãy kết hợp:

1. **Thiết kế và thay đổi mã nguồn:** architecture decision record, pull request, API contract, schema migration và cấu hình ứng dụng.
2. **Cấu hình hạ tầng:** IaC, deployment manifest, service mesh, network policy, IAM role, DNS và secret reference.
3. **Telemetry runtime:** distributed trace, service graph, access log, database connection, queue producer/consumer và network flow.
4. **Kiểm thử:** integration test, contract test, chaos experiment, failover drill và restore drill.
5. **Trao đổi với chủ sở hữu:** nhóm ứng dụng, nền tảng, bảo mật, dữ liệu và nhà cung cấp.

Static analysis có thể tìm được một số lời gọi hoặc import, nhưng thường bỏ sót endpoint được cấu hình lúc chạy, plugin, reflection, job thủ công và dependency bên ngoài. Runtime telemetry cho thấy kết nối đã xảy ra trong cửa sổ quan sát, nhưng không chứng minh mọi đường hiếm gặp hoặc đường phục hồi đều đã được kích hoạt. Vì vậy, mỗi nguồn cần được ghi rõ và không coi một lần quan sát là bằng chứng đầy đủ.

### 3.3. Phân biệt dependency trực tiếp và gián tiếp

Nếu A gọi B và B gọi C, C là dependency gián tiếp của A. Khi B thay đổi kiến trúc, A có thể bị ảnh hưởng dù code A không đổi. Dependency map nên cho phép truy vấn cả đường đi bắc cầu và hiển thị đường dẫn giải thích vì sao một node có ảnh hưởng đến node khác.

Ví dụ:

```text
Checkout -> Order Service -> Customer Database
                         -> Payment Service -> KMS
                                           -> External Gateway
```

Nếu KMS không khả dụng, Payment Service có thể không ký được request hoặc không lấy được khóa. Checkout có thể bị ảnh hưởng gián tiếp. Bản đồ giúp truy ngược từ KMS đến các capability bị ảnh hưởng, thay vì chỉ liệt kê những service kết nối trực tiếp.

### 3.4. Ghi nhận độ tin cậy của bằng chứng

Mỗi edge nên có nguồn và trạng thái xác minh, chẳng hạn:

- `declared`: nhóm sở hữu đã khai báo trong thiết kế.
- `observed`: edge được quan sát trong telemetry ở một cửa sổ thời gian xác định.
- `tested`: edge đã được kiểm chứng bằng một bài test cụ thể.
- `inferred`: edge được suy ra từ quan hệ khác và cần xác nhận.
- `stale`: bằng chứng đã quá thời hạn hoặc node liên quan đã thay đổi.

Không gộp các trạng thái này thành một nhãn “confirmed” chung. Một dependency được khai báo nhưng chưa từng được kiểm thử có độ tin cậy khác với một dependency đã được fault injection. Bản đồ nên lưu `last_verified_at`, nguồn bằng chứng và người hoặc hệ thống xác minh.

## 4. Quy trình cập nhật dependency map

Nên đưa việc cập nhật bản đồ vào cùng quy trình review thay đổi kiến trúc, thay vì để một nhóm khác cập nhật sau khi triển khai. Các bước sau tạo thành một vòng đời có thể kiểm tra.

### Bước 1: Xác định phạm vi thay đổi

Mô tả trạng thái trước và sau thay đổi: node nào được thêm, xóa, thay thế hoặc đổi vai trò; edge nào được tạo, bỏ hoặc đổi chế độ giao tiếp; capability nào bị ảnh hưởng. Ghi môi trường và thời điểm rollout vì staging và production có thể có topology khác nhau.

### Bước 2: Truy tìm dependency liên quan

Đối chiếu thiết kế, code, IaC, cấu hình và telemetry. Tìm cả consumer của thành phần sắp bị xóa. Nếu thay một database, cần tìm tất cả ứng dụng, worker, báo cáo, backup job và công cụ vận hành có quyền truy cập database đó.

### Bước 3: Cập nhật node và edge

Thêm node mới với ID ổn định, owner và criticality. Cập nhật edge với hướng, loại giao tiếp, capability, tính bắt buộc và chế độ lỗi. Đánh dấu thành phần đã thay thế là deprecated trong giai đoạn chuyển tiếp; chỉ chuyển sang retired khi đã xác minh không còn luồng sử dụng.

### Bước 4: Phân tích ảnh hưởng

Truy vấn các consumer trực tiếp và gián tiếp, các đường đi tới dependency quan trọng, miền lỗi chung và các node không có phương án thay thế. Đánh giá tác động lên latency, throughput, tính nhất quán, bảo mật, SLO, RTO/RPO và quy trình vận hành.

### Bước 5: Review với chủ sở hữu

Yêu cầu chủ sở hữu của consumer và provider xác nhận quan hệ, hợp đồng, chế độ lỗi và đường fallback. Những edge chưa rõ phải được đánh dấu chưa xác minh và có người chịu trách nhiệm, thời hạn xử lý.

### Bước 6: Kiểm tra bản đồ

Chạy kiểm tra schema, ID trùng, edge tham chiếu node không tồn tại, node không có owner, vòng phụ thuộc bất thường, dependency bị đánh dấu retired nhưng vẫn có telemetry, và các thuộc tính bắt buộc còn thiếu.

### Bước 7: Xác minh sau triển khai

So sánh graph dự kiến với runtime graph sau rollout. Điều tra edge mới chưa khai báo, edge cũ vẫn hoạt động hoặc lưu lượng khác dự kiến. Cập nhật bằng chứng, `last_verified_at` và trạng thái của edge.

### Bước 8: Lưu phiên bản và lịch sử

Lưu thay đổi theo version hoặc commit để có thể xem bản đồ tại một thời điểm. Ghi lý do, người review, ticket hoặc ADR liên quan. Lịch sử giúp so sánh topology trước/sau sự cố và hiểu vì sao một dependency được thêm hoặc loại bỏ.

## 5. Quản lý vòng đời dependency

### 5.1. Thêm dependency mới

Khi thêm provider, hãy xác định chức năng phụ thuộc, dữ liệu trao đổi, quyền cần thiết, timeout, retry, giới hạn tải và chế độ suy giảm. Đánh giá provider có trở thành single point of failure hay tạo ra miền lỗi chung với consumer không. Bản đồ cần phản ánh dependency trước khi rollout để nhóm kiểm thử có thể thiết kế kịch bản phù hợp.

### 5.2. Thay thế dependency

Khi thay provider cũ bằng provider mới, không xóa edge cũ ngay khi bắt đầu chuyển đổi. Trong giai đoạn song song, ghi cả hai edge và đánh dấu vai trò: primary, fallback, shadow hoặc migration. Ghi điều kiện chuyển traffic, cách đối chiếu kết quả và điều kiện quay lại provider cũ.

Sau cutover, theo dõi telemetry để xác minh không còn traffic tới provider cũ. Kiểm tra cả job định kỳ, client lâu đời, retry queue và công cụ vận hành. Chỉ retire node/edge cũ sau khi đã xác minh hết phụ thuộc và hết thời gian lưu thông điệp có thể chứa địa chỉ hoặc schema cũ.

### 5.3. Xóa dependency

Trước khi xóa một dependency, hãy tìm consumer trực tiếp và gián tiếp, quyền IAM, network rule, secret, dashboard, alert, runbook, backup và tác vụ phục hồi có tham chiếu đến nó. Một node không có request trong một cửa sổ quan sát ngắn chưa chắc đã không còn được dùng; luồng cuối tháng, batch quý hoặc quy trình DR có thể rất hiếm.

Đánh dấu `deprecated` trước, quan sát trong khoảng thời gian bao phủ các chu kỳ vận hành quan trọng, rồi mới chuyển sang `retired`. Nếu không thể quan sát đủ lâu, cần có bằng chứng từ chủ sở hữu và kiểm thử có mục tiêu.

### 5.4. Thay đổi loại giao tiếp

Chuyển từ synchronous sang asynchronous làm thay đổi dependency runtime. Consumer không còn chờ provider trả lời ngay, nhưng lại phụ thuộc vào broker, schema event, retention, consumer group và khả năng xử lý lại. Bản đồ cần thay edge cũ bằng hoặc bổ sung edge mới, đồng thời ghi các điều kiện nhất quán cuối cùng và thời gian hoàn tất nghiệp vụ.

Tương tự, chuyển từ database read trực tiếp sang cache có thể làm thay đổi nguồn dữ liệu có thẩm quyền, độ trễ cập nhật và cách xử lý cache stale. Không chỉ đổi nhãn edge; cần cập nhật semantics và chế độ lỗi.

## 6. Dùng dependency map để phân tích ảnh hưởng và miền lỗi

Một bản đồ chính xác giúp trả lời: nếu node X lỗi, chức năng nào bị ảnh hưởng, đường nào còn hoạt động và ai cần tham gia xử lý?

### 6.1. Blast radius

Blast radius là phạm vi thành phần hoặc chức năng bị ảnh hưởng khi một dependency gặp sự cố. Có thể tính bằng cách truy vấn các consumer trực tiếp và bắc cầu, nhưng cần xét điều kiện sử dụng. Một service có thể phụ thuộc vào cache chỉ với luồng tìm kiếm, trong khi luồng thanh toán không dùng cache đó.

Phân tích theo capability giúp tránh kết luận quá rộng. Hãy ghi rõ:

- Chức năng nào ngừng hoạt động hoàn toàn.
- Chức năng nào chuyển sang degraded mode.
- Chức năng nào tiếp tục bình thường.
- Dữ liệu nào có nguy cơ mất, trễ hoặc không nhất quán.
- Các dependency nào còn sống nhưng có thể bị quá tải do traffic chuyển hướng.

### 6.2. Single point of failure và miền lỗi chung

Dependency map có thể cho thấy nhiều dịch vụ quan trọng cùng phụ thuộc vào một DNS resolver, một KMS region, một cluster database hoặc một nhà cung cấp bên ngoài. Dù mỗi service có nhiều replica, dependency chung vẫn có thể là điểm lỗi duy nhất.

Hãy phân biệt redundancy ở tầng ứng dụng với redundancy đầu cuối. Hai replica nằm ở cùng availability zone, cùng nguồn điện hoặc cùng control plane có thể không độc lập khi xảy ra sự cố vùng. Bản đồ nên ghi failure domain như zone, region, cluster, account hoặc provider khi thông tin này ảnh hưởng đến failover.

### 6.3. Phân tích đường phục hồi

Dependency map cho production path chưa chắc mô tả đủ đường phục hồi. Một dịch vụ có thể chạy bình thường nhưng không thể restore vì backup catalog, KMS, DNS hoặc danh tính quản trị nằm trong cùng miền lỗi.

Nên có các edge riêng cho hoạt động:

- Khởi động dịch vụ và lấy cấu hình/secret.
- Khôi phục database từ backup và áp dụng transaction log.
- Chuyển traffic hoặc cập nhật service discovery khi failover.
- Xác minh dữ liệu, chạy đối soát và mở lại chức năng.
- Triển khai bản vá hoặc quay về artifact đã biết là ổn định.

Phân tích đường phục hồi giúp phát hiện tình huống “dịch vụ dự phòng tồn tại nhưng không thể kích hoạt khi cần”.

## 7. Kiểm thử dependency map sau thay đổi kiến trúc

Dependency map cần được kiểm tra như một sản phẩm có hợp đồng. Một bản đồ hợp lệ về cú pháp vẫn có thể thiếu edge quan trọng hoặc mô tả sai chế độ lỗi.

### 7.1. Kiểm tra cấu trúc và chất lượng

Các kiểm tra tự động có thể gồm:

- Mọi ID node là duy nhất và mọi edge tham chiếu đến node tồn tại.
- Edge có hướng, loại giao tiếp và capability rõ ràng.
- Node active có owner và môi trường/phạm vi cần thiết.
- Dependency critical có mức quan trọng, fallback hoặc ghi rõ không có fallback.
- Node retired không còn edge active và không có telemetry mới chưa được giải thích.
- Không có edge trùng hoặc hai tên node khác nhau đại diện cùng một tài nguyên.
- Vòng phụ thuộc được phát hiện và review; không mặc định mọi cycle đều sai vì một số graph có vòng hợp lệ nhưng cần mô tả rõ.
- Các edge quan sát được nhưng chưa khai báo được đưa vào danh sách drift.

### 7.2. So sánh graph trước và sau

Mỗi thay đổi kiến trúc nên tạo một graph diff. Diff cần hiển thị node thêm/xóa/đổi thuộc tính, edge thêm/bỏ/đổi hướng hoặc chế độ, và các đường phụ thuộc bị ảnh hưởng. Reviewer cần biết vì sao edge thay đổi và test nào chứng minh quan hệ mới.

Ví dụ, nếu một dịch vụ chuyển từ gọi Database A sang Database B, diff không chỉ là `A -> B`. Nó cần làm rõ dữ liệu được chuyển thế nào, nguồn nào là authoritative, replica có còn được dùng, job backup/restore đã đổi chưa và ứng dụng nào khác còn truy cập Database A.

### 7.3. Ma trận kiểm thử theo thay đổi

| Thay đổi kiến trúc | Kiểm tra dependency map | Kiểm thử độ tin cậy cần chạy |
|---|---|---|
| Thêm service | Node, owner, edge, hợp đồng và miền lỗi mới | Contract/integration test, timeout, provider unavailable |
| Thay database | Tất cả consumer, replica, backup, log và đường restore | Failover, restore, consistency và đối soát |
| Thêm message broker | Producer, consumer, topic, schema, retention | Broker outage, queue backlog, redelivery và duplicate |
| Chuyển sync sang async | Edge, semantics, thời gian hoàn tất và nguồn dữ liệu | Broker failure, consumer lag, retry và eventual consistency |
| Thay KMS/Identity Provider | Edge bootstrap, quyền và đường truy cập quản trị | Key unavailable, token expiry, failover và recovery drill |
| Thay nhà cung cấp ngoài | Endpoint, quota, SLA, fallback và dữ liệu trao đổi | Timeout, rate limit, provider outage và degraded mode |
| Xóa service | Consumer, job hiếm, alert, runbook và backup | Kiểm tra không còn traffic, consumer và đường phục hồi phụ thuộc |
| Chuyển vùng/cluster | Failure domain và đường chuyển traffic | Zone/region failure, DNS/service discovery và RTO |

## 8. Fault injection dựa trên dependency map

Fault injection nên chọn node hoặc edge có tác động đáng kể và mô phỏng đúng kiểu lỗi. Bản đồ giúp xác định vị trí tiêm lỗi, consumer bị ảnh hưởng và đường dự phòng cần quan sát.

| Kịch bản | Điểm tiêm lỗi | Điều cần xác minh |
|---|---|---|
| Provider đồng bộ timeout | Edge giữa consumer và provider | Timeout hữu hạn, retry có giới hạn, circuit breaker và thông báo nghiệp vụ đúng |
| Provider trả lỗi | Node provider | Consumer không tạo vòng retry gây quá tải và chuyển sang trạng thái phù hợp |
| Broker không khả dụng | Node broker hoặc edge producer/consumer | Outbox giữ sự kiện, queue lag được cảnh báo và không mất thông điệp đã commit |
| Consumer chậm | Node worker/consumer | Backlog tăng có kiểm soát, ưu tiên nghiệp vụ và scale theo giới hạn provider |
| DNS hoặc service discovery lỗi | Dependency hạ tầng dùng chung | Phát hiện lỗi phân giải, cache DNS hợp lý và đường chuyển đổi hoạt động |
| KMS không khả dụng | Node KMS trên đường ký/giải mã | Hành vi fail-safe, không lộ secret và phục hồi được quyền truy cập |
| Database replica lag | Edge đọc từ replica | Luồng cần read-after-write dùng nguồn phù hợp; sai lệch được đo |
| Cache mất | Node cache | Hệ thống suy giảm có kiểm soát, database không bị cache stampede |
| Nhà cung cấp ngoài rate limit | Edge tới provider | Backoff, quota, queue và degraded mode không làm mất nghiệp vụ |
| Vùng lỗi bị cô lập | Failure domain chứa nhiều node | Failover chỉ chuyển sang dependency độc lập và RTO đạt mục tiêu |

Sau mỗi thử nghiệm, đối chiếu hành vi thực tế với edge và fallback đã khai báo. Nếu consumer gọi một provider không có trong map, hoặc fallback thực tế khác với mô tả, ghi nhận drift và cập nhật bản đồ cùng thiết kế. Không sửa bản đồ chỉ để làm cho kết quả thử nghiệm trông như mong đợi; cần xác minh hành vi đúng và điều chỉnh kiến trúc hoặc tài liệu dựa trên bằng chứng.

## 9. Theo dõi độ mới và độ đầy đủ của dependency map

Dependency map có thể đúng vào ngày tạo nhưng sai sau vài lần phát hành. Cần có chỉ số chất lượng và quy trình rà soát định kỳ.

Các SLI có thể dùng:

- **Coverage:** tỷ lệ service hoặc capability quan trọng có node và owner rõ ràng.
- **Edge coverage:** tỷ lệ dependency quan sát được đã có edge được khai báo hoặc được giải thích.
- **Freshness:** tuổi của lần xác minh gần nhất đối với node/edge quan trọng.
- **Drift rate:** số edge runtime chưa khai báo hoặc edge khai báo nhưng không còn được dùng.
- **Verification coverage:** tỷ lệ edge critical đã được kiểm thử hợp đồng hoặc fault injection.
- **Ownership coverage:** tỷ lệ node/edge quan trọng có nhóm chịu trách nhiệm.
- **Recovery-path coverage:** tỷ lệ dịch vụ quan trọng có dependency map cho cả đường phục hồi.

SLO cho bản đồ nên tập trung vào phạm vi quan trọng và chu kỳ thay đổi. Ví dụ, mọi dependency critical phải có owner và bằng chứng xác minh trong một khoảng thời gian đã thống nhất; mọi thay đổi kiến trúc production phải có graph diff được review trước khi hoàn tất. Ngưỡng cụ thể cần dựa trên tốc độ thay đổi, mức độ quan trọng và khả năng thu thập telemetry.

Đừng coi số edge càng nhiều là bản đồ càng tốt. Một graph chứa nhiều kết nối không có ngữ nghĩa sẽ khó dùng trong sự cố. Chất lượng phụ thuộc vào tính chính xác, độ mới, hướng quan hệ, capability và bằng chứng.

## 10. Ví dụ thực hành: tách dịch vụ thanh toán

Giả sử ban đầu Order Service gọi trực tiếp Payment Module nằm trong cùng ứng dụng và ghi vào Orders Database. Kiến trúc mới tách Payment Module thành Payment Service, dùng Payment Database riêng và phát sự kiện qua Broker. Thay đổi này tạo thêm node, edge và một số phụ thuộc gián tiếp.

### Trước thay đổi

```text
Checkout -> Order Application -> Orders Database
                    |
                    +-> Embedded Payment Module -> External Gateway
```

### Sau thay đổi

```text
Checkout -> Order Service -> Orders Database
                 |
                 +-> Payment Service -> Payment Database
                 |         |
                 |         +-> External Gateway
                 |
                 +-> Message Broker -> Payment Event Consumer
```

Quy trình cập nhật và xác minh:

1. Thêm node Payment Service và Payment Database với owner, criticality, môi trường và failure domain.
2. Thêm edge Order Service tới Payment Service cho thao tác đồng bộ cần thiết; ghi timeout, retry và hành vi khi provider không sẵn sàng.
3. Thêm edge Payment Service tới Payment Database và External Gateway; xác định dữ liệu nào là nguồn có thẩm quyền.
4. Thêm node Broker và edge producer/consumer; mô tả topic, schema, retention, redelivery và idempotency.
5. Cập nhật edge backup, KMS, secret và monitoring nếu các thành phần mới phụ thuộc vào chúng.
6. Phân tích blast radius khi Payment Service, Broker, Payment Database hoặc Gateway lỗi. Xác định đơn hàng được giữ pending, retry hay chuyển xử lý thủ công.
7. Chạy contract test, fault injection cho timeout và broker outage, rồi đối soát trạng thái đơn với giao dịch thanh toán.
8. So sánh runtime graph sau triển khai với graph dự kiến; điều tra edge chưa khai báo và cập nhật bằng chứng.

Tiêu chí đạt: bản đồ thể hiện đủ đường đồng bộ và bất đồng bộ; owner và failure mode rõ ràng; không có dependency critical chưa được giải thích; các kịch bản lỗi cho kết quả phù hợp với thiết kế; dữ liệu đơn hàng và thanh toán vẫn đối soát được sau retry hoặc phục hồi.

## 11. Tổ chức trách nhiệm và kiểm soát thay đổi

Để dependency map luôn được duy trì, cần xác định trách nhiệm rõ ràng:

- Nhóm sở hữu service chịu trách nhiệm khai báo node, consumer/provider và hợp đồng của mình.
- Nhóm nền tảng cập nhật dependency hạ tầng dùng chung như cluster, network, DNS, broker và KMS.
- Nhóm dữ liệu mô tả database, replication, backup, restore và luồng dữ liệu.
- Nhóm reliability/SRE xem xét failure domain, SLO, fallback, failover và đường phục hồi.
- Người review kiến trúc xác nhận graph diff và các dependency critical mới hoặc bị loại bỏ.

Có thể tự động hóa kiểm tra trong CI/CD: thay đổi IaC hoặc service manifest phải tạo graph diff; edge mới chưa có owner hoặc chưa mô tả chế độ lỗi sẽ làm kiểm tra thất bại hoặc yêu cầu review. Telemetry có thể bổ sung edge quan sát được, nhưng không tự động chuyển edge suy luận thành edge đã được phê duyệt.

Với thay đổi khẩn cấp, cập nhật tối thiểu node/edge và người chịu trách nhiệm ngay trong hồ sơ thay đổi, sau đó hoàn tất xác minh trong thời hạn quy định. Không để trạng thái “tạm thời” tồn tại vô thời hạn. Một dependency chưa rõ phải có owner, hạn xử lý và cách kiểm soát rủi ro trong lúc chờ.

## 12. Checklist hoàn tất cập nhật

Trước khi đóng một thay đổi kiến trúc, hãy xác nhận:

1. Mọi node được thêm, thay thế hoặc loại bỏ đã được phản ánh với ID và trạng thái vòng đời đúng.
2. Các edge trực tiếp và gián tiếp quan trọng đã được rà soát, có hướng và capability rõ ràng.
3. Giao thức, loại giao tiếp, tính bắt buộc, timeout, retry và fallback được ghi nhận khi liên quan.
4. Owner, criticality, failure domain và nguồn bằng chứng đã được cập nhật.
5. Consumer cũ, job hiếm, backup/restore và công cụ vận hành đã được kiểm tra trước khi retire dependency.
6. Graph diff được review và các lỗi cấu trúc được xử lý.
7. Runtime graph đã được so sánh với graph dự kiến sau rollout.
8. Fault injection hoặc kiểm thử tương ứng đã xác minh các dependency critical và đường phục hồi.
9. SLI/SLO, RTO/RPO và dashboard/runbook phản ánh kiến trúc mới.
10. Lịch sử thay đổi, quyết định và người phê duyệt được lưu để có thể truy vết.

Dependency map có giá trị khi nó giúp nhóm dự đoán được tác động của thay đổi và hành vi của hệ thống khi một thành phần lỗi. Cập nhật node và edge cùng thay đổi kiến trúc, kiểm chứng bằng cấu hình và telemetry, rồi dùng bản đồ để thiết kế fault injection và phục hồi sẽ biến nó thành công cụ vận hành thực tế thay vì một sơ đồ tĩnh nhanh chóng lỗi thời.
