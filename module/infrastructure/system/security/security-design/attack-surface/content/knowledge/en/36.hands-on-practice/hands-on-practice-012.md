# Viết runbook xử lý exposure

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thực hành tổng hợp**. Bài học hướng dẫn cách xây dựng và vận hành runbook để xử lý một tài sản hoặc giao diện bị phơi bày ngoài phạm vi dự kiến. Runbook giúp đội ứng phó xác minh tín hiệu, xác định phạm vi, chọn biện pháp containment, bảo toàn bằng chứng, phối hợp owner và xác nhận exposure đã được loại bỏ hoặc kiểm soát.

## 1. Runbook xử lý exposure là gì?

**Runbook xử lý exposure** là tài liệu vận hành mô tả các bước cần thực hiện khi một dịch vụ, endpoint, dữ liệu, danh tính hoặc tài nguyên hạ tầng có khả năng bị truy cập vượt quá chính sách. Runbook phải đủ cụ thể để người trực có thể hành động trong điều kiện áp lực, đồng thời nêu rõ quyền hạn, điều kiện dừng, kênh liên lạc và bằng chứng cần lưu.

Exposure có thể bao gồm:

- API, admin portal, debug endpoint hoặc listener bị mở công khai ngoài dự kiến.
- Bucket, database, dashboard, snapshot hoặc object storage cho phép truy cập rộng.
- Security group, firewall, route, ingress hoặc load balancer tạo đường vào không được duyệt.
- DNS record hoặc hostname trỏ đến tài nguyên không còn được kiểm soát.
- Credential, token, certificate hoặc service account bị lộ hoặc cấp quyền quá rộng.
- Webhook, queue, integration hoặc callback nhận dữ liệu từ nguồn không đáng tin.
- Workload, control plane hoặc giao diện quản trị có thể truy cập từ vùng mạng không phù hợp.

Exposure chưa chắc đã bị khai thác. Runbook cần phân biệt phát hiện cấu hình sai, dấu hiệu truy cập trái phép và bằng chứng compromise để chọn mức phản ứng phù hợp.

## 2. Mục tiêu và nguyên tắc vận hành

Mục tiêu chính là giảm khả năng tiếp cận tài sản, giới hạn tác động và tạo điều kiện điều tra. Mỗi bước phải phục vụ một mục tiêu rõ ràng:

1. Xác minh cảnh báo và định danh chính xác tài sản.
2. Xác định exposure thực tế, phạm vi và dữ liệu có thể bị ảnh hưởng.
3. Đánh giá mức độ khẩn cấp và quyết định containment.
4. Bảo toàn bằng chứng cần thiết trước hoặc trong khi thay đổi.
5. Phối hợp service owner, security, SRE, cloud/platform và bên liên quan.
6. Sửa nguyên nhân gốc và xác minh cấu hình hiệu lực.
7. Khôi phục dịch vụ có kiểm soát, theo dõi và đóng incident.

Các nguyên tắc cần tuân thủ:

- Xử lý theo runbook và quyền ứng phó đã được tổ chức phê duyệt.
- Xác minh asset ID, account, region, environment và owner trước khi thay đổi.
- Ưu tiên containment có phạm vi nhỏ, có thể xác minh và có phương án rollback.
- Không trì hoãn containment khẩn cấp khi nguy cơ đang diễn ra; thu thập bằng chứng tối thiểu khả thi song song.
- Không xóa log, snapshot hoặc tài nguyên nghi compromise để “dọn sạch” trước điều tra.
- Không công bố hoặc đưa secret, token và dữ liệu cá nhân vào ticket hoặc kênh chat thông thường.
- Ghi lại thời điểm, người thực hiện, phê duyệt, cấu hình trước/sau và kết quả.

## 3. Phạm vi và điều kiện kích hoạt runbook

Runbook có thể được kích hoạt từ SIEM alert, CSPM/CNAPP finding, WAF, vulnerability scanner, cloud audit event, bug report, threat intelligence hoặc báo cáo của người dùng.

Các trigger điển hình:

- Public access được bật trên tài nguyên vốn phải private.
- Listener quản trị hoặc API nội bộ xuất hiện trên Internet.
- DNS, certificate hoặc endpoint mới không có change record.
- Credential bị công khai trong repository, log, ticket hoặc artifact.
- Quyền IAM hoặc trust policy tăng bất thường.
- Lưu lượng truy cập dữ liệu hoặc egress bất thường từ tài sản nhạy cảm.
- Endpoint có dấu hiệu bị khai thác hoặc bị dò quét có chủ đích.
- Telemetry cho thấy một control quan trọng bị tắt hoặc không còn hiệu lực.

Trước khi kích hoạt hành động, ghi nhận:

- Incident ID, thời điểm phát hiện và nguồn cảnh báo.
- Asset ID, service, hostname, IP, port, resource ID, account/project và region.
- Environment, owner, criticality và data classification.
- Exposure type, nguồn truy cập, principal và policy liên quan.
- Change record hoặc exception có thể giải thích thay đổi.
- Bằng chứng ban đầu, confidence và các thông tin chưa xác định.

Nếu tài sản chưa rõ owner hoặc có thể thuộc khách hàng/nhà cung cấp, giới hạn hoạt động ở mức xác minh thụ động và chuyển cấp để xác nhận ownership, quyền xử lý và phạm vi hợp đồng.

## 4. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong incident |
|---|---|
| Incident commander | Điều phối, xác định ưu tiên, quyết định escalation và ghi nhận quyết định |
| Security/on-call | Triage cảnh báo, phân tích threat, đề xuất containment và bảo toàn evidence |
| Service owner | Xác nhận chức năng, dependency, tác động người dùng và phương án khôi phục |
| Cloud/platform/network | Thực hiện thay đổi policy, route, listener, resource hoặc workload theo quyền được cấp |
| IAM owner | Xử lý principal, role, token, key, certificate và trust relationship |
| SRE/operations | Theo dõi availability, telemetry, rollout, rollback và on-call |
| Data owner/privacy | Đánh giá dữ liệu bị phơi bày, nghĩa vụ thông báo và retention |
| Legal/compliance/vendor contact | Tư vấn nghĩa vụ hợp đồng, pháp lý và phối hợp nhà cung cấp khi cần |

Với incident nhỏ, một người có thể đảm nhiệm nhiều vai trò nếu chính sách cho phép. Các hành động có tác động lớn hoặc không thể đảo ngược cần đúng người phê duyệt theo ma trận thẩm quyền.

## 5. Phân loại mức độ nghiêm trọng

Phân loại severity dựa trên exposure, khả năng truy cập, dữ liệu, bằng chứng khai thác và blast radius. Bảng sau là khung tham khảo; tổ chức cần điều chỉnh theo chính sách nội bộ.

| Mức | Dấu hiệu | Phản ứng gợi ý |
|---|---|---|
| Critical | Đang bị khai thác; dữ liệu nhạy cảm hoặc control plane bị truy cập; credential đặc quyền bị compromise | Kích hoạt incident response ngay, chỉ định incident commander, containment khẩn cấp và escalation lãnh đạo |
| High | Public exposure của tài sản quan trọng; quyền rộng hoặc dữ liệu có thể bị truy cập trái phép; chưa xác định hết phạm vi | Ưu tiên xử lý ngay, xác minh access log, containment trong cửa sổ khẩn cấp |
| Medium | Exposure giới hạn, có kiểm soát bù và chưa thấy truy cập trái phép | Giao owner, đặt deadline ngắn, theo dõi và xác minh remediation |
| Low | Exposure không nhạy cảm, phạm vi nhỏ, không có đường truy cập thực tế hoặc đã được kiểm soát | Ghi finding, xử lý theo change/vulnerability process và review theo lịch |

Nếu thiếu bằng chứng nhưng tài sản có độ nhạy cảm cao, không mặc định severity thấp. Ghi rõ uncertainty và chọn mức phản ứng thận trọng cho đến khi có dữ liệu tốt hơn.

## 6. Quy trình xử lý tổng thể

```mermaid
flowchart TD
    A[Exposure alert / report] --> B[Open incident and identify asset]
    B --> C[Validate exposure and scope]
    C --> D[Classify severity and assign roles]
    D --> E[Preserve initial evidence]
    E --> F[Choose and apply containment]
    F --> G[Verify exposure is restricted]
    G --> H{Unauthorized access or compromise?}
    H -->|Yes| I[Expand incident investigation]
    H -->|No / not found| J[Remediate root cause]
    I --> J
    J --> K[Retest and controlled recovery]
    K --> L[Monitor, document and close]
```

Quy trình chi tiết:

1. Tiếp nhận alert và mở incident record.
2. Xác minh asset, owner, environment và exposure.
3. Xác định phạm vi, dữ liệu, principal và dependency có liên quan.
4. Phân loại severity, chỉ định incident commander và người thực hiện.
5. Thu thập bằng chứng ban đầu nếu việc đó không làm chậm containment cấp bách.
6. Chọn biện pháp containment và ghi nhận phê duyệt.
7. Áp dụng thay đổi, kiểm tra hiệu lực từ các vùng truy cập liên quan.
8. Điều tra truy cập trái phép, persistence hoặc data exposure nếu có dấu hiệu.
9. Sửa nguyên nhân gốc, cập nhật cấu hình nguồn và kiểm thử lại.
10. Khôi phục có kiểm soát, theo dõi và đóng incident khi đủ điều kiện.

## 7. Bước 1 — Triage và xác minh exposure

Triage nhằm xác định alert có phản ánh exposure thật hay không và tài sản nào đang bị ảnh hưởng. Kiểm tra:

- Resource ID và trạng thái runtime trong đúng account, project, subscription và region.
- DNS record, hostname, public/private IP, listener, route, gateway và policy hiệu lực.
- Principal hoặc nguồn có thể truy cập: anonymous, user, partner, workload hay admin.
- Loại dữ liệu hoặc chức năng phía sau entry point.
- Change record, deployment, exception và người thực hiện thay đổi gần nhất.
- Access log, audit event, WAF event, flow log và telemetry liên quan.
- Thời gian exposure bắt đầu, thời gian được phát hiện và trạng thái hiện tại.

Đối chiếu desired state với effective state. Một IaC file có thể khai báo private nhưng runtime policy lại cho phép public; một scanner có thể báo false positive do CDN hoặc proxy. Nếu chưa đủ dữ liệu, giữ trạng thái “under investigation” và chỉ thực hiện hành động an toàn trong quyền được cấp.

## 8. Bước 2 — Xác định phạm vi và blast radius

Lập danh sách tài sản, luồng và principal có thể bị ảnh hưởng:

- Endpoint, IP, hostname, port, route, API version và region.
- Account, tenant, database, bucket, object, queue và backup.
- Service account, IAM role, OAuth client, token, certificate và secret.
- Workload, cluster, node, container, serverless function và deployment pipeline.
- Partner, vendor, customer hoặc hệ thống dùng chung.
- Các service phụ thuộc, batch job, webhook, event consumer và tác vụ định kỳ.

Đánh giá dữ liệu có thể bị truy cập, thay đổi hoặc xuất ra ngoài. Kiểm tra log theo khoảng thời gian exposure có thể tồn tại; ghi rõ giới hạn retention và khoảng trống telemetry. Không kết luận “không có truy cập” nếu log thiếu hoặc không bao phủ toàn bộ đường vào.

## 9. Bước 3 — Bảo toàn bằng chứng

Trước khi thay đổi cấu hình, lưu bằng chứng cần thiết nếu tình huống cho phép:

- Incident ID, timestamp có múi giờ và nguồn phát hiện.
- Resource ID, account, region, hostname, IP, port và cấu hình exposure.
- Policy trước/sau, security group, firewall rule, route, DNS và gateway mapping.
- Audit log, access log, WAF event, flow log, identity event và request/trace ID.
- Principal, session, role, thời điểm cấp quyền và metadata credential; không ghi giá trị secret.
- Snapshot hoặc bản sao forensic theo quy trình được phê duyệt, kèm hash và chain of custody khi cần.
- Người thực hiện, lệnh/change ID, phê duyệt và thời điểm containment.

Không xóa instance, bucket, image, log hoặc snapshot nghi compromise trước khi đánh giá nhu cầu điều tra. Nếu cần cô lập ngay, ưu tiên thay đổi network hoặc quyền truy cập có thể kiểm soát trong khi bảo toàn dữ liệu điều tra. Bảo vệ bằng chứng khỏi sửa/xóa và giới hạn người được truy cập.

## 10. Bước 4 — Chọn biện pháp containment

Chọn hành động theo loại exposure, mức độ khẩn cấp và dependency. Ưu tiên biện pháp có phạm vi nhỏ nhất đủ để chặn đường truy cập.

| Loại exposure | Containment có thể cân nhắc | Kiểm tra sau hành động |
|---|---|---|
| API/route public không cần thiết | Disable route, giới hạn method hoặc áp dụng policy tại gateway/WAF | Origin trực tiếp, route/version khác, IPv4/IPv6 và cache |
| Admin/debug endpoint bị mở | Gỡ khỏi public listener, giới hạn vào management path đã duyệt | DNS, proxy, direct origin, session và MFA |
| Public storage/database | Tắt public access, thu hẹp ACL/policy hoặc giới hạn principal | Policy kế thừa, signed URL, replica, snapshot và log truy cập |
| Firewall/security group sai | Thu hẹp source, destination, port và protocol | Rule host, NAT, load balancer, route và policy trên mọi instance |
| Credential/secret bị lộ | Revoke/rotate key, token, certificate và session liên quan | Consumer hợp lệ, refresh token, trust và lần sử dụng tiếp theo |
| Workload có dấu hiệu compromise | Cô lập network, hạn chế egress hoặc chuyển sang quarantine | Shared node, service identity, metadata access và persistence |
| Webhook/integration bị lạm dụng | Tạm dừng subscription, xác minh chữ ký hoặc chặn nguồn sai | Retry, replay, queue backlog và side effect đã phát sinh |
| DNS dangling/endpoint cũ | Gỡ hoặc cập nhật record theo thứ tự an toàn | Authoritative DNS, resolver cache và khả năng claim tài nguyên |

Không tắt toàn bộ dịch vụ nếu một route hoặc một rule cụ thể đủ để containment. Ngược lại, nếu có nhiều đường bypass hoặc compromise lan rộng, cô lập rộng hơn theo quyết định incident commander và owner. Với tài sản dùng chung, xác định ảnh hưởng trước khi xóa hoặc thay policy.

## 11. Bước 5 — Thực hiện containment và ghi nhận thay đổi

Trước khi áp dụng, xác nhận:

- Đúng tài sản, môi trường và phạm vi cần xử lý.
- Người thực hiện có quyền và người phê duyệt đúng thẩm quyền.
- Dependency và tác động nghiệp vụ đã được xem xét.
- Bằng chứng cần thiết đã được bảo toàn ở mức khả thi.
- Có phương án rollback hoặc điều kiện khôi phục.

Thực hiện qua control plane hoặc quy trình change được tổ chức cho phép. Ghi lại cấu hình trước/sau, người thực hiện, thời gian, change ID, lệnh hoặc thao tác, kết quả và lỗi. Nếu hành động thất bại hoặc làm phát sinh tác động ngoài dự kiến, dừng bước tiếp theo và escalation.

Đối với credential, xác định tất cả consumer trước khi revoke nếu điều kiện cho phép. Nếu credential đang bị lạm dụng, ưu tiên thu hồi theo playbook khẩn cấp rồi xử lý consumer hợp lệ bằng credential mới. Không đưa secret mới vào incident record.

## 12. Bước 6 — Xác minh containment

Không coi containment thành công chỉ vì thao tác cấu hình trả về thành công. Kiểm tra hiệu lực từ góc nhìn của nguồn truy cập:

1. Thử truy cập từ Internet hoặc vùng không được phép; xác nhận endpoint bị chặn.
2. Kiểm tra hostname phụ, direct origin, IPv4, IPv6, proxy, CDN và route khác.
3. Đọc lại effective policy ở cloud, gateway, host hoặc platform.
4. Xác minh public access, listener, firewall và route đã thay đổi trên mọi instance/region liên quan.
5. Thử credential/token đã thu hồi trong môi trường kiểm tra phù hợp; xác nhận bị từ chối.
6. Xác nhận workload bị cô lập không còn kết nối đến tài sản ngoài phạm vi cho phép.
7. Kiểm tra logging, alert và telemetry vẫn hoạt động sau containment.
8. Theo dõi request mới, retry, DNS query và hành vi chuyển sang endpoint thay thế.
9. Xác nhận chức năng hợp lệ còn lại hoạt động hoặc ghi nhận tác động chấp nhận được.

Ghi kết quả từng kiểm tra, nguồn kiểm tra, timestamp, request ID và bằng chứng đã che dữ liệu. Nếu còn đường truy cập, tiếp tục containment và cập nhật scope.

## 13. Bước 7 — Điều tra truy cập và dữ liệu bị ảnh hưởng

Nếu có dấu hiệu truy cập trái phép, mở rộng điều tra theo incident response:

- Xác định thời điểm exposure bắt đầu và kết thúc.
- Tìm request, session, principal, source IP, user agent, object ID và hành động liên quan.
- Xác định dữ liệu nào có thể đã được xem, tải, sửa hoặc xóa.
- Kiểm tra dấu hiệu privilege escalation, lateral movement, persistence và credential reuse.
- Đối chiếu log ở gateway, application, identity, database, storage và network.
- Bảo toàn bằng chứng và xác định confidence của kết luận.
- Đánh giá nghĩa vụ thông báo với khách hàng, đối tác, regulator hoặc cơ quan chức năng theo quy trình pháp lý của tổ chức.

Không khẳng định dữ liệu đã bị lấy cắp chỉ từ một lần truy cập bất thường. Phân biệt “có thể truy cập”, “đã có truy cập”, “đã có thao tác đọc/xuất” và “đã xác nhận dữ liệu bị exfiltrate”. Ghi rõ phần chưa thể xác minh do log thiếu hoặc retention không đủ.

## 14. Bước 8 — Khắc phục nguyên nhân gốc

Containment giảm rủi ro tức thời; remediation xử lý lý do exposure xuất hiện. Các nguyên nhân thường gặp:

- IaC hoặc template mặc định mở public access.
- Change review không phát hiện route, listener hoặc quyền mới.
- IAM role quá rộng hoặc trust policy không giới hạn principal.
- Gateway không chặn direct origin hoặc API version cũ.
- DNS record không được dọn khi decommission.
- Secret bị đưa vào repository, image, log hoặc ticket.
- Deployment pipeline có thể tái tạo cấu hình sai.
- Inventory thiếu owner hoặc không cập nhật theo lifecycle.
- Monitoring không bao phủ thay đổi hoặc mất telemetry.

Biện pháp khắc phục có thể gồm sửa IaC, thu hẹp quyền, cập nhật API authorization, rotate secret, thêm policy guardrail, cải thiện review và thêm detection. Gắn owner, deadline, acceptance criteria và test case cho từng hành động. Kiểm tra các môi trường và tài sản có cùng template hoặc dependency để tránh lỗi lặp lại.

## 15. Bước 9 — Khôi phục có kiểm soát

Chỉ khôi phục chức năng khi:

- Nguyên nhân gốc đã được xử lý hoặc có kiểm soát bù được phê duyệt.
- Retest xác nhận exposure không còn và đường bypass đã được kiểm tra.
- Credential, role, certificate và session liên quan ở trạng thái an toàn.
- Dữ liệu, backup và hệ thống phụ thuộc đã được xác minh.
- Monitoring, alert, on-call và runbook sẵn sàng.
- Service owner, security và người phê duyệt đồng ý theo policy.

Khôi phục theo từng giai đoạn, giới hạn nguồn truy cập, theo dõi health và có thể rollback. Không mở lại endpoint chỉ vì áp lực vận hành khi nguyên nhân hoặc rủi ro còn chưa rõ. Nếu phải duy trì exposure tạm thời, ghi exception, residual risk, owner, biện pháp bù và ngày hết hạn.

## 16. Truyền thông và quản lý incident record

Incident commander điều phối cập nhật cho các bên liên quan theo mức độ và chính sách. Một thông báo vận hành nên nêu:

- Incident ID, thời điểm và tài sản bị ảnh hưởng.
- Exposure đã xác minh và phần còn chưa rõ.
- Containment đã thực hiện, trạng thái hiện tại và tác động dịch vụ.
- Hành động đang diễn ra, owner và mốc cập nhật tiếp theo.
- Hướng dẫn cho người dùng hoặc nhóm vận hành bị ảnh hưởng.
- Điều kiện escalation và kênh liên lạc.

Tránh chia sẻ hostname nhạy cảm, dữ liệu cá nhân, token hoặc chi tiết khai thác vượt nhu cầu. Thông báo khách hàng hoặc bên ngoài phải do người có thẩm quyền thực hiện theo quy trình pháp lý/truyền thông. Ghi lại quyết định, thời điểm và người phê duyệt trong incident record.

## 17. Ví dụ runbook: storage bị mở public

Một cảnh báo cloud phát hiện bucket production có policy cho phép anonymous read. Bucket có thể chứa tài liệu khách hàng và export định kỳ.

**Triage:** xác nhận account, region, bucket ID, owner, policy hiệu lực và thời điểm thay đổi. Tìm change record, actor và nguồn cảnh báo. Kiểm tra storage access log, audit event, inventory và data classification.

**Severity:** xếp High hoặc Critical tùy loại dữ liệu, khả năng truy cập và bằng chứng truy cập thực tế. Chỉ định incident commander và data owner.

**Evidence:** lưu policy hiện tại, audit event, access log, object metadata và timestamp. Không tải hàng loạt dữ liệu để “kiểm tra”; dùng metadata và mẫu đã được phép.

**Containment:** tắt anonymous/public access hoặc áp dụng policy chỉ cho principal được duyệt. Xác minh policy kế thừa, ACL, signed URL, replica và endpoint tương đương.

**Verification:** thử truy cập anonymous bằng đối tượng thử phù hợp; kiểm tra policy hiệu lực và log mới. Xác nhận ứng dụng hợp lệ vẫn truy cập bằng workload identity.

**Remediation:** sửa IaC/template, thêm guardrail ngăn public bucket, review các bucket cùng mẫu và tạo alert khi public access thay đổi.

**Closure:** data owner và security xác nhận phạm vi, bằng chứng, nghĩa vụ thông báo, retest và action còn mở. Theo dõi lại để bảo đảm policy không bị tái tạo.

Ví dụ checklist thao tác:

```text
incident_id: IR-EXPOSURE-2026-014
asset: production-customer-export-bucket
exposure: anonymous-read-enabled
severity: high
owner: data-platform-oncall

triage:
  - verify_account_region_resource: complete
  - confirm_effective_policy: complete
  - identify_data_classification: complete
  - review_change_and_access_logs: in_progress

evidence:
  - policy_snapshot: preserved
  - cloud_audit_events: preserved
  - storage_access_logs: preserved

containment:
  - disable_anonymous_access: approved
  - check_acl_and_replica: pending

verification:
  - anonymous_access_test: pending
  - workload_access_test: pending
  - new_access_log_review: pending

remediation:
  - fix_iac_template: assigned
  - add_public_access_guardrail: assigned
  - review_similar_buckets: assigned

closure:
  - data_owner_signoff: pending
  - security_retest: pending
  - incident_review: pending
```

Đây là ví dụ cấu trúc. Trạng thái phải phản ánh kết quả thực tế; không đánh dấu complete trước khi có bằng chứng.

## 18. Điều kiện đóng incident và post-incident review

Incident chỉ nên đóng khi:

- Exposure đã được loại bỏ hoặc giới hạn theo quyết định có thẩm quyền.
- Các đường truy cập tương đương và bypass đã được kiểm tra.
- Phạm vi tài sản và dữ liệu bị ảnh hưởng đã được đánh giá, kèm giới hạn điều tra.
- Bằng chứng, timeline, quyết định và thay đổi đã được lưu.
- Remediation và retest có kết quả; action còn mở có owner và deadline.
- Risk acceptance/exception (nếu có) có approver, phạm vi, expiry và review trigger.
- Monitoring và alert đã được kiểm thử sau khôi phục.
- Các bên liên quan đã nhận thông tin theo quy trình.

Post-incident review cần trả lời: exposure xuất hiện vì sao, vì sao không được phát hiện sớm hơn, kiểm soát nào thất bại, containment có hiệu quả không, dữ liệu nào còn thiếu và thay đổi nào giúp ngăn tái diễn. Tập trung vào cải tiến quy trình, thiết kế và kiểm soát; không bỏ qua trách nhiệm owner và thời hạn hành động.

## 19. Kiểm thử runbook

Runbook cần được kiểm thử định kỳ bằng tabletop hoặc mô phỏng trong môi trường an toàn:

1. Tạo finding public endpoint mới trong lab và kiểm tra việc mở incident.
2. Mô phỏng public storage policy sai và xác nhận đúng owner nhận alert.
3. Giả lập credential bị lộ; kiểm tra revoke, rotation và session invalidation.
4. Mô phỏng một asset dùng chung để kiểm tra đánh giá dependency trước containment.
5. Giả lập log source bị mất để kiểm tra xử lý uncertainty và evidence gap.
6. Kiểm tra người có quyền phê duyệt và người có quyền thực hiện hành động khẩn cấp.
7. Xác minh communication tree, on-call escalation và incident record.
8. Thực hiện retest sau containment và kiểm tra đường bypass.
9. Diễn tập khôi phục từng giai đoạn và rollback.
10. Ghi thời gian phát hiện, triage, containment, verification và bài học cải tiến.

Không thực hiện diễn tập có tác động production nếu chưa có scope, phê duyệt, thông báo và điều kiện dừng riêng.

## 20. Checklist runbook xử lý exposure

- [ ] Trigger, scope và điều kiện kích hoạt được xác định.
- [ ] Asset ID, owner, environment, account và region được xác minh.
- [ ] Severity dựa trên exposure, dữ liệu, exploit evidence và blast radius.
- [ ] Incident commander, technical owner và emergency contact được chỉ định.
- [ ] Dependency, tài sản dùng chung và bên thứ ba được xem xét.
- [ ] Bằng chứng ban đầu được bảo toàn và có timestamp.
- [ ] Containment phù hợp loại exposure, có approval và rollback condition.
- [ ] Effective state được kiểm tra sau containment.
- [ ] DNS, IPv4/IPv6, origin, route phụ và credential liên quan được xem xét.
- [ ] Truy cập trái phép, dữ liệu bị ảnh hưởng và telemetry gap được điều tra.
- [ ] Nguyên nhân gốc có remediation owner, deadline và retest criteria.
- [ ] Khôi phục được phê duyệt, triển khai theo giai đoạn và giám sát.
- [ ] Incident record, communication, sign-off và post-incident review hoàn tất.
- [ ] Runbook được cập nhật sau diễn tập hoặc incident thực tế.

## Kết luận

Runbook xử lý exposure biến một cảnh báo về điểm phơi bày thành quy trình ứng phó có thể thực hiện và kiểm chứng. Quy trình cần xác minh đúng tài sản, đánh giá phạm vi và severity, bảo toàn bằng chứng, containment theo loại exposure, điều tra dữ liệu bị ảnh hưởng, sửa nguyên nhân gốc và khôi phục có kiểm soát. Ghi nhận owner, phê duyệt, kết quả retest và bài học sau incident giúp giảm thời gian phơi bày và ngăn lỗi tái diễn trên toàn bộ attack surface.
