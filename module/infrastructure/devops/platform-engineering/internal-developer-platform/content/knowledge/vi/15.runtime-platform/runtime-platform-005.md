# Thiết lập khám phá dịch vụ, tên miền và điểm truy cập

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một dịch vụ đã chạy, các thành phần khác cần biết cách tìm và kết nối tới dịch vụ đó. Service discovery cung cấp cơ chế xác định vị trí và điểm truy cập của dịch vụ theo một định danh ổn định, trong khi DNS, service registry, ingress và gateway giúp chuyển định danh đó thành đường kết nối phù hợp.

Một dịch vụ không nên được truy cập bằng địa chỉ IP hoặc tên pod cố định. Những địa chỉ này có thể thay đổi khi workload được tạo lại, scale, chuyển node hoặc triển khai sang môi trường khác. Thay vào đó, người dùng và hệ thống gọi dịch vụ qua tên logic hoặc endpoint đã được công bố. Nền tảng chịu trách nhiệm cập nhật ánh xạ từ tên đó tới những instance đang hoạt động, áp dụng chính sách mạng và bảo mật, rồi định tuyến lưu lượng tới đích phù hợp.

Thiết kế khám phá dịch vụ trong IDP cần kết hợp định danh, đăng ký, phân giải tên, công bố endpoint, định tuyến, health, bảo mật và vòng đời. Khi các yếu tố này được chuẩn hóa, nhóm phát triển có thể tìm thấy dịch vụ và sử dụng đúng điểm truy cập mà không phải tự quản lý IP, DNS record hay cấu hình gateway cho từng lần triển khai.

## 1. Service discovery giải quyết vấn đề gì?

Trong môi trường hiện đại, một ứng dụng thường gồm nhiều dịch vụ độc lập. API có thể gọi worker, worker truy cập database, frontend gọi backend qua gateway và các dịch vụ nội bộ trao đổi với nhau qua mạng riêng. Các thành phần có thể được triển khai trên nhiều node, cluster, vùng cloud hoặc môi trường khác nhau.

Vị trí thực tế của một workload thường xuyên thay đổi:

- Pod hoặc container được tạo lại và nhận địa chỉ IP mới.
- Autoscaler tăng hoặc giảm số instance.
- Deployment chuyển sang node hoặc availability zone khác.
- Một phiên bản mới được rollout song song với phiên bản cũ.
- Dịch vụ được chuyển sang cluster hoặc tài khoản cloud khác.
- Endpoint bị rút khỏi lưu lượng khi health check thất bại.

Nếu client giữ IP cố định hoặc tự quản lý danh sách instance, mỗi thay đổi có thể yêu cầu cập nhật cấu hình và phát hành lại ứng dụng. Cách làm này dễ tạo endpoint lỗi thời, kết nối thất bại và phụ thuộc chặt giữa các nhóm.

Service discovery tách định danh logic khỏi vị trí vật lý. Client biết tên dịch vụ hoặc endpoint ổn định; nền tảng phân giải tên và định tuyến tới instance hợp lệ tại thời điểm kết nối.

Các mục tiêu chính:

- Tìm đúng dịch vụ theo tên hoặc định danh ổn định.
- Phân giải dịch vụ thành endpoint có thể kết nối.
- Tự động cập nhật khi instance được thêm, loại bỏ hoặc thay đổi.
- Chỉ đưa instance đủ điều kiện phục vụ vào lưu lượng.
- Phân biệt điểm truy cập nội bộ và điểm truy cập bên ngoài.
- Áp dụng TLS, xác thực, phân quyền và chính sách mạng.
- Hỗ trợ nhiều môi trường, cluster và vùng triển khai.
- Thu hồi endpoint khi dịch vụ ngừng hoạt động.
- Cung cấp thông tin đủ rõ để người dùng và đội vận hành chẩn đoán.

## 2. Phân biệt service catalog, service registry và service discovery

Ba khái niệm này liên quan nhưng có mục đích khác nhau.

- **Service catalog** mô tả dịch vụ ở góc nhìn sản phẩm và quản trị: tên, mô tả, owner, repository, tài liệu, lifecycle, phụ thuộc và môi trường.
- **Service registry** lưu hoặc cung cấp dữ liệu đăng ký phục vụ phân giải và định tuyến: service identity, instance, địa chỉ, port, protocol, health và metadata runtime.
- **Service discovery** là cơ chế để client hoặc thành phần nền tảng tìm endpoint của dịch vụ dựa trên định danh.

| Thành phần | Câu hỏi chính | Ví dụ dữ liệu |
|---|---|---|
| Service catalog | Dịch vụ là gì, ai sở hữu và tài liệu ở đâu? | `orders-api`, owner `team-commerce`, repository, runbook |
| Service registry | Những instance nào đang được đăng ký? | IP, port, protocol, health, zone, version |
| Discovery interface | Client tìm endpoint bằng cách nào? | DNS lookup, API query, Kubernetes Service |
| Gateway/Ingress | Lưu lượng đi vào dịch vụ qua điểm truy cập nào? | Hostname, route, TLS policy, backend service |

Một catalog có thể là nguồn metadata để cấu hình registry, nhưng không nên coi catalog là registry runtime. Danh sách dịch vụ trong catalog thường thay đổi chậm hơn trạng thái instance. Một dịch vụ có thể được catalog ghi nhận là active nhưng hiện không có instance ready; ngược lại, một pod tồn tại trong cluster không có nghĩa nó đã được công bố cho người dùng.

IDP nên kết nối hai lớp dữ liệu: catalog cho biết dịch vụ và owner; registry hoặc control plane cung cấp trạng thái endpoint hiện tại. Portal có thể trình bày cả hai với timestamp và nguồn dữ liệu rõ ràng.

## 3. Thiết kế định danh dịch vụ và quy tắc đặt tên

Tên dịch vụ cần ổn định, dễ đọc và tránh trùng trong phạm vi quản lý. Một định danh tốt giúp catalog, DNS, policy, telemetry và công cụ triển khai cùng tham chiếu một đối tượng.

Nên phân biệt:

- **Service ID:** định danh ổn định trong catalog, không phụ thuộc hostname hoặc IP.
- **Service name:** tên thân thiện cho người dùng và client.
- **DNS name:** tên miền dùng để phân giải kết nối.
- **Instance ID:** định danh của một instance hoặc workload cụ thể.
- **Endpoint:** địa chỉ kết nối gồm hostname/IP, port, protocol và có thể cả path.
- **Environment/region scope:** phạm vi triển khai của service hoặc endpoint.

Ví dụ, service ID có thể là `orders-api`; DNS nội bộ là `orders-api.commerce.svc.cluster.local`; hostname bên ngoài là `orders.example.internal`; instance có thể là pod với UID riêng. Các tên này liên quan nhưng không nên thay thế lẫn nhau.

### Quy tắc đặt tên

Một quy ước đặt tên nên:

- Dùng ký tự và định dạng phù hợp với DNS và hệ thống tích hợp.
- Duy trì tính duy nhất trong namespace hoặc domain đã xác định.
- Tránh gắn tên với IP, node hoặc pod cụ thể.
- Hạn chế tên phụ thuộc môi trường nếu cùng service identity có thể chạy ở nhiều môi trường.
- Có quy tắc rõ cho alias, phiên bản API và hostname công khai.
- Không đưa thông tin nhạy cảm hoặc cấu trúc nội bộ không cần thiết vào tên công khai.

Có thể sử dụng tên theo service và namespace, ví dụ `orders-api.commerce`, rồi ánh xạ sang DNS name cụ thể theo môi trường. Tên DNS nội bộ có thể chứa namespace hoặc cluster domain; hostname bên ngoài nên ổn định và không tiết lộ topology không cần thiết.

### Không dùng hostname làm định danh duy nhất

Hostname có thể thay đổi khi chuyển gateway, đổi domain hoặc hợp nhất hệ thống. Service ID nên được giữ ổn định trong catalog và metadata. Khi hostname đổi, IDP cập nhật endpoint mapping và tài liệu, trong khi service identity vẫn giữ nguyên.

## 4. Chọn cơ chế discovery phù hợp

Có nhiều cơ chế khám phá dịch vụ. Lựa chọn phụ thuộc vào nền tảng runtime, phạm vi mạng, yêu cầu độ trễ và mức độ động của workload.

### DNS-based discovery

Client truy vấn DNS bằng tên dịch vụ. DNS trả về địa chỉ hoặc alias phù hợp. Đây là cách phổ biến vì hầu hết ngôn ngữ, runtime và hệ điều hành đều hỗ trợ.

Ưu điểm:

- Đơn giản với ứng dụng và công cụ hiện có.
- Tách client khỏi địa chỉ IP thay đổi.
- Có thể tận dụng caching và resolver tiêu chuẩn.
- Phù hợp cho endpoint nội bộ và bên ngoài.

Cần chú ý TTL, cache âm, thời gian propagation và hành vi resolver. Khi một instance bị loại bỏ, client có thể tiếp tục dùng địa chỉ cũ trong thời gian cache còn hiệu lực.

### Registry/API-based discovery

Client hoặc sidecar gọi registry API để lấy danh sách instance và metadata. Cách này cho phép lựa chọn instance theo version, zone, capability hoặc health.

Ưu điểm là metadata phong phú và kiểm soát chi tiết. Đổi lại, client cần tích hợp SDK/API, xử lý cache, lỗi registry và xác thực. Không nên để mỗi ứng dụng tự xây dựng một cơ chế registry riêng nếu nền tảng đã cung cấp một abstraction dùng chung.

### Platform-native discovery

Các nền tảng container thường có cơ chế discovery tích hợp. Trong Kubernetes, Service cung cấp một endpoint logic ổn định cho nhóm Pod được chọn bằng label selector; DNS trong cluster cho phép workload tìm Service theo tên. EndpointSlice phản ánh các endpoint backend và điều kiện liên quan.

Cách này phù hợp khi workload chạy trong cùng cluster hoặc mạng đã được kết nối. Khi discovery xuyên cluster hoặc xuyên cloud, cần thêm cơ chế định tuyến, gateway, service mesh hoặc registry liên miền.

### Client-side và server-side discovery

- **Client-side discovery:** client truy vấn registry và tự chọn instance. Client cần biết cách xử lý health, retry và cân bằng tải.
- **Server-side discovery:** client kết nối tới một địa chỉ ổn định như load balancer, proxy hoặc gateway; thành phần trung gian chọn backend.

Server-side discovery thường giảm độ phức tạp ở client và phù hợp khi tổ chức muốn quản lý routing tập trung. Client-side có thể hữu ích khi cần lựa chọn instance theo logic riêng, nhưng đòi hỏi thư viện và hành vi nhất quán.

| Cơ chế | Phù hợp khi | Điểm cần quản lý |
|---|---|---|
| DNS | Client cần phân giải tên đơn giản | TTL, cache, propagation |
| Registry API | Cần metadata instance phong phú | SDK, cache, auth, availability |
| Kubernetes Service | Workload chạy trong cluster | Selector, EndpointSlice, namespace |
| Load balancer/proxy | Muốn routing tập trung | Health check, capacity, failover |
| Service mesh | Cần traffic policy và telemetry giữa service | Control plane, sidecar/proxy, certificate |

## 5. Đăng ký và hủy đăng ký instance

Service registry cần phản ánh instance nào có thể nhận lưu lượng. Quá trình đăng ký có thể được thực hiện bởi runtime platform, orchestrator, service agent hoặc controller.

Khi một instance được tạo, hệ thống có thể đăng ký:

- Service identity và instance ID.
- Địa chỉ hoặc endpoint.
- Port và protocol.
- Environment, cluster, namespace và zone.
- Version hoặc release metadata.
- Health/readiness state.
- Thời điểm đăng ký và lease/TTL nếu dùng.
- Các capability hoặc tag phục vụ routing.

Khi instance dừng, bị xóa hoặc không còn khỏe, registry cần cập nhật hoặc loại bỏ instance. Nếu registry hỗ trợ lease, instance hoặc agent phải gia hạn định kỳ. Khi lease hết hạn, endpoint có thể bị xem là stale và không còn được chọn.

### Tránh đăng ký endpoint quá sớm

Một container đang chạy chưa chắc đã sẵn sàng nhận traffic. Endpoint chỉ nên được công bố khi điều kiện readiness đạt. Với ứng dụng cần warm-up, tải schema hoặc mở kết nối tới dependency, readiness check cần phản ánh khả năng phục vụ thực tế.

Liveness và readiness có mục đích khác nhau:

- **Liveness** cho biết tiến trình có còn sống và cần restart hay không.
- **Readiness** cho biết instance có thể nhận traffic hay chưa.
- **Startup probe** giúp ứng dụng có thời gian khởi động trước khi liveness/readiness được đánh giá.

Không nên dùng liveness để thay thế readiness. Một tiến trình có thể còn sống nhưng chưa kết nối được database hoặc chưa nạp cấu hình cần thiết.

### Deregistration có kiểm soát

Khi rollout hoặc scale-in, instance cần được loại khỏi traffic trước khi dừng hoàn toàn. Quá trình drain có thể gồm:

1. Đánh dấu instance không còn nhận kết nối mới.
2. Cập nhật registry hoặc endpoint controller.
3. Chờ propagation và kết nối hiện tại hoàn tất trong giới hạn.
4. Dừng workload.
5. Xác minh instance không còn được quảng bá.

Nếu xóa pod ngay lập tức trước khi endpoint và proxy cập nhật, request có thể bị gửi tới instance đã dừng. Thời gian drain và termination grace period cần phù hợp với thời gian xử lý request.

## 6. DNS và cấu trúc tên miền

DNS ánh xạ tên miền thành dữ liệu cần thiết để client tìm điểm kết nối. Trong IDP, DNS có thể phục vụ tên nội bộ cho service-to-service và hostname bên ngoài cho người dùng hoặc hệ thống đối tác.

Một mô hình tên miền có thể chia:

- **Internal domain:** dùng trong mạng nội bộ, ví dụ `orders-api.svc.internal.example`.
- **Cluster-local domain:** dùng trong phạm vi cluster, ví dụ `orders-api.commerce.svc.cluster.local`.
- **Private zone:** chỉ phân giải trong VPC, mạng riêng hoặc môi trường được liên kết.
- **Public domain:** phân giải qua DNS công cộng, ví dụ `orders.example.com`.

Không nên mặc định mọi service đều cần public hostname. Nhiều API chỉ phục vụ nội bộ và nên dùng private DNS hoặc service discovery trong cluster. Việc công bố ra Internet cần đánh giá mục đích, dữ liệu, xác thực, TLS, rate limit và chính sách truy cập.

### Các bản ghi DNS thường gặp

| Record | Mục đích | Ví dụ sử dụng |
|---|---|---|
| A | Ánh xạ hostname tới IPv4 | Hostname tới địa chỉ load balancer |
| AAAA | Ánh xạ hostname tới IPv6 | Endpoint hỗ trợ IPv6 |
| CNAME | Alias tới hostname khác | Tên dịch vụ trỏ tới gateway hostname |
| SRV | Công bố hostname và port của dịch vụ | Discovery dịch vụ cần port/protocol |
| TXT | Lưu metadata hoặc bằng chứng xác minh | Domain ownership, một số cấu hình xác minh |

DNS record cần được quản lý bởi hệ thống có thẩm quyền. Không nên để mỗi nhóm tự tạo record trùng hoặc tự ý thay đổi hostname production mà không có quy trình review. IDP có thể cung cấp self-service request để tạo hostname theo policy, kiểm tra trùng và liên kết record với service owner.

### TTL và cache

TTL quy định thời gian resolver có thể cache record. TTL dài giảm truy vấn DNS nhưng làm thay đổi endpoint mất nhiều thời gian để lan tới client. TTL ngắn giúp thay đổi nhanh hơn nhưng có thể tăng tải resolver và không đảm bảo mọi client tuân thủ chính xác thời gian đó.

Khi thiết kế TTL cần xét:

- Tần suất thay đổi endpoint.
- Hành vi caching của client/runtime.
- DNS provider và thời gian propagation.
- Mục tiêu failover.
- Tải truy vấn và độ tin cậy resolver.

DNS không phải cơ chế chuyển traffic tức thời trong mọi trường hợp. Một số client cache kết quả lâu hơn TTL hoặc giữ kết nối TCP hiện tại. Với yêu cầu chuyển traffic nhanh, có thể cần load balancer, proxy hoặc service mesh phối hợp với DNS.

## 7. Công bố endpoint nội bộ và bên ngoài

Endpoint là địa chỉ và giao thức mà client dùng để kết nối. Một dịch vụ có thể có nhiều endpoint theo mục đích và phạm vi truy cập.

Ví dụ:

- Internal API endpoint phục vụ service-to-service.
- Public API endpoint phục vụ client bên ngoài.
- Management endpoint chỉ dành cho health, metrics hoặc thao tác quản trị.
- gRPC endpoint cho giao tiếp nội bộ.
- WebSocket endpoint cho kết nối hai chiều.
- Callback endpoint để nhận sự kiện từ hệ thống khác.

Không nên dùng chung một endpoint cho mọi loại traffic nếu chính sách, xác thực hoặc mức độ tin cậy khác nhau. Có thể tách hostname, listener, route hoặc network policy theo mục đích.

Service catalog nên hiển thị endpoint cùng metadata:

| Trường | Ý nghĩa |
|---|---|
| URL/hostname | Điểm truy cập |
| Protocol | HTTP, HTTPS, gRPC, TCP... |
| Scope | Internal, private, partner hoặc public |
| Environment | Development, staging, production |
| Authentication | Cơ chế xác thực được yêu cầu |
| TLS | Chứng chỉ và chính sách mã hóa |
| Owner | Nhóm chịu trách nhiệm |
| Lifecycle | Active, deprecated hoặc retired |
| Documentation | API reference và hướng dẫn truy cập |

Endpoint hiển thị trong catalog không tự cấp quyền. Client vẫn phải xác thực và được ủy quyền tại gateway hoặc service đích.

## 8. Ingress, gateway và load balancing

Với traffic đi từ bên ngoài vào cluster hoặc mạng dịch vụ, ingress controller hoặc API gateway thường cung cấp điểm vào ổn định. Thành phần này nhận request theo hostname/path/protocol, áp dụng TLS và routing tới backend.

**Ingress** thường tập trung vào công bố HTTP/HTTPS route vào cluster. **API gateway** có thể cung cấp thêm xác thực, rate limiting, quota, transformation, API version routing và analytics. **Load balancer** phân phối kết nối hoặc request tới các backend theo thuật toán và health state.

Một luồng truy cập điển hình:

~~~mermaid
flowchart LR
    C[Client] --> DNS[DNS Resolver]
    DNS --> LB[Load Balancer]
    LB --> GW[Ingress or API Gateway]
    GW --> POL[Auth, TLS and Policy]
    POL --> SVC[Service Endpoint]
    SVC --> POD1[Ready Instance A]
    SVC --> POD2[Ready Instance B]
~~~

Các quyết định cần xác định:

- Hostname nào được công bố và ai sở hữu domain?
- TLS kết thúc ở load balancer, gateway hay workload?
- Gateway có xác thực token hoặc mTLS không?
- Route được chọn theo host, path, header hay version?
- Backend nào được đưa vào pool và health check ra sao?
- Có rate limit, quota và giới hạn payload không?
- Lỗi backend được retry hoặc failover theo điều kiện nào?
- Log và trace được liên kết với request ID ra sao?

Không nên retry mọi request một cách tự động. Retry một request ghi dữ liệu có thể tạo tác động trùng nếu API không idempotent. Gateway cần có timeout, retry policy, circuit breaker và giới hạn kết nối phù hợp với hành vi dịch vụ.

## 9. Định tuyến và cân bằng tải tới instance

Sau khi endpoint logic được phân giải, traffic cần được chuyển tới instance phù hợp. Một số thuật toán phổ biến:

- **Round robin:** phân phối lần lượt giữa các backend đủ điều kiện.
- **Least connections:** ưu tiên backend có ít kết nối đang hoạt động.
- **Weighted routing:** phân phối theo trọng số hoặc năng lực.
- **Locality-aware routing:** ưu tiên instance cùng zone hoặc vùng để giảm độ trễ.
- **Consistent hashing:** giữ tính ổn định của ánh xạ theo key trong một số workload.
- **Canary/weighted version routing:** chỉ chuyển một phần traffic sang phiên bản mới.

Thuật toán cần xét loại traffic. Một request HTTP ngắn và một kết nối WebSocket dài có đặc điểm khác nhau. Round robin có thể không cân bằng tải tốt nếu thời gian xử lý request khác biệt lớn. Session affinity có thể cần cho một số ứng dụng, nhưng cũng làm giảm khả năng phân phối linh hoạt và failover.

### Health check và loại bỏ backend lỗi

Load balancer hoặc proxy cần kiểm tra backend. Health check quá đơn giản có thể đánh dấu instance khỏe dù dependency quan trọng không hoạt động. Health check quá sâu có thể khiến một sự cố database tạm thời làm toàn bộ instance bị loại, tạo hiệu ứng dây chuyền.

Nên xác định rõ:

- Readiness để quyết định instance có nhận traffic không.
- Liveness để quyết định tiến trình có cần restart không.
- Startup để cho phép ứng dụng khởi động lâu hơn.
- Synthetic check để kiểm tra hành trình người dùng từ góc nhìn bên ngoài.
- Dependency health để hiển thị trạng thái phụ thuộc mà không nhất thiết loại instance ngay lập tức.

Khi tất cả backend đều unhealthy, gateway cần trả lỗi rõ ràng và phát tín hiệu quan sát. Không nên định tuyến tới backend không đủ điều kiện chỉ để tránh trả lỗi.

## 10. Bảo mật tên miền và điểm truy cập

Service discovery có thể làm lộ thông tin về cấu trúc hệ thống nếu tên miền và registry được công bố rộng. Cần kiểm soát ai có thể khám phá dịch vụ, truy cập endpoint và thay đổi record.

Các lớp bảo vệ quan trọng:

- **Network segmentation:** giới hạn nguồn có thể kết nối tới endpoint theo môi trường và workload identity.
- **Authentication:** xác minh client hoặc workload trước khi xử lý request.
- **Authorization:** kiểm tra client có quyền gọi API hoặc thao tác trên resource không.
- **TLS:** mã hóa traffic và xác minh danh tính server.
- **mTLS:** xác thực cả client và server trong giao tiếp service-to-service khi phù hợp.
- **DNS access control:** giới hạn ai có thể truy vấn hoặc thay đổi private zone theo chính sách.
- **Gateway policy:** áp dụng rate limit, quota, allowlist hoặc kiểm tra token.
- **Audit:** ghi nhận thay đổi DNS, route, certificate và registry.
- **Secret management:** lưu private key và credential trong secret manager, không nhúng vào template hoặc catalog.

Tên nội bộ không nên được công bố ra public DNS nếu không có lý do. Dù hostname không chứa dữ liệu bí mật, nó có thể tiết lộ tên dịch vụ, môi trường hoặc cấu trúc tổ chức. Private DNS và quyền truy vấn giúp giảm bề mặt thông tin.

### TLS và vòng đời chứng chỉ

Endpoint HTTPS cần chứng chỉ hợp lệ cho hostname. IDP có thể tích hợp với certificate manager để cấp, gia hạn và thu hồi chứng chỉ. Cần theo dõi:

- Subject/SAN khớp hostname.
- Chain tin cậy và thời hạn chứng chỉ.
- Private key được lưu an toàn.
- Gia hạn trước khi hết hạn.
- Cập nhật certificate vào gateway hoặc workload.
- Xử lý rotation mà không gây gián đoạn.
- Thu hồi chứng chỉ khi endpoint hoặc service retired.

Với mTLS, cả client và server cần certificate identity phù hợp. Việc rotation phải có chiến lược chuyển tiếp để các bên không đồng loạt mất khả năng kết nối.

## 11. Tách discovery theo môi trường và phạm vi mạng

Một dịch vụ có thể tồn tại ở development, staging và production. Tên và endpoint cần tránh khiến client vô tình kết nối sai môi trường.

Có thể dùng domain hoặc namespace riêng:

- `orders-api.dev.svc.internal.example`
- `orders-api.staging.svc.internal.example`
- `orders-api.prod.svc.internal.example`

Trong Kubernetes, service DNS thường có dạng `<service>.<namespace>.svc.<cluster-domain>`. Tên đầy đủ giúp phân biệt namespace; tên ngắn có thể được phân giải nhờ search domain của pod nhưng dễ gây nhầm khi có nhiều namespace.

Với nhiều cluster, tên có thể bổ sung cluster hoặc region scope, hoặc dùng một registry/gateway liên miền. Không nên giả định tên service giống nhau ở hai cluster có thể được phân giải về cùng endpoint nếu không có chính sách rõ ràng.

Các nguyên tắc:

- Tách private zone hoặc namespace theo môi trường khi cần.
- Không cho endpoint production trỏ tới workload development.
- Xác định cách truy cập cross-cluster và cross-region.
- Dùng identity và policy riêng cho từng môi trường.
- Hiển thị environment trong catalog và endpoint metadata.
- Kiểm thử DNS resolution từ đúng network context của client.

## 12. Khám phá dịch vụ giữa nhiều cluster và vùng

Khi tổ chức có nhiều cluster hoặc vùng cloud, service discovery phức tạp hơn vì DNS nội bộ của một cluster không tự động cung cấp thông tin cho cluster khác.

Có thể lựa chọn:

- **Central registry:** các cluster đăng ký service và instance vào một registry chung.
- **Federated DNS:** liên kết các DNS zone hoặc domain theo quy tắc.
- **Gateway-based connectivity:** mỗi cluster công bố endpoint qua gateway có kiểm soát.
- **Service mesh multi-cluster:** chia sẻ service identity, policy và traffic routing giữa các cluster.
- **Private network connectivity:** kết nối VPC/VNet, peering hoặc transit network rồi dùng private DNS.

Lựa chọn phụ thuộc yêu cầu latency, failure domain, security boundary và mức độ tự chủ của từng cluster. Một registry trung tâm có thể giúp discovery thống nhất nhưng tạo phụ thuộc vào control plane. Federation giúp phân tán trách nhiệm nhưng cần giải quyết xung đột tên và nhất quán metadata.

### Ưu tiên locality và kiểm soát failover

Nếu service có instance ở nhiều region, routing cần xem xét độ trễ, chi phí và yêu cầu dữ liệu. Ưu tiên instance gần client có thể giảm latency nhưng không phù hợp nếu dữ liệu phải ở một vùng cụ thể. Failover sang region khác cần kiểm tra capacity, data replication và policy.

Không nên quảng bá mọi endpoint toàn cầu cho mọi client. Có thể dùng regional endpoint hoặc gateway để giữ traffic trong phạm vi phù hợp, rồi chuyển vùng khi có điều kiện failover rõ ràng.

## 13. Quản lý phiên bản API và routing

Một service có thể phục vụ nhiều phiên bản API trong giai đoạn chuyển đổi. Discovery và gateway cần cung cấp cách định tuyến rõ ràng, tránh hostname hoặc path mơ hồ.

Một số cách:

- Version trong path, ví dụ `/v1/orders` và `/v2/orders`.
- Version trong hostname, ví dụ `v2.orders.example.internal`.
- Version qua header hoặc media type.
- Weighted routing giữa hai backend trong rollout/canary.

Không nên gắn mọi phiên bản API vào một DNS record nếu client không có cách xác định phiên bản. DNS thường phân giải tên tới endpoint; lựa chọn phiên bản API thường thuộc gateway hoặc ứng dụng.

Khi phiên bản cũ bị deprecate, catalog và API reference cần công bố thời hạn, phiên bản thay thế và hướng dẫn migration. Endpoint cũ chỉ nên được gỡ khi đã xác định consumer, thời hạn hỗ trợ và quy trình thông báo.

## 14. Quản lý vòng đời hostname và endpoint

Hostname và endpoint cũng có vòng đời. Một dịch vụ có thể được tạo, đổi owner, chuyển môi trường, đổi gateway hoặc ngừng hoạt động. Nếu DNS record và route không được cập nhật, chúng có thể trỏ tới tài nguyên đã xóa hoặc giữ lại quyền truy cập không cần thiết.

Một vòng đời tham khảo:

1. **Requested:** nhóm yêu cầu hostname hoặc endpoint.
2. **Validated:** kiểm tra tên, domain, owner, policy và quyền.
3. **Provisioning:** tạo DNS record, certificate, route hoặc gateway config.
4. **Active:** endpoint được công bố và health đạt.
5. **Degraded:** endpoint còn tồn tại nhưng một số điều kiện không đạt.
6. **Deprecated:** thông báo endpoint sẽ ngừng hỗ trợ.
7. **Draining:** ngừng nhận kết nối mới và chờ traffic hiện tại.
8. **Retired:** route và DNS record được gỡ theo kế hoạch.
9. **Deleted:** metadata hoặc tài nguyên được xóa theo retention.

Khi retire, cần kiểm tra consumer và phụ thuộc trước khi gỡ hostname. Có thể giữ alias trong một khoảng chuyển tiếp hoặc trả response thông báo thay đổi nếu phù hợp. Không nên xóa record ngay khi một deployment bị xóa nếu endpoint còn được phiên bản khác sử dụng.

### Tránh DNS dangling và domain takeover

Một hostname trỏ tới resource đã bị xóa có thể trở thành dangling record. Nếu nhà cung cấp cho phép người khác chiếm lại resource đích, hostname có thể bị lợi dụng. Khi thu hồi load balancer, bucket website hoặc endpoint bên thứ ba, cần kiểm tra DNS record liên quan và gỡ hoặc chuyển hướng an toàn.

Việc xóa record cần có owner và audit. Nên kiểm tra cả CNAME chain, alias record và các tham chiếu trong gateway config, certificate và service catalog.

## 15. Tích hợp discovery vào hành trình IDP

Đội nền tảng có thể đưa service discovery vào golden path để dịch vụ mới được đăng ký và công bố theo chuẩn ngay từ đầu.

Một hành trình khởi tạo service có thể:

1. Lập trình viên chọn template và khai báo service ID, owner, loại service.
2. IDP tạo repository và metadata catalog.
3. Template cấu hình Service hoặc endpoint nội bộ.
4. Pipeline triển khai workload và kiểm tra readiness.
5. Runtime platform đăng ký endpoint hoặc cập nhật service registry.
6. DNS controller tạo tên nội bộ theo policy.
7. Nếu cần public/private ingress, workflow yêu cầu hostname, certificate và gateway route.
8. Policy engine kiểm tra scope, TLS, authentication và network access.
9. Sau khi health đạt, catalog cập nhật endpoint, môi trường và tài liệu.
10. Portal hiển thị URL, protocol, owner, trạng thái và hướng dẫn truy cập.

Nếu endpoint không đạt readiness, không nên công bố là active. Giao diện có thể hiển thị provisioning hoặc blocked cùng lý do. Khi service bị retire, workflow phải gỡ route và DNS theo đúng dependency, rồi cập nhật catalog.

## 16. Ví dụ: công bố orders-api qua endpoint nội bộ và bên ngoài

Giả sử nhóm `team-commerce` tạo service `orders-api` trong môi trường staging. Workload chạy trong Kubernetes namespace `commerce-staging`.

Nền tảng tạo Service nội bộ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: commerce-staging
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
~~~

Trong cluster, workload có thể gọi service qua DNS:

~~~text
http://orders-api.commerce-staging.svc.cluster.local
~~~

Nếu cần truy cập qua mạng private ngoài cluster, IDP có thể tạo hostname như `orders-api.staging.internal.example` và route qua internal gateway. Nếu cần public API, nhóm phải khai báo mục đích và đáp ứng policy về xác thực, TLS, rate limit và dữ liệu. Gateway có thể công bố `https://orders.example.com` sau khi kiểm tra certificate và route.

Các endpoint này có scope khác nhau:

| Endpoint | Phạm vi | Mục đích |
|---|---|---|
| `orders-api.commerce-staging.svc.cluster.local` | Cluster-local | Service-to-service trong cluster |
| `orders-api.staging.internal.example` | Private network | Truy cập từ hệ thống nội bộ được phép |
| `orders.example.com` | Public hoặc partner-facing theo policy | API cho client bên ngoài |

Khi rollout, Kubernetes cập nhật endpoint backend theo readiness. Gateway tiếp tục dùng hostname ổn định trong khi instance thay đổi. Khi staging bị retire, IDP gỡ route private và record tương ứng; hostname production vẫn được giữ vì nó thuộc một môi trường khác.

## 17. Quan sát và chẩn đoán service discovery

Discovery có thể thất bại ở nhiều lớp. Người dùng cần biết lỗi xảy ra khi phân giải tên, kết nối mạng, TLS, routing, health hay ứng dụng.

Các tín hiệu nên theo dõi:

- DNS query success/failure, latency và NXDOMAIN.
- Thời gian propagation và tỷ lệ record stale.
- Registry registration/deregistration rate.
- Số instance healthy/unhealthy theo service.
- Endpoint update delay.
- Gateway request rate, latency, error code và upstream failure.
- TLS handshake error và certificate expiry.
- Connection reset, timeout và retry.
- Traffic theo service, environment, version và region.

Một quy trình chẩn đoán có thể đi theo thứ tự:

1. Kiểm tra service ID và endpoint được catalog công bố.
2. Phân giải DNS từ đúng network context.
3. Kiểm tra record, TTL và chain alias.
4. Kiểm tra route, gateway và TLS certificate.
5. Kiểm tra backend endpoint và readiness.
6. Kiểm tra network policy, security group và firewall.
7. Kiểm tra authentication/authorization.
8. Kiểm tra log, trace và health của ứng dụng.

Không nên hiển thị thông tin hạ tầng nhạy cảm cho mọi người dùng. Portal có thể cung cấp mã lỗi và hướng dẫn, còn chi tiết registry hoặc network chỉ hiển thị cho nhóm có quyền.

### Liên kết với observability

Service identity cần được dùng nhất quán trong log, metric và trace. Nếu catalog dùng `orders-api`, telemetry nên gắn service name tương ứng, cùng environment và version. Khi gateway ghi request ID hoặc trace ID, người vận hành có thể đi từ endpoint tới trace và log của backend.

Chuẩn hóa metadata giúp so sánh trạng thái catalog, registry và telemetry. Nếu registry có endpoint ready nhưng không có traffic hoặc health metric, đội vận hành có thêm bằng chứng để điều tra.

## 18. Đo hiệu quả của service discovery

Một cơ chế discovery tốt giúp client tìm đúng endpoint nhanh, giảm cấu hình thủ công và cập nhật theo vòng đời workload. Có thể theo dõi:

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Resolution | DNS lookup latency và success rate | Client có phân giải tên ổn định không? |
| Registration | Thời gian từ workload ready tới endpoint được đăng ký | Discovery có cập nhật kịp không? |
| Deregistration | Thời gian loại instance khỏi traffic sau khi unhealthy/terminating | Có tránh gửi request tới instance đã dừng không? |
| Endpoint health | Tỷ lệ endpoint healthy và thời gian degraded | Dịch vụ có backend đủ điều kiện không? |
| Routing | Gateway latency, upstream error và retry rate | Traffic có được định tuyến hiệu quả không? |
| TLS | Tỷ lệ handshake lỗi và chứng chỉ sắp hết hạn | Kết nối có an toàn và liên tục không? |
| Lifecycle | Số DNS record/route stale hoặc dangling | Endpoint cũ có được thu hồi không? |
| Developer experience | Thời gian công bố endpoint; số yêu cầu hỗ trợ DNS/network | Lập trình viên có tự phục vụ được không? |

Cần phân đoạn theo môi trường, region, provider và loại endpoint. Một tỷ lệ DNS lookup thành công cao toàn hệ thống có thể che giấu lỗi trong một private zone hoặc một cluster cụ thể. Tương tự, gateway latency cần được xem cùng latency backend để xác định điểm nghẽn.

## 19. Những sai lầm cần tránh

- **Dùng IP hoặc pod name làm endpoint của ứng dụng:** địa chỉ có thể thay đổi sau rollout hoặc scale.
- **Nhầm catalog với registry runtime:** catalog không đảm bảo instance đang healthy.
- **Công bố endpoint trước readiness:** client có thể kết nối tới workload chưa sẵn sàng.
- **Không deregister instance khi shutdown:** traffic tiếp tục tới backend đã dừng.
- **TTL quá dài cho endpoint thay đổi nhanh:** client có thể giữ địa chỉ cũ.
- **Cho rằng DNS thay đổi tức thời:** cache và kết nối hiện tại có thể tồn tại lâu hơn.
- **Công bố mọi service ra public DNS:** làm tăng bề mặt tấn công và lộ cấu trúc nội bộ.
- **Dùng chung hostname cho mọi môi trường:** dễ định tuyến nhầm development và production.
- **Không kiểm soát certificate lifecycle:** endpoint có thể ngừng hoạt động khi chứng chỉ hết hạn.
- **Retry gateway không xét idempotency:** request ghi dữ liệu có thể được thực hiện nhiều lần.
- **Xóa endpoint mà không kiểm tra consumer:** có thể làm hỏng tích hợp đang hoạt động.
- **Không dọn DNS dangling record:** tạo rủi ro domain takeover.
- **Không liên kết discovery với telemetry:** khó điều tra từ hostname tới backend thực tế.

## 20. Tiêu chí của một nền tảng khám phá dịch vụ đáng tin cậy

Một IDP có service discovery tốt thường đáp ứng các tiêu chí sau:

- Mỗi service có định danh ổn định, owner và phạm vi môi trường rõ ràng.
- Catalog, registry và discovery interface có vai trò và nguồn dữ liệu riêng.
- Endpoint không phụ thuộc IP hoặc instance cụ thể.
- Cơ chế DNS, registry API hoặc platform-native được chọn theo use case.
- Instance chỉ nhận traffic khi readiness đạt và được deregister có kiểm soát.
- DNS zone, hostname, TTL và alias được quản lý theo policy.
- Endpoint nội bộ, private và public được tách rõ.
- Ingress/gateway áp dụng routing, TLS, authentication, authorization và rate limit.
- Discovery xuyên cluster/region có ranh giới mạng và failover rõ.
- Endpoint và hostname có vòng đời, quy trình deprecation và cleanup.
- Resource stale, DNS dangling và certificate expiry được phát hiện.
- Telemetry liên kết service identity, environment, version và request context.
- Portal cung cấp endpoint, trạng thái, owner và hướng dẫn truy cập.
- Đội nền tảng đo resolution, registration, routing, health và trải nghiệm.

Khi service discovery, tên miền và điểm truy cập được thiết kế như một năng lực nền tảng, lập trình viên có thể kết nối tới dịch vụ bằng định danh ổn định trong khi runtime platform quản lý vị trí và trạng thái instance. IDP giúp công bố endpoint đúng phạm vi, bảo vệ kết nối, cập nhật theo vòng đời và cung cấp bằng chứng vận hành. Nhờ đó, các nhóm có thể phát triển và triển khai dịch vụ độc lập mà vẫn tìm thấy và giao tiếp với nhau một cách nhất quán.

