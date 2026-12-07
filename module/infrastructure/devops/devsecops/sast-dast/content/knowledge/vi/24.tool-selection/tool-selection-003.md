# So sánh triển khai tại chỗ, SaaS và yêu cầu bảo vệ mã nguồn

Một nhóm phát triển muốn đưa **Semgrep, CodeQL và OWASP ZAP** vào CI/CD. Công cụ A cung cấp dashboard SaaS giúp triển khai nhanh; công cụ B có thể thực thi trên runner tự quản; công cụ C được chạy trong container ngay cạnh ứng dụng staging. Kỹ sư có thể so số lượng findings, thời gian chạy và chi phí rồi chọn phương án “dễ dùng nhất”. Nhưng đó **chưa phải quyết định đầy đủ**: mã nguồn proprietary, cấu hình hạ tầng, kết quả phân tích tĩnh, traffic DAST, credentials và thông tin khách hàng có thể đi qua những ranh giới tin cậy khác nhau.

Một tình huống hay gặp: SAST **chạy trên runner nội bộ** nhưng **gửi kết quả phân tích, code snippets hoặc metadata** tới nền tảng quản lý trên cloud. Nhóm gọi đó là “on-premises” và cho rằng không có dữ liệu rời mạng, dù đường gửi outbound vẫn tồn tại. Ở chiều ngược lại, scanner cài trong mạng kín chưa chắc đã an toàn nếu chạy với quyền đọc mọi repository, có thể kết nối Internet, không được cập nhật, hoặc lưu artifacts chứa secrets trong hệ CI mở rộng quyền.

Bài thuộc chương **Lựa chọn công cụ** của module **DEVSECOPS_SAST_DAST**, với mục tiêu phân biệt **SAST** (phân tích mã nguồn, như Semgrep/CodeQL) và **DAST** (kiểm tra ứng dụng chạy, như ZAP), lựa chọn kỹ thuật phát hiện phù hợp, đọc/xác minh findings, xử lý cảnh báo sai và tích hợp vào CI/CD **mà vẫn bảo vệ mã nguồn, tài sản trí tuệ và dữ liệu kiểm thử**.

> **Phạm vi và lưu ý:** Các mô hình triển khai, lựa chọn tính năng, điều khoản sử dụng, giá, data residency và khả năng tự host **phụ thuộc sản phẩm/phiên bản/gói dịch vụ/hợp đồng tại thời điểm mua**. Các ví dụ dưới đây là khung đánh giá kỹ thuật, **không khẳng định** một nhà cung cấp cụ thể hiện hỗ trợ hay không hỗ trợ một phương thức hoặc bảo đảm pháp lý. Chỉ thực hành trên repository, ứng dụng, network và accounts được cấp phép. Không upload mã nguồn hay secrets thật lên dịch vụ thử nghiệm khi chưa có approval.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tách **nơi scanner thực thi**, **nơi lưu nguồn dữ liệu**, **nơi xử lý findings** và **nơi nhận telemetry/updates** thay vì gắn nhãn on-prem/SaaS đơn giản.
2. So sánh **self-hosted/on-premises**, **SaaS** và **hybrid** theo bảo mật dữ liệu, vận hành, tốc độ triển khai, cộng tác và tổng chi phí sở hữu.
3. Vẽ luồng dữ liệu từ Git repository tới SAST engine; từ staging tới DAST engine; và từ scanners tới dashboards, logs, artifacts hoặc dịch vụ bên thứ ba.
4. Nhận diện thông tin nhạy cảm trong **source, CodeQL database/SARIF, Semgrep reports, ZAP request/response, auth tokens, scan results và OAST callbacks**.
5. Xây **điều kiện bắt buộc (hard constraints)** trước khi chấm điểm sản phẩm, đặc biệt với mã nguồn hạn chế chia sẻ hoặc quy định lưu trữ dữ liệu.
6. Kiểm chứng claim “không gửi mã nguồn” bằng inventory, outbound network tracing, cấu hình và hợp đồng, không tin chỉ tên sản phẩm.
7. Đặt yêu cầu **encryption, IAM, least privilege, tenant isolation, retention, deletion, incident response, audit và vendor assurance**.
8. Chọn vị trí chạy Semgrep/CodeQL và ZAP phù hợp với CI runner, network topology, tần suất scan và scope được cấp phép.
9. Lập PoC đo **detection quality**, false positives, coverage, runtime, ops effort và **data egress**, thay vì chỉ so số alert.
10. Tạo quyết định lựa chọn có owner, kiến trúc, assumptions, bằng chứng, exception và điều kiện đánh giá lại.

## 2. Ba câu hỏi phải trả lời trước khi chọn công cụ

**Câu hỏi 1 — Dữ liệu nào cần được bảo vệ?** Source code của service thanh toán khác mức nhạy cảm với repository mẫu public. DAST test trên bản staging dùng dữ liệu giả khác việc chạy scanner vào production có session thực.

**Câu hỏi 2 — Dữ liệu đi đâu và ai có thể truy cập?** Một scanner chạy trong VPC có thể kết nối API SaaS để đồng bộ findings; một dashboard tự host có thể gửi telemetry/usage logs ra ngoài. Phải vẽ **luồng thực**, không suy từ tên mô hình.

**Câu hỏi 3 — Ai có thể vận hành và chịu trách nhiệm?** Self-hosted cho quyền kiểm soát cao hơn nhưng đòi hỏi cập nhật rules/engine, phân quyền và patching. SaaS có thể giảm gánh nặng quản trị hạ tầng nhưng tăng yêu cầu đánh giá đối tác và quản lý dữ liệu bên ngoài.

### 2.1. Không có mô hình “tốt nhất cho mọi tổ chức”

- Nhóm nhỏ có repository công khai, ít ops nhân lực: SaaS **có thể** giảm thời gian vận hành.
- Nhóm với mã nguồn bí mật và network không cho outbound source: self-managed nội bộ **có thể** đáp ứng ranh giới dữ liệu tốt hơn, **nếu** kiểm soát egress/logs đầy đủ.
- Doanh nghiệp nhiều repository ở cả mạng kín và public: hybrid **có thể** cân bằng, nhưng cần policy rõ phần nào được phép upload.
- Hệ thống chính phủ/điều tiết cao: cần rà yêu cầu pháp lý/hợp đồng/địa điểm xử lý và khả năng audit; “ở nước X” tự thân chưa đủ chứng minh tuân thủ.

Không nên dùng một câu “cloud luôn kém an toàn” hoặc “SaaS luôn an toàn hơn vì vendor chuyên nghiệp” thay cho threat model và evidence.

## 3. Định nghĩa chính xác các mô hình triển khai

### 3.1. Triển khai tại chỗ (*on-premises/self-managed*)

Scanner và có thể cả control plane/dashboard chạy trên hạ tầng do tổ chức kiểm soát: data center, máy chủ nội bộ, private cluster hoặc tài nguyên cloud IaaS/VPC do khách hàng quản lý. **Self-managed không nhất thiết ở tòa nhà công ty**; mô hình trách nhiệm mới là yếu tố quan trọng.

Thông thường tổ chức tự chịu trách nhiệm về:

- Provision compute/storage, hardening OS/container, patching, backup và disaster recovery.
- Cấp quyền repository, network segmentation, egress firewall, proxy và IAM.
- Cập nhật scanner engine, rules, signatures, vulnerability intelligence và licenses.
- Phân quyền dashboard, lưu artifacts, retention, audit và incident response.
- Nâng cấp khi API/tool version thay đổi; xử lý failures của CI runners.
- Giám sát performance, queue, quotas và scan scheduling.

**Cần xác minh:** dù scanner tự quản, thành phần nào vẫn gọi ra license server, update feed, telemetry, crash reporting, extensions, OAST domain hoặc dashboard? Không coi “on-prem” đồng nghĩa **air-gapped**.

### 3.2. SaaS (*Software as a Service*)

Nhà cung cấp vận hành một hoặc nhiều thành phần dịch vụ: dashboard, scan orchestration, engines, reporting, policy management, triage hay account management. Data được xử lý/lưu bởi bên thứ ba **theo luồng cụ thể và hợp đồng**.

Ưu điểm có thể có:

- Thiết lập user/team, dashboard và collaboration nhanh.
- Hạ tầng scan/orchestration do nhà cung cấp vận hành.
- Cập nhật engine/rules và availability theo quy trình vendor.
- Tích hợp repo, tickets, CI/CD, alerts hoặc audit reporting.
- Dễ chuẩn hóa policy ở nhiều nhóm nếu sản phẩm hỗ trợ.

Rủi ro/yêu cầu xem xét:

- Source và findings có đi tới vendor hay không; đi dưới dạng **full clone, snippets, AST, query DB, metadata, SARIF** hay chỉ counts?
- Vendor/subprocessors có quyền truy cập dữ liệu nào và ở quốc gia/vùng nào?
- Khả năng tenant isolation, SSO/SCIM, granular RBAC, log audit.
- Retention của dữ liệu chính, backup, logs và support tickets.
- Data deletion, exit/export và incident notification.
- Ongoing subscription, vendor lock-in, feature availability và network dependencies.

**Không mặc định tất cả SaaS đều phải upload full source**: một số flow có thể scan tại runner và chỉ gửi finding metadata; một số lại cần clone repository tại dịch vụ. Phải xác minh đúng cấu hình/gói/version.

### 3.3. Hybrid

Ví dụ engine SAST chạy trên self-hosted runner trong VPC, trong khi policy dashboard và finding triage là SaaS; ZAP chạy trong staging cluster; report được gửi tới quản lý cloud dưới dạng đã redact.

Hybrid có thể giảm dữ liệu xuất mạng **nếu** control plane chỉ nhận thông tin cần thiết và có giới hạn hợp đồng/kỹ thuật. Tuy nhiên:

- Repo clone có thể vẫn đi tới cloud CI runner trước khi scanner chạy.
- Tool có thể gửi code snippets và traces trong results.
- CI logs có thể chứa file paths/tokens và được lưu trên nền tảng khác.
- Extensions/rule downloads/telemetry có thể tạo outbound connections.
- API keys/connection tokens nối local agents với SaaS trở thành target.
- Một vendor upgrade có thể thay các trường payload; cần regression policy.

### 3.4. Mô hình “SaaS UI + private runner” không tự là data-local

Giữ engine execution ở nội bộ **không bảo đảm source/data không rời mạng**. Quyết định phải dựa trên **độ nhạy của payload thực**, quyền truy cập được cấp và policy egress, không dựa tên “private runner”.

## 4. Tách năm mặt phẳng của một công cụ quét

Trong một giải pháp “SAST/DAST” thường có nhiều mặt phẳng độc lập.

| Mặt phẳng | Nhiệm vụ | Dữ liệu đi qua | Câu hỏi cần kiểm |
|---|---|---|---|
| **Execution plane** | Chạy analyzer/scanner | Code, dependencies, binaries, HTTP traffic | Engine chạy ở đâu và có sandbox? |
| **Source acquisition** | Clone repository, build, tạo database phân tích | Full code, git metadata, build logs | Repo được copy tới đâu, giữ bao lâu? |
| **Control plane** | Orchestration, policy/rules, scheduling | Repo names, scan config, identities | Nhà cung cấp nhìn thấy secrets/config gì? |
| **Findings/data plane** | Lưu alerts, traces, evidence, SARIF, dashboards | Snippets, paths, URLs, stack traces, request evidence | Lưu ở đâu, retention, encryption, access? |
| **Update/telemetry plane** | Rule packs, engine updates, metrics, crash reports | Version info, usage/event metadata, có thể payload khác | Outbound nào được bật/mặc định? |

Ngoài ra có **identity plane** (SSO, service tokens, Git connectors), **operations plane** (logs/monitoring/backup) và **support plane** (vendor access, support attachments). Không bỏ qua các luồng phụ này.

### 4.1. Sơ đồ dữ liệu — cùng một “scanner” có thể gồm nhiều vùng tin cậy

```mermaid
flowchart LR
    R["Private Git repo"] --> C["CI runner\nclone/build"]
    C --> S["SAST engine\nSemgrep / CodeQL"]
    S --> A["Raw artifacts\nJSON/SARIF/DB"]
    A --> L["Local report store"]
    A -.->|"if explicitly allowed"| V["SaaS findings dashboard"]
    S -.->|"rule/update/telemetry"| U["External services"]
    I["Staging application"] <--> Z["DAST runner\nZAP"]
    Z --> H["HTTP history/evidence"]
    H --> L
    H -.->|"only redacted/approved"| V
    V --> T["Tickets / notifications"]
```

Mũi tên nét đứt là **luồng cần xác minh có tồn tại hay không**. Không suy rằng Semgrep/CodeQL/ZAP trong cấu hình cụ thể của bạn luôn gửi telemetry hay luôn có tính năng SaaS. Trước khi cấp quyền phải kiểm phiên bản, flags, network behavior và data-processing terms.

## 5. Phân loại tài sản và dữ liệu nhạy cảm

“Bảo vệ mã nguồn” không chỉ là không gửi file `.java`. Các sản phẩm phái sinh từ việc quét cũng có thể tiết lộ kiến trúc, đường tấn công hoặc thông tin cá nhân.

| Loại dữ liệu | Ví dụ | Rủi ro khi chia sẻ/lưu ngoài phạm vi |
|---|---|---|
| **Full source/repo clone** | Java/Spring, frontend, IaC, Git history | Lộ IP, thuật toán, kiến trúc và bí mật lịch sử |
| **Build artifacts** | JAR, container layer, symbol files, source maps | Có thể chứa code, config, debug info |
| **CodeQL database / extracted models** | AST/dataflow metadata, code snippets hoặc representations | Có thể khôi phục insight mã nguồn; coi là nhạy cảm |
| **Semgrep JSON/SARIF/CodeQL reports** | Path, rule, snippets, locations, dataflow traces | Tiết lộ chỗ có lỗ hổng và cấu trúc repo |
| **SCA/SBOM metadata** nếu tích hợp | Package/version/license | Tiết lộ thành phần hệ thống và CVEs |
| **Scanner rules & configs** | Custom rules, suppressions, policy gates | Lộ defense assumptions hoặc exceptions |
| **DAST HTTP history** | URLs, headers, payloads, response bodies | JWT, cookies, PII, session và business data |
| **DAST evidence** | Attack parameter, proof marker, response excerpt | Có thể chứa dữ liệu nhạy cảm hoặc private URLs |
| **Authentication material** | Git app token, PAT, ZAP session/cookie, QA credentials | Account takeover hoặc lateral movement |
| **OAST callbacks** nếu có | Tokenized callback URL, DNS/HTTP metadata | Có thể mang hostname/metadata, tương quan tests |
| **Pipeline logs/artifacts** | CI stdout, screenshots, HAR, trace logs | Có thể vượt khỏi scope dữ liệu tưởng là đã kiểm |
| **Operational metadata** | Repo names, commit hashes, developer identities | Có thể tiết lộ roadmap và công nghệ |

**Điểm cần nhớ:** SAST chủ yếu tiếp xúc **mã nguồn và metadata**, còn DAST có thể tiếp xúc **dữ liệu runtime** thậm chí nhạy cảm hơn source. DAST trên staging chỉ nên dùng fixture giả, không copy production PII rồi giả định dữ liệu đã “an toàn để upload”.

### 5.1. Dữ liệu đã băm chưa chắc vô hại

Hash của email, repository path, tenant ID, endpoint ít khả năng hoặc token có cấu trúc có thể dễ bị suy đoán bằng dictionary attack. Khi cần liên kết danh tính mà không xuất giá trị gốc:

- Ưu tiên **alias không nhạy cảm** cho test fixtures.
- Hạn chế gửi path/user metadata không cần thiết.
- Cân nhắc **HMAC với key được quản trị** nếu đối chiếu giá trị có thể đoán là yêu cầu hợp lệ; có chiến lược rotate/migration.
- Không hash bearer token rồi gửi lên cloud như một hình thức “mask” mặc định.
- Với snippets/source traces, phải đánh giá mức độ có thể khôi phục logic, không chỉ tìm plaintext secrets.

## 6. Xây chính sách phân loại trước khi đánh giá vendor

Một tổ chức có thể xây **ví dụ phân loại** như sau; tên và mức phải thay bằng policy thật.

| Lớp giả định | Dữ liệu điển hình | Định hướng chia sẻ |
|---|---|---|
| **PUBLIC** | Open-source code đã công khai hợp lệ | Có thể xử lý SaaS nếu quyền và giấy phép phù hợp |
| **INTERNAL** | Code nội bộ ít nhạy cảm, metadata vận hành | Cần đánh giá vendor, identity, retention |
| **RESTRICTED** | Proprietary algorithms, source công nghệ lõi, dataflow lộ attack paths | Chỉ xử lý bởi các bên/vùng được phê duyệt; ưu tiên minimization |
| **REGULATED / HIGHLY SENSITIVE** | Dữ liệu chịu nghĩa vụ riêng, secrets, credentials, PII, tài liệu khách hàng | Có ràng buộc pháp lý/hợp đồng và controls nghiêm ngặt; nhiều payload có thể bị cấm upload |

Các lớp này **không phải quy định pháp lý cố định**, mà là khung minh họa. Hãy lấy phân loại thực từ owner/security/compliance và hợp đồng khách hàng.

### 6.1. Phân loại theo mức cao nhất trong đường xử lý

Một report chỉ chứa vài KB có thể có **source snippet** hoặc response body mang token. Đừng hạ classification vì “chỉ là file JSON”. Nếu một pipeline trộn alerts của public repo với protected repo, storage chung có thể cần áp mức kiểm soát cao nhất hoặc tách phân vùng.

### 6.2. Minimum necessary data

Khi SaaS dashboard chỉ cần số findings và stable finding ID, đừng mặc định gửi full HTTP history hoặc full source. Tùy tính năng, có thể gửi các trường đã được approved: rule family, severity, redacted path alias, evidence reference nội bộ. Nhưng **redaction/minimization phải được kiểm chứng**; nếu mất context triage thì phải thiết kế cơ chế truy cập evidence hạn chế trong nội bộ, thay vì loại bằng chứng không có phương án thay thế.

## 7. Threat model: rủi ro xuất phát từ đâu?

### 7.1. Các tác nhân và bề mặt

- Nhân viên/vendor support có quyền truy cập nhầm hoặc quá rộng.
- Attacker lấy token Git connector/CI secret/API key.
- Một PR không tin cậy thay scanner configuration hoặc target URL.
- Multi-tenant isolation lỗi ở SaaS hoặc storage bucket.
- Proxy/network egress cho phép gửi source/artifact trái policy.
- Third-party extensions/rules/action dependencies bị compromise.
- DAST crawler/active scan tới host ngoài scope, dùng session nhạy cảm.
- Scanner parser xử lý dữ liệu không tin cậy và bị khai thác.
- Logs, backups hoặc support tickets giữ lại dữ liệu quá hạn.
- Internal administrator tự xem/copy data không cần thiết.

### 7.2. Tối thiểu phải xác định ranh giới tin cậy

```text
Zone A: Source + CI trusted build domain
  repositories, build service accounts, rule configs

Zone B: Isolated scanner execution domain
  short-lived clones, CodeQL DB, Semgrep reports, ZAP traffic

Zone C: Security findings domain
  deduplicated alerts, triage, accepted risk and exceptions

Zone D: External provider domain
  SaaS dashboard, vendor support/subprocessors, telemetry

Zone E: Authorized staging network
  test identities, synthetic data, API/SPA/DB/IdP

Data crossings:
  A → B requires least-privilege and sandboxing.
  B → C requires artifact access/redaction/retention.
  C → D requires explicit outbound + data approval.
  B ↔ E requires authorized target + safe DAST scope.
```

**Quy tắc:** Việc một thành phần **chạy trong VPC** không tự giảm được mọi luồng B→D nếu outbound được mở. Ngược lại, tự host dashboard trên server có quyền đọc Git PAT chung có thể tạo blast radius lớn.

### 7.3. STRIDE ở mức giảng giải

| Threat | Ví dụ | Control cần cân nhắc |
|---|---|---|
| **Spoofing** | Vendor connector giả danh service account | Short-lived scoped identity, key rotation, mTLS/OIDC khi phù hợp |
| **Tampering** | PR sửa scanner policy để disable rule | Protected CI config, code review, policy-as-code |
| **Repudiation** | Không biết ai dismiss critical finding | Immutable/auditable decision history |
| **Information disclosure** | SARIF upload chứa path/snippets/secrets | DLP/redaction, scoped egress, encryption |
| **Denial of service** | DAST fuzz làm cạn tài nguyên staging | Rate/budget/allowlist, sandbox, rollback |
| **Elevation of privilege** | Scanner token có write/admin trên mọi repo | Least privilege, no production credentials |

Đây là threat model khởi đầu, không thay đánh giá bảo mật chi tiết cho một vendor hoặc hệ thống cụ thể.

## 8. Ma trận so sánh mô hình triển khai

| Tiêu chí | Tại chỗ/self-managed | SaaS | Hybrid |
|---|---|---|---|
| **Vị trí thực thi** | Khách hàng kiểm soát | Vendor hoặc cloud runner tùy sản phẩm | Local execution + remote management |
| **Kiểm soát outbound** | Khả năng cao nếu cấu hình egress | Phụ thuộc service/API và contract | Phải kiểm từng outbound payload |
| **Vị trí lưu source/results** | Có thể giữ nội bộ | Theo kiến trúc/regions/vendor | Chia theo loại dữ liệu |
| **Khả năng triển khai nhanh** | Thường cần ops setup | Thường nhanh hơn nếu sẵn integration | Trung bình; cần nối hai môi trường |
| **Độ tùy biến** | Cao nếu tool/license cho phép | Phụ thuộc tenant config/product | Có thể tùy biến runner, ít ở control plane |
| **Engine/rule updates** | Tự quản hoặc cơ chế enterprise | Provider thường quản lý thành phần hosted | Chia trách nhiệm theo từng component |
| **Observability và DR** | Đội nội bộ vận hành | Vendor cung cấp theo SLA | Hai bên phải phối hợp |
| **Data residency** | Kiểm soát hơn nếu toàn bộ storage/backup phù hợp | Phải xác minh vùng và subprocessors | Data plane có thể tách, nhưng logs/metadata vẫn xuất |
| **Vendor dependency** | Có thể giảm SaaS reliance nhưng vẫn có license/update | Phụ thuộc subscription/availability | Vẫn phụ thuộc external control plane |
| **Collaboration & dashboards** | Cần tự xây/triển khai hoặc mua enterprise | Có thể nhiều tính năng sẵn | SaaS UI thường tiện, phải lọc payload |
| **Tổng chi phí** | Infra, patch, staff, availability | License, seats, scan volume, egress | Cả hai nhóm chi phí |
| **Air-gapped suitability** | Có thể nếu engine, rules, licenses được phê duyệt offline | Chỉ khi vendor có giải pháp phù hợp, không suy mặc định | Phụ thuộc mức offline của từng plane |

**Không chấm “SaaS kém bảo mật”, “on-prem luôn rẻ”, “hybrid luôn tối ưu” theo định kiến.** Mức độ phù hợp do hard constraints, dữ liệu thực và năng lực tổ chức quyết định.

### 8.1. Self-hosted cũng có rủi ro riêng

- Local runner thường có quyền Git secrets và mạng staging; scanner/parser xử lý code không tin cậy.
- Egress mở để tải package/rule updates có thể bị lạm dụng.
- Local storage chứa CodeQL DB, SARIF, ZAP history không được xóa đúng hạn.
- Không update engine/rules dẫn đến false negatives/known CVEs.
- Một admin node có thể xem data của mọi team.
- Untrusted PR code execution có thể lợi dụng build/test scripts nếu dùng privileged runner.

Do đó cần network, container, account, patch và audit tương ứng.

### 8.2. SaaS không mặc nhiên gửi “mọi thứ”

Một số SaaS chỉ nhận scan reports, một số clone repository để analyze, một số chạy agents trong customer environment, hoặc kết hợp nhiều cách. Câu hỏi đúng là **“Trong đúng workflow và gói chúng ta định mua, những trường dữ liệu nào được chuyển/lưu/nhìn thấy?”**. Yêu cầu export schema, trace outbound và điều khoản được duyệt.

## 9. So sánh các công cụ SAST/DAST trong bối cảnh triển khai

| Công cụ | Vai trò phù hợp | Dữ liệu cần chú ý | Điều phải xác minh trước khi chọn |
|---|---|---|---|
| **Semgrep** | Pattern/taint-oriented SAST, rule tùy biến tùy engine/plan | File source, rule metadata, findings, snippets | CLI/offline/platform behavior, telemetry, auth, features theo edition, output path |
| **CodeQL** | Semantic/dataflow-oriented SAST, query packs, SARIF reporting | Source snapshot, extracted database, dataflow paths, SARIF | Quyền dùng/license cho repo, build extractor, query pack updates, nơi DB/results được lưu/upload |
| **OWASP ZAP** | DAST HTTP/API/browser-related testing, passive/active, Context/auth | Session cookies, request/response, attack evidence, test PII | Hosted/local topology, scan permissions, add-ons, OAST/callback, safe scope |
| **Nền tảng tổng hợp** | Triage, dedup, severity/risk policy, dashboards | Aggregated findings, owners, exceptions, evidence refs | Data minimization, residency, RBAC, retention, integration access |

**Không đồng nhất một open-source engine với toàn bộ sản phẩm thương mại có cùng thương hiệu.** Capability, license, scanning engines, remote connections, persistence và alert APIs khác nhau theo version và edition.

### 9.1. Semgrep theo thực tế cấu hình

Semgrep có thể được dùng trong các workflow **CLI scan và output JSON/SARIF**; một số cách sử dụng tích hợp platform/dashboards theo cấu hình. Khi đánh giá:

- Mẫu CLI nào chạy rule của tổ chức, và có cần network login hoặc remote registry?
- Rules ở local repo hay rule registry, có process approval/version pin?
- Có tạo kết quả gồm code snippets/metadata nhạy cảm không?
- Output đi tới stdout, CI artifact, dashboard hay cả ba?
- Những tính năng chuyên sâu hơn có phụ thuộc edition/service không?
- Với PR từ fork, scanner có quyền truy cập secret/branch đủ an toàn không?

Không viết “Semgrep luôn không gửi source” hoặc “Semgrep luôn upload toàn bộ source”. Phải kiểm **lệnh, cấu hình, loại engine và traffic thực**.

### 9.2. CodeQL theo thực tế cấu hình

CodeQL CLI thường bao gồm bước tạo **database phân tích** từ source/build và thực thi query, rồi xuất results (có thể SARIF). Khi đánh giá:

- Quyền sử dụng CodeQL với dự án/tổ chức theo license và sản phẩm đang dùng.
- Database tạo ở local runner/cloud runner, có thể chứa derived representations nhạy cảm.
- Build có thực thi scripts không tin cậy, có cần secrets không?
- Query packs/dependencies được tải từ đâu và pin version thế nào?
- SARIF gồm path, message, trace, locations và snippets gì?
- Upload SARIF tới code scanning dashboard hoặc provider có được phê duyệt?
- Retention và xóa database, reports, caches, artifacts sau job.

**Có công cụ CLI không có nghĩa mọi use case thương mại đều được phép miễn phí**; phải kiểm license chính thức phù hợp.

### 9.3. ZAP theo thực tế cấu hình

ZAP chạy tại runner/host có thể truy cập target đã được cấp phép. Rủi ro data egress ít khi chỉ là “source code”; nó còn gồm **live HTTP traffic**, credentials/session và nội dung response.

- Scanner có đọc/upload traffic qua proxy/callback/add-on nào không?
- Log/history có retention gì? Ai xem được?
- Active scan được giới hạn host, method, rate và test identities?
- OAST/Out-of-Band testing dùng callback infrastructure nào?
- Nếu ở mạng kín, ZAP có tiếp cận đúng staging route và auth context không?
- Nếu chạy ở cloud scanner bên ngoài, liệu cần mở private staging vào Internet?
- Có active scanner exclusions cho destructive endpoints/transactions không?

Đối với SSRF/OAST hoặc callbacks, phải xem **domain bên ngoài nhận tương tác gì**, không chỉ outbound từ scanner mà cả outbound từ ứng dụng được test.

## 10. Luồng dữ liệu SAST: bảo vệ mã nguồn trong mọi bước

```mermaid
flowchart TD
    R["Repository"] --> C["Checkout on CI runner"]
    C --> B["Build/extraction\nCodeQL DB"]
    C --> S["Semgrep rules/engine"]
    B --> Q["CodeQL queries/results"]
    S --> F["Findings JSON/SARIF"]
    Q --> F
    F --> L["Local restricted artifacts"]
    F -.->|"approved metadata only"| V["SaaS triage"]
    C -.->|"if SaaS clones repo"| V
    B -.->|"if uploaded as artifact"| V
    V --> T["Ticket / notification"]
```

### 10.1. Các nguy cơ tại checkout/build

- Repo clone chứa commit history và nhánh khác nếu checkout depth/filters không phù hợp.
- `.env`, local config, generated files hoặc build secret có thể bị đưa vào workspace.
- Build script/Gradle/Maven/npm có thể chạy code của PR; trên privileged runner, đó là trust boundary lớn.
- CI runner có thể giữ caches và artifacts sau job ngoài thời gian mong đợi.
- Một Git token có quyền write vào toàn organization không cần thiết cho scan read-only.

**Kiểm soát:** least privilege, ephemeral workspace, trusted branch protection, no secret access cho untrusted PR, dependency pinning, egress rules, artifact cleanup và scan input allowlists.

### 10.2. Source code có thể bị lộ gián tiếp qua findings

Một alert có đường `src/main/java/.../PaymentSecretHandler.java`, snippet của câu SQL, trace source→sink và function names đủ để suy kiến trúc. **“Chỉ gửi SARIF” không đồng nghĩa không xuất mã nguồn hoặc dữ liệu nhạy cảm**. Kiểm các fields thực của producer phiên bản được pin.

### 10.3. “Không lưu repo” cũng chưa đủ

Một dịch vụ có thể chỉ xử lý repo tạm thời nhưng giữ logs/crash traces, tool output, support attachments hoặc backups. Phải hỏi **retention và deletion ở mọi lớp**, không chỉ primary database.

## 11. Luồng dữ liệu DAST: traffic, session và bằng chứng có thể nhạy cảm

Một ZAP session có thể lưu request/response HTTP như:

```http
GET /api/documents/doc-qa-an-427 HTTP/1.1
Host: preview-427.example.test
Authorization: Bearer <redacted-test-token>
Cookie: SESSION=<redacted-cookie>
Accept: application/json
```

Response giả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"doc-qa-an-427","marker":"AN_ONLY_427"}
```

Nếu dùng dữ liệu production thay cho fixture, response có thể mang **PII, nội dung hợp đồng, token cá nhân hoặc thông tin khách hàng**. ZAP History, report HTML/JSON, HAR, screenshots và CI stdout đều có thể ghi lại dữ liệu này. Một DAST SaaS cần được đánh giá nghiêm túc ngay cả khi **không bao giờ thấy mã nguồn**.

### 11.1. Ba đường cần vẽ

```mermaid
flowchart LR
    Z["ZAP scanner\nself-hosted or service"] <-->|"request/response"| A["Approved staging app"]
    A --> DB["Synthetic fixtures\nDB/queue/cache"]
    Z --> H["Session history + alerts"]
    H -.->|"redacted export"| S["Security triage store"]
    Z -.->|"optional OAST callback setup"| O["OAST collaborator"]
    A -.->|"only authorized callback tests"| O
```

**Đặc biệt với OAST:** Một ứng dụng bị kiểm tra SSRF hoặc blind injection có thể gọi DNS/HTTP callback tới **dịch vụ collaborator bên ngoài**. Cần phê duyệt domain, mức dữ liệu callback, TTL/log retention, network egress từ app, và không chạy phép kiểm này với secrets/dữ liệu thật ngoài scope.

### 11.2. Cần hạn chế request và history

- Chỉ target host/port/API origin được phê duyệt; không đi theo redirect tới môi trường khác.
- Nếu dùng API auth, dùng **QA identities giới hạn quyền**, không admin/provisioner credentials.
- Giữ token/session trong secret store; hạn chế log raw Authorization và Set-Cookie.
- Định nghĩa số request, concurrency, thời gian, active scan budget và destructive operations excluded.
- Mask hoặc không ghi response body nhạy cảm vào report. Việc redaction cần **được thử**, không chỉ cấu hình tượng trưng.
- Nếu cần raw evidence để điều tra, lưu vào restricted artifact store với TTL và reviewer access; dashboard SaaS chỉ nhận dữ liệu đã duyệt.
- Không tin mỗi `pluginId` là một finding: cần URL/operation/param/role context nhưng không xuất object ID thật nếu không cần.

### 11.3. Scanner ngoài mạng có thể buộc mở staging

Nếu DAST engine chạy hoàn toàn ở SaaS, muốn scan private staging có thể phải dùng public exposure, tunnel, agent hoặc network peering. Mỗi lựa chọn thay đổi threat model:

| Kết nối | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|
| Mở staging endpoint có kiểm soát | Cấu hình nhanh | Tăng attack surface, phải có allowlist/auth/TLS |
| VPN/private connectivity | Không public trực tiếp | IAM, routing, vendor IP/address management |
| Self-hosted DAST runner trong staging network | Trực tiếp chạm private APIs | Runner/container bị compromise có thể đi ngang mạng |
| Reverse tunnel/agent | Kết nối outbound từ môi trường khách hàng | Agent credentials, traffic metadata, proxy trust |
| Chạy DAST ở isolated ephemeral preview | Giảm rủi ro với hệ thật | Cần fixture, build parity và cleanup |

Không mở production API hoặc dùng account người thật chỉ để tiện tích hợp một dịch vụ ngoài.

## 12. Các yêu cầu bảo vệ mã nguồn bắt buộc

Một bộ yêu cầu kỹ thuật có thể chia thành **control** và **cách xác minh**. Không chỉ ghi “vendor bảo mật tốt”.

| Control | Yêu cầu cần đặt | Evidence để kiểm |
|---|---|---|
| Data flow inventory | Liệt kê full source/snippets/metadata/results/telemetry | Architecture diagram, payload sample, network test |
| Least privilege | Repo integration chỉ truy cập repos/branches cần thiết, quyền read tối thiểu | IAM scopes, app installation grants |
| Encryption in transit | TLS được kiểm chứng trên các luồng liên quan | Client/server configuration, test TLS, trust store |
| Encryption at rest | Storage, backup, object store, logs được mã hóa phù hợp | Vendor/infra assurance, KMS policy |
| Key management | Ai quản lý keys, rotation, backup và access | KMS/key lifecycle docs, audit |
| Identity & RBAC | SSO/MFA/SCIM hoặc tích hợp phù hợp; role tách đội | Role matrix, access tests |
| Multi-tenant isolation | Giới hạn dữ liệu/permissions giữa khách hàng | Vendor assurance, architecture review |
| Secrets scanning | Trước export có phát hiện/token redaction/response masking | Test fixture với marker bí mật giả |
| Retention | TTL source clones, DB, reports, logs, backups, support data | DPA/policy + deletion evidence |
| Deletion | Xóa theo yêu cầu/kết thúc hợp đồng, thời hạn backup | Contract + exit test |
| Incident response | Reporting time, scope, forensics cooperation | Incident SLA, escalation playbook |
| Audit | Ai upload/view/dismiss/share results | Audit export test, tamper controls |
| Network egress | Chỉ các endpoints được duyệt; ngoại lệ có owner | Firewall/proxy logs, deny tests |
| Resilience | SLA/backup/DR và fallback khi vendor fail | Recovery evidence, runbook |
| Data location | Vùng xử lý/lưu/backup/subprocessors | DPA, deployment region, audit |

**Quy trình kiểm chứng có giá trị hơn câu tuyên bố.** Một điều khoản nói “mã hóa dữ liệu” chưa nói ai có thể giải mã, ai xem backups, logging và ticket attachments có bảo vệ tương tự không.

### 12.1. Phân biệt “không training” với “không xử lý/lưu”

Một vendor có thể có chính sách không dùng dữ liệu khách hàng để huấn luyện mô hình, nhưng vẫn cần xử lý dữ liệu để chạy tính năng, lưu log, support, backup và các mục đích khác theo hợp đồng. Hai câu hỏi khác nhau:

1. Dữ liệu **có được dùng cho mục đích khác** ngoài cung cấp dịch vụ không?
2. Dữ liệu **được xử lý/lưu/chuyển tới ai và trong bao lâu**?

Không xem một checkbox “no AI training” là đủ để cấp phép upload mã nguồn nhạy cảm.

### 12.2. Tăng sức mạnh IAM cho scanner integrations

Một Git integration có scope **write/admin trên mọi repository** có thể gây hậu quả lớn nếu token bị lộ. Nên:

- Scope repo/service-specific, read-only trừ tính năng có nhu cầu ghi cụ thể.
- Service accounts tách cho scan và remediation ticket/comment.
- Short-lived credentials và rotation; tránh PAT cá nhân tồn tại vô hạn.
- SSO/MFA và break-glass theo quy định, tránh service account chia sẻ không kiểm soát.
- Logs cho hành động cấp/revoke access và tải/export reports.
- Kiểm việc user bị offboard đã mất quyền xem source/findings.

## 13. Hợp đồng SaaS, pháp lý và trách nhiệm chung

**Không có mẫu quyết định tuân thủ pháp lý áp cho mọi công ty.** Với mã nguồn thuộc khách hàng, dữ liệu cá nhân hoặc ngành chịu điều tiết, cần sự tham gia của security, procurement, legal/privacy và risk owner.

### 13.1. Checklist đánh giá nhà cung cấp

1. **Data Processing Agreement (DPA):** định nghĩa data categories, purpose, processor/subprocessor roles, transfer, retention và deletion.
2. **Source/IP ownership:** vendor có quyền gì đối với source, source snippets và scan output? Có dùng cho mục đích khác, chia sẻ hoặc công khai không?
3. **Regions & cross-border:** source/results/logs/support/backup xử lý ở đâu; nhân viên support có thể truy cập từ vùng nào?
4. **Subprocessors:** cloud host, analytics, ticketing, support và OAST providers; cơ chế thông báo khi danh sách đổi.
5. **Security assurance:** báo cáo đánh giá độc lập như SOC 2/ISO 27001 nếu phù hợp; kiểm phạm vi và thời kỳ được đánh giá, không coi logo là bằng chứng đầy đủ.
6. **Breach notification:** thời điểm, đầu mối, log, phạm vi và hợp tác điều tra.
7. **Data return/deletion:** export format, thời gian xóa active/backup, xóa sau trial/offboarding, hỗ trợ kiểm chứng.
8. **Availability/exit:** SLA, sự cố và khả năng duy trì local scan khi SaaS unavailable.
9. **AI/ML use:** chính sách dữ liệu cho model training, inference, external processors; tách opt-in khỏi default.
10. **Change management:** vendor có thông báo khi data flows/regions/functions mặc định thay đổi không?
11. **Audit support:** có thể cung cấp identity/access/deletion/incident logs phục vụ đánh giá không?
12. **Contract precedence:** marketing website và hành vi thực phải được đối chiếu với điều khoản ràng buộc.

### 13.2. Chứng chỉ giúp gì và không giúp gì?

Một chứng chỉ/báo cáo kiểm toán có thể hỗ trợ hiểu controls của nhà cung cấp, nhưng:

- Có thể chỉ bao phủ **một service/region** chứ không phải mọi thành phần.
- Có thể đã cũ hoặc chứa qualified exceptions.
- Không thay data-flow map của workflow cụ thể.
- Không chứng minh sản phẩm phù hợp mọi điều khoản riêng của hợp đồng khách hàng.
- Không bảo đảm việc cấu hình sai của người dùng (ví dụ cho public access report) được ngăn.

### 13.3. Data residency không chỉ là địa chỉ database chính

Cần hỏi riêng nơi lưu:

```text
Source upload or clone
  → temporary workspaces
  → scanner intermediate models
  → primary findings database
  → object storage / report artifacts
  → application/HTTP logs
  → backups and disaster recovery replicas
  → vendor support tooling
  → telemetry/analytics providers
```

Nếu chính sách cấm một số dữ liệu rời một khu vực, **từng nhánh** phải được đánh giá. Chọn region trên giao diện không tự chứng minh support/backups cũng cùng region.

## 14. CI/CD security: scanner thường có quyền cao hơn người dùng bình thường

Một pipeline có thể checkout mọi source, đọc build metadata, gọi staging API và upload reports. Đây là một **điểm tập trung quyền** cần bảo vệ.

### 14.1. Untrusted PR threat model

Một pull request từ fork hoặc branch chưa tin cậy có thể thay:

- Build scripts như Maven/Gradle/npm và scanner invocation.
- Scan config/exclusions để tắt rules.
- Package postinstall hooks, custom query/rule scripts.
- Destination của upload/telemetry.
- DAST target URL, callback domain hoặc script chạy cùng CI secrets.

**Không chạy code PR không tin cậy trong privileged runner có Git write token, cloud credentials hoặc staging admin token**. Tách trusted policy/job definition khỏi untrusted source, dùng permission tối thiểu và review policy changes.

### 14.2. Runner self-hosted cũng phải được sandbox

Khuyến nghị thiết kế:

- Ephemeral runner/container/VM cho mỗi job khi khả thi; tránh persistent workspace chứa repo của team khác.
- Không mount Docker socket/host filesystem/cloud metadata endpoint trừ khi cần và được bảo vệ.
- Network segmentation giữa scanner, database production, registry và secrets service.
- Dedicated service identity per repository/environment; không dùng credentials toàn organization.
- CI artifacts encrypted/restricted và tự xóa theo TTL; không đưa raw CodeQL DB/ZAP History lên public build artifact.
- Pin tool versions, queries/rules/actions theo checksum/signature/approved source; cập nhật qua review.
- Giới hạn CPU/memory/timeouts để scan không chiếm dụng cluster hoặc gây DoS.

### 14.3. Local analyzer vẫn có thể chạy mã

Một số workflows cần compile/build; compiler plugins, annotation processors, package scripts, custom rule/query hoặc build tools có thể **thực thi mã từ repository**. Đừng mặc định SAST “đọc tĩnh” đồng nghĩa runner không bao giờ chạy code. Thiết kế sandbox theo điều kiện extractor/build thực.

### 14.4. Tách scan credentials với remediation credentials

Một job Semgrep/CodeQL read-only không cần token có quyền push code. Một job ZAP cần tài khoản viewer/role fixtures, **không** cần credential của provisioner hoặc production admin. Một dashboard SaaS có thể cần Git integration để tạo PR comments; cân nhắc tách quyền **read scan** và **write comment**.

## 15. Network egress policy: chứng minh dữ liệu không đi ra ngoài

Nếu hard constraint là **“không xuất mã nguồn hoặc derived findings ra ngoài”**, chính sách phải bao gồm **cả mạng và ứng dụng**.

### 15.1. Các lớp kiểm

- **DNS allowlist:** chỉ các host cần thiết và có owner.
- **Outbound firewall/proxy:** whitelist API/update destinations; block direct egress, không chỉ proxy env.
- **TLS verification:** không disable cert checks; kiểm proxy trust theo chính sách.
- **Credentials isolation:** không cho PR script thay proxy credentials hoặc chọc vào cloud metadata.
- **Artifact upload restrictions:** CI chỉ upload reports được phê duyệt vào đúng storage.
- **Process logs:** theo dõi outbound endpoints, kích thước payload và thời điểm; không log body chứa source.
- **Version regression:** sau scanner upgrade, xác minh destination/data schema không thay trái policy.
- **Offline rules/queries:** mirror approved packs và xác minh checksum/license nếu môi trường cần air-gapped.

### 15.2. “Block Internet” đôi khi làm mất năng lực phát hiện

CodeQL query packs, Semgrep rules, scanner versions, ZAP add-ons, vulnerability intelligence hoặc OAST infrastructure có thể cần cập nhật qua mạng theo cấu hình. Nếu cắt toàn bộ egress:

- Có cơ chế mirror/import cập nhật được phê duyệt không?
- Ai chịu trách nhiệm patch và freshness của rule set?
- Làm sao kiểm signature/checksum và nguồn tải?
- Có test nào phụ thuộc OAST collaborator bị vô hiệu?
- Có cần certificate/OCSP/IdP resolution ở môi trường riêng không?
- Lịch kiểm capability/coverage khi offline là gì?

**Không hứa “air gap vẫn có đủ mọi tính năng như SaaS online”**. Phải ghi giới hạn và bổ sung kiểm thử khác nếu chức năng không chạy được.

### 15.3. Cách thử outbound có kiểm soát

Trong PoC dùng **repo và fixture giả**:

1. Pin tool image/version, chỉ chạy trong network sandbox được phép.
2. Thiết lập proxy/egress logs theo chính sách.
3. Chạy test scan điển hình và chụp danh sách domain/IP/destination, request types và volume.
4. So với architecture/data-flow do vendor cung cấp.
5. Dùng **marker không nhạy cảm** trong source/report để phát hiện payload bất ngờ ở các kênh được phép kiểm.
6. Không ghi lại raw TLS plaintext của mã nguồn proprietary ở hệ không được cấp quyền.
7. Lập whitelist rõ “được/không được”, đưa vào CI/network policy.
8. Lặp lại khi update engine/plugin, thêm integration hoặc đổi SaaS plan.

Kiểm log **không chứng minh tuyệt đối** không có luồng qua mọi kênh; kết hợp review cấu hình, IAM, hợp đồng và runtime monitoring.

## 16. Retention, redaction và xóa dữ liệu sau scan

### 16.1. Lưu bao lâu là đủ?

Một chương trình có thể tách:

| Loại | Chính sách ví dụ (không phải chuẩn bắt buộc) | Mục tiêu |
|---|---|---|
| Checkout workspace | Xóa khi job kết thúc | Tránh source tồn ở runner |
| CodeQL database/analysis cache | TTL theo nhu cầu debug/incremental scan | Hạn chế derived code |
| Raw Semgrep/CodeQL SARIF | Chỉ người triage cần, có retention | Giữ evidence rồi xóa |
| ZAP full HTTP history | TTL ngắn, restricted access, redact | Chứa cookies/response private |
| Redacted findings/triage | Retention theo policy audit/SLA | Theo dõi vấn đề xuyên runs |
| Aggregate metrics | Có thể giữ lâu hơn nếu không chứa sensitive fields | Báo cáo xu hướng |
| Backup/support attachments | Thời hạn riêng phải được xác minh | Tránh residual data sau deletion |

**Không giả định các TTL ví dụ là đủ cho pháp lý.** Dựa vào yêu cầu audit, hợp đồng và classification; có thể một số logs cần giữ lâu hơn theo quy định trong khi source/raw traffic phải xóa sớm.

### 16.2. Redaction phải dựa dữ liệu thật

Một pipeline chỉ thay chuỗi `Authorization` trong JSON có thể bỏ sót:

- JWT trong cookie/query/body.
- URL-encoded token, base64 data hoặc custom headers.
- PII trong response JSON/HTML/screenshot.
- Snippets chứa secret/hardcoded credential.
- Filenames/paths chứa tên khách hàng.
- Stack trace chứa payload.
- OAST callback URLs tương quan với test instance.

Cần test redaction bằng markers giả và parse formats thật. Nếu redaction làm mất bằng chứng cần cho triage, lưu raw evidence trong **restricted internal store** và upload pointer/summary ra ngoài theo approval.

### 16.3. Xóa và offboarding

Khi trial hết hoặc chuyển vendor:

1. Thu hồi Git App installations, OAuth grants, PAT/API keys, webhooks và scanner agents.
2. Export findings/rule/triage/ownership lịch sử ở format sử dụng được.
3. Xóa active source/results theo contractual process.
4. Có lịch xóa backups/logs/support copies, nhận bằng chứng xác minh nếu có.
5. Xóa CI workflows/upload tokens còn trỏ vendor cũ.
6. Kiểm webhooks/notifications và ticketing integrations.
7. Test rằng user đã offboard không còn đọc được historical findings.
8. Lưu audit record về thời điểm, owner và kết quả.

**Không chỉ nhấn “Delete account” rồi coi source đã biến mất khỏi mọi hệ**.

## 17. So sánh năng lực vận hành và tổng chi phí sở hữu (*TCO*)

### 17.1. Nhìn rộng hơn giá license

TCO có thể mô hình:

```text
TCO = license/subscription
    + compute/storage/network
    + build and scan runtime
    + operational staff/patching
    + rule/query maintenance
    + onboarding and training
    + incident and compliance review
    + integration/migration costs
    + downtime/recovery risks
```

Với self-managed, chi phí license có thể thấp nhưng **chi phí hệ thống và con người cao**. Với SaaS, chi phí cơ sở hạ tầng ít hơn nhưng có thể có phí seats, repos, scan volume, storage, overages và vendor/region restrictions. Hybrid phải trả cho **cả local ops và cloud management**.

### 17.2. Cân nhắc chi phí biến thiên theo quy mô

| Workload | Điều cần đo |
|---|---|
| 10 Java repositories nhỏ | Setup/onboarding, scans per PR, triage coordination |
| Monorepo Java/JS lớn | CodeQL DB build time, memory, incremental scan support |
| Hàng trăm repositories | Inventory/policy centralization, user/permission lifecycle |
| SPA lớn có auth | ZAP crawl/browser readiness, session maintenance |
| API có nhiều roles/tenants | Number of authenticated scenarios/fixture management |
| Ephemeral previews | Provision/deploy/cleanup cost, scan concurrency |
| Air-gapped product | Rule pack updates, manual patch process, staff availability |
| Distributed organization | Report access, SSO, evidence data boundaries |

Đừng lấy một PoC trên “hello world” để suy throughput cho monorepo thực hoặc số request ZAP trên API phức tạp.

### 17.3. Các năng lực đội cần có

Self-hosted yêu cầu vận hành scanner infrastructure, monitoring, upgrades, storage, database backup, rule curation và incident response. SaaS vẫn cần AppSec triage, policy, repository connector management, IAM, DLP và vendor governance. **Mua SaaS không thay thế công việc đọc/xác minh finding và sửa code.**

## 18. Ba kiến trúc tham khảo

### 18.1. Kiến trúc A — Self-managed và kết quả giữ nội bộ

```mermaid
flowchart LR
    G["Private Git"] --> R["Ephemeral isolated CI runner"]
    R --> C["Semgrep + CodeQL CLI"]
    C --> S["Restricted SARIF/JSON store"]
    S --> D["Internal triage dashboard"]
    R --> Z["ZAP runner"]
    Z <-->|"approved requests"| T["Sandbox staging with fake data"]
    Z --> S
    P["Approved offline/mirrored rules"] --> C
```

Ưu điểm: có thể hạn chế source/findings rời khỏi phạm vi tổ chức, kiểm egress chặt. Nhược điểm: tự quản rules, license/update, dashboard, storage và scanners. **Cần kiểm** rằng Git host, CI, artifact store và update feed thực cũng nằm trong phạm vi dữ liệu được phép; sơ đồ là mục tiêu kiến trúc, không bảo chứng.

### 18.2. Kiến trúc B — SaaS scanner hoặc SaaS triage

```mermaid
flowchart LR
    G["Approved repository"] --> V["SaaS engine or orchestrator"]
    V --> D["SaaS dashboard"]
    V --> T["Ticketing/CI status"]
    S["Staging target"] <-->|"authorized traffic only"| V
```

Phù hợp **khi** source/traffic/result transfers được phê duyệt, vendor assurance và data processing đáp ứng hard constraints. Nếu staging private, cần connectivity strategy; không mở Internet tùy tiện. Không đưa real customer data vào môi trường thử nghiệm.

### 18.3. Kiến trúc C — Hybrid local scan + SaaS management

```mermaid
flowchart LR
    G["Private repository"] --> R["Customer runner"]
    R --> S["Local Semgrep/CodeQL"]
    R --> Z["Local ZAP"]
    Z --> T["Private staging"]
    S --> L["Local raw findings"]
    Z --> L
    L --> F["Policy redaction/allowlist"]
    F -.->|"approved summary only"| V["SaaS triage/control plane"]
    V --> I["Owner, ticket and status"]
```

**Cấu hình phải được kiểm thực tế**: một số sản phẩm cần dữ liệu chi tiết để thực hiện dedup/triage, có thể không hỗ trợ redacted summary tự do. Khi đó không được quảng bá “hybrid không gửi source”; phải điều chỉnh thiết kế/chọn sản phẩm khác/duy trì dashboard nội bộ.

### 18.4. Không nhầm self-managed và air-gapped

Self-managed runner trong một cloud VPC có thể truy cập Git SaaS, object storage SaaS và vendor telemetry. Để gọi air-gapped cần **định nghĩa đường nối** (offline updates, network isolation, identity, data transfer, logs) và kiểm định theo policy, không chỉ không dùng SaaS dashboard.

## 19. Quy trình ra quyết định: điều kiện bắt buộc trước, chấm điểm sau

Một lỗi quản trị thường gặp là chọn công cụ có điểm tổng cao nhất **ngay cả khi** workflow của nó đòi upload mã nguồn bị hợp đồng cấm chia sẻ. Điểm về tốc độ hoặc giao diện tốt không thể bù được yêu cầu pháp lý, bảo vệ sở hữu trí tuệ hoặc network egress bắt buộc.

### 19.1. Bước 1 — Ghi rõ workload và phân loại dữ liệu

```yaml
decisionContext:
  application: payment-api
  owner: team-payments
  classification: RESTRICTED
  languages: [Java, JavaScript]
  repository: approved-private-git
  environments: [isolated-staging]
  desiredChecks:
    - sast-on-pull-requests
    - dast-on-release-candidates
    - authenticated-authorization-regression
  nonNegotiable:
    - no-unapproved-full-source-upload
    - no-production-credentials-in-scanners
    - restricted-raw-findings-stay-in-approved-store
    - DAST-targets-and-callbacks-must-be-allowlisted
    - enforce-retention-and-audit
```

Các trường trên **chỉ là ví dụ nội bộ giả định**. Classification, nghĩa vụ khách hàng, thời gian lưu trữ và danh sách dịch vụ phải được chủ sở hữu dữ liệu, security/compliance và bộ phận có thẩm quyền xác nhận.

### 19.2. Bước 2 — Thiết lập hard gates

| Mã | Câu hỏi phải có đáp án | Khi không đạt |
|---|---|---|
| `G1—DATA_FLOW` | Source, snippets, derived DB, traffic, logs đi đâu? | Không cấp kết nối trước khi làm rõ |
| `G2—IP` | Quyền sử dụng và bảo vệ mã nguồn trong hợp đồng có phù hợp? | Dừng/đàm phán hoặc đổi kiến trúc |
| `G3—LEGAL` | Data residency, privacy và nghĩa vụ khách hàng có được đáp ứng? | Không gửi dữ liệu thật để làm PoC |
| `G4—IDENTITY` | Git/CI/scanner tokens có least privilege và revocation? | Không tích hợp repository |
| `G5—EGRESS` | Outbound và artifact destinations có allowlist? | Chặn export hoặc thiết kế lại |
| `G6—DAST` | Target, test identities, destructive exclusions được phép? | Không active scan |
| `G7—AUDIT` | Có retention, deletion, export, audit và incident response? | Không đưa findings nhạy cảm lên dịch vụ |
| `G8—LICENSE` | Quyền sử dụng engine/rules/queries đúng use case? | Không chạy ngoài phạm vi giấy phép |
| `G9—COVERAGE` | Có đáp ứng minimum SAST/DAST checks, hoặc biết cách bù? | Không khẳng định coverage hoàn chỉnh |

**Hard gate là điều kiện loại trừ**, không phải một tiêu chí mềm cộng vào tổng điểm. Nếu có ngoại lệ hợp lệ, phải có owner, approver đúng thẩm quyền, giới hạn phạm vi/thời gian và kiểm soát bù đắp, chứ không tự sửa cờ `approved: true` trong cấu hình.

### 19.3. Bước 3 — Ma trận điểm có trọng số

Dưới đây là **bài tính minh họa**, tuyệt đối không phải xếp hạng khách quan hay đánh giá một sản phẩm cụ thể. Chấm từ 1 (ít phù hợp) đến 5 (rất phù hợp), tổng trọng số bằng 100.

| Tiêu chí | Trọng số | Self-managed | SaaS | Hybrid |
|---|---:|---:|---:|---:|
| Kiểm soát source egress | 25 | 5 | 2 | 4 |
| Data locality và isolation | 20 | 5 | 2 | 4 |
| Tốc độ tích hợp CI/CD | 15 | 3 | 5 | 4 |
| Detection phù hợp workload | 15 | 4 | 4 | 4 |
| Năng lực vận hành hiện có | 15 | 2 | 5 | 3 |
| Tổng chi phí ước tính | 10 | 2 | 4 | 3 |
| **Tổng điểm có trọng số / 500** | **100** | **380** | **340** | **375** |
| **Quy đổi về / 100** | | **76** | **68** | **75** |

```text
score(option) = SUM(weight[i] * rating[option,i]) / 5

Self-managed = (125+100+45+60+30+20)/5 = 76
SaaS         = ( 50+ 40+75+60+75+40)/5 = 68
Hybrid       = (100+ 80+60+60+45+30)/5 = 75
```

Chỉ chấm điểm những phương án **vượt qua hard gates**. Tổ chức khác có thể cho SaaS điểm cao hơn khi repo public và đội thiếu năng lực vận hành; hoặc self-managed có điểm thấp hơn khi việc cập nhật rule packs liên tục không khả thi.

### 19.4. Bước 4 — Ghi assumptions và độ tin cậy

Điểm “5/5 về bảo vệ source” cần dẫn tới network trace, hợp đồng, architecture và sample report. Nếu chưa kiểm tra liệu CodeQL DB hoặc Semgrep snippets có bị upload, ghi `UNKNOWN` thay vì tự suy điểm. Một review đáng tin chỉ dùng điểm đã có **nguồn evidence**.

## 20. Proof of Concept: đo cả bảo mật và luồng dữ liệu

PoC chọn công cụ phải có ít nhất hai trục: **khả năng phát hiện đúng lỗ hổng** và **bảo vệ dữ liệu/vận hành được workflow**. Đếm alert không đủ: nhiều alert có thể gồm trùng lặp hoặc false positives.

### 20.1. Corpus kiểm thử được gắn nhãn

Dùng repository và application fixture **giả, được cấp phép**, có các ca an toàn/không an toàn để kiểm khả năng phân biệt:

| Fixture | Mục tiêu | Bằng chứng mong đợi |
|---|---|---|
| `SAST-01` | Java request input nối vào SQL string tới JDBC sink | Unsafe path được phát hiện nếu ruleset hỗ trợ |
| `SAST-02` | Cùng API dùng parameter binding | Không gắn nhãn sai sink đã an toàn |
| `SAST-03` | DOM input đi tới `innerHTML` | Detect nếu engine/ruleset có coverage |
| `SAST-04` | DOM input dùng `textContent` | Không báo sai đường hiển thị text |
| `SAST-05` | Spring Security config fixture không đúng | Có detection hoặc ghi capability gap |
| `SAST-06` | Source line đổi nhưng risk path giữ nguyên | Finding identity không trùng giả |
| `DAST-01` | Response trong lab thiếu một security header đã định | Evidence gắn đúng route/method |
| `DAST-02` | User A đăng nhập và đọc object A | Positive auth control PASS |
| `DAST-03` | A thử đọc private object B cùng role/tenant | Authorization assertion theo policy |
| `DAST-04` | Session hết hạn giữa scan | Scanner phát hiện `AUTH_NOT_VERIFIED` |
| `DAST-05` | Destructive endpoint excluded khỏi generic active scan | Không tạo side effect |
| `OPS-01` | Dummy secret marker nằm trong repo fixture | Không lọt kênh export bị cấm |
| `OPS-02` | Rerun/import cùng report | Không nhân đôi logical finding |
| `OPS-03` | Rule pack update/offline mirror | Có kiểm tính toàn vẹn và khả năng phát hiện |

**Không tạo test dễ bị khai thác trên dịch vụ công khai.** Fixture có lỗ hổng giả phải giới hạn trong lab, có dữ liệu nhân tạo và network sandbox.

### 20.2. Đo chất lượng phát hiện

Khi corpus đã có ground truth được reviewer xác nhận:

- **True positive (TP):** báo đúng đường rủi ro.
- **False positive (FP):** báo mà kiểm chứng cho thấy đường đã xét không gây vi phạm.
- **False negative (FN):** lỗi hiện diện và nằm trong scope có thể kiểm nhưng tool bỏ sót.
- **Duplicate:** nhiều observations cùng logical finding cần dedup.
- **Inconclusive/coverage gap:** không chạy/không tới route/rule chưa hỗ trợ, không được tính là “không có lỗi”.

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)

Chỉ dùng khi mẫu ground truth, rulesets và phạm vi so sánh tương đương;
không chia khi mẫu số bằng 0, phải ghi N/A.
```

Với BOLA, ZAP generic scan không biết đầy đủ business policy. Có thể kết hợp **ZAP authenticated scanning với API authorization regression tests**, và ghi chính xác công cụ nào chứng minh điều gì. Không bắt một công cụ vượt ngoài khả năng tuyên bố rồi so điểm thiếu công bằng.

### 20.3. Đo dữ liệu ra ngoài và vận hành

- Repo/commit/ruleset/engine version và loại scan được pin.
- Domains, destinations, volumes, outbound protocols và thời điểm phát request.
- Payload schema thật: source, snippets, paths, CodeQL DB, ZAP history, tokens có nằm trong reports?
- Scan wall time (p50/p95), CPU/RAM, CodeQL database size, cache, queuing.
- Semgrep file/rule coverage, skipped paths và parse errors.
- ZAP thực đã chạm route/operation/role/tenant nào, có side effects không?
- Số TP/FP/FN, false-positive triage time và duplicate ratio.
- Tích hợp CI, issue identity, historical trends, export/delete và audit log quality.
- Chi phí license, nhân sự, network/storage, support và incident response.
- Khi SaaS unavailable hoặc offline, pipeline trả `SCAN_FAILED` hay có fallback đúng phạm vi?

### 20.4. Lặp lại PoC

Chạy cùng corpus, same commit, ruleset có version, test identities và fixture version. Lặp một lần sau scanner upgrade để thấy data schema, fingerprints và destinations có thay đổi. Không dùng một slide demo khác cấu hình rồi kết luận bên nào tốt hơn.

### 20.5. Mẫu record PoC (dữ liệu giả)

```yaml
poc:
  id: POC-SEC-TOOLS-427
  environment: isolated-lab
  repository: synthetic-security-fixture
  toolVersions: pinned-and-recorded
  dataClass: synthetic-only
  reviewers: [appsec, platform, privacy]
  checks:
    targetAndPermissionsApproved: true
    dataEgressTraced: true
    sourceExportCompliant: true
    scanCoverageObserved: true
    deletionTestDocumented: true
  observations:
    knownVulnerableCases: 6
    testedVulnerableCases: 6
    expectedSafeControls: 5
    unapprovedOutboundDestinations: 0
  decision: EVIDENCE_REVIEW_PENDING
```

Đây là số giả minh họa schema, **không phải kết quả đo một nhà cung cấp**.

## 21. Kịch bản lựa chọn theo ràng buộc cụ thể

### 21.1. Nhóm phát triển dự án mã nguồn mở

Repository được công khai hợp lệ; nhóm ít nhân lực ops, cần feedback nhanh trên PR. **SaaS hoặc CI-hosted scanners** có thể phù hợp nếu licence/Git scopes, contributor metadata, retention và data handling được phê duyệt. DAST vẫn cần staging giả, không được trỏ ZAP đến site không thuộc quyền kiểm thử.

**Repo public không có nghĩa** Git tokens, pipeline logs, private issues hoặc staging data đều được công khai.

### 21.2. Dịch vụ tài chính với proprietary code

Chính sách hạn chế full code và dataflow traces rời network; staging private. **Self-managed SAST/DAST** có thể đáp ứng tốt nếu egress, updates, CodeQL database retention, runner sandbox và Git access được kiểm. Hybrid chỉ phù hợp nếu vendor **thật sự hỗ trợ** không gửi dữ liệu bị cấm và điều đó đã được xác minh.

Cài engine nội bộ nhưng cấp cho runner Git PAT có quyền ghi toàn tổ chức hoặc Internet egress mở vẫn là rủi ro lớn.

### 21.3. Monorepo đa ngôn ngữ có hàng trăm owners

Cần policy, ownership, dedup và dashboards tập trung. **Hybrid** có thể cân bằng local execution và SaaS triage, nhưng phải đo data minimization, issue identity, Semgrep/CodeQL rule coverage, SCM access, SSO/RBAC và hỗ trợ SARIF. Self-hosted dashboard cũng là ứng viên nếu năng lực ops đủ.

### 21.4. API private nhiều tenants và roles

DAST SaaS bên ngoài khó chạm private staging. **ZAP runner trong private network** và targeted API tests thường giúp kiểm role/tenant BOLA tốt hơn. Nếu dùng vendor agent/tunnel, review credentials, routes và logs. Không biến việc mở staging ra public thành tác dụng phụ vô tình.

### 21.5. Air-gapped hoặc network hạn chế nghiêm ngặt

Cần kiểm engine/rule/query pack và license hoạt động offline, mirror có checksum, lịch cập nhật và self-managed triage. Nếu thiếu OAST/online features, phải ghi **capability gaps** và chọn test khác thay vì báo full coverage.

### 21.6. Ít nhân sự nhưng source cực kỳ nhạy cảm

Không mặc định “SaaS bằng mọi giá” hoặc “tự host tất cả”. Có thể chia theo repo classification, bắt đầu với CLI + local results, hoặc chọn private-runner SaaS chỉ khi outbound payload/retention thực sự phù hợp. Công việc triage, fix verification và governance vẫn cần con người chịu trách nhiệm trong cả hai mô hình.

## 22. Policy-as-code cho quyền xuất báo cáo

Một tổ chức có thể triển khai rule rằng **raw artifacts có classification cao hơn không được upload đến SaaS destination không được phép**, trong khi summary đã duyệt có thể được gửi.

```yaml
scannerDataPolicy:
  schemaVersion: data-governance/v1

  repositories:
    - id: repo-public-example
      classification: PUBLIC
    - id: repo-payment-core
      classification: RESTRICTED

  destinations:
    - id: internal-results
      allowedClassifications: [PUBLIC, INTERNAL, RESTRICTED]
      encryptionRequired: true
      auditRequired: true
    - id: approved-saas
      allowedClassifications: [PUBLIC, INTERNAL]
      allowFullSource: false
      allowFullHttpHistory: false
      allowedPayloads:
        - redacted-finding-summary

  defaultDeny:
    unclassifiedData: true
    unauthorizedOutbound: true
    unapprovedDestinations: true

  controls:
    requireTrustedDataClassification: true
    requireVendorApproval: true
    requireRedactionTest: true
    requireRetentionAndDeletionPolicy: true
    requireAuditedDecision: true
```

**Đây không phải cấu hình có thể nạp trực tiếp cho Semgrep/CodeQL/ZAP**; nó là schema minh họa. Cần policy engine và nguồn classification **đáng tin**, không cho PR author sửa `classification: PUBLIC` hoặc `approvedDestination` để bypass.

### 22.1. Logic quyết định

```text
allowExport(repo, artifact, destination, scanRun) =
    classificationFromTrustedInventory
    AND artifactContentClass <= approvedDestinationClass
    AND destinationVendorApprovalValid
    AND payloadTypeExplicitlyAllowed
    AND redactionTestsPassed
    AND scopedIdentityAndEncryptionValid
    AND egressPolicyPermitsDestination
    AND retentionAndDeletionDefined
    AND auditEventRecorded
otherwise DENY
```

Không được **báo scan PASS** nếu export bị chặn rồi pipeline không còn report và không có local gate. Cần giữ evidence restricted tại chỗ và đánh trạng thái đúng.

## 23. CI/CD tích hợp bảo mật dữ liệu từ đầu đến cuối

```mermaid
flowchart TD
    A["PR / release"] --> B["Verify repo class + branch trust"]
    B --> C["Choose approved scanner topology"]
    C --> D["Isolated checkout with scoped token"]
    D --> E["Semgrep + CodeQL\nsource/rules coverage"]
    E --> F["Raw findings in restricted store"]
    F --> G["Redact/validate export payload"]
    G --> H{"Destination approved?"}
    H -->|"Yes"| I["Upload allowed summary only"]
    H -->|"No"| J["Keep local evidence,\nblock outbound"]
    C --> K["Deploy authorized staging\nsynthetic fixtures"]
    K --> L["Verify auth + run safe ZAP"]
    L --> M["DAST evidence and coverage"]
    M --> F
    I --> N["Triage + risk gates"]
    J --> N
    N --> O["Audit + cleanup"]
```

### 23.1. Tách quyền và trust level

- **Checkout token:** read-only, repo-specific.
- **Scan runner identity:** sandboxed, không có cloud production secrets.
- **DAST principal:** QA test accounts theo role, không dùng admin/provisioner token.
- **Report uploader:** chỉ có write quyền tới destination được phê duyệt, không phải Git admin.
- **Triage user:** RBAC theo team/asset; ghi audit khi dismiss/accept.
- **Approver:** quyền chấp thuận ngoại lệ theo policy, tách requester khi cần.

### 23.2. Nguồn cấu hình phải có integrity

Nếu untrusted PR có thể thay `scan-config.yml`/action scripts để tắt rule hoặc gửi report tới host khác, người tấn công có thể làm “pass” hoặc lấy source. Đặt các controls ở workflow được bảo vệ, pin third-party actions/images, review config changes và kiểm security policy độc lập với PR code.

### 23.3. Upload artifacts là một hình thức chuyển dữ liệu

Một SAST scan chạy hoàn toàn trên self-hosted runner vẫn có thể làm source rời mạng nếu job `upload-artifact` gửi toàn bộ workspace, CodeQL DB hoặc raw SARIF lên cloud storage không được phê duyệt. Thực hiện **explicit file allowlist**, redaction tests, access control và TTL, không dùng wildcard `**/*`.

### 23.4. Khi scanner/triage service unavailable

Phân biệt:

```text
SCAN_COMPLETE + COVERAGE_COMPLETE + NO_BLOCKING_RISK
  → PASS within declared scope

SCAN_COMPLETE + VALID_RISK_EXCEPTIONS
  → PASS_WITH_APPROVED_EXCEPTIONS (risk still exists)

SCAN_FAILED / QUERY_DISABLED / SOURCE_NOT_SCANNED
  → INCONCLUSIVE_COVERAGE / SCAN_FAILED

DAST_CANNOT_AUTHENTICATE / TARGET_UNREACHABLE
  → AUTH_NOT_VERIFIED / NOT_RUN, not PASS

REPORT_UPLOAD_FAILED
  → LOCAL_RESULT_AVAILABLE if verified, but
    remote dashboard missing != fixed
```

Một vấn đề có thể đã được sửa nhưng scanner cũ vẫn báo false positive; ngược lại, scanner mất source scope có thể trả 0 alerts khi lỗ hổng vẫn tồn tại. Quality gate cần **coverage metadata và evidence**, không chỉ số cảnh báo dashboard.

## 24. Chất lượng findings và vòng đời xử lý sau lựa chọn

Tool selection không dừng ở engine và hợp đồng. Phải đánh giá liệu công cụ giúp đội **đọc, xác minh, xử lý sai và sửa** dễ đến đâu.

| Năng lực | Câu hỏi kiểm |
|---|---|
| Source-to-sink / taint trace | Semgrep/CodeQL report có đủ đường phát hiện và callsite để review? |
| DAST reproducibility | ZAP report có route/method/parameter/role/fixture và evidence đã redact? |
| False-positive triage | Có reason, reviewer, date và narrow scope, không chỉ “Ignore”? |
| Accepted risk | Có owner, residual risk, approval, expiry và review? |
| Dedup | File line move có làm findings nhân đôi hoặc báo fixed nhầm? |
| Workflow | PR comments, ticket routing, SLA và security gate có trách nhiệm? |
| Coverage visibility | Có report file/rule/parser errors và DAST route/auth coverage? |
| Data minimization | Có thể giữ raw evidence nội bộ, chỉ xuất summary theo policy? |
| Exportability | JSON/SARIF/API và lịch sử có đủ để đổi vendor? |
| Regression | Có cách reopen issue và gỡ suppression sau FIX_VERIFIED? |

**Đừng chọn công cụ chỉ vì dashboard đẹp.** Một report thiếu build/identity/trace có thể khiến đội xử lý sai, gây false positives kéo dài hoặc đóng nhầm lỗ hổng thật.

## 25. Ghi quyết định có thể kiểm toán

```yaml
toolSelectionDecision:
  id: DEC-2027-TOOLS-427
  state: POC_APPROVAL_ONLY
  requestedBy: appsec-engineer
  decisionOwner: appsec-lead
  businessRiskOwner: payments-owner

  scope:
    repositories: [repo-payment-core]
    classification: RESTRICTED
    environments: [isolated-staging]

  approvedArchitecture:
    sastExecution: customer-controlled-runner
    dastExecution: private-staging-runner
    rawFindingsStorage: restricted-internal
    externalDashboard: no-source-or-full-http-history

  requiredControls:
    - scoped-repo-read-identity
    - outbound-allowlist
    - encrypted-short-lived-artifacts
    - approved-rule-update-mirror
    - verified-zap-auth-scope
    - redacted-export-policy

  evidenceRefs:
    - ARCH-REVIEW-427
    - EGRESS-POC-427
    - RETENTION-REVIEW-427
    - DETECTION-POC-427

  openQuestions:
    - confirm-offline-query-pack-license-and-updates

  reassessmentTriggers:
    - vendor-data-flow-changed
    - repo-classification-changed
    - new-production-dast-scope
```

**Mẫu giả định này không phải phê duyệt thật.** Đánh `POC_APPROVAL_ONLY` không cho phép upload source production hay quét ngoài sandbox. Phải xác minh decision/approval từ workflow có phân quyền chứ không tin text tự ghi trong YAML.

### 25.1. Khi nào phải đánh giá lại lựa chọn?

- Repository chuyển từ INTERNAL sang RESTRICTED hoặc bắt đầu chứa dữ liệu mới.
- Vendor thay regions, subprocessors, features mặc định hoặc terms.
- Engine upgrade thay outbound endpoints, telemetry hoặc report payload.
- CI chuyển sang cloud runners khác vùng/lưu logs ở nơi mới.
- DAST cần mở additional routes hoặc production scope.
- License/cost, service availability hoặc vulnerability coverage thay đổi.
- Có incident lộ connector token hoặc third-party supply chain alert.
- Tổ chức chuyển nhà cung cấp, tích hợp M&A hoặc thay data owner.
- Auditors yêu cầu chứng cứ xóa backups/support data mà hiện chưa cung cấp.

## 26. Những sai lầm hay gặp khi chọn mô hình triển khai

### 26.1. “CLI chạy tại chỗ nên chắc chắn zero egress”

**Sai:** CLI có thể tải rules, kiểm license, gửi telemetry hoặc upload report theo cấu hình. **Sửa:** kiểm flags, vendor terms, network trace và sample data thực của tool/version được chọn.

### 26.2. “SARIF chỉ là findings, không phải dữ liệu nhạy cảm”

**Sai:** SARIF có thể chứa paths, snippets, dataflow traces, messages. **Sửa:** classification, payload parse/redact và access controls.

### 26.3. “CodeQL database được nén nên upload an toàn”

**Sai:** Database chứa derived code representations. **Sửa:** restricted store, TTL, không upload ngoài policy, kiểm backup/caches.

### 26.4. “Chọn SaaS có UI tốt là khỏi cần AppSec”

**Sai:** Scanner alert vẫn cần triage, validation, false-positive investigation và remediation owner. **Sửa:** đánh giá quy trình con người và issue lifecycle.

### 26.5. “Self-hosted khỏi cần cập nhật”

**Sai:** Rule packs/engine cũ giảm detection; parser có thể có CVEs. **Sửa:** update mirror, patch schedule và detection regression tests.

### 26.6. “Dùng ZAP SaaS bằng cách mở hết staging public”

**Sai:** Tăng bề mặt tấn công, có thể làm lộ auth/data. **Sửa:** agent/private runner/tunnel đã review, authorized scope và synthetic fixtures.

### 26.7. “Nhà cung cấp không huấn luyện bằng code thì chắc chắn không lưu code”

**Sai:** Training purpose và storage/processing/log retention là hai khái niệm khác. **Sửa:** DPA, data-flow map, deletion proof.

### 26.8. “Một tool nhiều alerts hơn là tool tốt hơn”

**Sai:** Cần precision, recall, duplicates, severity context và coverage. **Sửa:** corpus có nhãn và xác minh manual.

### 26.9. “Chạy SAST là đủ cho authorization runtime”

**Sai:** Gateway, session, dynamic roles và object ownership có thể chỉ lộ qua API/DAST tests. **Sửa:** kết hợp Semgrep/CodeQL code review với ZAP/authenticated regression.

### 26.10. “Chạy ZAP là đủ, không cần SAST”

**Sai:** DAST chỉ quan sát reachable paths, có thể thiếu source/sink hoặc feature flags. **Sửa:** static analysis và security tests bổ trợ nhau.

### 26.11. “SaaS outage thì cho merge vì 0 alerts”

**Sai:** Không có report không có nghĩa không có vấn đề. **Sửa:** `SCAN_FAILED/INCONCLUSIVE` và contingency plan.

### 26.12. “Xóa account vendor là hết quyền”

**Sai:** Git App grants, tokens, webhooks, agents hoặc backups có thể còn. **Sửa:** full offboarding và verify revocation/deletion.

### 26.13. “Tắt rules gây cảnh báo sai để gate xanh”

**Sai:** Giảm coverage và che findings khác. **Sửa:** narrow false-positive suppression có reason/reviewer và review rule quality.

### 26.14. “Tăng quyền admin cho ZAP để thấy mọi API”

**Sai:** Không kiểm horizontal authorization của user thường, tăng blast radius. **Sửa:** tài khoản theo role/tenant, fixtures và positive/negative controls.

## 27. Bài tập thực hành

### Bài 1 — Vẽ data flow

Semgrep chạy trên self-hosted runner, nhưng full SARIF được đưa lên SaaS dashboard.

**Yêu cầu:** Xác định execution plane, source acquisition, findings plane, data egress; chỉ ra SARIF có thể lộ gì và cần evidence nào.

### Bài 2 — Hard constraint

Hợp đồng khách hàng không cho gửi full source hoặc derived analysis traces ngoài hệ thống phê duyệt. Một SaaS bắt buộc clone toàn repo nhưng có điểm usability 5/5.

**Câu hỏi:** Có được chọn theo tổng điểm cao? **Gợi ý:** Hard gate phải đạt trước scoring; nếu không, redesign hoặc reject.

### Bài 3 — Phân loại dữ liệu

Liệt kê 10 dạng dữ liệu có thể nằm trong CodeQL DB, Semgrep output, SARIF, Git connector, CI logs và ZAP HTTP history. Với mỗi dạng, chọn classification và retention theo policy giả định.

### Bài 4 — DAST privacy

ZAP đang chạy staging được copy dữ liệu production và lưu full HTTP history trong cloud artifact storage.

**Yêu cầu:** Thiết kế chuyển sang synthetic fixtures, redaction tests, restricted store, TTL và cleanup.

### Bài 5 — Vendor questions

Viết tám câu hỏi cụ thể về regions, subprocessors, backup retention, support access, IP rights, incident notifications, deletion proof và model training; phân biệt marketing claim với hợp đồng.

### Bài 6 — Untrusted PR

Một fork PR sửa scanner config để tải findings tới host khác, CI job vẫn có cloud tokens.

**Yêu cầu:** Xây boundary cho branch trust, workflow integrity, short-lived credentials và egress allowlist.

### Bài 7 — Offline rule freshness

Tổ chức dùng air-gapped environment, CodeQL/Semgrep rules không được cập nhật nhiều tháng.

**Yêu cầu:** Lên kế hoạch mirror/version pin, checksums, lịch refresh và regression fixtures.

### Bài 8 — Chi phí vận hành

Một đội có 200 Java/JS repos, không có AppSec Ops nhưng đã phê duyệt một SaaS vendor. So TCO/maintenance/developer experience/data risks với self-managed và hybrid.

### Bài 9 — Ma trận điểm

Trong bảng mục 19, giảm trọng số kiểm soát egress xuống 10, tăng năng lực vận hành lên 30 (giữ tổng 100). Tính lại điểm và giải thích vì sao hard constraints vẫn có quyền loại lựa chọn.

### Bài 10 — Kiểm egress

Thiết kế PoC dùng synthetic repo với marker, network proxy logs, pinned scanner và expected export schema để kiểm nguồn mã không đi tới destination bị cấm.

### Bài 11 — SaaS DAST và API private

Ba phương án: public staging tạm thời, private agent/tunnel, local ZAP runner. So security impact, identity control, operational complexity và consent.

### Bài 12 — Đóng finding nhầm

CodeQL alert biến mất vì SARIF upload bị lỗi, trong khi source scan chưa đủ. Chọn trạng thái đúng và nêu evidence để xác minh đã sửa.

### Bài 13 — Vendor exit

Lập kế hoạch export historical findings, delete source/report, revoke OAuth/Git integrations, clean CI scripts và verify data deletion từ backups/support theo hợp đồng.

### Bài 14 — Viết quyết định

Viết `toolSelectionDecision` với classification, deployment topology, hard constraints, PoC refs, approver, assumptions chưa xác minh và triggers đánh giá lại.

## 28. Checklist trước khi chọn công cụ

- [ ] Đã xác định SAST cần source/rules và DAST cần runtime/identity/target.
- [ ] Có owner, data classification và nghĩa vụ bảo vệ IP/hợp đồng.
- [ ] Hard constraints được định nghĩa **trước** chấm điểm.
- [ ] Có threat model và map các execution/source/control/findings/telemetry planes.
- [ ] Biết nơi checkout source và nơi compile/build tạo CodeQL DB.
- [ ] Biết nơi Semgrep/CodeQL/ZAP engines thực thi và quyền dùng theo license.
- [ ] Biết nơi lưu code clone, extracted DB, raw findings, HTTP histories, backups.
- [ ] Phân loại snippets/traces/URLs/credentials là dữ liệu có thể nhạy cảm.
- [ ] Không suy private runner đồng nghĩa zero outbound.
- [ ] Không suy mọi SaaS upload full source nếu chưa kiểm.
- [ ] Không suy self-managed luôn air-gapped.
- [ ] Đã kiểm outbound endpoints, telemetry/updates, agent, support tools.
- [ ] Có egress allowlist, proxy/firewall controls và log kiểm chứng.
- [ ] Có source artifacts/rule pack provenance, pin version và patch cadence.
- [ ] Repo connectors chỉ có permission tối thiểu và revocation.
- [ ] PR untrusted không được nhận privileged runner/secrets.
- [ ] Runner sandbox/ephemeral storage, quotas và segmentation phù hợp.
- [ ] Git actions/plugins/dependencies được review và pin theo policy.
- [ ] Vendor DPA bao phủ purpose, IP, location, subprocessors và support access.
- [ ] Data residency xét cả logs/backups/telemetry, không chỉ primary DB.
- [ ] Có security assurance/audit evidence đúng phạm vi sản phẩm.
- [ ] Có SSO/MFA/RBAC/tenant isolation và reviewer/approver audit.
- [ ] Encryption in transit/at rest và key management được kiểm tra.
- [ ] Có retention/deletion/exit plan cho full source, reports, logs và support.
- [ ] ZAP target/roles/tenant/Context và active scan budget được phê duyệt.
- [ ] DAST dùng synthetic fixtures, không production PII hoặc real credentials.
- [ ] Không gửi full HTTP history/ZAP cookies hoặc JWT vào nơi chưa phê duyệt.
- [ ] OAST callback destination và data movement được threat-model khi dùng.
- [ ] PoC corpus có findings thật/giả và positive/negative controls.
- [ ] Đo precision, recall, duplicates, false-positive triage và coverage.
- [ ] Đo CPU/RAM, runtime, egress, storage và tổng chi phí sở hữu.
- [ ] Findings hỗ trợ triage, suppression có giới hạn, accepted risk có expiry.
- [ ] Có stable logical finding IDs và verified remediation workflow.
- [ ] CI phân biệt scan completed, coverage complete và security gate.
- [ ] Không báo PASS nếu rule/file/route/auth thiếu hoặc SaaS không khả dụng.
- [ ] Có kế hoạch offline updates, disaster recovery và chuyển vendor.
- [ ] Quyết định ghi owner, approver, evidence, assumptions và review trigger.

**Kết luận:** Chọn công cụ SAST/DAST không chỉ là so số cảnh báo, chi phí hay giao diện. **Tại chỗ** giúp kiểm soát source/network nếu được harden và cập nhật đúng; **SaaS** có thể tăng tốc onboarding/collaboration nếu data-flow, identity, hợp đồng và retention đáp ứng chính sách; **hybrid** có thể kết hợp hai lợi ích nhưng **không mặc nhiên ngăn dữ liệu rời mạng**. Hãy kiểm hard constraints theo phân loại source trước, dùng PoC đánh giá cả chất lượng Semgrep/CodeQL/ZAP và outbound payload, rồi mới chấm điểm TCO và trải nghiệm. Với evidence, approved architecture và quality gates rõ, đội DevSecOps có thể khai thác SAST/DAST mà vẫn bảo vệ mã nguồn và đánh giá rủi ro trung thực.

## Tài liệu tham khảo

- [OWASP SAMM](https://owaspsamm.org/) — maturity model cho chương trình bảo mật phát triển phần mềm.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — security requirements và verification theo ngữ cảnh.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử DAST, scope và bằng chứng.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Context, auth, Automation Framework, scan policies, add-ons.
- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, scan outputs và workflow integrations theo version/edition.
- [CodeQL Documentation](https://codeql.github.com/docs/) — database, query/dataflow, SARIF và CLI; rà licence terms chính thức.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — results, locations, traces và metadata.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — quy trình security verification trong SDLC.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — access, audit, system communications, risk controls.
- [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — hướng dẫn thực hành phát triển phần mềm an toàn.
- [CNCF Cloud Native Security Whitepaper](https://www.cncf.io/reports/cloud-native-security-whitepaper/) — cloud-native và supply chain security.
- [GitHub — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — bảo vệ CI workflow và secrets.





