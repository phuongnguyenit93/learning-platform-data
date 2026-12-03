# Tiêu chí đóng review

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **đóng security design review** nghĩa là gì; phân biệt hoàn tất đánh giá, chấp thuận thiết kế có điều kiện, chấp thuận phát hành và chấp nhận rủi ro.
2. Xác định tiêu chí đầu ra có thể kiểm chứng về **phạm vi, threat model, security invariants, quyết định kiến trúc, findings, bằng chứng, chủ sở hữu và thời hạn**.
3. Phân loại findings theo mức độ rủi ro và trạng thái xử lý; biết khi nào được đóng, khi nào phải chặn, khi nào cần ngoại lệ hoặc kiểm soát bù có phê duyệt.
4. Lập gói bằng chứng chứng minh nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn**, kiểm soát ranh giới tin cậy và giảm bề mặt tấn công đã được xét đến.
5. Thiết kế cổng quyết định (*review gate*) với người chịu trách nhiệm, điều kiện tiếp tục, điều kiện mở lại và kiểm chứng sau triển khai.
6. Thực hành đánh giá một hệ thống phân tán, quyết định **CLOSED / CONDITIONAL / BLOCKED** bằng dữ liệu thay vì cảm tính.

## 1. Đóng review không đồng nghĩa với “không còn lỗ hổng”

Một đội phát triển xây API xuất báo cáo theo yêu cầu. Kiến trúc dùng gateway, worker xử lý bất đồng bộ và kho lưu trữ đối tượng. Buổi review nhận diện rủi ro truy cập báo cáo của tenant khác, nguy cơ URL tải xuống còn hiệu lực quá lâu và thiếu audit cho thao tác xuất dữ liệu.

Cuối buổi, nhóm kết luận “các câu hỏi đã thảo luận xong” rồi đổi ticket review sang `Done`. Tuy nhiên, chưa có bằng chứng kiểm tra quyền ở worker, chưa quyết định thời hạn URL, chưa có người chịu trách nhiệm và kế hoạch cho audit. Quyết định đóng lúc này biến **việc đã họp** thành **bằng chứng an toàn** — một bước nhảy không có cơ sở.

Trong chương **Design review** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, *đóng review* là đưa ra một quyết định có thể giải trình về việc **các yêu cầu đánh giá đã được đáp ứng ở mức bằng chứng phù hợp và những rủi ro còn lại đã được xử lý hoặc tiếp nhận đúng thẩm quyền**. Review không bảo đảm hệ thống bất khả xâm phạm. Nó tạo một đường ra quyết định rõ ràng trước khi tiếp tục thiết kế hoặc triển khai.

### 1.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **OPEN** | Đang thu thập kiến trúc, threat model, yêu cầu hoặc bằng chứng | Tiếp tục phân tích |
| **BLOCKED** | Có thiếu hụt quan trọng, rủi ro chưa được giải quyết hoặc điều kiện bắt buộc chưa đạt | Không vượt cổng đã quy định; sửa và đánh giá lại |
| **CONDITIONAL** | Quyết định thiết kế có thể tiếp tục **trong phạm vi và điều kiện rõ**, vẫn có công việc cần hoàn thành trước cổng tiếp theo | Theo dõi điều kiện, owner, hạn và cổng phát hành |
| **CLOSED / ACCEPTED** | Các tiêu chí đóng tại **phạm vi review xác định** đều có bằng chứng và phê duyệt phù hợp | Bảo toàn hồ sơ, triển khai/kiểm tra các bước tiếp theo |
| **REOPENED** | Bằng chứng thay đổi, thiết kế đổi đáng kể hoặc xuất hiện rủi ro mới ảnh hưởng kết luận | Mở lại các mục liên quan, đánh giá lại trước khi tiếp tục |

Tên trạng thái chỉ là mô hình tham khảo; các công cụ quản lý công việc có thể dùng từ khác. Quan trọng là không nhập nhằng **đóng việc thảo luận** với **cho phép phát hành production**.

### 1.2. Ba quyết định khác nhau

- **Design review completed:** đã xem xét phạm vi và phương án; mọi finding có trạng thái rõ, bằng chứng và quyết định.
- **Design approved / conditionally approved:** phương án kiến trúc được chấp nhận trong phạm vi cụ thể, có thể kèm điều kiện phải hoàn thành.
- **Release/deployment approved:** artifact, cấu hình và kiểm thử thực tế thỏa cổng phát hành tương ứng.

Một bản vẽ có thể đạt review thiết kế khi bằng chứng về control vẫn là **kế hoạch kiểm thử có owner**, nhưng cổng production cần chứng minh control đã thực sự có hiệu lực. Review không được dùng để tự miễn trừ cổng triển khai.

## 2. Xác lập phạm vi và mốc kiến trúc được đánh giá

Không có phạm vi rõ, việc đóng review chỉ đúng cho một hình dung không xác định. Trước khi kết luận, phải biết **đã review phiên bản thiết kế nào, môi trường nào, luồng dữ liệu nào và những gì được loại khỏi phạm vi**.

### 2.1. Hồ sơ phạm vi tối thiểu

| Thành phần | Cần ghi rõ |
| --- | --- |
| `review_id` | ID ổn định của đợt review và liên kết tới change/project |
| `system/service` | Tên hệ thống, nhóm sở hữu, chức năng nghiệp vụ |
| `architecture_revision` | Sơ đồ, ADR, commit/spec hoặc bản thiết kế tham chiếu |
| `in_scope` | Endpoint, workflow, service, môi trường, tenant, dữ liệu, luồng async |
| `out_of_scope` | Thành phần không đánh giá và lý do; có review khác phụ trách hay không |
| `trust_boundaries` | Client–gateway, service–service, queue, dữ liệu, bên thứ ba, control plane |
| `assumptions` | Giả định về danh tính, quyền, cấu hình, hạ tầng, đối tác và trạng thái mặc định |
| `reviewers` / `owner` | Người review, người chịu trách nhiệm triển khai, người phê duyệt rủi ro |
| `decision_gate` | Kết luận này cho phép điều gì: coding, rollout canary hay production |

Ví dụ câu mô tả scope tốt:

> Review bản thiết kế `report-export v2`, gồm API tạo job, hàng đợi, worker, object storage và URL tải báo cáo trên production; xét cô lập tenant, quyền truy cập, thời hạn tài nguyên, telemetry, retry và lỗi bất đồng bộ. Không xét thuật toán tính toán dữ liệu trong báo cáo vì đã có review riêng được liên kết.

Câu “đã review tính bảo mật của hệ thống báo cáo” quá rộng để chứng minh độ phủ.

### 2.2. Sơ đồ ranh giới tin cậy phải khớp hệ thống thực tế

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"] --> G["API Gateway"]
    G --> A["Report API"]
    A --> DB[("Job / ownership DB")]
    A --> Q[("Message queue")]
    Q --> W["Report worker"]
    W --> OBJ[("Private object storage")]
    OBJ --> D["Download URL / response"]
    D --> U
    ID["Identity / policy service"] --> A
    ID --> W
    A --> LOG["Audit / telemetry"]
    W --> LOG
```

Trong review, cần hỏi:

1. Danh tính của người gọi được xác thực ở đâu? Worker có tin vào `user_id` do message tự khai không?
2. Quyền trên `report_id`, `tenant_id` và object key được kiểm tra ở từng bước nào?
3. Message lặp, đến trễ hoặc bị sửa có tạo xuất dữ liệu không được phép không?
4. Kho object có đường truy cập trực tiếp ngoài URL cấp cho đúng người không?
5. Nếu policy service hoặc audit sink không sẵn sàng, API/worker xử lý thế nào?
6. Có đường quản trị, batch, webhook, debug hoặc failover bỏ qua gateway không?

**Tiêu chí đóng:** mọi luồng và ranh giới có ảnh hưởng đáng kể phải được nhận diện, hoặc phần chưa khảo sát phải được ghi thành **giới hạn rõ và công việc có owner** trước cổng tương ứng.

## 3. Security invariants: tiêu chí đóng phải nói về kết quả bảo vệ

Một checklist chỉ liệt kê “dùng TLS”, “có log” hoặc “có WAF” thường không giải thích được liệu kiến trúc có an toàn hay không. Các công cụ đó là cách triển khai; **security invariants** là những thuộc tính phải luôn đúng.

### 3.1. Ví dụ invariants của dịch vụ xuất báo cáo

- **Danh tính:** chỉ principal đã xác thực hợp lệ được gửi yêu cầu tạo hoặc truy vấn job của mình.
- **Authorization:** người dùng chỉ đọc báo cáo thuộc tenant và phạm vi quyền hiện tại; không dựa vào ID dễ đoán làm bằng chứng sở hữu.
- **Ranh giới bất đồng bộ:** worker không tin `tenant_id` hoặc `role` tự khai trong payload; nó kiểm tra nguồn và ngữ cảnh có thẩm quyền.
- **Bí mật/dữ liệu:** object storage không mặc định công khai; URL tải có giới hạn đối tượng, hành động và thời hạn.
- **Idempotency:** request/event lặp không tạo nhiều lần xuất dữ liệu hoặc mở rộng quyền ngoài ý định.
- **Fail-safe:** khi không xác minh được quyền, không trả dữ liệu hoặc chuyển job sang trạng thái được coi là đã cho phép.
- **Accountability:** hành động tạo, tải, thay quyền và lỗi bảo mật có dấu vết vừa đủ để điều tra.
- **Cô lập:** việc truy cập của một tenant không cho phép đọc object, message hoặc log của tenant khác.

### 3.2. Ánh xạ nguyên tắc thiết kế an toàn

| Nguyên tắc | Câu hỏi lúc đóng review | Bằng chứng phù hợp |
| --- | --- | --- |
| **Least privilege** | Workload, người dùng và công cụ quản trị chỉ có quyền cần thiết? | Ma trận principal–action–resource, IAM policy, negative test |
| **Secure by default** | Cấu hình mặc định có từ chối truy cập nhạy cảm, không công khai dữ liệu? | Cấu hình mặc định, test thiếu identity/policy |
| **Defense in depth** | Khi một lớp bị lỗi hoặc bị bypass, còn lớp độc lập phù hợp? | Sơ đồ luồng, threat scenario, kiểm thử gateway bypass |
| **Fail-safe error handling** | Khi thiếu dữ liệu xác thực, policy lỗi, timeout hoặc message sai, hệ thống có mở quyền? | Fault injection, bảng quyết định trạng thái lỗi |
| **Trust boundaries** | Dữ liệu từ client, broker và đối tác được xác minh tại điểm nhận? | Data flow, contracts, input validation, source authentication |
| **Attack surface reduction** | Có endpoint, quyền, route, secret hoặc tích hợp nào không cần thiết? | Inventory route/IAM, quyết định tắt/gỡ |
| **Accountability** | Có đủ dấu vết để biết ai thay đổi gì, khi nào và dựa trên policy nào? | Audit schema, access controls, integrity/failure tests |

Một invariant có thể được thỏa bởi nhiều control khác nhau. Reviewer cần đối chiếu **bằng chứng và đường đi thực tế**, không chấm điểm dựa vào số lớp bảo vệ.

## 4. Quản lý findings để không “đóng vì đã ghi nhận”

### 4.1. Mỗi finding phải có hồ sơ giải quyết

| Trường | Nội dung bắt buộc |
| --- | --- |
| `finding_id` | ID duy nhất, liên kết review và tài liệu |
| `scenario` | Tác nhân, điều kiện, đường tấn công và hậu quả |
| `affected_scope` | Luồng, endpoint, hệ thống, phiên bản và môi trường |
| `security_invariant` | Điều kiện bảo vệ nào bị đe dọa |
| `risk_rating` | Mức rủi ro với giải thích về exposure, exploitability và impact |
| `remediation` | Thay đổi thiết kế hoặc kiểm soát dự kiến |
| `owner` / `due_at` | Người chịu trách nhiệm, mốc hoàn thành |
| `evidence` | Test, cấu hình, ADR, mã nguồn, threat model hoặc xác minh |
| `status` | Đang mở, đã sửa và xác minh, không liên quan, chấp nhận rủi ro có hạn |
| `approval` | Ai đánh giá tính đủ của giải pháp và ai chấp nhận rủi ro còn lại nếu có |

Ví dụ finding tốt:

> **DR-017 — Truy cập chéo tenant qua URL tải báo cáo.** API ký URL dựa vào `report_id` do client gửi nhưng chưa kiểm tra quyền sở hữu resource. Attacker biết ID của tenant khác có thể yêu cầu URL. **Hậu quả:** lộ dữ liệu tài chính. **Hướng sửa:** API kiểm tra tenant và quyền đọc trên resource từ kho có thẩm quyền trước khi ký URL; signed URL giới hạn key/hành động/TTL. **Bằng chứng đóng:** integration test cross-tenant trả từ chối, audit quyết định và kiểm tra object storage private. **Owner:** đội Report API.

Câu “nâng bảo mật URL” không đủ để người khác xác minh.

### 4.2. Trạng thái finding và điều kiện đóng

| Trạng thái | Khi nào dùng | Có thể tính là giải quyết cho review không? |
| --- | --- | --- |
| **OPEN / INVESTIGATING** | Thiếu thiết kế, chưa xác minh điều kiện tác động | Chưa; cần theo dõi hoặc chặn theo mức rủi ro |
| **FIX PROPOSED** | Đã nêu phương án nhưng chưa có bằng chứng | Chưa hoàn tất; có thể làm điều kiện của design gate |
| **FIXED / VERIFIED** | Control đã được triển khai trong phạm vi cần thiết, kiểm thử phù hợp PASS | Có, nếu bằng chứng khớp scope |
| **NOT APPLICABLE** | Có bằng chứng scenario không tồn tại trong phạm vi review | Có, nếu giả định và nguồn bằng chứng rõ |
| **MITIGATED** | Có kiểm soát bù làm giảm rủi ro nhưng nguyên nhân vẫn tồn tại | Chỉ theo chính sách, còn residual risk và kế hoạch sửa gốc |
| **RISK ACCEPTED** | Người có thẩm quyền chấp nhận rủi ro còn lại trong scope/thời hạn cụ thể | Có điều kiện; không phải `FIXED` |
| **DEFERRED** | Chuyển việc sang mốc/cổng sau có owner và điều kiện chặn | Chỉ nếu chính sách cổng cho phép và không mở đường rủi ro bị cấm |
| **FALSE POSITIVE** | Căn cứ phát hiện sai được chứng minh | Có; cần lưu lý do và khả năng kiểm tra lại |

Không đánh dấu `FIXED` khi mới có pull request, chưa chạy kiểm thử hoặc production vẫn dùng artifact cũ. Ngược lại, `NOT APPLICABLE` cần chứng cứ về điều kiện hệ thống, không thể chỉ ghi “không nghĩ sẽ bị khai thác”.

### 4.3. Severity không thay thế đánh giá theo ngữ cảnh

CVSS hoặc mức nghiêm trọng kỹ thuật có thể hữu ích với vulnerability cụ thể, nhưng design finding còn liên quan **logic phân quyền, đường dữ liệu, cấu hình mặc định, đặc quyền service và khả năng lạm dụng nghiệp vụ**. Xếp mức rủi ro phải xét:

- Tác nhân và khả năng tiếp cận: Internet, mạng nội bộ, đối tác, admin, tenant khác.
- Tài sản và tác động: dữ liệu cá nhân, thanh toán, quyền đặc biệt, tính toàn vẹn/khả dụng.
- Điều kiện khai thác: cần xác thực không, cần đoán ID, cần role hay cấu hình cụ thể.
- Control hiện hữu có thật sự chặn đường tấn công không.
- Phạm vi blast radius nếu service hoặc credential bị xâm phạm.
- Độ tin cậy của thông tin và các giả định chưa kiểm chứng.

Một lỗi cross-tenant có thể cần chặn review dù chưa có CVE và dù chưa có dấu hiệu bị khai thác. “Chưa thấy tấn công” không phải bằng chứng lỗ hổng không tồn tại.

## 5. Cổng đóng review theo năm nhóm tiêu chí

Năm nhóm giúp quyết định có tính lặp lại giữa các dự án và reviewer.

### 5.1. Gate A — Phạm vi và hiểu biết hệ thống đầy đủ

Đủ khi:

1. Có architecture revision và owner rõ, không dựa vào sơ đồ quá cũ.
2. Xác định luồng dữ liệu, phân loại tài sản, dữ liệu nhạy cảm, bên thứ ba và các trust boundary chính.
3. Phạm vi bao gồm đường chính, đường lỗi, admin, batch, async, failover và tích hợp có ảnh hưởng.
4. Giả định về service identity, authorization, network, data retention và deploy đã được kiểm chứng hoặc ghi hạn xác minh.
5. Các thay đổi loại khỏi phạm vi có review khác hoặc lý do chấp nhận rõ ràng.

**Không đạt** nếu API đã thêm đường truy cập trực tiếp sau gateway nhưng reviewer chỉ được xem sơ đồ của luồng qua gateway.

### 5.2. Gate B — Yêu cầu bảo mật và quyết định kiến trúc rõ

Đủ khi:

1. Security invariants được phát biểu dưới dạng hành vi có thể kiểm chứng.
2. Mỗi invariant quan trọng được ánh xạ tới control và enforcement point.
3. Đã thảo luận **least privilege, secure defaults, defense in depth, fail-safe**, cô lập tenant, xử lý secret và audit.
4. Có threat scenarios cho ranh giới mới hoặc phức tạp, nhất là input không tin cậy, async và đối tác.
5. Các phương án khác và trade-off quan trọng đã được ghi nhận trong ADR hoặc quyết định có liên kết.

**Không đạt** nếu tài liệu chỉ ghi “có authentication” nhưng không cho biết service nào kiểm tra quyền của resource.

### 5.3. Gate C — Bằng chứng và kế hoạch xác minh có thể truy vết

Đủ khi:

1. Bằng chứng phù hợp với rủi ro: threat model, review policy, prototype, security tests, IAM/config, kết quả fault injection hoặc phân tích luồng.
2. Mỗi bằng chứng có phiên bản/phạm vi/điều kiện chạy, người sở hữu và kết quả.
3. Test chỉ ra **kết quả mong đợi đối với đường trái phép**, không chỉ happy path.
4. Với control chưa triển khai, có test plan và **cổng sau bắt buộc** không được vượt trước khi PASS.
5. Có cách phát hiện nếu control thay đổi hoặc bị vô hiệu sau khi review.

**Không đạt** nếu “đã test” nhưng không biết đã test build nào, tenant nào hoặc ranh giới nào.

### 5.4. Gate D — Findings đã có quyết định và rủi ro còn lại được quản trị

Đủ khi:

1. Không còn finding vượt **ngưỡng chặn được tổ chức định nghĩa** mà thiếu xử lý hoặc ngoại lệ có thẩm quyền.
2. Findings đã sửa có bằng chứng khớp invariant và phạm vi.
3. Findings chuyển sang giai đoạn sau có owner, hạn, điều kiện chặn/tiếp tục rõ.
4. Mitigation/compensating control đã được thử tại đúng enforcement point; nêu giới hạn và residual risk.
5. Risk acceptance được ghi bằng người có thẩm quyền, phạm vi, lý do, hạn và trigger mở lại.

**Không đạt** nếu một finding truy cập trái phép dữ liệu còn mở nhưng reviewer đóng ticket vì nhóm phát triển hứa “sẽ xem sau”.

### 5.5. Gate E — Quyết định, phê duyệt và vòng đời tiếp theo có trách nhiệm

Đủ khi:

1. Có decision record ghi trạng thái, scope, version, người đưa ra quyết định và ngày.
2. Các điều kiện phát hành, migration, rollback/fail-safe và monitoring được bàn giao tới owner.
3. Người phê duyệt rủi ro còn lại **không bị đánh đồng** với người chỉ kiểm tra mã.
4. Mọi điều kiện của `CONDITIONAL` có cơ chế tự chặn khi chưa hoàn tất, không chỉ nằm trong comment.
5. Có trigger mở lại review khi kiến trúc, dữ liệu hoặc giả định thay đổi.

**Không đạt** nếu review được đánh dấu `CLOSED` nhưng không có ai chịu trách nhiệm các điều kiện chưa hoàn tất.

### 5.6. Bảng tóm tắt cổng

| Gate | Câu hỏi chính | Điều kiện tối thiểu để đóng |
| --- | --- | --- |
| **A — Scope** | Ta đã xem đúng hệ thống và luồng dữ liệu chưa? | Phiên bản, sơ đồ, giả định và ranh giới được xác nhận |
| **B — Security design** | Mục tiêu bảo vệ và control có khớp không? | Invariant và enforcement mapping rõ |
| **C — Evidence** | Có chứng cứ để kiểm tra nhận định không? | Bằng chứng liên kết tới control, test hoặc cổng tiếp theo |
| **D — Findings** | Những rủi ro còn lại được xử lý ra sao? | Không có blocker không giải quyết; ngoại lệ/owner hợp lệ |
| **E — Decision** | Ai chấp thuận và điều gì xảy ra sau đây? | Quyết định có thẩm quyền, điều kiện, thời hạn, trigger reopen |

Không nên biến bảng này thành một tổng điểm phần trăm. Có thể hoàn thành 95% hạng mục nhưng còn đúng một lỗi cho phép truy cập dữ liệu tenant khác; review vẫn có thể **BLOCKED**.

## 6. Đóng, đóng có điều kiện hay chặn: ra quyết định thế nào?

### 6.1. Logic quyết định minh họa

```text
function decide_review_gate(review):
    if review.scope_unknown_or_stale:
        return BLOCKED("Scope/architecture chưa được xác nhận")

    if review.critical_security_invariant_unaddressed:
        return BLOCKED("Thiếu bảo đảm an toàn bắt buộc")

    if review.has_unresolved_blocker_without_authorized_exception:
        return BLOCKED("Finding chặn chưa được giải quyết")

    if review.evidence_is_insufficient_for_current_gate:
        return BLOCKED("Chưa chứng minh được control trong phạm vi gate")

    if review.has_authorized_deferred_conditions:
        if every_condition_has_owner_deadline_and_next_gate:
            return CONDITIONAL("Chỉ tiếp tục trong scope/điều kiện đã duyệt")
        return BLOCKED("Điều kiện chưa có người chịu trách nhiệm")

    if review.approvals_complete and review.reopen_triggers_recorded:
        return CLOSED("Các tiêu chí cổng hiện tại đã đạt")

    return BLOCKED("Thiếu phê duyệt hoặc hồ sơ quyết định")
```

Đây là **pseudocode định hướng**, không phải chính sách bắt buộc cho mọi tổ chức. Ngưỡng blocker, quyền chấp nhận rủi ro và sự khác nhau giữa design gate/release gate phải được định nghĩa trong quy trình quản trị của dự án.

### 6.2. Điều kiện để dùng `CONDITIONAL`

Một kết luận có điều kiện phù hợp khi các mục còn lại **không phá hủy tính hợp lệ của quyết định thiết kế** và có cổng chắc chắn trước lúc phát sinh rủi ro.

Ví dụ:

- Review chấp nhận kiến trúc dùng policy engine theo resource.
- Việc triển khai negative tests thực tế còn chờ hoàn tất code.
- Có owner, test case, điều kiện “**không cho production rollout nếu chưa PASS**”, và hệ thống CI/release gate kiểm soát yêu cầu đó.
- Review đóng ở **giai đoạn thiết kế** với trạng thái `CONDITIONAL`, không ghi `production ready`.

Không phù hợp:

- Chưa biết policy engine có hoạt động trên đường batch hay không, nhưng vẫn cho phát hành production.
- Có lỗi cross-tenant đã tái hiện, chỉ gắn ticket “sửa sau” mà không có kiểm soát bù hoặc quyết định risk acceptance hợp lệ.
- Dùng một ngoại lệ có hạn nhưng không có cơ chế hết hạn hoặc điều kiện mở lại.

### 6.3. Phê duyệt ngoại lệ không xóa finding

**Risk acceptance** là quyết định chấp nhận rủi ro còn lại trong phạm vi và thời gian đã nêu, không phải bằng chứng lỗi đã sửa. Hồ sơ ngoại lệ tối thiểu gồm:

| Trường | Nội dung |
| --- | --- |
| `exception_id` | ID và liên kết tới finding |
| `scenario` | Đường tấn công, dữ liệu/tài sản và hậu quả |
| `scope` | Hệ thống, môi trường, client/tenant, thời hạn |
| `residual_risk` | Mức rủi ro còn lại và giới hạn của mitigation |
| `compensating_controls` | Vị trí, cấu hình, bằng chứng đang enforce |
| `owner` / `risk_approver` | Người sửa gốc và người đủ thẩm quyền chấp thuận |
| `expiry` / `review_date` | Ngày hết hạn và mốc đánh giá lại |
| `stop_conditions` | Khi nào phải ngừng hoạt động hoặc mở lại review |
| `remediation_plan` | Bước khắc phục nguyên nhân và bằng chứng dự kiến |

Một ngoại lệ không có thời hạn hoặc chỉ có câu “đội dự án chấp nhận” là hồ sơ yếu. Khi có quy định/kiểm soát bắt buộc không được miễn trừ, ngoại lệ nội bộ **không có quyền ghi đè** yêu cầu đó.

## 7. Bằng chứng nào đủ để chứng minh một control?

### 7.1. Thang bằng chứng theo mức trưởng thành

| Bằng chứng | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| **Mô tả thiết kế** | Ý định kiến trúc và vị trí control | Control đã hoạt động trong code hoặc production |
| **Policy/ADR đã review** | Quy tắc và trade-off được quyết định | Mọi đường gọi đều áp dụng đúng policy |
| **Code/config review** | Cách triển khai dự kiến trên version cụ thể | Đã deploy đúng version và không có drift |
| **Unit/security tests** | Một số hành vi ở lớp code | Đầy đủ ranh giới hệ thống và rollout production |
| **Integration/negative tests** | Hành vi qua nhiều thành phần, kể cả đường sai quyền | Không có route chưa biết hoặc phụ thuộc chưa liệt kê |
| **Fault injection** | Hành vi khi dependency lỗi/timeout/race | Mọi sự cố production đều được bao phủ |
| **Production evidence** | Control hiện đang áp dụng ở scope/digest cụ thể | Không thể bị bypass trong mọi tương lai |

Review có thể sử dụng nhiều loại bằng chứng kết hợp. Mức yêu cầu phụ thuộc **gate và hậu quả khi control thất bại**. Với API xem dữ liệu khách hàng, bằng chứng từ negative tests và chính sách phân quyền thực tế quan trọng hơn slide khẳng định “đã kiểm tra quyền”.

### 7.2. Test cases cần có cả đường từ chối

| Kịch bản | Bằng chứng mong đợi |
| --- | --- |
| Người dùng hợp lệ truy cập tài nguyên của mình | Thành công, audit đúng principal/action |
| Người dùng tenant A truy cập `report_id` của B | Bị từ chối; không rò rỉ URL hoặc metadata nhạy cảm |
| Chưa xác thực / token hết hạn | Bị từ chối ở enforcement point đúng |
| Worker nhận message có `tenant_id` giả mạo | Từ chối hoặc kiểm tra lại tại nguồn có thẩm quyền |
| Policy service timeout hoặc trả dữ liệu không hợp lệ | Không tự cho phép thao tác nhạy cảm |
| Object storage URL hết hạn / sai object | Không còn truy cập được object; TTL và quyền đã giới hạn |
| Client retry cùng job | Không tạo side effect lặp ngoài invariant |
| Gọi trực tiếp route nội bộ / admin | Không bypass authentication và authorization |
| Credential workload bị thu hồi | Không còn quyền tương ứng sau giới hạn trễ đã định |
| Audit sink lỗi hoặc mất event | Có cảnh báo và cách ứng xử đã xác định; không báo sai rằng audit đầy đủ |
| Failover sang vùng khác | Cấu hình bảo mật vẫn tương đương, không mở quyền |
| Đổi vai trò ngay trước khi tải | Quyền được đánh giá tại thời điểm phù hợp, tránh stale authorization |

Dữ liệu kiểm thử nên là dữ liệu giả, không dùng credential hoặc thông tin thật trong log, ảnh chụp hay báo cáo review.

### 7.3. Evidence phải có khả năng truy vết

Một liên kết `test passed` không đủ nếu không biết nó thuộc build nào. Tối thiểu ghi:

```yaml
# Mẫu minh họa, không phải schema bắt buộc của công cụ.
evidence_id: E-DR-017-03
finding_id: DR-017
control: per_resource_tenant_authorization
architecture_revision: report-export-v2
artifact_digest: sha256:EXAMPLE_ONLY
environment: staging
test: cross_tenant_download_denied
result: PASS
verified_at: "2026-12-03T05:00:00Z"
owner: report-team
link: "internal://test-artifact/placeholder"
```

Các giá trị ở trên chỉ là ví dụ, không trỏ tới tài nguyên có thật. Với dự án thật, lưu đường dẫn/ID tới nguồn bằng chứng có quyền truy cập phù hợp và liên kết tới artifact, policy revision, môi trường và ngày kiểm tra.

## 8. Quy trình đóng review có thể lặp lại

### 8.1. Luồng từ preflight tới quyết định

```mermaid
flowchart TD
    A["Nhận scope + architecture revision"] --> B["Xác nhận luồng dữ liệu, trust boundaries"]
    B --> C["Đánh giá invariant và threat scenarios"]
    C --> D["Tạo / cập nhật findings + owner"]
    D --> E["Thu bằng chứng và kiểm thử"]
    E --> F{"Còn blocker chưa xử lý?"}
    F -->|"Có"| G["BLOCKED: sửa hoặc đề xuất ngoại lệ theo thẩm quyền"]
    G --> D
    F -->|"Không"| H{"Có điều kiện chưa hoàn tất?"}
    H -->|"Có"| I["CONDITIONAL: ghi điều kiện, owner, deadline, next gate"]
    H -->|"Không"| J["CLOSED: phê duyệt phạm vi hiện tại"]
    I --> K["Theo dõi release gate và trigger reopen"]
    J --> K
```

**Thực thi trong cuộc họp:**

1. Trình bày scope và thay đổi kể từ lần review trước.
2. Xác nhận invariants và đường tấn công quan trọng.
3. Đi từng finding còn mở; hỏi bằng chứng nào chứng minh trạng thái.
4. Đánh giá điều kiện của những thay đổi chưa triển khai.
5. Chỉ rõ residual risk và quyền phê duyệt.
6. Ghi một kết luận duy nhất với lý do, điều kiện và người nhận bàn giao.

Không cần tổ chức cuộc họp dài cho mọi thay đổi nhỏ; các thay đổi hẹp có thể được review bất đồng bộ, miễn dấu vết và thẩm quyền vẫn rõ ràng.

### 8.2. Phân chia trách nhiệm

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **System/feature owner** | Xác nhận scope, triển khai control, chủ trì kế hoạch khắc phục |
| **Security reviewer** | Đánh giá threat model, invariant, bằng chứng và đưa kết luận chuyên môn |
| **Platform/IAM/SRE owner** | Xác nhận chính sách hạ tầng, identity, telemetry, rollback/fail-safe |
| **Data/privacy owner (khi liên quan)** | Đánh giá luồng dữ liệu, bên thứ ba, retention, quyền riêng tư |
| **Risk approver** | Chấp nhận residual risk đúng thẩm quyền khi chính sách cho phép |
| **Release owner** | Bảo đảm điều kiện từ design gate được kiểm tra tại release gate |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng nên tránh tình huống người tự đưa ra ngoại lệ cũng tự xác nhận “đã đủ an toàn” mà không có rà soát thích hợp đối với rủi ro lớn.

## 9. Mẫu biên bản đóng review có thể sử dụng lại

### 9.1. Decision record gọn và có hành động

```text
REVIEW ID: DR-2026-042 (minh họa)
System: Report Export API + asynchronous worker
Architecture revision: report-export-v2 / ADR-12
Scope: production design, API, queue, worker, object storage, download
Review gate: design approval (không phải production release)

Security invariants:
  - Resource và tenant authorization tại API + worker + download
  - Default deny với dữ liệu chưa được phép
  - Object storage private; signed URL giới hạn scope/thời hạn
  - Có audit cho export, download và thay đổi quyền

Findings:
  DR-017 [HIGH] Cross-tenant signed URL
    Status: FIXED / VERIFIED
    Evidence: integration test E-017-03, policy review, config revision
  DR-018 [MEDIUM] Audit delivery khi worker retry
    Status: DEFERRED
    Owner: Worker Team
    Due: trước production canary
    Release condition: test duplicate/retry + audit integrity PASS
  DR-019 [LOW] Dashboard nhãn metric quá chi tiết
    Status: FIX PROPOSED
    Owner: Observability Team
    Due: trước production; không xuất identifier cá nhân

Residual risk: Mô tả giới hạn của kiểm thử, đối tác và các giả định.
Decision: CONDITIONAL — được tiếp tục hoàn thiện code;
          production release BLOCKED cho đến khi DR-018/019 đạt điều kiện.
Approvals: security reviewer + feature owner; risk approval nếu cần.
Monitoring: cross-tenant denied, job failures, audit pipeline health.
Reopen triggers: đổi identity model, luồng storage, URL policy, vendor hoặc scope.
```

Biên bản không nhất thiết phải có định dạng này, nhưng phải trả lời được: **đã xem gì, còn gì chưa xong, ai chịu trách nhiệm, ai quyết định, bằng chứng nào và từ thời điểm nào**.

### 9.2. Không lưu dữ liệu nhạy cảm trong hồ sơ review

Sơ đồ hệ thống, tên endpoint nội bộ, danh sách quyền, log lỗi và bằng chứng lỗi phân quyền có thể chứa thông tin hữu ích cho attacker. Gói review cần quyền đọc phù hợp, lưu tại nơi có kiểm soát, không chứa mật khẩu, private key, token thật hay dữ liệu khách hàng không cần thiết.

Với bằng chứng từ môi trường test, dùng định danh giả và artifact reference. Việc chia sẻ rộng một bằng chứng PoC có thể tạo rủi ro mới, vì vậy quản trị quyền truy cập là một phần của quy trình review.

## 10. Tình huống thực hành: có nên đóng review hệ thống xuất báo cáo?

### 10.1. Bối cảnh

Một nền tảng SaaS nhiều tenant chuẩn bị phát hành chức năng **xuất dữ liệu hoạt động**. Tài liệu thiết kế gồm API, queue, worker và storage. Buổi review đầu tìm ra bốn vấn đề:

| Finding | Mức rủi ro sơ bộ | Trạng thái mới nhất |
| --- | --- | --- |
| **DR-101:** API tải báo cáo ký URL từ `report_id` nhưng không xác minh tenant | Cao | Đã có PR sửa; test cross-tenant chưa chạy |
| **DR-102:** Worker đọc `tenant_id` trực tiếp từ message không tin cậy | Cao | Đã thiết kế cơ chế tra cứu owner trong DB; chưa triển khai |
| **DR-103:** URL tải có TTL dài hơn nhu cầu nghiệp vụ | Trung bình | Đã đề xuất giảm TTL và giới hạn object key; config chưa deploy |
| **DR-104:** Không có cảnh báo khi audit sink ngừng hoạt động | Trung bình | Đã triển khai health metric ở staging; chưa kiểm tra fault injection |

Nhóm phát triển đề xuất:

> “Đóng review vì đã biết cả bốn vấn đề và đều có ticket. Những việc còn lại sẽ giải quyết khi code xong.”

### 10.2. Phân tích theo năm gate

**Gate A — Scope:** nếu sơ đồ đã bao gồm API, worker, storage, tuyến truy cập trực tiếp và tenant boundary thì có thể đạt. Nếu chưa xét batch/route phụ hoặc không xác định được ai tạo message, vẫn phải hoàn thiện scope.

**Gate B — Design:** invariant cross-tenant và nguồn danh tính của worker đã được viết, nhưng cần xác nhận cơ chế tra cứu owner tại **điểm thực thi** và không có đường bỏ qua. Đề xuất giải pháp là một bước tiến, không phải bằng chứng triển khai.

**Gate C — Evidence:** PR chưa kiểm thử, config chưa deploy và fault injection chưa chạy. Chưa đủ để khẳng định các kiểm soát trong production đã hoạt động.

**Gate D — Findings:** DR-101 và DR-102 là lỗi có nguy cơ đọc dữ liệu tenant khác. Không nên coi là “đã sửa” chỉ vì có ticket/PR. Chúng vẫn là blocker đối với cổng phát hành production.

**Gate E — Decision:** có thể xem xét `CONDITIONAL` cho **giai đoạn thiết kế** nếu phương án được reviewer đánh giá đủ, có owner, due date và cổng tự chặn production. Nhưng **không được ghi CLOSED/production approved** ở trạng thái chứng cứ hiện tại.

### 10.3. Quyết định khuyến nghị trong tình huống

**Kết luận:** `BLOCKED` đối với production release. Với design gate, có thể `CONDITIONAL` nếu các phương án kiến trúc đã được xác nhận, tất cả điều kiện cụ thể và được kiểm soát tại cổng sau.

**Điều kiện cần có trước phát hành:**

1. DR-101: test cross-tenant và unauthorized download PASS trên artifact tương ứng; kiểm tra object storage private và phạm vi signed URL.
2. DR-102: worker tra cứu quyền từ nguồn có thẩm quyền; message giả `tenant_id` không thể xuất dữ liệu tenant khác.
3. DR-103: TTL và quyền object key được cấu hình, kiểm thử URL hết hạn, cố dùng URL của object khác.
4. DR-104: thử audit sink lỗi, xác nhận phát hiện/cảnh báo và hành vi ứng dụng theo chính sách.
5. Có owner và bằng chứng đúng build/môi trường cho từng điều kiện; release gate xác minh lần cuối.

**Phần rủi ro không tự biến mất:** dù mọi kiểm thử trên đạt, lỗi phát sinh từ nhà cung cấp lưu trữ hoặc cấu hình production sai khác staging vẫn có thể tồn tại. Cần theo dõi drift và triển khai canary với điều kiện dừng.

### 10.4. Câu hỏi tự luyện

Giả sử DR-101 đã có test PASS nhưng môi trường production dùng một ingress khác staging, cho phép gọi thẳng backend qua một route cũ. Bạn có nên đóng review không?

**Gợi ý:** test PASS cho tuyến đã thử không chứng minh tuyến cũ đã được kiểm soát. Cần cập nhật scope/data flow, thử direct-origin, phân quyền tại backend, đánh giá lại risk rating và **mở lại finding hoặc review** vì một giả định cốt lõi không còn đúng.

## 11. Điều kiện mở lại review sau khi đã đóng

Đóng review là quyết định **gắn với một phiên bản thiết kế và các giả định**, không phải giấy phép sử dụng vô thời hạn cho mọi thay đổi.

Các trigger thường cần đánh giá lại:

- Thêm API, event, worker, cron job hoặc tuyến kết nối không nằm trong sơ đồ cũ.
- Thay đổi authentication/authorization model, policy engine, trust boundary hoặc người cấp identity.
- Thêm đối tác, SDK, nhà cung cấp lưu trữ/AI, thay đổi vùng lưu hoặc mục đích xử lý dữ liệu.
- Tăng đặc quyền service account, mở ingress/egress hoặc thay đổi cơ chế lưu secret.
- Đổi cách xử lý dữ liệu nhạy cảm, tenant isolation, signed URL, retention hoặc audit.
- Phát hiện đường bypass, vulnerability mới có ảnh hưởng lớn, sự cố bảo mật hoặc bằng chứng test cũ không còn đúng.
- Thay đổi bản chất của compensating control, hết hạn ngoại lệ hoặc mất hiệu lực cơ chế giảm rủi ro.
- Triển khai version/build/config khác đáng kể so với revision đã review.

### 11.1. Đánh giá lại theo mức thay đổi

Không nhất thiết làm lại toàn bộ review từ đầu. Có thể dùng **delta review** nếu chứng minh được ranh giới tác động:

1. Xác định thay đổi và những invariants bị tác động.
2. Đối chiếu data flow, trust boundary, IAM và dependency.
3. Mở lại findings liên quan; thêm findings mới nếu phát hiện đường tấn công mới.
4. Thu bằng chứng cho version mới và quyết định lại gate.
5. Ghi liên kết giữa review cũ, delta review và artifact mới.

Khi không thể chứng minh phạm vi delta, nên mở rộng đánh giá thay vì giữ một kết luận cũ đã mất điều kiện áp dụng.

## 12. Những sai lầm phổ biến khiến review bị đóng quá sớm

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| “Buổi họp xong tức review xong” | Chưa có quyết định đối với findings | Cần decision record và exit criteria |
| “Có ticket là đã xử lý” | Issue vẫn mở, không có bằng chứng hiệu lực | Trạng thái finding gắn với bằng chứng/test |
| “PR merged nên control đã hoạt động” | Config/artifact production có thể chưa triển khai | Gắn evidence với digest, revision và release gate |
| Chỉ đọc happy path | Bỏ sót bypass, lỗi quyền, retry và fail-safe | Negative tests, fault injection và cross-tenant tests |
| “Có WAF nên lỗi authorization được bù đủ” | WAF khó kiểm soát quyền theo resource | Sửa ở enforcement point, đánh giá residual risk |
| Dựa vào một điểm severity | Không phản ánh đường khai thác/ngữ cảnh | Phân tích exposure, impact, trust boundary và control |
| Chấp nhận rủi ro trong comment | Không biết scope, owner, hạn hoặc thẩm quyền | Hồ sơ exception chính thức, expiry và trigger |
| Bỏ qua worker/batch | Đường async vẫn xử lý dữ liệu trái quyền | Review toàn bộ đường data flow |
| Chấp thuận production từ design draft | Thực thi chưa kiểm chứng | Tách design gate và release gate |
| “Không có alert nên an toàn” | Telemetry có thể thiếu hoặc tấn công chưa xảy ra | Coverage/health tests và threat model |
| Không lưu architecture revision | Không biết kết luận áp dụng với phiên bản nào | Gắn ADR/spec/build/config vào decision |
| Không có trigger reopen | Kiến trúc thay đổi nhưng kết luận cũ vẫn được viện dẫn | Định nghĩa delta review và điều kiện mở lại |
| Reviewer tự cấp ngoại lệ ngoài thẩm quyền | Rủi ro chưa được chủ thể đúng chấp nhận | Phân định security assessment và risk approval |
| Ghi CLOSED khi còn blocker nghiêm trọng | Tạo tín hiệu an toàn giả cho downstream | Quy tắc gate chặn rõ và không cho bypass tùy tiện |

## 13. Checklist đóng security design review

### A. Phạm vi và threat model

- [ ] Có `review_id`, chủ sở hữu, architecture revision và phạm vi môi trường rõ.
- [ ] Có sơ đồ luồng dữ liệu, trust boundaries, tài sản quan trọng và các loại dữ liệu nhạy cảm.
- [ ] Đã xét API, worker, batch, webhook, đường quản trị, failover và nhà cung cấp liên quan.
- [ ] Đã ghi giả định quan trọng và các phần ngoài phạm vi, kèm lý do hoặc review phụ trách.
- [ ] Threat scenarios liên quan đến danh tính, quyền, dữ liệu, side effect và lỗi đã được nhận diện.

### B. Kiểm soát và bất biến

- [ ] Security invariants có thể kiểm chứng và được ánh xạ tới enforcement point.
- [ ] Least privilege được kiểm tra theo principal, action, resource, tenant và môi trường.
- [ ] Secure defaults, fail-safe và bảo vệ khi thiếu danh tính/policy có mô tả hành vi cụ thể.
- [ ] Defense in depth, đường bypass và giảm bề mặt tấn công được đánh giá.
- [ ] Secrets, audit, retention và quyền riêng tư phù hợp dữ liệu xử lý.

### C. Findings và bằng chứng

- [ ] Mỗi finding có ID, scenario, mức rủi ro, owner, deadline và trạng thái đúng nghĩa.
- [ ] Finding đánh dấu `FIXED` hoặc `NOT APPLICABLE` có bằng chứng kiểm chứng được.
- [ ] Các test bao phủ đường cho phép, từ chối, cross-tenant, lỗi dependency và điều kiện race thích hợp.
- [ ] Evidence khớp architecture revision, artifact/config và môi trường thực tế.
- [ ] Không còn blocker không xử lý; mitigation/exception được đánh giá và phê duyệt đúng thẩm quyền.
- [ ] Rủi ro còn lại, giả định và giới hạn của các kiểm soát bù được ghi rõ.

### D. Quyết định và bàn giao

- [ ] Đã phân biệt design review approval với release approval.
- [ ] Có trạng thái `CLOSED`, `CONDITIONAL` hoặc `BLOCKED` cùng lý do có thể kiểm tra.
- [ ] Điều kiện còn lại có owner, deadline, bằng chứng dự kiến và cổng không được vượt trước khi hoàn tất.
- [ ] Người phê duyệt phù hợp đã xác nhận; risk acceptance không bị gộp với security review.
- [ ] Runbook, monitoring, rollback/fail-safe và cảnh báo sai lệch đã được bàn giao.
- [ ] Có trigger reopen/delta review khi kiến trúc, quyền, dữ liệu, đối tác hoặc nguy cơ thay đổi.
- [ ] Hồ sơ review được lưu với quyền truy cập phù hợp, không chứa secrets hoặc dữ liệu nhạy cảm không cần thiết.

## 14. Tự đánh giá sau bài học

Hãy thử trả lời ba câu hỏi trước khi tham gia một cuộc review thực tế:

1. **Một finding “Cao” còn ở trạng thái `MITIGATED` nhưng chưa có bản sửa gốc. Có được đóng review không?**  
   Phụ thuộc chính sách, gate, bằng chứng giảm rủi ro, mức rủi ro còn lại và người phê duyệt. Không được tự coi mitigation là `FIXED` hoặc cho phép vượt gate có yêu cầu bắt buộc chưa đạt.
2. **Nếu một test cross-tenant PASS trên staging nhưng kiến trúc production khác đường truy cập, test có đủ không?**  
   Không. Phải xác minh ranh giới và cấu hình production, hoặc áp điều kiện chặn cho cổng phát hành tới khi có bằng chứng tương ứng.
3. **Ai được quyết định một rủi ro còn lại có thể chấp nhận?**  
   Người có thẩm quyền theo cơ chế quản trị của tổ chức; security reviewer có thể đánh giá kỹ thuật nhưng không tự động có quyền chấp nhận mọi rủi ro thay chủ sở hữu.

Bài học quan trọng: khi chuẩn bị đóng review, đừng chỉ hỏi **“Chúng ta đã thảo luận mọi thứ chưa?”**, mà hãy hỏi **“Bằng chứng nào cho phép đi tiếp một cách an toàn, và điều gì sẽ ngăn hệ thống đi tiếp nếu bằng chứng đó không còn đúng?”**

## Kết luận

**Tiêu chí đóng review** giúp biến rà soát thiết kế bảo mật từ hoạt động trao đổi ý kiến thành một quyết định kiến trúc có thể kiểm chứng. Một review chỉ nên được đóng trong phạm vi cụ thể khi **đã xác định đúng hệ thống và ranh giới tin cậy, có security invariants rõ, kiểm soát phù hợp, findings được quyết định có bằng chứng, rủi ro còn lại có chủ sở hữu và phê duyệt đúng thẩm quyền, các điều kiện tiếp theo được kiểm soát**. Tách design gate khỏi release gate, lưu dấu vết quyết định và định nghĩa trigger mở lại giúp hệ thống tiếp tục tiến hóa mà không đánh mất những nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn.
