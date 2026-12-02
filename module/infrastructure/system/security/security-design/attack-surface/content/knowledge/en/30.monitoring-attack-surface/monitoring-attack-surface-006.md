# Cloud exposure monitoring

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích cloud exposure và vì sao trạng thái phơi lộ thay đổi liên tục; kiểm kê tài nguyên, identity, endpoint và đường truy cập trên cloud; kết hợp control-plane event, configuration inventory, network telemetry và dữ liệu DNS để phát hiện exposure; đánh giá khả năng truy cập cùng mức độ nhạy cảm của asset; xây dựng baseline, alert và quy trình xác minh an toàn; đồng thời xử lý misconfiguration, credential exposure và attack path với owner, thời hạn và bằng chứng rõ ràng.

## 1. Cloud exposure là gì?

**Cloud exposure** là trạng thái trong đó tài nguyên, dữ liệu, dịch vụ hoặc quyền truy cập trên cloud có thể được tiếp cận từ một phạm vi rộng hơn dự kiến. Phạm vi đó có thể là Internet công cộng, tenant khác, account/project khác, partner, workload nội bộ hoặc principal bên ngoài tổ chức.

Exposure không chỉ là một địa chỉ IP public. Một bucket có policy cho phép anonymous read, một database có public endpoint, một role tin cậy account bên ngoài, một snapshot được chia sẻ, một serverless function có URL công khai hoặc một service account có quyền quá rộng đều có thể tạo đường tiếp cận tới asset.

Cloud exposure monitoring là quá trình liên tục phát hiện, đánh giá và theo dõi những thay đổi làm tăng hoặc giảm khả năng tiếp cận tài nguyên. Hoạt động này kết hợp inventory, configuration state, identity relationship, network reachability, data classification và threat context.

Ví dụ về exposure:

- Object storage cho phép public read hoặc public write.
- Security group/firewall mở cổng quản trị cho mọi địa chỉ Internet.
- Managed database có public endpoint và credential yếu hoặc thiếu network restriction.
- VM có public IP, dịch vụ quản trị đang lắng nghe và bản vá chậm.
- API gateway hoặc serverless function cho phép anonymous invocation ngoài thiết kế.
- Container registry, image, backup hoặc snapshot được chia sẻ rộng.
- IAM role có trust policy cho principal bên ngoài không được xác minh.
- Kubernetes API, dashboard hoặc management endpoint reachable từ mạng rộng.
- Secret hoặc access key bị đặt trong image, log, metadata hoặc repository.
- DNS record hoặc CDN origin vô tình trỏ tới backend chưa được bảo vệ.

## 2. Vì sao cần giám sát liên tục?

Cloud resource có thể được tạo, thay đổi, chia sẻ và xóa trong vài phút thông qua console, API, IaC, CI/CD, autoscaling hoặc service tự động. Một lần kiểm tra định kỳ không đủ để phát hiện mọi thay đổi giữa hai lần scan.

Exposure có thể xuất hiện khi:

- Developer mở tạm một port để debug rồi quên đóng.
- Deployment mới tạo public load balancer hoặc serverless URL.
- Policy được sửa để xử lý sự cố nhưng không được thu hồi.
- Snapshot, backup hoặc object được chia sẻ sang account khác.
- Role trust relationship được mở rộng để tích hợp partner.
- DNS hoặc CDN thay đổi origin và bỏ qua security gateway.
- Workload mới nhận public IP hoặc service account quá nhiều quyền.
- Một tài nguyên cũ bị bỏ quên nhưng vẫn reachable.
- Credential bị lộ khiến private endpoint trở nên có thể truy cập.

Monitoring giúp rút ngắn thời gian từ lúc exposure xuất hiện đến lúc được phát hiện, xác minh và xử lý. Mục tiêu là duy trì inventory đáng tin, phát hiện drift nhanh và ưu tiên đúng asset có rủi ro cao.

## 3. Exposure khác với public address

Public address là một tín hiệu, không phải kết luận đầy đủ về mức độ phơi lộ.

| Tình huống | Diễn giải |
|---|---|
| VM có public IP nhưng firewall chặn mọi inbound | Có public addressing, nhưng reachability có thể bị giới hạn |
| Storage không có public IP nhưng policy cho phép principal bên ngoài | Có thể bị truy cập qua API control/data plane |
| Database private nhưng workload bị compromise có quyền đọc | Exposure nội bộ qua identity và network path |
| Public load balancer chỉ route tới endpoint đã xác thực | Internet reachable, nhưng access control vẫn có thể bảo vệ |
| Snapshot được share cho account bên ngoài | Data exposure qua sharing policy |
| Role trust cho external principal | Identity exposure; principal có thể assume role nếu điều kiện đáp ứng |

Cần tách các khái niệm:

- **Addressing:** tài nguyên có địa chỉ hoặc hostname public hay không.
- **Reachability:** có đường mạng hoặc API path để tới tài nguyên hay không.
- **Authorization:** principal nào được phép thực hiện action nào.
- **Data exposure:** dữ liệu nào có thể đọc, sửa, tải xuống hoặc chia sẻ.
- **Exploitability:** attacker có thể tận dụng đường truy cập để gây tác động nào.
- **Business impact:** asset, tenant, hoạt động hoặc nghĩa vụ nào bị ảnh hưởng.

Không đánh đồng public IP với vulnerability, và cũng không kết luận private resource là an toàn nếu identity, sharing hoặc control-plane path vẫn mở.

## 4. Phạm vi cần giám sát

Cloud exposure inventory nên bao phủ nhiều lớp:

| Lớp | Tài nguyên hoặc quan hệ cần theo dõi |
|---|---|
| Account và organization | Account/project/subscription, folder, organization policy, delegated admin |
| Identity | User, role, service account, workload identity, federation, trust policy, access key |
| Network | VPC/VNet, subnet, route, public IP, firewall, security group, peering, VPN, load balancer |
| Compute | VM, autoscaling group, container host, serverless function, managed runtime |
| Container | Cluster, node, pod, ingress, service, registry, image, admission policy |
| Data | Object storage, database, cache, warehouse, file share, snapshot, backup |
| Application | API gateway, CDN, web app, app service, webhook, serverless URL |
| Management | Console, remote access, Kubernetes API, bastion, debug/profiling endpoint |
| Secret và key | Secret manager, KMS key, certificate, signing key, credential |
| Integration | Message broker, event bus, SaaS connector, partner link, cross-account role |
| External namespace | DNS zone, domain, certificate, public repository, artifact registry |

Inventory phải bao gồm cả tài nguyên ephemeral, tài nguyên do managed service tạo và quan hệ chia sẻ giữa account/project. Tài nguyên không có owner hoặc không xuất hiện trong CMDB vẫn có thể tồn tại và reachable.

## 5. Xác định trust boundary và exposure path

Để hiểu exposure, mô hình hóa đường đi từ source tới asset:

~~~text
Internet / partner / workload / operator
                 |
                 v
       DNS / CDN / public endpoint
                 |
                 v
       WAF / load balancer / gateway
                 |
                 v
       Application / function / pod
                 |
                 v
       Identity policy + network path
                 |
                 v
       Storage / database / queue / secret
~~~

Ở mỗi bước, đặt câu hỏi:

- Source nào có thể khởi tạo request hoặc assume identity?
- Có hostname, IP, API endpoint hoặc sharing link nào dẫn tới tài nguyên?
- Network rule, route, proxy và service mesh có cho phép đường đi không?
- Authentication và authorization được thực thi ở đâu?
- Workload identity có thể truy cập asset nào?
- Có thể bypass gateway qua backend endpoint trực tiếp không?
- Data được trả về hoặc thay đổi có nhạy cảm không?
- Có audit và detection cho action đó không?

Một exposure finding cần mô tả path cụ thể. Ví dụ: Internet → public API gateway → function execution role → object storage chứa dữ liệu tenant. Path này hữu ích hơn một cảnh báo chung rằng “function có public URL”.

## 6. Nguồn dữ liệu cho cloud exposure monitoring

Không có một nguồn dữ liệu duy nhất phản ánh toàn bộ exposure. Kết hợp nhiều nguồn và lưu nguồn gốc, timestamp, độ mới cùng độ tin cậy.

### 6.1. Cloud asset/configuration inventory

Inventory API hoặc configuration service cung cấp danh sách resource, thuộc tính, tag, account, region, policy và trạng thái. Dữ liệu này giúp phát hiện tài nguyên mới, cấu hình thay đổi và resource không có owner.

Kiểm tra:

- Account/project/subscription coverage.
- Region và service coverage.
- Resource type được hỗ trợ.
- Thời điểm snapshot và độ trễ cập nhật.
- Trạng thái resource bị xóa hoặc không còn tồn tại.
- Permission của collector có đủ read-only scope cần thiết không.
- API pagination, throttling và lỗi thu thập.

Inventory thiếu account hoặc region có thể tạo false negative. Ghi rõ coverage gap thay vì coi dữ liệu trống là không có exposure.

### 6.2. Control-plane audit event

Control-plane log ghi lại thao tác tạo, sửa, xóa resource và thay đổi policy. Đây là tín hiệu quan trọng để phát hiện thay đổi ngay sau khi xảy ra.

Ví dụ event:

- Security group ingress/egress rule changed.
- Bucket/container public access policy changed.
- Role trust policy hoặc IAM permission changed.
- Database public access hoặc firewall setting changed.
- Snapshot/share permission changed.
- Load balancer listener hoặc target changed.
- DNS record hoặc CDN origin changed.
- Logging, monitoring hoặc security control bị disable.

Event stream giúp biết ai thực hiện thay đổi và khi nào. Cần đối chiếu với trạng thái hiện tại vì event có thể bị trễ, mất hoặc không phản ánh drift do provider-managed behavior.

### 6.3. Network telemetry

Network flow log, firewall log, DNS query log, load balancer access log và service mesh telemetry giúp xác minh đường giao tiếp thực tế.

Các câu hỏi:

- Source/destination nào thực sự trao đổi traffic?
- Port/protocol nào đang được dùng?
- Có truy cập từ Internet hoặc source không thuộc allowlist không?
- Có egress tới địa chỉ/domain bất thường không?
- Có request tới management port hoặc data service không?
- Traffic có đi qua gateway/WAF như thiết kế không?

Không có traffic quan sát được không chứng minh endpoint không reachable. Network telemetry chỉ ghi nhận hoạt động trong cửa sổ quan sát và theo phạm vi sensor.

### 6.4. Identity và authorization telemetry

Theo dõi sign-in, role assumption, token issuance, service account use, policy change và access decision. Identity relationship thường tạo exposure mà network scan không nhìn thấy.

Tập trung vào:

- External principal hoặc federation mới.
- Trust policy không có audience/subject condition phù hợp.
- Role có quyền wildcard hoặc resource scope quá rộng.
- Access key dài hạn không owner hoặc không dùng.
- Service account được dùng từ workload/region không dự kiến.
- Permission boundary, organization policy hoặc guardrail bị thay đổi.
- Credential được dùng sau thời gian dài không hoạt động.

### 6.5. DNS, certificate và external discovery

DNS record, certificate transparency, domain inventory và CDN configuration có thể phát hiện hostname mới hoặc endpoint cũ vẫn tồn tại.

Đối chiếu:

- Domain/subdomain đã được tổ chức đăng ký.
- DNS A/AAAA/CNAME và alias record.
- Certificate còn hiệu lực và SAN.
- Public endpoint được khai báo trong asset inventory.
- CDN origin và backend listener.
- Domain trỏ tới resource đã xóa hoặc account không còn owner.

Hostname mới không tự động là exposure nghiêm trọng. Cần xác định owner, resource đích, authentication và dữ liệu được phục vụ.

## 7. Event-driven và periodic monitoring

Hai cách tiếp cận bổ sung nhau:

- **Event-driven:** xử lý control-plane event gần thời gian thực để phát hiện thay đổi quan trọng.
- **Periodic reconciliation:** quét inventory và policy theo lịch để phát hiện drift, event bị bỏ lỡ hoặc resource không có event tương ứng.

Mô hình tham khảo:

~~~text
Cloud audit events ----+
                      |
Asset/config inventory +--> Normalize --> Exposure graph --> Risk scoring
                      |                         |
Network/DNS telemetry+                         v
                                      Alert + owner + ticket
                                                |
                                                v
                                      Validate -> Remediate
                                                |
                                                v
                                      Retest -> Close finding
~~~

Event-driven giảm detection latency nhưng có thể bỏ lỡ event do permission, delivery hoặc service coverage. Periodic scan giúp đối soát trạng thái thực tế nhưng có khoảng trống giữa các lần chạy. Dùng cả hai và theo dõi freshness.

## 8. Baseline và policy mong đợi

Baseline mô tả trạng thái cloud được phê duyệt cho từng loại resource và environment.

Ví dụ:

- Production database không có public endpoint trừ exception được duyệt.
- Storage chứa dữ liệu nhạy cảm không cho anonymous access.
- Inbound management port chỉ nhận từ bastion/management network.
- Public API phải có authentication hoặc policy public access được định nghĩa rõ.
- Cross-account role chỉ tin account/principal cụ thể với condition bắt buộc.
- Workload identity chỉ có permission trên resource cần thiết.
- Public snapshot/image sharing bị chặn theo policy.
- Security logging và flow logging không được disable ngoài quy trình.
- Resource production phải có owner, environment, data classification và service identifier.

Baseline nên được version control, review và gắn với môi trường. Không sao chép một policy cứng cho mọi service; một static website public có thể hợp lệ, còn bucket backup public thường không.

## 9. Phân loại exposure

Phân loại giúp chọn đúng response và giảm alert noise.

| Mức/phạm vi | Mô tả | Ví dụ |
|---|---|---|
| Public anonymous | Không cần identity để truy cập | Bucket anonymous read |
| Public authenticated | Internet reachable, cần account/auth | Public API với login |
| External principal | Account/identity ngoài tổ chức có quyền | Cross-account role hoặc shared snapshot |
| Partner-restricted | Chỉ partner được xác định truy cập | Private integration với partner |
| Internal workload | Workload trong network/mesh nội bộ | Service-to-service API |
| Privileged management | Operator hoặc control-plane path | Console, bastion, cluster admin |
| Private but identity-exposed | Network private nhưng principal rộng có quyền | Database chỉ private nhưng role nhiều account có thể truy cập |

Phân loại theo reachability và authorization, không chỉ theo label do resource owner tự khai báo.

## 10. Đánh giá mức độ rủi ro

Một finding nên kết hợp exposure, asset sensitivity, identity, reachability và business context.

Yếu tố đánh giá:

- **Reachability:** public, external, partner, internal hoặc privileged.
- **Access mode:** anonymous, authenticated, assumed role, signed URL hoặc workload identity.
- **Permission:** read, write, delete, execute, administer, export.
- **Asset sensitivity:** public, internal, confidential, regulated hoặc secret.
- **Blast radius:** một resource, một tenant, nhiều tenant hay toàn account/organization.
- **Exploitability:** điều kiện để attacker sử dụng path.
- **Duration:** exposure tồn tại bao lâu và có đang hoạt động không.
- **Control coverage:** MFA, WAF, network restriction, encryption, audit, rate limit.
- **Owner và business purpose:** tài nguyên có hợp lệ và được quản lý không.

Ví dụ, một public static site chứa nội dung đã phê duyệt có thể là exposure hợp lệ. Một public storage container chứa backup database có thể là critical. Một role trust external account chỉ có quyền đọc một object công khai khác với role có thể assume admin trên production.

Không chỉ cộng điểm theo số rule vi phạm. Hãy dựng attack path để xác định attacker có thể đi từ entry point tới asset nào và qua những control nào.

## 11. Exposure graph và attack path

Graph giúp kết nối resource, identity, policy và network path.

Node có thể gồm:

- External principal, user, service account hoặc workload identity.
- DNS name, public IP, load balancer và API endpoint.
- VM, function, container, cluster hoặc managed service.
- Storage, database, queue, secret và KMS key.
- Account/project/subscription, tenant và environment.

Edge có thể biểu diễn:

- `resolves_to`, `routes_to`, `connects_to`.
- `assumes_role`, `trusts`, `can_invoke`.
- `reads`, `writes`, `administers`, `shares_with`.
- `contains`, `runs_as`, `uses_secret`.
- `exposed_through`, `protected_by`.

Ví dụ attack path:

~~~text
Public function URL
       |
       v
Function accepts untrusted request
       |
       v
Execution role has broad object-storage read
       |
       v
Sensitive backup bucket
~~~

Monitoring cần phát hiện không chỉ URL public mà cả quyền của function và sensitivity của bucket. Nếu một edge thay đổi, risk của toàn path có thể thay đổi dù từng resource riêng lẻ chưa bị đánh dấu critical.

## 12. Network exposure cần theo dõi

### 12.1. Public IP và listener

Theo dõi resource mới nhận public IPv4/IPv6, listener mới, port mapping và thay đổi bind address. Phân biệt public address với service đang lắng nghe và firewall thực tế.

Kiểm tra:

- Port quản trị như SSH/RDP hoặc management protocol.
- Database/cache/message broker port.
- Kubernetes API, dashboard và node management.
- Debug/profiler endpoint.
- Service cũ hoặc listener không có owner.
- Source range quá rộng và rule shadowing.

### 12.2. Security group, firewall và route

Alert khi:

- Inbound rule mở tới `0.0.0.0/0` hoặc `::/0` cho port nhạy cảm.
- Egress được mở rộng tới mọi destination.
- Network ACL/firewall rule bị xóa hoặc nới rộng.
- Route table thêm Internet gateway hoặc route bất thường.
- Peering/transit gateway nối thêm network chưa được duyệt.
- Network policy hoặc segmentation bị disable.

Đánh giá effective path qua nhiều lớp. Một rule riêng lẻ có thể không tạo reachability nếu route/listener khác chặn; ngược lại, nhiều rule kết hợp có thể mở đường ngoài dự kiến.

### 12.3. Load balancer, CDN và API gateway

Theo dõi listener, certificate, backend pool, health check, routing rule, WAF association, origin và access policy. Một CDN có thể public trong khi origin backend cần được khóa để không bypass CDN/WAF.

Kiểm tra:

- Public listener mới hoặc listener đổi protocol/port.
- Backend target mới ngoài inventory.
- Origin access control bị nới lỏng.
- WAF/rate limit/auth middleware bị gỡ.
- Host/path rule route tới admin/debug backend.
- Direct origin access ngoài thiết kế.

## 13. Data exposure cần theo dõi

Tài nguyên dữ liệu thường có impact lớn vì có thể chứa thông tin khách hàng, credential, backup hoặc intellectual property.

Theo dõi:

- Bucket/container policy, ACL và public access block.
- Database endpoint, network rule và identity permission.
- Snapshot, image, backup và export sharing.
- Object-level access point hoặc signed URL.
- Data warehouse sharing, external table và cross-account link.
- Search index, cache và analytics endpoint.
- KMS key policy, grant và key deletion schedule.
- Secret manager access policy và secret version.

Đối chiếu data classification với exposure. Resource tag có thể thiếu hoặc sai; kết hợp schema/catalog, owner, data discovery và metadata được phê duyệt. Không tải nội dung nhạy cảm về monitoring platform chỉ để phân loại nếu metadata hoặc scan an toàn đã đủ.

## 14. Identity và permission exposure

Network private không ngăn một principal có quyền rộng truy cập dữ liệu qua API.

Theo dõi:

- Trust relationship mới với account/organization ngoài.
- Federated identity provider, audience, subject và claim condition.
- Role có wildcard action/resource.
- Human user có access key dài hạn hoặc privileged role không cần thiết.
- Service account dùng bởi nhiều workload.
- Credential không rotate hoặc không có owner.
- Permission boundary/organization guardrail bị gỡ.
- Role assumption từ source IP/device/workload bất thường.
- Token hoặc key được dùng sau khi principal bị disable.

Đánh giá permission effective, bao gồm identity policy, resource policy, group, inherited role, permission boundary và explicit deny. Một policy document riêng lẻ không cho thấy toàn bộ quyền thực tế.

## 15. Container, Kubernetes và serverless exposure

### 15.1. Kubernetes

Theo dõi:

- API server endpoint public hoặc CIDR allowlist bị mở rộng.
- Ingress/LoadBalancer service mới.
- Dashboard hoặc management UI public.
- `hostNetwork`, `hostPort`, privileged pod và hostPath ngoài baseline.
- RBAC cấp `cluster-admin`, `secrets`, `pods/exec` hoặc impersonation quá rộng.
- NetworkPolicy bị xóa hoặc namespace không có policy cần thiết.
- Service account token mount và workload identity binding.
- Image registry public hoặc image chưa được verify.

### 15.2. Serverless

Theo dõi:

- Function URL hoặc invocation policy public.
- API gateway route mới và authentication setting.
- Execution role permission expansion.
- Environment variable/secret reference change.
- Event source mapping từ account hoặc queue ngoài.
- Layer/package mới và runtime deprecation.
- Concurrency/timeout/memory setting làm tăng exposure hoặc impact.

### 15.3. Container registry

Theo dõi registry/repository public, image tag mutation, anonymous pull, artifact sharing và credential. Image public có thể là chủ ý, nhưng không nên chứa secret, internal endpoint hoặc build artifact nhạy cảm.

## 16. External sharing và cross-account access

Cloud resource có thể được chia sẻ qua resource policy, organization trust, invitation, signed URL, snapshot, image hoặc data share.

Review:

- Principal/account nhận quyền có được xác định cụ thể không?
- Sharing scope là một resource hay toàn collection?
- Quyền read/write/admin có cần thiết không?
- Có expiry, owner và approval không?
- Có log access và revoke mechanism không?
- Account nhận có thuộc partner được duyệt không?
- Cross-region/cross-organization data transfer có được phép không?

Không coi external sharing là lỗi mặc định. Xác minh business relationship, data classification và access scope trước khi kết luận.

## 17. Drift detection

**Configuration drift** xảy ra khi trạng thái thực tế khác baseline hoặc desired state trong IaC/policy repository.

Nguồn drift:

- Console change thủ công.
- API call từ automation ngoài pipeline.
- IaC apply thiếu hoặc state bị lệch.
- Managed service tự thay đổi thuộc tính phụ thuộc.
- Emergency exception không được revert.
- Resource được tạo bởi account/project khác.
- Tag/owner bị xóa hoặc sửa.

Phát hiện drift bằng cách so sánh:

- Current cloud configuration.
- IaC plan/state và approved configuration.
- Security baseline/policy-as-code.
- Change ticket/approval và deployment record.
- Control-plane audit event.

Không tự động revert mọi drift. Một số thay đổi có thể là incident response hoặc provider-managed update. Tạo finding, xác định owner và change reference, sau đó xử lý theo mức độ rủi ro.

## 18. Công cụ và dịch vụ hỗ trợ

Các nhóm công cụ có thể hỗ trợ cloud exposure monitoring:

- **CSPM (Cloud Security Posture Management):** đánh giá cấu hình cloud so với policy/baseline.
- **CNAPP:** kết hợp posture, workload, identity và vulnerability context.
- **Cloud-native inventory/configuration:** thu thập resource và configuration history.
- **Cloud audit service:** ghi nhận control-plane API và administrative event.
- **Network telemetry:** flow log, firewall, DNS, gateway và service mesh.
- **External attack surface management:** phát hiện domain, IP, certificate và endpoint public thuộc tổ chức.
- **SIEM/SOAR:** tương quan alert, enrichment, ticket và response workflow.
- **IaC scanning/policy-as-code:** phát hiện cấu hình sai trước khi deploy.

Ví dụ dịch vụ theo nền tảng gồm AWS Config/CloudTrail và các dịch vụ security posture; Azure Resource Graph/Activity Log và các dịch vụ Defender; Google Cloud Asset Inventory/Cloud Audit Logs và các dịch vụ Security Command Center. Tên, tính năng và phạm vi tích hợp thay đổi theo edition, region và cấu hình; cần xác minh coverage thực tế trong tenant.

Công cụ không tự động bảo đảm inventory đầy đủ. Kiểm tra account onboarding, permission, connector health, region, service support, API throttling và freshness. Dùng nhiều nguồn để đối chiếu các asset quan trọng.

## 19. Thiết kế detection rule

Một detection rule nên mô tả điều kiện, context, severity và hành động tiếp theo.

Ví dụ rule:

| Detection | Điều kiện gợi ý | Context cần enrich |
|---|---|---|
| Public storage | Anonymous access hoặc public policy mới | Data classification, object count, owner |
| Admin port open | Inbound management port mở tới Internet | Asset criticality, listener, approved source |
| Public database | Public endpoint và broad network rule | Database type, data sensitivity, identity |
| External trust expansion | Trust policy thêm principal/account mới | Owner, partner allowlist, action scope |
| Public snapshot/image | Sharing scope mở rộng | Source resource, data label, account recipient |
| Security control disabled | Logging/WAF/guardrail bị tắt | Actor, change ticket, duration |
| New public endpoint | Domain/IP/load balancer/function URL mới | Service owner, auth mode, backend path |
| Stale exposed resource | Public resource không có owner/traffic/deployment | Last activity, resource dependencies |

Rule nên có:

- Stable event/resource identifier.
- Source và timestamp.
- Điều kiện phát hiện và policy version.
- Asset/owner/environment/tenant.
- Evidence của configuration hoặc event.
- Severity, confidence và lý do.
- Runbook, SLA và response owner.

## 20. Alert quality và giảm false positive

Alert quá nhiều khiến đội vận hành bỏ qua cảnh báo quan trọng. Cần enrich, deduplicate và gắn context.

Biện pháp:

- Dùng resource ID thay vì chỉ tên hiển thị.
- Kết hợp current state với event history.
- Kiểm tra approved exception và change window.
- Tương quan public endpoint với data/identity graph.
- Deduplicate theo resource, rule và configuration version.
- Suppress có thời hạn và owner; không suppress wildcard vĩnh viễn.
- Tách “potential exposure” khỏi “verified reachable”.
- Ghi confidence và missing evidence.
- Reopen finding khi trạng thái resource thay đổi.

Không suppress finding chỉ vì resource có tag `public` hoặc `approved`. Tag là metadata có thể sai; cần approval record và scope thực tế.

## 21. Exposure validation an toàn

Detection từ configuration có thể cần xác minh reachability và authorization. Validation phải dùng phương pháp ít tác động và đúng scope.

Quy trình:

1. Xác nhận account/project, resource ID, environment và owner.
2. Đọc policy, route, listener và sharing relationship từ API có quyền read-only.
3. Đối chiếu public address, DNS, gateway và effective firewall path.
4. Xác định authentication/authorization mode và principal được phép.
5. Dùng test identity và synthetic object/endpoint nếu cần request thử.
6. Thực hiện request tối thiểu từ vantage point được phê duyệt.
7. Không tải nội dung nhạy cảm, enumerate object hoặc brute-force credential.
8. Ghi source, timestamp, method, result và evidence đã redact.
9. Phân biệt reachability với quyền đọc/ghi thực tế.
10. Dừng nếu validation tạo side effect, tải lớn hoặc phát hiện dữ liệu thật ngoài scope.

Không thực hiện scan Internet-wide, khai thác, brute-force hoặc tải dữ liệu khách hàng để xác minh một cấu hình. Policy/configuration evidence thường đủ để tạo finding; active validation chỉ thực hiện trong scope cụ thể.

## 22. Triage và ưu tiên finding

Finding cần được đánh giá theo exposure path, không chỉ theo rule name.

Thông tin cần ghi:

- Resource ID, type, account/project, region và environment.
- Owner, service và business purpose.
- Exposure class và thời điểm bắt đầu.
- Public endpoint, network path hoặc external principal.
- Effective permission và data classification.
- Attack path tới asset downstream.
- Control hiện có và điểm có thể bypass.
- Evidence, confidence và nguồn dữ liệu.
- Remediation, owner, due date và exception.

Ưu tiên tham khảo:

| Mức ưu tiên | Ví dụ |
|---|---|
| Critical | Anonymous write vào storage production; public management endpoint có quyền thực thi; external principal có admin access vào account nhạy cảm |
| High | Database chứa dữ liệu nhạy cảm reachable từ Internet; public snapshot có dữ liệu nội bộ; role trust mở rộng và có quyền đọc secret |
| Medium | Public service có auth nhưng thiếu control phụ; resource public không có owner; management port giới hạn ở dải source rộng |
| Low | Public endpoint đã được phê duyệt, data công khai, control và owner đầy đủ nhưng cần review định kỳ |

Mức độ cuối cùng phụ thuộc exploitability, data, identity, compensating controls và business context. Không gán severity chỉ theo loại resource.

## 23. Remediation và containment

Biện pháp xử lý cần phù hợp với path:

- Thu hồi public ACL/policy hoặc external sharing không cần thiết.
- Thu hẹp security group, firewall, route và ingress.
- Tắt public endpoint hoặc chuyển sang private access path.
- Khóa direct origin access và đưa traffic qua gateway/WAF được duyệt.
- Thu hẹp IAM role/trust policy và revoke credential.
- Xóa hoặc thay thế secret bị lộ; rotate key và token.
- Cô lập resource, snapshot hoặc image có dữ liệu nhạy cảm.
- Bật lại audit logging, flow logging, WAF hoặc security guardrail.
- Cập nhật IaC và policy-as-code để ngăn tái tạo cấu hình sai.
- Gán owner và đặt expiry cho exception cần thiết.

Trước khi thay đổi, đánh giá dependency và availability impact. Nếu exposure critical đang hoạt động, containment có thể cần ưu tiên, nhưng vẫn phải giữ evidence và phối hợp owner/incident commander theo quy trình tổ chức.

## 24. Quy trình xử lý cloud exposure

Quy trình tham khảo:

1. **Detect:** nhận event, drift hoặc finding từ inventory/telemetry.
2. **Enrich:** lấy owner, service, account, region, data label và identity.
3. **Validate:** xác nhận current state, reachability và permission trong scope.
4. **Prioritize:** xác định asset, attack path, severity và thời gian exposure.
5. **Contain:** thu hẹp access, revoke sharing/credential hoặc disable endpoint theo approval/incident process.
6. **Remediate:** sửa policy, network, identity hoặc deployment source.
7. **Prevent recurrence:** cập nhật IaC, guardrail, baseline và change review.
8. **Retest:** xác minh exposure path đã đóng và legitimate traffic còn hoạt động.
9. **Close:** lưu evidence, owner sign-off, residual risk và exception expiry.
10. **Learn:** cập nhật detection rule, inventory coverage và runbook.

## 25. Monitoring control plane và chính hệ thống giám sát

Attacker có thể tìm cách tắt hoặc làm suy giảm telemetry trước khi thay đổi resource.

Giám sát:

- Audit log bị disable hoặc đổi destination.
- Configuration collector/agent bị sửa.
- Security account hoặc monitoring role bị thay đổi.
- API permission của inventory collector bị thu hẹp.
- Event delivery lag, queue backlog hoặc source gap.
- SIEM connector mất heartbeat.
- Retention giảm hoặc storage policy cho phép xóa log.
- Alert rule bị sửa hoặc suppression tăng bất thường.
- Clock skew hoặc timestamp bất thường.

Đặt monitoring cho chính monitoring pipeline. Tách quyền quản trị collector và log storage khỏi workload account khi có thể; ghi audit mọi thay đổi đối với sensor, connector và detection rule.

## 26. Metrics và coverage

Đo hiệu quả bằng cả coverage, tốc độ phát hiện và khả năng xử lý.

Metrics gợi ý:

- Tỷ lệ account/project/subscription đã onboard.
- Tỷ lệ region và resource type có inventory coverage.
- Thời gian từ control-plane change tới detection.
- Inventory freshness và event delivery latency.
- Số public endpoint mới theo ngày/tuần.
- Số critical/high exposure đang mở.
- Mean time to acknowledge, validate và remediate.
- Tỷ lệ finding có owner và data classification.
- Tỷ lệ exception còn hiệu lực và quá hạn.
- Số exposure tái xuất hiện sau remediation.
- Tỷ lệ finding được xác minh bằng current state.
- Tỷ lệ sensor/connector healthy và event gap.

Không tối ưu chỉ theo số lượng alert đóng. Có thể giảm số alert bằng cách suppress sai. Kết hợp metric về coverage, false negative review, exception expiry và recurrence.

## 27. Ví dụ: phát hiện bucket backup bị public

Một team tạo bucket để lưu backup database production. Trong một lần khắc phục lỗi truy cập, policy được nới để cho phép principal rộng đọc object. Thay đổi được thực hiện trực tiếp qua console và không cập nhật IaC.

Monitoring phát hiện:

- Control-plane event cho thấy bucket policy thay đổi.
- Configuration inventory xác nhận policy hiện tại có principal public.
- Data catalog gắn bucket với backup production.
- Resource graph cho thấy bucket thuộc account production và có backup gần đây.
- Audit log xác định actor, timestamp và request/change reference.

Quy trình xử lý:

1. Xác minh bucket ID, owner, policy và data classification.
2. Xác nhận policy public hiện vẫn tồn tại.
3. Đánh giá object scope và khả năng truy cập; không tải nội dung backup để chứng minh.
4. Thu hồi public permission theo incident/change process.
5. Kiểm tra access log và identity telemetry trong khoảng exposure.
6. Rotate credential nếu có bằng chứng secret bị lộ trong backup.
7. Cập nhật IaC, policy-as-code và guardrail để chặn public policy.
8. Retest anonymous access bằng request tối thiểu với object test hoặc policy simulation.
9. Đóng finding khi current policy, access path và preventive control đều được xác minh.

Ví dụ này cho thấy event đơn lẻ cần được enrich với data sensitivity và current state để tạo finding có ưu tiên phù hợp.

## 28. Ví dụ: external role trust mở rộng

Một role trong production được cấu hình để partner assume nhằm đồng bộ dữ liệu. Một thay đổi thêm principal/account khác vào trust policy và bỏ điều kiện audience/subject vốn giới hạn workload.

Monitoring phát hiện:

- Trust policy version mới có principal ngoài allowlist.
- Control-plane event xác định actor thay đổi.
- Effective permission cho thấy role có quyền đọc storage và secret metadata.
- Identity telemetry ghi nhận lần assume role từ account mới.

Response:

- Xác minh partner/account mới có change approval hay không.
- Tạm thời thu hẹp trust policy hoặc revoke session theo incident process.
- Kiểm tra session, token và resource access đã phát sinh.
- Khôi phục condition cụ thể cho issuer, audience, subject và external identity.
- Xác minh role không còn quyền wildcard và resource scope đã giới hạn.
- Thêm test policy và alert cho trust expansion trong tương lai.

## 29. Những hiểu lầm thường gặp

- **“Public IP nghĩa là bị xâm nhập.”** Public addressing là một thuộc tính; cần xác minh listener, policy, identity và impact.
- **“Private subnet là an toàn.”** External sharing, identity và compromised workload vẫn có thể mở đường truy cập.
- **“Một CSPM scan là đủ.”** Cần event-driven detection, periodic reconciliation và telemetry.
- **“Không có traffic nghĩa không reachable.”** Có thể endpoint chưa được sử dụng trong cửa sổ quan sát.
- **“Mọi public resource đều là lỗi.”** Static content hoặc public API có thể được phê duyệt.
- **“Tag public-approved chứng minh đã được duyệt.”** Cần owner, scope và approval record.
- **“Cloud audit log bao phủ mọi hoạt động.”** Cần kiểm tra service/region/account coverage và delivery gap.
- **“Chỉ network exposure mới quan trọng.”** IAM trust, sharing policy và data access cũng tạo exposure.
- **“Đóng alert là đã sửa.”** Phải xác minh current state và preventive control.
- **“Tự động revert mọi drift luôn an toàn.”** Có thể phá incident response hoặc deployment hợp lệ.
- **“Scanner có quyền admin sẽ đầy đủ hơn.”** Collector nên dùng read-only permission tối thiểu và coverage được kiểm chứng.
- **“Không có finding nghĩa không có exposure.”** Có thể thiếu sensor, account, resource type hoặc region.

## 30. Checklist cloud exposure monitoring

- [ ] Đã onboard toàn bộ account/project/subscription và region cần giám sát chưa?
- [ ] Inventory có bao gồm resource ephemeral, managed service và external sharing không?
- [ ] Có thu thập current configuration và control-plane event không?
- [ ] Network flow, DNS, firewall, gateway và load balancer telemetry có coverage phù hợp không?
- [ ] Identity trust, role assumption, service account và permission change có được theo dõi không?
- [ ] Storage, database, snapshot, backup, registry và secret policy có được đánh giá không?
- [ ] Kubernetes, container và serverless endpoint có trong inventory không?
- [ ] DNS/certificate/CDN origin có được đối chiếu với resource owner không?
- [ ] Baseline phân biệt public resource hợp lệ với exposure ngoài ý muốn không?
- [ ] Exposure graph liên kết source, identity, network path và downstream asset không?
- [ ] Detection rule có owner, evidence, confidence, severity và runbook không?
- [ ] Event-driven detection được đối soát bằng periodic reconciliation không?
- [ ] Inventory freshness, API permission, connector health và event gap được giám sát không?
- [ ] Validation dùng read-only API, test identity và synthetic data khi phù hợp không?
- [ ] Finding có owner, SLA, remediation và exception expiry không?
- [ ] Response giữ evidence, kiểm tra access history và retest sau sửa không?
- [ ] Monitoring pipeline và detection rule được bảo vệ khỏi việc bị disable không?
- [ ] Metrics đo coverage, detection latency, remediation time và recurrence không?

## Kết luận

Cloud exposure thay đổi cùng resource, identity, network, data sharing và deployment. Monitoring hiệu quả cần kết hợp inventory hiện tại, control-plane event, network/DNS telemetry, identity relationship và data classification để dựng được đường truy cập tới asset. Baseline, drift detection, alert có context, validation an toàn và response có owner giúp phát hiện sớm cấu hình phơi lộ, ưu tiên đúng rủi ro và ngăn exposure tái xuất hiện. Cần giám sát cả coverage và sức khỏe của chính pipeline để tránh coi dữ liệu thiếu là bằng chứng rằng cloud không có exposure.
