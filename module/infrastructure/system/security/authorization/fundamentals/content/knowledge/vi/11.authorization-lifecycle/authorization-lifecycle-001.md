# Thiết kế yêu cầu trong vòng đời Authorization

## 1. Vì sao phải thiết kế yêu cầu phân quyền trước khi viết code?

Trong **authorization lifecycle** (vòng đời phân quyền), **thiết kế yêu cầu** là giai đoạn chuyển nhu cầu nghiệp vụ và rủi ro bảo mật thành những quy tắc **ai được làm gì, trên đối tượng nào, khi nào và dưới điều kiện nào**. Đầu ra của giai đoạn này phải đủ rõ để nhóm phát triển triển khai, nhóm kiểm thử chứng minh hành vi và người chịu trách nhiệm nghiệp vụ phê duyệt.

Ví dụ, yêu cầu “nhân viên hỗ trợ được sửa ticket” còn thiếu rất nhiều thông tin:

- Nhân viên nào: mọi người, người được phân công hay trưởng nhóm?
- Được sửa trường nào: mô tả, trạng thái, người phụ trách hay mức nhạy cảm?
- Ticket nào: chỉ ticket của tenant mình, hay ticket do mình phụ trách?
- Ticket ở trạng thái nào: đang mở, đã đóng, đã xóa?
- Điều gì xảy ra khi người dùng mất quyền hoặc dịch vụ kiểm tra quyền không hoạt động?

Một câu yêu cầu cụ thể hơn là:

> Agent có membership còn hiệu lực trong tenant hiện hành được sửa **mô tả** của ticket **thuộc cùng tenant**, **được phân công cho chính mình**, **chưa đóng** và **không thuộc nhóm dữ liệu hạn chế**. Agent không được đổi người phụ trách, tenant, phân loại dữ liệu hoặc phê duyệt việc đóng ticket qua cùng action.

Đây là điểm khởi đầu để thiết kế policy, điểm thực thi quyền ở server, dữ liệu cần tải và bộ kiểm thử. Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bước thiết kế yêu cầu kết nối mô hình **subject – action – resource – context** với RBAC, ABAC, quyền cấp đối tượng, ranh giới tenant, quản lý chính sách, kiểm toán và phòng tránh các lỗi truy cập như BOLA/IDOR.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển một câu mô tả nghiệp vụ mơ hồ thành các yêu cầu authorization có thể kiểm chứng.
2. Lập danh mục **subject, action, resource, context** và ma trận quyết định quyền.
3. Thiết kế điều kiện cấp quyền ở mức **tenant, đối tượng, trường dữ liệu và trạng thái nghiệp vụ**.
4. Xác định nguồn thuộc tính tin cậy, cách xử lý ngoại lệ, mặc định từ chối và nơi thực thi chính sách tại server.
5. Viết tiêu chí nghiệm thu, ma trận kiểm thử và liên kết truy vết từ yêu cầu tới policy, endpoint và test.

## 2. Phân biệt yêu cầu nghiệp vụ, xác thực và phân quyền

Thiết kế đúng bắt đầu từ việc xác định **loại yêu cầu**, tránh dùng một câu “đã đăng nhập thì được làm” để thay thế toàn bộ kiểm tra quyền.

| Nhóm yêu cầu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Nghiệp vụ** | Hệ thống cần hỗ trợ công việc nào? | Nhân viên được cập nhật mô tả ticket của mình |
| **Authentication (xác thực)** | Người đang gọi API là ai, phiên có hợp lệ không? | Session thuộc người dùng `u17`, chưa hết hạn |
| **Authorization (phân quyền)** | Chủ thể đã xác thực được thực hiện action trên resource cụ thể này không? | `u17` được cập nhật ticket `K9` tại `T1` hay không |
| **Ràng buộc dữ liệu** | Giá trị và chuyển trạng thái có hợp lệ không? | Mô tả không quá giới hạn; ticket chưa `closed` |
| **Kiểm toán** | Ai đã yêu cầu, quyết định thế nào và thay đổi gì? | Ghi subject, action, resource, kết quả, policy version |
| **Khả năng vận hành** | Lỗi đánh giá hoặc thu hồi quyền được xử lý ra sao? | PIP timeout không được biến thành `ALLOW` |

Các lớp này có liên quan nhưng **không thay thế nhau**. Người dùng đăng nhập hợp lệ có thể bị từ chối sửa tài liệu của người khác. Payload hợp lệ về mặt schema vẫn có thể chứa hành động không được cấp quyền. Và việc frontend ẩn nút sửa không ngăn được một yêu cầu API gửi trực tiếp.

**Nguyên tắc đầu ra:** mỗi yêu cầu authorization cần mô tả cả **điều kiện `PERMIT`** lẫn **những trường hợp phải không được thực thi**. Nếu chỉ viết đường thành công mà không thiết kế đường từ chối, lỗ hổng thường xuất hiện ở chỗ developer tự suy luận.

## 3. Bước đầu của vòng đời: xác định phạm vi và người chịu trách nhiệm

Trước khi xây ma trận quyền, nhóm thiết kế nên thống nhất:

1. **Ranh giới hệ thống:** service, API, tài nguyên, công việc nền và kho dữ liệu nào nằm trong phạm vi thiết kế?
2. **Các bên liên quan:** ai sở hữu nghiệp vụ, ai quản trị tenant, ai chịu trách nhiệm bảo mật và ai vận hành policy?
3. **Các mối đe dọa quan trọng:** truy cập chéo tenant, xem/sửa đối tượng của người khác, nâng quyền qua API, lộ dữ liệu qua danh sách/export và quyền cũ sau khi bị thu hồi.
4. **Nguồn sự thật:** role, membership, quan hệ sở hữu, ACL, trạng thái resource và MFA được xác minh ở đâu?
5. **Định nghĩa chấp thuận:** quyết định nào được phép, quyết định nào phải bị chặn, bằng chứng kiểm thử và người phê duyệt là ai?

Không nhất thiết tất cả bên liên quan đều sửa policy, nhưng các quyết định như “trưởng nhóm được đọc ticket mật của mọi thành viên?” là **quyết định nghiệp vụ có tác động bảo mật**, không nên để developer tự chọn.

### Phân biệt các chủ thể (subject)

| Loại subject | Ví dụ | Câu hỏi thiết kế đặc biệt |
| --- | --- | --- |
| Người dùng cuối | `agent`, `lead`, `auditor` | Role có hiệu lực ở tenant nào, membership còn hoạt động không? |
| Quản trị tenant | `tenant_admin` của `T1` | Quyền quản trị có giới hạn trong `T1` không? |
| Quản trị nền tảng | Nhân viên vận hành được ủy quyền | Có cơ chế truy cập khẩn cấp, phê duyệt và audit riêng không? |
| Service account | Job xử lý báo cáo | Service được làm action nào, cho tenant nào, thay mặt ai? |
| Ứng dụng bên ngoài | Webhook có credential hợp lệ | Credential xác thực nguồn có đủ phạm vi action/resource không? |
| Người được ủy quyền | Đại diện được chia sẻ tài liệu | Quyền ủy quyền có scope, thời hạn và khả năng thu hồi ra sao? |

Không nên gộp tất cả thành một role `admin`. **Đặc quyền kỹ thuật** của service account hoặc operator cũng cần hạn chế và kiểm toán như đặc quyền của người dùng cuối.

## 4. Phân rã yêu cầu thành subject – action – resource – context

Một yêu cầu kiểm tra quyền có thể mô hình hóa:

```text
decision = evaluate(policy, subject, action, resource, context)
```

| Thành phần | Cần ghi rõ trong đặc tả | Ví dụ ở hệ thống ticket |
| --- | --- | --- |
| **Subject** | ID, membership theo tenant, role, nhóm/quan hệ, hiệu lực | `user=u17`, `role=agent`, membership tại `T1` đang active |
| **Action** | Thao tác nghiệp vụ chính xác, không chỉ HTTP method | `ticket:read`, `ticket:update-description`, `ticket:assign` |
| **Resource** | Loại, ID đối tượng, scope, trạng thái, owner/assignee, cấp nhạy cảm | Ticket `K9`, `tenantId=T1`, `assigneeId=u17`, `status=open` |
| **Context** | Tenant hiện hành được xác minh, mức MFA, thời điểm, điều kiện phiên | `activeTenantId=T1`, `mfaVerified=true/false` |
| **Policy** | Điều kiện cho phép/từ chối, mặc định, ưu tiên, lỗi | Chỉ `agent` được sửa mô tả ticket được phân công khi `open` |

Mỗi giá trị có thể ảnh hưởng tới quyết định. **Cùng một subject** có thể đọc được ticket `K9` nhưng không đọc được `K10`; **cùng ticket** có thể sửa được khi `open` và không sửa được khi `closed`.

### Chú ý nguồn dữ liệu đáng tin cậy

| Dữ liệu | Nguồn nên dùng | Không được giả định |
| --- | --- | --- |
| `subject.id` | Session/token đã xác thực tại server | `userId` do client tự khai là danh tính thật |
| `membership.role`, `active` | IAM hoặc kho membership có phạm vi tenant | Vai trò trong giao diện vẫn còn hiệu lực |
| `resource.tenantId` | Bản ghi/quan hệ tài nguyên phía server | `tenantId` trong URL là bằng chứng tài nguyên thuộc tenant |
| `resource.assigneeId`, `status` | Cơ sở dữ liệu nghiệp vụ | JSON body phản ánh trạng thái hiện tại |
| `context.mfaVerified` | Cơ chế xác thực phiên đã kiểm chứng | Client gửi `mfaVerified=true` thì đã đạt MFA |
| Chính sách có hiệu lực | Kho/pipeline policy đã được phê duyệt | Bản nháp mới lưu là policy đang chạy |

Trong đặc tả, với mỗi thuộc tính có thể quyết định quyền, cần nêu **nguồn lấy, kiểu dữ liệu, tính bắt buộc, phạm vi tenant, độ tươi và hành vi khi không lấy được**. Nếu thiếu `membership` vì truy vấn thành công nhưng không có bản ghi thì có thể từ chối; nếu kho membership không phản hồi, đó là **lỗi đánh giá**, tuyệt đối không biến thành cho phép.

## 5. Thiết kế danh mục resource và action

### 5.1. Tài nguyên cần bảo vệ ở nhiều độ hạt

| Cấp resource | Ví dụ | Rủi ro nếu không đưa vào yêu cầu |
| --- | --- | --- |
| Loại tài nguyên | `ticket`, `attachment`, `report` | Cấp permission quá rộng cho cả một loại |
| Đối tượng cụ thể | `ticket:K9` | BOLA/IDOR: đổi ID để đọc/sửa đối tượng khác |
| Phạm vi tenant | `T1`, `T2` | Người ở `T1` truy cập resource thuộc `T2` |
| Quan hệ cha/con | Workspace → project → ticket → attachment | Dùng quyền ở cha để truy cập con dù không có quy tắc kế thừa |
| Tập hợp | Danh sách ticket, kết quả tìm kiếm | Lộ dữ liệu trước khi lọc quyền/phân trang |
| Trường | `ticket.description`, `ticket.containsSensitiveData` | Sửa được metadata nhạy cảm hoặc xem dữ liệu bị hạn chế |
| Dữ liệu xuất | PDF, CSV, object-storage file | Endpoint xuất/tải bỏ qua policy đọc/đưa ra ngoài |

Đặc tả phải xác định **quyền ở tài nguyên cha có được kế thừa hay không**. Nếu ticket nằm trong project, server cần kiểm tra quan hệ `ticket.projectId` thực sự đúng với project đang dùng; không chỉ tin chuỗi ID trong URL.

### 5.2. Action là thao tác nghiệp vụ, không phải động từ HTTP

| Action đề xuất | Mục đích | Không được suy ra |
| --- | --- | --- |
| `ticket:read` | Xem nội dung ticket được phép | Không tự được export hoặc xem trường bí mật |
| `ticket:update-description` | Sửa phần mô tả | Không tự được đổi người phụ trách hoặc mức nhạy cảm |
| `ticket:assign` | Phân công người phụ trách | Không tự được thay tenant hoặc cấp quyền quản trị |
| `ticket:close` | Chuyển ticket sang `closed` | Không phải quyền update thông thường |
| `ticket:read-attachment` | Tải tệp gắn với ticket | Không tự kế thừa từ việc biết ID tệp |
| `ticket:export` | Xuất dữ liệu ra ngoài ứng dụng | Không suy ra từ `ticket:read` |

Ví dụ, `PATCH /tickets/K9` có thể chứa `description` hoặc `assigneeId`, nhưng đây là **hai action với điều kiện riêng**. Gộp cả hai thành quyền `ticket:update` có thể mở ra lỗi **mass assignment** hoặc nâng quyền ngoài ý muốn.

Đối với mỗi action, đặc tả nên ghi: **ngữ nghĩa, loại resource, trường có thể thay đổi, trạng thái trước/sau, side effect, tính đảo ngược, mức rủi ro và PEP bắt buộc**.

## 6. Ví dụ xuyên suốt: thiết kế yêu cầu cho hệ thống ticket đa tenant

Giả sử sản phẩm hỗ trợ khách hàng có hai tenant `T1` và `T2`. Mỗi ticket có:

```text
Ticket {
  id, tenantId, projectId, assigneeId,
  status: open | closed | deleted,
  classification: internal | restricted,
  description, version
}
```

Các vai trò theo từng tenant là `agent`, `lead`, `auditor`. Một người có thể là `lead` ở `T1` nhưng chỉ là `agent` ở `T2`; không được gộp thành một vai trò cao nhất trên toàn hệ thống.

Nhóm nghiệp vụ thống nhất **các yêu cầu mẫu** sau:

| ID | Yêu cầu có thể kiểm thử | Phạm vi |
| --- | --- | --- |
| **AUTH-001** | Mọi thao tác trên ticket đòi membership còn hiệu lực tại tenant hiện hành đã xác minh | Tất cả action |
| **AUTH-002** | Ticket phải thuộc chính tenant hiện hành; chặn truy cập chéo tenant | Tất cả action |
| **AUTH-003** | Ticket `deleted` không được truy cập qua các action thông thường | Tất cả action trong ví dụ |
| **AUTH-004** | `agent` được đọc ticket `internal` được phân công cho chính mình | `ticket:read` |
| **AUTH-005** | `lead` hoặc `auditor` được đọc ticket `internal` cùng tenant | `ticket:read` |
| **AUTH-006** | Ticket `restricted` chỉ được `lead` hoặc `auditor` đọc khi MFA hợp lệ | `ticket:read` |
| **AUTH-007** | `agent` được sửa **chỉ trường `description`** của ticket `internal`, `open` và được phân công cho mình | `ticket:update-description` |
| **AUTH-008** | `lead` được phân công lại ticket còn `open`; người nhận mới có membership hợp lệ ở cùng tenant; ticket `restricted` đòi MFA | `ticket:assign` |
| **AUTH-009** | Chưa có ai được `ticket:export` hay `ticket:close` trong tập yêu cầu này | Default deny |
| **AUTH-010** | Nếu không thể xác minh dữ liệu bắt buộc hoặc đánh giá policy, không thực hiện action | Xử lý lỗi/fail-closed |

Đây là **yêu cầu minh họa**, không phải chính sách mặc định an toàn cho mọi sản phẩm. Ví dụ, một hệ thống thực tế có thể cần `agent` đọc ticket restricted được giao, nhưng phải thêm quy tắc tương ứng và đánh giá rủi ro trước khi chấp thuận.

### Ma trận quyền tổng quan

| Action | `agent` | `lead` | `auditor` |
| --- | --- | --- | --- |
| `ticket:read` với `internal` | Chỉ ticket được phân công | Cùng tenant | Cùng tenant |
| `ticket:read` với `restricted` | Không cho phép | Cùng tenant và MFA | Cùng tenant và MFA |
| `ticket:update-description` | Ticket `open`, `internal`, được phân công | Không cho phép theo ví dụ | Không cho phép |
| `ticket:assign` | Không cho phép | Ticket `open`; người nhận hợp lệ; MFA nếu restricted | Không cho phép |
| `ticket:export` | Không cho phép | Không cho phép | Không cho phép |
| `ticket:close` | Không cho phép | Không cho phép | Không cho phép |

**Mọi ô cho phép trong bảng vẫn phụ thuộc AUTH-001, AUTH-002 và AUTH-003.** Ma trận role chỉ là hình ảnh tổng quan; để phát hành policy, vẫn cần các điều kiện ở mức đối tượng và trạng thái. Role không làm mất hiệu lực các rào chắn tenant.

### Tập tình huống kiểm tra nhanh

| Chủ thể và yêu cầu | Resource/context | Quyết định mong đợi |
| --- | --- | --- |
| Agent `u17` đọc ticket `K9` | `internal`, `T1`, `assigneeId=u17`, membership active | `PERMIT` |
| Agent `u17` đọc ticket `K10` | `internal`, `T1`, assignee là người khác | Không cho phép |
| Agent `u17` đọc ticket `K11` | `restricted`, `T1`, dù là assignee | Không cho phép |
| Lead `u31` đọc ticket `K11` | `restricted`, `T1`, chưa MFA | Không cho phép |
| Auditor `u40` đọc ticket `K11` | `restricted`, `T1`, MFA hợp lệ | `PERMIT` |
| Agent `u17` sửa mô tả ticket `K9` | `internal`, `open`, `T1`, đúng assignee | `PERMIT` |
| Agent `u17` sửa mô tả ticket `K9` | Ticket đã `closed` | Không cho phép |
| Lead `u31` phân công ticket ở `T1` cho user thuộc `T2` | Người nhận không có membership hợp lệ tại `T1` | Không cho phép |
| Lead `u31` đọc ticket `K50` thuộc `T2` | Membership của lead chỉ ở `T1` | Không cho phép |
| Bất kỳ role nào gọi `ticket:export` | Chưa có rule cấp quyền | Không cho phép |

## 7. Viết điều kiện policy từ ma trận

Để phát triển và kiểm thử nhất quán, các điều kiện nên được diễn đạt bằng biểu thức tường minh, gồm **rào chắn chung** và **quy tắc theo action**.

```text
COMMON PRECONDITIONS:
  membership.active == true
  AND membership.tenantId == verifiedActiveTenantId
  AND ticket.tenantId == verifiedActiveTenantId
  AND ticket.status != deleted

PERMIT ticket:read KHI:
  (ticket.classification == internal AND (
    (role == agent AND ticket.assigneeId == subject.id)
    OR role IN [lead, auditor]
  ))
  OR
  (ticket.classification == restricted
    AND role IN [lead, auditor]
    AND context.mfaVerified == true)

PERMIT ticket:update-description KHI:
  role == agent
  AND ticket.assigneeId == subject.id
  AND ticket.status == open
  AND ticket.classification == internal
  AND proposedChange.fields == [description]

PERMIT ticket:assign KHI:
  role == lead
  AND ticket.status == open
  AND targetAssignee.membership.active == true
  AND targetAssignee.membership.tenantId == verifiedActiveTenantId
  AND proposedChange.fields == [assigneeId]
  AND (
    ticket.classification == internal
    OR (ticket.classification == restricted AND context.mfaVerified == true)
  )

DEFAULT: DENY / không thực thi khi không có PERMIT cuối hợp lệ.
```

Biểu thức trên là **pseudocode đặc tả**, không phải ngôn ngữ triển khai của một engine cụ thể. `proposedChange.fields` cần phản ánh tập trường thực tế sau khi parse JSON; API không được bỏ qua những trường client cố gắng gửi thêm. Nếu resource hoặc membership không tải được do lỗi, không đánh giá chúng như các giá trị giả thuận lợi.

### Mặc định từ chối và xử lý xung đột

Trong tài liệu yêu cầu phải ghi rõ:

- **Default deny:** action hoặc resource chưa có rule `PERMIT` thì không được thực thi.
- **Explicit deny/rào chắn chung:** tình huống khác tenant, membership hết hiệu lực, tài nguyên đã xóa phải bị chặn bất kể role.
- **Quy tắc phối hợp:** nếu nhiều policy áp dụng, xác định cách `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` được kết hợp; không tự giả định một `PERMIT` chung vượt qua rào chắn tenant.
- **Lỗi đánh giá:** không có `PERMIT` cuối hợp lệ thì PEP không thực thi. Lưu đúng lý do `DENY` hoặc lỗi `INDETERMINATE` để kiểm toán và xử lý sự cố.

Policy có thể dùng RBAC (role `agent`/`lead`), ABAC (trạng thái, classification, MFA), quan hệ trên đối tượng (`assigneeId`) và kiểm soát tenant cùng lúc. **Không nên chọn RBAC hay ABAC như một nhãn trừu tượng trước khi biết chính xác điều kiện nghiệp vụ.**

## 8. Thiết kế yêu cầu cho dữ liệu, quan hệ và trạng thái

### Quyền tại một thời điểm và vòng đời tài nguyên

Quyền có thể thay đổi khi ticket chuyển từ `open` sang `closed`, khi người phụ trách đổi hoặc khi membership bị thu hồi. Thiết kế yêu cầu cần đề cập:

1. **Trạng thái hiện tại** nào cho phép action?
2. Action có được **chuyển trạng thái** không, từ trạng thái nào sang trạng thái nào?
3. Ai được thực hiện chuyển trạng thái?
4. Nếu trạng thái thay đổi **giữa lúc kiểm tra và lúc ghi**, thao tác phải thất bại hay được xử lý lại?
5. Sự kiện thay đổi role, owner, tenant hoặc classification ảnh hưởng tới cache quyền thế nào?

Ví dụ, `ticket:update-description` chỉ có hiệu lực khi `status=open`. Nếu ticket trở thành `closed` sau khi PEP kiểm tra nhưng trước khi DB ghi, câu lệnh cập nhật cần kiểm tra lại `status` và `version` ngay lúc ghi, thay vì tin vào snapshot cũ.

### Quyền xem và sửa từng trường

Quyền đọc ticket không mặc nhiên được đọc tệp đính kèm hoặc trường có dữ liệu cá nhân. Quyền sửa mô tả không mặc nhiên cho đổi `tenantId`, `assigneeId`, `classification`, `status`.

Một yêu cầu tốt phải xác định rõ:

- **Field-level read:** các trường nào xuất hiện trong response cho từng chủ thể?
- **Field-level write:** action cho phép thay đổi trường nào; các trường bổ sung bị từ chối hay bị bỏ qua? Với trường nhạy cảm, nên **từ chối rõ ràng**.
- **Transition policy:** thay đổi giá trị có cần điều kiện về nguồn/đích hoặc phê duyệt riêng không?
- **Side effects:** update có tạo notification, export, webhook hoặc thay đổi ACL không, và những hệ quả đó có cần action/ủy quyền riêng không?

### Quyền kế thừa và chia sẻ

Nếu một ticket nằm trong project, cần xác định liệu `project:read` có được kế thừa thành `ticket:read` hay không. **Quan hệ cha/con không tự động tạo quyền**. Nếu hỗ trợ chia sẻ khác tenant, thiết kế phải mô tả loại quan hệ chia sẻ, actor được cấp chia sẻ, phạm vi, thời hạn, thu hồi và ghi log; không âm thầm bỏ điều kiện tenant.

## 9. Thiết kế điểm thực thi và luồng dữ liệu

Yêu cầu authorization chỉ đáng tin khi **được thực thi ở các đường truy cập thật**, không chỉ ở giao diện người dùng. Kiến trúc thường phân biệt:

| Thành phần | Trách nhiệm trong yêu cầu thiết kế |
| --- | --- |
| **PEP – Policy Enforcement Point** | Chặn hoặc cho phép tại API/service/job/file gateway; chỉ thực thi khi quyết định cuối `PERMIT` |
| **PDP – Policy Decision Point** | Đánh giá chính sách theo subject/action/resource/context, trả quyết định và metadata liên quan |
| **PIP – Policy Information Point** | Trả membership, ACL, thuộc tính tài nguyên, quan hệ và MFA từ nguồn tin cậy |
| **PAP – Policy Administration Point** | Quản lý policy ID/version, review, phê duyệt, phát hành và rollback |

```mermaid
flowchart TD
    A["Client/API gọi action trên resource"] --> B["PEP xác thực session + tenant"]
    B --> C["PIP lấy membership và resource có scope"]
    C --> D{"Dữ liệu bắt buộc đáng tin?"}
    D -->|Không| E["Chặn / lỗi đánh giá an toàn"]
    D -->|Có| F["PDP đánh giá policy hiện hành"]
    F --> G{"Quyết định cuối = PERMIT?"}
    G -->|Không| H["PEP từ chối; không thực thi"]
    G -->|Có| I["Thao tác với tenant và precondition phù hợp"]
    I --> J["Audit kết quả thực thi"]
    E --> K["Audit lỗi đánh giá"]
    H --> L["Audit quyết định từ chối"]
```

### Bảng kiểm các điểm thực thi

| Đường truy cập | Cần quyết định điều gì? | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| `GET /tickets/{id}` | `ticket:read` trên đối tượng đích | BOLA/IDOR |
| `GET /tickets?filter=...` | Quyền trên **tập đối tượng trả về**; lọc trước phân trang, thống kê | Lộ metadata, ticket khác tenant |
| `PATCH /tickets/{id}` | Action theo field, trạng thái hiện tại, precondition lúc ghi | Mass assignment, TOCTOU |
| `POST /tickets/{id}/assign` | `ticket:assign`, target assignee thuộc tenant | Phân công sai người/sai tenant |
| `/attachments/{fileId}/download` | Quyền đọc tệp và tài nguyên cha theo policy | Tải tệp vượt quyền |
| `/tickets/bulk-update` | Mỗi ticket và mỗi thay đổi đều được phép | Một object được phép kéo theo cả danh sách |
| Export/background job | Quyền lúc enqueue và lúc execute theo nghiệp vụ | Quyền bị thu hồi nhưng job vẫn xuất dữ liệu |
| GraphQL resolver/webhook/import | Cùng chính sách với API tương đương | Đường phụ bỏ qua PEP |

**Yêu cầu triển khai phải chỉ ra người chịu trách nhiệm PEP**, vị trí check và cách bảo vệ dữ liệu trực tiếp, không chỉ viết “backend có middleware”.

## 10. Tiêu chí nghiệm thu: từ câu yêu cầu tới kiểm thử

Một yêu cầu tốt có thể chuyển thành **acceptance criteria** cụ thể. Ví dụ với AUTH-007:

> Khi agent có membership hợp lệ tại `T1`, được phân công ticket `K9` thuộc `T1`, ticket đang `open` và `internal`, thì `ticket:update-description` với payload chỉ chứa `description` được phép. Khi một trong các điều kiện trên sai, hoặc payload chứa trường không được phép, không được cập nhật.

### Gherkin minh họa

```gherkin
Feature: Chỉnh sửa mô tả ticket theo phạm vi được cấp

  Scenario: Agent được phân công sửa ticket đang mở
    Given user u17 có membership agent active tại T1
    And ticket K9 thuộc T1, assigneeId là u17, status là open
    And ticket K9 có classification là internal
    When u17 gửi ticket:update-description chỉ với trường description
    Then authorization cho phép yêu cầu
    And chỉ trường description được cập nhật

  Scenario: Agent cố sửa ticket của người khác
    Given user u17 có membership agent active tại T1
    And ticket K10 thuộc T1 nhưng assigneeId là u18
    When u17 gửi ticket:update-description cho K10
    Then authorization từ chối
    And ticket K10 không thay đổi

  Scenario: Agent cố sửa trường nhạy cảm
    Given user u17 có quyền sửa description của K9
    When u17 gửi payload chứa description và tenantId
    Then validation hoặc field-level authorization từ chối
    And tenantId của K9 không thay đổi
```

Các tiêu chí trên tránh lỗi **chỉ kiểm tra HTTP status**: một API trả `403` nhưng dữ liệu đã bị thay đổi vẫn thất bại. Với thao tác ghi, cần **đọc lại dữ liệu** sau request bị chặn để xác nhận không có side effect.

### Ma trận kiểm thử tối thiểu

| ID test | Bám yêu cầu | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| `AT-001` | AUTH-001 | Membership đã thu hồi (`active=false`) | Không có action nào được thực thi |
| `AT-002` | AUTH-002 | Agent `T1` dùng ID ticket `T2` | Không đọc/sửa được; không lộ dữ liệu |
| `AT-003` | AUTH-003 | Ticket `deleted` | Không thể truy cập qua API thông thường |
| `AT-004` | AUTH-004 | Agent đọc ticket được phân công, `internal` | `PERMIT` |
| `AT-005` | AUTH-004 | Agent đọc ticket người khác | Không cho phép |
| `AT-006` | AUTH-006 | Lead đọc `restricted` không MFA | Không cho phép |
| `AT-007` | AUTH-006 | Auditor đọc `restricted` với MFA | `PERMIT` |
| `AT-008` | AUTH-007 | Agent sửa mô tả ticket `open` chính chủ | `PERMIT`; chỉ mô tả thay đổi |
| `AT-009` | AUTH-007 | Agent sửa ticket đã `closed` | Không cập nhật |
| `AT-010` | AUTH-007 | Payload thêm `ownerId` hoặc `tenantId` | Từ chối payload, không mass assignment |
| `AT-011` | AUTH-008 | Lead phân công sang người ngoài tenant | Không cập nhật assignee |
| `AT-012` | AUTH-008 | Lead phân công ticket `restricted`, thiếu MFA | Không cập nhật |
| `AT-013` | AUTH-009 | Action `ticket:export` chưa được cấp quyền | Default deny |
| `AT-014` | AUTH-010 | PIP membership timeout | Không có `PERMIT`; không thực thi |
| `AT-015` | AUTH-010 | PDP lỗi hoặc policy không tải được | Không thực thi; log lỗi đánh giá |
| `AT-016` | AUTH-007 | Ticket đổi sang `closed` ngay sau kiểm tra | UPDATE có điều kiện thất bại |
| `AT-017` | AUTH-002 | Tìm kiếm/list ticket với filter tự chọn `tenantId=T2` | Kết quả/totalCount không chứa dữ liệu `T2` |
| `AT-018` | AUTH-001, AUTH-002 | Job nền chạy sau khi membership bị thu hồi | Không xuất/sửa ngoài quyền còn hiệu lực |

Ngoài kiểm thử từng dòng, nên định nghĩa **bất biến bảo mật**:

```text
1. Không có quyết định PERMIT cuối cùng hợp lệ
   => không thực thi hành động được bảo vệ.

2. Membership chỉ thuộc T1 và không có chia sẻ liên tenant hợp lệ
   => không thể đọc, sửa hay xuất resource chỉ thuộc T2.

3. Action ticket:update-description
   => không được thay đổi tenantId, assigneeId, status, classification.
```

Có thể dùng bảng test hoặc property-based testing sinh nhiều role, ID, tenant, status và payload để kiểm tra các bất biến, thay vì chỉ chọn một ID sai quyền.

## 11. Yêu cầu phi chức năng và vận hành cũng là một phần thiết kế

Chính sách đúng trên giấy vẫn có thể thất bại nếu quyền không được thu hồi kịp, PDP lỗi nhưng API bỏ qua, hoặc log không cho điều tra. Đặc tả cần đề cập:

| Thuộc tính | Cần quyết định trước triển khai |
| --- | --- |
| **Default deny / fail-safe** | Không có rule, thiếu thuộc tính hoặc PDP/PIP lỗi thì xử lý thế nào; PEP không thực thi khi không có `PERMIT` |
| **Thu hồi quyền** | Membership/ACL bị xóa thì phiên, cache và job đang chờ phải thay đổi trong giới hạn nào? |
| **Tính nhất quán** | Cần recheck/transaction khi trạng thái, owner, tenant hoặc vai trò đổi giữa kiểm tra và ghi không? |
| **Hiệu năng** | Ngân sách độ trễ cho một quyết định và cách xử lý timeout/circuit breaker; không giảm bảo mật để đạt SLA |
| **Audit** | Lưu subject, action, resource, tenant, decision, reasonCode, policy version, thời gian và kết quả thao tác |
| **Chống lộ thông tin** | Trả `403`/`404` khi nào, thông tin nào chỉ ghi nội bộ, không ghi token hay dữ liệu nhạy cảm |
| **Chia sẻ/ủy quyền** | Quyền cấp theo object có scope, thời hạn, người cấp và cơ chế thu hồi như thế nào? |
| **Đa môi trường/phiên bản** | Quy trình quản trị, phê duyệt, phát hành, rollout và rollback policy; PDP dùng version nào? |
| **Khả năng kiểm thử** | Test được permission matrix, lỗi PIP/PDP, route phụ, cache stale và bất biến xuyên tenant ra sao? |

Nếu nghiệp vụ đòi việc thu hồi quyền có hiệu lực trong một thời gian cụ thể, hãy **ghi con số và điều kiện chấp thuận rõ ràng** trong yêu cầu thay vì ghi mơ hồ “thu hồi ngay lập tức”. Điều này ảnh hưởng tới TTL token, cache, subscription thay đổi, recheck tại thời điểm thực thi và cơ chế hủy job.

Đặc biệt với request bất đồng bộ, cần quyết định **quyền được xác định lúc tạo job, lúc job chạy hay cả hai**. Đây là chính sách nghiệp vụ có hậu quả bảo mật, không nên để worker ngầm dùng quyền hệ thống cao hơn.

## 12. Traceability: liên kết yêu cầu, policy, code và test

Một bộ đặc tả có giá trị khi mỗi quyết định cấp quyền đều có thể truy vết từ nhu cầu tới vận hành:

```mermaid
flowchart LR
    A["Nhu cầu nghiệp vụ + rủi ro"] --> B["Yêu cầu có ID"]
    B --> C["Ma trận / policy spec"]
    C --> D["PDP + PIP dữ liệu"]
    D --> E["PEP tại API / job / file"]
    B --> F["Acceptance test / security test"]
    E --> F
    F --> G["Review + phê duyệt + phát hành"]
    G --> H["Audit / monitoring / cải tiến"]
    H --> B
```

Một dòng traceability minh họa:

| Requirement | Policy rule | Điểm thực thi | Dữ kiện PIP | Test | Chịu trách nhiệm |
| --- | --- | --- | --- | --- | --- |
| `AUTH-007` | `allow-agent-edit-own-open-internal` | `PATCH /tickets/{id}` / service update | Active membership, tenant, assignee, status, classification | `AT-008`, `AT-009`, `AT-010`, `AT-016` | Owner nghiệp vụ ticket và nhóm bảo mật |
| `AUTH-002` | `deny-cross-tenant` / điều kiện scope bắt buộc | API, list, export, background job | Membership tenant và resource tenant | `AT-002`, `AT-017`, `AT-018` | Owner nền tảng dữ liệu |
| `AUTH-010` | Quy tắc fail-closed ở PEP | Mọi điểm truy cập | Trạng thái PIP/PDP và nguồn policy | `AT-014`, `AT-015` | Nhóm backend và bảo mật |

Khi thay đổi một policy, bảng này giúp trả lời **endpoint nào, người dùng nào, ca kiểm thử nào** có thể bị ảnh hưởng. Một thay đổi cho phép từ `DENY → PERMIT` cần được xem là thay đổi quyền có chủ đích, có bằng chứng review.

## 13. Các lỗi phổ biến ngay từ giai đoạn thiết kế

| Thiết kế thiếu/sai | Rủi ro sinh ra khi triển khai | Cách sửa đặc tả |
| --- | --- | --- |
| “Admin được làm mọi thứ” | Vượt ranh giới tenant, hành động nhạy cảm không kiểm soát | Gắn quyền với scope, action, resource và ngoại lệ |
| Chỉ liệt kê vai trò, không liệt kê object | BOLA/IDOR khi thay resource ID | Ghi quan hệ owner/assignee/ACL và nguồn dữ liệu kiểm tra |
| Chỉ viết `update`, không liệt kê field | Mass assignment, đổi owner/tenant trái phép | Tách action theo nghiệp vụ, allowlist field và kiểm tra giá trị mới |
| Không mô tả trạng thái tài nguyên | Sửa bản ghi đã khóa/đã phát hành | Ghi precondition, chuyển trạng thái, version check |
| Không thiết kế quyền trên list/export/file | Lộ dữ liệu qua endpoint phụ | Liệt kê mọi đường truy cập, lọc quyền trước phân trang |
| Tin thuộc tính trong request body | Client giả role, tenant hoặc MFA | Ghi rõ nguồn dữ kiện và ranh giới tin cậy |
| Bỏ qua trường hợp policy/PIP lỗi | Fallback `ALLOW` hoặc log không giải thích được | Ghi `INDETERMINATE`, fail-closed, response và audit |
| Không xác định quyền của service account | Job nền đọc/sửa mọi tenant | Phạm vi action, ủy quyền, thời điểm tái kiểm tra |
| Không có tiêu chí phủ định | Chỉ test happy path, thiếu trường hợp bị từ chối | Ma trận `DENY`, bất biến và thử lỗi tích hợp |
| Không ai phê duyệt thay đổi quyền | Developer tự quyết định mở quyền | Owner nghiệp vụ và bảo mật ký duyệt, quản lý phiên bản |

## 14. Bài tập vận dụng: thiết kế yêu cầu cho ứng dụng quản lý báo cáo

Một sản phẩm quản lý báo cáo có tenant `A`, `B`. Các vai trò là `analyst`, `manager`, `auditor`. Báo cáo có các trường:

```text
Report {
  id, tenantId, ownerId, status,
  classification, data, createdAt, version
}

status: draft | published | archived
classification: internal | restricted
```

Yêu cầu nghiệp vụ ban đầu: “Analyst sửa báo cáo của mình; manager phê duyệt báo cáo; auditor xem báo cáo; báo cáo mật yêu cầu MFA”.

**Hãy thiết kế đặc tả trước khi viết code:**

1. Liệt kê các chủ thể, resource type, action tường minh (`report:read`, `report:update`, `report:publish`, `report:export`) và context cần thiết.
2. Chỉ ra câu nào còn mơ hồ: analyst được sửa ở trạng thái nào? Manager có được phê duyệt báo cáo của tenant khác không? Auditor có được xuất dữ liệu không?
3. Đề xuất các yêu cầu có ID và ma trận role/action/resource/status/tenant. Mọi quyền chưa được mô tả phải mặc định từ chối.
4. Xác định nguồn tin cậy cho `ownerId`, `tenantId`, `classification` và `mfaVerified`; xử lý riêng khi dữ liệu không tồn tại hoặc không thể tải.
5. Đặt PEP tại API đọc, cập nhật, phát hành, danh sách và export; đề xuất precondition cập nhật để tránh TOCTOU.
6. Viết ít nhất tám acceptance test, gồm: thay ID đối tượng, role ở tenant khác, báo cáo đã phát hành, thiếu MFA, payload đổi `ownerId`, export chưa được cấp và PIP timeout.
7. Ghi một bảng traceability nối yêu cầu với policy rule, API, thuộc tính cần tải và test; nêu người phải review/phê duyệt.

**Gợi ý tự đối chiếu:** vai trò `manager` không tự cho quyền toàn hệ thống; quyền `report:read` không suy ra `report:export`; đổi `ownerId` không nên nằm trong action sửa nội dung; trường hợp MFA không thể xác minh phải **không có `PERMIT` hợp lệ**, khác với MFA xác minh được là `false`. Nếu hai tenant có cùng ID báo cáo, truy vấn phải sử dụng khóa/phạm vi tenant đúng và đánh giá trên resource thực.

## 15. Checklist bàn giao giai đoạn thiết kế yêu cầu

Trước khi bắt đầu triển khai PDP/PEP, nhóm thiết kế có thể xác nhận:

- [ ] Mục đích nghiệp vụ, phạm vi, owner và bên phê duyệt đã rõ.
- [ ] Danh mục subject (người dùng, admin, service account, ủy quyền) và scope theo tenant đã đầy đủ.
- [ ] Action có tên theo nghiệp vụ, không nhập nhằng giữa đọc, sửa, cấp quyền, export và xóa.
- [ ] Resource có loại, ID, tenant, quan hệ, trạng thái và các trường nhạy cảm cần bảo vệ.
- [ ] Mỗi `PERMIT` có điều kiện cụ thể về subject/action/resource/context; trường hợp còn lại mặc định từ chối.
- [ ] Quy tắc truy cập chéo tenant, quyền tại object/field và quyền kế thừa được mô tả tường minh.
- [ ] Thuộc tính dùng trong policy có nguồn tin cậy, schema và cách xử lý khi vắng mặt/lỗi.
- [ ] PEP được chỉ rõ tại API, danh sách, file, bulk, webhook và job nền có liên quan.
- [ ] Hành vi khi PIP/PDP lỗi và khi resource/role đổi giữa kiểm tra và thực thi đã được xác định.
- [ ] Có yêu cầu audit, quản lý version, thay đổi entitlement, thu hồi quyền và rollback policy.
- [ ] Test có cả `PERMIT`, `DENY`, `NOT_APPLICABLE`/`INDETERMINATE` khi áp dụng, lỗi và bất biến bảo mật.
- [ ] Mỗi yêu cầu có ID, acceptance criteria, người phê duyệt và liên kết tới policy/điểm thực thi/test.

## 16. Ghi nhớ

**Thiết kế yêu cầu là bước định nghĩa hợp đồng bảo mật cho toàn vòng đời authorization.** Trước khi chọn RBAC, ABAC hay policy engine, hãy mô tả rõ **chủ thể nào – action gì – resource cụ thể nào – trong context nào** được phép, đồng thời nêu ranh giới tenant, quyền đối tượng/trường, trạng thái tài nguyên, nguồn dữ liệu tin cậy và những trường hợp phải từ chối. Kết quả tốt nhất không chỉ là bảng quyền, mà là **bộ yêu cầu có thể truy vết và kiểm thử**: có rule, PEP, dữ kiện PIP, audit, xử lý lỗi an toàn và tiêu chí nghiệm thu rõ ràng. Khi một yêu cầu chưa đủ căn cứ cấp quyền, hệ thống phải bắt đầu từ **không cho phép**, chứ không tự suy đoán.
