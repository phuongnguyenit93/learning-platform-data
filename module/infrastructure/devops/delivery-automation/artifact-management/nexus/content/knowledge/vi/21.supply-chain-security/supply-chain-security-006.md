# Đánh giá tích hợp Sonatype Lifecycle và Repository Firewall theo giấy phép

> **Chương:** Chuỗi cung ứng
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Đánh giá khả năng tích hợp Sonatype Lifecycle và Repository Firewall với Nexus Repository; xác minh entitlement, version, kiến trúc, điểm kiểm soát, CI/CD, quarantine và tiêu chí nghiệm thu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt mục tiêu và điểm thực thi của Sonatype Lifecycle với Repository Firewall.
2. Đọc entitlement theo subscription/license, deployment model, Nexus version và IQ Server version.
3. Xác minh điều kiện tích hợp self-hosted và cloud trước khi thiết kế triển khai.
4. Xây kiến trúc kiểm soát dependency từ proxy repository đến build pipeline và release.
5. Cấu hình policy, audit, quarantine, waiver và quy trình xử lý component bị chặn.
6. Kiểm tra các giới hạn format, connector, CI integration và tính năng theo ma trận tương thích.
7. Lập PoC, test matrix và checklist nghiệm thu mà không giả định mọi license mở khóa mọi feature.

**Nguyên tắc:** Nexus Repository quản lý và phân phối artifact; Lifecycle đánh giá rủi ro ứng dụng/component ở các giai đoạn phát triển; Repository Firewall kiểm soát component mới đi vào proxy repository. Hai sản phẩm bổ sung cho nhau nhưng entitlement, kiến trúc và điểm enforcement khác nhau.

## 2. Phân biệt Lifecycle và Repository Firewall

| Khía cạnh | Sonatype Lifecycle | Repository Firewall |
| --- | --- | --- |
| Mục tiêu chính | Phân tích component, lỗ hổng, license và policy của ứng dụng trong SDLC | Chặn/quarantine component rủi ro trước khi được tải qua proxy repository |
| Điểm kiểm soát chính | Source/development, build, stage và các integration được hỗ trợ | Proxy repository request khi component mới được lấy từ upstream |
| Đầu vào | Dependency graph, manifest/lockfile, build result hoặc project/application scan | Component được yêu cầu qua repository proxy được bảo vệ |
| Kết quả | Policy evaluation, violation, report và continuous monitoring tùy license/integration | Audit result, quarantine, release/waiver và enforcement tại repository |
| Người dùng chính | Developer, AppSec, release/security team | Repository admin, AppSec, developer/consumer |
| Giá trị với Nexus | Gắn kết quả phân tích ứng dụng với quản trị artifact | Chặn component mới vi phạm policy trước khi tới consumer |

Lifecycle giúp trả lời ứng dụng đang chứa rủi ro gì ở các giai đoạn SDLC. Firewall giúp ngăn component mới có rủi ro đi vào proxy repository. Một component đã được cache hoặc ứng dụng đã resolve từ trước vẫn cần được quản lý bằng policy/monitoring tương ứng; không xem Firewall là phép quét lại toàn bộ source code.

### 2.1. Hai luồng kiểm soát

```mermaid
flowchart TD
    SRC[Source and manifest] --> BUILD[Build and dependency resolve]
    BUILD --> LIFE[Lifecycle evaluation]
    LIFE --> GATE{Policy result?}
    GATE -->|Pass or approved| RELEASE[Build and release workflow]
    GATE -->|Fail| FIX[Remediate or request waiver]
    FIX --> BUILD
    DEV[Developer or CI client] --> PROXY[Nexus proxy repository]
    PROXY --> FW[Repository Firewall evaluation]
    FW -->|Compliant| CACHE[Cache and serve component]
    FW -->|Violation| QUAR[Quarantine]
    QUAR --> REVIEW[Security review and waiver decision]
    REVIEW -->|Approved waiver/release| CACHE
    REVIEW -->|Rejected| DENY[Keep blocked]
```

Đây là mô hình khái niệm. Các bước và trạng thái chính xác phụ thuộc license, IQ Server version, repository format, policy và integration.

## 3. Thành phần và vai trò trong kiến trúc

### 3.1. Nexus Repository

Nexus là artifact repository manager. Nó cung cấp hosted/proxy/group repositories và là endpoint mà Maven, npm, Docker cùng các client khác sử dụng. Khi bật Firewall, repository được kết nối sẽ gửi thông tin component để IQ Server đánh giá theo policy.

### 3.2. Sonatype IQ Server

IQ Server là nền tảng thực thi phía sau Lifecycle và Repository Firewall. Các solution có sẵn trong giao diện và API phụ thuộc license được cài. IQ Server không tự động biến mọi Nexus repository thành điểm enforcement: cần entitlement, kết nối hợp lệ và cấu hình repository được bảo vệ.

### 3.3. Lifecycle integrations

Lifecycle có thể được tích hợp vào CI/CD, SCM, IDE, build tool hoặc các stage khác theo danh sách hỗ trợ. Integration thực hiện policy evaluation trên ứng dụng/project và trả summary/report hoặc kết quả phù hợp connector. Feature matrix thay đổi theo platform, deployment và phiên bản plugin.

### 3.4. Repository Firewall integration

Firewall kết nối artifact repository với IQ Server và đánh giá component được yêu cầu lần đầu qua proxy. Nếu vi phạm policy và cấu hình quarantine/enforcement áp dụng, component bị đưa vào quarantine và không được tải qua proxy đang bảo vệ cho tới khi được xử lý theo workflow.

Firewall không thay thế role/privilege của Nexus, không thay thế secret scanning trong source và không thay thế kiểm soát release pipeline.

## 4. Xác minh entitlement và license

Không bắt đầu bằng việc cài plugin hoặc bật policy. Trước hết phải xác định chính xác subscription, license file, deployment model và phiên bản từng thành phần.

### 4.1. Các tình huống entitlement cần phân biệt

Tài liệu Sonatype hiện hành mô tả các điều kiện chính sau cho tích hợp Firewall với Nexus:

| Deployment | Entitlement Firewall | Điều kiện hạ tầng được công bố |
| --- | --- | --- |
| Nexus Repository Pro+ Cloud | Firewall nằm trong subscription Pro+ | Sonatype vận hành cloud tenant/IQ integration theo subscription |
| Nexus Repository Pro Cloud | Cần Repository Firewall license/entitlement bổ sung | Xác nhận IQ tenant được cấp Firewall |
| Nexus Repository Pro+ self-hosted | Pro+ bao gồm entitlement Firewall từ Nexus Repository 3.97.0 | Cài IQ Server 208+ riêng, áp dụng license Pro+ cho IQ Server và kết nối với Nexus |
| Nexus Repository Pro self-hosted | Cần Repository Firewall license bổ sung | IQ Server 134+ và Nexus Repository 3.38.1+ theo minimum requirements công bố; cần kết nối và cấu hình repository |

**Lưu ý:** Đây là mức tối thiểu được tài liệu Firewall công bố, không phải khuyến nghị chạy phiên bản cũ. Cần kiểm tra release notes/compatibility của đúng bản và nâng cấp qua đường hỗ trợ. Với Pro+ self-hosted dưới Nexus 3.97.0, tài liệu nêu instance vẫn hoạt động như Nexus Repository Pro cho đến khi nâng cấp theo lộ trình hỗ trợ.

### 4.2. Lifecycle entitlement và tích hợp Nexus

Lifecycle là entitlement riêng. Ma trận tích hợp Sonatype công bố rằng Lifecycle integrations cần license; tích hợp Lifecycle với Nexus Repository cần Sonatype Lifecycle hoặc Repository Firewall license cùng Nexus Repository Pro. Điều đó không có nghĩa mọi integration có mọi tính năng, hoặc chỉ cài license là mọi connector tự xuất hiện.

Trước khi mua/triển khai, xác nhận:

1. Subscription có Lifecycle, Firewall hay cả hai?
2. License `.lic` áp dụng cho IQ Server/tenant nào?
3. Nexus Repository có edition Pro phù hợp không?
4. Self-hosted IQ Server version có đáp ứng mức tối thiểu và compatibility matrix không?
5. Plugin/CLI/CI integration version có hỗ trợ CI platform và feature mong muốn không?
6. Các repository format cần bảo vệ có nằm trong supported ecosystem/proxy list không?
7. Có entitlement cho namespace confusion protection, policy-compliant component selection, webhook hoặc feature nâng cao cần thiết không?
8. License có điều kiện số application, user, tenant, node hoặc môi trường theo hợp đồng không?

### 4.3. Phân biệt license file và phiên bản phần mềm

License xác định entitlement; phiên bản xác định khả năng kỹ thuật và compatibility. Hai điều kiện đều phải đúng. License Pro+ không tự làm bản Nexus cũ có feature chỉ được hỗ trợ ở bản mới. Ngược lại, nâng cấp Nexus/IQ Server không tự cấp license cho Lifecycle hoặc Firewall.

Không suy giá license, số seat, số application hoặc feature contract từ một bài hướng dẫn công khai. Những mục thương mại cần được xác nhận trong quote/order form, customer portal hoặc với Sonatype account team.

### 4.4. Phiếu kiểm kê license

| Dữ liệu | Nơi xác minh | Giá trị cần lưu |
| --- | --- | --- |
| Nexus edition/subscription | License view hoặc customer contract | Community/Pro/Pro+ và entitlement |
| Nexus version | About/instance status | Version/build |
| IQ Server version | IQ Server status | Version/build |
| IQ Server license | Product license view | Lifecycle/Firewall solution entitlement |
| Deployment | Cloud/self-hosted | Tenant/instance và region |
| CI integration | Compatibility matrix | Product, plugin/CLI version, supported features |
| Protected repository | Firewall configuration | Format, repository name, enabled/quarantine |
| Support owner | Contract/operations | Team và contact |

Giữ bản license ở nơi an toàn; không commit file license hoặc credential IQ vào source control.

## 5. Khi nào tích hợp Lifecycle?

Lifecycle phù hợp khi tổ chức muốn đánh giá rủi ro dependency ở cấp ứng dụng và trong các giai đoạn SDLC, thay vì chỉ kiểm tra một component tại thời điểm proxy tải về.

Các tình huống điển hình:

- Pull request/build cần policy evaluation trước khi merge hoặc publish;
- Release pipeline cần báo cáo violation và quyết định pass/fail theo policy;
- AppSec cần theo dõi component/version/license trên nhiều application;
- Security team cần continuous monitoring khi intelligence hoặc policy thay đổi;
- Developer cần biết dependency nào gây vi phạm và remediation phù hợp.

### 5.1. Workflow điển hình

1. Xác định application ID và policy trong IQ Server.
2. Kết nối SCM/build pipeline bằng integration/CLI được hỗ trợ.
3. Thu thập dependency graph/manifest theo cách integration hỗ trợ.
4. Gửi evaluation request tới Lifecycle.
5. Đọc policy result, severity, license và violation details.
6. Áp dụng quality gate theo policy đã được phê duyệt.
7. Tạo report/evidence gắn với commit, build và release.
8. Theo dõi application liên tục nếu license và integration hỗ trợ.

Không áp dụng một ngưỡng fail toàn cục mà không phân biệt policy, stage và loại application. Thiết kế policy có owner, severity, waiver expiry và hướng remediation.

### 5.2. Ví dụ CI bằng CLI

Ví dụ minh họa cách gọi một CLI integration; binary, flags và authentication phải theo hướng dẫn của đúng version:

```bash
# Ví dụ khái niệm: dùng CLI được cấp và cấu hình an toàn trong CI.
nexus-iq-cli -i application-id ./build-artifact-or-project
```

Không coi câu lệnh trên là cú pháp chuẩn cho mọi integration. Một số CI plugin có UI/step configuration riêng; kiểm tra tài liệu Sonatype CLI/CI platform để chọn command và tham số chính xác. Credential nên inject từ secret manager hoặc credential binding của CI.

### 5.3. Policy evaluation không đồng nghĩa firewall quarantine

Lifecycle evaluation có thể fail build/release theo policy gate trong pipeline. Kết quả đó không tự động có nghĩa Nexus proxy đã quarantine component. Firewall là capability riêng gắn với repository proxy, policy và quarantine option. Thiết kế phải nêu rõ gate chạy ở đâu và ai xử lý.

## 6. Khi nào tích hợp Repository Firewall?

Firewall phù hợp khi muốn đánh giá component public được yêu cầu thông qua Nexus proxy trước khi component được phân phối đến developer/build.

Luồng khái quát:

1. Client yêu cầu package/version qua Nexus proxy.
2. Nexus lấy component từ remote khi cần.
3. Firewall/IQ Server đánh giá component theo policy của proxy.
4. Repository lưu kết quả evaluation cho component.
5. Nếu component vi phạm policy và quarantine được bật, component bị cách ly và không tải được qua proxy đó.
6. Security team xem violation và quyết định giữ block, waiver hoặc release theo quy trình.

Firewall tập trung vào component mới đi vào proxy. Tài liệu best practices khuyến nghị cho phép các dependency hiện hữu được build đang dùng trước khi bật enforcement rộng, sau đó ngăn rủi ro mới đi vào repository. Component đã có trong repository khi bật protection có thể được audit; không mặc định tất cả component cũ sẽ bị quarantine.

### 6.1. Repository cần bảo vệ

Chọn đúng proxy repositories theo format/upstream được hỗ trợ. Không bật một cách rộng rồi giả định mọi repository, mọi remote hoặc mọi binary đều được scan tương đương.

Với mỗi proxy, ghi:

- Repository name và format;
- Remote URL/upstream;
- Team/application dùng repository;
- Firewall capability đã kết nối hay chưa;
- Policy được gán;
- Quarantine option có bật không;
- Supported ecosystem/hash hoặc request matching behavior;
- Waiver owner và notification channel.

### 6.2. Hash-based matching và request-based matching

Firewall không dùng cùng một kiểu nhận diện cho mọi ecosystem. Tài liệu hiện hành nêu hash-based matching cho Maven, npm, PyPI, NuGet, RubyGems và Docker; một số format khác dùng request-based matching. Danh sách package ecosystem và minimum version tiếp tục thay đổi.

Vì vậy PoC phải xác minh:

1. Format/upstream có nằm trong supported list hiện tại không?
2. Matching dựa trên hash hay request?
3. Component identifier/version có được nhận diện chính xác?
4. Metadata/manifest có đủ để đánh giá không?
5. Component Unknown được xử lý thế nào?

Không diễn giải request-based matching là xác minh toàn bộ bytes theo hash. Không xem Raw proxy support là malware scanning tổng quát đối với mọi file tùy ý.

### 6.3. Quarantine và release

Khi policy phát hiện component vi phạm và quarantine được cấu hình, client nhận lỗi tải kèm thông tin về component/violation tùy client và integration. Component tiếp tục bị chặn trên proxy được bảo vệ cho tới khi được review và release/waive theo policy.

Quy trình xử lý:

1. Ghi component coordinate, version, repository, requester/build và violation.
2. Kiểm tra evidence: malware, vulnerability, license, integrity hoặc namespace risk.
3. Xác định component có được sử dụng trong application nào.
4. Chọn remediation: đổi version, thay dependency, chờ upstream fix hoặc loại package.
5. Nếu business case chấp nhận rủi ro, yêu cầu waiver có scope, approver, rationale và expiry.
6. Thực hiện release/waiver qua Firewall workflow được hỗ trợ.
7. Kiểm tra client tải lại component và audit ghi nhận quyết định.

Không yêu cầu developer tự bypass proxy bằng cách tải trực tiếp từ Internet. Việc đó làm mất điểm kiểm soát và audit.

## 7. Kiến trúc tích hợp self-hosted và cloud

### 7.1. Self-hosted

Một mô hình self-hosted có thể gồm:

```mermaid
flowchart LR
    DEV[Developer and CI clients] --> NX[Nexus Repository Pro]
    NX --> IQ[Sonatype IQ Server]
    CI[CI pipeline] --> IQ
    IQ --> INT[Sonatype intelligence and policy]
    NX --> STORE[Blob store and database]
    IQ --> IQDATA[IQ data and configuration]
```

Nexus và IQ Server là các thành phần vận hành riêng trong self-hosted Firewall. Cần sizing, TLS, routing, backup, monitoring và upgrade plan cho cả hai. Cấu hình URL, credentials/token và repository connections phải khớp với deployment.

### 7.2. Cloud

Với cloud deployment, Sonatype quản lý phần dịch vụ tương ứng và entitlement gắn với tenant/subscription. Không áp dụng checklist cài IQ Server self-hosted cho cloud tenant nếu tài liệu cloud yêu cầu luồng kết nối khác.

Cloud và self-hosted có thể khác feature parity, plugin availability và responsibility. Kiểm tra deployment-specific documentation và compatibility matrix.

### 7.3. Network và trust

Xác minh:

- Nexus có thể kết nối tới IQ Server endpoint bằng TLS;
- IQ Server có thể truy cập Sonatype intelligence/service cần thiết theo deployment;
- Proxy/reverse proxy/firewall cho phép các request cần thiết;
- Certificate chain và hostname hợp lệ;
- Credential kết nối dùng token/service identity phù hợp, không dùng account cá nhân;
- Đồng bộ thời gian để correlate request, evaluation và audit;
- Không expose IQ admin endpoint ra Internet công cộng ngoài kiến trúc được duyệt.

Với môi trường air-gapped, cần entitlement và quy trình cập nhật intelligence riêng; không giả định một license online mặc nhiên bao gồm giải pháp disconnected. Kiểm tra SAGE/air-gapped licensing và update workflow với Sonatype.

## 8. Ma trận chọn Lifecycle, Firewall hay cả hai

| Nhu cầu | Lifecycle | Repository Firewall | Gợi ý |
| --- | --- | --- | --- |
| Scan application dependency graph trong build | Có | Không phải mục tiêu chính | Lifecycle |
| Policy gate cho pull request/build/release | Có, tùy integration | Không thay thế build gate | Lifecycle |
| Ngăn component mới vi phạm đi vào proxy | Không phải điểm enforcement chính | Có | Firewall |
| Quarantine component tải từ upstream | Không | Có | Firewall |
| Theo dõi risk ở cấp application liên tục | Có, theo entitlement | Không thay thế application monitoring | Lifecycle |
| Review/waive component bị quarantine | Không phải workflow chính | Có | Firewall |
| Kết hợp kiểm soát trước khi cache và trước khi release | Có | Có | Cả hai khi license/workflow cho phép |

### 8.1. Mẫu triển khai theo maturity

**Giai đoạn 1 — Quan sát:** kết nối, audit repository và chạy Lifecycle evaluation; chưa bật block diện rộng. Kiểm kê dependency hiện hữu và xác nhận false positive.

**Giai đoạn 2 — Enforcement có chọn lọc:** bật quarantine ở một nhóm proxy có owner và consumer xác định; bắt đầu với policy rủi ro cao, có quy trình waiver và thông báo developer.

**Giai đoạn 3 — Policy gate CI/CD:** dùng Lifecycle integration ở các stage quan trọng, định nghĩa threshold, exception expiry và report.

**Giai đoạn 4 — Mở rộng:** tăng repository/application coverage sau khi đo false positive, latency, waiver volume, blocked component và operational load.

Không bật tất cả policy block ngay trong ngày đầu cho toàn tổ chức. Các build hiện hữu có thể phụ thuộc version bị đánh giá rủi ro; thay đổi cần migration plan.

## 9. License và feature matrix cần đọc thế nào?

Ma trận feature là tài liệu sống; mỗi row có thể phụ thuộc nhiều điều kiện cùng lúc.

### 9.1. Phân biệt entitlement theo tên sản phẩm

- **Lifecycle:** cho phép sử dụng các năng lực phân tích và tích hợp tương ứng license Lifecycle.
- **Repository Firewall:** cấp quyền dùng Firewall capabilities; cần Nexus Repository compatibility và cấu hình IQ Server/artifact repository để có chức năng đầy đủ.
- **Nexus Repository Pro/Pro+:** entitlement của repository manager và các feature bổ sung; không tự đồng nghĩa có toàn bộ Lifecycle.
- **Pro+ subscription:** theo tài liệu hiện hành, từ Nexus Repository 3.97.0 Pro+ bao gồm Nexus Repository và Repository Firewall entitlement; self-hosted vẫn cài IQ Server 208+ riêng và kết nối.

### 9.2. Feature phụ thuộc nhiều điều kiện

| Feature/workflow | Điều cần xác minh |
| --- | --- |
| Lifecycle CI policy evaluation | Lifecycle license, CI platform/plugin version, IQ Server compatibility |
| Lifecycle + Nexus integration | Lifecycle hoặc Firewall license cùng Nexus Repository Pro theo capability matrix |
| Firewall quarantine | Firewall entitlement, Nexus/IQ versions, repository connection và quarantine configuration |
| Namespace confusion protection | Entitlement, Nexus version và format support cụ thể |
| Policy-compliant component selection | Ecosystem/repository được hỗ trợ, feature entitlement và phiên bản |
| Automatic quarantine release | Policy/feature availability, version và workflow configuration |
| Firewall webhooks | Entitlement, version, event support và endpoint security |
| Hash-based evaluation | Format trong supported list và implementation version |

Không khái quát feature availability từ một check mark ở sản phẩm khác. Xem capability matrix, release notes và tài liệu từng tính năng.

### 9.3. Kiểm tra trước khi ký hợp đồng

Đưa use case cụ thể vào yêu cầu báo giá/technical validation:

1. Số Nexus instances và deployment model.
2. Số IQ Server/tenant và môi trường non-production.
3. Lifecycle analysis stages cần: develop, source, build, stage, continuous monitoring.
4. Firewall proxy repositories và package formats cần bảo vệ.
5. Namespace confusion, policy-compliant selection, webhooks, waivers và reporting.
6. CI platform, SCM, build tool, plugin/CLI version.
7. Air-gapped/disconnected requirement.
8. HA, disaster recovery, support/SLA và upgrade assistance.
9. Term, renewal, entitlement và hạn chế thương mại trong order form.

Sales/contract confirmation và technical support confirmation nên được lưu cùng kiến trúc đã chọn.

## 10. Thiết kế policy và waiver

### 10.1. Policy cần có owner

Mỗi policy nên nêu:

- Risk category: malicious, vulnerability, license, integrity, namespace hoặc loại khác;
- Severity/threshold và stage áp dụng;
- Component/version scope;
- Action: monitor, warn, fail build, quarantine hoặc block;
- Waiver criteria, approver, rationale và expiry;
- Exception review/renewal;
- Metric để theo dõi hiệu quả.

Không tạo waiver vô thời hạn chỉ để làm build chạy lại. Waiver cần scope hẹp, có người chịu trách nhiệm và ngày hết hạn.

### 10.2. Firewall policy và proxy scope

Chọn policy theo repository/proxy được bảo vệ và hành vi dependency. Tài liệu best practices khuyến nghị:

- Cho phép build lấy dependency hiện hữu trước khi bật enforcement để tránh chặn đột ngột;
- Bật enforcement có chọn lọc cho proxy repositories được hỗ trợ;
- Bắt đầu chặn rủi ro rõ ràng như malicious component, integrity concern, critical vulnerability và license bị cấm theo policy tổ chức;
- Xác định cách xử lý component chưa được intelligence nhận diện;
- Truyền thông rõ workflow yêu cầu waiver;
- Tránh xóa thành phần cũ chỉ vì bị phát hiện rủi ro nếu việc đó làm gãy build cũ.

Đây là hướng dẫn triển khai chung; ngưỡng và policy cụ thể phải do security/legal/product owner phê duyệt.

### 10.3. Waiver lifecycle

```mermaid
flowchart TD
    BLOCK[Component quarantined or policy violation] --> REQ[Developer submits waiver request]
    REQ --> REVIEW[Security and license review]
    REVIEW -->|Reject| KEEP[Keep blocked and remediate]
    REVIEW -->|Approve scoped exception| WAIVER[Create waiver with rationale and expiry]
    WAIVER --> RELEASE[Release component through supported workflow]
    RELEASE --> MONITOR[Monitor use and waiver expiry]
    MONITOR --> EXPIRE{Expired or risk changed?}
    EXPIRE -->|Yes| REVIEW
    EXPIRE -->|No| MONITOR
```

Waiver là chấp nhận rủi ro có điều kiện, không phải sửa kết quả đánh giá hoặc xóa violation. Giữ lại record của approver, scope, lý do, expiry và quyết định review lại.

## 11. Tích hợp với pipeline CI/CD

### 11.1. Luồng kết hợp

1. CI resolve dependency qua Nexus group/proxy đã được bảo vệ.
2. Firewall đánh giá component mới ở proxy theo policy và quarantine nếu cần.
3. Build tiếp tục với dependency đã được phục vụ.
4. Lifecycle đánh giá ứng dụng/build ở stage tích hợp.
5. Pipeline áp dụng quality gate theo severity/waiver policy.
6. Release artifact vào hosted repository sau khi qua gate.
7. Lưu report, application/build ID, commit, artifact digest và decision.

### 11.2. Phân biệt failure source

| Build failure | Nguồn cần kiểm tra |
| --- | --- |
| Dependency download bị chặn | Firewall quarantine/policy hoặc repository access |
| Lifecycle policy evaluation fail | Lifecycle violation/quality gate |
| Không kết nối IQ Server | Network, TLS, token, service availability, compatibility |
| Component Unknown | Ecosystem/proxy không được hỗ trợ hoặc metadata chưa nhận diện |
| Waiver không có hiệu lực | Scope, expiry, component/version, policy hoặc sync |
| Build pass nhưng risk vẫn còn | Stage không được scan, integration thiếu dữ liệu hoặc gate không enforce |

Thông báo lỗi cho developer nên chỉ rõ component, repository, policy, owner và cách yêu cầu review; không chỉ trả mã lỗi chung.

### 11.3. Secret và access control

- Dùng service identity riêng cho Nexus ↔ IQ và CI ↔ Lifecycle;
- Lưu token trong secret manager/CI credentials store;
- Cấp quyền tối thiểu cho account tích hợp;
- Không commit IQ user token hoặc license file;
- Mask log và không in Authorization header;
- Rotate credential theo policy, kiểm tra downtime khi đổi;
- Restrict network path giữa Nexus, IQ, CI và external service;
- Audit cấu hình repository, policy, waiver và credential changes.

## 12. PoC: tích hợp theo license và nghiệm thu

### 12.1. Điều kiện đầu vào

- Nexus version/edition được hỗ trợ;
- Lifecycle/Firewall entitlement hợp lệ;
- IQ Server version đáp ứng minimum và compatibility matrix nếu self-hosted;
- CI platform/client/plugin được hỗ trợ;
- Maven/npm/Docker proxy lab hoặc ecosystem được Sonatype hỗ trợ;
- Một bộ dependency test có component sạch, component vi phạm policy và component chưa nhận diện;
- Account/credential riêng cho operator, developer và integration.

### 12.2. Bước A — Xác minh license

1. Ghi Nexus edition/version và deployment model.
2. Kiểm tra license file/tenant entitlement.
3. Ghi IQ Server version và solution capabilities.
4. Đối chiếu minimum requirements và integration matrix.
5. Xác nhận feature mong muốn bằng tài liệu/hợp đồng.

### 12.3. Bước B — Kết nối IQ Server

1. Cài/nhận IQ Server theo deployment model.
2. Thiết lập TLS, DNS, firewall và service identity.
3. Kết nối Nexus với IQ Server theo hướng dẫn release.
4. Xác nhận connection/health.
5. Chọn repository lab để bảo vệ.

Không triển khai lệnh/API từ tài liệu version khác nếu chưa đối chiếu; UI, endpoint và token workflow có thể khác.

### 12.4. Bước C — Audit trước enforcement

1. Bật capability/audit trên proxy lab.
2. Cho consumer tải một tập dependency đại diện.
3. Review component results và unknowns.
4. Xác định dependency hiện hữu của ứng dụng.
5. Điều chỉnh policy và thông báo developer.

### 12.5. Bước D — Quarantine test

1. Chọn component lab có violation rõ và được phép thử.
2. Cấu hình policy action/quarantine trên proxy test.
3. Request component bằng client consumer.
4. Xác nhận client không tải được qua proxy khi component bị quarantine.
5. Kiểm tra Firewall result/audit.
6. Tạo waiver có scope/expiry trong lab, release qua workflow hỗ trợ.
7. Tải lại và xác nhận kết quả/audit.

### 12.6. Bước E — Lifecycle CI test

1. Kết nối CLI/plugin được hỗ trợ với application ID.
2. Chạy evaluation trên build sample.
3. Xác nhận report/violation.
4. Thử build pass và build fail theo policy lab.
5. Thử waiver và expiry nếu workflow hỗ trợ.
6. Lưu build ID, commit, policy result và report reference.

### 12.7. Bước F — Bảng nghiệm thu

| Kiểm tra | Kết quả cần đạt | Evidence |
| --- | --- | --- |
| License entitlement | Có entitlement cho đúng feature/deployment | License/contract reference |
| Version compatibility | Nexus/IQ/plugin nằm trong matrix hỗ trợ | Version inventory |
| IQ connectivity | Nexus kết nối ổn định, TLS hợp lệ | Health/connection evidence |
| Proxy audit | Component được đánh giá theo repository policy | Firewall result |
| Quarantine | Component vi phạm bị chặn qua proxy | Client error + quarantine record |
| Waiver/release | Approved waiver xử lý đúng scope/expiry | Approval/audit record |
| Lifecycle evaluation | CI gửi evaluation và nhận result | CI log/report reference |
| Quality gate | Policy fail/pass đúng tình huống | Pipeline run |
| Developer workflow | Thông báo và remediation rõ ràng | Runbook/test feedback |
| Recovery | Restore/reconnect theo runbook | Recovery test record |

**Tiêu chí đạt:** entitlement và version đã xác minh; proxy quarantine hoạt động trên format được hỗ trợ; Lifecycle evaluation và CI gate hoạt động theo policy; waiver có audit; developer có đường xử lý khi component bị chặn.

## 13. Vận hành, giám sát và xử lý sự cố

### 13.1. Chỉ số nên theo dõi

- Số proxy repositories được bảo vệ;
- Số component được audit và quarantine;
- Violation theo loại/severity;
- Waiver open, expired và thời gian xử lý;
- Build failure do Firewall so với Lifecycle;
- IQ connectivity/latency và evaluation errors;
- Component Unknown theo ecosystem;
- Thời gian từ quarantine đến quyết định;
- Tác động lên thời gian resolve dependency/build;
- Version/plugin/compatibility drift.

### 13.2. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy Firewall feature dù có Pro license | Thiếu Firewall entitlement hoặc IQ connection | Xác minh license bổ sung, version và connection |
| Pro+ chưa bật Firewall trên self-hosted | Nexus dưới 3.97 hoặc IQ dưới 208 | Kiểm tra upgrade path/version, cài IQ riêng và áp dụng license |
| Nexus không kết nối IQ Server | DNS/TLS/firewall/token/URL sai | Kiểm tra network, certificate, endpoint và service credential |
| Firewall audit có nhưng không quarantine | Quarantine option chưa bật hoặc policy action chưa đúng | Kiểm tra capability/policy từng proxy |
| Dependency cũ bị block ngoài dự kiến | Enforcement bật trước khi đánh giá dependency hiện hữu | Audit baseline và điều chỉnh rollout theo best practices |
| Component Unknown nhiều | Proxy/format không được hỗ trợ hoặc component chưa nhận diện | Kiểm tra supported source list và metadata |
| CI fail nhưng Firewall không có violation | Lifecycle evaluation hoặc build integration fail | Xác định stage, application ID và IQ result |
| Build tải được dependency dù policy phải fail | CI gate không enforce, proxy khác hoặc cache ngoài Nexus | Kiểm tra endpoint thực, stage và cache |
| Waiver không release component | Sai component/version/scope, expiry hoặc policy | Đối chiếu waiver record và repository result |
| Plugin/CLI không có feature mong muốn | Version/deployment không có capability | Đối chiếu compatibility matrix và release notes |
| Quarantine gây gián đoạn nhiều team | Policy quá rộng hoặc rollout không có baseline | Thu hẹp scope, truyền thông, xử lý waiver và đánh giá impact |

### 13.3. Cây quyết định khi build lỗi

1. Dependency download bị từ chối từ Nexus proxy? Kiểm tra repository result/quarantine trước.
2. Firewall có violation? Xác định policy, component và waiver workflow.
3. Không có Firewall result? Kiểm tra proxy có được bảo vệ và format/upstream có hỗ trợ.
4. Build qua bước dependency nhưng Lifecycle gate fail? Đọc application evaluation/report.
5. Không có evaluation? Kiểm tra plugin/CLI, application ID, network, credential và version compatibility.
6. Endpoint thực có phải Nexus group/proxy được bảo vệ? Kiểm tra mirror, alternate registry, local cache và direct Internet fallback.

## 14. Trách nhiệm vận hành

| Vai trò | Trách nhiệm |
| --- | --- |
| License/procurement owner | Xác nhận subscription, renewal, entitlement và hợp đồng |
| Nexus administrator | Cấu hình repository, connection, proxy protection và availability |
| IQ/Lifecycle administrator | Quản lý policy, application, integration, intelligence connection |
| AppSec | Risk threshold, violation review, waiver approval và metrics |
| Developer team | Remediate dependency, cập nhật lockfile và tuân thủ proxy |
| CI/CD owner | Tích hợp stage, service identity, quality gate và evidence |
| Platform/SRE | Network, TLS, sizing, backup, monitoring và recovery |

Phân tách owner giúp tránh việc một người vừa thay policy, tự phê duyệt waiver và bỏ qua gate mà không có audit.

## 15. Checklist trước khi triển khai production

- [ ] Đã xác định rõ nhu cầu: SDLC evaluation, proxy enforcement hoặc cả hai.
- [ ] License/entitlement được xác nhận trong hợp đồng/tenant.
- [ ] Nexus edition/version đáp ứng yêu cầu.
- [ ] IQ Server version và deployment model tương thích.
- [ ] Cloud/self-hosted requirements không bị trộn lẫn.
- [ ] CI plugin/CLI/platform nằm trong integrations compatibility matrix.
- [ ] Package ecosystem/proxy upstream nằm trong supported list hiện hành.
- [ ] TLS, DNS, firewall và service identity đã kiểm thử.
- [ ] Repository cần bảo vệ được xác định rõ.
- [ ] Đã audit dependency baseline trước enforcement rộng.
- [ ] Policy có owner, severity, action và waiver expiry.
- [ ] Developer biết component bị quarantine sẽ yêu cầu review ở đâu.
- [ ] Lifecycle gate chạy ở đúng stage và fail/pass đúng policy.
- [ ] Firewall quarantine test thành công trên proxy lab.
- [ ] Không có đường vòng tải trực tiếp ngoài Nexus.
- [ ] Log, report, digest và CI evidence được lưu an toàn.
- [ ] Metrics, alert, backup/restore và upgrade plan sẵn sàng.
- [ ] Có kế hoạch rollback/quarantine disable có kiểm soát nếu ảnh hưởng nghiêm trọng.

## 16. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype hiện hành và phiên bản thực tế trước khi triển khai:

1. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): edition và entitlement của Nexus Repository, bao gồm Pro+.
2. [Sonatype Repository Firewall](https://help.sonatype.com/en/repository-firewall.html): mục tiêu Firewall, điều kiện deployment, IQ/Nexus minimum version và ecosystem được hỗ trợ.
3. [Getting Started with Self-Hosted Repository Firewall](https://help.sonatype.com/en/repository-firewall-getting-started.html): cài IQ Server, license và kết nối Nexus.
4. [Getting Started with Repository Firewall Cloud](https://help.sonatype.com/en/getting-started-with-repository-firewall-cloud.html): luồng cloud deployment.
5. [License and Features](https://help.sonatype.com/en/licensing-and-features.html): license và feature matrix.
6. [Integrations Capability Matrix](https://help.sonatype.com/en/integrations-compatibility.html): Lifecycle integrations theo platform/deployment và điều kiện license.
7. [Repository Results View](https://help.sonatype.com/en/repository-results-view.html): component request, evaluation và kết quả proxy.
8. [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html): trạng thái quarantine và waiver/release.
9. [Repository Firewall Best Practices](https://help.sonatype.com/en/repository-firewall-best-practices.html): rollout enforcement, proxy scope, quarantine và waiver guidance.
10. [Sonatype CI and CLI Integrations](https://help.sonatype.com/en/ci-and-cli-integrations.html): policy evaluation qua CLI/CI.

Entitlement, supported ecosystems và feature matrix có thể thay đổi. Dùng bản hợp đồng/tenant và tài liệu phát hành tại thời điểm mua/triển khai để chốt quyết định cuối cùng.

## 17. Tổng kết

Lifecycle và Repository Firewall cùng giảm rủi ro dependency nhưng hoạt động ở các điểm khác nhau. Lifecycle đánh giá ứng dụng/component trong các stage SDLC và có thể làm quality gate trong CI; Repository Firewall kiểm soát component mới đi qua proxy repository, audit và quarantine khi policy yêu cầu. Tích hợp cả hai tạo lớp kiểm soát từ lúc dependency đi vào repository đến lúc ứng dụng được build và phát hành.

Quyết định triển khai phải bắt đầu bằng license/entitlement, deployment model, Nexus/IQ version, supported ecosystem và CI integration matrix. Với self-hosted Pro+ từ Nexus Repository 3.97.0, Firewall entitlement được bao gồm nhưng IQ Server 208+ vẫn phải cài riêng và kết nối; self-hosted Pro cần entitlement Firewall bổ sung cùng các minimum version được công bố. Sau khi xác minh license, hãy audit baseline, bật quarantine theo giai đoạn, thiết lập waiver có expiry và đo tác động đến developer/build. PoC chỉ đạt khi policy evaluation, proxy enforcement, readback, audit và quy trình xử lý violation đều hoạt động bằng workflow thực tế.
