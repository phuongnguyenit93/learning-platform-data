# Ghi nhận ngoại lệ có lý do, người phê duyệt và ngày hết hạn

Một pipeline CI/CD dùng **Semgrep** hoặc **CodeQL** có thể phát hiện vấn đề đã biết nhưng chưa thể sửa ngay; **OWASP ZAP** cũng có thể báo một cảnh báo cần xác minh, hoặc xác nhận một hành vi rủi ro trong môi trường staging. Có lúc nhóm dự án cần tiếp tục triển khai trong khi thực hiện biện pháp giảm thiểu, hoặc cần loại một **false positive đã chứng minh** khỏi cổng chặn. Nếu chỉ thêm `// nosemgrep`, bỏ rule khỏi scan policy, hay nhấn “Dismiss” trên dashboard mà không ghi lý do, người phê duyệt và thời hạn, tổ chức có thể **mất khả năng phân biệt một quyết định rủi ro có quản trị với một khoảng trống kiểm thử**.

Bài thuộc chương **Phân loại và ưu tiên** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là thiết kế **hồ sơ ngoại lệ bảo mật** (*security exception record*) có **phạm vi chính xác, bằng chứng, lý do, trách nhiệm, quyết định phê duyệt, thời điểm hết hiệu lực và quy trình rà soát lại**. Bài liên hệ trực tiếp với cảnh báo từ **Semgrep, CodeQL, ZAP**, kiểm tra false positive, ưu tiên theo rủi ro, báo cáo và triển khai cơ chế thực thi trong **CI/CD**.

> **Giới hạn và mục tiêu:** Ngoại lệ là cơ chế quản trị rủi ro **có điều kiện và có thời hạn**, không phải cách tuyên bố một lỗ hổng đã biến mất. Các tên service, người phê duyệt, ticket và ngày tháng dưới đây chỉ là **dữ liệu giả lập**. Đối với các rủi ro nghiêm trọng hoặc nghĩa vụ pháp lý/hợp đồng, quyết định phải theo chính sách và cấp thẩm quyền của tổ chức; bài không tự cấp quyền cho một cá nhân bỏ qua kiểm soát.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **finding**, **false positive**, **risk acceptance**, **temporary exception**, **compensating control**, **suppression** và **coverage gap**.
2. Xác định trường hợp nào được đề nghị ngoại lệ và trường hợp nào phải **dừng, sửa lỗi hoặc điều tra tiếp**.
3. Viết **lý do có căn cứ** gồm rủi ro, ảnh hưởng, khả năng khai thác, bằng chứng và điều kiện sử dụng.
4. Xác định **người đề nghị, chủ sở hữu rủi ro, người phê duyệt độc lập, người thực hiện và người rà soát**.
5. Đặt **ngày hết hạn rõ ràng**, timezone, thời điểm hiệu lực, giới hạn thời gian và quy tắc tái phê duyệt.
6. Giới hạn ngoại lệ theo **asset, environment, rule, finding ID, source→sink/route, role, tenant, endpoint** và điều kiện thực tế.
7. Hiểu cách suppress/dismiss một cảnh báo trong Semgrep/CodeQL/ZAP mà vẫn giữ hồ sơ quản trị và **scan coverage**.
8. Tự động kiểm tra hồ sơ ngoại lệ trong CI/CD, phát hiện **ngoại lệ quá hạn, rộng quá mức, không có phê duyệt hoặc bằng chứng đã lỗi thời**.
9. Theo dõi quyết định qua các lần quét, chuyển trạng thái sau fix hoặc khi ngoại lệ hết hạn và giữ audit trail.
10. Đánh giá ngoại lệ bằng tình huống, bài tập và checklist có thể sử dụng tại nhóm DevSecOps.

## 2. Định nghĩa chính xác: ngoại lệ không đồng nghĩa cảnh báo sai

Một nhóm có thể có nhiều lý do không xử lý một cảnh báo ngay trong lần phát hiện. Mỗi lý do dẫn tới **quyết định và hồ sơ khác nhau**.

| Khái niệm | Ý nghĩa | Việc cần làm |
|---|---|---|
| **Finding** | Một vấn đề hoặc ứng viên vấn đề được ghi nhận từ SAST/DAST/đánh giá thủ công | Phải triage dựa trên bằng chứng |
| **True positive** | Phát hiện phản ánh lỗi/rủi ro thật theo phạm vi đã kiểm chứng | Sửa, giảm thiểu, hoặc xin chấp nhận rủi ro đúng thẩm quyền |
| **False positive** | Báo cáo của công cụ không phù hợp với đường rủi ro cụ thể sau khi đã xác minh | Ghi lý do và bằng chứng; suppression có phạm vi nếu policy cho phép |
| **Risk acceptance** | Chủ thể có thẩm quyền quyết định chấp nhận **rủi ro còn tồn tại** trong điều kiện cụ thể | Ghi residual risk, approver, expiry, monitoring và điều kiện thu hồi |
| **Temporary exception / waiver** | Cho phép tạm thời không đáp ứng một kiểm soát hoặc quality gate cụ thể | Có scope, owner, phê duyệt, thời điểm hết hạn và remediation plan |
| **Compensating control** | Biện pháp thay thế hoặc bổ trợ làm giảm rủi ro khi chưa thể áp dụng kiểm soát gốc | Cần chứng minh hiệu quả và giám sát |
| **Suppression** | Thao tác kỹ thuật giảm/ẩn một alert hoặc không chặn gate | Không đồng nghĩa finding sai hoặc được phê duyệt |
| **Coverage gap** | File, rule, endpoint, identity, operation hoặc kiểm thử cần có **chưa được quan sát** | Khôi phục coverage; không xem là false positive/fix |
| **Fix/mitigation** | Mã hoặc cấu hình đã thay đổi và được xác minh giảm/xóa vấn đề | Kiểm tra hồi quy và đóng theo policy, không cần che scanner vô hạn |
| **Exception renewal** | Gia hạn ngoại lệ sau khi đánh giá lại rủi ro hiện tại | Quyết định mới, version mới, approver hợp lệ; không tự gia hạn |

**Nguyên tắc:** Một lỗi SQL injection thực sự còn tồn tại nhưng được chấp nhận tạm thời **vẫn là lỗ hổng**, không phải false positive. Một lỗi do scanner báo sai có thể được suppress có lý do, nhưng quyết định đó chỉ áp dụng cho **đường mã và assumptions đã kiểm tra**. Một lần scan không chạy được thì không thuộc hai trường hợp trên.

### 2.1. Ví dụ dễ nhầm

```text
Semgrep:
  findById(id) bị gắn cờ là thiếu object authorization.
Review:
  service có policy owner+tenant được xác minh cả trong code
  và bằng integration tests.
→ CÓ THỂ là FALSE_POSITIVE cho risk path cụ thể.

CodeQL:
  query string được nối từ input không tin cậy tới SQL sink;
  unit test chứng minh query có thể bị thay đổi ngoài dự kiến.
→ TRUE_POSITIVE; không đổi nhãn thành FALSE_POSITIVE chỉ vì
  developer viết "accepted".

ZAP:
  staging API từng có lỗi IDOR; scan sau không còn alert
  nhưng ZAP đã mất session.
→ AUTH_NOT_VERIFIED/COVERAGE_GAP; không FIXED,
  không dùng ngoại lệ để báo "scan passed".
```

## 3. Khi nào thực sự cần lập ngoại lệ?

Một quy trình hợp lý bắt đầu từ **triage đầy đủ** chứ không từ mong muốn làm dashboard xanh.

### 3.1. Các tình huống có thể đề nghị

- **Rủi ro đã xác nhận nhưng có trở ngại kỹ thuật được giải thích:** ví dụ cần thay đổi thiết kế authorization giữa nhiều dịch vụ; dự kiến có biện pháp chặn tạm thời và kế hoạch sửa.
- **Phát hiện sai đã được chứng minh:** rule Semgrep báo hàm nguy hiểm nhưng đầu vào không thể bị user kiểm soát trong code path này; để giảm lặp lại, có thể tạo suppression chính xác và được review.
- **Kiểm soát chưa áp dụng do điều kiện môi trường có giới hạn:** ví dụ scanner active DAST không được phép thử mutation gây side effect trong production, nhưng kiểm thử thay thế có scope và lịch kiểm chứng riêng.
- **Kết quả có tính phụ thuộc bên thứ ba:** nhà cung cấp đã xác nhận lỗi ở SDK, chưa có bản vá tương thích; có compensating controls và deadline rà soát.
- **Migration có thời hạn:** hệ thống legacy đang được thay bằng service mới; vẫn phải quản lý residual risk của hệ cũ tới khi thật sự ngừng hoạt động.
- **Định nghĩa chuẩn nội bộ cần ngoại lệ:** ví dụ tiêu chuẩn CSP cho một ứng dụng embed nội bộ, với đánh giá rủi ro rõ và phê duyệt đúng cấp.

### 3.2. Các tình huống không được ngụy trang thành ngoại lệ

- **Không chạy scan vì pipeline hỏng** nhưng vẫn muốn kết luận an toàn.
- **Không có bằng chứng hoặc chưa xác nhận thực tế của finding** mà đánh false positive để tránh xử lý.
- **Tắt toàn bộ rule** vì có một cảnh báo nhiễu tại một đoạn mã.
- **Gia hạn vô hạn** bằng cách đổi expiry mà không review lại risk, controls và timeline.
- **Chủ sở hữu tự phê duyệt** ngoại lệ của mình khi chính sách yêu cầu tách nhiệm vụ.
- **Chấp nhận rủi ro vượt thẩm quyền** hoặc trái yêu cầu luật/hợp đồng.
- **Ẩn chứng cứ xác nhận lỗ hổng** rồi làm metrics như đã sửa.
- **Tạo ngoại lệ cho cả repository/app** khi finding chỉ nằm ở một call site/endpoint.

Việc chấp thuận có thể là một quyết định kinh doanh có cơ sở, nhưng không biến nguy cơ kỹ thuật thành an toàn. Khi risk quá cao so với chính sách, **cần escalation hoặc dừng phát hành**, không tự bổ sung một comment suppression.

## 4. Dòng chảy quyết định: từ finding đến treatment

```mermaid
flowchart TD
    A["SAST/DAST finding được tạo"] --> B["Xác minh scope, principal,\nrule, build, evidence"]
    B --> C{"Đủ bằng chứng phân loại?"}
    C -->|"Không"| U["INCONCLUSIVE / COVERAGE_GAP\nbổ sung kiểm chứng"]
    C -->|"Có"| D{"Đúng là rủi ro?"}
    D -->|"Không"| FP["FALSE_POSITIVE\nlý do + evidence + review"]
    D -->|"Có"| E{"Có thể sửa hoặc giảm thiểu\ntrước deadline?"}
    E -->|"Có"| F["REMEDIATE / VERIFY\nkhông cần ngoại lệ"]
    E -->|"Chưa"| G["Đánh giá residual risk,\nphương án và giới hạn thời gian"]
    G --> H{"Có thẩm quyền chấp thuận?"}
    H -->|"Không"| X["ESCALATE / BLOCK"]
    H -->|"Có"| I["Approval record:\nreason + scope + owner + expiry"]
    I --> J["Cổng CI áp dụng\nngoại lệ đúng scope"]
    J --> K["Monitoring + re-scan + deadline"]
    K --> L{"Đã fix / hết hạn /\nđiều kiện thay đổi?"}
    L -->|"Fixed verified"| M["CLOSE / revoke exception"]
    L -->|"Expired or scope invalid"| N["REVOKE / BLOCK / ESCALATE"]
    L -->|"Still valid"| K
```

**Hai rẽ nhánh riêng:** false positive đã chứng minh có thể được cho phép suppression có phạm vi; accepted risk thì cần owner chịu trách nhiệm, risk approver và lịch hết hạn. Không dùng chung một nút “Ignore” không lưu được bản chất quyết định.

## 5. Bộ thông tin bắt buộc của một hồ sơ ngoại lệ

Một hồ sơ nên có **định danh, phạm vi, căn cứ, thẩm quyền, thời hạn, kế hoạch và bằng chứng**.

| Nhóm | Trường đề nghị | Vì sao quan trọng |
|---|---|---|
| Identity | `exceptionId` | Mã duy nhất, bền vững để audit |
| Tham chiếu | `findingIds`, `riskPathIds`, `ticket` | Liên kết rủi ro thật, tránh trôi theo line/URL |
| Phân loại | `exceptionType`, `triageVerdict` | Phân biệt accepted risk, false positive và scan waiver |
| Asset | `serviceKey`, `repositoryKey`, `environment` | Tránh ngoại lệ áp sang hệ thống khác |
| Điểm ảnh hưởng | `ruleIds`, `source/sink`, `routeTemplate`, `method`, `parameter` | Scope đủ hẹp để không suppress vấn đề khác |
| Kịch bản | `role`, `tenantBoundary`, `dataClass`, `operation` | Quyền và mức độ ảnh hưởng có thể khác |
| Reason | `rationale` | Không chấp nhận lý do “tool noisy”/“deadline gấp” đơn lẻ |
| Bằng chứng | `evidenceRefs`, `scanRunIds`, `build/commit` | Có thể kiểm tra thực tế quyết định |
| Rủi ro | `severity`, `likelihood`, `impact`, `residualRisk` | Thẩm quyền và biện pháp cần tương xứng |
| Giảm thiểu | `compensatingControls` | Các kiểm soát thật sự đang hoạt động |
| Kế hoạch | `remediationTicket`, `targetFixDate`, `owner` | Có người chịu trách nhiệm và hành động |
| Phê duyệt | `requestedBy`, `riskOwner`, `approvedBy`, `approvalRecord` | Tách vai trò và xác nhận thẩm quyền |
| Thời gian | `createdAt`, `effectiveFrom`, `expiresAt` | Ngoại lệ không mở vô thời hạn |
| Duy trì | `reviewCadence`, `revocationTriggers` | Tái đánh giá khi điều kiện thay đổi |
| Trạng thái | `status`, `lastReviewedAt`, `renewalHistory` | Kiểm tra hiệu lực và audit |

**Không bắt buộc đưa tất cả thông tin nhạy cảm vào YAML trong repository.** Dùng ID/alias và dẫn tới hệ thống ticket/risk register có phân quyền. Không lưu bearer token, raw session cookie, credential hoặc private response để “làm chứng cứ”.

### 5.1. Phạm vi tối thiểu nhưng có ích

Một ngoại lệ nên trả lời được:

> Finding nào? Trên **ứng dụng/bản build/đường rủi ro nào**? Rủi ro còn lại ra sao? Vì sao chưa sửa? Ai chịu trách nhiệm? Ai phê duyệt theo chính sách? Có giá trị **từ thời điểm nào đến thời điểm nào**? Điều gì khiến ngoại lệ phải dừng sớm?

Nếu một trong những câu hỏi chính chưa có đáp án, chưa nên tự động kích hoạt suppression trong CI.

## 6. Viết lý do tốt: chứng minh quyết định chứ không kể khó khăn

### 6.1. Những lý do quá yếu

Các câu sau **không đủ** nếu đứng một mình:

- “False positive.”
- “Ứng dụng nội bộ, không có ai tấn công.”
- “Chưa có thời gian sửa.”
- “ZAP báo nhiều quá.”
- “Đội trước đã chấp thuận.”
- “Có WAF nên không sao.”
- “Không tái hiện được.”
- “Scanner bản cũ cũng bỏ qua.”

**Vấn đề:** chúng thiếu tài sản, nguồn input, điều kiện rủi ro, bằng chứng hoặc quyết định của người có thẩm quyền.

### 6.2. Mẫu lý do được kiểm chứng

```text
Finding:
  FIND-2841 — nghi SQL injection tại OrderService.searchOrders.

Thẩm định:
  Dữ liệu name từ query string đi qua helper ghép SQL
  rồi vào JDBC query. Đã xác minh code path tại commit abc1234.

Rủi ro:
  Query có thể bị thay đổi ngoài ý định; dữ liệu service xử lý
  gồm các bản ghi đơn hàng test. Production exposure và quyền DB
  được đánh giá trong risk record.

Vì sao chưa sửa ngay:
  Cần đổi helper và ba caller liên quan; thay đổi cần integration
  regression test. Chưa đủ bằng chứng an toàn để bật bản vá trong
  cửa sổ phát hành hiện tại.

Kiểm soát tạm thời:
  Giới hạn quyền DB của service, giám sát endpoint và rate limit
  đã được đội vận hành xác minh; KHÔNG coi đó là xóa SQL injection.

Kế hoạch:
  Ticket SEC-2841, owner team-orders, target fix 2027-01-31.

Quyết định:
  Chỉ cho phép có điều kiện trong scope cụ thể, approver và
  expiresAt được ghi theo quy định. Nếu controls thất bại hoặc
  xuất hiện exploitation evidence, ngoại lệ bị thu hồi.
```

Đây là **ví dụ diễn giải**, không phải khẳng định WAF/rate limit/least-privilege đủ giảm mọi SQL injection. Rủi ro và hiệu quả compensating controls phải được kiểm tra theo threat model.

### 6.3. Đối với false positive, lý do phải khác

```text
Finding:
  SEMGREP-118 — truy vấn findById bị báo thiếu owner check.

Tại code path này:
  request vào DocumentService.readAuthorized;
  principal lấy từ security context đã xác minh;
  repository query ràng buộc tenant/owner.
  Integration test A→B và B→A đều DENY;
  positive controls owner READ thành công.

Decision:
  FALSE_POSITIVE for this exact dataflow path,
  not a global exemption for repository.findById.
  Review lại khi service/policy/query hoặc rule thay đổi.
```

Đây là lý do **bác bỏ giả thuyết lỗ hổng cụ thể**. Không cần giả vờ một accepted risk đã được “xóa bỏ” và không áp dụng suppression sang resolver/entrypoint khác.

## 7. Đánh giá rủi ro trước khi chấp nhận ngoại lệ

Một finding từ scanner thường có **severity/confidence do công cụ ước lượng**. Khi duyệt ngoại lệ, cần xác định **rủi ro trong ngữ cảnh triển khai**.

### 7.1. Những chiều cần xem

| Chiều | Câu hỏi cụ thể |
|---|---|
| Exposure | Endpoint public Internet, VPN-only, nội bộ hay chỉ nằm trong test? |
| Authentication | Anonymous, user thường, admin hay service-to-service có thể tác động? |
| Authorization | Rủi ro vượt role, owner, tenant hoặc data classification nào? |
| Impact | Mất bí mật, sửa dữ liệu, gián đoạn, chiếm quyền, phát tán? |
| Exploitability | Có điều kiện khai thác khả thi trong môi trường thực không? |
| Reachability | Codepath/route có đang chạy trong bản build được triển khai? |
| Existing controls | WAF, network segmentation, RLS, least privilege, logging... có thực sự áp dụng? |
| Detection/response | Có log, alert, owner trực và quy trình xử lý khi bị khai thác? |
| Time exposure | Rủi ro tồn tại bao lâu đến khi sửa/ngừng tính năng? |
| Uncertainty | Những giả định nào chưa được chứng minh? |

**Không lấy mỗi CVSS hoặc “HIGH” trên dashboard để quyết định**. CVSS có thể là một đầu vào, nhưng risk acceptance phải xét business impact, kiến trúc, bối cảnh dữ liệu, khai thác và chính sách tổ chức. Ngược lại, không hạ severity tùy tiện vì muốn đạt gate.

### 7.2. Rủi ro gốc, kiểm soát và rủi ro còn lại

```text
Inherent risk:
  nguy cơ của lỗi nếu không có các kiểm soát hiện hữu.

Existing / compensating controls:
  biện pháp được chứng minh đang hoạt động tại scope thực.

Residual risk:
  phần rủi ro còn lại sau các kiểm soát; chính residual risk này
  mới được chủ sở hữu/cấp phê duyệt xem xét chấp nhận.

Acceptance:
  quyết định quản trị, không phải tình trạng code đã an toàn.
```

Một control chỉ “dự kiến triển khai tuần sau” chưa thể được tính là **đã hoạt động**. Nếu control tạm thời chưa có test hoặc không có owner giám sát, hồ sơ phải ghi mức bất định đó.

### 7.3. Ví dụ ma trận quyết định (minh họa)

| Rủi ro | Exposure | Chính sách điển hình | Lưu ý |
|---|---|---|---|
| Critical, public, khai thác được | Cao | Escalation; có thể block release | Không mặc định cho waiver ngắn |
| High, có auth và data nhạy cảm | Trung bình–cao | Cần owner cao hơn, security review và controls mạnh | Phê duyệt tùy quyền tổ chức |
| Medium, chỉ ở feature nội bộ | Theo bối cảnh | Có thể time-boxed exception | Giám sát và target fix |
| Low, hardening có guard khác | Thấp | Có thể ghi risk acceptance/suppression hẹp | Không dùng “low” thay evidence |
| False positive đã xác minh | Không có risk path như giả thuyết | Suppress hẹp với review | Không coi là accepted residual risk |
| Chưa scan được | Chưa biết | Coverage gap, phục hồi scan | Không đánh “low risk” vì không thấy alert |

**Bảng chỉ để giảng giải, không phải ma trận phê duyệt của công ty.** Mỗi tổ chức phải xác định threshold, approver authority và non-exceptionable controls theo chuẩn riêng.

## 8. Người đề nghị, người chịu trách nhiệm và người phê duyệt

Ngoại lệ có giá trị quản trị khi **đúng người có thẩm quyền** đánh giá và nhận trách nhiệm, không chỉ khi có tên trong trường `approvedBy`.

### 8.1. Vai trò đề nghị

| Vai trò | Trách nhiệm |
|---|---|
| **Requester / Engineering owner** | Mô tả finding, lý do, remediation plan, dự kiến expiry |
| **Security analyst** | Xác minh source/sink hoặc runtime evidence, severity và false positive |
| **Risk owner / Business owner** | Hiểu tác động business, chịu trách nhiệm residual risk |
| **Approver** | Ra quyết định trong giới hạn thẩm quyền được trao |
| **Control owner / Operations** | Xác nhận compensating control được áp dụng và giám sát |
| **Compliance / Privacy / Legal** khi liên quan | Xem nghĩa vụ không được bỏ qua và điều kiện hợp đồng |
| **CI/CD maintainer** | Thiết lập chính sách thực thi exception đúng scope, không mở gate toàn bộ |
| **Auditor / reviewer** | Kiểm tra lịch sử, ngày hết hạn, quyết định và bằng chứng |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ **nếu chính sách cho phép**, nhưng quyết định về rủi ro cao thường cần **separation of duties**: người sửa code hoặc đang bị chặn deployment không nên đơn phương tự chấp nhận rủi ro do mình tạo.

### 8.2. Ma trận RACI mẫu

| Hoạt động | Engineer | Security | Risk owner | Approver | CI owner |
|---|---|---|---|---|---|
| Phân loại false positive | R | A/R | I | — | I |
| Đề nghị accepted risk | R | C | A/R | C/A theo quy định | I |
| Kiểm chứng compensating control | C | R | A | I | C |
| Phê duyệt ngoại lệ | I | C | R | **A** | I |
| Áp dụng suppression đúng scope | C | C | I | I | **R** |
| Theo dõi expiry và sửa lỗi | **R** | C | **A** | I | C |
| Thu hồi ngoại lệ | R | R/C | A | theo policy | **R** |

`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed. Ma trận chỉ để tham khảo, không thay quy trình chính thức. Phải tránh hai người cùng được hiểu là “người cuối cùng chịu trách nhiệm” cho cùng một quyết định.

### 8.3. Phê duyệt phải gắn với quyết định cụ thể

Một approval đáng tin phải chứa ít nhất:

```text
Approval record:
  decisionId: APR-2027-014
  exceptionId: EXC-2027-014
  approverId: risk-owner-documents
  approverRole: authorized-service-risk-approver
  decision: APPROVED_WITH_CONDITIONS
  decisionTime: 2027-01-08T09:30:00Z
  approvedScopeHash: fpk:policy-v2:...
  approvedExpiry: 2027-02-01T00:00:00Z
  requiredControls: [rate-limit-v2, least-privilege-db]
  evidenceRefs: [RISK-014, SEC-2841]
```

Các giá trị là giả lập. **Approval không chỉ là text trong YAML do requester tự ghi**, mà cần liên kết tới workflow/ticket có audit actor, thời điểm và phân quyền; có thể dùng review từ người được ủy quyền hoặc cơ chế chữ ký/approval API theo quy định.

### 8.4. Scope đổi thì approval cũ có thể mất hiệu lực

Nếu approver chấp thuận ngoại lệ cho `GET /api/reports/{id}` trong staging, việc mở endpoint này ra public production hoặc thêm `DELETE` **không nằm trong phê duyệt cũ**. Hệ thống nên gắn approval với một phiên bản hồ sơ hoặc digest của trường scope/expiry/controls, để người đề nghị không thể sửa nội dung sau phê duyệt rồi giữ trạng thái APPROVED.

## 9. Ngày hết hạn: phải là thời điểm máy tính có thể đánh giá

Ngày hết hạn không nên là một ghi chú tự do như “cuối quý sau” hoặc “sau khi migrate”, vì CI không thể đánh giá nhất quán.

### 9.1. Các trường thời gian nên tách

- `createdAt`: lúc tạo yêu cầu.
- `submittedAt`: lúc gửi xem xét.
- `approvedAt`: lúc phê duyệt thành công.
- `effectiveFrom`: bắt đầu hiệu lực (không trước khi được phê duyệt).
- `expiresAt`: thời điểm **hết hiệu lực**, chính xác tới timezone/offset.
- `nextReviewAt`: thời điểm kiểm tra định kỳ **trước expiry**.
- `targetFixAt`: hạn hoàn thành bản sửa; có thể sớm hơn expiry.
- `revokedAt` hoặc `closedAt`: khi thu hồi/đóng trước hạn.

### 9.2. Chọn quy ước [effectiveFrom, expiresAt)

Khuyến nghị dễ kiểm chứng:

```text
Exception is effective only when:
  approval is valid
  AND effectiveFrom <= currentTime
  AND currentTime < expiresAt
  AND state == ACTIVE
  AND scope and conditions still match
```

Dùng khoảng **nửa mở** `[start, end)`: đến đúng `expiresAt` thì ngoại lệ **không còn hiệu lực**.

Ví dụ giờ Việt Nam (UTC+07:00, không đổi giờ mùa hè):

```text
Đề nghị: có hiệu lực hết ngày 31/03/2027 theo Asia/Ho_Chi_Minh.

Biểu diễn không mơ hồ:
  effectiveFrom: 2027-02-01T00:00:00+07:00
  expiresAt:     2027-04-01T00:00:00+07:00

Tương đương UTC:
  expiresAt:     2027-03-31T17:00:00Z

Tại 2027-04-01T00:00:00+07:00: EXPIRED.
```

**Không tự gán ý nghĩa “hết ngày” cho `2027-03-31`** nếu schema chỉ lưu date. Có thể cho người dùng chọn ngày theo timezone UI, nhưng backend nên chuyển về timestamp chính xác và nhất quán.

### 9.3. Các lỗi thời gian cần phòng tránh

1. Date string không timezone dẫn đến CI runner UTC và developer local hiểu khác.
2. Tự động đặt `expiresAt = now + 90 days` mà không kiểm policy maximum.
3. Hệ thống cache decision quá lâu, cho ngoại lệ đã hết hạn vẫn có hiệu lực.
4. Re-approval sau expiry nhưng áp dụng “backdate” để che một khoảng vi phạm.
5. So ngày dưới dạng chuỗi tùy ý, thay vì parse ISO 8601 chuẩn.
6. Dùng thời gian ở máy client không đáng tin thay vì đồng hồ của CI/server.
7. Quên báo trước hạn khi ticket chưa hoàn thành.
8. Đổi timezone giữa các dịch vụ làm audit khó giải thích.
9. Cho `expiresAt = null` hoặc sentinel `9999-12-31` để tạo ngoại lệ vĩnh viễn.
10. Giữ approval cũ khi thay `expiresAt` thành ngày muộn hơn.

### 9.4. Gia hạn là quyết định mới, không phải sửa lén ngày

Một gia hạn đúng nên yêu cầu:

- Bằng chứng rủi ro hiện tại và những lần quét gần đây.
- Vì sao kế hoạch sửa cũ trễ, tác động tới dự án và target fix mới.
- Controls còn hoạt động và đủ hiệu quả không.
- Nguy cơ có tăng do exposure/attacker capabilities/thay đổi môi trường không.
- Người phê duyệt còn đúng thẩm quyền không.
- Lý do gia hạn, duration, số lần đã gia hạn và lịch sử minh bạch.
- Scope có đổi không; nếu đổi, cần đánh giá như **phê duyệt mới**.

Không bao giờ duyệt tự động chỉ vì ngoại lệ cũ từng được phê duyệt.

## 10. Phạm vi ngoại lệ phải hẹp hơn phạm vi của scanner

**Một scanner rule có thể báo ở hàng trăm nơi; một ngoại lệ hiếm khi có lý do bao phủ toàn bộ.**

### 10.1. Scope theo SAST

Các dimension thường cần:

```text
serviceKey: svc-documents
repositoryKey: repo-documents-api
branchPolicy: main-and-release (nếu được duyệt)
scanner: Semgrep
ruleId: company.java.authorization.object-check
findingId: FIND-2841
source: request.documentId
sink: DocumentRepository.findById
symbol: DocumentService.readLegacy
pathAnchor: src/main/java/example/DocumentService.java
riskScenario: "legacy read-only endpoint with verified temporary guard"
```

Không lấy `startLine=87` làm **duy nhất** scope, vì line dịch trong các commit. Có thể lưu line làm evidence, còn identity nên theo stable finding ID/risk path với kiểm tra khi code refactor.

### 10.2. Scope theo DAST

Các dimension thường cần:

```text
applicationKey: app-documents
environment: staging
method: GET
routeTemplate: /api/v1/documents/{documentId}
parameterLocation: path
parameterName: documentId
scannerRule: zap-rule-illustrative
authScenario: viewer-alpha-own-object
riskCondition: "missing specific response header"
statusClasses: [2xx]
```

**Không tạo ngoại lệ áp dụng cả POST/PATCH/DELETE** chỉ vì dùng chung URL. Với BOLA, phân biệt `viewer-own-object` và `viewer-cross-owner` rất quan trọng: ngoại lệ được duyệt cho một response public không được che lỗ hổng đọc dữ liệu của người dùng khác.

### 10.3. Bảng so scope đúng/sai

| Cách viết | Nhận xét | Nguy cơ |
|---|---|---|
| “Bỏ qua CWE-79 trên toàn repo” | Quá rộng | Ẩn DOM XSS mới ở component khác |
| “Bỏ mọi alert từ ZAP” | Không thể chấp nhận như finding exception | Mất toàn bộ DAST coverage |
| “Bỏ rule SQLi trên mọi file” | Không phù hợp cho một false positive | Che lỗi thực ở đường khác |
| “Chỉ FIND-2841 với symbol/taint path đã review” | Hợp lý hơn | Vẫn cần kiểm sau refactor/rule đổi |
| “GET /api/docs/{id}, header cụ thể, 2xx, staging” | Scope rõ cho cấu hình | Không tự áp cho error pages/production |
| “Tài khoản admin test” mà không nêu tenant/target | Thiếu ngữ cảnh | Có thể che BOLA cross-tenant |
| “Chỉ đến thời điểm xác định, với control đang hoạt động” | Có thể thực thi | Cần giám sát control và expiry |

### 10.4. Phân biệt loại thay đổi scope

- **Line move nhưng semantic path giữ nguyên**: có thể áp dụng exception nếu findingId ổn định và review policy cho phép.
- **Rename file/function**: có thể mapping có kiểm chứng, không tự chặn chỉ vì tên đổi.
- **Copy code sang service khác**: rủi ro mới; không tự kế thừa ngoại lệ.
- **Thêm endpoint gọi chung sink**: cần đánh giá risk path mới; ngoại lệ cũ không tự bao phủ.
- **Thêm role/tenant mới hoặc đưa ứng dụng public**: thay đổi exposure; phải rà soát approval lại.
- **Rule được nâng cấp và mô tả finding khác**: cần triage, không tự suppress dựa CWE.

## 11. Ngoại lệ theo logical finding, không theo alert ID tùy biến

Trong các lần quét SAST/DAST, dữ liệu hiển thị có thể đổi:

```text
R1: Semgrep OrderService.java:86
R2: Semgrep OrderService.java:116
R3: CodeQL OrderService.java:118
R4: ZAP GET /api/orders/{id}, runtime evidence

Một remediation issue:
  FIND-2841 — query construction risk path
Một hoặc nhiều observations:
  OBS-R1, OBS-R2, OBS-R3
DAST evidence:
  linked/corroborating runtime observation có review
```

Nếu ngoại lệ được phê duyệt cho `FIND-2841`, nó cần vẫn nhận ra **đúng issue** dù số dòng đổi, nhưng **không tự gộp mọi ZAP/CWE finding** vào cùng scope. Mô hình tốt:

```text
exceptionId ↔ approved logical finding IDs
findingId ↔ observations & candidate fingerprints (versioned)
findingId ↔ risk paths & remediation tests
exception ↔ approval/scope/expiry/controls
```

Khi phát hiện split thành hai risk paths độc lập, ngoại lệ cũ **không được sao chép tự động** sang cả hai. Phải re-review phạm vi và người phê duyệt.

## 12. Workflow trạng thái ngoại lệ

### 12.1. Đề xuất trạng thái riêng

| Status | Ý nghĩa | Gate xử lý |
|---|---|---|
| `DRAFT` | Đang viết hồ sơ, chưa gửi | Không có hiệu lực |
| `PENDING_REVIEW` | Đã gửi, chờ phân loại/approval | Không có hiệu lực |
| `CHANGES_REQUESTED` | Reviewer yêu cầu bổ sung evidence/scope | Không có hiệu lực |
| `APPROVED_SCHEDULED` | Đã phê duyệt nhưng chưa tới `effectiveFrom` | Chưa có hiệu lực |
| `ACTIVE` | Trong thời gian và phạm vi đã duyệt, controls còn hiệu lực | Có thể suppress/gate exception đúng scope |
| `REJECTED` | Không được chấp thuận | Không có hiệu lực |
| `EXPIRED` | Đã tới `expiresAt` | Không có hiệu lực, cần escalate |
| `REVOKED` | Bị thu hồi trước hạn | Không có hiệu lực |
| `SUPERSEDED` | Được thay bằng quyết định mới có lineage | Theo quyết định thay thế, không kế thừa ngầm |
| `CLOSED_FIXED` | Finding đã sửa và verified; không cần ngoại lệ | Xóa áp dụng suppression |
| `CLOSED_FALSE_POSITIVE` | Đã xác minh vấn đề không tồn tại trong risk path cụ thể | Có thể giữ audit/suppression theo policy |

Không phải hệ thống nào cũng cần toàn bộ enum; quan trọng là **không trộn trạng thái finding** (`OPEN/FIXED`) với trạng thái ngoại lệ (`ACTIVE/EXPIRED`).

### 12.2. Sơ đồ state transition

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW
    PENDING_REVIEW --> CHANGES_REQUESTED
    CHANGES_REQUESTED --> PENDING_REVIEW
    PENDING_REVIEW --> REJECTED
    PENDING_REVIEW --> APPROVED_SCHEDULED
    APPROVED_SCHEDULED --> ACTIVE: effectiveFrom reached, checks pass
    APPROVED_SCHEDULED --> REVOKED
    ACTIVE --> CLOSED_FIXED: fix verified
    ACTIVE --> REVOKED: conditions invalid
    ACTIVE --> EXPIRED: expiresAt reached
    EXPIRED --> PENDING_REVIEW: new renewal application
    ACTIVE --> SUPERSEDED: new approved decision
    CLOSED_FIXED --> [*]
    REJECTED --> [*]
    REVOKED --> [*]
```

Lưu ý: không được để một user đặt trực tiếp `status: ACTIVE` trong PR rồi bypass approval. **ACTIVE là kết quả đánh giá** dựa trên approval, thời gian và scope, không phải một cờ đáng tin do người đề nghị tự khai.

### 12.3. Ngưỡng kích hoạt lại cổng

- `now ≥ expiresAt` → ngoại lệ **không còn hợp lệ**.
- Approval bị thu hồi hoặc approver không hợp lệ → không áp dụng.
- Scope thay đổi → cần re-review, không áp dụng ngoài scope.
- Compensating control không hoạt động → revocation/escalation theo policy.
- Có confirmed exploitation hoặc severity/impact tăng đáng kể → đánh giá lại ngay.
- Finding được xác minh FIXED → đóng ngoại lệ, không giữ suppression che regression.
- Rule/scan scope thiếu → đánh `COVERAGE_GAP`; ngoại lệ không được biến việc thiếu kiểm thử thành PASS.

## 13. Hồ sơ YAML minh họa: đủ căn cứ, thẩm quyền và thời hạn

Đây là **schema ví dụ của tổ chức**, không phải cú pháp nhập trực tiếp cho Semgrep/CodeQL/ZAP. Các mã người dùng và bản ghi approval là alias giả.

```yaml
schemaVersion: security-exception/v1
exceptionId: EXC-2027-014
exceptionType: TEMPORARY_RISK_ACCEPTANCE
stateRequested: PENDING_REVIEW

findingRefs:
  - findingId: FIND-2841
    riskPathId: RPATH-search-order-sql

scope:
  serviceKey: svc-orders
  repositoryKey: repo-orders
  environments: [staging, production]
  scannerFamilies: [Semgrep, CodeQL]
  weaknessClass: sql-injection
  codeAnchor:
    symbol: example.OrderService.searchOrders
    source: request.query.name
    sink: JdbcTemplate.query
  includedOperations:
    - "GET /api/orders/search"
  excludedOperations:
    - "GET /api/admin/orders/export"

rationale:
  classification: TRUE_POSITIVE
  summary: "Legacy query helper requires coordinated remediation."
  evidenceRefs:
    - "SEC-2841:validated-source-sink"
    - "CI-427:regression-baseline"
  inherentRisk: HIGH
  residualRisk: MEDIUM
  assumptions:
    - "Approved endpoint remains behind current auth and rate limits."
  controls:
    - id: CTRL-db-least-privilege
      owner: team-db-operations
      verificationRef: "CTRL-CHECK-019"
    - id: CTRL-endpoint-monitoring
      owner: team-security-ops
      verificationRef: "CTRL-CHECK-020"

accountability:
  requestedBy: engineer-orders
  remediationOwner: team-orders
  riskOwner: owner-orders-business
  securityReviewer: analyst-appsec
  approver: approver-risk-level-2
  approvalRecordId: APR-2027-014
  approvalDecision: APPROVED_WITH_CONDITIONS
  approvalScopeVersion: scope-v1
  approvalVerified: true

timeline:
  createdAt: "2027-01-05T08:00:00Z"
  approvedAt: "2027-01-08T09:30:00Z"
  effectiveFrom: "2027-01-08T09:30:00Z"
  nextReviewAt: "2027-01-20T00:00:00Z"
  targetFixAt: "2027-01-31T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"

remediation:
  ticket: SEC-2841
  plan: "Replace SQL concatenation with bound parameters."
  verificationTests: [IT-orders-search-security]

revocationTriggers:
  - "Compensating control disabled or not verifiable"
  - "Public exposure or new entrypoint outside approved scope"
  - "Confirmed exploitation or material increase in impact"
  - "Approval withdrawn"
```

**Quan trọng:** `approvalVerified: true` trong file **không đủ bằng chứng** nếu người đề nghị có thể tự sửa nó. CI phải kiểm tra **approvalRecordId/decision/scope/version và actor** từ nguồn đáng tin (ví dụ workflow/risk register có phân quyền). Với sự kiện tương lai, chỉ cho hiệu lực sau khi approval được xác nhận, không suy từ trạng thái khai báo.

### 13.1. Ví dụ false positive có phạm vi khác

```yaml
schemaVersion: security-exception/v1
exceptionId: EXC-FP-2027-021
exceptionType: VERIFIED_FALSE_POSITIVE

findingRefs:
  - findingId: FIND-118
    riskPathId: RPATH-document-private-read

scope:
  serviceKey: svc-documents
  repositoryKey: repo-documents
  scannerFamilies: [Semgrep]
  ruleIds: [company.java.review-object-access]
  codeAnchor:
    symbol: example.DocumentService.readAuthorized
    source: documentId
    sink: DocumentRepository.findById

triage:
  verdict: FALSE_POSITIVE
  reason: >
    Principal-to-object guard is enforced by the service;
    owner and cross-owner integration tests pass.
  evidenceRefs:
    - "REVIEW-118"
    - "TEST-RUN-530"

approval:
  securityReviewer: analyst-appsec
  approvalRecordId: APR-FP-021
  approvedBy: appsec-triage-lead

timeline:
  effectiveFrom: "2027-02-01T00:00:00Z"
  nextReviewAt: "2027-02-20T00:00:00Z"
  expiresAt: "2027-03-01T00:00:00Z"
```

Một false positive có thể có quy tắc review/expiry khác accepted risk, nhưng nên có **phạm vi và thời điểm rà soát**, nhất là khi code/rule có thể thay đổi. Hai mẫu trên cố ý dùng cấu trúc khác nhau để minh họa nội dung; trong triển khai thật hãy chuẩn hóa schema và kiểm tra bắt buộc theo `exceptionType`.

## 14. Dùng công cụ đúng mức: Semgrep, CodeQL và OWASP ZAP

Ngoại lệ có thể được biểu diễn ở **bộ quản lý trung tâm**, trong **scanner**, hoặc cả hai. Nguyên tắc là **trạng thái ở scanner phải được đối chiếu với quyết định được phê duyệt**, không để một hành động local đơn lẻ tự cấp quyền.

### 14.1. Semgrep: inline suppression không phải approval

Semgrep hỗ trợ một số cách suppress findings, trong đó có comment dạng `nosemgrep`/theo rule ID và cấu hình loại trừ file/rules tùy phiên bản/cách chạy. Ví dụ cấu trúc có thể thấy khi review Java:

```java
// Dữ liệu do server kiểm soát trong mẫu minh họa này.
String sql = "SELECT id FROM orders WHERE id = ?";
jdbcTemplate.query(sql, mapper, orderId); // nosemgrep: company.java.review-jdbc
```

**Chỉ nên minh họa suppression khi rule báo nhầm có bằng chứng**. Với một finding SQL injection thật, thêm `nosemgrep` không làm query an toàn. Cú pháp comment hiệu lực phụ thuộc ngôn ngữ, vị trí, rule ID và Semgrep engine/version; phải test bằng **Semgrep version thực được pin** trên fixture nhỏ.

Một quy trình tốt:

1. Triage code path và scanner rule.
2. Tạo exception record với scope, reason, reviewer, approval và expiry.
3. Chỉ áp dụng inline suppression nếu policy cho phép và comment có liên kết tới `EXC-...`/ticket.
4. Chạy scanner kiểm xác nhận suppression **không làm ẩn finding khác**.
5. Thiết lập job kiểm expiry/validity độc lập, vì comment trong source **không tự hết hạn**.
6. Khi exception đóng hoặc quá hạn, **loại comment/exclusion** hoặc làm gate bỏ qua suppression không hợp lệ, theo cách tổ chức hỗ trợ.

**Bẫy:** bỏ cả thư mục khỏi `.semgrepignore` hoặc tắt rule toàn repository có thể khiến scanner không còn phân tích các risk paths mới. Đó là **coverage change**, không phải ngoại lệ giới hạn trên một finding.

### 14.2. CodeQL/SARIF và code scanning dismissals

CodeQL có thể xuất results qua SARIF, trong khi nền tảng code scanning tiếp nhận, triage và có chức năng **dismiss** alert với lý do/ghi chú theo capabilities của từng hệ thống. SARIF cũng có khái niệm suppressions trong đặc tả; không nên giả định mọi producer/consumer hoặc mọi bản code scanning thực thi chúng giống nhau.

Thiết kế quản trị cần:

- Mapping **logical finding ID** và code path tới alert/SARIF result phù hợp.
- Lưu `ruleId`, `locations`, `partialFingerprints` nếu có như **matching signals**, không dùng mỗi line number.
- Truy vết người dismiss, lý do, thời điểm, scope và approval liên quan.
- Không coi một dismissal UI không có expiry là **quyết định được gia hạn vô thời hạn**.
- Khi code/rule thay đổi, thực hiện revalidation thay vì coi dismissal vĩnh viễn đúng.
- Giữ scan coverage dù một finding được bỏ qua trong release gate.
- Không sửa/sản xuất SARIF giả nhằm xóa các results trái phép.

Nếu một nền tảng không hỗ trợ expiry trực tiếp, triển khai **sổ ngoại lệ riêng + CI job kiểm tra**, và yêu cầu tái mở/restage alert hoặc fail gate khi record hết hiệu lực. Cách gọi API và trạng thái dismissal tùy provider/version, cần tích hợp theo tài liệu thực của nền tảng đang dùng.

### 14.3. OWASP ZAP: scan policy và alert filtering là hai khái niệm

ZAP có cơ chế scan policy, Context, Alert Filters/add-ons và cấu hình báo cáo với phạm vi phụ thuộc version. Khi một ZAP alert bị đánh false positive hoặc không nằm trong release gate:

- Xác nhận **đúng target URL, method, parameter, status, role, tenant và evidence**.
- Giữ một **logical finding/exemption record** bên ngoài scanner nếu cần audit.
- Chỉ lọc hoặc điều chỉnh mức độ hiển thị của **alert tương ứng**, không disable test cho cả endpoint/rule trừ khi được phê duyệt theo scope.
- Đừng dùng exclusion của URL để che việc crawler/active scan không đến một endpoint bắt buộc.
- Báo cáo riêng **alert suppressed** và **coverage not run**.
- Giữ scan thực thi an toàn trong môi trường được cấp phép; DAST write/destructive operations cần kiểm thử có fixture và rollback.

Một `pluginId` của ZAP là loại kiểm tra, **không phải định danh duy nhất cho từng URL và data flow**. Nếu dùng rule-wide suppression, có nguy cơ che alert tương lai ở endpoint khác. Cần match theo route/instance và policy đã duyệt.

### 14.4. Bảng đối chiếu kỹ thuật

| Công cụ | Một cách thường gặp để giảm cảnh báo | Nguy cơ khi không có governance | Kiểm soát bổ sung |
|---|---|---|---|
| **Semgrep** | `nosemgrep`, rule/file exclusions hoặc triage trên platform | Che pattern mới ở call site khác, không có tự động expiry | Exception ID, review, CI expiry check, scan scope |
| **CodeQL/SARIF** | Triage/dismiss code scanning alert; suppression metadata theo pipeline | Dismissal sống quá lâu, không mapping khi code move | Stable finding identity, audit, revalidation |
| **ZAP** | Alert Filter, report policy, scan policy/Context | Không scan đúng URL/identity nhưng báo 0 alerts | API/route coverage, session verification, restricted filter |
| **CI gate** | Scoped allowlist theo findingId hoặc exceptionId | Allowlist quá rộng hoặc không hết hạn | Signed/verified approval, exact scope, fail closed |

**Không dùng một syntax trong bảng như một lệnh chung có thể chạy trên mọi phiên bản**. Việc áp dụng phải được xác nhận bằng bộ test của scanner đã pin.

## 15. Phân biệt “ẩn alert” và “không quét”

Một ngoại lệ có thể cho phép **không chặn merge/deploy vì một finding đã được duyệt**, nhưng pipeline **vẫn phải thu được observation**.

```text
Đúng:
  Scanner chạy đầy đủ.
  Finding FIND-2841 được phát hiện.
  Exception EXC-2027-014 còn hiệu lực và khớp scope.
  Gate báo "allowed by approved exception".
  Dashboard vẫn hiển thị finding OPEN/ACCEPTED_RISK.

Sai:
  Tắt toàn bộ SQL-injection rules.
  Scanner không phân tích file chứa finding.
  Pipeline 0 alerts.
  Dashboard báo "all vulnerabilities fixed".
```

### 15.1. Bốn trạng thái riêng để tránh nhầm

| Observation | Triage | Exception | Gate kết luận |
|---|---|---|---|
| Finding còn xuất hiện | TRUE_POSITIVE | ACTIVE & scoped | Allowed with risk explicitly recorded |
| Finding còn xuất hiện | TRUE_POSITIVE | EXPIRED | FAIL hoặc escalate theo policy |
| Finding còn xuất hiện | FALSE_POSITIVE verified | Valid approved suppression | Không chặn finding này; giữ log |
| Finding không xuất hiện | UNKNOWN | Bất kỳ | Cần xác minh coverage/scan before FIXED |
| Scan không chạy | UNKNOWN | Bất kỳ | NOT_RUN/COVERAGE_GAP, không PASS |
| Finding đã FIXED verified | FIXED | Ngoại lệ cũ ACTIVE | Đóng/thu hồi ngoại lệ, gỡ suppression |
| Finding mới có cùng CWE | UNTRIAGED | Ngoại lệ cho finding khác | Không áp dụng exception cũ |

**Quality gate phải tiêu thụ cả findings và coverage metadata**, không chỉ report đã bị lọc.

## 16. Thiết kế hệ thực thi policy: mặc định từ chối ngoại lệ không hợp lệ

Một ngoại lệ chỉ hợp lệ khi các điều kiện cần đều đúng:

```text
EligibleException(exception, finding, run, now) =
    schema valid
    AND type/triage consistent
    AND approval record verified by trusted source
    AND approver authorized for risk level and scope
    AND scope exactly covers finding and run
    AND effectiveFrom <= now < expiresAt
    AND not revoked or superseded
    AND required controls verified
    AND remediation/review obligations not violated
    AND no material change requiring re-approval
```

Đối với false positive, có thể thay điều kiện risk owner bằng security reviewer policy, nhưng **vẫn cần căn cứ và scope**. Đối với DAST production finding, approval có thể cần cấp cao hơn SAST false positive trên unit test không reachable; quy tắc do tổ chức quy định.

### 16.1. Đừng tin `approved: true` trong YAML tự tạo

Một PR do requester sửa có thể tự ghi:

```yaml
approved: true
approvedBy: ciso
expiresAt: "2099-12-31T00:00:00Z"
```

Điều đó **không có giá trị xác thực** nếu không có bằng chứng từ workflow với phân quyền. CI phải xác minh:

- Record approval tồn tại và trỏ đúng `exceptionId`/scope version.
- Actor thực hiện approval được tổ chức cấp quyền tại thời điểm đó.
- Nội dung được phê duyệt khớp digest/ID version của record hiện tại.
- Approval chưa bị thu hồi.
- `expiresAt` không vượt hạn mức cho risk classification.
- Có separation of duties nếu policy yêu cầu.
- Không có thay đổi scope/conditions sau approval chưa được ký lại.

Dùng nguồn đáng tin, ví dụ nền tảng quản trị rủi ro hoặc code review yêu cầu reviewer xác định, **không lấy trường text của file làm kết quả xác thực**.

### 16.2. Vấn đề TOCTOU giữa phê duyệt và deploy

Nếu ngoại lệ được duyệt tại commit `abc1234` nhưng application đã thay đổi exposure/route trước lúc deploy, phạm vi phê duyệt có thể không còn đúng. Có thể:

- Ràng buộc approval với **risk path/version** và điều kiện runtime, không chỉ commit.
- Kiểm lại những thay đổi quan trọng trước deploy.
- Tính trạng thái expiry tại **thời điểm gate chạy**, không cache kết quả từ PR đã qua lâu.
- Kiểm tra lại sau deploy với DAST authenticated scan nếu bắt buộc.
- Thu hồi nếu comp controls hoặc policy prerequisites không còn.

## 17. Pseudocode kiểm tra hồ sơ trước áp dụng suppression

Ví dụ sau thể hiện **logic đơn giản để minh họa kiểm tra cấu trúc và thời gian**, không đủ thay hệ thống risk approval hoặc authorization.

```javascript
function requireString(value, field) {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("Missing or invalid: " + field);
  }
}

// Chỉ chấp nhận UTC ISO8601 dạng có Z để CI không hiểu lệch timezone.
function parseUtcInstant(value, field) {
  requireString(value, field);

  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)) {
    throw new Error(field + " must be UTC ISO8601 with seconds");
  }

  const epoch = Date.parse(value);
  if (!Number.isFinite(epoch) || new Date(epoch).toISOString() !==
      value.replace("Z", ".000Z")) {
    throw new Error("Invalid timestamp: " + field);
  }
  return epoch;
}

function validateExceptionShape(ex) {
  requireString(ex.exceptionId, "exceptionId");
  requireString(ex.exceptionType, "exceptionType");
  requireString(ex.rationale?.summary, "rationale.summary");
  requireString(ex.accountability?.remediationOwner,
                "accountability.remediationOwner");
  requireString(ex.accountability?.approvalRecordId,
                "accountability.approvalRecordId");

  const begin = parseUtcInstant(ex.timeline?.effectiveFrom,
                                "effectiveFrom");
  const end = parseUtcInstant(ex.timeline?.expiresAt, "expiresAt");

  if (end <= begin) throw new Error("expiresAt must be after effectiveFrom");
  if (!Array.isArray(ex.findingRefs) || ex.findingRefs.length === 0) {
    throw new Error("Missing finding scope");
  }
  return { begin, end };
}

function eligibleByTime(ex, nowUtcMs) {
  const { begin, end } = validateExceptionShape(ex);
  return nowUtcMs >= begin && nowUtcMs < end;
}

// Còn phải hỏi trustedApprovalService, policy engine,
// scope matcher, risk authority và compensating-control monitor.
// KHÔNG tự quyết định APPROVED chỉ từ cấu trúc YAML.
```

### 17.1. Đánh giá giới hạn của ví dụ

- Đây là **hàm minh họa** để giảng giải; cần tests cho leap day, leap second policy, timestamp boundary, invalid dates và schema validation trong hệ thật.
- Regex chỉ hỗ trợ dạng `...Z` với giây, không hỗ trợ offset; nếu UI nhận `+07:00`, backend phải chuẩn hóa sang UTC trước.
- Một string ISO hợp lệ **không chứng minh** approval/authority/controls hợp lệ.
- `eligibleByTime` chỉ kiểm thời gian và một phần shape; **không dùng trực tiếp để bypass security gate**.
- Không tin thời gian client gửi; dùng clock của CI/server hoặc nguồn thời gian đáng tin.
- Với records nhiều phiên bản, policy phải kiểm digest và trạng thái revocation.
- Ví dụ từ chối hồ sơ thiếu `remediationOwner` kể cả false positive; schema production có thể phân nhánh theo exception type để không bắt trường không áp dụng.

### 17.2. Cần kiểm thêm những gì?

```text
validateException()
  1. Schema + required fields by exception type
  2. Finding IDs exist and link to same asset/risk paths
  3. Scope is neither wildcard nor broader than approval
  4. Evidence exists, is current, and classification verified
  5. Approver identity + authority + separation-of-duties valid
  6. Approval scope digest matches current record
  7. now inside [effectiveFrom, expiresAt)
  8. Compensating controls current
  9. No revocation or material changes
 10. Re-review and remediation obligations met
 11. Scan coverage unaffected by exception mechanism
 12. Audit decision emitted
```

## 18. Cấu hình CI/CD: ngoại lệ không được che lỗi thực thi scan

Một pipeline DevSecOps có thể tách **giai đoạn phát hiện**, **giai đoạn chuẩn hóa/triage** và **giai đoạn áp dụng policy**.

```mermaid
flowchart TD
    A["Commit / PR / release"] --> B["Semgrep + CodeQL\nSAST đúng source/rules"]
    A --> C["Deploy staging + ZAP\nDAST đúng scope/auth"]
    B --> D["Import raw findings\n+ run coverage"]
    C --> D
    D --> E["Normalize finding IDs\n& risk paths"]
    E --> F["Lookup exception records\ntrusted approval metadata"]
    F --> G{"Exception matches,\nvalid, unexpired?"}
    G -->|"Có"| H["Allowed with exception\nstill visible in report"]
    G -->|"Không"| I["Gate based on untreated finding\nFAIL/REVIEW according to policy"]
    H --> J["Publish: open risk,\nowner, expiration, controls"]
    I --> J
    D --> K{"Scan complete + coverage valid?"}
    K -->|"Không"| L["COVERAGE_GAP / NOT_RUN\nno automatic PASS"]
    L --> J
```

### 18.1. Phân tầng kiểm soát

| Stage | Cần làm | Điều không được xảy ra |
|---|---|---|
| **SAST scan** | Quét rule/source theo policy | Loại file có finding mà không ghi coverage |
| **DAST scan** | Auth, scope, request evidence, active scan an toàn | Chỉ scan login page rồi báo pass |
| **Import** | Đọc raw JSON/SARIF/ZAP, validate schema/version | Dùng report thiếu/truncated như thành công |
| **Identity matching** | Tìm đúng logical finding/risk path | Gộp mọi cùng CWE/ruleId |
| **Exception lookup** | Kiểm approval/expiry/scope từ nguồn tin cậy | Tin `approved: true` trong PR |
| **Quality gate** | Chỉ miễn finding đúng policy | Bỏ qua mọi HIGH hoặc cả scanner |
| **Reporting** | Hiển thị suppressed, untriaged, expired, coverage gaps | Xóa accepted risk khỏi dashboard |
| **Scheduled review** | Cảnh báo sắp hết hạn và kiểm lại controls | Tự gia hạn vô thời hạn |

### 18.2. Bộ trạng thái của security gate

```text
PASS:
  Scan complete, coverage valid, no blocking untreated findings.

PASS_WITH_APPROVED_EXCEPTIONS:
  Scan complete, coverage valid; có những findings đang được
  miễn chặn theo approval còn hiệu lực, vẫn hiển thị đầy đủ.

FAIL_SECURITY:
  Có confirmed/new blocking finding không được ngoại lệ hợp lệ.

FAIL_EXCEPTION_POLICY:
  Ngoại lệ quá hạn, thiếu approval, scope quá rộng hoặc bị revoke.

INCONCLUSIVE_COVERAGE:
  Scanner không chạy/thiếu file, rule, route, principal hoặc artifact.

REVIEW_REQUIRED:
  Finding/exception/matcher chưa đủ bằng chứng để quyết định tự động.
```

**Đừng coi `PASS_WITH_APPROVED_EXCEPTIONS` đồng nghĩa “không có rủi ro”.** Dashboard cần hiển thị residual risk và deadline; việc deploy có thể được cho phép theo policy chứ không biến severity về zero.

### 18.3. Ví dụ pipeline theo nhiệm vụ (pseudo YAML)

```yaml
name: security-assessment
jobs:
  sast:
    steps:
      - run: "semgrep scan ... (configured in real CI)"
      - run: "codeql analyze ... (configured in real CI)"
      - run: "archive raw reports and scan metadata"
  dast:
    needs: [sast]
    steps:
      - run: "deploy approved staging fixture"
      - run: "verify ZAP authentication and target scope"
      - run: "run safe ZAP policy and export raw results"
  policy:
    needs: [sast, dast]
    steps:
      - run: "validate source/target coverage"
      - run: "normalize findings and match stable IDs"
      - run: "retrieve trusted exception approvals"
      - run: "reject expired, wildcard or revoked exceptions"
      - run: "compute gate state and emit redacted audit report"
```

**Chỉ là sơ đồ YAML/pseudocode**, không phải GitHub Actions/GitLab CI syntax chạy được. Mỗi nền tảng có schema, job dependencies và cách xử lý exit codes khác; không copy nguyên xi vào pipeline.

## 19. Quản lý vòng đời: theo dõi, cảnh báo, thu hồi

Một ngoại lệ được phê duyệt chưa kết thúc công việc. Trong thời gian hiệu lực, hệ thống phải biết nó còn đúng và có bước tiếp theo.

### 19.1. Lịch rà soát

Ví dụ một ngoại lệ hết hạn sau 60 ngày:

| Mốc | Việc đề xuất |
|---|---|
| Khi phê duyệt | Lưu scope version, approver, controls và kế hoạch sửa |
| Mỗi lần quét | Xác minh finding và exception match, báo trạng thái riêng |
| 30 ngày trước hạn | Nhắc remediation owner/risk owner nếu chưa fix |
| 14 ngày trước hạn | Review tiến độ, controls, mức rủi ro và lịch deploy |
| 7 ngày trước hạn | Escalate nếu chưa có kế hoạch khả thi |
| Đúng `expiresAt` | Tự ngừng áp dụng suppression/gate allowance |
| Sau expiry | Fail/escalate theo policy; giữ evidence và decision history |
| Sau khi fix verified | Thu hồi/đóng ngoại lệ, bỏ suppression còn tồn tại |

Các mốc 30/14/7 chỉ là ví dụ. Với ngoại lệ 7 ngày hoặc critical risk, cadence phải ngắn và phù hợp chính sách.

### 19.2. Thu hồi sớm

Thu hồi không đợi tới expiry nếu:

- Finding được xác minh đã sửa.
- Vulnerability bị khai thác hoặc có tín hiệu nguy cơ mới đáng kể.
- Exposure thay đổi từ internal sang Internet.
- Role/tenant boundary hoặc loại dữ liệu bị ảnh hưởng mở rộng.
- Control đã hứa bị vô hiệu, không hoạt động hoặc không có evidence.
- Approver/risk owner rút quyết định.
- Codepath mới nằm ngoài scope cũ.
- Tuân thủ pháp lý/hợp đồng yêu cầu không được tiếp tục miễn.
- Có bằng chứng false-positive verdict trước đó sai.

**Sự thay đổi hoàn cảnh là trigger**, không chỉ thay đổi ngày tháng.

### 19.3. Không hồi sinh ngoại lệ cũ sau fix

Sau khi đã sửa và xác minh:

```text
FIND-2841 → FIXED_VERIFIED
EXC-2027-014 → CLOSED_FIXED
nosemgrep / UI dismissal / gate allowlist → removed or invalidated
Regression tests → remain active
```

Nếu code regress và finding xuất hiện lại, cần đánh **REOPENED** và xem rủi ro hiện tại; ngoại lệ cũ **không tự khôi phục hiệu lực** chỉ vì cùng findingId. Quyết định risk acceptance trước đó có thể đã hết hạn hoặc dùng assumptions cũ.

## 20. Rủi ro đặc biệt với DAST trong môi trường sản xuất

DAST active scanning có thể gửi các request thay đổi dữ liệu hoặc tạo lưu lượng đáng kể. Một tổ chức có thể **không cho phép** một phép kiểm gây side effect trên production. Đây là quyết định **giới hạn phương pháp kiểm thử**, khác với chấp nhận một lỗ hổng thật.

### 20.1. Ví dụ scan waiver có căn cứ

```text
Exception type:
  DAST_TEST_WAIVER

Đối tượng:
  POST /api/payments/settle trên production.

Lý do:
  Active mutation có thể tạo side effect giao dịch; chính sách không
  cho phép fuzzing trực tiếp trên production.

Phương án:
  Run integration/DAST với payment sandbox fixtures,
  kiểm auth, replay/simulation và side effects.
  Passive review trên production theo policy.

Approval:
  Product risk owner + security reviewer + operations
  với thời hạn, scope, evidence của test thay thế.

Điều kiện:
  Không báo "DAST complete" cho mutation production chưa được chạy.
  Ghi rõ phương pháp thay thế và coverage gap/exception status.
```

**Không dùng scan waiver để khẳng định API đã an toàn**, và không dùng nó thay cho kiểm thử phù hợp trước release. Nếu chỉ một endpoint bị loại khỏi active testing thì ZAP vẫn cần quét những endpoint còn lại theo scope.

### 20.2. Test không chạy không giống false positive

Nếu ZAP không thể quét vì mất authentication:

- Không có cơ sở kết luận alert không tồn tại.
- Không có căn cứ tạo false-positive suppression.
- Nếu cần tạm tiếp tục theo policy, phải ghi rõ **coverage exception** và đánh giá uncertainty, không gọi “vulnerability false positive”.
- Cần kế hoạch khôi phục auth/scan và hạn hoàn thành.
- Release gate có thể vẫn fail nếu coverage bắt buộc, tùy mức rủi ro.

## 21. Một số tình huống làm ngoại lệ mất hiệu lực

### 21.1. Tăng rủi ro nhưng hồ sơ không thay

Nhóm xin ngoại lệ cho endpoint read-only nội bộ, sau đó endpoint mở public. Dù `expiresAt` còn trong tương lai, **exposure thay đổi** và phê duyệt có thể không còn hợp lệ. Cần đánh lại risk và scope.

### 21.2. Rule đổi nhưng finding vẫn như cũ

Semgrep rename rule, CodeQL update query, `partialFingerprints` thay; findingId vẫn tương đương qua dataflow. Ngoại lệ **có thể** tiếp tục nếu scope và risk path không đổi, nhưng matcher cần được xác minh. Không dùng rule ID mới để tự làm mất hoặc áp rộng exception.

### 21.3. Source code được copy

Một legacy helper chứa lỗi được copy sang service thứ hai. Ngoại lệ cho service đầu **không cấp quyền** cho service mới, dù code snippet hoặc CWE giống nhau.

### 21.4. Compensating control tắt vì sự cố

Một WAF rule hoặc rate limit được mô tả là điều kiện phê duyệt không còn chạy. Ngoại lệ phải được đánh **REVIEW_REQUIRED hoặc REVOKED** theo policy, thay vì chờ qua hạn.

### 21.5. Tài liệu false positive không còn đúng

Reviewer từng xác minh input đến sink chỉ là hằng; code mới cho phép user thay giá trị. Vấn đề không còn là false positive. Suppression cũ phải bị điều tra, gỡ và triage như finding thực.

### 21.6. Rủi ro chuyển sang tenant dữ liệu nhạy cảm

Từng chỉ ảnh hưởng fixture nội bộ, nay service lưu PII hoặc dữ liệu tài chính thật. Phê duyệt dựa impact cũ không tự còn hiệu lực.

## 22. Đọc audit trail: phải giải thích được ai quyết định gì khi nào

Một audit log nên là **append-only hoặc có lịch sử bất biến về mặt nghiệp vụ**, không chỉ trạng thái cuối cùng trong file YAML.

### 22.1. Các event quan trọng

```json
[
  {
    "event": "EXCEPTION_REQUESTED",
    "exceptionId": "EXC-2027-014",
    "actor": "engineer-orders",
    "at": "2027-01-05T08:00:00Z",
    "scopeVersion": "v1"
  },
  {
    "event": "SECURITY_REVIEW_COMPLETED",
    "exceptionId": "EXC-2027-014",
    "actor": "analyst-appsec",
    "at": "2027-01-07T14:00:00Z",
    "evidenceRef": "RISK-014"
  },
  {
    "event": "RISK_ACCEPTED",
    "exceptionId": "EXC-2027-014",
    "actor": "approver-risk-level-2",
    "at": "2027-01-08T09:30:00Z",
    "approvedScopeVersion": "v1",
    "expiresAt": "2027-02-01T00:00:00Z"
  },
  {
    "event": "EXCEPTION_APPLIED_BY_GATE",
    "exceptionId": "EXC-2027-014",
    "actor": "ci-policy-engine",
    "at": "2027-01-09T10:00:00Z",
    "findingId": "FIND-2841",
    "buildId": "preview-427"
  }
]
```

Dữ liệu giả. Nên lưu **evidence reference** và checksum/record version, không gửi source code chứa secret hoặc raw request vào audit stream.

### 22.2. Phải giải thích được ba quyết định

1. **Vì sao scanner finding được xác nhận hay bác bỏ?** Có dữ liệu source→sink hoặc runtime request/response đã redact.
2. **Vì sao được phép tiếp tục?** Có residual risk, controls, người có thẩm quyền và decision conditions.
3. **Vì sao ngoại lệ còn hoặc hết hiệu lực hôm nay?** Có time window, revocation state, scope/current build và approval version.

Không trả lời được một trong ba câu hỏi thì hệ thống exception tracking còn thiếu khả năng audit.

## 23. Báo cáo và dashboard: đừng biến rủi ro thành số 0

### 23.1. Các chỉ số nên công bố

| Chỉ số | Ý nghĩa | Tránh nhầm |
|---|---|---|
| Open confirmed findings | Vấn đề thực chưa sửa | Không trừ accepted risk khỏi số này |
| Active approved exceptions | Những waiver/risk acceptance còn hiệu lực | Không đồng nghĩa các findings đã fixed |
| Expired exceptions | Ngoại lệ quá hạn | Không coi là tiếp tục approved |
| Expiring soon | Cần hành động trước hạn | Có thể nhóm theo owner và severity |
| False-positive suppressions | Chỉ các paths có chứng cứ false positive | Không gộp với accepted risk |
| Scan waivers / coverage gaps | Các phép kiểm được hạn chế hoặc chưa chạy | Không cộng vào coverage đạt |
| Residual high-risk with exceptions | Rủi ro cao còn được chấp nhận | Cần minh bạch với cấp quản trị |
| Renewals by finding | Số lần gia hạn/độ kéo dài | Tìm “ngoại lệ vĩnh viễn trên thực tế” |
| Compensating control health | Controls còn hoạt động không | Không chỉ nhìn plan trong ticket |
| Exception without valid approver | Quyết định thiếu thẩm quyền | Nên bị gate từ chối |
| Reopened findings after exception | Rủi ro tái xuất hiện sau fix/expiry | Không thừa kế approval cũ |

### 23.2. Báo cáo release

```text
Release preview-427

SAST/DAST:
  Scan execution: completed
  Scan coverage: verified for required scope
  New confirmed blockers: 0

Known security findings:
  OPEN: 7
  FIXED_VERIFIED since previous release: 2
  FALSE_POSITIVE verified: 1

Exceptions:
  ACTIVE time-bounded accepted risks: 2
  ACTIVE false-positive suppressions: 1
  EXPIRED: 0
  EXPIRING_WITHIN_14_DAYS: 1

Gate:
  PASS_WITH_APPROVED_EXCEPTIONS

Disclosure:
  Release still carries 2 approved residual risks,
  with owners, expiry, controls and remediation tickets.
```

Đây là **báo cáo giả lập**. Không trình bày “0 open vulnerabilities” khi thực tế còn 2 confirmed findings với accepted risk.

## 24. Bộ kiểm thử cho chính sách ngoại lệ

Hệ exception policy là **một thành phần có rủi ro bảo mật**, nên cần unit/integration tests như mọi guard quan trọng.

### 24.1. Ca kiểm hợp lệ/không hợp lệ

| ID | Input | Kỳ vọng |
|---|---|---|
| `EX-01` | Finding khớp đúng asset/scope, approval hợp lệ, chưa hết hạn | Eligible theo policy |
| `EX-02` | Thiếu `rationale.summary` | REJECT |
| `EX-03` | Không có `approvalRecordId` | REJECT |
| `EX-04` | Có tên approver nhưng actor không có thẩm quyền | REJECT |
| `EX-05` | Requester tự approved, SoD bắt buộc | REJECT |
| `EX-06` | `expiresAt` đúng bằng `now` | EXPIRED |
| `EX-07` | `expiresAt` trước `effectiveFrom` | REJECT |
| `EX-08` | Timezone thiếu, date string mơ hồ | REJECT / require normalization |
| `EX-09` | Expiry vượt maximum policy cho severity | REJECT/ESCALATE |
| `EX-10` | Scope chỉ GET nhưng finding PATCH | NOT_MATCH |
| `EX-11` | Scope staging nhưng finding production | NOT_MATCH |
| `EX-12` | Finding cùng CWE ở service khác | NOT_MATCH |
| `EX-13` | Code moved nhưng risk path giữ nguyên, matcher được review | SAME finding within approved scope |
| `EX-14` | Copy code sang service mới | NOT_MATCH |
| `EX-15` | Comp control được yêu cầu không còn hoạt động | REVOKE/REVIEW |
| `EX-16` | Approved scope digest khác record hiện tại | REJECT |
| `EX-17` | Approval bị thu hồi | REJECT |
| `EX-18` | Finding verified fixed | CLOSE exception and remove suppression |
| `EX-19` | Finding regression sau fix | REOPEN, không reuse approval |
| `EX-20` | Scan thiếu auth/scope | COVERAGE_GAP, không PASS |
| `EX-21` | Rule bị disable nhưng exception vẫn ACTIVE | Coverage check FAIL |
| `EX-22` | Cùng report ingest retry | Không sinh bản ghi hoặc audit event trùng |
| `EX-23` | Gia hạn không có review mới | REJECT |
| `EX-24` | Đồng hồ server ở thời điểm cận expiry | Quy tắc `[start,end)` áp dụng chính xác |
| `EX-25` | Exception hợp lệ nhưng finding mới không nằm trong danh sách | Finding mới vẫn chặn theo policy |

### 24.2. Regression tests của scanner phải có control

Đối với Semgrep/CodeQL:

- Một finding đã được duyệt ngoại lệ phải được xác nhận **vẫn tồn tại trong raw report** nếu scan còn khả năng phát hiện.
- Một finding **mới cùng rule nhưng khác codepath** vẫn phải được báo/chặn.
- Rule scope và file coverage không bị thu hẹp vô ý.
- Một false-positive suppression chỉ áp dụng đúng symbol/callsite.
- Tool upgrade/rule rename không làm ngoại lệ tự áp rộng.

Đối với ZAP:

- Scanner phải gọi đúng endpoint, method và identity.
- Raw alert/traces phải được giữ lại theo policy dù release gate miễn một finding.
- Đường khác tenant, role hoặc URL không thuộc exception vẫn được kiểm.
- Nếu mất auth, gate phải trả `INCONCLUSIVE_COVERAGE`.
- Không cho generic active scan vào destructive endpoints khi không được cấp phép.

## 25. Tình huống phân tích và cách xử lý

### Tình huống A — Chấp nhận SQL injection “vì có WAF”

**Bối cảnh:** CodeQL xác nhận input tới SQL sink; engineer xin miễn 180 ngày vì “đã có WAF”.

**Đánh giá:** WAF có thể giảm một số kỹ thuật, nhưng không xóa nguyên nhân SQL injection; cần xác minh rule áp đúng endpoint, test bypass/coverage ở mức an toàn, least-privilege DB, impact và thẩm quyền phù hợp. Nếu policy chỉ cho exception ngắn hơn hoặc cấm loại rủi ro này, phải **reject/escalate**. Không cho false positive.

### Tình huống B — Semgrep `nosemgrep` không có ticket

**Bối cảnh:** Một PR thêm comment `nosemgrep` vào security-sensitive code, không có lý do.

**Đánh giá:** Đây là suppression **không có governance**. Yêu cầu code review, tạo record với findingId, evidence và approval, hoặc gỡ comment. Một CI job có thể phát hiện suppression comments mới, so với danh sách được duyệt và fail nếu không hợp lệ.

### Tình huống C — CodeQL alert bị dismiss do nhầm severity

**Bối cảnh:** Developer chọn một lý do dismiss cho alert, nhưng AppSec xác minh vẫn là issue thật.

**Đánh giá:** Reopen alert, sửa triage verdict và tạo remediation ticket. Nếu cần tạm chấp nhận rủi ro, dùng risk acceptance riêng; không dùng lý do false positive để đạt gate.

### Tình huống D — ZAP không vào được endpoint

**Bối cảnh:** ZAP chỉ scan trang login, không thấy IDOR từng xuất hiện ở API private.

**Đánh giá:** `COVERAGE_GAP/AUTH_NOT_VERIFIED`. Không được tạo false-positive exception vì “không tái hiện”. Sửa auth/session và scan scope. Nếu có waiver tạm thời cho test vì sự cố hạ tầng, phải nói rõ chưa kiểm rủi ro và có kế hoạch phục hồi.

### Tình huống E — Một ngoại lệ cho toàn bộ CWE-79

**Bối cảnh:** Nhóm muốn ignore mọi XSS để unblock release vì có một false positive ở component React text rendering.

**Đánh giá:** Scope quá rộng. Chỉ suppress đúng codepath được chứng minh text interpolation an toàn; DOM sink khác vẫn phải triage.

### Tình huống F — Gia hạn sát ngày hết hiệu lực

**Bối cảnh:** Ngoại lệ hết hạn trong 24 giờ, owner muốn sửa `expiresAt` ở PR để thêm 90 ngày, không có reviewer.

**Đánh giá:** Không hợp lệ. Gia hạn cần risk review cập nhật, approval hợp lệ và scope version mới. Tại expiry, exception không còn hiệu lực; CI gate hoặc escalation phải phản ánh điều đó.

### Tình huống G — Biện pháp bù đắp ngừng hoạt động

**Bối cảnh:** WAF rule trong approval record tạm bị tắt do sự cố, trong khi lỗi vẫn tồn tại.

**Đánh giá:** Một điều kiện phê duyệt đã thay đổi; cần chuyển ngoại lệ sang **REVIEW_REQUIRED/REVOKED** theo policy và kích hoạt response plan. Không chờ tới expiry.

### Tình huống H — Đã sửa lỗi nhưng suppression còn đó

**Bối cảnh:** Developer dùng parameterized SQL, test thành công, finding được đóng; `nosemgrep` vẫn còn ở dòng code.

**Đánh giá:** Gỡ suppression để không che regression hoặc lỗi mới. Đóng exception với bằng chứng fix, giữ lịch sử reviewer và audit.

### Tình huống I — Exception được duyệt cho staging nhưng production khác

**Bối cảnh:** ZAP staging finding về header được miễn; production dùng CDN sinh error pages thiếu header ở một đường khác.

**Đánh giá:** Không tự áp ngoại lệ staging sang production. Cần xác định asset, môi trường, root cause và approval riêng; dùng DAST qua origin thật.

### Tình huống J — Scanner phát hiện cùng finding ở line mới

**Bối cảnh:** Semgrep báo một rule ở line 86 trong R1 và line 116 trong R2, code logic không đổi.

**Đánh giá:** Nếu stable finding matching xác nhận cùng risk path, exception có thể vẫn áp cho findingId đó đến expiry. Nhưng nếu có source/sink mới hoặc code được copy sang service khác, phải coi đó là trường hợp khác và re-review.

### Tình huống K — False positive trên GraphQL root, nested path khác

**Bối cảnh:** AppSec chứng minh `Query.document` kiểm owner đúng, nhưng `Project.documents` đi thẳng repository.

**Đánh giá:** Không cho ngoại lệ “BOLA GraphQL” toàn module. False positive scope chỉ cho root path đã xác minh; nested resolver cần finding và test riêng.

### Tình huống L — Một quyết định trái nghĩa với quy định

**Bối cảnh:** Ticket có approval của team lead nhưng rủi ro thuộc loại mà hợp đồng/luật hoặc chính sách doanh nghiệp yêu cầu khắc phục trước khi triển khai.

**Đánh giá:** Approval này **không có đủ thẩm quyền hoặc không thể chấp nhận**. Escalate tới chức năng thích hợp, áp dụng chính sách bắt buộc. Không hợp thức hóa bằng việc điền đủ ba trường `reason/approvedBy/expiresAt`.

## 26. Bài tập thực hành

### Bài 1 — Phân loại đúng bản chất

Có ba trường hợp:

1. Semgrep báo `innerHTML` nhưng dữ liệu là hằng do developer tạo, không có input.
2. CodeQL thấy SQL injection có chứng cứ, đội chưa sửa được.
3. ZAP không quét endpoint do login timeout.

**Yêu cầu:** Chọn `FALSE_POSITIVE`, `TEMPORARY_RISK_ACCEPTANCE` hay `COVERAGE_GAP` và giải thích bằng evidence.

**Gợi ý:** (1) có thể false positive **cho path cụ thể** sau review; (2) là true positive cần remediation/risk acceptance; (3) là coverage gap, không phải fixed.

### Bài 2 — Viết lý do đủ căn cứ

Từ câu “chưa sửa vì sắp release”, viết lại yêu cầu ngoại lệ gồm risk path, impact, nguyên nhân trễ, controls đã kiểm, owner, ticket, targetFixAt, expiry và điều kiện thu hồi.

**Yêu cầu bổ sung:** Không được gọi rủi ro thật là false positive.

### Bài 3 — Kiểm tra scope

Ngoại lệ áp cho:

```text
GET /api/documents/{id}
Role: VIEWER, tenant Alpha, own private document
Environment: staging
```

Quét thấy BOLA ở `PATCH /api/documents/{id}` trên production giữa tenant Alpha và Beta.

**Câu hỏi:** Ngoại lệ có áp dụng không? Vì sao?

**Gợi ý:** Không: method, environment, owner/tenant scenario khác. Không gộp bằng URL template hoặc CWE.

### Bài 4 — Time boundary

`effectiveFrom=2027-02-01T00:00:00Z`, `expiresAt=2027-03-01T00:00:00Z`. Đánh giá trạng thái tại:

- `2027-02-01T00:00:00Z`
- `2027-02-28T23:59:59Z`
- `2027-03-01T00:00:00Z`

**Gợi ý:** Trong mô hình `[start,end)`, hai thời điểm đầu có thể hợp lệ nếu approval/controls/scope đúng; thời điểm cuối đã expired.

### Bài 5 — Ai được phê duyệt?

Engineer viết finding, tự ghi `approvedBy=engineer` trong YAML và mở PR bypass gate.

**Yêu cầu:** Chỉ ra các checks về trusted identity, scope/version digest, authorization, separation of duties và audit.

### Bài 6 — Phê duyệt có điều kiện

Risk owner chấp thuận nếu WAF rule X và database least-privilege được xác minh. Sau ba ngày, WAF rule bị tắt.

**Câu hỏi:** CI/review process nên làm gì?

**Gợi ý:** Không tiếp tục áp exception mặc nhiên; kiểm control health, revoke/review/escalate theo policy, tìm remediation alternative.

### Bài 7 — Suppression và coverage

Một PR thêm `nosemgrep` tại một dòng và bổ sung cả đường dẫn thư mục vào `.semgrepignore`.

**Yêu cầu:** Phân biệt suppression hẹp và việc thay đổi coverage; thiết kế test chứng minh code khác cùng rule vẫn bị quét.

### Bài 8 — Dismiss không có expiry

Nền tảng code scanning cho dismiss alert nhưng không có trường expiresAt bắt buộc.

**Yêu cầu:** Thiết kế cách dùng risk register và scheduled CI check để kiểm ngày hết hạn, trạng thái review và cơ chế reopen khi hết hạn.

### Bài 9 — Test waiver trong production

Mutation thanh toán có side effect nên không thể active fuzz production.

**Yêu cầu:** Viết một ngoại lệ kiểm thử khác với chấp nhận vulnerability; nêu sandbox tests, evidence, scope, owner, expiry và coverage statement.

### Bài 10 — Finding đổi số dòng

Một approved exception gắn `FIND-2841` với code path cũ; sau refactor line đổi và rule ID đổi.

**Yêu cầu:** Quyết định tiếp tục exemption dựa trên stable identity, semantic equivalence và approval scope; nêu khi nào phải review lại.

### Bài 11 — Dashboard

Dự án có 7 open confirmed findings, trong đó 2 accepted risk còn hiệu lực, 1 exception expired và 3 false-positive suppressions.

**Câu hỏi:** Có thể báo “2 findings đã sửa vì accepted” không? Báo metrics thế nào?

**Gợi ý:** Không. Accepted risk vẫn là open confirmed; expired riêng và có thể block; false-positive suppressions là kết quả triage khác loại.

### Bài 12 — Đề xuất gia hạn

Một ngoại lệ đã gia hạn hai lần, rủi ro chưa đổi nhưng target fix liên tục trễ.

**Yêu cầu:** Viết tiêu chí quyết định cấp thẩm quyền cao hơn, lý do chậm, proof controls, alternative mitigation và deadline cuối. Không tự đổi expiry rồi giữ approval cũ.

## 27. Checklist trước khi áp dụng ngoại lệ

- [ ] Finding đã được triage đủ để phân biệt **true positive, false positive và coverage gap**.
- [ ] Exception type tương ứng với quyết định: false-positive suppression, temporary risk acceptance hoặc test waiver.
- [ ] Có exception ID, finding ID và risk path reference ổn định.
- [ ] Có service/repository/application namespace chính xác.
- [ ] Có scope theo environment, route/method/parameter hoặc source/sink/symbol khi liên quan.
- [ ] Không áp ngoại lệ cho toàn CWE/rule/repository nếu lý do chỉ chứng minh một đường.
- [ ] Lý do có dữ kiện, không chỉ “tool noisy”, “deadline” hoặc “internal”.
- [ ] Có bằng chứng từ Semgrep/CodeQL hoặc ZAP, test controls và phiên bản build.
- [ ] Có đánh giá impact, exploitability, exposure và residual risk phù hợp.
- [ ] Các compensating controls đã được **xác minh hoạt động**, có owner giám sát.
- [ ] Có remediation ticket/plan, deadline và trách nhiệm rõ.
- [ ] Có người đề nghị, risk owner, security reviewer và người phê duyệt theo policy.
- [ ] Approval actor có thẩm quyền tương xứng với mức rủi ro.
- [ ] Separation of duties được tuân thủ khi chính sách yêu cầu.
- [ ] Approval được kiểm từ workflow đáng tin, không chỉ một cờ YAML tự khai.
- [ ] Approval gắn với scope version/digest để tránh sửa nội dung sau ký duyệt.
- [ ] Có `effectiveFrom` và `expiresAt` rõ timezone, parse được.
- [ ] Expiry nằm trong policy maximum; không tạo ngày vô hạn.
- [ ] Có `nextReviewAt`, lịch giám sát và cảnh báo trước hạn.
- [ ] Tại đúng `expiresAt`, CI không còn cho phép ngoại lệ.
- [ ] Gia hạn yêu cầu lý do/đánh giá/approval mới, không tự thay date.
- [ ] Có triggers thu hồi sớm: exploit, tăng exposure, control fail, đổi scope, approval revoked.
- [ ] Suppression tại scanner không làm mất raw evidence và scan coverage.
- [ ] Semgrep `nosemgrep`/exclude có scope và comment/ticket được review.
- [ ] CodeQL/SARIF dismissal được nối tới logical finding và record governance.
- [ ] ZAP filters không che những routes/identities cần tiếp tục quét.
- [ ] Scanner không được disable rule/file toàn diện để làm reports “sạch”.
- [ ] Code mới hoặc finding mới cùng CWE không tự kế thừa ngoại lệ cũ.
- [ ] CI phân biệt `PASS_WITH_APPROVED_EXCEPTIONS` với `PASS` không có rủi ro.
- [ ] Coverage gaps, auth failures, parse errors được báo riêng, không đánh pass.
- [ ] Có unit tests cho expired/unauthorized/wrong-scope/approval-revoked.
- [ ] Có audit trail theo actor, thời gian, quyết định, version và evidence.
- [ ] Report/dashboard vẫn hiển thị residual risk, owner, expiry, renewal và trạng thái.
- [ ] Sau fix verified, ngoại lệ và suppression đã được đóng/gỡ; regression tests vẫn chạy.
- [ ] Không lưu token, cookie, secret hoặc PII trong exception fingerprint/report.

**Kết luận:** Một ngoại lệ bảo mật tốt không đơn thuần là **“bỏ qua cảnh báo”**. Đó là một **quyết định có bằng chứng và trách nhiệm**, giới hạn đúng **finding/risk path, asset, môi trường, operation**, được **người có thẩm quyền phê duyệt**, có **thời điểm hết hiệu lực**, biện pháp bù đắp, kế hoạch sửa và cơ chế thu hồi. Với **SAST** (Semgrep/CodeQL), cần tránh suppression làm mù code scanning; với **DAST** (ZAP), cần không đánh đồng alert filter với thiếu coverage. Trong **CI/CD**, policy engine phải kiểm lại approval, scope và expiry tại thời điểm áp dụng, giữ findings và residual risk hiển thị trung thực, và từ chối ngoại lệ quá hạn hoặc bị sửa ngoài phê duyệt. Đây là nền tảng để đội DevSecOps ưu tiên rủi ro minh bạch mà vẫn duy trì chất lượng kiểm thử và tiến độ khắc phục.

## Tài liệu tham khảo

- [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) — triage, quản lý lỗ hổng và vòng đời xử lý.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu và phạm vi kiểm chứng bảo mật ứng dụng.
- [NIST SP 800-37 Rev. 2 — Risk Management Framework](https://csrc.nist.gov/pubs/sp/800/37/r2/final) — quyết định, chấp nhận và giám sát rủi ro theo quản trị.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — đánh giá khả năng và tác động.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — hệ thống kiểm soát, phê duyệt và quản trị bảo mật.
- [NIST SSDF — Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — theo dõi, phát hiện, sửa và xác minh vấn đề trong SDLC.
- [MITRE CWE](https://cwe.mitre.org/) — taxonomy điểm yếu, không dùng CWE đơn lẻ làm identity.
- [FIRST CVSS](https://www.first.org/cvss/) — đánh giá mức nghiêm trọng kỹ thuật, cần kết hợp risk context.
- [Semgrep Documentation](https://semgrep.dev/docs/) — rules, suppressions, triage và scan configuration theo phiên bản.
- [CodeQL Documentation](https://codeql.github.com/docs/) và [GitHub Code Scanning Documentation](https://docs.github.com/en/code-security/code-scanning) — SARIF results, triage/dismiss và alert workflows.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — results, suppressions và fingerprints trong báo cáo phân tích tĩnh.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alerts, Alert Filters, Context, scan policies và authentication.

