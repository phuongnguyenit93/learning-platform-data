# Lời mời, tiếp nhận và chấm dứt tư cách thành viên

## Mục tiêu và tình huống xuyên suốt

Một nền tảng SaaS dùng Keycloak Organizations để quản lý Acme và Globex trong cùng realm. Minh đã có tài khoản và cần tham gia Acme; Lan là người dùng mới; Bình rời Acme nhưng vẫn làm việc cho Globex.

Ba tình huống này cho thấy quản lý thành viên không chỉ là thêm hoặc xóa một dòng. Hệ thống cần kiểm soát lời mời, xác minh danh tính được tiếp nhận, cấp đúng quyền và bảo đảm quyền chấm dứt khi quan hệ tổ chức kết thúc.

Sau bài học, người học có thể:

- Phân biệt lời mời, tài khoản, membership và quyền ứng dụng.
- Thiết kế quy trình tiếp nhận người đã có tài khoản và người dùng mới.
- Xác định tác động của managed/unmanaged membership trước khi gỡ thành viên.
- Xử lý quyền còn lại trong phiên, token, cache và nguồn onboarding tự động.
- Xây audit và kiểm chứng cho toàn bộ vòng đời thay vì chỉ kiểm tra thao tác trên Admin Console.

Nội dung sử dụng khái niệm chung, không phụ thuộc ngôn ngữ hay framework. Giao diện, API và khả năng quản trị lời mời phải được đối chiếu đúng phiên bản Keycloak đang triển khai.

## 1. Bốn đối tượng phải được quản lý riêng

| Đối tượng | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Invitation – lời mời | Ai được đề nghị tham gia organization nào? | Mời email của Minh vào Acme |
| Account – tài khoản | Principal đã được xác thực là ai? | User có issuer và subject trong realm |
| Membership – tư cách thành viên | Tài khoản có quan hệ với organization nào? | Minh là thành viên Acme |
| Permission – quyền ứng dụng | Thành viên được làm gì với dữ liệu tenant? | Đọc hóa đơn nhưng không duyệt chi |

Gửi lời mời không đồng nghĩa người nhận đã chấp nhận. Tạo tài khoản không đồng nghĩa đã tham gia Acme. Có membership cũng không tự mang quyền quản trị hoặc quyền trên mọi tài nguyên.

Tài liệu Keycloak mô tả các đường tiếp nhận gồm thêm realm user đã có, lời mời và identity provider gắn với organization. Xem [Managing organization members](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-members.adoc).

Trong thiết kế SaaS, nên biểu diễn liên kết giữa organization của Keycloak và tenant dữ liệu bằng định danh được quản trị. Không dùng một tên công ty hoặc email domain làm khóa duy nhất quyết định quyền.

## 2. Định nghĩa vòng đời nghiệp vụ trước khi tự động hóa

Một mô hình quy trình có thể là:

```mermaid
stateDiagram-v2
    [*] --> ChuaLaThanhVien
    ChuaLaThanhVien --> DaMoi: Yêu cầu hợp lệ và được phê duyệt
    DaMoi --> DangTiepNhan: Người nhận mở luồng tiếp nhận
    DaMoi --> HetHan: Quá thời hạn
    DaMoi --> DaHuy: Người có thẩm quyền hủy
    HetHan --> DaMoi: Phê duyệt gửi lại
    DangTiepNhan --> HoatDong: Danh tính và điều kiện được xác minh
    DangTiepNhan --> TuChoi: Sai người nhận hoặc không đủ điều kiện
    HoatDong --> DangChamDut: Quyết định offboarding
    DangChamDut --> DaChamDut: Thu hồi quyền và kiểm chứng hoàn tất
    DaChamDut --> DaMoi: Quy trình gia nhập mới được phê duyệt
```

Đây là trạng thái nghiệp vụ minh họa của ứng dụng/quy trình quản trị, không phải danh sách enum hay các nút sẵn có trong Keycloak.

Cần xác định điều kiện chuyển trạng thái và người chịu trách nhiệm:

- Ai được tạo lời mời cho Acme?
- Có cần phê duyệt trước khi cấp role nhạy cảm không?
- Người nhận cần thỏa điều kiện nào trước khi membership được dùng tại ứng dụng?
- Khi offboarding bắt đầu, thao tác nào phải bị chặn ngay?
- Ai xác nhận việc thu hồi đã lan tới API, BFF và các nguồn quyền liên quan?

Nếu ứng dụng chưa có trạng thái “đang chấm dứt”, có thể cần một cơ chế kiểm soát tương đương. Không giả định Keycloak tự cung cấp mọi trạng thái của quy trình SaaS.

## 3. Tạo lời mời với phạm vi và người nhận rõ ràng

Trước khi gửi, một yêu cầu mời nên chứa ít nhất:

```json
{
  "request_id": "join-acme-2026-0042",
  "organization_id": "org-acme-id",
  "tenant_id": "tenant-acme",
  "recipient_email": "minh@example.test",
  "requested_access": ["invoice-read"],
  "requested_by": "authorized-administrator-reference",
  "business_reason": "Tham gia nhóm đối soát",
  "approval_status": "approved"
}
```

Đây là schema hồ sơ nghiệp vụ minh họa, không phải body API Keycloak. `requested_access` là quyền dự kiến cần xét khi tiếp nhận; không có nghĩa chỉ cần gửi email là hệ thống đã cấp role đó.

Một trình tự phù hợp:

1. Xác thực người quản trị hoặc dịch vụ đang đề nghị mời.
2. Kiểm tra quyền quản lý thành viên đối với đúng Acme, không chỉ quyền vào màn hình quản trị chung.
3. Đối chiếu organization–tenant và địa chỉ người nhận.
4. Kiểm tra tài khoản/membership/lời mời hiện có để tránh tạo quan hệ trùng ngoài ý muốn.
5. Gửi lời mời bằng cơ chế của phiên bản Keycloak được hỗ trợ.
6. Ghi mã yêu cầu và bằng chứng gửi, không ghi toàn bộ link bí mật.

Trên các giao diện hỗ trợ, luồng thường bắt đầu từ organization, Members, Add member và Invite member. Phải cấu hình email server phù hợp để việc gửi/nhận hoạt động, đồng thời kiểm chứng URL công khai qua proxy và môi trường triển khai.

Các khả năng delegated administration thay đổi theo phiên bản. Chỉ cấp quyền quản trị cần thiết cho thao tác và organization được giao; không dùng một service account có toàn quyền realm chỉ để đơn giản hóa chức năng mời.

## 4. Link lời mời là dữ liệu cần bảo vệ

Link thường mang thông tin/token phục vụ luồng tiếp nhận. Ai có link có thể cố sử dụng nó, nên cần thiết kế xử lý như một khả năng nhạy cảm, không như URL quảng bá công khai.

Các yêu cầu vận hành nên gồm:

- Thời hạn lời mời phù hợp với quy trình.
- Không ghi token/link nguyên vẹn vào log, analytics hoặc ticket hỗ trợ.
- Không đưa credential vào tham số chuyển hướng do người nhận tùy ý chọn.
- Cơ chế phát hiện gửi nhầm, hủy và gửi lại.
- Giới hạn gửi lời mời để tránh spam và lạm dụng tài nguyên.
- Kiểm chứng link cũ sau gửi lại, hủy, hết hạn hoặc sau khi đã được dùng.

Tài liệu hiện hành mô tả quản lý lời mời Pending/Expired, gửi lại và xóa bản ghi; lời mời đã được chấp nhận có thể không còn xuất hiện như bản ghi đang chờ. Do đó, danh sách invitation không nên được dùng thay cho lịch sử audit lâu dài.

Không mặc định rằng nút Resend luôn vô hiệu mọi link đã gửi trước đó, hoặc xóa một bản ghi chắc chắn có cùng semantics với mọi cơ chế action token cũ. Hãy kiểm chứng hành vi của đúng phiên bản. Nếu sản phẩm yêu cầu hủy có hiệu lực ngay, phải có kiểm soát thực thi đáp ứng yêu cầu đó.

Không tự triển khai token lời mời dự đoán được như `organization_id + email`. Nếu ứng dụng có một lớp lời mời riêng, cần cơ chế tạo, xác minh, thời hạn và chống phát lại phù hợp, thay vì bắt chước hình thức URL của Keycloak.

## 5. Tiếp nhận người dùng đã có tài khoản và người dùng mới

### 5.1. Người nhận đã có tài khoản

Minh đã có tài khoản trong realm và nhận lời mời vào Acme. Quy trình cần liên kết membership với đúng principal sau xác thực.

Không chỉ lấy email trong browser rồi tra một tài khoản để thêm. Cần đảm bảo người đang hoàn thành luồng là người nhận được phép, theo kiểm tra của giao thức và chính sách liên kết tài khoản.

Nếu browser đang có phiên của một tài khoản khác, giao diện phải xử lý rõ thay tài khoản hoặc từ chối tiếp nhận sai người. Không âm thầm thêm tài khoản đang đăng nhập chỉ vì người đó sở hữu một bản sao link.

Một số tình huống cần kiểm chứng:

| Tình huống | Yêu cầu |
|---|---|
| Đúng người nhận, đúng tài khoản | Liên kết membership vào principal đã xác thực |
| Browser đang đăng nhập tài khoản khác | Không tự nhận lời mời cho sai principal |
| Email đổi từ khi gửi lời mời | Xử lý theo chính sách xác minh đã định nghĩa |
| Đã là thành viên Acme | Không tạo quyền trùng hoặc nâng quyền ngoài yêu cầu |
| Link dùng lại | Không tạo thêm tác dụng ngoài quy trình được phép |

### 5.2. Người nhận chưa có tài khoản

Lan cần tạo hoặc liên kết một danh tính trước khi trở thành thành viên. Quy trình cần ràng buộc người được mời với danh tính được tạo và các bước xác minh/required action cần thiết.

Một đường tiếp nhận minh họa:

```text
Xác minh lời mời còn hợp lệ
→ Hoàn tất xác thực hoặc đăng ký theo flow được cấu hình
→ Đối chiếu người nhận và dữ liệu danh tính
→ Xác định membership type thực tế
→ Tạo/kiểm chứng membership
→ Cấp quyền khởi đầu theo chính sách
→ Ghi nhận tiếp nhận hoàn tất
```

Cách đăng ký, liên kết IdP và kết quả membership type phải theo phiên bản cùng cấu hình. Không giả định mọi tài khoản mới từ lời mời đều có cùng quan hệ vòng đời với organization.

### 5.3. Dùng IdP cần kiểm soát cả liên kết và admission

Luồng identity brokering có thể tiếp nhận người dùng từ IdP của tổ chức. Nhưng “đăng nhập IdP thành công” và “được phép gia nhập organization” là hai điều kiện cần được nối đúng.

Cần kiểm tra domain, email đã được xác minh theo chính sách, liên kết IdP–organization, auto-membership và broker flow. Khi một IdP phục vụ nhiều tổ chức, không được thêm người dùng vào tất cả tổ chức chỉ vì cùng nhà cung cấp danh tính.

Những ràng buộc của luồng tiếp nhận và xác thực được mô tả trong [Authenticating organization members](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/authenticating-members.adoc). Các khả năng cụ thể cần đối chiếu phiên bản đang triển khai.

## 6. Kích hoạt quyền sau khi tiếp nhận, không dựa trên việc email đã gửi

Sau khi nhận được kết quả onboarding, ứng dụng nên kiểm chứng:

```text
Invitation/request thuộc đúng organization?
Principal đã được xác thực là ai?
Membership thực tế đã tồn tại?
Membership có loại vòng đời nào?
Quyền khởi đầu đã được phê duyệt là gì?
Tenant dữ liệu tương ứng có sẵn và đúng mapping?
```

Một bộ dữ liệu ứng dụng có thể ghi:

```json
{
  "tenant_id": "tenant-acme",
  "organization_id": "org-acme-id",
  "principal": {
    "issuer": "https://id.example.test/realms/customers",
    "subject": "user-minh"
  },
  "membership_state": "active",
  "access_package": "invoice-reader",
  "admission_request_id": "join-acme-2026-0042",
  "policy_version": "admission-v3"
}
```

Đây là mô hình lưu trữ nghiệp vụ minh họa, không phải định dạng Keycloak tự phát hành. Trạng thái `active` phải phản ánh kết quả đã được kiểm chứng, không do frontend tự khai.

Nếu provisioning quyền ứng dụng thất bại sau khi membership đã tạo, hệ thống cần trạng thái lỗi và khả năng thực hiện lại an toàn. Không báo “hoàn tất” khi người dùng nằm giữa hai hệ thống với quyền không nhất quán.

Ngược lại, không giữ một role tạm quyền cao vô thời hạn chỉ vì bước cuối chưa hoàn tất. Quy trình cần cơ chế bù trừ hoặc tiếp tục theo đúng trạng thái đã lưu.

## 7. Xác định tác động managed/unmanaged trước khi offboarding

Với Organizations, managed/unmanaged mô tả vòng đời tài khoản, không phải độ tin cậy hay quyền quản trị.

| Loại membership | Hậu quả cần tính khi gỡ |
|---|---|
| Unmanaged | Quan hệ organization được gỡ; tài khoản realm có thể tiếp tục tồn tại |
| Managed | Gỡ thành viên hoặc organization có thể xóa tài khoản realm theo mô hình quản lý |

Do đó, trước khi gỡ Bình khỏi Acme, phải biết tài khoản đó có còn membership Globex hoặc tham chiếu quan trọng nào khác không. Không chọn thao tác xóa tài khoản realm nếu mục tiêu chỉ là chấm dứt quyền Acme của một tài khoản cần tiếp tục tồn tại.

Một kiểm tra trước thao tác:

```text
Định danh principal = issuer + subject
Organization/tenant cần rời
Membership type hiện hành
Các membership khác
Các role/credential/phiên dùng chung
Tác động xóa tài khoản nếu có
Người phê duyệt và lý do
```

Đổi membership type để tránh một hậu quả xóa cũng là thay đổi vòng đời cần được thiết kế và rà soát. Không thực hiện như một bước kỹ thuật tùy tiện trong mọi trường hợp.

Vô hiệu hoặc xóa organization cũng khác gỡ một thành viên. Tài liệu Keycloak mô tả hậu quả đối với managed/unmanaged user và liên kết IdP trong [Managing an organization](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-organization.adoc).

## 8. Offboarding nên chặn cấp lại quyền trước khi dọn quan hệ

Một lỗi thường gặp là gỡ membership Acme, nhưng người dùng đăng nhập lần nữa qua IdP có auto-membership và được thêm lại. Nguồn admission vẫn hoạt động nên thao tác gỡ không đạt mục tiêu.

Một quy trình offboarding có thể thực hiện theo các giai đoạn:

1. Ghi quyết định chấm dứt theo đúng principal và organization.
2. Đặt kiểm soát chặn thao tác mới trong tenant cần thu hồi, nếu sản phẩm có cơ chế tương ứng.
3. Chặn nguồn tự cấp lại quan hệ/quyền: invitation còn hiệu lực, auto-membership, đồng bộ nhóm hoặc quy tắc provisioning.
4. Xác định và gỡ role/group/quyền chỉ dành cho membership đó.
5. Gỡ membership bằng cơ chế đúng phiên bản, sau khi đã kiểm tra tác động vòng đời.
6. Xử lý phiên ứng dụng, token, cache và credential liên quan.
7. Kiểm chứng bằng request mới và credential đã cấp trước đó.
8. Ghi nhận hoàn tất hoặc các bước còn lỗi cần tiếp tục.

Danh sách là mẫu thiết kế xuyên hệ thống, không khẳng định Keycloak có một nút thực hiện trọn vẹn mọi giai đoạn.

Khi người dùng có nhiều organization, không tắt một IdP dùng chung cho mọi người chỉ để thu hồi một membership, nếu điều đó gây ảnh hưởng ngoài mục tiêu. Cần chọn biện pháp đúng phạm vi, chẳng hạn điều kiện admission, quyền tại nguồn hoặc kiểm soát ứng dụng phù hợp.

Đối với trường hợp khẩn cấp, chính sách có thể yêu cầu chặn toàn tài khoản và phiên. Đây là mục tiêu khác với offboarding riêng một organization; phải ghi rõ phạm vi của quyết định.

## 9. Gỡ membership không làm mọi token và phiên cũ biến mất ngay

Các nơi có thể giữ quyền đã cấp gồm:

| Thành phần | Việc cần xử lý |
|---|---|
| Access token đang lưu tại client | Hợp đồng thời hạn, validation và độ trễ thu hồi |
| Refresh/offline token | Cơ chế ngăn xin token mới ngoài quyền, theo phiên và chính sách |
| Phiên BFF/web app | Gỡ hoặc cập nhật quyền tenant, không chỉ đổi giao diện |
| Cache phân quyền | Vô hiệu theo đúng issuer/subject/organization/tenant |
| API key/token ứng dụng khác | Thu hồi theo phạm vi sở hữu và chính sách |
| Tác vụ bất đồng bộ | Kiểm tra quyền tiếp tục hoặc xử lý theo lệnh đã phê duyệt |
| Link tải dữ liệu được cấp riêng | Xác định khả năng thu hồi và thời hạn tồn tại |

Keycloak lưu ý thao tác đăng xuất session không mặc định vô hiệu ngay mọi access token đã phát hành tại resource server chỉ xác minh offline. Xem [Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/#_user-sessions).

Vì vậy, phải định nghĩa yêu cầu thu hồi bằng một giới hạn rõ, chẳng hạn quyền Acme phải bị từ chối tại API trong thời gian tối đa theo chính sách của sản phẩm. Từ yêu cầu đó mới chọn thời hạn token, cache, cơ chế kiểm tra membership hiện hành và cập nhật phiên.

Không xem việc token mới không còn claim Acme là bằng chứng token cũ đã hết quyền. Kiểm chứng phải bao gồm credential được cấp trước thời điểm offboarding.

Nếu BFF có phiên dùng chung cho nhiều organization, cập nhật quyền Acme không được vô tình giữ cache “admin” chung có hiệu lực ở Acme; đồng thời tránh phá quyền Globex ngoài mục tiêu.

## 10. Quyền kết thúc khác với dữ liệu bị xóa

Khi Bình rời Acme, hóa đơn do Bình lập hoặc audit về hành động đã làm thường vẫn thuộc dữ liệu nghiệp vụ của Acme. Việc xóa tài khoản không nên làm mất khả năng truy vết hoặc biến tài liệu thành không có chủ sở hữu theo cách không kiểm soát.

Cần có quyết định riêng cho:

- Bàn giao tài nguyên, công việc hoặc quyền sở hữu nhóm.
- Dừng hoặc chuyển tác vụ đang xử lý.
- Giữ tham chiếu principal trong audit.
- Thu hồi quyền tải xuống hoặc xuất dữ liệu mới.
- Chính sách lưu giữ và xóa dữ liệu cá nhân theo yêu cầu đã xác định.
- Xử lý bản sao, cache, export và backup trong quy trình dữ liệu tương ứng.

Không gán lại lịch sử của một subject cũ cho tài khoản mới chỉ vì cùng email. Email có thể đổi hoặc được tái sử dụng; định danh mới phải được xử lý như một principal mới nếu issuer/subject khác.

OWASP xem onboarding/offboarding thiếu kiểm soát và quyền còn sót là rủi ro của hệ thống đa tenant. Xem [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

## 11. Làm quy trình có thể thực hiện lại và kiểm toán

Các bước xuyên Keycloak, SaaS và nguồn IdP không phải lúc nào cũng nằm trong một giao dịch nguyên tử. Cần lưu tiến độ, phiên bản quyết định và lỗi để retry có kiểm soát.

Pseudocode một bộ điều phối khái niệm:

```text
operation = requireApprovedOffboardingRequest(requestId)
subject = resolveExactPrincipal(operation)
organization = resolveExactOrganization(operation)

ensureNoNewTenantAccess(subject, organization)
ensureAdmissionSourcesCannotRecreateMembership(subject, organization)
reviewLifecycleImpactBeforeRemoval(subject, organization)
ensureOrganizationAccessRemoved(subject, organization)
ensureMembershipRemovedAccordingToReviewedPlan(subject, organization)
ensureSessionsAndCachesMeetRevocationPolicy(subject, organization)
verifyOffboardingOutcome(subject, organization)
recordCompletionOrRemainingFailures(operation)
```

Các hàm là trách nhiệm thiết kế của ứng dụng/quy trình, không phải endpoint hoặc API thư viện Keycloak. `ensure` biểu thị việc kiểm tra trạng thái để thực hiện lại không tạo thêm hậu quả ngoài ý muốn.

Đặc biệt, bước gỡ managed account cần kế hoạch đã được rà soát; không để một retry suy luận sai rằng “membership chưa thấy” nên tiếp tục xóa một tài khoản khác theo email.

Audit tối thiểu nên lưu:

```text
Mã yêu cầu và loại hành động
Người quản trị/dịch vụ thực thi
Issuer + subject của người được tiếp nhận/chấm dứt
Organization ID và tenant tương ứng
Membership type trước/sau nếu liên quan
Thời điểm, lý do và người phê duyệt
Các bước hoàn tất, lỗi và mã tương quan
Kết quả kiểm chứng quyền tại API
```

Không lưu link invitation, mật khẩu hoặc toàn bộ token. Nếu invitation đã được chấp nhận và không còn trong danh sách pending, audit riêng vẫn phải giải thích được ai được thêm, vào tổ chức nào và theo yêu cầu nào.

## 12. Ma trận kiểm chứng vòng đời

Bảng này là tiêu chí kiểm chứng cho triển khai, chưa phải kết quả chạy trên hệ thống thực tế trong bài học.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Gửi lời mời nhưng chưa chấp nhận | Chưa tự cấp quyền ứng dụng dựa riêng vào trạng thái đã gửi |
| Đúng người nhận có tài khoản sẵn | Liên kết membership vào đúng principal |
| Browser đang có tài khoản khác | Không tiếp nhận nhầm danh tính |
| Người dùng mới hoàn tất onboarding | Có membership và quyền khởi đầu đúng chính sách, đúng vòng đời |
| Link hết hạn, bị hủy hoặc đã dùng | Không tạo membership/quyền trái với trạng thái mong muốn |
| Gửi lại lời mời | Hành vi link cũ và thời hạn được kiểm chứng theo phiên bản |
| Invitation cho Acme nhưng request sửa organization | Không chuyển quan hệ sang tổ chức ngoài yêu cầu |
| Gỡ unmanaged member Acme còn tham gia Globex | Mất quyền Acme, tài khoản và quyền Globex được giữ theo mục tiêu |
| Gỡ managed member | Hậu quả tài khoản đúng kế hoạch đã rà soát |
| Đăng nhập lại qua IdP sau offboarding | Không tự tái cấp membership trái chính sách |
| Dùng access token/phiên cũ sau thu hồi | Bị từ chối trong giới hạn thời gian đã công bố |
| Provisioning hoặc cleanup lỗi giữa chừng | Có trạng thái cần tiếp tục, retry không mở quyền hoặc xóa sai |

Một vòng đời thành viên hoàn chỉnh có hai bằng chứng: người hợp lệ được tiếp nhận đúng phạm vi, và người đã chấm dứt không còn sử dụng được quyền thuộc tổ chức đó. Quản lý lời mời và membership trong Keycloak là phần nền tảng; quyền dữ liệu, phiên ứng dụng và các nguồn cấp lại quyền phải cùng tham gia để đạt kết quả này.