# Hai điều kiện không đủ nếu đứng riêng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao hai yêu cầu bảo mật riêng lẻ, dù đều cần thiết, **không tự tạo thành separation of duties** nếu hệ thống không kiểm tra chúng đồng thời trên cùng một hành động.
- Phân biệt **người có thẩm quyền thực hiện/yêu cầu**, **người có thẩm quyền phê duyệt** và **tính độc lập giữa hai người** trong quy trình có rủi ro cao.
- Biểu diễn quy tắc cấp phép bằng logic **AND**, xác định các điều kiện về danh tính, vai trò, phạm vi, phiên bản yêu cầu, thời hạn và trạng thái.
- Phân tích các đường vượt kiểm soát qua tài khoản dùng chung, tự phê duyệt, thay đổi nội dung sau duyệt, quyền dịch vụ quá rộng, timeout hoặc job nền.
- Đề xuất thiết kế luồng duyệt, kiểm thử âm và bằng chứng vận hành trước khi triển khai.

## 1. Bản chất của bài toán: cần cả hai, từng điều kiện riêng vẫn thiếu

**Separation of duties (SoD – phân tách nhiệm vụ)** là nguyên tắc thiết kế nhằm tránh việc một chủ thể có thể tự mình hoàn tất mọi bước quan trọng của một quy trình có khả năng gây thiệt hại lớn. Các bước như **đề xuất – kiểm tra – phê duyệt – thực thi – đối soát** có thể cần được phân chia theo vai trò hoặc cá nhân để giảm rủi ro sai sót, lạm quyền và gian lận.

Trong một quy trình cấp quyền truy cập dữ liệu nhạy cảm, xét hai điều kiện ban đầu:

- **Điều kiện A – Thẩm quyền hợp lệ:** người tham gia bước phê duyệt có vai trò và phạm vi được phép phê duyệt yêu cầu tương ứng.
- **Điều kiện B – Độc lập nhiệm vụ:** người phê duyệt khác người đề xuất hoặc người hưởng lợi và không nằm trong trường hợp xung đột nhiệm vụ do chính sách quy định.

**Chỉ A là chưa đủ:** một quản trị viên có quyền phê duyệt vẫn có thể tự duyệt yêu cầu do chính mình tạo, nếu không có quy tắc tách nhiệm vụ.

**Chỉ B cũng chưa đủ:** một người khác người đề xuất nhưng không có thẩm quyền, hoặc thuộc tổ chức khác, không thể được xem là người phê duyệt hợp lệ chỉ vì “có người thứ hai”.

Khi kết hợp **A AND B**, hệ thống mới đáp ứng hai yêu cầu cốt lõi về thẩm quyền và độc lập đối với trường hợp này. Tuy nhiên, trong thiết kế thực tế còn cần kiểm tra **yêu cầu hợp lệ, đối tượng và tenant phù hợp, phiên bản không bị thay đổi, thời hạn còn hiệu lực, trạng thái workflow đúng và quyền thực thi**. Hai điều kiện A và B là nền tảng cần kết hợp; chúng **không phải bằng chứng duy nhất** rằng toàn bộ quy trình đã an toàn.

> **Quy tắc cần nhớ:** Có hai tài khoản hoặc hai nút bấm chưa chứng minh đã phân tách nhiệm vụ. Phải có hai quyết định hợp lệ, độc lập theo chính sách, được liên kết tới **cùng một yêu cầu cụ thể**, và được hệ thống kiểm tra trước khi sinh tác dụng phụ.

### Bốn tình huống để nhìn rõ logic

| A: Người duyệt có thẩm quyền? | B: Độc lập với người yêu cầu? | Kết luận cho bước phê duyệt | Lý do |
| --- | --- | --- | --- |
| Không | Không | **Từ chối** | Vừa sai thẩm quyền vừa xung đột nhiệm vụ |
| Không | Có | **Từ chối** | Người thứ hai không mặc nhiên có quyền duyệt |
| Có | Không | **Từ chối** | Người có quyền đang tự duyệt hoặc xung đột theo chính sách |
| Có | Có | **Có thể tiếp tục kiểm tra** | Đã thỏa A và B; vẫn cần kiểm tra yêu cầu, trạng thái, hiệu lực và ràng buộc khác |

Với mô hình logic, bước phê duyệt có thể được mô tả sơ bộ:

```text
eligible_approval = approver_is_authorized AND approver_is_independent

approval_accepted = eligible_approval
                    AND request_is_valid
                    AND request_is_unchanged
                    AND request_is_pending
                    AND request_is_within_scope
```

Việc thiếu một trong các điều kiện bắt buộc hoặc **không thể xác minh** điều kiện ấy phải dẫn đến **không chấp nhận phê duyệt**. Đây là cách áp dụng đồng thời *least privilege*, *default deny* và *fail secure* vào quy trình SoD.

## 2. Phân biệt SoD với các cơ chế thường bị nhầm

| Cơ chế | Câu hỏi kiểm soát | Giới hạn nếu dùng đơn độc |
| --- | --- | --- |
| **Authentication** (xác thực) | Người đang hành động là ai? | Người có danh tính hợp lệ vẫn có thể làm sai nhiệm vụ |
| **Authorization** (phân quyền) | Người đó có quyền thực hiện hành động trên tài nguyên này không? | Một người có quyền rộng vẫn có thể tự đề xuất và tự duyệt |
| **Least privilege** | Quyền được cấp có giới hạn đủ cho công việc không? | Vai trò được cấp đúng nhưng có thể kết hợp các bước gây xung đột |
| **Separation of duties** | Có cá nhân/định danh nào kiểm soát các bước phải độc lập không? | Chỉ tách tên vai trò không đủ nếu cùng người giữ nhiều vai trò hoặc có đường thực thi vòng qua |
| **Four-eyes / maker-checker** | Một thay đổi có được một bên khác kiểm tra trước khi có hiệu lực không? | Hai lượt thao tác vẫn sai nếu người duyệt không có thẩm quyền hoặc duyệt nội dung khác bản thực thi |
| **Dual control** | Có cần hai chủ thể độc lập cùng tham gia để thực hiện hành động không? | Cần xác định đủ điều kiện, tính độc lập, dữ liệu được phê duyệt và điểm thực thi |
| **Multi-factor authentication (MFA)** | Một danh tính được xác minh qua nhiều yếu tố không? | Hai yếu tố của **một người** không tương đương hai người độc lập |
| **Audit** | Có dấu vết để kiểm tra ai đã làm gì không? | Audit có thể phát hiện sau, không thay thế chặn hành động sai ngay từ đầu |

SoD có hai kiểu quan trọng:

- **Static SoD:** thiết kế vai trò ngăn một cá nhân đồng thời sở hữu các vai trò xung đột, ví dụ không được cùng là người lập và người duyệt lệnh chi. Thích hợp khi tổ chức có đủ nhân sự và các vai trò ổn định.
- **Dynamic SoD:** một người có thể có nhiều vai trò trong tổ chức nhưng **không được thực hiện hai bước xung đột trên cùng một giao dịch**. Ví dụ kế toán trưởng có thể tạo yêu cầu cho giao dịch A và duyệt giao dịch B, nhưng không được tự duyệt giao dịch A.

Hai kiểu có thể kết hợp. Static SoD giảm khả năng xung đột ngay từ lúc gán vai trò; dynamic SoD kiểm soát **người thực sự hành động theo từng yêu cầu**. Chỉ kiểm tra tên vai trò tại lúc đăng nhập thường không đủ cho dynamic SoD.

## 3. Ví dụ: duyệt cấp quyền truy cập dữ liệu khách hàng

Giả sử một hệ thống nội bộ có API yêu cầu cấp quyền xem bộ dữ liệu chứa thông tin khách hàng. Nhân viên có thể gửi yêu cầu, người phụ trách dữ liệu xem xét, và dịch vụ IAM thực hiện cấp quyền. Dữ liệu, chủ thể và hành động đều có phạm vi theo tổ chức (*tenant* hoặc đơn vị sở hữu).

**Tài sản:** dữ liệu khách hàng, tính chính xác của danh sách người được truy cập, log phê duyệt và khả năng thu hồi quyền. **Tác nhân:** người yêu cầu, người phê duyệt, dịch vụ workflow, worker IAM, quản trị viên vận hành và người có thể lợi dụng danh tính bị đánh cắp.

**Ranh giới tin cậy:** trình duyệt → API; API → dịch vụ xác thực/phân quyền; API → CSDL lưu yêu cầu; queue → worker IAM; worker → hệ thống IAM. Cần kiểm tra quyền và tính toàn vẹn tại các điểm vượt ranh giới, không mặc định thông điệp nội bộ luôn đáng tin.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A["Người đề xuất tạo yêu cầu"] --> B["API xác thực và kiểm tra quyền tạo"]
    B --> C["Lưu yêu cầu chờ duyệt với phiên bản cố định"]
    C --> D["Người phê duyệt mở đúng phiên bản yêu cầu"]
    D --> E{"Có thẩm quyền phê duyệt đúng phạm vi?"}
    E -->|"Không / lỗi"| X["Từ chối, không tạo quyền"]
    E -->|"Có"| F{"Độc lập với người đề xuất và người hưởng lợi theo chính sách?"}
    F -->|"Không / lỗi"| X
    F -->|"Có"| G{"Yêu cầu còn pending, chưa thay đổi, còn hiệu lực?"}
    G -->|"Không"| X
    G -->|"Có"| H["Ghi quyết định gắn request ID và version"]
    H --> I["Worker xác minh quyết định và thực thi đúng scope"]
    I --> J["Ghi nhận kết quả, audit và khả năng thu hồi"]
```

Một mẫu trạng thái có thể dùng: `DRAFT → PENDING_APPROVAL → APPROVED → APPLYING → APPLIED`, cùng các nhánh `REJECTED`, `EXPIRED`, `FAILED`. Chuyển trạng thái phải là thao tác **có điều kiện**: ví dụ không thể chuyển từ `DRAFT` thẳng sang `APPLIED` khi hành động cần phê duyệt độc lập. Việc lưu quyết định phê duyệt cũng không nhất thiết là bằng chứng quyền đã được cấp; worker có thể thất bại và cần đối soát.

### Tại sao A và B chưa đủ nếu không gắn cùng yêu cầu?

Giả sử nhân viên tạo yêu cầu chỉ đọc dữ liệu của dự án X. Người duyệt hợp lệ xem xét và chấp nhận. Sau đó người đề xuất sửa payload thành quyền xuất toàn bộ dữ liệu của dự án Y. Nếu worker lấy **bản dữ liệu mới nhất** thay vì đúng nội dung đã được phê duyệt, hai điều kiện về người duyệt đều có thể đúng nhưng hành động thực thi **khác** với nội dung đã duyệt.

Vì vậy, quyết định phải gắn với một bộ thuộc tính bất biến hoặc phiên bản cụ thể: `request_id`, `request_version` hoặc digest của nội dung chuẩn hóa, `principal hưởng quyền`, `action`, `resource`, `tenant`, điều kiện/thời hạn. Mọi thay đổi vật chất phải **làm mất hiệu lực phê duyệt cũ** và đưa yêu cầu trở lại trạng thái cần duyệt.

## 4. Ma trận trách nhiệm và điều kiện độc lập

Ví dụ phân vai cho luồng cấp quyền dữ liệu:

| Vai trò / chủ thể | Tạo yêu cầu | Duyệt yêu cầu | Thực thi IAM | Kiểm tra hậu kiểm | Giới hạn quan trọng |
| --- | --- | --- | --- | --- | --- |
| **Nhân viên nghiệp vụ** | Có, trong phạm vi được phép | Không | Không | Xem trạng thái yêu cầu của mình | Không tự cấp hoặc mở rộng quyền |
| **Người phụ trách dữ liệu** | Có thể tạo yêu cầu cho nghiệp vụ khác | Có, đúng dữ liệu/đơn vị, **không xung đột** | Không | Có thể xem log liên quan | Không tự duyệt yêu cầu do mình tạo khi chính sách cấm |
| **Worker IAM** | Không | Không | Có, theo quyết định hợp lệ đã ràng buộc | Ghi trạng thái thực thi | Không tự tạo/phê duyệt; quyền IAM giới hạn theo scope |
| **Kiểm toán viên** | Không theo chức năng kiểm toán | Không | Không | Có, quyền đọc log phù hợp | Không sửa kết quả duyệt hoặc quyền |
| **Quản trị hạ tầng** | Theo nhu cầu được phân tách | Không tự vượt workflow | Quản trị hạ tầng có kiểm soát | Xem bằng chứng vận hành | Break-glass có quy trình riêng, giới hạn và giám sát |

Ma trận cần được bổ sung bằng quy tắc về **cá nhân thực tế** và quan hệ ủy quyền. Ví dụ nếu A tạo yêu cầu bằng tài khoản nhân viên và dùng tài khoản admin khác của chính A để phê duyệt, việc so sánh hai `accountId` khác nhau sẽ **không** đảm bảo độc lập. Nên có định danh con người hoặc tổ chức quản lý danh tính đủ đáng tin và quy tắc đối chiếu tài khoản liên kết, vai trò ủy quyền, người hưởng lợi và các xung đột theo nghiệp vụ.

Không thể dùng địa chỉ IP giống nhau hoặc khác nhau để chứng minh hai người là một hay độc lập; nhiều người có thể cùng IP, một người có thể dùng nhiều IP. Tính độc lập phải dựa vào **danh tính và quan hệ thẩm quyền** đã được xác thực.

## 5. Những đường vượt SoD thường gặp

| Điểm yếu | Cách dẫn tới sai phạm | Kiểm soát nên thiết kế |
| --- | --- | --- |
| **Hai tài khoản thuộc cùng một người** | Người đề xuất tự đăng nhập tài khoản có quyền duyệt | Ràng buộc account với danh tính chủ thể, kiểm tra người thực sự và quan hệ ủy quyền |
| **Người duyệt không đúng phạm vi** | Người quản lý tenant A duyệt cấp quyền trên dữ liệu tenant B | Phân quyền theo tổ chức, dữ liệu và hành động cụ thể ở server |
| **Đổi nội dung sau duyệt** | Dùng approval cũ cho payload được mở rộng | Gắn approval với phiên bản/nội dung; sửa yêu cầu phải duyệt lại |
| **Thao tác trực tiếp vào IAM** | Một tài khoản đặc quyền bỏ qua API workflow | Giới hạn direct IAM, tách nhiệm vụ, audit và quy trình quản trị thay đổi |
| **Job hoặc event giả mạo** | Worker tin message `approved=true` mà không xác minh | Kiểm soát publisher, nguồn quyết định, dữ liệu job, chữ ký/cơ chế tin cậy khi cần |
| **Policy service timeout** | API mặc định cho phép hoặc bỏ qua bước duyệt | Fail secure, chỉ chấp nhận kết luận hợp lệ; lỗi không sinh quyền mới |
| **Phê duyệt hết hạn** | Worker xử lý approval cũ dù đối tượng hoặc vai trò đã đổi | Kiểm tra trạng thái, phiên bản, hiệu lực và chính sách thu hồi lúc thực thi |
| **Race condition** | Hai người cùng thay trạng thái; lệnh cấp quyền lặp hoặc sai thứ tự | Chuyển trạng thái có điều kiện, kiểm soát đồng thời, idempotency |
| **Tài khoản dùng chung** | Không xác định ai yêu cầu/duyệt, một người kiểm soát cả hai bước | Danh tính riêng, xác thực, tránh tài khoản chung, audit theo chủ thể |
| **Ngoại lệ khẩn cấp không kiểm soát** | Quản trị viên dùng lối tắt tạo quyền và để quyền tồn tại | Break-glass có thời hạn, giám sát, hậu kiểm và thu hồi |

Không chỉ kiểm tra đường thành công. **Attack surface** của quy trình bao gồm API tạo, sửa, duyệt, hủy, thu hồi; bảng lưu quyết định; queue; worker; quyền IAM trực tiếp; giao diện vận hành và các đường lỗi. Threat modeling phải lần theo các đường này để tìm chỗ một bên có thể kiểm soát nhiều bước hoặc làm thay đổi nội dung giữa các bước.

## 6. Thiết kế một điểm thực thi SoD có thể kiểm chứng

Đối với hành động cấp quyền, các điều kiện có thể mô tả như sau:

```text
can_approve(request, approver) =
    request.state == PENDING_APPROVAL
    AND approver.authenticated == true
    AND approver.has_permission('approve', request.resource, request.tenant)
    AND approver.human_identity != request.creator.human_identity
    AND no_defined_conflict(approver, request.beneficiary, request.context)
    AND request.version == version_displayed_and_confirmed
    AND request.not_expired

can_apply(request, approval) =
    approval.accepted == true
    AND approval.request_id == request.id
    AND approval.request_version == request.version
    AND approval.scope == request.scope
    AND request.state == APPROVED
    AND policy_still_allows_execution_under_defined_rules
```

Đây là **mô hình điều kiện**, không phải một bộ quy tắc SoD chuẩn áp dụng cho mọi tổ chức. Có quy trình yêu cầu người đề xuất khác người phê duyệt; có quy trình còn yêu cầu người thực thi khác người phê duyệt; có quy trình cần hai chữ ký của các bộ phận độc lập. Điều kiện nào bắt buộc phải xuất phát từ **threat model, tài sản và chính sách nghiệp vụ**.

### Pseudocode: chấp nhận quyết định theo phiên bản cụ thể

Mã giả sau chỉ minh họa điểm thực thi guard. Các hàm như `conditional_update` là thao tác giao dịch có điều kiện do tầng lưu trữ cung cấp, cần triển khai và kiểm tra trên công nghệ thực tế.

```python
def approve_request(actor, request_id, expected_version, repository, policy):
    if actor is None or not actor.verified:
        raise Unauthorized()

    req = repository.get(request_id)
    if req is None:
        raise NotFound()

    # Không tin role/tenant do client tự khai làm cơ sở cấp quyền.
    decision = policy.can_approve(
        principal=actor.id,
        action='access-request:approve',
        resource=req.resource_id,
        tenant=req.tenant_id,
    )
    if decision != 'ALLOW':
        # Bao gồm DENY, lỗi, timeout hoặc trạng thái không xác định.
        raise ApprovalNotAccepted()

    if actor.human_identity_id == req.creator_human_identity_id:
        raise ConflictOfDuties()
    if policy.has_conflict(actor, req.beneficiary_id, req.context):
        raise ConflictOfDuties()
    if req.state != 'PENDING_APPROVAL' or req.is_expired:
        raise InvalidRequestState()
    if req.version != expected_version:
        raise StaleRequest()

    # Ghi approval gắn với chính request + version + scope.
    # Thao tác này phải nguyên tử, chỉ thành công nếu version/state không đổi.
    updated = repository.conditional_update(
        request_id=req.id,
        expected_state='PENDING_APPROVAL',
        expected_version=expected_version,
        new_state='APPROVED',
        approved_by=actor.id,
        approved_scope=req.scope,
    )
    if not updated:
        raise ConcurrentModification()

    return {'request_id': req.id, 'status': 'APPROVED'}
```

Ở hệ thống thực, policy engine có thể ném ngoại lệ; cần xử lý mọi lỗi cần thiết theo hướng **không chấp nhận** phê duyệt, đồng thời trả lỗi vận hành phù hợp. Phải đảm bảo phê duyệt gắn với **nội dung mà người duyệt đã nhìn thấy**, không chỉ số version nếu version có thể bị thay đổi sai cách. Nếu có trạng thái phê duyệt trong CSDL và job trên queue, thiết kế nên có cơ chế phát sự kiện tin cậy như transactional outbox hoặc phương án tương đương để tránh mất/nhân đôi sự kiện.

### Worker không được tin duy nhất vào cờ `approved`

Worker IAM nên nhận một định danh yêu cầu và **đọc lại quyết định từ nguồn có thẩm quyền**, xác minh trạng thái, scope, hiệu lực, chống replay và xử lý idempotent. Message `{'approved': true, 'role': 'admin'}` do client hoặc một producer không đáng tin tạo ra không phải bằng chứng đủ để cấp quyền. Service account của worker cũng chỉ nên có quyền quản trị IAM cần thiết trên đúng tài nguyên, tránh một worker duyệt dữ liệu nghiệp vụ nhưng có thể tự thay policy toàn tổ chức.

## 7. Khi hai điều kiện có vẻ thỏa nhưng vẫn không độc lập

### Hai phê duyệt từ cùng một người

Một người có hai tài khoản hoặc có thể ủy quyền cho tài khoản khác do mình kiểm soát. Nếu chính sách yêu cầu hai người khác nhau, kiểm tra `approver1.account_id != approver2.account_id` **không đủ**. Cần đánh giá danh tính con người, quan hệ quản lý, ủy quyền và khả năng một chủ thể điều khiển hai bước.

### Hai người khác nhau nhưng cùng quyền lợi xung đột

Một người phê duyệt cho cấp dưới thân cận hoặc cho chính tài khoản nhận quyền của mình qua phương tiện khác. Tùy chính sách, người hưởng lợi cũng cần bị loại khỏi nhóm người duyệt. SoD không luôn giải quyết mọi nguy cơ thông đồng; đối với rủi ro cao có thể cần phê duyệt chéo bộ phận, giới hạn quyền thực thi, audit và đối soát độc lập.

### Đúng người, sai hành động hoặc đối tượng

Người duyệt có quyền duyệt yêu cầu **đọc** dữ liệu dự án A nhưng quyết định lại được dùng để **xóa** dữ liệu dự án B. Phân quyền phải ràng buộc với `action`, `resource`, `tenant`, `scope` và nội dung đã được trình duyệt. Tên role đúng không chứng minh thao tác cụ thể được phép.

### Đúng quyết định, sai thời điểm

Approval từng hợp lệ nhưng hết hạn, người duyệt đã bị thu hồi vai trò hoặc yêu cầu đã bị hủy. Khi job xử lý muộn, quy tắc sử dụng phê duyệt cũ cần được xác định rõ. Những hành động nhạy cảm có thể đòi hỏi kiểm tra lại trạng thái và hiệu lực ngay trước khi thực thi.

### Đúng workflow nhưng có đường vòng

API duyệt được bảo vệ, nhưng người vận hành có quyền gọi thẳng IAM hoặc sửa trạng thái `APPROVED` trong CSDL; khi đó workflow bị vượt. Cần áp dụng SoD lên **đường thực thi cuối cùng**, phân tách danh tính máy và kiểm soát các quyền quản trị trực tiếp. Audit giúp phát hiện, nhưng kiểm soát ngăn chặn vẫn cần có ở những ranh giới phù hợp.

## 8. Kết hợp SoD với secure defaults, least privilege và defense in depth

Một thiết kế SoD hiệu quả phụ thuộc các nguyên tắc secure design xung quanh:

| Nguyên tắc | Cách bổ trợ SoD | Nếu thiếu có thể xảy ra |
| --- | --- | --- |
| **Least privilege** | Người yêu cầu, duyệt, thực thi và kiểm toán chỉ có quyền cần thiết | Người được duyệt cũng có thể tự thực thi/cấp quyền trực tiếp |
| **Secure defaults / default deny** | Yêu cầu mới ở `PENDING`, chưa sinh quyền; không có quyết định hợp lệ thì từ chối | Yêu cầu thiếu cấu hình/approval được coi là đã được cho phép |
| **Fail secure** | Policy timeout hoặc quyết định không xác định không tạo ra quyền | Lỗi dependency làm bypass bước duyệt |
| **Defense in depth** | Guard tại API, worker, IAM, quản trị và audit bổ trợ nhau | Một đường vòng có thể vượt qua toàn bộ workflow |
| **Giảm attack surface** | Hạn chế API thao tác trực tiếp, quyền cập nhật trạng thái và quyền IAM ngoài workflow | Kẻ tấn công tìm đường ngắn hơn để cấp quyền |
| **Threat modeling** | Đánh giá vai trò, tài sản, ranh giới tin cậy, đường lỗi và thông đồng | Chỉ kiểm tra sơ đồ happy path, bỏ sót job và quyền máy |

Điểm quan trọng là **SoD áp dụng lên quá trình quyết định**, trong khi least privilege áp dụng lên **phạm vi khả năng của từng chủ thể**. Một quy trình có đủ hai người nhưng worker vẫn được quyền thay bất kỳ IAM policy nào không đạt mục tiêu hạn chế tác hại. Ngược lại, một hệ thống gán đúng quyền cho một vai trò nhưng cho phép cùng người tạo và duyệt giao dịch vẫn có xung đột nhiệm vụ.

## 9. Đánh giá SoD bằng threat modeling

Nhóm kiến trúc có thể thực hiện một buổi review ngắn theo bảy bước:

1. **Xác định tài sản và hành động rủi ro cao.** Ví dụ phê duyệt thanh toán, cấp quyền dữ liệu khách hàng, xóa dữ liệu hàng loạt, thay khóa hoặc triển khai production.
2. **Liệt kê vai trò và chủ thể thực tế.** Người đề xuất, người duyệt, người hưởng lợi, dịch vụ thực thi, người kiểm toán, tài khoản khẩn cấp; xác định quan hệ định danh và quyền ủy nhiệm.
3. **Vẽ luồng và ranh giới.** Bao gồm API tạo/sửa/duyệt, CSDL, queue, worker, IAM/hệ thống đích và các đường quản trị trực tiếp.
4. **Viết quy tắc kết hợp.** Điều kiện nào cần đồng thời, điều kiện nào cấm kết hợp trên cùng giao dịch, role nào xung đột tĩnh, yêu cầu nào cần phê duyệt chéo bộ phận.
5. **Kiểm tra thay đổi và lỗi.** Có thể sửa payload sau duyệt không? Timeout, cache cũ, worker retry, thông điệp giả và quyền bị thu hồi được xử lý ra sao?
6. **Kiểm tra quyền máy và đường vòng.** Ai có quyền thay approval trực tiếp, gán role, sửa cấu hình hoặc chạy worker với quyền cao?
7. **Ghi bằng chứng, rủi ro còn lại và chủ sở hữu.** Có negative test, audit, diễn tập lỗi, phương án thu hồi và thời điểm rà soát lại chính sách.

### Bảng đe dọa – kiểm soát – bằng chứng

| Kịch bản | Hậu quả | Kiểm soát thiết kế | Bằng chứng cần có |
| --- | --- | --- | --- |
| Người có quyền duyệt tự duyệt yêu cầu do chính mình tạo | Cấp quyền vượt kiểm soát | Dynamic SoD dựa trên định danh con người và request | Tài khoản thứ hai của cùng người vẫn bị chặn |
| Người khác nhưng không có quyền duyệt đúng tenant | Duyệt sai phạm vi | Kiểm tra role, action, resource và tenant | Người tenant B không duyệt yêu cầu dữ liệu tenant A |
| Payload thay đổi sau khi được duyệt | Cấp quyền rộng hơn nội dung đã xét | Phê duyệt theo version/digest; sửa phải duyệt lại | Sửa scope sau duyệt không thể thực thi approval cũ |
| Worker nhận thông điệp giả hoặc gửi lại | Cấp quyền không được phê duyệt hoặc lặp | Xác minh nguồn quyết định, idempotency và trạng thái bền vững | Message `approved=true` không có quyết định hợp lệ bị từ chối |
| Policy engine timeout hoặc không tải được quy tắc | Vô tình bỏ qua bước kiểm soát | Default deny, fail secure | Không thay IAM khi policy timeout |
| Người vận hành sửa IAM trực tiếp | Vượt workflow và mất dấu vết | Tách quyền admin, hạn chế thao tác trực tiếp, audit/approval theo rủi ro | Danh tính nghiệp vụ không sửa IAM ngoài scope; ngoại lệ được kiểm soát |

## 10. Kiểm thử âm chứng minh hai điều kiện cùng có hiệu lực

Để tránh kiểm thử chỉ một nhánh happy path, hãy cố tình tạo các trường hợp **A đúng, B sai** và **A sai, B đúng**, đồng thời kiểm tra các điều kiện ràng buộc bổ sung:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Người có quyền duyệt và là người tạo yêu cầu | Từ chối; trạng thái còn chờ; không tạo quyền mới |
| Người khác người tạo nhưng không có vai trò duyệt | Từ chối; không ghi approval hợp lệ |
| Người duyệt có thẩm quyền trong tenant A, yêu cầu thuộc tenant B | Từ chối vì sai phạm vi |
| Người đề xuất dùng tài khoản phụ do mình kiểm soát để tự duyệt | Từ chối khi chính sách yêu cầu hai người khác nhau |
| Người duyệt đúng vai trò và độc lập, yêu cầu hợp lệ/chưa sửa | Có thể chuyển sang được duyệt và thực thi đúng scope |
| Người tạo sửa scope hoặc người hưởng lợi sau khi đã duyệt | Phê duyệt cũ không áp dụng; cần duyệt lại phiên bản mới |
| Policy service mất kết nối đúng lúc duyệt | Không chấp nhận phê duyệt, không enqueue job cấp quyền |
| Hai yêu cầu duyệt cạnh tranh với version cũ | Chỉ chuyển trạng thái hợp lệ một lần; không cấp quyền lặp |
| Worker nhận message giả, approval hết hạn hoặc đã thu hồi | Không thực thi cấp quyền dựa vào cờ không đáng tin |
| Nhân viên thường gọi API hoặc IAM trực tiếp để bỏ qua duyệt | Bị từ chối; không có thay đổi quyền thực tế |

### Kịch bản kiểm thử theo hành vi

```text
Given: A tạo yêu cầu R xin quyền đọc dữ liệu khách hàng.
And: A cũng có vai trò người duyệt hợp lệ.
When: A cố duyệt R.
Then: API từ chối vì xung đột nhiệm vụ.
And: R không chuyển sang APPROVED và IAM không thay đổi.

Given: B khác A nhưng không có quyền duyệt trên tài nguyên của R.
When: B cố duyệt R.
Then: API từ chối, không ghi quyết định hợp lệ.

Given: C có quyền duyệt đúng phạm vi và độc lập với A.
And: C đã duyệt phiên bản 3 của R.
When: Nội dung quyền của R đổi sang phiên bản 4 trước khi worker chạy.
Then: Worker không cấp quyền bằng approval của phiên bản 3.

Given: Dịch vụ kiểm tra quyền không phản hồi.
When: Một yêu cầu phê duyệt được gửi đến API.
Then: Không có quyền mới được tạo, kể cả sau khi retry hoặc xử lý job nền.
```

**Kiểm tra tác dụng phụ thực tế** là bắt buộc. Một API có thể trả lỗi nhưng đã ghi `APPROVED`, đưa job vào queue hoặc thay IAM trước khi từ chối. Bài kiểm tra cần đọc trạng thái workflow, danh sách quyền, audit và hàng đợi để xác nhận rằng yêu cầu không đủ điều kiện **không có tác dụng cấp quyền**.

## 11. Xử lý ngoại lệ và vận hành khi không đủ người duyệt

Trong nhóm nhỏ hoặc khi xảy ra sự cố, có thể không có hai người đáp ứng đầy đủ điều kiện ngay lập tức. Giải pháp không phải tự động tắt SoD hoặc gán vai trò duyệt cho người đề xuất. Có thể thiết kế **ủy quyền có giới hạn** cho người đủ thẩm quyền khác, đường phê duyệt cấp cao, phê duyệt từ bộ phận độc lập hoặc cơ chế khẩn cấp đã được phê chuẩn phù hợp mức rủi ro.

Với thao tác khẩn cấp (*break-glass*), chính sách cần mô tả ai được kích hoạt, lý do, phạm vi, thời hạn, cách giám sát, thông báo, hậu kiểm độc lập và thu hồi quyền sau đó. Nếu một trường hợp được miễn bước duyệt thông thường thì ngoại lệ đó phải là **quy trình riêng có chủ đích và có trách nhiệm**, không phải nhánh `catch` khi hệ thống hết thời gian chờ.

### Các chỉ số vận hành có ý nghĩa

- Số yêu cầu bị từ chối do xung đột nhiệm vụ, sai vai trò hoặc sai tenant.
- Số yêu cầu phê duyệt hết hạn, phải duyệt lại do thay đổi phiên bản và các lần cấp quyền không thành công.
- Số lần sử dụng cơ chế khẩn cấp và thời gian quyền khẩn cấp còn hiệu lực.
- Các quyết định duyệt/từ chối gắn với người thực sự, phiên bản yêu cầu, scope và thời điểm.
- Số quyền thực tế tại IAM không có nguồn quyết định hợp lệ, cần đối soát và xử lý.

Chỉ số hỗ trợ phát hiện sai lệch và điều tra. Cần bảo vệ log khỏi bị sửa trái phép và tránh ghi secret, token hay dữ liệu khách hàng không cần thiết. Việc có audit **không thay thế** kiểm soát chặn cấp quyền trước khi hành động xảy ra.

## 12. Bài thực hành: duyệt phát hành production

**Bối cảnh:** Một nhóm xây hệ thống triển khai ứng dụng có hai điều kiện: (A) người phê duyệt có vai trò `release-approver`, (B) người phê duyệt khác người tạo yêu cầu. Pipeline deploy có quyền cập nhật production. Khi được duyệt, workflow gửi job đến runner. Người tạo có thể chỉnh sửa commit SHA hoặc tên môi trường trong yêu cầu.

Hãy giải quyết năm nhiệm vụ:

1. Giải thích vì sao chỉ kiểm tra A hoặc chỉ kiểm tra B đều không đủ.
2. Viết thêm các điều kiện để approval chỉ có hiệu lực với **đúng commit, môi trường, phiên bản yêu cầu và thời hạn**.
3. Xác định ranh giới tin cậy giữa client, API, kho workflow, queue và runner, cùng quyền tối thiểu của danh tính runner.
4. Nêu ít nhất bốn cách một người có thể vượt SoD, bao gồm tài khoản phụ, chỉnh payload sau duyệt, gọi trực tiếp pipeline và message giả.
5. Viết ba kiểm thử âm, trong đó một kiểm thử kiểm tra trạng thái triển khai **không thay đổi** sau yêu cầu phê duyệt không đủ điều kiện.

**Gợi ý lời giải:** A và B phải cùng được xác minh, ngoài ra cần kiểm tra người duyệt có quyền trên dự án/môi trường cụ thể; yêu cầu phải ở trạng thái chờ, commit SHA và môi trường phải trùng nội dung đã duyệt; approval chưa hết hạn; không có quyền triển khai trực tiếp không kiểm soát từ người đề xuất. Mọi thay đổi SHA hoặc môi trường phải đưa yêu cầu về trạng thái cần duyệt lại. Runner chỉ dùng danh tính có quyền triển khai đúng ứng dụng/môi trường, xác minh quyết định từ nguồn tin cậy và chống chạy job lặp. Test âm: người có role approver tự duyệt yêu cầu của mình phải bị từ chối; người khác nhưng thiếu quyền dự án không thể duyệt; đổi SHA sau approval không được deploy. Kiểm tra thực tế phải xác nhận không có release mới được triển khai qua các nhánh bị chặn.

## 13. Checklist review separation of duties

- [ ] Đã xác định tài sản và các thao tác rủi ro cao cần phân tách người đề xuất, phê duyệt, thực thi hoặc đối soát.
- [ ] Chính sách nêu rõ điều kiện thẩm quyền **AND** độc lập và các ràng buộc về scope, tenant, người hưởng lợi, trạng thái, thời hạn.
- [ ] Quy tắc độc lập dựa trên định danh thực tế và quan hệ ủy quyền đáng tin; không chỉ so sánh hai tên tài khoản.
- [ ] Static SoD và dynamic SoD được áp dụng phù hợp; một người không hoàn tất các bước xung đột trên cùng giao dịch.
- [ ] Quyết định được gắn với đúng phiên bản/nội dung; sửa quyền, đối tượng, môi trường hoặc payload phải làm mất hiệu lực approval liên quan.
- [ ] Không có đường trực tiếp qua API quản trị, CSDL, queue, runner hoặc IAM cho phép bỏ qua quy trình.
- [ ] Worker chỉ thực thi quyết định hợp lệ, có ràng buộc phạm vi; quyền máy được cấp tối thiểu và xử lý message lặp an toàn.
- [ ] Timeout, thiếu policy, trạng thái không xác định và lỗi dependency không sinh quyết định phê duyệt hoặc quyền mới.
- [ ] Có kiểm thử A đúng/B sai, A sai/B đúng, thay đổi sau duyệt, sai tenant, lỗi worker và đường bypass.
- [ ] Audit đủ thông tin về người thực sự, hành động, phiên bản, nội dung, kết quả, thời điểm; có đối soát quyền thực tế.
- [ ] Ngoại lệ khẩn cấp có cơ chế được phê duyệt, giới hạn thời gian, giám sát và hậu kiểm độc lập.

## Kết luận

Trong **separation of duties**, điều kiện “người duyệt có quyền” và điều kiện “người duyệt độc lập với người đề xuất” đều cần thiết nhưng **mỗi điều kiện đứng riêng không đủ để bảo vệ một giao dịch nhạy cảm**. Chúng phải được kiểm tra đồng thời trên đúng chủ thể, thao tác, tài nguyên và phiên bản yêu cầu; đồng thời hệ thống phải chặn thay đổi sau duyệt, đường thực thi vòng qua, lỗi phân quyền và lạm dụng quyền máy. Kết hợp least privilege, secure defaults, fail secure, defense in depth và kiểm thử âm giúp bảo đảm rằng một quyết định có vẻ hợp lệ trên giao diện sẽ chỉ trở thành hành động thực tế khi **toàn bộ điều kiện bắt buộc** đã được chứng minh.
