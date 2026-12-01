# Kiểm tra bản vá, cấu hình an toàn và thành phần hết hỗ trợ

Một dịch vụ có thể vượt qua kiểm thử chức năng nhưng vẫn chưa sẵn sàng production nếu đang dùng thư viện có lỗ hổng đã bị khai thác, hệ điều hành hết hỗ trợ, cổng quản trị mở rộng hoặc cấu hình mặc định không an toàn. Những rủi ro này thường nằm ngoài code của nhóm phát triển: image nền, runtime, database, agent, firmware, dịch vụ managed, secret store và thiết bị mạng đều có vòng đời riêng. Nếu không có inventory, owner và quy trình rà soát, nhóm khó biết thành phần nào cần vá, cấu hình nào đã drift hoặc hệ thống nào đang chạy phần mềm không còn nhận security update.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bảo mật vận hành là một phần của readiness trước production và trách nhiệm duy trì sau bàn giao. Bài học này hướng dẫn cách kiểm kê tài sản và dependency, ưu tiên lỗ hổng theo mức độ rủi ro thực tế, lập kế hoạch và xác minh bản vá, duy trì secure configuration baseline, phát hiện configuration drift, quản lý thành phần hết hỗ trợ (End of Life/End of Support), xử lý ngoại lệ có thời hạn và tập hợp bằng chứng cho Operational Readiness Review (ORR). Mục tiêu là để service owner chứng minh được hệ thống đang dùng thành phần được hỗ trợ, cấu hình theo chuẩn đã duyệt và có quy trình xử lý khi phát hiện rủi ro mới.

## 1. Ba lớp kiểm soát cần xem xét

Patch, configuration hardening và lifecycle management liên quan với nhau nhưng giải quyết các vấn đề khác nhau.

| Lớp kiểm soát | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Patch management** | Thành phần có đang dùng phiên bản đã sửa các lỗ hổng và lỗi quan trọng không? | Cập nhật OS package, Java runtime, container base image, database minor release. |
| **Secure configuration** | Thành phần có được cấu hình theo baseline giảm bề mặt tấn công không? | Tắt protocol yếu, giới hạn admin access, bật audit, cấu hình TLS và quyền tối thiểu. |
| **Lifecycle / EOL management** | Thành phần còn được nhà cung cấp hỗ trợ và có đường nâng cấp không? | Thay runtime hết hỗ trợ, database version sắp EOL hoặc thiết bị firmware không còn bản vá. |

Chỉ vá phiên bản mới nhất chưa chắc làm cấu hình an toàn; một cấu hình hardening tốt cũng không bù được phần mềm đã hết hỗ trợ; thay một component EOL nhưng không kiểm tra dependency có thể tạo ra phiên bản khác chưa tương thích. ORR cần xem cả ba lớp và các bằng chứng liên quan.

## 2. Lập inventory tài sản và dependency

Không thể quản lý bản vá nếu không biết hệ thống đang chạy gì. Inventory nên bao gồm tài sản trực tiếp và thành phần phụ thuộc có thể ảnh hưởng đến service.

### 2.1. Phạm vi inventory

- Compute: VM, bare metal, node pool, container host, serverless runtime và appliance.
- Operating system: distribution, release, kernel, package và support channel.
- Runtime/platform: JVM, .NET, Node.js, Python runtime, web server, application server và orchestration platform.
- Application dependency: thư viện trực tiếp/gián tiếp, framework, plugin, agent và binary được đóng gói.
- Data platform: database engine, cache, message broker, search engine và storage service.
- Network/security component: load balancer, firewall, VPN gateway, DNS, proxy, WAF và endpoint agent.
- Firmware/hardware: BIOS/UEFI, storage controller, network firmware và thiết bị chuyên dụng.
- Managed/cloud service: phiên bản engine, API version, runtime version, region và ngày provider ngừng hỗ trợ.
- Build/deploy chain: base image, build runner, package registry, deployment agent và IaC provider/plugin.

Inventory cần nhận diện cả thành phần đang chạy và thành phần chỉ xuất hiện trong build/release pipeline. Một package không được cài trên production host vẫn có thể ảnh hưởng đến artifact nếu nó được đóng gói vào image hoặc binary.

### 2.2. Metadata tối thiểu

| Nhóm | Trường cần lưu | Lý do |
|---|---|---|
| Định danh | Asset ID, tên, loại, version, vendor/product. | Biết chính xác đối tượng cần quản lý. |
| Vị trí | Environment, account/project, region, cluster, host hoặc repository. | Xác định phạm vi triển khai và exposure. |
| Ownership | Service owner, technical owner, security contact, support team. | Có người chịu trách nhiệm xử lý. |
| Dependency | Parent service, upstream/downstream, package tree, base image. | Hiểu blast radius khi vá hoặc thay thế. |
| Exposure | Internet-facing, internal, admin plane, data sensitivity, privilege. | Đánh giá khả năng bị khai thác và tác động. |
| Version/lifecycle | Installed version, latest supported version, EOL/EOS date, vendor support status. | Phát hiện phiên bản cũ hoặc sắp hết hỗ trợ. |
| Patch state | Patch level, last assessed, pending update, exception reference. | Theo dõi tình trạng và SLA xử lý. |
| Configuration | Baseline ID/version, scan result, drift status. | Chứng minh cấu hình đáp ứng chuẩn. |
| Evidence | SBOM, scanner result, package manifest, config report, change record. | Cho reviewer xác minh. |

### 2.3. Xác định nguồn dữ liệu inventory

Có thể kết hợp CMDB/asset catalog, cloud inventory, endpoint management, container registry, SBOM, package manager, vulnerability scanner, IaC repository và deployment manifest. Không nên dựa vào một nguồn duy nhất vì mỗi công cụ có phạm vi khác nhau.

Ví dụ, cloud inventory biết VM và managed database nhưng có thể không biết thư viện Java nằm trong application JAR; SBOM biết package trong artifact nhưng không nhất thiết biết image đó đang chạy ở cluster nào. Cần liên kết asset, artifact digest, workload và owner để nối kết quả scan với môi trường thực tế.

### 2.4. Inventory cần được cập nhật theo thay đổi

Các trigger cập nhật:

- Build mới thay đổi base image hoặc dependency.
- Thêm service, node, region, database hoặc managed service.
- Nâng runtime, framework, OS hoặc firmware.
- Thay vendor, license, support tier hoặc contract.
- Thay đổi ownership hoặc service boundary.
- Provider công bố security advisory, EOL hoặc deprecation.
- Scan phát hiện package/version mới hoặc asset không được quản lý.

Với workload container/immutable infrastructure, inventory nên liên kết artifact digest với SBOM và deployment record. Không chỉ ghi tag `latest` hoặc tên image chung vì tag có thể trỏ đến nội dung khác theo thời gian.

## 3. Phát hiện và ưu tiên lỗ hổng

Số lượng CVE không tự cho biết việc nào cần xử lý trước. Ưu tiên cần kết hợp mức độ nghiêm trọng kỹ thuật, khả năng khai thác, exposure, quyền cần có, tác động lên service và khả năng giảm thiểu.

### 3.1. Nguồn thông tin lỗ hổng

- Vendor security advisory và release notes của nhà cung cấp.
- CVE record và CVSS score/vector.
- CISA Known Exploited Vulnerabilities (KEV) catalog hoặc nguồn tương đương được tổ chức theo dõi.
- EPSS hoặc mô hình ước lượng xác suất khai thác nếu được sử dụng.
- Vulnerability scanner, SCA/SAST/DAST và container image scan.
- Threat intelligence, incident report và cảnh báo của đội security.
- SBOM và package manager metadata để xác định component bị ảnh hưởng.

Các nguồn có thể cập nhật khác thời điểm và có mức tin cậy khác nhau. Ghi ngày đánh giá, nguồn và phiên bản dữ liệu để quyết định có thể truy vết.

### 3.2. CVSS là một đầu vào, không phải toàn bộ quyết định

CVSS mô tả mức độ nghiêm trọng kỹ thuật dựa trên các đặc tính của lỗ hổng. Điểm số cao là tín hiệu cần chú ý nhưng chưa phản ánh đầy đủ việc hệ thống cụ thể có bị ảnh hưởng, có đường khai thác từ môi trường đang chạy hay không hoặc component có nằm trên đường truy cập quan trọng không.

Khi đánh giá một finding, hãy hỏi:

- Component/version thực tế có nằm trong phạm vi bị ảnh hưởng không?
- Code hoặc chức năng dễ tổn thương có được bật và reachable không?
- Attacker cần network access, user privilege hay quyền nội bộ nào?
- Có exploit công khai hoặc dấu hiệu khai thác thực tế không?
- Workload có internet-facing hoặc chứa dữ liệu/credential nhạy cảm không?
- Component có quyền cao, chạy với root/admin hoặc truy cập nhiều tenant không?
- Có mitigation đã được kiểm chứng không?
- Nếu bị khai thác, ảnh hưởng đến confidentiality, integrity, availability và recovery ra sao?

### 3.3. Contextual risk scoring

Một mô hình ưu tiên thực tế có thể xem xét:

| Yếu tố | Tác động đến ưu tiên |
|---|---|
| Exploitation evidence | Đang bị khai thác thực tế hoặc có exploit đáng tin cậy làm tăng mức khẩn cấp. |
| Exposure | Internet-facing, reachable từ untrusted network hoặc admin interface mở rộng làm tăng rủi ro. |
| Asset criticality | Component hỗ trợ giao dịch, danh tính, dữ liệu nhạy cảm hoặc control plane có tác động lớn. |
| Privilege | Process chạy quyền cao hoặc có thể truy cập secret/data rộng làm tăng blast radius. |
| Vulnerability severity | CVSS/vector, attack complexity và impact là đầu vào kỹ thuật. |
| Reachability | Dependency có thực sự được nạp/gọi trong runtime hay chỉ tồn tại trong package tree? |
| Mitigation | Network restriction, feature disable hoặc WAF rule có thể giảm rủi ro nếu được xác minh. |
| Remediation effort | Có bản vá an toàn, workaround hay cần nâng cấp lớn? Thời gian không xóa bỏ rủi ro nhưng ảnh hưởng kế hoạch. |

Không nên cộng điểm tùy tiện rồi coi kết quả là sự thật khách quan. Tổ chức cần có risk methodology và người có thẩm quyền phê duyệt. Nếu dùng CVSS, EPSS hoặc KEV, hãy giữ nguyên nguồn và ghi cách chúng ảnh hưởng đến priority.

### 3.4. Ví dụ phân loại ưu tiên

| Tình huống | Đánh giá | Hành động gợi ý |
|---|---|---|
| Lỗ hổng đang bị khai thác, component internet-facing, có quyền cao. | Rủi ro rất cao. | Incident/security response hoặc emergency patch theo SLA khẩn cấp. |
| CVSS cao, component reachable trong service critical, chưa có mitigation. | Cao. | Ưu tiên patch trong maintenance window gần nhất; theo dõi tiến độ và escalation. |
| CVSS trung bình, package không reachable nhưng nằm trong image production. | Cần xác minh context và policy. | Kiểm tra exploitability, loại bỏ dependency nếu không cần hoặc cập nhật theo kế hoạch. |
| Finding scanner trên package test-only không có trong runtime artifact. | Có thể không ảnh hưởng runtime nhưng cần chứng minh. | Đối chiếu SBOM/build graph và ghi lý do đóng hoặc xử lý pipeline. |
| Component hết hỗ trợ, chưa có CVE cụ thể. | Rủi ro tích lũy và không nhận security fix. | Lập kế hoạch nâng cấp/thay thế với deadline và mitigation tạm thời. |

### 3.5. SLA xử lý phải theo policy tổ chức

Có thể thiết lập remediation SLA theo mức critical/high/medium/low, nhưng con số phải do tổ chức phê duyệt và phù hợp yêu cầu pháp lý, hợp đồng, threat model. Không dùng một SLA chung cho mọi workload. Lỗ hổng đang bị khai thác hoặc ảnh hưởng control plane có thể cần xử lý ngoài chu kỳ patch thông thường.

## 4. Quy trình quản lý bản vá

Patch management là vòng đời liên tục từ phát hiện đến triển khai và xác minh. Mục tiêu không chỉ là cài bản cập nhật mà còn chứng minh đúng asset đã nhận patch và không tạo regression không được kiểm soát.

### 4.1. Các bước trong patch lifecycle

1. **Discover:** phát hiện advisory, CVE, patch release hoặc thông báo vendor.
2. **Identify:** ánh xạ component/version bị ảnh hưởng đến asset, artifact và owner.
3. **Assess:** xác minh applicability, exploitability, exposure và business impact.
4. **Prioritize:** phân loại urgency và remediation deadline theo policy.
5. **Plan:** chọn patch, upgrade, mitigation hoặc replacement; xác định dependency và maintenance window.
6. **Test:** thử trên môi trường đại diện, kiểm tra compatibility, performance và security.
7. **Approve:** review thay đổi, rollback/recovery plan và người có thẩm quyền.
8. **Deploy:** rollout theo batch/canary hoặc wave, theo dõi health và guardrail.
9. **Verify:** xác minh version thực tế, scan lại, test chức năng và kiểm tra cấu hình.
10. **Close:** lưu evidence, cập nhật inventory và đóng finding khi điều kiện hoàn tất đạt.

### 4.2. Xác minh applicability trước khi vá

Một CVE có thể áp dụng cho một số phiên bản hoặc cấu hình cụ thể. Trước khi tạo change:

- Xác nhận vendor/product/version/build thực tế.
- Kiểm tra architecture/OS/edition và package source.
- Đọc advisory về affected range và fixed version.
- Kiểm tra module/plugin/function dễ tổn thương có được bật không.
- Xác định dependency có bị package khác pin version không.
- Xác minh bản vá có sẵn cho support channel đang dùng không.
- Kiểm tra package có được vendor backport security fix mà version string không thay đổi theo cách thông thường không.

Không đóng finding chỉ vì scanner không còn báo sau khi đổi version string. Cần có package metadata, vendor advisory hoặc scan evidence đủ để xác minh bản sửa.

### 4.3. Test bản vá

Mức test phụ thuộc blast radius và loại component. Có thể gồm:

- Build/install validation và dependency resolution.
- Unit/integration/contract test của ứng dụng.
- Startup, readiness, liveness và health check.
- Database migration compatibility và backup/restore readiness nếu có thay đổi schema.
- TLS/authentication, certificate, permission và audit test.
- Load/performance test cho runtime, database hoặc network component.
- Failover/restart test và compatibility với agent/sidecar.
- Security scan lại và kiểm tra finding liên quan.

Với patch khẩn cấp đang bị khai thác, có thể cần rút gọn test nhưng phải ghi rõ phạm vi đã bỏ, biện pháp giảm rủi ro và người chấp nhận. Khẩn cấp không đồng nghĩa bỏ hoàn toàn kiểm soát triển khai.

### 4.4. Rollout theo wave

Thay vì vá toàn bộ fleet cùng lúc, có thể chia:

- Lab/dev: kiểm tra cài đặt và tương thích cơ bản.
- Staging/pre-production: kiểm thử tích hợp với cấu hình gần production.
- Canary/small wave: triển khai một phần nhỏ workload production.
- Broad wave: mở rộng theo zone/cluster/region.
- Completion: xác minh toàn bộ inventory và xử lý asset ngoại lệ.

Ở mỗi wave, xác định số lượng hoặc tỷ lệ asset, thời gian quan sát, SLI/health guardrail và điều kiện dừng. Đảm bảo canary đại diện cho loại workload, hardware, region và traffic pattern quan trọng.

### 4.5. Patch không thành công hoặc gây regression

Nếu patch gây lỗi:

- Dừng wave tiếp theo và giữ lại bằng chứng.
- Xác định asset/version đã cập nhật và chưa cập nhật.
- Đánh giá có thể rollback package/image hay cần forward-fix.
- Kiểm tra database/schema/data migration có đảo ngược được không.
- Cô lập component lỗi nếu ảnh hưởng bảo mật hoặc availability.
- Kích hoạt incident/change process và thông báo owner.
- Chỉ resume sau khi nguyên nhân, workaround và guardrail được review.

Không rollback security patch một cách máy móc nếu điều đó đưa hệ thống trở lại trạng thái dễ bị khai thác. Nếu cần rollback vì regression, phải có compensating control, giới hạn exposure và thời hạn triển khai bản sửa thay thế.

## 5. Quản lý secure configuration baseline

Secure configuration baseline là tập hợp cấu hình tối thiểu được tổ chức phê duyệt cho một loại hệ điều hành, runtime, database, network component hoặc workload. Baseline giúp các môi trường nhất quán và giảm cấu hình mặc định không an toàn.

### 5.1. Nguồn baseline

Baseline có thể dựa trên:

- CIS Benchmarks hoặc hướng dẫn hardening phù hợp với sản phẩm/version.
- Vendor security guide và secure deployment documentation.
- Chính sách nội bộ và yêu cầu kiểm soát của tổ chức.
- Tiêu chuẩn ngành hoặc quy định áp dụng.
- Threat model và kiến trúc của service.

Không áp dụng máy móc mọi control của một benchmark. Một số cấu hình có thể xung đột với availability, compatibility hoặc yêu cầu nghiệp vụ. Mỗi deviation cần được đánh giá, ghi lý do và có người phê duyệt.

### 5.2. Các nhóm cấu hình cần kiểm tra

| Nhóm | Cấu hình cần xem xét |
|---|---|
| Identity/access | MFA cho admin, least privilege, service identity, local account, sudo/admin membership, break-glass. |
| Network | Inbound/outbound allowlist, management plane isolation, segmentation, egress restriction và exposed port. |
| Transport security | TLS version/cipher, certificate validation, mTLS nếu cần, SSH policy và protocol yếu. |
| OS/runtime | Unused service, package, module, debug endpoint, compiler/runtime flag và secure boot nếu áp dụng. |
| Application | Debug mode, default account, verbose error, CORS, security header, session cookie và upload limit. |
| Database | Network binding, authentication, encryption, audit, role separation, default schema/user và backup access. |
| Container/orchestrator | Non-root, read-only filesystem khi phù hợp, capability drop, seccomp, resource limit, image source và admission policy. |
| Logging/audit | Security event, retention, time sync, log access và protection khỏi sửa/xóa. |
| Secrets/keys | Secret manager, rotation, access scope, encryption key policy và không hardcode secret. |
| Resilience | Backup, restore, failover, patch recovery và monitoring của control quan trọng. |

### 5.3. Baseline phải có owner và version

Mỗi baseline nên có:

- ID/version và loại platform áp dụng.
- Control ID, mô tả và mức độ bắt buộc.
- Giá trị/setting mong muốn hoặc logic kiểm tra.
- Lý do và rủi ro được giảm thiểu.
- Cách triển khai tự động hoặc thủ công.
- Cách kiểm tra compliance và evidence source.
- Exception được phép, owner và ngày hết hạn.
- Ngày review và người phê duyệt.

Baseline không phải một file cấu hình bất biến. Nó cần được review khi vendor thay đổi security recommendation, service thay đổi kiến trúc hoặc phát hiện incident cho thấy control hiện tại không đủ.

### 5.4. Ví dụ baseline rút gọn

```yaml
baseline:
  id: linux-production-v4
  platform: linux-server
  version: 4
  controls:
    - id: LNX-SSH-01
      requirement: prohibit-password-authentication-for-admin
      severity: high
      verification: sshd-effective-config
    - id: LNX-SSH-02
      requirement: restrict-management-access-to-approved-network
      severity: critical
      verification: firewall-and-network-policy
    - id: LNX-AUD-03
      requirement: enable-security-audit-events
      severity: high
      verification: audit-policy-and-event-test
    - id: LNX-PKG-04
      requirement: supported-security-patched-release
      severity: high
      verification: package-inventory-and-advisory-check
  owner: platform-security
  approved_at: "2026-11-15"
```

Đây là ví dụ về cấu trúc. Giá trị cấu hình cụ thể phải theo OS, vendor guidance và chính sách nội bộ. Không sao chép một baseline cho mọi distribution hoặc mọi môi trường.

## 6. Configuration drift và xác minh trạng thái thực tế

Configuration drift xảy ra khi cấu hình runtime khác với baseline hoặc desired state đã duyệt. Drift có thể xuất hiện do thay đổi thủ công, automation lỗi, package update, cloud console, secret rotation hoặc khác biệt giữa môi trường.

### 6.1. Các dạng drift

- Một host có SSH/TLS policy khác các host còn lại.
- Security group hoặc firewall mở thêm port ngoài change record.
- Container chạy privileged hoặc dùng image tag khác manifest.
- Database audit bị tắt sau maintenance.
- Secret/certificate rotation chưa áp dụng trên một số replica.
- Debug endpoint được bật trong production.
- Agent hoặc runtime bị downgrade khi rollback.
- Baseline đã thay đổi nhưng scanner vẫn đánh giá theo version cũ.

### 6.2. Desired state và effective state

Desired state là cấu hình được khai báo trong IaC, policy hoặc deployment manifest. Effective state là cấu hình thực tế mà process/service đang sử dụng. Hai trạng thái có thể khác nhau do precedence, default, environment variable, runtime reload hoặc thay đổi thủ công.

Để xác minh, cần đối chiếu:

1. Baseline version và control áp dụng.
2. Desired configuration trong repository hoặc control plane.
3. Effective configuration tại runtime.
4. Kết quả scanner/compliance agent.
5. Audit/change history giải thích thay đổi gần nhất.

Không kết luận compliant chỉ vì file cấu hình trong Git đúng nếu process chưa reload hoặc một nguồn cấu hình khác ghi đè giá trị.

### 6.3. Phát hiện và xử lý drift

Có thể dùng policy-as-code, configuration management, cloud config rules, endpoint compliance agent hoặc scheduled scan. Khi phát hiện drift:

- Xác định control bị vi phạm và asset scope.
- Xác minh drift là thay đổi trái phép, thay đổi đã duyệt hay false positive.
- Đánh giá exposure và impact.
- Nếu an toàn, đưa asset về baseline bằng automation có kiểm soát.
- Nếu cần giữ cấu hình khác, tạo exception có thời hạn.
- Chạy scan lại và xác minh effective state.
- Lưu evidence và cập nhật owner.

Auto-remediation không nên bật cho mọi control. Một thay đổi firewall, database parameter hoặc authentication có thể làm gián đoạn service. Với control có blast radius lớn, cần dry-run, approval, canary và rollback plan.

## 7. Quản lý thành phần hết hỗ trợ (EOL/EOS)

EOL (End of Life) và EOS (End of Support) là các mốc vòng đời do vendor hoặc tổ chức công bố. Ý nghĩa cụ thể tùy sản phẩm: có thể ngừng security update, ngừng bug fix, chỉ còn hỗ trợ trả phí hoặc ngừng cung cấp dịch vụ.

### 7.1. Phân biệt các mốc vòng đời

| Mốc | Ý nghĩa thường gặp | Cần kiểm tra |
|---|---|---|
| End of sale | Không còn bán mới. | Existing deployment còn được hỗ trợ bao lâu? |
| End of maintenance | Ngừng phát hành update thường xuyên. | Có security-only channel hoặc extended maintenance không? |
| End of security support | Không còn security patch từ vendor. | Cần nâng cấp hoặc thay thế trước mốc này. |
| End of support | Vendor ngừng hỗ trợ theo hợp đồng/chính sách. | Có còn hotfix, technical assistance hoặc workaround không? |
| End of life | Sản phẩm kết thúc vòng đời theo thông báo vendor. | Xác định ngày và phạm vi ảnh hưởng chính xác. |
| Deprecation | API/feature được thông báo sẽ ngừng dùng trong tương lai. | Có migration path và deadline không? |

Không dùng các thuật ngữ này thay thế cho nhau nếu vendor có định nghĩa riêng. Lưu URL/reference của vendor advisory, ngày công bố, ngày hiệu lực và support tier của tổ chức.

### 7.2. Tại sao EOL là rủi ro vận hành?

- Không nhận security patch mới khi lỗ hổng được phát hiện.
- Không có vendor support khi xảy ra incident hoặc data corruption.
- Dependency mới có thể ngừng tương thích với runtime cũ.
- Compliance/audit có thể không chấp nhận thành phần ngoài support window.
- Khó tuyển người có kỹ năng hoặc tìm phụ tùng/agent tương thích.
- Công cụ scan có thể không còn nhận diện chính xác phiên bản.
- Khả năng khôi phục sau sự cố có thể giảm nếu image/package không còn tải được.

Một component EOL không nhất thiết bị khai thác ngay, nhưng rủi ro tăng theo thời gian và khả năng xử lý lỗ hổng mới bị hạn chế. Cần có kế hoạch loại bỏ hoặc nâng cấp, không để trạng thái này tồn tại vô thời hạn.

### 7.3. Lập EOL register

| Component | Version hiện tại | Support end | Criticality | Owner | Target replacement | Status |
|---|---|---|---|---|---|---|
| Linux distribution A | Release X | YYYY-MM-DD | Critical | Platform team | Supported release Y | Planned |
| Java runtime | Major version N | YYYY-MM-DD | High | Application team | Supported LTS version | Testing |
| Database engine | Major version M | YYYY-MM-DD | Critical | Data platform | Supported major version | In progress |
| Agent/plugin | Version P | YYYY-MM-DD | Medium | Security operations | Supported release | Scheduled |

Đây là ví dụ. Mỗi record thực tế cần vendor, edition, support contract, region, dependency, migration complexity, interim mitigation và evidence link.

### 7.4. Lập kế hoạch nâng cấp/thay thế

Kế hoạch nên gồm:

- Xác định owner và sponsor chịu trách nhiệm.
- Chọn supported target version và xác minh support window.
- Kiểm tra compatibility với application, library, driver, agent và data format.
- Xác định migration path, downtime hoặc rolling upgrade capability.
- Ước lượng capacity, license, infrastructure và chi phí.
- Lập test plan, backup/restore plan và rollback/forward-fix strategy.
- Chia wave theo workload và criticality.
- Đặt milestone trước EOL, không đợi đến ngày cuối.
- Xác nhận old component đã được gỡ khỏi production, build pipeline và recovery image.

### 7.5. Khi chưa thể thay thế trước EOL

Nếu có ràng buộc kỹ thuật hoặc nghiệp vụ, phải ghi exception:

- Lý do chưa thể nâng cấp/thay thế.
- Asset/version và môi trường cụ thể.
- Dữ liệu, exposure và business impact.
- Known vulnerability và khả năng khai thác.
- Compensating controls: network isolation, allowlist, virtual patching, privilege restriction, monitoring hoặc feature disable.
- Người có thẩm quyền chấp nhận residual risk.
- Owner, ngân sách và milestone migration.
- Ngày hết hạn exception và điều kiện xem xét lại.

Compensating control chỉ có giá trị nếu được triển khai và kiểm tra. Ví dụ, “đặt sau firewall” chưa đủ nếu firewall vẫn cho phép nguồn truy cập không cần thiết hoặc service có đường đi khác. Exception không biến component EOL thành compliant; nó chỉ ghi nhận rủi ro được chấp nhận có thời hạn.

## 8. Bảo vệ dependency trong build và release

Lỗ hổng có thể nằm trong dependency trực tiếp hoặc gián tiếp. Cần biết package nào được đưa vào artifact production và package nào chỉ phục vụ build/test.

### 8.1. Software Bill of Materials (SBOM)

SBOM là danh sách thành phần phần mềm trong một artifact hoặc product, thường bao gồm package, version, supplier và quan hệ dependency. Có thể dùng định dạng SPDX hoặc CycloneDX tùy pipeline.

SBOM hữu ích khi:

- Một CVE mới được công bố và cần xác định artifact nào bị ảnh hưởng.
- Một dependency được dùng gián tiếp qua framework.
- Cần xác minh component có thực sự nằm trong production image.
- Cần đánh giá license, provenance hoặc supply-chain risk.
- Cần liên kết finding với build ID và deployment.

SBOM phải gắn với artifact digest để tránh nhầm lẫn khi tag được cập nhật. Nó cũng cần được tạo từ đúng build output; file khai báo dependency trong source không nhất thiết phản ánh package cuối cùng sau shading, bundling hoặc image assembly.

### 8.2. SCA và reachability

Software Composition Analysis (SCA) phát hiện dependency và vulnerability. Kết quả có thể bao gồm package không reachable trong runtime hoặc chỉ tồn tại ở test scope. Reachability analysis có thể giúp ưu tiên nhưng không nên dùng để bỏ qua finding nếu chưa hiểu phương pháp và giới hạn của công cụ.

Khi xử lý finding:

- Đối chiếu SBOM với package thực tế.
- Xác định dependency path và phiên bản bị kéo vào.
- Kiểm tra code path/function dễ tổn thương có được sử dụng không.
- Kiểm tra package có được bundle vào artifact hay không.
- Xác minh fixed version và compatibility.
- Quét lại artifact sau khi rebuild.

### 8.3. Base image và immutable deployment

Container image có thể chứa OS package và runtime cũ dù application code mới. Quy trình build nên:

- Dùng base image từ registry được phép và version/digest được pin.
- Rebuild định kỳ khi base image có security update.
- Scan image và tạo SBOM cho artifact cuối.
- Tránh cài package không cần thiết và chạy process với quyền thấp.
- Ký artifact hoặc xác minh provenance theo policy.
- Deploy bằng digest hoặc immutable reference.
- Theo dõi workload đang chạy để biết image cũ còn tồn tại ở đâu.

Với immutable infrastructure, không vá thủ công từng container đang chạy rồi để drift. Hãy cập nhật Dockerfile/base image, build artifact mới, scan, test và rollout theo pipeline; sau đó thay thế instance cũ.

### 8.4. Build pipeline cũng cần được vá

Runner, build plugin, package manager, compiler, signing tool và registry credential đều là tài sản quan trọng. Một pipeline bị xâm phạm có thể tạo artifact độc hại dù production host đã được vá. Inventory và patch policy cần bao gồm CI/CD infrastructure, build image và dependency resolution tool.

## 9. Patch khẩn cấp và vulnerability đang bị khai thác

Một số lỗ hổng không thể chờ maintenance window thông thường, đặc biệt khi vendor hoặc cơ quan có thẩm quyền xác nhận đang bị khai thác.

### 9.1. Quy trình emergency response

1. Xác nhận advisory, affected version và asset scope.
2. Đánh giá exposure, exploit evidence, business criticality và blast radius.
3. Thông báo security incident lead, service owner và on-call.
4. Nếu patch chưa sẵn sàng, áp dụng mitigation tạm thời có kiểm chứng.
5. Chuẩn bị patch/upgrade và test tối thiểu theo mức khẩn cấp.
6. Phê duyệt emergency change theo quy trình tổ chức.
7. Rollout theo wave nhỏ, theo dõi health và security signal.
8. Quét lại, xác minh version và kiểm tra dấu hiệu compromise.
9. Gỡ mitigation tạm khi patch đã được xác minh và không còn cần thiết.
10. Lưu timeline, evidence, exception và post-incident review.

### 9.2. Mitigation tạm thời

Mitigation có thể gồm tắt feature dễ tổn thương, giới hạn endpoint, block traffic, disable module, restrict privilege, isolate host hoặc virtual patching qua WAF/IPS. Phải đánh giá tác động chức năng và khả năng bypass.

Mitigation không thay thế patch lâu dài nếu vendor đã phát hành bản sửa. Đặt owner và expiry cho mitigation; theo dõi việc gỡ bỏ sau khi remediation hoàn tất.

### 9.3. Kiểm tra dấu hiệu bị khai thác

Nếu lỗ hổng đang bị khai thác, chỉ cài patch chưa đủ. Cần phối hợp security để xem xét:

- Authentication/access log và unusual process/network activity.
- File integrity, persistence, account/key creation và privilege escalation.
- Web/application log có request pattern đáng ngờ.
- Secret access, data exfiltration và thay đổi policy.
- Artifact/image hoặc host có dấu hiệu bị sửa.

Nếu có dấu hiệu compromise, xử lý theo incident response; không coi việc nâng version là bằng chứng hệ thống đã sạch.

## 10. Quản trị ngoại lệ và chấp nhận rủi ro

Không phải mọi patch hoặc hardening control đều có thể áp dụng ngay. Tuy nhiên, ngoại lệ cần được quản lý như một quyết định rủi ro có thời hạn, không phải ghi chú tự do.

### 10.1. Nội dung exception record

- Finding/control ID và asset/version bị ảnh hưởng.
- Lý do không thể remediation ngay.
- Risk assessment: likelihood, impact, exposure và business consequence.
- Known exploit/CVE và phạm vi dễ tổn thương.
- Compensating control đã triển khai và cách xác minh.
- Residual risk sau mitigation.
- Risk owner và người có thẩm quyền phê duyệt.
- Remediation plan, milestone, ngân sách và dependency.
- Expiry date và trigger review sớm.

### 10.2. Không tự phê duyệt rủi ro

Người triển khai patch có thể cung cấp thông tin kỹ thuật nhưng không mặc nhiên là người có quyền chấp nhận rủi ro nghiệp vụ. Approval cần theo risk governance của tổ chức, với sự tham gia phù hợp của service owner, security và business decision owner.

### 10.3. Exception phải được rà soát

Review khi:

- Có exploit mới hoặc vulnerability severity thay đổi.
- Exposure hoặc asset criticality thay đổi.
- Compensating control không còn hoạt động.
- Vendor phát hành patch hoặc migration path mới.
- Exception gần hết hạn.
- Service thay owner hoặc chuyển production scope.

Không gia hạn tự động chỉ vì chưa hoàn thành migration. Gia hạn cần risk assessment cập nhật và quyết định có thẩm quyền.

## 11. Kiểm tra và bằng chứng sau remediation

Một finding chỉ được đóng khi có bằng chứng chứng minh trạng thái thực tế đã thay đổi hoặc rủi ro đã được xử lý theo quy trình được chấp nhận.

### 11.1. Xác minh patch level

- Kiểm tra installed package/version/build trên asset.
- Với container, đối chiếu image digest và SBOM.
- Với managed service, kiểm tra engine version/patch level qua control plane hoặc provider evidence.
- Xác nhận reboot/restart hoặc reload đã hoàn tất nếu patch yêu cầu.
- Kiểm tra toàn bộ fleet, kể cả node offline, autoscaling template và recovery image.
- Scan lại bằng nguồn dữ liệu cập nhật và xác minh finding không còn áp dụng.

### 11.2. Xác minh secure configuration

- Chạy compliance scan theo đúng baseline version.
- Kiểm tra effective configuration, không chỉ file mong muốn.
- Kiểm tra access/network policy và security event bằng test phù hợp.
- Xác nhận drift đã được xử lý hoặc exception còn hiệu lực.
- Kiểm tra cấu hình sau restart/rollout để chắc chắn không bị ghi đè.

### 11.3. Xác minh EOL remediation

- Asset đã chạy supported version hoặc đã được thay thế.
- Không còn instance cũ trong production, autoscaling group, standby hoặc disaster recovery site.
- Build pipeline và base image không còn kéo component EOL vào artifact mới.
- Monitoring/inventory không còn ghi nhận version cũ ngoài exception được duyệt.
- Vendor support status và support contract của target đã được xác nhận.

### 11.4. Đóng finding

Finding có thể được đóng khi:

- Patch/upgrade đã triển khai đúng asset scope và có version evidence.
- Scan/validation sau remediation đạt.
- Không có regression hoặc rủi ro vận hành chưa được xử lý.
- Exception đã được đóng nếu remediation hoàn tất.
- Inventory, baseline và release record được cập nhật.
- Reviewer hoặc owner phù hợp xác nhận kết quả.

Nếu chỉ vá được một phần fleet, không đóng finding toàn cục. Ghi rõ asset đã xử lý, asset còn lại, lý do và deadline.

## 12. Quy trình chuẩn bị bảo mật vận hành trước ORR

### Bước 1: Chốt phạm vi production

Liệt kê service, environment, region, account, workload, data store, dependency và control plane. Xác định những thành phần nào nằm trong scope ORR.

### Bước 2: Thu thập inventory và SBOM

Lấy asset inventory, package/version, base image, runtime, dependency tree và SBOM. Liên kết artifact digest với deployment và owner.

### Bước 3: Kiểm tra lifecycle và support status

Đối chiếu vendor lifecycle, EOL/EOS, deprecation và support contract. Lập EOL register cho component sắp hết hỗ trợ hoặc đã hết hỗ trợ.

### Bước 4: Quét và ưu tiên vulnerability

Kết hợp vendor advisory, scanner, CVE/CVSS, exploitation evidence, exposure, criticality và reachability. Tạo remediation plan hoặc exception.

### Bước 5: Xác định patch baseline

Ghi patch level mục tiêu, source, fixed version, dependency và remediation SLA. Xác định emergency path cho vulnerability đang bị khai thác.

### Bước 6: Review secure configuration baseline

Chọn benchmark/policy phù hợp, kiểm tra identity, network, TLS, OS, application, database, container, logging và secrets. Ghi deviation.

### Bước 7: Test và phê duyệt

Thực hiện compatibility/security test, backup/restore check nếu liên quan, review blast radius, rollout wave và rollback/forward-fix plan.

### Bước 8: Deploy và verify

Triển khai theo wave, kiểm tra health/SLI, version thực tế, scan lại và compliance state. Dừng nếu guardrail không đạt.

### Bước 9: Xử lý exception/EOL gap

Ghi risk owner, compensating control, expiry, target version và milestone. Đưa gap quan trọng vào ORR decision log.

### Bước 10: Bàn giao và duy trì

Cập nhật inventory, runbook, dashboard, owner, patch cadence, advisory watch và quy trình emergency response.

## 13. Ví dụ xuyên suốt: chuẩn bị Checkout Service cho production

Giả sử Checkout Service chạy trên Kubernetes, dùng Java runtime, PostgreSQL managed database, Redis, message broker và một số thư viện thanh toán.

### 13.1. Inventory và dependency

Nhóm liên kết:

- Checkout image digest với SBOM và source commit.
- Base image OS với package inventory và support channel.
- Java runtime version với vendor support date.
- PostgreSQL engine version và provider maintenance window.
- Redis/broker version, TLS mode và authentication policy.
- Payment SDK version, dependency tree và API contract.
- Cluster node OS/kernel, ingress controller và security agent.

Mỗi thành phần có technical owner và service owner; managed component có thêm provider support reference.

### 13.2. Vulnerability assessment

SCA phát hiện một thư viện gián tiếp trong Payment SDK có advisory mức nghiêm trọng cao. Nhóm xác minh version trong SBOM, dependency path và code path có sử dụng chức năng liên quan. Security team kiểm tra exploit evidence và exposure của endpoint. Kết quả được gắn với artifact digest cụ thể, không chỉ tên package.

### 13.3. Patch và rollout

Nhóm cập nhật dependency và base image, rebuild image mới, tạo SBOM và scan lại. Test checkout, payment sandbox, database connection, TLS và performance. Rollout canary, theo dõi error rate, latency và payment failure trước khi mở rộng.

### 13.4. Configuration baseline

Nhóm xác minh pod không chạy privileged, service account chỉ có quyền cần thiết, ingress chỉ mở route cần thiết, database không public, TLS/certificate hợp lệ, audit log được gửi đến hệ thống tập trung và secret lấy từ secret manager. Compliance scan kiểm tra effective state sau deploy.

### 13.5. EOL và exception

Một node image sắp hết support trong kỳ kế tiếp. Nhóm ghi EOL register, owner và ngày thay thế; đồng thời xác nhận autoscaling template và disaster recovery node pool sẽ dùng image mới. Nếu chưa thể thay trước deadline, exception cần compensating control và approval theo risk policy.

## 14. Bằng chứng cần lưu trong hồ sơ ORR

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| Asset inventory | CMDB/cloud inventory, package list và owner. | Tài sản trong scope được nhận diện và có người chịu trách nhiệm. |
| SBOM/provenance | SBOM theo artifact digest, build ID và signature/provenance. | Có thể xác định dependency thực sự được deploy. |
| Vulnerability | Scanner report, advisory, CVE/CVSS, exploit evidence và triage. | Finding được đánh giá theo context và có priority. |
| Patch status | Installed version, fixed version, change record và post-scan. | Patch đã áp dụng đúng asset và được xác minh. |
| Secure baseline | Baseline ID/version, control result và effective config. | Cấu hình thực tế đạt chuẩn hoặc có deviation được duyệt. |
| Drift | Compliance scan, desired/effective comparison và remediation record. | Drift được phát hiện và xử lý có kiểm soát. |
| EOL register | Vendor lifecycle reference, affected asset, owner và migration plan. | Thành phần còn hỗ trợ hoặc gap có kế hoạch/approval. |
| Exception | Risk assessment, compensating control, approval và expiry. | Residual risk được chấp nhận đúng thẩm quyền và có thời hạn. |
| Rollout validation | Canary/wave result, health/SLI và rollback plan. | Patch/hardening không gây regression ngoài ngưỡng. |
| Operations | Runbook, patch cadence, advisory watch và escalation. | Người trực biết xử lý vulnerability khẩn cấp và drift. |

Evidence cần có nguồn, timestamp, environment, asset/artifact ID, scanner/tool version, người thực hiện, reviewer và giới hạn. Không đưa secret, private key, credential hoặc payload nhạy cảm vào hồ sơ ORR.

### 14.1. Mẫu vulnerability remediation record

```yaml
finding:
  id: VULN-CHECKOUT-001
  component: payment-sdk-transitive-library
  affected_version: "2.4.x"
  fixed_version: "2.4.8"
  advisory: "vendor-security-advisory-reference"
  cvss: 8.1
  exploitation_status: not_confirmed
  exposure: internet_facing_application_path
  asset_scope:
    - artifact_digest: sha256:checkout-image-digest
      environment: production
  owner: checkout-service-owner
  priority: high
  remediation:
    method: dependency_upgrade_and_rebuild
    change_id: CHG-SEC-2026-041
    target_date: "2026-12-10"
  verification:
    sbom_updated: true
    post_scan: passed
    functional_test: passed
  status: remediated
```

Đây là mẫu minh họa. CVSS, exploitation status, target date và priority phải lấy từ nguồn đánh giá thực tế; không sao chép giá trị mẫu vào finding thật.

### 14.2. Mẫu EOL exception

```yaml
eol_exception:
  id: EXC-PLATFORM-014
  component: legacy-runtime
  version: "vendor-version"
  support_end_date: "2026-09-30"
  affected_assets:
    - legacy-reporting-worker
  business_reason: "replacement requires data-format migration"
  risk_owner: reporting-service-owner
  compensating_controls:
    - isolated_network_segment
    - restricted_service_identity
    - enhanced_security_monitoring
  remediation_plan:
    target: supported-runtime
    milestone: "migration rehearsal"
    target_date: "2027-01-15"
  approved_by: designated-risk-authority
  expires_at: "2026-12-31"
```

Đây là cấu trúc minh họa. Exception thực tế phải chỉ rõ asset, exposure, residual risk, kiểm chứng compensating control, decision authority và ngày hết hạn.

## 15. Những lỗi thường gặp

**Chỉ quét CVE mà không có asset inventory.** Finding không được gắn với workload/owner nên không thể xử lý đến cùng. Liên kết scanner, SBOM, deployment và asset.

**Ưu tiên chỉ theo CVSS.** Lỗ hổng đang bị khai thác trên service internet-facing có thể khẩn cấp hơn finding điểm cao nhưng không reachable. Đánh giá exposure và exploitation context.

**Chỉ vá OS, bỏ qua dependency và base image.** Application artifact vẫn có thể chứa thư viện dễ tổn thương. Scan SBOM và image cuối.

**Tin tag image là bất biến.** Tag có thể trỏ đến digest khác. Deploy và verify theo digest.

**Chỉ kiểm tra file config trong Git.** Runtime có thể dùng env/secret/config source khác. Xác minh effective state.

**Áp dụng benchmark không chọn lọc.** Control có thể phá compatibility hoặc availability. Đánh giá theo platform và ghi exception có thẩm quyền.

**Coi component EOL là finding có thể để vô thời hạn.** Không còn security update là rủi ro tích lũy. Lập migration plan, deadline và compensating control.

**Nâng version nhưng không kiểm tra support window.** Target có thể sắp hết hỗ trợ hoặc chỉ được duy trì ở một edition khác. Xác minh vendor lifecycle và contract.

**Rollback security patch sau regression mà không có mitigation.** Hệ thống có thể quay lại trạng thái bị khai thác. Giới hạn exposure và đặt deadline cho bản sửa thay thế.

**Đóng finding theo trạng thái deployment.** Deployment success không chứng minh mọi asset đã nhận patch. Scan và kiểm tra version thực tế trên fleet.

**Auto-remediate mọi drift.** Thay đổi network/auth/database có thể gây outage. Phân loại control, thử nghiệm và dùng approval/canary phù hợp.

**Ngoại lệ không có expiry.** Rủi ro được chấp nhận trở thành vĩnh viễn. Đặt ngày hết hạn, owner và review trigger.

## 16. Điều kiện nghiệm thu cho bảo mật vận hành

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| SEC-INV-01 | Asset, runtime, dependency và owner trong production scope được kiểm kê. | Inventory liên kết workload, artifact và owner. |
| SEC-SBOM-02 | Artifact production có SBOM gắn với immutable digest. | SBOM, build provenance và deployment manifest. |
| SEC-VULN-03 | Vulnerability được xác minh applicability và ưu tiên theo context. | Advisory, scan result, exposure/reachability assessment và triage. |
| SEC-PATCH-04 | Patch critical/high theo policy đã được áp dụng hoặc có exception được duyệt. | Version evidence, change record và post-scan. |
| SEC-BASE-05 | Secure configuration baseline có version, owner và control result. | Baseline document/policy và compliance report. |
| SEC-DRIFT-06 | Configuration drift được phát hiện, xử lý hoặc quản lý bằng exception. | Desired/effective comparison và remediation record. |
| SEC-EOL-07 | Component production còn hỗ trợ hoặc có EOL exception và migration plan hợp lệ. | Vendor lifecycle reference, EOL register và approval. |
| SEC-ROLL-08 | Patch rollout có test, wave, health guardrail và recovery plan. | Test result, canary metrics và change evidence. |
| SEC-EXC-09 | Exception có risk owner, compensating control, approval và expiry. | Risk acceptance record và control validation. |
| SEC-OPS-10 | Có patch cadence, advisory monitoring, runbook và escalation. | Operating procedure, alert routing và exercise record. |

Ngưỡng remediation SLA, baseline control và thời hạn EOL exception phải theo policy tổ chức, hợp đồng và rủi ro của service. Không dùng số liệu ví dụ trong bài làm quy định chung. Tiêu chí chỉ đạt khi bằng chứng áp dụng đúng production asset, artifact digest, version và cấu hình hiệu lực.

## 17. Checklist thực hành trước ORR

- [ ] Inventory bao gồm OS, runtime, library, base image, database, network, agent, firmware và managed service.
- [ ] Mỗi asset có owner, version, location, exposure và support status.
- [ ] SBOM được tạo cho artifact production và liên kết với digest/deployment.
- [ ] Vulnerability scan có nguồn, timestamp và scope rõ.
- [ ] Finding được xác minh affected version, reachability, exposure và exploitation evidence.
- [ ] Priority có xét criticality, privilege, business impact và mitigation.
- [ ] Patch plan có fixed version, dependency, test, approval, rollout wave và recovery path.
- [ ] Patch critical/high đã được xác minh sau triển khai hoặc có exception hợp lệ.
- [ ] Secure configuration baseline có version, owner và control mapping.
- [ ] Effective configuration đã được kiểm tra, không chỉ desired state.
- [ ] Configuration drift được phát hiện và có quy trình remediation/exception.
- [ ] EOL/EOS/deprecation được đối chiếu với vendor lifecycle và support contract.
- [ ] Component EOL có migration/replacement plan, owner và milestone.
- [ ] Compensating control của exception đã được kiểm thử và có expiry.
- [ ] Build runner, registry, deployment agent và pipeline dependency được đưa vào scope.
- [ ] Canary/wave có health, SLI/SLO và stop criteria.
- [ ] Patch regression có rollback/forward-fix plan; không bỏ lại security exposure ngoài kiểm soát.
- [ ] Post-patch scan, version check và compliance scan đã hoàn tất.
- [ ] Runbook emergency patch, vulnerability response và drift remediation đã được review.
- [ ] Evidence có nguồn, timestamp, asset/artifact ID, owner và reviewer.

Một dịch vụ sẵn sàng về bảo mật vận hành khi nhóm biết rõ các thành phần đang chạy, có thể xác định lỗ hổng ảnh hưởng đến artifact và workload nào, vá theo mức rủi ro, giữ cấu hình hiệu lực trong baseline đã duyệt và có kế hoạch thay thế thành phần hết hỗ trợ. Inventory, patch status, configuration compliance và EOL exception cần được duy trì trong suốt vòng đời dịch vụ để ORR phản ánh đúng trạng thái production, không chỉ trạng thái tại ngày phát hành.
