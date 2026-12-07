# Quản lý ngoại lệ và xác minh khả năng theo phiên bản hoặc giấy phép

Một nhóm DevSecOps có thể đã kết nối **SonarQube** vào pipeline, nhìn thấy quality gate chuyển xanh sau khi một số vấn đề được đánh dấu **Accepted** hoặc **False positive**, rồi kết luận dự án đã an toàn. Kết luận ấy có thể sai theo hai cách: **Accepted** vẫn là vấn đề được thừa nhận nhưng chưa sửa; **False positive** chỉ phù hợp khi quy tắc phân tích thực sự kết luận sai về code. Tương tự, giao diện SonarQube hiển thị nút hoặc hướng dẫn cho một tính năng không có nghĩa license của instance hiện tại đã cấp quyền sử dụng tính năng đó.

Bài này thuộc chương **SAST với SonarQube**, mô-đun **DEVSECOPS_SAST_DAST**, với chủ đề **“Quản lý ngoại lệ và xác minh khả năng theo phiên bản hoặc giấy phép”**. Mục tiêu mô-đun là phân biệt **SAST/DAST**, kiểm chứng cảnh báo, hiểu vai trò **Semgrep, CodeQL, ZAP** và đưa các phép kiểm vào **CI/CD**. Trọng tâm ở đây là cách **quyết định, ghi nhận, phê duyệt, theo dõi và tái kiểm tra ngoại lệ** trong SonarQube; sau đó kiểm chứng chính xác **sản phẩm/edition/version/license/add-on/configuration** trước khi đặt một chức năng làm điều kiện bắt buộc của pipeline.

Ví dụ và đường dẫn tham chiếu ưu tiên **SonarQube Server 2026.1 LTA** cùng tài liệu **SonarQube Community Build** và bảng so sánh tính năng chính thức. Các tính năng, tên edition, đường dẫn giao diện, mặc định và quyền có thể thay đổi ở bản cập nhật khác. **Không suy đoán license của một instance cụ thể từ nội dung bài:** người vận hành phải kiểm bằng quyền được cấp và lưu bằng chứng từ instance đang dùng.

**Sau bài học, bạn có thể:**

- Phân biệt **issue**, **Security Hotspot**, **external issue** và **dependency risk** (nếu có add-on) để không dùng nhầm quy trình xử lý.
- Giải thích và sử dụng chính xác vòng đời **Open, Accepted, False positive, Fixed**; nhận biết **In sandbox** ở bản có cấu hình tính năng tương ứng.
- Phân biệt Security Hotspot **To review, Acknowledged, Fixed, Safe** với issue security vulnerability.
- Thiết kế **exception policy**: căn cứ kỹ thuật, chủ sở hữu, người phê duyệt, mức tác động, expiry, kiểm soát bù, kiểm lại khi code/rule/version thay đổi.
- Biết khi nào nên đánh dấu một issue, khi nào dùng **Quality Profile**, **Analysis Scope**, **rule+path exclusions** hoặc **NOSONAR**, và vì sao loại trừ quá rộng gây false negatives.
- Xác định tính năng nào thuộc **SonarQube Community Build**, **SonarQube Server Developer/Enterprise/Data Center**, **SonarQube Cloud** hoặc **Advanced Security add-on** bằng tài liệu đúng phiên bản và smoke test.
- Kiểm license thực tế qua **Administration → Configuration → License Manager**, gồm **edition, entitlement, LOC limit, expiry và additional features**.
- Thiết kế CI/CD để phân biệt **quality gate PASS**, **scan FAILED/INCOMPLETE**, **waiver đã phê duyệt** và **lỗ hổng chưa sửa**.
- Đối chiếu SonarQube với Semgrep/CodeQL và dùng ZAP/kiểm thử tích hợp để xác minh những cảnh báo liên quan runtime.

> **Giới hạn an toàn:** Chỉ xem xét source, scan logs và instance được phép truy cập. Không ghi license key, token, mật khẩu, source snippet chứa bí mật hoặc dữ liệu khách hàng vào wiki/ticket công khai. Không tự tạo bản quyền, tăng quota LOC, bật tính năng chưa được cấp phép hoặc tắt quy tắc bảo mật để làm pipeline xanh. Các lệnh và cấu hình là ví dụ phải được điều chỉnh trên sandbox trước khi dùng thật.

## 1. Vì sao ngoại lệ là một phần của an ninh, không chỉ là thao tác UI?

SonarQube quét code và phát hiện vấn đề theo **rule, language analyzer, Quality Profile và phạm vi phân tích**. Không phải mọi finding đều là một vulnerability có thể khai thác, nhưng cũng không phải mọi finding bị nhóm xem là “noise” đều là sai. Quyết định **không sửa** một vấn đề có thể xuất phát từ:

- **False positive kỹ thuật:** rule đã nhầm API/guard/dataflow hoặc code context.
- **Risk acceptance:** finding đúng nhưng nhóm có thẩm quyền cho phép hoãn/không sửa trong điều kiện cụ thể.
- **Security Hotspot review:** đoạn code cần đánh giá nhưng không nhất thiết là lỗ hổng.
- **Out of scope:** file generated, vendor code không được deploy hoặc tài nguyên ngoài phạm vi kiểm.
- **Compensating controls:** egress deny, gateway validation, feature flag, network isolation hoặc quyền thấp giảm rủi ro.
- **Duplicate:** nhiều công cụ báo cùng một root cause nhưng cần giữ provenance.
- **Scanner/analysis problem:** file không parse, build không chạy, rule bị tắt, license không đáp ứng; đây là **INCOMPLETE**, không phải ngoại lệ.
- **Feature unavailable:** edition/license không hỗ trợ quy trình; phải chọn phép kiểm thay thế, không giả “đã test”.

Một thao tác đổi trạng thái issue có thể làm **rating/quality gate thay đổi** mà không có dòng code nào được sửa. Do đó exception là **quyết định được quản trị**, cần người có thẩm quyền, ghi bằng chứng và có vòng đời.

### 1.1. Phân biệt ba câu hỏi

| Câu hỏi | Bằng chứng cần có | Ví dụ |
|---|---|---|
| **SonarQube có phát hiện đúng không?** | Rule, trace, mã/guard, framework semantics | SQL string thật ra là PreparedStatement bind |
| **Nếu đúng, rủi ro có được chấp nhận không?** | Impact, exposure, owner, kiểm soát bù, phê duyệt | Deprecated endpoint tạm tồn tại, đã chặn egress |
| **Công cụ có khả năng kiểm tình huống này không?** | Product/edition/version/license, rule active, coverage | Scan không có taint rule hoặc PR feature |

Trả lời sai một câu hỏi thường kéo theo quyết định ngoại lệ sai.

## 2. Vị trí SonarQube trong SAST/DAST và CI/CD

~~~mermaid
flowchart LR
    CODE["Source / build / tests"] --> SQ["SonarQube SAST + code quality"]
    SQ --> ISSUE["Issue + Security Hotspot"]
    CODE --> SC["Semgrep / CodeQL bổ sung"]
    SC --> ISSUE
    APP["Ứng dụng chạy trong sandbox"] --> ZAP["ZAP DAST + security tests"]
    ZAP --> TRIAGE["Runtime evidence"]
    ISSUE --> REVIEW["Triage + exception governance"]
    TRIAGE --> REVIEW
    REVIEW --> GATE["Quality gate + independent policy"]
    GATE --> PIPE["CI/CD merge/release decision"]
~~~

- **SonarQube:** phân tích tĩnh code, quality issues, security issues/hotspots, Quality Profiles và Quality Gates; phạm vi theo engine/version/license.
- **Semgrep/CodeQL:** SAST bổ trợ theo pattern/taint/dataflow query. Những kết quả này có thể được đưa vào báo cáo chung nhưng không tự đồng bộ trạng thái từng nơi.
- **ZAP:** DAST gửi request tới ứng dụng thực sự chạy; phải có scope, auth, test data và kiểm side effects.
- **Security integration tests:** xác minh quyền tenant, state transitions hoặc hành vi nghiệp vụ mà một rule SAST/DAST generic khó kết luận.

**Quality gate xanh của SonarQube không chứng minh ZAP đã quét đúng API, cũng không chứng minh mọi alerts của Semgrep/CodeQL được sửa.** Một release policy phải định nghĩa rõ các lớp kiểm bắt buộc.

## 3. Nhận diện sản phẩm: SonarQube nào đang được nói tới?

Tên **SonarQube** trong tài liệu, cuộc họp hoặc ảnh chụp màn hình có thể chỉ các sản phẩm và gói khác nhau.

| Sản phẩm | Cách triển khai và giấy phép | Điều cần ghi trước khi kết luận |
|---|---|---|
| **SonarQube Community Build** | Bản tự triển khai/community, tài liệu riêng | Release/build hiện hành; feature table của Community Build |
| **SonarQube Server** | Self-managed, commercial editions **Developer, Enterprise, Data Center** | Server version, edition, LOC, activation, add-ons |
| **SonarQube Cloud** | SaaS, plans khác Server, quản lý entitlement theo tổ chức | Plan, region, organization settings, docs Cloud |
| **SonarQube for IDE** | Plugin tại IDE (tên trước đây SonarLint) | Extension version, connected mode, server sync |

**Không dùng bảng giá Cloud để suy quyền Server**, không dùng bài viết SonarQube 9.x để kết luận Community Build 2026 và không suy “SonarQube Enterprise” đồng nghĩa tổ chức đã mua **Advanced Security add-on**.

### 3.1. Bộ khóa nhận diện trước khi thử tính năng

~~~yaml
# Hồ sơ minh họa cho quản trị; không phải response API SonarQube.
product: SonarQube Server
version: "2026.1 LTA"
edition: "Enterprise"
licenseType: "evaluation"          # Giả lập, không phải quyền thật
licenseExpiry: "YYYY-MM-DD"
licensedLOC: "record-from-admin"
actualLOC: "record-from-admin"
additionalEntitlements:
  advancedSecurity: "CHECK_ACTUAL_LICENSE"
instanceMode: "MQR-or-Standard"
projectKey: "orders-api"
sourceCommit: "record-SHA"
requiredCapability: "PR analysis and approved security rules"
evidenceOwner: "platform-security"
~~~

Tất cả giá trị trong mẫu đều là **placeholder**. Không tự lưu hoặc chia sẻ license key. Đối với SonarQube Cloud, không có giả định license page và edition giống Server.

## 4. Issues, Security Hotspots và dependency risks không phải một loại

**Issue** là kết quả phân tích vi phạm rule; tùy **instance mode** có tên loại và mức độ khác nhau. Một **Security Hotspot** là điểm code nhạy cảm cần người review để xác định phải làm gì. Nếu có add-on **Advanced Security**, nhóm có thể còn thấy **Dependency Risks** từ SCA, có workflow riêng.

| Đối tượng | Ý nghĩa | Trạng thái thường gặp | Không được kết luận |
|---|---|---|---|
| **Security issue/vulnerability** | Công cụ đã chỉ ra một vấn đề bảo mật theo rule | Open, Accepted, False positive, Fixed, có thể In sandbox | “High” tự chứng minh exploit |
| **Bug / reliability issue** | Lỗi có khả năng gây hành vi sai | Các trạng thái issue | Không tự là CVE |
| **Code smell / maintainability** | Vấn đề maintainability | Các trạng thái issue | Không tự là lỗ hổng |
| **Security Hotspot** | Đoạn code cần security review | To review, Acknowledged, Fixed, Safe | Không phải vulnerability confirmed |
| **External issue** | Kết quả công cụ khác nhập vào SonarQube | Xử lý trong SonarQube tùy hỗ trợ | Không tự đồng bộ trạng thái về origin tool |
| **Dependency risk / SCA** | Rủi ro package/version/license khi entitlement phù hợp | Workflow riêng | Không tự là SAST source-to-sink |

Ví dụ: sử dụng cookie flag thiếu Secure có thể là **Security Hotspot** cần xem hệ thống dùng HTTP/HTTPS và lớp bảo vệ. Raw SQL concatenation từ input chưa tin có thể tạo **Security issue** cần sửa; muốn xác minh có thể đọc dataflow và chạy integration test. Dependency CVE thuộc thư viện khác bản chất với raw SQL trong source.

### 4.1. Standard Experience và MQR khác tên gọi

**Standard Experience** thường trình bày **Bug / Vulnerability / Code Smell** với severity thang **Blocker, Critical, Major, Minor, Info**. **Multi-Quality Rule (MQR) mode** trình bày tác động lên **Security, Reliability, Maintainability** với thang như **Blocker, High, Medium, Low, Info**. Một rule có thể ảnh hưởng nhiều software qualities.

Khi chụp evidence hoặc tự động lọc API/report, ghi **instance mode và metric key**. Không lấy tên severity “Critical” ở Standard Experience để so trực tiếp với “High” ở MQR mà không có mapping do policy duyệt.

### 4.2. Hotspot review priority khác vulnerability severity

Security Hotspots có **review priority** để xếp thứ tự cần xem, không tự mang severity kết luận lỗ hổng. Do đó một hotspot priority cao cần được review sớm, nhưng chưa chứng minh được CVSS cao hoặc exploitability.

## 5. Issue lifecycle: Open, Accepted, False positive, Fixed

Theo tài liệu SonarQube Server 2026.1 LTA, những trạng thái chính:

| Trạng thái | Tạo/chuyển bởi | Ý nghĩa kỹ thuật | Tác động đến report/gate |
|---|---|---|---|
| **Open** | Scan tạo hoặc reviewer reopen | Issue đang cần xử lý | Thường tham gia vào metrics/gate theo cấu hình |
| **Accepted** | Người có quyền chấp nhận | Vấn đề được thừa nhận, có thể hoãn/không sửa | Được loại khỏi ratings/quality reports tương ứng |
| **False positive** | Người có quyền quyết định analyzer sai | Finding không hợp lệ trong context | Được loại khỏi ratings/quality reports tương ứng |
| **Fixed** | SonarQube gán qua phân tích sau khi issue không còn được phát hiện | Analyzer không còn thấy vấn đề | Cần kiểm reason thực để khẳng định sửa đúng |
| **In sandbox** | Tự động nếu Sandbox feature bật và issue từ update thỏa rule | Issue được giữ để triage, tránh đảo gate đột ngột | Không tính vào measures/gate trong sandbox |

**Accepted không đồng nghĩa Fixed. False positive không phải risk acceptance.** Một issue được đánh dấu **Fixed** do analyzer không còn thấy cũng không tự đủ để xác minh bản sửa, vì code/rule/analysis scope có thể đã thay đổi.

### 5.1. Sơ đồ quyết định trạng thái issue

~~~mermaid
flowchart TD
    NEW["New finding: Open"] --> REVIEW{"Independent technical review"}
    REVIEW -- "Analyzer mistaken" --> FP["False positive + reason"]
    REVIEW -- "Valid, remediation implemented" --> CODE["Fix code + tests"]
    CODE --> SCAN["Rescan exact build"]
    SCAN --> FIX["Fixed if not detected"]
    REVIEW -- "Valid, defer with approval" --> ACC["Accepted + external waiver record"]
    REVIEW -- "Inconclusive" --> OPEN["Remain Open; request evidence"]
    FP --> REOPEN["Reopen if context/rules change"]
    ACC --> REOPEN
    REOPEN --> REVIEW
~~~

### 5.2. Vì sao Accepted có thể làm số liệu đẹp giả?

SonarQube loại Accepted khỏi một số ratings/quality measures; nếu 20 issues thực bị chuyển sang Accepted, dự án có thể cải thiện quality gate mà **chưa có một dòng code nào thay đổi**. Tổ chức cần quản trị Accepted bên ngoài trạng thái UI: hạn duyệt, người chấp thuận, residual risk, hệ thống chịu tác động và lịch kiểm lại.

### 5.3. “False positive” phải có chứng cứ phản bác

Ví dụ rule cảnh báo SQLi vì biến userInput tới method executeQuery, nhưng code thật dùng **PreparedStatement** và không nối giá trị vào SQL template. Cần xác minh overload/type, parameter binding, framework semantics và code path. Chỉ khi finding là nhận diện sai thì mới đánh dấu False positive.

### 5.4. Fixed qua rescan phải được giải thích

Nếu một issue tự chuyển Fixed vì file bị loại khỏi phân tích, rule bị tắt, dependency analyzer mất khả năng parse hoặc nguồn code thay đổi vị trí, đó chưa chắc là remediation. Đóng ticket chỉ sau **diff review + scanner health + regression test** và build/source version đúng.

## 6. Vòng đời riêng của Security Hotspot

Không dùng menu **False positive/Accepted** của security issues để quyết định một Security Hotspot. SonarQube Server 2026.1 mô tả các trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **To review** | Chưa được security review đầy đủ | Assign reviewer và xem context/risk |
| **Acknowledged** | Đã xem nhưng còn quyết định hoặc sửa chữa | Theo dõi owner/deadline; chưa mặc định an toàn |
| **Fixed** | Người review đã áp dụng biện pháp sửa | Kiểm source diff và rerun |
| **Safe** | Đã review, kết luận không cần đổi code theo context/bảo vệ | Ghi bằng chứng về controls và scope |

Một hotspot có thể là **Safe** do hệ thống có bảo vệ mạnh hơn tương ứng; nó không nên được xử lý như “rule phát hiện nhầm”. Nếu risk posture thay đổi, phải review lại.

### 6.1. Hotspot reviewed rating có giới hạn

Các trạng thái **Acknowledged, Fixed, Safe** được coi là “reviewed” trong metric Security Hotspots Reviewed. Vì vậy **100% reviewed** chứng minh các hotspot đã được đưa qua workflow, **không** chứng minh 100% đoạn code nhạy cảm đã được sửa; **Acknowledged** có thể còn việc pending.

### 6.2. Quy trình review theo SonarQube

1. Đọc **What's the risk?** của hotspot rule.
2. Xem **Assess the risk / Ask Yourself Whether** để xác định điều kiện ứng dụng.
3. Xem **How can I fix it?** và mitigations được khuyến nghị.
4. Kiểm code/config/deployment đúng commit và môi trường.
5. Nếu cần sửa, tạo PR và security tests.
6. Nếu an toàn theo context, ghi rõ control/evidence và đặt Safe.
7. Nếu đang xử lý, dùng Acknowledged với owner và due date.
8. Sau nâng cấp framework/gateway/ruleset, kiểm lại hotspot đã đánh dấu Safe.

**Hotspot Safe không được dùng làm “nút bỏ qua bảo mật hàng loạt”.** Reviewer phải có quyền và bằng chứng.

## 7. Quyền thao tác: tách người phát hiện, người review, người duyệt

SonarQube Server ghi nhận các quyền dự án như **Browse Project**, **See Source Code**, **Administer Issues**, **Administer Security Hotspots**, **Execute Analysis**, **Administer Project**. Với private project, quyền Browse/See Source cần thiết để nhìn thấy những dữ liệu tương ứng.

| Vai trò quy trình | Quyền thường cần | Không tự được phép làm |
|---|---|---|
| Developer | Browse, xem issue, sửa code, chạy scan theo policy | Tự chấp nhận risk nghiêm trọng nếu chưa được ủy quyền |
| AppSec reviewer | Browse, code access, được phân quyền triage | Tắt toàn bộ quality gate hoặc license |
| Administer Issues | Có thể **Accept**, **False positive** và reopen issues theo UI | Không tương đương quyền chấp nhận mọi rủi ro tổ chức |
| Administer Security Hotspots | Thay đổi trạng thái hotspot | Không đồng nghĩa Administer System |
| Project admin | Cấu hình Quality Profile/Analysis Scope theo khả năng phân quyền | Không nên bypass review chỉ vì có quyền UI |
| System/license admin | Xem/quản lý edition/license và instance settings | Không công bố license key hoặc secrets |
| Risk owner/approver | Quyết định theo governance đã duyệt | Không bắt buộc cùng người bấm nút SonarQube |

### 7.1. Separation of duties

Đối với vấn đề ảnh hưởng dữ liệu khách hàng hoặc quyền cao, đề xuất:

- Developer giải thích code và proposed mitigation.
- AppSec xác nhận finding đúng/sai, mức risk, exposure.
- Risk owner có thẩm quyền duyệt ngoại lệ và thời hạn.
- Người được phân quyền Administer Issues cập nhật trạng thái.
- Reviewer khác hoặc kiểm toán có thể đọc activity/evidence.

Một người có **UI permission** không mặc định có **business approval authority** để Accept mọi vulnerability.

### 7.2. Audit của thay đổi trạng thái

SonarQube cung cấp **Activity/comments**, còn nhu cầu theo dõi waiver có thể yêu cầu ticket/risk register riêng, webhook/API và audit logs tùy edition. Không mặc định mọi lần đổi trạng thái nằm trong một audit log không thể thay đổi; dùng hệ thống ghi chép ngoài SonarQube với quyền phù hợp nếu tổ chức yêu cầu.

## 8. Chính sách ngoại lệ: chỉ bấm nút sau khi quyết định phân loại

Đề xuất phân loại điều hành độc lập với trạng thái UI:

| Phân loại nội bộ | SonarQube action | Tiêu chí |
|---|---|---|
| **CONFIRMED_NEEDS_FIX** | Giữ Open | Có căn cứ code/security impact |
| **CONFIRMED_FIXED** | Sửa code, rescan → Fixed | Có regression evidence |
| **FALSE_POSITIVE_VERIFIED** | False positive | Analyzer sai, bằng chứng rõ |
| **RISK_ACCEPTED_TEMPORARY** | Accepted + ticket ngoài hệ thống | Rủi ro thật, approval/expiry/controls |
| **RISK_ACCEPTED_PERMANENT_REVIEWABLE** | Accepted + quyết định dài hạn có review cadence | Không đồng nghĩa không cần tái xét |
| **HOTSPOT_SAFE_VERIFIED** | Hotspot Safe | Review context đầy đủ |
| **HOTSPOT_PENDING** | Hotspot Acknowledged/To review | Còn việc, có owner |
| **OUT_OF_SCOPE_BY_DESIGN** | Có thể adjust scope sau approval | File/artefact thật sự ngoài scan/deploy |
| **SCANNER_INCOMPLETE** | Không suppress issue; sửa scanning | Không đủ bằng chứng |
| **DUPLICATE_CROSS_TOOL** | Ghi correlation ở ticket | Vẫn giữ source findings/provenance |
| **FEATURE_UNAVAILABLE** | Không nói đã kiểm; tạo compensating test | Thiếu license/version/config |

### 8.1. Những nhầm lẫn nguy hiểm

- Gọi một vulnerability **false positive** vì “exploit khó” → sai: khả năng khai thác thấp không làm analyzer sai.
- Gọi **Accepted** là “fixed by compensating control” nhưng control chưa kiểm → sai: rủi ro còn.
- Gọi **Safe hotspot** do “priority thấp” → sai: phải review context.
- Đánh dấu **Fixed** bằng cách không scan file nữa → không phải remediation verified.
- Ghi **0 vulnerabilities** khi thiếu language analyzer/rule pack → là coverage gap.
- Đánh dấu mọi cảnh báo từ external tool trong SonarQube thành FP rồi tưởng nguồn tool cũng đã triage → trạng thái không tự đồng bộ.

## 9. Decision tree khi review security issue

~~~mermaid
flowchart TD
    A["SonarQube issue mới"] --> B{"Scan complete, rule active, source đúng?"}
    B -- "Không" --> X["INCOMPLETE: fix scanner"]
    B -- "Có" --> C["Đọc code, dataflow và context"]
    C --> D{"Analyzer nhầm API/guard/path?"}
    D -- "Có bằng chứng" --> FP["False positive + evidence"]
    D -- "Chưa rõ" --> U["Giữ Open, thu thêm bằng chứng"]
    D -- "Không" --> E{"Có thể sửa root cause ngay?"}
    E -- "Có" --> FIX["Code fix, tests, rescan"]
    E -- "Chưa" --> R{"Risk owner chấp thuận, controls verified?"}
    R -- "Có" --> ACC["Accepted + waiver có expiry"]
    R -- "Không" --> O["Giữ Open, escalate"]
    ACC --> REV["Review khi expiry, upgrade, code change"]
    FP --> REV
    REV --> C
~~~

Không xây workflow theo mục tiêu "đạt Quality Gate bằng mọi giá". Hãy định nghĩa **điều kiện review/reopen** ngay từ đầu, vì một kết luận hôm nay có thể sai sau khi code, routing, rule hoặc mạng thay đổi.

### 9.1. Năm loại bằng chứng

1. **Kỹ thuật:** rule key, primary/secondary locations, source-to-sink trace, guard, type/overload, code path.
2. **Runtime:** build đã deploy, route/feature flag/role/tenant, reachable resource, ingress và network egress.
3. **Impact:** dữ liệu, quyền service, khả năng khai thác và hậu quả đến confidentiality/integrity/availability.
4. **Kiểm soát bù:** egress deny, gateway validation, identity/tenant guard, tests xác minh trên sandbox.
5. **Governance:** owner, approver, decision, date, expiry, trigger review và remediation ticket.

Không để issue comment chứa JWT, credential, raw PII hay câu lệnh tương tác production. Đưa evidence vào kho có ACL và reference giới hạn quyền.

### 9.2. Khi nào không được gọi False positive?

Nếu dataflow source→sink thật nhưng bị chặn bởi firewall, WAF, mTLS hay feature flag, analyzer có thể **đúng về code**. Network control làm giảm rủi ro khai thác, không tự biến finding thành sai. Ghi **Accepted** nếu policy cho phép sau phê duyệt, hoặc giữ Open cho đến khi sửa.

### 9.3. Khi nào chưa nên Accepted?

- Chưa có người đủ thẩm quyền phê duyệt.
- Chưa biết data/exposure và residual risk.
- Compensating control chỉ được tuyên bố mà chưa kiểm.
- Chưa xác định ngày review/expiry hoặc lý do dài hạn.
- Compliance policy không cho waiver ở mức rủi ro này.
- Scan bản thân chưa hoàn chỉnh, tool không biết language/rule.
- Chỉ muốn gate xanh mà không có kế hoạch sửa.

## 10. Hồ sơ ngoại lệ ngoài UI SonarQube

SonarQube có trạng thái, bình luận và lịch sử hoạt động của issue, nhưng nhiều tổ chức cần **risk register/ticket** để quản lý thời hạn phê duyệt và trách nhiệm. Một mẫu bản ghi giả:

~~~yaml
# Internal waiver document, NOT a SonarQube REST API payload.
exceptionId: "APPSEC-EX-2026-0142"
product: "SonarQube Server"
instanceVersion: "2026.1 LTA"
editionAtDecision: "Developer"
projectKey: "billing-api"
branch: "main"
issueKey: "DEMO-ISSUE"
ruleKey: "java:SXXXX"
classification: "RISK_ACCEPTED_TEMPORARY"
sonarStatus: "Accepted"
sourceCommit: "demo-commit-SHA"
sourceBuild: "demo-build-digest"
risk:
  weakness: "User-controlled outbound HTTP destination"
  impact: "Access unintended destinations if controls fail"
  exposure: "Preview worker, non-public endpoint"
  residualRisk: "Medium, reviewed under company policy"
mitigations:
  - "Outbound proxy allowlist tested with internal stub"
  - "Default-deny egress in dedicated namespace"
  - "Service identity with limited permissions"
approval:
  requestedBy: "billing-team"
  technicalReviewer: "appsec-reviewer"
  approvedBy: "authorized-risk-owner"
  approvedAt: "2026-12-07"
  expiresAt: "2027-01-07"
  reviewTriggers:
    - "Network or redirect policy changes"
    - "New public endpoint or higher privilege"
    - "New analyzer version or rule model"
followUp:
  ticket: "APPSEC-142"
  evidenceRef: "restricted-evidence://APPSEC-142"
  plan: "Replace arbitrary URL with server-owned destination mapping"
~~~

Đây là **data fixture**, không phải instance thật. Không đưa license key vào hồ sơ. Nếu trạng thái **False positive**, hồ sơ phải chứng minh **analyzer nhầm**; không dùng cùng mẫu risk acceptance để đổi nhãn.

### 10.1. Bằng chứng false positive cụ thể

~~~text
Issue: [SonarQube key]
Build/SHA: [...]
Rule and engine: [...]
Rule claim: request value influences SQL syntax
Actual code: static SQL template, values only bound by JDBC
Dataflow trace: reviewed all paths to the sink
Validation: JUnit test with legitimate apostrophe-containing value
Decision: False positive for this particular issue context
Scope: issue key only, not all SQL injection alerts
Reviewer/date: [...]
Review on: library upgrade, query builder refactor, new evidence
~~~

Một đoạn code dùng **PreparedStatement** không tự là an toàn nếu SQL template **đã bị nối input trước khi prepare**. Phải xem data đi vào **SQL syntax** hay chỉ **parameter value**.

### 10.2. Bình luận Accepted mẫu

~~~text
Decision: Accepted — time-boxed exception; NOT a code fix.
Reason: confirmed weakness remains on restricted endpoint.
Compensating controls verified: [restricted evidence link].
Risk approver: [authorized role]; Owner: [team].
Expiry: [YYYY-MM-DD]; Action: [ticket].
Reopen if controls, exposure, code, or analyzer change.
~~~

## 11. Ví dụ A: False positive có chứng cứ về SQL API

Một rule cho rằng code nhập từ HTTP vào raw SQL, nhưng ứng dụng thật dùng SQL template cố định:

~~~java
String code = request.getParameter("code");
String sql = "SELECT id FROM orders WHERE code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, code);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
~~~

Nếu trace chỉ tới SQL string trên mà chưa hiểu JDBC parameter binding thì có thể là **false positive**. Tuy nhiên phải kiểm mọi call path, API wrapper, overload và template construction.

### 11.1. Positive và negative control

~~~java
// This is a candidate unsafe use, despite the class name PreparedStatement.
String code = request.getParameter("code");
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.executeQuery();

// Parameter binding keeps values separate from SQL syntax.
PreparedStatement safePs = connection.prepareStatement(
    "SELECT id FROM orders WHERE code = ?");
safePs.setString(1, code);
safePs.executeQuery();
~~~

Chỉ khi **source-to-SQL syntax** của issue thật sự bị analyzer suy sai thì mới chọn False positive. Không dùng "PreparedStatement đã xuất hiện" làm căn cứ duy nhất.

### 11.2. Các bằng chứng tối thiểu

- Rule, source/sink path và code đúng commit.
- SQL string thực sự cố định hoặc only approved literal fragments.
- Các value được bind đúng indices/types.
- Dynamic identifiers (ORDER BY, table names) nếu có được allowlist.
- Integration test trên DB dialect phù hợp.
- AppSec reviewer xác nhận context, không chỉ developer tự giải thích.

## 12. Ví dụ B: Accepted cho SSRF có giảm thiểu

Một worker nhận user-controllable URL rồi gọi HTTP client:

~~~java
String url = jobPayload.downloadUrl();
String body = restTemplate.getForObject(url, String.class);
~~~

Nếu finding của SonarQube chỉ ra source→HTTP client URL thật, đừng đánh False positive chỉ vì service đang có outbound proxy deny. Khi team chưa thể thay đổi design, có thể đề xuất **Accepted tạm thời** nếu:

1. Rủi ro và data classification được đánh giá.
2. Network deny/allowlist đã được test bằng **internal sink giả**, không bằng production metadata.
3. Redirect, DNS, port, connect-time behavior được kiểm.
4. Quyền service và token forwarding được giới hạn.
5. Risk owner đã phê duyệt theo policy.
6. Waiver có expiry, review triggers và remediation ticket.
7. Quality gate được bổ sung kiểm soát outside SonarQube để theo dõi số lượng Accepted.

**Accepted có thể thay quality metrics mà không sửa code.** Rủi ro source→sink vẫn tồn tại, dù control đang giảm exposure. Nếu control bị tháo, vấn đề phải reopen/escalate.

### 12.1. Trường hợp không đủ điều kiện Accepted

Nếu workload có production cloud secrets, egress internet không giới hạn và có thể truy cập admin/metadata endpoint, câu "chỉ dùng nội bộ" không phải một kiểm soát được xác minh. Dừng release hoặc escalations theo policy, không chấp nhận tùy tiện.

## 13. Ví dụ C: Security Hotspot review thành Safe hoặc Fixed

Một hotspot có thể yêu cầu xem bảo vệ cookie. Ví dụ ứng dụng tạo cookie:

~~~java
ResponseCookie cookie = ResponseCookie.from("theme", "light")
    .httpOnly(true)
    .path("/")
    .build();
~~~

Reviewer cần biết cookie **chứa gì**, có đi qua HTTPS không và liệu thiếu **Secure** có ảnh hưởng security context. Cookie session/auth khác với cookie giao diện không nhạy cảm; phân tích ở đúng **ingress/browser**, không chỉ ở service localhost.

### 13.1. Evidence cần trước khi Safe

- Cookie chứa identity/session/authorization hay chỉ preference?
- Có thể được browser gửi qua HTTP không? HSTS và downgrade protections ra sao?
- Gateway/CDN có thêm/đổi flags không? Đã đo response cuối chưa?
- SameSite, HttpOnly, Secure, Path/Domain có phù hợp loại cookie?
- Tài khoản nào, role nào và môi trường nào chịu ảnh hưởng?
- Có xác nhận với browser/DAST trong môi trường được phép?
- Khi nào phải review lại sau edge/cookie logic changes?

**Không cho mọi missing-cookie-flag hotspot vào Safe chỉ vì domain production dùng HTTPS.** Nếu là session cookie và thiếu bảo vệ, sửa code/config có thể là lựa chọn phù hợp hơn.

### 13.2. So trạng thái hotspot

- **To review:** chưa có security assessment.
- **Acknowledged:** đã review, cần xử lý tiếp; được tính “reviewed” nhưng chưa là sửa.
- **Fixed:** đã áp dụng fix, cần kiểm build/runtime.
- **Safe:** xác nhận context/bảo vệ làm việc thay đổi không cần thiết; ghi evidence.

Không dùng Hotspot Safe làm đường vòng đánh dấu một **security issue confirmed** thành không có rủi ro.

## 14. Thao tác đổi trạng thái issue trong SonarQube Server

Theo tài liệu **SonarQube Server 2026.1 LTA**, người có **Administer Issues** có thể Accept/False positive/reopen một issue. Tên nút/đường dẫn UI có thể thay đổi theo version và experience mode.

### 14.1. Mark False positive từng issue

1. Truy cập đúng instance, project, branch hoặc PR.
2. Mở **Issues**, lọc rule/status/branch và xác minh source SHA.
3. Đọc message, source/sink path và context của analyzer.
4. Thu bằng chứng vì sao finding thực sự **sai**.
5. Trong issue card chọn **Open → False positive**, điền comment.
6. Lưu thay đổi (tài liệu UI dùng hành động **Resolve**).
7. Kiểm Activity/history và rating/gate sau thay đổi.
8. Gắn link evidence và trigger review lại.

### 14.2. Accept issue theo risk policy

1. Xác nhận issue thật sự tồn tại trong code; biết deployment/impact.
2. Thu kiểm soát bù có bằng chứng; đánh residual risk.
3. Lấy approval của risk owner theo compliance/risk appetite.
4. Trên issue card chọn **Open → Accept**, thêm rationale/ticket.
5. Xác nhận status Accepted, owner và expiry ở risk register.
6. Kiểm gate/metrics thay đổi, báo cáo rằng code vẫn chưa sửa.
7. Theo dõi remediation; không tự gọi Accepted là Fixed.

### 14.3. Reopen khi context đổi

Accepted/False positive có thể chuyển lại **Open** khi waiver hết hạn, rule mới nhận diện đường nguy hiểm, library update, code guard bị gỡ, endpoint public hoặc network control thay đổi. Lưu lý do và reviewer mới.

### 14.4. Bulk change cần kiểm chặt hơn thao tác đơn lẻ

SonarQube cho phép lọc và thay status/assignee/tags của nhiều issues. **Bulk Accept/FP** có blast radius lớn:

- Xuất danh sách issue keys, rule keys, affected projects trước thay đổi.
- Không trộn code smell với security vulnerability khi chưa review.
- Có reviewer/approver cho bulk decision.
- Ghi snapshot count và quality gate trước–sau.
- Kiểm vài positive controls không bị loại nhầm.
- Có khả năng reopen và rollback nếu thay đổi trái policy.

## 15. Phân quyền UI không đồng nghĩa phê duyệt rủi ro

| Thao tác | Permission SonarQube | Yêu cầu nội bộ |
|---|---|---|
| Xem private project | Browse Project | Được quyền truy cập project |
| Xem source private | Browse + See Source Code | Bảo mật code |
| Accept issue | Administer Issues | Approval risk owner nếu finding thật |
| False positive issue | Administer Issues | Review kỹ thuật và evidence |
| Reopen issue | Administer Issues trong context phù hợp | Audit điều kiện thay đổi |
| Review hotspot Safe/Fixed | Administer Security Hotspots | Security assessment |
| Đổi Quality Profile/scope | Administer quality/project theo settings | Change management |
| License manager | Administer System | License key không được phát tán |
| Risk approval | Theo governance tổ chức | Không tự suy từ quyền UI |

Người có thể bấm **Accept** trong SonarQube chưa chắc được công ty ủy quyền chấp nhận mọi nguy cơ. Tách **technical reviewer**, **risk approver**, **operator** và **auditor** khi sensitivity cao.

### 15.1. Tín hiệu cần giám sát

- Có bao nhiêu Accepted/False positive mới mỗi tuần?
- Ai thay đổi trạng thái và khi nào?
- Một quality gate từ Failed sang Passed khi không đổi source SHA?
- Có bulk changes không được phê duyệt?
- Rule/profile/scope bị sửa và scanner vẫn PASS?
- Có exception thiếu owner, expiry hoặc compensating evidence?
- Security hotspot Safe tăng đột biến mà Activity thiếu rationale?
- Privileged permissions có bị cấp quá rộng?

**Mục tiêu không phải ngăn mọi ngoại lệ**, mà bảo đảm ngoại lệ có lý do và đủ trách nhiệm.

## 16. Các cơ chế ngoại lệ có mức tác động khác nhau

| Cơ chế | Phạm vi | Ưu điểm | Rủi ro |
|---|---|---|---|
| Issue **False positive** | Một finding | Triage chính xác | Kết luận sai khi refactor |
| Issue **Accepted** | Một finding | Theo dõi waiver | Có thể làm gate xanh dù risk còn |
| Hotspot **Safe** | Một review item | Contextual review | Reviewed metric bị hiểu sai |
| **NOSONAR** trên dòng | Mọi Sonar issues của dòng đó | Nhanh | Che cả findings tương lai |
| Rule×path issue exclusion | Rule trên files hợp criteria | Chặn noise cụ thể | Có thể giấu finding khác cùng rule |
| Source exclusion | File/folder | Tránh generated/vendor code không áp dụng | Mất toàn bộ phân tích cho code đó |
| Quality Profile rule deactivate | Projects dùng profile | Giảm rule không thích hợp | Mất detection trên diện rộng |
| Gate condition removal | Dự án/instance theo quyền | Cấu hình policy dễ đổi | Hạ assurance mà không sửa |
| Skip scanner | Job/branch | Tiết kiệm tài nguyên | Lỗi phân tích bị hiểu thành an toàn |

**Chọn cơ chế hẹp nhất** vẫn giải quyết nguyên nhân, có owner và review. Một finding FP không đủ làm lý do tắt một security rule trên cả organization.

## 17. NOSONAR: suppression thuận tiện nhưng không có ngữ cảnh

Trong nhiều ngôn ngữ, comment **NOSONAR** ở cuối dòng khiến SonarQube bỏ qua **tất cả issues trên dòng đó, hiện tại và trong tương lai**.

~~~java
// Illustrative broad suppression; avoid without review.
String result = unsafeMethod(userInput); // NOSONAR
~~~

Nếu rule hôm nay chỉ báo vấn đề maintainability, sau upgrade một rule security mới có thể bị NOSONAR che ngay trên dòng ấy. Điều này không tương đương exception có time-box và evidence.

### 17.1. Khi nào mới cân nhắc NOSONAR?

Trong một số code generator hoặc case legacy rất hẹp, có thể dùng sau khi các phương án như sửa root cause, FP issue, Accepted có approval hoặc rule×file scope được xem xét. Cần thêm ticket/reviewer và quét các suppression trong code review.

### 17.2. Kiểm các rule về suppression

SonarQube có rule phát hiện usage/format của **NOSONAR** và tương đương ở một số ngôn ngữ/version. Không mặc định chúng luôn active; xác minh trong **Rules → Quality Profile**. Một số cú pháp hạn chế rule key có thể được hỗ trợ ở ngôn ngữ/bản nhất định, nhưng **đừng giả định universal syntax** cho tất cả.

### 17.3. Inline comment không thay waiver record

~~~java
performLegacyAction(input); // NOSONAR - see TICKET-123
~~~

Comment không tự chứa **expiry, residual risk, approver, test evidence** và có thể che rule tương lai. Nếu thật sự cần NOSONAR, quản trị ngoài source và review lại sau upgrade.

## 18. Rule×file exclusions và analysis scope: kiểm tiêu chí thật kỹ

SonarQube có **Analysis Scope** và **Advanced Exclusions** để bỏ qua những rules cụ thể trong một số files, thay vì bỏ toàn bộ scan. Đường dẫn tham khảo SonarQube Server: **Project Settings → General Settings → Analysis Scope → Issue Exclusions → Ignore Issues on Multiple Criteria**. Tên có thể khác tùy version và rights.

### 18.1. Ví dụ properties mang tính hướng dẫn

~~~properties
# DEMO: version and project glob syntax must be verified on target.
sonar.issue.ignore.multicriteria=e1
sonar.issue.ignore.multicriteria.e1.ruleKey=java:SXXXX
sonar.issue.ignore.multicriteria.e1.resourceKey=**/generated/**/*
~~~

Thay **java:SXXXX** bằng rule key có thật và kiểm glob file paths. Một số setting đa giá trị được SonarQube khuyến nghị quản lý qua **UI**, để giảm lỗi cấu hình. Không áp ví dụ nguyên xi cho source production.

### 18.2. Rule exclusion và source file exclusion khác nhau

| Kiểu | Điều xảy ra | Rủi ro |
|---|---|---|
| Issue ignore theo **rule + resource path** | Finding phù hợp rule/file không hiển thị hoặc tính như trước | Có thể che finding mới cùng rule |
| File loại khỏi **sonar.sources/sonar.exclusions** | Toàn file không được phân tích | Không biết security findings trong file |
| File đánh là **test** | Quy tắc/metrics dành cho test khác source | Có thể làm thay LOC và coverage |
| Rule deactivate trong Quality Profile | Rule không tạo findings cho các projects tương ứng | Diện tác động rộng hơn nhiều |

Không loại generated code ra khỏi phân tích chỉ để giảm license LOC hoặc làm dashboard xanh nếu code ấy có nguy cơ runtime quan trọng. Có thể phải sửa generator và giữ một số rule security.

### 18.3. Đo scope trước–sau

~~~text
Expected suppression:
  java:SXXXX in generated/AutoDto.java -> suppressed per policy

Expected still analyzed:
  same rule in src/main/security/Service.java -> finding remains
  other security rules in generated/AutoDto.java -> still observable

Scanner health:
  files and languages enumerated
  intended rules enabled
  no surprise glob matches
  version and project profile recorded
~~~

Một exclusion thất bại nếu nó vô tình loại **SecurityService.java** hoặc module business logic khỏi scan.

## 19. Quality Profile: tắt rule là thay đổi chính sách trên diện rộng

**Quality Profile** là bộ rules được kích hoạt cho một ngôn ngữ và phạm vi dự án. Nếu deactivate một security rule khỏi profile, analyzer không còn kiểm rule ấy ở những project dùng profile đó. Khác hoàn toàn việc đánh một instance FP.

### 19.1. Khi nào deactivate có thể hợp lý?

- Rule không liên quan language/framework thực đang deploy, được xác minh.
- Rule tạo noise hệ thống vì analyzer version bug có tracking và kế hoạch cập nhật.
- Rule policy không phù hợp coding standard được duyệt, có detector thay thế.
- Các test fixtures và thống kê false positives chứng minh lợi ích vượt phần coverage mất đi.

### 19.2. Khi nào không nên?

- Chỉ một finding khó sửa.
- Developer cần Quality Gate Passed trước deadline nhưng không có waiver.
- Chưa biết những projects khác dùng cùng profile.
- Rule liên quan critical vulnerability và không có compensating tests.
- Không chạy test xem positive fixture còn được detector khác bắt không.
- Không có người chịu trách nhiệm cập nhật profile sau rule pack upgrade.

### 19.3. Hồ sơ thay đổi profile

~~~text
Rule ID, language, security category and severity
Existing projects bound to the profile
Reason and independent code-review evidence
Before/after detection and quality gate impact
Alternate controls and known residual coverage gaps
Approver, change ticket, test evidence
Rollback instructions
Next review after analyzer/instance upgrade
~~~

Một rule **có thể đổi default severity, tags hoặc behavior sau upgrade** ngay cả khi profile custom vẫn giữ tên; do đó version upgrade phải có regression checks.

## 20. Quality Gate, new code và ảnh hưởng của Accept/False positive

SonarQube thường dùng **Clean as You Code**: tập trung các điều kiện chất lượng cho **new code**, thay vì ép xử lý toàn bộ legacy issues trong một PR. Gate có thể dùng ratings, coverage, duplication và issue metrics theo instance mode.

### 20.1. Gate xanh có thể không do code tốt hơn

Khi issue chuyển từ **Open** sang **Accepted** hoặc **False positive**, SonarQube không tính nó như trước trong ratings/quality reports. Với một số Quality Gate conditions, điều đó có thể chuyển **Failed → Passed** dù **source commit không đổi**.

**Quản trị đúng:** Báo cáo bên ngoài quality gate vẫn phải thống kê Accepted vulnerabilities còn residual risk, quá hạn, chưa có controls và FP decisions cần review.

### 20.2. Trạng thái bảo đảm đa tầng

~~~mermaid
flowchart TD
    A["CI starts SonarQube analysis"] --> B{"Scanner and server task complete?"}
    B -- "No" --> I["INCOMPLETE; block or investigate"]
    B -- "Yes" --> C{"Quality Gate passed?"}
    C -- "No" --> F["FAIL / remediation"]
    C -- "Yes" --> D{"Waivers valid and independently approved?"}
    D -- "No" --> P["POLICY_BLOCK: expired or unapproved risk"]
    D -- "Yes" --> E{"Other required SAST/DAST/regression checks done?"}
    E -- "No" --> G["COVERAGE_GAP / INCOMPLETE"]
    E -- "Yes" --> S["PASS only for tested scope and policy"]
~~~

**PASS của SonarQube** chỉ nói gate của SonarQube đạt theo rules và code scope đã phân tích; không đồng nghĩa PR đã qua ZAP authenticated scan hoặc tenant authorization tests.

### 20.3. Scanner upload xong không nghĩa Compute Engine xong

Scanner CLI có thể gửi report lên SonarQube Server, sau đó **Compute Engine** xử lý bất đồng bộ. Vì vậy, check process exit 0 ngay sau upload **không tự bằng Quality Gate Passed**.

Khi dùng chế độ CLI hỗ trợ, có thể cấu hình:

~~~properties
# sonar-project.properties example. Adjust to scanner and product.
sonar.projectKey=billing-api
sonar.sources=src/main
sonar.tests=src/test
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
~~~

**sonar.qualitygate.wait=true** buộc scanner chờ gate result và fail khi quality gate không đạt, theo tài liệu CI integration tương ứng. Nếu timeout, token/reachability lỗi hoặc Compute Engine failed, phân loại **INCOMPLETE**, không biến thành PASS. Không hard-code Sonar token trong file này.

### 20.4. Tại sao cần kiểm thêm code/DAST?

Một SQLi finding có thể hết sau khi parameterized query được sửa, nhưng một endpoint vẫn cho user A đọc dữ liệu của tenant B. **BOLA là security regression cần test bằng fixtures A/B**, không tự được chứng minh bởi security rating SAST.

## 21. Chống "làm sạch dashboard" bằng exception không hợp lệ

Một dự án có thể vô tình hoặc cố ý làm metrics đẹp lên bằng:

- Accept mọi critical security issue gần deadline.
- Chọn FP khi chưa xem trace.
- Thêm NOSONAR vào các dòng chứa risky APIs.
- Exclude src/main để giảm LOC hoặc issue count.
- Deactivate các taint/security rules khỏi Quality Profile.
- Bỏ điều kiện về new vulnerabilities trong Quality Gate.
- Tắt scanner trên pull request, chỉ chạy main.
- Không chờ Compute Engine, lấy exit code upload làm PASS.
- Dùng report từ commit/branch trước khi PR đã update.
- Không ghi việc license/edition thiếu một detector/feature bắt buộc.

### 21.1. Tạo đối chứng bắt buộc

Có thể dùng **synthetic source fixture** ở một repository sandbox được quản trị: một unsafe SQL pattern được biết trước sẽ bị rule phát hiện. Trên mỗi lần thay đổi rule/profile/scanner version, chạy kiểm xem positive fixture còn bị báo. Đây là **test năng lực rule**, không phải khuyến nghị gieo lỗ hổng vào production.

### 21.2. Chặn exception quá hạn

Một pipeline có thể có job ngoài SonarQube kiểm **risk register**: nếu một waiver Accepted cho security issue đã quá hạn mà chưa có quyết định mới, báo **POLICY_BLOCK**. SonarQube không mặc định triển khai mọi thuộc tính expiry/approver của quy trình nội bộ.

### 21.3. Không nhập sai trạng thái scan

| Trường hợp | Kết luận đúng |
|---|---|
| SonarQube analysis upload thành công, quality gate chưa xử lý | PENDING |
| Quality Gate Failed do issue thật | FAIL |
| Quality Gate Passed nhưng waiver hết hạn | POLICY_BLOCK |
| Scanner không kết nối được Server | INCOMPLETE |
| Server edition không hỗ trợ tính năng phải có | CAPABILITY_GAP |
| Source code module bị loại bởi glob | COVERAGE_GAP |
| Finding bị FP sau code review có chứng cứ | FALSE_POSITIVE_VERIFIED |
| Finding Accepted có approval/expiry hợp lệ | RISK_ACCEPTED, không Fixed |
| Hotspot Acknowledged | REVIEWED_BUT_PENDING |
| Finding không còn sau scanner update nhưng không đổi code | VERIFY_RULE_AND_ANALYSIS_SCOPE |

## 22. External issues: trạng thái tại SonarQube không tự đổi nguồn gốc

Một số nhóm nhập kết quả từ **external analyzers** vào SonarQube, ví dụ security scanner hoặc kết quả tùy biến theo format được hỗ trợ. Theo tài liệu SonarQube Server 2026.1, quản lý external issue trong UI **không có nghĩa nguồn công cụ nhận được trạng thái mới**.

### 22.1. Ví dụ liên hệ Semgrep và CodeQL

Giả sử một SQLi path được:

- **Semgrep:** báo từ custom taint rule.
- **CodeQL:** báo theo source-to-sink query.
- **SonarQube:** báo một rule khác hoặc chứa imported external issue.

Nếu reviewer quyết định một imported issue là False positive tại SonarQube, **Semgrep/CodeQL không tự nhận decision ấy**, trừ khi tổ chức đã xây integration có hai chiều và mapping rõ. Phải xử lý suppression/rule tuning tại mỗi nguồn để CI các công cụ không mâu thuẫn.

### 22.2. Không tự đồng bộ false positive bằng rule ID giống nhau

Hai rule có thể cùng chỉ ra CWE-89 nhưng:

- Source/sink path khác nhau.
- Scanner version khác.
- Một finding ở PR build, một ở main.
- Mỗi tool dùng model sanitizer khác.
- Một alert là true positive, alert khác false positive do wrapper.

Chỉ deduplicate theo **canonical vulnerability instance** sau review (sink, root cause, affected artifact, role/exposure) và lưu source findings, không tự merge mọi CWE-89.

### 22.3. DAST ZAP không phải một SonarQube Quality Profile

ZAP scan là runtime operation cần target host, auth, fake data và scope. SonarQube SAST rule suppression **không làm ZAP alert biến mất**; cũng không có nghĩa một exception được phê duyệt cho production API sẽ áp cho preview/test target. Tách decisions và ghi cross-tool correlation ở risk ticket.

## 23. Xác minh khả năng phải đi qua nhiều lớp

Một tính năng chỉ đáng được ghi **VERIFIED** khi những điều kiện tương ứng đều đạt:

~~~mermaid
flowchart LR
    PRODUCT["1. Correct product"] --> VERSION["2. Installed version/build"]
    VERSION --> EDITION["3. Edition/plan"]
    EDITION --> LICENSE["4. Active license/entitlement"]
    LICENSE --> CONFIG["5. Instance/project config"]
    CONFIG --> ACCESS["6. User/service permissions"]
    ACCESS --> TEST["7. Controlled smoke test"]
    TEST --> PROOF["8. Evidence + owner + expiry"]
~~~

**Không thể kết luận một khả năng từ duy nhất một ô.**

- **Product:** Community Build, Server, Cloud hay SonarQube for IDE?
- **Version:** Release và build thực sự đang chạy, không phải docs Google tìm thấy.
- **Edition:** Developer, Enterprise, Data Center ở Server; Cloud plan tương ứng, Community Build riêng.
- **License:** còn hiệu lực, đúng LOC, add-ons/additional features, activation method.
- **Config:** Rules enabled? Quality Profile gắn project? Feature flag/setting đang bật?
- **Permission:** tài khoản dùng thử có đúng quyền? API token có access cần thiết?
- **Proof:** một analysis nhỏ chạy và hiển thị kết quả tương ứng.
- **Governance:** ai kiểm, khi nào, theo nguồn docs nào, khi nào cần kiểm lại?

### 23.1. Các mức kết luận có thể kiểm toán

| Nhãn | Nghĩa |
|---|---|
| **DOCUMENTED** | Tài liệu chính thức ghi tính năng có ở product/version/plan |
| **LICENSED** | License/contract instance cho phép, chưa khẳng định configured |
| **CONFIGURED** | Feature/rule/profile setting đúng, chưa chạy thử |
| **VERIFIED** | Chạy được với case fixture, thấy bằng chứng đúng |
| **PARTIAL** | Chỉ hỗ trợ một subset (ngôn ngữ, base branch, protocol, LOC) |
| **NOT_ENTITLED** | Edition/license không cấp |
| **NOT_SUPPORTED_IN_VERSION** | Phiên bản chưa có feature hoặc ngôn ngữ |
| **INCOMPLETE** | Scanner/build/auth/permission/report failed, chưa đủ xác minh |
| **UNKNOWN** | Chưa có thông tin chính xác |

**Không đổi UNKNOWN thành NO chỉ vì không thấy một nút UI.** Có thể do permission, feature flag, plugin hoặc project chưa được cấu hình.

## 24. Product/version/edition: bảng tính năng tham khảo có điều kiện

Bảng này là **khung điều hướng theo tài liệu**, không phải hợp đồng bản quyền hoặc bản kê chắc chắn cho mọi phiên bản. Trước khi dùng phải mở trang tương ứng với instance.

| Năng lực | Community Build | Server Developer | Server Enterprise | Server Data Center | Cloud |
|---|---|---|---|---|---|
| Main-branch static code analysis | Có theo tài liệu | Có | Có | Có | Theo plan |
| Additional branch analysis | Giới hạn; so docs Community đang dùng | Có theo tài liệu Server commercial | Có | Có | Theo plan |
| PR analysis/decoration | Phụ thuộc phiên bản; docs Community có giới hạn target main | Có trong commercial workflow | Có | Có | Theo plan |
| Quality Profile / Quality Gate | Có theo cấu hình | Có | Có | Có | Có theo plan |
| Issues + Security Hotspots | Có theo rules/language | Có | Có | Có | Có |
| Injection/taint security analysis | Có rules tùy edition/engine | Có thêm commercial rules | Có thêm khả năng | Có thêm khả năng | Theo plan |
| Security reports quản trị | Kiểm feature table, không suy mặc định | Không mặc định Enterprise reports | Có theo docs | Có | Theo Cloud plan |
| Portfolios / Applications aggregation | Không mặc định | Kiểm edition | Có theo docs | Có | Theo plan |
| Advanced Security add-on (Advanced SAST/SCA) | Không theo Server entitlement | Không theo Enterprise add-on policy | **Cần add-on, không tự có** | **Cần add-on, không tự có** | Tính năng/plan Cloud khác |
| Audit logs nâng cao | Theo docs, không mặc định | Không tự có | Theo edition | Theo edition | Theo plan |
| LOC limit license | Không cùng commercial Server LOC model | Theo license | Theo license | Theo license | Theo plan |
| High availability/cluster | Không xem như Data Center | Không | Không đồng nghĩa DCE | DCE-specific | SaaS provider |

### 24.1. Community Build PR analysis: chú ý nguồn tài liệu

Một số mô tả Community Build nói trọng tâm là **main branch**; bảng **Feature Comparison** chính thức hiện ghi PR analysis Community Build **chỉ khi target branch là main**. Không suy từ trang tài liệu cũ rằng mọi PR đều bị cấm hoặc được hỗ trợ vô điều kiện. Quy trình đúng:

1. Ghi phiên bản Community Build chính xác.
2. Đối chiếu **feature comparison** và **pull request analysis** docs theo bản đó.
3. Tạo PR **target main** với fixture được phép và kiểm kết quả.
4. Tạo PR **target develop** (nếu thuộc nhu cầu) và kiểm có được hỗ trợ hay bị từ chối.
5. Không tự bật tham số sonar.pullrequest.* rồi suy đã có feature.
6. Ghi kết luận là **VERIFIED, PARTIAL hoặc NOT_SUPPORTED**.

**Server Developer Edition** là một edition thương mại khác Community Build, với PR/branch workflow theo tài liệu Server; không gộp hai sản phẩm lại thành một.

### 24.2. Enterprise không tự bao gồm Advanced Security add-on

Theo SonarQube Server 2026.1 LTA, **Advanced Security** là **add-on có entitlement riêng bắt đầu từ Enterprise edition**; có các khả năng như **SCA/SBOM, dependency risks và Advanced SAST**. Enterprise edition có thêm reports và một số custom security engine settings, nhưng license/add-on **phải kiểm thực**.

### 24.3. "Taint analysis" và "Advanced SAST" không phải đồng nghĩa

SonarQube core security có **security rules/taint analysis** tùy ngôn ngữ/engine; **Advanced SAST** của add-on mở rộng phân tích sâu hơn qua tương tác với open-source dependencies, theo docs. Không gọi tất cả taint analysis là tính năng chỉ có Advanced Security; cũng không coi một rule injection đang chạy là bằng chứng đã mua Advanced SAST.

### 24.4. Phụ thuộc language và version

Một capability có thể hỗ trợ Java nhưng chưa đủ cho Python/C++ hoặc plugin của language đó. Kiểm:

- Language analyzer version và supported syntax/framework.
- Security rule key tồn tại và enabled ở profile.
- Taint/dataflow path được báo hay chỉ một syntactic pattern.
- Dependency/SCA coverage cho package manager thực tế.
- Interfile analysis có hoạt động với môi trường build/bytecode?
- Project đã được phân tích bằng đúng tool version/build chưa?
- Chênh lệch chính giữa version và current docs/changelog.

## 25. Kiểm Server version, edition, license và add-ons trên instance

Đối với **SonarQube Server thương mại**, tài liệu 2026.1 LTA mô tả:

### 25.1. Version và Server ID

Người có quyền thích hợp mở **Administration → System** để xem server version và thông tin hệ thống. **Server ID** dùng cho một số phương án license activation và có thể thay khi thay đổi cơ sở dữ liệu/instance; không chia sẻ tùy tiện thông tin license/internal infrastructure.

### 25.2. License Manager

Người có **Administer System** vào:

**Administration → Configuration → License Manager**

Theo docs, trang license có thể hiển thị:

- **Edition:** Developer / Enterprise / Data Center.
- **License type:** production, test hoặc evaluation.
- **Start/expiration dates** và hỗ trợ commercial nếu áp dụng.
- **Activation method:** online/offline/server ID tùy loại license.
- **LOC usage:** đang dùng so với mức được cấp.
- **Additional features:** entitlement, hạn dùng, availability/enablement, ví dụ Advanced Security.

**Không chụp hoặc công khai license key.** Nếu bạn là developer không có quyền admin, xin bản **entitlement summary đã làm sạch** từ license/system administrator, không dùng token của người khác.

### 25.3. License key đã được cài không có nghĩa feature hoạt động

Phải xác minh thêm: đúng product/version, feature được bật trong instance/project, rule/query/report được cấp quyền, project có data, scanner có inputs và báo cáo actual tương ứng. Ví dụ nhìn thấy tab Dependencies nhưng không có result có thể vì chưa bật SCA hoặc main branch chưa phân tích có dependencies; không tự kết luận đã có license.

### 25.4. Phân biệt activation lỗi với detector không hỗ trợ

| Hiện tượng | Khả năng nguyên nhân |
|---|---|
| License tab không xem được | Account thiếu Administer System |
| Edition hiển thị Developer, muốn Enterprise report | Feature tier mismatch |
| Advanced Security không active | Add-on chưa entitlement hoặc chưa enable |
| LOC usage gần/exceed limit | Có thể bị từ chối analysis mới |
| Scan báo unsupported analyzer/rule | Version/language/profile gap |
| Pull request không có kết quả | PR feature/config/CI/SCM fetch/permission issue |
| Security Hotspot count bằng 0 | Có thể không có code nhạy cảm hoặc rule chưa active |
| Taint trace không hiển thị | Rule/engine/language/capability, không tự suy feature absent |
| Scanner upload hoàn tất, gate không đổi | Compute Engine chưa xong hoặc failed |
| Add-on có trong contract, UI không hiện | Entitlement sync/config/permission cần kiểm |

## 26. LOC license: kích thước dự án và điều kiện từ chối phân tích

Đối với SonarQube Server thương mại, **Lines of Code (LOC)** là một phần quan trọng của license. Theo tài liệu SonarQube Server 2026.1 LTA:

- LOC instance tính từ các projects, theo quy tắc branch lớn nhất/PR phù hợp.
- Những dòng test code, files excluded, unsupported language, blank lines và comments không được tính trong ví dụ tính LOC.
- Một project có nhiều branches thường không bị cộng mọi branch trực tiếp vào quota: tài liệu mô tả lấy branch/PR lớn nhất tương ứng project.
- Phân tích lại cùng lượng code không tự tiêu quota thêm theo số lần chạy.
- Nếu vượt LOC threshold, Server có thể **từ chối analysis mới** vượt mức được phép.
- Trang **License Manager** cho biết LOC usage và notification thresholds; metric **ncloc** có thể dùng để kiểm size tùy Web API/version.

### 26.1. Ví dụ tính toán giả

~~~text
License allowed LOC: 1,000,000

Project A:
  main: 240,000
  branch release: 255,000
  PR candidate: 250,000
  counted project LOC ≈ 255,000

Project B:
  main: 120,000
  branch feature: 145,000
  counted project LOC ≈ 145,000

Illustrative total ≈ 400,000 counted LOC
Remaining headroom ≈ 600,000
~~~

**Số giả, chưa phải quy tắc tính quota cho mọi edition/contract.** Kiểm docs 2026.1 và số thật trong License Manager trước khi quyết định. Một source-exclusion có thể làm giảm counted LOC đồng thời gây lỗ hổng coverage.

### 26.2. Khi vượt LOC thì làm gì?

1. Kiểm error của Server và scanner logs: có thật do LOC hay do auth/compute?
2. Xác định projects/branches contributing LOC.
3. Kiểm **generated/test source classification** có chính xác không.
4. Không tự exclude security-critical source chỉ để qua quota.
5. Xin tăng license/LOC theo quy trình mua sắm khi cần.
6. Khi phải dừng scan vì quota, báo **LICENSE_BLOCKED / INCOMPLETE**, không báo 0 issues.
7. Ghi lý do và owner cho bất kỳ change of scope nào.

### 26.3. License expiration không phải false positive

Một issue tồn tại trước khi license hết hạn vẫn có thể là vấn đề thật. Khi entitlement hết hiệu lực hoặc analysis bị từ chối, đó là sự cố **tool capability/availability**, không phải một issue code đáng đánh False positive.

## 27. PoC: xác minh PR/branch analysis theo bản và entitlement thực tế

Thay vì hỏi “edition này có PR analysis không?” ở mức khái quát, hãy đưa một **case fixture** qua pipeline có quyền và theo đúng tài liệu/version.

### 27.1. Các điều kiện trước thử

- Instance đã ghi product, version, edition, license, LOC status.
- Repository test được phép kết nối SonarQube.
- Project đã được tạo, account CI có quyền execute analysis.
- Scanner phiên bản tương thích với Server/analyzer/ngôn ngữ.
- Main branch đã có analysis baseline phù hợp.
- PR target branch được fetch, SCM metadata không bị mất.
- Token được cấp tối thiểu và lưu trong secret manager, không in logs.
- Không chạy untrusted PR code với privileged tokens/production secrets.

### 27.2. Ma trận smoke tests theo feature

| ID | Trạng thái khởi tạo | Phép thử | Bằng chứng đạt |
|---|---|---|---|
| V01 | Server/Community đã xác định | Xem version/build qua system UI | Version chính xác |
| V02 | Commercial Server | Xem License Manager bằng admin | Edition/LOC/expiry/entitlements |
| V03 | Project main | Chạy scanner trên main | Analysis completed, đúng SHA |
| V04 | PR target main | Quét PR test | PR analysis hiển thị, gate đúng |
| V05 | PR target develop | Quét PR test | Hỗ trợ/không hỗ trợ được chứng minh |
| V06 | Feature branch không PR | Chạy branch analysis | Result riêng branch nếu entitled |
| V07 | Một source file cố ý có rule violation vô hại | Chạy rule active | Finding hiển thị đúng loại |
| V08 | Security Hotspot fixture | Quét và mở hotspot | Có To review, reviewer workflow |
| V09 | False positive test issue | Thay trạng thái bởi reviewer test | Activity và metrics cập nhật |
| V10 | Accepted test issue | Áp waiver giả có expiry ngoài | Gate effect và record được quan sát |
| V11 | Open lại Accepted | Dùng Reopen/Open | Issue trở về Open |
| V12 | Inactive/expired license sandbox | Theo chính sách evaluation, không phá production | Analysis failure được phân loại |
| V13 | Dataflow rule đã hỗ trợ | Mã positive source→sink vô hại | Trace và rule key xuất hiện |
| V14 | Custom profile | Enable/disable rule trên lab | Detected/undetected như kỳ vọng |
| V15 | Rule×file exception | Exclude đúng file giả | Finding khác không bị ảnh hưởng |
| V16 | Quality Gate fail test | Tạo new-code violation an toàn | Gate Failed và CI nhận failure |
| V17 | Extra feature Enterprise | Kiểm security reports | Không chỉ UI; download/report có data |
| V18 | Advanced Security add-on | Kiểm license+enablement+scan | SCA/dependency findings nếu có fixtures |
| V19 | Analyzer update | Chạy lại fixtures before/after | Detect drift và sandbox queue |
| V20 | External issue import | Update status trong SonarQube | Source scanner không bị giả định đổi |

**Không phải tất cả tests đều phải chạy**: chọn subset theo must-have và quyền. Các ca liên quan license expiration nên làm trên test/evaluation environment hoặc đánh giá error đã xảy ra, **không chủ ý làm hỏng production license**.

### 27.3. PR analysis parameters có điều kiện

Với SonarQube Server thương mại và scanner phù hợp, PR được khai báo bằng các tham số như:

~~~properties
# Example only; configured by trusted CI or supported auto-detection.
sonar.projectKey=billing-api
sonar.pullrequest.key=381
sonar.pullrequest.branch=feature/invoice-auth
sonar.pullrequest.base=main
~~~

Các scanners tích hợp CI có thể tự nhận PR metadata; manual properties có thể override. **Chỉ thêm khi product/edition hỗ trợ** và CI checkout đúng source/target refs. Một job có tham số PR không phải bằng chứng rằng SonarQube thực sự tạo PR analysis.

### 27.4. Expected outcome cần chia ba

~~~text
SUPPORTED:
  analysis accepted
  PR appears as distinct analysis in project
  quality gate corresponds to PR new code
  tested source SHA and target branch are recorded

NOT_SUPPORTED_BY_LICENSE_OR_VERSION:
  documented restriction and confirmed capability failure
  no fake Passed status

INCOMPLETE:
  build/SCM/permissions/scanner failed
  cannot conclude feature is absent or present
~~~

Không báo “không hỗ trợ PR” chỉ vì token không đủ quyền hoặc CI thiếu target branch history.

## 28. Xác minh Security Reports và Advanced Security thực sự có mặt

Tài liệu SonarQube Server 2026.1 ghi **Security Reports** thuộc Enterprise edition và cao hơn; **Advanced Security** là add-on bắt đầu từ Enterprise với các khả năng như **SCA/SBOM và Advanced SAST**. Ngoài license, còn cần cấu hình và analysis tương ứng.

### 28.1. Security reports

Một quy trình evidence:

1. Xem edition/license Server trên License Manager.
2. Kiểm project được phép xem, source language được phân tích.
3. Mở phần **security reports** theo menu/version.
4. Kiểm chuẩn được hỗ trợ, ví dụ OWASP/CWE/PCI theo edition/version.
5. Kiểm dữ liệu mới đã được tính từ đúng project/branch và rule profile.
6. Xem liệu export/PDF/report tính năng ấy có trong edition hiện có.
7. Lưu evidence đã làm sạch, không copy source/PII.
8. Nếu không có, ghi **NOT_ENTITLED hoặc NOT_CONFIGURED** theo chứng cứ.

**Một báo cáo với 0 security findings không chứng minh bộ security rules đã bật.** Nếu Quality Profile không activate rules cho một category, metric có thể không phản ánh lớp rủi ro đó.

### 28.2. Taint engine và Advanced SAST

Tách **ba câu hỏi**:

- Có những rule security/taint nào trong core analyzer hiện tại?
- Có model/dataflow support cho language/framework và source/sink cụ thể không?
- Advanced SAST add-on có entitlement/enablement và thực tế quét tương tác source với third-party dependency code không?

Bằng chứng cho câu thứ ba phải gồm **license Additional Features + config + positive fixture** phù hợp. Một taint trace từ source sang sink trong first-party code **không tự chứng minh Advanced SAST add-on**.

### 28.3. SCA/dependency risks và SBOM

Nếu project cần SCA:

- Kiểm entitlement Advanced Security.
- Kiểm package managers/build inputs và dependencies đã được nhận diện.
- Xem dependencies tab/risk list sau analysis main branch theo version support.
- Kiểm risk workflow tách với source-code issues.
- Kiểm license policies và SBOM export/import theo edition/version.
- Không gộp dependency CVE với first-party taint vulnerability.
- Không Accept một dependency risk theo quy trình issue code nếu API/permission khác.

### 28.4. Không giả định mọi thành phần được bundled

Một organization có thể mua **Enterprise nhưng không mua Advanced Security**; một instance **Data Center** không có nghĩa đã enable SCA; Cloud plans có cách entitlement khác. Kết luận phải dựa trên contract/license, tài liệu feature table và thực thi kiểm chứng.

## 29. Nâng cấp phiên bản: rule, severity, trạng thái và dashboard có thể đổi

Nâng cấp SonarQube Server hoặc analyzer/plugin có thể:

- Thêm rules mới hoặc đổi cách một rule match.
- Điều chỉnh metadata/default severities, tags, OWASP/CWE mapping.
- Sửa false positives, từ đó findings cũ biến mất.
- Thêm detectors, khiến new issues xuất hiện dù code không đổi.
- Thay đổi language support hoặc build requirements.
- Đổi UX/terminology (MQR vs Standard Experience).
- Thay API schema hoặc automation endpoints, cần cập nhật client.
- Kích hoạt feature mới với license/add-on restrictions.
- Thay/di chuyển xử lý issue đã Accepted/False positive qua branches.
- Ảnh hưởng CI Quality Gate mà không có code regression.

### 29.1. Trước khi upgrade

~~~text
Capture:
  server version and supported upgrade path
  edition, license/LOC, add-ons and validity
  project list, branch/PR settings, quality profiles, gates
  baseline issue counts by status and type
  accepted risks with approval/expiry
  FP decisions with evidence and review triggers
  security hotspot review statuses
  current ruleset/analyzer versions
  scanner CLI/integration versions and supported languages
  positive/negative fixture test results
  all relevant CI jobs and approval controls
~~~

Không dump entire production database hoặc license key chỉ để làm báo cáo học phần. Trong vận hành thực tế, backup/upgrade có quy trình riêng và quyền của platform admins.

### 29.2. Sau khi upgrade

- Kiểm server healthy, license still active và additional entitlement available.
- Rerun main/branch/PR scans trên **một bộ fixtures cố định**.
- So rule counts, severity distributions và analyzer behaviors.
- Kiểm Accepted/FP có status tương ứng và không mất review rationale.
- Kiểm Hotspots, Quality Profile, Quality Gate và PR decoration.
- Kiểm security reports và Advanced Security nếu thuộc entitlement.
- Đánh giá new findings, không auto Accept hàng loạt.
- Kiểm license LOC để không từ chối build mới.
- Kiểm scanner update không làm mất generated source/bytecode.
- Theo dõi status **In sandbox** nếu instance dùng tính năng này.
- Lưu before/after diff, reviewer, owner và remediation backlog.

### 29.3. Nguy cơ “same code, new findings”

Một rule mới có thể phát hiện lỗ hổng đã tồn tại nhiều năm. Không gọi nó là **false positive** chỉ vì “code không đổi”, và cũng không mặc định nó là “regression do PR”. Ghi **introduced-by-analysis-update**, review kỹ thuật và đánh giá tác động thật.

## 30. Sandbox cho findings sau update là vùng triage, không phải fix

Một số phiên bản **SonarQube Server** có tính năng **Sandbox** theo cấu hình instance/project. Theo tài liệu 2026.1, khi bật, những issue phù hợp điều kiện do update có thể được tự đưa vào trạng thái **In sandbox** để nhóm triage mà không làm Quality Gate bất ngờ đảo trạng thái.

### 30.1. Hành vi cần hiểu

- Issue **In sandbox** có thể bị bỏ khỏi ratings/measures/gate trong thời gian triage theo feature policy.
- Người có quyền **Administer Issues** có thể chuyển sang **Open**, **Accepted**, **False positive**.
- Sandbox không tự chứng minh một issue là FP hoặc được chấp nhận rủi ro.
- Lượng issues trong Sandbox cần có owner, thời hạn và ưu tiên review.
- Nếu tính năng không có/không bật trên instance, **không tự dựng status ấy bằng API**.

### 30.2. Quy trình xử lý Sandbox

~~~mermaid
flowchart TD
    U["SonarQube update introduces findings"] --> S{"Sandbox enabled and criteria match?"}
    S -- "Yes" --> Q["In sandbox: triage queue"]
    S -- "No" --> O["Open issue with normal gate effect"]
    Q --> R["Review code, analyzer and scope"]
    R --> T{"Decision"}
    T -- "Valid, needs fix" --> O
    T -- "Analyzer mistaken" --> FP["False positive + evidence"]
    T -- "Risk approved to defer" --> A["Accepted + waiver expiry"]
    Q --> SLA["SLA monitor: count and review age"]
~~~

**Nguy cơ vận hành:** Nếu 200 new security findings nằm Sandbox và không ai xử lý, Quality Gate có thể vẫn xanh trong khi backlog lỗ hổng tăng. Do đó cần một **external triage SLA gate** hoặc dashboard backlog, không coi Sandbox là nơi “cất vĩnh viễn”.

### 30.3. Đừng nhầm Sandbox của issue với sandbox chạy DAST

Từ “sandbox” trong SonarQube là **trạng thái triage issue**; trong DAST có thể là **môi trường cô lập để chạy ứng dụng và ZAP**. Hai khái niệm này không liên quan về cơ chế bảo vệ.

## 31. Branch/PR synchronization và ngoại lệ đã quyết định

SonarQube có cơ chế **issue synchronization** giữa main/reference branch và branch mới hoặc khi merge (tùy version/settings). Một status Accepted/FP có thể được kế thừa, nhưng không được suy mọi thay đổi ở mọi branch sẽ tự đồng bộ hai chiều.

### 31.1. Trường hợp cần kiểm

- Issue đã là FP ở main trước khi tạo branch; scan branch mới có kế thừa?
- Issue mới từ PR khi merge về main có giữ status và comments?
- Reviewer đổi status trên branch cũ sau khi main đã khác code; có bị chép ngược?
- Reference branch được đổi sau khi project đã có issues.
- Một PR được rebase khiến source location/fingerprint đổi.
- Rule changed làm cùng root cause có issue key khác.
- PR target branch không phải main trong Community Build.
- DevOps platform decoration có show đúng build SHA mới nhất?

**Không dựa vào manual checkbox status như một chính sách "mọi branch an toàn".** Test behavior trên một sandbox project với đúng version.

### 31.2. Giữ provenance khi merge

Một hồ sơ exception nên chứa:

~~~text
Project and issue key
Source SHA and target branch
Rule/analyzer version
Original status decision and evidence
Merge commit SHA
Current main branch issue state
Risk owner/approver and expiration
Any new path/location requiring re-review
~~~

Khi code đã thay đổi đến mức điều kiện waiver không còn đúng, hãy **reopen và tái đánh giá**. Không để Accepted decision của code cũ tự bảo vệ code mới chỉ vì issue key còn tồn tại.

## 32. License operations, staging và server migration: lưu ý thực tế

License Server có thể liên quan **server identity/database**, activation online/offline, LOC và staging entitlements. Theo tài liệu 2026.1, thay đổi database/server configuration có thể làm **server ID thay đổi hoặc license invalidated**.

### 32.1. Một quy trình bảo trì an toàn

1. Xem license expiry, current edition, additional features, LOC và activation method.
2. Kiểm docs upgrade/migration path chính xác cho version.
3. Nếu có staging license, xác nhận số activation và phạm vi hợp đồng.
4. Không giả copy production license key sang mọi preview instance đều được phép.
5. Trước migration server ID/database, theo docs/contract lên kế hoạch unset/re-activate có kiểm soát.
6. Nếu offline activation, chuẩn bị bước request/response license theo quy trình được duyệt.
7. Sau migration, kiểm license, edition, add-ons, scan + Quality Gate.
8. Ghi downtime/capability gap nếu CI không thể scan.
9. Không expose license key trong shell history, stdout, logs hoặc ticket.
10. Nếu activation thất bại, trao đổi với license admin/support thay vì bỏ scanner khỏi required checks.

### 32.2. Break-glass và staging license

Các edition/contract có thể cung cấp staging hoặc break-glass license theo chính sách. **Không mặc định có entitlement này** hoặc coi nó như license production bổ sung tự do. Kiểm thông tin thực trong License Manager/license portal và hướng dẫn vendor trước khi sử dụng.

### 32.3. Availability phải có kết luận riêng

Nếu Server không phục vụ scan vì license invalidation sau migration, mọi PR scan liên quan phải được đánh **TOOL_UNAVAILABLE/INCOMPLETE**. Không thay chỗ kiểm bằng một báo cáo SonarQube cũ hoặc phản hồi “0 vulnerabilities”.

## 33. Tình huống xuyên suốt: PR làm quality gate chuyển xanh nhờ Accepted

### 33.1. Bối cảnh

Dự án giả **billing-api** viết Java/Spring, có các role user A/B thuộc tenant khác nhau, một worker gửi outbound HTTP và nhiều endpoint JSON. CI có SonarQube Server và các phép kiểm bổ sung của Semgrep, CodeQL, ZAP trên staging tách biệt.

Một PR mới thay đổi API invoice. SonarQube báo:

~~~text
PR #381, source SHA: SHA-X, target: main

Issue I1:
  rule: potential SQL injection on dynamic SQL string
  status: Open
  severity: High under current instance mode
  source: invoiceCode request parameter

Issue I2:
  rule: suspicious URL-to-HTTP-client dataflow (SSRF candidate)
  status: Open
  source: jobPayload.url
  mitigation claimed: outbound proxy allowlist

Security Hotspot H1:
  rule: cookie configuration needs review
  status: To review

Other security tests:
  tenant A/B integration: pending
  ZAP passive scan: pending
~~~

**Các mã, severities và rule names ở đây là dữ liệu giả.** Trên instance thật dùng rule key/metrics theo product/version.

### 33.2. Developer đề xuất ba thao tác

- I1 → False positive vì "đã dùng PreparedStatement".
- I2 → Accepted vì “WAF đã chặn”.
- H1 → Safe vì "production dùng HTTPS".

**Đánh giá:** Cả ba lời giải thích đều chưa đủ. I1 phải xem **SQL template đã bị nối input trước prepare chưa**. I2 phải kiểm outbound proxy/egress thật, không đánh đồng WAF inbound với SSRF outbound. H1 phải phân loại cookie và kiểm **Secure/HTTPS tại ingress thực**, không suy từ tên domain.

### 33.3. Kiểm I1

Code trước:

~~~java
String invoiceCode = request.getParameter("code");
String sql = "SELECT id FROM invoices WHERE code = '" + invoiceCode + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.executeQuery();
~~~

**Kết luận:** Query text đã bị nối input; dùng PreparedStatement sau đó **không loại SQLi**. Đây không phải căn cứ False positive; cần sửa thành template fixed với bind value.

Bản sửa:

~~~java
String sql = "SELECT id FROM invoices WHERE code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, invoiceCode);
    ps.executeQuery();
}
~~~

Cần test input hợp lệ chứa apostrophe, kiểm data isolation theo tenant, validate analyzer vẫn scan đúng path, và kiểm issue trở thành Fixed trên analysis tiếp theo **do code thay đổi thật**.

### 33.4. Kiểm I2

~~~text
Source: jobPayload.downloadUrl (user-influenced)
Sink: HTTP client getForObject
Network control: egress allowlist + redirects reviewed

Evidence needed:
  isolated test sink for approved destination -> reachable
  unapproved lab destination -> rejected
  redirect outside allowlist -> blocked
  outbound credentials not forwarded to arbitrary host
  workload network policy and route config reviewed
~~~

Nếu evidence đạt nhưng code flow còn, **Accepted có điều kiện** với expiry và remediation ticket có thể phù hợp theo policy. Nếu không có tests, issue vẫn Open; không Accept chỉ vì developer khẳng định firewall an toàn.

### 33.5. Kiểm H1

Một cookie session chứa auth token khác cookie theme không nhạy cảm. Reviewer cần xem:

- Production/preview ingress có TLS và HSTS behavior?
- Cookie nào có Secure/HttpOnly/SameSite phù hợp?
- Có HTTP fallback hoặc plaintext route không?
- Hotspot có cùng build/branch với request kiểm không?
- Có change trong gateway khiến control không còn đúng?

Chỉ sau assessment mới chọn Safe, Fixed hoặc Acknowledged; **To review** là trạng thái trước assessment.

### 33.6. Gate không được kết luận chỉ từ trạng thái SonarQube

~~~mermaid
sequenceDiagram
    participant DEV as Developer
    participant SON as SonarQube Server
    participant APP as AppSec reviewer
    participant RISK as Risk owner
    participant CI as CI policy gate
    DEV->>SON: PR analysis for SHA-X
    SON-->>APP: I1, I2, H1
    APP->>DEV: I1 valid; parameterize before marking fixed
    DEV->>SON: New scan for fixed SHA-Y
    SON-->>APP: I1 no longer detected
    APP->>RISK: I2 residual SSRF risk and network evidence
    RISK-->>APP: Approve/deny time-boxed waiver
    APP->>SON: Set I2 Accepted only if approved
    APP->>SON: Review H1 with verified cookie context
    SON-->>CI: SonarQube Quality Gate
    CI->>CI: Verify scan health, waiver expiry, tenant tests, ZAP
    CI-->>DEV: PASS or FAIL/REVIEW/INCOMPLETE for SHA-Y
~~~

### 33.7. Ba kịch bản kết quả

| Kịch bản | SonarQube Gate | Độc lập kiểm | Quyết định |
|---|---|---|---|
| I1 đã sửa, I2 Accepted có approval còn hạn, H1 Safe có evidence, DAST/integration đạt | Passed | Tất cả controls hợp lệ | PASS trong scope |
| I1 được gắn FP sai, I2 Accepted không expiry, H1 Safe không review | Có thể Passed | Policy violations | BLOCK/REVIEW |
| Code được sửa nhưng analyzer không chạy do license LOC | Không thể tin | Scanner incomplete | INCOMPLETE |

**Một báo cáo đẹp không thay evidence của từng quyết định ngoại lệ.**

## 34. Metrics để giám sát ngoại lệ và entitlement theo thời gian

Một dashboard theo project/team nên tách **technical detection** khỏi **risk governance**:

| Metric | Mục đích | Hiểu sai cần tránh |
|---|---|---|
| **Open security issues on new code** | Công việc cần sửa/triage | Không thấy không đồng nghĩa không có lỗi |
| **Accepted issues** | Những vấn đề còn được chấp nhận | Không tính là fixed |
| **Accepted high-risk beyond expiry** | Phát hiện policy violation | Không được ẩn trong gate xanh |
| **False positive issues** | Feedback về rule accuracy | Tăng FP có thể do ruleset không phù hợp |
| **Security Hotspots To review** | Backlog review | Không phải vulnerability count |
| **Security Hotspots Reviewed** | Hoạt động review | Acknowledged cũng tính reviewed |
| **Sandboxed issues** | Backlog sau update | Không tự là security findings đã xử lý |
| **Rule/profile exclusions count** | Phát hiện thay đổi detection scope | Nhiều exclusions có thể gây blind spot |
| **NOSONAR comments added** | Theo dõi suppression trong source | Không có NOSONAR chưa chắc không có ignores |
| **Quality Gate pass rate** | Phù hợp với quality policy | Không đo full security assurance |
| **Scanner / Compute Engine failure rate** | Độ hoàn chỉnh phép quét | 0 issues khi failed là số liệu vô nghĩa |
| **LOC headroom and license expiry** | Tránh ngừng scan do entitlement | LOC giảm do source excluded là warning |
| **Edition/add-on capability gaps** | Lập kế hoạch detector/harness | Không bù tự động bằng severity |
| **Retest completion** | Findings có xác minh sau fix | Fixed UI chưa đủ nếu scan scope đổi |
| **External scanner correlation gaps** | Semgrep/CodeQL/ZAP chưa được triage tương ứng | Imported status không sync tự động |

### 34.1. Công thức cho hoạt động quản trị

~~~text
ExceptionReviewCompleteness =
  count(accepted security issues with valid approval + expiry + owner)
  ---------------------------------------------------------------
  count(all accepted security issues in the monitored scope)

OverdueWaiverRate =
  count(accepted security issues beyond policy expiry)
  ---------------------------------------------------
  count(accepted security issues with defined expiry)

HotspotReviewCoverage =
  count(hotspots in Acknowledged, Fixed or Safe)
  ---------------------------------------------
  count(all hotspots in monitored build/branch)

FeatureVerificationCoverage =
  count(required capabilities confirmed by smoke tests)
  -----------------------------------------------------
  count(required capabilities in approved test matrix)
~~~

Các công thức là **metrics nội bộ minh họa**, không tự là key của SonarQube API. Nếu mẫu số bằng 0, ghi **N/A**, không in 100% sai. Đối với HotspotReviewed metric, tham chiếu chính xác cách SonarQube tính theo version/instance mode.

### 34.2. Ví dụ số giả

Một project có:

~~~text
Accepted security issues: 12
  - with approval/owner/expiry: 9
  - lacking documented approval or expiry: 3
  - beyond expiry: 2

ExceptionReviewCompleteness = 9/12 = 75%
OverdueWaiverRate (if all 12 have expiry? no)
  = 2 / 9 = 22.2% among 9 with expiry

Required licensed features in test matrix: 8
Verified features: 6
FeatureVerificationCoverage = 6/8 = 75%
~~~

**Lưu ý mẫu số:** Không chia 2/12 rồi gọi "overdue rate" nếu ba records không có expiry; phải báo riêng records **UNKNOWN_EXPIRY** vì đó là vi phạm quản trị. Metrics không được làm thiếu sót trong mẫu số biến mất.

### 34.3. Cảnh báo nên kích hoạt hành động

- Waiver high risk sắp hết hạn → nhắc risk owner.
- Waiver hết hạn → policy block/reopen theo quy trình.
- Bulk FP issue changes → review đột xuất.
- Version update → chạy fixture detection/triage.
- LOC đạt ngưỡng cảnh báo → license capacity planning.
- License expires soon → escalation platform/license admin.
- Security rules bị disabled → change ticket và regression tests.
- Scanner incomplete → chặn PASS, xử lý runner/CE/permission.
- DAST target/auth chưa test → coverage gap không bị ẩn bởi Sonar rating.

## 35. CI/CD workflow: tách scan availability, quality gate và exception policy

Đề xuất cấu trúc gồm ba logical jobs có thể nằm trong cùng pipeline:

~~~text
1. Source/SAST analysis:
   scanner executes on expected commit and branch/PR
   server Compute Engine processes analysis
   quality gate result is fetched/verified

2. Security policy:
   fetch tracked accepted security issues and waiver register
   verify owner, approval, expiry and residual risk
   verify no unauthorized rule/profile/analysis scope changes
   compare SonarQube findings and external Semgrep/CodeQL results

3. Runtime verification:
   security integration tests and ZAP on authorized sandbox
   no off-scope target, no real customer data
   check coverage, authentication and scanner health
~~~

### 35.1. Ví dụ shell theo SonarScanner CLI

~~~bash
# Run only in an authorized CI job with a protected secret store.
# SONAR_HOST_URL and SONAR_TOKEN are injected by CI, not hard-coded.
# The projectKey and sources here are demo names.
sonar-scanner \
  -Dsonar.projectKey=billing-api \
  -Dsonar.sources=src/main \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=300
~~~

**Điều kiện tiên quyết:** Scanner CLI phù hợp với build, CI đã đặt SONAR_HOST_URL/SONAR_TOKEN bằng mechanism được phê duyệt và account có Execute Analysis. Lệnh không được chạy trong tác vụ biên soạn bài này. Đối với Java dự án nhiều module, có thể phù hợp hơn với **SonarScanner for Maven/Gradle**; chọn theo toolchain và build outputs, không sao chép CLI mẫu để thay build.

### 35.2. Gate policy pseudo-code

~~~text
function decideRelease(scan, qualityGate, waivers, otherChecks):
    if scan.status != COMPLETE:
        return INCOMPLETE

    if scan.commit != expectedCommit:
        return STALE_RESULT

    if qualityGate.status not in {PASSED, FAILED}:
        return INCOMPLETE

    if qualityGate.status == FAILED:
        return FAIL

    for waiver in waivers.forSecurityIssues():
        if not waiver.owner or not waiver.approver:
            return POLICY_BLOCK
        if not waiver.hasIndependentRiskEvidence:
            return POLICY_BLOCK
        if waiver.expiresAt < today:
            return POLICY_BLOCK
        if waiver.scopeChanged:
            return REVIEW

    if otherChecks.sast == INCOMPLETE:
        return INCOMPLETE

    if otherChecks.dastRequired and not otherChecks.dastCompleted:
        return COVERAGE_GAP

    if otherChecks.securityRegressionsFailed:
        return FAIL

    return PASS_FOR_TESTED_SCOPE
~~~

Đây là **pseudocode quy trình**, không phải code chạy hay status nguyên gốc của SonarQube REST API. Khi áp dụng, tạo enum/trạng thái riêng và xử lý lỗi API/timezones. Không đưa policy decision vào PR-controlled script chạy cùng secret admin nếu người gửi PR chưa tin cậy.

### 35.3. Khi bất đồng giữa tool statuses

Một issue SonarQube Accepted nhưng CodeQL xác nhận raw SQL sink vẫn cần review. Một ZAP authenticated scan phát hiện BOLA dù SonarQube 0 security issues vẫn là một release-blocking finding nếu policy quy định. **Không để SonarQube Quality Gate tự vô hiệu hóa yêu cầu của các kiểm thử độc lập.**

## 36. Ma trận 40 ca kiểm thử ngoại lệ, phiên bản và giấy phép

Các ca mô tả tình huống **sandbox/test project hoặc review dữ liệu an toàn**. Không cố làm hỏng production license, sửa permissions thực hoặc tắt rules trên hệ thống đang vận hành để “thử”.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| EX01 | Open issue có trace/source thực | Giữ Open cho tới remediation hoặc quyết định hợp lệ |
| EX02 | Issue chỉ sai vì analyzer hiểu nhầm PreparedStatement bind | False positive có evidence |
| EX03 | SQL template nối input trước prepareStatement | Không False positive; fix raw SQL |
| EX04 | SSRF source→sink có verified egress allowlist | Risk acceptance có approval/expiry nếu policy cho phép |
| EX05 | SSRF không có kiểm soát bù, service có cloud credentials | Không Accept tùy tiện; escalate |
| EX06 | Hotspot cookie session thiếu Secure | Review/fix theo ingress và session policy |
| EX07 | Hotspot review xong nhưng fix pending | Acknowledged với owner; không gọi fixed |
| EX08 | Hotspot được Safe khi chưa review code/ingress | Không đạt governance |
| EX09 | False positive đã đánh từ trước, library version đổi | Reopen/re-evaluate nếu semantics thay đổi |
| EX10 | Accepted hết hạn | POLICY_BLOCK/reopen theo policy |
| EX11 | Accepted có approver nhưng không có residual risk rationale | Review không hợp lệ |
| EX12 | Accept bulk 200 security findings | Yêu cầu governance, không auto approve |
| EX13 | Một line có NOSONAR và new security rule match | Cảnh báo suppression quá rộng |
| EX14 | Generated source được loại hết scan | Phải chứng minh không bỏ security-critical code |
| EX15 | Rule×file exclusion chỉ đúng generated path | Other source findings vẫn có |
| EX16 | Quality Profile disable toàn security rule | Change approval và detection gap recorded |
| EX17 | Issue bị Fixed vì file excluded chứ không sửa code | Không coi remediation verified |
| EX18 | Quality Gate xanh sau nhiều Accepted, code không đổi | Report residual accepted risk separately |
| EX19 | PR analysis upload thành công, Compute Engine lỗi | INCOMPLETE |
| EX20 | SonarScanner run khác expected source SHA | STALE_RESULT |
| LIC01 | Không rõ product là Community/Server/Cloud | UNKNOWN, cần xác minh sản phẩm |
| LIC02 | Developer không có Administer System | Xin sanitized entitlement summary |
| LIC03 | Developer Edition muốn Enterprise Security Report | NOT_ENTITLED hoặc verify contract/tier |
| LIC04 | Enterprise không có Advanced Security add-on | Không nhận SCA/Advanced SAST tự động |
| LIC05 | Data Center có Advanced Security entitlement nhưng feature disabled | CONFIGURATION_GAP |
| LIC06 | Community Build PR target main trên supported version | Test theo docs feature table để VERIFY |
| LIC07 | Community Build PR target develop | Không mặc định được hỗ trợ; smoke test |
| LIC08 | Commercial Server PR analysis bật nhưng base branch không fetch | INCOMPLETE, không quy cho license |
| LIC09 | Additional branch không được quét do CI thiếu metadata | INCOMPLETE |
| LIC10 | License LOC vượt threshold, scan bị từ chối | LICENSE_BLOCKED, không 0 findings |
| LIC11 | 20 projects nhưng only 19 analyzed due to quota | Coverage gap, không khẳng định toàn bộ |
| LIC12 | Scanner ngôn ngữ mới chưa hỗ trợ syntax | VERSION_ANALYZER_GAP |
| LIC13 | Rule security tồn tại nhưng Quality Profile chưa activate | CONFIGURATION_GAP |
| LIC14 | Rule có trong docs bản mới nhưng instance cũ | NOT_SUPPORTED_IN_VERSION |
| LIC15 | License type evaluation đang active | Ghi evaluation/expiry, không giả production entitlement |
| LIC16 | Staging instance dùng sai production license activation | Kiểm contract/license admin; không tự copy |
| LIC17 | Database move làm Server ID/license invalid | TOOL_UNAVAILABLE until restored |
| LIC18 | Advanced Security enabled nhưng không có dependency data | Kiểm build/scan config, không suy đã có SCA output |
| LIC19 | Security Reports tab có nhưng report thiếu language mapping | PARTIAL/CONFIGURATION_GAP |
| LIC20 | Update đưa issues vào Sandbox | Triaging queue; không tự accept/fix |

### 36.1. Phân nhóm kiểm thử theo rủi ro

- **EX01–EX12:** decision và permissions ở cấp finding/hotspot.
- **EX13–EX17:** suppression, rule/profile và analysis coverage.
- **EX18–EX20:** gate integrity, Compute Engine và provenance.
- **LIC01–LIC05:** product/edition/add-on verification.
- **LIC06–LIC09:** branch/PR feature và CI prerequisites.
- **LIC10–LIC15:** LOC, language, profile và license status.
- **LIC16–LIC20:** staging/migration, SCA/report và version update.

Không thể dùng một scanner để “pass” toàn ma trận. Nhiều cases là **governance/platform contract tests**, không phải SAST vulnerability detectors.

### 36.2. Định nghĩa bằng chứng chuẩn cho một ca

~~~text
testCaseId: EX02
expected: issue false positive only after valid evidence
product/version/edition: [verified]
project/branch/SHA: [record]
role/permission: [authorized reviewer]
preconditions: [rule active, analyzed source]
action: [review source + set status]
observed: [Activity + metrics impact]
result: PASS / FAIL / INCOMPLETE / NOT_APPLICABLE
evidenceRef: [restricted artifact]
riskOwner: [team]
reviewDate: [date]
~~~

### 36.3. Test rủi ro cao phải dùng fixture

Không thử xóa production Quality Profile để xem CI fail hay dùng license admin account của người khác. Có thể tạo một **sandbox project** có fixture code không khai thác, chạy scan trên đúng source SHA, kiểm rule/status/permission và reset dữ liệu sau test.

### 36.4. Đọc tình trạng “không chạy được”

Một case fail vì thiếu quyền hoặc scanner error cần trạng thái **INCOMPLETE** và log nguyên nhân, không được gộp với **NOT_ENTITLED**. Chỉ gọi không có license khi đã kiểm **edition/entitlement và docs đúng version**.

## 37. Bài tập tình huống kèm hướng giải

### Bài 1 — Developer đề nghị False positive cho lỗi khó sửa

**Tình huống:** SonarQube báo raw SQL concat từ HTTP input. Developer nói lỗ hổng khó khai thác vì endpoint chỉ nhân viên dùng.

**Hướng giải:** Không phải FP nếu dataflow/SQL syntax đúng. Đánh giá quyền nhân viên, controls, fix parameter binding. Nếu bắt buộc hoãn, cần Accepted có risk approval theo policy, không FP.

### Bài 2 — Vấn đề được đánh Accepted nhưng người duyệt đã nghỉ

**Tình huống:** Issue Accepted 18 tháng, không rõ owner và expiry.

**Hướng giải:** Governance record không đủ. Đưa vào review queue, risk owner mới đánh giá lại; reopen/policy block nếu không có approval hợp lệ.

### Bài 3 — Quality Gate từ đỏ thành xanh trong một phút

**Tình huống:** Không có commit mới, nhưng 35 vulnerabilities chuyển sang Accepted.

**Hướng giải:** Kiểm Activity/permissions/bulk change, approvals và residual risk. Gate xanh không chứng minh code fix; independent policy gate có thể chặn.

### Bài 4 — Developer không thấy nút False positive

**Tình huống:** Người xem được issue nhưng không thể đổi status.

**Hướng giải:** Kiểm quyền **Administer Issues**, project/branch/status và UI version. Không dùng tài khoản system admin của người khác.

### Bài 5 — Cookie Hotspot review xong, chưa sửa

**Tình huống:** Security engineer đã xác định cookie session cần Secure flag, fix pending.

**Hướng giải:** Chọn Acknowledged/pending theo hotspot workflow, có owner và due date; không đặt Safe hoặc Fixed trước khi xác minh.

### Bài 6 — Hotspot Safe vì cookie không nhạy cảm

**Tình huống:** Theme cookie không chứa identity, browser policy/ingress đã được review.

**Hướng giải:** Có thể Safe khi evidence xác nhận không thay đổi cần thiết theo rule/context. Ghi lý do, review trigger, không suy toàn cookie trong project an toàn.

### Bài 7 — NOSONAR giải quyết nhanh noise

**Tình huống:** Một dòng có issue maintainability và developer thêm NOSONAR.

**Hướng giải:** NOSONAR có thể che mọi issues tương lai trên dòng, kể cả security. Ưu tiên sửa code/issue FP có evidence/rule×file scope. Nếu vẫn dùng, governance.

### Bài 8 — Một rule báo FP ở 100 files generated

**Tình huống:** Team muốn deactivate rule toàn organization.

**Hướng giải:** Xem scope rule+path hẹp, generated source và build risk; test source files khác vẫn bị báo. Tắt global chỉ khi có review/alternative control.

### Bài 9 — Accepted do egress deny nhưng đã đổi cluster CNI

**Tình huống:** Network policy từng được verified, hạ tầng mới không enforce.

**Hướng giải:** Waiver condition không còn. Reopen/escalate, test egress trong sandbox và sửa SSRF code nếu cần.

### Bài 10 — Fixed nhưng source file không được scan

**Tình huống:** An issue biến mất vì người khác thêm source exclusion.

**Hướng giải:** Không được đóng remediation. Khôi phục coverage, scan lại, review PR diff và regression test.

### Bài 11 — Community Build và PR target develop

**Tình huống:** Team thấy docs PR support nhưng feature không chạy trên target develop.

**Hướng giải:** Phân biệt Community limited PR-to-main từ feature table, version-specific docs và Server thương mại. Thử trên fixture, ghi PARTIAL/NOT_SUPPORTED, không giả lỗi bảo mật.

### Bài 12 — Developer Edition muốn Security Reports Enterprise

**Tình huống:** Chức năng báo cáo không hiển thị.

**Hướng giải:** Kiểm tier và docs; không kết luận application không có findings. Nếu must-have, cân nhắc upgrade entitlement hoặc alternative reporting.

### Bài 13 — Enterprise mua nhưng không có Dependencies tab

**Tình huống:** Team kỳ vọng SCA đi cùng Enterprise.

**Hướng giải:** Kiểm **Advanced Security add-on** và enablement, license Additional Features, build/dependency inputs. Enterprise không tự đồng nghĩa add-on.

### Bài 14 — License quá LOC nhưng CI vẫn xanh vì continue-on-error

**Tình huống:** Server từ chối scan mới, pipeline không fail.

**Hướng giải:** Mark LICENSE_BLOCKED/INCOMPLETE; sửa CI error handling và tăng LOC theo policy. Không giảm scope security-critical để lách quota.

### Bài 15 — Security scanner mới không hiểu Java version

**Tình huống:** Source dùng Java feature mới, reports có ít findings hơn trước.

**Hướng giải:** Kiểm server/analyzer/scanner compatibility, parser errors, build outputs và positive fixtures. Trạng thái INCOMPLETE nếu language coverage mất.

### Bài 16 — Rule mới sau upgrade phát finding trên code cũ

**Tình huống:** Không có commit mới nhưng new security alerts.

**Hướng giải:** Triage như issue có thể thật; ghi introduced-by-analyzer-update, không auto FP vì code cũ. Dùng Sandbox nếu được cấu hình để review không tạo surprise gate.

### Bài 17 — 200 findings đang In sandbox

**Tình huống:** Quality Gate vẫn xanh, backlog không ai xử lý.

**Hướng giải:** Sandbox không phải nơi cất vĩnh viễn. Thiết lập triage SLA, owner, priority và external gate khi backlog quá lớn/critical.

### Bài 18 — PR scan upload xong nhưng gate chưa hiện

**Tình huống:** Scanner exit 0, server Compute Engine còn processing.

**Hướng giải:** Pending, không PASS. Bật appropriate qualitygate.wait hoặc chờ API/CI integration; timeout/error là INCOMPLETE.

### Bài 19 — Imported Semgrep issue FP trong SonarQube

**Tình huống:** Team nghĩ source Semgrep CI sẽ tự biết suppression.

**Hướng giải:** Không tự đồng bộ. Ghi mapping và xử lý bằng rule tuning/suppression tại nguồn theo policy, giữ canonical issue evidence.

### Bài 20 — ZAP phát BOLA trong khi SonarQube PASS

**Tình huống:** Authenticated user A đọc được dữ liệu tenant B trong sandbox.

**Hướng giải:** SonarQube SAST Gate không thay authorization integration tests. Confirm runtime finding và chặn release theo severity/policy.

### Bài 21 — License expiring sau hai tuần

**Tình huống:** Sprint chuẩn bị release, license sắp hết và LOC gần quota.

**Hướng giải:** Escalate license admin, gia hạn entitlement, kiểm staging licenses và chạy lại scanner sau renewal. Không tắt gate để tránh tốn thời gian.

### Bài 22 — Data Center có nhiều nodes nhưng report cho một project trống

**Tình huống:** Team cho rằng DCE bảo đảm mọi security detector.

**Hướng giải:** DCE là edition/topology, cần rules/language/build inputs/Advanced Security entitlement riêng. Không suy mọi tính năng hoạt động chỉ từ edition.

### Bài 23 — False positive chỉ đúng ở branch main

**Tình huống:** Một issue cùng vị trí trong branch release nhưng guard khác.

**Hướng giải:** Xem source SHA/branch-specific code, status synchronization behavior và review từng context; đừng áp quyết định FP của main khi điều kiện khác.

### Bài 24 — Scanner báo 0 issue sau khi Quality Profile bị reset

**Tình huống:** App team thấy dashboard sạch.

**Hướng giải:** Kiểm activated rules, source files analyzed và positive fixture. Ghi CONFIGURATION_GAP/INCOMPLETE, không coi kết quả an toàn.

## 38. Câu hỏi tự đánh giá và đáp án

**Câu 1.** Accepted khác False positive ở điểm nào?

**Đáp án:** Accepted thừa nhận issue có thể đúng nhưng được hoãn/không sửa theo quyết định; False positive chỉ phù hợp khi analyzer kết luận sai về code.

**Câu 2.** Một issue được chuyển Accepted có còn là lỗ hổng trong code không?

**Đáp án:** Có thể còn nguyên. SonarQube có thể không tính Accepted vào ratings/gate; cần waiver với owner, approval, expiry và residual risk.

**Câu 3.** Khi nào SonarQube đánh một issue Fixed?

**Đáp án:** Thông thường sau analysis tiếp theo không còn phát hiện issue; phải kiểm lý do biến mất là code fix thật chứ không vì scope/rule/parser bị thay.

**Câu 4.** Một Security Hotspot có mặc định là vulnerability không?

**Đáp án:** Không. Nó là điểm code cần security review để quyết định Safe, Fixed hoặc Acknowledged.

**Câu 5.** Security Hotspot Acknowledged có được tính reviewed không?

**Đáp án:** Trong metric Security Hotspots Reviewed, Acknowledged là trạng thái reviewed, nhưng không có nghĩa đã sửa.

**Câu 6.** Ai có quyền Accept hoặc False positive issue?

**Đáp án:** Người có **Administer Issues** trong SonarQube; riêng việc chấp nhận rủi ro doanh nghiệp cần phê duyệt theo chính sách tổ chức.

**Câu 7.** Ai đổi trạng thái hotspot?

**Đáp án:** Người có **Administer Security Hotspots** và quyền xem tương ứng trên project private.

**Câu 8.** Vì sao không nên dùng NOSONAR rộng rãi?

**Đáp án:** Nó có thể suppress tất cả issues hiện tại và tương lai trên dòng, kể cả security findings mới.

**Câu 9.** Rule×file exclusion khác loại source khỏi analysis thế nào?

**Đáp án:** Rule×file exclusion chặn những findings phù hợp rule/path; source exclusion khiến analyzer không kiểm cả file.

**Câu 10.** Deactivate một Quality Profile rule có ảnh hưởng gì?

**Đáp án:** Mọi project/source chịu profile đó có thể không còn phát hiện rule, phạm vi lớn hơn issue-level suppression.

**Câu 11.** Tại sao Quality Gate xanh chưa đủ làm bằng chứng release an toàn?

**Đáp án:** Gate chỉ đo policy trên scan scope/rules, có thể bỏ Accepted/FP; các SAST/DAST và authorization tests khác vẫn cần.

**Câu 12.** SonarScanner upload analysis thành công có nghĩa Quality Gate Passed không?

**Đáp án:** Không. Compute Engine xử lý bất đồng bộ; phải đợi gate result hoặc dùng qualitygate.wait khi hỗ trợ.

**Câu 13.** SonarQube Community Build và SonarQube Server Developer có giống không?

**Đáp án:** Không. Đây là các product/tier khác nhau, đặc biệt ở branch/PR features. Đọc docs đúng version và smoke test.

**Câu 14.** Có thể suy mọi PR được hỗ trợ từ bảng Community Build hiện nay không?

**Đáp án:** Không. Bảng có giới hạn PR target main ở phiên bản được mô tả; xác minh version và từng target branch.

**Câu 15.** Enterprise edition có tự bao gồm Advanced Security add-on không?

**Đáp án:** Không tự động. Cần kiểm entitlement/additional features, enablement và positive test phù hợp.

**Câu 16.** Advanced SAST và core taint analysis có đồng nghĩa không?

**Đáp án:** Không. Advanced SAST là khả năng add-on mở rộng phân tích tương tác với dependencies; core security/taint có capabilities riêng theo edition/language.

**Câu 17.** Kiểm edition và LOC Server ở đâu?

**Đáp án:** Với quyền Administer System, ở **Administration → Configuration → License Manager**, kết hợp Administration → System cho version.

**Câu 18.** Khi LOC chạm giới hạn và Server từ chối analysis, kết luận gì?

**Đáp án:** LICENSE_BLOCKED/INCOMPLETE, không ghi 0 vulnerabilities. Xem capacity và gia hạn đúng policy.

**Câu 19.** License expiring có làm các issues cũ thành false positive không?

**Đáp án:** Không. Nó là vấn đề availability/entitlement; source findings vẫn cần review và fix.

**Câu 20.** Sandbox issues sau upgrade có tự là Fixed không?

**Đáp án:** Không. In sandbox là trạng thái chờ triage có thể không ảnh hưởng gate; cần review và chuyển Open/Accepted/FP phù hợp.

**Câu 21.** Vì sao update SonarQube có thể sinh new findings dù code không đổi?

**Đáp án:** Rules, analyzer, mapping hoặc default severity có thể đổi. Phải review kỹ thuật, không auto FP.

**Câu 22.** Một finding của Semgrep imported vào SonarQube được FP thì Semgrep CI tự hết alert?

**Đáp án:** Không mặc định. SonarQube external issue triage không đồng bộ ngược nguồn tool trừ khi có integration riêng.

**Câu 23.** Vì sao ZAP có thể tìm lỗ hổng trong khi SonarQube PASS?

**Đáp án:** ZAP quan sát runtime HTTP/identity/config, SonarQube là phân tích tĩnh; mỗi tool có coverage gap và nhiệm vụ khác.

**Câu 24.** Một issue đã Accepted ở main có luôn an toàn ở branch release không?

**Đáp án:** Không. Status synchronization phụ thuộc version/branch conditions, và code/controls có thể khác; kiểm từng artifact.

**Câu 25.** Cần gì trước khi đổi rule profile vì false positives?

**Đáp án:** Bằng chứng TP/FP, danh sách projects ảnh hưởng, positive regression fixture, security approval, alternative control và rollback plan.

**Câu 26.** Chỉ một feature có trong tài liệu đủ để nói instance đã hỗ trợ chưa?

**Đáp án:** Chưa. Kiểm product/version/edition/license/feature enabled/permission và smoke test.

**Câu 27.** Vì sao mã nguồn không đổi nhưng accepted ratio tăng cần điều tra?

**Đáp án:** Có thể có bulk status changes làm ratings/gate đẹp hơn mà vulnerabilities chưa sửa.

**Câu 28.** Khi chuyển Server database khiến license invalid, nên làm gì?

**Đáp án:** Phối hợp license admin/vendor theo activation/unset/re-activate workflow, đánh CI scan INCOMPLETE cho đến khi restored.

**Câu 29.** Muốn đánh Hotspot Safe có cần exploit thử không?

**Đáp án:** Không nhất thiết; cần đánh giá code/config, guard và điều kiện runtime hợp pháp, có thể dùng test an toàn trên sandbox.

**Câu 30.** Tiêu chí cuối cùng của một ngoại lệ tốt là gì?

**Đáp án:** **Đúng phân loại, đúng phạm vi, có bằng chứng, owner, approver, thời hạn, trigger review và không che mất năng lực quét của công cụ.**

## 39. Checklist vận hành ngoại lệ và xác minh edition/license

### A. Xác minh context

- [ ] Đúng product: Community Build, Server, Cloud hay IDE.
- [ ] Ghi release/version/build chính xác của instance.
- [ ] Server edition/Cloud plan được xác minh từ nguồn có thẩm quyền.
- [ ] License type production/test/evaluation được ghi nếu có.
- [ ] License expiry và additional features được kiểm tra.
- [ ] LOC usage/headroom và cảnh báo capacity đã được xem.
- [ ] Không có license key hoặc credential trong issue/report công khai.
- [ ] Tài liệu được tham khảo đúng version và sản phẩm.
- [ ] Ghi instance mode: MQR hay Standard Experience.
- [ ] Có owner platform/license và security owner được phân công.

### B. Triage issue

- [ ] Scanner task và Compute Engine hoàn thành thành công.
- [ ] Project, branch/PR và source commit đúng.
- [ ] Analyzer, rule key, language và Quality Profile được ghi.
- [ ] Source/sink/code path đã được xem nếu finding liên quan dataflow.
- [ ] Guard/sanitizer được xác minh theo đúng API và context.
- [ ] Không dựa vào severity để suy exploitability mà chưa xem evidence.
- [ ] Bảo vệ runtime và controls đã được kiểm trong phạm vi có quyền.
- [ ] Kết luận giữ Open, False positive, Accepted hoặc Fixed có lý do.
- [ ] Có ticket/source evidence cho những finding security quan trọng.
- [ ] Mọi trường hợp scanner thiếu scope/parser được đánh INCOMPLETE.
- [ ] Không gọi "khó khai thác" là false positive.
- [ ] Không gọi "Accepted" là code đã sửa.
- [ ] Không gọi "Fixed" chỉ vì file bị ignore sau scan.

### C. Ngoại lệ Accepted

- [ ] Vấn đề và residual risk được mô tả rõ.
- [ ] Data classification và affected asset đã xác định.
- [ ] Compensating controls có evidence.
- [ ] Risk owner và approver đúng thẩm quyền.
- [ ] Ghi start/expiry và date review.
- [ ] Có remediation plan và ticket.
- [ ] Có triggers reopen khi code/network/license/rule đổi.
- [ ] Không Accept security-critical finding theo bulk không review.
- [ ] Accepted vulnerabilities được theo dõi ngoài Quality Gate.
- [ ] Policy block được thực thi khi waiver hết hạn.
- [ ] Trạng thái ở branch/PR được review khi merge/rebase.
- [ ] Exception record tránh raw token/PII/source secret.

### D. False positive

- [ ] Chứng minh analyzer nhầm API/flow/guard hoặc build context.
- [ ] Negative fixture/test hoặc code evidence độc lập.
- [ ] Chỉ đánh đúng finding instance.
- [ ] Không tắt rule toàn profile nếu không có quyết định riêng.
- [ ] Reviewer và decision comment được lưu.
- [ ] Có trigger khi analyzer/framework nâng cấp.
- [ ] Có kế hoạch reopen nếu semantics thay đổi.
- [ ] FP rate được theo dõi để cải thiện ruleset.
- [ ] Không gộp cả duplicate finding từ tool khác thành FP.
- [ ] Không coi status FP trong SonarQube đã đồng bộ nguồn external tool.

### E. Security Hotspots

- [ ] Phân biệt Hotspot với security issue/vulnerability.
- [ ] Có reviewer biết threat model.
- [ ] Đọc What’s the risk? và Assess the risk của rule.
- [ ] Kiểm thực tế controls theo source và runtime context.
- [ ] To review có owner và SLA.
- [ ] Acknowledged không được coi Fixed.
- [ ] Safe có evidence về risk và các controls.
- [ ] Fixed đã được kiểm source diff/build và regression.
- [ ] Reviewed metric được diễn giải đúng, không là "all secure".
- [ ] Triggers review lại sau upgrade/gateway/identity change đã ghi.

### F. Suppressions và rule management

- [ ] NOSONAR được kiểm trước khi chấp nhận.
- [ ] Inline suppression không che security issues tương lai ngoài ý muốn.
- [ ] Rule×file exclusion được dùng thay blanket rule disable nếu phù hợp.
- [ ] Source excluded phải thật sự ngoài scope hoặc có alternative tests.
- [ ] Generated code được xem có deploy/security impact không.
- [ ] Quality Profile rule changes có reviewer và expected impact.
- [ ] Positive fixture vẫn được phát hiện sau scope/profile change.
- [ ] Không tắt rule vì deadline hoặc chỉ một finding không muốn sửa.
- [ ] Quality Gate conditions có owner và change log.
- [ ] Phân tích các thay đổi gate không có code diff.

### G. Verify capability by version/license

- [ ] Branch/PR feature được test với đúng product/version.
- [ ] Community Build giới hạn target branch đã được kiểm thực.
- [ ] Developer/Enterprise/Data Center entitlements được xác minh.
- [ ] Security Reports availability và language scope đã thử.
- [ ] Advanced Security cần entitlement riêng nếu áp dụng.
- [ ] SCA/Dependencies/SBOM đã có positive proof thay vì chỉ UI tab.
- [ ] Taint analysis core và Advanced SAST được phân biệt.
- [ ] Rule phải active trong Quality Profile của project.
- [ ] Đã phân biệt license limitation với permission/config error.
- [ ] Server ID/license khi migration được quản lý theo vendor workflow.
- [ ] License staging/production/evaluation sử dụng đúng hợp đồng.
- [ ] LOC limit không bị vượt hoặc scanner errors được ghi INCOMPLETE.
- [ ] Với feature chưa test, ghi DOCUMENTED/CONFIGURED chứ không VERIFIED.
- [ ] Version upgrade có trước–sau scan evidence, analyzer diff và review backlog.

### H. CI/CD, SAST/DAST và bàn giao

- [ ] Đúng source SHA, expected branch và analyzed project.
- [ ] Scanner exit được đánh giá độc lập với quality gate result.
- [ ] Compute Engine hoàn thành và quality gate actual được đọc.
- [ ] Nếu qualitygate.wait cấu hình, timeout/failure không bị bỏ qua.
- [ ] Không dùng continue-on-error mà thiếu policy gate.
- [ ] Accepted/waiver controls được kiểm độc lập với rating.
- [ ] Semgrep/CodeQL findings được correlate theo instance, giữ provenance.
- [ ] ZAP/DAST chạy trên authorized isolated target, có auth/coverage check.
- [ ] Security regression tests về tenant/role/state không bị thay bằng SAST rating.
- [ ] Không coi no-alerts scan khi rules/profiles disabled là PASS.
- [ ] Report chứa đúng scanner/tool/server/rule versions.
- [ ] Artifacts và exception comments được redacted, có ACL/retention.
- [ ] Risk exceptions được review theo lịch và sau code/infra change.
- [ ] Có người chịu trách nhiệm sửa các NOT_ENTITLED/COVERAGE_GAP.
- [ ] Có kế hoạch quay lại chạy scan sau license outage/migration.
- [ ] Bản sửa chỉ được đóng khi retest đúng build/source đã hoàn chỉnh.

## 40. Mẫu báo cáo bàn giao quyết định ngoại lệ và năng lực công cụ

Một bản báo cáo ngắn giúp Prime/lead/AppSec hoặc người review tiếp theo **phân biệt điều đã xác minh với điều chỉ được giả định**.

### 40.1. Schema báo cáo nội bộ

~~~yaml
# Reporting template, not a native SonarQube API schema.
assessmentId: "SONAR-EX-CAPABILITY-DEMO"
date: "2026-12-07"
target:
  product: "SonarQube Server"
  serverVersion: "RECORD_ACTUAL_VERSION"
  edition: "RECORD_ACTUAL_EDITION"
  licenseType: "RECORD_LICENSE_TYPE"
  licenseExpiresAt: "RECORD_DATE"
  additionalFeatures: "RECORD_ENABLED_ENTITLEMENTS"
  projectKey: "billing-api"
  sourceCommit: "RECORD_SHA"
  scmContext: "PR #381 to main"
scan:
  status: "COMPLETE_OR_INCOMPLETE"
  computeEngineTask: "RECORD_TASK_STATUS"
  qualityGate: "PASSED_OR_FAILED_OR_UNKNOWN"
  languageCoverage: "RECORD_SUPPORTED_MODULES"
  activatedSecurityRules: "RECORD_PROFILE_AND_VERSION"
exceptions:
  openSecurityIssues: "COUNT"
  acceptedIssues: "COUNT"
  acceptedWithValidApprovalAndExpiry: "COUNT"
  falsePositivesReviewed: "COUNT"
  hotspotsToReview: "COUNT"
  hotspotsSafeOrFixed: "COUNT"
  sandboxedIssues: "COUNT_IF_APPLICABLE"
  excludedRulesAndFiles: "RECORD_APPROVED_SCOPE"
capabilities:
  branchAnalysis: "VERIFIED_OR_PARTIAL_OR_NOT_ENTITLED"
  pullRequestAnalysis: "VERIFIED_OR_PARTIAL_OR_NOT_ENTITLED"
  securityReports: "VERIFIED_OR_NOT_ENTITLED_OR_UNTESTED"
  advancedSecurity: "CHECK_ENTITLEMENT_AND_SCAN"
  qualityGateCI: "VERIFIED_OR_INCOMPLETE"
otherScanners:
  semgrep: "RUN_AND_TRIAGE_STATUS"
  codeql: "RUN_AND_TRIAGE_STATUS"
  zap: "AUTHORIZED_SCOPE_AND_COVERAGE_STATUS"
decision:
  verdict: "PASS_FOR_TESTED_SCOPE_OR_FAIL_OR_REVIEW_OR_INCOMPLETE"
  owner: "ASSIGNED_TEAM"
  approver: "AUTHORIZED_ROLE"
  evidence: "RESTRICTED_ARTIFACT_REFERENCE"
  nextReview: "DATE_OR_TRIGGER"
~~~

### 40.2. Hướng dẫn đọc báo cáo

- **VERIFIED** đòi hỏi đúng version + entitlement + config + test bằng chứng.
- **PARTIAL** phải nêu phần có/không được hỗ trợ.
- **NOT_ENTITLED** dựa edition/license/contract, không chỉ một lỗi permission.
- **INCOMPLETE** nói chưa thể kết luận vì scan/build/server/feature proof lỗi.
- **Accepted issues** vẫn nằm trong risk backlog ngoài quality gate.
- **False positives** cần rationale, không dùng để làm sạch dashboard.
- **Hotspots Safe/Acknowledged** không đồng nghĩa đã sửa hết.
- **Scan pass** phải gắn source SHA, ruleset và data/authorization scope.
- **Owner và review date** là điều kiện duy trì kết quả theo thời gian.

### 40.3. Kết luận thực hành

Một quy trình SonarQube lành mạnh không chỉ hỏi **“Có bao nhiêu alerts?”**, mà hỏi **“Những alerts nào đã được sửa, alerts nào analyzer sai, rủi ro nào được chấp nhận đúng quyền, scanner đã có license/edition và thực sự chạy những phép kiểm nào?”**. Khi bốn nhóm câu hỏi này có bằng chứng, Quality Gate mới là tín hiệu hữu ích trong DevSecOps.

## Tài liệu tham khảo chính thức

Các nguồn dưới đây là **tài liệu vendor/tiêu chuẩn**, người đọc cần đổi phần version trong URL cho khớp instance. Bài sử dụng **SonarQube Server 2026.1 LTA** làm nguồn tham chiếu, không tuyên bố đó là phiên bản duy nhất có thể sử dụng.

- [SonarQube Server 2026.1 — Editing issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/managing) — Accept, False positive, reopen, comments, bulk change và NOSONAR.
- [SonarQube Server 2025.6 — Issue management solution](https://docs.sonarsource.com/sonarqube-server/2025.6/user-guide/issues/solution-overview) — issue lifecycle, Accepted/FP/Fixed và branch synchronization (đối chiếu 2026.1 của instance).
- [SonarQube Server 2026.1 — Introduction to issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/introduction) — types, severities, code locations và flows.
- [SonarQube Server 2026.1 — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/security-hotspots) — To review/Acknowledged/Fixed/Safe và review steps.
- [SonarQube Server 2026.1 — Measures and metrics definitions](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/code-metrics/metrics-definition) — accepted_issues, false_positive_issues, security_hotspots_reviewed.
- [SonarQube Server 2025.6 — Project permissions](https://docs.sonarsource.com/sonarqube-server/2025.6/project-administration/setting-project-permissions) — Administer Issues, Administer Security Hotspots và project access.
- [SonarQube Server 2025.6 — Advanced exclusions](https://docs.sonarsource.com/sonarqube-server/2025.6/project-administration/adjusting-analysis/setting-analysis-scope/advanced-exclusions) — rule×path issue exclusions.
- [SonarQube Server 2026.1 — Triaging issues in Sandbox](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/triaging-issues-in-sandbox) — feature sandbox và điều kiện không tính gate.
- [SonarQube Server 2026.1 — Connected mode](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/connected-mode) — đồng bộ Accepted/FP/Quality Profile tới SonarQube for IDE.
- [SonarQube Community Build — Feature comparison table](https://docs.sonarsource.com/sonarqube-community-build/feature-comparison-table) — sự khác biệt Community Build, Cloud và Server, giới hạn branch/PR.
- [SonarQube Community Build — Analysis overview](https://docs.sonarsource.com/sonarqube-community-build/analyzing-source-code/analysis-overview) — main branch scanning và CI flow.
- [SonarQube Server 2025.1 — PR analysis](https://docs.sonarsource.com/sonarqube-server/2025.1/analyzing-source-code/pull-request-analysis/introduction) — commercial PR workflow (so bản đang dùng).
- [SonarQube Server 2026.1 — Online license management](https://docs.sonarsource.com/sonarqube-server/2026.1/instance-administration/license-administration/online-license-management) — License Manager, editions, entitlement, activation và additional features.
- [SonarQube Server 2026.1 — Server ID based license](https://docs.sonarsource.com/sonarqube-server/2026.1/instance-administration/license-administration/server-id-based-license-key) — server ID, license activation/migration.
- [SonarQube Server 2026.1 — Lines of Code](https://docs.sonarsource.com/sonarqube-server/2026.1/server-update-and-maintenance/monitoring/lines-of-code) — LOC quota, largest branch, license threshold.
- [SonarQube Server 2026.1 — Advanced Security Introduction](https://docs.sonarsource.com/sonarqube-server/2026.1/advanced-security/introduction) — Enterprise add-on, Advanced SAST, SCA và entitlements.
- [SonarQube Server 2026.1 — Viewing dependencies](https://docs.sonarsource.com/sonarqube-server/2026.1/advanced-security/viewing-dependencies) — dependency analysis và SBOM theo entitlement.
- [SonarQube Server 2026.1 — Regulatory reports](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/viewing-reports/regulatory-reports) — availability/contents của reports.
- [SonarQube Server 2026.1 — LTA release notes](https://docs.sonarsource.com/sonarqube-server/2026.1/server-update-and-maintenance/lta-to-lta-release-notes) — thay đổi rules, analysis, reporting và add-on theo version.
- [SonarQube Server — CI integration overview](https://docs.sonarsource.com/sonarqube-server/2025.3/analyzing-source-code/ci-integration/overview) — qualitygate.wait và scanner/Compute Engine behavior (kiểm version tương ứng).
- [Semgrep Documentation](https://semgrep.dev/docs/) — đối chiếu SAST rules và false-positive workflow.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source-to-sink queries và code scanning.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST proxy/scanner, scope và authentication.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — methodology runtime validation.

**Ghi nhớ:** **False positive** chỉ dành cho **lỗi phân tích**; **Accepted** là **rủi ro/công việc chưa sửa được chấp nhận có điều kiện**, còn **Security Hotspot Safe** là **kết luận review theo context**. Một trạng thái làm Quality Gate xanh không đồng nghĩa code đã an toàn. Tính năng SonarQube chỉ được coi **VERIFIED** sau khi xác minh **product → version → edition → license/add-on → configuration → permission → test result**. Với rủi ro chưa sửa, giữ **owner, approver, expiry, bằng chứng và kế hoạch mở lại**, và dùng Semgrep/CodeQL/ZAP cùng regression tests bổ trợ đúng phạm vi thay vì dùng một công cụ để kết luận mọi thứ.
