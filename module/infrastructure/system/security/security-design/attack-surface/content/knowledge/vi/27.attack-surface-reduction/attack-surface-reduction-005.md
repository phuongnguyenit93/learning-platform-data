# Close unused management path

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích management path và phân biệt đường quản trị với data plane phục vụ nghiệp vụ.
- Inventory endpoint, port, protocol, account, route và công cụ có khả năng quản trị hệ thống.
- Nhận diện đường quản trị không còn owner, không còn mục đích hoặc không còn được sử dụng.
- Đánh giá dependency và rủi ro vận hành trước khi đóng một management path.
- Lập kế hoạch disable/decommission an toàn theo từng lớp network, identity, DNS, certificate, secret và application.
- Thu hồi quyền, credential, trust relationship và access grant liên quan.
- Duy trì break-glass và khả năng phục hồi mà không giữ lại đường quản trị thường trực quá rộng.
- Xác minh không còn route thay thế, listener, account hoặc automation sử dụng đường đã đóng.
- Theo dõi configuration drift, shadow management path và thay đổi làm đường cũ xuất hiện trở lại.
- Ghi evidence, rollback condition và owner cho quá trình đóng management path.

## 1. Management path là gì?

**Management path** là đường truy cập cho phép người hoặc workload quản trị, cấu hình, giám sát, triển khai, khôi phục hoặc thay đổi trạng thái của hệ thống. Đường này có thể đi qua admin API, remote shell, VPN, bastion, cloud console, Kubernetes API, hypervisor console, database management interface, CI/CD controller, backup console hoặc out-of-band management network.

Management path thường có quyền cao hơn data plane. Nếu bị lộ hoặc bị sử dụng trái phép, attacker có thể thay đổi cấu hình, tạo credential, triển khai code, tắt logging, đọc dữ liệu hoặc chiếm quyền trên nhiều workload.

**Close unused management path** là quá trình xác định và vô hiệu hóa đường quản trị không còn cần thiết, sau khi xác minh dependency và bảo đảm vẫn có phương án vận hành/khôi phục được phê duyệt. Đóng đường không dùng giúp giảm attack surface, loại bỏ điểm truy cập khó giám sát và giảm khả năng attacker sử dụng một interface cũ làm bước pivot.

### 1.1. Vì sao management path đặc biệt nhạy cảm?

- Có thể cấp quyền thay đổi cấu hình hoặc identity.
- Có thể truy cập nhiều asset cùng lúc.
- Thường có credential, certificate hoặc role đặc quyền.
- Có thể bypass một số kiểm soát dành cho user-facing application.
- Đôi khi ít được sử dụng nên thiếu monitoring.
- Có thể tồn tại lâu sau khi dự án hoặc vendor kết thúc.
- Có thể được mở tạm thời rồi bị quên đóng.

### 1.2. Unused không đồng nghĩa với an toàn

Một endpoint ít được sử dụng vẫn có thể bị attacker phát hiện và gọi. Một account không có login gần đây vẫn có thể có token hoặc key còn hiệu lực. Một port không có traffic trong một tuần có thể chỉ được dùng cho maintenance hàng tháng. Cần xác minh purpose, owner, dependency và lifecycle trước khi kết luận unused.

## 2. Management plane và data plane

Phân biệt management plane với data plane giúp nhận diện đúng phạm vi cần đóng.

| Plane | Mục đích | Ví dụ |
|---|---|---|
| Management plane | Quản trị, cấu hình và điều khiển | Admin API, SSH, cloud console, K8s API |
| Data plane | Xử lý lưu lượng nghiệp vụ | Public API, application service, database query |
| Control/automation plane | Tự động hóa thay đổi và triển khai | CI/CD, IaC runner, deployment controller |
| Observability plane | Thu thập và điều tra telemetry | Monitoring console, log search, tracing UI |
| Recovery plane | Backup, restore và emergency access | Backup console, DR interface, break-glass |

Một thành phần có thể đảm nhiệm nhiều vai trò. Ví dụ monitoring agent vừa gửi telemetry vừa có remote management interface. Inventory cần tách các chức năng và quyền tương ứng.

### 2.1. Management path không chỉ là port quản trị

Đường quản trị có thể là:

- HTTPS admin endpoint.
- SSH/RDP hoặc remote desktop gateway.
- VPN, bastion hoặc zero-trust access proxy.
- Cloud provider console và API.
- Kubernetes API, dashboard và admission controller.
- Database admin endpoint.
- Hypervisor/BMC/IPMI/serial console.
- CI/CD runner, artifact registry và deployment API.
- Backup, storage và key management console.
- Vendor support tunnel hoặc remote agent.

### 2.2. Internal không đồng nghĩa với cần thiết

Một endpoint chỉ truy cập được từ private network vẫn là attack surface. Nếu không còn owner hoặc purpose, việc giữ endpoint có thể tạo đường pivot sau khi một workload nội bộ bị compromise.

### 2.3. Management path và service identity

Một automation service có thể không có giao diện người dùng nhưng vẫn có quyền quản trị. Scheduled job, service principal, deployment bot và integration credential cũng cần được inventory như management path.

## 3. Inventory management path

Không thể đóng đường quản trị nếu không biết nó tồn tại ở đâu và ai sử dụng.

### 3.1. Nguồn inventory

- Network scan và port/service inventory được phê duyệt.
- Cloud asset/configuration inventory.
- API gateway và load balancer route.
- Firewall, security group, network ACL và VPN policy.
- DNS zone, certificate inventory và service discovery.
- Identity provider, IAM role, service principal và local account.
- Kubernetes ingress, service, API server và RBAC.
- CI/CD workflow, runner, deployment controller.
- Monitoring, backup, hypervisor và out-of-band console.
- Vendor integration, support tunnel và remote access agent.

### 3.2. Trường thông tin tối thiểu

Với mỗi management path, ghi:

- Path ID và owner.
- Asset, environment, account, region và network zone.
- Endpoint, IP/DNS, port, protocol và route.
- Principal, authentication method và privilege.
- Business/operational purpose.
- User, team, automation và vendor consumer.
- Last successful use và expected schedule.
- Dependency, monitoring và incident runbook.
- Approval, expiry và decommission status.

### 3.3. Runtime discovery

Đối chiếu IaC/source với trạng thái runtime. Một firewall rule có thể được tạo thủ công; một endpoint có thể được bật bởi feature flag; một vendor tunnel có thể được cấu hình ngoài repository. Không dựa duy nhất vào code search hoặc sơ đồ kiến trúc.

### 3.4. Shadow management path

Tìm interface do team tự tạo, temporary bastion, debug port, legacy VPN, local admin account, unmanaged agent và vendor tool. Shadow path thường thiếu owner, logging và quy trình review.

## 4. Phân loại exposure và mức đặc quyền

Không phải management path nào cũng có cùng rủi ro.

### 4.1. Exposure

- Public Internet.
- Partner/vendor network.
- Corporate network.
- Private application subnet.
- Dedicated management network.
- Local console hoặc out-of-band network.
- Workload-to-workload management API.

### 4.2. Privilege

- Read-only status.
- Operational restart/scale.
- Configuration change.
- Deployment/release.
- Identity and access administration.
- Network/security policy administration.
- Key/secret management.
- Backup/restore và data export.
- Hypervisor/host/root access.

### 4.3. Risk context

Đánh giá asset criticality, privilege, public exposure, authentication strength, monitoring, frequency of use và blast radius. Một đường quản trị ít dùng nhưng có quyền root trên production vẫn cần được ưu tiên rà soát.

### 4.4. Risk classification

Có thể xếp mức khẩn cấp, cao, trung bình hoặc thấp theo policy. Đường public có quyền cao, không có owner và không có MFA thường cần xử lý sớm. Không dùng tần suất truy cập thấp làm tiêu chí duy nhất để đóng.

## 5. Xác định một path có thực sự unused không

Việc xác định cần kết hợp owner confirmation và telemetry.

### 5.1. Dấu hiệu unused

- Không còn service hoặc team owner.
- Dự án, vendor hoặc môi trường đã ngừng.
- DNS/route trỏ tới asset đã decommission.
- Credential không còn consumer hợp lệ.
- Không có traffic trong nhiều chu kỳ vận hành.
- Automation đã được thay thế.
- Endpoint đã được migrate sang control plane khác.
- Contract/support agreement đã kết thúc.

### 5.2. Kiểm tra chu kỳ dài

Một đường có thể chỉ được dùng khi patch, DR test, quarterly maintenance hoặc emergency. Quan sát cần bao phủ đủ chu kỳ và lịch vận hành. Hỏi owner về use case hiếm trước khi disable.

### 5.3. Xác minh consumer

Kiểm tra log, connection, authentication event, scheduled job, script, monitoring probe và vendor access. Consumer có thể không xuất hiện trong dashboard traffic nếu sử dụng private path hoặc credential được gọi gián tiếp.

### 5.4. Không có telemetry không chứng minh không sử dụng

Nếu log bị thiếu, flow chưa được instrument hoặc clock không đồng bộ, absence of evidence không phải evidence of absence. Cần bổ sung monitoring hoặc xác nhận từ owner và dependency trước khi đóng.

## 6. Dependency mapping trước khi decommission

Một management path có thể phục vụ nhiều quy trình hợp lệ.

### 6.1. Dependency cần kiểm tra

- Deployment và rollback.
- Monitoring/health check.
- Backup và restore.
- Patch/update và vulnerability remediation.
- Incident response và forensic access.
- Database maintenance.
- Certificate/key rotation.
- Vendor support và license management.
- Disaster recovery và business continuity.
- Compliance evidence và audit.

### 6.2. Dependency graph

~~~text
Operator / Automation
        |
        v
VPN / Bastion / Access proxy
        |
        v
Management endpoint
        |
   +----+-----+
   |          |
   v          v
Config API   Deployment controller
   |          |
   v          v
Production assets / workloads
~~~

Nếu một đường được dùng bởi nhiều consumer, cần xác định từng consumer và phương án thay thế trước khi disable.

### 6.3. Alternate path

Xác minh đường thay thế có được phê duyệt, có owner và đủ kiểm soát không. Không tạo một management path mới rộng hơn chỉ để thay thế đường cũ.

### 6.4. Dependency owner

Mỗi consumer cần xác nhận migration hoặc ngừng sử dụng. Nếu không có owner, escalates tới service owner hoặc risk owner theo quy trình.

## 7. Ownership, approval và decommission record

Đóng management path là một thay đổi vận hành có thể ảnh hưởng availability và recovery.

### 7.1. Owner

Xác định technical owner, service owner, security reviewer và operations owner. Với vendor path, xác định cả internal sponsor và contact phía vendor.

### 7.2. Approval

Approval nên ghi:

- Path ID và asset.
- Lý do đóng.
- Consumer và dependency đã kiểm tra.
- Thời điểm disable.
- Expected impact.
- Rollback condition.
- Emergency access còn lại.
- Approver và change reference.

### 7.3. Change window

Chọn thời điểm ít ảnh hưởng, tránh trùng deployment, maintenance hoặc DR test. Với production, có thể cần canary disable hoặc staged rollout.

### 7.4. Decommission evidence

Lưu cấu hình trước/sau, firewall diff, IAM change, DNS/certificate update, test result và owner confirmation. Evidence cần đủ để chứng minh đường đã đóng và không có consumer hợp lệ bị gián đoạn.

## 8. Quy trình đóng management path

Một quy trình có kiểm soát giúp tránh đóng nhầm hoặc để lại credential.

### 8.1. Các bước

1. Xác định path và asset chính xác.
2. Xác minh owner, purpose và consumer.
3. Kiểm tra usage qua đủ chu kỳ vận hành.
4. Lập dependency map và alternate access plan.
5. Xác định credential, role, certificate và secret liên quan.
6. Chuẩn bị change, approval và rollback condition.
7. Disable path ở lớp phù hợp theo từng bước.
8. Thu hồi access grant và credential không còn cần.
9. Xóa route/DNS/port/agent/configuration cũ.
10. Kiểm tra consumer hợp lệ và business workflow.
11. Xác minh không còn listener hoặc alternate path.
12. Theo dõi telemetry sau decommission.
13. Cập nhật inventory và decommission record.

### 8.2. Disable trước, delete sau

Khi có thể, disable hoặc deny path trước để quan sát tác động. Sau thời gian xác nhận ổn định, xóa cấu hình, credential và resource không còn cần. Một số secret cần revoke ngay nếu có nguy cơ compromise.

### 8.3. Atomicity và sequencing

Không xóa DNS trước khi xác định dependency; không revoke certificate dùng chung khi chưa tách consumer. Lập thứ tự theo dependency và dùng change plan để tránh trạng thái nửa đóng nửa mở.

### 8.4. Close all layers

Một path có thể gồm DNS, gateway, firewall, IAM, service listener và credential. Chỉ đóng một lớp có thể để lại đường truy cập qua IP trực tiếp hoặc account khác. Xác minh tất cả lớp có liên quan.

## 9. Đóng network route, port và listener

Network control thường là lớp đầu tiên nhìn thấy được nhưng không phải lớp duy nhất.

### 9.1. Firewall và security group

Xóa hoặc thu hẹp rule chỉ sau khi xác định source/destination/port và consumer. Tránh rule wildcard hoặc rule tạm không có expiry. Kiểm tra ingress lẫn egress.

### 9.2. VPN và bastion

Gỡ route, group membership, peer, client profile và access policy không còn cần. Xác minh tunnel hoặc bastion khác không cung cấp cùng quyền.

### 9.3. Listener và service

Tắt service, port, admin console hoặc management interface ở host/container. Kiểm tra process supervisor, sidecar, host network và port mapping để chắc chắn listener không tự bật lại.

### 9.4. Load balancer và gateway

Gỡ route, target group, listener, health check và backend mapping. Xác minh không còn direct backend access bỏ qua gateway.

### 9.5. Network verification

Dùng cấu hình và test kết nối được phê duyệt để xác nhận source không còn truy cập được. Kiểm tra từ các network zone liên quan, không chỉ từ máy quản trị.

## 10. Thu hồi identity, role và credential

Đóng network path nhưng để credential sống có thể giữ lại một đường truy cập khác.

### 10.1. Identity inventory

Tìm user, local account, service principal, API key, SSH key, certificate, robot account, token và vendor identity liên quan.

### 10.2. Access grant

Gỡ group membership, IAM role, RBAC binding, database grant, sudo rule, resource policy và delegated permission không còn cần.

### 10.3. Credential revocation

Revoke token, API key, SSH certificate, client certificate và password theo lifecycle. Nếu credential dùng chung với consumer khác, rotate và migrate consumer trước khi revoke.

### 10.4. Federation và trust

Xóa trust relationship, OIDC/SAML integration, cross-account role trust hoặc client registration đã ngừng. Kiểm tra audience, subject và redirect URI còn được chấp nhận ở nơi khác không.

### 10.5. Session và cache

Thu hồi session/refresh token, clear credential cache và kiểm tra token lifetime. Một access grant bị xóa không nhất thiết vô hiệu hóa token đã phát hành ngay lập tức.

## 11. DNS, certificate, secret và configuration cleanup

Các tham chiếu cũ có thể tiếp tục duy trì management path.

### 11.1. DNS

Xóa hoặc cập nhật record, alias, private zone và service discovery entry. Kiểm tra TTL, cache và split-horizon DNS. Không để hostname cũ trỏ tới resource tái sử dụng bởi bên khác.

### 11.2. Certificate

Thu hồi hoặc hết hạn certificate không còn dùng theo policy. Xóa trust anchor, client certificate mapping và certificate automation. Tránh revoke certificate dùng chung khi chưa xác định consumer.

### 11.3. Secret và key

Xóa secret reference, rotate shared credential và thu hồi key không còn cần. Kiểm tra secret manager version, CI variable, local config và backup.

### 11.4. Configuration

Xóa feature flag, environment variable, IaC resource, deployment manifest và automation script cũ. Không chỉ disable thủ công nếu IaC sẽ tạo lại ở lần deploy tiếp theo.

### 11.5. Certificate/secret reuse

Một credential có thể được dùng ở nhiều path. Trước khi xóa, xác định toàn bộ consumer. Nếu credential bị lộ, ưu tiên revoke/rotate và xử lý consumer theo incident process.

## 12. Cloud, container và Kubernetes management path

Management interface trong cloud-native environment có thể phân tán qua nhiều control plane.

### 12.1. Cloud console/API

Rà soát account, role, access key, federation, service principal, support access và management endpoint. Gỡ quyền không còn owner và hạn chế root/admin access.

### 12.2. Kubernetes

Kiểm tra API server exposure, dashboard, kubeconfig, service account, RBAC binding, admission webhook, node SSH và management port. Xóa binding hoặc endpoint không còn dùng; xác minh automation và operator đã chuyển sang đường được phê duyệt.

### 12.3. Container platform

Tắt debug endpoint, remote shell, Docker/container runtime socket và management port không cần. Không mount host socket vào workload chỉ để tiện thao tác.

### 12.4. IaC và GitOps

Sửa nguồn cấu hình để resource không được tạo lại. Review plan/diff trước khi apply. Xác minh drift sau deployment và ghi change evidence.

### 12.5. Cloud resource policy

Kiểm tra resource-based policy, bucket policy, KMS key policy, peering, private endpoint và cross-account trust. Gỡ principal hoặc route cũ ở cả source và destination.

## 13. Legacy, debug và vendor management path

Đường cũ thường tồn tại ngoài quy trình chuẩn.

### 13.1. Legacy interface

Tìm protocol, API version, admin console và remote access method đã được thay thế. Xác minh client còn sử dụng trước khi disable.

### 13.2. Debug và diagnostics

Tắt debug port, profiler, actuator endpoint, test console, verbose diagnostics và temporary support interface trong production. Nếu cần, giới hạn theo private access và thời gian.

### 13.3. Vendor support tunnel

Xác định vendor account, remote agent, VPN tunnel, support token và maintenance window. Thu hồi sau khi ticket/contract kết thúc; yêu cầu reapproval cho lần hỗ trợ tiếp theo.

### 13.4. Out-of-band management

BMC, IPMI, serial console và hypervisor console có thể độc lập với network data plane. Kiểm tra network riêng, local account, firmware và credential. Không bỏ qua chỉ vì không được route qua application network.

### 13.5. Shadow IT

Tìm tool do team tự triển khai, unmanaged remote access và shared administrator account. Đưa vào inventory và xác định owner trước khi đóng.

## 14. Duy trì break-glass và business continuity

Đóng đường quản trị cũ không có nghĩa loại bỏ mọi khả năng emergency access.

### 14.1. Emergency access path

Duy trì một phương án break-glass được phê duyệt, có identity riêng, MFA, scope hẹp, expiry, alert và post-review. Không giữ nhiều đường emergency không có owner.

### 14.2. Separation

Tách emergency credential khỏi credential vận hành thường ngày. Bảo vệ lưu trữ, custody, rotation và quy trình sử dụng.

### 14.3. Recovery test

Kiểm tra operator có thể khôi phục hệ thống qua đường được duyệt. DR/restore test phải xác minh cả identity, network và dependency.

### 14.4. No hidden bypass

Break-glass không được trở thành một route bí mật thiếu audit. Mọi lần sử dụng phải có incident/change reference và review sau sự kiện.

### 14.5. Continuity plan

Xác định ai có thể truy cập khi VPN, IdP hoặc management gateway chính unavailable. Có phương án độc lập nhưng được bảo vệ và kiểm thử định kỳ.

## 15. Logging, backup và evidence sau khi đóng

Đóng một path có thể ảnh hưởng khả năng điều tra và khôi phục.

### 15.1. Preserve evidence

Lưu configuration snapshot, access log, owner approval, identity grant và test result trước/sau. Không giữ secret plaintext trong change record.

### 15.2. Backup và restore

Kiểm tra backup console, restore role và snapshot access. Đường quản trị không còn dùng trong production có thể vẫn cần trong recovery; nếu vậy, giữ đường riêng có kiểm soát thay vì giữ route thường trực.

### 15.3. Log access

Gỡ quyền truy cập log/monitoring console không còn cần. Giữ retention và integrity của log phục vụ audit hoặc incident response.

### 15.4. Deletion và retention

Xóa configuration/credential theo policy, nhưng giữ evidence cần thiết theo legal hold và retention. Ghi rõ resource đã delete, disabled hay retained cho recovery.

## 16. Monitoring và phát hiện management path quay lại

Một đường đã đóng có thể xuất hiện lại qua IaC, vendor change hoặc credential cũ.

### 16.1. Signals

- Port/listener hoặc route cũ xuất hiện lại.
- DNS record hoặc certificate được tạo lại.
- Role, group hoặc service principal cũ được cấp quyền.
- VPN peer, bastion host hoặc remote agent mới.
- Cloud security group mở lại management port.
- Kubernetes service/ingress hoặc RBAC binding mới.
- Access attempt tới endpoint đã decommission.
- Vendor tunnel hoặc support account được kích hoạt.

### 16.2. Drift detection

So sánh runtime với baseline và IaC. Alert khi route, role, listener hoặc trust relationship vượt policy. Mỗi exception cần owner và expiry.

### 16.3. Usage review

Định kỳ kiểm tra management path đang còn được phê duyệt. Xác nhận owner, purpose, consumer, privilege và last-use evidence.

### 16.4. Alert quality

Kết hợp network, identity và configuration event. Một port mở mới cùng role assignment có thể quan trọng hơn từng alert riêng lẻ.

## 17. Kiểm thử và xác minh decommission

Một path chỉ được coi là đóng khi evidence cho thấy các đường truy cập đã bị loại bỏ và consumer hợp lệ vẫn hoạt động.

### 17.1. Kiểm tra kỹ thuật

- Route, listener và port đã disable/remove.
- Gateway/load balancer không còn backend route.
- Firewall/security group/ACL đã cập nhật.
- DNS/service discovery không còn endpoint cũ.
- Identity, role, token và certificate đã revoke hoặc migrate.
- IaC/GitOps không tái tạo resource.
- Vendor tunnel/agent đã tắt.
- Break-glass và recovery path vẫn hoạt động theo policy.

### 17.2. Kiểm tra consumer

Xác minh deployment, monitoring, backup, patching, incident response và vendor support không bị gián đoạn. Quan sát đủ chu kỳ vận hành cần thiết.

### 17.3. Test từ đúng boundary

Kiểm tra từ network zone, principal và environment liên quan. Test không truy cập được từ một máy không có route không chứng minh mọi principal khác đều bị chặn.

### 17.4. Evidence

Lưu test case, timestamp, source principal, destination, expected/actual result, configuration diff và owner sign-off. Không dùng ảnh chụp một màn hình làm bằng chứng duy nhất nếu cần xác minh nhiều lớp.

## 18. Rollback và xử lý sự cố do decommission

Một management path có thể bị đóng nhầm hoặc dependency bị bỏ sót.

### 18.1. Rollback condition

Định nghĩa trước điều kiện rollback như monitoring mất, backup/restore thất bại, deployment bị chặn hoặc incident response không thể truy cập. Không rollback chỉ vì một client cũ chưa được migrate nếu không xác minh owner và necessity.

### 18.2. Controlled rollback

Khôi phục tối thiểu route hoặc permission cần thiết, giới hạn source, principal và thời gian. Ghi approval, alert và expiry. Không bật lại toàn bộ rule rộng cũ.

### 18.3. Troubleshooting

Kiểm tra DNS cache, stale token, certificate chain, proxy route, service discovery và policy propagation trước khi mở lại path. Lỗi có thể do client chưa cập nhật chứ không phải cần khôi phục management access rộng.

### 18.4. Post-change review

Xác định dependency bị bỏ sót, cập nhật inventory, sửa migration plan và lên lịch decommission lại. Không để rollback trở thành trạng thái cuối không có expiry.

## 19. Kiểm thử Close unused management path có phạm vi

Kiểm thử cần xác định path ID, asset, environment, source zone, principal, consumer và change window. Không quét hoặc thử truy cập hệ thống ngoài phạm vi được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Management interface không có trong source map | Được phát hiện và gán owner |
| Usage | Không có traffic trong chu kỳ ngắn | Chưa kết luận unused khi chưa đủ chu kỳ |
| Dependency | Backup/deploy dùng path cũ | Có migration hoặc recovery path thay thế |
| Network | Port/route đã đóng | Source ngoài scope không kết nối được |
| Gateway | Direct backend access | Không bypass gateway |
| Identity | Role/account cũ | Quyền đã revoke hoặc migrate |
| Token | Token cũ còn hiệu lực | Bị từ chối theo revocation/lifetime policy |
| DNS | Hostname cũ | Không còn trỏ tới management endpoint |
| Certificate | Certificate cũ | Không còn được trust nếu đã retire |
| IaC | Deploy lại stack | Path không được tái tạo |
| Kubernetes | RBAC/service/ingress cũ | Đã gỡ hoặc giới hạn theo policy |
| Vendor | Support tunnel hết hạn | Không còn kết nối |
| Break-glass | Emergency access | Hoạt động có audit và scope hẹp |
| Recovery | DR/restore workflow | Vẫn thực hiện được qua path được duyệt |
| Monitoring | Path cũ xuất hiện lại | Drift alert hoạt động |
| Rollback | Consumer hợp lệ bị ảnh hưởng | Khôi phục tối thiểu có expiry và audit |

### 19.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thay VPN, bastion, gateway hoặc remote access provider.
- Thay cloud account, network zone hoặc management subnet.
- Thay IAM/RBAC, federation hoặc break-glass.
- Thay CI/CD, backup, monitoring hoặc DR tooling.
- Thêm vendor hoặc support integration.
- Thay DNS, certificate hoặc secret.
- Thay IaC/GitOps module hoặc policy.
- Có incident hoặc management path mới được phát hiện.

Mỗi finding cần gắn path ID, asset, owner, consumer, configuration evidence, test result và trạng thái decommission.

## 20. Ví dụ: đóng SSH management path cũ sau khi chuyển sang access gateway

Một nhóm vận hành trước đây dùng SSH trực tiếp tới nhiều VM qua VPN. Tổ chức chuyển sang access gateway có MFA, session recording và identity-based authorization. Một số firewall rule, SSH key và local account cũ vẫn tồn tại.

### 20.1. Thiết kế có rủi ro

- SSH port vẫn mở từ toàn bộ corporate VPN.
- Local admin account dùng chung.
- Public/private DNS còn record cũ.
- SSH key tồn tại trong home directory và automation.
- Backup agent và monitoring probe còn dùng SSH.
- IaC vẫn khai báo firewall rule cũ.
- Không có alert cho direct SSH.

### 20.2. Kế hoạch decommission

1. Inventory VM, SSH route, account, key và consumer.
2. Xác nhận monitoring, backup, patching và incident response đã hỗ trợ gateway.
3. Migrate automation sang workload identity/agent được phê duyệt.
4. Kiểm thử access gateway với operator và emergency workflow.
5. Disable direct SSH rule theo nhóm canary.
6. Theo dõi failed connection và business/operations signal.
7. Revoke shared key/local account không còn cần.
8. Xóa DNS/route và cập nhật IaC.
9. Retest từ VPN, application subnet và external zone.
10. Giữ break-glass console riêng có approval, MFA và audit.
11. Cập nhật inventory, runbook và decommission evidence.

### 20.3. Luồng tham khảo

~~~text
Operator
   |
   v
Identity provider + MFA
   |
   v
Approved access gateway
   |
   v
Scoped session / target authorization
   |
   v
Managed VM
~~~

Direct SSH route cũ được disable sau khi xác minh tất cả consumer đã chuyển. Emergency console được giữ riêng theo policy.

### 20.4. Xác minh sau khi đóng

- Không còn firewall rule cho direct SSH từ VPN rộng.
- Không còn local/shared credential không cần.
- IaC không tạo lại rule cũ.
- Monitoring và backup hoạt động qua đường mới.
- Gateway ghi actor, target, session và result.
- Break-glass access được test và audit.

## 21. Sai lầm thường gặp

- **Đóng dựa trên traffic ngắn hạn:** bỏ sót maintenance hoặc DR path dùng theo chu kỳ dài.
- **Chỉ đóng firewall:** credential, DNS, listener hoặc route khác vẫn còn.
- **Không kiểm tra IaC:** deployment sau có thể tạo lại đường cũ.
- **Giữ shared admin credential:** path mạng đã đóng nhưng credential còn dùng ở nơi khác.
- **Không inventory vendor access:** support tunnel và remote agent bị bỏ sót.
- **Xóa DNS trước khi kiểm tra consumer:** automation có thể lỗi hoặc hostname bị tái sử dụng.
- **Revoke certificate dùng chung:** làm gián đoạn service không liên quan.
- **Không giữ break-glass:** incident response hoặc recovery không thể thực hiện.
- **Break-glass không audit:** tạo đường quản trị bí mật.
- **Không kiểm tra direct backend access:** gateway đã bảo vệ nhưng backend vẫn reachable.
- **Không kiểm tra out-of-band interface:** BMC/console vẫn mở.
- **Không theo dõi drift:** rule hoặc role cũ xuất hiện lại.
- **Không có rollback condition:** sự cố vận hành dẫn tới mở lại rule rộng.
- **Không lưu evidence:** không chứng minh được path đã đóng.
- **Không cập nhật inventory:** team khác tiếp tục dùng hoặc tái tạo đường cũ.

## 22. Checklist rà soát Close unused management path

- [ ] Management path được inventory theo endpoint, port, protocol, asset và owner.
- [ ] Management plane, data plane, automation và recovery plane được phân biệt.
- [ ] Exposure, privilege và business criticality được đánh giá.
- [ ] Usage được quan sát đủ chu kỳ vận hành.
- [ ] Consumer, dependency và vendor access được xác định.
- [ ] Alternate path được phê duyệt và kiểm thử.
- [ ] Decommission có owner, approval, change window và rollback condition.
- [ ] Network route, firewall, listener, gateway và direct backend access được xử lý.
- [ ] VPN, bastion, peering và out-of-band path được rà soát.
- [ ] User, service principal, local account, role và RBAC binding được thu hồi/migrate.
- [ ] Token, key, certificate và federation trust được xử lý.
- [ ] DNS, service discovery, secret và configuration cũ được cập nhật.
- [ ] IaC/GitOps không tái tạo management path đã đóng.
- [ ] Cloud/Kubernetes/vendor/debug interface được kiểm tra.
- [ ] Break-glass và recovery path vẫn tồn tại theo policy.
- [ ] Backup, monitoring, patching và incident response không bị gián đoạn.
- [ ] Log, evidence và decommission record được lưu.
- [ ] Test từ đúng network zone và principal xác nhận path không còn reachable.
- [ ] Không có credential hoặc route thay thế không được inventory.
- [ ] Drift detection cảnh báo khi path cũ xuất hiện lại.
- [ ] Rollback chỉ mở lại scope tối thiểu, có expiry và audit.
- [ ] Inventory và runbook được cập nhật sau decommission.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Đóng management path không còn cần là cách giảm attack surface trực tiếp vì nó loại bỏ những đường có quyền quản trị cao nhưng không còn mục đích rõ ràng. Quy trình cần bắt đầu từ inventory và usage evidence, xác minh dependency, owner và recovery requirement, sau đó đóng đồng bộ network route, listener, identity, credential, DNS, certificate và cấu hình IaC. Break-glass phải được duy trì riêng, có scope, expiry và audit. Sau decommission, cần kiểm thử từ đúng boundary, xác minh automation hợp lệ vẫn hoạt động và theo dõi drift để đường cũ không xuất hiện trở lại. Khi evidence và ownership được duy trì, tổ chức giảm được điểm truy cập không cần thiết mà vẫn giữ khả năng vận hành và khôi phục.

