# Two-person rule: quy tắc hai người trong phân quyền và phê duyệt nhạy cảm

Một nhân viên kế toán tạo yêu cầu chuyển tiền đến tài khoản nhà cung cấp. Nếu chính nhân viên đó có thể tạo yêu cầu, phê duyệt và cho hệ thống chi tiền mà không có kiểm soát độc lập, sai sót hoặc hành vi gian lận có thể trở thành giao dịch hoàn tất. Tương tự, một quản trị viên có thể tự cấp role đặc quyền, tự chấp thuận việc xóa dữ liệu hoặc tự thay đổi policy bảo mật.

**Two-person rule** (quy tắc hai người) là cơ chế buộc một hoạt động nhạy cảm cần có **sự tham gia hợp lệ của ít nhất hai con người độc lập** theo một vai trò và trình tự được xác định trước khi tạo hiệu lực. Trong nhiều hệ thống, đây là mô hình **maker–checker**: một người khởi tạo yêu cầu, một người khác xem xét/phê duyệt. Trong những hệ thống khác, chính bước phê duyệt yêu cầu **hai người duyệt khác nhau**, và người khởi tạo có thể là người thứ ba.

**Điểm then chốt:** Không phải cứ có hai nút Approve, hai request hoặc hai user ID là đáp ứng quy tắc hai người. Hệ thống phải xác minh **danh tính thực**, **quyền của từng người**, **sự độc lập của họ**, **nội dung chính xác được phê duyệt**, **trạng thái hiện hành**, **phạm vi tenant** và **bằng chứng phê duyệt hợp lệ** trước khi thực thi.

Bài học thuộc chương **Separation of duties**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung liên hệ mô hình **subject – action – resource – context**, authentication khác authorization, scoped RBAC, ABAC, quyền theo object và tenant, thực thi tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích two-person rule, **four-eyes principle**, **maker–checker**, **dual authorization** và mối liên hệ với **separation of duties (SoD)**.
2. Phân biệt **một người lập + một người duyệt** với **hai reviewer độc lập**, tránh nhầm số lượng người tham gia.
3. Xác định các vai trò requester, reviewer, approver, executor, resource owner, auditor và principal workload.
4. Thiết kế permission cho từng action và scoped role/tenant, không tin danh tính hoặc approval do client khai.
5. Ngăn self-approval, tài khoản phụ cùng một con người, delegation thiếu kiểm soát, bypass GraphQL/API nội bộ và double approval.
6. Ràng buộc approval vào **nội dung bất biến** của yêu cầu: resource/action/tenant/payload, revision hoặc digest.
7. Xây dựng workflow có trạng thái, thời hạn, chống thay đổi đồng thời, reauthorization, database transaction và outbox.
8. Phân biệt Deny với Indeterminate, xử lý PDP/PIP unavailable, role bị thu hồi và policy version drift theo hướng fail closed.
9. Áp dụng rule cho thanh toán, thay role, thay ownership, xóa dữ liệu, export, batch job và khẩn cấp.
10. Thiết kế audit, chỉ số vận hành và ma trận kiểm thử xác minh **không có side effect** trước khi đủ bằng chứng.

## 2. Two-person rule là gì?

Quy tắc hai người yêu cầu một hành động nhất định chỉ được hoàn tất khi thỏa **điều kiện tham gia độc lập của ít nhất hai người**. Trong thực hành authorization, nó thường biến một hành động trực tiếp thành một **workflow nhiều bước** có quyết định quyền riêng ở từng bước.

Ví dụ hành động **payment:release**:

1. **Maker** tạo yêu cầu chi trả cho hóa đơn I-101.
2. **Checker** khác maker xác minh người nhận, số tiền, chứng từ, policy và phê duyệt.
3. **Executor** là dịch vụ có thẩm quyền thực hiện thanh toán sau khi các điều kiện đã được xác minh lại.
4. Audit liên kết cả yêu cầu, quyết định và kết quả thực thi.

Mô hình đó có hai người **tham gia quyết định nghiệp vụ**, dù executor có thể là workload tự động. Workload không được tính như một “người thứ hai” chỉ vì nó dùng service account khác.

### 2.1. Những thuật ngữ gần nhau

| Thuật ngữ | Trọng tâm | Lưu ý |
|---|---|---|
| **Separation of duties (SoD)** | Phân tách trách nhiệm để giảm xung đột lợi ích | Có thể là ràng buộc role hoặc từng giao dịch |
| **Two-person rule** | Ít nhất hai người độc lập phải tham gia hành động nhạy cảm | Chính sách phải định nghĩa cách đếm người |
| **Four-eyes principle** | Một cặp mắt khác xem xét trước khi thực thi | Thường tương ứng maker–checker |
| **Maker–checker** | Người lập và người kiểm tra/phê duyệt tách biệt | Maker không tự duyệt giao dịch của mình |
| **Dual authorization** | Hai sự cho phép độc lập theo policy | Có thể nghĩa là hai reviewer, tùy đặc tả |
| **Quorum / M-of-N** | Cần M approval hợp lệ trong N approver khả dụng | Phải quy định danh tính, scope và chống trùng |
| **Dual control** | Hai người cùng kiểm soát thao tác hoặc vật liệu nhạy cảm | Có thể yêu cầu thực hiện đồng thời, không chỉ approval bất đồng bộ |

Không có một cấu hình duy nhất mặc định cho mọi sản phẩm. Trước khi lập trình, hãy viết thành **điều kiện kiểm chứng được**: ai được khởi tạo, cần bao nhiêu reviewer, người khởi tạo có được tính không, phải độc lập ở mức nào, và approval hết hiệu lực khi nào.

### 2.2. Hai trường hợp cần phân biệt rõ

| Policy | Số người tối thiểu | Điều kiện |
|---|---:|---|
| Maker + một checker | **2 người** | Requester R khác reviewer A; A được quyền duyệt |
| Maker + hai checker | **3 người** | R, A, B là ba người khác nhau; A/B đều được quyền duyệt |
| Hai reviewer, requester có thể là một reviewer | **2 người** | A và B khác nhau; requester chỉ được tính nếu policy cho phép |
| Hai người đồng thực thi thao tác | **2 người** | Có thể cần xác thực/hiện diện đồng thời hoặc phiên thao tác ngắn hạn |

**Quy tắc đếm:** Nếu policy cấm requester duyệt, thì hai approval độc lập của reviewer **cần ít nhất ba người** tính cả requester. Đừng gọi nhầm “hai approval” là “hai người tổng cộng”.

## 3. Vì sao cần two-person rule?

Đây là một **kiểm soát rủi ro** đối với hành động có tác động lớn, đặc biệt khi một người có thể gây thiệt hại hoặc bỏ qua kiểm soát nếu được làm trọn quy trình.

Một số tình huống:

- Chi tiền, duyệt hoàn tiền, đổi tài khoản nhận tiền của nhà cung cấp.
- Cấp GlobalAdmin/TenantOwner, thay đổi cấu hình authentication hoặc policy authorization.
- Xóa dữ liệu khối lượng lớn, tắt audit, xuất thông tin cá nhân nhạy cảm.
- Chuyển ownership của tenant hoặc dự án quan trọng.
- Thay đổi khóa mã hóa, xoay khóa hệ thống trọng yếu, thao tác recovery.
- Triển khai thay đổi production có nguy cơ cao theo quy trình vận hành.

Two-person rule giúp **giảm rủi ro một người đơn lẻ** tự tạo và tự hợp thức hóa một thao tác, nhưng không bảo đảm tuyệt đối không gian lận. Hai người có thể thông đồng; thiết bị/tài khoản có thể bị chiếm; reviewer có thể phê duyệt hình thức. Nó cần kết hợp least privilege, đào tạo reviewer, bằng chứng minh bạch, giám sát và giới hạn nghiệp vụ.

### 3.1. Authentication không thay authorization

- **AuthN** trả lời người đang xác thực có phải U-29 không.
- **AuthZ** trả lời U-29 có quyền **payment:approve** trên yêu cầu P-701 thuộc tenant T-ALPHA không.
- **SoD** trả lời U-29 có độc lập với requester và những approver đã tham gia không.

Một token hợp lệ của requester không phải bằng chứng checker đã đồng ý. Tương tự, hai token hợp lệ không chứng minh hai người độc lập nếu cùng một người sở hữu cả hai danh tính.

## 4. Ví dụ xuyên suốt: duyệt chi trả ở SaaS nhiều tenant

Giả sử hệ thống có T-ALPHA và T-BETA.

| Principal | Danh tính con người | Role / scope |
|---|---|---|
| **U-17 / An** | Person H-17 | PaymentMaker tại T-ALPHA |
| **U-29 / Bình** | Person H-29 | PaymentReviewer tại T-ALPHA |
| **U-34 / Chi** | Person H-34 | PaymentReviewer tại T-ALPHA |
| **U-70 / Dũng** | Person H-70 | PaymentReviewer tại T-BETA |
| **U-88 / An-alt** | **Cũng Person H-17** | Tài khoản phụ của An, cần nhận diện theo identity linking |
| **payment-worker** | Workload, **không phải người** | Thực thi payment job đã được phép |

Các yêu cầu chi trả:

| Payment request | Tenant | Requester | Amount (đơn vị nhỏ nhất) | Người nhận | Status |
|---|---|---|---:|---|---|
| **PAY-101** | T-ALPHA | U-17/H-17 | 5.000.000 | Vendor V-01 | pending |
| **PAY-102** | T-ALPHA | U-17/H-17 | 50.000.000 | Vendor V-02 | pending |
| **PAY-201** | T-BETA | U-70/H-70 | 7.000.000 | Vendor V-09 | pending |

Chính sách ví dụ:

- Request nhỏ hơn **10.000.000 đơn vị nhỏ nhất**: maker + **một reviewer độc lập**.
- Request từ **10.000.000 trở lên**: maker + **hai reviewer độc lập**.
- Requester không được duyệt request của mình; người có cùng **humanId** với requester cũng không được tính.
- Reviewer phải có permission **payment:approve** tại tenant của payment, membership active và không thuộc danh sách xung đột.
- Người nhận tiền, số tiền, currency, tenant, chứng từ và action phải **được ràng buộc với nội dung đã phê duyệt**.
- Approval bị hủy hiệu lực nếu payload trọng yếu thay đổi hoặc có revoke/policy change vượt freshness contract.
- Worker chỉ chi tiền khi trạng thái, số approval và policy **được kiểm tra lại**.

Ví dụ:

| Request/chuỗi hành động | Kỳ vọng |
|---|---|
| An tạo PAY-101, Bình duyệt | Có thể đủ điều kiện thực thi sau recheck |
| An tạo PAY-101, An tự duyệt | Deny |
| An tạo PAY-101, An-alt duyệt | Deny vì cùng humanId=H-17 |
| An tạo PAY-102, Bình duyệt | Chưa đủ: cần reviewer thứ hai |
| An tạo PAY-102, Bình và Chi duyệt | Có thể đủ nếu hai approval còn hiệu lực |
| An tạo PAY-102, Bình nhấn Approve hai lần | Vẫn chỉ một reviewer hợp lệ |
| Dũng reviewer của T-BETA duyệt PAY-101 | Deny do sai tenant |
| Đổi tài khoản người nhận sau khi Bình duyệt | Không thực thi theo approval cũ |

Các con số chỉ để học cách chọn policy theo mức rủi ro; production phải quy định **tiền tệ, minor units, ngưỡng, quy đổi và version** để không bị phân nhỏ/chuyển đổi gây bypass.

## 5. Mô hình subject – action – resource – context

Một quyết định duyệt phải dựa trên đầy đủ bốn thành phần:

| Thành phần | Thuộc tính minh họa | Ý nghĩa |
|---|---|---|
| **Subject** | reviewerUserId, humanId, enabled, roles, membership | Ai đang duyệt, có độc lập và có quyền không? |
| **Action** | payment:approve | Hành động đang được đề nghị |
| **Resource** | PaymentIntent PAY-102, tenant, requester, amount, digest | Nội dung và phạm vi cụ thể |
| **Context** | policyVersion, approval state, timestamp, assurance, prior approvals | Điều kiện để duyệt hợp lệ |
| **Effect** | Permit/Deny/Indeterminate | Kết quả policy |
| **Enforcement** | Approval row và chuyển trạng thái nếu hợp lệ | Có hay không có side effect |

Một policy mô tả điều kiện:

~~~text
PERMIT payment:approve IF
  reviewer is authenticated and enabled
  AND reviewer has active membership in payment.tenantId
  AND reviewer has payment:approve in payment.tenantId
  AND reviewer.humanId != payment.requesterHumanId
  AND reviewer.humanId is not among accepted reviewerHumanIds
  AND reviewer is independent under applicable conflict rules
  AND payment.status == pending
  AND approval targets payment.currentRevision/currentDigest
  AND payment is within approval policy and reviewer limits
  AND requested tenant == verified tenant == payment.tenantId
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

**Đây là policy minh họa**, không phải cú pháp của một engine cụ thể. Với hai reviewer, điều kiện **reviewer khác requester** phải áp dụng cho **từng người**, đồng thời hai reviewer cũng phải khác nhau.

### 5.1. Phân quyền cấp chức năng và cấp tài nguyên

Permission **payment:approve** chỉ cho quyền được xét thao tác phê duyệt. Nó không bảo đảm được duyệt **mọi payment**. PEP/PDP vẫn phải kiểm tra tenant, scope, amount, creator/requester, trạng thái, người nhận và policy tương ứng.

Permission **payment:create** cũng không tự cấp **payment:approve** hay **payment:release**. UI hiển thị nút Approve không phải quyết định bảo mật cuối cùng.

### 5.2. Explicit Deny và thiếu thuộc tính

Nếu không biết requesterHumanId, reviewerHumanId hoặc membership mới nhất do PIP lỗi, PDP **không có cơ sở trả Permit**. Tùy thiết kế có thể trả Indeterminate rồi PEP từ chối thao tác. Không cho phép dựa trên “không chứng minh được là cùng người”.

## 6. Static SoD và Dynamic SoD

**Separation of duties** có thể được áp dụng ở cấp role hoặc cấp giao dịch.

### 6.1. Static Separation of Duties (SSD)

SSD hạn chế việc **gán đồng thời** các role xung đột cho cùng một principal hoặc cùng một người.

Ví dụ:

~~~text
PaymentMaker và PaymentReviewer không được đồng thời
gán cho cùng humanId trong cùng tenant nếu policy SSD yêu cầu.
~~~

Điều này giúp giảm xung đột từ giai đoạn quản trị role. Tuy nhiên, nếu một user được quyền maker ở tenant A và reviewer ở tenant B, hai role đó không nhất thiết xung đột vì **scope khác nhau**.

### 6.2. Dynamic Separation of Duties (DSD)

DSD cho phép một người có thể mang nhiều năng lực nhưng **không được dùng những năng lực xung đột trên cùng giao dịch**.

Ví dụ một trưởng phòng được cấp cả PaymentMaker và PaymentReviewer tại T-ALPHA để linh hoạt vận hành. Khi trưởng phòng tự tạo PAY-101, policy **vẫn cấm họ phê duyệt PAY-101**. Với request do người khác tạo, họ có thể review nếu đáp ứng tất cả điều kiện.

### 6.3. Vì sao DSD rất quan trọng?

Chỉ cấm cùng một người có hai role có thể không giải quyết:

- User có tài khoản phụ do cùng người kiểm soát.
- User được reviewer role sau khi khởi tạo request.
- User dùng quyền impersonation để “duyệt hộ”.
- User được ủy quyền động hoặc chuyển team.
- Một người thao tác bằng service account hoặc dùng session của người khác.

**Kiểm tra role assignment** là cần nhưng **không thay kiểm tra danh tính/quan hệ của từng giao dịch**.

### 6.4. SSD và DSD có thể bổ sung nhau

| Cơ chế | Ngăn điều gì? | Không tự giải quyết |
|---|---|---|
| SSD | Gán role maker/reviewer xung đột theo policy | Độc lập giữa các approval trong một giao dịch |
| DSD | Một người tự thực hiện các bước xung đột trên cùng object | Xung đột role rộng hoặc tài khoản phụ nếu identity không thống nhất |
| Two-person workflow | Yêu cầu bằng chứng tham gia độc lập trước commit | Thông đồng, sai dữ liệu, malware, token bị chiếm |
| Step-up AuthN | Tăng độ chắc chắn danh tính trước approval | Không tự cấp quyền và không chứng minh độc lập |
| Audit | Truy vết ai làm gì, khi nào | Không ngăn side effect nếu PEP bỏ qua policy |

## 7. “Hai người” nghĩa là hai danh tính con người thực sự

Một yêu cầu căn bản của two-person rule là xác định **đơn vị đếm**.

Không nên mặc định:

- Hai JWT khác nhau ⇒ hai người.
- Hai user ID khác nhau ⇒ hai người.
- Hai browser/session khác nhau ⇒ hai người.
- Một user + một service account ⇒ hai người.
- Hai lần approve của cùng reviewer ⇒ hai người.
- Một reviewer và tài khoản impersonated của họ ⇒ hai người.

### 7.1. Canonical human identity

Một cách mô hình hóa:

~~~text
account U-17 -> human H-17
account U-88 -> human H-17  (tài khoản phụ)
account U-29 -> human H-29
account U-34 -> human H-34
service payment-worker -> workload W-7 (không phải human)
~~~

Trong những hệ thống không có nhiều tài khoản/impersonation, **userId** có thể đủ cho rule đã được chấp thuận. Nhưng nếu yêu cầu thật là **hai con người độc lập**, nên có một identity binding đáng tin: employeeId, directory person key, identity lifecycle hoặc assurance phù hợp.

**Không tự suy cùng một người chỉ từ tên, email hoặc IP.** Trái lại, hai người ở cùng văn phòng có thể dùng mạng chung. Identity linking phải được quản lý, có cơ chế sửa sai và tuân thủ chính sách riêng tư.

### 7.2. Impersonation và delegated approval

Nếu người quản trị hỗ trợ impersonate U-29, audit và PDP cần biết:

- **realActorId / realHumanId**: người thật đang thao tác.
- **effectiveSubjectId**: user được đại diện.
- **delegationId / impersonationReason**: bằng chứng và scope của quyền đại diện.

Nếu actor thật là chính maker, không được tính lần approve đó là một reviewer độc lập chỉ vì effectiveSubjectId khác. Delegation cũng không tự miễn điều kiện reviewer độc lập.

### 7.3. Reviewer bị chiếm tài khoản

Two-person rule giả định các bên đủ độc lập và được xác thực. Với hành động rủi ro cao, có thể yêu cầu MFA/step-up, device assurance hoặc ký duyệt có ràng buộc hành động. Điều này **không thay thế** scoped permission hay kiểm tra độc lập, nhưng giúp giảm rủi ro tài khoản bị chiếm.

## 8. Kiến trúc PEP, PDP, PIP và PAP

Một hệ thống có thể dùng bốn trách nhiệm:

- **PEP (Policy Enforcement Point):** API, workflow service, worker và database boundary chặn request không có Permit.
- **PDP (Policy Decision Point):** Đánh giá maker/checker, scoped RBAC, ABAC, tenant, mức tiền, request digest và các xung đột.
- **PIP (Policy Information Point):** Nguồn membership, role, human identity binding, workflow state, resource metadata và trạng thái revoke.
- **PAP (Policy Administration Point):** Quản lý phiên bản policy, threshold, vai trò, rule SoD, hiệu lực và approval của chính policy.

~~~mermaid
flowchart TD
    A["Maker: đề nghị hành động nhạy cảm"] --> B["API PEP: xác thực và tạo intent"]
    B --> C["PDP: create permission + tenant/object"]
    C --> D{"Permit?"}
    D -- "Không" --> X["Không tạo yêu cầu hợp lệ"]
    D -- "Có" --> E["Intent bất biến với revision/digest"]
    E --> F["Checker 1: AuthN + PEP + PDP"]
    F --> G["Reviewers distinct + đủ scope + approval valid"]
    G --> H{"Đủ quorum theo policy?"}
    H -- "Chưa" --> E
    H -- "Đủ" --> I["Execution PEP: revalidate state/versions"]
    I --> J{"Permit + điều kiện còn đúng?"}
    J -- "Không" --> Y["Blocked/expired/reapproval"]
    J -- "Có" --> K["Commit side effect + audit/outbox"]
~~~

**PDP trả Permit không tự thực thi hành động.** PEP phải đảm bảo approval áp dụng đúng request, không có trạng thái hoặc policy mới làm mất hiệu lực, và không có đường khác (REST, GraphQL, CLI, worker) bỏ qua kiểm soát.

### 8.1. Trusted context không đến từ request body

Client có thể gửi **approvedBy=U-29**, **humanId=H-29**, **isReviewed=true** hoặc **requiresTwoPeople=false**. Những field này **không phải chứng cứ**, vì client có thể sửa chúng. Server xác định principal từ AuthN và lấy workflow state từ database đáng tin.

## 9. Workflow chuẩn: yêu cầu, review, sẵn sàng, thực thi

Một mô hình cơ bản:

1. **Request:** Maker khởi tạo action nhạy cảm trên resource được phép, chỉ định dữ liệu đích và mục đích.
2. **Freeze:** Server tạo revision/digest cho nội dung chính xác sẽ thực thi.
3. **Review:** Reviewer đọc nội dung, nhận biết rủi ro và quyết định approve/reject bằng danh tính của mình.
4. **Validate independence:** Server kiểm tra reviewer khác maker và các reviewer trước đó theo canonical identity.
5. **Quorum:** Server tính đủ số reviewer **hợp lệ** theo policy, không chỉ đếm số dòng.
6. **Execution:** Service revalidate quyền, state, digest, resource version và các điều kiện nghiệp vụ gần thời điểm commit.
7. **Audit/notify:** Ghi kết quả thực tế và phát event sau commit.

Không có bước nào được phép nhảy thẳng từ **Pending** sang **Executed** chỉ vì client gửi số lượng approval tự khai.

### 9.1. Sơ đồ trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Draft: Maker tạo bản nháp
    Draft --> PendingReview: Submit + đóng băng nội dung
    PendingReview --> PendingReview: Reviewer hợp lệ approve, chưa đủ quorum
    PendingReview --> Ready: Đủ quorum và điều kiện hợp lệ
    PendingReview --> Rejected: Reviewer có quyền reject
    PendingReview --> Cancelled: Requester hủy theo policy
    PendingReview --> Expired: Hết hạn
    Ready --> Executing: Execution PEP revalidate
    Ready --> Cancelled: Hủy trước thực thi nếu policy cho
    Ready --> Expired: Approval hết hiệu lực
    Executing --> Executed: Commit thành công
    Executing --> Failed: Thực thi lỗi có kiểm soát
    Executed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Failed --> [*]
~~~

Sơ đồ chỉ minh họa. Trạng thái **Ready** là điều kiện để bắt đầu revalidation, **không tự là bằng chứng vĩnh viễn được thực thi**. Một số hệ thống có thể gộp Ready/Executing nếu toàn bộ action và approvals nằm trong cùng transaction. Nếu thao tác bất đồng bộ, phải định nghĩa retry và terminal state rõ.

### 9.2. Ai có thể hủy hoặc sửa?

- Maker có thể được phép hủy pending request.
- Reviewer có thể reject theo policy.
- Admin có thể suspend/expire request qua workflow riêng.
- Việc **sửa payload trọng yếu** sau khi có approval phải tạo revision mới và **vô hiệu hóa approval cũ** hoặc yêu cầu review lại theo policy.
- Không cho client tự chỉnh state **Ready** hoặc **Executed**.

## 10. Một approval phải gắn với nội dung chính xác

Lỗi nguy hiểm: Bình duyệt thanh toán **5.000.000** đến nhà cung cấp V-01, sau đó An đổi số tiền thành **50.000.000** hoặc đổi tài khoản ngân hàng, nhưng backend vẫn coi approval cũ hợp lệ.

Approval cần ràng buộc ít nhất:

- **tenantId** và **intentId**;
- **resource/action cụ thể**;
- **request revision**;
- các trường trọng yếu như amount/currency/recipient/payment destination;
- **immutable request digest** hoặc snapshot chuẩn hóa;
- requester/initiator và policy requirement;
- thời điểm approval, thời hạn, reviewer identity và policy version;
- phiên bản resource/attribute nếu quyết định phụ thuộc chúng.

### 10.1. Ví dụ payload được đóng băng

~~~json
{
  "intentId": "PAY-102",
  "tenantId": "T-ALPHA",
  "action": "payment:release",
  "requesterUserId": "U-17",
  "requesterHumanId": "H-17",
  "payment": {
    "invoiceId": "I-102",
    "currency": "VND",
    "amountMinor": 50000000,
    "beneficiaryId": "V-02",
    "beneficiaryAccountVersion": 12
  },
  "revision": 3,
  "requiredReviewerCount": 2
}
~~~

**amountMinor** ở đây là số nguyên theo đơn vị nhỏ nhất do schema tiền tệ/quy tắc hệ thống định nghĩa. Không dùng float không kiểm soát hoặc chuỗi số tiền được client tự diễn giải khác nhau.

### 10.2. Canonicalization và digest

Một digest có thể được tạo từ biểu diễn **canonical** của các trường trọng yếu. Thực tế cần quy định:

1. Tên trường, thứ tự, kiểu, Unicode, số, timezone, null/default và cách serialize.
2. Những trường nào bắt buộc được ràng buộc (đặc biệt account version, recipient và amount).
3. Cách tăng revision khi thay đổi.
4. Cách lưu snapshot và digest tại server, không tin hash do client gửi.
5. Cách so sánh phiên bản trước khi execute.

**Hash không tự là chữ ký số, không chứng minh reviewer đã duyệt.** Nó chỉ là công cụ nhận diện nội dung, trong khi chứng cứ approval đến từ action được server xác thực, lưu có kiểm soát hoặc chữ ký mật mã được thiết kế riêng.

### 10.3. Policy thay đổi sau approval

Nếu một rule mới tăng ngưỡng reviewer hoặc cấm giao dịch, việc giữ approval cũ không mặc nhiên cho phép execute. Cần quy tắc rõ: re-evaluate theo policy hiện hành, minimum policy version, hoặc pin policy revision theo hợp đồng được phê duyệt; **không dùng policy cũ để bypass guardrail mới bắt buộc**.

## 11. Thiết kế policy: bao nhiêu reviewer và ai đủ điều kiện?

Một policy SoD có thể được định nghĩa bằng các nhóm điều kiện:

| Điều kiện | Ví dụ |
|---|---|
| Subject hoạt động | user.enabled=true, membership active |
| Scope | payment reviewer role tại đúng tenant |
| Action | payment:approve trên PaymentIntent |
| Rủi ro/threshold | payment amount, currency, classification |
| Independence | reviewerHumanId khác requesterHumanId |
| Unique reviewers | Mỗi humanId chỉ được tính một lần |
| Delegation | Người đại diện không phá độc lập thực |
| Conflict of interest | Người hưởng lợi không tự review nếu policy cấm |
| State | Intent pending, chưa expired |
| Revision | Approval cho current revision/digest |
| Assurance | MFA/step-up đủ mới nếu risk yêu cầu |
| Version | PDP/PIP có policy/attribute đủ mới |
| Explicit Deny | Guardrail không bị override bởi role rộng |

### 11.1. Tính quorum theo approval hợp lệ

Với hai reviewer, điều kiện đúng không phải:

~~~text
count(approval_rows) >= 2
~~~

mà gần hơn:

~~~text
eligible_approvals =
  approvals where
    decision == approved
    AND intent_revision == current_revision
    AND digest == current_digest
    AND reviewer != requester by canonical human identity
    AND reviewer identity distinct from other counted reviewers
    AND reviewer authorization/assurance meets current policy
    AND approval not revoked/expired

can_execute = eligible_approvals.count >= required_reviewer_count
              AND no higher-priority Deny
              AND resource/action/request still valid
~~~

Lựa chọn có revalidate **từng reviewer ở thời điểm execute** hay dùng approval authorization snapshot còn hạn phải được nêu rõ trong policy. Với hành động rủi ro cao, việc xác minh quyền còn hiệu lực và version/freshness thường quan trọng; không nên mặc định approval cũ vĩnh viễn.

### 11.2. Không “đếm người” bằng role name

Một người có cả **FinanceApprover** và **SecurityApprover** không tự trở thành hai reviewer độc lập chỉ vì có hai role. Nếu policy yêu cầu một reviewer thuộc Finance và một reviewer thuộc Security, cần **hai humanId khác nhau** và mỗi người có role phù hợp cho vị trí tương ứng.

### 11.3. Approval theo department/team

Một rule có thể yêu cầu checker không thuộc nhóm tạo request, hoặc cần hai bộ phận độc lập. Khi đó identity distinct vẫn cần, nhưng **chưa đủ**: phải kiểm tra department, reporting relationship hoặc conflict-of-interest rule từ PIP tin cậy. Không tin department do client gửi.

## 12. Mô hình dữ liệu: intent, reviewer và execution

Một schema PostgreSQL minh họa:

~~~sql
CREATE TABLE payment_intents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  requester_user_id uuid NOT NULL,
  requester_human_id uuid NOT NULL,
  action_code text NOT NULL,
  payload_canonical jsonb NOT NULL,
  payload_digest text NOT NULL,
  revision bigint NOT NULL CHECK (revision > 0),
  resource_version bigint NOT NULL,
  required_reviewer_count integer NOT NULL
    CHECK (required_reviewer_count BETWEEN 1 AND 4),
  policy_version text NOT NULL,
  status text NOT NULL
    CHECK (status IN (
      'pending_review', 'ready', 'executing',
      'executed', 'rejected', 'cancelled', 'expired', 'failed'
    )),
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  executed_at timestamptz,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE payment_approvals (
  tenant_id uuid NOT NULL,
  intent_id uuid NOT NULL,
  intent_revision bigint NOT NULL,
  reviewer_user_id uuid NOT NULL,
  reviewer_human_id uuid NOT NULL,
  reviewed_digest text NOT NULL,
  effect text NOT NULL CHECK (effect IN ('approved', 'rejected')),
  approval_policy_version text NOT NULL,
  approved_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  PRIMARY KEY (tenant_id, intent_id, intent_revision, reviewer_human_id),
  FOREIGN KEY (tenant_id, intent_id)
    REFERENCES payment_intents (tenant_id, id)
);

CREATE INDEX payment_approvals_intent_lookup
ON payment_approvals (tenant_id, intent_id, intent_revision);
~~~

**Giới hạn schema:** Đây là khung mô hình hóa, không phải đủ mọi constraint để triển khai production. Khóa chính của approvals ngăn một **reviewerHumanId** ghi hai approval cùng revision, nhưng:

- Không tự bảo đảm reviewer khác requester: cần policy và kiểm tra transaction hoặc ràng buộc DB phù hợp.
- Không xác minh reviewerHumanId chính chủ: identity binding phải đến từ AuthN/IAM.
- Không ngăn client dùng API khác sửa payload hoặc status: cần quyền ghi, immutable revisions và transaction.
- Không bảo đảm đủ hai reviewer hợp lệ chỉ qua COUNT: quorum evaluator phải kiểm tra effect, digest, version, revoke/expiry và conflict rule.
- Không xác minh role/tenant membership: cần PIP/PDP.
- Không chống replay bên ngoài nếu job/side effect không idempotent.

### 12.1. Tách Requester và Reviewer thành dữ liệu không thể tự khai

Tại lúc tạo intent, **requester_user_id** và **requester_human_id** do server lấy từ principal đã xác thực và nguồn identity. Khi approval, **reviewer_user_id/reviewer_human_id** được lấy từ session reviewer hiện tại. Không chấp nhận client gửi approval thay người khác.

### 12.2. Approval là quan hệ với revision, không chỉ payment ID

Một payment có thể có nhiều revision. Approval cho revision 2 không áp dụng tự động cho revision 3 dù intentId không đổi. Nếu thay target account hoặc amount, tăng revision và trạng thái trở về PendingReview hoặc tạo intent mới.

### 12.3. Quyền quản lý record approvals

Không nên cho requester tự DELETE payment_approvals hoặc UPDATE effect/status. Reviewer chỉ được thực hiện approve/reject/revoke qua API có chính sách; executor có quyền ghi kết quả nhưng không được tự chế dữ liệu approval đã được người khác xác thực.

### 12.4. Audit và transactional outbox

Nên có audit/outbox ghi **cùng transaction** với các thay đổi trạng thái được coi là quyết định hoặc side effect quan trọng. Publisher gửi event sau commit, có retry/idempotency. Event **PaymentReleased** tuyệt đối không được publish trước khi commit giao dịch thành công.

## 13. State transition và kiểm tra quyền ở mỗi bước

Một state machine có các transition được phép:

| Current state | Action | Next state | Quyền/guardrail |
|---|---|---|---|
| PendingReview | approve | PendingReview/Ready | Reviewer độc lập, scope, digest, expiry |
| PendingReview | reject | Rejected | Reviewer có quyền reject |
| PendingReview | cancel | Cancelled | Requester hoặc admin theo policy |
| PendingReview | expire | Expired | Trusted scheduler/time policy |
| Ready | execute | Executing/Executed | Revalidate quorum và resource |
| Ready | revoke approval | PendingReview hoặc blocked | Hợp đồng revoke rõ |
| Executing | commit success | Executed | Thực tế side effect thành công |
| Executing | failure | Failed/retryable | Không tạo trạng thái thành công giả |
| Executed | execute lại | Không đổi | Idempotent, không chi trả lặp |

### 13.1. Không cho client tự đặt Ready

Body như sau phải bị từ chối hoặc bỏ qua theo schema:

~~~json
{
  "intentId": "PAY-102",
  "status": "ready",
  "approvedCount": 2,
  "approvedBy": ["U-29", "U-34"],
  "force": true
}
~~~

Những trường này không phải bằng chứng. Chỉ server workflow được cập nhật state sau khi kiểm tra approval records đáng tin.

### 13.2. Reject không phải chỉ là một approval âm

Một policy có thể quy định **một reject đóng request** hoặc cần số phản đối nhất định. Phải định nghĩa rõ. Không để code đếm hai dòng gồm một approved và một rejected thành “đủ hai approval”.

### 13.3. Expiry và thu hồi

Approval có thể hết hạn riêng với intent. Nếu một reviewer bị thu hồi role hoặc một tài liệu bị đổi classification, policy cần xác định approval trước còn hợp lệ không. Đừng âm thầm cho execute chỉ vì trạng thái Ready đã được lưu.

## 14. TypeScript: tính điều kiện hai người

Ví dụ dưới tập trung vào **định danh người thật**, nội dung được duyệt và độ hợp lệ của reviewer.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  userId: string;
  humanId: string;       // Được identity service xác minh
  enabled: boolean;
};

type Intent = {
  id: string;
  tenantId: string;
  requesterUserId: string;
  requesterHumanId: string;
  revision: number;
  digest: string;
  requiredReviewerCount: number;
  policyVersion: string;
  status: "pending_review" | "ready" | "executed";
  expiresAtMs: number;
};

type Approval = {
  reviewerUserId: string;
  reviewerHumanId: string;
  revision: number;
  digest: string;
  effect: "approved" | "rejected";
  revokedAtMs: number | null;
};

type Decision = {
  effect: Effect;
  reason: string;
};

function assessReviewerIndependence(
  reviewer: Principal,
  intent: Intent,
  approvals: readonly Approval[],
  nowMs: number
): Decision {
  if (!reviewer.enabled) {
    return { effect: "Deny", reason: "REVIEWER_DISABLED" };
  }
  if (intent.status !== "pending_review") {
    return { effect: "Deny", reason: "NOT_PENDING_REVIEW" };
  }
  if (nowMs >= intent.expiresAtMs) {
    return { effect: "Deny", reason: "REQUEST_EXPIRED" };
  }
  if (reviewer.humanId === intent.requesterHumanId) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }

  const alreadyCounted = approvals.some(a =>
    a.reviewerHumanId === reviewer.humanId &&
    a.revision === intent.revision &&
    a.digest === intent.digest &&
    a.effect === "approved" &&
    a.revokedAtMs === null
  );
  if (alreadyCounted) {
    return { effect: "Deny", reason: "DUPLICATE_HUMAN" };
  }
  return { effect: "Permit", reason: "DISTINCT_REVIEWER" };
}

function countMatchingDistinctApprovals(
  intent: Intent,
  approvals: readonly Approval[]
): number {
  const humans = new Set<string>();

  for (const a of approvals) {
    if (a.effect !== "approved") continue;
    if (a.revokedAtMs !== null) continue;
    if (a.revision !== intent.revision) continue;
    if (a.digest !== intent.digest) continue;
    if (a.reviewerHumanId === intent.requesterHumanId) continue;
    humans.add(a.reviewerHumanId);
  }
  return humans.size;
}
~~~

**Giới hạn có chủ đích:** Hai hàm này **chỉ kiểm tra phần độc lập và dữ liệu approval đã được tin cậy**. Chúng **không cấp Permit cuối cùng**; còn phải kiểm tra reviewer có scoped permission, membership active, conflict-of-interest, assurance, approval còn hiệu lực và policy hiện hành. Dữ liệu **humanId** không được nhận từ body và có thể cần cơ chế mapping account aliases.

### 14.1. Không thay đánh giá bằng số user ID

Nếu U-17 và U-88 cùng person H-17, hai account IDs vẫn chỉ đại diện một người. **countMatchingDistinctApprovals** dùng Set của humanId để tránh đếm trùng, nhưng cần **identity binding đáng tin**; nếu userId/humanId do client tự quyết thì logic này không có giá trị bảo mật.

## 15. TypeScript/Express: endpoint Approve có PEP

Giả định:

- **requireAuthentication** xác thực principal và humanId từ hệ thống tin cậy.
- **resolveTenantContext** xác minh membership ở tenant.
- **tx.intents.lockWithinTenant** khóa intent trong transaction.
- **authorization.decide** thực hiện policy reviewer theo subject/action/resource/context.
- **tx.approvals** lưu approval ràng buộc revision/digest và unique reviewerHumanId.
- **tx.auditOutbox** ghi dấu vết thay đổi trạng thái.

~~~ts
app.post(
  "/api/tenants/:tenantKey/payment-intents/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const reviewer = req.principal as Principal;
    const observed = req.body?.observedDigest;

    // Client chứng minh họ đang duyệt đúng nội dung họ đã xem;
    // server tự xác minh digest khớp record có thẩm quyền.
    if (typeof observed !== "string" || observed.length > 128) {
      return res.status(422).json({ code: "INVALID_REVIEW_PAYLOAD" });
    }

    let ctx: { tenantId: string };
    try {
      ctx = await resolveTenantContext(
        reviewer, req.params.tenantKey
      );
    } catch {
      return res.status(503).json({ code: "TENANT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    try {
      const result = await db.transaction(async tx => {
        const intent: Intent | null = await tx.intents.lockWithinTenant({
          tenantId: ctx.tenantId, id: req.params.id
        });
        if (!intent) return "not_found" as const;
        if (intent.digest !== observed) return "changed" as const;

        const approvals: Approval[] =
          await tx.approvals.listForRevision({
            tenantId: ctx.tenantId,
            intentId: intent.id,
            revision: intent.revision
          });

        const independent = assessReviewerIndependence(
          reviewer, intent, approvals, Date.now()
        );
        if (independent.effect !== "Permit") {
          return "denied" as const;
        }

        const policy = await authorization.decide({
          subject: reviewer,
          action: "payment:approve",
          resource: intent,
          context: { tenantId: ctx.tenantId, approvals }
        });
        if (policy.effect === "Deny") return "denied" as const;
        if (policy.effect !== "Permit") return "unavailable" as const;

        await tx.approvals.insertDistinctHuman({
          tenantId: ctx.tenantId,
          intentId: intent.id,
          revision: intent.revision,
          digest: intent.digest,
          reviewerUserId: reviewer.userId,
          reviewerHumanId: reviewer.humanId,
          policyVersion: policy.policyVersion
        });

        const nextApprovals = [...approvals, {
          reviewerUserId: reviewer.userId,
          reviewerHumanId: reviewer.humanId,
          revision: intent.revision,
          digest: intent.digest,
          effect: "approved" as const,
          revokedAtMs: null
        }];

        // Đây là trạng thái ứng viên; executor còn phải revalidate.
        if (countMatchingDistinctApprovals(intent, nextApprovals) >=
            intent.requiredReviewerCount) {
          await tx.intents.markReadyIfRevision({
            tenantId: ctx.tenantId,
            id: intent.id,
            revision: intent.revision
          });
        }

        await tx.auditOutbox.recordApproval({
          tenantId: ctx.tenantId,
          intentId: intent.id,
          reviewerHumanId: reviewer.humanId,
          revision: intent.revision,
          policyVersion: policy.policyVersion
        });
        return "recorded" as const;
      });

      if (result === "not_found") return res.sendStatus(404);
      if (result === "changed") {
        return res.status(409).json({ code: "REVIEW_CONTENT_CHANGED" });
      }
      if (result === "denied") return res.sendStatus(403);
      if (result === "unavailable") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      return res.status(200).json({ reviewRecorded: true });
    } catch {
      // Bao gồm unique conflict/DB failure; không tự coi là approved.
      return res.status(503).json({ code: "REVIEW_NOT_RECORDED" });
    }
  }
);
~~~

**Code mang tính minh họa và chưa thể chạy độc lập.** Ứng dụng thực cần typed errors, transaction timeout, membership/version freshness, role scope, check reviewer không có conflict, chữ ký/step-up khi cần và chống replay/idempotency theo contract. Để tránh giữ database locks quá lâu, có thể đánh giá policy sơ bộ trước transaction rồi **kiểm tra lại hoặc áp dụng version fence** tại điểm ghi. Không được giảm mức kiểm tra chỉ để giảm latency.

### 15.1. Vì sao observedDigest chỉ là điều kiện, không là quyền?

Client gửi observedDigest để xác nhận họ đang duyệt một revision cụ thể. Nó **không chứng minh danh tính** và không thay thế permission. Server phải so với snapshot được lưu; không lấy digest từ client làm nguồn sự thật.

Một reviewer cố tình duyệt mà không đọc nội dung vẫn có thể gửi digest họ thấy từ một nguồn khác. Nếu yêu cầu assurance cao, quy trình có thể cần giao diện hiển thị diff, step-up và ký giao dịch có bind nội dung, nhưng không có giải pháp UI nào tự bảo đảm người đó đã thật sự đọc cẩn thận.

### 15.2. Uniqueness cần enforcement ở DB

Hai request approve đồng thời của cùng reviewer không được tạo hai hàng có thể được đếm. **Unique constraint theo humanId + intentId + revision** là lớp bảo vệ quan trọng bên cạnh kiểm tra bằng code. Trả 409/conflict hoặc idempotent result theo hợp đồng; không biến duplicate thành approval thứ hai.

### 15.3. Approval chưa thực hiện chi trả

Response **reviewRecorded: true** chỉ xác nhận server đã ghi nhận một review hợp lệ; nó **không có nghĩa tiền đã được chuyển**. Workflow cần xử lý trạng thái Ready/Executed riêng, và client không được suy từ 200 của Approve thành 200 của PaymentRelease.

## 16. Execution PEP: chỉ thực thi khi đủ điều kiện

Worker hoặc endpoint cuối cùng phải tự kiểm tra **hai người thực sự** và tính hợp lệ hiện hành, ngay cả khi intent.status=ready.

### 16.1. Điều kiện trước commit

- Intent và action đúng, tenant đã xác minh, chưa executed/cancelled/expired.
- Payload canonical và digest không thay đổi, đúng revision.
- Tập reviewer đạt quorum **theo chính sách hiện hành có hiệu lực**.
- Reviewer distinct theo humanId, khác requester nếu rule yêu cầu.
- Mọi reviewer có approval hợp lệ, đúng tenant, action và digest; không bị revoke.
- Actor/delegation/assurance và resource state đủ mới theo contract.
- Payment recipient, invoice, account version, currency/amount và hạn mức vẫn phù hợp.
- Executor workload chỉ được phép thi hành loại job/scope này.
- Không có explicit Deny hoặc policy/tenant suspension.
- Side effect diễn ra **một lần**, có audit và idempotency.

### 16.2. Pseudocode cho execute

~~~ts
async function executeReadyPayment(
  worker: TrustedWorkload,
  tenantId: string,
  intentId: string
): Promise<"executed" | "blocked" | "retryable"> {
  return db.transaction(async tx => {
    const intent = await tx.intents.lockWithinTenant({ tenantId, id: intentId });
    if (!intent || intent.status !== "ready") return "blocked";

    const approvals = await tx.approvals.listForRevision({
      tenantId, intentId, revision: intent.revision
    });

    // Giả định evaluator trả Permit chỉ khi đã kiểm tra số người,
    // role/membership, SoD, resource version, digest và policy version.
    const decision = await policy.evaluateExecution({
      worker, intent, approvals, tenantId
    });
    if (decision.effect !== "Permit") {
      return decision.effect === "Deny" ? "blocked" : "retryable";
    }

    const changed = await tx.payments.applyOnceIfCurrent({
      tenantId,
      paymentId: intent.id,
      expectedResourceVersion: intent.resourceVersion,
      payloadDigest: intent.digest
    });
    if (changed !== 1) {
      throw new ConflictError("PAYMENT_CHANGED_OR_ALREADY_EXECUTED");
    }

    await tx.intents.markExecuted({ tenantId, id: intentId });
    await tx.auditOutbox.recordExecution({
      tenantId, intentId, policyVersion: decision.policyVersion
    });
    return "executed";
  });
}
~~~

Đây là **pseudocode kiến trúc**. Hàm **payments.applyOnceIfCurrent** phải bao gồm điều kiện cập nhật hoặc lưu ledger có unique idempotency identity và các ràng buộc nghiệp vụ thích hợp. Với chuyển tiền qua nhà cung cấp bên ngoài, **không thể đảm bảo atomicity giữa database nội bộ và API bên ngoài** chỉ bằng một DB transaction; cần workflow trạng thái, idempotency của payment provider, transactional outbox và reconciliation. Không tuyên bố thanh toán thật đã thành công trước khi hệ thống có bằng chứng từ provider.

### 16.3. Không chỉ tin approvalCount được lưu

Một counter **approvedCount=2** là dữ liệu dẫn xuất, có thể bị lỗi thời hoặc bị ghi nhầm. Executor nên tính/quyết định dựa trên các approval records hợp lệ và identity binding, revision/digest, quyền hiện hành. Nếu cache quorum, cần tính nhất quán và version fence tương ứng.

## 17. Transaction, TOCTOU và thay đổi đồng thời

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi dữ liệu dùng để đánh giá không còn đúng lúc thực thi.

Ví dụ:

1. Bình duyệt PAY-102 tại revision 3, amount 50.000.000.
2. An sửa beneficiary account và tạo revision 4.
3. Chi duyệt revision 4.
4. Một worker cẩu thả đếm approval của Bình ở revision 3 và Chi ở revision 4 thành “hai người”.
5. Worker chi trả revision 4 mà **chưa đủ hai approval cho revision 4**.

**Giải pháp:** Chỉ đếm approval thuộc **cùng intent revision/digest**; thay payload trọng yếu phải invalid/review lại.

### 17.1. Concurrent approvals

Bình và Chi cùng approve trong hai request. Transaction khóa intent hoặc dùng concurrency control và unique constraints để không mất dữ liệu hoặc chuyển Ready sớm/sai.

### 17.2. Concurrent revision edit

Một request thay payload cùng lúc approval được ghi. Nếu không khóa intent hoặc kiểm tra revision, approval có thể nhắm nội dung cũ nhưng được gắn lên nội dung mới. Cần serialization, expected revision và state machine.

### 17.3. Membership/reviewer role bị revoke

Row lock intent không khóa IAM ngoài database. Một reviewer có thể bị thu hồi role trong khi worker đang revalidate. Cần đặt **revocation latency/freshness contract**, minimum membership/policy version hoặc cách kiểm tra nhất quán khác. Với thao tác rất nhạy cảm, không dùng last-known-good Permit ngoài contract.

### 17.4. Expiration gần thời điểm execute

Nếu approval chỉ hợp lệ đến 10:00:00 mà worker chạy lúc 10:00:01, không thể coi nó còn hợp lệ vì request đã được đưa vào queue trước đó. Xác định mốc thời gian được dùng, trusted clock, timezone và transaction boundary.

## 18. Quản lý role, cấp quyền và two-person rule

Một ví dụ ngoài thanh toán: **cấp role TenantAdmin hoặc GlobalAdmin**.

Một workflow có thể yêu cầu:

- Requester có **role:assignment:request** trong tenant phù hợp.
- Approver có **role:assignment:approve** và độc lập với requester/beneficiary theo policy.
- Target user, target role và tenant được kiểm tra bằng nguồn tin cậy.
- Role GlobalAdmin không thể cấp qua endpoint TenantAdmin thông thường.
- Approval bind với **targetUserId, targetRole, tenantId, expiry và các điều kiện**.
- Execution service revalidate quyền của các bên và target assignment trước khi ghi.

### 18.1. Không tự duyệt quyền của mình

Một người có thể khởi tạo yêu cầu nâng quyền cho chính họ nhưng bị cấm approve nó; với role đặc biệt, policy còn có thể **cấm self-request** hoặc yêu cầu thêm người độc lập. Quy tắc phải được xác định trước, không suy rằng hễ có reviewer thứ hai là mọi self-benefit được phép.

### 18.2. Người được cấp role có được làm checker?

Nếu targetUser chính là một reviewer, họ có xung đột lợi ích. Policy có thể cấm beneficiary duyệt, bất kể họ không phải requester. Để bảo vệ chức năng này, cần kiểm tra **requester, approver, beneficiary và các quan hệ**.

### 18.3. Approval của chính policy thay đổi

Nếu một người sửa quy định quorum từ 2 thành 1 rồi tự phê duyệt payment, two-person rule bị bypass ở **PAP** thay vì API payment. Các thay đổi policy nhạy cảm cũng cần review/approval tách trách nhiệm, version/audit và quyền phát hành tối thiểu.

## 19. Two-person rule cho owner transfer, xóa dữ liệu và export

| Action | Vì sao nhạy cảm? | Bằng chứng cần bind |
|---|---|---|
| **tenant:transfer_owner** | Thay quyền quản trị tài sản tổ chức | Source/target owner, tenant, consent, approval |
| **document:bulk_delete** | Có thể xóa nhiều tài nguyên | Tenant, query snapshot, item IDs/scope, số lượng |
| **customer_data:export** | Rủi ro lộ dữ liệu lớn | Tenant, loại dữ liệu, field, filter, recipient, expiry |
| **policy:publish** | Có thể nới rộng cấp quyền | Diff, hash policy, actor/reviewer, version |
| **key:rotate** | Ảnh hưởng bảo mật và khả dụng | Key ID, environment, scope, lịch áp dụng |
| **billing:refund** | Rủi ro tài chính | Amount, currency, beneficiary, invoice, requester |

**Quyền checker không tự cho quyền trên mọi object.** Một reviewer T-ALPHA không thể duyệt bulk export của T-BETA chỉ vì cùng dùng hành động export. Với dữ liệu cấp object/field, cả yêu cầu và execution cần giữ tenant/object/field scope.

### 19.1. Bulk action đòi hỏi định nghĩa phạm vi bất biến

Nếu request là “xóa mọi tài liệu match filter X”, danh sách đối tượng có thể thay đổi khi job chạy. Hợp đồng cần xác định duyệt một **snapshot item IDs** hay một **live query có giới hạn được phê duyệt**, và revalidate mỗi item nếu policy phụ thuộc object-level attributes. Không cho approve một filter hẹp rồi execute với filter rộng hơn.

### 19.2. Export và kết quả job

Phê duyệt tạo export không tự cấp quyền cho ai tải file sau đó. Job status, result và signed URL cần object-level/field-level authorization riêng, thời hạn và audit. Workload dùng service account rộng vẫn phải tuân thủ authorization đã được phê duyệt cho job.

## 20. UI review: cần thấy đúng nội dung, nhưng quyết định ở server

Một UI đúng nên trình bày rõ:

- Requester, tenant, action, resource.
- Số tiền và đơn vị tiền tệ; người nhận và tài khoản nhận tiền đã che hợp lý.
- Khác biệt giữa version hiện tại với phiên bản trước, nếu request được sửa.
- Nhóm rủi ro, policy áp dụng, số reviewer đã chấp thuận và số còn cần.
- Thời hạn, các ràng buộc và tác dụng sau execute.
- Nút Approve/Reject theo quyền hiện hành và cơ chế step-up nếu cần.

Tuy nhiên:

- **Ẩn nút Approve cho requester không thay server-side Deny.**
- **Disable nút ở frontend không bảo vệ direct HTTP hoặc GraphQL mutation.**
- Không serialize payload nhạy cảm cho reviewer không có quyền xem.
- Không tin giá trị “2 of 2” gửi từ client như một quyết định authorization.
- Khi server báo request stale, bắt reviewer tải lại snapshot/digest trước khi duyệt.

### 20.1. UX không được giả thành chứng cứ

Một checkbox “Tôi đã xem kỹ” có thể hỗ trợ quy trình, nhưng không chứng minh nội dung thật sự đã được đọc. Chính sách có thể yêu cầu reviewer xác nhận, step-up và hiển thị diff rõ, nhưng server vẫn phải kiểm tra danh tính/permission và nội dung.

## 21. Bảo vệ REST, GraphQL, worker và internal API

Two-person rule thường bị bỏ qua ở đường truy cập thứ hai:

~~~graphql
mutation {
  releasePayment(intentId: "PAY-102") {
    status
  }
}
~~~

Nếu REST release được bảo vệ nhưng GraphQL resolver trực tiếp gọi paymentRepo.release, checker có thể bị bỏ qua. Tương tự, một admin batch endpoint hoặc internal worker API có thể ghi trạng thái Executed mà không kiểm tra approvals.

**Yêu cầu:** Tất cả entry point dẫn đến cùng side effect phải sử dụng **cùng domain enforcement** và kiểm tra quorum trước execute.

### 21.1. Direct database update

Database credential ứng dụng không nên được cấp quyền UPDATE tùy ý mọi trạng thái nhạy cảm nếu có thể tách role/store procedure hoặc dùng controlled service. RLS/column constraints/unique idempotency keys có thể giảm rủi ro, nhưng **không tự hiểu quy tắc người thật độc lập**, vì vậy PEP vẫn cần kiểm tra workflow.

### 21.2. Background worker

Một worker được phép chuyển tiền về mặt kỹ thuật không có nghĩa mọi job trong queue đã được two-person approved. Worker phải xác minh nguồn job, tenant, digest, revision, quorum, policy, expiry và replay trước side effect.

### 21.3. Webhook và callback

Một callback của payment provider có thể thông báo trạng thái chi trả đã hoàn tất. Webhook signature và idempotency phải được xác minh. Không để webhook chứa **approvedCount=2** do bên ngoài gửi tự thay cho quyết định reviewer nội bộ.

### 21.4. Service delegation

Nếu một internal service gọi thay người dùng, hệ thống phải ghi **real actor**, delegated scope, user identity và workload identity. Không tính service và human requester như “hai người” trong two-person rule.

## 22. Fail closed, 401/403/404/409/503 và trạng thái lỗi

| Tình huống | Hành vi phù hợp | Bất biến |
|---|---|---|
| Chưa AuthN | 401/challenge | Không ghi approval |
| Reviewer thiếu permission đúng tenant | 403/404 theo policy | Không có approval hợp lệ |
| Reviewer trùng requesterHumanId | Deny | Không tăng quorum |
| Reviewer đã approve revision này | 409/idempotent theo contract | Không tính hai lần |
| Tenant/resource sai scope | 404 hoặc 403 nhất quán | Không lộ dữ liệu tenant khác |
| Digest/revision không khớp | 409/412, yêu cầu review lại | Không áp approval cũ lên nội dung mới |
| Intent expired/cancelled | 409/410 hoặc trạng thái hợp đồng | Không thực thi |
| Quorum chưa đủ | Pending/Ready=false | Không commit side effect |
| PDP/PIP unavailable | 503/Indeterminate | Không dùng Permit thiếu căn cứ |
| Transaction conflict | 409 hoặc retryable | Không thực thi hai lần |
| Đã executed và request lặp | Trả kết quả idempotent nếu đúng identity | Không chi trả lặp |

**Fail closed** không bắt buộc trả 403 cho mọi lỗi. Nó có nghĩa là **khi không có Permit hợp lệ và đủ bằng chứng độc lập, PEP không tạo side effect**. Log vận hành cần phân biệt **Deny** do policy với **Indeterminate** do thiếu dữ liệu hoặc lỗi hệ thống.

### 22.1. Không rò rỉ danh tính/tenant qua lỗi

Nếu reviewer ở T-BETA cố duyệt PAY-102 của T-ALPHA, response không nên tiết lộ số tiền, tên nhà cung cấp hoặc danh sách reviewer đã duyệt. Có thể trả 404 thống nhất, trong khi audit nội bộ ghi reason code phù hợp.

## 23. Cache, revoke và policy-version drift

Các nguồn quyết định có thể thay đổi:

- Reviewer bị thu hồi role hoặc rời tenant.
- Requester bị khóa account.
- Policy tăng reviewer count hoặc bổ sung conflict-of-interest Deny.
- Intent đổi digest/revision.
- Payment chuyển trạng thái hoặc beneficiary account thay đổi.
- Identity binding phát hiện hai user accounts cùng một humanId.
- Approval bị revoked hoặc expired.

### 23.1. Không cache Permit vô hạn

Cache key cho decision phải đủ subject, action, tenant, resource, revision/digest, policyVersion và context có liên quan. TTL không thể thay cơ chế revoke nếu policy yêu cầu hiệu lực nhanh. Với execution nhạy cảm, nên re-evaluate hoặc dùng version fence từ các nguồn authoritative.

### 23.2. Version fence cho approvals

Approval có thể lưu policyVersion, identityVersion, membershipVersion và intentRevision. Executor cần xác minh các version còn đáp ứng **minimum effective version** hoặc contract reauthorization. Một dòng approval cũ không được dùng để bypass policy mới bắt buộc hai checker.

### 23.3. Event đến sai thứ tự

Event **ApprovalRevoked v4** có thể đến trước event **Approved v3** tại cache. Consumer không được dùng event v3 muộn để phục hồi approval đã bị thu hồi. Dùng monotonic sequence, idempotent handlers, reconciliation và cảnh báo consumer lag.

### 23.4. Multi-region

Nếu hai PDP/PEP region khác nhau quan sát approvals hoặc membership ở phiên bản khác nhau, một vùng có thể nghĩ Ready sớm. Với transfer/payment nhạy cảm, cần cơ chế consistency/fence rõ, hoặc block khi không xác minh được quorum và quyền hiện hành.

## 24. Break-glass và ngoại lệ khẩn cấp

Một tình huống khẩn cấp có thể không có reviewer khả dụng. **Không âm thầm tắt two-person rule** bằng cờ request **force=true** hoặc cho GlobalAdmin tự approve trong code thường.

Nếu tổ chức cho phép **break-glass**, phải thiết kế một workflow riêng được phê duyệt:

- Điều kiện kích hoạt và loại sự cố đủ nghiêm trọng.
- Quyền đặc biệt tạm thời, scope tối thiểu, expiry và step-up AuthN.
- Cơ chế ghi nhận người kích hoạt, lý do, bằng chứng và thông báo.
- Giới hạn action có thể thực hiện; một số action có thể tuyệt đối không cho bypass.
- Review hậu kiểm độc lập và cảnh báo gần thời gian thực.
- Thu hồi quyền khẩn cấp khi kết thúc sự cố.

**Break-glass không phải là một lần tuân thủ two-person rule theo nghĩa thông thường.** Nó là một **ngoại lệ có kiểm soát**, phải được công bố và giám sát theo chính sách tổ chức; không đánh dấu audit là “dual approval fulfilled” nếu thực tế không đủ người.

## 25. Audit, non-repudiation và quan sát vận hành

Một sự kiện audit cho two-person workflow cần đủ để trả lời:

- Ai khởi tạo? UserId và humanId xác thực như thế nào?
- Ai review? Danh tính thực, role, tenant, phương thức xác thực và phạm vi?
- Nội dung nào được review? Revision/digest, amount/currency, resource IDs?
- Quyết định ra sao? Permit, Deny, Indeterminate, reason code, policy version?
- Approval còn hiệu lực tại lúc execute không?
- Ai/worker nào thực thi? Kết quả thật, transaction/job/provider ID?
- Có revoke, retry, break-glass, conflict hay sửa payload không?

| Audit field | Ví dụ | Giá trị |
|---|---|---|
| tenantId | T-ALPHA | Ranh giới quyền |
| intentId / revision | PAY-102 / 3 | Yêu cầu chính xác |
| payloadDigest | sha256:... | Nội dung được ràng buộc |
| requesterUserId / requesterHumanId | U-17 / H-17 | Maker |
| reviewerUserId / reviewerHumanId | U-29 / H-29 | Checker |
| action | payment:approve | Hành động |
| policyVersion | v13 | Chính sách áp dụng |
| decision | Permit | Kết quả PDP |
| effectRecorded | approved | Sự kiện workflow |
| requiredReviewerCount | 2 | Quorum theo rule |
| requestId / timestamp | req-901 / UTC | Correlation |
| executionOutcome | pending/executed/blocked | Side effect thực |

Ví dụ một approval event:

~~~json
{
  "requestId": "req-901",
  "tenantId": "T-ALPHA",
  "intentId": "PAY-102",
  "revision": 3,
  "payloadDigest": "sha256:EXAMPLE_DIGEST",
  "requesterHumanId": "H-17",
  "reviewerUserId": "U-29",
  "reviewerHumanId": "H-29",
  "action": "payment:approve",
  "decision": "Permit",
  "policyVersion": "v13",
  "effectRecorded": "approved",
  "executionOutcome": "pending"
}
~~~

### 25.1. Audit không tự là chữ ký số

Một log có thể xác minh hệ thống ghi nhận action, nhưng **không tự bảo đảm không thể chối bỏ về mặt pháp lý**. Nếu có yêu cầu **non-repudiation** nghiêm ngặt, cần giải pháp chữ ký số, key protection, transaction signing, retention và tiêu chuẩn phù hợp; các biện pháp này bổ sung cho AuthZ/SoD.

### 25.2. Bảo vệ dữ liệu audit

Không log raw token, OTP, password, toàn số tài khoản ngân hàng hoặc dữ liệu cá nhân không cần. Audit có thể lưu masked beneficiary, digest và reference đến bản ghi được mã hóa/bảo vệ. Quyền đọc audit và retention phải có policy riêng.

### 25.3. Metric và cảnh báo

- Tỷ lệ self-approval và duplicate-human bị từ chối.
- Số request còn chờ reviewer, tuổi pending, tỷ lệ expired/rejected.
- Phân bố requiredReviewerCount theo loại hành động/risk.
- Số intent Ready nhưng bị chặn khi execute do reauthorization.
- Số approval có digest/revision không khớp.
- Độ trễ giữa reviewer cuối và execution.
- Số hành động nhạy cảm thiếu audit/approval (mục tiêu: 0).
- Tỷ lệ PDP/PIP timeout, stale membership, policy-version drift.
- Số break-glass, lý do và tỷ lệ hậu kiểm hoàn tất.
- Duplicate provider payment/retry conflict và reconciliation findings.

Các chỉ số không thay kết luận điều tra; nhiều Deny có thể do UI lỗi thời, cấu hình sai hoặc hành vi đáng ngờ.

## 26. Những lỗi thường gặp khi triển khai two-person rule

### Lỗi 1: Hai account được coi là hai con người

An dùng U-17 tạo request và U-88 approve, dù cả hai cùng humanId H-17. **Sửa:** Canonical identity, identity linking, kiểm tra độc lập ở server.

### Lỗi 2: Hai lần Approve của một reviewer

Bình nhấn nút hai lần và approvedCount tăng 2. **Sửa:** Unique constraint theo humanId+intentRevision, quorum tính từ approvals distinct.

### Lỗi 3: Dựa vào tên role nhưng không kiểm tra tenant

PaymentReviewer của T-BETA duyệt thanh toán T-ALPHA. **Sửa:** Role assignment scoped và resource tenant xác minh.

### Lỗi 4: Chỉ chặn nút self-approval ở frontend

Maker ẩn nút nhưng gọi POST /approve trực tiếp. **Sửa:** PEP/PDP kiểm tra requesterHumanId khác reviewerHumanId.

### Lỗi 5: Tin approvedBy hoặc isApproved từ body

Client gửi JSON mạo danh approver. **Sửa:** Lấy danh tính review từ AuthN và lưu record tại server.

### Lỗi 6: Không bind approval vào payload

Người nhận/số tiền bị đổi sau review và vẫn execute. **Sửa:** Immutable revision/digest và reapproval khi thay đổi trọng yếu.

### Lỗi 7: Đếm tất cả approval rows

Một dòng rejected và một dòng approved bị tính là hai. **Sửa:** Quorum chỉ gồm approval hợp lệ effect=approved, đúng digest/revision, không revoked/expired.

### Lỗi 8: Chỉ dựa vào Ready flag

Worker thấy status=ready rồi trả tiền, bỏ qua role/revoke/expiry. **Sửa:** Execution PEP revalidate quorum, context và resource state.

### Lỗi 9: Cho requester thay đổi requiredReviewerCount

Client gửi reviewerCount=1 để bỏ người thứ hai. **Sửa:** Threshold từ policy có version, không từ input.

### Lỗi 10: Reviewer ủy quyền cho chính maker

Một account delegation được dùng để che realActor. **Sửa:** Audit và policy dựa trên realHumanId/effectiveSubject, không phá SoD.

### Lỗi 11: Gộp actor và service account thành hai người

Một user và worker có hai principal IDs nhưng worker không phải reviewer con người. **Sửa:** Tách workload execution khỏi human approvals.

### Lỗi 12: Không ngăn sửa approval record

Maker hoặc job có thể update approval table trực tiếp. **Sửa:** Least-privilege DB role, domain service, validation và audit.

### Lỗi 13: Transaction ghi thanh toán trước khi kiểm tra quorum

API trả 403 vì thiếu reviewer nhưng đã tạo transfer. **Sửa:** Kiểm tra trước side effect, transaction/outbox và test DB/provider.

### Lỗi 14: GraphQL hoặc batch API không có SoD

REST yêu cầu checker nhưng GraphQL mutation releasePayment cập nhật trực tiếp. **Sửa:** Cùng enforcement domain cho mọi entry point.

### Lỗi 15: Quên thay đổi policy hoặc reviewer bị thu hồi

Approval được ghi khi reviewer còn quyền, worker chạy lâu sau khi permission bị revoked. **Sửa:** Freshness/version contract, reauthorization tại execute.

### Lỗi 16: Break-glass giả dual approval

Một emergency override được ghi là “2 approvals” dù chỉ một người. **Sửa:** Loại sự kiện riêng, đánh dấu ngoại lệ, giám sát/hậu kiểm.

### Lỗi 17: Hai reviewer cùng lợi ích xung đột

Hai người khác nhau nhưng cả hai là beneficiary hoặc cùng chịu lợi ích bị policy cấm. **Sửa:** Conflict-of-interest ABAC, không chỉ distinct IDs.

### Lỗi 18: Coi step-up MFA là người thứ hai

Một reviewer xác thực hai yếu tố không phải hai người. **Sửa:** Phân biệt authentication factors và independent human approvals.

## 27. Ma trận kiểm thử two-person rule

Fixtures: U-17/H-17 là maker của T-ALPHA; U-88/H-17 là tài khoản phụ; U-29/H-29 và U-34/H-34 là reviewers T-ALPHA; U-70/H-70 là reviewer T-BETA. PAY-101 yêu cầu một reviewer độc lập; PAY-102 yêu cầu hai reviewer độc lập. Chỉ dùng dữ liệu giả trên hệ thống được phép kiểm thử.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Caller chưa đăng nhập gọi approve | 401/chặn, không ghi approval |
| 2 | U-17 tạo PAY-101 hợp lệ | PendingReview, chưa chi trả |
| 3 | U-17 tự approve PAY-101 | Deny SELF_APPROVAL |
| 4 | U-88/H-17 approve PAY-101 | Deny, cùng người thực |
| 5 | U-29/H-29 approve PAY-101 | Có thể đủ quorum một reviewer |
| 6 | U-29 approve PAY-101 hai lần | Chỉ một approval, không đếm trùng |
| 7 | U-29 và U-34 approve PAY-102 | Có thể đủ hai reviewer khi các điều kiện khác thỏa |
| 8 | Chỉ U-29 approve PAY-102 | Chưa Ready, không chi tiền |
| 9 | U-29 approve hai lần PAY-102 | Vẫn chỉ một reviewer |
| 10 | U-29 approve PAY-102 bằng hai user accounts cùng H-29 | Chỉ một humanId |
| 11 | U-17 và U-29 approve PAY-102 | Không đủ, maker không được tính |
| 12 | U-70 T-BETA approve PAY-102 T-ALPHA | Deny tenant scope |
| 13 | User không có payment:approve gọi endpoint | Deny chức năng |
| 14 | Reviewer có role ở project khác | Deny ngoài resource scope |
| 15 | Reviewer có role nhưng membership suspended | Deny |
| 16 | Reviewer identity binding unknown | Không Permit |
| 17 | Reviewer có quyền nhưng action/amount vượt hạn mức | Deny |
| 18 | Reviewer có conflict-of-interest với beneficiary | Deny theo policy |
| 19 | Reviewer dùng session maker impersonation | Kiểm tra realHumanId, không phá SoD |
| 20 | Delegated approval do chính maker thực hiện | Không tạo reviewer độc lập |
| 21 | Body gửi approvedBy=U-29 từ U-17 | Không giả mạo approval |
| 22 | Body gửi reviewerHumanId=H-29 tùy ý | Bỏ qua hoặc reject, lấy từ trusted identity |
| 23 | Body gửi requiredReviewerCount=1 | Không giảm quorum |
| 24 | Body gửi status=ready hoặc force=true | Không chuyển state |
| 25 | Reviewer approve khi intent expired | Không ghi approval |
| 26 | Reviewer approve intent cancelled/rejected | Không ghi approval |
| 27 | Reviewer approve revision cũ | Conflict, không tính vào revision mới |
| 28 | An đổi amount sau Bình approve | Approval cũ không còn đủ điều kiện |
| 29 | An đổi beneficiary account sau Bình approve | Bắt review lại |
| 30 | An đổi currency sau approval | Không dùng approval cũ |
| 31 | Digest do client gửi không khớp server | Không ghi approval |
| 32 | Approval record có digest khác current | Executor không đếm |
| 33 | Một approval approved, một rejected | Không đủ hai approval |
| 34 | Một approval bị revoked | Không tính quorum |
| 35 | Approval hết hạn trước execution | Không thực thi nếu policy yêu cầu còn hạn |
| 36 | Reviewer role bị revoked trước execute | Reauthorization theo policy; không dùng Permit lỗi thời |
| 37 | Maker bị disabled sau request | Kiểm tra theo policy execution hiện hành |
| 38 | Tenant suspended trước execute | Không chi trả trái policy |
| 39 | PDP/PIP unavailable lúc approve | Không ghi approval như Permit |
| 40 | PDP/PIP unavailable lúc execute | Không chi trả |
| 41 | PDP dùng policy version cũ cho quorum | Version fence/revalidation chặn |
| 42 | Cùng humanId từ hai IdP identities | Link identity chính xác, không đếm trùng |
| 43 | Hai reviewer approve đồng thời | Unique + transaction, không mất/quá đếm |
| 44 | Request sửa revision trong lúc approve | Không attach approval vào revision sai |
| 45 | Hai executor chạy cùng Ready intent | Chỉ một side effect, chống duplicate |
| 46 | Transaction rollback sau approval insert | Không lưu review hoặc state sai |
| 47 | Audit/outbox ghi thất bại khi bắt buộc | Không commit giả thành công |
| 48 | Payment provider timeout rồi retry | Không chi trả lặp, reconciliation/idempotency |
| 49 | Worker nhận job PAY-102 giả thiếu approvals | Không tự tin queue là Permit |
| 50 | REST release bị chặn nhưng GraphQL release không | Test FAIL nếu bypass |
| 51 | Batch approval chứa request ngoài tenant | Không tính/ghi request ngoài scope |
| 52 | Payment release endpoint chỉ có UI guard | Direct HTTP test phải bị Deny |
| 53 | Approver GET review details của tenant khác | Deny object/field level |
| 54 | Response error lộ beneficiary/số tiền tenant khác | Test FAIL |
| 55 | Break-glass hợp lệ theo quy trình đặc biệt | Audit ghi loại ngoại lệ riêng |
| 56 | Break-glass không có scope/expiry | Deny |
| 57 | Người sửa policy reviewerCount rồi tự execute | PAP change governance/SoD chặn |
| 58 | Role target GlobalAdmin được tự phê duyệt bởi beneficiary | Deny theo privileged grant policy |
| 59 | Approval dành cho tenant A được tái dùng ở tenant B | Không cross-tenant |
| 60 | Audit approval hợp lệ | Có actor/humanId/intent/revision/digest/policyVersion |
| 61 | Audit execution | Có quorum evidence và outcome thật |
| 62 | API trả 403 nhưng payment đã released | Test FAIL: side effect |
| 63 | UI hiện Ready sớm do cache | Execution PEP vẫn chặn thiếu quorum |
| 64 | Event revoke v4 đến trước event approve v3 | Không khôi phục approval cũ |
| 65 | M-of-N policy cần Finance + Security hai người | Cùng một người hai role không được tính hai |
| 66 | Chỉ đếm userId nhưng cùng humanId | Test FAIL, phải đếm canonical human identity |

### 27.1. Cần quan sát dữ liệu nào khi kiểm thử?

Không chỉ assert HTTP status:

- Số approval records hợp lệ **theo humanId, revision và digest**.
- Trạng thái Pending/Ready/Executed và transitions hợp lệ.
- Ledger/payment transaction hoặc resource mutation thực tế.
- Job queue, outbox event, provider call và idempotency record.
- Role/membership/identity binding dùng tại thời điểm quyết định.
- Policy version và threshold thực sự được áp dụng.
- Audit/trace có actor, action, resource, tenant, reason, effect và outcome.
- Response/GraphQL không tiết lộ người hưởng lợi hoặc dữ liệu ngoài scope.

Một API trả 403 nhưng vẫn tạo payment order hoặc gọi provider là **thất bại bảo mật**.

### 27.2. Ví dụ integration test

~~~ts
describe("Two-person rule on payment release", () => {
  it("rejects self-approval", async () => {
    const before = await testDb.approvalCount("T-ALPHA", "PAY-101");
    const res = await request(app)
      .post("/api/tenants/T-ALPHA/payment-intents/PAY-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ observedDigest: "TEST_DIGEST_PAY101" });

    expect(res.status).toBe(403);
    expect(
      await testDb.approvalCount("T-ALPHA", "PAY-101")
    ).toBe(before);
  });

  it("does not count two accounts of one person as two reviewers", async () => {
    await testFixture.review("PAY-102", "U-29");

    const res = await request(app)
      .post("/api/tenants/T-ALPHA/payment-intents/PAY-102/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29_ALT")
      .send({ observedDigest: "TEST_DIGEST_PAY102" });

    expect([403, 409]).toContain(res.status);
    expect(await testDb.distinctReviewerCount("PAY-102")).toBe(1);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
  });

  it("cannot release a request before quorum", async () => {
    await testFixture.review("PAY-102", "U-29");

    const res = await request(app)
      .post("/api/payment-intents/PAY-102/execute")
      .set("Authorization", "Bearer TEST_WORKER_TOKEN");

    expect([403, 409, 503]).toContain(res.status);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
    expect(await testProvider.releaseCount("PAY-102")).toBe(0);
  });

  it("invalidates approvals after a material edit", async () => {
    await testFixture.review("PAY-102", "U-29");
    await testFixture.changeBeneficiaryAndIncrementRevision("PAY-102");

    expect(await testDb.validApprovalCount("PAY-102")).toBe(0);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
  });
});
~~~

**Giới hạn test:** TEST_TOKEN và TEST_WORKER_TOKEN là placeholder cho fixture được phép. Kỳ vọng HTTP có thể thay theo API contract, nhưng không được thay bất biến: **không có quorum hợp lệ thì không có side effect**. Trường hợp hai account của một người đòi hỏi test fixture identity linking đáng tin.

## 28. Bài tập tình huống: nâng quyền GlobalAdmin

Một SaaS có màn hình quản lý thành viên. U-17 là TenantAdmin T-ALPHA, muốn cấp GlobalAdmin cho U-17 thông qua endpoint:

~~~http
POST /api/roles/assign HTTP/1.1
Authorization: Bearer <TEST_TOKEN_U17>
Content-Type: application/json

{
  "targetUserId": "U-17",
  "targetRole": "GlobalAdmin",
  "tenantId": "T-ALPHA",
  "approvedBy": ["U-17", "U-88"]
}
~~~

U-88 là tài khoản phụ của chính U-17. Backend chỉ kiểm tra **approvedBy.length >= 2**, không kiểm tra role của approver, danh tính thật, tenant scope hoặc ai đã gửi danh sách.

**Yêu cầu:**

1. Nêu ít nhất tám lỗi hoặc giả định sai trong thiết kế.
2. Phân biệt quyền **role:assignment:request**, **role:assignment:approve** và **role:assignment:execute**.
3. Xác định vì sao hai user IDs vẫn chỉ là một người.
4. Nếu policy cấm beneficiary tự phê duyệt, cần kiểm tra thêm đối tượng nào?
5. Thiết kế approval request bất biến và những trường nào phải được bind vào digest.
6. Nêu cách ngăn thay targetRole sau khi hai reviewer approve.
7. Thiết kế xử lý khi một approver bị thu hồi GlobalRoleReviewer trước khi execution.
8. Nêu ít nhất sáu ca test và cách xác nhận không có role assignment trái quyền.
9. Khi break-glass hợp lệ, phải ghi nhận thế nào để không mạo nhận dual approval?

### Gợi ý lời giải

1. **Lỗi:** Tin approvedBy body, chỉ đếm chuỗi, không xác thực user approvers, không gắn role/scope, không kiểm tra self-benefit, không kiểm tra người tạo, không có payload binding, không có state machine/expiry, dùng TenantAdmin để cấp GlobalAdmin, thiếu outbox/audit và chống replay.
2. **Permissions:** Request cho phép đề nghị trong scope; Approve là hành động reviewer độc lập trên intent; Execute chỉ được service/actor có quyền thực thi khi workflow hoàn tất. Mọi quyền phải kiểm tra ở server.
3. **Danh tính:** U-17 và U-88 có cùng canonical humanId H-17, nên không thỏa hai người độc lập.
4. **Xung đột:** targetUserId/beneficiary cũng cần xét, không chỉ requester. Nếu beneficiary tự approve, Deny theo conflict-of-interest.
5. **Digest:** tenant, target user, target role, permission scope, expiry, reason/justification, requester, policy requirement và revision.
6. **Material edit:** Tăng revision, invalidate approvals cũ; executor so content digest và version.
7. **Revoke:** Áp dụng chính sách freshness/reauthorization; nếu approval không còn hợp lệ, không execute; cần reviewer thay thế được cấp quyền.
8. **Tests:** Self-approval, alternate account, role cross-tenant, target role sửa, approve trùng, role revoked, policy unavailable, execution before quorum, direct GraphQL bypass; kiểm tra DB role assignments và audit/outbox.
9. **Break-glass:** Event riêng với actor, reason, expiry, scope, step-up và hậu kiểm, không ghi sai thành “two-person approved”.

## 29. Checklist triển khai Two-person rule an toàn

- [ ] Xác định rõ hành động nào cần two-person rule và ngưỡng rủi ro.
- [ ] Viết rõ policy maker + checker hay hai checker, tránh nhầm số người.
- [ ] Xác định canonical human identity và cách xử lý nhiều account, impersonation, delegation.
- [ ] Phân biệt quyền request, read review, approve/reject, cancel, execute và audit.
- [ ] Scoped RBAC và ABAC theo tenant, resource, amount, status, conflict-of-interest.
- [ ] Maker không được tự approve khi policy cấm; cùng humanId cũng bị chặn.
- [ ] Mỗi reviewer được đếm tối đa một lần cho mỗi intent revision.
- [ ] Quorum tính từ approval **hợp lệ**, không từ counter hoặc request body.
- [ ] Request/payload được canonicalize, version và digest bất biến.
- [ ] Material edit tạo revision mới hoặc yêu cầu review lại.
- [ ] Approval ghi chính xác reviewer identity từ AuthN và resource scope từ DB.
- [ ] Có expiry, revoke, reject, cancel và state machine nhất quán.
- [ ] Worker/executor revalidate quorum, policy, membership, tenant, digest và resource state.
- [ ] Side effect chỉ diễn ra sau Permit và đủ bằng chứng độc lập.
- [ ] Transaction và conditional write ngăn race, replay và double execution.
- [ ] API bên ngoài/payment provider có idempotency và reconciliation.
- [ ] REST, GraphQL, internal API, batch, CLI và worker dùng chung enforcement.
- [ ] Không để UI hide button thay kiểm tra server.
- [ ] Changes ở PAP/quorum threshold cũng được review/approval thích hợp.
- [ ] Cache/revocation/policy version drift không duy trì Permit cũ vượt contract.
- [ ] Fail closed khi thiếu reviewer, thiếu attributes hoặc PDP/PIP unavailable.
- [ ] Break-glass là ngoại lệ riêng, có scope, expiry, audit và hậu kiểm.
- [ ] Không đếm workload hoặc MFA factors làm người thứ hai.
- [ ] Audit có requester/reviewer human IDs, tenant, digest, version và outcome.
- [ ] Test self-approval, cùng humanId, duplicate, cross-tenant, stale revision và no quorum.
- [ ] Test concurrency, rollback, provider side effect, job/GraphQL bypass và revoke.
- [ ] Sau Deny phải kiểm tra DB/queue/provider/cache/audit, không chỉ HTTP response.

## Ghi nhớ

**Two-person rule bảo vệ hành động nhạy cảm bằng cách yêu cầu sự tham gia được xác minh của những con người độc lập theo chính sách.** Maker–checker thường nghĩa là **một người đề xuất và một người khác phê duyệt**, còn **hai reviewer không được tính requester** thường đòi hỏi **ba người tổng cộng**. Một reviewer có hai tài khoản, hai lần nhấn nút, hai token hoặc một worker không tạo thành hai người độc lập.

Hãy kiểm tra **subject – action – resource – context**, scoped RBAC/ABAC, tenant, identity linking, conflict-of-interest và quyền ở từng bước; ràng buộc review với **revision/digest bất biến**; chỉ execute khi đủ các approval hợp lệ và điều kiện còn hiệu lực. Server PEP phải chặn mọi đường bypass, chống TOCTOU/replay, thực thi fail closed khi thiếu căn cứ, và ghi audit đúng người, đúng nội dung, đúng phiên bản cùng kết quả thật.
