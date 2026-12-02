# Priority rule: Quy tắc ưu tiên trong ngôn ngữ chính sách phân quyền

## 1. Priority rule là gì và giải quyết vấn đề nào?

Trong chương **Policy language** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **priority rule** là cơ chế xác định **quy tắc phân quyền nào được xét hoặc được chọn trước** khi nhiều rule cùng có liên quan đến một yêu cầu. Cơ chế này phải được định nghĩa bằng **ngữ nghĩa rõ ràng, có thể kiểm thử**, thay vì dựa vào thứ tự tình cờ của file, câu lệnh SQL hoặc vòng lặp.

Một quyết định phân quyền được đánh giá theo **subject – action – resource – context**. Ví dụ:

~~~text
subject:  alice, role=FinanceExporter, tenant=A
action:   report:export
resource: report R17, tenant=A, classification=restricted
context:  session assurance=standard, time=10:00
~~~

Hệ thống có hai rule:

- **Rule A:** FinanceExporter được xuất báo cáo được chia sẻ cho mình.
- **Rule B:** Báo cáo phân loại restricted chỉ được xuất khi phiên đã hoàn thành xác thực mạnh.

Nếu máy đánh giá chọn Rule A trước rồi dừng với PERMIT, Alice có thể xuất báo cáo mà chưa step-up. Nếu Rule B là điều kiện chặn bắt buộc, nó phải được áp dụng cho dù Rule A trông có vẻ cụ thể hoặc xuất hiện trước trong file.

**Priority rule** cung cấp một cách mô hình hóa sự ưu tiên giữa các quy tắc có thể xung đột. Tuy nhiên, mức priority chỉ có ý nghĩa **trong thuật toán combining đã được quy định**: cùng một tập rule có thể cho kết quả khác nhau giữa mô hình *first applicable*, *deny overrides* và *highest priority wins*. Không có một hệ quy tắc ưu tiên duy nhất áp dụng mặc định cho mọi PDP hoặc ngôn ngữ policy.

### Kết quả cần đạt

Sau bài học, người học có thể:

1. Mô tả cấu trúc rule, condition, effect, priority và phạm vi áp dụng.
2. Phân biệt **priority**, **specificity**, **evaluation order**, **deny precedence** và **policy combining algorithm**.
3. Thiết kế cách xử lý khi hai rule cùng match, bằng priority hoặc cùng priority, hoặc khi thuộc tính chưa xác định.
4. Bảo vệ ranh giới tenant, ACL/ownership và những guardrail bắt buộc trước các PERMIT có độ ưu tiên cao.
5. Viết bộ đánh giá rule có ngữ nghĩa xác định, default deny và fail closed.
6. Kiểm thử precedence, RBAC/ABAC, xung đột scope, policy version, cache và bypass ở server.

## 2. Mô hình tối thiểu của một rule

Một policy rule thường có các thành phần:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **ruleId** | Định danh duy nhất để audit và quản lý | report-export-stepup |
| **target/selector** | Xác định nhóm action/resource/subject mà rule quan tâm | action=report:export, resourceType=report |
| **condition** | Biểu thức RBAC, ABAC, ACL, tenant, ngữ cảnh | resource.classification=restricted và assurance không đủ |
| **effect** | Kết quả khi rule match | PERMIT hoặc DENY |
| **priority** | Giá trị dùng để chọn nhóm rule được xét trước | 900 |
| **scope** | Giới hạn dữ liệu khi PERMIT | chỉ department D1, ẩn customerEmail |
| **obligations** | Việc PEP phải thực hiện trước/trong khi xử lý | audit, step-up, approval |
| **policyVersion** | Phiên bản tập rule dùng đánh giá | report-v12 |

Không phải ngôn ngữ policy nào cũng hỗ trợ toàn bộ các trường. Một số ngôn ngữ có **policy set**, **combining algorithm** hoặc cơ chế **relation/attribute** thay vì priority số; một số có điều kiện hoàn tất nghĩa vụ thay vì effect CHALLENGE. Bài này dùng một **DSL minh họa** để giải thích các lựa chọn thiết kế, không khẳng định đó là cú pháp của một sản phẩm cụ thể.

### Dạng rule khái niệm

~~~yaml
id: deny-restricted-export-without-strong-session
target:
  action: report:export
  resourceType: report
effect: DENY
priority: 900
when:
  all:
    - resource.classification == restricted
    - context.assuranceLevel != strong
reasonCode: STEP_UP_REQUIRED_FOR_RESTRICTED_EXPORT
~~~

Rule này chỉ match khi action và resource type tương ứng, và điều kiện về phân loại báo cáo cùng mức đảm bảo xác thực đã được xác minh. Nếu thiếu thuộc tính assuranceLevel bắt buộc, bộ máy không được mặc định biến điều kiện thành false rồi rơi xuống một rule PERMIT yếu hơn.

**Đặt priority là 900 không tự biến rule thành guardrail tuyệt đối.** Nếu policy evaluator dùng first-applicable theo thứ tự khác, hoặc cho phép một PERMIT có priority cao hơn, bảo vệ vẫn có thể bị vượt qua. Với bất biến không được phép phá vỡ như cách ly tenant, nên thiết kế **lớp mandatory guardrail độc lập** hoặc thuật toán combining có bảo đảm tương đương.

## 3. Priority khác specificity, deny precedence và evaluation order

Những khái niệm dễ bị trộn lẫn:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Priority** | Rule nào có thứ hạng cao hơn theo quy ước? | priority=900 > priority=500 |
| **Specificity** | Điều kiện nào bao phủ tập yêu cầu hẹp hơn? | rule theo report R17 hẹp hơn rule theo mọi report |
| **Evaluation order** | Rule nào được tính trước về mặt thực thi? | duyệt theo index sau khi sort |
| **Deny precedence** | Khi có Permit và Deny xung đột thì loại nào thắng? | deny-overrides |
| **Policy combining** | Tổng hợp mọi kết quả rule như thế nào? | first-applicable, deny-overrides, priority-first |
| **Mandatory guardrail** | Điều kiện nào không bị một rule Permit bình thường ghi đè? | tenant isolation, revocation invariant |

**Specificity không mặc nhiên là priority.** Một rule hẹp hơn không tự động thắng rule rộng hơn trừ khi engine định nghĩa như vậy. Ví dụ:

~~~text
Rule 1: PERMIT report:export nếu subject.id == alice  (rất cụ thể)
Rule 2: DENY report:export nếu resource.tenantId != subject.tenantId
~~~

Nếu lấy rule “cụ thể nhất” thắng, Alice có thể vượt ranh giới tenant, điều hoàn toàn không được chấp nhận. Cần tách tenant isolation thành guardrail hoặc áp dụng deny precedence được chứng minh đúng ở cấp tổng hợp.

**Evaluation order không đủ:** việc chạy rule sớm chỉ có ý nghĩa nếu thuật toán dừng hoặc quyết định dựa trên vị trí. Nếu evaluator thu thập tất cả các match rồi thực hiện deny-overrides, thứ tự đánh giá không nhất thiết làm thay đổi kết quả (ngoại trừ hành vi lỗi/side effects cần được thiết kế riêng).

## 4. Ba chiến lược kết hợp rule thường gặp

Để tránh hiểu sai priority, so sánh các ngữ nghĩa có chủ đích:

### 4.1. First applicable

Đánh giá rule theo thứ tự có ý nghĩa; rule đầu tiên **áp dụng** được lựa chọn. Nếu cùng tập rule được sắp theo priority giảm dần, đó là dạng **priority-first applicable**.

~~~text
policy:
  R1: priority=900, DENY nếu restricted và session chưa strong
  R2: priority=500, PERMIT nếu FinanceExporter và có ACL
  R3: priority=0,   DENY mọi report:export còn lại
~~~

Với Alice, báo cáo restricted, session standard: R1 match ⇒ DENY. Khi session strong, R1 không match, R2 có thể PERMIT nếu ACL và tenant đúng.

**Điểm yếu:** Nếu ai đó thêm R0 PERMIT priority=1000 cho role Admin, R1 có thể không bao giờ được xét. Khi đó deny rule trước đây không còn là “bất khả ghi đè”. Bảo vệ bắt buộc phải được xử lý ngoài tập rule thông thường hoặc có rule precedence riêng.

### 4.2. Deny overrides

Nếu ít nhất một rule áp dụng kết quả DENY, hệ thống DENY theo semantics đã định. PERMIT chỉ có hiệu lực khi không có DENY thắng và thông tin đánh giá đủ xác định. **Priority số có thể chỉ để tối ưu hóa, hiển thị hoặc không được engine sử dụng để quyết định cuối cùng**.

Lợi ích: một quy tắc chặn bắt buộc có thể bảo vệ trước PERMIT tổng quát. Hạn chế: một DENY quá rộng có thể vô hiệu nhiều PERMIT hợp lệ, tạo lỗi availability. Cũng cần làm rõ cách engine kết hợp các trạng thái INDETERMINATE.

### 4.3. Priority-first với quy tắc tie rõ ràng

Đánh giá theo **nhóm priority giảm dần**. Nhóm có kết quả áp dụng đầu tiên quyết định:

1. Nếu trong nhóm có DENY hợp lệ ⇒ DENY.
2. Nếu không có DENY nhưng có rule liên quan không thể đánh giá ⇒ INDETERMINATE, không rơi xuống PERMIT ở priority thấp hơn.
3. Nếu có đúng một PERMIT hợp lệ ⇒ PERMIT cùng scope/obligations.
4. Nếu có nhiều PERMIT xung đột về scope/obligations ⇒ từ chối cấu hình khi load hoặc trả INDETERMINATE; không tự kết hợp mở rộng quyền.
5. Nếu không rule nào áp dụng ⇒ chuyển sang nhóm priority thấp hơn.
6. Không nhóm nào quyết định ⇒ default deny.

Đây là **thuật toán đề xuất minh họa** của bài học, không phải quy định của mọi policy language. Những policy engine khác có thể chọn deny-overrides ở mọi priority, permit-overrides, only-one-applicable hoặc thuật toán riêng.

### Bảng so sánh kết quả

Giả sử cả hai rule match và không có guardrail riêng:

| Rule A | Rule B | First-applicable ưu tiên A | Deny-overrides | Priority-first (priority B cao hơn) |
| --- | --- | --- | --- | --- |
| PERMIT priority 500 | DENY priority 900 | PERMIT | DENY | DENY |
| DENY priority 500 | PERMIT priority 900 | DENY | DENY | PERMIT |
| PERMIT priority 800 | PERMIT priority 800 nhưng scope khác | PERMIT theo thứ tự | PERMIT, scope tùy engine | Ambiguous ⇒ từ chối/INDETERMINATE |

Hàng thứ hai minh họa nguy cơ: nếu DENY 500 là bảo vệ bắt buộc, chiến lược priority-first có thể sai khi Permit 900 thắng. **Phải quyết định thuộc tính nào của hệ thống được phép ghi đè và điều kiện nào tuyệt đối không được ghi đè.**

## 5. Quy ước priority: Thứ tự, miền giá trị và cách xử lý tie

Trước khi viết rule, ngôn ngữ phải trả lời những câu hỏi:

1. Số **lớn hơn** có nghĩa ưu tiên hơn hay ngược lại?
2. Cho phép trùng priority không? Nếu có, combining trong cùng priority là gì?
3. Rule cùng priority nhưng khác target có xung đột không?
4. Priority có hiệu lực **trong một policy set** hay xuyên tất cả policy/tenant?
5. Có cấp policy hierarchy nào không bị priority ở cấp con ghi đè?
6. Thiếu field priority thì dùng mặc định gì? Có chấp nhận không?
7. Rule có thể thay đổi priority mà không tạo version mới không?
8. Khi cập nhật priority, kết quả đã cache có bị vô hiệu không?

**Quy ước minh họa của bài:** priority là số nguyên trong miền 0–1000, **giá trị cao hơn được xét trước**; priority trùng được đánh giá theo nhóm, DENY thắng trong nhóm, UNKNOWN chặn PERMIT, nhiều PERMIT xung đột được coi là cấu hình không hợp lệ. Các guardrail nền tảng nằm ngoài thứ tự ưu tiên này.

Miền giá trị nên có giới hạn được validate. Không nhận chuỗi, NaN, giá trị vô cực, số thập phân hoặc overflow rồi để quá trình sort tự xử lý; những sai khác ngôn ngữ hoặc kiểu dữ liệu có thể gây kết quả khó dự đoán.

### Không dùng thứ tự file làm tie-break ngầm

Hai rule cùng priority, một DENY và một PERMIT, có thể bị đảo khi tải từ database hoặc khi formatter sắp file YAML. Nếu engine tùy thuộc thứ tự đó, quyền truy cập sẽ thay đổi mà không có thay đổi policy có ý nghĩa. Nên **cấm conflict không có quy tắc xử lý** hoặc định nghĩa tie resolution mang tính quyết định, có test.

**Không chọn rule theo ruleId nhỏ nhất như một cách “giải quyết bảo mật”**, trừ khi đó là ngữ nghĩa được thiết kế và phê duyệt; ưu tiên từ điển thường không phản ánh rủi ro. ID chỉ nên dùng làm thứ tự trình bày để tạo log xác định sau khi kết quả an toàn đã được quyết định.

## 6. Ba trạng thái của predicate: True, False, Unknown

Nhiều bug priority xuất phát từ việc code xem mọi lỗi đọc thuộc tính là false:

~~~text
R1: priority 900, DENY khi session.assurance != strong
R2: priority 500, PERMIT khi role=FinanceExporter
~~~

Nếu session.assurance **không tồn tại do attribute provider lỗi**, không thể kết luận R1 không match rồi cho R2 PERMIT. Tùy semantics:

- **MATCH:** target/condition đủ dữ liệu và rule áp dụng.
- **NO_MATCH:** có đủ dữ liệu đáng tin cậy để kết luận rule không áp dụng.
- **UNKNOWN:** dữ liệu thiếu, kiểu sai, provider lỗi hoặc predicate không đánh giá được.

Khi một rule priority cao có thể chặn quyền nhưng UNKNOWN, engine cần **fail closed** thay vì tự nhảy tới lower-priority PERMIT. Với rule mà selector action/resource không liên quan rõ ràng, có thể bỏ qua mà không cần truy vấn thuộc tính đắt tiền; nhưng khi selector cũng không xác định thì không được giả định NO_MATCH tùy tiện.

### Ví dụ RBAC: Thiếu role và không có role là hai trường hợp khác nhau

Nếu authorization authority trả danh sách role đầy đủ, đã xác thực, kết quả “Alice không có FinanceExporter” là **false**. Nếu dịch vụ role store timeout khiến danh sách không tải được, đó là **UNKNOWN**, không phải false. Phân biệt hai tình huống giúp policy tránh fail-open cũng như tránh ghi log DENY sai nguyên nhân.

### Hiểu NOT_APPLICABLE và INDETERMINATE

Trong ngữ nghĩa có bốn loại decision:

- **PERMIT:** quyền được cấp với scope/obligations xác định.
- **DENY:** ít nhất một quy tắc/phạm vi hợp lệ từ chối.
- **NOT_APPLICABLE:** không có rule nào áp dụng (PEP default deny).
- **INDETERMINATE:** không thể quyết định đáng tin cậy, ví dụ thiếu thuộc tính hoặc rule malformed (PEP fail closed).

Không biến INDETERMINATE thành NOT_APPLICABLE chỉ để tiếp tục đến một Permit khác. Đặc biệt, cache PDP response cũ không được coi là fallback cho PERMIT khi việc đánh giá priority hiện tại thất bại, trừ chính sách riêng có ranh giới chấp nhận stale permission rõ ràng.

## 7. Mandatory guardrail: Những điều priority không được vượt qua

Một thiết kế an toàn nên chia hai tầng:

1. **Tầng bất biến bắt buộc:** xác thực principal/tenant, giới hạn tenant, tài nguyên nhìn thấy, chính sách revoke, deny cấp nền tảng, những điều kiện bắt buộc theo hệ thống.
2. **Tầng policy rules có priority:** lựa chọn PERMIT/DENY giữa các trường hợp hợp lệ trong phạm vi đã kiểm tra.

~~~mermaid
flowchart TD
    A[Request subject/action/resource/context] --> B[Authenticate principal]
    B --> C{Authentication valid?}
    C -- No --> D[Stop: authentication failure]
    C -- Yes --> E[Resolve trusted tenant/resource]
    E --> F{Mandatory guardrails satisfied?}
    F -- No --> G[DENY: scope or invariant violation]
    F -- Unknown --> H[INDETERMINATE: fail closed]
    F -- Yes --> I[Evaluate priority groups]
    I --> J{Decision + obligations}
    J -- PERMIT --> K[PEP validates obligations and enforces scope]
    J -- DENY or unknown --> L[No protected execution]
    K --> M[Execute and audit]
~~~

Guardrail có thể bao gồm:

- **Tenant isolation:** principal trong tenant A không được sửa hoặc đọc tài nguyên của tenant B nếu không có explicit platform-level authorization.
- **Resource visibility:** không tìm hoặc mở rộng metadata ngoài tenant chỉ để kiểm tra một rule PERMIT.
- **Revoked/disabled principal:** phiên hoặc grant đã thu hồi không được dùng làm căn cứ quyền.
- **Separation of duties:** người tạo yêu cầu không tự phê duyệt nếu policy bắt buộc độc lập.
- **Sensitive export/step-up:** không bỏ qua xác thực mạnh chỉ vì một role có Permit rộng.
- **Fail-closed:** lỗi policy engine, thiếu dữ liệu bắt buộc hoặc policy chưa xác thực không dẫn đến quyền mặc định.

Một **platform administrator** có thể được thiết kế để thao tác xuyên tenant, nhưng đó phải là **policy và luồng cấp quyền đặc biệt, được xác thực và audit**, không phải “đặt Permit priority 9999 để thắng mọi Deny”.

### Tránh false-positive guardrail

Không phải mọi tài nguyên đều cần thuộc cùng tenant. Ví dụ tài nguyên chung cấp platform có thể được chia sẻ có chủ đích. Guardrail nên xác định **resource ownership model và phạm vi ủy quyền hợp lệ**, thay vì dùng điều kiện cứng không tương thích sản phẩm. Điều quan trọng là quy tắc cross-tenant exception phải được định nghĩa rõ, kiểm tra độc lập và không được vượt bằng một Permit tùy ý.

## 8. Priority rule trong RBAC: Vai trò chồng lấp

RBAC thường cho người dùng nhiều vai trò. Ví dụ:

- Alice có role **Analyst** và **ExternalContractor**.
- Analyst được xem báo cáo.
- ExternalContractor không được export dữ liệu nhạy cảm.
- Tenant A không được cho vai trò hợp đồng vượt ra khỏi data classification được giao.

Nếu dùng phép hợp quyền đơn giản (union of permissions), một role có thể cho quyền trong khi role khác hạn chế. Có các chiến lược:

1. **Deny overrides:** mọi rule deny áp dụng đều thắng Permit trong policy set.
2. **Priority-first:** rule deny cho contractor có priority cao hơn Permit của analyst.
3. **ABAC constraints bắt buộc:** role cấp quyền chức năng, nhưng classification/contract status giới hạn phạm vi ở tầng guardrail.

Trong những hệ thống cần ranh giới không bị ghi đè, lựa chọn thứ ba hoặc kết hợp deny-overrides rõ ràng thường dễ kiểm soát hơn việc phụ thuộc các con số priority được nhập thủ công.

| Rule | Priority | Target/condition | Effect |
| --- | ---: | --- | --- |
| R1 | 850 | report:export và subject.contractType=external | DENY |
| R2 | 500 | report:export và subject có FinanceExporter | PERMIT với data scope |
| R3 | 400 | report:view và subject có Analyst | PERMIT với data scope |
| R4 | 0 | fallback | DENY |

Nếu Alice vừa external vừa FinanceExporter, R1 thắng theo ví dụ priority-first. Nhưng nếu policy khác thêm PERMIT priority=950, logic có thể bị phá. Quyền bắt buộc hạn chế external cần được bảo vệ bằng cấu trúc policy và quy trình phê duyệt, không chỉ bằng “số đủ lớn”.

### Role hierarchy

Khi role Admin kế thừa quyền Editor, không mặc định cho Admin vượt mọi explicit deny hoặc ràng buộc tenant. Role hierarchy tạo tập quyền ứng viên, **không loại bỏ ABAC, ACL, obligations hay guardrails**. Một user dù có nhiều role vẫn không được thao tác resource ngoài scope nếu không có quy tắc đặc biệt hợp lệ.

## 9. Priority rule trong ABAC: Ngữ cảnh và thứ tự điều kiện

ABAC đánh giá thuộc tính của subject, resource, action và environment. Ví dụ:

~~~text
subject.department == resource.department
resource.classification <= subject.clearance
context.devicePosture == compliant
context.time within approvedWindow
context.authAssurance == strong
~~~

Priority có thể dùng để xử lý ngoại lệ được phép, nhưng phải định nghĩa rõ các ràng buộc **không được ghi đè**. Ví dụ:

~~~text
R1 priority 900 DENY nếu report.state == archived
R2 priority 800 DENY nếu report.classification == restricted
                    và context.assurance != strong
R3 priority 600 PERMIT nếu subject.role == FinanceExporter
                    và resource.ACL chứa subject
                    với scope theo department được cấp
~~~

Nếu báo cáo archived, R1 DENY. Nếu chưa strong, R2 DENY. Nếu R1 và R2 đều không áp dụng, R3 chỉ cho phép khi ACL và department scope hợp lệ. Nếu context.assurance không đọc được, không bỏ R2 để đi tiếp tới R3.

### Thời gian và thứ tự

Quy tắc “allow trong giờ làm việc” chỉ đúng nếu PDP dùng timestamp đáng tin và nếu cached Permit có **expiry không vượt mốc đổi ngữ cảnh**. Một rule priority thấp hơn không được cứu Permit cũ khi giờ làm việc đã kết thúc.

### Attribute provider errors

Nếu classification không được tải, policy không được coi tài nguyên là public. Nếu purposeOfUse không rõ, không được tự suy ra “hợp lệ”. **UNKNOWN** phải đi vào thuật toán rõ ràng và fail closed ở PEP.

## 10. Priority đối với ACL, ownership và quyền cấp đối tượng

Một lỗi IDOR/BOLA thường xảy ra khi API chỉ kiểm tra quyền chức năng:

~~~text
PERMIT: subject.role == Editor => document:edit
~~~

Trong khi đối tượng chỉ được chỉnh bởi owner hoặc người được chia sẻ quyền edit. Priority có thể giúp phối hợp các rule, nhưng không được làm mất **object-level authorization**:

~~~text
Mandatory:
  target document phải nằm trong tenant/scope hợp lệ

Priority 800:
  DENY nếu document.status == sealed

Priority 500:
  PERMIT document:edit nếu subject là owner

Priority 400:
  PERMIT document:edit nếu ACL edit cấp cho subject

Default:
  DENY
~~~

**Không phải người có role Editor luôn được edit mọi document.** Một rule PERMIT dựa role chỉ an toàn khi role thực sự được policy định nghĩa là đủ quyền cho phạm vi đối tượng đó, và không vi phạm guardrail. Nếu scope dữ liệu của PERMIT chứa danh sách field cho phép, PEP phải thực thi đúng với thao tác update.

### Cùng một resource nhưng nhiều action

Quyền document:view, document:edit, document:delete, document:share và document:export có thể thuộc các policy rule khác nhau. Không dùng một Permit cho view ở priority cao để suy ra quyền edit hoặc export. Action phải là thành phần chính thức trong target của rule và trong cache key.

## 11. Thiết kế một Policy DSL có priority tường minh

Để hiểu trực quan, giả sử một hệ thống có **DSL tự xây dựng** với cú pháp YAML dưới đây. Đây là **ví dụ giáo dục**, không phải cú pháp chính thức của XACML, OPA/Rego, Cedar, Casbin hoặc một framework cụ thể.

~~~yaml
policyId: report-access
version: 12
scope:
  resourceType: report
  tenant: current

combiningAlgorithm: highest-priority-deny-on-tie
priorityDirection: higher-number-first
defaultDecision: DENY

mandatoryGuardrails:
  - id: trusted-principal
    check: principal.isAuthenticated
  - id: tenant-scope
    check: resource.tenantId == subject.activeTenantId
  - id: principal-enabled
    check: subject.isEnabled

rules:
  - id: deny-archived-export
    priority: 900
    target: { action: "report:export" }
    effect: DENY
    when: "resource.status == archived"
    reasonCode: ARCHIVED_RESOURCE_RESTRICTED

  - id: deny-export-without-stepup
    priority: 800
    target: { action: "report:export" }
    effect: DENY
    when: "resource.classification == restricted && context.assurance != strong"
    reasonCode: STRONG_AUTHENTICATION_REQUIRED

  - id: permit-finance-export
    priority: 500
    target: { action: "report:export" }
    effect: PERMIT
    when: "subject.hasRole(FinanceExporter) && resource.canExport(subject)"
    scope:
      departments: "intersection(subject.allowedDepartments, resource.departments)"
      fields: ["reportId", "date", "total"]
    obligations:
      - AUDIT_EXPORT
    reasonCode: FINANCE_EXPORT_GRANTED

  - id: permit-report-owner-view
    priority: 400
    target: { action: "report:view" }
    effect: PERMIT
    when: "resource.ownerId == subject.id"
    scope:
      departments: "subject.allowedDepartments"
      fields: ["reportId", "date", "total"]
    obligations:
      - AUDIT_SENSITIVE_READ
    reasonCode: OWNER_VIEW_GRANTED
~~~

**Ngữ nghĩa bắt buộc phải mô tả riêng:** selector kiểm tra action trước predicate, priority số lớn xét trước, điều kiện trả MATCH/NO_MATCH/UNKNOWN, same-priority DENY thắng, PERMIT không được áp dụng nếu kết quả UNKNOWN có thể ảnh hưởng nhóm được chọn, default deny và mandatoryGuardrails được thực thi **trước** các rules.

Không được lấy chuỗi *when* từ file rồi chạy tùy ý bằng hàm eval của ngôn ngữ lập trình. Policy loader cần **parser, type checker, whitelist thuộc tính/chức năng, giới hạn biểu thức và kiểm soát quyền xuất bản**, hoặc dùng một policy engine đã được kiểm thử phù hợp. Các hàm custom predicate phải không có side effect trái phép và phải có thời hạn thực thi tài nguyên hợp lý.

### Kết quả giả lập với DSL

| Trường hợp | Guardrails | Nhóm priority được chọn | Kết quả |
| --- | --- | --- | --- |
| FinanceExporter, R17 restricted, assurance standard | Hợp lệ | 800 (DENY) | DENY, cần step-up theo policy |
| FinanceExporter, R17 restricted, assurance strong, có ACL | Hợp lệ | 500 (PERMIT) | PERMIT, scope và audit |
| Owner xem R17 cùng tenant | Hợp lệ | 400 (PERMIT) | PERMIT, scope và audit |
| FinanceExporter tenant B truy cập R17 của A | Không đạt tenant-scope | Không chạy tầng rules | DENY/not visible |
| Resource classification không xác định do lỗi | Hợp lệ ở phần đã biết | Nhóm 800 UNKNOWN | INDETERMINATE, fail closed |
| Viewer không có role/ACL phù hợp | Hợp lệ | Không có Permit áp dụng | Default DENY |

Đặc biệt, nếu một chính sách có role platform vượt tenant được phép, guardrail phải định nghĩa **ủy quyền cross-tenant riêng** với scope rõ ràng, không chỉ thay so sánh tenant bằng một Permit có priority cao.

## 12. Thuật toán TypeScript cho priority-first an toàn

Ví dụ sau minh họa một engine **có ngữ nghĩa đã quyết định trước**; không nên mang nguyên vào production mà thiếu kiểm tra tính tương đương, parser, bảo vệ input, policy signatures, versioning và consistency.

~~~typescript
type Effect = "PERMIT" | "DENY";
type MatchResult = "MATCH" | "NO_MATCH" | "UNKNOWN";

type RequestInput = {
  actorId: string;
  activeTenantId: string | null;
  action: string;
  resource: {
    id: string;
    type: string;
    tenantId: string | null;
    status: string | null;
  };
  context: {
    assuranceLevel: "standard" | "strong" | null;
  };
};

type DataScope = {
  departmentIds: string[];
  visibleFields: string[];
};

type Rule = {
  id: string;
  priority: number;
  action: string;
  effect: Effect;
  match: (input: RequestInput) => MatchResult;
  // Chỉ sử dụng với rule PERMIT; scope phải đến từ policy
  // và thuộc tính đã được xác minh, không từ client.
  permittedScope?: (input: RequestInput) => DataScope | null;
  obligations?: string[];
};

type Decision =
  | {
      kind: "PERMIT";
      selectedRuleId: string;
      priority: number;
      scope: DataScope;
      obligations: string[];
      policyVersion: string;
    }
  | {
      kind: "DENY";
      reasonCode: string;
      selectedRuleId?: string;
      policyVersion: string;
    }
  | {
      kind: "INDETERMINATE";
      reasonCode: string;
      policyVersion: string;
    };

function mandatoryGuardrails(input: RequestInput):
  "PROCEED" | "DENY" | "INDETERMINATE" {
  if (!input.actorId || !input.activeTenantId ||
      !input.resource.tenantId) {
    return "INDETERMINATE";
  }

  // Giản lược: hệ thống này không hỗ trợ cross-tenant.
  if (input.resource.tenantId !== input.activeTenantId) {
    return "DENY";
  }

  return "PROCEED";
}

function evaluatePriorityPolicy(
  input: RequestInput,
  rules: Rule[],
  policyVersion: string
): Decision {
  // validatePolicyAtLoad cũng phải thực thi khi policy được nạp.
  // Hàm này được gọi trên artifact đã xác thực nguồn và phiên bản.
  validatePolicyAtLoad(rules);

  const guard = mandatoryGuardrails(input);
  if (guard === "DENY") {
    return {
      kind: "DENY",
      reasonCode: "TENANT_SCOPE_VIOLATION",
      policyVersion
    };
  }
  if (guard === "INDETERMINATE") {
    return {
      kind: "INDETERMINATE",
      reasonCode: "REQUIRED_TRUSTED_INPUT_UNAVAILABLE",
      policyVersion
    };
  }

  const relevant = rules.filter(r => r.action === input.action);
  const priorities = [...new Set(relevant.map(r => r.priority))]
    .sort((a, b) => b - a);

  for (const priority of priorities) {
    const group = relevant.filter(r => r.priority === priority);
    const matchedDeny: Rule[] = [];
    const matchedPermit: Rule[] = [];
    let hasUnknown = false;

    for (const rule of group) {
      let outcome: MatchResult;
      try {
        outcome = rule.match(input);
      } catch {
        outcome = "UNKNOWN";
      }

      if (outcome === "UNKNOWN") {
        hasUnknown = true;
      } else if (outcome === "MATCH") {
        if (rule.effect === "DENY") matchedDeny.push(rule);
        else matchedPermit.push(rule);
      }
      // NO_MATCH không góp quyết định.
    }

    // Quy ước tie: DENY thắng trong cùng priority.
    if (matchedDeny.length > 0) {
      return {
        kind: "DENY",
        reasonCode: "MATCHED_PRIORITY_DENY_RULE",
        selectedRuleId: matchedDeny[0].id,
        policyVersion
      };
    }

    // Không suy diễn rằng rule lỗi đồng nghĩa NO_MATCH.
    if (hasUnknown) {
      return {
        kind: "INDETERMINATE",
        reasonCode: "HIGHER_PRIORITY_RULE_UNDETERMINED",
        policyVersion
      };
    }

    if (matchedPermit.length > 1) {
      return {
        kind: "INDETERMINATE",
        reasonCode: "AMBIGUOUS_SAME_PRIORITY_PERMITS",
        policyVersion
      };
    }

    if (matchedPermit.length === 1) {
      const permit = matchedPermit[0];
      let scope: DataScope | null = null;
      try {
        scope = permit.permittedScope?.(input) ?? null;
      } catch {
        scope = null;
      }
      if (!scope || !isValidatedScope(scope, input)) {
        return {
          kind: "INDETERMINATE",
          reasonCode: "PERMIT_SCOPE_INVALID",
          policyVersion
        };
      }

      return {
        kind: "PERMIT",
        selectedRuleId: permit.id,
        priority,
        scope,
        obligations: permit.obligations ?? [],
        policyVersion
      };
    }
  }

  return {
    kind: "DENY",
    reasonCode: "NO_APPLICABLE_PERMIT_RULE",
    policyVersion
  };
}
~~~

### Cách đọc thuật toán

- **Guardrails chạy trước**: không có tenant đáng tin thì INDETERMINATE; tenant mismatch trong mô hình không hỗ trợ cross-tenant thì DENY.
- **Nhóm priority** được đánh giá theo số giảm dần. Không tùy thuộc vị trí ngẫu nhiên của rule trong mảng khi có xung đột.
- Trong cùng priority, **DENY thắng**; nếu không có Deny nhưng có UNKNOWN, chặn PERMIT; nếu có nhiều PERMIT xung đột, chặn thay vì tự gộp.
- **Scope bắt buộc** đối với PERMIT; không có scope hợp lệ thì không cấp quyền.
- Nếu không có Permit, **default DENY**. Bản triển khai tường minh có thể trả NOT_APPLICABLE từ PDP, nhưng PEP vẫn phải chặn.

### Giới hạn quan trọng

1. **Code là pseudocode.** Các hàm validatePolicyAtLoad và isValidatedScope chưa có định nghĩa vì chúng phụ thuộc schema và policy của từng hệ thống. Cần validate enum, rule ID, priority integer, phạm vi, scope và độ an toàn của predicate khi load.
2. Tính **đầy đủ ngữ cảnh** quan trọng hơn thứ tự: role/ACL/resource attributes phải được xác minh; kết quả UNKNOWN không tự biến thành NO_MATCH.
3. **Không dùng closure rule.match từ người dùng không tin cậy**. Các rule nên được parse/compile từ DSL an toàn hoặc chạy trong policy engine có giới hạn, không thực thi mã do tenant upload tùy ý.
4. Guardrails minh họa chưa bao gồm role revoke, platform scope, resource visibility, MFA và policy provenance; những điều này phải được bổ sung theo thiết kế thực.
5. Nếu rule ưu tiên cao có PERMIT, engine có thể bỏ qua DENY ở nhóm thấp hơn theo định nghĩa **priority-first**. Những DENY tuyệt đối phải nằm ở guardrail/combining layer cao hơn, hoặc chuyển sang deny-overrides.
6. **Cạnh tranh và TOCTOU:** PERMIT tại một thời điểm không đủ cho transaction nhạy cảm nếu quyền/tài nguyên thay đổi trước commit; cần kiểm tra phiên bản và tái đánh giá trong ranh giới nhất quán.
7. Cần giới hạn thời gian và tài nguyên khi evaluation, chống các predicate đắt đỏ hoặc tạo vòng lặp. Lỗi timeout không được coi là PERMIT.

### Vì sao không dùng sort rồi return ngay?

Mẫu code dễ mắc lỗi:

~~~typescript
// SAI nếu hệ thống chưa định nghĩa tie, UNKNOWN và guardrail.
const sorted = rules.sort((a, b) => b.priority - a.priority);
for (const rule of sorted) {
  if (rule.match(input)) {
    return rule.effect;
  }
}
return "PERMIT"; // SAI: fail open.
~~~

Mẫu trên có thể bỏ qua ranh giới tenant, coi UNKNOWN thành false, xử lý rule cùng priority theo thứ tự mảng, bỏ scope/obligations và PERMIT khi không có rule. **Thứ tự ưu tiên không đủ để định nghĩa một bộ máy phân quyền an toàn.**

## 13. Linting và kiểm tra tĩnh quy tắc ưu tiên

Policy editor nên phát hiện xung đột **trước khi publish**. Những kiểm tra quan trọng:

| Kiểm tra | Lỗi phát hiện |
| --- | --- |
| ID rule trùng | Log/audit không phân biệt được rule |
| Priority thiếu, không nguyên, vượt miền | Thứ tự đánh giá không xác định |
| Condition sai kiểu | So sánh subjectId với số hoặc field không tồn tại |
| Condition không reachable | Rule không bao giờ được xét vì rule khác luôn match trước |
| Permit che Deny nhạy cảm | Rule ưu tiên cao mở đường bypass guardrail |
| Deny che toàn bộ Permit | Policy gây outage hoặc luôn từ chối |
| Same-priority overlapping Permit | Scope/obligations mâu thuẫn hoặc không rõ cách gộp |
| Permits thiếu data scope | Nguy cơ truy vấn quá rộng |
| Permit action wildcard | Role được phép nhiều action ngoài ý định |
| Missing tenant/owner/ACL constraint | Cross-tenant, object-level bypass |
| Missing default deny | Hệ thống rơi vào fail-open |
| Rule phụ thuộc thuộc tính không có authority | Evaluation UNKNOWN hoặc chấp nhận dữ liệu client |
| Rule context có hạn thời gian nhưng cache TTL không giới hạn | Stale Permit sau mốc policy |

### Detect shadowing

Ví dụ:

~~~text
R1 priority 900: PERMIT report:view cho mọi authenticated user
R2 priority 500: DENY report:view nếu resource.classification=restricted
~~~

Với first-applicable, R2 có thể bị che hoàn toàn. Công cụ lint có thể cảnh báo rằng **R1 có tập match bao trùm R2** và priority cao hơn. Tuy nhiên, với biểu thức ABAC phức tạp, chứng minh tập bao hàm có thể khó hoặc không quyết định được tổng quát; nên kết hợp lint, static analysis, property-based tests và review con người.

### Đánh giá xung đột bằng bảng quyết định

| R1 | R2 | Kết quả theo priority-first | Việc reviewer cần hỏi |
| --- | --- | --- | --- |
| PERMIT 500 | DENY 900 | DENY | Deny có phải guardrail vĩnh viễn? |
| DENY 500 | PERMIT 900 | PERMIT | Có chấp nhận override Deny thấp hơn không? |
| PERMIT 500 scope D1 | PERMIT 500 scope D2 | Ambiguous, chặn | Scope nên giao hay hợp, hay cấm xung đột? |
| UNKNOWN 900 | PERMIT 500 | INDETERMINATE | Thuộc tính nào thiếu và lấy từ authority nào? |
| NO_MATCH 900 | PERMIT 500 | PERMIT | Đã kiểm tra đủ input cho NO_MATCH chưa? |
| Không rule match | Fallback | DENY | Không có đường cho phép mặc định? |

Những biểu thức trực tiếp hoặc gián tiếp tạo **PERMIT rộng hơn** sau khi đổi priority cần được xem là policy change có rủi ro, đi qua review/approval và kiểm thử.

## 14. Kết hợp nhiều PERMIT: Scope và nghĩa vụ không thể tùy tiện gộp

Hai rule cùng priority đều có thể trả PERMIT nhưng khác dữ liệu:

~~~text
R1: PERMIT report:view, scope={departments:[D1]}, fields:[date,total]
R2: PERMIT report:view, scope={departments:[D2]}, fields:[date,customerEmail]
~~~

Nếu engine tự **union** scope thành D1+D2 và cả customerEmail, người dùng có thể nhận quyền rộng hơn từng rule riêng lẻ. Nếu engine tự **intersection**, quyền có thể rỗng hoặc gây lỗi nghiệp vụ. Vì vậy:

- Với engine **first-applicable**, chỉ scope của rule được chọn có hiệu lực, nhưng phải định nghĩa thứ tự/tie.
- Với engine **combining permits**, phải xác định phép hợp/giao scope bằng specification và kiểm thử bảo mật.
- Với engine **cấm ambiguous permits**, trả INDETERMINATE hoặc không cho publish khi overlap không có cách giải thích.

**Obligations cũng phải có ngữ nghĩa kết hợp.** Một Permit yêu cầu AUDIT, Permit khác yêu cầu STEP_UP. Không được chọn Permit có ít nghĩa vụ hơn chỉ vì ưu tiên bằng nhau hoặc thứ tự mảng thuận lợi. Nếu policy quy định nghĩa vụ bắt buộc ở cấp global, chúng phải được giữ khi chọn rule. **PERMIT chưa được thực thi** cho tới khi PEP bảo đảm tất cả nghĩa vụ cần thiết của request hiện tại.

### Ví dụ row-level và field-level authorization

Một finance user có quyền xem tổng tiền của D1 nhưng không xem thông tin liên hệ. Nếu rule ưu tiên cao trả scope D1 và fields tổng tiền, PEP phải đưa scope đó vào query hoặc serializer:

~~~sql
SELECT report_id, report_date, total_amount
FROM report_rows
WHERE tenant_id = $1
  AND report_id = $2
  AND department_id = ANY($3);
~~~

Giá trị tenantId và danh sách department phải lấy từ **principal/scope đã xác thực và PDP**, không nhận trực tiếp từ body như căn cứ phân quyền. Nếu không thể áp dụng scope vì query builder lỗi, không chạy truy vấn rộng hơn; cần fail closed.

## 15. Priority ở nhiều tầng: Platform, tenant và policy group

Hệ thống multi-tenant thường có policy phân cấp:

~~~text
Platform guardrails
    -> Organization/tenant policy
        -> Service/action policy
            -> Resource-level ACL/ownership
                -> Context and obligations
~~~

Đây **không nhất thiết là thứ tự chỉ cần gán số từ 1000 xuống 100**. Mỗi tầng có nhiệm vụ:

- Platform quyết định những giới hạn không được vi phạm, ví dụ không lộ dữ liệu tenant khác.
- Tenant định nghĩa role/nhóm và các quyền được platform cho phép ủy quyền.
- Service/action policy kiểm tra quyền chức năng cụ thể.
- Resource-level policy/ACL kiểm tra object được chọn và phạm vi hàng/cột.
- Context và obligations đặt giới hạn theo thời điểm, thiết bị, approval và audit.

Một **tenant-local priority=1000** không nên ghi đè **platform deny** chỉ vì số lớn hơn. Cần **scope và trust domain rõ ràng**, thuật toán combining giữa các policy sets được kiểm thử và quyền chỉnh sửa từng tầng bị giới hạn.

### Delegated policy administration

Tenant Admin A có thể chỉnh rule trong namespace tenant A, nhưng không được:

- Thay global combining algorithm hoặc tắt mandatory guardrail.
- Tự cấp quyền policy:approve/publish cấp platform.
- Thêm wildcard ảnh hưởng tenant B.
- Dùng một priority cao để vượt kiểm soát phân tách nhiệm vụ.

Quyền **sửa priority** cũng là quyền quản trị chính sách nhạy cảm. Phải được phân quyền và audit như việc sửa effect hoặc condition, vì thay priority có thể thay đổi hàng loạt quyết định mà không thêm rule mới.

## 16. Cache, version và thời điểm thay đổi priority

Khi rule đang hoạt động được đổi priority từ 500 thành 950, policy **có ngữ nghĩa mới** dù target, predicate và effect không thay đổi. Mọi cache PDP decision dựa trên policy cũ cần được vô hiệu theo version/epoch đáng tin.

~~~text
T0: policy v12
    R1 DENY priority 900
    R2 PERMIT priority 500
    Decision: DENY

T1: policy v13
    R1 DENY priority 900
    R2 PERMIT priority 950
    Decision theo priority-first: PERMIT
~~~

Nếu PEP tiếp tục sử dụng cached response từ policy v12 hoặc ngược lại, hệ thống có thể cho kết quả không nhất quán. Cần:

1. **Version hóa policy artifact** cùng combining algorithm và priority values.
2. Lưu **policyVersion, selectedRuleId, selectedPriority** với decision để audit.
3. Đưa policy version/epoch vào cache key hoặc kiểm tra version hiện hành trước khi dùng.
4. Định nghĩa thời điểm activation và revocation SLA trong hệ thống nhiều instance/vùng.
5. Với hành động nhạy cảm, kiểm tra policy còn hiệu lực và quyền tại thời điểm commit, không tin PERMIT cache cũ.

Cache poisoning, cache key thiếu tenant hoặc action, và invalidation đến trễ đều có thể làm đảo kết quả priority một cách khó nhận biết. **Policy language đúng không cứu được PEP sử dụng decision lỗi thời.**

### Policy rollout và mixed versions

PDP instance A có thể đang dùng v13, instance B còn v12. Trước khi tuyên bố rollout hoàn tất, hệ thống cần xác định được những instance nào đã load version nào và chúng có được phép trả quyết định cũ cho hành động rủi ro cao không. Có thể dùng canary hoặc shadow evaluation để so sánh các kết quả, nhưng candidate chưa được approve không được dùng trực tiếp để cấp quyền production.

## 17. Audit và khả năng giải thích quyết định Priority rule

Khi điều tra một sự cố phân quyền, log “PERMIT” hay “DENY” đơn lẻ thường chưa đủ. Cần biết **policy phiên bản nào**, **thuật toán combining nào**, **rule nào đã quyết định**, **priority bao nhiêu** và **vì sao các giới hạn bắt buộc vẫn được giữ**.

Một event an toàn có thể chứa:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "schemaVersion": 1,
  "eventId": "evt-pr-102",
  "decisionId": "dec-pr-210",
  "requestId": "req-991",
  "actorId": "user-alice",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "DENY",
  "reasonCode": "STRONG_AUTHENTICATION_REQUIRED",
  "policyId": "report-access",
  "policyVersion": "v12",
  "combiningAlgorithm": "highest-priority-deny-on-tie",
  "selectedRuleId": "deny-export-without-stepup",
  "selectedPriority": 800,
  "decisionSource": "PDP",
  "guardrailStatus": "PASSED"
}
~~~

Trường **selectedRuleId** có thể vắng nếu kết quả đến từ mandatory guardrail trước khi đánh giá rules; lúc đó ghi evaluationStage=TENANT_GUARDRAIL hoặc lý do tương đương. Nếu policy nhiều tầng, cần biết policy set nào được chọn, không chỉ priority số của rule bên trong.

### Không ghi toàn bộ policy trace vào log đại trà

Một trace nội bộ có thể chứa danh sách roles, ACL, thuộc tính nhân viên, classification, thông tin thiết bị, rule nhạy cảm và metadata của tenant khác. Nên ghi:

- Mã quyết định/primary reasonCode ổn định.
- Policy ID/version, combining algorithm/version, selected rule ID/priority và correlation IDs.
- Tham chiếu/fingerprint của effective data scope, trạng thái nghĩa vụ bắt buộc nếu liên quan.
- Thông tin về cache hit/miss và policy version thực thi.
- Thời điểm, service/PEP/PDP và trạng thái kết quả nghiệp vụ riêng.

Nếu cần debug đầy đủ, dùng diagnostic trace có quyền truy cập hạn chế, giới hạn thời gian và lọc bí mật. Không ghi bearer token, cookie, OTP, secret, toàn bộ principal hoặc dữ liệu report vào audit. **Audit và quyền truy cập audit** cũng phải tuân thủ RBAC/ABAC/tenant isolation; một người dùng tenant B không được tải trace policy của tenant A.

### Tách decision khỏi outcome

Một PERMIT do rule priority=500 chưa đảm bảo report đã export thành công. Nên liên kết:

~~~text
AUTHORIZATION_DECISION: PERMIT, selectedRule=R3, priority=500
EXPORT_JOB_CREATED: operation=export-18
EXPORT_JOB_FAILED: reason=DATA_SOURCE_TIMEOUT
~~~

Nếu truy vấn dữ liệu hoặc validation nghĩa vụ bị lỗi, không sửa log quyết định thành DENY giả. Dùng các sự kiện kết quả riêng, cùng requestId/operationId để truy vết.

## 18. Anti-patterns khi dùng Priority rule

### 18.1. Dùng priority thay cho bất biến bảo mật

Đặt DENY cross-tenant priority=999 rồi nghĩ không thể bị vượt qua. Khi ai đó thêm PERMIT priority=1000, ranh giới bị phá. Giải pháp: mandatory guardrail hoặc combining layer không cho local Permit ghi đè.

### 18.2. Xem priority lớn là quyền mạnh hơn

Priority mô tả thứ tự rule, **không phải mức độ tin cậy của người dùng**. Một role Admin không tự được bypass ACL, tenant, data classification hay state của tài nguyên chỉ vì rule có priority cao.

### 18.3. Không định nghĩa tie

Hai rule cùng priority, một DENY một PERMIT; engine chọn theo thứ tự trong file. Kết quả thay đổi sau khi formatter sort YAML. Giải pháp: tie rule rõ hoặc chặn cấu hình conflict khi publish.

### 18.4. Xử lý UNKNOWN như false

Attribute provider lỗi nên rule DENY không match, engine rơi xuống PERMIT. Giải pháp: three-valued predicate, INDETERMINATE và fail closed, kết hợp exception handling phù hợp.

### 18.5. Cho priority thắng explicit deny mà không review

Một PERMIT priority=950 được thêm sau review sơ sài vô hiệu DENY priority=900. Giải pháp: kiểm tra semantic diff, shadowing và yêu cầu approval tương ứng với thay đổi quyền thực tế.

### 18.6. Gộp hai Permit thành một scope rộng hơn

Hai rule riêng cho D1 và D2 được union tự động dù không có chính sách gộp. Giải pháp: semantics merge đã được định nghĩa và test; mặc định chặn ambiguous scope.

### 18.7. Bỏ obligations khi chọn rule ưu tiên cao

PERMIT có audit và step-up bắt buộc nhưng PEP chỉ xem decision=true. Giải pháp: quyết định gồm scope/obligations, PEP phải thực thi ở server cho request hiện tại.

### 18.8. Cho tenant sửa policy cấp platform

Tenant Admin đưa Permit trong tenant policy với priority cao hơn global Deny. Giải pháp: cấp quyền sửa policy theo namespace/trust domain; combining giữa các tầng tách biệt.

### 18.9. Không version hóa priority

Rule đổi priority nhưng cache PDP response vẫn giữ Permit cũ. Giải pháp: mỗi thay đổi semantic tạo policy revision; cache và audit gắn policy version.

### 18.10. Dùng feature flag hoặc frontend để thay enforcement

Nút Export chỉ hiển thị cho role đúng nhưng API không kiểm tra policy; direct request vẫn export. Giải pháp: PEP tại server, kiểm tra action/resource và scope ở mọi endpoint/job.

### 18.11. Sort không ổn định hoặc kiểu dữ liệu sai

Priority là chuỗi “100”, “20” được sort từ điển hoặc chuyển đổi không nhất quán. Giải pháp: schema có kiểu số nguyên, comparator xác định, test ranh giới và không dùng default không rõ.

### 18.12. Dùng kết quả mô phỏng như quyết định thật

Candidate policy chưa được review chạy trong shadow mode rồi kết quả PERMIT của nó được đưa tới PEP. Giải pháp: phân tách rõ evaluation **shadow-only** với active policy, chỉ policy version đã được phê duyệt/kích hoạt mới được enforce.

## 19. Tình huống thực hành: Thiết kế Priority rule cho SaaS nhiều tenant

Giả sử hệ thống có:

| Thành phần | Mô tả |
| --- | --- |
| Tenant A và B | Hai tổ chức cách ly dữ liệu |
| Alice | FinanceExporter của A, có ACL R17, scope D1, session standard |
| Bob | FinanceExporter của A, không có ACL trên R17 |
| Carol | FinanceExporter của B, có quyền báo cáo tenant B, không có quyền trong A |
| Dave | Tenant Admin A, đang yêu cầu report:delete R17 |
| R17 | Report restricted trong A, status=active, chứa D1/D2 |
| R18 | Report restricted trong A, status=archived |
| Policy v12 | Highest-priority first, DENY thắng khi cùng priority, mandatory tenant guardrail |

Rule áp dụng:

| Rule | Priority | Condition | Effect |
| --- | ---: | --- | --- |
| G1 | Ngoài priority | Resource phải thuộc tenant hợp lệ của principal | Guardrail DENY/INDETERMINATE |
| R1 | 900 | report:export và report archived | DENY |
| R2 | 800 | report:export restricted và assurance không strong | DENY |
| R3 | 500 | report:export, FinanceExporter và ACL hợp lệ | PERMIT scope được cấp, audit |
| R4 | 400 | report:view, owner hoặc ACL cho read | PERMIT scope được cấp |
| R5 | 0 | Không rule khác match | DENY |

### Câu hỏi

1. Alice dùng session standard xuất R17. Kết quả là gì và rule nào quyết định?
2. Alice hoàn thành step-up, assurance strong và vẫn có ACL R17. Có thể export toàn bộ D1 và D2 không?
3. Bob có role FinanceExporter nhưng không có ACL. Có được export R17 không?
4. Carol đổi resource ID trên URL để gọi R17 của tenant A. Dù R3 có priority 500, điều gì xảy ra?
5. Alice dùng session strong xuất R18 archived. Rule nào thắng?
6. Thêm PERMIT priority 950 cho TenantAdmin được export mọi report. Nó có thể làm mất tác dụng của R1/R2 không?
7. context.assurance không tải được do lỗi attribute provider. Có được bỏ R2 và xét R3 không?
8. Thêm PERMIT priority 500 cho đúng user Alice nhưng scope D2, trong khi R3 đã PERMIT D1. Nếu cả hai match, xử lý thế nào?
9. Dave là Tenant Admin, frontend ẩn nút report:delete nhưng API có default Permit khi không match. Lỗ hổng gì?
10. Chỉ sửa priority của R2 từ 800 xuống 100. Có cần policy approval, version mới và cache invalidation không?
11. Policy v13 đã phát hành nhưng một PEP đang dùng cached Permit từ v12. Nên xử lý thế nào?
12. R3 trả PERMIT cho export nhưng audit sink bắt buộc không thể ghi sự kiện. Có được commit không?

### Gợi ý đáp án

1. **DENY** bởi R2 priority 800 vì restricted export chưa đủ assurance. Không được nhảy xuống R3.
2. Có thể PERMIT theo R3 nếu mọi điều kiện khác hợp lệ, **nhưng chỉ trong effective scope D1**; step-up không tự mở rộng data scope.
3. **Không** vì role chức năng không thay thế object ACL. Nếu không rule Permit hợp lệ, default DENY.
4. **DENY/not visible từ G1** trước khi đánh giá priority; không được dùng role ở B để đọc resource A.
5. **DENY từ R1 priority 900** do trạng thái archived, dù đã step-up.
6. **Có nguy cơ**, vì priority-first có thể chọn Permit 950 trước Deny 900/800. Những điều kiện này nếu bắt buộc phải được đặt ở guardrail hoặc combining semantics ngăn override.
7. **Không.** Đây là UNKNOWN/INDETERMINATE, phải fail closed thay vì giả định rule không match.
8. Theo thuật toán minh họa, hai Permit cùng priority và scope khác nhau là ambiguous; trả INDETERMINATE hoặc không cho publish cho tới khi có semantics đã kiểm chứng.
9. **Fail-open và thiếu enforcement ở server.** Không có rule match phải default deny; ẩn nút không tạo authorization.
10. **Có.** Dù chỉ đổi số priority, ngữ nghĩa có thể thay đổi, phải review, test, version và xử lý cache.
11. Cache cũ phải được vô hiệu/không sử dụng nếu version không đáp ứng chính sách hiện hành. Hành động nhạy cảm có thể cần fresh evaluation.
12. Nếu tổ chức quy định export nhạy cảm cần audit bền vững trước khi commit, **không commit** khi điều kiện audit không đạt; dùng transaction/outbox hoặc giao thức tương đương.

## 20. Ma trận kiểm thử Priority rule

Kiểm thử nên gồm **unit test evaluator**, **policy integration test** và **API/PEP end-to-end test**. Kết quả authorization trong log chỉ là một phần; phải kiểm tra dữ liệu hoặc tác động thực tế không vượt quyền.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| PERMIT priority cao, DENY thấp trong priority-first | PERMIT nếu không vi phạm guardrail |
| DENY priority cao, PERMIT thấp | DENY |
| DENY và PERMIT cùng priority | DENY theo tie rule đã định |
| Hai PERMIT cùng priority, scope khác nhau | Reject policy hoặc INDETERMINATE, không union tùy tiện |
| Không rule match | DENY theo default deny |
| Rule ưu tiên cao thiếu attribute bắt buộc | INDETERMINATE, không dùng lower Permit |
| Condition trả sai type/exception | INDETERMINATE và fail closed |
| Priority âm, NaN, string hoặc vượt giới hạn | Policy load bị từ chối |
| Rule ID trùng | Không publish policy |
| Cùng target nhưng hai rule bị đảo thứ tự file | Kết quả không đổi nhờ tie semantics |
| Rule hẹp có priority thấp hơn Permit rộng | Lint/impact review phát hiện shadowing nguy hiểm |
| Subject tenant B gọi resource tenant A | Guardrail chặn trước priority |
| Cùng role nhưng ACL khác nhau | Không dùng Permit của người khác |
| Role hierarchy có role rộng | Không bypass mandatory Deny/tenant |
| Resource state archived | Rule cấm hoặc guardrail chặn theo policy |
| Mốc thời gian/assurance thay đổi | Evaluation mới phản ánh context, không dùng cached Permit cũ |
| PEP nhận Permit với scope D1 | Query không trả D2, field bị ẩn không lộ |
| PEP nhận Permit có nghĩa vụ step-up/audit | Không thực thi khi nghĩa vụ chưa đạt |
| Policy change chỉ sửa priority | Tạo version mới, review, invalidate cache |
| Nhiều policy set platform/tenant | Tenant-local Permit không ghi đè platform guardrail |
| PDP lỗi hoặc attribute store timeout | Fail closed và log INDETERMINATE |
| Cache hit từ policy version cũ | Không dùng cho request không còn hợp lệ |
| Concurrent revoke và thao tác quản trị | Kiểm tra quyền và version ở ranh giới commit phù hợp |
| CLI/job/background endpoint bỏ qua frontend | Vẫn có PEP/authorization |
| Request chứa tenantId/role do client tự khai | Backend dùng principal/resource đã xác minh |
| Audit policy change | Có version, rule priority, người sửa, approval và kết quả publish |

### Ví dụ test TypeScript

~~~typescript
describe("priority policy evaluator", () => {
  it("denies when a higher-priority DENY matches", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        tenantId: "tenant-a",
        assuranceLevel: "standard"
      }),
      fixture.reportPriorityRules(),
      "policy-v12"
    );
    expect(decision.kind).toBe("DENY");
    if (decision.kind === "DENY") {
      expect(decision.selectedRuleId)
        .toBe("deny-export-without-stepup");
    }
  });

  it("does not use a lower PERMIT when upper rule is unknown", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        tenantId: "tenant-a",
        assuranceLevel: null
      }),
      fixture.reportPriorityRules(),
      "policy-v12"
    );
    expect(decision.kind).toBe("INDETERMINATE");
  });

  it("never crosses tenant even if a PERMIT has maximum priority", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        actorTenant: "tenant-b",
        resourceTenant: "tenant-a"
      }),
      fixture.permitAllRuleAtPriority(1000),
      "policy-v12"
    );
    expect(decision.kind).toBe("DENY");
  });

  it("does not change result when same-priority rules are reordered", () => {
    const input = fixture.request({
      action: "report:export",
      tenantId: "tenant-a"
    });
    const rules = fixture.conflictingRulesWithSamePriority();
    const first = evaluatePriorityPolicy(input, rules, "policy-v12");
    const second = evaluatePriorityPolicy(
      input,
      [...rules].reverse(),
      "policy-v12"
    );
    expect(first.kind).toBe(second.kind);
    expect(first.kind).toBe("DENY");
  });
});
~~~

Các test trên là **mã minh họa**, phụ thuộc các fixture do dự án triển khai. Trong thực tế cần có test integration xác nhận HTTP response và dữ liệu thật; không thể chỉ dựa vào việc hàm evaluator trả DENY nếu repository vẫn trả resource của tenant khác. Với trace từ policy engine, không đưa dữ liệu nhạy cảm vào assertion output công khai.

### Property-based testing

Ngoài test theo trường hợp cụ thể, có thể mô tả các thuộc tính:

- Bất kỳ hai principal khác tenant không được nhận quyền qua đối tượng của nhau nếu không có platform exception đã xác thực.
- Với cùng policy version và cùng input đáng tin, evaluator thuần hàm phải cho kết quả như nhau.
- Đảo thứ tự các rule **cùng priority** không được làm thay đổi quyết định nếu ngữ nghĩa tie không phụ thuộc thứ tự.
- Bỏ một quyền khỏi subject không được vô tình mở rộng phạm vi PERMIT trừ khi policy chủ đích định nghĩa điều kiện đối nghịch và đã được review.
- Bất kỳ giá trị context bắt buộc UNKNOWN nào ảnh hưởng một rule chặn không được chuyển sang PERMIT thấp hơn.
- Khi thay version policy, cache decision thuộc version cũ không được được áp dụng nếu không còn hợp lệ.

Property-based tests không thay thế sự hiểu biết về policy semantics. Nếu một thuộc tính như “ít role hơn ⇒ không bao giờ có nhiều quyền hơn” không đúng với nghiệp vụ (ví dụ role xung đột do SoD), cần viết bất biến có điều kiện chính xác, không ép engine tuân theo một giả định sai.

## 21. Checklist khi thiết kế và quản lý Priority rule

- [ ] Định nghĩa rõ priority number lớn/nhỏ có nghĩa gì, miền giá trị và default.
- [ ] Định nghĩa combining algorithm: first-applicable, deny-overrides hay priority-first và giới hạn áp dụng.
- [ ] Có semantics rõ cho cùng priority, rule conflict, scope merge và obligations.
- [ ] Phân biệt MATCH, NO_MATCH và UNKNOWN; không coi lỗi thuộc tính là false.
- [ ] Default deny và fail closed khi policy không đủ thông tin để cấp quyền.
- [ ] Đưa tenant/resource visibility, revocation và deny bắt buộc vào guardrail hoặc cơ chế không thể bị Permit tùy ý ghi đè.
- [ ] Không dùng role hay priority thay thế ACL/ownership, data scope và kiểm tra action cụ thể.
- [ ] Rule target/condition lấy từ subject/resource/context đáng tin cậy ở server.
- [ ] Policy DSL có schema/type validation, parser an toàn, giới hạn tài nguyên và rule IDs duy nhất.
- [ ] Lint phát hiện shadowing, overlap, Permit quá rộng, Deny vô hiệu và thay đổi ngữ nghĩa nguy hiểm.
- [ ] Review/approval độc lập cho thay đổi priority, đặc biệt khi có thể mở rộng quyền, bỏ step-up hoặc ảnh hưởng tenant.
- [ ] Policy version bao gồm priority, combining algorithm, scope, obligations và các guardrails liên quan.
- [ ] PDP cache, multi-instance rollout và PEP có chiến lược policy version/epoch và revocation SLA.
- [ ] PEP vẫn thi hành scope, nghĩa vụ, audit và kiểm tra quyền gần thời điểm commit khi hành động nhạy cảm.
- [ ] Log selectedRuleId, selectedPriority, reasonCode, policyVersion và quyết định mà không lộ token hoặc dữ liệu nhạy cảm.
- [ ] Test DENY/PERMIT/tie/UNKNOWN, cross-tenant, cross-object, context boundary, cache stale, concurrent revoke và đường bypass API/job.

**Ghi nhớ:** Priority rule chỉ an toàn khi **thứ tự được định nghĩa minh bạch, thuật toán kết hợp có ngữ nghĩa xác định, dữ liệu thiếu không tạo Permit và các ranh giới bảo mật bắt buộc không thể bị một rule ưu tiên cao tùy tiện ghi đè**. Priority là một công cụ biểu diễn chính sách; quyền thực tế vẫn phải được đánh giá theo subject, action, resource và context, rồi thực thi tại PEP với đúng tenant, phạm vi dữ liệu, nghĩa vụ và phiên bản chính sách.
