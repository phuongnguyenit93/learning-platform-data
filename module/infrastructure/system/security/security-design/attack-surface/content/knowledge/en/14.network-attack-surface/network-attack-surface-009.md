# Internal API: bề mặt tấn công của giao diện nội bộ

**Internal API** là giao diện lập trình được thiết kế để các thành phần bên trong một tổ chức hoặc một hệ thống gọi lẫn nhau. Caller có thể là backend service, worker, ứng dụng quản trị, workload chạy trên cloud, service mesh, pipeline hoặc hệ thống tích hợp trong mạng riêng. Internal API thường xử lý dữ liệu nghiệp vụ, danh tính, cấu hình và thao tác vận hành nên có thể tạo ra tác động lớn nếu bị truy cập hoặc lạm dụng.

Từ “internal” mô tả phạm vi sử dụng dự kiến, không phải bằng chứng rằng API an toàn. Một API chỉ mở trong VPC, VLAN, cluster hoặc VPN vẫn có thể bị tiếp cận khi một workload bị xâm phạm, một tài khoản nội bộ bị chiếm, DNS hoặc service discovery bị cấu hình sai, hay một ứng dụng công khai bị lợi dụng để gửi request đến mạng nội bộ. Kẻ tấn công có thể di chuyển ngang từ một điểm yếu ban đầu đến các dịch vụ khác nếu các API tin cậy lẫn nhau quá mức.

Trong quản lý network attack surface, cần kiểm kê internal API cùng caller, service identity, route, giao thức, dữ liệu, quyền, network path, upstream dependency và owner. Cần xác định API nào chỉ được gọi bởi workload cụ thể, API nào dành cho nhân viên hoặc quản trị viên, API nào có thể được truy cập qua VPN, peering hoặc kết nối đối tác, và API nào đang được công bố rộng hơn dự kiến.

## Internal API nằm ở đâu trong kiến trúc?

Internal API thường kết nối các lớp ứng dụng và hạ tầng:

- Frontend backend hoặc backend-for-frontend gọi các service nghiệp vụ.
- Service nghiệp vụ gọi identity, payment, inventory, notification hoặc data service.
- Worker và scheduler gọi API để xử lý job, báo cáo hoặc tác vụ định kỳ.
- Control plane và management service quản lý cấu hình, triển khai, secret và tài nguyên.
- Hệ thống giám sát gọi health, metrics và diagnostic endpoint.
- Ứng dụng quản trị hoặc công cụ hỗ trợ gọi API nội bộ để thực hiện thao tác đặc quyền.
- Workload trên cloud gọi metadata, identity hoặc API quản lý tài nguyên theo quyền được cấp.

~~~mermaid
flowchart LR
    USER[Người dùng] --> EDGE[Public API / edge]
    EDGE --> BFF[Backend for frontend]
    BFF --> ORDER[Order API]
    BFF --> CUSTOMER[Customer API]
    ORDER --> INVENTORY[Inventory API]
    ORDER --> PAYMENT[Payment adapter]
    WORKER[Background worker] --> ORDER
    WORKER --> NOTIFY[Notification API]
    ADMIN[Admin console] --> MGMT[Management API]
    IDP[Identity provider] --> AUTH[Internal auth service]
    ORDER --> AUTH
    CUSTOMER --> AUTH
    MESH[Service mesh / policy] -. identity and traffic policy .-> ORDER
    MESH -. identity and traffic policy .-> INVENTORY
    OBS[Logs / metrics / traces] -. observe .-> ORDER
~~~

Sơ đồ cần được điều chỉnh theo kiến trúc thực tế. Có hệ thống dùng service mesh để xác thực workload và mã hóa east-west traffic; hệ thống khác dùng gateway nội bộ, private load balancer hoặc kết nối trực tiếp. Điều quan trọng là xác định luồng request thực tế, nơi policy được thực thi và những đường có thể bỏ qua điểm kiểm soát.

## Internal API khác public API như thế nào?

Khác biệt chính thường nằm ở caller dự kiến, cách công bố, ranh giới mạng và chính sách vận hành. Các nguyên tắc bảo mật cơ bản như xác thực, phân quyền, validation, logging và quản lý vòng đời vẫn cần áp dụng.

| Khía cạnh | Public API | Internal API |
|---|---|---|
| Caller | Người dùng, ứng dụng hoặc đối tác bên ngoài | Workload, service, nhân viên hoặc công cụ quản trị |
| Network exposure | Internet hoặc mạng công cộng | Mạng riêng, cluster, VPN, peering hoặc private endpoint |
| Identity | User identity, client identity, API key hoặc OAuth client | Workload identity, service account, mTLS, user identity hoặc delegated identity |
| Authorization | Scope, role, tenant, object và action | Service-to-service policy, workload role, object/tenant và action |
| Threat source | Internet user, bot, partner và client bị chiếm | Workload bị xâm phạm, insider, credential bị lộ, SSRF và lateral movement |
| Discovery | DNS công khai, tài liệu, gateway và app client | Service registry, DNS nội bộ, IaC, cluster config, code và telemetry |
| Monitoring | Edge gateway, WAF, API analytics | Service mesh, east-west telemetry, application logs và cloud flow logs |
| Governance | Developer portal, public contract và partner onboarding | Service catalog, owner, dependency map, workload policy và change management |

Internal API có thể có ít caller hơn public API nhưng mỗi caller thường được cấp quyền sâu hơn. Một API nội bộ có quyền đọc toàn bộ dữ liệu khách hàng hoặc thay đổi cấu hình hệ thống có thể có rủi ro cao hơn endpoint công khai chỉ trả dữ liệu đã được lọc.

## Phân loại internal API theo mục đích và mức độ tin cậy

Không nên gom mọi API nội bộ thành một vùng tin cậy duy nhất. Phân loại theo chức năng và tác động giúp xác định policy phù hợp.

| Nhóm | Ví dụ | Mối quan tâm bảo mật |
|---|---|---|
| Business service API | Order, customer, inventory, billing | Quyền theo tenant/object, dữ liệu nhạy cảm và tác động nghiệp vụ |
| Platform API | Service discovery, configuration, feature flag | Thay đổi cấu hình, định tuyến và khả năng ảnh hưởng nhiều service |
| Management API | Deployment, cluster administration, cloud resource control | Quyền đặc quyền, MFA, approval và audit |
| Identity API | Token exchange, user/group lookup, policy decision | Credential, issuer, audience, role và dữ liệu danh tính |
| Data API | Database proxy, search, analytics, object store | Truy cập dữ liệu rộng, export và phân tách tenant |
| Observability API | Metrics, traces, logs, profiling, diagnostics | Rò rỉ token, dữ liệu cá nhân, topology và thông tin nội bộ |
| Worker/control API | Job submission, scheduler, queue administration | Job injection, lạm dụng tài nguyên và thực thi tác vụ |
| Partner/private integration API | Kết nối giữa tổ chức và nhà cung cấp | Ranh giới tin cậy liên tổ chức, credential và egress |
| Health/debug API | Health check, readiness, diagnostics, debug | Lộ cấu hình, trạng thái nội bộ hoặc thao tác không dành cho caller thường |

Một API có thể thuộc nhiều nhóm. Ví dụ, endpoint triển khai vừa là management API vừa là control-plane API. Cần ghi nhận chức năng và mức quyền thực tế thay vì chỉ dựa vào tên service.

## Ranh giới mạng không đồng nghĩa ranh giới tin cậy

VPC, subnet, VLAN, Kubernetes namespace, security group hoặc VPN có thể giới hạn đường truyền, nhưng không tự xác minh danh tính hay quyền của caller. Một workload nằm trong cùng mạng vẫn có thể bị xâm phạm qua lỗ hổng ứng dụng, dependency độc hại, credential bị lộ hoặc cấu hình sai.

Các giả định cần tránh:

- Request đến từ IP nội bộ thì mặc nhiên đáng tin.
- Service cùng cluster có thể gọi mọi endpoint.
- Pod hoặc VM đã ở private subnet thì không cần xác thực.
- VPN user có thể truy cập mọi API trong mạng.
- API chỉ có DNS nội bộ thì không thể bị phát hiện hoặc tiếp cận.
- Traffic east-west không cần mã hóa vì không đi qua Internet.
- Service account dùng chung có thể đại diện an toàn cho nhiều workload.

Nên thiết kế theo nguyên tắc xác minh từng request và giới hạn quyền theo caller. Network policy giúp giảm khả năng kết nối; workload identity xác định service nào đang gọi; authorization xác định service đó được làm gì; application logic kiểm tra quyền trên dữ liệu và hành động cụ thể.

## Workload identity và xác thực service-to-service

Internal API cần biết chính xác workload nào đang gọi. IP address thường không phải định danh bền vững: pod có thể được tạo lại, VM có thể đổi IP, NAT che nhiều caller và địa chỉ có thể được tái sử dụng.

Các cơ chế thường dùng:

- **Workload identity:** danh tính được cấp cho service hoặc workload thông qua nền tảng cloud, orchestrator hoặc identity provider.
- **mTLS:** client và server xác minh certificate của nhau, đồng thời mã hóa kết nối.
- **OAuth 2.0 client credentials:** service lấy access token bằng danh tính client để gọi API theo scope.
- **Signed service token:** token ngắn hạn được phát hành bởi issuer tin cậy và xác minh theo issuer/audience/expiry.
- **API key:** có thể dùng trong một số tích hợp, nhưng cần giới hạn quyền, định danh riêng cho consumer, rotation và cơ chế thu hồi.
- **Service mesh identity:** mesh cấp danh tính cho workload và áp dụng policy cho kết nối east-west.

Không nên dùng một secret tĩnh chung cho nhiều service. Nếu một workload bị xâm phạm, credential dùng chung có thể cho phép kẻ tấn công giả mạo nhiều caller. Ưu tiên credential riêng, thời hạn ngắn, tự động cấp/thu hồi và giới hạn audience.

### Xác minh token service-to-service

Khi API nhận access token hoặc signed token, cần xác minh:

- Chữ ký dựa trên khóa tin cậy và thuật toán được cho phép.
- Issuer đúng với authority đã cấu hình.
- Audience dành cho chính API nhận request.
- Thời hạn và các điều kiện thời gian.
- Scope, role hoặc claim cần thiết cho operation.
- Client/workload identity được phép sử dụng API.
- Token không bị thu hồi hoặc đánh dấu rủi ro nếu kiến trúc có cơ chế kiểm tra trạng thái.

Không chỉ giải mã JWT rồi tin nội dung. Không chấp nhận issuer hoặc JWKS URL tùy ý từ request. API không nên dùng token dành cho service khác nếu audience không cho phép. Với thao tác nhạy cảm, có thể cần xác minh thêm tenant, delegated user context hoặc trạng thái giao dịch.

### mTLS và vòng đời certificate

mTLS xác minh cả client lẫn server ở tầng kết nối. Certificate cần được gắn với workload identity rõ ràng, có thời hạn phù hợp và được cấp từ CA được tin cậy. Cần theo dõi:

- CA và trust bundle nào được sử dụng.
- Subject/SAN hoặc SPIFFE ID nào đại diện workload.
- Certificate được cấp, luân chuyển và thu hồi ra sao.
- Private key nằm ở đâu và ai có quyền đọc.
- Gateway, sidecar và backend xác minh certificate như thế nào.
- Hành vi khi certificate hết hạn hoặc CA bị thay đổi.

mTLS không thay thế authorization. Một service có certificate hợp lệ vẫn chỉ được gọi operation và tài nguyên mà policy cho phép.

## Authorization cho internal API

Xác thực trả lời caller là ai; authorization trả lời caller được làm gì. Internal API thường có quyền giữa các service rất khác nhau, do đó không nên cấp quyền toàn bộ chỉ vì một service đã được nhận diện.

Các lớp quyền nên được xem xét:

- **Service-level:** service A có được gọi service B hay không.
- **API/operation-level:** service A được gọi endpoint hoặc method nào.
- **Object-level:** caller được truy cập record, file hoặc tài nguyên nào.
- **Tenant-level:** caller được thao tác trong tenant hoặc workspace nào.
- **Property-level:** caller được đọc hoặc thay đổi trường dữ liệu nào.
- **Contextual:** quyền phụ thuộc trạng thái giao dịch, thời điểm, môi trường hoặc điều kiện phê duyệt.

Ví dụ, Notification API có thể được phép đọc trạng thái đơn hàng nhưng không được sửa giá trị thanh toán. Reporting worker có thể đọc dữ liệu tổng hợp nhưng không được tải toàn bộ hồ sơ định danh. Management API có thể cho phép deployment service cập nhật một ứng dụng cụ thể nhưng không cấp quyền quản trị toàn bộ cluster.

Quyền cần được kiểm tra ở backend gần tài nguyên. Không dựa duy nhất vào việc gateway nội bộ đã xác thực service hoặc network policy đã cho phép kết nối.

## Service discovery, DNS và định tuyến nội bộ

Internal API thường được tìm thấy thông qua DNS riêng, service registry, Kubernetes Service, cloud service discovery, load balancer nội bộ hoặc cấu hình service mesh. Các cơ chế này hỗ trợ định tuyến nhưng cũng tạo ra bề mặt quản trị và rủi ro nhầm lẫn.

Các câu hỏi cần kiểm kê:

- Ai có thể đăng ký hoặc thay đổi service record?
- Caller có thể chọn hostname hoặc địa chỉ đích tùy ý không?
- DNS zone nội bộ có được phân tách theo môi trường và tenant không?
- Có service cũ, alias hoặc record không còn owner không?
- Gateway/mesh route có trỏ đến upstream đúng không?
- Có route wildcard hoặc default route công bố service ngoài dự kiến không?
- Backend có xác minh identity dù request đi qua service discovery hợp lệ không?
- DNS response và service registry có được bảo vệ khỏi thay đổi trái phép không?

Service discovery không phải cơ chế authorization. Biết hostname của một service không đồng nghĩa có quyền gọi service đó. Ngược lại, service không xuất hiện trong tài liệu vẫn có thể được phát hiện từ DNS, cấu hình, log hoặc traffic.

## SSRF và truy cập internal API

Server-Side Request Forgery (SSRF) có thể biến một chức năng công khai thành điểm trung gian gửi request đến địa chỉ nội bộ. Ví dụ, tính năng tải ảnh từ URL, webhook tester, URL preview, PDF renderer hoặc integration callback có thể được lợi dụng để yêu cầu máy chủ kết nối đến internal API nếu đích URL không được giới hạn.

Internal API có thể bị tiếp cận qua SSRF khi:

- API chỉ dựa vào vị trí mạng nội bộ mà không xác thực caller.
- Workload chạy chức năng fetch URL có quyền mạng quá rộng.
- Internal API dùng credential hoặc header mặc định có thể được chuyển tiếp.
- Metadata hoặc management endpoint có thể truy cập từ workload không cần thiết.
- Proxy, redirect hoặc DNS resolution cho phép đổi đích sau bước validation.

Biện pháp giảm rủi ro:

- Không cho người dùng cung cấp URL tùy ý nếu chức năng không cần.
- Dùng allowlist scheme, hostname và port; ưu tiên danh sách đích cố định.
- Phân giải DNS và kiểm tra địa chỉ đích theo chính sách, đồng thời kiểm tra lại sau redirect và trước khi kết nối.
- Chặn kết nối đến loopback, link-local, private ranges và metadata endpoint nếu không thuộc nhu cầu đã xác minh.
- Giới hạn egress theo workload và route; không cấp mạng nội bộ rộng cho dịch vụ fetch.
- Internal API vẫn yêu cầu workload identity, authentication và authorization.
- Không chuyển tiếp cookie, bearer token hoặc header xác thực từ request người dùng đến đích ngoài dự kiến.

Chặn SSRF ở một lớp không thay thế xác thực nội bộ. Nếu một endpoint có thể được gọi từ nhiều workload, nó vẫn cần policy rõ ràng cho từng caller.

## Lateral movement qua internal API

Lateral movement là quá trình mở rộng quyền hoặc di chuyển từ một hệ thống đã bị xâm phạm sang hệ thống khác. Internal API có thể trở thành đường di chuyển nếu các service tin cậy lẫn nhau quá mức hoặc credential của một workload có quyền rộng.

Một chuỗi tình huống minh họa:

1. Một ứng dụng xử lý file bị xâm phạm.
2. Attacker sử dụng quyền mạng của workload để kết nối đến internal API.
3. API đích chỉ kiểm tra IP nội bộ hoặc dùng credential chung nên chấp nhận request.
4. Service đích có quyền đọc dữ liệu rộng hoặc gọi tiếp một management API.
5. Ảnh hưởng lan sang dữ liệu hoặc hệ thống khác.

Không cần một API duy nhất có lỗi nghiêm trọng; nhiều quyền nhỏ nhưng không được giới hạn có thể tạo thành đường tấn công đáng kể.

Để giảm lateral movement:

- Cấp danh tính riêng cho từng workload.
- Chỉ cho phép service gọi đúng dependency cần thiết.
- Giới hạn scope, operation và object/tenant.
- Phân đoạn network theo service hoặc nhóm chức năng.
- Hạn chế egress và quyền truy cập metadata.
- Không chia sẻ secret giữa nhiều workload.
- Giám sát service-to-service call bất thường và thay đổi quyền.
- Có quy trình thu hồi identity/certificate/token khi workload bị xâm phạm.

## API nội bộ quản trị và endpoint đặc biệt

Một số endpoint nội bộ có quyền lớn nhưng ít được kiểm kê vì không xuất hiện trong luồng nghiệp vụ thông thường:

- Endpoint thay đổi feature flag, cấu hình hoặc routing.
- API tạo, dừng hoặc triển khai workload.
- Endpoint quản lý queue, scheduler, job hoặc batch.
- API truy cập secret, certificate, key hoặc identity mapping.
- Debug, profiling, heap dump, thread dump hoặc diagnostic endpoint.
- Health/readiness endpoint trả nhiều thông tin hơn mức cần thiết.
- Metrics và tracing endpoint có thể chứa label, path hoặc dữ liệu nhạy cảm.
- API backup, restore, export và data migration.

Không phải mọi health endpoint đều cần xác thực mạnh như management API, nhưng cần giới hạn nội dung và phạm vi mạng. Readiness/liveness thường chỉ cần trả trạng thái tối thiểu; diagnostic chi tiết nên nằm trên endpoint riêng với quyền truy cập hạn chế.

Management API nên có:

- Danh tính quản trị riêng và MFA khi có tương tác người dùng.
- Workload identity cho automation, không dùng user credential dùng chung.
- Quyền tối thiểu theo tài nguyên và thao tác.
- Phê duyệt hoặc tách nhiệm vụ với hành động tác động lớn.
- Audit bất biến hoặc bảo vệ phù hợp cho thay đổi cấu hình.
- Giới hạn mạng và endpoint; không công bố ra Internet nếu không cần.
- Cơ chế break-glass có kiểm soát, thời hạn và rà soát sau sử dụng.

## Phân đoạn mạng và policy east-west

Network segmentation giảm số đường kết nối có thể được sử dụng khi một workload bị xâm phạm. Phân đoạn có thể dựa trên subnet, security group, firewall, Kubernetes NetworkPolicy, service mesh authorization hoặc cloud policy.

Một policy east-west nên xác định:

| Thành phần | Câu hỏi |
|---|---|
| Source workload | Workload nào được phép khởi tạo kết nối? |
| Destination service | Service nào được phép nhận kết nối? |
| Port/protocol | Cổng và giao thức nào thực sự cần? |
| Identity | Caller được xác minh bằng workload identity, mTLS hay token nào? |
| Operation | Caller được gọi method hoặc route nào? |
| Data | Dữ liệu nào được phép trao đổi và mức nhạy cảm ra sao? |
| Environment | Quy tắc có giới hạn theo dev/staging/prod không? |
| Logging | Kết nối bị từ chối và thay đổi policy được ghi ở đâu? |

Không nên mở toàn bộ traffic giữa các subnet hoặc namespace chỉ để giảm lỗi kết nối. Bắt đầu từ dependency đã kiểm kê, áp dụng policy theo nhu cầu và quan sát traffic bị từ chối trước khi mở rộng. Policy phải được quản lý cùng thay đổi service để tránh drift.

## Mã hóa và bảo vệ dữ liệu trong east-west traffic

Traffic nội bộ có thể đi qua nhiều node, host, proxy, overlay network và vùng cloud. Nếu dữ liệu nhạy cảm đi qua mạng, cần đánh giá mã hóa trên đường truyền và xác thực đích.

- Dùng TLS cho HTTP/gRPC và giao thức có hỗ trợ.
- Dùng mTLS khi cần xác minh cả client workload và server.
- Xác minh hostname, SAN hoặc workload identity của server.
- Không bỏ qua certificate verification để xử lý lỗi triển khai.
- Quản lý CA, trust bundle và certificate rotation.
- Tránh gửi token, secret hoặc dữ liệu cá nhân trong URL và log.
- Bảo vệ message broker và queue bằng identity, TLS và authorization riêng.
- Xác định nơi TLS kết thúc và liệu đoạn gateway-to-backend có tiếp tục được mã hóa hay không.

Mã hóa không thay thế authorization hoặc bảo vệ endpoint. Một caller hợp lệ vẫn có thể truy cập quá nhiều dữ liệu nếu policy quá rộng.

## Logging, telemetry và phát hiện bất thường

Internal API thường tạo lượng traffic lớn giữa nhiều service. Cần logging đủ để điều tra nhưng không ghi credential hoặc payload nhạy cảm nguyên văn.

Metadata hữu ích:

- Timestamp và request/correlation ID.
- Source workload identity và destination service.
- API route, operation, method và version.
- Tenant hoặc resource ID ở dạng phù hợp với chính sách dữ liệu.
- Authentication result và authorization decision.
- Status code, latency, timeout, retry và quota.
- Network zone, cluster, environment hoặc gateway/mesh identity.
- Thay đổi policy, certificate, token audience hoặc service registration.

Không ghi bearer token, API key, private key, cookie, password hoặc payload nhạy cảm không cần thiết. Cần đồng bộ thời gian, giới hạn quyền đọc log, đặt retention và bảo vệ telemetry endpoint. Log của gateway, service mesh, application và cloud flow cần có correlation ID để theo dõi request qua nhiều lớp.

Một số tín hiệu cần cảnh báo:

- Workload gọi service chưa từng là dependency.
- Service identity gọi operation ngoài scope đã khai báo.
- Tăng đột biến request bị từ chối hoặc lỗi xác thực.
- Một workload gọi nhiều service trong thời gian ngắn.
- API quản trị được gọi từ identity hoặc môi trường không mong đợi.
- Thay đổi service discovery, route, security group hoặc NetworkPolicy bất thường.
- Kết nối từ workload đến metadata endpoint hoặc dải mạng không cần thiết.
- Token hoặc certificate sắp hết hạn, bị thu hồi hoặc có dấu hiệu reuse bất thường.

## Thiết kế Internal API inventory

Internal API cần có bản ghi trong catalog hoặc service inventory để liên kết endpoint, caller, identity, network path và owner.

| Trường | Nội dung cần ghi |
|---|---|
| API ID | Định danh ổn định của internal API |
| Service name | Tên service hoặc miền nghiệp vụ |
| Owner | Nhóm kỹ thuật, nghiệp vụ và đầu mối vận hành |
| Environment | Development, staging, production hoặc môi trường khác |
| Exposure | Cluster-only, VPC/private, VPN, peering, partner-private hoặc management |
| Host / route | DNS name, listener, path, port và upstream |
| Protocol | HTTP/HTTPS, REST, GraphQL, gRPC, WebSocket hoặc message protocol |
| Operations | Method, RPC, topic, action hoặc route |
| Consumers | Workload, user, partner hoặc automation được phép gọi |
| Workload identity | Service account, SPIFFE ID, client ID hoặc identity reference |
| Authentication | mTLS, OAuth token, signed identity, API key hoặc cơ chế khác |
| Authorization | Service policy, scope, role, object/tenant và operation permission |
| Network policy | Source, destination, port, protocol, egress và segmentation rule |
| Data classification | Dữ liệu nhận/trả, mức nhạy cảm và mục đích |
| Dependencies | Upstream, downstream, database, queue và external provider |
| TLS / certificate | TLS termination, CA, certificate owner và rotation |
| Rate / resource limit | Quota, concurrency, timeout và payload limit |
| Logging / monitoring | Audit, metric, trace, alert và retention |
| Lifecycle | Proposed, active, deprecated, sunset hoặc retired |
| Evidence / last verified | IaC, gateway export, service registry, test và ngày xác minh |

Không lưu secret, token, private key hoặc certificate private material trong inventory. Dùng tham chiếu đến secret manager hoặc hệ thống cấp danh tính. Với API có nhiều operation và consumer, ghi quyền theo operation thay vì chỉ ghi một dòng quyền chung cho toàn service.

## Quy trình khám phá và đánh giá Internal API

### 1. Xác định phạm vi và vùng mạng

Liệt kê cloud account/project, VPC, subnet, cluster, namespace, VPN, peering, private endpoint và môi trường thuộc phạm vi. Xác định các nhóm service, quản trị viên, đối tác và owner. Phân biệt traffic production với test/dev.

### 2. Thu thập nguồn cấu hình

Đối chiếu service catalog, API specification, gateway, ingress, service mesh, DNS zone, cloud load balancer, Kubernetes Service, NetworkPolicy, security group và IaC. Ghi nguồn, môi trường và thời điểm thu thập.

### 3. Quan sát traffic và dependency

Dùng logs, traces, service mesh telemetry, cloud flow logs và application metrics để nhận diện caller, destination, operation và tần suất. Kết hợp traffic với source code và cấu hình để tránh coi traffic ít hoặc không quan sát được là service không tồn tại.

### 4. Xác định owner và consumer

Với mỗi API, ghi nhóm chịu trách nhiệm, workload gọi, mục đích, dữ liệu và dependency. API không có owner hoặc consumer rõ ràng cần được xác minh; không tự ngừng endpoint chỉ vì không thấy traffic trong một khoảng thời gian ngắn.

### 5. Xác minh identity và authorization

Kiểm tra workload identity, token issuer/audience, mTLS, certificate, API key, scope và policy. Dùng caller test để xác minh service chỉ gọi được API/operation cần thiết và không thể truy cập object hoặc tenant ngoài quyền.

### 6. Kiểm tra network path và bypass

Đối chiếu đường qua gateway/mesh với đường kết nối trực tiếp đến backend. Kiểm tra public listener, private load balancer, route, egress, metadata endpoint và kết nối xuyên vùng. Xác minh backend không dựa vào IP nội bộ hoặc header do client tự gửi như bằng chứng danh tính.

### 7. Đánh giá quản trị và giám sát

Kiểm tra management API, debug endpoint, health/metrics, log access, certificate lifecycle, service registration và quyền thay đổi policy. Xác định hành động đặc quyền cần approval, audit và cảnh báo.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi API, route, owner, consumer, identity, dataflow, network path, policy, bằng chứng và mức ưu tiên. Cập nhật khi thêm service, thay dependency, đổi identity, thay route hoặc ngừng endpoint. Xác minh lại cấu hình thực tế sau khi khắc phục.

## Ví dụ: Order API gọi Inventory API nội bộ

Một nền tảng thương mại điện tử có Order API và Inventory API chạy trong cùng cluster. Order API cần đọc số lượng tồn kho và giữ hàng khi tạo đơn. Cả hai API không công khai Internet, nhưng vẫn cần xác minh workload và quyền.

| Thành phần | Thiết kế |
|---|---|
| Caller | Order API workload identity riêng |
| Destination | Inventory API service identity |
| Network | NetworkPolicy chỉ cho Order API kết nối đến port Inventory API cần dùng |
| Authentication | mTLS hoặc token workload có issuer/audience đúng |
| Authorization | Scope inventory.read và inventory.reserve riêng |
| Object/data | Chỉ thao tác SKU và kho thuộc tenant/region được phép |
| Resource limit | Timeout, concurrency và quota theo caller |
| Audit | Ghi principal, operation, order reference, result và request ID |
| Revocation | Thu hồi identity/certificate/token nếu Order API bị xâm phạm |

Inventory API không nên chấp nhận request chỉ vì source IP thuộc cluster. Nó xác minh identity của Order API, kiểm tra scope cho operation và xác minh tenant/warehouse phù hợp. Một workload khác trong cluster không có quyền giữ hàng nếu không được cấp policy.

### Các tình huống cần xác minh

| Tình huống | Kết quả mong đợi |
|---|---|
| Order API gọi operation được cấp quyền | Cho phép theo policy và ghi audit |
| Workload khác trong cluster gọi Inventory API | Từ chối nếu identity không có quyền |
| Token có audience dành cho service khác | Từ chối |
| Order API gọi operation quản trị tồn kho | Từ chối nếu không có quyền quản trị riêng |
| Caller truy cập SKU thuộc tenant khác | Từ chối ở lớp nghiệp vụ |
| Certificate hoặc identity bị thu hồi | Kết nối/request bị từ chối theo cơ chế thu hồi |
| Inventory API bị truy cập trực tiếp ngoài network policy | Kết nối bị chặn hoặc backend từ chối do thiếu identity |

## Ưu tiên rủi ro Internal API

Các yếu tố cần xem xét khi xếp hạng:

- API có quyền quản trị, thay đổi cấu hình, cấp credential hoặc triển khai workload.
- API xử lý dữ liệu cá nhân, tài chính, danh tính hoặc secret.
- Caller không được định danh riêng hoặc dùng credential chung.
- Authorization chỉ dựa trên mạng/IP, không có workload identity.
- API có thể bị gọi qua SSRF hoặc từ workload có egress rộng.
- Backend có thể bị truy cập trực tiếp để bỏ qua gateway hoặc mesh.
- Service account có quyền vượt quá nhiệm vụ.
- Không có owner, dependency map, audit hoặc cơ chế thu hồi.
- API cũ, debug endpoint hoặc route không rõ consumer vẫn hoạt động.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | API quản trị hoặc dữ liệu nhạy cảm có thể bị gọi bởi workload không được phép; credential bị lộ hoặc có dấu hiệu lateral movement | Giới hạn truy cập theo quy trình ứng phó, thu hồi credential và xác minh phạm vi ảnh hưởng |
| Cao | Internal API chỉ tin IP/mạng, quyền rộng hoặc backend bypass được | Bổ sung workload identity, authorization theo operation và network policy |
| Trung bình | API có owner nhưng inventory, logging, quota hoặc lifecycle chưa đầy đủ | Lập kế hoạch hoàn thiện theo thời hạn |
| Thấp | Caller/owner rõ, identity và quyền tối thiểu, network path giới hạn và có giám sát | Duy trì rà soát định kỳ |

Mức ưu tiên cần dựa trên tác động, khả năng tiếp cận, quyền hiệu lực và bằng chứng. Một API nội bộ không có lưu lượng công khai vẫn có thể có rủi ro cao nếu một workload bị xâm phạm có thể gọi nó với quyền rộng.

## Kiểm thử Internal API trong phạm vi được phép

Kiểm thử cần có danh sách service, host, port, operation, workload identity, tài khoản, môi trường và thời gian được phê duyệt. Với service của đối tác hoặc nhà cung cấp, cần xác nhận phạm vi tương ứng. Không quét mạng hoặc gọi endpoint ngoài phạm vi.

Các trường hợp kiểm tra:

- Request không có identity hoặc identity sai bị từ chối.
- Token sai issuer, audience, scope hoặc hết hạn bị từ chối.
- Certificate sai, hết hạn hoặc không thuộc workload được phép bị từ chối.
- Service chỉ gọi được operation đã cấp quyền.
- Truy cập object/tenant ngoài phạm vi bị từ chối.
- Workload không nằm trong network policy không thể kết nối đến listener.
- Backend từ chối request thiếu identity dù request đến từ mạng riêng.
- Đường truy cập trực tiếp không bỏ qua policy cần thiết của gateway/mesh.
- SSRF-prone fetcher không thể truy cập internal endpoint hoặc metadata endpoint ngoài allowlist.
- Management/debug endpoint chỉ truy cập từ danh tính và mạng được phê duyệt.
- Rate limit, timeout và concurrency limit bảo vệ backend.
- Log và trace ghi đủ caller, destination và decision mà không lưu token/secret.
- Thu hồi workload identity hoặc certificate làm mất quyền trong thời hạn quy định.

Dùng workload test, namespace thử nghiệm và dữ liệu giả lập. Không thử khai thác lateral movement trên production hoặc sử dụng credential của workload khác. Nếu phát hiện một API nhạy cảm có thể truy cập ngoài phạm vi, dừng kiểm thử và báo theo quy trình xử lý sự cố.

## Duy trì Internal API theo vòng đời

Internal API thay đổi khi nhóm thêm service, chia tách microservice, chuyển cluster, đổi cloud account, thêm đối tác hoặc thay identity provider. Cần cập nhật inventory khi:

- Thêm hoặc xóa route, operation, listener hoặc protocol.
- Thêm consumer, workload identity hoặc service account.
- Thay issuer, audience, scope, certificate hoặc trust bundle.
- Thay network policy, security group, route, peering hoặc egress.
- Chuyển backend, database, queue hoặc object storage.
- Thêm management/debug endpoint hoặc thay đổi quyền quản trị.
- Thay service discovery, DNS, gateway hoặc service mesh.
- Phát hiện SSRF path, backend bypass, credential reuse hoặc lateral movement.

Đưa khai báo API và dependency vào quy trình thiết kế/release. Thay đổi cần owner, purpose, consumer, quyền, data classification và network path được review. Khi ngừng service, thu hồi identity/credential, xóa route và DNS record, cập nhật policy và xác minh không còn consumer hợp lệ.

Các chỉ số hữu ích gồm tỷ lệ internal API có owner, tỷ lệ có workload identity riêng, tỷ lệ operation có authorization rõ, số API chỉ dựa vào IP, số backend bypass được gateway/mesh, số route không có consumer, số management endpoint chưa được kiểm soát và thời gian thu hồi identity sau sự cố.

## Những nhầm lẫn thường gặp

- **Internal API an toàn vì không có public IP.** SSRF, workload bị xâm phạm, VPN và peering vẫn có thể tạo đường truy cập.
- **Cùng VPC hoặc cluster nghĩa là cùng mức tin cậy.** Workload có danh tính, quyền và mức rủi ro khác nhau.
- **IP nội bộ là danh tính service.** IP có thể thay đổi, được tái sử dụng hoặc đại diện nhiều workload.
- **mTLS là đủ để phân quyền.** mTLS xác minh peer và mã hóa kết nối; authorization vẫn phải giới hạn operation và dữ liệu.
- **Service discovery quyết định ai được gọi API.** Discovery chỉ giúp tìm đích; API phải xác minh caller và quyền.
- **API nội bộ không cần rate limit.** Lỗi hoặc workload bị xâm phạm có thể tạo tải lớn và ảnh hưởng các service khác.
- **Health/debug endpoint vô hại.** Endpoint có thể lộ topology, cấu hình, stack trace hoặc dữ liệu nhạy cảm.
- **Một service account dùng chung dễ quản lý hơn.** Credential chung làm tăng phạm vi ảnh hưởng và khó truy vết caller.
- **Gateway nội bộ bảo vệ mọi backend.** Backend có thể có listener hoặc route trực tiếp ngoài gateway.
- **Traffic east-west không cần TLS.** Mạng riêng vẫn có ranh giới và nguy cơ nghe lén hoặc giả mạo trong một số môi trường.
- **Không có traffic nghĩa là API không còn dùng.** Tác vụ định kỳ hoặc phụ thuộc hiếm cần được owner xác minh trước khi ngừng.

## Tự kiểm tra

1. Internal API khác public API ở những khía cạnh nào? Vì sao internal không đồng nghĩa trusted?
2. Phân biệt network segmentation, workload identity và authorization.
3. Vì sao IP nội bộ không phải định danh service đáng tin cậy?
4. mTLS bảo vệ những gì và không thay thế kiểm soát nào?
5. SSRF có thể tạo đường truy cập đến internal API như thế nào?
6. Lateral movement có thể xảy ra khi nhiều service dùng credential hoặc quyền quá rộng ra sao?
7. Những trường nào cần có trong Internal API inventory?
8. Những thay đổi nào cần kích hoạt rà soát lại internal API và dependency map?

## Kết luận

Internal API là một phần quan trọng của network attack surface vì nó kết nối workload, dữ liệu và chức năng vận hành bên trong hệ thống. Mạng riêng chỉ giới hạn khả năng kết nối; nó không xác minh caller hoặc quyết định quyền. Quản lý an toàn cần kiểm kê service, route, consumer, workload identity, authentication, authorization, dataflow, network path và owner. Kết hợp identity riêng, quyền tối thiểu, phân đoạn east-west, TLS/mTLS, giới hạn egress, logging và quản lý vòng đời giúp giảm SSRF, backend bypass và lateral movement. Khi internal API được đối soát với service discovery, cấu hình và traffic thực tế, tổ chức có thể hiểu rõ các đường kết nối nội bộ và thu hẹp phạm vi ảnh hưởng khi một workload bị xâm phạm.
