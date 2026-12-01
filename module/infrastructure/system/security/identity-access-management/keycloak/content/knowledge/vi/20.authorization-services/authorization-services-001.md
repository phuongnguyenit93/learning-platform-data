# Khi nào role trong token chưa đủ cho phân quyền chi tiết

## Mục tiêu và bối cảnh

Role trong access token giúp API biết người gọi có một nhóm trách nhiệm nào đó, chẳng hạn `invoice-viewer` hoặc `invoice-approver`. Tuy nhiên, role `invoice-approver` chưa trả lời được người này có được duyệt **hóa đơn đang được yêu cầu** hay không. Hóa đơn có thể thuộc tenant khác, vượt hạn mức, do chính người gọi tạo hoặc đã bị hủy.

Bài học mở đầu chương Authorization Services của Keycloak bằng câu hỏi thiết kế: khi nào có thể dùng role làm điều kiện chính, khi nào cần kết hợp tài nguyên, hành động và ngữ cảnh, và Authorization Services tham gia vào hệ thống ở đâu?

Sau bài học, người học có thể:

- Nhận ra giới hạn của việc kiểm tra role thuần túy trong API.
- Viết yêu cầu phân quyền theo chủ thể, hành động, tài nguyên và điều kiện.
- Phân biệt role, scope, policy và permission trong một mô hình phân quyền.
- Chọn giữa kiểm tra nghiệp vụ tại API, sử dụng Keycloak Authorization Services hoặc phối hợp cả hai.
- Xác định nguồn dữ liệu và điểm thực thi để quyết định phân quyền có hiệu lực thực tế.

Các ví dụ sử dụng API độc lập với ngôn ngữ và framework, phù hợp với quản lý danh tính tập trung, dịch vụ đa tenant và vận hành hệ thống Keycloak.

## 1. Role giải quyết tốt điều gì?

Role biểu diễn một trách nhiệm hoặc nhóm quyền được tổ chức định nghĩa. Trong một hệ thống nhỏ, một số hành động thực sự chỉ cần phân biệt các nhóm ổn định:

| Role | Quyền khái quát trong ứng dụng minh họa |
|---|---|
| `announcement-reader` | Đọc thông báo nội bộ chung |
| `announcement-editor` | Soạn thông báo chung |
| `invoice-viewer` | Có khả năng tham gia chức năng xem hóa đơn |
| `invoice-approver` | Có khả năng tham gia quy trình phê duyệt |

Nếu tất cả người có `announcement-reader` được đọc cùng một tập thông báo và không có thêm ranh giới tài nguyên, role có thể là đầu vào phân quyền đủ đơn giản. API vẫn phải xác thực token và áp dụng chính sách trên mỗi yêu cầu.

Role cũng hữu ích khi hệ thống phức tạp hơn: nó có thể là điều kiện đầu tiên, xác định người gọi có được xem xét cho hành động phê duyệt hay không. Vấn đề xuất hiện khi API suy rộng từ điều kiện đó thành quyền trên mọi đối tượng.

Ví dụ điều kiện quá rộng:

```text
if token has role "invoice-approver":
    approve(invoiceIdFromRequest)
```

Đoạn mã bỏ qua quan hệ giữa người gọi và hóa đơn. Thay `invoiceIdFromRequest` có thể làm cho cùng token tác động lên đối tượng mà người dùng không được phép truy cập.

Nên diễn đạt role là **năng lực khái quát trong một miền quyền đã định nghĩa**. Quyền thực hiện một thao tác cụ thể còn tùy thuộc mô hình của ứng dụng.

## 2. Ví dụ: hai người có cùng role nhưng quyết định phải khác nhau

Giả sử hệ thống có dữ liệu sau:

| Thuộc tính | Lan | Minh |
|---|---|---|
| Role | `invoice-approver` | `invoice-approver` |
| Tenant được quản lý | `tenant-a` | `tenant-a` |
| Hạn mức phê duyệt | 50 triệu đồng | 200 triệu đồng |
| Định danh người dùng | `user-lan` | `user-minh` |

Hóa đơn `INV-7001` có:

```json
{
  "id": "INV-7001",
  "tenant_id": "tenant-a",
  "created_by": "user-lan",
  "amount_vnd": 120000000,
  "status": "submitted",
  "version": 8
}
```

Chính sách nghiệp vụ giả định:

```text
Được phê duyệt hóa đơn khi đồng thời:
- Người gọi có role invoice-approver.
- Người gọi có quyền phê duyệt trong tenant của hóa đơn.
- Người gọi không phải người tạo hóa đơn.
- Hạn mức của người gọi lớn hơn hoặc bằng số tiền hóa đơn.
- Hóa đơn đang ở trạng thái submitted.
```

Kết quả mong đợi:

- Lan bị từ chối vì vừa là người tạo vừa không đủ hạn mức.
- Minh có thể được phép vì đáp ứng các điều kiện trong ví dụ.
- Người có cùng role nhưng chỉ thuộc `tenant-b` bị từ chối.
- Minh cũng bị từ chối nếu hóa đơn đã chuyển sang `cancelled`.

Một role giống nhau xuất hiện trong cả các trường hợp được phép và bị từ chối. Do đó, role là điều kiện cần của chính sách này, nhưng không phải điều kiện đủ.

## 3. Những dấu hiệu role trong token đã thiếu thông tin

### 3.1. Quyền phụ thuộc vào đối tượng cụ thể

Các yêu cầu như “được sửa tài liệu mình sở hữu”, “được xem đơn hàng của tenant hiện tại”, “chỉ được đọc hồ sơ được phân công” đều chứa quan hệ với một đối tượng cụ thể.

Kiểm tra quyền truy cập chức năng `/invoices` không thay thế việc kiểm tra quyền trên `INV-7001`. ID khó đoán cũng không phải cơ chế phân quyền. Người dùng có thể thu được ID từ log, đường dẫn, liên kết chia sẻ hoặc API khác.

### 3.2. Quyền phụ thuộc vào hành động

Quyền đọc hóa đơn khác quyền sửa, phê duyệt, hủy hoặc xuất hàng loạt. Một role `invoice-user` quá rộng có thể làm mất sự khác biệt đó.

Tách các hành động thành `view`, `edit`, `approve`, `cancel`, `export` giúp viết chính sách rõ ràng hơn. Không nên chỉ ánh xạ HTTP method sang quyền mà bỏ qua nghiệp vụ: một `POST` có thể là tạo mới, gửi duyệt hoặc khôi phục dữ liệu, với điều kiện rất khác nhau.

### 3.3. Quyền phụ thuộc vào thuộc tính và quan hệ

Tenant, bộ phận, mức bảo mật, hạn mức tiền và quan hệ người tạo–người duyệt đều có thể thay đổi kết quả. Role không chứa toàn bộ các giá trị và quan hệ đó.

ABAC đánh giá thuộc tính của chủ thể, đối tượng, hành động và có thể cả môi trường theo chính sách; đây là cách tiếp cận được mô tả trong [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). Trong ví dụ hóa đơn, role vẫn có thể là một thuộc tính của chủ thể được kết hợp với tenant, hạn mức và trạng thái tài nguyên.

Với yêu cầu chia sẻ tài liệu theo nhóm dự án hoặc quan hệ người quản lý–nhân viên, mô hình quan hệ cũng có thể hữu ích. Điều đó không có nghĩa Keycloak tự có một đồ thị quan hệ nghiệp vụ hoàn chỉnh; nguồn quan hệ và cơ chế tích hợp phải được thiết kế.

### 3.4. Quyền phụ thuộc vào thời điểm và trạng thái hiện tại

Một access token đã phát hành không tự thay đổi nội dung mỗi khi trạng thái hóa đơn hay phân công công việc thay đổi. Nếu API chỉ xác minh chữ ký và đọc role từ token, nó chưa biết hóa đơn vừa bị hủy hoặc quyền trong một dự án vừa bị thu hồi.

Rút ngắn thời hạn token có thể giảm một phần khoảng trễ của thông tin danh tính, nhưng không thay thế việc kiểm tra trạng thái nghiệp vụ hiện tại. Đăng nhập lại cũng không tự bảo đảm API thực hiện điều kiện “không duyệt hóa đơn do chính mình tạo”.

### 3.5. Số lượng role bắt đầu tăng theo dữ liệu

Một dấu hiệu thiết kế cần xem lại là các role như:

```text
invoice-approver-tenant-a-under-50m
invoice-approver-tenant-a-under-200m
invoice-approver-tenant-b-under-50m
invoice-approver-project-117
invoice-approver-project-118
```

Không phải mọi role chứa tên tenant đều sai. Nhưng khi mỗi tài nguyên, hạn mức hoặc trạng thái mới lại cần role mới, tổ chức sẽ phải quản lý một danh mục quyền thay đổi cùng dữ liệu nghiệp vụ. Việc thu hồi, rà soát và giải thích quyền trở nên khó hơn.

Composite role có thể gom các role để cấp thuận tiện, nhưng không tự tính được quan hệ sở hữu hay trạng thái hóa đơn. Thêm group cũng không tự giải quyết bài toán nếu ứng dụng vẫn bỏ qua tài nguyên đích.

## 4. Viết quyết định bằng bốn nhóm thông tin

Thay vì bắt đầu bằng danh sách role mới, hãy viết yêu cầu phân quyền dưới dạng:

```text
Subject thực hiện Action trên Resource trong Context nào?
```

| Nhóm | Ví dụ trong bài | Nguồn dữ liệu đề xuất |
|---|---|---|
| Subject – chủ thể | Issuer, subject ID, role, tenant membership, hạn mức | Token đã xác thực và nguồn danh tính/quyền được quản trị |
| Action – hành động | `invoice:approve` | API xác định từ thao tác đang thực hiện |
| Resource – tài nguyên | `INV-7001`, tenant A, 120 triệu, người tạo Lan | Kho dữ liệu nghiệp vụ có thẩm quyền |
| Context – ngữ cảnh | Thời điểm, phiên bản hóa đơn, mức xác thực cần thiết | Đồng hồ server, trạng thái giao dịch và ngữ cảnh đã kiểm chứng |

API không nên lấy số tiền, tenant hoặc người tạo do caller gửi rồi coi đó là sự thật của hóa đơn đã lưu. Nếu body là `{"tenant_id":"tenant-a","amount_vnd":1000}`, server vẫn cần đọc dữ liệu hiện hành của `INV-7001` để đánh giá thao tác phê duyệt.

Tương tự, `X-User-Role: invoice-approver` không thay thế role lấy từ nguồn xác thực. Ngay cả claim có chữ ký cũng cần được xem xét nguồn gốc: người dùng có được tự sửa thuộc tính nguồn không, mapper nào phát hành claim, và claim có phù hợp với audience đang nhận không?

Một mô hình khái niệm cho ví dụ:

```text
permit = hasRole(subject, "invoice-approver")
         AND mayApproveInTenant(subject, invoice.tenantId)
         AND subject.id != invoice.createdBy
         AND subject.approvalLimit >= invoice.amount
         AND invoice.status == "submitted"
```

Đây là đặc tả chính sách, không phải cú pháp nhập trực tiếp vào Keycloak. Việc thể hiện từng điều kiện bằng policy có sẵn, logic ở API hay thành phần tích hợp phụ thuộc khả năng của deployment và nguồn dữ liệu.

## 5. Authorization Services bổ sung gì cho Keycloak?

Keycloak Authorization Services cho phép mô hình hóa tài nguyên, scope, policy và permission, kết hợp các cơ chế phân quyền. Các thành phần cốt lõi gồm:

| Khái niệm | Ý nghĩa trong mô hình hóa đơn |
|---|---|
| Resource server | `invoice-api`, dịch vụ sở hữu và bảo vệ tài nguyên |
| Resource | Một loại hóa đơn hoặc một instance như `INV-7001` |
| Authorization scope | Hành động như `view` hoặc `approve` |
| Policy | Điều kiện cần đánh giá, ví dụ yêu cầu role phê duyệt |
| Permission | Liên kết resource/scope được bảo vệ với các policy áp dụng |

Keycloak có thể cấp token chứa quyền được đánh giá, gọi là Requesting Party Token (RPT). Ứng dụng phải thực thi các quyền tương ứng tại resource server. Xem [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/).

Không nên hiểu Authorization Services là công tắc tự biến mọi access token hiện tại thành quyền trên từng dòng dữ liệu. Phải xác định tài nguyên nào được mô hình hóa, policy nhận thông tin gì và API kiểm tra kết quả như thế nào.

Cũng cần phân biệt hai cách dùng từ “scope”:

- Trong luồng OAuth/OIDC, scope như `openid` là thành phần của yêu cầu giao thức.
- Trong mô hình Authorization Services của ví dụ, `approve` biểu diễn một hành động trên tài nguyên được bảo vệ.

Không suy ra rằng một token có chuỗi `approve` ở bất kỳ claim nào đều cho phép duyệt mọi hóa đơn. Ý nghĩa của quyền phải gắn với resource server, tài nguyên và hợp đồng kiểm chứng cụ thể.

## 6. Quyết định và thực thi là hai trách nhiệm khác nhau

Một kiến trúc có thể tách điểm quản trị chính sách, điểm ra quyết định và điểm thực thi. Trong ví dụ dưới đây, Keycloak tham gia đánh giá policy, còn API bảo vệ thao tác nghiệp vụ.

```mermaid
flowchart LR
    U[Người dùng] -->|Yêu cầu phê duyệt và token| API[Invoice API: điểm thực thi]
    API -->|Đọc hóa đơn và phiên bản hiện tại| DB[(Kho dữ liệu nghiệp vụ)]
    API -->|Yêu cầu đánh giá theo tích hợp đã thiết kế| PDP[Keycloak Authorization Services]
    PAP[Quản trị resource, scope, policy và permission] --> PDP
    PDP -->|Kết quả quyền| API
    API -->|Chỉ cập nhật khi quyền và điều kiện còn hợp lệ| DB
    API --> AUDIT[Audit quyết định và thao tác]
```

Sơ đồ là mô hình kiến trúc, không quy định mỗi request đều phải gọi Keycloak trực tiếp. Một hệ thống có thể dùng RPT, đánh giá theo yêu cầu hoặc cache trong giới hạn cho phép. Dù chọn cách nào, API vẫn phải bảo đảm quyền được dùng đúng subject, hành động, tenant và tài nguyên.

Các vai trò thường gặp:

- **PAP**: nơi quản trị mô hình và chính sách.
- **PDP**: nơi đánh giá chính sách và đưa ra quyết định.
- **PEP**: nơi chặn hoặc cho phép thao tác thực tế.
- **PIP**: nguồn thông tin phục vụ đánh giá.

Điểm thực thi phải ở nơi có khả năng ngăn truy cập tài nguyên. Nếu frontend chỉ ẩn nút Approve nhưng API không kiểm tra, người dùng vẫn có thể gọi trực tiếp. Nếu gateway chỉ kiểm tra role mà không biết hóa đơn thuộc tenant nào, API sở hữu hóa đơn vẫn cần kiểm tra quyền ở cấp đối tượng. Cách phân chia trách nhiệm này phù hợp với [OWASP Authorization Patterns](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html).

Keycloak không tự đọc mọi bảng nghiệp vụ trong database của ứng dụng. Nếu policy cần hạn mức hoặc trạng thái, kiến trúc phải chọn nguồn có thẩm quyền, cách đưa dữ liệu vào đánh giá và giới hạn độ cũ. Với những bất biến giao dịch, kiểm tra trực tiếp tại API có thể vẫn là lựa chọn cần thiết ngay cả khi đã dùng PDP tập trung.

## 7. Không biến nhiều điều kiện bắt buộc thành các lựa chọn thay thế

Một lỗi nguy hiểm là cấu hình “có role approver” và “đúng tenant” thành hai nhánh mà chỉ cần một nhánh đạt là được phép. Khi đó người có role approver ở tenant A có thể vượt ranh giới tenant B.

Nếu nghiệp vụ yêu cầu đồng thời các điều kiện, biểu thức phải giữ nguyên ý nghĩa AND. Trong aggregated policy của Keycloak, chiến lược `Unanimous` yêu cầu các policy đều có kết quả dương; `Affirmative` chỉ cần một kết quả dương; `Consensus` dựa trên số kết quả dương nhiều hơn âm. Xem [phần decision strategy cho aggregated policy](https://www.keycloak.org/docs/latest/authorization_services/index.html#_policy_aggregated).

Không áp dụng tên chiến lược một cách máy móc. Policy phủ định, permission khác cùng bao phủ tài nguyên và cách kết hợp ở các tầng đều có thể ảnh hưởng quyết định cuối cùng. Cần kiểm tra các trường hợp bị từ chối, đặc biệt là trường hợp chỉ đáp ứng một phần điều kiện.

Ví dụ ma trận cần giữ:

| Có role | Đúng tenant | Không phải người tạo | Đủ hạn mức | Đang submitted | Quyết định |
|---|---|---|---|---|---|
| Có | Có | Có | Có | Có | Có thể cho phép |
| Có | Không | Có | Có | Có | Từ chối |
| Có | Có | Không | Có | Có | Từ chối |
| Có | Có | Có | Không | Có | Từ chối |
| Có | Có | Có | Có | Không | Từ chối |
| Không | Có | Có | Có | Có | Từ chối |

“Có thể cho phép” vẫn giả định token hợp lệ và các điều kiện chung của API đã đạt. Bảng này không cấp quyền cho một token giả mạo chỉ vì dữ liệu nghiệp vụ nhìn có vẻ phù hợp.

## 8. Giữ nhất quán giữa kiểm tra quyền và thay đổi dữ liệu

Giả sử Minh được phép duyệt khi hóa đơn có số tiền 120 triệu và phiên bản 8. Trước khi lệnh cập nhật chạy, một tiến trình khác sửa số tiền thành 300 triệu. Nếu hệ thống vẫn sử dụng quyết định cũ, hạn mức đã bị vượt.

Đây là khoảng cách giữa thời điểm kiểm tra và thời điểm sử dụng dữ liệu. Có thể giảm rủi ro bằng cơ chế giao dịch, khóa hoặc kiểm tra phiên bản, tùy kho dữ liệu và loại thao tác.

Pseudocode minh họa:

```text
identity = verifyTokenAndResolvePrincipal(request.accessToken)
action = "invoice:approve"
invoice = repository.loadCurrentInvoice(request.invoiceId)

facts = buildTrustedAuthorizationFacts(identity, invoice, action)
decision = authorization.evaluate(facts)

if decision does not permit this exact subject, action and invoice:
    deny

updated = repository.approveIfUnchanged(
    invoiceId = invoice.id,
    expectedVersion = invoice.version,
    expectedStatus = "submitted",
    approvedBy = identity.subject
)

if not updated:
    rejectAndRequireFreshEvaluation()
```

`authorization.evaluate` là giao diện khái niệm của ứng dụng, không phải tên API có sẵn của Keycloak. `approveIfUnchanged` phải được thực thi nguyên tử theo cơ chế lưu trữ; kiểm tra phiên bản bằng một lần đọc rồi ghi vô điều kiện sẽ không đạt mục tiêu này.

Nếu điều kiện quan trọng khác cũng có thể thay đổi, chẳng hạn hạn mức hoặc trạng thái phân công, thiết kế cần xác định mức nhất quán và khoảng trễ chấp nhận được cho chúng. Một quyết định được cache không nên tồn tại lâu hơn thời hạn thu hồi quyền mà sản phẩm yêu cầu.

## 9. Khi nào nên dùng giải pháp nào?

| Đặc điểm hệ thống | Hướng thiết kế hợp lý để xem xét |
|---|---|
| Ít chức năng, mỗi role truy cập cùng một tập dữ liệu ổn định | RBAC tại API với hợp đồng role rõ ràng |
| Quyền phụ thuộc chủ sở hữu và trạng thái, chỉ một dịch vụ sở hữu dữ liệu | Role kết hợp kiểm tra nghiệp vụ tại dịch vụ |
| Nhiều dịch vụ cần dùng chung chính sách và cách quản trị quyền | Đánh giá Authorization Services cùng cơ chế PEP ở từng dịch vụ |
| Có chia sẻ tài nguyên, nhiều scope và permission cần quản lý tập trung | Mô hình resource/scope/policy/permission có thể phù hợp |
| Quan hệ dữ liệu rất lớn hoặc biến động nhanh | Đánh giá mô hình tài nguyên, nguồn thuộc tính, hiệu năng và giải pháp truy vấn quyền trước khi đưa mọi đối tượng vào Keycloak |

Dùng Authorization Services có chi phí: thiết kế resource, đồng bộ vòng đời, vận hành policy, quan sát quyết định, tích hợp API và xử lý độ sẵn sàng. Một bài toán chỉ cần `owner_id == subject_id` trong một dịch vụ có thể chưa cần toàn bộ cơ chế tập trung.

Ngược lại, sao chép cùng một chính sách phức tạp sang nhiều API có thể làm các dịch vụ hiểu quyền khác nhau. Khi đó quản trị chính sách tập trung có giá trị, nhưng cần chứng minh rằng các API thực thi cùng một ý nghĩa và nhận đủ dữ liệu tin cậy.

Không có một ngưỡng số role chung cho mọi hệ thống. Dấu hiệu quan trọng là role không còn diễn đạt được câu hỏi quyền trên tài nguyên mà không sinh hàng loạt ngoại lệ, hoặc thay đổi chính sách bắt đầu gây sai lệch giữa nhiều dịch vụ.

## 10. Các yêu cầu vận hành không thể bỏ qua

Với mô hình được đề xuất cho bài toán hóa đơn, cần xác định các hành vi sau trước khi triển khai:

- **Thiếu thông tin:** không tìm thấy tenant, hạn mức hoặc policy thì không tự suy ra quyền rộng hơn.
- **PDP không sẵn sàng:** xác định hành vi từ chối và khả năng sử dụng quyết định đã cache theo giới hạn đã được phê duyệt; không tự chuyển sang chỉ kiểm tra role để duyệt giao dịch.
- **Cache:** khóa cache phải phân biệt subject, action, resource, tenant và các dữ liệu liên quan; cache theo mỗi user ID là không đủ.
- **Danh sách và xuất dữ liệu:** kiểm tra ở màn hình chi tiết không bảo vệ API tìm kiếm, thống kê hoặc export. Truy vấn phải tôn trọng phạm vi dữ liệu được cấp.
- **Thay đổi chính sách:** quản lý phiên bản, rà soát quyền và có khả năng quay lại cấu hình trước khi phát hiện mở quyền ngoài ý muốn.
- **Audit:** lưu subject, action, resource, tenant, kết quả, lý do đủ dùng và mã tương quan; tránh ghi toàn bộ token hoặc dữ liệu nhạy cảm không cần thiết.

Nguyên tắc từ chối mặc định và kiểm tra quyền trên mỗi yêu cầu là nền tảng được nhấn mạnh trong [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Với các API danh sách, cần thiết kế bộ lọc quyền tại nơi truy vấn có thể thực thi đúng; không tải mọi bản ghi rồi vô tình trả cả phần không được phép.

## 11. Bài tập tự đánh giá thiết kế

Cho yêu cầu: “Người có role `document-editor` được sửa tài liệu trong dự án mà mình là thành viên, nếu tài liệu chưa khóa; người có role `document-owner` được chia sẻ tài liệu nhưng không được chia sẻ ra ngoài tenant.”

Hãy xác định:

1. Chủ thể và nguồn dữ liệu chứng minh thành viên dự án.
2. Tài nguyên được kiểm tra: loại tài liệu hay từng tài liệu cụ thể.
3. Scope tương ứng với sửa và chia sẻ.
4. Thuộc tính nào lấy từ token, thuộc tính nào lấy từ database.
5. Điều kiện nào phải được kiểm tra lại khi ghi dữ liệu.
6. Điểm thực thi bảo vệ cả API sửa, API chia sẻ và API xuất danh sách.

Một hướng trả lời là dùng role cho năng lực khái quát, quan hệ thành viên dự án cho phạm vi đối tượng, tenant cho ranh giới tổ chức và trạng thái khóa cho điều kiện nghiệp vụ. Authorization Services có thể quản trị và đánh giá những phần đã được mô hình hóa; dịch vụ sở hữu tài liệu phải cung cấp dữ liệu tin cậy và bảo đảm thao tác cuối cùng tuân theo quyết định.

Khả năng trả lời chính xác những câu hỏi này cho thấy thiết kế đã đi từ “token có role gì” đến “principal này có được thực hiện hành động này trên tài nguyên này ở thời điểm này hay không”. Đó là thời điểm cần bổ sung phân quyền chi tiết, đồng thời vẫn giữ role như một thành phần hữu ích của chính sách.