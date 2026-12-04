# Tài khoản provider bị xóa hoặc chuyển chủ

Ứng dụng thường cho phép người dùng đăng nhập bằng tài khoản do một Identity Provider (IdP) bên ngoài quản lý, chẳng hạn tài khoản doanh nghiệp, tài khoản mạng xã hội hoặc danh tính của một nền tảng đối tác. Khi tài khoản provider bị xóa, vô hiệu hóa, chuyển sang người khác hoặc được tạo lại, ứng dụng phải xác định chính xác danh tính nào đang đăng nhập và quyền truy cập cục bộ nào cần dừng. Đây là vấn đề vòng đời danh tính và liên kết tài khoản, không chỉ là một lần đăng nhập thất bại.

Trong OpenID Connect (OIDC), cặp **issuer (`iss`) và subject (`sub`)** là định danh chính để ứng dụng nhận diện người dùng tại một provider. Email, tên hiển thị, username và domain có thể thay đổi hoặc được cấp lại; chúng không phải khóa liên kết danh tính an toàn. Nếu provider xóa một tài khoản rồi cho người khác đăng ký lại cùng email, ứng dụng không được tự động gán danh tính mới vào hồ sơ cũ chỉ vì email trùng nhau.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này giải thích cách quản lý tài khoản liên kết khi provider xóa, vô hiệu hóa, chuyển chủ, đổi issuer hoặc thay subject; cách dừng phiên và thu hồi quyền; cũng như quy trình chuyển quyền sở hữu có kiểm soát. Các nguyên tắc áp dụng chung cho web, mobile và dịch vụ, không phụ thuộc Java, Spring hay Spring Security.

## 1. Phân biệt tài khoản provider và tài khoản cục bộ

Một người có thể có tài khoản tại nhiều hệ thống: tài khoản ở IdP, tài khoản ứng dụng của tổ chức, tài khoản trong tenant và hồ sơ nghiệp vụ. Những tài khoản này có quan hệ liên kết nhưng không phải một bản ghi duy nhất.

| Khái niệm | Được quản lý bởi | Ví dụ | Khi provider account bị xóa |
|---|---|---|---|
| Provider account | IdP bên ngoài | Tài khoản đăng nhập tại `id.example.org` | IdP quyết định trạng thái đăng nhập và danh tính nguồn |
| External identity mapping | Ứng dụng tin cậy | Cặp issuer + subject được liên kết với user nội bộ | Mapping cần được đánh giá, vô hiệu hóa hoặc gỡ theo policy |
| Local application account | Ứng dụng | Hồ sơ, cài đặt, quyền và dữ liệu của người dùng | Không tự động bị xóa chỉ vì provider account biến mất |
| Organization/tenant membership | Ứng dụng hoặc hệ thống quản trị tổ chức | Thành viên tenant `acme` với role `billing-admin` | Cần thu hồi riêng theo chính sách tổ chức |
| Resource ownership | Ứng dụng/nghiệp vụ | Chủ sở hữu workspace, project hoặc dữ liệu | Cần quy trình chuyển giao hoặc lưu giữ dữ liệu |

Xóa danh tính ở provider không nhất thiết đồng nghĩa phải xóa dữ liệu nghiệp vụ ở ứng dụng. Ngược lại, giữ hồ sơ cục bộ cũng không có nghĩa tiếp tục cho phép đăng nhập bằng external identity đã bị thu hồi. Cần tách các quyết định: chặn xác thực, thu hồi phiên, gỡ liên kết, giữ/xóa dữ liệu và chuyển quyền sở hữu.

## 2. Dùng `iss` và `sub` làm khóa liên kết

Với OIDC, `sub` là định danh subject do issuer cấp. Theo OIDC Core, giá trị này có tính duy nhất trong phạm vi issuer và không được tái cấp cho một End-User khác. Ứng dụng nên lưu khóa liên kết bằng cặp:

```text
external_identity_key = (issuer, subject)
```

Ví dụ:

```json
{
  "iss": "https://id.example.org",
  "sub": "00u8f1a2b3c4d5e6",
  "email": "linh@example.org",
  "email_verified": true
}
```

Trong ví dụ, ứng dụng dùng `(https://id.example.org, 00u8f1a2b3c4d5e6)` để tìm external identity mapping. Email có thể dùng để hiển thị hoặc hỗ trợ quy trình liên hệ, nhưng không thay thế khóa liên kết.

### Vì sao email không phải định danh ổn định?

- Người dùng có thể đổi email hoặc đổi domain.
- Email có thể được tái sử dụng sau khi tài khoản cũ bị xóa.
- Email alias hoặc địa chỉ chuyển tiếp có thể làm nhiều địa chỉ trỏ về cùng hộp thư.
- Một provider có thể không xác minh email hoặc có semantics `email_verified` khác nhau.
- Hai issuer độc lập có thể phát hành cùng một email cho hai danh tính khác nhau.
- Tên hiển thị và username thường có thể đổi hoặc trùng.

Không tự động liên kết tài khoản chỉ vì email trùng, kể cả khi claim `email_verified=true`. Claim này chỉ thể hiện trạng thái xác minh theo issuer và thời điểm provider phát hành token; nó không chứng minh hai external identity là cùng một người hoặc một email sẽ không được cấp lại trong tương lai.

### Public và pairwise subject

OIDC có thể sử dụng public subject identifier hoặc pairwise subject identifier. Với pairwise subject, cùng một người có thể nhận `sub` khác nhau ở các sector/client khác nhau để giảm khả năng liên kết hoạt động giữa các ứng dụng. Vì vậy, ứng dụng không được giả định `sub` giống nhau giữa mọi client hoặc tenant.

Khi thay client registration, sector identifier hoặc provider, subject có thể khác theo cấu hình. Nếu cần chuyển mapping, phải dùng quy trình migration có bằng chứng đáng tin cậy; không suy luận rằng hai `sub` khác nhau nhưng cùng email chắc chắn là một người.

## 3. Các tình huống tài khoản provider thay đổi

Từ góc nhìn ứng dụng, một số sự kiện khác nhau có thể trông giống nhau nếu chỉ quan sát đăng nhập thất bại. Cần phân biệt chúng vì tác động bảo mật và cách xử lý khác nhau.

| Tình huống | Dấu hiệu có thể gặp | Ý nghĩa cần xác minh |
|---|---|---|
| Tài khoản bị vô hiệu hóa | Provider từ chối đăng nhập hoặc phát sự kiện deprovisioning | Danh tính có thể còn tồn tại nhưng không được phép đăng nhập |
| Tài khoản bị xóa | Provider xóa subject hoặc ngừng cung cấp danh tính | External identity cũ không còn được sử dụng |
| Tài khoản bị khóa tạm thời | Login thất bại, trạng thái risk/locked | Có thể là biện pháp tạm thời; không tự xóa mapping |
| Email đổi | `email` khác, `sub` vẫn giữ nguyên | Có thể vẫn là cùng external identity; cập nhật thuộc tính theo policy |
| Email được cấp lại cho người khác | Email giống hồ sơ cũ nhưng `sub` khác | Danh tính mới; không tự gắn vào tài khoản cũ |
| Tài khoản được chuyển cho người khác | Provider hoặc tổ chức thay người kiểm soát credential | Có nguy cơ người mới kế thừa quyền cũ nếu app chỉ dựa vào mapping cũ |
| Tenant/domain chuyển chủ | Domain hoặc tổ chức quản trị thay đổi | Cần đánh giá membership, issuer, tenant và quyền quản trị |
| IdP migration | `iss`, `sub`, endpoint hoặc key thay đổi | Cần migration identity có kiểm chứng |
| Provider thu hồi consent | Token hoặc API access bị thu hồi | Có thể ảnh hưởng quyền truy cập provider API, không nhất thiết xóa local account |

Không suy ra trạng thái tài khoản chỉ từ một lỗi `login_required`, `invalid_grant` hoặc lỗi mạng. Cần dùng tín hiệu có thẩm quyền từ provider, SCIM/deprovisioning, admin event hoặc xác minh quản trị theo hợp đồng tích hợp.

## 4. Khi provider account bị xóa

Khi nhận được sự kiện đáng tin cậy rằng external account đã bị xóa, ứng dụng cần xử lý theo vòng đời tài khoản đã định nghĩa. Quy trình thường bao gồm:

1. Xác minh nguồn và tính toàn vẹn của sự kiện xóa/deprovisioning.
2. Xác định chính xác external identity bằng issuer + subject hoặc định danh provisioning đã được liên kết.
3. Chuyển external identity mapping sang trạng thái bị vô hiệu hóa/thu hồi; ngăn đăng nhập mới qua identity đó.
4. Thu hồi các phiên cục bộ gắn với identity hoặc đánh dấu cần xác thực lại theo policy.
5. Xử lý refresh token và provider API grant theo cơ chế revocation mà provider hỗ trợ.
6. Đánh giá access token đã phát hành: JWT tự chứa có thể còn hợp lệ đến `exp` nếu API không kiểm tra trạng thái trực tuyến.
7. Thu hồi membership/role/entitlement phụ thuộc vào tài khoản theo chính sách tổ chức.
8. Giữ hoặc xóa dữ liệu cục bộ theo retention, legal hold và quy tắc nghiệp vụ.
9. Nếu tài khoản sở hữu tài nguyên, đưa tài nguyên vào quy trình chuyển giao hoặc trạng thái không có owner.
10. Ghi audit event, thời điểm, nguồn, kết quả và các bước chưa hoàn tất.

```mermaid
flowchart TD
    A[Nhận sự kiện provider account deleted] --> B{Nguồn sự kiện đáng tin?}
    B -- Không --> C[Đưa vào kiểm tra; không tự động xóa mapping]
    B -- Có --> D[Resolve issuer + subject]
    D --> E[Disable external identity mapping]
    E --> F[Revoke local sessions và refresh grants theo policy]
    F --> G[Reconcile memberships, roles và entitlements]
    G --> H{Còn tài nguyên thuộc sở hữu?}
    H -- Có --> I[Chuyển giao/hold theo quy trình nghiệp vụ]
    H -- Không --> J[Áp dụng retention/deletion policy]
    I --> K[Audit và xác nhận hoàn tất]
    J --> K
```

### Không xóa dữ liệu cục bộ ngay lập tức

Một provider account bị xóa có thể là sự kiện nhân sự rời công ty, thay đổi nhà cung cấp hoặc thao tác nhầm. Dữ liệu cục bộ có thể cần được giữ để kiểm toán, hoàn tất giao dịch, chuyển owner hoặc đáp ứng nghĩa vụ lưu trữ. Tách thao tác **disable login**, **revoke access**, **transfer ownership** và **delete data** để tránh xóa không thể khôi phục ngoài ý muốn.

## 5. Tài khoản bị vô hiệu hóa khác với tài khoản bị xóa

Provider có thể hỗ trợ trạng thái disabled/suspended trước khi xóa. Nếu nhận được trạng thái này qua kênh quản trị đáng tin cậy, ứng dụng có thể chặn đăng nhập mới và thu hồi phiên theo mức độ rủi ro. Tuy nhiên, không nên giả định mọi IdP đều phát cùng một loại sự kiện hoặc cùng semantics.

Với provisioning qua SCIM, thuộc tính `active` thường biểu diễn trạng thái hoạt động của User resource. Deprovisioning có thể được biểu diễn bằng cập nhật `active=false` hoặc thao tác xóa theo triển khai và policy. Ứng dụng cần xác minh hành vi thực tế của provider, bao gồm retry, ordering, pagination, soft-delete và khả năng phục hồi.

Không coi một tài khoản tạm thời bị khóa do risk engine là đã bị xóa. Trạng thái cục bộ nên phân biệt `ACTIVE`, `SUSPENDED`, `DEPROVISIONED`, `DELETED` hoặc trạng thái tương đương để có thể khôi phục đúng quy trình mà không mở lại quyền cũ một cách vô điều kiện.

## 6. Khi tài khoản provider được chuyển cho người khác

Chuyển chủ có thể xảy ra theo nhiều cách: nhân viên bàn giao tài khoản công việc, tổ chức chuyển quyền quản trị tenant, email/domain được chuyển cho người mới, tài khoản dịch vụ đổi owner hoặc provider account bị tái sử dụng. Đây là tình huống nhạy cảm vì người mới có thể kế thừa credential hoặc danh tính mà ứng dụng đã liên kết với quyền cũ.

### Không chuyển danh tính cá nhân bằng cách đổi email

Nếu một tài khoản provider thực sự được chuyển từ người A sang người B, ứng dụng không nên coi đây là cùng một cá nhân. Danh tính của A và B phải được tách biệt. Người B cần được xác thực bằng identity riêng và được cấp quyền mới theo policy. Nếu provider vẫn giữ nguyên `sub` nhưng thay người kiểm soát credential, đây là một thay đổi ownership có tác động lớn; ứng dụng cần tín hiệu quản trị đáng tin cậy để thu hồi mapping cũ và yêu cầu quy trình cấp quyền lại.

Không có claim OIDC tiêu chuẩn nào bảo đảm rằng tài khoản provider không bao giờ được chuyển người kiểm soát trong thế giới thực. Quy tắc `sub` không tái cấp cho End-User khác là ràng buộc của issuer identifier; nó không thay thế quản trị tài khoản, xử lý compromise hoặc quy trình nhân sự.

### Chuyển quyền sở hữu tổ chức/tài nguyên

Chuyển owner của workspace, project, tenant hoặc tài nguyên nghiệp vụ là thao tác của ứng dụng. Nó không nên được thực hiện bằng cách đổi `sub` trong bản ghi hoặc thay email owner. Quy trình cần:

- Xác thực người yêu cầu chuyển giao và kiểm tra quyền quản trị.
- Xác định tài nguyên, phạm vi và quyền sẽ chuyển.
- Xác minh người nhận bằng tài khoản độc lập đang hoạt động.
- Yêu cầu phê duyệt bổ sung/step-up authentication cho tài nguyên nhạy cảm.
- Xác định quyền nào được chuyển, quyền nào phải cấp lại và quyền nào phải thu hồi.
- Ghi audit người chuyển, người nhận, tài nguyên, thời điểm và phê duyệt.
- Có quy trình rollback hoặc xử lý tranh chấp theo policy.

Không chuyển nguyên refresh token, session cookie, private key hoặc credential của người cũ cho người nhận. Người nhận phải có phiên và credential riêng.

## 7. Email được cấp lại hoặc domain đổi chủ

Một rủi ro phổ biến là tổ chức tái sử dụng địa chỉ email của nhân viên đã nghỉ việc. Ví dụ `alex@company.example` từng thuộc nhân viên A, sau đó được cấp cho nhân viên B. Nếu ứng dụng tự động liên kết tài khoản dựa trên email, B có thể truy cập hồ sơ, dữ liệu hoặc quyền của A.

Biện pháp:

- Dùng `(iss, sub)` làm external identity key.
- Không tự động link hoặc merge local account chỉ dựa trên email trùng.
- Kiểm tra `email_verified` khi dùng email cho liên lạc, nhưng không coi nó là bằng chứng account ownership liên tục.
- Khi email đổi nhưng `sub` không đổi, cập nhật thuộc tính theo policy và audit.
- Khi `sub` đổi, yêu cầu quy trình link/migration có bằng chứng bổ sung.
- Domain verification phải gắn với tổ chức/tenant hiện tại, không chỉ với chuỗi domain.
- Khi domain được chuyển chủ, rà soát tenant ownership, domain claim và quyền admin.
- Tách account recovery khỏi email-only verification đối với tài khoản có quyền cao.

Nếu một người mất quyền kiểm soát email cũ, ứng dụng vẫn cần có quy trình cập nhật email dựa trên xác thực tài khoản hiện tại hoặc quy trình hỗ trợ được kiểm soát. Không dùng email mới làm căn cứ tự động gộp hai external identity.

## 8. Provider migration: issuer hoặc subject thay đổi

Khi tổ chức chuyển từ IdP cũ sang IdP mới, `iss` chắc chắn có thể đổi; `sub` cũng có thể đổi vì namespace định danh khác. Nếu ứng dụng chỉ lưu email, việc migration có thể vô tình gộp hai danh tính hoặc làm người dùng mất quyền.

Quy trình migration nên có:

1. Kiểm kê mapping hiện tại theo issuer + subject.
2. Xác định nguồn danh tính cũ và mới, tenant, client registration và subject type.
3. Lấy mapping chính thức từ admin export, provisioning feed có xác thực hoặc quy trình xác minh danh tính được phê duyệt.
4. Không dùng email đơn lẻ để nối subject cũ với subject mới.
5. Xác minh người dùng hoặc admin có quyền yêu cầu migration.
6. Tạo mapping mới có trạng thái `PENDING` trước khi chuyển hoạt động.
7. Kiểm thử đăng nhập, authorization, audit, logout, token revocation và account recovery.
8. Chuyển mapping theo đợt; theo dõi duplicate, orphan và account collision.
9. Thu hồi mapping/credential cũ khi migration hoàn tất.
10. Giữ audit và phương án rollback có giới hạn thời gian.

Nếu provider hỗ trợ subject migration assertion hoặc cơ chế liên kết được xác thực, chỉ sử dụng theo đặc tả và kiểm tra issuer/audience/signature/expiry. Không tự tạo bảng CSV email-to-email rồi coi đó là bằng chứng đủ mạnh cho mọi tài khoản, đặc biệt là admin và tài khoản tài chính.

## 9. Liên kết lại tài khoản một cách an toàn

Người dùng có thể muốn liên kết provider mới sau khi tài khoản cũ bị xóa hoặc khi chuyển tổ chức. Đây là một hành động bảo mật nhạy cảm vì nó thay đổi cách truy cập vào local account.

Một quy trình an toàn thường gồm:

1. Người dùng xác thực vào local account hiện có bằng một phương thức còn tin cậy.
2. Với thao tác nhạy cảm, yêu cầu step-up authentication hoặc xác nhận bổ sung.
3. Người dùng bắt đầu OIDC flow mới đến provider mới bằng Authorization Code + PKCE (nếu client là public).
4. Ứng dụng xác minh issuer, chữ ký, audience, nonce và các claim OIDC.
5. Ứng dụng xác định external identity mới bằng `(iss, sub)`.
6. Kiểm tra identity mới chưa được liên kết với local account khác.
7. Yêu cầu xác nhận rõ việc link và hiển thị provider/identity phù hợp mà không lộ dữ liệu nhạy cảm.
8. Tạo mapping mới ở trạng thái active theo policy.
9. Thu hồi hoặc đánh dấu mapping cũ đã retired; không xóa audit history.
10. Gửi thông báo bảo mật và ghi audit event.

Nếu người dùng không còn phương thức truy cập local account cũ, dùng quy trình account recovery có xác minh mạnh và kiểm tra chống social engineering. Bộ phận hỗ trợ không nên chỉ dựa vào email mới, tên hiển thị hoặc thông tin dễ đoán để đổi external identity.

### Không tự động link trong lúc đăng nhập

Nếu một external identity chưa từng thấy đăng nhập nhưng có email trùng với local account, không tự động gắn nó vào hồ sơ đó. Hãy yêu cầu người dùng đăng nhập vào local account hiện tại và thực hiện quy trình link rõ ràng, hoặc áp dụng quy trình admin-managed mapping đã được phê duyệt.

## 10. State model cho external identity mapping

Ứng dụng nên quản lý trạng thái mapping thay vì chỉ có một bản ghi không phân biệt vòng đời.

| Trạng thái | Ý nghĩa | Đăng nhập bằng identity này? |
|---|---|---|
| `PENDING` | Đang chờ xác minh/link | Không |
| `ACTIVE` | Mapping đã xác minh và được phép dùng | Có, nếu local account và policy cũng active |
| `SUSPENDED` | Tạm dừng do risk, admin hoặc provider signal | Không |
| `DEPROVISIONED` | Provider/organization đã thu hồi quyền sử dụng | Không |
| `REVOKED` | Mapping bị thu hồi chủ động | Không |
| `REPLACED` | Đã thay bằng identity mới qua migration/link có kiểm soát | Không |
| `DELETED` | Mapping đã bị xóa theo retention policy | Không |

Các tên trạng thái là mô hình gợi ý, không phải chuẩn OIDC/SCIM bắt buộc. Hệ thống có thể dùng enum khác nhưng phải phân biệt được trạng thái tạm thời, thu hồi, thay thế và xóa vĩnh viễn.

Ví dụ chuyển trạng thái:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: xác minh và link thành công
    PENDING --> REVOKED: xác minh thất bại/hủy
    ACTIVE --> SUSPENDED: risk/admin hold
    ACTIVE --> DEPROVISIONED: provider disable/delete
    ACTIVE --> REVOKED: user/admin unlink
    SUSPENDED --> ACTIVE: phục hồi có phê duyệt
    SUSPENDED --> REVOKED: xác nhận compromise
    DEPROVISIONED --> REPLACED: link identity mới đã xác minh
    DEPROVISIONED --> DELETED: hết retention
    REVOKED --> DELETED: hết retention
    REPLACED --> DELETED: hết retention
```

Không tự động chuyển `DEPROVISIONED` về `ACTIVE` chỉ vì provider lại cho phép đăng nhập. Cần xác minh đây là cùng identity, cùng chủ thể và tổ chức còn cho phép truy cập. Nếu tài khoản đã được chuyển cho người khác hoặc mapping bị thu hồi vì compromise, cần identity mới và quy trình link riêng.

## 11. Thu hồi phiên, refresh token và access token

Khi provider account bị xóa hoặc chuyển chủ, ứng dụng cần xem xét mọi credential liên quan:

| Credential | Hành động thường cần cân nhắc | Giới hạn |
|---|---|---|
| Local session cookie | Thu hồi session server-side, xóa cookie ở browser | Cookie đã bị sao chép cần bị vô hiệu hóa ở server |
| Refresh token | Gọi revocation endpoint hoặc đánh dấu grant/token family bị thu hồi | Phụ thuộc provider hỗ trợ và semantics revocation |
| Access token opaque | Introspection hoặc trạng thái AS có thể cho biết token không còn active | Cache introspection có thể tạo độ trễ |
| Access token JWT | Denylist/status check nếu có; giảm lifetime; thu hồi key chỉ trong tình huống thích hợp | JWT tự chứa có thể tiếp tục hợp lệ đến `exp` nếu API chỉ kiểm tra chữ ký/claim |
| OP session | Dùng logout protocol/event nếu provider hỗ trợ | Logout không đồng nghĩa xóa local data hoặc deprovisioning |
| API key/service credential | Rotate/revoke nếu credential thuộc tài khoản hoặc workload bị chuyển chủ | Cần phân biệt credential cá nhân với credential service |

Không giả định việc xóa provider account tự động thu hồi mọi token đã cấp. Cũng không giả định RP-initiated logout hoặc back-channel logout là tín hiệu xóa tài khoản. Logout chủ yếu xử lý phiên; deprovisioning xử lý quyền sử dụng danh tính/tài khoản.

### Token đã cấp trước thời điểm xóa

Một JWT access token được ký có thể được resource server chấp nhận đến khi hết hạn nếu API chỉ xác minh chữ ký và claim thời gian. Nếu cần chặn nhanh, kiến trúc có thể dùng access token lifetime ngắn, introspection, denylist theo `jti`, kiểm tra account/session version hoặc một cơ chế event-driven authorization state. Mỗi lựa chọn có chi phí về latency, availability và consistency.

Không thu hồi signing key của cả issuer chỉ vì một user bị xóa; thao tác đó có thể làm hỏng mọi token của các user khác. Chỉ xử lý signing key khi có sự cố key compromise hoặc theo quy trình key rotation của issuer.

## 12. SCIM và sự kiện deprovisioning

Trong môi trường doanh nghiệp, System for Cross-domain Identity Management (SCIM) có thể được dùng để đồng bộ vòng đời user và group giữa hệ thống quản trị danh tính với ứng dụng. SCIM 2.0 định nghĩa User/Group resource và thao tác provisioning qua HTTP.

Một quy trình thường gặp:

- HR hoặc directory đánh dấu nhân viên inactive.
- Identity governance/IdP gửi cập nhật SCIM đến ứng dụng.
- Ứng dụng xác minh nguồn request, quyền client và tính hợp lệ của payload.
- Ứng dụng chuyển local account/membership sang suspended hoặc deprovisioned.
- Phiên và quyền được thu hồi theo policy.
- Các tài nguyên do user sở hữu được chuyển giao hoặc giữ ở trạng thái hold.

### `active=false` và DELETE

SCIM User có thuộc tính `active` để biểu diễn trạng thái hoạt động. Tùy policy và triển khai, deprovisioning có thể dùng PATCH/PUT đặt `active=false` hoặc thao tác DELETE. Không được giả định mọi provider dùng cùng cách, cùng thứ tự hoặc cùng khả năng khôi phục.

Ứng dụng cần kiểm tra:

- SCIM endpoint có yêu cầu xác thực mạnh và TLS không.
- Client có quyền chỉ trên tenant/resource được phép không.
- Có xử lý event trùng lặp và retry idempotent không.
- Có xử lý event đến sai thứ tự hoặc đến muộn không.
- Có hỗ trợ reconciliation định kỳ để phát hiện sự kiện bị mất không.
- Có lưu external SCIM ID riêng với OIDC `sub` không.
- Có audit actor, operation, resource, thời điểm và kết quả không.

SCIM ID và OIDC `sub` là hai định danh ở hai giao thức khác nhau. Có thể lưu mapping giữa chúng nếu provider contract xác định rõ, nhưng không tự coi chúng là cùng một giá trị hoặc cùng namespace.

## 13. Chuyển giao tài nguyên khi owner rời đi

Provider account bị xóa có thể khiến ứng dụng không còn người sở hữu hợp lệ cho workspace, project, tenant hoặc tài liệu. Xóa local user ngay có thể làm mất khả năng quản trị và audit. Thay vào đó, ứng dụng cần một quy trình ownership transfer.

Các bước đề xuất:

1. Liệt kê tài nguyên do user sở hữu hoặc quản trị.
2. Phân loại tài nguyên: cá nhân, tổ chức, pháp lý, tài chính hoặc chia sẻ.
3. Xác định policy mặc định khi owner không còn active: hold, owner dự phòng hoặc chuyển cho admin.
4. Xác minh người nhận có quyền nhận và đã active trong đúng tenant.
5. Chuyển ownership bằng thao tác nghiệp vụ riêng, không sửa subject trong lịch sử.
6. Rà soát membership, API credential, webhook, automation và service account do user tạo.
7. Thu hồi credential cá nhân và rotate secret dùng chung nếu có nguy cơ lộ.
8. Giữ audit trail thể hiện owner cũ, owner mới, approver và lý do.
9. Thông báo cho các bên liên quan theo policy.
10. Xác nhận không còn resource/credential orphan.

Không tự động chuyển mọi tài nguyên cho người có cùng email domain hoặc người đầu tiên trong danh sách admin. Owner mới phải được chọn theo quy tắc quản trị và có phê duyệt phù hợp.

## 14. Tài khoản dịch vụ và chuyển owner

Service account/workload identity khác tài khoản người dùng. Một workload có thể được tạo bởi nhân viên A nhưng cần tiếp tục hoạt động khi A rời tổ chức. Không nên gắn vòng đời service credential trực tiếp với tài khoản cá nhân của người tạo.

Thực hành:

- Gán owner là team hoặc nhóm vận hành có trách nhiệm, không chỉ một cá nhân.
- Quản lý credential trong KMS/HSM/secret manager, không trong tài khoản cá nhân.
- Dùng client registration riêng cho workload và scope/audience tối thiểu.
- Duy trì ít nhất hai người/nhóm có quyền vận hành theo quy tắc kiểm soát nội bộ.
- Khi owner cá nhân rời đi, thu hồi quyền quản trị của họ nhưng không xóa workload trước khi xác định dependency.
- Rotate secret/key nếu người cũ từng có khả năng truy cập credential hoặc thiết bị chứa khóa.
- Audit mọi lần thay đổi owner, credential, redirect URI, grant và scope.
- Định kỳ xác nhận service account còn cần thiết, có owner và có mục đích rõ ràng.

Không chuyển private key hoặc client secret từ cá nhân cũ sang cá nhân mới. Hãy tạo hoặc rotate credential trong hệ thống quản lý khóa, sau đó cập nhật workload theo quy trình triển khai.

## 15. Account recovery và khiếu nại quyền sở hữu

Khi người dùng báo mất quyền truy cập provider account, ứng dụng cần phân biệt:

- Người dùng thực sự mất tài khoản do provider xóa/khóa.
- Người dùng bị mất quyền kiểm soát email hoặc thiết bị.
- Tài khoản bị takeover.
- Provider migration làm issuer/subject thay đổi.
- Một người khác đang kiểm soát tài khoản được liên kết.
- Người dùng muốn liên kết một provider mới.

Quy trình recovery cần dựa trên bằng chứng độc lập với credential đã mất. Tùy mức độ nhạy cảm, có thể yêu cầu xác minh qua phương thức đã đăng ký trước, admin approval, identity proofing hoặc quy trình hỗ trợ có kiểm soát. Không cho nhân viên hỗ trợ đổi `sub`/external identity chỉ dựa vào email, tên hoặc ảnh chụp màn hình không thể xác minh.

Với tài khoản quản trị, tài chính hoặc dữ liệu nhạy cảm, cần step-up authentication, dual control hoặc phê duyệt từ nhiều vai trò. Mọi thao tác link/unlink/recovery phải có audit và thông báo cho kênh liên hệ đã xác minh trước đó nếu có thể.

## 16. Quyền riêng tư và giảm thiểu dữ liệu

Khi provider account bị xóa, ứng dụng nên rà soát dữ liệu cá nhân đã nhận qua OIDC/UserInfo hoặc provisioning. Chỉ giữ dữ liệu cần thiết cho mục đích hợp pháp, vận hành và audit.

- Không lưu toàn bộ ID token hoặc UserInfo response nếu chỉ cần một số claim.
- Lưu external identity key và thuộc tính tối thiểu cần cho liên kết.
- Phân biệt dữ liệu hồ sơ, dữ liệu xác thực, audit log và dữ liệu nghiệp vụ.
- Có chính sách retention cho mapping đã revoked/replaced.
- Có quy trình xóa hoặc ẩn danh dữ liệu khi hết mục đích lưu trữ và không có legal hold.
- Không dùng email/phone để theo dõi người dùng qua provider khác ngoài mục đích đã công bố.
- Hạn chế claim trong access token; không phát tán PII đến mọi API nếu API không cần.
- Ghi audit sự kiện xóa/chuyển chủ mà không lưu token hoặc credential.

Quyền yêu cầu xóa dữ liệu và nghĩa vụ giữ audit/transaction record có thể khác nhau theo luật và hợp đồng. Ứng dụng cần policy được tổ chức phê duyệt; không tự động xóa toàn bộ lịch sử chỉ vì IdP xóa tài khoản.

## 17. Xử lý sự kiện và đồng bộ nhất quán

Sự kiện deprovisioning có thể được gửi lặp lại, đến trễ hoặc không theo thứ tự. Một hệ thống an toàn cần thiết kế xử lý idempotent và reconciliation.

### Idempotency

Nếu cùng một sự kiện disable/delete được gửi nhiều lần, xử lý lặp không được tạo trạng thái không nhất quán hoặc chuyển ownership nhiều lần. Dùng event ID, resource version hoặc một idempotency key theo hợp đồng nguồn.

### Ordering và stale event

Một event `active=true` cũ có thể đến sau event `active=false` mới. Nếu chỉ áp dụng theo thứ tự nhận, ứng dụng có thể vô tình mở lại tài khoản đã bị deprovision. Dùng version, timestamp tin cậy hoặc sequence number của nguồn; từ chối event cũ hơn trạng thái đã xử lý. Không dùng timestamp client không đáng tin để quyết định thứ tự.

### Reconciliation

Định kỳ so sánh danh sách user/group/membership từ nguồn authoritative với trạng thái cục bộ. Reconciliation giúp phát hiện event bị mất, mapping orphan hoặc quyền còn tồn tại sau khi provider account bị xóa. Quá trình phải có rate limit, pagination, checkpoint và audit.

### Fail-safe

Nếu không thể xác minh sự kiện, không xóa mapping hoặc dữ liệu không thể phục hồi chỉ dựa trên payload không tin cậy. Với tài khoản có rủi ro cao, có thể tạm suspend hoặc yêu cầu xác minh quản trị. Cần cân bằng availability và security bằng policy rõ ràng, không tự động mở lại quyền khi nguồn trạng thái không rõ.

## 18. Ví dụ dữ liệu mapping và audit

Một mô hình dữ liệu khái niệm có thể lưu external identity riêng với local account:

```json
{
  "local_account_id": "acct-10027",
  "external_identity": {
    "issuer": "https://id.example.org",
    "subject": "00u8f1a2b3c4d5e6",
    "provider": "enterprise-idp",
    "status": "DEPROVISIONED",
    "linked_at": "2025-08-12T09:30:00Z",
    "revoked_at": "2026-12-04T10:00:00Z"
  },
  "local_account_status": "REVIEW_REQUIRED"
}
```

Đây là ví dụ minh họa. Có thể có nhiều external identity liên kết với một local account theo policy, nhưng cần unique constraint cho `(issuer, subject)` và kiểm tra một external identity không được liên kết đồng thời với nhiều local account trái phép.

Audit event có thể ghi:

```json
{
  "event_type": "external_identity.deprovisioned",
  "issuer": "https://id.example.org",
  "subject_fingerprint": "sha256:REDACTED_FINGERPRINT",
  "local_account_id": "acct-10027",
  "source": "scim-provisioning-client",
  "reason": "provider_user_inactive",
  "occurred_at": "2026-12-04T10:00:00Z",
  "processed_at": "2026-12-04T10:00:02Z",
  "result": "sessions_revoked_memberships_reviewed"
}
```

Không ghi access token, refresh token, ID token, session cookie hoặc raw SCIM bearer credential vào audit. Nếu cần liên kết sự kiện với subject, dùng định danh được bảo vệ theo chính sách log và quyền riêng tư.

## 19. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng email làm khóa liên kết | Người nhận email được cấp lại có thể vào tài khoản cũ | Dùng `(iss, sub)`; email chỉ là thuộc tính |
| Tự động link khi email trùng | Account takeover/cross-provider account merge | Yêu cầu xác thực local account và link flow rõ ràng |
| Coi provider logout là account deletion | Local account/membership có thể bị xóa sai | Phân biệt logout, revoke consent, disable và delete |
| Coi xóa IdP account tự thu hồi JWT | Token cũ có thể còn hiệu lực đến `exp` | Token lifetime ngắn, introspection/status hoặc denylist phù hợp |
| Chỉ xóa local user record | Mất audit và orphan tài nguyên | Tách disable login, revoke access, ownership transfer và retention |
| Không xử lý refresh token | Client vẫn có thể xin access token mới | Revoke grant/token family và phát hiện reuse theo khả năng provider |
| Tự đổi `sub` khi email đổi | Gắn nhầm hai danh tính | Giữ mapping ổn định; migration có xác minh |
| Cho rằng `sub` giống nhau giữa mọi client | Pairwise subject có thể khác | Xét issuer, client/sector và provider configuration |
| Tin SCIM event không xác thực | Attacker có thể disable hoặc chiếm tài khoản | Xác thực client, TLS, authorization và audit |
| Xử lý event không idempotent | Retry tạo trạng thái sai hoặc chuyển owner lặp | Event ID/version và thao tác idempotent |
| Event cũ mở lại account | Quyền đã thu hồi được khôi phục | Kiểm tra version/sequence và reconciliation |
| Chuyển private key/service secret cho owner mới | Credential cũ có thể bị lạm dụng | Rotate credential qua KMS/secret manager |
| Xóa tài nguyên khi owner rời đi | Mất dữ liệu và audit | Ownership transfer/hold theo policy |
| Hỗ trợ đổi identity chỉ bằng email | Social engineering và account takeover | Recovery có xác minh mạnh, dual control khi cần |

## 20. Checklist triển khai

- External identity được khóa bằng cặp `(iss, sub)` thay vì email/username chưa ổn định?
- Ứng dụng hiểu public/pairwise subject và không giả định `sub` giống nhau giữa client?
- Provider account disabled, deleted, locked và transferred có trạng thái xử lý riêng?
- Sự kiện deprovisioning có nguồn xác thực, tenant binding và audit không?
- SCIM `active=false`/DELETE được xử lý theo semantics provider đã xác minh?
- Event trùng lặp, sai thứ tự, đến muộn và mất event có được xử lý idempotent/reconciliation không?
- Khi external identity bị thu hồi, mapping có bị disable và login mới bị chặn không?
- Local session, refresh grant, membership và entitlement có được xử lý riêng theo policy không?
- Có hiểu rõ access token JWT có thể còn hiệu lực đến `exp` không?
- Có quy trình liên kết lại provider mới dựa trên xác thực local account và bằng chứng đáng tin cậy không?
- Không tự động merge account chỉ vì email trùng hoặc `email_verified=true`?
- Provider migration có mapping subject cũ/mới được phê duyệt và audit không?
- Chuyển owner tài nguyên có xác minh người nhận, scope chuyển giao và approval không?
- Service account có owner theo team, credential độc lập và quy trình rotate không?
- Recovery cho tài khoản nhạy cảm có step-up/dual control không?
- Retention và deletion policy có phân biệt dữ liệu nghiệp vụ, identity mapping và audit không?
- Log không chứa token, cookie, secret hoặc SCIM credential thô?
- Có kiểm thử email reassignment, issuer change, subject change, stale event và token còn hiệu lực sau deprovisioning không?

## 21. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** semantics của `iss`, `sub`, public/pairwise subject identifier, ID token và UserInfo.
- **System for Cross-domain Identity Management (SCIM) 2.0 – RFC 7643:** User/Group resource, thuộc tính `active` và schema provisioning.
- **SCIM Protocol – RFC 7644:** thao tác tạo, cập nhật, tìm kiếm và xóa resource SCIM.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi refresh token và access token tại authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token tại resource server.
- **OpenID Connect Back-Channel Logout 1.0:** thông báo logout từ OP đến relying party theo cơ chế back-channel.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** bảo vệ token, client và vòng đời authorization.

Provider account bị xóa hoặc chuyển chủ phải được xử lý như một sự kiện vòng đời danh tính. Dùng issuer và subject để nhận diện external identity; không dùng email làm khóa liên kết; thu hồi mapping, phiên và grant theo policy; giữ hoặc chuyển giao dữ liệu cục bộ qua quy trình riêng. Khi provider migration hoặc liên kết lại tài khoản, cần bằng chứng đáng tin cậy, kiểm tra xung đột và audit để người mới không kế thừa quyền của người cũ.
