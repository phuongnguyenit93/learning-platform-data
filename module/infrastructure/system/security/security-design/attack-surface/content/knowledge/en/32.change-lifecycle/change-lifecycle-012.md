# Delete orphan resource

Delete orphan resource là quá trình xác định, xác minh và loại bỏ tài nguyên hạ tầng hoặc thành phần hệ thống không còn owner, mục đích sử dụng hay quan hệ phụ thuộc hợp lệ. Tài nguyên mồ côi có thể là địa chỉ IP công khai không còn gắn với workload, volume không còn attach, snapshot cũ, DNS record trỏ tới dịch vụ đã ngừng, load balancer không có backend, service account không còn workload sử dụng, certificate sắp hết hạn nhưng không có owner, storage bucket bị bỏ quên hoặc endpoint thử nghiệm vẫn mở trên Internet.

Tài nguyên không còn được sử dụng vẫn có thể tạo ra bề mặt tấn công. Một bucket mồ côi có thể chứa dữ liệu nhạy cảm; một IP cũ có thể được tái sử dụng hoặc trỏ nhầm tới dịch vụ khác; một DNS record dangling có thể tạo điều kiện takeover; một access key không còn owner có thể vẫn hoạt động; một snapshot cũ có thể giữ dữ liệu và cấu hình dễ bị tổn thương. Những tài nguyên này cũng làm tăng chi phí, gây nhiễu inventory và khiến monitoring khó phân biệt thay đổi hợp lệ với bất thường.

Xóa tài nguyên cần được thực hiện dựa trên bằng chứng. Trạng thái không có traffic trong vài ngày, thiếu tag hoặc không xuất hiện trong CMDB chưa đủ để kết luận một tài nguyên là orphan. Có thể đó là tài nguyên dự phòng, phục vụ DR, workload theo mùa, hệ thống pháp lý cần retention hoặc thành phần do vendor quản lý. Quy trình đúng cần xác minh ownership, dependency, retention, scope, approval và khả năng khôi phục trước khi xóa.

Bài học này trình bày cách phát hiện orphan resource, đánh giá rủi ro, truy tìm owner và dependency, áp dụng quarantine, thực hiện deletion có kiểm soát, lưu evidence, kiểm tra sau xóa và thiết kế cơ chế lifecycle để tài nguyên không bị bỏ quên trở lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích orphan resource là gì và vì sao nó làm tăng attack surface.
- Phân biệt tài nguyên mồ côi, tài nguyên idle, tài nguyên dự phòng và tài nguyên chưa được inventory.
- Xác định các loại orphan resource trong cloud, network, identity, storage, DNS, application và software supply chain.
- Kết hợp inventory, telemetry, owner, IaC và dependency graph để xác minh trạng thái.
- Đánh giá exposure, dữ liệu, quyền, retention và blast radius trước khi xóa.
- Thiết kế quy trình quarantine và deletion có phê duyệt.
- Lập kế hoạch backup, rollback và kiểm tra tác động.
- Thu thập evidence trước, trong và sau khi xóa.
- Tự động hóa phát hiện với guardrail, grace period và ngoại lệ.
- Ngăn tài nguyên mồ côi tái xuất hiện qua ownership, tagging và lifecycle control.

## 1. Orphan resource là gì?

Orphan resource là tài nguyên vẫn tồn tại trong môi trường nhưng không còn được một workload, dịch vụ, nhóm hoặc quy trình nghiệp vụ xác định sử dụng hay quản lý. Tài nguyên có thể vẫn chạy, vẫn tính phí hoặc vẫn có thể truy cập dù mục đích ban đầu đã kết thúc.

Ví dụ:

- Public IP không còn gắn với máy chủ hoặc load balancer.
- Volume không attach vào instance nào và không có owner xác nhận.
- Snapshot được tạo từ hệ thống đã decommission nhưng vẫn chứa dữ liệu.
- DNS record trỏ tới hostname hoặc dịch vụ đã bị xóa.
- Load balancer không có backend nhưng vẫn có public listener.
- Security group hoặc firewall rule không còn resource nào cần dùng.
- Service account, API key hoặc certificate không còn workload owner.
- Storage bucket hoặc object store không có owner, retention hoặc access review.
- Kubernetes namespace, ingress, secret hoặc persistent volume còn sót sau khi xóa ứng dụng.
- Repository, package, webhook hoặc CI runner không còn dự án sử dụng.
- SaaS integration hoặc vendor access còn tồn tại sau khi hợp đồng kết thúc.

Tài nguyên orphan có thể là một phần của attack surface dù không tạo ra hoạt động bình thường. Kẻ tấn công có thể lợi dụng cấu hình công khai, credential cũ, DNS dangling, dữ liệu trong snapshot hoặc quyền còn hiệu lực.

## 2. Phân biệt orphan, idle, unused và standby resource

Các khái niệm này không đồng nghĩa.

| Loại | Đặc điểm | Hướng xử lý |
|---|---|---|
| Orphan | Không có owner hoặc quan hệ sử dụng hợp lệ được xác nhận. | Điều tra, quarantine và có thể xóa sau phê duyệt. |
| Idle | Có owner và mục đích nhưng ít hoạt động trong một khoảng thời gian. | Xác minh lịch sử sử dụng và tối ưu nếu phù hợp. |
| Unused | Hiện không được dùng nhưng có thể được giữ cho kế hoạch đã biết. | Kiểm tra kế hoạch, thời hạn và dependency. |
| Standby/DR | Được giữ để dự phòng hoặc phục hồi, thường ít traffic. | Giữ theo policy và kiểm thử định kỳ. |
| Unmanaged | Không được inventory hoặc quản lý theo quy trình chuẩn. | Xác định owner, đưa vào quản lý và đánh giá rủi ro. |
| Decommissioned | Đã có quyết định ngừng nhưng một số thành phần còn tồn tại. | Hoàn tất decommission theo checklist và xác minh residual resource. |

Một volume không có I/O trong 30 ngày có thể là DR copy. Một DNS record không có query trong một tuần có thể phục vụ quy trình theo quý. Ngược lại, một API key vẫn có request không có nghĩa nó còn hợp lệ; có thể credential đang bị lạm dụng.

Không kết luận orphan chỉ dựa trên một tín hiệu. Kết hợp nhiều bằng chứng và xác minh với owner hoặc người có thẩm quyền.

## 3. Vì sao orphan resource làm tăng attack surface?

Orphan resource tạo ra những điểm truy cập, dữ liệu, quyền hoặc cấu hình không còn nằm trong chu trình review thường xuyên.

Các rủi ro chính:

- **Public exposure:** IP, listener, bucket, dashboard hoặc endpoint cũ vẫn truy cập được từ Internet.
- **Dangling reference:** DNS, CNAME, webhook hoặc callback trỏ tới dịch vụ đã bị xóa và có thể bị bên khác chiếm quyền.
- **Credential tồn dư:** key, token, service account hoặc certificate không còn owner vẫn có thể xác thực.
- **Data retention ngoài kiểm soát:** snapshot, backup, disk hoặc export chứa dữ liệu nhạy cảm không được bảo vệ đúng.
- **Configuration drift:** firewall rule, security group hoặc IAM policy cũ mở quyền không cần thiết.
- **Ownership gap:** không có nhóm nhận alert, cập nhật bản vá hoặc xử lý incident.
- **Monitoring gap:** tài nguyên nằm ngoài inventory nên không có telemetry hoặc alert phù hợp.
- **Supply chain exposure:** repository, package, runner hoặc integration cũ có thể bị dùng để chèn mã hoặc lấy credential.
- **Cost and noise:** tài nguyên thừa làm tăng chi phí và khiến tín hiệu quan trọng bị chìm.

Attack surface không chỉ là tài nguyên đang phục vụ người dùng. Một tài nguyên không hoạt động vẫn có thể giữ quyền, dữ liệu hoặc tham chiếu mà attacker có thể lợi dụng.

## 4. Phân loại tài nguyên cần rà soát

Review nên bao phủ các lớp tài nguyên có thể tồn tại độc lập với workload chính.

| Nhóm | Ví dụ orphan resource | Rủi ro thường gặp |
|---|---|---|
| Compute | VM, instance, container, function | OS cũ, agent thiếu cập nhật, public access. |
| Network | Public IP, load balancer, NAT, route, security group | Điểm vào không owner, rule mở rộng. |
| Storage | Volume, bucket, snapshot, backup, export | Rò rỉ dữ liệu, retention sai, restore từ image cũ. |
| DNS/TLS | A/AAAA/CNAME, certificate, validation record | Dangling DNS, takeover, nhầm endpoint. |
| Identity | User, role, service account, API key, token | Credential còn hiệu lực, privilege thừa. |
| Application | API, ingress, debug endpoint, webhook | Route cũ, authentication yếu, callback bị lợi dụng. |
| Kubernetes | Namespace, secret, PV/PVC, ingress, service | Workload còn sót, quyền cluster rộng. |
| CI/CD | Runner, deploy key, webhook, artifact, repository | Pipeline bị chiếm, secret lộ, artifact không tin cậy. |
| SaaS/vendor | OAuth app, integration, support account | Quyền bên thứ ba còn hiệu lực. |
| Security tooling | Scanner target, agent, log sink, alert route | Blind spot, dữ liệu log không còn owner. |

Một tài nguyên có thể gồm nhiều thành phần. Decommission một VM có thể để lại IP, disk, snapshot, DNS record, certificate, monitoring target và IAM role. Cần theo dõi dependency để không xóa một thành phần trong khi các thành phần liên quan vẫn còn.

## 5. Nguồn phát hiện orphan resource

Không dựa vào một nguồn inventory duy nhất. Đối chiếu nhiều nguồn để phát hiện tài nguyên bị bỏ sót hoặc metadata lỗi thời.

Nguồn thường dùng:

- Cloud resource inventory và API của provider.
- CMDB, service catalog và asset register.
- Infrastructure as Code repository và state.
- Deployment platform, orchestrator và runtime inventory.
- DNS zone, certificate inventory và CT log theo phạm vi được phép.
- Network flow, firewall, proxy và load balancer telemetry.
- Application logs, access logs và API gateway.
- IAM last-used, token issuance và authentication logs.
- Storage access, object access và snapshot inventory.
- Monitoring, alert routing và agent registry.
- CI/CD pipeline, artifact registry và source repository.
- Procurement, contract, vendor register và service owner record.
- Change/decommission ticket và lịch bảo trì.
- Backup catalog, retention policy và DR plan.

Các nguồn có thể trễ hoặc không đầy đủ. Cloud API có thể phản ánh trạng thái hiện tại nhưng không giải thích mục đích nghiệp vụ. CMDB có thể còn tài nguyên đã xóa. IaC state có thể thiếu resource được tạo thủ công. Hãy ghi nguồn, thời điểm đồng bộ và độ tin cậy.

## 6. Phát hiện bằng inventory và metadata

Metadata giúp sàng lọc ứng viên orphan nhưng không tự chứng minh một tài nguyên có thể xóa.

Các trường hữu ích:

- Owner team và technical contact.
- Service/application ID.
- Environment và business unit.
- Cost center hoặc billing tag.
- Created date và last modified.
- Expiry date hoặc planned decommission date.
- Data classification.
- Criticality và recovery tier.
- Managed-by/IaC source.
- Dependency reference.
- Retention class và legal hold.
- Change ticket hoặc approval reference.

Tìm các dấu hiệu:

- Thiếu owner hoặc owner không còn tồn tại.
- Tag service/environment không khớp.
- Resource không có IaC owner hoặc không nằm trong CMDB.
- Resource còn tồn tại sau decommission ticket.
- Tài nguyên trùng tên hoặc duplicate giữa các account/region.
- Expiry date đã qua.
- Không có dependency được khai báo.
- Resource được tạo bởi tài khoản cá nhân đã rời tổ chức.

Không tự gán owner dựa trên tên tài nguyên hoặc tag cũ. Dùng metadata làm đầu mối, sau đó đối chiếu service catalog, change record và owner xác nhận.

## 7. Phát hiện bằng telemetry và mức độ sử dụng

Telemetry có thể giúp xác định tài nguyên có đang được sử dụng hay không.

Các tín hiệu:

- Network flow và inbound/outbound connection.
- Request count, access log và API call.
- CPU, memory, disk I/O và queue depth.
- Database connection, query và replication activity.
- Storage object access và lifecycle events.
- DNS query, certificate handshake và endpoint probe.
- IAM last-used và credential usage.
- Deployment, scheduler và job execution.
- Backup, restore và DR test history.

Cần chọn cửa sổ quan sát phù hợp với chu kỳ nghiệp vụ. Tài nguyên phục vụ cuối tháng, cuối quý, mùa cao điểm hoặc DR có thể không phát sinh traffic thường xuyên. Không dùng "không có traffic trong 7 ngày" làm quy tắc xóa chung cho mọi loại tài nguyên.

Phân biệt telemetry không có dữ liệu với bằng chứng không có hoạt động. Sensor có thể bị lỗi, log retention hết hạn, flow sampling bỏ sót hoặc monitoring target chưa được cấu hình.

## 8. Xác minh ownership

Trước khi thay đổi tài nguyên, xác định ai chịu trách nhiệm về mục đích, dữ liệu, chi phí và tác động của nó.

Quy trình xác minh:

1. Tìm owner trong service catalog và CMDB.
2. Đối chiếu owner với team hiện tại và hệ thống phân cấp.
3. Kiểm tra tag, cost center, deployment record và IaC repository.
4. Tìm change ticket, decommission plan hoặc project closure.
5. Kiểm tra contract/vendor owner nếu tài nguyên do bên thứ ba quản lý.
6. Gửi yêu cầu xác nhận theo quy trình nội bộ.
7. Ghi phản hồi, thời điểm, người xác nhận và giới hạn.
8. Escalate khi không có owner hoặc các nguồn mâu thuẫn.

Không xem việc owner không phản hồi là bằng chứng cho phép xóa ngay. Cần có policy xử lý tài nguyên không rõ owner, thời gian chờ, người phê duyệt thay thế và cơ chế quarantine.

Tài nguyên quan trọng, chứa dữ liệu nhạy cảm hoặc nằm trong hệ thống regulated cần có xác nhận từ data owner, security hoặc compliance theo quy định tổ chức.

## 9. Xác minh dependency và quan hệ liên kết

Một resource có thể không nhận traffic trực tiếp nhưng vẫn được một thành phần khác tham chiếu.

Kiểm tra:

- DNS record và service discovery.
- Load balancer target group và backend registration.
- Firewall/security group reference.
- Route table, peering và network interface.
- IAM trust, policy attachment và role assumption.
- Secret/certificate reference trong workload.
- Volume mount, PVC, snapshot chain và backup catalog.
- Queue, topic, subscription và event trigger.
- API client, webhook, callback và OAuth integration.
- IaC module, state file và deployment pipeline.
- Monitoring target, alert route và log destination.
- DR runbook, recovery script và scheduled job.

Dựng dependency graph để thấy upstream/downstream. Nếu không thể chứng minh một tài nguyên không còn dependency, đánh dấu cần điều tra hoặc giữ lại cho tới khi có bằng chứng.

Ví dụ: một public IP không gắn với VM nhưng có thể là địa chỉ failover được cấu hình trong DNS hoặc firewall allowlist. Một certificate không được dùng bởi service đang chạy có thể được dùng bởi thiết bị dự phòng hoặc mutual TLS integration.

## 10. Đánh giá exposure và mức độ rủi ro

Không phải mọi orphan resource có mức rủi ro giống nhau. Ưu tiên dựa trên khả năng truy cập, dữ liệu, quyền và hậu quả nếu xóa hoặc để lại.

Các yếu tố:

- Có public IP, public DNS hoặc Internet-facing listener không?
- Có chứa dữ liệu cá nhân, tài chính, secret hoặc dữ liệu regulated không?
- Có credential còn hiệu lực hoặc role được gán không?
- Có quyền truy cập control plane hoặc production không?
- Có thể bị takeover, tái sử dụng hoặc chiếm tên không?
- Có phụ thuộc hoặc đường truy cập thay thế không?
- Có legal hold, retention hoặc DR requirement không?
- Có thể gây outage nếu xóa nhầm không?
- Có backup và rollback khả dụng không?
- Resource có xuất hiện trong incident hoặc threat intelligence không?

Ma trận ưu tiên tham khảo:

| Exposure | Data/privilege impact | Hướng xử lý |
|---|---|---|
| Public, chứa dữ liệu hoặc quyền nhạy cảm | Critical/high | Xác minh khẩn cấp, containment phù hợp và ưu tiên remediation. |
| Public, không rõ owner hoặc dangling reference | High | Kiểm tra takeover/exposure, quarantine theo policy và xác minh owner. |
| Internal, credential hoặc quyền còn hiệu lực | High | Kiểm tra usage, revoke có kế hoạch và tìm workload liên quan. |
| Private, không có traffic nhưng có DR/retention | Variable | Xác minh mục đích, lịch sử phục hồi và policy trước khi quyết định. |
| Không rõ exposure hoặc dependency | Unknown | Thu thập thêm evidence; chưa xóa. |

Nếu phát hiện tài nguyên đang bị truy cập trái phép, xử lý theo incident response. Quy trình xóa orphan không thay thế containment và evidence preservation.

## 11. Xác minh orphan public IP và network resource

Public IP không gắn với compute có thể vẫn bị định tuyến, được tham chiếu trong DNS hoặc giữ trong allowlist của đối tác.

Kiểm tra:

- Association với network interface, load balancer, NAT hoặc managed service.
- DNS A/AAAA record và reverse DNS.
- Route, firewall, security group và allowlist.
- Certificate SAN và endpoint monitoring.
- Vendor integration và callback.
- Failover/DR configuration.
- Flow log và lịch sử association.
- Owner, cost center và change record.

Với load balancer không có backend, kiểm tra listener, DNS, health check, WAF policy và certificate trước khi xóa. Một load balancer có thể là điểm kết thúc TLS hoặc bảo vệ một endpoint khác dù target group hiện rỗng.

Sau khi xác minh, có thể gỡ association, đóng listener hoặc quarantine theo quy trình. Chỉ release IP khi đã xác nhận không còn DNS, firewall, vendor hoặc failover dependency. IP được release có thể được provider cấp cho bên khác; do đó cần xử lý mọi tham chiếu trước khi giải phóng.

## 12. Xác minh orphan storage, volume và snapshot

Storage mồ côi có thể chứa dữ liệu lâu hơn vòng đời ứng dụng. Xóa một volume hoặc snapshot có thể làm mất khả năng khôi phục, bằng chứng hoặc dữ liệu phải giữ theo hợp đồng.

Kiểm tra:

- Volume có attach vào instance, container hoặc database không?
- Snapshot có thuộc backup chain, replication hoặc DR plan không?
- Bucket có object access, replication, lifecycle hoặc event trigger không?
- Có legal hold, retention lock hoặc yêu cầu lưu trữ không?
- Data classification và encryption key là gì?
- Ai có quyền đọc, ghi, chia sẻ hoặc tạo public link?
- Có bản export, archive hoặc copy ở account/region khác không?
- Snapshot được tạo từ image hoặc hệ thống nào?
- Backup có được kiểm tra restore gần đây không?

Không xóa snapshot chỉ vì source volume đã bị xóa. Snapshot có thể là bản backup duy nhất hoặc giữ bằng chứng cần thiết. Không xóa storage khi chưa xác minh data owner và retention policy.

Nếu dữ liệu không còn cần thiết, áp dụng quy trình data disposal phù hợp: xác nhận approval, kiểm tra retention, xóa theo cơ chế provider, xác minh các bản sao và lưu evidence. Với encryption key, xem xét tác động của key deletion và khả năng khôi phục dữ liệu trước khi thực hiện.

## 13. Xác minh DNS dangling và certificate mồ côi

DNS record trỏ tới tài nguyên đã bị xóa có thể tạo điều kiện subdomain takeover nếu nhà cung cấp cho phép người khác claim lại endpoint tương ứng.

Kiểm tra:

- A/AAAA/CNAME/ALIAS và target hiện tại.
- Provider ownership và trạng thái resource đích.
- DNS zone, delegation, wildcard và split-horizon record.
- TTL, resolver cache và propagation.
- Certificate SAN, expiry và issuance history.
- Webhook, OAuth redirect URI và callback.
- Email/MX/SPF/DKIM/DMARC nếu thay đổi domain ảnh hưởng mail.
- Monitoring, allowlist và tài liệu tích hợp.

Không thử claim tài nguyên ở nhà cung cấp bên ngoài để chứng minh takeover nếu không có authorization. Xác minh bằng DNS, provider console/API read-only và xác nhận owner.

Khi decommission endpoint, gỡ DNS record và certificate theo đúng thứ tự dependency. Chờ TTL và propagation theo kế hoạch, sau đó kiểm tra từ resolver phù hợp. Một CNAME đã xóa khỏi zone chính vẫn có thể còn trong secondary zone hoặc cấu hình vendor.

Certificate không còn được dùng có thể bị revoke nếu policy yêu cầu, nhưng cần kiểm tra mutual TLS, pinning, renewal automation và thiết bị dự phòng trước khi thu hồi.

## 14. Xác minh orphan identity, key và secret

Identity mồ côi là rủi ro đáng kể vì credential có thể vẫn xác thực dù không còn người hoặc workload chịu trách nhiệm.

Các đối tượng cần rà soát:

- User account không còn employee hoặc vendor owner.
- Service account không còn workload.
- Cloud access key hoặc API key không có owner.
- OAuth application, client secret và refresh token cũ.
- SSH key, certificate và machine identity.
- Kubernetes service account và secret.
- CI/CD deploy key, runner token và webhook secret.
- Role, group hoặc policy attachment không còn dependency.

Trước khi disable hoặc revoke:

1. Xác định mọi workload, job và integration dùng credential.
2. Kiểm tra last-used cùng log authentication và token issuance.
3. Xác minh owner và business purpose.
4. Tìm bản sao trong secret manager, environment, pipeline và backup.
5. Chuẩn bị credential mới nếu workload hợp lệ còn cần truy cập.
6. Lên lịch rotation/revoke và theo dõi lỗi xác thực.
7. Xác nhận credential cũ không còn hiệu lực.
8. Xóa identity hoặc policy khi dependency đã được xử lý.

Không xóa user hoặc service account chỉ vì last-used cũ. Một credential không hoạt động có thể là emergency access hoặc DR identity. Các ngoại lệ phải có owner, kiểm soát và ngày review.

## 15. Xác minh orphan application, endpoint và Kubernetes resource

Ứng dụng bị decommission có thể để lại route, ingress, service, namespace, secret, volume hoặc webhook.

Kiểm tra:

- API catalog, gateway route và version.
- DNS và load balancer listener.
- Ingress, service, endpoint slice và network policy.
- Namespace, deployment, job, cronjob và operator.
- ConfigMap, secret, service account và role binding.
- PVC, PV, snapshot và storage class.
- Admission webhook, mutating/validating webhook.
- External secret, certificate và service mesh identity.
- Monitoring target, log sink và alert.
- Helm release, GitOps manifest và IaC state.

Namespace không có pod hiện tại có thể chứa policy, secret hoặc persistent volume cần giữ. Một ingress không có service backend có thể vẫn công khai hostname hoặc giữ certificate. Kiểm tra cả desired state và actual state; resource có thể được controller tự tạo lại sau khi xóa thủ công.

Decommission ứng dụng nên loại bỏ hoặc cập nhật manifest, pipeline và controller source of truth. Nếu chỉ xóa object runtime, GitOps có thể tạo lại nó ở lần reconcile tiếp theo.

## 16. Xác minh orphan CI/CD và supply chain resource

Tài nguyên pipeline cũ có thể giữ quyền deploy, đọc repository hoặc truy cập secret production.

Rà soát:

- Repository không còn maintainer hoặc project owner.
- Deploy key, token và webhook.
- Self-hosted runner, build agent và runner group.
- Artifact, package, image và release channel.
- Build service account và cloud federation trust.
- Pipeline variable, environment secret và signing key.
- Branch protection, release approval và artifact provenance.
- Mirror repository, fork và package namespace.
- Integration với ticket, chat, registry và deployment platform.

Runner không có job gần đây có thể vẫn có quyền truy cập production. Một webhook cũ có thể nhận event từ nguồn không còn đáng tin. Package không còn dự án sử dụng vẫn có thể bị tải bởi downstream consumer hoặc được tham chiếu trong lockfile.

Trước khi xóa repository hoặc artifact, kiểm tra legal retention, source of truth, dependency consumer và khả năng tái lập build. Thu hồi credential và quyền truy cập độc lập với việc xóa runner.

## 17. Xác minh SaaS và vendor integration

Tích hợp bên thứ ba có thể tồn tại sau khi dự án, hợp đồng hoặc người phụ trách đã kết thúc.

Kiểm tra:

- OAuth app và consent grant.
- API token, webhook, callback và shared secret.
- Vendor support account và remote access.
- SSO/SAML app, SCIM provisioning và group mapping.
- Data connector, export job và scheduled sync.
- Service principal và role assignment.
- Contract, renewal, termination và data return/deletion requirement.
- Audit log và quyền truy cập của vendor.
- Các tenant, environment hoặc workspace còn kết nối.

Một ứng dụng SaaS không có người dùng đăng nhập gần đây vẫn có thể có refresh token hoặc webhook hoạt động. Trước khi revoke, xác định luồng dữ liệu và hệ thống phụ thuộc để tránh làm gián đoạn đồng bộ hợp lệ.

Khi kết thúc tích hợp, thu hồi token, xóa consent, disable account, gỡ webhook, xóa dữ liệu theo hợp đồng và lưu xác nhận của vendor. Kiểm tra cả credential và callback ở phía tổ chức.

## 18. Quy trình lifecycle từ phát hiện đến xóa

Một quy trình chuẩn nên có các trạng thái rõ ràng và người chịu trách nhiệm.

~~~mermaid
flowchart TD
    A[Discover candidate resource] --> B[Enrich inventory and telemetry]
    B --> C[Resolve owner and dependencies]
    C --> D{Orphan confirmed?}
    D -->|No| E[Keep, relabel or assign owner]
    D -->|Unknown| F[Quarantine or hold for review]
    D -->|Yes| G[Check data, retention and risk]
    G --> H[Approval and deletion plan]
    H --> I[Grace period or quarantine]
    I --> J{No dependency or objection?}
    J -->|No| E
    J -->|Yes| K[Delete in controlled change]
    K --> L[Verify removal and residual references]
    L --> M[Update inventory and evidence]
~~~

Các bước:

1. Discover: phát hiện ứng viên từ inventory, telemetry hoặc decommission.
2. Enrich: bổ sung metadata, history, exposure và dependency.
3. Resolve: xác định owner, data owner và service owner.
4. Classify: orphan, idle, standby, unmanaged hoặc unknown.
5. Assess: đánh giá rủi ro bảo mật, dữ liệu, pháp lý và availability.
6. Plan: xác định thứ tự, cửa sổ, backup, rollback và approval.
7. Quarantine: hạn chế truy cập hoặc ngừng quảng bá theo policy.
8. Observe: theo dõi dependency, alert và phản hồi trong grace period.
9. Delete: thực hiện qua change có kiểm soát.
10. Verify: xác minh resource và tham chiếu liên quan đã được xử lý.
11. Record: cập nhật inventory, CMDB, IaC và evidence.
12. Learn: cải thiện guardrail để ngăn tái phát.

Nếu owner hoặc dependency chưa rõ, giữ trạng thái unknown và tiếp tục xác minh. Không tự động chuyển unknown thành delete.

## 19. Quarantine trước khi xóa

Quarantine là giai đoạn tạm thời giới hạn khả năng sử dụng hoặc truy cập trong khi xác minh tài nguyên có thể loại bỏ hay không.

Biện pháp quarantine tùy loại tài nguyên:

- Gỡ public association hoặc listener nhưng giữ resource trong thời gian quan sát.
- Disable key hoặc identity theo quy trình có khả năng khôi phục.
- Tạm ngừng webhook hoặc integration sau khi xác minh consumer.
- Chặn truy cập public tới bucket trong khi giữ dữ liệu.
- Gỡ DNS record sau khi xác minh owner và dependency, theo kế hoạch TTL.
- Cách ly VM hoặc workload theo incident/change procedure.
- Gắn tag pending-deletion và ngăn tạo mới reference.
- Chuyển quyền truy cập sang read-only hoặc restricted group khi phù hợp.

Quarantine có thể ảnh hưởng dịch vụ. Cần xác định tác động, owner, cửa sổ, rollback và monitoring trước khi thực hiện. Với resource chứa evidence của incident, bảo toàn bản gốc và phối hợp với incident response trước khi thay đổi.

Một grace period có thể là 7, 14 hoặc 30 ngày tùy policy và loại tài nguyên. Đây chỉ là ví dụ; thời gian thực tế cần phản ánh chu kỳ nghiệp vụ, retention, DR và mức rủi ro.

## 20. Approval và change plan

Xóa resource cần có phê duyệt tương ứng với mức độ tác động. Người thực hiện không nên tự xác nhận toàn bộ ownership, data retention và approval nếu quy trình yêu cầu phân tách nhiệm vụ.

Change plan nên ghi:

- Resource ID, account/project/region và loại tài nguyên.
- Lý do xác định là orphan.
- Owner, data owner và dependency owner.
- Evidence inventory, telemetry và decommission.
- Exposure và risk assessment.
- Data classification, retention và legal hold.
- Dependency graph và kết quả kiểm tra consumer.
- Quarantine/grace period và quan sát.
- Backup, export hoặc preservation nếu được phép.
- Các bước xóa theo thứ tự.
- Cửa sổ thay đổi, người thực hiện và approver.
- Rollback hoặc recovery plan.
- Verification criteria và evidence cần lưu.
- Điều kiện dừng và liên hệ escalation.

Với resource có dữ liệu nhạy cảm, quyền production, public exposure hoặc khả năng ảnh hưởng nhiều service, yêu cầu reviewer phù hợp theo policy. Không dùng một approval chung cho cả một danh sách resource nếu mỗi resource có owner, dependency hoặc tác động khác nhau.

## 21. Backup, retention và legal hold

Trước khi xóa, xác định dữ liệu có phải được giữ lại theo policy, hợp đồng, yêu cầu pháp lý hoặc nhu cầu phục hồi không.

Kiểm tra:

- Data classification và record owner.
- Retention schedule và deletion requirement.
- Legal hold hoặc investigation hold.
- Backup policy và recovery point.
- Replication, archive và immutable storage.
- Encryption key và khả năng giải mã.
- Data residency và vị trí lưu.
- Bản sao do vendor hoặc downstream system giữ.
- Quy trình chứng minh deletion nếu hợp đồng yêu cầu.

Backup không tự động là lý do giữ dữ liệu vô thời hạn. Ngược lại, việc hết hạn retention không cho phép xóa khi có legal hold. Quyết định phải theo policy và người có thẩm quyền.

Nếu cần preservation, tạo bản sao theo quy trình được duyệt, xác minh tính toàn vẹn, quyền truy cập và retention. Không đưa dữ liệu nhạy cảm sang kho không được bảo vệ chỉ để tiện trước khi xóa.

## 22. Thực hiện deletion có kiểm soát

Thứ tự xóa phụ thuộc dependency. Ví dụ decommission một public application có thể cần gỡ consumer, route, DNS, certificate, public IP, load balancer, compute, storage, IAM và monitoring reference theo kế hoạch.

Nguyên tắc:

- Dùng resource ID chính xác và account/region đã xác minh.
- Đọc lại target ngay trước thao tác.
- Xác nhận approval và change window còn hiệu lực.
- Kiểm tra dependency và retention lần cuối.
- Thực hiện từng nhóm theo thứ tự đã định.
- Ghi kết quả và timestamp cho mỗi bước.
- Dừng nếu có lỗi, dependency mới hoặc dấu hiệu tác động ngoài dự kiến.
- Không xóa hàng loạt theo tên gần giống hoặc wildcard thiếu kiểm soát.
- Không dùng credential cá nhân hoặc quyền admin rộng nếu có identity chuyên dụng phù hợp.
- Bảo đảm thao tác được ghi audit.

Với automation, cần dry-run, explicit allowlist, idempotency, rate limit, approval gate và log từng resource ID. Một lệnh xóa không được suy luận target từ output không ổn định hoặc tên display dễ trùng.

## 23. Ví dụ quy trình decommission an toàn

Giả sử một ứng dụng đã được ngừng. Inventory cho thấy một public IP, load balancer, hai volume, một snapshot, DNS record, certificate và service account vẫn còn.

Quy trình:

1. Đối chiếu decommission ticket và xác nhận service owner.
2. Kiểm tra traffic, DNS query, load balancer log và service discovery trong chu kỳ nghiệp vụ phù hợp.
3. Kiểm tra backend, listener, health check và API route.
4. Xác minh volume, snapshot và backup có legal/retention/DR dependency không.
5. Kiểm tra certificate, mutual TLS client và automation renewal.
6. Tìm service account trong deployment, pipeline, job và secret manager.
7. Lập dependency graph và change plan theo từng resource ID.
8. Disable service account sau khi chuyển workload hợp lệ.
9. Gỡ route/listener và DNS theo thứ tự, theo dõi lỗi hoặc consumer còn sót.
10. Giữ storage cần thiết theo retention; xóa phần đã được phê duyệt.
11. Release public IP sau khi xác minh mọi tham chiếu.
12. Cập nhật CMDB, service catalog, IaC và monitoring.
13. Chạy post-change verification và lưu evidence.

Không xóa đồng thời mọi resource chỉ vì ticket ứng dụng đã đóng. Tài nguyên lưu trữ, backup hoặc certificate có thể có vòng đời khác ứng dụng.

## 24. Verification sau khi xóa

Deletion API trả thành công chưa chứng minh toàn bộ attack surface đã được loại bỏ. Có thể còn tham chiếu, replica, bản sao hoặc tài nguyên do controller tái tạo.

Kiểm tra:

- Resource ID không còn trong account/project/region mục tiêu.
- Public IP, listener, endpoint hoặc DNS reference không còn hoạt động ngoài dự kiến.
- Certificate và credential đã revoke hoặc hết hiệu lực theo kế hoạch.
- IAM policy và trust relationship không còn quyền thừa.
- Storage replica, snapshot, backup và export được xử lý theo retention.
- Route, firewall, allowlist và security group được cập nhật.
- Queue, webhook, scheduler và integration không còn gọi resource.
- IaC state và GitOps desired state không tạo lại resource.
- Monitoring, alert và inventory không còn target lỗi thời.
- Billing và resource graph phản ánh trạng thái mới.
- Service health và business workflow vẫn hoạt động.

Nếu resource vẫn xuất hiện sau khi xóa, xác định nguồn tạo lại: autoscaling, controller, IaC, backup restore, scheduled job hoặc provider-managed lifecycle. Xử lý source of truth trước khi thử xóa lặp lại.

## 25. Rollback và điều kiện dừng

Một số thao tác có thể đảo ngược, số khác không. Kế hoạch cần phân biệt rõ.

Có thể đảo ngược trong một số trường hợp:

- Disable/enable identity.
- Gỡ/gắn lại listener hoặc association.
- Tắt/bật webhook.
- Chuyển bucket policy sang read-only.
- Gỡ DNS record nếu còn quyền quản lý và target hợp lệ.

Khó hoặc không thể đảo ngược:

- Xóa volume hoặc snapshot không có backup.
- Release public IP có thể làm mất quyền giữ địa chỉ.
- Xóa encryption key có thể làm dữ liệu không thể giải mã.
- Xóa account hoặc tenant chứa nhiều resource.
- Xóa repository hoặc artifact không còn bản sao.
- Purge dữ liệu bị ràng buộc retention.

Điều kiện dừng:

- Owner hoặc data owner phản đối với căn cứ hợp lệ.
- Dependency mới được phát hiện.
- Legal hold hoặc retention chưa rõ.
- Backup/restore không đạt.
- Resource ID hoặc scope không khớp.
- Approval hết hiệu lực.
- Có dấu hiệu outage, data loss hoặc incident.
- Automation target không xác định duy nhất.

Khi dừng, ghi trạng thái, lý do, người quyết định và hành động tiếp theo. Không tiếp tục vì change window sắp hết.

## 26. Tự động hóa orphan detection với guardrail

Tự động hóa phù hợp cho việc phát hiện và ưu tiên ứng viên. Xóa tự động chỉ nên áp dụng cho loại tài nguyên, điều kiện và scope đã được policy phê duyệt rõ ràng.

Guardrail cần có:

- Inventory đầy đủ và đồng bộ.
- Stable resource ID và owner metadata.
- Rule theo loại tài nguyên.
- Cửa sổ quan sát phù hợp.
- Exclusion cho DR, legal hold và regulated asset.
- Grace period và notification tới owner.
- Quarantine trước deletion khi cần.
- Approval gate theo risk tier.
- Dry-run và preview target list.
- Explicit allowlist hoặc policy scope.
- Rate limit và batch size.
- Audit log bất biến hoặc được bảo vệ.
- Verification và rollback strategy.
- Kill switch cho automation.

Ví dụ logic ở mức khái niệm:

~~~text
for each candidate resource:
    if resource has legal_hold or protected_tag:
        skip and record reason
    if owner is unknown:
        mark needs_review
        notify asset_governance
        continue
    if dependency_check is incomplete:
        mark needs_review
        continue
    if no_usage_window is shorter than policy_window:
        continue
    if resource is not confirmed orphan:
        continue
    create quarantine proposal
    wait for approval and grace period
    recheck owner, dependency and exposure
    if all deletion gates pass:
        delete exact resource_id
        verify absence and residual references
        record evidence
~~~

Đây là pseudocode minh họa. Không dùng trực tiếp làm script xóa trong production. Rule thực tế cần kiểm thử, review và tích hợp với policy của tổ chức.

## 27. Ngăn orphan resource tái xuất hiện

Phòng ngừa cần bắt đầu từ lúc tạo resource và tiếp tục đến decommission.

Kiểm soát:

- Bắt buộc owner, service ID, environment và cost center khi provision.
- Dùng IaC hoặc catalog chuẩn để theo dõi nguồn tạo.
- Gắn expiry date cho resource tạm thời.
- Tự động nhắc owner trước expiry.
- Yêu cầu change ticket cho public IP, DNS, listener và privileged identity.
- Dùng short-lived credential và workload identity.
- Có quy trình offboarding vendor và project.
- Tạo dependency graph và service catalog liên kết.
- Quét định kỳ orphan candidate và unmanaged asset.
- Tích hợp decommission checklist vào change lifecycle.
- Kiểm tra IaC drift và resource tạo thủ công.
- Yêu cầu owner xác nhận định kỳ cho tài nguyên critical.
- Đưa deletion evidence vào audit và asset lifecycle record.

Tag owner không đủ nếu không có cơ chế kiểm tra người đó còn chịu trách nhiệm. Ownership cần có team, contact hoặc service record có thể chuyển giao khi nhân sự thay đổi.

## 28. Chỉ số và báo cáo

Đo lường giúp đánh giá mức độ giảm attack surface và chất lượng lifecycle.

| Chỉ số | Ý nghĩa |
|---|---|
| Orphan candidate count | Số tài nguyên được phát hiện cần xác minh. |
| Confirmed orphan count | Số tài nguyên đã xác nhận không còn owner/dependency hợp lệ. |
| Time to owner resolution | Thời gian xác định owner cho ứng viên. |
| Quarantine aging | Thời gian tài nguyên ở trạng thái quarantine. |
| Deletion completion rate | Tỷ lệ tài nguyên đã được xóa sau approval. |
| Reappeared resource rate | Tỷ lệ resource tái xuất do IaC/controller hoặc quy trình khác. |
| Public orphan exposure | Số orphan public IP, DNS, endpoint hoặc storage. |
| Orphan credential count | Số identity/key/token không còn owner hoặc workload. |
| Data retention exceptions | Số tài nguyên giữ lại theo legal/retention/DR. |
| Verification coverage | Tỷ lệ deletion có post-change verification đầy đủ. |
| False deletion rate | Số trường hợp phải restore hoặc mở lại do xóa nhầm. |
| Cost reduction | Chi phí được loại bỏ sau khi xác minh resource đã decommission. |

Không đặt mục tiêu chỉ dựa trên số lượng xóa. Một nhóm có thể giảm số orphan bằng cách gắn tag tùy tiện hoặc xóa tài nguyên quá sớm. Theo dõi false deletion, service impact, residual exposure và exception aging cùng với cost reduction.

## 29. Tình huống thực hành: DNS dangling sau khi ngừng ứng dụng

Một nhóm ngừng ứng dụng portal-old.example.test. Compute và load balancer đã bị xóa, nhưng DNS CNAME vẫn trỏ tới hostname của một dịch vụ cloud đã bị giải phóng. Scanner báo nguy cơ subdomain takeover.

Phân tích:

1. Xác minh DNS zone, CNAME target và thời điểm thay đổi.
2. Kiểm tra service provider resource ID và trạng thái ownership.
3. Xác định certificate SAN, wildcard và các client còn gọi hostname.
4. Kiểm tra redirect, OAuth callback, webhook và email link.
5. Xác nhận owner ứng dụng và change record decommission.
6. Xác định provider cho phép claim lại target hay không bằng tài liệu/API read-only.
7. Không thử claim target nếu không có authorization.
8. Phê duyệt gỡ DNS record và certificate reference.
9. Theo dõi TTL/propagation từ resolver phù hợp.
10. Quét lại hostname và tìm record tương tự trong zone khác.
11. Cập nhật inventory, domain register và decommission checklist.

Nếu hostname vẫn được dùng trong callback hoặc tài liệu khách hàng, cần phối hợp migration trước khi xóa. Nếu target có thể bị claim, ưu tiên xử lý exposure theo quy trình incident/security.

## 30. Tình huống thực hành: service account không còn owner

Một service account legacy-exporter không có owner hiện tại. IAM báo last-used 120 ngày trước, nhưng account vẫn có quyền đọc bucket chứa dữ liệu khách hàng. Một job chạy theo quý có thể sử dụng account này.

Cách xử lý:

- Kiểm tra scheduler, job history, pipeline và audit log trong chu kỳ dài hơn một quý nếu cần.
- Tìm mọi policy attachment và workload identity reference.
- Xác định bucket, prefix và loại dữ liệu account có thể đọc.
- Hỏi owner service catalog và data owner.
- Kiểm tra DR/runbook và batch processing schedule.
- Nếu job còn hợp lệ, chuyển sang identity có owner và scope hẹp.
- Nếu không còn sử dụng, revoke key/token, disable account theo change plan.
- Xác minh credential cũ không còn xác thực và policy đã gỡ.
- Theo dõi job thất bại hoặc authentication attempt sau disable.
- Xóa account khi hết grace period và approval đã đạt.

Không xóa account chỉ từ tín hiệu last-used. Quy trình theo quý có thể không xuất hiện trong cửa sổ quan sát ngắn.

## 31. Checklist Delete orphan resource

### Phát hiện và xác minh

- [ ] Resource có ID ổn định và account/project/region chính xác.
- [ ] Inventory, CMDB, IaC và telemetry đã được đối chiếu.
- [ ] Owner, service owner và data owner đã được xác định hoặc escalation.
- [ ] Dependency graph bao gồm DNS, network, identity, storage và workload.
- [ ] Đã phân biệt orphan với idle, standby, DR và unmanaged resource.
- [ ] Exposure, dữ liệu, quyền và business impact đã được đánh giá.
- [ ] Retention, legal hold, backup và recovery requirement đã được kiểm tra.

### Phê duyệt và thực hiện

- [ ] Change plan ghi rõ resource ID, thứ tự và người thực hiện.
- [ ] Approval phù hợp với risk tier.
- [ ] Quarantine/grace period đã hoàn tất hoặc có lý do ngoại lệ.
- [ ] Backup/preservation được xác minh nếu cần.
- [ ] Rollback và điều kiện dừng đã được xác định.
- [ ] Deletion dùng target chính xác, không wildcard mơ hồ.
- [ ] Audit log và evidence được ghi nhận.

### Xác minh và phòng ngừa

- [ ] Resource đã biến mất khỏi inventory/provider scope.
- [ ] DNS, route, credential và dependency residual đã được xử lý.
- [ ] IaC/controller không tạo lại resource ngoài dự kiến.
- [ ] Service health và workflow hợp lệ không bị ảnh hưởng.
- [ ] CMDB, service catalog, billing và monitoring đã cập nhật.
- [ ] Exception có owner, expiry và review date.
- [ ] Lifecycle guardrail được cải thiện để ngăn tái phát.

## 32. Những sai lầm thường gặp

**Xóa chỉ vì không có traffic.** Tài nguyên có thể phục vụ DR, batch hoặc chu kỳ nghiệp vụ dài. Dùng cửa sổ quan sát phù hợp và xác minh owner.

**Coi thiếu tag là orphan.** Metadata có thể chưa đồng bộ. Kiểm tra CMDB, IaC, service catalog và owner.

**Xóa volume hoặc snapshot theo VM đã decommission.** Storage có thể là backup duy nhất hoặc cần giữ theo retention. Xác minh data owner và recovery requirement.

**Chỉ xóa resource runtime.** IaC hoặc GitOps có thể tạo lại. Sửa source of truth và kiểm tra reconcile.

**Release public IP trước khi gỡ DNS.** DNS hoặc vendor allowlist có thể trỏ tới địa chỉ được cấp lại. Xử lý mọi tham chiếu trước khi release.

**Thu hồi credential mà không tìm consumer.** Job hoặc integration hợp lệ có thể bị gián đoạn. Tìm dependency và chuẩn bị rotation.

**Xóa hàng loạt theo tên.** Tên có thể trùng giữa account, region hoặc môi trường. Dùng stable resource ID và review target.

**Không có grace period.** Owner hoặc consumer có thể chưa kịp phản hồi. Dùng thời hạn theo policy và risk.

**Không lưu evidence.** Không thể chứng minh vì sao xóa hoặc điều tra tác động. Lưu approval, target, timestamp và verification.

**Đếm số resource đã xóa làm thành tích.** Có thể khuyến khích xóa nhầm. Theo dõi false deletion, residual exposure và recurrence.

## 33. Tiêu chí hoàn thành

Một quy trình Delete orphan resource đạt chất lượng khi có thể chứng minh:

- Orphan candidate được phát hiện từ nguồn inventory và telemetry đáng tin cậy.
- Owner, data owner và dependency đã được xác minh.
- Tài nguyên orphan được phân biệt với idle, standby, DR và unmanaged resource.
- Exposure, dữ liệu, quyền, retention và blast radius đã được đánh giá.
- Tài nguyên chứa evidence hoặc chịu legal hold được bảo toàn đúng quy trình.
- Quarantine, grace period và approval tuân thủ policy.
- Deletion dùng đúng resource ID và change plan có kiểm soát.
- Backup, rollback và điều kiện dừng đã được xem xét.
- DNS, credential, policy, storage copy và dependency residual đã được xử lý.
- Post-delete verification chứng minh tài nguyên không còn và hệ thống hợp lệ vẫn hoạt động.
- IaC, controller, CMDB, service catalog, billing và monitoring được cập nhật.
- Có audit trail, owner và bằng chứng cho quyết định xóa.
- Lifecycle guardrail giúp tài nguyên mới luôn có owner, expiry và decommission path.
- Chỉ số theo dõi cả giảm exposure lẫn xóa nhầm và tái xuất.

Nếu chưa thể xác minh owner, dependency, retention hoặc phạm vi xóa, giữ tài nguyên ở trạng thái cần review hoặc quarantine theo policy. Một tài nguyên chỉ nên được xóa khi bằng chứng và phê duyệt cho thấy việc đó an toàn.

## Thuật ngữ cần nhớ

- **Orphan resource:** tài nguyên còn tồn tại nhưng không còn owner, mục đích hoặc dependency hợp lệ được xác nhận.
- **Idle resource:** tài nguyên ít hoạt động nhưng vẫn có owner hoặc mục đích.
- **Standby/DR resource:** tài nguyên dự phòng hoặc phục vụ khôi phục thảm họa.
- **Asset inventory:** danh mục tài sản, owner, môi trường và trạng thái.
- **Dependency graph:** mô hình quan hệ giữa tài nguyên và thành phần phụ thuộc.
- **Quarantine:** trạng thái giới hạn truy cập hoặc sử dụng trong khi xác minh.
- **Grace period:** khoảng chờ trước khi thực hiện deletion.
- **Decommission:** quy trình ngừng dịch vụ và xử lý các tài nguyên liên quan.
- **Dangling DNS:** bản ghi DNS trỏ tới tài nguyên đích không còn được kiểm soát.
- **Legal hold:** yêu cầu bảo toàn dữ liệu phục vụ pháp lý hoặc điều tra.
- **Retention:** thời gian và điều kiện lưu giữ dữ liệu.
- **IaC:** quản lý hạ tầng bằng mã nguồn có thể kiểm soát phiên bản.
- **Blast radius:** phạm vi tác động có thể xảy ra khi thay đổi hoặc xóa tài nguyên.
- **Post-delete verification:** kiểm tra sau xóa để xác nhận resource và tham chiếu dư đã được xử lý.
- **False deletion:** xóa nhầm tài nguyên còn cần thiết, gây gián đoạn hoặc mất dữ liệu.

