# Phân biệt lưu trữ artifact với quét lỗ hổng hoặc chặn thành phần

## 1. Bài toán: artifact đã vào Nexus có đồng nghĩa an toàn?

Một tổ chức dùng **Sonatype Nexus Repository** để lưu và phân phối Maven, npm, Docker, NuGet và artifact build. CI publish thư viện nội bộ, proxy dependency từ registry công khai và deployment tải package qua group repository. Sau một đợt rà soát, nhóm phát hiện một số package đang lưu có CVE nghiêm trọng hoặc license không được phép.

Nhóm cần phân biệt: Nexus có tự quét mọi file sau upload không? Checksum hợp lệ có chứng minh package an toàn không? Proxy có thể chặn dependency nguy hiểm trước khi build tải xuống không? Component cũ trước lúc bật kiểm soát có tự bị quarantine không? Staging có thay thế scanner không? Policy violation có tự làm CI fail không?

Có ba nhóm chức năng riêng:

1. **Artifact storage và distribution:** Nexus Repository lưu component/asset, quản lý repository, metadata, access và phân phối cho client.
2. **Security intelligence và policy evaluation:** Sonatype IQ Server đánh giá component về vulnerability, license, policy và một số rủi ro supply chain.
3. **Enforcement và release governance:** Repository Firewall áp dụng policy/quarantine trên proxy được cấu hình; Staging/Build Promotion kiểm soát chuyển artifact giữa các repository theo workflow phát hành.

Các chức năng có thể tích hợp, nhưng không tự động đồng nhất. Upload thành công chỉ chứng minh request được chấp nhận theo quyền và policy lưu trữ hiện tại. Nó không chứng minh file không có lỗ hổng, không có mã độc, không vi phạm license hoặc được build từ source tin cậy.

Bài thuộc chương **Chuỗi cung ứng** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài là **phân biệt lưu trữ artifact với quét lỗ hổng hoặc chặn thành phần**.

Sau bài này, bạn có thể:

1. Phân biệt repository storage, component intelligence, vulnerability scanning, policy evaluation, quarantine và staging.
2. Giải thích Nexus Repository chứng minh điều gì và không tự chứng minh điều gì.
3. Nhận diện vai trò của IQ Server và Repository Firewall.
4. Phân biệt proxy enforcement với kiểm soát artifact đã upload vào hosted.
5. Hiểu vì sao component mới có thể bị quarantine trong khi component cũ chỉ được audit.
6. Thiết kế pipeline có gate cho source, build, scan, publish, promotion và deploy.
7. Phân biệt lỗi repository access và policy violation.
8. Xử lý exception, waiver, re-evaluation và remediation.
9. Dùng hash, signature, SBOM và provenance đúng mục đích.
10. Kiểm chứng rằng component vi phạm thực sự bị chặn tại điểm enforcement được cấu hình.

> Tên chức năng, edition, license, phiên bản tối thiểu và khả năng tích hợp phụ thuộc sản phẩm/deployment. Trước khi cấu hình production, kiểm tra tài liệu Sonatype theo phiên bản Nexus/IQ Server đang dùng. Không suy ra mọi Nexus instance đều có IQ Server hoặc Repository Firewall.

## 2. Artifact repository thực hiện điều gì?

### 2.1. Vai trò của Nexus Repository

Nexus Repository là hệ thống quản lý artifact. Nó cung cấp repository theo format/giao thức để producer publish, consumer resolve/download, operator quản lý metadata/quyền và proxy cache từ upstream.

Các chức năng điển hình:

- Hosted repository nhận artifact nội bộ.
- Proxy repository truy cập và cache nội dung từ remote repository.
- Group repository tổng hợp member để client dùng một endpoint.
- Repository format cung cấp metadata/API phù hợp với Maven, npm, Docker, PyPI, NuGet, Raw và hệ sinh thái khác.
- Security/RBAC kiểm soát ai được đọc, upload, browse hoặc quản trị.
- Blob storage và database giữ nội dung cùng metadata.
- Logging/audit hỗ trợ điều tra truy cập và thay đổi.

### 2.2. Upload thành công không chứng minh điều gì?

Giả sử CI gửi một Maven JAR vào hosted và nhận HTTP 201/200:

~~~text
com.acme:payment-core:4.2.0
~~~

Điều đó không tự chứng minh JAR không có code dễ bị khai thác, dependency bắc cầu không có CVE, license tương thích, package không độc hại, source đến từ commit được duyệt, build dùng runner tin cậy hoặc phiên bản được phép triển khai production.

Nexus có thể ghi nhận component/asset và metadata/checksum. Đánh giá rủi ro dependency cần intelligence/scanner/policy; xác minh nguồn gốc cần provenance/signature; quyết định phát hành cần quality gate và promotion.

### 2.3. Storage, integrity và security là ba câu hỏi khác nhau

| Câu hỏi | Cơ chế phù hợp | Điều cơ chế đó không tự chứng minh |
| --- | --- | --- |
| File có được lưu và tải qua repository không? | Nexus Repository | File không có lỗ hổng |
| Bytes có khớp digest tham chiếu không? | SHA-256/checksum verification | Ai tạo file hoặc file an toàn |
| Artifact có gắn với signer/source không? | Chữ ký số, provenance, attestation | Mọi vulnerability đã được phát hiện |
| Component có CVE/license/policy violation không? | IQ Server/component intelligence/scanner | Artifact được build từ source tin cậy |
| Có được phép đưa vào proxy/build/release không? | Policy evaluation và enforcement | Toàn bộ rủi ro đã biến mất |
| Release candidate đã qua kiểm thử chưa? | Staging/build promotion và CI gates | Không có vulnerability chưa biết |

Một file có thể được Nexus lưu chính xác, checksum khớp và provenance hợp lệ nhưng vẫn có CVE nghiêm trọng. Không có mâu thuẫn: các kiểm soát trả lời các câu hỏi khác nhau.

## 3. Vulnerability scan, component analysis và policy evaluation

### 3.1. Vulnerability scanning

Vulnerability scan phân tích component hoặc ứng dụng để xác định dependency có lỗ hổng đã biết. Kết quả có thể gồm component identity/version, CVE/advisory, severity hoặc risk rating, phiên bản đã sửa, dependency trực tiếp hay bắc cầu và phạm vi ứng dụng chịu ảnh hưởng.

Kết quả phụ thuộc dữ liệu vulnerability, khả năng nhận diện component, dependency graph, phiên bản scanner và thời điểm đánh giá. Không scanner nào chứng minh phần mềm hoàn toàn không có lỗ hổng, nhất là zero-day hoặc component không nhận diện được.

### 3.2. Component intelligence rộng hơn CVE

Đánh giá supply chain có thể xét license, component bị cấm theo policy, namespace/package confusion, release integrity bất thường, component bị nhận diện có hành vi malicious, provenance/owner và trạng thái review. Vì vậy, vulnerability scan là một phần của component analysis, không phải tên gọi bao trùm mọi kiểm soát supply chain.

### 3.3. Policy evaluation

Policy chuyển thông tin component thành quyết định theo quy tắc tổ chức.

| Điều kiện | Action ví dụ |
| --- | --- |
| CVSS/risk vượt ngưỡng | Warn hoặc fail theo stage |
| License nằm trong danh sách cấm | Fail build/release |
| Component bị đánh dấu malicious | Quarantine/block |
| Integrity rating đang được điều tra | Quarantine hoặc review |
| Component chưa được nhận diện | Warn/fail theo risk appetite |
| Component có waiver hợp lệ | Cho phép trong phạm vi và thời hạn waiver |

Kết quả scan có finding không tự đồng nghĩa request đã bị chặn. Cần có policy, action, stage và integration thực thi quyết định.

### 3.4. Policy action chỉ có tác dụng khi integration xử lý

Policy action hướng dẫn công cụ tích hợp phản hồi. Warn có thể đánh dấu build unstable; fail có thể khiến pipeline dừng. Nếu plugin/API/script không nhận và xử lý kết quả evaluation, policy fail trong IQ Server chưa chắc tự làm job bên ngoài thất bại.

Kiểm tra evaluation, application/organization, stage, action, integration và exit code của job. Tham khảo [Sonatype Policy Actions](https://help.sonatype.com/en/policy-actions.html).

## 4. Repository Firewall: enforcement trên proxy repository

### 4.1. Repository Firewall bổ sung điều gì?

Repository Firewall tích hợp với Nexus Repository để đánh giá component khi dependency được truy cập qua proxy được bảo vệ. Theo cấu hình, component vi phạm policy có thể được quarantine để không được tải qua proxy đó cho tới khi được review/waive hoặc policy được giải quyết.

Nó không phải tên khác của repository storage. Nó dùng intelligence/policy và enforcement để kiểm soát component đi vào dependency flow.

Sonatype mô tả Repository Firewall cho Nexus Repository Pro/Pro+ và entitlement tương ứng; yêu cầu IQ Server/license và phiên bản tối thiểu khác nhau theo deployment. Bảng yêu cầu hiện hành nêu Pro+ self-hosted cần IQ Server 208+ và Nexus 3.97.0; Pro self-hosted có mốc khác và cần entitlement Firewall riêng. Kiểm tra bảng yêu cầu trước khi cấu hình. Tham khảo [Repository Firewall](https://help.sonatype.com/en/repository-firewall.html).

### 4.2. Luồng proxy được bảo vệ

~~~mermaid
flowchart TD
  C["Maven / npm / Docker client"] --> P["Nexus proxy repository"]
  P --> E["Repository Firewall / IQ policy"]
  E --> D{"Policy decision"}
  D -->|"Allowed"| U["Fetch/cache component"]
  U --> C
  D -->|"Violation"| Q["Quarantine component"]
  Q --> X["Client không download qua proxy"]
  Q --> R["Security review / waiver"]
  R --> A["Cho phép lại nếu được duyệt"]
~~~

Đây là luồng khái quát. Endpoint, thời điểm evaluate và response phụ thuộc format, Nexus/IQ version và cấu hình Capability/Quarantined.

### 4.3. Enforcement cần bật trên proxy

Theo best practices của Sonatype, enforcement là use case chính của Repository Firewall. IQ Server quản lý policy; capability cần được cấu hình và bật, đồng thời chọn tùy chọn Quarantined cho từng proxy repository cần bảo vệ.

Một triển khai có thể gồm:
1. Nexus kết nối IQ Server.
2. Firewall license/entitlement hợp lệ.
3. Chọn repository cần bảo vệ.
4. Định nghĩa policy trong IQ Server.
5. Bật enforcement/quarantine cho proxy.
6. Cấp service account tích hợp có quyền evaluate cần thiết.
7. Test component mới với kết quả policy đã biết.

Chỉ cài license hoặc kết nối IQ Server chưa chứng minh mọi proxy đã được bảo vệ. Kiểm tra từng repository.

### 4.4. Component mới và component đã tồn tại

Sonatype nêu khác biệt quan trọng:
- Component đã có trong repository khi bật Firewall được audit để tạo báo cáo rủi ro.
- Component mới vi phạm policy được quarantine theo cấu hình.
- Component hiện có không tự động bị quarantine chỉ vì audit phát hiện rủi ro mới.

Cách làm này tránh phá vỡ build đang phụ thuộc component cũ. Tuy nhiên, tổ chức phải có kế hoạch xử lý backlog vulnerability riêng; trạng thái đã audit không có nghĩa đã an toàn.

Tham khảo [Repository Firewall Best Practices](https://help.sonatype.com/en/repository-firewall-best-practices.html) và [Getting Started](https://help.sonatype.com/en/repository-firewall-getting-started.html).

### 4.5. Quarantine có ý nghĩa gì?

Khi component vi phạm open-source policy, Repository Firewall có thể đặt component vào quarantine. Component đang quarantine không được tải qua proxy repository được bảo vệ. Requester nhận lỗi và thông tin chi tiết; security team xem violation trên Firewall dashboard.

Quarantine không nhất thiết xóa component khỏi blob store hoặc làm biến mất metadata. Đây là trạng thái enforcement làm client không được phân phối component qua proxy theo policy.

Nếu component được xem xét và rủi ro được chấp nhận, security team có thể waiver violation theo quy trình để component được tải lại. Waiver cần lý do, owner, phạm vi, thời hạn/review và bằng chứng chấp thuận.

Tham khảo [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html).

## 5. Staging và Build Promotion: kiểm soát vòng đời release

### 5.1. Staging giải quyết bài toán khác

Staging giúp chuyển component giữa các hosted repository để quản lý release candidate theo giai đoạn:

~~~text
maven-incoming
    |
    v
maven-uat
    |
    v
maven-releases
~~~

Nexus Staging hỗ trợ tổ chức build thành nhóm logic, áp dụng rule cho build, kiểm soát visibility theo trạng thái và promote hoặc discard candidate. Tính năng chỉ có trong entitlement/edition được Sonatype hỗ trợ; không mặc định có trong mọi deployment.

Tham khảo [Sonatype Staging](https://help.sonatype.com/en/staging.html) và [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html).

### 5.2. Staging không phải vulnerability scanner

Staging trả lời artifact/build nào đang ở giai đoạn nào, build candidate nào đã test, batch nào có thể promote sang UAT/production và build không đạt có thể discard không.

Scanner/IQ policy trả lời component có CVE/license/policy violation, rủi ro có vượt ngưỡng và có cần fail, warn hoặc quarantine không.

Hai cơ chế bổ sung cho nhau. Build có thể qua unit test nhưng fail security gate. Component có policy evaluation pass vẫn có thể fail functional/integration test.

### 5.3. Quy trình release candidate

~~~mermaid
flowchart LR
  B["Build và test"] --> I["Hosted: incoming"]
  I --> V["Security / license / provenance checks"]
  V --> D{"Quality gates đạt?"}
  D -->|"Không"| X["Hold / remediation"]
  D -->|"Có"| U["Hosted: UAT"]
  U --> T["Acceptance tests"]
  T --> P{"Release approval?"}
  P -->|"Không"| X
  P -->|"Có"| R["Hosted: production releases"]
  R --> C["Consumer group / deployment"]
~~~

CI/CD hoặc release manager điều phối promotion. Nexus hỗ trợ di chuyển component/build giữa hosted repository; scanner, test runner và approval system phải được kết nối trong workflow.

### 5.4. Không dùng group làm staging destination mặc định

Group thường là endpoint đọc tổng hợp. Staging/promotion diễn ra giữa hosted repository theo tính năng và API được hỗ trợ. Không dùng group như một trạng thái release hoặc giả định upload/promotion qua group sẽ tạo lifecycle gate.

## 6. Kết hợp storage, scan và enforcement trong pipeline

### 6.1. Vòng đời artifact có nhiều gate

Một chuỗi cung ứng trưởng thành có thể gồm:
1. Source review và dependency declaration.
2. Dependency resolution từ proxy/repository được duyệt.
3. Component analysis và policy evaluation.
4. Build và test.
5. Kiểm tra artifact output, checksum, signature và provenance.
6. Publish vào incoming/staging hosted repository.
7. Scan/evaluate release candidate.
8. Promote qua UAT/release theo policy.
9. Deploy và continuous monitoring.
10. Theo dõi advisory mới và xử lý component đã phát hành.

Không phải mọi gate đều nằm trong Nexus. CI, source control, IQ Server, scanner, signing system, registry và deployment platform cùng tham gia.

### 6.2. Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
  SRC["Source control / dependency files"] --> CI["CI build runner"]
  CI --> PROXY["Nexus proxy/group"]
  PROXY --> FW["Repository Firewall / IQ"]
  FW -->|Allowed| DEP["Resolve dependencies"]
  FW -->|Quarantined| STOP["Stop download / review"]
  DEP --> BUILD["Build, test, scan"]
  BUILD --> IN["Nexus hosted incoming"]
  IN --> EVAL["IQ / policy evaluation"]
  EVAL -->|Fail| HOLD["Hold / remediate"]
  EVAL -->|Pass| STAGE["Staging / UAT"]
  STAGE --> PROMOTE["Promote to release hosted"]
  PROMOTE --> PROD["Consumer / deployment"]
~~~

### 6.3. Phân chia trách nhiệm

| Thành phần | Trách nhiệm chính |
| --- | --- |
| Nexus Repository | Lưu trữ, metadata, proxy/cache, access và phân phối |
| Repository Firewall | Enforcement/quarantine component mới trên proxy được bảo vệ |
| IQ Server | Component intelligence, policy, evaluation và reporting |
| CI/CD | Điều phối build/test/scan, xử lý action và dừng/promote |
| Signing/provenance service | Tạo/chứng minh digest, chữ ký và build provenance |
| Security team | Định nghĩa risk policy, review violation, waiver và remediation |
| Release manager | Approval, staging và promotion |
| Deployment platform | Lấy artifact từ endpoint/release được duyệt |

### 6.4. Tách endpoint và credential

Dependency consumer dùng read-only token cho group/proxy; publisher dùng credential chỉ upload vào incoming/hosted; staging automation có quyền tag/promote theo chức năng; Nexus-to-IQ integration dùng service account riêng; IQ policy administration thuộc security team; production deploy identity chỉ đọc release repository/group.

Không dùng Nexus admin cho mọi bước. Publisher không cần sửa policy Firewall; consumer read-only không cần promotion/delete.

## 7. Hiểu đúng các loại kiểm tra supply chain

### 7.1. Vulnerability scan không phải malware analysis toàn diện

Vulnerability intelligence nhận diện component/version có advisory đã biết. Một package có thể không có CVE được biết nhưng vẫn có hành vi độc hại; có CVE nhưng được chấp nhận tạm thời theo waiver; có license không phù hợp; hoặc bị gắn cờ integrity bất thường.

Sonatype mô tả Release Integrity nhằm nhận diện release đáng ngờ/độc hại bằng tín hiệu và phân tích riêng, không chỉ dựa CVE. Tham khảo [Release Integrity](https://help.sonatype.com/en/release-integrity.html).

### 7.2. SBOM không tự sửa hoặc chặn dependency

SBOM mô tả thành phần trong artifact/application. Nó hỗ trợ inventory, vulnerability matching và audit. Nhưng tạo SBOM không tự động cập nhật component lỗi, chặn download, chứng minh mọi dependency được nhận diện, chứng minh source build tin cậy hoặc làm pipeline fail nếu chưa tích hợp policy.

Cần đưa SBOM vào bước scan/evaluation và định nghĩa action cho kết quả.

### 7.3. Checksum không phải vulnerability scan

SHA-256 xác nhận file tải về khớp digest đã phê duyệt. Nếu component chứa CVE, checksum vẫn có thể khớp. Nếu attacker thay file và checksum cùng lúc trong cùng trust boundary, checksum sidecar không xác nhận publisher.

Dùng hash cho byte integrity; signature cho signer authenticity; provenance/attestation cho build origin/process; SBOM/component analysis cho inventory và risk; policy enforcement cho accept/block; staging cho release lifecycle.

### 7.4. TLS không thay artifact validation

TLS bảo vệ kết nối và danh tính endpoint theo certificate trust. Nó không phân tích code bên trong JAR, npm tarball hoặc container image. Package tải qua HTTPS hợp lệ vẫn có thể dễ bị khai thác.

## 8. Policy, severity và cách định nghĩa gate

### 8.1. Không phải mọi finding cần cùng action

| Finding | Build stage | Release stage | Proxy enforcement |
| --- | --- | --- | --- |
| Known malicious component | Fail | Fail | Quarantine/block |
| Critical exploitable vulnerability | Fail hoặc exception có kiểm soát | Fail | Block theo policy |
| High vulnerability có fix sẵn | Warn/fail theo risk | Không promote khi chưa xử lý | Tùy policy |
| Banned license | Fail | Fail | Quarantine nếu enforcement bật |
| Unknown component | Review/warn hoặc fail | Không promote nếu chưa xác minh | Có thể block unknown |
| Suspicious release integrity | Review/quarantine | Hold | Theo feature/policy |
| Low severity, no fix | Warn/track | Chấp nhận có thời hạn | Tùy policy |

Đây là ví dụ để thiết kế risk appetite, không phải cấu hình mặc định. Runtime exposure, exploitability, compensating control và khả năng nâng cấp quyết định action.

### 8.2. Stage và action phải khớp workflow

Sonatype IQ có các stage như Develop, Source, Build, Stage Release, Release và Operate. Action warn/fail được dùng bởi công cụ tích hợp để phản ứng; nếu không có integration đọc action, nó có thể không làm pipeline dừng.

Build có thể fail khi violation nghiêm trọng; Stage Release warn/fail theo tiêu chuẩn UAT; Release là hàng rào cuối trước production; Operate tích hợp deployment tool/script. Đối chiếu [Policy Actions](https://help.sonatype.com/en/policy-actions.html).

### 8.3. Quarantine và waiver

Quarantine tạm ngăn download qua proxy được bảo vệ. Waiver là quyết định có thẩm quyền cho phép violation trong phạm vi ghi nhận. Waiver không sửa component và không làm vulnerability biến mất.

Waiver cần component/violation cụ thể, application/repository/phạm vi, lý do, compensating controls, owner/approver, ngày hết hạn/review và kế hoạch upgrade/replace. Không waiver rộng toàn namespace chỉ để làm CI xanh.

## 9. Giới hạn cần hiểu trước khi bật enforcement

### 9.1. Existing components và backlog

Firewall audit component đã tồn tại để tạo risk report, nhưng best practices nói không nên xóa/quarantine toàn bộ component cũ ngay vì có thể làm hỏng ứng dụng đang phụ thuộc. Vì vậy cần backlog remediation riêng; phân biệt component mới với component tồn tại; không tuyên bố repository đã sạch chỉ vì proxy enforcement bật; và có thể cần portfolio scan để biết component nào đang dùng production.

### 9.2. Chỉ proxy được cấu hình mới có enforcement

Nếu chỉ bật Firewall trên một Maven proxy, điều đó không tự bảo vệ npm proxy khác, Docker proxy khác, hosted nhận file nội bộ, Raw repository, dependency tải trực tiếp từ Internet ngoài Nexus hoặc CI script dùng một index khác. Kiểm kê mọi đường dependency và cấu hình từng repository cần bảo vệ.

### 9.3. Quarantine chỉ ngăn phân phối qua proxy tương ứng

Nếu component bị quarantine trên proxy A, user có thể vẫn lấy được cùng component từ proxy B, hosted khác, cache client, mirror khác hoặc Internet nếu các đường đó chưa được kiểm soát.

Enforcement cần đi cùng source policy, network egress/credential control và kiểm thử đường vòng. Không coi quarantine tại một endpoint là chặn toàn hệ thống.

### 9.4. Scanner có giới hạn nhận diện

Artifact không có metadata component chuẩn; custom binary, nội dung Raw hoặc dependency thiếu manifest có thể không được đánh giá như Maven/npm component. Scanner phụ thuộc format, package metadata, SBOM và integration được hỗ trợ.

Đối với container image, cần scan image/OS packages/application dependencies bằng tooling phù hợp; chỉ bảo vệ Docker proxy không tự chứng minh toàn bộ image output do CI build đã được đánh giá.

## 10. Kiểm tra thực tế: xác nhận storage và enforcement khác nhau

### 10.1. Test storage độc lập

Tạo component lab vô hại và upload vào hosted. Kiểm tra HTTP status thành công, component/asset hiện trong Browse, client download được, SHA-256 hai phía khớp, identity đúng role và Nexus log ghi request. Kết quả chỉ xác nhận storage/access/distribution.

### 10.2. Test policy evaluation độc lập

Trong môi trường test có IQ Server:
1. Chọn application/organization phù hợp.
2. Xác định component mẫu có policy finding đã biết hoặc test case Sonatype cung cấp.
3. Chạy evaluation ở stage phù hợp.
4. Kiểm tra component identity, violation, severity, policy và action.
5. Xác nhận pipeline integration phản hồi đúng.

Không đưa malware thực vào production để thử; dùng test fixture/sandbox.

### 10.3. Test Repository Firewall enforcement

Trên proxy lab được cấp phép:
1. Xác nhận Nexus kết nối IQ Server.
2. Bật Firewall capability trên proxy test.
3. Bật tùy chọn Quarantined theo hướng dẫn.
4. Chọn policy có thể kiểm thử trong môi trường kiểm soát.
5. Request component mới thỏa điều kiện violation.
6. Quan sát request bị quarantine và client không download được qua proxy.
7. Kiểm tra Firewall dashboard/repository results.
8. Review/waive nếu test yêu cầu rồi xác nhận trạng thái cập nhật.

Không dùng component nguy hiểm thật hoặc thay đổi policy production chỉ để tạo demo.

### 10.4. Test existing component

Chuẩn bị component lab đã cache trước khi bật Firewall. Bật enforcement rồi chạy repository audit. Kiểm tra component hiện có được audit/báo finding trong khi component mới vi phạm bị quarantine theo cấu hình. Đây là test quan trọng để tránh hiểu sai phạm vi enforcement.

### 10.5. Test staging và promotion

Dùng hosted incoming, UAT và release lab:
1. Upload/tag build gồm nhiều component.
2. Chạy unit/integration/security gates.
3. Chỉ promote khi gate đạt.
4. Thử giữ build khi gate fail.
5. Xác nhận consumer chỉ đọc endpoint phù hợp.
6. Ghi build tag, repository nguồn/đích, approval và audit evidence.

Staging test chứng minh release lifecycle; nó không thay thế test Firewall/IQ.

## 11. Troubleshooting theo lớp chức năng

| Triệu chứng | Lớp cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| Upload thành công nhưng component có CVE | Storage khác scan | IQ evaluation/report và component identity |
| Scan có finding nhưng pipeline vẫn xanh | Policy action chưa được CI xử lý hoặc stage sai | Integration log, stage/action và exit code |
| Proxy tải được component vi phạm | Firewall capability/quarantine chưa bật, policy không match hoặc repo chưa bảo vệ | Proxy config, IQ policy, quarantine state |
| Existing vulnerable component vẫn tải được | Component cũ được audit nhưng không tự quarantine | Thời điểm cache/ingestion và repository results |
| Component mới không được đánh giá | Proxy chưa cấu hình hoặc IQ connectivity lỗi | Capability status, connection verification, logs |
| Client nhận lỗi nhưng không rõ violation | Diagnostic/error không hiển thị đủ | Request ID và Firewall dashboard |
| Waiver không mở component | Waiver sai scope, policy khác vẫn fail hoặc evaluation chưa cập nhật | Violation list, waiver scope, re-evaluation |
| Staging promote dù scan fail | Promotion job không phụ thuộc gate/action | Pipeline graph và promotion API |
| Artifact checksum đúng nhưng vẫn bị chặn | Hash và policy risk là hai vấn đề | Digest và component violation |
| Package đi vòng proxy | Client dùng index/registry khác hoặc direct Internet | Client verbose log, egress logs |
| IQ integration lỗi xác thực | Service account/permission/certificate sai | IQ setup và IQ logs |
| Repository audit quá lâu | Repository lớn hoặc evaluation load | Repository results, task timing, metrics |
| License violation không fail | License policy/action/stage chưa đúng | Policy constraints, stage/action |
| Docker image chạy dù proxy block dependency | Image/layer đã có trong local node cache | Clean node/pull test và image digest |

### 11.1. Runbook điều tra nhanh

1. Xác định component format, name, version và repository.
2. Xác định request đi qua hosted, proxy, group hay nguồn ngoài.
3. Kiểm tra artifact có tồn tại và tải được theo RBAC không.
4. Xác định có IQ Server/Repository Firewall entitlement không.
5. Kiểm tra proxy đó đã được Firewall capability bảo vệ chưa.
6. Kiểm tra policy, stage, action và violation.
7. Phân biệt component mới với component tồn tại.
8. Kiểm tra quarantine/waiver/re-evaluation state.
9. Kiểm tra CI integration có xử lý warn/fail không.
10. Kiểm tra cache client, mirror khác và direct Internet path.
11. Ghi evidence, owner, risk decision và remediation.

## 12. Thiết kế supply-chain controls nhiều lớp

| Giai đoạn | Kiểm soát | Mục đích |
| --- | --- | --- |
| Source | Review, branch protection, dependency review | Giảm nguồn đầu vào không tin cậy |
| Resolve | Nexus proxy/group và Repository Firewall | Kiểm soát component được kéo vào |
| Build | IQ evaluation, SCA, secret scan, tests | Đánh giá dependency và source/build |
| Package | SBOM, checksum, signature, provenance | Ghi nhận thành phần và nguồn gốc |
| Publish | Hosted staging repository, publisher RBAC | Kiểm soát nơi artifact được ghi |
| Promote | Staging/build promotion và approval | Chỉ đưa build đạt gate sang release |
| Deploy | Consumer read-only, digest pinning, policy | Chỉ triển khai artifact được duyệt |
| Operate | Continuous monitoring/advisory response | Xử lý rủi ro mới phát hiện |

Không có một gate duy nhất đủ bảo vệ: Firewall không thay source review; scanner không thay signature verification; hash không thay publisher authentication; staging không thay vulnerability policy; repository access control không thay malware analysis; SBOM không tự chặn dependency; continuous monitoring không thay kiểm tra trước deploy.

## 13. Bài thực hành: phân biệt ba cơ chế trên một release

### 13.1. Bối cảnh lab

Nexus lab có:

~~~text
maven-proxy-lab
maven-incoming-lab (hosted)
maven-uat-lab (hosted)
maven-releases-lab (hosted)
maven-public-lab (group)
~~~

Một CI pipeline build ứng dụng demo và resolve dependencies qua proxy/group. Lab có IQ Server/Repository Firewall entitlement nếu thực hành enforcement; nếu không, thực hiện phần storage/staging và mô phỏng policy gate bằng fixture, ghi rõ phần Firewall chưa thực hiện.

### 13.2. Phần A — Xác nhận storage

1. Resolve dependency test từ group.
2. Publish artifact demo vào incoming hosted.
3. Kiểm tra path, component metadata và asset.
4. Tải lại qua endpoint consumer.
5. So SHA-256 với build output.
6. Ghi Nexus logs và status.

Kết luận riêng: storage, metadata và byte integrity có hoạt động không?

### 13.3. Phần B — Xác nhận component evaluation

1. Kết nối Nexus với IQ Server theo hướng dẫn phiên bản.
2. Chọn repository/application phù hợp.
3. Chạy evaluation cho component test đã biết.
4. Ghi component identity, vulnerability/license/integrity findings.
5. Kiểm tra policy stage/action.
6. Kiểm tra CI nhận kết quả và phản ứng đúng.

Kết luận riêng: component có được đánh giá? Policy tạo action phù hợp? Pipeline có xử lý action không?

### 13.4. Phần C — Xác nhận proxy quarantine

Trong lab được kiểm soát:
1. Bật Firewall capability và Quarantined trên proxy test.
2. Chọn policy test có điều kiện violation đã biết.
3. Request component mới thỏa điều kiện.
4. Kiểm tra client không download được qua proxy.
5. Kiểm tra trạng thái quarantine/dashboard.
6. Ghi rõ component đã cache cũ hay được request mới.

Không dùng package độc hại thực, không đưa test artifact vào production proxy.

### 13.5. Phần D — Kiểm tra component đã tồn tại

1. Cache trước một component test.
2. Bật Firewall/enforcement.
3. Chạy audit repository.
4. Kiểm tra component cũ có báo cáo finding nhưng chưa tự quarantine không.
5. Request lại component và ghi hành vi.
6. So với component mới vi phạm được đưa vào sau khi enforcement hoạt động.

### 13.6. Phần E — Kiểm tra staging/promotion

1. Tag hoặc xác định build batch trong incoming.
2. Chạy unit/integration/security gate.
3. Khi gate fail, xác nhận pipeline không promote.
4. Khi gate pass, promote vào UAT.
5. Chạy acceptance test và approval.
6. Promote vào release hosted.
7. Xác nhận consumer group đọc được release.
8. Ghi build ID, source/target repository và approval.

### 13.7. Ma trận nghiệm thu

| Kiểm tra | Storage | IQ/policy | Firewall | Staging |
| --- | --- | --- | --- | --- |
| Upload artifact | Thành công theo RBAC | Không tự đánh giá chỉ vì upload | Không phải proxy intake test | Incoming hosted |
| Resolve dependency | Phân phối từ repo | Có thể evaluate | Quarantine nếu cấu hình | Không phải mục đích chính |
| CVE/license finding | Không phải storage | Evaluation/report | Policy có thể block/quarantine | Chỉ block nếu CI gate kết nối |
| Component mới vi phạm | Có thể tồn tại theo storage policy | Có violation | Có thể quarantine trên proxy bảo vệ | Không tự phát hiện CVE |
| Component cũ có violation | Vẫn có thể được lưu | Audit/evaluation | Không tự động quarantine theo best practice | Có thể hold theo process |
| Promote release | Repository movement | Policy gate từ integration | Không thay promotion | Promotion giữa hosted |
| Checksum | Metadata/hash | Không thay scan | Không thay scan | Có thể đưa vào release gate |
| Source provenance | Không tự chứng minh | Không tự chứng minh toàn bộ origin | Không tự chứng minh | Cần attestation |

### 13.8. Phiếu bằng chứng

~~~text
Nexus version/edition/deployment:
IQ Server version/license:
Repository name/type:
Firewall capability enabled:
Quarantined option enabled:
Component identity/format:
Component new or pre-existing:
Client request endpoint:
Storage status:
SHA-256 result:
IQ evaluation ID/stage:
Policy and violation:
Policy action:
Firewall quarantine state:
Client response:
CI exit code:
Staging build/tag:
Source and target hosted repositories:
Promotion approval:
Waiver/exception reference:
Nexus/IQ log references:
Known limitations:
Owner/reviewer:
~~~

## 14. Câu hỏi tự đánh giá

1. Nexus Repository đảm nhiệm nhiệm vụ nào trong chuỗi cung ứng artifact?
2. Vì sao HTTP 201 sau upload không chứng minh component an toàn?
3. SHA-256, chữ ký số và provenance trả lời câu hỏi khác nhau thế nào?
4. Vulnerability scan khác license policy và malicious component detection ở điểm nào?
5. IQ Server làm gì trong luồng policy evaluation?
6. Repository Firewall enforcement được cấu hình tại loại repository nào?
7. Vì sao component mới vi phạm có thể bị quarantine trong khi component đã tồn tại chỉ được audit?
8. Quarantine ngăn điều gì và không ngăn được đường vòng nào?
9. Policy fail có tự làm CI dừng nếu không có integration xử lý không?
10. Staging/Build Promotion khác vulnerability scanner ở nhiệm vụ nào?
11. Vì sao group repository không thay thế hosted staging repository?
12. Làm thế nào chứng minh pipeline thực sự chặn một component vi phạm?
13. Nếu artifact có checksum đúng nhưng có CVE nghiêm trọng, quyết định nên dựa trên cơ chế nào?
14. Vì sao bật Firewall trên một proxy không bảo vệ mọi nguồn dependency?
15. Những bằng chứng nào cần giữ khi waiver một policy violation?

**Tiêu chí hoàn thành:** người học phân biệt được lưu trữ/phân phối artifact với component analysis, vulnerability scanning, policy evaluation, proxy quarantine và staging/promotion; chỉ ra giới hạn của từng cơ chế; thiết kế pipeline gate phù hợp; và chứng minh bằng test/log rằng component vi phạm có hoặc không bị chặn đúng tại điểm kiểm soát đã cấu hình.
