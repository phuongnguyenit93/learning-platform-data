# Checklist review trước production

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thực hành tổng hợp**. Bài học hướng dẫn cách tổ chức một vòng review bảo mật trước khi đưa ứng dụng, API hoặc hạ tầng vào production. Checklist review giúp nhóm xác nhận tài sản, điểm phơi bày, danh tính, dữ liệu, cấu hình, dependency, kiểm thử, giám sát và khả năng khôi phục đã được xem xét; mỗi kết luận phải có owner và bằng chứng để người phê duyệt quyết định Go hoặc No-Go.

## 1. Mục tiêu của production security review

Production security review là bước kiểm tra có cấu trúc trước khi phát hành hoặc thay đổi lớn một hệ thống đang phục vụ người dùng. Mục tiêu là tìm rủi ro còn tồn tại, xác nhận các kiểm soát quan trọng hoạt động đúng và bảo đảm nhóm có thể phát hiện, giới hạn và khôi phục khi xảy ra sự cố.

Review không chỉ là đánh dấu các ô checklist. Với mỗi yêu cầu, nhóm cần xác định:

- Tài sản và thành phần nào nằm trong phạm vi?
- Rủi ro hoặc yêu cầu bảo mật nào cần kiểm tra?
- Kiểm soát nào được thiết kế và triển khai?
- Bằng chứng nào chứng minh kiểm soát đang hoạt động?
- Ai chịu trách nhiệm xử lý nếu kết quả chưa đạt?
- Điều kiện nào cho phép phát hành hoặc yêu cầu dừng?

Review nên được thực hiện khi phát hành lần đầu, thay đổi kiến trúc, mở endpoint mới, thêm dữ liệu nhạy cảm, tích hợp nhà cung cấp, thay đổi identity hoặc mở rộng môi trường. Mức độ review cần tương xứng với rủi ro và phạm vi thay đổi.

## 2. Chuẩn bị phạm vi và hồ sơ phát hành

Trước khi bắt đầu, thu thập thông tin đủ để reviewer biết hệ thống nào sẽ được phát hành và thay đổi gì:

- Tên service, owner, business owner, technical owner và môi trường.
- Release/version, commit, artifact digest và deployment target.
- Sơ đồ kiến trúc, data flow, trust boundary và dependency.
- Danh sách domain, API, listener, public IP, cloud resource và integration.
- Phân loại dữ liệu, tenant, vùng lưu trữ và yêu cầu retention.
- Threat model, risk register, finding còn mở và exception đang hiệu lực.
- API contract, IAM policy, network policy, IaC và cấu hình runtime.
- Kết quả unit, integration, security test, scan và retest.
- Runbook, monitoring dashboard, alert, backup và rollback plan.

Xác định rõ phạm vi của release. Nếu một service hoặc tài sản không thuộc release nhưng có thể bị ảnh hưởng, ghi nhận như dependency và xác định owner xác nhận. Không đánh giá một bản phát hành chỉ theo repository nếu artifact và cấu hình triển khai có thể khác nguồn code.

## 3. Nguyên tắc đánh giá checklist

Mỗi mục checklist nên có một trong các trạng thái:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| PASS | Yêu cầu đạt và có bằng chứng phù hợp | Ghi nguồn bằng chứng, người kiểm tra và thời điểm |
| FAIL | Kiểm soát không đạt hoặc có rủi ro chưa được xử lý | Tạo finding, owner, priority và due date |
| NOT APPLICABLE | Yêu cầu không áp dụng trong phạm vi này | Ghi lý do và người xác nhận |
| NOT VERIFIED | Chưa có đủ quyền hoặc bằng chứng để kết luận | Không coi là PASS; yêu cầu xác minh bổ sung |
| EXCEPTION | Có ngoại lệ được phê duyệt và còn hiệu lực | Ghi risk owner, residual risk, kiểm soát bù và ngày hết hạn |

Không dùng trạng thái “done” nếu chỉ mới có kế hoạch. Một cấu hình được khai báo trong IaC chưa chứng minh cấu hình runtime đúng; một scan không có finding cũng chưa chứng minh mọi đường truy cập đã được kiểm thử.

## 4. Checklist 1 — Tài sản, phạm vi và attack surface

- [ ] Inventory liệt kê service, API, domain, hostname, IP, cloud account, cluster và tài nguyên liên quan.
- [ ] Mỗi tài sản có owner, môi trường, mức độ quan trọng và trạng thái lifecycle.
- [ ] In-scope và out-of-scope được xác định rõ, bao gồm tài sản dùng chung và bên thứ ba.
- [ ] Public endpoint, listener, ingress, load balancer và đường truy cập quản trị được lập bản đồ.
- [ ] DNS, IPv4, IPv6, NAT, proxy, CDN origin và route phụ được xem xét.
- [ ] Luồng north-south, east-west, ingress và egress có mục đích và owner.
- [ ] Endpoint cũ, debug route, test interface và tài nguyên mồ côi đã được xử lý.
- [ ] Attack path quan trọng được xác định cùng điểm ngắt và kiểm soát tương ứng.

**Bằng chứng gợi ý:** asset inventory, sơ đồ kiến trúc, API gateway route, cloud resource export, network flow log, DNS record và kết quả kiểm tra endpoint.

## 5. Checklist 2 — Danh tính và quyền truy cập

- [ ] Authentication được bật cho endpoint và chức năng cần bảo vệ.
- [ ] Token/session kiểm tra chữ ký, issuer, audience, expiry và scope theo thiết kế.
- [ ] Authorization được thực hiện tại server theo principal, resource, tenant và action.
- [ ] Service account và workload identity có quyền tối thiểu.
- [ ] Không có wildcard permission hoặc quyền quản trị rộng ngoài nhu cầu đã duyệt.
- [ ] Tài khoản mặc định, tài khoản không owner và credential không dùng đã được xử lý.
- [ ] MFA hoặc cơ chế xác thực tăng cường được áp dụng cho thao tác quản trị phù hợp.
- [ ] Quy trình cấp, rotate, revoke và thu hồi session/token đã được kiểm thử.
- [ ] Quyền của nhân viên, nhà thầu và vendor được giới hạn theo vai trò và thời hạn.
- [ ] Truy cập break-glass có điều kiện, audit và review sau sử dụng.

**Bằng chứng gợi ý:** IAM policy, role binding, identity configuration, access review, test matrix theo role/tenant và audit log.

## 6. Checklist 3 — API, ứng dụng và xử lý đầu vào

- [ ] API contract khớp route và behavior thực tế của release.
- [ ] Request field có nguồn rõ ràng; client-controlled field được coi là không đáng tin cậy.
- [ ] Validation kiểm tra kiểu, độ dài, format, miền giá trị và giới hạn kích thước.
- [ ] Field đặc quyền không được bind trực tiếp từ request body.
- [ ] Chống injection bằng truy vấn tham số hóa, encoding đúng ngữ cảnh và parser an toàn.
- [ ] Kiểm tra object-level và function-level authorization.
- [ ] Upload, download, URL fetch, redirect và outbound request có giới hạn phù hợp.
- [ ] Rate limit, timeout, concurrency và idempotency được cấu hình theo nhu cầu.
- [ ] Debug mode, stack trace, test endpoint và thông tin nội bộ không bị lộ.
- [ ] Response DTO chỉ trả trường cần thiết theo principal và mục đích.
- [ ] Error mapping không tiết lộ secret, SQL detail, stack trace hoặc dữ liệu người khác.
- [ ] CORS, cookie, CSRF, cache và security header được rà soát.

**Bằng chứng gợi ý:** OpenAPI/schema, code review, API security test, response capture đã che dữ liệu, error test và kết quả authorization test.

## 7. Checklist 4 — Dữ liệu và quyền riêng tư

- [ ] Data inventory phân loại dữ liệu công khai, nội bộ, mật và dữ liệu cá nhân.
- [ ] Data flow chỉ ra nguồn, đích, mục đích, owner và trust boundary.
- [ ] Chỉ thu thập dữ liệu cần thiết cho chức năng.
- [ ] Quyền đọc/ghi/xóa/export được giới hạn theo vai trò và tenant.
- [ ] Mã hóa khi truyền và khi lưu được áp dụng phù hợp.
- [ ] Khóa mã hóa có owner, quyền truy cập, rotation và quy trình thu hồi.
- [ ] Backup, snapshot, replica, export và cache tuân theo chính sách bảo vệ dữ liệu.
- [ ] Retention, deletion, legal hold và yêu cầu hợp đồng được xác định.
- [ ] Log không ghi password, token, private key hoặc dữ liệu nhạy cảm vượt nhu cầu.
- [ ] Dữ liệu thử nghiệm đã được làm giả hoặc masking khi phù hợp.
- [ ] Cross-tenant access và response minimization đã được kiểm thử.

**Bằng chứng gợi ý:** data classification, flow diagram, storage policy, KMS configuration, retention policy, access test và log review.

## 8. Checklist 5 — Network, cloud và cấu hình

- [ ] Network zone và trust boundary phản ánh mức độ nhạy cảm của tài sản.
- [ ] Ingress mặc định từ chối và chỉ mở nguồn/port cần thiết.
- [ ] Egress được giới hạn theo service và mục đích.
- [ ] Database, cache, broker và control plane không mở trực tiếp ra Internet.
- [ ] Management plane được tách và truy cập qua kênh có xác thực mạnh.
- [ ] Security group, firewall, route, peering và network policy được review.
- [ ] IPv4 và IPv6 có policy tương đương theo yêu cầu.
- [ ] Public storage, public IP và endpoint không cần thiết đã bị loại bỏ.
- [ ] Baseline bảo mật có phiên bản và được đối chiếu với cấu hình hiệu lực.
- [ ] Drift giữa IaC và runtime được phát hiện và có quy trình xử lý.
- [ ] Metadata service, secret endpoint và cloud control plane được bảo vệ.
- [ ] Quyền truy cập console và API quản trị được audit.

**Bằng chứng gợi ý:** IaC plan, cloud configuration snapshot, security group review, flow log, policy evaluation và drift report.

## 9. Checklist 6 — Secret, dependency và chuỗi cung ứng

- [ ] Secret được lưu trong secret manager hoặc cơ chế được phê duyệt.
- [ ] Repository, image, artifact, log và client bundle không chứa secret.
- [ ] Credential build/deploy tách biệt với runtime identity và có quyền tối thiểu.
- [ ] Dependency có phiên bản được quản lý, nguồn đáng tin và quy trình cập nhật.
- [ ] SBOM hoặc inventory component sẵn có theo yêu cầu.
- [ ] Vulnerability scan và license review đã hoàn tất theo chính sách.
- [ ] Artifact có provenance, digest và kiểm soát integrity phù hợp.
- [ ] CI/CD pipeline được bảo vệ khỏi sửa đổi trái phép.
- [ ] Third-party integration có owner, scope, credential và review date.
- [ ] Quy trình revoke vendor access và xử lý dependency bị compromise đã được xác định.

**Bằng chứng gợi ý:** secret scan, SBOM, dependency scan, artifact attestation, pipeline permission và vendor access review.

## 10. Checklist 7 — Kiểm thử và finding

- [ ] Test scope xác định asset, môi trường, tenant, phương pháp và out-of-scope.
- [ ] Các test case quan trọng bao phủ authentication, authorization, validation và data exposure.
- [ ] Negative test xác nhận request trái phép bị từ chối.
- [ ] Test không tạo side effect ngoài kế hoạch hoặc sử dụng dữ liệu thật không được phép.
- [ ] Scan/test có giới hạn tải, cửa sổ thời gian và stop condition.
- [ ] Finding có bằng chứng, severity, risk context, owner và remediation plan.
- [ ] Finding nghiêm trọng được xử lý hoặc có quyết định risk acceptance hợp lệ.
- [ ] Retest xác nhận bản sửa có hiệu lực trên artifact và instance thực tế.
- [ ] Kết quả “not verified” và giới hạn kiểm thử được ghi rõ.
- [ ] Không còn finding vượt ngưỡng release policy mà chưa có quyết định được phê duyệt.

**Bằng chứng gợi ý:** test report, scanner output, finding register, pull request, deployment record và retest evidence.

## 11. Checklist 8 — Logging, monitoring và incident response

- [ ] Audit log ghi nhận đăng nhập, thay đổi quyền, cấu hình và thao tác nhạy cảm.
- [ ] Log có timestamp đồng bộ, asset identity và correlation ID phù hợp.
- [ ] Alert có owner, severity, escalation path và hướng dẫn xử lý.
- [ ] Telemetry bao phủ edge, workload, identity, data access và cloud control plane.
- [ ] Mất agent, log forwarding hoặc audit source được phát hiện.
- [ ] Dashboard thể hiện health, error rate, latency, traffic và security signal quan trọng.
- [ ] Runbook chỉ rõ cách xác minh, containment, liên hệ và escalation.
- [ ] Có quy trình disable exposed surface và thu hồi credential.
- [ ] Bằng chứng incident được bảo toàn và quyền truy cập log được giới hạn.
- [ ] Có diễn tập hoặc kiểm tra tabletop cho tình huống phù hợp.

**Bằng chứng gợi ý:** alert test, dashboard, log sample đã che dữ liệu, incident runbook và kết quả diễn tập.

## 12. Checklist 9 — Availability, backup và khôi phục

- [ ] Health check, timeout, retry và circuit breaker phù hợp với dependency.
- [ ] Rate limiting và resource quota giảm nguy cơ cạn tài nguyên.
- [ ] Backup được thực hiện và có owner, retention, encryption.
- [ ] Restore test xác nhận dữ liệu có thể khôi phục trong mục tiêu đã định.
- [ ] RTO/RPO phù hợp với mức quan trọng của dịch vụ.
- [ ] Queue, dead-letter handling và retry không gây xử lý trùng ngoài ý muốn.
- [ ] Có kế hoạch rollback release và tiêu chí kích hoạt.
- [ ] Khôi phục không đưa lại cấu hình yếu hoặc secret đã bị thu hồi.
- [ ] Phụ thuộc bên thứ ba và chế độ degraded operation đã được xem xét.

**Bằng chứng gợi ý:** backup job, restore report, resilience test, RTO/RPO approval và rollback rehearsal.

## 13. Checklist 10 — Deployment và thay đổi production

- [ ] Release artifact được xác định bằng version/digest và nguồn build.
- [ ] Code, IaC, manifest và configuration diff đã được review.
- [ ] Approval theo separation of duties được ghi nhận.
- [ ] Secret và cấu hình môi trường được inject từ nguồn quản lý an toàn.
- [ ] Migration dữ liệu có kế hoạch, kiểm tra tương thích và rollback/forward-fix.
- [ ] Canary, blue/green hoặc rollout strategy phù hợp với rủi ro.
- [ ] Smoke test và security verification chạy sau triển khai.
- [ ] Có người trực, dashboard và kênh liên lạc trong cửa sổ release.
- [ ] Thay đổi khẩn cấp có audit và review sau triển khai.
- [ ] Inventory, owner, runbook và threat model được cập nhật sau thay đổi.

## 14. Xếp loại finding và tiêu chí Go/No-Go

Không phải mọi mục FAIL đều có cùng mức độ. Phân loại theo tác động, khả năng khai thác, exposure, tài sản và kiểm soát bù. Một quy tắc release tham khảo:

| Kết quả | Quyết định gợi ý |
|---|---|
| Critical hoặc đang bị khai thác, chưa có containment hiệu quả | No-Go; xử lý hoặc cô lập trước khi phát hành |
| High ảnh hưởng tài sản quan trọng hoặc đường truy cập công khai | No-Go trừ khi có quyết định ngoại lệ đúng thẩm quyền và kiểm soát bù được xác minh |
| Medium có phạm vi hạn chế | Có thể phát hành khi owner, deadline và mitigation được ghi nhận theo policy |
| Low/informational | Ghi backlog và owner; theo dõi theo lịch |
| Not verified ở kiểm soát trọng yếu | No-Go cho đến khi có bằng chứng hoặc đánh giá rủi ro được phê duyệt |
| Approved exception | Chỉ chấp nhận trong phạm vi, điều kiện và thời hạn đã phê duyệt |

Các ngưỡng phải theo release policy của tổ chức. Không dùng tổng số PASS để che khuất một lỗi nghiêm trọng. Một finding duy nhất có thể đủ để No-Go nếu mở đường đến dữ liệu hoặc quyền đặc biệt.

## 15. Quy trình review và sign-off

```mermaid
flowchart TD
    A[Chuẩn bị release scope và evidence] --> B[Review checklist theo từng miền]
    B --> C[Phân loại PASS / FAIL / NOT VERIFIED / EXCEPTION]
    C --> D{Có blocker vượt ngưỡng?}
    D -->|Có| E[No-Go, assign owner và remediation]
    E --> F[Retest và cập nhật evidence]
    F --> B
    D -->|Không| G[Risk owner và release approver review]
    G --> H{Go được phê duyệt?}
    H -->|Không| E
    H -->|Có| I[Deploy có giám sát]
    I --> J[Post-deploy verification]
    J --> K[Đóng review và lưu hồ sơ]
```

Vai trò thường gồm:

- **Service owner:** xác nhận mục đích, phạm vi, dependency và readiness của dịch vụ.
- **Engineering/platform:** cung cấp cấu hình, test evidence và xử lý finding.
- **Security:** đánh giá kiểm soát, threat, residual risk và ngoại lệ.
- **SRE/operations:** xác nhận monitoring, availability, rollback và on-call.
- **Data/privacy/compliance:** xác nhận dữ liệu, retention và nghĩa vụ liên quan.
- **Risk owner/release approver:** quyết định chấp nhận rủi ro và Go/No-Go theo thẩm quyền.

Sign-off cần ghi release ID, scope, phiên bản checklist, finding còn mở, exception, người phê duyệt và thời điểm. Người thực hiện thay đổi không nên tự phê duyệt mọi rủi ro do chính thay đổi đó tạo ra.

## 16. Ví dụ thực hành: review trước production cho một API SaaS

Một nhóm chuẩn bị phát hành API quản lý hồ sơ cho nền tảng SaaS nhiều tenant. API có public gateway, service xử lý hồ sơ, database dùng chung, object storage và webhook gửi thông báo.

**Phạm vi:** release `profile-api-v3`, production region đã xác định, hai endpoint mới, migration schema và webhook integration. Các tenant thử nghiệm được dùng trong staging; production smoke test chỉ dùng tài khoản và dữ liệu được phê duyệt.

**Phát hiện trong review:** service account có quyền đọc toàn bộ bucket; response DTO chứa `internalNotes`; webhook retry có thể gửi thông báo trùng; alert cho thay đổi IAM chưa có owner trực.

**Xử lý:** giới hạn quyền bucket theo prefix và workload identity, loại `internalNotes` khỏi public response, thêm idempotency key cho webhook, cấu hình alert routing và kiểm thử lại. Reviewer yêu cầu evidence từ policy hiệu lực, response capture đã che, test retry và alert test.

**Quyết định:** chỉ đánh dấu PASS sau khi retest chứng minh các thay đổi trên artifact và môi trường triển khai. Nếu alert IAM vẫn chưa có người nhận hoặc quyền bucket còn quá rộng, đánh giá theo release policy và có thể chuyển No-Go.

Ví dụ bản ghi review:

```yaml
release: profile-api-v3
environment: production
review_status: pending_signoff
checks:
  asset_scope: PASS
  authentication_authorization: PASS
  response_data_minimization: PASS
  storage_least_privilege: PASS
  webhook_idempotency: PASS
  iam_change_alerting: NOT_VERIFIED
open_findings:
  - id: SEC-241
    priority: high
    owner: platform-operations
    action: confirm-alert-routing-and-oncall
decision: NO_GO_PENDING_VERIFICATION
```

Đây là ví dụ minh họa. Kết quả phải dựa trên bằng chứng thực tế và ngưỡng release policy, không sao chép trạng thái PASS từ mẫu.

## 17. Sau khi phát hành

Production review không kết thúc ở thời điểm deploy. Sau phát hành:

1. Chạy smoke test và xác minh endpoint, authorization, response và luồng dữ liệu.
2. Theo dõi error rate, latency, traffic, alert và audit event trong giai đoạn tăng cường.
3. Xác nhận không có public exposure, quyền hoặc tài nguyên mới ngoài kế hoạch.
4. Kiểm tra migration, backup, queue và webhook hoạt động đúng.
5. Theo dõi finding, exception và deadline remediation còn mở.
6. Cập nhật inventory, threat model, runbook, owner và evidence repository.
7. Ghi nhận sự cố hoặc sai lệch phát hiện sau release để cải thiện checklist.

## 18. Checklist tổng hợp trước production

- [ ] Scope, release, artifact và owner đã được xác định.
- [ ] Inventory và attack surface được cập nhật.
- [ ] Identity, authentication, authorization và secret đã được review.
- [ ] API, input validation, response và error handling đã được kiểm thử.
- [ ] Data flow, privacy, encryption, retention và backup đã được xem xét.
- [ ] Network, cloud, configuration baseline và drift đã được kiểm tra.
- [ ] Dependency, SBOM, pipeline và third-party integration đã được review.
- [ ] Security test và retest có evidence, owner và kết quả rõ ràng.
- [ ] Logging, alert, incident response và on-call sẵn sàng.
- [ ] Availability, restore, rollback và recovery đã được kiểm tra.
- [ ] Finding và exception nằm trong ngưỡng policy, có phê duyệt đúng thẩm quyền.
- [ ] Go/No-Go, sign-off và post-deploy verification được ghi nhận.

## Kết luận

Checklist review trước production kết nối các kiểm soát bảo mật với bằng chứng và trách nhiệm phát hành. Review hiệu quả phải bao phủ tài sản, identity, API, dữ liệu, network, cloud, dependency, kiểm thử, monitoring và khả năng khôi phục; phân biệt rõ PASS, FAIL, NOT VERIFIED và EXCEPTION. Quyết định Go/No-Go cần dựa trên rủi ro còn lại và thẩm quyền phê duyệt, sau đó tiếp tục xác minh trong giai đoạn post-deploy.
