# Phân biệt sai dương, chấp nhận rủi ro và lỗi đã xác minh

## Mục tiêu bài học

Một báo cáo **Semgrep** có thể chỉ ra lời gọi `findById(id)` trong controller Java, một kết quả **CodeQL** có thể theo dõi luồng dữ liệu từ tham số HTTP tới lệnh SQL, và **ZAP** có thể đánh dấu một response mang dấu hiệu XSS hoặc thiếu security header. Nhưng **cảnh báo của công cụ không tự động là lỗ hổng đã được xác minh**; ngược lại, một lỗ hổng có thật cũng không trở thành **sai dương** chỉ vì đội phát triển chưa có thời gian sửa và được phê duyệt để tạm thời chấp nhận rủi ro.

Bài thuộc chương **Phân loại và ưu tiên** của module **DEVSECOPS_SAST_DAST**, nơi người học phân biệt **phân tích bảo mật tĩnh SAST** với **kiểm thử bảo mật động DAST**, biết chọn công cụ như **Semgrep, CodeQL, ZAP**, đọc kết quả, xác minh cảnh báo sai và đưa những kiểm tra phù hợp vào **CI/CD**.

Trọng tâm của bài là ba trạng thái cần tách bạch trong mọi chương trình quản lý lỗ hổng:

1. **Sai dương — false positive (FP):** phép kiểm phát tín hiệu nhưng bằng chứng đủ tin cậy cho thấy điều kiện lỗ hổng mà tín hiệu nêu **không tồn tại** trong phạm vi và ngữ cảnh được đánh giá.
2. **Lỗi đã xác minh — confirmed finding/true positive (TP):** bằng chứng cho thấy một điều kiện vi phạm chính sách an ninh hoặc một lỗ hổng cụ thể **thực sự tồn tại** trong phạm vi đã xác định.
3. **Chấp nhận rủi ro — risk acceptance:** một **rủi ro có thật** được người có thẩm quyền quyết định **tạm hoặc lâu dài giữ lại** theo chính sách, với phạm vi, lý do, biện pháp bù, thời hạn và điều kiện xem xét lại. Đây là **quyết định quản trị**, không phải kết luận công cụ sai.

Sau bài học, bạn có thể:

- Phân biệt **finding, alert, vulnerability, weakness, exposure, false positive, false negative, unverified, accepted risk, fixed** và **scan/coverage failure**.
- Xây tiêu chí xác minh có bằng chứng cho từng loại kết quả SAST và DAST, không dựa chỉ vào severity hoặc mã HTTP.
- Ghi nhận thông tin **source–sink, guard, runtime reachability, policy, chủ sở hữu tài sản và ảnh hưởng** mà không thực hiện kiểm thử vượt quyền.
- Thực hiện quy trình từ **detection → verification → severity/priority → disposition → remediation/acceptance → regression → closure**.
- Thiết kế hồ sơ chấp nhận rủi ro có **scope, risk owner, expiry, compensating controls, trigger và phê duyệt**.
- Xây CI/CD quality gate phân biệt **lỗi đã xác minh, cảnh báo chưa xử lý, suppression có hạn và scan chưa đủ độ bao phủ**.

> **Phạm vi thực hành:** Chỉ đọc mã, kiểm tra hệ thống và dùng tài khoản/đối tượng **đã được chủ sở hữu cho phép**. Các URL, mã nguồn, token, tài khoản và hồ sơ finding dưới đây là ví dụ giả lập; không tự chạy các thử nghiệm có tác dụng phụ, không sử dụng session của người khác, không khai thác dữ liệu nhạy cảm để “chứng minh” tác động.

## 1. Định nghĩa chính xác: phát hiện khác kết luận

### 1.1. Ba tầng của một cảnh báo

Khi một scanner báo “possible SQL injection”, thông tin có ít nhất ba tầng:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tín hiệu (signal/alert)** | Quy tắc/công cụ quan sát thấy gì? | Semgrep thấy nối chuỗi đầu vào gần một truy vấn SQL |
| **Giả thuyết bảo mật (hypothesis)** | Tín hiệu có thể đại diện cho sai sót nào? | Dữ liệu do client kiểm soát đi vào cấu trúc câu SQL mà không được parameterize |
| **Kết luận đã xác minh (verified finding)** | Điều kiện lỗi có tồn tại trên đường thực thi nằm trong phạm vi không? | Luồng source→sink có thể tới câu SQL với input không đáng tin, không có guard phù hợp |

**Một alert là lời mời điều tra, không phải phán quyết.** Tín hiệu có thể rất mạnh hoặc rất yếu tùy loại rule, mô hình phân tích, phiên bản công cụ và chất lượng dữ liệu đầu vào.

Ngược lại, bằng chứng về lỗ hổng có thể đến từ **code review, integration test, kiểm thử hành vi an toàn, log được phép hoặc kiểm soát triển khai** mà scanner tự động không báo. Không lấy “tool tìm thấy 0” làm bằng chứng không có lỗ hổng.

### 1.2. Từ điển trạng thái

| Nhãn | Ý nghĩa | Không được hiểu thành |
| --- | --- | --- |
| **New / Untriaged** | Cảnh báo mới, chưa được review | Lỗi thật, FP hoặc rủi ro được chấp nhận |
| **Needs investigation / Unverified** | Chưa đủ bằng chứng để xác minh hoặc bác bỏ | FP |
| **Confirmed / TP** | Có bằng chứng đủ cho vấn đề bảo mật trong phạm vi đã định | Chắc chắn khai thác thành công trong mọi môi trường |
| **False positive / FP** | Điều kiện mà alert nêu không đúng theo ground truth đã xác minh | Một vấn đề có thật nhưng tạm bị chặn hoặc chưa muốn sửa |
| **False negative / FN** | Vấn đề có thật trong **phạm vi kỳ vọng của phép kiểm** nhưng bị bỏ sót | Lỗi chưa từng được đưa vào scope hoặc scanner không chạy |
| **Risk accepted** | Rủi ro có thật được chấp nhận bởi risk owner có thẩm quyền | FP hoặc đã khắc phục |
| **Mitigated** | Tác động/khả năng xảy ra được giảm nhờ biện pháp bù | Lỗi gốc đã biến mất |
| **Fixed / Remediated** | Nguyên nhân đã được sửa, có bằng chứng xác minh theo phạm vi | Đã đóng ticket nhưng chưa test lại |
| **Duplicate** | Nhiều bản ghi mô tả cùng nguyên nhân hoặc cùng finding | Tất cả các route liên quan đều đã được sửa |
| **Out of scope** | Tài sản/đường kiểm tra nằm ngoài ROE đã duyệt | Không tồn tại rủi ro |
| **Scan failed** | Công cụ không hoàn thành hoặc thất bại về xác thực/extraction | True negative |
| **Coverage incomplete** | Chưa đánh giá được một phần cần đánh giá | FP hoặc “an toàn” |
| **Not applicable** | Quy tắc không áp dụng đối với tài sản/ngữ cảnh theo policy rõ | Tự động là FP của mọi scanner |

Trong một số hệ thống ticket, **severity**, **workflow status**, **triage verdict**, **risk disposition** là các trường tách nhau; ở nơi khác chúng bị gộp trong một dropdown. Dù UI thế nào, phải giữ **ngữ nghĩa riêng** để tránh “Accepted” bị hiểu thành “False positive”.

### 1.3. Sơ đồ phân biệt ba kết quả trọng tâm

~~~mermaid
flowchart TD
    A["Scanner / review đưa ra tín hiệu"] --> B["Xác minh tài sản, phiên bản, preconditions, chính sách"]
    B --> C{"Có đủ bằng chứng về điều kiện lỗ hổng?"}
    C -->|Chưa đủ| D["NEEDS_INVESTIGATION hoặc COVERAGE_GAP"]
    C -->|Không tồn tại; được chứng minh| E["FALSE_POSITIVE với lý do và evidence"]
    C -->|Tồn tại| F["CONFIRMED / TRUE_POSITIVE"]
    F --> G["Đánh giá severity, exposure, priority và owner"]
    G --> H{"Quyết định xử lý"}
    H -->|Sửa| I["Remediate + verify + regression"]
    H -->|Giảm thiểu tạm| J["Mitigation; lỗi/rủi ro vẫn được theo dõi"]
    H -->|Chấp nhận theo quyền hạn| K["RISK_ACCEPTED: scope + rationale + expiry"]
    K --> L["Review theo thời hạn/điều kiện thay đổi"]
    I --> M["Đóng sau kiểm chứng"]
    J --> L
~~~

**Lỗi đã xác minh** là nhận định về sự thật kỹ thuật và chính sách. **Chấp nhận rủi ro** là quyết định làm gì với sự thật đó. **Sai dương** là đánh giá lại tính đúng của chính tín hiệu. Ba chiều này không thể thay thế cho nhau.

### 1.4. Ba ví dụ cùng một rule, kết luận khác nhau

Giả sử SAST gắn cảnh báo “SQL query nhận dữ liệu đầu vào”:

- **Trường hợp A — FP:** request đi qua API nhận giá trị đã được framework **bind vào prepared statement**; rule nhìn vào chuỗi SQL mẫu hoặc helper có tên gây nhầm. Có bằng chứng từ code path và tests rằng input không thể thay đổi cấu trúc SQL ở sink được báo.
- **Trường hợp B — TP cần sửa:** handler thật nối query parameter chưa được kiểm tra vào câu SQL, query có thể chạy trong môi trường nằm trong scope. Đã đủ bằng chứng code/fixture; không nhất thiết phải thử với database chứa dữ liệu thật.
- **Trường hợp C — TP được chấp nhận rủi ro:** cùng sai sót B, nhưng endpoint chỉ chạy trong một hệ thống nội bộ tạm thời và lãnh đạo có thẩm quyền phê duyệt biện pháp bù, thời hạn sửa. Cảnh báo vẫn là **TP**, disposition là **risk accepted**, không phải FP.

Nếu chưa rõ endpoint có được triển khai hoặc code path có reachable không, nhãn trung thực là **needs investigation**, không được suy **FP** chỉ vì “chưa tái hiện”.

## 2. Lỗi đã xác minh: điều kiện, bằng chứng và giới hạn kết luận

### 2.1. “Đã xác minh” không luôn đồng nghĩa đã khai thác thành công

Có nhiều cách xác minh một weakness:

1. **Code-level evidence:** đường nguồn không tin cậy → sink nguy hiểm, không có guard thích hợp, ngữ cảnh thực thi rõ.
2. **Runtime evidence:** request trong phạm vi cho thấy dữ liệu trái quyền được trả về, response chứa thông tin lẽ ra không công khai, hoặc thao tác thử có side effect trái policy.
3. **Configuration evidence:** triển khai thực có một cấu hình vi phạm baseline, chẳng hạn endpoint quản trị mở công khai theo chính sách cấm.
4. **Design evidence:** yêu cầu nghiệp vụ và thiết kế xác thực/phân quyền cho thấy thiếu điều kiện bảo vệ tại một trust boundary, được owner xác nhận.

Không nên yêu cầu “phải khai thác sâu” làm điều kiện duy nhất để xác minh. Đối với thao tác xóa, thanh toán, secrets, quyền admin hoặc dữ liệu cá nhân, **code review + integration tests trên fixture** thường an toàn và đủ hơn cố gây hậu quả thực.

### 2.2. Bộ bằng chứng tối thiểu cho confirmed finding

| Trường | Cần trả lời | Ví dụ giả |
| --- | --- | --- |
| **Asset và version** | Module/file/URL, commit, build, image digest, environment nào? | `orders-service@abc1234`, staging |
| **Detector** | Tool/rule/query/version hoặc reviewer nào phát hiện? | `Semgrep org-rule-42` |
| **Security invariant** | Quy tắc nào bị vi phạm? | B không được đọc đơn của A |
| **Preconditions** | Đúng role/session/tenant/feature flag, object fixture, policy? | user A và B, đơn A101/B202 |
| **Observed** | Lỗi biểu hiện ở code hoặc hành vi nào? | B nhận dữ liệu đơn A101 |
| **Expected** | Hệ thống phải xử lý ra sao? | Từ chối hoặc trả dữ liệu không lộ theo contract |
| **Evidence** | Dòng code/trace/response redacted/assertion? | Testcase `AUTHZ-008`, log correlation ref |
| **Impact và scope** | Đọc/ghi gì, những đối tượng/route nào đã chứng minh? | Một endpoint đọc đơn trái quyền trong test fixture |
| **Limitations** | Những đường nào chưa kiểm tra? | Chưa thử batch/export |
| **Owner/reviewer** | Ai xác nhận và sửa? | App owner + AppSec |

Không ghi raw bearer token, session cookie, API key, nội dung khách hàng thật hoặc payload đủ tái sử dụng credential. Bằng chứng nhạy cảm phải được lưu ở kho có phân quyền và chỉ dẫn reference đã che dữ liệu.

### 2.3. Cấp độ tin cậy của bằng chứng

| Cấp | Bằng chứng | Cách diễn giải thận trọng |
| --- | --- | --- |
| **L0 — Signal only** | Alert với mô tả rule, chưa xem path/policy | Candidate cần triage |
| **L1 — Context corroborated** | Đã xác minh file, build, công cụ, sink, precondition cơ bản | Có cơ sở điều tra, chưa chắc TP |
| **L2 — Condition verified** | Code/config có hiệu lực hoặc test fixture chứng minh điều kiện yếu | Có thể kết luận confirmed trong phạm vi đó |
| **L3 — Behavior verified** | Runtime có phép xác minh tác động cụ thể, có baseline và log | Bằng chứng tác động mạnh hơn, nhưng không mở rộng ngoài scope |

Thang này là **mô hình học tập**, không phải chuẩn quốc tế bắt buộc. Không ép mọi finding lên L3 nếu việc thử tác động nguy hiểm hoặc ngoài quyền. Kết luận L2 có thể đủ để yêu cầu sửa, đặc biệt khi path và guard được chứng minh rõ.

### 2.4. Ranh giới của từ “đã xác minh”

Kết luận “BOLA được xác minh trên `GET /api/orders/{id}` của staging commit X” **không tự chứng minh**:

- Cùng lỗi tồn tại ở production build Y.
- Tất cả endpoint đều bị BOLA.
- Có thể truy cập mọi đơn hàng, mọi tenant hoặc mọi dữ liệu.
- Có thể thực hiện thao tác xóa hoặc chiếm quyền nếu chỉ thử read.
- Lỗi có thể khai thác qua WAF/CDN khác mà chưa kiểm tra.

Ngược lại, kết luận “không tái hiện ở production” **không xóa** bằng chứng confirmed ở staging nếu code/deployment chưa được đối chiếu. Phải liên kết **artifact + effective configuration + test path**.

## 3. Sai dương: chứng minh điều kiện cảnh báo không tồn tại

### 3.1. False positive khác “chưa tìm ra cách khai thác”

Một alert chỉ nên được đánh dấu **FP** khi có lý do kỹ thuật cụ thể và có thể kiểm chứng lại, ví dụ:

- **Rule match sai semantic:** API cùng tên được gọi ở ngữ cảnh không nguy hiểm.
- **Code path không liên quan:** phương thức chỉ nằm trong test fixture không được build/deploy vào ứng dụng được đánh giá.
- **Đã được bảo vệ thực sự:** validated guard, scoped repository query, prepared statement, framework encoding hoặc policy thực thi trước sink.
- **Mismatch môi trường/tài sản:** scanner gắn finding lên một image tag không tương ứng digest đang xét, hoặc báo nhầm thư viện/phiên bản.
- **DAST response misattribution:** nội dung “SQL error” là chuỗi tài liệu tĩnh, WAF page hoặc trang login, không phải lỗi SQL của application handler.

Tuy nhiên **chưa tái hiện** có thể do scanner thiếu login, payload bị WAF chặn, object không tồn tại, thời điểm hết phiên, rate limit hoặc code path yêu cầu một trạng thái nghiệp vụ đặc biệt. Những trường hợp này cần ghi **unverified/scan incomplete**, không đủ lý do đóng FP.

### 3.2. Những câu hỏi trước khi đánh dấu FP

1. Alert đang khẳng định **điều kiện cụ thể nào**, chứ không chỉ tiêu đề chung là gì?
2. Rule/query đang áp dụng cho **phiên bản ngôn ngữ và API/framework** nào?
3. Dữ liệu nào được coi là **untrusted source**, sink nào được coi là nguy hiểm?
4. Guard, sanitizer, authorization, encoding hoặc query parameterization **có thật và được dùng trên mọi nhánh liên quan** không?
5. Code đang ở **đường runtime có thể được gọi**, profile hoặc generated artifact nào?
6. Nếu DAST, request có tới đúng handler với **session, CSRF, object fixture, role** và trạng thái hợp lệ không?
7. Bằng chứng chứng minh không có lỗi là gì: code review, call graph, test positive/negative, effective config?
8. Nếu policy/phiên bản thay đổi, điều kiện đóng FP **còn đúng** không?

“Developer nói không thể xảy ra”, “tôi đã thử một payload và không thấy gì”, “đây là service nội bộ”, “đã đặt WAF” hay “mức severity thấp” **không phải bằng chứng độc lập đủ mạnh để kết luận FP**.

### 3.3. FP có thể chỉ đúng cho một finding, không phải mọi biến thể

Một route dùng `PreparedStatement` an toàn không chứng minh các route khác cũng parameterize đúng. Một DTO có encoding HTML khi hiển thị ở trang A không chứng minh trang B an toàn trong **JavaScript, URL, attribute hoặc template context** khác.

Khi đánh dấu FP, phạm vi nên là:

~~~text
Finding: SQLI-JAVA-014
Source path: src/main/java/.../OrderQuery.java
Rule version: approved SAST ruleset revision R7
Reviewed sink: JDBC PreparedStatement.executeQuery
Reason: untrusted input is bound as data parameter,
        never concatenated into the query structure
Evidence: code review + parameterized query integration test
Scope: this exact call path at commit abc1234
Reopen trigger: SQL construction or query helper changes
~~~

Đây là ví dụ **giả lập**, không phải một phát hiện đã điều tra. Quan trọng là lý do **có thể bị kiểm tra lại**, không phải chỉ một nhãn “FP” không có mô tả.

## 4. Chấp nhận rủi ro: quyết định có kiểm soát đối với vấn đề có thật

### 4.1. Risk acceptance không phải cách “dọn báo cáo”

Trong một tổ chức, đội phát triển có thể biết một vấn đề là thật nhưng chưa thể khắc phục ngay vì:

- Phải nâng cấp framework có tác động lớn và cần regression đầy đủ.
- Thư viện đang chờ vendor phát hành bản vá phù hợp.
- Một hệ thống legacy sẽ được thay thế theo lịch đã phê duyệt.
- Phương án sửa ngay có thể gây gián đoạn nghiêm trọng, trong khi **biện pháp bù** được đánh giá là tạm đủ.
- Chi phí và rủi ro của các phương án xử lý đã được cân nhắc ở cấp ra quyết định phù hợp.

Trong các tình huống này, **vấn đề vẫn tồn tại**. Quyết định giữ rủi ro phải thuộc **người sở hữu rủi ro có thẩm quyền**, không chỉ người phát hiện hoặc developer tự đánh dấu FP.

| Thuộc tính | False positive | Confirmed but accepted risk |
| --- | --- | --- |
| Lỗ hổng/vi phạm policy có tồn tại? | Không, theo bằng chứng của finding và scope | Có |
| Cần ai quyết định? | Người triage có chuyên môn, theo workflow review | Risk owner có thẩm quyền, AppSec/đơn vị liên quan tham vấn |
| Cần ghi lý do? | Vì sao quy tắc/nhận định không đúng | Vì sao **giữ lại rủi ro** là quyết định được chấp thuận |
| Có thể xóa khỏi báo cáo lỗ hổng? | Có thể chuyển FP/suppressed với traceability | **Không được làm như chưa từng tồn tại**; theo dõi exception |
| Có hạn xem xét lại? | Tái mở khi code/rule/bối cảnh thay đổi | **Bắt buộc theo policy**, thường có ngày hết hạn |
| Cách xác minh? | Chứng minh điều kiện cảnh báo không tồn tại | Chứng minh scope, controls, owner, expiry, review và chấp thuận |
| Sau khi hết hạn? | Không liên quan nếu lý do FP còn đúng | Reassess/renew có thẩm quyền hoặc trở lại hàng đợi remediation |

### 4.2. Những trường tối thiểu của một hồ sơ chấp nhận rủi ro

1. **Finding ID và mô tả lỗi đã xác minh:** loại vấn đề, ảnh hưởng, bằng chứng, severity.
2. **Tài sản/phạm vi:** đúng service, route, image digest, dependency, deployment/tenant hoặc môi trường. Không “accept tất cả CVE” chung chung.
3. **Risk owner:** tên vai trò/bộ phận có thẩm quyền phê duyệt theo chính sách tổ chức.
4. **Business rationale:** vì sao chưa thể sửa ngay, các phương án đã cân nhắc và tác động vận hành.
5. **Likelihood/impact/residual risk:** đánh giá nguy cơ trước và sau biện pháp giảm thiểu, nêu giả định và độ tin cậy.
6. **Compensating controls:** WAF rule, network restriction, least privilege, logging/alerting, feature disablement… phải có **bằng chứng hoạt động**, không chỉ dự kiến.
7. **Ngày bắt đầu, ngày hết hạn, lịch review:** không để ngoại lệ không thời hạn mặc định.
8. **Triggers xem xét lại:** public exposure thay đổi, code được sửa, bản vá có sẵn, WAF bị tắt, có sự cố hoặc advisory mới.
9. **Remediation plan/owner:** ai sẽ sửa hoặc quyết định tiếp, cột mốc và điều kiện đóng.
10. **Approval và audit trail:** người đề xuất, người rà soát, người phê duyệt và bản ghi thay đổi.

Không có **risk owner** hoặc thiếu thời hạn/điều kiện tái đánh giá theo chính sách thì **không nên chuyển trạng thái thành accepted**. Một lời nhắn trong chat “chấp nhận tạm” chưa đủ khi cơ chế quản trị yêu cầu phê duyệt.

### 4.3. Ví dụ hồ sơ chấp nhận rủi ro (giả lập)

~~~yaml
# Mẫu quản trị học tập. Không phải cú pháp của Jira/DefectDojo/ZAP.
risk_exception:
  exception_id: "RA-2026-014"
  finding_id: "APP-HEADER-021"
  verified_status: "CONFIRMED"
  disposition: "RISK_ACCEPTED"
  asset_scope:
    service: "legacy-reporting"
    environment: "staging-with-restricted-access"
    route_pattern: "GET /reports/preview"
    commit_or_deployment: "abc1234"
  vulnerability: "response lacks a required policy header"
  inherent_risk: "MEDIUM_by_internal_methodology"
  residual_risk: "LOW_by_internal_methodology"
  assumptions:
    - "endpoint remains restricted to approved test identities"
    - "documented gateway controls remain enabled"
  compensating_controls:
    - "gateway allowlist validated in security review"
    - "access audit and alerting enabled"
  remediation_owner: "reporting-team"
  remediation_target: "2027-01-15"
  approved_by_role: "authorized-business-risk-owner"
  reviewed_by: "AppSec"
  approved_on: "2026-12-07"
  expires_on: "2027-01-31"
  review_triggers:
    - "endpoint becomes externally accessible"
    - "gateway rule changes"
    - "application version changes"
    - "incident or new vulnerability intelligence"
  supporting_evidence: "REDACTED-REVIEW-014"
  decision_history: "tracked in approved risk register"
~~~

Đây **không phải phê duyệt thật**. Ngày, tên dịch vụ, mức rủi ro đều mang tính minh họa; ngưỡng chấp nhận và thẩm quyền phê duyệt do **chính sách tổ chức** quy định. Không sao chép một trạng thái `approved_by_role` giả thành dấu hiệu đã được duyệt.

### 4.4. Chấp nhận, giảm thiểu và khắc phục là ba việc khác nhau

| Biện pháp | Điều thay đổi | Kết quả phải theo dõi |
| --- | --- | --- |
| **Remediation** | Loại bỏ điều kiện lỗi ở nguyên nhân | Test lại, xác minh không còn lỗi, regression |
| **Mitigation** | Giảm khả năng/tác động của lỗi còn tồn tại | Kiểm tra control có hiệu lực, giới hạn và độ trễ |
| **Risk acceptance** | Quyết định giữ residual risk trong thời hạn/phạm vi | Approval, rationale, expiry, review |
| **Risk transfer/sharing** | Chuyển hoặc chia sẻ một phần hậu quả theo cơ chế hợp lệ | Trách nhiệm còn lại và hợp đồng; không xóa lỗ hổng |
| **Risk avoidance** | Loại bỏ chức năng/tài sản/đường phơi nhiễm gây rủi ro | Xác nhận không còn exposure và tác động vận hành |

Một tổ chức có thể **mitigate** và **accept residual risk** đồng thời; nhưng không vì vậy đổi nhãn TP thành FP. Nếu biện pháp bù thất bại hoặc môi trường bị mở rộng, phải **tái đánh giá ngay**, không chờ đến ngày hết hạn.

### 4.5. Phạm vi ngoại lệ phải càng hẹp càng tốt

Ví dụ công cụ báo `CVE-XXXX` trong một bản image cố định. Việc phê duyệt đối với **digest A, service X, môi trường nội bộ Y** không tự áp cho **digest B, service Z, production public**. Một exception theo rule ID chỉ vì “quá nhiều findings” có thể vô tình chấp nhận cả những trường hợp chưa được review.

Khi pipeline dùng allowlist/exception, nên kiểm tra khớp **finding identifier + resource/scope + environment + expiry + approver**, giữ audit trail và trả lỗi nếu exception đã hết hạn.

## 5. Điều gì KHÔNG phải sai dương?

### 5.1. Không tái hiện thành công vì test setup hỏng

Giả sử ZAP gắn nghi vấn **BOLA** nhưng analyst dùng account B đã hết phiên. Mọi request tới `/api/orders/A101` đều nhận trang HTML login với HTTP `200`. Kết luận “BOLA false positive” là sai vì **phép thử không tới logic phân quyền**.

Kết luận phù hợp là:

~~~text
status: TEST_SETUP_FAILED
reason: session expired; request redirected to login page
missing_evidence: valid baseline A→A and B→B;
                  cross-user test did not reach object handler
next_action: restore authorized test sessions and fixtures
security_verdict: NOT_EVALUATED
~~~

Tương tự, WAF chặn trước app, lỗi CSRF/nonce, thiếu classpath ở CodeQL, rule bị exclude khỏi module, scanning không có quyền repository hay quota `429` **không tự tạo ra kết quả âm tính về lỗ hổng**.

### 5.2. “Nội bộ” không phải false positive

Một endpoint admin có lỗi phân quyền thật nhưng chỉ khả dụng qua mạng nội bộ có thể có **likelihood thấp hơn** so với endpoint public. Điều đó có thể ảnh hưởng **priority hoặc residual risk**, nhưng không làm điều kiện thiếu authz trở thành FP. Cần ghi:

- Lỗi kỹ thuật đã xác minh.
- Exposure hiện hành và các trust boundaries.
- Compensating controls được chứng minh.
- Quyết định khắc phục/giảm thiểu/chấp nhận có owner.

Khi môi trường thay đổi từ private sang public, đánh giá ưu tiên có thể thay đổi nhanh, còn verdict TP gốc vẫn nhất quán.

### 5.3. “Đã có WAF” không phải false positive

WAF thường giúp giảm một số request nguy hiểm nhưng có thể không chặn mọi biến thể, mọi route, mọi internal path hoặc mọi client được phép. Nếu code vẫn nối SQL không an toàn, **lỗi nguồn vẫn có thể tồn tại**. Có thể ghi **mitigated by validated control**, không tự đóng FP.

Ngược lại, nếu scanner hiểu nhầm **trang block của WAF** là ứng dụng tiết lộ stack trace, đó có thể là FP của **alert cụ thể** sau khi chứng minh nguồn response. Cần phân biệt “WAF giảm nguy cơ thật” với “WAF tạo dữ liệu giả khiến scanner báo sai”.

### 5.4. “Chưa có bản vá” không phải false positive

Một CVE thực sự ảnh hưởng package được sử dụng, chưa có fixed version, vẫn là vấn đề. Nó có thể cần:

- Hạn chế exposure/đặc quyền.
- Theo dõi vendor advisory.
- Thử biện pháp bù và cảnh báo.
- Đặt SLA hoặc ngoại lệ tạm theo quy trình.
- Tái kiểm tra khi có bản vá.

Đánh dấu FP chỉ vì “không có cách sửa” sẽ làm sai dữ liệu kỹ thuật, che mất tồn đọng và làm mất trigger khi patch được phát hành.

### 5.5. “Severity thấp” không phải false positive

Severity là **mức nghiêm trọng/ảnh hưởng theo mô hình đánh giá**, còn FP là **độ đúng của điều kiện cảnh báo**. Một thiếu header mức thấp có thể hoàn toàn là TP. Một cảnh báo critical do scanner gán có thể là FP nếu được chứng minh chỉ là chuỗi tài liệu tĩnh.

### 5.6. “Đã sửa” cũng không phải FP

Nếu commit A có lỗi xác thực nhưng commit B đã sửa và có regression PASS:

- Kết quả ở **commit A** vẫn là **confirmed historical finding**.
- Trạng thái hiện hành cho **commit B** là **fixed/verified** sau khi test lại.
- Không viết lại lịch sử commit A thành FP.
- Nếu một deployment vẫn chạy A, finding có thể **chưa được khắc phục tại môi trường đó**.

Như vậy, phải phân biệt **verdict tại thời điểm phát hiện** với **trạng thái khắc phục theo artifact đang deploy**.

## 6. False negative và coverage gap: không có cảnh báo chưa chắc không có lỗi

### 6.1. Khác nhau thế nào?

**False negative (FN):** một phép kiểm được kỳ vọng phát hiện một loại lỗi trong **phạm vi xác định** đã được chạy với dữ liệu phù hợp, nhưng bỏ sót lỗi có thật. Ví dụ rule Semgrep được thiết kế để tìm SQL concat trực tiếp nhưng một biến thể cùng phạm vi rule bị bỏ qua.

**Coverage gap:** phương thức, file, language, feature, role, branch, route hoặc môi trường **chưa được đưa vào phép kiểm hoặc không được thực hiện hợp lệ**. Ví dụ CodeQL không extract module Java hoặc DAST không đăng nhập vào API. Một gap không nên bị tính thành FN theo nghĩa hiệu năng rule nếu rule chưa có cơ hội đánh giá nó.

| Tình huống | Nhãn phù hợp | Vì sao |
| --- | --- | --- |
| Positive fixture có SQL concat, Semgrep rule chạy đúng nhưng không báo | FN của rule | Lỗi nằm trong scope rule |
| Repo có Kotlin nhưng scan chỉ Java, Kotlin module không vào scope | Coverage gap | Không có phép kiểm trên Kotlin |
| ZAP test handler sau login, thiếu một lỗi trong endpoint đã test hợp lệ | Có thể là FN của chiến lược kiểm thử | Cần xác minh ground truth và độ bao phủ case |
| ZAP chỉ thấy login vì authentication configuration sai | DAST setup/coverage gap | Chưa kiểm tra endpoint |
| Rule phát một finding sai trong code được bảo vệ | FP | Có bằng chứng guard đúng |
| Không có evidence để kết luận | Needs investigation | Không đủ để gắn TP/FP |

### 6.2. Ground truth và hạn chế định lượng

Muốn đo **precision/recall**, cần một tập nhãn đã được review tương đối đáng tin:

| | Lỗi thật theo ground truth | Không có lỗi theo ground truth |
| --- | --- | --- |
| **Tool báo alert** | TP | FP |
| **Tool không báo** | FN | TN |

Với những mẫu có nhãn rõ:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Ví dụ một bộ fixtures:

| Thành phần | Số lượng minh họa |
| --- | ---: |
| TP | 18 |
| FP | 6 |
| FN | 2 |
| TN | 24 |

Khi đó precision = `18/(18+6)=75%` và recall = `18/(18+2)=90%` **trên bộ mẫu đã gán nhãn**. Những số này **không phải** tỷ lệ phát hiện lỗ hổng của toàn bộ ứng dụng nếu bộ mẫu không đại diện, nhãn chưa chắc hoặc file bị bỏ qua.

Trong thực tế, số FN/TN không dễ biết vì không thể biết mọi lỗ hổng chưa được tìm ra. Đừng lấy “0 alerts sau scan” để tự đặt `FN=0` hoặc recall = 100%.

### 6.3. Lỗi/coverage trong SAST

- Java source chỉ được quét một phần do monorepo build/extraction thiếu module.
- Generated code hoặc custom framework wrappers chưa được model source/sink.
- Rule bỏ qua file vì ignore patterns hoặc chỉ định sai path.
- Engine/parser không hỗ trợ ngôn ngữ hoặc cú pháp version đang dùng.
- Dữ liệu vulnerability database hoặc rule pack đã cũ.
- Code path nằm ngoài phạm vi truy vấn hoặc do reflection/dynamic dispatch.

**Kết quả SAST phải kèm scanner version, rule/query version, module count, parse/extraction warnings và đường dẫn bị loại.**

### 6.4. Lỗi/coverage trong DAST

- Không có account/role/tenant phù hợp, nên không kiểm tra được BOLA.
- Token hết hạn hoặc thiếu CSRF token khiến request sai precondition.
- Scanner không crawl được SPA/API route hoặc GraphQL/gRPC/WebSocket variant.
- WAF/rate limit chặn trước handler; HTTP `403/429` không chứng minh authorization của app.
- DAST không được phép chạy mutation nguy hiểm hoặc không có rollback.
- Quét nhầm URL/deployment, không khớp commit và feature flags.

**Báo coverage theo testcases hợp lệ và trust boundary**, không chỉ theo số HTTP requests, số URL được crawl hoặc số alerts.

## 7. Tình huống SAST: phân loại một cảnh báo Semgrep

### 7.1. Cảnh báo “tìm bản ghi theo ID” chưa đủ để kết luận BOLA

Một quy tắc Semgrep đơn giản có thể tìm lời gọi repository theo ID trong Java:

~~~yaml
# Heuristic minh họa; chưa tối ưu cho ứng dụng thực.
rules:
  - id: review-unscoped-entity-lookup
    languages: [java]
    severity: INFO
    message: >-
      Kiểm tra quyền cấp đối tượng sau khi lấy entity theo ID.
      Finding này là ứng viên review, không tự chứng minh BOLA.
    pattern: $REPO.findById($ID)
~~~

Rule trên có thể match cả **code sai và code an toàn**. Dưới đây là hai đoạn **Java minh họa**; giả định principal, repository, policy và DTO được định nghĩa trong dự án.

**Ứng viên TP — thiếu object-level guard:**

~~~java
@GetMapping("/api/orders/{id}")
@PreAuthorize("isAuthenticated()")
public OrderDto readOrder(@PathVariable UUID id) {
    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);
    return OrderDto.from(order);
}
~~~

`isAuthenticated()` chỉ xác minh caller đã đăng nhập, không xác minh caller **được đọc order có ID đó**. Nếu không có guard ở tầng service/repository/DB khác, đây là **ứng viên TP về BOLA**.

**Ứng viên FP của heuristic — có authorization guard đúng trước response:**

~~~java
@GetMapping("/api/orders/{id}")
public OrderDto readOrder(
        @PathVariable UUID id, Authentication auth) {
    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);

    // Giả định accessPolicy dùng identity đáng tin,
    // kiểm tra owner/tenant/sharing và được thực thi thật.
    if (!accessPolicy.canRead(auth, order)) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return OrderDto.from(order);
}
~~~

Vì cả hai đoạn đều chứa `findById`, rule có thể cảnh báo ở cả hai. Muốn gắn **FP ở đoạn an toàn**, reviewer phải kiểm tra rằng `accessPolicy.canRead()`:

1. Thực sự được gọi trước khi lộ bất cứ trường dữ liệu nào hoặc có side effect.
2. Nhận `auth` từ security context đã xác thực, không phải `userId` do client tự gửi.
3. Kiểm tra **quan hệ owner/tenant/sharing** và quyền đúng operation.
4. Không có nhánh, exception hoặc asynchronous callback bỏ qua check.
5. Có integration tests positive và negative theo policy.

Nếu `accessPolicy.canRead()` luôn trả `true` hoặc chỉ kiểm tra role, đoạn thứ hai **vẫn có thể là TP**. **Tên hàm `canRead` không phải bằng chứng bảo vệ**.

### 7.2. Phân biệt rule không chính xác với risk acceptance

Giả sử đoạn thiếu guard thật đã được kiểm chứng là BOLA trên staging. Đội dev nói: “Tạm chấp nhận vì API chỉ có trong mạng nội bộ, nhờ AppSec đánh FP”.

**Phân loại đúng:**

~~~text
technical_verdict = CONFIRMED_BOLA
exposure          = INTERNAL_APPROVED_NETWORK (to be verified)
current_control   = NETWORK_RESTRICTION (evidence required)
risk_disposition  = REMEDIATION_PLANNED_OR_ACCEPTED_IF_APPROVED
false_positive    = NO
~~~

Nếu người có thẩm quyền **chưa phê duyệt** ngoại lệ, không được tự đánh accepted. Nếu network restriction thực sự có hiệu lực, nó chỉ là **biện pháp giảm exposure**; account nội bộ hoặc workload bị chiếm quyền vẫn có thể truy cập API trái chính sách.

### 7.3. Dùng fixtures cho rule regression

| Fixture | Mô tả | Label nghiệp vụ | Kỳ vọng heuristic ban đầu |
| --- | --- | --- | --- |
| P-01 | `findById(id)` rồi trả DTO, không guard | TP nếu không có kiểm soát khác | Có alert |
| N-01 | `findById(id)` rồi canRead đáng tin | Không có BOLA trong path đó | Có thể vẫn alert → FP của rule |
| N-02 | `findByIdAndOwnerId(id, verifiedPrincipal)` | Không có BOLA theo owner policy | Không match rule đơn giản |
| P-02 | `getByExternalKey(id)` bỏ qua owner | TP theo policy | Có thể không match → FN |
| E-01 | Repository query chịu database RLS | Phụ thuộc cấu hình runtime | Chưa thể kết luận |
| E-02 | Route test-only không deploy | Không áp cho deployment đích | Review scope và profile |

**Đừng xóa N-01 khỏi tập negative chỉ để precision đẹp**; điều đó sẽ mất test chống regression. Nên tinh chỉnh rule theo ngữ cảnh call site, hoặc giữ là “needs review” với triage, thay vì biến heuristic thành finding critical mà không có căn cứ.

### 7.4. Tài liệu triage cho Semgrep

Một bản ghi tối thiểu:

~~~yaml
semgrep_triage:
  finding_id: "SG-BOLA-042"
  rule_id: "review-unscoped-entity-lookup"
  rule_revision: "R7"
  source_commit: "abc1234"
  location: "OrdersController.readOrder"
  signal: "repository.findById receives request-controlled ID"
  security_property: "caller must be authorized for target order"
  guard_evidence: "accessPolicy.canRead reviewed before response"
  runtime_context: "staging integration fixture A/B"
  verdict: "FALSE_POSITIVE_OF_THIS_HEURISTIC"
  limitations: "other routes not evaluated"
  reviewer: "application-owner + AppSec"
  reopen_if: "policy, repository or request flow changes"
  suppression: "none until approved"
~~~

Kết luận trên chỉ đúng nếu **guard_evidence thực sự được review và test**; đây là record minh họa. Việc rule gắn `severity: INFO` không quyết định thuật toán risk rating của BOLA nếu có lỗi thật.

## 8. Tình huống SAST: CodeQL báo luồng dữ liệu tới SQL

### 8.1. Data flow và control flow cần được đọc cùng nhau

CodeQL có thể cung cấp đường luồng dữ liệu từ một **source** không đáng tin (ví dụ `@RequestParam`) qua helper tới **sink** như `Statement.executeQuery()`. Đọc source–sink path giúp hiểu **dữ liệu di chuyển thế nào**; nhưng reviewer còn cần xem:

- Dữ liệu cuối cùng đi vào **cấu trúc SQL** hay là **giá trị được bind** trong prepared statement?
- Có sanitizer/allowlist hoặc query builder thực sự giới hạn cấu trúc câu SQL không?
- Có nhánh condition hoặc variable khác làm guard không bao phủ đường được báo?
- Module này có được CodeQL extract đúng không; code path có nằm trong artifact đích không?
- Query dùng model mặc định, model tùy biến hay wrapper/framework chưa được hỗ trợ?

**Taint propagation** không tự khẳng định lỗ hổng nếu không biết sink semantics và các phép xử lý an toàn. Ngược lại, một đường data-flow bị cắt do thiếu model có thể gây **FN**.

### 8.2. Ví dụ code nguy hiểm và biến thể đã sửa

**Ứng viên TP — nối chuỗi trực tiếp vào SQL:**

~~~java
public List<Map<String, Object>> searchByEmail(String email) {
    String sql = "SELECT id, email FROM customers WHERE email = '"
            + email + "'";
    return jdbcTemplate.queryForList(sql);
}
~~~

Nếu `email` bắt nguồn từ input không đáng tin và câu lệnh được chạy như trên, đây là mẫu SQL injection cần sửa. Không thử các payload làm mất/đổi dữ liệu để chứng minh; bằng chứng từ source–sink, query construction và test fixture thường đủ.

**Biến thể an toàn trong phạm vi cụ thể:**

~~~java
public List<Map<String, Object>> searchByEmail(String email) {
    String sql = "SELECT id, email FROM customers WHERE email = ?";
    return jdbcTemplate.queryForList(sql, email);
}
~~~

Ở ví dụ thứ hai, `email` được bind như **giá trị dữ liệu** theo overload `JdbcTemplate.queryForList(String, Object...)`. Tuy vậy, nếu chính **tên bảng/cột/ORDER BY** được nối từ input ở chỗ khác, bind giá trị không bảo vệ cấu trúc SQL đó; cần allowlist hoặc query API phù hợp.

### 8.3. Khi nào là FP, confirmed hoặc unverified?

| Quan sát | Phân loại | Bằng chứng cần |
| --- | --- | --- |
| SQL concat untrusted input vào `Statement` và path chạy thật | Candidate TP mạnh; confirmed sau review đủ | Source–sink, sink semantics, preconditions |
| Rule báo overload đã bind dữ liệu bằng prepared statement đúng | Có thể FP của alert cụ thể | API overload, parameter binding, test |
| Query gọi helper nội bộ `safeQuery()` chưa rõ implementation | **Needs investigation** | Đọc helper, sink và call path |
| CodeQL không extract module có `safeQuery()` | **Coverage gap** | Build/extractor diagnostics |
| Risk owner cho phép để nguyên concat trong một hệ thống hạn chế | **Confirmed + risk accepted nếu hợp lệ** | Hồ sơ phê duyệt, biện pháp bù, expiry |
| Lỗi đã sửa ở commit B, finding commit A vẫn còn trong báo cáo lịch sử | **Fixed at B**, không phải FP tại A | Diff, test, artifact/deployment trace |

### 8.4. CodeQL database/model gap là tình huống độc lập

Một job CodeQL chạy thành công về mặt quy trình nhưng module Java quan trọng không được extract hoặc một custom framework chưa được model chính xác. Nếu không có finding ở module này, trạng thái phù hợp là **COVERAGE_INCOMPLETE**, không phải **false positive**, **true negative** hay **risk accepted**.

Trong CI cần lưu **database creation/build logs, extractor warnings, version, query pack và module list**, không chỉ bảng SARIF findings.

## 9. Tình huống DAST: ZAP và các kết luận dễ sai

### 9.1. ZAP alert là sự kiện quan sát của HTTP, không phải ground truth

ZAP có thể:

- Phát hiện **thiếu security header** bằng passive scan trên response được quan sát.
- Báo **nghi vấn injection/reflection** dựa trên request/response do active scan trong phạm vi được phép.
- Cung cấp URL, parameter, evidence, confidence, risk rating và thông tin rule.

Nhưng nó **không tự biết** business authorization policy, object ownership hay một HTML 200 có thực ra là login page. Trong triage phải xem:

1. **Request** nào, với session/role nào và ở phiên bản ứng dụng nào?
2. **Response thật** do app, WAF, CDN, ingress, login redirect hay cache?
3. Có các **preconditions** đúng để kiểm tra giả thuyết không?
4. Bằng chứng có chỉ ra lỗ hổng thật hay chỉ chuỗi được phản chiếu trong context an toàn?
5. Positive/negative control và server-side evidence có ủng hộ kết luận không?
6. Test có bị rate limit, CSRF, 401 hoặc 502 khiến không tới logic cần kiểm tra?

Không chạy active scan trên production hoặc dùng credential người khác chỉ để chuyển một alert thành TP.

### 9.2. Ví dụ A — Header bị thiếu: TP không tự là critical

Giả sử ZAP passive scan quan sát một response HTTPS trong scope **không có `Content-Security-Policy`**. Policy tổ chức yêu cầu CSP cho trang HTML chứa dữ liệu nhạy cảm.

Những gì cần kiểm tra:

- Response là HTML document được browser render hay JSON/ảnh/api không dùng CSP theo cùng cách?
- Policy nội bộ yêu cầu CSP cho route này không?
- Header có ở response khác nhưng thiếu ở **trang lỗi/redirect** không?
- Header được thêm bởi ứng dụng, web server, CDN hay ingress?
- Có một CSP **report-only** nhưng thiếu policy enforce theo yêu cầu không?

Nếu trang HTML thuộc scope và policy yêu cầu CSP nhưng thật sự thiếu, đó có thể là **confirmed configuration gap**. Tuy nhiên **không tự gắn critical hoặc khẳng định XSS đã khai thác được**. Có thể có risk acceptance được phê duyệt nếu policy cho phép, nhưng không biến thiếu header thành FP chỉ vì chưa thấy XSS.

### 9.3. Ví dụ B — XSS nghi vấn nhưng text được encode đúng

Giả sử scanner gửi một **marker vô hại** được phép vào tham số tìm kiếm và thấy marker trong HTML. Chỉ có reflection chưa đủ chứng minh XSS. Reviewer phải xem:

- Marker nằm trong **text node, HTML attribute, JavaScript string, URL hay CSS**?
- Output encoding được dùng **đúng context** không?
- Có template escaping, sanitizer hoặc CSP liên quan đã được chứng minh không?
- Có đường nào DOM chuyển dữ liệu không tin cậy vào `innerHTML` hoặc sink nguy hiểm không?
- Scanner có nhầm response của WAF/cache hoặc trang tài liệu tĩnh không?

Nếu được chứng minh input được encode đúng và không vào execution context ở path báo, alert có thể là **FP**. Nếu chỉ thấy một marker không gây tác động trong một lần thử, verdict **chưa đủ bằng chứng**, không tự kết luận an toàn mọi context.

### 9.4. Ví dụ C — BOLA và mã HTTP 200

Một API `GET /api/orders/A101` nhận HTTP 200 khi dùng test account B. Cần xem body:

| Quan sát | Diễn giải |
| --- | --- |
| HTTP 200 nhưng body là trang login HTML | **AUTH_SETUP_FAILED**, không chứng minh BOLA |
| HTTP 200 và JSON lỗi nghiệp vụ, không lộ dữ liệu | Chưa chứng minh truy cập object trái quyền |
| HTTP 200 và toàn bộ dữ liệu A101 thuộc A, policy cấm B | **Candidate/confirmed BOLA** khi session/object và nguồn response đã xác minh |
| HTTP 403 do WAF chặn trước handler | **TEST_BLOCKED_BY_WAF**, chưa đánh giá được object authz |
| HTTP 404 và A không còn truy cập A101 | Fixture có thể đã bị xóa; setup hỏng |
| HTTP 404 cho B, A vẫn đọc A101, AppSec xác nhận policy | Có thể là denial đúng trong testcase đã đánh giá |

Không suy “403 = an toàn” hoặc “200 = BOLA” nếu thiếu response semantics, policy và baseline hợp lệ.

### 9.5. Ví dụ D — Quét nhầm build

Finding ZAP trên staging được tạo từ build `abc1234`; đội dev đã deploy build `def5678` và test thủ công không thấy lỗi. Không có nghĩa finding gốc là FP:

- Ghi trạng thái **confirmed at abc1234** nếu có evidence.
- Xác minh **fixed/retired at def5678** bằng request fixture tương ứng và regression.
- Kiểm tra production có chạy một trong hai build hoặc build khác không.
- Giữ lịch sử finding, không sửa verdict cũ để làm báo cáo đẹp.

### 9.6. Vai trò của DAST trong risk acceptance

DAST có thể hỗ trợ xác minh **biện pháp bù**: ví dụ WAF chỉ cho phép test account từ mạng đã duyệt gọi một route, hoặc một endpoint đã bị chặn tại ingress. Nhưng kết quả một đường đi **không chứng minh không còn đường khác**. Nếu lỗ hổng gốc vẫn nằm ở code, risk register phải ghi rõ **residual risk**, giới hạn control và điều kiện tái review.

## 10. Phân loại khác ưu tiên: severity, confidence, risk và priority

### 10.1. Đừng dùng một cột “High” để đại diện cho tất cả

Một dashboard thường có nhiều chiều:

| Chiều | Hỏi điều gì? | Ví dụ |
| --- | --- | --- |
| **Technical verdict** | Lỗ hổng có thật theo evidence không? | TP / FP / needs investigation |
| **Detector confidence** | Scanner tự tin vào nhận định đến mức nào? | High confidence pattern vs low confidence heuristic |
| **Severity** | Nếu lỗ hổng tồn tại, tác động và điều kiện theo phương pháp đánh giá là gì? | CVSS score/qualitative high |
| **Exposure/reachability** | Thành phần nào có thể tiếp cận từ đâu và với quyền gì? | Public API, internal admin, unreachable code |
| **Likelihood/threat context** | Có dấu hiệu khai thác hoặc điều kiện làm rủi ro xảy ra? | Threat intelligence hoặc usage thực tế |
| **Business impact** | Dữ liệu, dịch vụ, quy trình nào bị ảnh hưởng? | Thông tin cá nhân, giao dịch, availability |
| **Remediation priority** | Cần xử lý việc nào trước với nguồn lực hiện tại? | P0/P1/P2 theo policy nội bộ |
| **Disposition** | Chọn sửa, giảm thiểu, chấp nhận hay điều tra? | Remediate / mitigate / accept |
| **Workflow state** | Ticket đang ở bước nào? | Open / under review / fixed pending verify |

**High confidence ≠ high severity**: một lỗi header mức thấp có thể được scanner phát hiện với độ chắc chắn cao. **High severity ≠ confirmed**: một rule có severity high có thể là FP. **Risk accepted ≠ low severity**: risk owner có thể phê duyệt ngoại lệ đặc biệt theo chính sách, nhưng không được sửa severity để hợp thức hóa.

### 10.2. CVSS có ích nhưng không phải quyết định ưu tiên duy nhất

**CVSS (Common Vulnerability Scoring System)** là phương pháp mô tả mức độ nghiêm trọng của lỗ hổng theo các yếu tố như vector khai thác, yêu cầu đặc quyền, tương tác người dùng và tác động. Khi dùng cần ghi rõ **phiên bản CVSS và vector/giả định**. CVSS không tự chứng minh vulnerability thật, cũng không tự quyết định business priority.

Ví dụ:

- Một CVE trong thư viện không được ứng dụng sử dụng có thể có **CVSS base cao** nhưng context deployment khác.
- Một BOLA chỉ cần account customer và đọc được dữ liệu tài chính của tenant khác có thể cần ưu tiên cao dù không có CVE ID.
- Một lỗ hổng đã được xác minh nhưng chỉ ở một endpoint test chưa triển khai sẽ có **deployment relevance** khác với lỗi public runtime.
- Một service nội bộ đặc quyền cao có thể có tác động lớn khi một workload bị chiếm quyền dù không public Internet.

Đừng **tự tạo CVSS vector** chỉ từ vài dòng code không có đủ facts. Khi thiếu thông tin, ghi mức **provisional** và các giả định cần xác minh.

### 10.3. Một phương pháp ưu tiên đơn giản (minh họa)

Để diễn giải cho nhóm, có thể dùng ma trận **impact × likelihood** dưới dạng định tính. Đây không phải tiêu chuẩn bắt buộc:

| Impact \ Likelihood | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| **Thấp** | Low | Low | Medium |
| **Trung bình** | Low | Medium | High |
| **Cao** | Medium | High | Critical |

Trước khi áp ma trận, reviewer cần ghi **tại sao** likelihood thấp/trung bình/cao: identity cần thiết, internet exposure, exploit maturity, guard, logging, threat intel và liệu dữ liệu được truy cập có giá trị gì. **Không dùng số lần thử không thành công** làm bằng chứng duy nhất rằng likelihood thấp.

Một số đội bổ sung:

- **CISA KEV** nếu CVE đã được đưa vào danh mục đang bị khai thác đã biết, với việc kiểm tra cập nhật định kỳ từ nguồn có thẩm quyền.
- **EPSS** để tham khảo ước tính khả năng bị khai thác của một CVE trong một khoảng thời gian; đây là **tín hiệu xác suất**, không phải xác nhận hệ thống đang bị khai thác.
- Threat modeling, internet reachability, privileged paths, dữ liệu kinh doanh và compliance constraints.
- Fix availability, sự phụ thuộc release, thời gian triển khai và khả năng rollback.

Những tín hiệu này **bổ sung cho sự thật kỹ thuật**, không được dùng để chuyển một FP thành TP hay ngược lại.

### 10.4. Severity của scanner và mức ưu tiên sau triage

| Finding giả | Scanner rating | Technical verdict | Bối cảnh đã xác minh | Priority gợi ý để owner xét |
| --- | --- | --- | --- | --- |
| SQL injection trong search API public | High | Confirmed | Source→sink, unauthenticated exposure, dữ liệu nhạy cảm | Rất cao |
| Rule Semgrep `findById` có guard đầy đủ | High theo rule cấu hình sai | FP | Policy check đúng trước output | Không cần fix vulnerability; sửa rule/triage |
| Header thiếu tại trang không nhạy cảm | Medium | Confirmed config gap | Không có exploit path chứng minh XSS | Theo baseline/SLA |
| CVE high trong image chưa có fix | High | Confirmed package/advisory match; impact đang review | Có biện pháp bù được owner chứng minh | Đánh giá risk acceptance hoặc mitigation tạm |
| ZAP báo 0 alerts nhưng chưa login | Không có | Scan incomplete | Chưa tới API protected | Ưu tiên sửa setup/coverage |
| BOLA trên API tenant nội bộ | High | Confirmed | Có quyền từ customer nội bộ, dữ liệu cross-tenant | Có thể rất cao dù không public |

**Các priority chỉ minh họa**, không thay thế chính sách doanh nghiệp và thẩm quyền quyết định. Trạng thái FP của một rule không đồng nghĩa không có rủi ro từ các code path khác.

### 10.5. SLA, deadline và exception

SLA khắc phục thường phụ thuộc severity, exposure, ownership và yêu cầu pháp lý/hợp đồng. Không có một SLA bắt buộc chung cho mọi tổ chức. Nếu chương trình nội bộ có ví dụ:

~~~text
Critical confirmed: owner assigned immediately, emergency review
High confirmed: tracked in near-term remediation plan
Medium confirmed: scheduled in agreed sprint/release
Low confirmed: backlog with owner and review
Accepted risk: explicit approval + scope + expiry + monitoring
Unverified urgent signal: timeboxed investigation, not buried
~~~

thì đây **chỉ là khung tư duy**, không tạo ra cam kết thời gian tự động. Một “critical unverified” vẫn cần **triage khẩn** dù chưa đủ evidence; nhưng không nên hiển thị như một TP đã chắc chắn.

## 11. Quy trình triage có thể lặp lại từ cảnh báo tới quyết định

### 11.1. Bước 1 — Bảo toàn alert và nguồn gốc

Ngay khi nhận finding:

- Ghi **detector name, rule/query/plugin ID, version, timestamp**.
- Ghi **source commit, module/path/line**, image digest hoặc URL/deployment.
- Giữ bản report gốc có kiểm soát và bản trích **đã redacted**.
- Lưu trạng thái job: scan hoàn thành, thất bại, module bị exclude hay crawler không authenticated?
- Xác định **owner của tài sản** và ưu tiên điều tra nếu có khả năng ảnh hưởng nghiêm trọng.

Không xóa alert khỏi dashboard chỉ vì gây nhiễu trước khi phân loại.

### 11.2. Bước 2 — Viết giả thuyết bảo mật kiểm chứng được

Không đủ nếu ticket viết “Potential vulnerability, please fix”. Hãy chuyển thành câu:

> “Trên commit X, đầu vào do user B kiểm soát có thể đến repository truy vấn đơn hàng bằng ID; không thấy check quyền owner/tenant trước khi trả DTO. Nếu đúng, user B có thể đọc đơn của A trái chính sách. Cần xác minh guard ở service/DB và test bằng fixture A/B được cấp phép.”

Một giả thuyết rõ làm lộ **điều kiện cần chứng minh hoặc bác bỏ**, tránh trượt sang câu hỏi chung chung.

### 11.3. Bước 3 — Kiểm tra tiền điều kiện và phạm vi

~~~mermaid
flowchart TD
    A["Một finding được đưa vào triage"] --> B["Asset + build + rule + target scope"]
    B --> C{"Scanner và preconditions có hợp lệ?"}
    C -->|Không| D["SCAN_FAILED / COVERAGE_GAP; sửa setup"]
    C -->|Có| E["Xác định policy, source/sink hoặc runtime behavior"]
    E --> F{"Có bằng chứng về vấn đề?"}
    F -->|Chưa đủ| G["NEEDS_INVESTIGATION + owner + next evidence"]
    F -->|Chứng minh không có| H["FP + reason + review scope"]
    F -->|Có| I["CONFIRMED + severity/priority"]
    I --> J{"Disposition theo thẩm quyền"}
    J -->|Remediate| K["Fix + regression + deploy verify"]
    J -->|Mitigate| L["Control proof + residual risk"]
    J -->|Accept| M["Risk owner approval + expiry + monitoring"]
    M --> N["Re-review khi hạn đến hoặc điều kiện thay đổi"]
    L --> N
~~~

Các tiền điều kiện có thể bao gồm:

- **SAST:** code nằm trong scope, module được parse/extract, framework model phù hợp.
- **DAST:** credential/CSRF/role/fixture hợp lệ, request tới app handler, không bị WAF/rate limit che.
- **Image/CVE:** package và version được nhận diện đúng, image digest ứng với deployment.
- **IaC/config:** file được render/triển khai hay chỉ là template/test fixture, effective state là gì.

Nếu thiếu điều kiện, không ép verdict TP/FP. Ghi điều gì thiếu và ai có thể cung cấp bằng chứng.

### 11.4. Bước 4 — Xác minh an toàn theo phương pháp

| Phương pháp | Thực hành xác minh | Không làm |
| --- | --- | --- |
| Semgrep | Đọc match, context, guard, fixtures positive/negative | Không gắn TP chỉ vì pattern match |
| CodeQL | Theo source–sink, query assumptions, framework models | Không coi data-flow path tự luôn là exploit |
| ZAP | Baseline với account fixture, response body, app trace | Không dò ID/secret thật hoặc active scan ngoài ROE |
| SCA/image | Package/advisory version, digest, fix available, deployment | Không suy DAST không báo = CVE FP |
| IaC/config | Render/profile, cloud effective state, policy | Không lấy raw template làm chứng cứ đã deploy |

Mọi phép kiểm có side effect phải có owner, môi trường cô lập, giới hạn và rollback. Đối với thao tác nguy hiểm, **unit/integration test hoặc code review** có thể cung cấp bằng chứng mà không cần khai thác runtime.

### 11.5. Bước 5 — Tách verdict và disposition

Thiết kế ticket có ít nhất các trường độc lập:

~~~yaml
technical_verdict: "CONFIRMED"  # hoặc FP / UNVERIFIED
workflow_state: "IN_REMEDIATION"
risk_disposition: "REMEDIATE"  # hoặc MITIGATE / ACCEPT
severity: "HIGH"
priority: "P1_BY_INTERNAL_POLICY"
retest_state: "NOT_YET_RETESTED"
~~~

Đây là **schema giả**, không phải định dạng chuẩn của một công cụ. Ví dụ một lỗi đã xác minh nhưng được tạm chấp nhận có thể có `technical_verdict: CONFIRMED` và `risk_disposition: ACCEPT`, đồng thời vẫn nằm trong inventory tồn đọng.

### 11.6. Bước 6 — Assign người xử lý và hành động tiếp theo

- **Confirmed:** owner sửa, đánh giá impact/prioritization, lập regression.
- **FP:** rule owner tinh chỉnh/suppress ở đúng scope, lưu reason/evidence.
- **Needs investigation:** người phụ trách điều tra với checklist thiếu bằng chứng và deadline.
- **Coverage gap:** owner scanner/CI sửa auth, extractor, scope hoặc môi trường.
- **Risk accepted:** risk owner review/approve, AppSec ghi sổ, kiểm tra expiry và control.
- **Duplicate:** liên kết với finding gốc và giữ phạm vi các đường ảnh hưởng.

Không để tất cả trạng thái thành “Closed” vì như vậy pipeline/management không biết việc gì đã được **sửa**, việc gì chỉ được **chấp nhận**, và việc gì **chưa từng đánh giá**.

### 11.7. Bước 7 — Retest và đóng với điều kiện rõ

Sau khi sửa:

1. Bảo đảm **đúng commit/build, image digest và deployment** đã chứa fix.
2. Chạy unit/integration regression **positive** (workflow hợp lệ vẫn chạy) và **negative** (đường trái quyền không còn).
3. Chạy lại SAST/DAST phù hợp, đối chiếu **cùng path/fixture/rule** khi khả thi.
4. Kiểm tra không có **side effect** hoặc disclosure ngoài ý muốn trong thao tác test.
5. Ghi evidence đã redacted và phần chưa kiểm tra.
6. Đóng `FIXED_VERIFIED` nếu đã đủ điều kiện; nếu chỉ merge PR mà chưa deploy, ghi **FIXED_IN_CODE_PENDING_DEPLOYMENT**.

Không đổi finding trước đó thành FP; lưu lịch sử sửa và verification theo bản build.

### 11.8. Bước 8 — Theo dõi sau khi đóng hoặc chấp nhận

Một finding có thể cần mở lại nếu:

- Fix bị revert hoặc một API version khác vẫn có lỗi.
- Policy sharing/authorization thay đổi.
- WAF/ingress control bị tắt hoặc route trở thành public.
- Risk acceptance hết hạn, không được gia hạn.
- Một advisory mới nâng mức rủi ro hoặc có dấu hiệu khai thác thực.
- Scanner model phát hiện một biến thể chưa được bao phủ.

Vì thế **tính truy vết** từ finding đến code, rule, policy, deployment và owner quan trọng hơn việc đạt số ticket đóng cao.

## 12. Suppression, allowlist và exception: tránh dùng sai công cụ

### 12.1. Ba loại cơ chế “không báo nữa” không cùng ý nghĩa

| Cơ chế | Mục đích | Điều kiện tối thiểu |
| --- | --- | --- |
| **False-positive suppression** | Không lặp cảnh báo sai đã được review | Finding/rule scope chính xác, evidence FP, review trigger |
| **Risk acceptance exception** | Không chặn release vì **lỗi có thật** đã được risk owner chấp nhận | Risk record có owner, approval, expiry, compensating controls |
| **Temporary waiver for scan failure** | Cho phép quy trình vận hành đặc biệt khi scan chưa hoàn tất | Thẩm quyền riêng, giới hạn phạm vi/thời gian, kế hoạch khôi phục coverage |

Một exception vì **scan chưa chạy** không chứng minh có hay không có lỗi. Nên hiển thị **coverage gap** kể cả khi build được cho phép phát hành theo quy trình ngoại lệ.

### 12.2. Suppression càng hẹp càng dễ kiểm soát

Ví dụ minh họa một exception record:

~~~yaml
# Registry giả định; không phải cấu hình trực tiếp của Semgrep/CodeQL.
security_exception:
  id: "EXC-042"
  category: "FALSE_POSITIVE"
  finding_ref: "SG-BOLA-042"
  rule_ref: "review-unscoped-entity-lookup"
  source_revision: "abc1234"
  resource_scope: "OrdersController.readOrder"
  reason: "verified object policy runs before DTO serialization"
  evidence_ref: "REDACTED-REVIEW-042"
  reviewer: "AppSec"
  created_on: "2026-12-07"
  review_on: "2027-01-15"
  triggers:
    - "security policy or repository query changes"
    - "rule definition changes materially"
~~~

Với lỗi thật được chấp nhận, dùng `category: RISK_ACCEPTANCE` và **liên kết hồ sơ risk owner có chữ ký/quy trình phê duyệt, expiry**. Không sao chép lý do `false_positive` vào ngoại lệ lỗi thật.

### 12.3. Inline ignore/suppress không được trở thành lỗ hổng quản trị

Trong vài hệ sinh thái, developer có thể chú thích mã để suppress một rule, dùng ignore list, baseline file hoặc SARIF dismissal. Việc này hữu ích để giảm nhiễu khi được review, nhưng có rủi ro:

- Ignore quá rộng, ví dụ toàn bộ thư mục hoặc mọi finding của rule `sql-injection`.
- Suppression không có **lý do hoặc người phê duyệt**.
- Chú thích được copy sang code mới mà bối cảnh không còn đúng.
- Rule mới/logic mới bị che vì baseline tự chấp nhận mọi finding.
- Không có **expiry hoặc trigger review** cho quyết định dựa trên tình trạng có thể thay đổi.
- Chính sách release nhìn mỗi số “alerts còn lại”, không kiểm tra số lượng suppressions/waivers.

Hướng xử lý:

1. Suppress **finding cụ thể** nếu công cụ hỗ trợ, không tắt toàn rule khi chỉ một vị trí là FP.
2. Ghi **reason, evidence, reviewer, owner, scope**.
3. Tách trường `suppression_reason=FALSE_POSITIVE` khỏi `risk_accepted`.
4. Theo dõi suppression mới trong PR và yêu cầu review theo chính sách.
5. Đặt thời hạn/điều kiện tái đánh giá với các suppressions phụ thuộc runtime.
6. Quét những vùng bị exclude và đánh giá gap riêng.

Nếu một rule thực sự có precision quá thấp, có thể **đưa rule về chế độ audit/needs review**, test fixtures và cải tiến model thay vì duy trì hàng nghìn ignore không kiểm soát.

### 12.4. Ngoại lệ của CVE và advisory update

Với SCA/image CVE, phạm vi ngoại lệ nên gắn:

- **Advisory/CVE ID** (và các alias liên quan khi được biết).
- **Package name, version/distro, image digest hoặc artifact**.
- **Vulnerability DB/scanner timestamp** và thông tin fixed version.
- **Đánh giá có bị ảnh hưởng không**: build, runtime usage, exposure.
- **Risk owner, expiry, patch trigger**.

Một CVE có thể được vendor **backport fix** trong package version có naming khác upstream. Nếu scanner không nhận diện đúng tình trạng vendor fix, có thể là FP của **advisory match** cần chứng minh bằng nguồn package metadata đáng tin. Nhưng nếu CVE thật đang tồn tại, “chưa có patch” không phải FP.

### 12.5. Không suppress scan failure

Nếu CodeQL database creation fail hoặc ZAP login không thành công, việc ghi một suppression “false positive” cho toàn job là sai loại. Pipeline phải giữ:

~~~text
scan_execution_state = INCOMPLETE
security_verdict      = NOT_EVALUATED_FOR_MISSING_SCOPE
exception_required    = RELEASE_WAIVER_IF_POLICY_ALLOWS
owner                 = scanner_or_pipeline_owner
next_action           = restore tool/config and rerun
~~~

Một release waiver hợp lệ, nếu được chính sách cho phép, **không biến kết quả thất bại thành pass**, mà ghi **quyết định quản trị tạm thời** trên sự thiếu chắc chắn.

## 13. CI/CD: tách rule signals, confirmed issues và risk decisions

### 13.1. Pipeline điển hình

~~~mermaid
flowchart TD
    A["PR / commit / image digest"] --> B["Semgrep/CodeQL và các scans trong scope"]
    B --> C{"Scan execution, extraction, auth coverage hợp lệ?"}
    C -->|Không| D["SCAN_INCOMPLETE; không coi là clean"]
    C -->|Có| E["Nhập finding + rule metadata + artifact ID"]
    E --> F["Auto-dedupe trong giới hạn + triage theo policy"]
    F --> G{"Finding được phân loại thế nào?"}
    G -->|FP đã review| H["Narrow suppression + reason"]
    G -->|Confirmed| I["Severity + owner + remediation"]
    G -->|Unverified| J["Investigation ticket và timebox"]
    I --> K{"Có risk acceptance hợp lệ?"}
    K -->|Không| L["Apply severity/priority release policy"]
    K -->|Có| M["Check scope, approver, expiry và controls"]
    H --> N["Audit + metrics + regression"]
    J --> N
    L --> N
    M --> N
    D --> O["Coverage remediation hoặc release waiver riêng"]
~~~

**Không nên auto-mark FP chỉ vì cùng rule/file từng bị dismiss ở commit cũ.** Một dòng bị sửa, guard thay đổi hoặc context khác có thể khiến finding mới là TP.

### 13.2. Ví dụ policy không chạy được nguyên xi

~~~yaml
# Pseudoconfig quality gate; triển khai bằng CI/tooling riêng.
security_triage_gate:
  require_scan_execution_success: true
  require_scope_and_module_coverage_report: true
  classify_alerts_before_closure: true
  confirmed_findings:
    enforce_severity_and_business_priority_policy: true
    require_assigned_owner: true
    allow_release_only_with_approved_exception_if_policy_allows: true
  false_positives:
    require_evidence_and_review: true
    disallow_blanket_ignores: true
  accepted_risks:
    require_risk_owner_approval: true
    require_scope_and_compensating_controls: true
    require_expiry_or_reapproval: true
  unknowns:
    require_timeboxed_investigation: true
    keep_visible_in_reporting: true
  coverage_gaps:
    require_separate_waiver_if_release_proceeds: true
    never_count_as_pass: true
  reports:
    redact_credentials_and_pii: true
    retain_decision_history: true
~~~

Đây là **đề xuất cấu trúc chính sách**, không phải file cấu hình thực của Semgrep, CodeQL, ZAP hay bất kỳ CI provider nào. Cần ánh xạ sang schema/capabilities được tổ chức hỗ trợ.

### 13.3. Vì sao “0 open critical” là KPI chưa đủ?

Một dashboard có thể hiển thị 0 critical vì:

- Mọi finding đã sửa và verified.
- Findings bị đánh **FP sai**.
- Tất cả critical được **accepted risk**.
- Scanner không chạy module quan trọng.
- Nhiều finding bị ignore bởi baseline global.
- Tài sản mới không nằm trong inventory.

Tất cả trường hợp đều cho ra “0 open critical”, nhưng **rủi ro và chất lượng chương trình hoàn toàn khác nhau**. Phải hiện riêng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Confirmed open by severity/owner/age | Tồn đọng lỗi thật |
| Confirmed fixed and verified | Lỗi đã sửa có bằng chứng |
| Accepted risk active / expiring / expired | Rủi ro đang được giữ lại |
| FP by rule, with review reason | Noise của detection và rule quality |
| Unverified queue age | Cảnh báo chưa đủ bằng chứng |
| Scan failed / coverage incomplete | Vùng chưa được đánh giá |
| Suppressions by rule/scope/owner | Mức nợ kiểm soát và nguy cơ ignore quá rộng |
| Reopened findings | Chất lượng fix/triage và drift |
| Valid security-case coverage | Phần thực sự được kiểm tra, không chỉ số request |

### 13.4. Tỷ lệ FP và chi phí triage (ví dụ)

Giả sử trong tháng có 120 alerts được đội review đầy đủ:

| Trạng thái đã review | Số lượng giả định |
| --- | ---: |
| Confirmed TP | 45 |
| FP | 60 |
| Needs investigation | 15 |
| **Tổng** | **120** |

Có thể báo `60/105 ≈ 57,1%` FP **trong 105 alerts đã được phân loại kết luận TP/FP**, không gọi đó là precision của mọi scan hoặc của toàn bộ 120 alerts. `15` trường hợp chưa rõ phải được báo riêng.

Ngoài tỷ lệ, nên xem:

- Rule nào tạo nhiều FP và chiếm nhiều giờ analyst?
- Có domain/role/component nào scanner thường xuyên bỏ sót?
- Finding severity cao có được xác minh nhanh hơn không?
- Có bao nhiêu accepted risks sắp hết hạn hoặc không còn control?
- Tỷ lệ confirmed được **đóng sau retest** là bao nhiêu?

Không tự tối ưu KPI bằng cách giảm số alerts được phát hiện, hoặc “đóng FP” hàng loạt để đẹp dashboard.

### 13.5. Gate khi một risk acceptance hết hạn

Trường hợp một finding có `risk_disposition=ACCEPT`:

1. Kiểm tra acceptance **gắn với đúng artifact/deployment**.
2. Kiểm tra approver, quyền phê duyệt, expiry và status chưa bị revoke.
3. Kiểm tra compensating controls còn hiệu lực theo bằng chứng.
4. Nếu hạn đến, kích hoạt **reassessment/renewal** theo chính sách, không auto-extend.
5. Nếu không được gia hạn và finding vẫn còn, áp quy trình remediation/release gate như vấn đề chưa có exception.

Một sự kiện thay đổi exposure, exploit intelligence, vulnerability severity hoặc control cũng có thể **kích hoạt review sớm hơn ngày hết hạn**.

### 13.6. Fix verification trong cùng CI/CD

Giả sử PR sửa SQL injection bằng parameter binding:

~~~text
Before:
  SAST finding = CONFIRMED
  version = commit-A

PR:
  unsafe SQL concat replaced with bound query parameters
  positive fixture proves intended query still works
  negative fixture proves input cannot alter SQL structure

After build/deploy:
  SAST rule no longer flags the vulnerable path
  integration/DAST tests on authorized fixtures pass
  app artifact/version and deployment are linked
  finding status = FIXED_VERIFIED at commit-B
~~~

Nếu rule không còn alert nhưng regression không chạy hoặc build khác được deploy, **không đủ** căn cứ nói lỗ hổng đã được sửa ở runtime. Ngược lại, rule cũ tiếp tục báo FP do heuristic chưa cập nhật không phủ nhận fix đã được chứng minh; cần tách **rule quality** với **security fix evidence**.

## 14. Case study tổng hợp: cùng hệ thống, bốn kết luận khác nhau

### 14.1. Bối cảnh giả định

Đội phát triển `invoice-service` có Java/Spring backend, CI chạy Semgrep và CodeQL, staging được kiểm tra bằng ZAP. Tài khoản thử `user-A` và `user-B` có các hóa đơn fixture riêng. Ứng dụng chạy qua gateway; một API legacy chỉ mở cho workload nội bộ. Trong một lần đánh giá, nhóm nhận bốn alert:

| ID | Nguồn | Tín hiệu ban đầu |
| --- | --- | --- |
| **F-101** | Semgrep | Repository `findById` nhận ID request, nghi BOLA |
| **F-102** | CodeQL | User input có luồng tới JDBC query, nghi SQL injection |
| **F-103** | ZAP | `GET /api/invoices/INV-A101` nhận HTTP 200 với session B |
| **F-104** | SCA | Thư viện legacy có CVE chưa có bản vá khả dụng |

### 14.2. F-101 — False positive có kiểm chứng

Reviewer mở call path và xác minh service gọi `accessPolicy.canRead(auth, invoice)` ngay sau lookup, trước khi serialize; policy có kiểm tra tenant, owner và sharing được xác nhận. Test A→A thành công, B→A không lộ dữ liệu. Không có path khác từ lời gọi đang báo bỏ qua guard.

**Kết luận:**

~~~yaml
finding: F-101
technical_verdict: "FALSE_POSITIVE_OF_HEURISTIC"
evidence: "code guard review + A/B integration tests"
disposition: "REFINE_RULE_OR_NARROW_SUPPRESSION"
reopen_trigger: "guard/policy/repository changes"
~~~

Không đánh giá tất cả các lời gọi `findById` khác của service là FP chỉ vì path này an toàn.

### 14.3. F-102 — Confirmed cần sửa

CodeQL báo đường `email` do client cung cấp tới chuỗi SQL được tạo bởi nối chuỗi. Developer xác minh đúng overload `JdbcTemplate.queryForList(sql)` không bind email như parameter. API nằm trong build staging và có thể gọi qua luồng hợp lệ.

**Kết luận:**

~~~yaml
finding: F-102
technical_verdict: "CONFIRMED_SQL_INJECTION_WEAKNESS"
evidence: "source-sink path and executed query construction"
disposition: "REMEDIATE"
remediation: "parameterized SQL + regression"
retest: "required on matching build and fixture"
~~~

**Không cần** gửi destructive SQL payload vào môi trường chứa dữ liệu thật. Một regression test có thể kiểm tra query parameter binding và logic nghiệp vụ trên dữ liệu giả.

### 14.4. F-103 — Scan chưa đủ điều kiện, không phải FP

ZAP ghi HTTP 200, nhưng body là trang đăng nhập HTML vì session B đã hết hạn. Tất cả request của B đều bị redirect; không có bằng chứng service đã nhận `INV-A101` với identity B.

**Kết luận:**

~~~yaml
finding: F-103
technical_verdict: "NOT_EVALUATED"
scan_state: "AUTH_SETUP_FAILED"
reason: "response 200 was login HTML, not invoice JSON"
next_action: "restore authorized session and baseline"
disposition: "INVESTIGATE_AFTER_SETUP_FIX"
~~~

Không đủ bằng chứng để gắn TP **hoặc** FP cho BOLA. Không xem HTTP 200 ở đây là thành công.

### 14.5. F-104 — Lỗi thật nhưng có thể được chấp nhận tạm

SCA xác nhận dependency/version khớp advisory ở đúng artifact. Đội xác minh thư viện được load trong môi trường nội bộ, hiện không có bản vá khả dụng. Chủ rủi ro có thể xem xét **mitigation + risk acceptance có thời hạn**, nếu chính sách cho phép và bằng chứng cho thấy control đang hoạt động.

**Kết luận theo hai giai đoạn:**

~~~yaml
finding: F-104
technical_verdict: "CONFIRMED_COMPONENT_VULNERABILITY"
initial_disposition: "REMEDIATE_OR_MITIGATE"
risk_disposition_after_approval: "RISK_ACCEPTED_IF_APPROVED"
requirements:
  - "record risk owner and approval"
  - "validate network/permission mitigation"
  - "set expiry and patch-available review trigger"
  - "keep finding visible until fixed/retired"
~~~

Nếu phê duyệt **chưa được cấp**, không được tự nhập `RISK_ACCEPTED`. Nếu bản vá được phát hành, phải kích hoạt review theo policy; không mặc định ngoại lệ còn hiệu lực vô thời hạn.

### 14.6. Tóm tắt cùng một lần quét

| Finding | Về mặt kỹ thuật | Về mặt vận hành | Có nên loại khỏi báo cáo tồn đọng? |
| --- | --- | --- | --- |
| F-101 | FP theo path đã review | Cải thiện rule / suppress hẹp | Có thể đóng FP có evidence |
| F-102 | Confirmed TP | Fix + retest | Chưa, cho đến khi fixed verified |
| F-103 | Unverified vì setup hỏng | Sửa session/DAST coverage | Không, ghi chưa đánh giá |
| F-104 | Confirmed component issue | Xử lý hoặc risk acceptance hợp lệ | Không xóa risk; chuyển sổ accepted nếu được duyệt |

Nếu cả bốn cùng được đóng bằng status `FALSE_POSITIVE` chỉ để build “xanh”, kết quả quản trị sẽ **che lỗi thật F-102, F-104 và khoảng trống kiểm thử F-103**.

## 15. Bài tập thực hành phân loại và ưu tiên

Mỗi tình huống dưới đây là **giả định**. Hãy xác định **technical verdict**, **workflow state**, **risk disposition** và **bằng chứng cần có**. Đáp án gợi ý nhằm hướng dẫn cách tư duy, không phải phán quyết cho một hệ thống thật.

### Bài tập A — Rule cảnh báo `findById` nhưng có guard

Semgrep tìm `repository.findById(id)`. Trước khi trả DTO, service kiểm tra policy cấp đối tượng đã được test bằng fixture A/B, gồm owner, tenant và quyền sharing.

**Đáp án gợi ý:** có thể là **FP của heuristic**, nếu policy thực sự bao phủ đường báo và không có nhánh bỏ qua. Ghi guard evidence, source commit, test IDs; suppress hẹp hoặc cải thiện rule. Không tự suy cả service an toàn.

### Bài tập B — Rule không báo ở wrapper mới

Một custom helper `loadByExternalId()` thực hiện truy vấn object thiếu kiểm tra quyền. Bộ fixture đã chứng minh người B đọc được tài liệu A, nhưng rule Semgrep chỉ tìm `findById` nên không match.

**Đáp án gợi ý:** **lỗi BOLA confirmed** và **false negative của rule trong mục tiêu detection được xác định**. Thêm positive fixture, mở rộng pattern/model và regression; không gọi FP.

### Bài tập C — Lỗi thật nhưng bị WAF giảm rủi ro

CodeQL và reviewer xác nhận SQL concat; WAF staging chặn một số input. Nhóm muốn đánh “FP vì WAF đã chặn”.

**Đáp án gợi ý:** không. **TP + mitigation** nếu WAF được chứng minh có hiệu lực, residual risk còn lại cần owner xem xét. Sửa mã hoặc risk acceptance theo quy trình; không sử dụng WAF làm bằng chứng lỗi không tồn tại.

### Bài tập D — Không thể tái hiện XSS với một marker

ZAP báo nghi XSS. Analyst thử một marker vô hại, không thấy thực thi, nhưng chưa phân tích HTML/JS context và đường DOM.

**Đáp án gợi ý:** **needs investigation**, không đủ để gọi FP. Cần xem source/sink, encoding theo context, browser behavior trong scope và bằng chứng an toàn phù hợp; không tự tạo payload nguy hiểm hoặc mở rộng ngoài quyền.

### Bài tập E — 403 vì WAF

ZAP thử object fixture A với session B. HTTP 403 xuất hiện, nhưng gateway log xác nhận WAF chặn trước application handler.

**Đáp án gợi ý:** **TEST_BLOCKED_BY_WAF / object authz NOT_EVALUATED**. Không thể kết luận ứng dụng chặn BOLA đúng. Phối hợp owner dùng integration tests/đường kiểm thử được phép; không né WAF production.

### Bài tập F — CVE trong image đã patch bằng distro backport

Image scanner báo một CVE vì so upstream version. Vendor distro ghi đã **backport fix** vào installed package release được deploy, và có evidence chính thức tương ứng digest.

**Đáp án gợi ý:** có thể là **FP của vulnerability mapping** hoặc `NOT_AFFECTED` theo hệ thống tracking, nếu backport/advisory evidence xác nhận package không còn affected. Ghi scanner DB/version và distro fix evidence, không mặc định mọi CVE cùng package đều FP.

### Bài tập G — Lỗ hổng chưa có patch

SCA xác nhận package có lỗ hổng thật và nhà cung cấp chưa có fixed version. Lead developer muốn đóng FP “để pipeline pass”.

**Đáp án gợi ý:** **confirmed issue**, có thể **mitigate/accept risk theo quyền hạn** hoặc áp waiver có giới hạn nếu được phép. Chưa có patch không phủ nhận điều kiện lỗi. Ghi trigger khi vendor công bố fix.

### Bài tập H — Chấp nhận không có hạn

Một rủi ro thật được quản lý dự án ghi “Accepted forever”, không có owner phê duyệt, không có biện pháp bù và không có lịch xem xét lại.

**Đáp án gợi ý:** **chưa phải risk acceptance hợp lệ** theo mô hình quản trị bài học. Trả về trạng thái cần phê duyệt/điều tra, tìm risk owner, scope, rationale, controls và expiry theo policy. Không tự đóng.

### Bài tập I — Lỗi đã được sửa ở code nhưng chưa deploy

PR có fix SQL injection và unit tests pass, nhưng production vẫn chạy image digest trước fix.

**Đáp án gợi ý:** `FIXED_IN_CODE_PENDING_DEPLOYMENT` ở branch/commit mới; lỗi có thể vẫn **open trên production**. Cần xác minh rollout digest, chạy lại test trên deployment và cập nhật ticket với evidence theo environment.

### Bài tập J — CodeQL scan thiếu module

CodeQL chạy 0 alerts trên repo, nhưng build log cho thấy module `payments` chưa được extract.

**Đáp án gợi ý:** **SAST_COVERAGE_INCOMPLETE**; không coi payment module là true negative. Fix database creation/build setup, chạy lại và ghi gap, không thêm suppression FP.

### Bài tập K — Severity thấp nhưng confirmed

ZAP xác minh một trang HTML thiếu header được policy yêu cầu; mức severity được đánh low sau review.

**Đáp án gợi ý:** **confirmed low severity** (theo policy). Lỗi có thật dù ưu tiên có thể thấp. Nếu chưa sửa, cần owner và SLA/exception phù hợp; không đánh FP vì severity thấp.

### Bài tập L — Risk acceptance hết hạn, service vừa public

Lỗi BOLA trong hệ thống chỉ dành cho người dùng nội bộ từng được risk owner chấp nhận 30 ngày. Nay endpoint được public và ngày hết hạn đã qua.

**Đáp án gợi ý:** exception cũ **không còn đủ cơ sở** (vừa hết hạn vừa thay exposure). Tái đánh giá ngay severity/likelihood và đặt remediation/mitigation theo policy; không tự gia hạn hoặc giữ disposition accepted.

### Bài tập M — Token trong log bị báo secret leak

Secret scanner báo một chuỗi giống token trong test fixture đã được thay bằng giá trị không hợp lệ, không dùng ở runtime. Reviewer xác minh nguồn, validity, build scope và không có credential thật bị lộ.

**Đáp án gợi ý:** có thể là FP cho cảnh báo **secret exposure thật**, nếu bằng chứng cho thấy chỉ là fixture giả. Không cần lưu chuỗi nhạy cảm trong ticket. Nếu token từng hợp lệ trong git history dù nay bị revoke, vẫn cần xử lý **historical exposure**, không xóa chỉ vì hiện đã thu hồi.

### Bài tập N — Số FP tăng sau khi bổ sung coverage

Trong một đợt mở rộng scan, alerts tăng từ 30 lên 150, trong đó 70 được review là FP. Ban quản lý kết luận chương trình đi xuống chỉ vì số FP tăng.

**Đáp án gợi ý:** cần xét **scope, rule versions, module coverage, review sample và precision theo rule**. Việc scan thêm module có thể phát hiện lỗi thật và noise; không đánh giá bằng số FP tuyệt đối hay tự tắt toàn bộ quét. Ưu tiên tune rule nhiều FP và giữ coverage.

### Bài tập O — Một finding trùng nhiều route

Một service method thiếu object policy được ba endpoint gọi. Scanner tạo ba alerts. Team muốn đóng hai cái là `DUPLICATE`.

**Đáp án gợi ý:** có thể gộp theo **cùng root cause** nếu đã xác minh. Nhưng giữ danh sách affected routes, severity và regression cho từng đường. Đừng coi route khác fixed chỉ vì một handler đã được sửa.

## 16. Checklist trước khi đóng một cảnh báo

### 16.1. Tài sản, nguồn gốc và phạm vi

- [ ] Ghi detector, rule/query/plugin, version và thời điểm quét.
- [ ] Xác định **đúng asset, commit, build, image digest và environment**.
- [ ] Phân biệt code/config file với trạng thái **có hiệu lực lúc chạy**.
- [ ] Có owner tài sản, owner triage và security reviewer nếu cần.
- [ ] Đã đọc scope/ROE; không kiểm thử ngoài phạm vi hoặc trên dữ liệu người dùng thật.
- [ ] Có kết quả scanner **thực sự hoàn thành**, không giấu parser/extractor/auth errors.

### 16.2. Phân loại TP/FP/FN/unknown

- [ ] Viết giả thuyết bảo mật, điều kiện expected và observed cụ thể.
- [ ] Đã phân biệt **alert/pattern** với **lỗ hổng/vi phạm policy được chứng minh**.
- [ ] Với SAST, kiểm tra source–sink, guard, framework helpers và mô hình rule.
- [ ] Với DAST, xác minh session, role, object fixture, response body và nguồn phản hồi.
- [ ] Với BOLA, có positive/negative baselines và quyền kỳ vọng do owner xác nhận.
- [ ] Với XSS/injection, xem output context, sanitization/binding và side effects theo phạm vi.
- [ ] Với image/CVE, xét package version, advisory, digest, distro fix và usage context.
- [ ] Với IaC, xét effective/rendered state và trust boundary.
- [ ] Nếu chưa đủ dữ liệu, chọn **NEEDS_INVESTIGATION**, không ép thành FP.
- [ ] Nếu scanner bỏ sót lỗi trong scope, ghi **FN và regression fixture**.
- [ ] Nếu scanner chưa có khả năng kiểm tra, ghi **COVERAGE_GAP/SCAN_FAILED** riêng.

### 16.3. Trước khi xác nhận sai dương

- [ ] Có lý do kỹ thuật **cụ thể** chứng minh điều kiện của alert không tồn tại.
- [ ] Bằng chứng FP áp dụng cho **đúng call path, rule và revision** được báo.
- [ ] Đã xem guard/sanitizer thật sự chạy trên mọi nhánh liên quan trong scope.
- [ ] Không dùng “không tái hiện được”, “severity thấp”, “nội bộ” hoặc “đã có WAF” làm lý do duy nhất.
- [ ] Có reviewer và dấu vết quyết định.
- [ ] Suppression, nếu có, đủ hẹp và có điều kiện tái review.
- [ ] Không làm mất các alerts tương tự ở đường khác chưa được xác minh.

### 16.4. Trước khi xác nhận lỗi thật

- [ ] Có bằng chứng ở code, configuration, behavior hoặc integration test đủ tin cậy.
- [ ] Ghi chính xác phạm vi đã xác minh, không phóng đại số user/tenant/route.
- [ ] Có đánh giá severity/impact và confidence **tách biệt với technical verdict**.
- [ ] Đã phân tích exposure, quyền, business impact và chất lượng biện pháp bù.
- [ ] Có người chịu trách nhiệm sửa và kế hoạch test lại.
- [ ] Đã ghi những đường chưa test và khả năng có side effect.
- [ ] Report/evidence được redacted và lưu đúng phân quyền.

### 16.5. Trước khi chấp nhận rủi ro

- [ ] Finding gốc vẫn là **confirmed**, không bị viết lại thành FP.
- [ ] Có **risk owner có thẩm quyền** thực sự phê duyệt.
- [ ] Có scope theo asset/environment/version và lý do kinh doanh.
- [ ] Có đánh giá residual risk và giả định rõ ràng.
- [ ] Có **compensating controls** cụ thể, đã kiểm tra hiệu lực khi được yêu cầu.
- [ ] Có ngày bắt đầu, expiry/review date và trigger xem xét lại.
- [ ] Có remediation plan/owner hoặc quyết định theo chính sách của tổ chức.
- [ ] Exception được liên kết tới finding và có audit trail.
- [ ] Khi exception hết hạn/thay đổi exposure, pipeline hoặc governance không tự kéo dài.
- [ ] Không dùng một blanket allowlist để chấp nhận mọi finding cùng rule.

### 16.6. Trước khi đóng là fixed

- [ ] Fix thực sự loại bỏ root cause ở code/config đúng chỗ.
- [ ] Test positive vẫn giữ luồng nghiệp vụ hợp lệ.
- [ ] Test negative chứng minh behavior trái policy không còn.
- [ ] Đã quét/chạy lại trên **đúng artifact/deployment** có fix.
- [ ] Đã xác minh không chỉ tắt rule hoặc ẩn finding trên dashboard.
- [ ] Có evidence, source revision, owner, ngày kiểm tra.
- [ ] Nếu chưa deploy, ghi `FIXED_IN_CODE_PENDING_DEPLOYMENT` thay vì fixed runtime.
- [ ] Đã liên kết affected routes, duplicate findings và regression tests.

### 16.7. Chất lượng báo cáo CI/CD

- [ ] Báo số **confirmed open, verified fixed, accepted risk, FP, unknown** riêng biệt.
- [ ] Báo **scan failed, coverage incomplete, exclusions/suppressions** tách khỏi findings.
- [ ] Không lấy “0 alerts” hoặc “pipeline xanh” làm chứng cứ toàn app an toàn.
- [ ] Tỷ lệ precision/recall chỉ tính trên bộ nhãn có ground truth và nêu giới hạn.
- [ ] Có trách nhiệm review accepted risks sắp hết hạn hoặc control bị thay đổi.
- [ ] Các phép kiểm được thực hiện với tài khoản/dữ liệu thử được phép và có cleanup.

## 17. Nguồn đọc thêm và cách áp dụng

Các tài liệu công khai dưới đây cung cấp thuật ngữ, phương pháp kiểm thử hoặc quy trình quản lý rủi ro. Khi sử dụng trong dự án thật, luôn đối chiếu **phiên bản tài liệu, sản phẩm, chính sách nội bộ và quy định áp dụng**:

1. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kịch bản xác minh hành vi và giới hạn của DAST.
2. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm soát dùng làm security invariant khi kiểm tra.
3. [OWASP Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) — phân tích likelihood và impact, không đồng nhất mức rủi ro với verdict TP/FP.
4. [FIRST CVSS](https://www.first.org/cvss/) — cách diễn giải severity/vector và giới hạn khi xếp ưu tiên.
5. [NIST SP 800-30 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — phương pháp đánh giá nguy cơ theo bối cảnh.
6. [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — ví dụ về hệ thống kiểm soát và quản trị rủi ro.
7. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — tín hiệu bổ sung về CVE bị khai thác đã biết, khi có liên quan.
8. [FIRST EPSS](https://www.first.org/epss/) — xác suất khai thác ước tính để bổ trợ ưu tiên, không thay chứng minh lỗ hổng.
9. [Semgrep documentation](https://semgrep.dev/docs/) — rule writing, rule testing, finding triage và khả năng phân tích.
10. [CodeQL documentation](https://codeql.github.com/docs/) — code database, queries, source–sink/data-flow và query tests.
11. [ZAP documentation](https://www.zaproxy.org/docs/) — passive/active scanning, authentication, alerts và reporting.

Các đường dẫn là **tài liệu đọc sâu**, không phải evidence rằng bất kỳ finding trong bài đã được chạy hoặc phê duyệt. Cụ thể, một mục trong KEV/EPSS có thể thay đổi theo thời gian; nếu dùng để ưu tiên, hãy ghi **ngày tra cứu và advisory/CVE cụ thể**. Tương tự, thời hạn chấp nhận rủi ro phải được lấy từ **chính sách tổ chức**, không lấy từ ví dụ minh họa.

## Ghi nhớ

**Sai dương, lỗi đã xác minh và chấp nhận rủi ro là ba khái niệm khác nhau.** **False positive** yêu cầu bằng chứng rằng điều kiện cảnh báo không tồn tại trong phạm vi được đánh giá; **confirmed/true positive** yêu cầu bằng chứng điều kiện sai thực sự tồn tại, nhưng không nhất thiết phải gây khai thác sâu; **risk acceptance** là quyết định có thẩm quyền giữ một rủi ro **có thật** với scope, controls, owner, expiry và cơ chế tái đánh giá. **Không tái hiện được, WAF chặn, thiếu bản vá, severity thấp, code chưa deploy hoặc scan chưa chạy** không phải lý do tự động gắn FP. Trong **DEVSECOPS_SAST_DAST**, hãy đọc Semgrep/CodeQL theo source–sink, guard và extraction scope; đọc ZAP theo session, fixture, response và nguồn phản hồi. Khi tích hợp **CI/CD**, hãy tách **technical verdict, severity, priority, risk disposition, scan quality và coverage**, bảo toàn lịch sử và chỉ đóng “fixed” sau kiểm chứng ở đúng artifact. Một dashboard đáng tin là dashboard **nói rõ điều gì đã xác minh, điều gì được chấp nhận, điều gì sai và điều gì chưa biết**, chứ không phải dashboard có ít cảnh báo nhất.
