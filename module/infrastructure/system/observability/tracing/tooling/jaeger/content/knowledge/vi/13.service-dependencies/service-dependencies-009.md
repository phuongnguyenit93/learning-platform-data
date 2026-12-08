# Phát hiện lời gọi vòng, phụ thuộc bất ngờ và phạm vi ảnh hưởng

## Mục tiêu và bối cảnh

Khi một dịch vụ gặp sự cố, điều quan trọng không chỉ là biết dịch vụ đó đang lỗi mà còn phải xác định những dịch vụ nào gọi nó, nó đang phụ thuộc vào thành phần nào và một thay đổi có thể lan rộng đến đâu. Trong kiến trúc microservices, quan hệ gọi thường thay đổi theo phiên bản ứng dụng, feature flag, luồng nghiệp vụ hoặc cấu hình runtime. Một dependency mới xuất hiện ngoài dự kiến có thể làm tăng latency, mở rộng quyền truy cập dữ liệu hoặc tạo thêm điểm lỗi.

Jaeger v2 nhận trace qua OTLP và cung cấp dữ liệu span để quan sát quan hệ giữa các service. Jaeger UI có các topology view như **System Architecture** và **Deep Dependency Graph**. Chúng giúp phát hiện cạnh gọi trực tiếp, đường phụ thuộc bắc cầu và các service liên quan đến một service được chọn. Tuy nhiên, đồ thị được tổng hợp từ trace có giới hạn: nó chỉ phản ánh những gì instrumentation ghi lại, sampling giữ lại và storage còn lưu.

Bài học này thuộc chương **Quan hệ dịch vụ** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là nhận diện lời gọi vòng, tìm dependency bất ngờ, phân biệt quan hệ trực tiếp với quan hệ bắc cầu và đánh giá phạm vi ảnh hưởng khi một service hoặc dependency gặp sự cố.

## Mô hình đồ thị phụ thuộc dịch vụ

Có thể mô hình hóa hệ thống thành đồ thị có hướng:

- **Node (đỉnh):** một service hoặc, ở mức chi tiết hơn, một operation/endpoint.
- **Edge (cạnh):** một service gọi hoặc gửi công việc đến service khác.
- **Direction (hướng):** `caller → callee`, tức service gọi nằm ở đầu cạnh và service được gọi nằm ở cuối cạnh.
- **Weight (trọng số):** số lần gọi, tỷ lệ request hoặc một chỉ số tổng hợp trong cửa sổ quan sát.
- **Time window:** khoảng thời gian dùng để tổng hợp cạnh.

Ví dụ:

```mermaid
flowchart LR
    G[api-gateway] --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    P --> R[risk-service]
    I --> D[inventory-db]
    P --> B[payment-provider]
```

Đồ thị này mô tả các quan hệ gọi trực tiếp đã quan sát được. Nếu có đường `checkout → payment → risk`, có thể nói checkout có đường phụ thuộc bắc cầu đến risk thông qua payment. Nhưng nếu chỉ nhìn thấy cạnh `A → B` trong một nhóm trace và `B → C` trong một nhóm trace khác, không thể khẳng định đã có request nào thực sự đi theo chuỗi `A → B → C`.

### Caller và callee

| Khái niệm | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Caller / upstream caller | Service khởi tạo lời gọi đến service khác | Nếu service này lỗi, những ai có thể bị ảnh hưởng? |
| Callee / downstream dependency | Service nhận lời gọi từ service khác | Nếu dependency này lỗi, caller nào có thể bị ảnh hưởng? |
| Direct dependency | Có cạnh gọi trực tiếp giữa hai service | Service A gọi service B trong dữ liệu đã quan sát? |
| Transitive dependency | Có đường đi qua một hoặc nhiều service trung gian | A có thể phụ thuộc gián tiếp vào C qua B? |
| Shared dependency | Nhiều service cùng gọi một dependency | Một sự cố tại thành phần chung có thể ảnh hưởng bao nhiêu nhánh? |

Hướng cạnh rất quan trọng. Khi `checkout-service → payment-service`, payment là dependency của checkout; checkout là caller của payment. Khi payment gặp lỗi, cần lần ngược cạnh để tìm caller bị ảnh hưởng. Khi checkout gặp lỗi, cần đi xuôi cạnh để xem dependency nào có thể là nguyên nhân.

## Các topology view trong Jaeger

### System Architecture

System Architecture là đồ thị dependency trực tiếp giữa các service. Mỗi node đại diện một service; cạnh cho biết có trace ghi nhận lời gọi giữa caller và callee trong khoảng dữ liệu được tổng hợp.

Đây là góc nhìn một hop. Ví dụ đồ thị có `A → B` và `B → C` cho biết có lời gọi A đến B và có lời gọi B đến C trong dữ liệu quan sát. Nó không chứng minh cả hai cạnh xuất hiện trong cùng một trace hoặc cùng một request. Cũng không thể kết luận A có một luồng nghiệp vụ trực tiếp đến C chỉ từ hai cạnh này.

System Architecture phù hợp để:

- Nắm nhanh các service đang giao tiếp.
- Phát hiện cạnh mới sau một lần triển khai.
- Tìm dependency dùng chung.
- So sánh topology giữa hai khoảng thời gian.
- Xác định service nào cần kiểm tra sâu hơn bằng trace cụ thể.

### Deep Dependency Graph

Deep Dependency Graph (còn gọi là Transitive Dependency Graph) thể hiện đường phụ thuộc bắc cầu qua một service được chọn làm **focal service**. Ví dụ chọn `checkout-service`, đồ thị có thể cho thấy các đường như `checkout → payment → risk` hoặc `checkout → inventory → inventory-db`.

Góc nhìn này hữu ích khi muốn biết một service phụ thuộc gián tiếp vào thành phần nào. Tuy nhiên, graph được xây dựng từ trace trong kết quả tìm kiếm và chỉ hiển thị các đường đi qua focal service. Nó không mặc định là bản đồ đầy đủ của toàn hệ thống. Nếu chọn gateway làm focal service, có thể thấy nhiều nhánh hơn; nếu chọn một service ít kết nối, đồ thị chỉ phản ánh vùng nhỏ quanh service đó.

### Chọn đúng góc nhìn

| Câu hỏi | Góc nhìn phù hợp |
|---|---|
| Service nào đang gọi service X trực tiếp? | System Architecture, sau đó xác minh bằng trace. |
| X đang gọi trực tiếp những service nào? | System Architecture. |
| X phụ thuộc gián tiếp vào database hoặc provider nào? | Deep Dependency Graph với X làm focal service. |
| Có request cụ thể nào đi theo A → B → C không? | Mở trace cụ thể và kiểm tra các span/quan hệ trong cùng trace. |
| Một cạnh có xuất hiện sau release không? | So sánh graph ở các time window trước và sau release. |

## Dữ liệu dependency graph được tạo như thế nào?

Đồ thị chỉ có thể được tạo từ dữ liệu trace mà Jaeger hoặc hệ thống phân tích dependency nhận được. Các ứng dụng cần instrument lời gọi và truyền trace context phù hợp để caller/callee có thể được liên kết.

Trong môi trường Jaeger all-in-one dùng in-memory storage, dependency graph có thể được tính trực tiếp từ các trace còn trong bộ nhớ. Với storage phân tán như Elasticsearch, OpenSearch hoặc Cassandra, quét toàn bộ trace trong database để dựng graph có thể tốn kém. Jaeger cung cấp các job phân tích dependency, chẳng hạn Spark job chạy định kỳ; dự án Jaeger Analytics có các job Flink streaming ở trạng thái thử nghiệm để tổng hợp theo các khoảng thời gian nhỏ hơn.

Vì vậy, khi trang Dependencies trống hoặc dữ liệu cũ:

- Kiểm tra Jaeger đang dùng in-memory hay distributed storage.
- Kiểm tra dependency aggregation job đã chạy và ghi kết quả vào storage hay chưa.
- Kiểm tra khoảng thời gian graph yêu cầu có nằm trong dữ liệu trace được giữ không.
- Kiểm tra sampling có loại phần lớn trace chứa cạnh đó hay không.
- Kiểm tra client/server instrumentation và service naming có nhất quán không.

Một graph trống không tự động chứng minh các service không giao tiếp. Có thể chưa có dependency data được tổng hợp, trace chưa được lấy mẫu, hoặc các span không đủ thông tin để suy ra caller/callee.

## Đọc cạnh và trọng số trong đồ thị

Một cạnh `checkout-service → payment-service` với số lượng lớn cho biết có nhiều lần gọi được ghi nhận trong cửa sổ quan sát. Trọng số phụ thuộc cách tổng hợp dữ liệu; không nên mặc định nó là số request production tuyệt đối nếu sampling, retry, batch hoặc aggregation job làm thay đổi số quan sát.

Khi xem một cạnh, nên hỏi:

1. Cạnh có xuất hiện trong khoảng thời gian bình thường không?
2. Số lượng gọi tăng hay giảm so với baseline?
3. Cạnh xuất hiện từ service version hoặc deployment nào?
4. Có operation nào cụ thể tạo ra cạnh đó?
5. Lời gọi đồng bộ hay bất đồng bộ?
6. Có retry khiến một request tạo nhiều lần gọi không?
7. Cạnh được suy ra từ client/server span, messaging span hay loại instrumentation khác?

Không so sánh trọng số giữa hai time window có độ dài khác nhau mà không chuẩn hóa. Ví dụ, 10.000 edge calls trong 24 giờ không thể so trực tiếp với 8.000 edge calls trong 1 giờ để kết luận lưu lượng đã giảm.

## Phát hiện lời gọi vòng

Lời gọi vòng (cyclic dependency) xảy ra khi có một đường gọi quay lại service đã xuất hiện trước đó. Một chuỗi ví dụ:

```text
order-service
    → payment-service
        → risk-service
            → order-service
```

Trong một request đồng bộ, vòng gọi này có thể làm tăng latency, tạo phụ thuộc khó triển khai độc lập hoặc gây đệ quy không mong muốn. Nếu các service chờ nhau qua callback hoặc retry, vòng phụ thuộc còn có thể góp phần tạo deadlock ở cấp ứng dụng hoặc làm khuếch đại tải.

### Phát hiện chu trình trong graph

Với đồ thị có hướng, có thể tìm strongly connected components (SCC). Một SCC có từ hai node trở lên cho biết các node có đường đi đến nhau theo cả hai hướng. Một self-loop `A → A` cũng là một chu trình.

Ví dụ:

```mermaid
flowchart LR
    A[order-service] --> B[payment-service]
    B --> C[risk-service]
    C --> A
    B --> D[ledger-service]
```

Trong đồ thị này, `order-service`, `payment-service` và `risk-service` nằm trong cùng một SCC. `ledger-service` chỉ là dependency đi ra từ payment; nó không nằm trong chu trình nếu không có đường quay lại SCC.

Một quy trình phát hiện:

1. Lấy danh sách node và cạnh có hướng từ dependency graph.
2. Chuẩn hóa tên service để tránh một service bị tách thành nhiều node do tên khác nhau.
3. Chạy thuật toán SCC như Tarjan hoặc Kosaraju.
4. Đánh dấu SCC có nhiều node hoặc node có self-loop.
5. Xem trọng số và thời gian xuất hiện của các cạnh trong SCC.
6. Chọn một vài trace có liên quan để xác nhận thứ tự gọi thực tế.

Graph tổng hợp có thể chứa chu trình do các cạnh xuất hiện trong những trace khác nhau. Ví dụ, trace thứ nhất có `A → B`, trace thứ hai có `B → A`; graph sẽ có chu trình A ↔ B nhưng chưa chắc có request nào đi A → B → A. Chỉ khi kiểm tra trace cụ thể và thấy đường gọi quay lại trong cùng một trace mới có bằng chứng về vòng gọi trong luồng đó.

### Phân biệt vòng gọi thật và quan hệ hai chiều hợp lệ

Hai service có thể gọi nhau theo hai chiều trong các luồng nghiệp vụ khác nhau mà không tạo vòng trong cùng request. Ví dụ:

- Service A gọi B để lấy thông tin.
- Một workflow khác bắt đầu ở B và gọi A để đồng bộ trạng thái.
- Consumer ở B phát event, consumer ở A xử lý event độc lập.

Đây là quan hệ hai chiều trong graph, nhưng không nhất thiết là vòng lặp đồng bộ. Cần phân loại theo trace, operation, messaging semantics và thời gian. Nếu hai service gọi đồng bộ lẫn nhau trong cùng request path, rủi ro coupling và latency cao hơn.

### Kiểm tra vòng gọi trong trace cụ thể

Khi mở trace, kiểm tra:

- Các span có cùng `trace_id` và quan hệ parent-child hoặc links liên quan.
- `service.name` của từng span theo thứ tự thực hiện.
- `span.kind` để phân biệt client, server, producer và consumer span.
- Tên operation, endpoint và remote service attributes.
- Có chuỗi quay lại service đã xuất hiện trước đó hay không.
- Vòng gọi có nằm trên critical path hay chỉ là một nhánh bất đồng bộ.

Không chỉ dựa vào tên span để kết luận. Một service có thể gọi một operation nội bộ khác của chính nó; self-call này có thể là HTTP loopback, callback hoặc cách triển khai hợp lệ. Hãy kiểm tra endpoint và mục đích nghiệp vụ.

## Phát hiện dependency bất ngờ

Dependency bất ngờ là một cạnh hoặc loại giao tiếp không phù hợp với kiến trúc, quyền truy cập hoặc hành vi đã được phê duyệt. Ví dụ:

- Một service nghiệp vụ bắt đầu gọi trực tiếp database của service khác.
- Một service public-facing gọi thẳng một provider nội bộ thay vì qua service quản lý tích hợp.
- Một service mới xuất hiện trong graph sau release nhưng không có trong sơ đồ kiến trúc.
- Một workload bắt đầu gọi metadata service, endpoint quản trị hoặc hệ thống bên ngoài không mong đợi.
- Một service có thêm đường gọi vòng qua một service cũ, làm tăng coupling.
- Một service gửi traffic đến host/namespace khác sau khi cấu hình DNS hoặc service discovery thay đổi.

### So sánh topology theo thời gian

Để phát hiện cạnh mới, tạo baseline từ một khoảng thời gian bình thường rồi so sánh với cửa sổ sau thay đổi.

| Dữ liệu | Câu hỏi |
|---|---|
| Node mới | Có service mới hoặc tên service lạ xuất hiện không? |
| Edge mới | Có caller/callee pair chưa từng thấy không? |
| Edge mất | Dependency cũ đã ngừng được gọi hay telemetry bị thiếu? |
| Weight tăng đột biến | Có fan-out, retry storm hoặc traffic shift không? |
| Operation mới | Có endpoint hoặc RPC mới đang tạo dependency không? |
| Environment/version | Cạnh mới chỉ xuất hiện ở một phiên bản, namespace hoặc region? |

Không nên tự động coi mọi cạnh mới là sự cố. Một release có thể chủ đích thêm service hoặc tách một dependency. Cần đối chiếu deployment/change record, owner service và trace cụ thể trước khi mở incident.

### Xác minh bằng span attributes

Đồ thị ở cấp service có thể không đủ chi tiết để biết operation nào tạo ra cạnh. Mở trace và kiểm tra các semantic attributes phù hợp, ví dụ:

- `service.name` để xác định service phát span.
- `span.kind` để phân biệt client/server và producer/consumer.
- `server.address` hoặc `server.port` khi instrumentation cung cấp.
- `peer.service` trong các hệ thống còn sử dụng thuộc tính tương thích cũ.
- `rpc.system`, `rpc.service`, `rpc.method` cho RPC.
- `http.request.method`, `http.route`, `url.full` hoặc các HTTP attributes theo phiên bản semantic conventions.
- `db.system`, `db.namespace`, `db.operation.name` cho database.
- Messaging destination/system attributes cho broker và queue.

Tên attribute phụ thuộc instrumentation và semantic convention version. Không giả định tất cả đều có mặt; hãy xem raw span data và dùng những trường thực sự được phát ra.

## Đánh giá phạm vi ảnh hưởng (blast radius)

Blast radius là phạm vi hệ thống có thể bị ảnh hưởng khi một node hoặc dependency gặp lỗi, quá tải hoặc thay đổi hành vi. Có thể bắt đầu từ service đang gặp sự cố và lần theo hai hướng.

### Đi ngược để tìm caller bị ảnh hưởng

Nếu `payment-service` bị lỗi, tìm tất cả caller trực tiếp và gián tiếp có đường đi đến payment:

```mermaid
flowchart RL
    storefront[storefront] --> checkout[checkout-service]
    mobile[mobile-api] --> checkout
    checkout --> payment[payment-service]
    subscription[subscription-service] --> payment
    payment --> provider[payment-provider]
```

Các service `checkout-service` và `subscription-service` gọi trực tiếp payment. `storefront` và `mobile-api` có thể bị ảnh hưởng gián tiếp thông qua checkout. Đây là phạm vi phụ thuộc tiềm năng; mức độ ảnh hưởng thực tế còn phụ thuộc endpoint, timeout, fallback, cache, circuit breaker và tỷ lệ request đi qua đường đó.

### Đi xuôi để tìm nguyên nhân downstream

Nếu `checkout-service` chậm, đi xuôi từ checkout để xem các dependency:

```mermaid
flowchart LR
    checkout[checkout-service] --> inventory[inventory-service]
    checkout --> payment[payment-service]
    inventory --> invdb[inventory-db]
    payment --> risk[risk-service]
    payment --> provider[payment-provider]
```

Các dependency này là ứng viên điều tra. Cần mở trace chậm để xác định nhánh nào thực sự nằm trên critical path, thay vì cho rằng mọi dependency đều gây ra sự cố.

### Phân biệt blast radius tiềm năng và ảnh hưởng thực tế

| Mức đánh giá | Bằng chứng | Cách diễn giải |
|---|---|---|
| Tiềm năng | Có đường đi trong dependency graph | Có thể bị ảnh hưởng nếu request sử dụng đường đó. |
| Đã quan sát | Trace trong incident window có span liên quan | Có request thực tế đi qua dependency đó. |
| Ảnh hưởng người dùng | Error/latency metric, SLO và request volume | Có bằng chứng người dùng hoặc workflow bị ảnh hưởng. |
| Phạm vi lan rộng | Nhiều caller, region, endpoint hoặc tenant cùng bị ảnh hưởng | Incident có tác động diện rộng. |

Không thể ước lượng blast radius chỉ bằng số node trong graph. Một dependency có ít caller nhưng phục vụ luồng thanh toán quan trọng có thể có mức độ nghiêm trọng cao hơn một service được nhiều caller dùng cho chức năng tùy chọn.

## Ưu tiên dependency theo mức độ rủi ro

Khi có nhiều dependency cần điều tra, hãy kết hợp topology với traffic và criticality.

| Yếu tố | Câu hỏi | Tín hiệu ưu tiên cao |
|---|---|---|
| Fan-in | Có bao nhiêu caller phụ thuộc vào service này? | Nhiều service quan trọng cùng gọi một node. |
| Fan-out | Một service gọi bao nhiêu dependency? | Nhiều dependency đồng bộ trên một request path. |
| Traffic | Lưu lượng qua cạnh là bao nhiêu? | Edge volume tăng mạnh hoặc chiếm phần lớn request. |
| Latency | Dependency chiếm bao nhiêu thời gian? | Span nằm trên critical path và duration tăng. |
| Error rate | Có bao nhiêu lời gọi lỗi? | Error span hoặc retry tăng cùng thời điểm. |
| Criticality | Chức năng nào phụ thuộc vào service? | Thanh toán, xác thực, dữ liệu cốt lõi hoặc luồng bắt buộc. |
| Isolation | Có timeout, circuit breaker, queue hoặc fallback không? | Thiếu giới hạn khiến lỗi lan sang caller. |
| Ownership | Có owner và runbook rõ ràng không? | Dependency không có owner hoặc chưa được phê duyệt. |

Một dependency có fan-in cao là ứng viên có blast radius lớn. Một service có fan-out cao có nhiều điểm có thể gây latency hoặc lỗi. Tuy nhiên, các chỉ số này chỉ hỗ trợ xếp hạng; phải kết hợp với SLO, trace cụ thể và mức quan trọng nghiệp vụ.

## Quy trình điều tra lời gọi vòng hoặc dependency mới

1. **Xác định cửa sổ sự cố:** ghi nhận thời điểm bắt đầu, kết thúc, môi trường, region và phiên bản triển khai.
2. **Mở System Architecture:** tìm node/edge mới, cạnh hai chiều, node có fan-in/fan-out lớn.
3. **So sánh baseline:** xác định cạnh có xuất hiện trước thay đổi hay chỉ sau release.
4. **Chọn trace đại diện:** tìm các trace chứa caller/callee pair nghi vấn.
5. **Xác minh trong cùng trace:** kiểm tra span sequence, `trace_id`, `span_id`, `parent_span_id`, links và operation.
6. **Phân loại giao tiếp:** đồng bộ HTTP/RPC, messaging, callback, retry hay batch.
7. **Đánh giá critical path:** xác định cạnh có làm tăng latency hoặc lỗi của request hay không.
8. **Đi ngược và xuôi graph:** lập danh sách caller bị ảnh hưởng và dependency có thể là nguyên nhân.
9. **Đối chiếu tín hiệu khác:** logs, metrics, deployment events, service mesh telemetry và network policy.
10. **Ghi kết luận:** tách bằng chứng quan sát được khỏi giả thuyết; nêu owner, trace ID, time window và hành động tiếp theo.

## Ví dụ: phát hiện dependency mới sau release

Trước release, `checkout-service` chỉ gọi `inventory-service` và `payment-service`. Sau release, graph xuất hiện cạnh `checkout-service → customer-profile-db`.

Quy trình điều tra:

1. Kiểm tra release diff và cấu hình datasource.
2. Tìm trace của `checkout-service` trong time window sau release.
3. Mở span client/database và xem `db.system`, namespace, operation hoặc endpoint thực tế.
4. Xác định dependency mới do code gọi trực tiếp database, thư viện mới hoặc instrumentation gắn sai service name.
5. Kiểm tra đây có phải thiết kế được phê duyệt hay vi phạm ownership boundary.
6. Đánh giá quyền truy cập, connection pool, latency và tác động khi database gặp sự cố.
7. Nếu không chủ đích, rollback hoặc sửa luồng truy cập qua service sở hữu dữ liệu; sau đó theo dõi graph để xác nhận cạnh không còn xuất hiện.

Đồ thị giúp phát hiện dấu hiệu; trace và code xác định operation tạo cạnh. Không nên thay đổi kiến trúc chỉ vì graph có một cạnh lạ mà chưa xác minh nguồn phát.

## Ví dụ: đánh giá blast radius khi payment-provider chậm

Giả sử graph cho thấy `payment-service → payment-provider`, còn `checkout-service` và `subscription-service` cùng gọi payment-service.

Đánh giá theo hai hướng:

- **Downstream cause:** mở trace chậm của payment-service, kiểm tra client span tới provider, retry, timeout và network span nếu có.
- **Upstream impact:** tìm trace của checkout và subscription trong cùng time window để xem request nào chờ payment và endpoint nào có error/latency tăng.
- **Isolation:** kiểm tra circuit breaker, timeout budget và fallback của payment-service. Nếu provider chậm nhưng payment giữ connection lâu, các caller có thể cạn thread/connection pool.
- **Business impact:** đối chiếu tỷ lệ checkout/payment success, subscription renewal và SLO. Không phải mọi request đều cần provider; cache hoặc luồng không thanh toán có thể vẫn hoạt động.

Kết luận incident nên nêu rõ: dependency nào chậm, span nào chứng minh, caller nào bị ảnh hưởng và tỷ lệ request thực tế. Graph chỉ cung cấp bản đồ quan hệ, không tự chứng minh toàn bộ caller đều đang lỗi.

## Giới hạn và sai lệch khi đọc dependency graph

| Giới hạn | Tác động | Cách giảm sai lệch |
|---|---|---|
| Sampling | Cạnh ít phổ biến có thể không xuất hiện | Kiểm tra sampling policy và so sánh với service mesh/metrics. |
| Instrumentation thiếu | Không có client/server span để suy ra cạnh | Bổ sung instrumentation và context propagation. |
| Tên service không nhất quán | Một service bị tách thành nhiều node hoặc gộp nhầm | Chuẩn hóa resource `service.name` và deployment metadata. |
| Graph tổng hợp nhiều trace | Chu trình có thể ghép từ các luồng độc lập | Xác minh từng cạnh trong cùng trace. |
| Time window quá rộng | Che mất dependency mới hoặc dependency đã biến mất | Chọn cửa sổ quanh release/incident và so sánh nhiều khoảng. |
| Distributed storage thiếu dependency job | Graph trống hoặc cũ | Chạy/giám sát aggregation job và xác nhận dữ liệu đã ghi. |
| Async/messaging | Quan hệ không luôn là một chuỗi parent-child trực tiếp | Kiểm tra producer/consumer context và span links. |
| Retry | Một request có thể tạo nhiều cạnh/lần gọi | Phân biệt request, attempt và retry span. |
| External dependency | Node có thể hiển thị host/peer thay vì service nội bộ | Chuẩn hóa tên peer và đối chiếu DNS/endpoint. |

Đặc biệt, một trace theo OpenTelemetry có thể là directed acyclic graph (DAG) do span links, không chỉ là cây parent-child. Không nên ép mọi quan hệ bất đồng bộ thành một cây đơn giản. Khi điều tra workflow fan-in/fan-out, kiểm tra links và messaging context để hiểu các nhánh được nối với nhau như thế nào.

## Lấy dependency data qua API và tự động hóa

Jaeger có endpoint HTTP nội bộ `/api/dependencies` nhận `endTs` (epoch milliseconds) và `lookback` (milliseconds), trả về các cạnh `(caller, callee, count)`. Endpoint này được đánh dấu **internal** và có thể thay đổi; phù hợp để hiểu cách UI hoạt động hoặc điều tra thủ công theo phiên bản, nhưng không nên dùng làm hợp đồng tích hợp lâu dài cho hệ thống bên ngoài.

Với tích hợp chương trình, ưu tiên API ổn định được Jaeger tài liệu hóa, đặc biệt gRPC `jaeger.api_v3.QueryService` và các schema tương ứng của phiên bản đang chạy. Khi triển khai custom storage qua Remote Storage API, backend cần cung cấp `DependencyReader` để Jaeger đọc dependency graph từ storage.

Khi tự xây dựng pipeline phát hiện dependency bất ngờ, nên lưu snapshot theo thời gian cùng metadata:

- Time window và môi trường.
- Caller/callee edge và trọng số.
- Phiên bản ứng dụng hoặc deployment liên quan.
- Nguồn dữ liệu và sampling rate nếu biết.
- Owner của service và trạng thái phê duyệt dependency.

Có thể so sánh snapshot để tạo cảnh báo khi có cạnh mới, cạnh biến mất hoặc trọng số vượt baseline. Cảnh báo nên kèm trace mẫu hoặc liên kết đến Jaeger UI để người vận hành xác minh, tránh tự động tạo incident từ một cạnh đơn lẻ chưa được xác nhận.

## Checklist đánh giá dependency và blast radius

- [ ] Đã xác định đúng time window và môi trường của graph.
- [ ] Đã hiểu hướng caller → callee của mỗi cạnh.
- [ ] Đã phân biệt System Architecture một hop với Deep Dependency Graph bắc cầu.
- [ ] Đã kiểm tra dependency aggregation data có sẵn và đủ mới.
- [ ] Đã so sánh node/edge với baseline trước release hoặc incident.
- [ ] Đã tìm SCC/self-loop để phát hiện chu trình ứng viên.
- [ ] Đã xác minh vòng gọi trong trace cụ thể, không chỉ dựa vào graph tổng hợp.
- [ ] Đã kiểm tra operation, span kind, attributes và links của cạnh nghi vấn.
- [ ] Đã phân biệt dependency trực tiếp với dependency bắc cầu.
- [ ] Đã đi ngược graph để tìm caller có thể bị ảnh hưởng.
- [ ] Đã đi xuôi graph để tìm dependency có thể gây lỗi.
- [ ] Đã đối chiếu critical path, error rate, latency và SLO.
- [ ] Đã xem xét sampling, instrumentation, retry và async propagation.
- [ ] Đã ghi lại trace mẫu, owner, bằng chứng và giả thuyết riêng biệt.

## Ghi nhớ

Dependency graph biểu diễn quan hệ caller → callee được suy ra từ trace. System Architecture cho thấy cạnh trực tiếp; Deep Dependency Graph cho thấy các đường phụ thuộc bắc cầu quanh một focal service. Chu trình trong graph tổng hợp là tín hiệu cần điều tra, nhưng chỉ trace cụ thể mới xác nhận một request thực sự đi qua vòng gọi đó.

Để đánh giá blast radius, đi ngược cạnh để tìm caller bị ảnh hưởng và đi xuôi cạnh để tìm dependency có thể là nguyên nhân. Kết hợp topology với trace, critical path, logs, metrics, deployment history và SLO. Luôn lưu ý sampling, instrumentation thiếu, time window và dependency aggregation có thể làm graph không đầy đủ hoặc cũ.

## Tài liệu tham khảo

- [Jaeger v2.23 – Features: Topology Graphs](https://www.jaegertracing.io/docs/2.23/features/): System Architecture và Deep Dependency Graph, giới hạn của đồ thị một hop và đồ thị bắc cầu.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): service dependency graph, endpoint nội bộ `/api/dependencies` và Remote Storage API.
- [Jaeger v2.23 – Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/): nguyên nhân trang Dependencies trống và cách tạo dependency data cho distributed storage.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): service maps và aggregation job trong môi trường production.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, parent-child và links trong directed acyclic graph.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): thuộc tính chuẩn để nhận diện HTTP, RPC, database và messaging dependency.
