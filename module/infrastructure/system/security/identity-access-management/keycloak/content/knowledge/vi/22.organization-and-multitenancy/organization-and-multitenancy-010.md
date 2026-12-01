# Di trú hoặc xóa tổ chức cùng dữ liệu liên quan

Một organization trong Keycloak thường gắn với tenant của sản phẩm, nhưng nó không chứa toàn bộ dữ liệu tenant. Thành viên, nhóm, IdP và cấu hình danh tính có thể nằm ở Keycloak; khóa học, tài liệu, thanh toán, job, cache và audit nằm ở nhiều hệ thống khác.

Vì vậy, di trú hoặc xóa tổ chức là một quy trình quản lý vòng đời nhiều hệ thống. Một lệnh xóa thành công ở Keycloak chưa chứng minh toàn bộ dữ liệu đã được xử lý. Ngược lại, xóa dữ liệu nghiệp vụ trước khi hiểu vòng đời danh tính có thể làm mất tài khoản vẫn cần dùng ở tổ chức khác.

Bài học tham chiếu Organizations trong Keycloak 26.8.2 và sử dụng tenant Acme làm ví dụ. Đối chiếu phiên bản trước khi triển khai; nội dung áp dụng đa nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Xác định đúng thao tác cần làm

Những yêu cầu sau có phạm vi khác nhau:

| Yêu cầu | Bản chất |
|---|---|
| Đổi tên hiển thị tổ chức | Sửa metadata, có thể không cần chuyển danh tính hoặc dữ liệu |
| Tạm ngừng khách hàng | Chặn sử dụng theo chính sách, vẫn giữ khả năng phục hồi |
| Di trú sang organization khác cùng realm | Chuyển quan hệ, cấu hình và mapping tổ chức |
| Di trú sang realm hoặc deployment khác | Có thể thay issuer, user ID, client, phiên và nguồn tin cậy |
| Hợp nhất hai tenant | Ngoài danh tính còn có xung đột dữ liệu, quyền và ownership nghiệp vụ |
| Xóa tổ chức kết thúc vòng đời | Xử lý danh tính, dữ liệu và tích hợp theo phạm vi đã xác định |

Không dùng xóa organization như một cách tạm khóa thuê bao nếu mục tiêu thực tế cần giữ tài khoản và cấu hình. Cũng không dùng export/import toàn realm để xử lý một tenant mà chưa phân tích ảnh hưởng đến những tenant còn lại.

Theo tài liệu phiên bản tham chiếu, alias tổ chức có những ràng buộc riêng và không phải trường đổi tùy ý sau khi tạo. Nếu yêu cầu chỉ là đổi thương hiệu, cần phân biệt tên hiển thị với alias và ID dùng trong tích hợp.

## 2. Hiểu tác động xóa của Keycloak trước khi lên kế hoạch

Theo Keycloak 26.8.2, xóa organization loại bỏ dữ liệu gắn với tổ chức trong mô hình đó, bao gồm thành viên managed. User unmanaged và IdP vẫn tồn tại trong realm; IdP được bỏ liên kết với tổ chức bị xóa nhưng các liên kết tổ chức khác vẫn có thể hoạt động. Xem [Deleting an organization](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_an_organization).

Điểm quan trọng nhất là vòng đời thành viên:

- **Managed:** tài khoản bị ràng buộc với organization; gỡ membership hoặc xóa organization có thể xóa user realm theo mô hình này.
- **Unmanaged:** tài khoản có thể tồn tại độc lập; gỡ quan hệ tổ chức không đồng nghĩa xóa user.

Không coi một user là “chỉ thuộc Acme” chỉ vì đang được xem từ màn hình Members của Acme. Cần kiểm tra mọi membership, liên kết bên ngoài và tham chiếu nghiệp vụ có liên quan.

### 2.1. Đổi membership type không phải thay đổi hiển thị

Keycloak 26.8.2 có API thay đổi membership type. Chuyển từ managed sang unmanaged giúp tài khoản tồn tại độc lập hơn với quan hệ tổ chức, nhưng user vốn được tạo qua IdP có thể không có credential local để đăng nhập. [Tài liệu managed/unmanaged members](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managed_unmanaged_members_) mô tả tác động này.

Nếu quy trình di trú cần thay loại membership, phải xác định rõ cách đăng nhập và quyền sau thay đổi, rồi kiểm chứng trước. Không áp dụng hàng loạt như một bước “sửa cờ” không có hệ quả bảo mật.

### 2.2. IdP bên ngoài và dữ liệu nghiệp vụ là các phạm vi khác

Xóa organization không tự xóa tài khoản tại hệ thống IdP doanh nghiệp. Nó cũng không tự xóa bản ghi khóa học, tệp hoặc hóa đơn trong database ứng dụng.

Nếu cần xử lý cả các hệ thống đó, phải có thao tác và chủ sở hữu thực hiện riêng. Không suy ra quyền làm việc với IdP ngoài hoặc kho dữ liệu khác chỉ từ quyền xóa organization trong Keycloak.

## 3. Lập inventory và bản đồ phụ thuộc

Trước di trú hoặc xóa, lập một inventory có phạm vi chính xác:

| Nhóm | Dữ liệu cần thống kê |
|---|---|
| Organization | Realm, organization ID, alias, tên, trạng thái, thuộc tính |
| Domain và routing | Domain, IdP được route tới, auto-redirect và các phụ thuộc |
| Thành viên | User ID, loại managed/unmanaged, membership ở tổ chức khác |
| Nhóm và quyền | Group hierarchy, role mapping, quyền quản trị và entitlement ứng dụng |
| IdP | Provider ở realm, các liên kết dùng chung, auto-membership, mapper liên quan |
| Onboarding | Invitation còn hiệu lực, luồng tự gia nhập, nguồn đồng bộ |
| Token và phiên | Các client dùng organization scope, thời hạn, cache và cơ chế thu hồi |
| Dữ liệu sản phẩm | Bản ghi tenant, nội dung, tài liệu, tệp, search index, báo cáo |
| Bất đồng bộ | Job, queue, webhook, lịch chạy và sự kiện chờ xử lý |
| Phục hồi | Backup, bản sao, mapping và dữ liệu cần giữ theo chính sách đã xác định |

Inventory phải phân biệt dữ liệu riêng Acme với tài nguyên dùng chung. Một IdP có thể phục vụ nhiều tổ chức; một user có thể có quyền tại Globex; một role hoặc client ở realm không phải tài nguyên chỉ của Acme.

Một truy vấn chỉ trả trang đầu tiên không đủ làm inventory. Khi dùng API, xử lý phân trang và đối chiếu tổng số; nếu dữ liệu còn thay đổi, cần mốc chụp hoặc cơ chế bắt thay đổi tiếp theo.

## 4. Dùng tenant ID nghiệp vụ ổn định và mapping tường minh

Không nên lấy tên hiển thị organization làm khóa dữ liệu cốt lõi. Khi chuyển tổ chức hoặc realm, giữ tenant ID của sản phẩm ổn định nếu ý nghĩa tenant không đổi, rồi cập nhật mapping danh tính.

Ví dụ một bản đồ di trú:

```text
Business tenant: tenant-acme-001
Source:
    issuer: https://identity.example.org/realms/learning-b2b
    organization_id: org-source-41
Target:
    issuer: https://identity.example.org/realms/acme-dedicated
    organization_id: org-target-82 (nếu mô hình đích dùng organization)
```

Những định danh khác cũng có thể cần mapping:

```text
source (issuer, subject) -> target (issuer, subject)
source organization ID -> target organization ID
source group ID -> target group ID
source role/client reference -> target reference
source resource mapping -> target mapping
```

Không giả định tạo lại cùng tên sẽ giữ nguyên ID. Không tự ghép user chỉ vì email trùng: email có thể đổi, được tái cấp hoặc không đủ bằng chứng cho liên kết tài khoản.

Với di trú cùng realm, user ID có thể được giữ nếu quy trình dùng lại đúng user hiện có. Với di trú sang realm khác, cặp issuer/subject phải được xem như một không gian danh tính mới cho đến khi được ánh xạ và xác minh đúng.

## 5. Export phục vụ di trú không tự là backup đầy đủ

Cần tách hai mục tiêu:

- **Gói di trú:** dữ liệu và cấu hình cần để tạo đích mong muốn.
- **Khả năng phục hồi:** phương án khôi phục khi thao tác sai hoặc một hệ thống hỏng.

Một phản hồi Admin REST API hoặc partial export có thể không chứa mọi credential, khóa, phiên hoặc dữ liệu dùng chung cần để phục hồi. Không nhận một giá trị secret đã che rồi xem đó là credential có thể dùng để tạo lại tích hợp.

Keycloak nêu rõ import/export có giới hạn khi dùng làm cơ chế backup/restore. Xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Phương án phục hồi cần xem cơ sở dữ liệu, cấu hình chạy, hệ thống quản lý bí mật, khóa và những phụ thuộc triển khai liên quan. Backup phải được bảo vệ, có phạm vi và được thử phục hồi theo cách phù hợp với hệ thống.

### 5.1. Không khôi phục toàn bộ hệ thống để sửa một tenant một cách mù quáng

Nếu database Keycloak chứa nhiều tenant, khôi phục toàn database về hôm qua có thể làm mất thay đổi hợp lệ của những tenant khác. Đó không phải một rollback riêng Acme.

Một cách phục hồi có thể cần dựng bản sao cô lập, đối chiếu dữ liệu rồi thực hiện quy trình khôi phục được hỗ trợ vào hệ thống đang chạy. Cách cụ thể phụ thuộc phiên bản và kiến trúc; không chỉnh trực tiếp các bảng nội bộ như một API di trú không chính thức.

## 6. Di trú: chuẩn bị đích trước khi chuyển nguồn có thẩm quyền

Quy trình khái niệm:

```mermaid
flowchart LR
    I[Inventory và mapping] --> T[Tạo cấu hình đích]
    T --> C[Sao chép có kiểm soát]
    C --> D[Đồng bộ phần thay đổi / khóa cửa sổ ghi]
    D --> V[Đối chiếu danh tính, quyền và dữ liệu]
    V --> S[Chuyển nguồn có thẩm quyền]
    S --> M[Theo dõi và xử lý sai lệch]
    M --> R[Ngừng nguồn cũ khi đủ điều kiện]
```

Đây là quy trình ứng dụng phải điều phối, không phải một transaction di trú nhiều hệ thống có sẵn chỉ bằng một lệnh Keycloak.

### 6.1. Tạo cấu hình đích

Đích cần có những thành phần thực sự cần thiết: organization hoặc realm, client, mapper, flow, role/group và IdP phù hợp. Không sao chép mọi đối tượng dùng chung của nguồn chỉ vì chúng xuất hiện trong export.

Nếu broker sang IdP ngoài có callback đổi do realm/hostname thay đổi, cập nhật client registration ngoài theo kế hoạch. Credential và trust configuration phải được cung cấp bằng quy trình hợp lệ, không lấy từ một JSON đã che secret.

Nếu đích tiếp tục dùng Organizations, kiểm tra khả năng group, mapper và admin permission đúng với phiên bản đích. Một group có cùng path không tự là cùng group ID hoặc cùng phạm vi quyền.

### 6.2. Domain không thể được nhân đôi tùy ý

Trong một realm, domain tổ chức có ràng buộc duy nhất giữa các organization theo mô hình Keycloak. Vì vậy không mặc định có thể gán cùng domain nguồn và đích trong suốt giai đoạn song song.

Cần thiết kế thời điểm chuyển domain/routing và trải nghiệm onboarding trong khoảng chuyển tiếp. Nếu dùng đường đăng nhập tạm, nó vẫn phải được ràng buộc và kiểm chứng đúng tổ chức, không bỏ điều kiện membership để vượt qua xung đột domain.

### 6.3. Sao chép membership và quyền theo mapping

Mỗi user phải được xác định là dùng lại tài khoản hiện có hay tạo danh tính đích. Đối chiếu loại membership, nhóm, quyền và nguồn xác thực.

Việc thêm user vào tổ chức đích chưa giải quyết tác động xóa ở nguồn nếu tài khoản vẫn managed bởi tổ chức nguồn. Phải xử lý quan hệ vòng đời trước bước dọn nguồn và kiểm chứng user còn đăng nhập, còn quyền hợp lệ ở những tổ chức khác.

Không tạo union quyền tự động khi hợp nhất hai tổ chức. Một người có quyền đọc ở nguồn A và quyền sửa ở nguồn B không nhất thiết nên có quyền sửa toàn bộ dữ liệu đã hợp nhất.

## 7. Cutover cần một nguồn quyết định rõ ràng

Trong giai đoạn chuẩn bị, nguồn và đích có thể cùng tồn tại. Nhưng cần biết hệ thống nào có thẩm quyền với membership, quyền và mapping tenant tại từng thời điểm.

Một quy trình chuyển có thể gồm:

1. Dừng hoặc kiểm soát các đường thay đổi membership, role, invitation và dữ liệu nằm trong cửa sổ chuyển.
2. Ghi mốc cuối và đồng bộ các thay đổi chưa được sao chép.
3. Đối chiếu mapping cùng những tiêu chí an toàn bắt buộc.
4. Chuyển ứng dụng/gateway/API sang cấu hình đích theo một phiên bản cấu hình có thể theo dõi.
5. Kiểm tra đăng nhập, quyền và tác động dữ liệu từ đường truy cập thật.
6. Chỉ cho phép ghi bình thường khi các điều kiện chuyển đã đạt.

Không để hai tiến trình cùng ghi quyền theo hai nguồn có thẩm quyền mà chưa có quy tắc xung đột. Dual-write có thể làm mất hoặc cấp lại quyền vừa thu hồi nếu các cập nhật đến lệch thứ tự.

### 7.1. Token cũ và mới trong cửa sổ chuyển

Token cũ có thể còn issuer hoặc organization ID nguồn. Nếu API tạm chấp nhận cả nguồn lẫn đích, phải ràng buộc cả hai vào đúng tenant và đúng tập quyền được cho phép trong giai đoạn đó.

Không mở allowlist thành “chấp nhận mọi token cùng cụm” để tránh lỗi chuyển đổi. Cũng không chỉ xác minh chữ ký rồi bỏ qua membership hoặc audience.

Sau khi cửa sổ kết thúc, gỡ nguồn tin cậy cũ và invalidation cache theo kế hoạch. Việc xóa organization không tự bảo đảm mọi access token hoặc quyết định đã cache đều mất hiệu lực ngay tại API xác minh cục bộ.

### 7.2. Rollback sau khi đích nhận dữ liệu mới

Trước khi đích nhận ghi mới, rollback có thể chủ yếu là quay cấu hình về nguồn nếu dữ liệu và quyền còn nhất quán. Sau khi đích nhận thao tác mới, đổi con trỏ trở lại nguồn có thể bỏ mất những thao tác đó.

Kế hoạch phải nêu ngưỡng rollback, cách đối soát thay đổi phát sinh và khi nào nên sửa tiếp trên đích thay vì quay lại. Không gọi một bản backup là “rollback đã sẵn sàng” nếu chưa xử lý được dữ liệu được tạo sau mốc backup.

## 8. Xóa: chặn phát sinh mới trước khi dọn dữ liệu

Một trạng thái vòng đời do sản phẩm thiết kế có thể là:

```text
ACTIVE
    -> CLOSING
    -> ACCESS_BLOCKED
    -> DATA_HANDLING_IN_PROGRESS
    -> IDENTITY_CLEANUP_DONE
    -> VERIFIED_CLOSED
```

Các tên này là ví dụ của hệ thống điều phối, không phải trạng thái organization dựng sẵn của Keycloak.

### 8.1. Chặn sử dụng theo đúng phạm vi

Chặn tenant ở lớp nghiệp vụ/gateway/API theo hợp đồng trước khi dọn. Dừng những đường có thể tạo thêm membership, invitation, job hoặc nội dung mới cho tenant.

Tùy vòng đời tài khoản, vô hiệu hóa organization trong Keycloak có thể có tác động khác nhau với managed và unmanaged member. Không xem đây là cơ chế duy nhất để chặn chính xác dữ liệu Acme mà không ảnh hưởng quan hệ khác.

Nếu user vẫn được dùng Globex, tránh vô hiệu hóa toàn bộ user chỉ để kết thúc Acme trừ khi đó thật sự là phạm vi yêu cầu.

### 8.2. Ngăn tự tái tạo dữ liệu

Một job đồng bộ, invitation còn hiệu lực hoặc message cũ có thể tiếp tục thêm tài nguyên sau khi tiến trình xóa đã chạy. Cần phối hợp với nguồn phát và consumer.

Có thể dùng một bản ghi đóng tenant hoặc tombstone có phiên bản để các tiến trình nhận biết đối tượng không được tái tạo. Quy tắc này cần được áp dụng ở nơi ghi dữ liệu, không chỉ ở màn hình quản trị.

Nếu tái sử dụng tên tổ chức cho khách hàng mới, không được vì tên giống nhau mà cho message cũ áp dụng lên ID mới. ID, generation hoặc mapping vòng đời phải phân biệt hai đối tượng.

## 9. Dọn dữ liệu theo từng chủ sở hữu hệ thống

Một bảng công việc giúp giữ phạm vi rõ ràng:

| Hệ thống | Ví dụ hành động cần xác định | Bằng chứng hoàn tất |
|---|---|---|
| Ứng dụng | Chặn tenant, xử lý quyền và dữ liệu riêng | Trạng thái tenant và kiểm tra truy cập |
| Database nghiệp vụ | Xóa, lưu trữ hoặc chuyển dữ liệu theo chính sách | Đối chiếu theo tenant và quan hệ tham chiếu |
| Kho tệp | Xử lý object, phiên bản, liên kết chia sẻ | Inventory sau xử lý |
| Search/cache | Xóa index/cache riêng và ngăn tái nạp sai | Kết quả truy vấn và trạng thái consumer |
| Queue/job | Hủy, hoàn tất hoặc chuyển các công việc liên quan | Không còn công việc ngoài phạm vi được giữ |
| Keycloak | Membership, invitation, nhóm và organization theo kế hoạch | Đọc lại qua giao diện/API được phép |
| Tích hợp ngoài | Dừng webhook, client hoặc đồng bộ cần kết thúc | Kết quả từ hệ thống chịu trách nhiệm |
| Audit/backup | Xử lý theo chính sách lưu giữ đã xác định | Hồ sơ phạm vi và thời hạn tương ứng |

Không xóa dữ liệu dùng chung chỉ vì có một tham chiếu đến Acme. Ví dụ một user còn membership Globex hoặc một IdP còn liên kết tổ chức khác không phải tài nguyên bỏ đi của riêng Acme.

Với dữ liệu cần giữ theo chính sách sản phẩm/tổ chức, nêu rõ phần giữ, lý do, quyền truy cập và thời hạn. Không ghi “đã xóa toàn bộ” trong khi thực tế vẫn giữ bản sao cần dùng cho phục hồi hoặc audit.

Nếu yêu cầu là loại bỏ quyền truy cập, có thể hoàn thành lớp ngăn chặn sớm trong khi xử lý dữ liệu nền tiếp tục. Tuy nhiên trạng thái cuối phải phân biệt rõ “đã chặn truy cập” với “đã xử lý xong dữ liệu trong phạm vi”.

## 10. Xóa organization bằng API chỉ là một bước có đích cụ thể

Admin REST API có thao tác xóa organization, biểu diễn khái quát:

```http
DELETE /admin/realms/{realm}/organizations/{organization-id}
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
```

Tên placeholder trong bài chỉ mô tả ý nghĩa; đối chiếu đường dẫn và quyền đúng phiên bản trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/#_organizations).

Trước khi một tiến trình thực hiện bước xóa, nó cần biết chắc realm và ID nguồn đã được inventory, không tìm tên gần đúng rồi xóa kết quả đầu tiên. Quyền caller phải phù hợp với thao tác và phạm vi tổ chức.

Kết quả HTTP thành công chỉ xác nhận thao tác tại endpoint theo hợp đồng. Cần đọc lại trạng thái, kiểm tra managed/unmanaged user liên quan và đối chiếu tác động với danh sách đã dự kiến.

Không chạy đồng thời nhiều tiến trình dọn cùng tổ chức mà không có cơ chế phối hợp. Retry sau timeout phải xử lý trạng thái “đã xóa nhưng chưa nhận phản hồi” thay vì cố tạo lại hoặc tác động nhầm đối tượng mới.

Bài học không yêu cầu thực thi lệnh xóa trên một hệ thống thật; mục tiêu là thiết kế quy trình và điều kiện hoàn tất.

## 11. Manifest và checkpoint giúp quy trình có thể kiểm toán

Với nhiều hệ thống, nên có một hồ sơ chạy có trạng thái cho từng bước. Ví dụ dữ liệu khái niệm:

```json
{
  "operation_id": "tenant-close-acme-2026-11-30",
  "business_tenant_id": "tenant-acme-001",
  "source_realm": "learning-b2b",
  "source_organization_id": "org-source-41",
  "plan_version": "v3",
  "phase": "data-handling",
  "identity_cleanup": "pending",
  "application_data": "in-progress",
  "shared_identity_review": "completed"
}
```

Schema này do sản phẩm điều phối thiết kế, không phải tài nguyên Keycloak mặc định. Manifest không chứa bearer token, client secret hoặc private key.

Mỗi bước cần có đầu vào, kết quả, thời điểm, số lượng đối tượng và lỗi cần xử lý. Nếu tiến trình dừng giữa chừng, người vận hành phải biết bước nào có thể tiếp tục, bước nào cần đối chiếu và bước nào không được lặp nguyên trạng.

Đối với một bước đã xóa thành công, retry nên đi đến cùng trạng thái mong muốn mà không tác động ngoài phạm vi. Đối với thao tác tạo khi di trú, tính lặp lại cần dựa trên mapping và khóa nghiệp vụ, không mặc định mọi POST đều idempotent.

Giữ trace/audit đủ để giải thích ai thực hiện và tài nguyên nào đã bị tác động. Không dùng audit như nơi lưu toàn bộ dữ liệu người dùng không cần thiết.

## 12. Đối chiếu trước khi tuyên bố hoàn tất

### 12.1. Với di trú

Cần kiểm tra:

- User dự kiến đăng nhập được qua đúng nguồn danh tính đích.
- Membership, nhóm và quyền khớp yêu cầu, bao gồm trường hợp bị từ chối.
- Người dùng nhiều tổ chức vẫn giữ đúng quyền ở các tổ chức khác.
- Issuer, audience, organization context và mapping API đúng trên mọi đường truy cập.
- Dữ liệu, job, tệp và tích hợp không tiếp tục tham chiếu nguồn ngoài kế hoạch.
- Domain routing và onboarding đúng sau cutover.
- Cấu hình nguồn cũ được giới hạn hoặc ngừng đúng mốc.

Chỉ đếm cùng số lượng user chưa đủ: một lỗi mapping có thể cho đúng số lượng nhưng ghép sai người hoặc cấp sai quyền.

### 12.2. Với xóa

Cần đối chiếu:

- Request mới không truy cập được tenant đã đóng bằng token cũ hoặc context cũ ngoài giới hạn cho phép.
- Organization không còn ở nơi dự kiến, và user dùng chung/IdP dùng chung vẫn đúng trạng thái.
- Các hệ thống dữ liệu đã hoàn thành phần công việc thuộc phạm vi của chúng.
- Invitation, job hoặc đồng bộ cũ không làm tenant sống lại.
- Những bản ghi được giữ có phạm vi, quyền truy cập và thời hạn đúng chính sách.
- Lỗi hoặc phần chưa hoàn tất được báo rõ, không bị che bằng trạng thái thành công tổng quát.

Thử phục hồi trong môi trường phù hợp là bằng chứng mạnh hơn việc chỉ thấy một file export tồn tại. Với quy trình chưa từng chạy, nên diễn tập trên dữ liệu và topology đại diện trước khi dùng cho thay đổi thật.

## 13. Nguyên tắc cần giữ

Di trú cần bảo toàn đúng danh tính, quan hệ và quyền trong khi chuyển nguồn có thẩm quyền. Xóa cần chặn phát sinh mới, xử lý rõ vòng đời managed/unmanaged và dọn dữ liệu theo chủ sở hữu hệ thống.

Một thao tác hoàn tất khi phạm vi đã xác định được đối chiếu ở cả Keycloak lẫn những hệ thống liên quan. Trạng thái “organization đã bị xóa” và “tenant đã kết thúc vòng đời an toàn theo kế hoạch” phải được phân biệt rõ trong thiết kế và báo cáo vận hành.