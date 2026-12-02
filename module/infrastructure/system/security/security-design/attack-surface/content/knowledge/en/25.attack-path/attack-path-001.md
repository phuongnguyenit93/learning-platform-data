# Entry point to asset

## Mục tiêu bài học

Sau bài này, bạn có thể lần theo mối liên hệ từ một điểm vào (entry point) đến tài sản (asset) mà nó có thể tác động; lập inventory các entry point bên ngoài và bên trong; xác định asset, owner, dữ liệu, quyền và trust boundary trên từng chặng; mô hình hóa đường tấn công từ request hoặc identity ban đầu đến tài sản có giá trị; đánh giá reachability và điều kiện khai thác; đồng thời ưu tiên xử lý theo tác động, khả năng tiếp cận và blast radius. Bạn cũng sẽ biết cách duy trì bản đồ entry point-to-asset khi hệ thống thay đổi và kiểm thử các đường đi trong phạm vi được phê duyệt.

## 1. Entry point và asset trong attack path

**Entry point** là nơi một actor, request, dữ liệu hoặc luồng điều khiển có thể đi vào một hệ thống hay một miền tin cậy. Entry point có thể công khai trên Internet, chỉ mở trong mạng nội bộ, được cung cấp cho đối tác hoặc chỉ được gọi bởi một workload khác.

**Asset** là thứ tổ chức cần bảo vệ hoặc duy trì. Asset có thể là dữ liệu, identity, service, workload, API, database, storage bucket, secret, control plane, pipeline hoặc năng lực vận hành.

Một attack path mô tả các bước và điều kiện cho phép attacker đi từ điểm xuất phát đến một asset hoặc tác động bảo mật. Quan hệ entry point-to-asset giúp trả lời:

- Attacker có thể bắt đầu ở đâu?
- Entry point nào nhận dữ liệu hoặc identity từ actor đó?
- Request đi qua gateway, service, queue hay trust boundary nào?
- Thành phần nào xử lý hoặc lưu dữ liệu?
- Asset nào có thể bị đọc, sửa, xóa hoặc dùng làm bước pivot?
- Điều kiện nào ngăn hoặc cho phép đường đi đó?
- Ai chịu trách nhiệm kiểm soát từng thành phần?

Ví dụ, một API upload công khai có thể nhận tệp, lưu vào object storage, phát event sang queue, gọi worker phân tích và ghi kết quả vào database. Entry point ban đầu là API upload; các asset liên quan gồm file gốc, bucket, queue, worker identity, parser và database. Một lỗ hổng parser có thể cho phép đi từ tệp đầu vào đến quyền thực thi trong worker, rồi tiếp cận secret hoặc dữ liệu mà worker được phép đọc.

Không phải mọi kết nối đều là attack path có thể khai thác. Bản đồ cần thể hiện điều kiện, quyền, ranh giới tin cậy và bằng chứng để phân biệt đường đi thực tế với giả thuyết.

## 2. Vì sao cần nối entry point với asset?

Inventory entry point riêng lẻ cho biết nơi hệ thống nhận request nhưng chưa cho biết tài sản nào bị ảnh hưởng. Inventory asset riêng lẻ cho biết thứ cần bảo vệ nhưng chưa chỉ ra attacker có thể tiếp cận nó bằng cách nào.

Khi nối hai góc nhìn, đội bảo mật và vận hành có thể:

- Tìm asset nhạy cảm có đường tiếp cận từ Internet hoặc partner network.
- Phát hiện một entry point có quyền truy cập quá rộng vào nhiều asset.
- Nhận diện asset không có owner hoặc không có kiểm soát bảo vệ tương ứng.
- Ưu tiên lỗ hổng theo asset đích và đường đi có thể thực thi.
- Đánh giá tác động của thay đổi route, firewall, IAM, deployment hoặc integration.
- Tìm các điểm pivot từ một service bị xâm nhập sang database, cloud control plane hoặc CI/CD.
- Xác định nơi cần đặt logging, segmentation, authentication và authorization.
- Hỗ trợ incident response bằng cách truy ngược các đường có thể bị ảnh hưởng.

Một entry point public có thể có rủi ro thấp nếu chỉ phục vụ nội dung tĩnh đã tách biệt. Một endpoint nội bộ có thể có rủi ro cao nếu được gọi bởi workload có quyền đọc dữ liệu khách hàng và secret quản trị. Exposure là một thuộc tính quan trọng nhưng không phải yếu tố duy nhất.

## 3. Phân biệt entry point, attack surface, attack vector và attack path

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Entry point | Vị trí request, identity hoặc dữ liệu đi vào | API gateway, VPN, webhook, CI trigger |
| Attack surface | Tập hợp các điểm và thành phần có thể bị tác động | Public API, admin console, cloud IAM, registry |
| Attack vector | Kỹ thuật hoặc cách thức khai thác | Injection, stolen token, SSRF, phishing |
| Attack path | Chuỗi bước nối nguồn đến asset/tác động | Web input → worker → metadata service → cloud secret |
| Asset | Tài sản cần bảo vệ | Customer DB, signing key, source repository |
| Trust boundary | Ranh giới nơi giả định về actor/dữ liệu/quyền thay đổi | Internet-to-gateway, tenant-to-platform, CI-to-production |

Một vector có thể được dùng ở nhiều entry point; một entry point có thể dẫn đến nhiều attack path; một attack path có thể có nhiều vector thay thế. Cần giữ các khái niệm riêng để tránh đếm một endpoint thành nhiều lỗ hổng hoặc bỏ sót đường đi qua thành phần trung gian.

## 4. Xác định phạm vi và actor

Trước khi vẽ đường đi, xác định hệ thống, môi trường, thời điểm và actor được xem xét.

Actor có thể gồm:

- Anonymous Internet user.
- Người dùng đã đăng nhập hoặc tenant member.
- Tenant administrator hoặc platform operator.
- Đối tác gọi API/webhook.
- Service identity hoặc workload trong cluster.
- Developer, build runner hoặc release automation.
- Operator có quyền cloud, network hoặc database.
- Attacker đã chiếm một endpoint hoặc credential.
- Insider hoặc identity bị cấp quyền sai.

Định nghĩa attacker starting position cụ thể. Ví dụ “attacker có thể gửi request Internet không xác thực” khác với “attacker đã chiếm một pod trong namespace ứng dụng” hoặc “attacker có quyền contributor trong repository”. Starting position quyết định entry point và quyền ban đầu.

Phạm vi cần ghi rõ:

- Production, staging, development hoặc lab.
- Cloud account/subscription/project và region.
- Network/VPC/VNet, cluster và namespace.
- Domain, API version và partner integration.
- Tenant/data classification được xem xét.
- Khoảng thời gian inventory và nguồn dữ liệu.
- Thành phần ngoài phạm vi hoặc chưa có bằng chứng.

Không mở rộng kết luận sang môi trường chưa được kiểm tra. Nếu một asset chỉ được quan sát ở staging, không suy luận rằng production có cùng cấu hình.

## 5. Inventory entry point

Entry point cần được khám phá từ nhiều nguồn vì một endpoint có thể được expose bởi gateway, ingress, load balancer, service mesh, serverless trigger hoặc cấu hình runtime.

| Nhóm entry point | Ví dụ | Dữ liệu/bằng chứng cần thu thập |
|---|---|---|
| Web/API | Domain, route, GraphQL, gRPC | Host, method, path, auth, audience, owner |
| Network | Public IP, port, VPN, peering | Listener, protocol, source range, firewall rule |
| Identity | SSO, OAuth callback, federation | Issuer, redirect URI, client, MFA, trust mapping |
| File/data | Upload, import, export, signed URL | Format, size, parser, storage destination |
| Integration | Webhook, partner API, SaaS connector | Producer identity, signature, scope, retry behavior |
| Messaging | Queue, topic, event subscription | Producer, consumer, schema, tenant context |
| Operations | Admin console, SSH, bastion, support tool | Access group, MFA, approval, audit |
| Development | Git, CI trigger, package registry | Actor, branch/ref, token scope, runner trust |
| Cloud control plane | Management API, metadata endpoint | Principal, role, network path, resource scope |
| Device/edge | IoT gateway, agent, management channel | Device identity, enrollment, update channel |

Mỗi entry point cần một định danh ổn định và owner. Không chỉ lưu hostname; ghi route, method, listener, account/project, environment và service đích để có thể nối với asset inventory.

### 5.1. Nguồn khám phá

Kết hợp:

- DNS zone, certificate transparency nội bộ và domain inventory được phép.
- Cloud asset inventory, load balancer, API gateway và firewall configuration.
- Kubernetes ingress/service, service mesh và workload manifest.
- API specification, route registry và application source.
- Identity provider application, OAuth client và SSO configuration.
- CI/CD pipeline, repository webhook và package registry.
- Queue/topic subscription, event schema và integration catalog.
- Runtime flow log, access log, WAF log và service telemetry.
- CMDB, architecture diagram, owner catalog và change record.

Nguồn scan mạng chỉ là một phần. Nó có thể không thấy route yêu cầu xác thực, endpoint serverless, queue consumer hoặc đường đi chỉ xuất hiện khi có một workflow cụ thể.

### 5.2. Kiểm tra tính hiện hành

Ghi timestamp, source và confidence cho mỗi quan sát. DNS record cũ, IP ephemeral hoặc log lịch sử có thể khiến inventory nhầm endpoint đã ngừng hoạt động với endpoint đang chạy. Xác minh trạng thái hiện tại bằng cấu hình authoritative hoặc kiểm tra được phê duyệt.

## 6. Inventory asset và giá trị cần bảo vệ

Asset inventory cần phản ánh cả tài sản kỹ thuật và tài sản thông tin.

Nhóm asset:

- **Data:** customer record, PII, payment data, source code, audit log, backup.
- **Identity:** user account, service account, workload identity, signing key, session.
- **Application:** web service, API, worker, serverless function, admin console.
- **Infrastructure:** VM, container, cluster, network, load balancer, DNS.
- **Storage:** database, object bucket, file share, search index, cache.
- **Control plane:** cloud IAM, Kubernetes API, secret manager, deployment controller.
- **Supply chain:** repository, build runner, artifact, registry, dependency mirror.
- **Business capability:** payment, identity lifecycle, tenant provisioning, production deployment.

Một asset record nên có:

| Trường | Mục đích |
|---|---|
| Asset ID/name | Định danh ổn định |
| Asset type | Data, identity, service, infrastructure hoặc capability |
| Environment/location | Production, region, account, cluster, namespace |
| Owner/custodian | Người hoặc team chịu trách nhiệm |
| Business purpose | Chức năng và dependency chính |
| Data classification | Public, internal, confidential, restricted |
| Criticality | Tác động khi mất confidentiality, integrity hoặc availability |
| Identity/permissions | Principal, role, credential và privilege |
| Network exposure | Public, private, partner, isolated |
| Dependencies | Service, queue, database, API và third party |
| Security controls | Auth, segmentation, encryption, monitoring, backup |
| Lifecycle | Active, planned, deprecated, retired |
| Evidence/last verified | Nguồn và thời điểm kiểm tra |

Không gán criticality chỉ dựa trên tên hệ thống. Xem xét dữ liệu, khả năng ảnh hưởng hoạt động kinh doanh, regulatory obligation và khả năng khôi phục.

## 7. Xác định owner và trách nhiệm

Một đường đi chỉ hữu ích nếu biết ai có thể xác nhận cấu hình và xử lý rủi ro ở từng chặng.

Phân biệt:

- **Business owner:** chịu trách nhiệm về mục đích, dữ liệu và tác động kinh doanh.
- **Technical owner:** quản lý service, cấu hình và thay đổi.
- **Data owner/steward:** phân loại dữ liệu và phê duyệt cách sử dụng.
- **Platform owner:** quản lý gateway, cluster, cloud account hoặc shared service.
- **Security control owner:** vận hành policy, detection hoặc control cụ thể.
- **Third-party owner:** quản lý quan hệ và cam kết với vendor/partner.

Một asset có thể có nhiều vai trò owner. Ghi rõ ai chịu trách nhiệm xử lý finding, ai phê duyệt exception và ai xác nhận remediation. Asset không có owner là dấu hiệu governance gap và có thể làm chậm phản ứng khi phát hiện attack path.

## 8. Nối entry point với asset

Quan hệ cơ bản có thể biểu diễn như một đồ thị:

```mermaid
flowchart LR
    A[External actor] --> E[Entry point: public API]
    E --> G[Gateway / authentication]
    G --> S[Application service]
    S --> Q[Message queue]
    Q --> W[Worker identity]
    W --> D[(Customer database)]
    W --> K[Secret manager]
    D --> X[Customer data asset]
    K --> Y[Service credential asset]
```

Đồ thị có thể dùng node cho actor, entry point, component, identity, trust boundary và asset; edge biểu diễn request, data flow, control flow, authentication, authorization hoặc privilege assumption.

Với mỗi edge, ghi:

- Source và destination.
- Protocol hoặc cơ chế truyền.
- Direction và trigger.
- Principal/caller identity.
- Credential hoặc trust relationship.
- Data type/classification.
- Permission cần thiết.
- Security control tại điểm chuyển.
- Evidence và confidence.

Không nối hai node chỉ vì chúng cùng một sơ đồ kiến trúc. Cần bằng chứng cấu hình, code, flow log hoặc owner xác nhận để chứng minh quan hệ.

## 9. Trust boundary trên từng chặng

Trust boundary xuất hiện khi request hoặc dữ liệu chuyển giữa hai miền có giả định bảo mật khác nhau.

Ví dụ:

- Internet client → public gateway.
- Gateway → private application service.
- Application namespace → data namespace.
- Tenant A context → shared platform service.
- SaaS vendor → internal integration.
- Developer-controlled repository → protected build pipeline.
- Build runner → artifact registry.
- Workload identity → cloud control plane.
- Production service → third-party API.

Tại mỗi boundary, kiểm tra:

- Caller được xác thực bằng cơ chế nào?
- Identity được truyền và xác minh ra sao?
- Request có authorization theo resource/action không?
- Dữ liệu được validate, normalize và classify chưa?
- Kênh truyền có integrity/confidentiality phù hợp không?
- Network policy có giới hạn nguồn và đích không?
- Secret có được cấp đúng scope và thời hạn không?
- Logging có đủ điều tra nhưng không lộ credential không?
- Failure có fail closed hoặc degraded mode được kiểm soát không?

Private network không tự động tạo trust. Một pod nội bộ có thể bị chiếm; một service partner có thể bị cấu hình sai; một runner có thể thực thi code từ pull request không đáng tin.

## 10. Reachability: asset có thực sự tiếp cận được không?

Reachability mô tả khả năng một actor đi đến một asset thông qua các đường mạng, ứng dụng, identity và policy hiện có.

Đánh giá reachability cần phân biệt:

- **Network reachability:** có route, DNS, port, firewall và listener cho phép kết nối không?
- **Application reachability:** request có match route và được xử lý không?
- **Identity reachability:** actor có thể có credential hoặc identity cần thiết không?
- **Authorization reachability:** principal có quyền cần thiết không?
- **Data reachability:** thao tác có thể đọc/ghi asset hoặc chỉ truy cập metadata?
- **Execution reachability:** dữ liệu đầu vào có đến component xử lý nguy hiểm như parser, template engine hoặc command runner không?

Một database không public có thể vẫn reachable qua API service có quyền rộng. Một metadata endpoint có thể không mở từ Internet nhưng reachable từ workload bị SSRF. Một secret manager có thể chỉ accessible bằng workload identity; nếu attacker chiếm pod và lấy được identity đó, đường đi có thể xuất hiện.

Ghi riêng từng điều kiện cần có. Không đánh dấu “unreachable” chỉ vì không có public IP; cũng không đánh dấu “reachable” chỉ vì hai service nằm cùng VPC.

## 11. Từ entry point đến tài sản: xây dựng attack path

Một attack path thường gồm:

1. Starting position hoặc actor.
2. Entry point nhận request, credential hoặc dữ liệu.
3. Vulnerability, misconfiguration hoặc trust assumption có thể bị lạm dụng.
4. Component trung gian xử lý request hoặc cấp identity.
5. Privilege/identity chuyển tiếp.
6. Asset đích hoặc tác động bảo mật.

Ví dụ tổng quát:

```text
Anonymous client
  -> Public image-import API
  -> File parser processes attacker-controlled archive
  -> Worker execution context is compromised
  -> Worker service identity can read shared secret
  -> Secret enables access to customer database
  -> Confidentiality impact across multiple tenants
```

Đây là giả thuyết attack path. Cần xác minh parser exposure, khả năng thực thi, quyền thực tế của worker, phạm vi secret và database policy. Nếu một điều kiện không tồn tại, đường đi phải được sửa hoặc đánh dấu không khả thi.

### 11.1. Attack path có điều kiện

Một số đường cần nhiều điều kiện kết hợp, ví dụ attacker cần account partner hợp lệ, quyền gọi webhook và khả năng kiểm soát payload. Ghi từng điều kiện, nguồn chứng minh và khả năng đạt được. Không gộp các giả định thành một câu “attacker có thể truy cập”.

### 11.2. Alternative path

Một asset có thể có nhiều đường vào: API, background worker, admin console, database integration hoặc cloud control plane. Ghi các path riêng và xác định control dùng chung. Nếu nhiều path cùng dựa trên một service identity rộng, identity đó có thể là điểm tập trung rủi ro.

## 12. Các loại entry point và đường đi điển hình

### 12.1. Web và API

Đường đi có thể là browser/mobile → CDN/WAF → API gateway → application route → service → database. Kiểm tra route, method, authentication, object authorization, request validation, rate limit và cache behavior.

Các điểm dễ bỏ sót gồm API version cũ, debug route, GraphQL resolver, file upload, WebSocket, health/admin endpoint và direct backend access không qua gateway.

### 12.2. Network và remote access

Đường đi có thể là Internet/VPN → bastion/remote access gateway → management network → host/cluster control plane. Kiểm tra source range, MFA, device posture, just-in-time access, session recording và quyền sau khi kết nối.

Một firewall rule cho phép kết nối chỉ chứng minh network path; vẫn cần xác định identity và quyền trên host hoặc control plane.

### 12.3. Identity và federation

Đường đi có thể là user → IdP login/callback → token issuance → API resource server → privileged operation. Kiểm tra redirect URI, issuer, audience, signing key, MFA, token lifetime, group/role mapping và revocation.

### 12.4. File và data import

Đường đi có thể là upload endpoint → object storage → event → parser/worker → database/search. Kiểm tra file type thực tế, decompression, archive traversal, parser version, resource limit, malware scanning, worker identity và quarantine.

### 12.5. Messaging và webhook

Đường đi có thể là partner webhook → signature validation → queue → consumer → business service. Kiểm tra producer authentication, replay protection, schema, tenant context, idempotency, retry và dead-letter handling.

### 12.6. CI/CD và software supply chain

Đường đi có thể là pull request → workflow trigger → runner → secret/token → artifact → registry → deployment identity → production workload. Kiểm tra branch/ref trust, approval, runner isolation, token permission, artifact provenance và deploy gate.

### 12.7. Cloud control plane

Đường đi có thể là compromised workload → workload identity → cloud API → secret/storage/IAM resource. Kiểm tra role assignment, token audience, metadata access, permission scope, network boundary và audit.

## 13. Identity và privilege trên attack path

Attack path không chỉ là kết nối mạng. Identity và privilege thường quyết định attacker có thể làm gì sau khi vào một component.

Với mỗi chặng, ghi:

- Principal hiện tại và nguồn cấp identity.
- Credential loại gì, scope và thời hạn.
- Có impersonation, delegation hoặc token exchange không?
- Role/permission nào được sử dụng?
- Có quyền đọc secret, database, artifact hoặc cloud API không?
- Quyền có tenant/resource scope hay là wildcard?
- Identity được rotate/revoke như thế nào?
- Có audit và detection cho hành động nhạy cảm không?

Một service có thể không public nhưng có quyền đọc nhiều bucket và gọi IAM API. Nếu attacker chiếm được service đó, privilege của workload có thể mở rộng attack path đến các asset khác. Vì vậy, cần xem xét quyền của component trung gian, không chỉ quyền của actor ban đầu.

## 14. Data flow và mức nhạy cảm của asset

Khi request đi qua hệ thống, dữ liệu có thể được sao chép, biến đổi, lưu tạm hoặc ghi log. Nối entry point với asset cần theo dõi cả luồng dữ liệu.

Ghi nhận:

- Dữ liệu đầu vào và nguồn gốc.
- Validation, parsing, transformation và enrichment.
- Data classification và tenant ownership.
- Nơi lưu tạm, cache, queue và backup.
- Data export, replication và third-party transfer.
- Encryption in transit/at rest và key ownership.
- Retention/deletion policy.
- Logging/redaction và telemetry sink.

Một endpoint trả về dữ liệu ít nhạy cảm có thể kích hoạt job export chứa dữ liệu restricted. Asset đích phải được đánh giá theo nội dung cuối cùng và quyền thực tế, không chỉ theo response đầu tiên.

## 15. Phân biệt đường đi kỹ thuật và đường đi nghiệp vụ

Đường đi kỹ thuật mô tả request, protocol, process, identity và storage. Đường đi nghiệp vụ mô tả chức năng và tác động như thanh toán, cấp quyền, hoàn tiền, export hoặc thay đổi cấu hình.

Hai góc nhìn cần liên kết:

- API `POST /refund` là entry point kỹ thuật.
- Quy trình refund là capability nghiệp vụ.
- Payment ledger và customer balance là asset.
- Payment service identity và approval workflow là trust/authorization controls.

Một attack path có thể không đọc dữ liệu nhưng thay đổi trạng thái nghiệp vụ. Vì vậy, asset không chỉ là database; business capability và integrity của giao dịch cũng cần được bảo vệ.

## 16. Attack graph và biểu diễn dữ liệu

Attack graph giúp mô tả node, edge và điều kiện để đi từ starting point đến asset. Có thể dùng sơ đồ đơn giản, graph database hoặc attack-path management tool.

Một node có thể có các thuộc tính:

- ID, loại node và tên.
- Environment/account/region.
- Owner và criticality.
- Exposure và trust zone.
- Identity/privilege.
- Vulnerability/misconfiguration liên quan.
- Evidence, timestamp và confidence.

Một edge có thể có:

- Source/destination node.
- Quan hệ: connects-to, invokes, authenticates-to, assumes-role, reads, writes, publishes-to hoặc deploys-to.
- Protocol/trigger.
- Principal và permission.
- Data classification.
- Guard/control tại boundary.
- Evidence và điều kiện khai thác.

Không để sơ đồ trở thành danh sách mọi kết nối. Tập trung vào các quan hệ ảnh hưởng đến reachability, privilege, data flow và asset impact.

## 17. Đánh giá exposure và attack path priority

Không nên ưu tiên chỉ theo số lượng entry point hoặc CVSS của một component. Cần xem toàn bộ đường đi.

Yếu tố ưu tiên:

- Exposure của entry point: public, partner, internal, privileged.
- Mức độ dễ tiếp cận và điều kiện cần để khai thác.
- Authentication/authorization strength.
- Số trust boundary bị vượt qua.
- Privilege của component trung gian.
- Asset criticality và data classification.
- Confidentiality, integrity và availability impact.
- Blast radius: số tenant, service, account hoặc workload.
- Exploit maturity và dấu hiệu khai thác thực tế.
- Khả năng phát hiện và khôi phục.
- Owner và thời gian cần để remediation.

Một entry point có nhiều CVE nhưng không có đường tới asset quan trọng có thể thấp hơn một đường ngắn từ public API đến secret quản trị. Ngược lại, một đường nhiều bước nhưng phụ thuộc giả định chưa được chứng minh không nên xếp hạng như exploit đã xác nhận.

### 17.1. Chấm điểm có giải thích

Có thể dùng thang điểm nội bộ cho exposure, exploitability, privilege, asset criticality và blast radius. Ghi rõ trọng số và lý do. Không trình bày điểm tổng như sự thật khách quan; nó là công cụ sắp xếp để reviewer hiểu và điều chỉnh.

### 17.2. Confidence

Gắn mức confidence cho từng edge/path:

- **Confirmed:** được chứng minh bằng config, code, flow hoặc test được phép.
- **Strongly supported:** nhiều nguồn độc lập hỗ trợ nhưng chưa kiểm chứng runtime đầy đủ.
- **Hypothesis:** hợp lý về mặt kỹ thuật nhưng còn giả định.
- **Disproved:** có bằng chứng control hoặc kiến trúc khiến đường đi không khả thi trong scope hiện tại.

Confidence không thay severity. Một path có tác động rất lớn nhưng confidence thấp cần được xác minh nhanh; một path confirmed có tác động thấp vẫn cần quản lý theo policy.

## 18. Các mẫu attack path thường gặp

| Starting point | Đường đi trung gian | Asset/tác động có thể có |
|---|---|---|
| Public upload API | Parser → worker identity | File, secret, database |
| Public web route | App vulnerability → service role | Customer data, internal API |
| Stolen user session | Admin route → privilege escalation | IAM, tenant configuration |
| Compromised pod | Workload identity → cloud API | Secret store, object storage |
| Malicious pull request | CI workflow → runner token | Source repository, artifact registry |
| Partner webhook | Queue → privileged consumer | Business record, payment workflow |
| VPN account | Bastion → management network | Host, cluster control plane |
| DNS/domain control | Traffic redirection → credential capture | User session, service integration |
| Exposed search endpoint | Query/aggregation → index | Customer metadata and records |
| Misconfigured backup share | Storage access → restore credentials | Backup data and recovery system |

Các mẫu này là gợi ý khám phá, không khẳng định hệ thống cụ thể có lỗ hổng. Cần xác minh từng component và permission.

## 19. Controls để cắt attack path

Có thể giảm rủi ro bằng cách loại bỏ entry point, giảm quyền, thêm boundary enforcement hoặc giảm giá trị asset có thể tiếp cận.

### 19.1. Giảm exposure

- Đóng listener, route hoặc integration không còn cần.
- Giới hạn source network và protocol.
- Tách management plane khỏi public application plane.
- Đặt API sau gateway/WAF phù hợp.
- Loại bỏ debug/admin endpoint khỏi production public surface.

### 19.2. Xác thực và phân quyền

- Xác thực caller ở mỗi service boundary phù hợp.
- Dùng workload identity và credential ngắn hạn.
- Áp dụng least privilege cho service account.
- Kiểm tra quyền trên từng object, action và tenant.
- Giới hạn token audience, scope và delegation.

### 19.3. Segmentation và egress control

- Hạn chế east-west traffic theo service dependency.
- Chặn workload truy cập metadata/control plane không cần thiết.
- Áp dụng egress allowlist cho third-party integration.
- Tách build runner, production workload và management network.
- Giảm đường pivot giữa namespace/account.

### 19.4. Bảo vệ dữ liệu và secret

- Phân loại dữ liệu và giới hạn export.
- Mã hóa dữ liệu và quản lý key riêng.
- Không lưu secret trong image, log hoặc artifact không bảo vệ.
- Tách bucket/index/cache theo tenant hoặc access scope.
- Giới hạn backup access và kiểm tra restore path.

### 19.5. Detection và recovery

- Ghi audit cho identity, permission và data access.
- Giám sát flow bất thường và privilege escalation.
- Đặt alert cho public exposure mới và ownerless asset.
- Duy trì revoke, isolate, rotate và restore runbook.
- Retest attack path sau khi remediation.

Một control chỉ được coi là cắt path khi nó được enforcement ở đúng edge và có bằng chứng. Ví dụ, thêm WAF rule không cắt đường gọi backend trực tiếp nếu backend vẫn public.

## 20. Attack path trong cloud và container

Cloud và container có nhiều control plane, identity và dynamic endpoint. Một đường đi có thể bắt đầu từ ứng dụng rồi pivot qua workload identity.

Kiểm tra:

- Public load balancer, ingress, API gateway và serverless trigger.
- Security group, firewall, route table và private endpoint.
- Instance metadata service và workload identity federation.
- Kubernetes API, service account, RBAC, admission controller và node access.
- Secret manager, KMS, object storage và database IAM.
- CI/CD deployment identity và artifact registry.
- Cross-account role assumption và trust policy.
- Control-plane audit và network flow log.

Đừng chỉ ghi “pod có quyền cloud”. Ghi service account, federated subject, role, audience, permission cụ thể và resource scope. Xác định attacker có thể kiểm soát pod, gọi metadata endpoint hay lấy token theo điều kiện nào.

## 21. Attack path qua CI/CD và supply chain

Pipeline có thể là entry point vào production dù không có public API runtime. Một pull request hoặc package release có thể kích hoạt workflow và tạo artifact được tin cậy.

Đường đi mẫu:

```text
Untrusted contribution
  -> CI workflow trigger
  -> Runner executes build steps
  -> Token or secret becomes accessible
  -> Artifact is produced and published
  -> Deployment pipeline trusts the artifact
  -> Production workload receives the change
```

Kiểm tra:

- Ai có thể trigger workflow và từ branch/ref nào?
- Workflow có chạy code untrusted với secret hoặc write token không?
- Runner có ephemeral/isolation phù hợp không?
- Action/dependency có được pin và verify không?
- Artifact có provenance, signature và digest không?
- Promotion/deploy có approval và environment protection không?
- Build identity có quyền vượt quá repository/environment cần thiết không?

## 22. Attack path qua third party và partner

Partner API, webhook và SaaS connector mở một trust relationship ngoài tổ chức.

Ghi nhận:

- Partner identity và owner nội bộ.
- Credential, certificate, webhook signing key và rotation.
- IP/network dependency nếu có.
- Scope dữ liệu và operation được phép.
- Request validation, replay/idempotency và rate limit.
- Queue/worker consumer và downstream asset.
- Data residency, retention và deletion obligation.
- Incident notification và revocation process.

Không xem IP allowlist là xác thực đầy đủ; partner network có thể thay đổi hoặc bị chiếm. Xác minh chữ ký, identity và quyền theo từng operation.

## 23. Asset dependency và blast radius

Một asset có thể được nhiều entry point và service dùng chung. Ví dụ secret manager, identity provider, DNS, package registry hoặc central database có thể nằm trên nhiều attack path.

Đánh giá blast radius bằng:

- Số service/workload phụ thuộc asset.
- Số tenant/customer có dữ liệu tại asset.
- Số credential hoặc key có thể truy cập từ asset.
- Số account/region/environment có trust relationship.
- Mức độ quyền mà asset có thể cấp hoặc đại diện.
- Khả năng lan truyền từ một component sang các component khác.

Shared service có thể là điểm tập trung rủi ro. Ưu tiên segmentation, scoped identity, per-tenant controls, rate limit và recovery plan cho các asset có nhiều dependency.

## 24. Bằng chứng và chất lượng dữ liệu

Attack path cần bằng chứng có thể truy vết. Mỗi quan hệ nên trỏ tới nguồn, timestamp và người xác nhận.

Ví dụ evidence:

- Gateway route config chứng minh hostname/method/path.
- IAM policy chứng minh principal có permission.
- Firewall/security group chứng minh network path.
- Service manifest chứng minh workload identity và dependency.
- Database query/config chứng minh tenant/data scope.
- Flow log chứng minh kết nối quan sát được trong khoảng thời gian.
- Access log chứng minh request đã xảy ra.
- Test report chứng minh một điều kiện được kiểm tra trong scope.
- Owner confirmation giải thích business dependency.

Phân biệt cấu hình cho phép với kết nối quan sát được. Không thấy traffic trong log không chứng minh đường đi không tồn tại; có thể traffic chưa phát sinh hoặc logging chưa bao phủ. Tương tự, cấu hình firewall mở không chứng minh ứng dụng có listener hoặc request được authorization.

Ghi evidence ID hoặc đường dẫn tham chiếu trong hệ thống quản lý phù hợp; không chép secret, token hoặc dữ liệu khách hàng vào sơ đồ.

## 25. Quy trình xây dựng bản đồ entry point-to-asset

1. **Chốt scope:** xác định environment, account, network, application, tenant và actor.
2. **Thu thập entry point:** lấy route, listener, identity entry, integration, queue trigger và CI trigger từ nguồn authoritative.
3. **Thu thập asset:** lập inventory data, identity, service, infrastructure, control plane và supply chain.
4. **Xác nhận owner:** gắn business/technical/data owner cho từng asset và entry point.
5. **Xác định trust boundary:** đánh dấu mọi nơi identity, network zone hoặc data classification thay đổi.
6. **Nối dependency:** dùng config, code, API contract, flow log và owner confirmation để tạo edge.
7. **Gắn identity và permission:** ghi principal, credential, role, scope và privilege trên từng edge.
8. **Theo dõi data flow:** xác định dữ liệu vào, biến đổi, lưu, export và retention.
9. **Xây dựng attack path:** chọn starting position và nối đến asset/tác động theo điều kiện rõ ràng.
10. **Đánh giá reachability:** xác minh network, application, identity, authorization và data reachability.
11. **Đánh giá confidence:** phân loại confirmed, supported, hypothesis hoặc disproved.
12. **Ưu tiên:** xem exposure, exploitability, asset criticality, privilege và blast radius.
13. **Chọn control:** cắt edge, giảm privilege, đóng entry point hoặc tăng detection.
14. **Gán remediation owner:** đặt thời hạn và bằng chứng hoàn thành.
15. **Retest và cập nhật:** xác minh path đã bị cắt hoặc rủi ro đã giảm; cập nhật graph/inventory.

## 26. Kiểm thử attack path có kiểm soát

Kiểm thử cần có phạm vi, starting position, asset, identity và side effect được phép. Không tự ý pivot vào production, lấy secret thật hoặc truy cập dữ liệu tenant ngoài phạm vi.

Quy trình tham khảo:

1. Xác nhận entry point, asset đích, environment, owner và thời gian kiểm thử.
2. Dùng test identity hoặc sandbox phù hợp với starting position.
3. Xác minh network/application reachability bằng phương pháp được phê duyệt.
4. Kiểm tra authentication và authorization ở từng boundary.
5. Dùng synthetic resource/data để xác minh object/tenant isolation.
6. Kiểm tra quyền của service trung gian qua policy review hoặc test identity.
7. Kiểm tra queue, worker, storage và downstream call bằng test event.
8. Không truy xuất secret thật; dùng canary secret hoặc marker không có quyền thực tế.
9. Ghi lại log, trace và evidence ID.
10. Xác minh control chặn path hoạt động ở đúng edge.
11. Đánh giá false positive/false negative của detection.
12. Dọn test artifact, revoke test credential và xác nhận trạng thái môi trường.

Nếu một path có thể dẫn đến tác động nghiêm trọng, có thể xác minh từng điều kiện bằng config review hoặc test cô lập thay vì thực hiện toàn bộ exploit chain trên production.

## 27. Ghi nhận finding và kế hoạch remediation

Một finding attack path nên có:

- Path ID và tên dễ nhận biết.
- Starting actor/position.
- Entry point và exposure.
- Các node/edge theo thứ tự.
- Asset đích và classification/criticality.
- Identity/permission tại mỗi chặng.
- Vulnerability, misconfiguration hoặc trust assumption.
- Điều kiện khai thác và confidence.
- Tác động CIA và blast radius.
- Evidence source/timestamp.
- Control hiện có và khoảng trống.
- Owner, remediation action và due date.
- Retest result và trạng thái path.

| Khoảng trống | Tác động | Hướng xử lý |
|---|---|---|
| Entry point không có owner | Không ai chịu trách nhiệm xử lý | Gán owner và lifecycle |
| Public route đi thẳng backend | Bypass gateway controls | Private backend path và auth tại service |
| Service identity có quyền wildcard | Pivot tới nhiều asset | Least privilege và scoped role |
| Queue worker tin tenant từ payload | Cross-tenant side effect | Producer validation và ownership check |
| Build runner có production secret | PR compromise dẫn tới production | Runner isolation và short-lived identity |
| Shared cache/storage thiếu tenant scope | Rò rỉ dữ liệu chéo tenant | Tenant-aware key/policy |
| Không có evidence cho dependency | Đánh giá reachability sai | Thu thập config/flow và owner confirmation |
| Asset critical không có monitoring | Phát hiện chậm | Audit, alert và response runbook |

Remediation có thể cắt path ở nhiều điểm. Ưu tiên control bền vững và giảm blast radius; không chỉ vá một node nếu các entry point khác vẫn dẫn đến cùng asset.

## 28. Theo dõi thay đổi và attack-path drift

Bản đồ entry point-to-asset sẽ nhanh lỗi thời nếu không được cập nhật theo thay đổi hệ thống.

Theo dõi:

- Domain, DNS, certificate, public IP và listener mới.
- API route, method, version và gateway backend thay đổi.
- Firewall, route table, peering, VPN và ingress policy.
- IAM role, trust policy, service account và token audience.
- Database, bucket, cache, search index và data classification.
- Queue/topic, producer, consumer và event schema.
- CI trigger, runner, secret scope, artifact và deployment identity.
- Third-party integration, webhook và partner permission.
- Asset owner, lifecycle, tenant mapping và business criticality.
- Vulnerability/advisory và exploit status ảnh hưởng node trên path.
- Control thay đổi, bị disable hoặc hết hiệu lực.

Có thể tự động tạo change event khi phát hiện route public mới, IAM wildcard mới hoặc asset chưa có owner. Nhưng cần review để loại false positive và gắn thay đổi với deployment/change ticket.

Đặt chu kỳ review theo criticality và tốc độ thay đổi. Public-facing service, cloud control plane và CI/CD nên được cập nhật thường xuyên hơn asset ít thay đổi.

## 29. Chỉ số quản lý

Một số chỉ số hữu ích:

- Tỷ lệ entry point có owner, access class và last-verified date.
- Tỷ lệ asset critical có owner và classification.
- Số attack path confirmed tới asset critical.
- Số path có starting point Internet hoặc partner.
- Số path phụ thuộc service identity quyền rộng.
- Số asset critical không có monitoring hoặc recovery owner.
- Thời gian từ thay đổi exposure đến khi inventory cập nhật.
- Thời gian từ phát hiện path đến remediation và retest.
- Tỷ lệ edge có evidence và confidence được ghi nhận.
- Số path bị cắt bởi remediation đã xác minh.
- Số exception còn hiệu lực và ngày hết hạn.

Không tối ưu chỉ số bằng cách xóa path khỏi graph hoặc hạ criticality. Metric phải phản ánh trạng thái thật và giữ lịch sử thay đổi.

## 30. Những hiểu lầm thường gặp

- **“Entry point chỉ là public port.”** Webhook, queue, identity federation, CI trigger và admin tool cũng là entry point.
- **“Asset chỉ là server/database.”** Identity, secret, data, pipeline và business capability cũng là asset.
- **“Không có public IP nghĩa là không reachable.”** Có thể đi qua API, worker, VPN hoặc workload identity.
- **“Có kết nối nghĩa là có quyền.”** Network reachability không chứng minh authorization.
- **“Không thấy traffic nghĩa là không có path.”** Logging có thể thiếu hoặc workflow chưa chạy.
- **“Một lỗ hổng tương đương một attack path.”** Path cần starting position, các bước và điều kiện tới asset.
- **“Sơ đồ kiến trúc là bằng chứng runtime.”** Cần đối chiếu config, code, telemetry và owner.
- **“WAF chặn mọi đường vào.”** Backend direct access hoặc queue/worker path có thể bypass WAF.
- **“Internal service đáng tin.”** Workload nội bộ có thể bị chiếm hoặc dùng sai quyền.
- **“Điểm CVSS cao nhất luôn là ưu tiên cao nhất.”** Asset đích, exposure, privilege và blast radius quyết định bối cảnh.
- **“Một lần scan đủ cho inventory.”** Endpoint và dependency thay đổi liên tục.
- **“Đã vá node đầu tiên là path biến mất.”** Có thể còn alternative path tới cùng asset.

## 31. Checklist entry point-to-asset review

- [ ] Scope, environment, actor và starting position được xác định rõ chưa?
- [ ] Đã inventory web/API, network, identity, file, messaging, operations, CI/CD và cloud entry point chưa?
- [ ] Entry point có ID, owner, exposure, route/listener và last-verified evidence chưa?
- [ ] Asset inventory bao gồm data, identity, service, infrastructure, control plane và supply chain chưa?
- [ ] Asset có owner, classification, criticality, lifecycle và dependency không?
- [ ] External ID, principal, credential và permission được ghi ở từng chặng chưa?
- [ ] Trust boundary và control tại mỗi boundary đã được đánh dấu chưa?
- [ ] Network, application, identity, authorization và data reachability được phân biệt chưa?
- [ ] Attack path có starting point, edge, điều kiện và asset đích rõ ràng chưa?
- [ ] Các edge có evidence, timestamp và confidence không?
- [ ] Đã xem xét alternative path và shared dependency chưa?
- [ ] Asset đích có thể bị đọc, sửa, xóa hoặc dùng làm pivot theo quyền thực tế không?
- [ ] Ưu tiên đã xét exposure, exploitability, asset criticality và blast radius chưa?
- [ ] Control remediation cắt đúng edge và không để backend/alternate path bypass chưa?
- [ ] Kiểm thử dùng identity/dữ liệu giả và nằm trong scope được phê duyệt chưa?
- [ ] Detection, audit, incident response và recovery được gắn với asset chưa?
- [ ] Change monitoring cập nhật route, IAM, network, data và owner drift chưa?
- [ ] Finding có owner, due date, evidence và retest result chưa?

## Kết luận

Nối entry point với asset giúp biến inventory rời rạc thành bản đồ đường đi mà attacker có thể sử dụng. Bản đồ có giá trị khi xác định rõ actor ban đầu, entry point, trust boundary, identity, permission, data flow, component trung gian và asset đích; đồng thời gắn bằng chứng và confidence cho từng quan hệ. Khi ưu tiên theo reachability, asset criticality và blast radius, tổ chức có thể chọn control cắt đúng đường tấn công, giảm quyền của thành phần trung gian và duy trì bản đồ theo thay đổi thực tế.
