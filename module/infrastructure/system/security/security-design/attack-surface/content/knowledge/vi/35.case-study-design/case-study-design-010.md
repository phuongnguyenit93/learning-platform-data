# Thiết kế monitoring

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thiết kế case study**. Bài học hướng dẫn cách thiết kế monitoring để phát hiện thay đổi và hành vi bất thường trên bề mặt tấn công của ứng dụng, API, cloud, danh tính, mạng và chuỗi cung ứng. Một thiết kế tốt liên kết tài sản quan trọng với tín hiệu có thể quan sát, quy tắc phát hiện, người chịu trách nhiệm và hành động phản hồi; đồng thời xác định khoảng trống telemetry để tránh nhầm lẫn giữa “không có cảnh báo” và “không có rủi ro”.

## 1. Monitoring attack surface là gì?

**Attack-surface monitoring** là hoạt động thu thập, phân tích và cảnh báo về trạng thái phơi bày, thay đổi cấu hình, luồng kết nối và hành vi liên quan đến các điểm vào của hệ thống. Monitoring giúp nhận biết khi tài sản mới xuất hiện, endpoint mở rộng quyền truy cập, credential được sử dụng bất thường hoặc một kiểm soát bảo mật ngừng hoạt động.

Monitoring không chỉ theo dõi uptime hoặc CPU. Nó cần quan sát cả:

- **Asset exposure:** domain, IP, listener, API route, storage, cloud resource và dịch vụ public.
- **Identity:** đăng nhập, cấp quyền, thay đổi role, token, service account và trust relationship.
- **Network and traffic:** ingress, egress, east-west connection, DNS, firewall decision và data transfer.
- **Application and API:** request pattern, authentication failure, authorization denial, error, abuse và thay đổi schema.
- **Data access:** truy cập, export, download, thay đổi quyền và hành vi bất thường trên kho dữ liệu.
- **Configuration and lifecycle:** drift, resource creation/deletion, policy change, certificate và decommission.
- **Supply chain:** repository, build runner, artifact, dependency, signing và deployment event.
- **Security control health:** agent, audit source, log forwarding, alert pipeline và policy enforcement.

## 2. Bắt đầu từ mục tiêu và rủi ro

Không nên tạo alert chỉ vì một log field có sẵn. Trước tiên, xác định mục tiêu phát hiện và rủi ro cần giảm:

1. Tài sản hoặc attack path nào cần được bảo vệ?
2. Sự kiện nào cho thấy exposure hoặc quyền đã thay đổi?
3. Hành vi nào có thể là dấu hiệu dò quét, khai thác, di chuyển ngang hoặc exfiltration?
4. Kiểm soát nào có thể bị tắt hoặc bị bypass?
5. Ai cần nhận cảnh báo và hành động nào cần thực hiện?
6. Tín hiệu nào đủ để phân biệt hoạt động bình thường với sự kiện đáng điều tra?

Ví dụ mục tiêu: phát hiện security group mở cổng quản trị ra Internet; phát hiện service account được cấp quyền wildcard; phát hiện API có tỷ lệ authorization denial tăng bất thường; phát hiện workload mới truy cập database ngoài baseline; phát hiện audit log của cloud account quan trọng ngừng gửi.

Mỗi mục tiêu nên gắn với tài sản, threat scenario, mức ưu tiên, nguồn dữ liệu và tiêu chí phát hiện. Điều này giúp review xem monitoring có thực sự bao phủ rủi ro hay chỉ thu thập log chung chung.

## 3. Xác định tài sản và phạm vi monitoring

Tài sản cần được theo dõi theo mức quan trọng và exposure. Một inventory tối thiểu nên có:

| Nhóm tài sản | Thuộc tính cần theo dõi |
|---|---|
| Public endpoint | Hostname, IP, port, route, certificate, DNS và nguồn truy cập |
| API/application | Service, version, route, auth mode, error, rate và owner |
| Cloud resource | Account/project, region, resource ID, public access và policy |
| Identity | Principal, role, group, scope, credential, federation và session |
| Network | Security group, firewall, route, ingress/egress và flow |
| Data store | Database, bucket, key, access policy, export và backup |
| Workload | VM, container, pod, serverless function, service identity và image |
| Supply chain | Repository, branch, runner, registry, artifact và deploy pipeline |
| Security control | Agent, audit log, policy engine, alert route và telemetry heartbeat |

Mỗi tài sản cần owner, môi trường, criticality, data classification, lifecycle và quan hệ phụ thuộc. Nếu inventory không có owner hoặc định danh ổn định, cảnh báo sẽ khó được phân công và xử lý chính xác.

Phân biệt production, staging, development và sandbox. Không áp dụng cùng ngưỡng cho mọi môi trường nếu mức traffic, exposure và hậu quả khác nhau. Tài sản dùng chung hoặc thuộc nhà cung cấp cần được đánh dấu để xác định quyền quan sát và giới hạn dữ liệu.

## 4. Xây dựng monitoring coverage matrix

Coverage matrix liên kết rủi ro với tín hiệu và hành động. Ví dụ:

| Rủi ro / use case | Nguồn telemetry | Tín hiệu phát hiện | Hành động ban đầu |
|---|---|---|---|
| Public exposure mới | Cloud audit, resource inventory, DNS | Public IP, listener hoặc storage policy mới | Xác minh change record và owner; hạn chế exposure nếu trái phép |
| Quyền IAM tăng bất thường | IAM audit, identity provider | Role mới, wildcard action, trust policy thay đổi | Kiểm tra actor, approval và phạm vi quyền |
| API abuse | API gateway, WAF, application log | Request burst, auth failure, route probing | Rate limit, xác minh nguồn và bảo vệ account |
| Cross-tenant access | Application audit, authorization log | Denial/allow pattern bất thường, object access ngoài tenant | Điều tra principal, resource và query scope |
| Data exfiltration | Storage audit, flow log, DLP | Export lớn, download bất thường, egress mới | Giới hạn luồng, bảo toàn log và đánh giá dữ liệu |
| Lateral movement | Network flow, EDR, workload identity | Kết nối east-west mới hoặc admin protocol bất thường | Cô lập workload và kiểm tra credential |
| Config drift | IaC state, cloud config, audit event | Observed state khác desired state | Xác minh thay đổi và khôi phục theo quy trình |
| Audit source mất tín hiệu | Agent heartbeat, log pipeline metrics | Không có event hoặc heartbeat trong ngưỡng | Kiểm tra pipeline và xử lý như coverage gap |

Ma trận cần có thêm owner, severity, thời gian phát hiện mục tiêu, retention và test case. Một use case không có nguồn dữ liệu hoặc người xử lý chưa thể coi là monitoring hoàn chỉnh.

## 5. Thiết kế kiến trúc telemetry

Một kiến trúc phổ biến có các lớp:

1. **Sources:** cloud audit, API gateway, WAF, application, identity provider, firewall, DNS, host/EDR, database, storage, CI/CD và control plane.
2. **Collectors/forwarders:** agent, API integration, event subscription, syslog, OpenTelemetry collector hoặc cloud-native export.
3. **Transport and buffering:** message bus, queue hoặc forwarder có retry và backpressure.
4. **Normalization and enrichment:** chuẩn hóa timestamp, asset ID, principal, environment, region, request ID và threat context.
5. **Storage and analytics:** log store, SIEM, data lake, detection engine và dashboard.
6. **Alert and response:** routing, on-call, ticket, SOAR/playbook và incident management.

```mermaid
flowchart LR
    subgraph SRC[Telemetry sources]
        C[Cloud audit]
        I[Identity]
        N[Network / DNS]
        A[API / Application]
        W[Workload / EDR]
        P[CI/CD and supply chain]
    end
    SRC --> F[Collectors and forwarders]
    F --> Q[Buffer / transport]
    Q --> X[Normalize and enrich]
    X --> S[Log store / SIEM]
    S --> D[Detection rules and dashboards]
    D --> R[Alert routing / incident response]
```

Các lớp cần có authentication giữa collector và backend, mã hóa khi truyền, quyền truy cập tối thiểu và audit đối với thao tác truy vấn hoặc xóa log. Dữ liệu telemetry có thể chứa hostname, IP, account ID và thông tin người dùng; cần phân loại và bảo vệ tương ứng.

## 6. Chuẩn hóa và liên kết sự kiện

Các nguồn log thường dùng tên trường, định dạng timestamp và định danh khác nhau. Chuẩn hóa giúp tương quan sự kiện từ nhiều lớp.

Trường hữu ích có thể gồm:

- `event_time` và `ingest_time` để phân biệt thời điểm xảy ra với thời điểm nhận.
- `event_id`, `source`, `event_type` và `action`.
- `asset_id`, `service`, `environment`, `account`, `region` và `resource_id`.
- `principal_id`, `role`, `session_id` và `authentication_result`.
- `src_ip`, `dst_ip`, `src_port`, `dst_port`, `protocol` và `hostname`.
- `request_id`, `trace_id`, `tenant_id` và `route` khi phù hợp.
- `policy_decision`, `severity`, `change_id` và `owner`.

Đồng bộ thời gian giữa hệ thống và giữ cả event time lẫn ingest time để phát hiện trễ hoặc mất event. Không dùng địa chỉ IP làm định danh duy nhất cho asset vì IP có thể thay đổi, dùng chung hoặc được tái cấp phát. Kết hợp resource ID, identity và inventory để enrich.

Không ghi access token, password, private key, session cookie hoặc payload nhạy cảm đầy đủ vào log. Nếu cần tương quan, dùng ID hoặc fingerprint an toàn và giới hạn quyền truy cập dữ liệu gốc.

## 7. Thiết kế detection use case

Một detection use case nên mô tả:

1. **Threat scenario:** hành vi hoặc thay đổi nào cần phát hiện.
2. **Scope:** tài sản, môi trường, principal và nhóm được áp dụng.
3. **Data source:** log/event bắt buộc và điều kiện chất lượng dữ liệu.
4. **Logic:** điều kiện, ngưỡng, cửa sổ thời gian, baseline hoặc tương quan.
5. **Severity:** mức ưu tiên và lý do.
6. **Triage context:** thông tin cần hiển thị cho analyst.
7. **Response:** hành động an toàn ban đầu và người chịu trách nhiệm.
8. **Test:** cách mô phỏng sự kiện và xác minh alert.
9. **Limitations:** false positive, false negative và khoảng trống telemetry.

Ví dụ detection logic dạng mô tả:

```text
Use case: New public management listener
Scope: production cloud accounts
Signal:
  - security_group_rule_created OR firewall_policy_changed
Condition:
  - destination_port in management_ports
  - source_range includes unrestricted_internet
Enrichment:
  - asset_owner, service_criticality, change_record
Severity:
  - high unless approved exception is current
Response:
  - notify cloud-security-oncall
  - verify actor and approval
  - restrict rule if unauthorized under incident playbook
```

Logic phải tính đến policy kế thừa, IPv6, rule ở host, load balancer và thay đổi hợp lệ. Chỉ dựa trên một event tạo rule có thể tạo false positive nếu rule được tạo rồi xóa ngay; cần đọc lại effective state hoặc tương quan chuỗi event.

## 8. Theo dõi thay đổi attack surface

Các sự kiện thay đổi thường cần giám sát:

- Domain, DNS record, certificate, public IP, listener hoặc route mới.
- Thay đổi security group, firewall, network ACL, ingress, egress và peering.
- Public access bật trên bucket, database, dashboard hoặc control plane.
- Thêm API route, debug endpoint, webhook hoặc integration.
- IAM role, trust relationship, OAuth app, service account hoặc permission thay đổi.
- Tạo, xóa hoặc thay đổi workload, image, serverless trigger và deployment.
- Agent, audit source, logging, encryption hoặc backup bị tắt.
- Tài nguyên mới không có owner hoặc không có trong inventory.

Đối chiếu event với desired state, change record và owner. Một thay đổi được phê duyệt vẫn cần được ghi nhận; thay đổi trái phép cần escalation. Không tự động coi mọi thay đổi ngoài giờ là độc hại, cũng không tự động chấp nhận thay đổi chỉ vì actor có quyền quản trị.

## 9. Phát hiện hành vi bất thường và attack path

Monitoring có thể kết hợp nhiều tín hiệu để nhận diện chuỗi hành vi:

- Dò endpoint hoặc route, sau đó tăng authentication failure.
- Đăng nhập thành công từ principal hoặc nguồn khác thường, tiếp theo là privilege change.
- Workload mới kết nối đến database, metadata endpoint hoặc control plane.
- Service account đọc dữ liệu vượt baseline rồi tạo egress đến đích mới.
- CI runner tải dependency bất thường, tạo artifact mới và triển khai vào production.
- Thay đổi firewall hoặc audit policy trước khi có hành vi truy cập dữ liệu.

Khi tương quan, giữ mối liên hệ giữa principal, asset, request ID, session, trace và change ID. Một sự kiện riêng lẻ có thể bình thường; chuỗi theo thời gian và quan hệ tài sản có thể cho thấy một attack path đang hình thành.

Không dựa hoàn toàn vào anomaly score. Kết hợp rule dựa trên policy, allowlist có thời hạn, baseline hành vi và điều tra của analyst. Với hệ thống có traffic thay đổi theo mùa hoặc chu kỳ nghiệp vụ, baseline cần được điều chỉnh theo ngữ cảnh.

## 10. Thiết kế alert có thể hành động

Một alert tốt phải giúp người nhận biết cần làm gì. Nội dung alert nên có:

- Tên use case, severity và lý do kích hoạt.
- Thời điểm, tài sản, môi trường, account/tenant và owner.
- Principal, nguồn, đích, route hoặc resource liên quan.
- Sự kiện gốc, chuỗi tương quan và link đến evidence.
- Change record hoặc exception liên quan nếu tìm thấy.
- Tác động tiềm năng và bước triage đầu tiên.
- Người/on-call nhận trách nhiệm và thời hạn phản hồi.

Tránh alert chỉ ghi “suspicious activity detected” mà không có asset hoặc context. Gộp các sự kiện lặp theo incident key khi phù hợp, nhưng không gộp đến mức che khuất nhiều tài sản hoặc principal khác nhau.

Định nghĩa severity dựa trên exposure, criticality, hành động, dữ liệu và bằng chứng khai thác. Có thể dùng mức critical/high/medium/low nhưng phải có tiêu chí cụ thể, SLA phản hồi và escalation.

## 11. Đo chất lượng monitoring

Không chỉ đo số lượng alert. Các chỉ số hữu ích:

- **Coverage:** tỷ lệ tài sản quan trọng có telemetry và use case phù hợp.
- **Detection latency:** thời gian từ sự kiện đến khi phát hiện.
- **Ingestion latency:** thời gian từ event time đến ingest time.
- **MTTA:** thời gian trung bình từ alert đến khi có người xác nhận.
- **MTTR/containment time:** thời gian từ phát hiện đến containment hoặc khôi phục.
- **False positive rate:** tỷ lệ cảnh báo không cần hành động sau triage.
- **False negative:** sự kiện mô phỏng hoặc đã biết không được phát hiện.
- **Telemetry health:** tỷ lệ nguồn hoạt động, heartbeat và log pipeline thành công.
- **Alert actionability:** tỷ lệ alert có owner, context và response rõ ràng.
- **Exception age:** tuổi và số lượng ngoại lệ hoặc allowlist quá hạn.

Phân tách chỉ số theo asset criticality, môi trường và use case. Một tỷ lệ coverage tổng thể cao có thể che khuất việc thiếu telemetry ở identity provider hoặc control plane quan trọng.

## 12. Quản lý false positive và khoảng trống telemetry

False positive thường xuất hiện khi:

- Tài nguyên được tạo bởi deployment hợp lệ nhưng chưa đồng bộ change record.
- IP hoặc hostname thay đổi do autoscaling hoặc CDN.
- Hoạt động định kỳ tạo traffic khác baseline.
- Một event bị gửi trùng hoặc đến muộn.
- Rule không xét policy kế thừa hoặc exception có thời hạn.

Giảm false positive bằng cách enrich asset/owner, chuẩn hóa event, xác nhận effective state, tương quan change record và điều chỉnh cửa sổ thời gian. Không tạo suppression vô thời hạn cho một alert chỉ vì nó thường xuyên xuất hiện.

Khoảng trống telemetry cũng là một finding. Nếu audit log bị tắt, agent mất heartbeat hoặc collector không nhận event, monitoring phải tạo cảnh báo riêng. Không diễn giải việc không có log thành bằng chứng rằng không có hoạt động.

## 13. Bảo vệ telemetry và quyền riêng tư

Log có thể tiết lộ topology, account, hostname, IP, hành vi người dùng và dữ liệu cá nhân. Cần:

- Mã hóa log khi truyền và lưu trữ.
- Phân quyền truy vấn theo vai trò và mục đích.
- Audit thao tác đọc, export, xóa và thay đổi retention.
- Giới hạn dữ liệu được thu thập và che secret/payload nhạy cảm.
- Xác định retention theo yêu cầu pháp lý, hợp đồng và điều tra.
- Bảo vệ tính toàn vẹn, chống sửa/xóa trái phép và có bản sao phù hợp.
- Tách quyền quản trị workload khỏi quyền xóa audit evidence.
- Kiểm tra vùng lưu trữ và chuyển dữ liệu telemetry qua biên giới khi áp dụng.

Không thu thập toàn bộ payload chỉ để tăng khả năng tìm kiếm nếu metadata đủ để phát hiện. Khi cần payload để điều tra, giới hạn nguồn, thời gian, quyền truy cập và cách lưu.

## 14. Quy trình vận hành và tích hợp incident response

Monitoring chỉ có giá trị khi alert dẫn đến hành động. Quy trình vận hành cần quy định:

1. Ai nhận alert và trong thời gian nào phải xác nhận?
2. Analyst cần kiểm tra asset, principal, change, evidence và attack path nào?
3. Khi nào cần gọi incident commander, service owner hoặc cloud/security on-call?
4. Ai có quyền containment: disable route, revoke credential, restrict network hoặc isolate workload?
5. Bằng chứng nào phải bảo toàn trước khi thay đổi?
6. Khi nào chuyển finding sang vulnerability management hoặc change lifecycle?
7. Điều kiện khôi phục và đóng incident là gì?

Playbook nên có hành động an toàn theo từng loại cảnh báo. Ví dụ public storage exposure có thể cần xác minh policy hiệu lực, hạn chế public access, bảo toàn audit log và đánh giá dữ liệu đã truy cập. Alert IAM privilege change có thể cần kiểm tra actor, approval, session và quyền mới.

## 15. Ví dụ case study: monitoring cho nền tảng SaaS nhiều tenant

Một nền tảng SaaS có public API gateway, identity provider, profile service, database dùng chung, object storage và CI/CD pipeline. Các rủi ro trọng tâm là public exposure, cross-tenant access, credential compromise, data exfiltration và thay đổi trái phép trên production.

Thiết kế use case:

| Use case | Nguồn | Logic chính | Người xử lý |
|---|---|---|---|
| Public endpoint changed | Cloud audit, DNS, gateway inventory | Host/port/public policy mới không có change record | Cloud security on-call |
| Cross-tenant access anomaly | Application authorization log | Principal truy cập object ngoài tenant hoặc pattern denial/allow bất thường | Application security |
| Privilege escalation | Identity audit | Role/scope tăng hoặc trust policy thay đổi | IAM on-call |
| Unusual data export | Storage audit, application log, egress flow | Volume hoặc destination lệch baseline | Data security / incident response |
| Build-to-production anomaly | SCM, CI/CD, registry, deployment audit | Runner hoặc artifact không có provenance hợp lệ | Platform security |
| Telemetry interruption | Agent heartbeat, collector metrics | Nguồn quan trọng ngừng gửi log vượt ngưỡng | Monitoring operations |

Ví dụ detection record:

```yaml
use_case_id: AS-DET-007
name: unexpected-public-storage-access
scope:
  environments: [production]
  asset_class: object-storage
sources:
  - cloud-audit-log
  - storage-access-log
signal:
  - public_access_policy_changed
  - anonymous_object_read
correlation:
  - asset_owner
  - change_record
  - data_classification
severity: high
owner: cloud-security-oncall
response:
  - verify_effective_policy
  - preserve_access_evidence
  - restrict_unauthorized_public_access
  - assess_data_exposure
```

Đây là ví dụ thiết kế. Ngưỡng, tên event và response phải khớp nền tảng thực tế, quyền được phê duyệt và playbook của tổ chức.

## 16. Kiểm thử monitoring trước khi đưa vào vận hành

Kiểm thử cả logic detection và toàn bộ đường đi của alert:

1. Tạo thay đổi public exposure trong môi trường thử; xác nhận event được thu thập và alert đến đúng owner.
2. Thêm quyền IAM ngoài baseline; xác nhận detection nêu principal, resource và permission thay đổi.
3. Tạo request API bất thường bằng tài khoản thử; xác nhận rule phát hiện mà không ghi token hoặc payload nhạy cảm.
4. Mô phỏng workload truy cập đích east-west ngoài baseline; kiểm tra network telemetry và alert.
5. Tắt một audit source hoặc collector trong lab; xác nhận telemetry-health alert được kích hoạt.
6. Gửi event trùng, trễ hoặc thiếu trường; xác nhận pipeline xử lý và đánh dấu chất lượng dữ liệu.
7. Thực hiện change hợp lệ có record; xác nhận alert có context hoặc được phân loại đúng.
8. Kiểm tra escalation, on-call acknowledgment và ticket creation.
9. Chạy tabletop cho public exposure, credential compromise và data exfiltration.
10. Retest sau khi chỉnh rule để đo false positive và detection latency.

Mỗi lần kiểm thử ghi use case version, nguồn event, thời điểm, kết quả mong đợi, kết quả thực tế và giới hạn. Không dùng hoạt động gây tác động production nếu chưa có scope và approval riêng.

## 17. Checklist thiết kế monitoring

- [ ] Mục tiêu phát hiện gắn với tài sản, threat scenario và risk owner.
- [ ] Inventory có owner, criticality, environment và lifecycle.
- [ ] Coverage matrix liên kết use case, telemetry, logic, severity và response.
- [ ] Nguồn log bao phủ cloud, identity, network, API, workload, data và supply chain.
- [ ] Timestamp, asset ID, principal và correlation field được chuẩn hóa.
- [ ] Detection logic có scope, điều kiện, ngưỡng, enrichment và limitation.
- [ ] Alert có owner, triage context, severity và escalation.
- [ ] Mất telemetry hoặc agent được phát hiện riêng.
- [ ] Log được bảo vệ về confidentiality, integrity, access và retention.
- [ ] Playbook tích hợp containment, evidence preservation và incident response.
- [ ] Coverage, latency, false positive và alert actionability được đo lường.
- [ ] Detection được kiểm thử, review và cập nhật khi attack surface thay đổi.

## Kết luận

Thiết kế monitoring cần bắt đầu từ tài sản và threat scenario, sau đó liên kết từng rủi ro với telemetry, detection logic, owner và hành động phản hồi. Coverage phải bao gồm exposure, identity, network, API, dữ liệu, cloud, supply chain và sức khỏe của chính hệ thống giám sát. Kiểm thử end-to-end, bảo vệ log và theo dõi khoảng trống telemetry giúp cảnh báo có thể hành động và hỗ trợ giảm bề mặt tấn công trong suốt vòng đời hệ thống.
