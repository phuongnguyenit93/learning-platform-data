# Phân biệt mức nghiêm trọng, mức tin cậy và trạng thái xác minh

## 1. Vì sao cần đọc finding bằng nhiều trục?

Khi **Semgrep**, **CodeQL** hoặc **OWASP ZAP** đưa ra một cảnh báo bảo mật, màn hình kết quả có thể hiển thị các từ như **High**, **Medium**, **Low**, **Error**, **Warning**, **confidence**, **precision**, **confirmed**, **false positive** hoặc **needs review**. Những nhãn này dễ bị hiểu nhầm thành một kết luận duy nhất: “Có lỗi nguy hiểm và công cụ đã chứng minh được”. Trong thực tế, chúng thường nói về **những khía cạnh khác nhau** của một giả thuyết bảo mật.

Ví dụ, một công cụ DAST phát hiện điểm nhập liệu có thể gây SQL injection và gán **mức nghiêm trọng cao**, nhưng **mức tin cậy trung bình** vì chưa quan sát được tác động tới database. Một rule SAST có thể gán **mức tin cậy cao** rằng mã đang gọi hàm nguy hiểm, nhưng **mức nghiêm trọng thấp** khi hàm chỉ xử lý dữ liệu giả trong test. Một finding có thể được **xác minh là có thật** mà tổ chức vẫn quyết định **chấp nhận rủi ro có thời hạn**, hoặc có thể chưa xác minh được vì môi trường kiểm thử bị lỗi.

Trong module **DEVSECOPS_SAST_DAST**, mục tiêu là chọn đúng phương pháp **SAST** phân tích mã nguồn và **DAST** kiểm thử ứng dụng đang chạy, đồng thời biết đọc bằng chứng, xác minh kết quả, xử lý cảnh báo sai và thiết lập phép kiểm tra trong **CI/CD**. Bài thuộc chương **Đọc kết quả** này tập trung vào ba trục riêng biệt:

- **Mức nghiêm trọng (severity):** Nếu vấn đề là thật trong ngữ cảnh đã đánh giá, **tác động bảo mật hoặc mức độ rủi ro đáng quan tâm tới đâu**?
- **Mức tin cậy (confidence/precision):** **Bằng chứng và phương pháp phát hiện** khiến chúng ta tin giả thuyết của công cụ đến mức nào?
- **Trạng thái xác minh (verification status):** Nhóm đã **làm gì để kiểm chứng**, kết luận hiện tại ra sao và đã có đủ bằng chứng để đóng hay cần làm tiếp?

Ba trục **không đồng nhất, không thay thế nhau, không được suy lẫn nhau**. Severity cao không biến một giả thuyết thành sự thật. Confidence cao không chứng minh impact cao. Một finding được xác minh không có nghĩa đã được sửa hoặc chấp nhận rủi ro.

### 1.1. Mục tiêu sau bài học

Bạn có thể:

1. Giải thích và ghi riêng **severity, confidence, verification status** cho một finding.
2. Phân biệt **tool-provided severity**, **technical impact**, **business risk**, **priority/SLA** và **CVSS score**.
3. Hiểu mức tin cậy đến từ **rule, đường dữ liệu, response, quan sát browser, đối chứng và giới hạn của công cụ**.
4. Thiết kế các bước xác minh SAST/DAST **an toàn, có phép thử đối chứng** trên ứng dụng lab.
5. Phân loại **confirmed/true positive**, **false positive**, **needs verification**, **not reproducible**, **scan failure** và **coverage gap**.
6. Đọc output của **Semgrep, CodeQL, ZAP**, đối chiếu các loại metadata không tương đương.
7. Đánh giá **mức ưu tiên khắc phục** mà không lấy nhầm nhãn confidence hoặc độ phổ biến của CWE làm severity.
8. Xây dựng **finding lifecycle**, biểu mẫu triage, trách nhiệm và **CI/CD gates** không “xanh giả” khi công cụ không chạy.

**Phạm vi an toàn:** mọi ví dụ thử nghiệm dùng **lab/staging có quyền**, tài khoản và dữ liệu tổng hợp, với tác động được giới hạn. Không phát payload nguy hiểm lên production, không truy cập dữ liệu của người khác và không lợi dụng một alert chưa xác minh để mở rộng quyền kiểm thử.

## 2. Bảng phân biệt nhanh ba trục

| Trục | Câu hỏi cốt lõi | Dữ liệu thường dùng | Kết quả ví dụ | Không chứng minh |
| --- | --- | --- | --- | --- |
| **Severity** | Vấn đề này nguy hiểm đến mức nào nếu thật? | Loại điểm yếu, điều kiện khai thác, tác động tới confidentiality/integrity/availability, business context | High | Alert đã được xác minh |
| **Confidence** | Dấu hiệu hiện tại đáng tin đến đâu? | Độ chính xác rule, dataflow, bằng chứng request/response, đối chứng, giới hạn parser | Medium | Mức thiệt hại thực tế |
| **Verification status** | Nhóm đã xác minh đến đâu? | Reproduction, code review, test fixture, evidence, người phụ trách | Confirmed | Đã sửa hoặc rủi ro đã được chấp nhận |

### 2.1. Ví dụ hai finding không thể so sánh bằng một con số

| Finding giả định | Severity công cụ | Confidence công cụ | Verification status | Ý nghĩa |
| --- | --- | --- | --- | --- |
| F-101: API lab có dấu hiệu BOLA ở endpoint admin | High | Low | Needs verification | Nghiêm trọng **nếu đúng**, nhưng bằng chứng yếu; cần xác minh quyền và fixture ngay |
| F-102: Cookie tùy chọn của trang công khai thiếu HttpOnly | Low | High | Confirmed | Đã kiểm được thuộc tính cookie, nhưng đánh giá impact phải dựa vào cookie đó dùng để làm gì |
| F-103: Taint path từ request tới query SQL dùng tham số ràng buộc | High | Medium | False positive sau review | Scanner có nghi vấn; code và test chứng minh sink không ghép chuỗi SQL nguy hiểm theo path đó |
| F-104: Stored XSS trong dashboard lab, đã chứng minh bằng browser vô hại | High | High | Confirmed, remediation pending | Có lỗi đã xác minh và cần xử lý; vẫn phải dọn fixture test |

**F-101 không nên bị bỏ qua chỉ vì confidence thấp**, nhưng cũng không nên được trình bày như lỗ hổng đã được chứng minh. **F-102 không trở nên High** chỉ vì confidence cao. **F-103 không phải “Low severity” khi thực chất giả thuyết được bác bỏ**; severity công cụ vẫn có thể được giữ trong lịch sử, còn trạng thái là false positive kèm lý do.

## 3. Đọc một finding như một hồ sơ bằng chứng

Một finding thường bao gồm nhiều trường:

~~~text
Finding ID / Fingerprint
Tool and rule/query/plugin ID, tool version
Title / CWE / category
Severity or risk level
Confidence / precision (nếu công cụ cung cấp)
Source location hoặc request URL
Source -> propagation -> sink / HTTP request-response
Evidence / trace / stack / screenshot
Environment, branch/commit, build, identity/tenant
Verification status, owner, timestamp
Remediation, risk acceptance/suppression
~~~

Không phải công cụ nào cũng xuất ra mọi trường. Khi thiếu **confidence** hoặc **verification status**, đừng tự điền “High” hay “Confirmed”. Có thể ghi **Not provided by tool**, sau đó bổ sung **đánh giá của người triage** với nguồn chứng cứ, dấu thời gian và người chịu trách nhiệm.

### 3.1. Tách các lớp dữ liệu

| Loại dữ liệu | Nguồn | Ví dụ | Chủ thể chịu trách nhiệm |
| --- | --- | --- | --- |
| **Tool observation** | Semgrep/CodeQL/ZAP | Rule match, HTTP 302, query path | Công cụ và cấu hình scan |
| **Hypothesis** | Scanner hoặc analyst | “Có thể có open redirect” | Người triage |
| **Reproduction** | Test harness/browser/code review | Lab input làm Location trỏ ra ngoài policy | Người xác minh |
| **Impact assessment** | Security + product owner | Redirect trong login flow có thể bị lạm dụng | Security/product owner |
| **Disposition** | Quy trình xử lý | Confirmed / FP / Needs verification | Triage owner |
| **Remediation state** | Issue tracker/engineering | Fix in progress / Deployed / Verified fixed | Engineering + verifier |
| **Acceptance/exception** | Người có thẩm quyền | Risk accepted tới ngày X | Risk owner theo chính sách |

Đừng ghi **“confirmed”** chỉ vì scanner tự động đặt nhãn “high confidence” hoặc “verified” theo logic riêng của plugin. Tên trường cần được hiểu theo **định nghĩa và phiên bản của công cụ**, và kết luận của tổ chức cần lưu riêng.

## 4. Mức nghiêm trọng: tác động, điều kiện và bối cảnh

### 4.1. Severity không đồng nghĩa độ ưu tiên xử lý

**Severity kỹ thuật** phản ánh mức độ hậu quả của một vấn đề nếu xảy ra theo điều kiện đánh giá. **Risk** thường xem thêm khả năng/điều kiện xảy ra, bề mặt phơi lộ, môi trường và giá trị tài sản. **Priority** là quyết định xếp thứ tự hành động dựa trên mức rủi ro cùng SLA, thời gian sửa, phụ thuộc và ràng buộc vận hành.

Ví dụ:

- Một lỗi **High** ở endpoint công khai xử lý dữ liệu khách hàng thật có thể cần sửa trước release.
- Một lỗi cùng CWE ở **demo route bị loại khỏi build production** có thể có mức ưu tiên khác sau khi xác minh phạm vi.
- Một lỗi **Medium** đã được xác minh nhưng xuất hiện ở một thành phần quan trọng/được khai thác theo dữ liệu tin cậy có thể được ưu tiên cao hơn một cảnh báo High chưa rõ tính khả dụng.

Không suy rằng có công thức duy nhất **priority = severity × confidence**. Confidence chủ yếu nói **mức chắc chắn của bằng chứng**, không phải xác suất kẻ tấn công khai thác hay mức ảnh hưởng nghiệp vụ. Trộn hai đại lượng dễ tạo xếp hạng sai.

### 4.2. Nhóm severity tham khảo

| Nhãn | Diễn giải thường gặp | Ghi chú áp dụng |
| --- | --- | --- |
| **Critical** | Tác động có thể rất lớn, điều kiện khai thác thuận lợi theo policy | Không tự gán cho mọi CWE cùng nhóm |
| **High** | Có khả năng ảnh hưởng nghiêm trọng tới bí mật, toàn vẹn hoặc sẵn sàng | Cần xác minh asset/role/exposure |
| **Medium** | Tác động vừa phải hoặc phụ thuộc điều kiện đáng kể | Có thể vẫn cần xử lý theo SLA |
| **Low** | Tác động hạn chế trong bối cảnh hiện tại | Không đồng nghĩa không có lỗi |
| **Informational** | Cung cấp quan sát/cấu hình cần biết | Có thể không phải lỗ hổng |

**Đây là diễn giải giảng dạy, không phải thang bắt buộc của mọi sản phẩm.** ZAP, Semgrep, CodeQL và hệ thống ticket có nhãn/metadata khác nhau; một số không dùng đủ năm mức. Chính sách nội bộ phải định nghĩa tiêu chí mapping và phiên bản quy tắc.

### 4.3. Ba lớp severity phải được phân biệt

~~~mermaid
flowchart LR
    A["Tool severity: nhãn từ rule/plugin"] --> B["Technical assessment: impact và preconditions"]
    B --> C["Business risk và priority: asset, exposure, controls, SLA"]
    C --> D["Quyết định xử lý theo owner/policy"]
~~~

**Tool severity** là điểm bắt đầu hữu ích nhưng có thể là mặc định của rule, chưa biết tài sản và đường khai thác thực. **Technical assessment** bổ sung bằng chứng từ code/runtime. **Business prioritization** cần asset classification, độ phơi lộ, môi trường và chủ thể sở hữu dữ liệu; không được để công cụ tự quyết tất cả.

### 4.4. Tiêu chí hỏi khi đánh giá mức nghiêm trọng

1. Vi phạm thuộc tính gì: **confidentiality, integrity, availability**, hoặc các thuộc tính nghiệp vụ khác?
2. Ai có thể kích hoạt: **anonymous, authenticated user, partner, nội bộ hay admin**?
3. Có đòi hỏi **điều kiện hiếm, tương tác của nạn nhân, trạng thái cụ thể hoặc nhiều bước**?
4. Dữ liệu chịu ảnh hưởng là **synthetic, public, nội bộ, nhạy cảm hay production**?
5. Lỗi có lan giữa **tenant, user, role, service** hay chỉ một đối tượng tự quản?
6. Các kiểm soát hiện có như **object authorization, CSP, network isolation** có thực sự hạn chế impact không?
7. Có thể tái hiện trong **build triển khai** hay chỉ có một đường code không được sử dụng?
8. Phạm vi tác động và hậu quả có được **đo hoặc suy luận với giới hạn rõ** không?

**Không nâng severity chỉ vì tên vấn đề đáng sợ**, cũng không hạ vì không có public exploit đã biết. Severity cần có **giả định và bằng chứng**.

## 5. CVSS, CWE và severity: không phải ba tên gọi cho một trường

### 5.1. CWE mô tả kiểu điểm yếu

**CWE (Common Weakness Enumeration)** phân loại điểm yếu trong thiết kế/coding, ví dụ nhóm **improper input validation, XSS, SQL injection, authorization**. CWE giúp tổng hợp, gắn loại finding và điều hướng remediation. **CWE không phải điểm severity hay bằng chứng rằng issue đã tồn tại ở ứng dụng**.

Một finding có **CWE-79** không tự là High; còn phải xem khả năng thực thi browser, vai trò, origin và bề mặt người xem. Một rule gắn CWE cũng có thể là **false positive**.

### 5.2. CVSS giúp mô tả độ nghiêm trọng theo hệ tiêu chí

**CVSS (Common Vulnerability Scoring System)** là hệ thống mô tả và tính điểm đặc tính của lỗ hổng theo một phiên bản tiêu chuẩn nhất định. Các phiên bản như **CVSS v3.1** và **CVSS v4.0** có thành phần và cách tính khác nhau; **không so sánh số điểm giữa phiên bản mà không ghi phiên bản và vector**.

Ví dụ một báo cáo nên ghi:

~~~text
CVSS version: <3.1 hoặc 4.0, nếu đánh giá áp dụng>
CVSS vector: <chuỗi vector do công cụ/analyst cung cấp>
Base score: <điểm theo đúng version>
Rationale: <giả định attack prerequisites, impact và environment>
Status: <đã xác minh hay còn giả thuyết>
~~~

Đây là **mẫu chỗ trống**, không phải một CVSS vector thực tế. Không tự gán điểm số như **9.8** chỉ dựa vào tên CWE hoặc một alert không đủ bằng chứng. Việc đánh giá CVSS cần phù hợp **phiên bản, phạm vi hệ thống và chính sách tổ chức**.

### 5.3. Điểm công cụ và nguồn ưu tiên bên ngoài

Một số chương trình quản trị rủi ro dùng thêm:

- **CVE**: định danh lỗ hổng đã được công bố, không tự là mức độ nghiêm trọng.
- **EPSS**: tín hiệu ước tính khả năng bị khai thác trong một khoảng thời gian theo mô hình nguồn, **không phải confidence của finding**.
- **KEV hoặc danh mục khai thác đã quan sát**: tín hiệu ưu tiên khi phù hợp asset/software version, không thay xác minh ứng dụng có thực sự bị ảnh hưởng.
- **Exposure/asset criticality**: dữ liệu ứng dụng nội bộ để quyết định ưu tiên.

Không gán các tín hiệu này cho một finding custom SAST/DAST nếu chúng **không có định danh/phạm vi tương ứng**. Một lỗ hổng trong thư viện được công bố có thể cần thêm kiểm tra **phiên bản, reachability và cấu hình**, khác với một lỗi logic ứng dụng riêng.

## 6. Mức tin cậy: độ mạnh của dấu hiệu, không phải tác động

### 6.1. Các nguồn confidence khác nhau

Với SAST, confidence có thể được thể hiện bằng **precision** hoặc thuộc tính rule:

- **Pattern match:** câu lệnh giống mẫu nguy hiểm, chưa chắc có dữ liệu không đáng tin.
- **Taint flow:** dữ liệu từ source tới sink theo mô hình công cụ, có thể chưa hiểu sanitizer/custom wrapper.
- **Path-sensitive analysis:** có thể xét điều kiện nhánh nhưng vẫn bị giới hạn bởi phạm vi build, mô hình thư viện và xử lý động.
- **Semantic/context proof:** review thực tế chứng minh validation bị thiếu trên path có thể gọi.

Với DAST, confidence thường tăng khi có **request/response cụ thể, khác biệt đối chứng và hành vi xác minh ở runtime**:

- Một header/cookie được thấy trực tiếp là bằng chứng mạnh về **thuộc tính header**.
- Một response lỗi chung không đủ để kết luận **SQL injection**.
- Một payload hiện dưới dạng text chưa chứng minh **XSS đã thực thi**.
- Một response **200** với token của user B chưa chứng minh BOLA nếu body không chứa dữ liệu riêng A.
- Một URL chuyển tới host ngoài policy trong browser lab là bằng chứng mạnh hơn việc tham số có tên **redirect**.

### 6.2. Thang confidence minh họa

| Nhãn | Ý nghĩa quy ước nội bộ có thể dùng | Ví dụ |
| --- | --- | --- |
| **Low** | Mẫu yếu hoặc có nhiều giải thích hợp lý khác | Alert XSS chỉ do chuỗi xuất hiện trong response |
| **Medium** | Có đường dữ liệu hoặc dấu hiệu response đáng quan tâm, thiếu đối chứng/guard | Taint path từ request vào wrapper SQL chưa biết nội dung wrapper |
| **High** | Evidence liên quan rõ, ít nhiễu, điều kiện và đối chứng tốt | Response sau input không hợp lệ làm xuất hiện Location ngoài chính sách trên endpoint lab |
| **Not available** | Công cụ không cung cấp nhãn hoặc chưa có đủ thông tin | Metadata rule chỉ chứa severity |

Thang này **chỉ là quy ước ví dụ**; sản phẩm có thể dùng nhãn khác như **False Positive / Low / Medium / High** hoặc trường **precision**. Không map cơ học **confidence=High** thành **verification=Confirmed**.

### 6.3. Confidence có thể thay đổi sau triage

Giả sử ban đầu một rule báo:

~~~text
Source: HTTP parameter "q"
Sink: JdbcTemplate.query(sql)
Severity: High
Confidence: Medium
Status: Needs verification
~~~

Khi reviewer mở code:

~~~java
// Ví dụ query dùng parameter binding.
String sql = "SELECT id, title FROM docs WHERE category = ?";
return jdbcTemplate.query(sql, rowMapper, requestCategory);
~~~

Nếu source chỉ được truyền thành **bind parameter**, không được ghép thành cú pháp SQL nguy hiểm ở path ấy, finding có thể là **false positive** của mô hình source→sink quá rộng. Việc điều tra làm tăng **sự chắc chắn của kết luận FP**, không có nghĩa tự động tăng confidence của **giả thuyết “có SQL injection”**. Báo cáo nên lưu **original tool confidence** và **verified disposition** riêng để tránh trộn nghĩa.

### 6.4. Confidence có thể cao nhưng vulnerability không tồn tại

Ví dụ rule luôn khớp chính xác **window.location.assign(next)**, nhưng **next được chọn từ một bảng route ID cố định**. Công cụ có thể rất chắc chắn **API điều hướng được gọi**; điều đó không có nghĩa có open redirect. Phải xem **source, guard, policy, browser behavior và phạm vi**.

**Confidence không đo độ đúng của mọi suy luận từ finding.** Nó có thể chỉ đo độ tin cậy của một pattern, heuristic hoặc path, phụ thuộc định nghĩa của công cụ.

## 7. Trạng thái xác minh: phân loại bằng chứng đã thu được

**Verification status** trả lời: “Một người hoặc một quy trình được phê duyệt đã kiểm chứng giả thuyết này đến đâu?”. Nó cần có **lịch sử chuyển trạng thái**, người chịu trách nhiệm và đường dẫn bằng chứng; không thể thay bằng màu sắc của điểm severity.

### 7.1. Bộ trạng thái đề xuất

| Trạng thái | Định nghĩa sử dụng trong bài | Bằng chứng/hành động tối thiểu |
| --- | --- | --- |
| **NEW / UNTRIAGED** | Vừa nhận từ scanner, chưa có người xem | Ghi tool, rule, build, vị trí và owner |
| **NEEDS_VERIFICATION** | Có giả thuyết nhưng bằng chứng chưa đủ | Đặt câu hỏi kiểm chứng, tìm test data và scope |
| **IN_VERIFICATION** | Đang review source/kiểm thử có kiểm soát | Lưu test plan, người thực hiện, tiến độ |
| **CONFIRMED / TRUE_POSITIVE** | Đã chứng minh vi phạm một thuộc tính bảo mật theo điều kiện đã thử | Reproduction hoặc bằng chứng source/config đủ mạnh, đối chứng và policy |
| **FALSE_POSITIVE** | Giả thuyết của finding không đúng với trường hợp được nêu | Lý do cụ thể, evidence và reviewer |
| **NOT_REPRODUCIBLE** | Đã thử nhưng không tái hiện trong điều kiện cho phép | Ghi build, role, token, dữ liệu, giới hạn; không tự đồng nghĩa FP |
| **BLOCKED / UNTESTED** | Thiếu quyền, fixture, môi trường, công cụ hoặc điều kiện để kiểm tra | Ghi blocker, owner và bước giải quyết |
| **DUPLICATE** | Finding trùng nguyên nhân gốc/issue đã được theo dõi | Liên kết finding chính và cơ sở gộp |
| **OUT_OF_SCOPE** | Không thuộc phạm vi kiểm thử hoặc ownership đã phê duyệt | Không tiếp tục thử, chuyển đúng owner |

Đây là **bộ trạng thái minh họa cho tổ chức**, không phải tên cột bắt buộc trong Semgrep, CodeQL hay ZAP. Nhiều hệ thống gộp hoặc tách các trạng thái. Điều quan trọng là **định nghĩa rõ và không làm mất lịch sử**.

### 7.2. False positive khác không tái hiện

Một **false positive** có nghĩa evidence đủ để bác bỏ giả thuyết của finding trong điều kiện được mô tả, ví dụ:

- Rule báo **SQL injection** nhưng giá trị không đáng tin **chỉ được bind như data**, trong một path đã được xác minh.
- Scanner báo **missing Secure** cho cookie nhưng cookie đó chỉ là preference không nhạy cảm và policy đã xác định không yêu cầu flag; phải ghi rõ vì sao không là issue của loại cookie được cảnh báo.
- Rule phát hiện **trust-all TLS** ở một fixture unit test không thể được deploy, và không có đường dùng ở runtime theo build hiện hành, có bằng chứng kiểm chứng.

**Không tái hiện** có thể do lỗi **MFA, session hết hạn, account thiếu role, fixture sai, WAF, cache, khác phiên bản hoặc request bị chặn**. Đây chưa đủ để chứng minh giả thuyết sai. Cần ghi rõ giới hạn thay vì dùng “FP” để giảm số alert.

### 7.3. Confirmed không đồng nghĩa fixed

Sau khi xác minh lỗ hổng, tổ chức còn cần **trạng thái remediation riêng**:

~~~text
Verification:
  CONFIRMED

Remediation:
  OPEN -> FIX_IN_PROGRESS -> FIX_DEPLOYED -> FIX_VERIFIED -> CLOSED

Risk decision:
  STANDARD_REMEDIATION hoặc ACCEPTED_WITH_EXPIRY hoặc MITIGATED
~~~

Một finding có thể là **CONFIRMED + FIX_IN_PROGRESS**, **CONFIRMED + RISK_ACCEPTED_UNTIL_DATE**, hoặc **CONFIRMED + FIX_VERIFIED**. Chúng đều là finding có thật; không đổi nhãn sang FP chỉ vì đã sửa hoặc được chấp nhận rủi ro.

### 7.4. Risk acceptance khác suppression

| Hành động | Mục đích | Không được coi là |
| --- | --- | --- |
| **False positive disposition** | Bác bỏ một giả thuyết sai bằng bằng chứng | Quyết định chấp nhận lỗ hổng có thật |
| **Risk acceptance** | Có thẩm quyền chấp nhận rủi ro đã biết với điều kiện/hạn | Sửa kỹ thuật hoặc xác nhận không có lỗ hổng |
| **Suppression/ignore** | Ẩn hoặc loại finding khỏi một số view/gate có lý do | Bằng chứng an toàn nếu không có review |
| **Duplicate link** | Gộp các dấu hiệu của cùng nguyên nhân | Xóa bằng chứng hoặc bãi bỏ trách nhiệm |
| **Mitigation** | Giảm tác động/khả năng gặp lỗi bằng kiểm soát bổ sung | Luôn tương đương loại bỏ root cause |
| **Fix verified** | Regression kiểm tra bản sửa trong build đã triển khai | Tự chứng minh tất cả service/tenant/edge đã sửa |

Một suppression cần **owner, lý do, phạm vi, điều kiện hết hạn và quy trình kiểm tra lại**. Đặc biệt, không dùng ignore để làm dashboard trông sạch nếu rule còn đang phát hiện vấn đề thật.

## 8. Quy trình trạng thái của một finding

~~~mermaid
flowchart TD
    A["NEW: nhận alert"] --> B["Preflight: nguồn dữ liệu và scan health"]
    B --> C{"Rule/target/build có hợp lệ?"}
    C -->|Không| D["SCAN_FAILURE / OUT_OF_SCOPE"]
    C -->|Có| E["NEEDS_VERIFICATION"]
    E --> F["Lập giả thuyết + positive control"]
    F --> G["Reproduce / source review có giới hạn"]
    G --> H{"Bằng chứng kết luận?"}
    H -->|Có vi phạm| I["CONFIRMED"]
    H -->|Bác bỏ giả thuyết| J["FALSE_POSITIVE"]
    H -->|Chưa đủ| K["BLOCKED / NOT_REPRODUCIBLE"]
    I --> L["Ưu tiên theo impact + asset + policy"]
    L --> M["Remediate / mitigate / accepted risk"]
    M --> N["Regression + verify fix"]
    N --> O["Close có lịch sử và evidence"]
    J --> P["Đóng FP với rationale và reviewer"]
    K --> Q["Owner, blocker và lịch kiểm tra lại"]
~~~

**Scan health** được đánh giá **trước** khi kết luận rủi ro từ kết quả. Nếu CodeQL không tạo database hợp lệ hoặc ZAP chỉ thấy login page do session hết hạn, không được gọi mọi nhánh không có alert là an toàn.

### 8.1. Điều kiện để thay đổi trạng thái

| Từ → đến | Cần có gì? | Điều phải giữ |
| --- | --- | --- |
| NEW → NEEDS_VERIFICATION | Alert parse được, target trong scope | Tool metadata, evidence nguyên bản đã redact |
| NEEDS_VERIFICATION → IN_VERIFICATION | Owner và test plan có scope | Build/identity/fixture/hypothesis |
| IN_VERIFICATION → CONFIRMED | Vi phạm được chứng minh theo policy và điều kiện thử | Control, reproduction, evidence và tác động |
| IN_VERIFICATION → FALSE_POSITIVE | Có bằng chứng bác bỏ source→sink hoặc impact giả định | Cụ thể path/guard/context đã xem |
| IN_VERIFICATION → BLOCKED | Có trở ngại khách quan | Người xử lý, nguyên nhân, hành động tiếp |
| CONFIRMED → FIX_VERIFIED | Bản sửa đã deploy, test lỗi cũ không tái hiện, chức năng hợp lệ còn hoạt động | Regression evidence, version được sửa |
| CONFIRMED → ACCEPTED | Owner rủi ro đồng ý có phạm vi và thời hạn | Lý do, hạn xem lại và kiểm soát bù |

**Không ép tất cả alert phải trở thành TP hoặc FP ngay lập tức.** Trạng thái chờ xác minh và lỗi setup là hợp lệ khi có thông tin minh bạch, nhưng không được để tồn đọng vô hạn mà không có owner/SLA.

## 9. Bằng chứng: từ quan sát đến kết luận

### 9.1. Các mức bằng chứng thực tế

| Mức | Có gì? | Ví dụ | Giá trị |
| --- | --- | --- | --- |
| **E0 — Metadata** | Chỉ rule ID/title/severity | “Possible SQL injection” | Gợi ý nơi xem |
| **E1 — Static trace** | Source/sink/code line và luồng khả dĩ | request parameter đi tới query method | Hữu ích định vị, chưa chứng minh runtime |
| **E2 — Dynamic observation** | Request/response khi chạy | Có 403 hoặc thông báo SQL | Quan sát thật nhưng có thể nhiều nguyên nhân |
| **E3 — Controlled comparison** | Positive + negative trên cùng build/role/fixture | Token A đọc A, token B đọc A bị chặn/được cấp | Xác định tác động của một biến |
| **E4 — Verified property violation** | Đối chứng, trạng thái sau request, context và policy | B đọc dữ liệu riêng A trái policy | Căn cứ xác nhận finding |

Đây là **mô hình giảng dạy**, không phải chỉ số confidence chính thức của scanner. Một bằng chứng cấu hình rõ ràng (ví dụ production config trực tiếp tắt hostname verification) có thể đủ để xác nhận một lỗi cấu hình mà không cần cố khai thác trên production. Ngược lại, một HTTP response **200** có thể không chứng minh quyền truy cập nếu body chỉ là error.

### 9.2. “Tôi quan sát được” khác “tôi suy ra”

Ví dụ mô tả tốt:

~~~text
Observation:
  Ứng dụng staging trả Location trỏ tới receiver.lab.example.test.
  Input next do test client gửi; response status 302.

Inference:
  Có khả năng tham số next điều khiển đích chuyển hướng.

Expected policy:
  Endpoint login chỉ được chuyển về route nội bộ của ứng dụng.

Verification:
  Khi phiên test đã login hợp lệ, browser lab theo đích ngoài
  allowlist; control next=/orders vẫn chuyển tới /orders.

Conclusion:
  Confirmed open redirect trong điều kiện đã thử.

Not proven:
  Chưa chứng minh có người dùng thật bị lừa hoặc token bị rò.
~~~

Tránh thay “có thể” bằng “chắc chắn” ở phần tác động chưa kiểm tra. Kết luận chính xác giúp người sửa xác định **root cause** và người quản trị đánh giá **severity** phù hợp.

### 9.3. Đối chứng giảm nhiễu

| Giả thuyết | Control case | Negative/change case | Nhiễu cần loại |
| --- | --- | --- | --- |
| BOLA | User A đọc object A | User B cùng role đọc object A | Token B hết hạn hoặc object A không tồn tại |
| XSS | Chuỗi harmless được lưu và render như text | Phép kiểm chứng browser vô hại trong lab | WAF, CSP, template khác hoặc role khác |
| SQLi | Query hợp lệ với input bình thường | Input bất thường trong fixture với observation của DB | 500 do lỗi khác, timeout, rate limit |
| Open redirect | next=/orders → /orders | next=receiver lab → đích ngoài policy | Redirect SSO, URL parsing, session |
| TLS cert | Direct client đúng SNI/CA | Cert lab sai SAN/CA trong fixture | Browser qua proxy đánh chặn hoặc trust store khác |
| Token audience | Token issuer test đúng audience, signature hợp lệ | Token giống điều kiện nhưng sai audience | Token bị hỏng signature hoặc hết hạn |

Trong mọi phép thử, thay **một điều kiện quan trọng mỗi lần** và giữ đúng **build, môi trường, actor, tài nguyên, thời gian và chính sách**. Đây là điểm khác biệt giữa “alert được nhìn thấy” và “giả thuyết đã được kiểm chứng”.

## 10. Đọc finding Semgrep: rule severity không phải mức tin cậy

### 10.1. Phân biệt các trường

Semgrep hỗ trợ các rule với metadata như **id, message, languages, severity, patterns/mode, metadata**. Tùy engine, loại scan và nền tảng, mức độ được trình bày ở CLI/nền tảng có thể khác nhau. Các rule truyền thống thường dùng **ERROR, WARNING, INFO**; không suy chúng tương đương trực tiếp CVSS Critical/High/Medium/Low.

Ví dụ rule minh họa:

~~~yaml
rules:
  - id: training.java.raw-redirect-review
    languages: [java]
    severity: WARNING
    message: "Review redirect destination supplied by a caller"
    pattern: $RESP.sendRedirect($REQ.getParameter(...))
    metadata:
      category: security
      cwe: "CWE-601"
      lesson: interpreting-findings
~~~

**Rule mang tính huấn luyện**, chỉ bắt mẫu lời gọi trực tiếp. Nó chưa biết redirect là một tính năng được cho phép hay caller có thể chọn URL ngoài chính sách, và có thể bỏ qua helper/wrapper. Trên một codebase thật, rule có thể cần model **dataflow/taint, sanitizers và typed objects**; mọi hành vi phải được kiểm thử với version engine thực tế.

### 10.2. Ví dụ output cần đọc cẩn thận

~~~text
Rule: training.java.raw-redirect-review
File: src/main/java/lab/ContinueController.java
Line: 42
Rule severity: WARNING
Message: Review redirect destination supplied by a caller
Verification status: Not provided by raw rule output
Business priority: Not yet assessed
~~~

Giá trị **WARNING** chỉ là rule metadata. Nếu analyst thấy controller gọi **sendRedirect** bằng một đường dẫn hằng lấy từ **server-side route registry**, warning có thể là FP theo giả thuyết open redirect. Nếu request parameter đi thẳng tới sink mà không có guard và browser lab chứng minh ra ngoài policy, đó là TP.

### 10.3. Khi pattern và taint analysis có mức tin cậy khác nhau

Ví dụ:

~~~java
String next = request.getParameter("next");
String destination = safeRouteRegistry.resolve(next);
response.sendRedirect(destination);
~~~

Pattern đơn giản thấy **sendRedirect(destination)** hoặc **request.getParameter**. Để kết luận, phải xem **safeRouteRegistry.resolve** có chỉ trả route được định nghĩa hay chấp nhận URL tùy ý. Tên **safeRouteRegistry** không tự là sanitizer; implementation và test mới có giá trị.

Một taint rule không mô hình hàm resolve có thể cho confidence khác so với trace dài. Confidence ở đây là **mức tin cậy theo mô hình phân tích**, không thay bằng severity của rule.

### 10.4. Triaging một finding Semgrep

1. Đọc **rule ID, version, message, severity và file/line**.
2. Mở nơi source và sink được mô tả; biết công cụ hỗ trợ **taint/dataflow** tới mức nào.
3. Kiểm tra guard/validation và **các nhánh điều kiện có thể chạy**.
4. Đối chiếu **build/profile/reachability** và phạm vi file đã scan.
5. Nếu có môi trường lab, kiểm tra **hành vi runtime được phép**, tránh gọi chức năng có tác động thật.
6. Ghi **verification status** theo evidence, không dùng rule severity làm thay.
7. Giữ **fingerprint/rule version** để biết alert là mới, cũ hay đổi vị trí sau refactor.

Không coi số finding giảm là tiến bộ nếu các module hoặc rule bị **skip, excluded, suppressed** ngoài kế hoạch.

## 11. Đọc finding CodeQL: precision, security severity và đường dữ liệu

### 11.1. Một số loại metadata CodeQL

CodeQL có **query metadata**, kết quả theo code locations và có thể xuất **SARIF**. Tùy query/version, metadata có thể mô tả **precision** (mức tin cậy của query), **severity**, **security severity** và **CWE**. Các tên/nhãn hiển thị trên nền tảng nhận SARIF có thể biến đổi.

| Trường/khái niệm | Ý nghĩa | Tránh nhầm |
| --- | --- | --- |
| **Query ID** | Định danh loại phân tích | Không phải finding ID duy nhất của mọi file |
| **Precision** | Đánh giá độ chính xác dự kiến của query | Không tự là độ chắc chắn của từng alert cụ thể |
| **Security severity** | Metadata đánh giá mức độ vấn đề của query theo cơ chế công cụ | Không tự là CVSS của ứng dụng |
| **Code location** | Dòng/biểu thức liên quan | Không chứng minh code reachable trong build đang triển khai |
| **Path explanation** | Luồng source→sink theo mô hình | Có thể thiếu sanitizer/wrapper, storage boundary |
| **SARIF result level** | Mức thông báo như error/warning/note | Không tự bằng priority ticket hoặc verified status |

Một số query có mức precision **high hoặc very-high**, nhưng vẫn cần xem **code path, context, rule assumptions và expected behavior**. Không map **very-high precision → confirmed exploitation**, hay “error level → production outage”.

### 11.2. Ví dụ path trong một finding

~~~text
HTTP request parameter (source)
  -> controller
  -> SearchService.buildQuery
  -> QueryWrapper.execute
  -> Database API (sink)
~~~

Reviewer cần kiểm tra:

- Dữ liệu có tham gia **cú pháp SQL** hay được **bind như giá trị**?
- Wrapper có xây câu SQL bằng nối chuỗi hoặc whitelist identifier?
- Có **branch guard** khiến path không reachable trên input của user?
- Có sanitizer/validator theo ngữ cảnh SQL không?
- Query đang chạy ở **test fixture** hay đường production?
- Có thực sự làm lộ dữ liệu hoặc thay đổi dữ liệu trong phép kiểm tra có quyền không?

Không dùng **precision của query** để bỏ qua triage, cũng không dùng việc một trace dài để tự suy severity cao.

### 11.3. SARIF: định dạng trao đổi, không phải bằng chứng hoàn tất

Một tập kết quả SARIF có thể chứa **tool driver, rules, results, locations, message, level, fingerprints và properties**. Khi nhập SARIF vào dashboard, có thể cần mapping sang schema nội bộ.

Ví dụ đoạn **JSON khái niệm rút gọn**, không phải file SARIF hợp lệ hoàn chỉnh:

~~~json
{
  "tool": "CodeQL",
  "ruleId": "java/example-security-query",
  "level": "warning",
  "location": "src/main/java/lab/Service.java:87",
  "precision": "high",
  "securitySeverity": "not-assessed-here",
  "verificationStatus": "NEEDS_VERIFICATION",
  "businessPriority": "UNASSESSED"
}
~~~

Trường **verificationStatus** và **businessPriority** trong ví dụ là **trường do hệ thống triage nội bộ bổ sung**, không phải nghĩa bắt buộc của mọi SARIF/result từ CodeQL. Không tuyên bố import SARIF tự động xác minh finding.

## 12. Đọc finding OWASP ZAP: Risk và Confidence là hai nhãn riêng

### 12.1. Risk trong ZAP

OWASP ZAP thường hiển thị **Risk** của alert theo các mức như **High, Medium, Low, Informational**. Đây là mức rủi ro **do rule/plugin gán**, không tự mô tả mức tác động nghiệp vụ của đúng ứng dụng/tenant đang thử.

ZAP còn có thể hiển thị **Confidence** theo các mức như **Low, Medium, High, Confirmed** và trạng thái false positive theo khả năng/cấu hình. **Đặc biệt:** nhãn **Confirmed trong confidence của ZAP** là **nhãn theo cách công cụ/alert biểu diễn**, **không mặc nhiên tương đương trạng thái CONFIRMED do quy trình xác minh của tổ chức xác nhận**.

### 12.2. Ví dụ hai alert khác nhau

| Alert giả định | Risk ZAP | Confidence ZAP | Verification của team | Nhận xét |
| --- | --- | --- | --- | --- |
| Có cookie test thiếu Secure | Medium | High | In verification | Header được quan sát rõ; cần xét cookie có là session nhạy cảm và policy không |
| Possible SQL injection qua response lỗi | High | Low | Needs verification | Impact nghiêm trọng nếu đúng, nhưng response lỗi có thể do nguyên nhân khác |
| Open redirect sau login vào receiver lab | Medium | High | Confirmed | Có đối chứng, role đúng và đích trái policy |
| Reflected marker trong HTML text đã encode | Medium | Medium | False positive theo đường đã xác minh | Marker xuất hiện không đồng nghĩa script chạy |

Mức risk và confidence minh họa theo tình huống; **không phải kết quả ZAP chạy thật**. Không suy rằng mọi ZAP plugin đều phân loại giống hệt ví dụ này.

### 12.3. Những trường cần đọc

Một ZAP alert thường có thể cung cấp:

- **Alert/plugin ID**, tên cảnh báo và mô tả.
- **Risk**, **Confidence**.
- **URL, method, parameter, attack/evidence**, khi rule có.
- Request và response hoặc message ID liên quan.
- **Reference, CWE, WASC hoặc solution**, nếu plugin cung cấp.
- Site/context, user/role, session và thời điểm quét ở hệ thống bao ngoài.

Các nhãn **attack/evidence** cần được hiểu theo **rule**. Chúng có thể chỉ là chuỗi thử hoặc phần response được khớp heuristic, không nhất thiết chứng minh đã xảy ra khai thác.

### 12.4. Không nhầm passive scan và active scan

| Loại | Điều làm | Giới hạn |
| --- | --- | --- |
| **Passive scan** | Phân tích traffic đã quan sát | Không thể biết mọi input xấu được xử lý thế nào nếu chưa gửi |
| **Active scan** | Gửi các request thử theo rule đã bật | Có thể gây side effect, yêu cầu auth/fixture/authorization |
| **Manual/browser verification** | Xem điều kiện và hành vi thực qua browser/API client | Chỉ có giá trị cho scope/role/build đã kiểm tra |

ZAP có thể báo không có alert vì **chưa crawl endpoint, token test hết hạn, MFA chưa đạt, CSP chặn phép thử, hoặc script không chạy**. Đó là vấn đề **coverage/scan health**, không thể gọi “ứng dụng không có lỗ hổng”.

## 13. Cách đối chiếu ba công cụ mà không đếm trùng

### 13.1. Công cụ thấy những loại bằng chứng khác nhau

| Khía cạnh | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Dữ liệu chính | Source files và rule patterns/taint | Database code analysis/query dataflow | HTTP traffic, endpoint đang chạy, browser integration tùy cấu hình |
| Khả năng tìm | Pattern, source-to-sink theo rule | Path, model thư viện, query semantic | Hành vi HTTP/ứng dụng thực tế trong điều kiện scan |
| Severity ban đầu | Rule/product metadata | Query/result/security severity | Risk của alert plugin |
| Confidence ban đầu | Phụ thuộc rule/product; không luôn có | Query precision là metadata về kỳ vọng độ chính xác | Confidence của alert |
| Verification của tổ chức | Phải bổ sung | Phải bổ sung | Phải bổ sung |
| Điểm mù | Custom wrappers, build/env, state runtime | Dynamic behavior, thư viện không model, runtime config | Auth/session, unreachable branches, routes chưa khám phá |

### 13.2. Hai alert có thể là một root cause

Ví dụ:

~~~text
Semgrep:
  SearchController → buildQuery(String) có nối input.

CodeQL:
  source: request q → sink: Statement.executeQuery.

ZAP:
  Lỗi cú pháp query xuất hiện khi q chứa dữ liệu lab bất thường.
~~~

Ba alert **có thể** liên quan cùng một root cause, nhưng cũng có thể khác:

- SAST thấy một path khác với route mà ZAP đã gọi.
- CodeQL báo taint path qua query service còn ZAP chỉ nhận **500 do lỗi input validation** khác.
- ZAP ở build staging cũ, SAST ở main branch mới.
- Một endpoint có nhiều sink và nhiều lỗi độc lập.

Để **deduplicate**, phải đối chiếu **service/build, root cause, source, sink, endpoint, patch owner và evidence**; không gộp chỉ vì CWE giống hoặc rule name có từ “SQL”.

### 13.3. Giữ dấu vết từng công cụ khi gộp

~~~text
Canonical issue: SEC-LAB-102
Root cause: untrusted input concatenated into SQL structure
Affected build: lab-commit-abc123

Linked observations:
  Semgrep: rule/example-sqli -> file A:42
  CodeQL: java/example-query -> path A:42 -> B:88
  ZAP: alert/plugin-id -> /lab/search?q=...

Verification:
  Pending safe comparison with test database fixture

Severity assessment:
  Provisional High, review after evidence
~~~

Không xóa các alert gốc khỏi hồ sơ khi gộp. Cần giữ **ngày phát hiện, phiên bản công cụ, rule ID và scan coverage** để truy nguyên khi một rule thay đổi hoặc patch chỉ sửa một phần.

## 14. Tình huống A — SQL injection: nghiêm trọng cao, tin cậy chưa đủ

### 14.1. Đề bài

Ứng dụng **search-api-lab** có endpoint **GET /lab/search?q=...** và dữ liệu tìm kiếm tổng hợp. Một rule SAST cảnh báo query bị ghép chuỗi, một phép DAST trả lỗi HTTP 500 khi nhận input có ký tự không bình thường.

~~~text
Tool: Static scanner + DAST
Category: Potential SQL injection
Tool severity: High
Tool confidence: Medium
Verification: NEEDS_VERIFICATION
Environment: isolated lab only
~~~

**Không kết luận “SQL injection đã được xác nhận” chỉ vì HTTP 500**. Lỗi có thể phát sinh ở validation, parser, logging, database constraint hoặc một dependency khác, và SAST có thể nhận nhầm custom query builder.

### 14.2. Đọc code và định nghĩa giả thuyết

Ví dụ Java cần review:

~~~java
String sql = "SELECT id FROM docs WHERE category = '" + category + "'";
try (Statement statement = connection.createStatement()) {
    return statement.executeQuery(sql);
}
~~~

Chuỗi **category** từ request đi vào cấu trúc SQL qua nối chuỗi. Đây là chống mẫu rõ ràng, nhưng để đánh giá finding của một API thực phải xác định:

- Phương thức có **reachable** trong build và role đang kiểm thử không?
- **category** có bị giới hạn thành enum/hằng được server kiểm soát trước đó không?
- Database và quyền truy cập của account ứng dụng có hạn chế impact không?
- Có path khác dùng prepared statement an toàn không?
- Endpoint có thuộc phạm vi thử không?

Khuyến nghị sửa nguồn gốc:

~~~java
String sql = "SELECT id FROM docs WHERE category = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, category);
    return statement.executeQuery();
}
~~~

Ví dụ cho **giá trị** SQL. Nếu đầu vào điều khiển **tên cột, bảng hoặc hướng sắp xếp**, không thể thay chúng bằng placeholder kiểu giá trị ở mọi driver; cần **mapping sang tập identifier đã định nghĩa**.

### 14.3. Quy trình xác minh không gây tác động

1. Xác minh endpoint tồn tại và **truy vấn test fixture** cho kết quả đúng.
2. Tách trường hợp input hợp lệ, không hợp lệ theo schema, và tín hiệu mà scanner báo.
3. Quan sát **mã HTTP, response body đã redact, log/query instrumentation trong lab**; không dò bảng/dữ liệu người khác.
4. Kiểm tra **PreparedStatement/binding** hoặc đường nối chuỗi thực tế.
5. Nếu cần chứng minh hành vi SQL thay đổi, chỉ dùng **database fixture do nhóm sở hữu** với test được owner duyệt và giới hạn tác động.
6. Sau sửa, chạy **positive function regression** và **negative validation tests**; không chỉ xem alert biến mất.

### 14.4. Hai kết luận khác nhau

**Trường hợp 1: có lỗi** — giá trị query đến cấu trúc SQL không được ràng buộc, endpoint reachable và test fixture chứng minh hành vi truy vấn trái chính sách. Có thể ghi:

~~~text
Severity: High (sau đánh giá impact lab/prod exposure)
Confidence of original alert: Medium
Verification: CONFIRMED
Remediation: OPEN
Evidence: code path + controlled lab reproduction
~~~

**Trường hợp 2: báo sai** — service thực dùng placeholder, giá trị biến chỉ là bind parameter; HTTP 500 đến từ validation không liên quan. Có thể ghi:

~~~text
Original tool severity: High
Original tool confidence: Medium
Verification: FALSE_POSITIVE
Disposition reason: value bound as data; unrelated validation exception
Evidence: prepared statement implementation + safe negative test
~~~

Đừng đổi severity thành Low để che việc **kết luận là FP**. Giữ nhãn công cụ nguyên bản trong lịch sử, còn **đánh giá rủi ro áp dụng** và disposition được lưu riêng.

## 15. Tình huống B — XSS: có marker nhưng chưa chắc có thực thi

### 15.1. Kịch bản

Một DAST rule thấy chuỗi do client gửi xuất hiện trong response HTML của ứng dụng **comments-lab** và báo **XSS potential, risk Medium, confidence Medium**.

Các quan sát có thể khác nhau:

| Quan sát | Có thể khẳng định | Chưa đủ để khẳng định |
| --- | --- | --- |
| Marker xuất hiện trong response | Dữ liệu được phản xạ/trả lại | Browser đã thực thi script |
| Marker được lưu rồi đọc ở trang moderator | Dữ liệu có đường lưu và render | Stored XSS đã được xác nhận |
| Marker hiển thị như text đã escape | Renderer hiện tại dùng text/encoding | Tất cả giao diện đều an toàn |
| JavaScript gán data vào innerHTML | Có sink cần review | Dữ liệu có thể đi tới sink không được sanitize |
| Browser lab có tín hiệu JS vô hại từ fixture đã duyệt | Có bằng chứng thực thi theo điều kiện thử | Tài khoản thật đã bị xâm phạm |

### 15.2. Tại sao confidence và verification tách nhau?

Một rule có thể có **confidence thấp** vì chỉ tìm reflected marker. Khi người kiểm thử mở browser lab, có thể thấy:

~~~javascript
// Dữ liệu comment được hiển thị thành text.
target.textContent = comment.body;
~~~

Với đường render được quan sát và test, giả thuyết **XSS execution** có thể bị bác bỏ dù marker xuất hiện. Nếu một trang admin khác dùng **innerHTML** mà thiếu sanitizer đúng, cần kiểm tra đường riêng; kết luận FP ở trang user **không bao trùm mọi sink**.

### 15.3. Cleanup là điều kiện an toàn độc lập

Với stored XSS, test record có thể tồn tại ở **database, search index, queue, notification và cache**. Một finding được xác minh bằng browser lab nhưng chưa dọn fixture không phải một **run hoàn tất an toàn**.

**Ví dụ ba trường độc lập:**

~~~text
Finding severity: High
Verification: CONFIRMED
Remediation: OPEN
Test-run cleanup: CLEANUP_PARTIAL (search index còn marker)
~~~

Không dùng trạng thái **CONFIRMED** để tự cho phép đóng job cleanup; đó là hai quy trình khác nhau. Nếu marker còn hiển thị hoặc có nguy cơ tác động, cô lập bề mặt và báo owner ngay.

## 16. Tình huống C — BOLA: response 200 chưa chắc là vượt quyền

### 16.1. Dữ liệu test

~~~text
User A: lab-user-a, tenant-a
User B: lab-user-b, tenant-a
Object A1: tài nguyên tổng hợp thuộc user A
Token A/B: được cấp bởi test issuer, còn hạn, cùng quyền đọc chung
Endpoint: GET /lab/resources/{id}
~~~

Mục tiêu: xác minh API có áp **object-level authorization**, không chỉ **authentication/scope**.

### 16.2. So ba trường hợp

| Ca | Request | Quan sát | Trạng thái hợp lý |
| --- | --- | --- | --- |
| P1 | User A đọc A1 | 200, có dữ liệu A1 | Positive control |
| N1 | User B đọc A1 | 200 nhưng body chứa lỗi và không có A1 | Chưa có bằng chứng BOLA; xem contract |
| N2 | User B đọc A1 | 200, có trường riêng của A1, trái policy | Có cơ sở **CONFIRMED** sau xác minh actor/fixture |

Nếu token B đã hết hạn và request trả 401, **không kết luận endpoint bảo vệ tốt quyền sở hữu**. Đó chỉ là thất bại xác thực; object authorization chưa được thực thi theo ca test. Nếu user B được chia sẻ hợp lệ object A1, 200 có thể là đúng policy.

### 16.3. Đánh giá severity

Một BOLA được xác nhận cho phép đọc **metadata công khai** có tác động khác với việc đọc **dữ liệu định danh/nhạy cảm của nhiều tenant**, hoặc thực hiện **ghi/xóa**. Không gán cùng severity cho mọi lỗi chỉ vì chúng chung nhãn BOLA.

Những câu hỏi phải trả lời:

1. User nào đã truy cập được dữ liệu/hành động?
2. Dữ liệu/tài nguyên thuộc về ai theo policy?
3. Có khả năng khai thác qua endpoint công khai hay yêu cầu scope nội bộ?
4. Đã đo tác động là **read, update, delete hay hành động bất đồng bộ**?
5. Có rủi ro xuyên tenant không, và dữ liệu test có phản ánh policy?
6. Đã loại trừ **nhầm session**, **cơ chế chia sẻ hợp lệ**, **cache** hoặc **fixture sai** chưa?

Một ca thành công trên lab chứng minh thuộc tính bảo mật ở **điều kiện đã kiểm**; ước lượng impact production phải dựa vào kiến trúc/owner, không dùng dữ liệu thật để “chứng minh thiệt hại”.

## 17. Tình huống D — TLS: mức tin cậy khác nhau theo client

Một phép kiểm tra báo **certificate verify failed** khi curl kết nối tới app lab. Nhưng browser qua proxy ZAP lại hiện biểu tượng kết nối an toàn.

**Không thể kết luận ngay** đây là lỗi cert nghiêm trọng hoặc kết quả curl là FP:

- Browser đi qua ZAP có thể đang xác minh **chứng thư của proxy**, không phải origin certificate.
- curl có thể dùng **trust store khác** và thiếu CA nội bộ đã được duyệt.
- SNI, hostname, IPv4/IPv6 và edge thực có thể khác.
- Origin có thể gửi thiếu intermediate hoặc sai SAN.

### 17.1. Quy trình xác minh

1. Xác nhận **host/SNI/port** được giao và client kết nối **trực tiếp** khi cần xác minh origin.
2. Ghi **tool version, trust store, IP, TLS version và thời điểm**.
3. Xem SAN, issuer, chain, validity và hostname verification bằng công cụ phù hợp.
4. Kiểm tra browser có TLS interception không.
5. Nếu chỉ runner thiếu CA đã được phê duyệt, có thể phân loại **TEST_SETUP_FAIL**.
6. Nếu server thật gửi wrong SAN/chain cho client được hỗ trợ, có thể phân loại **CONFIRMED configuration defect**.
7. Không dùng **curl -k** hoặc **verify=False** để đạt kết quả xanh; chúng bỏ kiểm tra cần đánh giá.

### 17.2. Severity vẫn cần asset context

Một certificate staging lab hết hạn có thể ảnh hưởng availability của test pipeline nhưng không đồng nghĩa đã xâm phạm dữ liệu production. Một client production tắt **hostname verification** cho outbound HTTPS có thể có tác động nghiêm trọng hơn tùy kết nối, credential và môi trường. Phải đánh giá **đúng đường kết nối và trust boundary**.

## 18. Tình huống E — Alert “Critical” nhưng trong mã không chạy

Giả sử Semgrep báo một hàm dùng **trust-all TLS** trong thư mục fixture kiểm thử. Tool severity là **Critical/High theo policy rule**, confidence cao vì gọi API đúng pattern. Team có bằng chứng:

- File chỉ được đóng gói trong **test build**, không nằm trong artifact triển khai.
- Runtime path production dùng **trust store và hostname verification đúng**, được kiểm tra bằng integration test.
- Không có feature flag hoặc dependency nào đưa fixture vào production build.

Trong trường hợp ấy, triage có thể kết luận **FP cho giả thuyết ảnh hưởng production** hoặc **out of production scope**, tùy policy. Nhưng nếu utility ấy được dùng bởi cả test và main source, cần đánh giá **reachability**, không dựa vào tên thư mục.

Không tự sửa finding từ High xuống Low chỉ vì “đội dev nói không dùng”. Cần **bằng chứng build, source set/dependency, deployment manifest hoặc runtime test**, và cơ chế đánh giá lại khi code di chuyển.

## 19. Ưu tiên hành động: kết hợp severity, confidence và status đúng cách

### 19.1. Ma trận quyết định minh họa

| Severity tiềm năng | Confidence hiện tại | Verification | Hành động gợi ý |
| --- | --- | --- | --- |
| Critical/High | High | Confirmed | Ưu tiên khắc phục/giảm thiểu theo SLA và policy |
| Critical/High | Low | Needs verification | **Ưu tiên xác minh nhanh**, không tuyên bố đã có exploit |
| Critical/High | High | False positive đã review | Không bắt sửa lỗi không tồn tại; giữ evidence/suppression có hạn |
| Medium | High | Confirmed | Sửa theo mức ảnh hưởng thực, cân nhắc bề mặt phơi lộ |
| Low | High | Confirmed | Ghi nhận và lên kế hoạch theo policy |
| High | Không có | Scan failure | Khắc phục scanner/auth/coverage; chưa được coi pass |
| Bất kỳ | Bất kỳ | Accepted risk (sau confirmed) | Theo dõi owner, điều kiện và hạn chấp nhận |
| Bất kỳ | Bất kỳ | Duplicate | Link về issue chính; không làm mất evidence |

**High severity + Low confidence** không có nghĩa “Low risk”. Nó có nghĩa **giả thuyết có hậu quả đáng quan tâm nhưng chưa chắc đúng**. Chính sách có thể yêu cầu **triage khẩn** và tạm chặn release cho một số loại finding mới ở bề mặt nhạy cảm, nhưng phải ghi rõ đó là **policy đối với alert chưa xác minh**, không gọi confirmed.

### 19.2. Công thức đơn giản chỉ để thảo luận, không phải phương pháp chuẩn

Có thể hình dung:

~~~text
Security risk decision = f(
  validated impact,
  exposure and preconditions,
  asset/data criticality,
  existing effective controls,
  threat context and policy
)

Evidence confidence = g(
  rule/analysis assumptions,
  observation quality,
  controlled comparisons,
  environment and coverage
)

Verification = workflow state + evidence + owner + timestamp
~~~

Không dùng **confidence của scanner** như xác suất khai thác trong công thức rủi ro định lượng nếu công cụ không định nghĩa nó là một xác suất được hiệu chuẩn. Những nhãn Low/Medium/High thường là **phân loại định tính**, không phải tỷ lệ thống kê.

### 19.3. Mức ưu tiên cần tách quyết định ngắn hạn và dài hạn

- **Ngắn hạn:** cần bổ sung evidence, cô lập route, sửa cấu hình thử hay chặn release?
- **Trung hạn:** sửa root cause, bổ sung regression test và kiểm soát bù.
- **Dài hạn:** cải thiện rule set, source/sink models, coverage, quy trình triage và SLA.

Một alert **false positive lặp lại** có thể không tạo lỗ hổng trong ứng dụng nhưng vẫn làm tăng **chi phí triage và giảm tín hiệu của công cụ**. Việc tuning rule có giá trị, song không nên dùng suppression diện rộng che các trường hợp khác chưa kiểm.

## 20. False positive, false negative, scan failure và coverage gap

### 20.1. Bốn vấn đề khác bản chất

| Tình huống | Diễn giải | Bằng chứng |
| --- | --- | --- |
| **False positive (FP)** | Công cụ báo issue nhưng giả thuyết sai trên trường hợp đã kiểm | Guard, encoding, permission check hoặc test bác bỏ issue |
| **False negative (FN)** | Có lỗi thật nhưng scanner không phát hiện | Test/manual verification hoặc source evidence chứng minh lỗi bị bỏ sót |
| **Scan failure** | Công cụ không chạy/không phân tích đúng | Exit code lỗi, CodeQL database thiếu, ZAP authentication failed |
| **Coverage gap** | Một nhánh/role/route chưa được kiểm tra đủ | Inventory so với tested operations/paths, skipped files |

**Không có alert** chỉ là **zero reported findings for the executed analysis**, không chứng minh **zero vulnerabilities**. Muốn phát hiện false negative cần có **kiểm chứng độc lập** hoặc test case cho hành vi bị scanner bỏ sót; không thể tính FN chỉ từ dashboard không có alert.

### 20.2. Nhìn false positive trong đúng bối cảnh

Một rule report XSS vì thấy **innerHTML**, nhưng code dùng dữ liệu từ **hằng được server kiểm soát** thì có thể FP cho dữ liệu user. Ngược lại, chỉ vì hiện tại UI không có input cho field đó không có nghĩa source mãi đáng tin: import, webhook, migration hoặc admin API có thể đưa nội dung vào.

Khi đóng FP, nên ghi:

1. **Finding ID/fingerprint** và query/rule version.
2. **Nguyên nhân cụ thể** vì sao giả thuyết sai.
3. **Build/route/source/sink** đã kiểm tra.
4. **Bằng chứng** code path/test case.
5. **Reviewer và ngày**.
6. **Điều kiện phải mở lại**: code đổi, role mới, endpoint mới, rule nâng cấp.

### 20.3. Những false negative khó nhìn

- **SAST:** build trượt, parser không hỗ trợ file, framework custom thiếu source/sink model, code reflection/dynamic dispatch.
- **DAST:** login/MFA thất bại, account thiếu role, session expire, API không import, crawler bỏ path, business workflow chưa đủ bước.
- **Cả hai:** môi trường không giống production, feature flags khác, dependencies bị mock quá mức, thiếu dữ liệu hoặc tenant đối chứng.

**Một report tốt có mục “not tested/limitations”**, thay vì biến “không thấy alert” thành lời cam kết an toàn.

## 21. Chất lượng scan: điều kiện tiên quyết khi dùng finding để quyết định

### 21.1. Preflight cho Semgrep/CodeQL

Kiểm tra:

- **Repository commit, branch, ruleset/query pack và tool version**.
- Tổng số **files/modules** được kỳ vọng và số file thực sự scan.
- **Skipped paths, ignore patterns, language parsers** và lỗi parse.
- Với CodeQL: **database extraction/build coverage** và các project/module chưa phân tích.
- Lỗi runtime của tool, ruleset bị disable hoặc query không load.
- Scan có được quyền xem đúng code nhưng không đọc secret tùy ý không?
- Đường dataflow source/sink có **model version** phù hợp thư viện hiện tại không?

**Exit code 0 không nhất thiết đồng nghĩa 100% code coverage.** Một lệnh có thể chạy thành công nhưng scan nhầm thư mục hoặc bỏ các module quan trọng; cần đối chiếu target inventory.

### 21.2. Preflight cho ZAP

Kiểm tra:

- Target, Context, Users, scope và **đích external bị chặn**.
- **Authentication indicator**, role/tenant đã xác minh (không chỉ nhìn 200).
- Import API specification có đủ operations không; router GraphQL/WebSocket/gRPC được hỗ trợ đến đâu?
- Token test còn hạn và có scope để chạy endpoint.
- Scanner có bỏ qua **POST/DELETE/payment/email** theo kế hoạch tác động không?
- **HTTP request count, response categories, redirects, scan rule statuses, errors/timeouts**.
- Test fixture/cleanup có kế hoạch và đã thực thi không?

Nếu ZAP gửi 500 request nhưng tất cả nhận **401 Unauthorized**, scan **không kiểm thử được các endpoint protected** theo mục tiêu; số requests không chứng minh coverage.

### 21.3. Ma trận quan sát và kết luận đúng

| Trạng thái scan | Số alert | Kết luận cho báo cáo |
| --- | --- | --- |
| Scan chạy đúng phạm vi, có assertions và coverage theo policy | 0 | Không phát hiện vấn đề trong phạm vi đã kiểm, **không kết luận tuyệt đối an toàn** |
| Scan chạy đúng, có alert mới | 5 | Có 5 dấu hiệu cần triage, không tự là 5 lỗ hổng |
| Scanner không chạy vì auth lỗi | 0 | **SCAN_FAILURE** hoặc **AUTH_SETUP_FAIL** |
| Scanner chỉ quét 20/100 endpoints | 0 | **PARTIAL_COVERAGE** với 80 endpoint chưa test |
| Scanner có finding đã xác nhận nhưng cleanup thất bại | 1 | **SECURITY_FAIL + CLEANUP_FAIL** theo policy |
| Finding bị suppress không có owner/expiry | 0 trong dashboard | **Reporting governance gap**, không xác nhận đã sạch |

## 22. Đo hiệu quả triage mà không tạo KPI sai

### 22.1. Các chỉ số hữu ích

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **New findings** | Số alert mới theo fingerprint trong kỳ | Có thể tăng do rule/coverage cải thiện |
| **Confirmed findings** | Số issue được xác minh có thật | Bị ảnh hưởng bởi lượng triage đã hoàn thành |
| **TP rate trong tập đã triage** | Tỷ lệ confirmed trên tập có disposition đủ bằng chứng | Không suy thành hiệu năng của mọi finding chưa triage |
| **FP rate trong tập đã triage** | Tỷ lệ bị bác bỏ trên tập đã xem | Cần thống nhất cách xử lý duplicate/irreproducible |
| **Time to first triage** | Thời gian từ alert tới người xác minh | Khác **time to fix** |
| **Time to verified fix** | Thời gian đến regression trên bản sửa | Không tính “PR merged” là fix đã deploy |
| **Coverage** | Tỷ lệ target/route/role/transition đã test | Mẫu số phải có inventory rõ |
| **Scan health** | Tool, auth, build, parser, job thành công | Không gộp với “zero vulnerabilities” |
| **Suppression hygiene** | Suppressions có owner/justification/expiry | Không đánh giá bằng số ít nhất |
| **Reopen rate** | Finding mở lại do regression hoặc triage chưa đúng | Phải xác định nguyên nhân mở lại |

### 22.2. Tính toán minh họa

Giả sử một tập alert trong lab được phân loại:

~~~text
Total new alerts: 40
Confirmed: 10
False positive: 12
Duplicate: 5
Needs verification: 8
Blocked/untested: 5
~~~

Chỉ có **22 alert** có disposition confirmed hoặc FP theo định nghĩa đơn giản ở đây. **TP rate trong tập 22 đã kết luận = 10/22**, **FP rate = 12/22**. Không dùng **10/40** làm “độ chính xác của scanner” nếu 18 alert còn lại chưa được kết luận theo cùng tiêu chí. Nếu duplicate được gộp, cần báo cả **raw alerts** và **canonical issues**.

Những con số là **ví dụ để học cách tính**, không phải dữ liệu của module/repository. Tỷ lệ phụ thuộc việc chọn tập, quy trình triage, phiên bản rule, ứng dụng và định nghĩa TP/FP.

## 23. Biểu mẫu triage: ghi ba trục thành ba trường độc lập

Một hệ thống quản lý finding nên giữ **đánh giá nguyên bản từ công cụ** cùng **đánh giá của tổ chức**. Điều này tránh việc analyst thay đổi metadata scan để tạo cảm giác finding đã được xử lý.

### 23.1. Mẫu hồ sơ

~~~yaml
# Mẫu dữ liệu nội bộ minh họa, KHÔNG phải schema Semgrep/CodeQL/ZAP.
finding:
  id: SEC-LAB-104
  service: search-api-lab
  build: lab-commit-abc123
  environment: isolated-staging
  tool_observation:
    tool: CodeQL
    tool_version: recorded-by-pipeline
    query_or_rule_id: java/example-security-query
    original_severity: High
    original_confidence_or_precision: High
    source_location: SearchController.java:42
    sink_location: SearchRepository.java:88
  assessment:
    technical_severity: High
    business_priority: Needs-owner-assessment
    confidence_assessment: Medium
    verification_status: NEEDS_VERIFICATION
    hypothesis: Input may alter SQL syntax
    evidence:
      - source-to-sink trace from scanner
    limitations:
      - custom query wrapper not reviewed
      - runtime fixture not yet tested
  ownership:
    triage_owner: appsec-lab
    engineering_owner: search-team
    review_due: defined-by-internal-sla
  remediation:
    state: NOT_STARTED
    risk_acceptance: NONE
~~~

Các trường **original_severity** và **original_confidence_or_precision** là metadata ghi theo công cụ/nguồn; nếu công cụ không cung cấp, dùng **NOT_PROVIDED** thay vì tự bịa giá trị. Trường **confidence_assessment** của người phân tích có thể khác rating của tool nhưng phải **giải thích cơ sở**. Severity/priority theo đánh giá nội bộ phải có owner và thời điểm.

### 23.2. Mẫu lời mô tả finding có ích cho người sửa

~~~text
Finding: [loại lỗi / mã issue]
Environment/build: [service, commit, tenant lab]

What the scanner observed:
  [rule ID, source/sink hoặc request/response, severity/confidence gốc]

What security property is at risk:
  [quyền, tính bí mật, toàn vẹn hoặc sẵn sàng]

What was verified:
  [positive control, negative test, expected vs observed]

What is not yet verified:
  [build, role, edge, protocol, business impact hoặc side effects]

Severity assessment:
  [mức, tiêu chí, giả định, người đánh giá]

Confidence assessment:
  [mức và nguồn bằng chứng]

Verification status:
  [CONFIRMED / FP / NEEDS_VERIFICATION / BLOCKED ...]

Decision and next action:
  [fix, test bổ sung, suppress có điều kiện, accepted risk, owner, due date]

Evidence handling:
  [đường dẫn nội bộ đã redact, quyền truy cập, retention, cleanup]
~~~

Một finding **NEEDS_VERIFICATION** vẫn có thể mang severity **provisional High** để yêu cầu ưu tiên xem xét. Đánh dấu **provisional** giúp người đọc không nhầm đánh giá giả định với impact đã chứng minh.

### 23.3. Tối thiểu phải giữ metadata của phép quét

| Metadata | Lý do |
| --- | --- |
| Rule/query/plugin ID và version | Rule có thể thay đổi cách nhận diện |
| Tool version/flags | Kết quả phụ thuộc engine và cấu hình |
| Repo commit hoặc image digest | Đối chiếu chính xác bản code |
| App deploy/build/feature flag | Bảo đảm DAST và SAST đang nói cùng path |
| URL/endpoint/role/tenant | Tránh xác minh sai danh tính |
| Evidence đã redact | Có thể tái hiện mà không lộ secret |
| Target inventory và exclusions | Đánh giá đúng coverage |
| Timestamp/timezone | So token expiry, rollout và asset state |
| Review owner và lịch sử status | Truy trách nhiệm và tránh đóng sai |

## 24. Thiết kế CI/CD gate dựa trên severity, confidence, verification và scan health

### 24.1. Đừng chỉ viết “fail nếu có High”

Nếu pipeline fail dựa duy nhất vào nhãn High của mọi rule, nhiều **false positives mới** có thể chặn PR mà không có bước triage. Nếu pipeline chỉ fail khi finding đã confirmed, các **alert Critical chưa ai xem** có thể được bỏ qua vô thời hạn. Cần một chính sách đủ tinh tế:

- **Scan health là gate bắt buộc**: tool không chạy, database lỗi, auth sai, coverage dưới ngưỡng bắt buộc → không PASS.
- **Confirmed issue vượt ngưỡng policy**: chặn release hoặc yêu cầu mitigation/risk decision được phê duyệt.
- **New high-impact unverified alert**: cần review trong SLA ngắn; tùy asset có thể **provisional hold** thay vì gọi confirmed.
- **False positive**: chỉ miễn gate với evidence, owner và scope/suppression được quản lý.
- **Risk acceptance**: có chủ sở hữu, thời hạn, scope và điều kiện quay lại review.
- **Fix**: không đóng chỉ vì PR merge; cần test trên build đã triển khai và regression.

### 24.2. Một ví dụ quy trình

~~~mermaid
flowchart TD
    A["PR / scheduled SAST-DAST"] --> B["Preflight: scope, identity, build, rules"]
    B --> C{"Tool và coverage đạt?"}
    C -->|Không| D["SCAN_FAILURE / PARTIAL: không pass"]
    C -->|Có| E["Nhập finding, fingerprint, tool metadata"]
    E --> F["Đối chiếu baseline/suppression hợp lệ"]
    F --> G["Phân loại new vs existing, triage cần thiết"]
    G --> H{"Confirmed vượt gate threshold?"}
    H -->|Có| I["SECURITY_FAIL hoặc approved mitigation"]
    H -->|Không| J{"High/Critical mới chưa xác minh?"}
    J -->|Có| K["NEEDS_TRIAGE / policy hold"]
    J -->|Không| L["PASS theo phạm vi đã kiểm"]
    I --> M["Remediation / risk owner / expiry"]
    K --> M
~~~

### 24.3. Sơ đồ chính sách YAML để thảo luận

~~~yaml
# Chỉ mô tả trách nhiệm; không phải file GitHub Actions/ZAP thực thi.
finding_gate:
  preflight:
    require_scanner_exit_success: true
    require_valid_target_and_build: true
    require_authentication_and_role_checks_for_dast: true
    require_coverage_report: true
  observations:
    store_original_severity: true
    store_original_confidence_or_precision: true
    store_tool_and_rule_versions: true
    store_redacted_evidence: true
  triage:
    require_verification_status_for_new_critical_alerts: true
    allow_needs_verification_with_owner_and_due_date: true
    false_positive_requires_rationale_and_reviewer: true
    risk_acceptance_requires_approval_scope_expiry: true
  decision:
    fail_on_confirmed_unaccepted_policy_violation: true
    hold_on_high_impact_unreviewed_alert_when_policy_requires: true
    fail_on_scan_failure_or_required_coverage_gap: true
    report_existing_accepted_risk_separately: true
  post_checks:
    verify_fixed_findings_on_deployed_build: true
    ensure_dast_test_data_cleanup: true
~~~

**Không có gì trong YAML giả định tự thực thi một gate.** Hệ thống CI thật phải có script/tool tích hợp issue tracker, rule/version inventory, policy engine, người có quyền duyệt, secret store và cơ chế phân quyền artifact. Nếu CI không thể truy xuất **verification status** đáng tin cậy, không được tự coi trường bị thiếu bằng **CONFIRMED** hoặc **FALSE_POSITIVE**.

### 24.4. Quy tắc quyết định minh họa

| Tình huống trong một PR | Hành động minh họa | Lý do |
| --- | --- | --- |
| CodeQL lỗi database, không tạo kết quả | **SCAN_FAILURE** | Không có đánh giá hợp lệ |
| ZAP mất login, mọi API protected trả 401 | **AUTH_SETUP_FAIL/PARTIAL** | Business paths chưa được test |
| Semgrep High mới chưa triage ở internet-facing auth code | **Provisional hold/urgent triage** theo policy | Rủi ro tiềm năng cao, chưa confirmed |
| ZAP Medium, confirmed cross-tenant access, asset critical | **SECURITY_FAIL** sau risk reassessment | Impact nghiệp vụ có thể cao hơn nhãn rule |
| Alert High được xác minh FP với owner/rationale và scope rõ | **Waiver/suppression hợp lệ** theo policy | Không chặn do giả thuyết sai |
| Issue High đã confirmed, có acceptance còn hạn | **Ghi accepted risk**, dùng quyết định owner | Không biến nó thành fixed hoặc FP |
| Issue đã fix trên branch nhưng staging vẫn chưa deploy | **FIX_IN_PROGRESS/FIX_DEPLOYED_PENDING_VERIFY** | Chưa xác minh bản sửa tại runtime |
| DAST stored-XSS test chưa dọn record | **CLEANUP_FAIL/PARTIAL** | Dữ liệu thử có thể còn gây tác động |

Đây là **quyết định ví dụ**, không phải SLA hoặc chính sách chính thức của tổ chức. Mức ngưỡng, hold, waivers và quyền phê duyệt cần được định nghĩa trong chính sách thực.

## 25. Bài thực hành: điều phối một phiên triage SAST/DAST

### 25.1. Bối cảnh

Một nhóm phụ trách **orders-and-support-lab** triển khai:

~~~text
GET  /lab/orders/{id}           - đọc đơn thuộc account test
POST /lab/orders                - tạo đơn giả
POST /lab/comments              - lưu comment vào database giả
GET  /lab/admin/comments        - moderator test xem comment
GET  /lab/continue?page=...    - điều hướng tới route nội bộ
GET  /lab/health/ready          - health endpoint không ghi
~~~

User A/B thuộc các tài khoản thử khác nhau, có tenant và dữ liệu synthetic. ZAP chỉ được phép quét host staging do nhóm sở hữu; **không gửi mail thật hoặc thanh toán thật**. Semgrep/CodeQL chạy trên đúng source commit của ứng dụng. Đích receiver để kiểm chứng redirect do nhóm sở hữu và chỉ được phép truy cập trong lab.

### 25.2. Bộ sáu finding ban đầu

| ID | Dấu hiệu công cụ | Severity ban đầu | Confidence ban đầu | Trạng thái ban đầu |
| --- | --- | --- | --- | --- |
| LAB-01 | ZAP thấy token B có response 200 cho GET order A | High | Medium | New |
| LAB-02 | Semgrep thấy innerHTML ở moderator UI | High | High | New |
| LAB-03 | CodeQL báo request đến SQL query wrapper | High | Medium | New |
| LAB-04 | ZAP thấy Location của /continue với page do client gửi | Medium | High | New |
| LAB-05 | ZAP không có alert trên /lab/admin/comments | Không có finding | Không có | Scan chưa được đánh giá |
| LAB-06 | Static rule phát hiện verify=False ở test helper | High | High | New |

Đây là **dữ liệu giả định để thực hành**, không phải kết quả công cụ chạy trên repository thật.

### 25.3. Giao nhiệm vụ và evidence cần thu

**LAB-01 — Quyền trên object**

1. Kiểm tra positive **A đọc order A** trả dữ liệu thật của fixture.
2. Kiểm tra B **đã login, token còn hạn, cùng scope read**.
3. Gửi B đọc order A trong lab; xem **body và dữ liệu trả về**, không chỉ 200.
4. Đối chiếu policy chia sẻ tài nguyên, tenant và ownership.
5. Ghi **confirmed BOLA**, FP hoặc needs verification theo evidence.

**LAB-02 — Render stored content**

1. Xem dữ liệu đi vào **innerHTML** có tới từ input người dùng không?
2. Có sanitizer đúng ngữ cảnh và đã được kiểm thử chưa?
3. Trang moderator có thực sự chạy trong build đang thử không?
4. Dùng **marker vô hại** để theo dõi dữ liệu; chỉ thử browser execution trong fixture lab được phê duyệt.
5. **Dọn comment và mọi bản sao test** rồi xác minh cleanup.

**LAB-03 — SQL wrapper**

1. Mở **source/sink/path** trong CodeQL.
2. Kiểm tra wrapper dùng parameter binding hay nối input thành SQL syntax.
3. Xác minh branch/role và dữ liệu fixture.
4. Nếu code an toàn, lưu **bằng chứng FP cụ thể**. Nếu không, xác minh tác động trong lab và đề xuất sửa.

**LAB-04 — Redirect**

1. Xem endpoint chấp nhận **page ID** hay một URL tùy ý.
2. Kiểm tra **Location** và browser lab với đích được phép.
3. Nếu ra ngoài chính sách, ghi **confirmed**; không tự gán tổn thất tài khoản.
4. Đề xuất **route mapping/allowlist**, test control và negative.

**LAB-05 — Scan health**

1. Xem ZAP đã đăng nhập **moderator-lab** và đã vào trang admin chưa.
2. Kiểm tra HTTP history, login indicator, response và operations thực thi.
3. Nếu tất cả bị chuyển về login, đánh dấu **AUTH_SETUP_FAIL/PARTIAL**, không gọi “0 vulnerability”.
4. Thiết kế preflight để job lần sau tự nhận diện mất phiên.

**LAB-06 — TLS client helper**

1. Xác định file thuộc **test-only hay production source set**.
2. Kiểm tra build artifact và code path có được deploy không.
3. Xem test client có gọi URL thật hoặc được dùng trong staging runner không.
4. Đề xuất **trust bundle phù hợp** nếu code cần dùng với server nội bộ.
5. Đưa disposition có bằng chứng; không chỉ dựa vào tên file “test”.

### 25.4. Mẫu kết quả học viên phải điền

| ID | Technical severity sau đánh giá | Confidence của evidence | Verification | Bằng chứng/next action | Remediation |
| --- | --- | --- | --- | --- | --- |
| LAB-01 | ? | ? | ? | Positive A, negative B, owner/tenant | ? |
| LAB-02 | ? | ? | ? | Storage, renderer, browser lab, cleanup | ? |
| LAB-03 | ? | ? | ? | Wrapper, binding, code path, fixture | ? |
| LAB-04 | ? | ? | ? | Policy, Location, browser destination | ? |
| LAB-05 | Not assessed | Not applicable | ? | Auth/coverage | ? |
| LAB-06 | ? | ? | ? | Build reachability, client trust policy | ? |

Không có **một bộ đáp án cứng** khi chưa có các bằng chứng mới. Mục tiêu là điền một **kết luận có lý do**, không đoán nhãn từ tên finding. Với LAB-05, bài làm tốt sẽ nêu rõ **scan failure không phải một finding đã được bác bỏ**.

### 25.5. Bài tập cuối buổi

1. Đề xuất một **priority order** cho sáu mục, phân biệt việc **xác minh ngay** và **khắc phục sau xác minh**.
2. Viết một báo cáo **một trang** cho LAB-01 với bốn phần: observed, hypothesis, verified, limitations.
3. Đề xuất **regression tests** cho một finding confirmed và một finding FP để không trở lại lỗi cũ.
4. Xác định một trường hợp cần **risk owner approval** và một trường hợp cần **security reviewer confirmation**.
5. Thiết kế **CI gate** không pass LAB-05 chỉ vì ZAP xuất zero alerts.
6. Nêu cách lưu **tool severity/precision nguyên bản** và **verification status nội bộ** tách biệt trong issue tracker.
7. Xây biểu mẫu **dedup** nếu Semgrep và CodeQL cùng báo LAB-03 trên một root cause.
8. Ghi chi tiết **phạm vi dọn dữ liệu** nếu LAB-02 dùng comment thử được lưu trữ.

### 25.6. Tiêu chí nghiệm thu

| Tiêu chí | Đạt khi |
| --- | --- |
| Phân biệt ba trục | Severity, confidence, verification có định nghĩa và chứng cứ riêng |
| Source/DAST evidence | Code path hoặc HTTP request/response cụ thể, đã redact |
| Tách control/negative | Chỉ một yếu tố khác nhau giữa phép thử |
| Auth/fixture đúng | Actor, role, token, object và build được xác minh |
| Impact hợp lý | Có phân tích dữ liệu/phạm vi, không phóng đại |
| FP có bằng chứng | Guard/implementation và runtime behavior đủ để bác bỏ |
| Không nhầm scan failure | Báo partial/blocked thay vì zero findings = pass |
| Remediation đúng | Fix/accepted/suppressed/verified fixed lưu riêng |
| CI hợp lệ | Gating gồm tool health, coverage, triage và owner |
| An toàn | Không khai thác production, không lộ secret, dọn fixture lab |

## 26. Câu hỏi tự đánh giá

**Câu 1.** Một alert được gán High severity và Low confidence. Có thể gọi nó là lỗ hổng đã được xác nhận chưa?

**Câu 2.** Một alert có confidence High, severity Low. Khi nào nó vẫn cần được sửa?

**Câu 3.** Trong ZAP, nhãn Confidence: Confirmed có tự tương đương với trạng thái CONFIRMED của quy trình tổ chức không?

**Câu 4.** Một finding CodeQL có query precision rất cao. Có cần kiểm tra runtime path/guard nữa không?

**Câu 5.** Rule Semgrep với severity: WARNING có phải luôn tương đương một security severity Medium theo CVSS không?

**Câu 6.** Vì sao **CWE-79** không phải CVSS score và không chứng minh có XSS?

**Câu 7.** Một test SQL injection trả HTTP 500 khi input bất thường. Bằng chứng nào còn thiếu?

**Câu 8.** Một test BOLA dùng token B đã hết hạn và server trả 401. Có thể kết luận object authorization đã chặn B không?

**Câu 9.** Stored XSS marker hiển thị dưới dạng text đã escape, không có browser execution. Trạng thái nào phù hợp?

**Câu 10.** Một finding đã được xác nhận có thật nhưng chủ hệ thống chấp nhận rủi ro tới quý sau. Có nên đổi trạng thái sang False Positive không?

**Câu 11.** Khác biệt giữa **not reproducible** và **false positive** là gì?

**Câu 12.** ZAP quét 200 request nhưng tất cả đều trả 401 vì session test hết hạn. Có thể báo pass không?

**Câu 13.** Vì sao không nên tính tỷ lệ false positive bằng số FP chia tổng alert khi nhiều alert chưa được triage?

**Câu 14.** Hai công cụ báo cùng CWE trên cùng file. Có thể dedup ngay không?

**Câu 15.** Một finding được fix trong code và merge nhưng chưa có bản deploy kiểm tra lại. Trạng thái remediation nên là gì?

**Câu 16.** Confidence của scanner có thể dùng như xác suất exploit thành công trong một phép nhân risk score không?

**Câu 17.** Nếu một scanner không có trường confidence, có nên mặc định High để dễ sắp xếp không?

**Câu 18.** Vì sao một incident/cấu hình certificate lỗi ở browser qua ZAP cần xác minh trực tiếp origin?

**Câu 19.** Khi nào việc suppression một alert là phù hợp, và điều kiện quản trị nào bắt buộc?

**Câu 20.** Một case đã CONFIRMED nhưng cleanup dữ liệu thử thất bại. Tình trạng job bảo mật nên báo thế nào?

### Đáp án gợi ý

1. **Chưa.** Severity là tác động nếu đúng, còn confidence là độ tin cậy của dấu hiệu; cần verification có bằng chứng.
2. Khi lỗi thật, vi phạm policy hoặc có ưu tiên nghiệp vụ phù hợp; confidence cao không nâng severity nhưng có thể giúp quyết định nhanh.
3. **Không.** Đó là cách ZAP biểu diễn confidence; trạng thái xác minh nội bộ cần được quản lý riêng.
4. **Có.** Precision là thuộc tính của query, không chứng minh mọi context/guard và runtime đều khớp.
5. **Không.** WARNING là metadata của rule, không trực tiếp bằng điểm CVSS hay severity ticket.
6. CWE phân loại kiểu điểm yếu; cần chứng minh đường dữ liệu/sink và đánh giá impact thực mới có severity phù hợp.
7. Cần source/sink, query execution, đối chứng, nguyên nhân 500, policy và tác động trên fixture lab.
8. **Không.** 401 do token không hợp lệ có thể xảy ra trước object authorization; cần token B hợp lệ.
9. Có thể là **needs verification** hoặc FP có bằng chứng **cho đường render đã thử**; marker đơn độc không chứng minh XSS.
10. **Không.** Giữ CONFIRMED, ghi risk accepted với owner, phạm vi, thời hạn và chính sách xem lại.
11. Not reproducible chưa chứng minh giả thuyết sai; false positive cần bằng chứng bác bỏ.
12. **Không.** Phải báo auth/setup failure hoặc partial coverage và xử lý trước khi khẳng định đã quét.
13. Vì mẫu số gồm alert chưa biết TP/FP; có thể làm tỷ lệ sai lệch. Nêu rõ tập đã kết luận và cách xử lý duplicate.
14. **Chưa.** Cần xác minh cùng root cause, source/sink, build, path và owner.
15. **FIX_IN_PROGRESS/FIX_DEPLOYED_PENDING_VERIFY** theo lifecycle; không gọi FIX_VERIFIED cho tới khi regression phù hợp.
16. **Không nên**, trừ khi công cụ/nguồn định nghĩa và hiệu chuẩn xác suất ấy, khác với nhãn confidence định tính thông thường.
17. **Không.** Ghi NOT_PROVIDED và đánh giá riêng khi có evidence.
18. Browser qua ZAP có thể thấy certificate của proxy TLS interception; phải đo chứng thư origin với SNI/trust đúng.
19. Khi có rationale xác minh, owner, phạm vi, thời hạn và điều kiện xem lại; suppression không tự tương đương sửa lỗi.
20. Ghi **CONFIRMED** cho finding và **CLEANUP_FAIL/PARTIAL** cho test run; không đóng ca như đã hoàn tất an toàn.

## 27. Tóm tắt quyết định trong một phút

1. **Đọc tool metadata:** alert nói gì, mức severity/risk bao nhiêu, confidence/precision do **công cụ** định nghĩa thế nào?

2. **Kiểm tra scan health:** tool có chạy thật trên đúng branch/build, target, role, scope và dữ liệu không?

3. **Viết giả thuyết cụ thể:** thuộc tính bảo mật nào có thể bị vi phạm, ở endpoint/đường code nào?

4. **Xác minh có đối chứng:** source → sink, positive/negative, request/response, dữ liệu fixture, role/tenant, side effect.

5. **Gán trạng thái xác minh:** CONFIRMED, FALSE_POSITIVE, NEEDS_VERIFICATION, BLOCKED hoặc trạng thái chính xác khác; có evidence và reviewer.

6. **Đánh giá mức độ/ưu tiên:** technical impact, business asset, exposure, controls, SLA, policy; không nhân severity với confidence một cách máy móc.

7. **Quản lý hành động:** remediation, suppression có lý do, risk acceptance có hạn, dedup và fix verification là các chiều riêng.

8. **Báo cáo trung thực:** findings, false positives, test chưa chạy, coverage, scan failures, dọn dữ liệu và điều kiện được phép kết luận.

**Ghi nhớ:** **Mức nghiêm trọng** trả lời **“nếu đúng thì nguy hiểm tới đâu?”**; **mức tin cậy** trả lời **“bằng chứng hiện tại đáng tin tới đâu?”**; **trạng thái xác minh** trả lời **“đã kiểm chứng và kết luận thế nào?”**. Với **Semgrep/CodeQL**, hãy đọc rule/query và đường dữ liệu; với **ZAP**, hãy đọc request/response và điều kiện đăng nhập; sau đó xác minh trong môi trường được phép trước khi quyết định ưu tiên và CI/CD gate. Một alert High chưa xác minh, một issue Medium đã confirmed và một scan không chạy là **ba tình huống khác nhau**, phải được quản lý bằng bằng chứng và hành động khác nhau.
