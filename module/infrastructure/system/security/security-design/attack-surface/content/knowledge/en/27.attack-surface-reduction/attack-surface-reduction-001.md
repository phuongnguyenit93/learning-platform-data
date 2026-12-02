# Remove unused endpoint: phát hiện và loại bỏ điểm cuối không còn cần thiết

**Unused endpoint** là điểm cuối mạng hoặc giao diện dịch vụ không còn phục vụ mục đích nghiệp vụ được phê duyệt nhưng vẫn tồn tại trong DNS, load balancer, API gateway, ingress, firewall, ứng dụng, cloud resource hoặc hệ thống quản trị. Endpoint có thể là route API cũ, admin page, debug port, listener trên VM, service không còn owner, webhook ngừng dùng, phiên bản API đã sunset hoặc hostname còn trỏ đến hạ tầng đã bỏ.

Endpoint không còn sử dụng vẫn có thể nhận kết nối, lộ thông tin, chạy code cũ, dùng dependency lỗi thời hoặc cung cấp đường vào môi trường nội bộ. Một hostname bị bỏ quên có thể vẫn trỏ đến bucket, load balancer hoặc dịch vụ có thể bị chiếm quyền. Một route API cũ có thể bỏ qua authorization mới. Một port quản trị có thể tiếp tục được mở dù ứng dụng đã chuyển sang cơ chế truy cập khác.

Loại bỏ endpoint không chỉ là xóa một route. Cần chứng minh endpoint không còn consumer hợp lệ, hiểu các dependency, thu hồi identity/secret/certificate liên quan, cập nhật DNS và network policy, triển khai theo giai đoạn, theo dõi lỗi và xác minh không còn đường truy cập thay thế.

## 1. Endpoint trong bề mặt tấn công

Endpoint là điểm giao tiếp mà client, service, thiết bị hoặc operator có thể gửi request hoặc thiết lập kết nối. Phạm vi endpoint rộng hơn URL của API.

Các loại endpoint cần kiểm kê:

- API route: REST, GraphQL, gRPC, RPC hoặc legacy API.
- Web route: page, admin console, debug page và internal portal.
- Network listener: TCP/UDP port, socket, management interface.
- Hostname và domain: public DNS, private DNS, subdomain, CNAME.
- Load balancer, ingress, reverse proxy và API gateway listener.
- Service endpoint trong Kubernetes, service mesh hoặc cloud private endpoint.
- Webhook receiver, callback URL và integration endpoint.
- File transfer, SFTP, FTP, mail gateway và message broker listener.
- Database, cache, search, metrics và monitoring endpoint.
- Remote administration: SSH, RDP, WinRM, VNC hoặc vendor support.
- Health, readiness, metrics, profiling và diagnostic endpoint.

Một endpoint có thể không có traffic nhưng vẫn được công khai. Một endpoint có traffic thấp có thể phục vụ batch job, đối tác hoặc recovery. Vì vậy không thể kết luận endpoint là unused chỉ dựa trên một khoảng thời gian không thấy request.

### 1.1. Vì sao endpoint dư thừa làm tăng rủi ro?

Mỗi endpoint thêm một điểm cần xác thực, authorization, validation, logging, patching và monitoring. Endpoint cũ thường có một hoặc nhiều vấn đề:

- Không còn owner chịu trách nhiệm.
- Không được cập nhật cùng ứng dụng chính.
- Dùng authentication hoặc authorization cũ.
- Còn debug, verbose error hoặc diagnostic data.
- Có dependency và thư viện không được vá.
- Cho phép truy cập trực tiếp bỏ qua gateway mới.
- Dùng credential, certificate hoặc token đã bị quên.
- Không có log hoặc alert phù hợp.
- Trỏ đến tài nguyên cloud đã bị chuyển giao hoặc xóa.
- Có thể bị chiếm hostname hoặc subdomain sau khi resource bị giải phóng.

Loại bỏ endpoint không cần thiết giúp giảm số điểm vào, giảm công sức vận hành và giảm khả năng xuất hiện đường truy cập ngoài dự kiến.

### 1.2. Phân biệt endpoint unused, dormant và retired

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Active | Có consumer hợp lệ và owner | Duy trì, bảo vệ và giám sát |
| Low-usage | Traffic thấp nhưng có consumer | Xác minh lịch và mục đích |
| Dormant | Không thấy hoạt động trong cửa sổ quan sát | Điều tra consumer và dependency |
| Deprecated | Đã thông báo ngừng nhưng còn thời gian chuyển đổi | Theo dõi migration và sunset date |
| Retired | Owner xác nhận không còn cần | Decommission có kiểm soát |
| Orphaned | Không xác định owner hoặc service | Gán owner tạm thời, điều tra và xử lý |
| Unknown | Bằng chứng không đủ | Không tự động xóa; tiếp tục discovery |

Một endpoint chỉ nên được coi là unused khi đã có đủ bằng chứng về consumer, owner, dependency và lịch sử hoạt động.

## 2. Nguồn hình thành endpoint

Endpoint có thể được tạo từ nhiều lớp và công cụ. Một route đã bị xóa khỏi source vẫn có thể còn listener ở proxy hoặc cloud load balancer. Một service đã ngừng deploy có thể vẫn còn DNS record hoặc security group rule.

Các nguồn tạo endpoint:

- Source code và route registration.
- Framework auto-routing hoặc plugin.
- API gateway, ingress controller và reverse proxy.
- Container port, Kubernetes Service và NodePort.
- Cloud load balancer, API management và private endpoint.
- Firewall, security group và network ACL.
- DNS zone, wildcard record và service discovery.
- Infrastructure as Code và deployment template.
- CI/CD workflow, Helm chart và GitOps manifest.
- Vendor integration, webhook và callback configuration.
- Service mesh, sidecar và internal RPC.
- Legacy appliance hoặc máy chủ tự quản lý.

Cần kiểm kê cả endpoint được cấu hình tĩnh và endpoint được tạo động bởi autoscaling, service discovery, ephemeral environment hoặc controller.

### 2.1. Public và internal endpoint

Public endpoint có thể tiếp cận từ Internet hoặc mạng bên ngoài. Internal endpoint có thể chỉ truy cập qua private network, VPN, peering, service mesh hoặc workload identity.

Internal không đồng nghĩa an toàn. Endpoint nội bộ có thể bị tiếp cận sau khi một workload bị compromise, qua VPN vendor, route sai hoặc service account có quyền rộng. Phân loại exposure theo nguồn thực tế có thể kết nối, không chỉ theo tên subnet hoặc hostname.

### 2.2. Endpoint quản trị và endpoint nghiệp vụ

Endpoint quản trị có thể thay đổi cấu hình, cấp quyền, triển khai hoặc đọc dữ liệu vận hành. Endpoint nghiệp vụ xử lý request của khách hàng hoặc hệ thống tích hợp. Hai loại cần policy khác nhau.

Endpoint admin/debug không nên tồn tại trên public listener nếu không có mục đích rõ. Health/metrics endpoint có thể cần truy cập nội bộ nhưng vẫn phải giới hạn thông tin và caller.

## 3. Kiểm kê endpoint surface

Bắt đầu bằng inventory hợp nhất từ code, cấu hình, DNS, cloud, network và telemetry. Không phụ thuộc một nguồn duy nhất vì mỗi nguồn chỉ thể hiện một phần.

| Trường | Nội dung cần ghi |
|---|---|
| Endpoint ID | ID ổn định hoặc định danh tài sản |
| Hostname/route | FQDN, path, port, protocol |
| Endpoint type | API, admin, health, webhook, listener |
| Owner | Team, service owner, business sponsor |
| Purpose | Mục đích nghiệp vụ hoặc vận hành |
| Environment | Production, staging, development, sandbox |
| Exposure | Public, private, broker-only, local |
| Consumer | Client, service, partner, job hoặc operator |
| Authentication | Session, token, mTLS, workload identity |
| Authorization | Role, scope, tenant, resource boundary |
| Data | Classification và loại dữ liệu xử lý |
| Dependencies | DNS, LB, proxy, backend, secret, certificate |
| Traffic | Request count, last seen, source, time window |
| Lifecycle | Active, deprecated, retired, expiry date |
| Evidence | Config reference, log, owner confirmation |

Nguồn inventory:

- API specification và route registry.
- Source code search và framework route dump.
- API gateway route, policy và access log.
- DNS zone, resolver log và certificate inventory.
- Cloud asset inventory và load balancer listener.
- Firewall, security group và flow log.
- Kubernetes Service, Ingress, Gateway API và EndpointSlice.
- Service mesh registry và telemetry.
- CMDB, service catalog và ownership record.
- Web server, application server và host listener.
- Monitoring, synthetic check và uptime probe.
- Change management, incident record và decommission ticket.

### 3.1. Phát hiện endpoint trong source code

Tìm route registration, controller annotation, router mapping, hardcoded URL, port binding, webhook handler và feature flag. Đối chiếu source với cấu hình build/deploy thực tế vì route có thể được bật bằng plugin hoặc environment config.

Các dấu hiệu cần xem xét:

- Route không còn được tham chiếu từ client.
- Handler chỉ tồn tại để tương thích phiên bản cũ.
- Admin/debug endpoint bị bật trong production.
- Route trùng hoặc alias không được tài liệu hóa.
- Handler có authentication khác với gateway.
- Endpoint chỉ dùng trong test nhưng được deploy.
- Port listener còn được mở dù process chính không cần.

Code search chỉ tạo candidate list. Phải đối chiếu với runtime và consumer thực tế.

### 3.2. Phát hiện endpoint trong cloud và network

Đối chiếu public IP, load balancer listener, target group, API gateway, private link, firewall rule, route, DNS record và certificate. Tìm resource không có tag owner, không có service mapping hoặc không có traffic trong thời gian phù hợp.

Không xóa resource chỉ vì tên chứa “old”, “test” hoặc “legacy”. Xác minh ID, account/project, region, dependency và lịch sử change trước khi thay đổi.

## 4. Xác định endpoint có thực sự unused

Đánh giá theo nhiều nguồn bằng chứng:

- Access log và request metric.
- DNS query log và resolver telemetry.
- Network flow log và firewall connection.
- Client configuration và SDK usage.
- Service-to-service call graph.
- Batch schedule, cron, queue consumer và webhook subscription.
- Partner contract và integration record.
- Synthetic monitoring và health check.
- Support, incident và recovery runbook.
- Owner confirmation và business calendar.

### 4.1. Cửa sổ quan sát

Cửa sổ quan sát cần bao phủ chu kỳ nghiệp vụ. Endpoint dùng cho báo cáo cuối tháng, đối soát quý, backup hoặc disaster recovery có thể không hoạt động trong nhiều tuần.

Chọn thời gian dựa trên:

- Tần suất nghiệp vụ.
- Lịch batch và job.
- Mùa vụ hoặc campaign.
- Thời hạn hợp đồng đối tác.
- Quy trình recovery hoặc maintenance.
- Retention của log và telemetry.

Nếu telemetry không đủ dài, ghi rõ giới hạn bằng chứng. Không coi “không thấy traffic trong 7 ngày” là chứng minh endpoint không còn consumer.

### 4.2. Phân tích nguồn traffic

Tách traffic theo source identity, IP, user agent, client ID, tenant, environment, route và thời gian. Traffic có thể đến từ health probe, monitoring, scanner nội bộ hoặc load balancer chứ không phải consumer nghiệp vụ.

Ngược lại, một client có thể dùng endpoint qua proxy nên source IP không đại diện cho caller thật. Dùng correlation ID, authenticated principal và application telemetry khi có thể.

### 4.3. Consumer ngoài tổ chức

Endpoint có thể được gọi bởi partner, mobile app cũ, vendor hoặc customer integration. Kiểm tra contract, SDK version, public documentation, API key issuance và support record trước khi decommission.

Thông báo sunset cần xác định consumer, owner, thời hạn, migration target và hỗ trợ chuyển đổi. Không ngắt endpoint chỉ vì consumer không nằm trong CMDB nội bộ.

## 5. Ownership và business purpose

Endpoint không có owner là rủi ro quản trị. Khi cần decommission, owner chịu trách nhiệm xác nhận consumer và tác động nghiệp vụ.

Mỗi endpoint cần:

- Technical owner.
- Business owner hoặc sponsor.
- Service/application liên quan.
- Purpose và data classification.
- Consumer nội bộ và bên ngoài.
- Dependency và upstream/downstream.
- Support contact.
- Lifecycle state và review date.
- Decommission approval authority.

Nếu không tìm được owner:

1. Gán tạm owner cho team platform/security phù hợp.
2. Thu thập config, traffic và dependency evidence.
3. Kiểm tra service catalog, repository và change record.
4. Thông báo nhóm có khả năng bị ảnh hưởng.
5. Đặt thời hạn xác minh.
6. Chỉ decommission khi risk owner chấp thuận và rollback path đã sẵn sàng.

Không để endpoint orphaned vô thời hạn chỉ vì trách nhiệm không rõ.

## 6. Dependency và impact analysis

Một endpoint có thể là dependency của service khác dù không có traffic trực tiếp từ người dùng. Xóa route có thể làm hỏng webhook, health probe, callback, monitoring hoặc failover.

Xác định:

- DNS alias và CNAME chain.
- Load balancer listener và target group.
- Reverse proxy route và rewrite.
- API gateway policy và auth plugin.
- Service discovery và client configuration.
- Certificate/SAN và mTLS trust.
- Firewall rule, route và private endpoint.
- Secret, token, API key và service account.
- Queue subscription, webhook callback và scheduled job.
- Monitoring probe, synthetic test và incident runbook.
- Backup/restore, DR và support workflow.

~~~mermaid
flowchart TD
    A[Candidate unused endpoint] --> B[DNS and routing]
    A --> C[Gateway or proxy]
    A --> D[Backend service]
    B --> E[Clients and integrations]
    C --> E
    D --> F[Database, queue or downstream API]
    E --> G[Business process]
    F --> G
    H[Logs, flow data and owner evidence] --> I[Impact assessment]
    E --> I
    F --> I
    I --> J[Deprecate and observe]
    J --> K[Disable and verify]
    K --> L[Remove dependencies and retire]
~~~

### 6.1. Direct và indirect consumer

Direct consumer gọi endpoint trực tiếp. Indirect consumer có thể dùng SDK, proxy, API gateway, service mesh, job hoặc workflow trung gian. Kiểm tra call graph và dependency manifest để tránh bỏ sót caller gián tiếp.

### 6.2. Shared endpoint

Một endpoint có thể phục vụ nhiều application hoặc tenant. Không decommission nếu chỉ một consumer đã chuyển đổi. Tách route hoặc listener theo consumer nếu cần để giảm phạm vi tác động.

### 6.3. Hidden operational dependency

Health check, monitoring, backup, vulnerability scanner và support tooling có thể phụ thuộc endpoint. Xác minh từng integration; chuyển chúng sang endpoint thay thế trước khi tắt endpoint cũ.

## 7. Đánh giá rủi ro của endpoint dư thừa

Đánh giá cả khả năng tiếp cận lẫn tác động:

| Yếu tố | Câu hỏi | Dấu hiệu rủi ro cao |
|---|---|---|
| Exposure | Ai có thể kết nối? | Public hoặc route từ mạng rộng |
| Authentication | Có xác minh caller không? | Anonymous hoặc credential cũ |
| Authorization | Có giới hạn action/resource không? | Admin action hoặc tenant filter yếu |
| Data | Endpoint trả về dữ liệu gì? | Secret, PII, config hoặc internal metadata |
| Software | Code/dependency còn được vá không? | Framework/version đã hết hỗ trợ |
| Ownership | Ai chịu trách nhiệm? | Orphaned hoặc owner không rõ |
| Monitoring | Có log và alert không? | Không có audit hoặc không có owner |
| Dependency | Có caller nào còn dùng? | Unknown consumer hoặc partner contract |
| Recovery | Có thể rollback? | Không có alternate route hoặc test |
| Takeover | Resource có thể bị claim lại không? | DNS dangling hoặc cloud resource released |

Ưu tiên cao với endpoint public, admin/debug, không authentication, xử lý dữ liệu nhạy cảm, dùng software lỗi thời hoặc có khả năng trở thành dangling DNS/subdomain takeover.

## 8. Endpoint cũ, versioned API và compatibility

API version cũ thường tồn tại để hỗ trợ client chưa nâng cấp. Tuy nhiên, endpoint cũ có thể không còn security fix hoặc áp dụng authorization khác.

Quản lý version:

- Inventory version và consumer theo từng version.
- Xác định end-of-support và sunset date.
- Định nghĩa compatibility window.
- Thông báo qua response header, developer portal và partner contact.
- Cung cấp migration guide và test environment.
- Theo dõi traffic theo client/version.
- Chặn consumer mới sử dụng version deprecated nếu phù hợp.
- Xác minh endpoint cũ không có route alias hoặc direct backend access sau sunset.

Không xóa version chỉ dựa trên số request thấp. Đánh giá business contract, mobile app adoption, cache và client update cycle.

## 9. Admin, debug, health và diagnostic endpoint

Các endpoint hỗ trợ vận hành thường bị triển khai nhầm ra môi trường production hoặc không giới hạn caller.

### 9.1. Admin endpoint

Admin endpoint có thể thay đổi cấu hình, quyền, trạng thái account hoặc dữ liệu. Nếu không còn dùng, ưu tiên loại bỏ. Nếu vẫn cần, đặt sau management access broker, MFA, authorization riêng và audit.

### 9.2. Debug và profiling

Debug endpoint có thể lộ stack trace, environment variable, heap dump, thread dump, route, internal hostname hoặc secret. Không bật trong production nếu không có use case và kiểm soát rõ. Tắt listener và route; xóa port/firewall rule; kiểm tra log và cache có thể chứa output cũ.

### 9.3. Health và readiness

Health endpoint có thể cần để load balancer hoặc orchestrator kiểm tra trạng thái. Chỉ trả thông tin tối thiểu; không lộ dependency detail, version nội bộ hoặc credential. Chuyển probe sang endpoint chuẩn trước khi retire endpoint cũ.

### 9.4. Metrics và diagnostics

Metrics endpoint có thể lộ label chứa tenant, hostname, internal path hoặc thông tin vận hành. Giới hạn network, authentication và cardinality. Nếu thay thế metrics endpoint, cập nhật scraper, dashboard, alert và service discovery trước khi xóa.

## 10. DNS, hostname và dangling resource

DNS record có thể tồn tại sau khi load balancer, storage bucket, hosting service hoặc SaaS tenant bị xóa. Nếu provider cho phép người khác claim lại resource, hostname cũ có thể dẫn đến subdomain takeover hoặc phân phối nội dung ngoài dự kiến.

Kiểm tra:

- A/AAAA, CNAME, ALIAS, MX, TXT và wildcard record.
- DNS delegation và nameserver.
- CNAME trỏ đến service/provider không còn tồn tại.
- Cloud resource ID, bucket, app service hoặc CDN origin.
- Certificate SAN và renewal automation.
- Redirect, canonical hostname và cached DNS.
- External SaaS custom domain mapping.
- Ownership verification token và domain claim state.

Quy trình:

1. Xác định DNS record và owner.
2. Resolve chain và xác minh destination thực tế.
3. Kiểm tra resource còn tồn tại trong đúng account/tenant.
4. Xác minh không có consumer hoặc contract còn dùng.
5. Gỡ domain mapping hoặc resource binding trước khi giải phóng resource theo hướng dẫn provider.
6. Xóa DNS record theo change plan.
7. Kiểm tra certificate, redirect, CDN và cache.
8. Monitor truy cập đến hostname cũ sau thay đổi.

Không để CNAME dangling trỏ đến service có thể được người khác đăng ký. Không xóa record trước khi xác minh ownership và thứ tự giải phóng resource.

## 11. Network listener, port và firewall cleanup

Endpoint có thể tồn tại ở mức listener dù ứng dụng không còn route. Kiểm tra socket, process, container port, host firewall, cloud security group, network ACL và load balancer.

Các câu hỏi:

- Process nào đang listen trên port?
- Listener có bind vào public interface không?
- Có NAT, port forwarding hoặc alternate IPv6 path không?
- Firewall rule nào cho phép kết nối?
- Có health check hoặc scanner dùng port này không?
- Port được khai báo trong container image hoặc service manifest không?
- Có service discovery record hoặc DNS SRV không?

Khi retire listener, cập nhật cả process configuration, container port, service mapping, firewall, route và monitoring. Không chỉ đóng port ở firewall nếu process vẫn chạy và có thể được mở lại bởi configuration management.

## 12. API gateway, ingress và reverse proxy cleanup

Route có thể tồn tại ở nhiều lớp. Xóa route ở application nhưng quên API gateway có thể để lại proxy đến backend khác. Xóa gateway route nhưng backend vẫn public có thể tạo direct bypass.

Kiểm tra:

- Route path/method và version.
- Hostname và listener.
- Rewrite, redirect và upstream mapping.
- Authentication/authorization plugin.
- Rate limit, WAF và request size policy.
- Backend service và health check.
- Cache key và CDN rule.
- CORS, allowed origin và callback.
- Direct backend exposure.
- API documentation và client SDK.

Thực hiện cleanup theo thứ tự phù hợp: chuyển consumer, disable route ở edge, xác minh direct access, sau đó gỡ backend listener và tài nguyên liên quan. Thứ tự cụ thể phụ thuộc kiến trúc và khả năng rollback.

## 13. Kubernetes và service discovery

Trong Kubernetes, endpoint có thể được tạo bởi Service, Ingress, Gateway API, EndpointSlice, NodePort, LoadBalancer hoặc service mesh. Xóa Deployment không nhất thiết xóa Service hoặc external load balancer.

Kiểm kê:

- Service, selector và EndpointSlice.
- Ingress/Gateway/HTTPRoute.
- NodePort và LoadBalancer service.
- ExternalName và headless service.
- NetworkPolicy và service mesh virtual service.
- DNS record từ CoreDNS hoặc external-dns.
- Ingress controller và certificate secret.
- HPA, operator và GitOps manifest.
- Monitoring probe và service discovery.

Khi retire, cập nhật manifest/source of truth để controller không tạo lại endpoint. Xác minh DNS và load balancer đã giải phóng; kiểm tra service account, secret và network policy không còn cần thiết.

## 14. Credential, certificate và integration cleanup

Endpoint có thể đã ngừng nhưng credential vẫn còn hiệu lực. API key, OAuth client, webhook secret, mTLS certificate, SSH key và service account cần được rà soát.

Kiểm soát:

- Thu hồi API key/token riêng cho endpoint.
- Xóa OAuth redirect URI và client registration không dùng.
- Thu hồi certificate hoặc xóa SAN không còn cần.
- Xóa webhook subscription và signing secret.
- Thu hồi service account permission và workload identity binding.
- Xóa firewall allowlist dành riêng cho partner.
- Gỡ secret khỏi CI/CD và runtime configuration.
- Cập nhật vendor access và contract.
- Kiểm tra credential reuse ở endpoint khác trước khi revoke.

Không xóa một credential dùng chung nếu còn consumer hợp lệ. Ưu tiên tách credential theo endpoint/consumer để decommission có thể thu hồi chính xác.

## 15. Deprecation và communication plan

Đối với endpoint có consumer hợp lệ nhưng dự kiến ngừng, dùng quy trình deprecation.

Thông tin cần công bố:

- Endpoint/route/version bị ảnh hưởng.
- Lý do và owner.
- Thời điểm bắt đầu deprecated.
- Sunset date và thời gian chuyển đổi.
- Endpoint thay thế và migration guide.
- Cách kiểm thử consumer.
- Kênh hỗ trợ và escalation.
- Chính sách xử lý request sau sunset.

Có thể thêm response header hoặc telemetry tag để thông báo deprecation, nhưng không tiết lộ thông tin nội bộ. Đối với partner, gửi thông báo qua contact được xác minh và ghi nhận acknowledgment.

### 15.1. Theo dõi adoption

Theo dõi traffic theo client ID, API key, version, tenant và source. Cần biết consumer nào đã chuyển đổi, consumer nào còn hoạt động và consumer nào không xác định được owner.

Không chỉ dựa trên tổng request count; một consumer có thể chiếm phần nhỏ traffic nhưng là integration quan trọng.

### 15.2. Sunset exception

Nếu một consumer chưa thể chuyển đổi, exception phải có owner, business reason, scope, compensating control và expiry. Không để endpoint deprecated trở thành endpoint permanent chỉ vì không có quyết định cuối cùng.

## 16. Quy trình decommission an toàn

Một quy trình tiêu chuẩn gồm các giai đoạn:

1. **Discover:** tạo candidate từ inventory, scan, DNS và telemetry.
2. **Validate:** xác minh endpoint, owner, purpose và consumer.
3. **Assess:** phân tích dependency, data, identity và blast radius.
4. **Approve:** lấy xác nhận của technical owner và business owner.
5. **Prepare:** xác định replacement, rollback, monitoring và communication.
6. **Deprecate:** thông báo và quan sát consumer migration.
7. **Disable:** chặn traffic hoặc route theo giai đoạn.
8. **Verify:** kiểm tra request failure, direct access và alternate path.
9. **Remove:** xóa listener, route, DNS, resource và credential liên quan.
10. **Close:** cập nhật inventory, evidence, documentation và owner.

### 16.1. Disable trước khi delete

Nếu phù hợp, trước tiên disable endpoint hoặc route trong thời gian quan sát. Disable có thể đảo ngược nhanh hơn delete. Theo dõi lỗi, alert, support ticket và retry. Chỉ xóa tài nguyên sau khi đã xác nhận không có consumer hợp lệ.

### 16.2. Staged decommission

Với endpoint có blast radius lớn, triển khai theo môi trường hoặc nhóm consumer:

- Staging/test trước.
- Một nhóm client canary.
- Một tenant hoặc partner đã xác nhận.
- Tăng dần tỷ lệ traffic bị chặn.
- Giám sát lỗi và rollback.
- Sau khi ổn định, retire toàn bộ.

### 16.3. Rollback plan

Rollback cần xác định điều kiện kích hoạt, người quyết định, cách khôi phục route/listener, DNS TTL, certificate, backend và credential. Không giữ credential yếu hoặc public access chỉ để rollback nhanh; chuẩn bị quy trình khôi phục có kiểm soát.

## 17. Verification sau khi loại bỏ

Sau decommission, xác minh cả control plane và data plane:

- DNS không còn record hoặc alias ngoài kế hoạch.
- Load balancer không còn listener/target.
- API gateway/ingress không còn route cũ.
- Backend không còn bind port không cần.
- Firewall/security group không còn rule liên quan.
- Service discovery không còn endpoint.
- Certificate/SAN và redirect đã được cập nhật.
- Credential/token/webhook secret đã được thu hồi.
- CI/CD, IaC và GitOps không tái tạo endpoint.
- Monitoring không còn probe đến route cũ.
- Không có direct backend path hoặc alternate IPv6 route.
- Endpoint cũ trả về kết quả dự kiến hoặc không resolve.
- Inventory và service catalog phản ánh trạng thái mới.

Sử dụng nhiều nguồn evidence. Một HTTP 404 ở gateway không chứng minh backend không còn public; một DNS NXDOMAIN không chứng minh load balancer đã bị xóa.

### 17.1. Monitor sau decommission

Theo dõi request đến hostname/path cũ, client error, DNS query, support ticket và alert trong một khoảng thời gian phù hợp. Nếu thấy traffic hợp lệ, xác định consumer và quyết định khôi phục tạm thời hoặc hỗ trợ migration.

### 17.2. Kiểm tra tái xuất hiện

IaC, GitOps, auto-discovery hoặc service catalog có thể tạo lại endpoint. Kiểm tra desired state, scheduled automation và resource controller để bảo đảm endpoint không tái xuất hiện.

## 18. Logging và evidence

Ghi lại:

- Endpoint ID, hostname, path, port và resource ID.
- Owner, business purpose và consumer đã xác minh.
- Evidence traffic và cửa sổ quan sát.
- Dependency graph và risk assessment.
- Approval và change ticket.
- Thời điểm deprecate, disable và delete.
- API/network/DNS configuration trước và sau.
- Credential/certificate đã thu hồi.
- Kết quả verification và monitoring.
- Rollback hoặc exception nếu có.

Không ghi secret, token hoặc payload nhạy cảm vào evidence. Lưu config snapshot đã loại bỏ secret và reference đến log có kiểm soát truy cập.

## 19. Detection cho endpoint không được quản lý

Tín hiệu cần theo dõi:

- Public IP hoặc listener mới không có owner.
- DNS record trỏ đến resource không còn tồn tại.
- Certificate mới cho hostname không có trong inventory.
- Route API mới không có change record.
- Endpoint có traffic nhưng không có service owner.
- Admin/debug/metrics port xuất hiện trên public interface.
- Legacy API version tiếp tục nhận request.
- Load balancer không có target hợp lệ.
- Service không có deployment owner nhưng vẫn được expose.
- Firewall rule mở rộng ngoài baseline.
- Endpoint đã retired xuất hiện lại do IaC/GitOps.
- Request đến hostname cũ sau decommission.

Kết hợp discovery định kỳ với continuous monitoring. Đặt owner cho mỗi finding và có SLA xử lý theo exposure, data sensitivity và business impact.

## 20. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| Legacy API route | Authentication/authorization cũ | Bypass kiểm soát mới |
| Debug endpoint | Public exposure và thông tin chi tiết | Lộ config, stack trace hoặc secret |
| Dangling CNAME | Resource đã giải phóng nhưng DNS còn | Subdomain takeover |
| Orphaned admin port | Không owner và không giám sát | Truy cập quản trị trái phép |
| Old webhook receiver | Secret yếu hoặc không rotate | Giả mạo callback |
| Direct backend listener | Gateway route đã bị xóa nhưng backend public | Bypass WAF/auth gateway |
| Metrics endpoint | Không giới hạn caller | Lộ topology và metadata |
| Unused cloud load balancer | Listener public và backend cũ | Tiếp cận service lỗi thời |
| Retired hostname | Certificate và redirect còn hiệu lực | Phishing hoặc traffic interception |
| Stale service account | Endpoint đã retire nhưng quyền còn | Credential reuse ở hệ thống khác |

## 21. Ưu tiên remediation

| Phát hiện | Mức ưu tiên gợi ý | Hướng xử lý |
|---|---|---|
| Public admin/debug endpoint không owner | Rất cao | Disable khẩn cấp có kiểm soát, xác minh access log |
| Dangling DNS trỏ đến resource có thể claim | Rất cao | Gỡ domain binding/resource theo thứ tự an toàn |
| Legacy API xử lý dữ liệu nhạy cảm | Cao | Chuyển consumer, sunset và enforce authorization |
| Direct backend bypass gateway | Cao | Chặn direct exposure và verify network path |
| Endpoint không owner, traffic không rõ | Cao | Gán owner tạm thời và điều tra |
| Health/metrics route lộ metadata | Trung bình đến cao | Giới hạn network/auth và giảm thông tin |
| Endpoint nội bộ có dependency rõ | Theo impact | Lập migration và decommission có lịch |
| Record hoặc resource stale không exposure | Theo lifecycle | Cleanup sau khi xác minh dependency |

Ưu tiên dựa trên exposure, quyền, dữ liệu, khả năng takeover, consumer và blast radius. Không tự động xóa endpoint có traffic thấp nếu chưa xác minh chu kỳ nghiệp vụ.

## 22. Kiểm thử decommission có phạm vi

Kiểm thử cần xác định endpoint, environment, consumer, owner, change window và hành động được phép.

Các bước:

1. Xác minh endpoint tồn tại trong inventory và runtime.
2. Đối chiếu DNS, route, listener và cloud resource.
3. Thu thập traffic evidence theo cửa sổ phù hợp.
4. Kiểm tra consumer nội bộ, partner, batch và recovery.
5. Xác minh owner và approval.
6. Kiểm tra dependency, credential, certificate và secret.
7. Thực hiện disable ở môi trường test/staging.
8. Xác minh gateway và backend không còn direct path.
9. Theo dõi lỗi client, retry, alert và support request.
10. Thử rollback theo runbook.
11. Xóa resource/route/DNS theo change plan đã duyệt.
12. Thu hồi credential và cập nhật trust policy.
13. Kiểm tra IaC/GitOps không tái tạo endpoint.
14. Xác minh inventory, CMDB và documentation.
15. Theo dõi traffic đến endpoint cũ sau decommission.
16. Lưu evidence và đóng change record.

Không thực hiện port scan hoặc thay đổi production ngoài phạm vi được phê duyệt. Dùng test identity và môi trường phù hợp; ưu tiên config review và telemetry có sẵn.

## 23. Ví dụ inventory endpoint

Ví dụ YAML sau mô tả một endpoint API cũ đang trong quá trình decommission. Các giá trị chỉ minh họa.

~~~yaml
endpoint:
  id: ep-orders-v1
  hostname: api.example.internal
  path: /v1/orders
  protocol: https
  type: legacy-api
  environment: production
  exposure: private
  owner_team: orders-platform
  business_owner: order-operations
  lifecycle:
    state: deprecated
    sunset_date: "2027-03-31"
    review_date: "2027-02-15"
  security:
    authentication: oauth2
    authorization_policy: legacy-order-scope
    data_classification: confidential
  consumers:
    - client: partner-a
      owner: integration-team
      migration_state: pending
    - client: batch-reconciliation
      owner: finance-platform
      migration_state: completed
  dependencies:
    - api-gateway-route
    - orders-service
    - partner-a-certificate
  evidence:
    access_log_window_days: 120
    last_business_request: "2026-11-15"
    owner_confirmation: pending
  decommission:
    disable_first: true
    rollback_plan: required
    credential_revocation: after_consumer_migration
~~~

Inventory là hồ sơ quản lý. Trạng thái deprecated hoặc last request date không tự chứng minh có thể xóa. Cần hoàn tất owner confirmation, consumer migration, dependency check và approval.

## 24. Ví dụ decommission plan

~~~yaml
decommission_plan:
  endpoint_id: ep-orders-v1
  change_id: CHG-EXAMPLE-204
  owner: orders-platform
  approver: service-owner
  target_date: "2027-03-31"

  preconditions:
    consumers_migrated: true
    partner_acknowledgement: true
    replacement_verified: true
    rollback_tested: true

  stages:
    - name: announce
      action: notify_consumers
    - name: disable_route
      action: block_legacy_gateway_route
    - name: observe
      action: monitor_errors_and_requests
      duration_hours: 72
    - name: remove_backend
      action: remove_legacy_listener
    - name: cleanup
      action: remove_dns_and_credentials

  verification:
    direct_backend_access: denied
    legacy_dns: removed
    legacy_credentials: revoked
    inventory_updated: true
    monitoring_updated: true

  rollback:
    owner: orders-platform
    trigger: confirmed_business_impact
    action: restore_approved_route
~~~

Thời gian quan sát và thứ tự cleanup phải được điều chỉnh theo TTL, consumer và khả năng rollback của nền tảng thực tế.

## 25. Vòng đời quản lý endpoint

1. **Discover:** phát hiện endpoint từ code, config, DNS, cloud và network.
2. **Register:** gán ID, owner, purpose và exposure.
3. **Classify:** xác định data, privilege và criticality.
4. **Review:** rà soát consumer, dependency và traffic.
5. **Deprecate:** thông báo sunset và migration target.
6. **Disable:** chặn endpoint theo giai đoạn và quan sát.
7. **Verify:** kiểm tra direct path, DNS, listener và credential.
8. **Remove:** xóa route, resource, secret, certificate và firewall rule.
9. **Monitor:** theo dõi request cũ và tái xuất hiện.
10. **Close:** cập nhật inventory, evidence và documentation.

Mọi endpoint mới cần owner, purpose, exposure, authentication, authorization, logging và expiry/review date. Điều này giảm khả năng endpoint orphaned xuất hiện trở lại.

## 26. Checklist Remove unused endpoint

- [ ] Đã kiểm kê API route, listener, hostname, port, webhook và admin interface.
- [ ] Đã phân loại public/private và nguồn có thể kết nối.
- [ ] Đã xác định technical owner và business owner.
- [ ] Đã xác định consumer nội bộ, partner, batch và recovery.
- [ ] Cửa sổ traffic đủ dài để bao phủ chu kỳ nghiệp vụ.
- [ ] Đã đối chiếu code, gateway, DNS, cloud và network.
- [ ] Đã kiểm tra dependency trực tiếp và gián tiếp.
- [ ] Đã kiểm tra certificate, secret, API key và service account.
- [ ] Đã xác minh endpoint cũ không có direct backend path.
- [ ] Đã kiểm tra dangling DNS và resource có thể claim lại.
- [ ] Đã có deprecation notice và sunset date khi cần.
- [ ] Owner/approver đã xác nhận decommission.
- [ ] Có staged disable và monitoring plan.
- [ ] Có rollback plan đã kiểm thử.
- [ ] IaC/GitOps không tái tạo endpoint sau khi xóa.
- [ ] Đã thu hồi credential và cập nhật firewall/DNS/certificate.
- [ ] Đã xác minh listener, route, target và resource đã được gỡ.
- [ ] Monitoring, synthetic check và documentation đã cập nhật.
- [ ] Inventory/CMDB ghi nhận trạng thái retired.
- [ ] Có post-decommission monitoring và evidence đầy đủ.

## Kết luận

Endpoint không còn cần thiết vẫn có thể tạo điểm vào, lộ dữ liệu hoặc trở thành đường bypass nếu route, listener, DNS, credential và backend còn tồn tại. Cần inventory từ source code đến cloud/network runtime; xác minh consumer bằng telemetry và owner; đánh giá dependency, contract và recovery; deprecate có thông báo; disable theo giai đoạn; sau đó xóa route, listener, DNS, resource và credential theo thứ tự đã phê duyệt. Cuối cùng xác minh không còn direct path, IaC/GitOps không tái tạo endpoint và inventory phản ánh trạng thái mới. Quản lý lifecycle ngay từ khi tạo endpoint giúp tránh tích lũy các điểm cuối không owner và giảm bề mặt tấn công theo thời gian.

