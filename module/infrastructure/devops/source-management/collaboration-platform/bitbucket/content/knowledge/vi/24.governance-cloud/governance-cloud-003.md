# Quản lý thành viên, chỗ sử dụng và trách nhiệm thanh toán

## Mục tiêu và bối cảnh

Trong mô-đun **COLLABORATION_BITBUCKET**, người học tổ chức cộng tác phát triển bằng workspace, repository Git, quyền truy cập, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Khi số nhóm và repository tăng, quản trị Bitbucket Cloud không còn đơn thuần là mời một người vào xem mã. Mỗi quyền truy cập có thể đồng thời tác động tới **an toàn mã nguồn, số người dùng tính phí, trách nhiệm phát hành và ngân sách CI/CD**.

Bài học thuộc chương **Quản trị Cloud**, tập trung vào ba nhiệm vụ phải được phối hợp:

1. **Thành viên:** Ai thuộc workspace, họ cần truy cập những repository nào, đang nhận quyền từ group hay được cấp trực tiếp, và ai chịu trách nhiệm duyệt?
2. **Chỗ sử dụng (seats):** Những người nào được tính vào số người dùng của gói Bitbucket Cloud, vì sao xóa quyền repository chưa chắc giải phóng một chỗ, và khi nào cần rà soát hoặc điều chỉnh gói?
3. **Thanh toán:** Ai được xem hóa đơn, chỉnh payment method, quản lý subscription, xử lý chi phí vượt định mức do Pipelines/LFS/Packages và bảo đảm không gián đoạn dịch vụ?

Sau bài học, bạn có thể:

- Phân biệt **Atlassian account**, **workspace membership**, **repository/project permissions**, **group membership**, **billable user/seat** và **billing account**.
- Đọc danh sách thành viên, kiểm tra quyền hiệu lực từ nhiều nguồn, tổ chức onboarding/offboarding có kiểm soát.
- Hiểu quy tắc Bitbucket Cloud: **một thành viên workspace được tính vào số người dùng của plan dù họ không còn quyền truy cập repository cụ thể nào**.
- Phân biệt hai giao diện quản lý người dùng: **Bitbucket.org legacy User directory** và **Atlassian Administration (quản lý tập trung)**.
- Xác định sự khác nhau giữa **workspace admin**, **organization admin**, **user access admin** và **billing admin**.
- Điều tra các chi phí ngoài seats: **Pipelines build minutes, Git LFS, Packages Storage và Packages Network**.
- Thiết kế quy trình phê duyệt quyền, theo dõi ngân sách, cảnh báo chi phí, thay người phụ trách thanh toán và ứng phó sự cố.
- Thực hiện ba bài tập sử dụng dữ liệu giả lập mà không đụng tài khoản, thẻ hay subscription thật.

> **Phạm vi:** Áp dụng cho **Bitbucket Cloud**, không phải Bitbucket Data Center. Tài liệu tham chiếu theo hướng dẫn Atlassian tại **15/12/2026**. Atlassian đang chuyển một phần chức năng quản lý người dùng và thanh toán sang Atlassian Administration; vì thế một số workspace nhìn thấy UI và vai trò khác nhau. Các ví dụ về tổ chức, địa chỉ email, người dùng và số liệu chi phí đều giả lập. **Không mời/xóa thành viên, thay subscription hay thay phương thức thanh toán trên môi trường thật nếu chưa được owner cho phép.**

## 1. Sáu khái niệm nền tảng phải tách bạch

### 1.1. Bảng thuật ngữ

| Khái niệm | Ý nghĩa trong quản trị | Không được nhầm với |
| --- | --- | --- |
| **Atlassian account** | Danh tính cá nhân dùng đăng nhập dịch vụ Atlassian | Quyền với một workspace hoặc repository |
| **Workspace** | Không gian tổ chức project, repository, thành viên và một số cài đặt của Bitbucket Cloud | Atlassian organization hoặc Git repository |
| **Workspace member** | Người được thêm vào workspace hoặc có product access tương ứng | Một người nhất thiết có quyền Write vào mọi repo |
| **Billable user/seat** | Thành viên được tính trong tổng người dùng của gói Bitbucket workspace | Chỉ số lần login, Git commit hoặc số PR |
| **Repository/project permissions** | Quyền Read, Write, Admin hoặc quyền cấp project tùy mô hình | Việc được/không được tính phí seat |
| **Billing account/subscription** | Đơn vị quản lý gói, phương thức thanh toán, hóa đơn và usage | Quyền quản trị mã nguồn hoặc PR |

**Điểm quyết định:** Hai người có cùng quyền Read trên một repository không nhất thiết có cùng vai trò quản trị workspace. Một người có quyền **billing admin** cũng không tự trở thành người được phép sửa branch restrictions.

### 1.2. Sơ đồ liên hệ

~~~mermaid
flowchart TD
    O["Atlassian organization"] --> W["Bitbucket workspace"]
    W --> M["Workspace members / product access"]
    W --> G["Groups"]
    W --> P["Projects"]
    P --> R["Repositories"]
    G --> R
    M --> G
    M --> R
    W --> S["Bitbucket subscription / seat count"]
    O --> B["Billing account / billing admins"]
    B --> S
    W --> U["CI/CD usage meters"]
    U --> B
    R --> Q["Branch, PR, Pipelines, runners"]
~~~

Đường nối tới subscription biểu thị **liên hệ tính phí**, không có nghĩa org admin/billing admin tự có quyền vào nội dung repository.

### 1.3. Hai câu hỏi độc lập về một thành viên

Trước khi ra quyết định cấp/thu hồi quyền, luôn hỏi:

- **Security:** “Tài khoản này còn được phép xem hoặc sửa những repository nào?”
- **Billing:** “Tài khoản này còn là thành viên workspace và vẫn được tính vào plan không?”

Nếu chỉ trả lời câu thứ nhất, bạn có thể **giảm quyền nhưng không giảm seats**. Nếu chỉ xóa người khỏi workspace mà không đánh giá quyền và trách nhiệm, bạn có thể làm mất owner của tích hợp, release hoặc repository quan trọng.

## 2. Cách Bitbucket Cloud tính chỗ sử dụng

### 2.1. Ai được tính vào plan?

Theo tài liệu **Manage your plan and billing** và các knowledge base của Atlassian:

> **Billable user là người đang là thành viên của Bitbucket workspace.**

Hệ quả:

- Người được thêm vào workspace thường được tính vào số người dùng của gói, **bất kể đang có quyền truy cập project/repository nào**.
- Người chỉ có Read, Write hay Admin vẫn là **một danh tính thành viên**, không phải một loại seat riêng theo cấp quyền Git.
- Người thuộc nhiều group trong **cùng workspace** không vì thế bị đếm nhiều lần như nhiều người.
- Xóa quyền trực tiếp trên một repository **không** tự xóa membership workspace.
- Một group không có quyền repository vẫn có thể chứa **billable members**.
- Việc người đó không còn login gần đây **không tự động giải phóng chỗ**.
- Không dùng số commit, số PR hoặc trạng thái “đang hoạt động hôm nay” làm thay thế danh sách người dùng trên plan.

**Cần kiểm tra trực tiếp danh sách “Users on plan/See these users” hoặc product access tương ứng.** Với lời mời chưa được chấp nhận, trạng thái chờ và thời điểm tính phí có thể phụ thuộc quy trình tài khoản; không suy đoán seat đã hoặc chưa tính cho tới khi UI/subscription xác nhận.

### 2.2. Free plan và giới hạn năm người dùng

Atlassian hiện tài liệu hóa Bitbucket Cloud **Free** dành cho workspace **tối đa 5 người dùng**; Free có thể tạo nhiều public/private repositories theo điều kiện gói. Đối với public repositories, Bitbucket cho phép **nhiều người cộng tác công khai**, nhưng **chỉ những ai thực sự là workspace members** mới được xét theo định nghĩa billable user tương ứng.

| Tình huống | Cách hiểu đúng |
| --- | --- |
| Workspace Free có 4 thành viên | Trong ngưỡng 5 users |
| Mời thành viên thứ 5 | Cần duyệt quyền; thường vẫn trong giới hạn Free |
| Có thêm thành viên thứ 6 | Có nguy cơ vượt giới hạn Free; cần giảm users hoặc đổi gói |
| Repo công khai có nhiều người đọc không đăng nhập | Không có nghĩa họ đều là workspace members |
| Người từng có Write nhưng không còn repo access, vẫn ở workspace | **Vẫn có thể chiếm một user slot** |
| Cùng một người thuộc ba groups trong workspace | Không coi là ba cá nhân trả phí |
| Một CI bot được thêm làm Atlassian account/member | Kiểm tra cách tài khoản đó được cấp membership và có tính phí không |
| Repository access key/token không phải tài khoản người dùng | Không mặc định quy đổi mỗi key thành một seat; xem loại credential và membership thật |

Khi vượt ngưỡng Free, Atlassian mô tả private repositories có thể **bị giới hạn read-only**, với một số ngoại lệ/quyền admin và chính sách sản phẩm. Không cố lách bằng cách chuyển repository sang public hoặc cấp quyền rộng trái yêu cầu. **Không bảo đảm tất cả workspace có cùng hành vi sau sự cố billing**, vì hệ thống thanh toán cũ và mới có khác biệt.

### 2.3. Tránh nhầm “seat” với thiết bị hoặc Git credential

Ví dụ:

~~~text
Workspace: team-platform
Plan: Standard
Members:
  dev-a@example.invalid
  dev-b@example.invalid
  reviewer@example.invalid
  contractor@example.invalid

Git credentials:
  dev-a dùng SSH key trên laptop và workstation
  dev-b dùng một API token và một SSH key
  reviewer chỉ mở PR qua trình duyệt

Số người dùng tham khảo = 4 danh tính workspace members.
Không đếm laptop, token, SSH key hoặc số Git clones.
~~~

Tuy vậy, nếu một tổ chức lập **tài khoản bot riêng** và thêm bot làm workspace member thì đó là một thành viên cần được kiểm kê. Tốt hơn hết, dùng **repository/project/workspace access tokens, deployment keys hoặc service identities** đúng phạm vi và tài liệu hỗ trợ, thay vì chia sẻ tài khoản cá nhân không kiểm soát.

### 2.4. Ví dụ seat count có người không còn repo access

~~~text
Workspace team-platform

An      Workspace member; Group Developers; repo orders-api = Write
Binh    Workspace member; Group Reviewers; repo orders-api = Read
Chi     Workspace member; Group Admins; workspace admin
Dung    Workspace member; Group Onboarding; no repo access
Em      Workspace member; direct repo mobile-app = Read
Phuc    Workspace member; no groups with repository access

Repository-access users observed: 4
Workspace members on plan:       6
Seats theo membership:           6
Free-plan threshold:             5
~~~

Kết luận: **Không thể giảm về 5 chỉ bằng cách bỏ một repository permission**. Cần tìm người thực sự không còn cần workspace membership và thu hồi **đúng nơi quản lý workspace/product access**, sau khi được phê duyệt.

## 3. Phân biệt phạm vi cấp quyền

### 3.1. Workspace, project và repository

| Tầng | Quyết định | Vai trò thông thường |
| --- | --- | --- |
| **Atlassian organization** | Directory/organization policies, xác thực và product access trong mô hình tập trung | Organization admin, user access admin |
| **Bitbucket workspace** | Thành viên, groups, các thiết lập workspace | Workspace admin |
| **Project** | Quyền chung trên tập repositories, chính sách project | Project admin hoặc người được ủy quyền |
| **Repository** | Read/Write/Admin, branch, PR, pipelines, webhooks | Repository admin/maintainer |
| **Billing account** | Payment methods, invoices, billing contacts, spending | Billing admin |
| **Release/deployment** | Ai được deploy môi trường, check nào bắt buộc | Release owner / deployment permissions |

**Không có một quyền “Admin” chung cho tất cả các tầng.** “Admin repository” không tự có quyền thay thẻ thanh toán, và “billing admin” không tự có quyền xóa repository.

### 3.2. Quyền repository Read/Write/Admin

Trong Bitbucket Cloud:

- **Read:** xem/clone repository được cấp quyền và thực hiện hoạt động đọc hợp lệ.
- **Write:** có thể push thay đổi vào repository, nhưng có thể vẫn bị branch restrictions hoặc merge checks ràng buộc.
- **Admin:** quản trị repository, cấu hình permissions/settings và có quyền cao, gồm thao tác có thể dẫn đến xóa repository.

Quyền project hiện có thể bao gồm **Read, Write, Create, Admin**, trong đó **Create** liên quan tới tạo repository trong project. Không đồng nhất quyền Create ở project với một mức quyền repository phổ quát.

Dùng groups làm phương án quản trị mặc định, chỉ cấp quyền trực tiếp cá nhân khi có lý do được phê duyệt.

### 3.3. Group membership không chỉ là tổ chức hiển thị

Các workspace kiểu quản lý cũ có `User groups`:

- Workspace thường có groups **Administrators** và **Developers**.
- Một group có **workspace permissions** (ví dụ cho phép tạo repositories hoặc administer workspace) và **default repository access**.
- Default access đối với repository **mới tạo** không tự đồng nghĩa đã áp cùng quyền cho toàn bộ repository cũ.
- Quyền trên repository hiện có có thể cần điều chỉnh riêng.
- Một user có thể nhận quyền thông qua **nhiều groups và cấp trực tiếp**.

Không xóa một user khỏi một group rồi khẳng định họ đã mất mọi quyền: người đó có thể vẫn ở group khác, được cấp trực tiếp hoặc có quyền project.

### 3.4. Default group cần cấu hình thận trọng

Atlassian hướng dẫn group mặc định dành cho thành viên mới. Ở một số workspace mới, **Developers** là default group ban đầu.

**Rủi ro:** Nếu default group được cấp Write trên repository mới, việc mời một người vào workspace có thể đồng thời trao khả năng sửa mã ở những repository theo quy tắc đó.

Cách thiết kế an toàn:

1. Tạo/đặt default group dùng cho onboarding với **quyền repository mặc định tối thiểu**, ví dụ None nếu phù hợp.
2. Mời người vào workspace.
3. Review yêu cầu quyền theo từng project/repository.
4. Chỉ thêm người vào group chính xác sau approval.
5. Kiểm tra nhóm admins **không** được đặt làm default group theo giới hạn Atlassian.
6. Lưu biên bản yêu cầu quyền, owner, thời hạn và ngày rà soát.

**Workspace membership vẫn có thể tính phí** dù default group không cho quyền vào repo nào. Giảm quyền là biện pháp bảo mật; thu hồi membership mới là bước liên quan seats.

## 4. Hai mô hình quản lý người dùng đang cùng tồn tại

### 4.1. Vì sao có hai đường dẫn khác nhau?

Atlassian đã chuyển dần Bitbucket Cloud vào **Atlassian Administration**. Một số workspace cũ còn dùng **Bitbucket.org User directory/User groups**, trong khi workspace mới được quản lý người dùng tập trung ở **admin.atlassian.com**.

Không sử dụng một runbook với đúng một menu path cho mọi workspace.

### 4.2. Cách nhận biết mô hình

Với người có quyền phù hợp:

1. Mở Bitbucket workspace thật cần quản trị.
2. Chọn **Settings → Workspace settings**.
3. Tìm phần **Access management**.
4. Nếu có mục **User groups**, workspace đang có mô hình quản lý người dùng trên **bitbucket.org**.
5. Nếu không thấy **User groups** và UI có **User management** dẫn đến Atlassian Administration, workspace thuộc mô hình quản lý tập trung; cần **User access admin** hoặc vai trò phù hợp.
6. Chụp lại **đường dẫn điều hướng** cho runbook nội bộ, không chụp thông tin cá nhân hoặc token ra kênh công khai.

Atlassian có knowledge base chính thức trình bày cách phân biệt hai mô hình khi thu hồi quyền. Không suy ra giao diện bị lỗi chỉ vì bạn không thấy User groups.

### 4.3. So sánh hai mô hình

| Công việc | Bitbucket.org workspace user management | Atlassian Administration / centralized |
| --- | --- | --- |
| Danh sách thành viên | Workspace settings → User directory | User management/Directory hoặc product access của Bitbucket workspace |
| Nhóm | Workspace settings → User groups | Groups được quản trị trong Atlassian Administration tùy setup |
| Cấp quyền workspace | Thêm member/group trong Bitbucket | Cấp product access qua Atlassian Administration và policy |
| Thu hồi thành viên | User directory → Remove | User details → Product access → Remove product access của workspace |
| Ai quản lý | Workspace admin | User access admin hoặc admin được ủy quyền |
| Kiểm tra quyền repo | Repository/Project settings, View access | Product access và repo/project settings |
| Billing | Plan details và billing view tùy subscription | Atlassian Billing account trong new billing model |

**Lưu ý:** “New user management” và “new billing engine” là **hai trục chuyển đổi riêng**. Workspace có giao diện user management mới chưa chắc toàn bộ usage billing đã chuyển, và ngược lại. Kiểm tra cả hai trước khi thao tác.

## 5. Mời thành viên an toàn: quy trình Joiner

### 5.1. Trước lời mời

Mỗi yêu cầu cấp quyền nên có:

- Người được mời và danh tính công việc đã xác minh.
- Mục đích cộng tác: developer, reviewer, DevOps, auditor, nhà thầu.
- Workspace, project và repositories thực sự cần.
- Quyền đề xuất: Read/Write/Admin, theo nguyên tắc **least privilege**.
- Nhóm owner và người chấp thuận.
- Ngày bắt đầu, thời hạn sử dụng/quy trình kiểm tra lại.
- Tác động seat và budget của workspace.
- Yêu cầu 2SV/MFA, SSO hoặc điều kiện an ninh khác nếu tổ chức áp dụng.

**Đừng mời trước rồi mới hỏi vì sao cần quyền.** Một lời mời thành viên có thể tạo ra quyền qua default group và làm tăng danh sách users trên plan.

### 5.2. Mời trong mô hình Bitbucket.org cũ

Theo tài liệu **Grant access to a workspace**:

1. Workspace admin mở **Settings → Workspace settings**.
2. Chọn **User groups** trong Access management.
3. Kiểm tra default group và quyền mặc định của group.
4. Chọn **Add members**.
5. Nhập email theo request đã được duyệt.
6. Kiểm tra người nhận, group và quyền phù hợp trước khi xác nhận.
7. Người chưa có tài khoản sẽ nhận lời mời đăng ký Bitbucket/Atlassian account.
8. Sau khi account tham gia, xác nhận đúng membership, group và quyền repository.
9. Ghi nhận người mời, số seats và ticket/phê duyệt nội bộ.

### 5.3. Mời trong mô hình Atlassian Administration

Với workspace có user management tập trung:

1. Người có quyền quản trị truy cập **admin.atlassian.com** từ mục User management.
2. Chọn **đúng organization** và **Bitbucket workspace/product access**.
3. Mời hoặc cấp product access cho danh tính đã được xác minh theo UI hiện hành.
4. Chọn groups/roles cần thiết, không cấp organization admin chỉ để đọc repository.
5. Kiểm tra account được cấp access **đúng workspace**, tránh nhầm nhiều workspaces cùng tên gần giống.
6. Quay lại Bitbucket repository/project settings và kiểm tra quyền thực tế.
7. Xác nhận danh sách users trên plan đã phản ánh quyền mới.

Vị trí menu **Directory / Users / Atlassian apps** có thể khác giữa original và centralized user management. Khi menu không giống ảnh hướng dẫn, theo breadcrumb **Product access** của đúng workspace thay vì đoán.

### 5.4. Cấp quyền repository sau onboarding

Trong Bitbucket:

1. Mở đúng repository.
2. Chọn **More actions (…) → Settings**.
3. Vào **User and group access / Repository permissions** theo UI.
4. Chọn group hoặc người dùng cần cấp quyền.
5. Chọn Read, Write hoặc Admin dựa trên request.
6. Kiểm tra branch restrictions, PR requirements và default reviewers trước khi trao Write.
7. Xác nhận bằng tài khoản thử hoặc báo cáo quyền có kiểm soát, không đăng nhập hộ người khác.
8. Ghi lại ngày dự kiến rà soát quyền.

**Write không có nghĩa được merge thẳng vào main.** Một người có Write vẫn phải tuân thủ branch restrictions, review và merge checks.

### 5.5. Ví dụ ma trận cấp quyền

| Vai trò | Group đề xuất | Repo dịch vụ | Repo hạ tầng | Có nên là workspace admin? |
| --- | --- | --- | --- | --- |
| Backend developer | `backend-dev` | Write | Read hoặc None | Không |
| Code reviewer độc lập | `reviewers` | Read hoặc Write theo workflow | None | Không |
| CI/CD maintainer | `platform-ci` | Write | Write/Admin được duyệt | Chỉ khi thực sự cần |
| Auditor | `audit-readonly` | Read có thời hạn | Read có thời hạn | Không |
| Nhà thầu ngắn hạn | `contractors-limited` | Read/Write theo repo hẹp | None | Không |
| Workspace owner | `workspace-admins` | Admin theo trách nhiệm | Admin theo trách nhiệm | Có, theo phê duyệt |

Đây là **mẫu policy**, không phải mặc định do Bitbucket tự tạo. Từng tổ chức phải điều chỉnh theo dữ liệu, hợp đồng và trách nhiệm release.

## 6. Di chuyển vai trò và dự án: quy trình Mover

Một người chuyển từ đội Backend sang QA nhưng vẫn là nhân viên tổ chức:

1. Kiểm kê quyền hiện tại từ group, project và direct repository permissions.
2. Ghi yêu cầu quyền mới của vị trí QA.
3. Xóa quyền không còn cần trên Backend, tránh giữ Write vô thời hạn.
4. Thêm vào group QA phù hợp, không tạo thêm account chỉ vì chuyển đội.
5. Kiểm tra quyền hiệu lực sau thay đổi, đặc biệt qua groups khác.
6. Cập nhật ownership PR, code owners, webhook và pipeline/service integration nếu người đó từng vận hành.
7. Xác nhận **workspace membership vẫn hợp lệ**; không cần giải phóng seat nếu người vẫn cần workspace.
8. Ghi audit và hẹn ngày kiểm tra lại.

**Không nhầm Mover với Leaver:** Mover thay nhóm/quyền; Leaver thường cần thu hồi cả product access, tokens và quyền ngoài Bitbucket.

## 7. Thu hồi thành viên và giải phóng seats: quy trình Leaver

### 7.1. Chuẩn bị trước khi Remove

Khi thành viên nghỉ việc, hợp đồng hết hạn hoặc không còn cần workspace:

- Có thông báo xác thực từ HR/owner hoặc yêu cầu chính thức.
- Kiểm tra người này có đang giữ **workspace admin** duy nhất, repo admin, PR reviewer mặc định, code owner hoặc project owner không.
- Chuyển ownership của các tích hợp, automation, deploy credentials và contacts.
- Kiểm tra access tokens, SSH keys, app passwords/legacy credentials, OAuth consumers hoặc bot access có liên quan.
- Đánh giá script Pipelines, runner, webhook, repository/project/workspace tokens do người đó quản lý.
- Ghi rõ **thu hồi repository access** và **thu hồi workspace membership** là hai bước riêng.
- Không xóa Atlassian account của một người chỉ vì muốn giảm Bitbucket seat nếu tài khoản còn được dùng cho Jira/Confluence hoặc các dịch vụ khác.

### 7.2. Mô hình Bitbucket.org: Remove từ User directory

Theo knowledge base Atlassian:

1. Workspace admin mở **Workspace settings → User directory**.
2. Tìm đúng người theo danh tính/email và trạng thái trên plan.
3. Chọn **Actions (…) → Remove**.
4. Xác nhận thao tác xóa người khỏi workspace sau approval.
5. Người đó bị thu hồi quyền tới repositories của workspace qua membership bị xóa.
6. Kiểm tra lại **See these users / Users on plan**.
7. Kiểm tra thêm repository/project access và các phương thức xác thực còn tồn tại.

**Không chỉ vào một repository để xóa Read/Write** rồi kết luận chỗ đã được giải phóng. Người đó có thể vẫn trong group không cấp repo permission và tiếp tục nằm trong billable roster.

### 7.3. Mô hình Atlassian Administration: Remove product access

Theo knowledge base Atlassian về unified user management:

1. Truy cập Bitbucket workspace → **Settings → User management**.
2. Nếu không thấy menu, hỏi người có **User access admin** phù hợp, không xin Organization admin rộng hơn mức cần.
3. Trong Atlassian Administration, chọn đúng user.
4. Ở **Product access**, tìm Bitbucket workspace mục tiêu.
5. Chọn **More (…) → Remove product access**.
6. Xác minh user đã mất quyền sản phẩm **đúng workspace**.
7. Quay lại billing/user roster để kiểm tra seat được cập nhật theo cơ chế của subscription.

**Remove product access không nhất thiết xóa danh tính khỏi toàn organization** và không tự thu hồi mọi loại credential ngoại vi. Thực hiện quy trình riêng cho tài nguyên còn liên quan.

### 7.4. Tình huống xóa repository access nhưng người vẫn trên plan

~~~text
Trước:
  contractor@example.invalid
  Workspace member: YES
  Group: temporary-contractors
  Repo access: Read orders-api
  Users on plan: YES

Admin xóa Read trên orders-api:

Sau:
  Workspace member: YES
  Group: temporary-contractors
  Repo access: None
  Users on plan: YES    <-- chưa giải phóng seat

Sau khi Remove workspace/product access đã được duyệt:
  Workspace member: NO
  Users on plan: kiểm tra giảm theo subscription roster
~~~

Đây là tình huống Atlassian mô tả trong KB **Removing users from Project or Repository Settings still shows under Users on Plan**. Giải pháp là kiểm kê **workspace membership**, không chỉ repository ACL.

### 7.5. Ngoại lệ workspace cá nhân cũ

Một số workspace cá nhân được tạo tự động trước năm 2023 có ràng buộc với chủ tài khoản. Atlassian lưu ý **không thể loại chính người sở hữu khỏi personal workspace đó** theo cách thông thường. Xóa account có thể ảnh hưởng toàn bộ workspace và repositories.

Với trường hợp này, **không cố xóa Atlassian account hoặc workspace** để xử lý seat. Nhờ admin/owner đánh giá phương án chuyển repository sang workspace tổ chức và liên hệ Support khi cần; bảo đảm backup và kiểm thử URL/quyền trước thay đổi.

## 8. Kiểm kê người dùng và seats định kỳ

### 8.1. Nơi xem “Users on plan”

Đối với Bitbucket Cloud workspace có các menu truyền thống:

1. Mở **Settings → Workspace settings**.
2. Chọn **Plans and Billing → Plan details**.
3. Chọn **See these users**.
4. Trong **User directory**, lọc hoặc tìm người dùng.
5. Dùng **View access** để xem groups và thông tin quyền trực tiếp.
6. Dùng **Remove** chỉ sau khi đã đủ approval và xác định đó là user không còn cần thiết.

**Cảnh báo đọc UI:** Tài liệu **Grant access to a workspace** nêu rằng hộp **View access** liệt kê groups và quyền trực tiếp nhưng có thể **không hiển thị đầy đủ các repository mà người dùng được quyền qua group**. Vì vậy phải kết hợp kiểm tra **group membership và repository/project permissions**; không dùng một ô “Direct access = none” để kết luận user không còn xem được mã.

### 8.2. Export member list

Atlassian cung cấp **User directory → Export** cho workspace admin ở mô hình phù hợp. CSV chứa các trường như:

- Public name.
- Email liên kết với Bitbucket account.
- Last login date/time.
- Trạng thái 2SV.
- Cờ cho biết user có thuộc plan hay không.

Dữ liệu này có **thông tin cá nhân**. Lưu CSV trong thư mục/hệ thống kiểm toán được kiểm soát, giới hạn người xem, đặt thời hạn giữ và xóa bản export tạm theo policy. Không commit CSV vào Git repo hay đính kèm trong issue công khai.

Đối với workspace có quản lý tập trung, lấy danh sách user/product access qua Atlassian Administration và định dạng export tương ứng; **không mặc định cùng đường dẫn CSV** như UI cũ.

### 8.3. Bộ kiểm tra tối thiểu hằng tháng

| Kiểm tra | Ý nghĩa | Người phụ trách |
| --- | --- | --- |
| Số người trên plan | Đối chiếu với ngân sách và hợp đồng | Workspace admin + FinOps |
| Người không đăng nhập thời gian dài | Đưa vào danh sách **review**, không tự xóa | Team owner + IT |
| Nhóm không có repo access | Phát hiện membership thừa nhưng vẫn được tính phí | Workspace admin |
| Contractor đã hết hạn | Thu hồi theo hợp đồng, tránh truy cập kéo dài | Team owner + IT |
| Admins và người có Write | Giảm quyền rủi ro cao | Security + Workspace owner |
| Multiple groups/direct grants | Phát hiện quyền rộng ngoài ý muốn | Repo/project admin |
| Service/bot accounts | Kiểm tra chủ sở hữu, credential và membership | Platform/IT |
| 2SV/SSO status | Đảm bảo yêu cầu xác thực | Security/IAM |
| Subscription/next billing date | Biết thay đổi số user và kỳ thu phí | Billing admin |
| Usage meters | Phát hiện build/storage/network bất thường | DevOps + FinOps |

**Last login cũ chỉ là tín hiệu để xác minh.** Một reviewer ít đăng nhập vẫn có thể có nhu cầu theo mùa hoặc access dự phòng. Không tự động remove chỉ dựa vào số ngày vắng mặt.

### 8.4. Mẫu inventory không chứa dữ liệu thật

~~~csv
user_alias,team,workspace_member,groups,repository_access,billable,access_owner,review_due
dev-01,backend,true,backend-dev,orders-api:Write,true,backend-lead,2027-01-15
reviewer-02,qa,true,reviewers,orders-api:Read,true,qa-lead,2027-01-15
contractor-03,external,true,none,none,true,platform-owner,2026-12-31
former-04,former,false,none,none,false,hr-iam,closed
~~~

CSV chỉ là ví dụ minh họa. Với dữ liệu thật, sử dụng ID và email theo quy định bảo vệ dữ liệu; không tạo bảng shadow inventory trong Git rồi bỏ quên quyền xóa.

### 8.5. Cách tính seat trong một bảng đối soát

Công thức khái niệm:

~~~text
Billable users trong workspace
  = số danh tính đang thuộc workspace/plan theo Atlassian

Không tính:
  = số lần login
  = tổng số memberships của người đó trong nhiều groups
  = tổng quyền Read/Write trên các repositories
  = số SSH keys hoặc token

Seat headroom tham khảo
  = user cap được phép - billable users hiện tại
~~~

**Chỉ áp dụng phép trừ “user cap” khi plan có hạn mức rõ ràng.** Với subscription trả phí theo số users, mức tier/chu kỳ hợp đồng và cách tính cuối kỳ có thể khác giới hạn Free. Không tự dự báo hóa đơn chỉ dựa vào số phép trừ; xem estimate của billing engine.

## 9. Ai chịu trách nhiệm thanh toán? Phân quyền rõ ràng

### 9.1. Các vai trò quản trị không thay thế nhau

| Vai trò | Trách nhiệm chính | Không tự có quyền |
| --- | --- | --- |
| **Workspace admin** | Cấu hình workspace, members/groups, một số plan/UI và repositories | Không mặc nhiên được xem/sửa toàn bộ billing accounts và payment methods |
| **Organization admin** | Quản trị organization, users, security, sản phẩm, một phần subscription | Không tự có đầy đủ quyền invoices/payment nếu không là billing admin |
| **User access admin** | Cấp/thu hồi quyền sản phẩm theo phạm vi được ủy quyền | Không tự là billing admin hoặc repo admin |
| **Billing admin** | Phương thức thanh toán, hóa đơn, billing accounts, subscriptions, usage/spend controls | Không tự được sửa mã, merge PR hoặc quản repository |
| **Repository/project admin** | Quyền mã nguồn, branch/merge/CI settings | Không tự được thay thẻ thanh toán |
| **Team owner / Cost center owner** | Phê duyệt nhu cầu seat và mức tiêu thụ của team | Không mặc nhiên có quyền thao tác admin UI |
| **Finance/Procurement** | Budget, đối soát hóa đơn, hợp đồng, thanh toán | Có thể cần được ủy quyền billing admin để thao tác trực tiếp |

Một cá nhân có thể giữ nhiều vai trò nhưng **từng vai trò phải được cấp rõ ràng**. Không dùng tài khoản chung/địa chỉ email dùng chung để thực hiện admin operations có rủi ro cao.

### 9.2. Billing admin của trải nghiệm mới

Tài liệu **Understand billing administration** chỉ rõ **billing admin** có thể:

- Truy cập billing accounts.
- Xem và quản lý payment methods.
- Xem/tải/thanh toán invoices.
- Quản lý billing admins và business/customer contacts theo UI.
- Theo dõi metered usage, pay-as-you-go và spending limits.
- Nâng/hạ gói hoặc quản subscriptions theo chính sách và quyền.
- Nhận các thông báo thanh toán/sử dụng.

Tài liệu cũng **khuyến nghị ít nhất hai billing admins** để tránh phụ thuộc một người.

Trong improved billing experience, organization/site admins có một số quyền thay đổi gói nhưng **không thể quản lý payment methods hoặc invoices** nếu thiếu billing-admin role. Billing admin cũng **không tự được xem mọi trang quản trị organization** nếu không được cấp vai trò tương ứng.

### 9.3. Billing contact và customer contact

Trong billing model cũ, **billing contact** và **technical contact** có vai trò nhận thông báo/quản trị hợp đồng tùy quy tắc. Khi chuyển sang improved billing, Atlassian dùng **billing admin** thay cho nhóm vai trò contact cũ theo hướng chuyển đổi.

Có những kiểu **customer/business contact** chỉ nhận thông tin subscription, không có quyền chỉnh phương thức thanh toán. Đừng gọi một người “được CC hóa đơn” là “billing admin” nếu chưa xác minh quyền trong account.

### 9.4. Ma trận trách nhiệm RACI

Quy ước: **R** = thực hiện, **A** = chịu trách nhiệm phê duyệt cuối, **C** = tham vấn, **I** = được thông báo.

| Công việc | Workspace owner | IAM/User access admin | Billing admin/Finance | Repo/Platform owner |
| --- | --- | --- | --- | --- |
| Duyệt thêm workspace member | **A** | R | C (seat/budget) | C |
| Cấp nhóm/repository quyền Write | A | R (nếu mô hình tập trung) | I | **R/C** |
| Thu hồi người nghỉ việc | A | **R** | I | R cho credentials/owners |
| Rà soát seats hằng tháng | **R** | C | **A** | C |
| Thay payment method | I | I | **A/R** | I |
| Theo dõi build-minute spike | I | I | A (budget) | **R** |
| Thay subscription tier | C | I | **A/R** | C |
| Khắc phục webhook/runner gây chi phí | I | I | C | **A/R** |
| Xử lý mất quyền admin/billing | C | R theo role | A đối với billing | I |

RACI này là **mẫu governance nội bộ**, không phải quyền Bitbucket tự động thực thi. Điều chỉnh người A/R theo thực tế công ty; thao tác kỹ thuật vẫn đòi hỏi role hợp lệ trong Atlassian.

## 10. Truy cập thông tin subscription và hóa đơn

### 10.1. Đường dẫn billing trong Atlassian Administration

Theo tài liệu Bitbucket hiện hành:

1. Mở **https://admin.atlassian.com**.
2. Chọn organization/billing account phù hợp.
3. Vào **Billing and subscriptions**.
4. Nếu dùng improved billing, có thể truy cập **https://admin.atlassian.com/billing**.
5. Chọn đúng billing account nếu organization có nhiều account.
6. Kiểm tra **Subscriptions**, payment methods, billing profiles, invoices và usage nếu role của bạn cho phép.
7. Đối chiếu subscription Bitbucket workspace với billing profile/cost center.
8. Không sửa thông tin thẻ khi bạn chỉ cần đọc báo cáo.

**Chỉ billing admin có đầy đủ quyền invoices và payment details** trong improved billing. Nếu menu không thấy, không tự kết luận subscription không tồn tại; có thể thiếu role hoặc đang ở billing account khác.

### 10.2. Billing account, profile và subscription

| Đối tượng | Ý nghĩa | Ví dụ quản trị |
| --- | --- | --- |
| **Organization** | Đơn vị quản lý user/products/policies | `Company Engineering` |
| **Billing account** | Nhóm các subscription/hoạt động thanh toán; có billing admins | `Engineering Billing Account` |
| **Billing profile** | Payment method và sold-to address dùng cho các subscriptions | `Engineering - Vietnam` |
| **Subscription** | Một gói Bitbucket/Atlassian app, kỳ thu phí và plan | Bitbucket Standard cho workspace đội nền tảng |
| **Cost center** | Phân bổ chi phí nội bộ của doanh nghiệp | `CC-DEVOPS` |
| **Invoice** | Chứng từ thu phí từ Atlassian | Invoice theo kỳ thanh toán |
| **Usage meter** | Đo mức tiêu thụ ngoài số người dùng | Build minutes, LFS GB, Packages |

Trong improved billing experience, một billing account có thể chứa nhiều subscriptions và gắn với billing profiles. **Cost center** là cấu trúc hạch toán của tổ chức, không phải tính năng Git/Bitbucket tự tạo theo tên nhóm.

### 10.3. Phương thức thanh toán và địa chỉ xuất hóa đơn

Người có quyền billing admin có thể:

1. Vào `admin.atlassian.com/billing`.
2. Chọn billing account và **Payment method** hoặc **Billing profiles** theo UI.
3. Xác minh thông tin payment method/sold-to address với Finance.
4. Cập nhật theo quy trình hai người kiểm tra nếu doanh nghiệp yêu cầu.
5. Lưu biên bản change và rà soát subscription nào bị ảnh hưởng bởi billing profile.
6. Kiểm tra kết quả qua UI, không gửi ảnh đủ số thẻ/CVV lên ticket.

**Không đưa dữ liệu thẻ/địa chỉ billing nhạy cảm vào repo, chat nhóm, Jira ticket công khai hoặc logs Pipelines.** Nếu có nhu cầu lập tài liệu, lưu billing account reference/owner thay vì số thẻ.

### 10.4. Các subscription vẫn dùng UI cũ

Một số workspace/subscriptions đang trong quá trình chuyển đổi có thể hiển thị:

- **Workspace settings → Plans and Billing → Plan details**.
- **Update credit card/Add credit card** trên trang cũ.
- Các billing contacts hoặc thành phần giao diện truyền thống.

Nếu user có quyền workspace admin nhưng không thấy billing account mới, xác minh subscription đang ở hệ thống nào và hỏi billing admin hoặc Atlassian Support. **Không nhập thông tin thanh toán ở hai nơi chỉ vì thấy hai UI khác nhau**.

## 11. Điểm chuyển đổi năm 2026–2027 phải biết

### 11.1. Migration đang diễn ra vào ngày biên soạn

Tài liệu **Manage your plan and billing** thông báo:

- Bắt đầu **26/10/2026**: rollout chuyển **pay-as-you-go billing cho monthly Bitbucket plans** từ các trang billing Bitbucket sang **Atlassian Administration**.
- Dự kiến hoàn tất **cuối tháng 03/2027**.
- Hạn mức và spending management dần được tập trung ở organization; không phải mọi workspace cùng chuyển trong một ngày.

Bài này được biên soạn **15/12/2026**, nên phải coi **hai trải nghiệm có thể cùng tồn tại**. Ngày của roadmap là thông tin từ Atlassian; khi thực hiện thay đổi thật, cần kiểm tra UI/email thông báo hiện hành của subscription, không đoán đã được migrate.

### 11.2. Những thay đổi có thể thấy

| Nội dung | Trải nghiệm cũ | Trải nghiệm mới/đang chuyển |
| --- | --- | --- |
| Giao diện subscription | Một số mục trong Bitbucket Workspace Plan details | Atlassian Administration/Billing accounts |
| Vai trò thanh toán | Workspace admin/billing contacts tùy mô hình | Billing admin trên billing account |
| Theo dõi usage | Workspace Pipelines billing panel | Organization → Usage → Meters và workspace breakdown |
| Hạn mức tính phí sử dụng | Theo gói/điểm quản trị cũ | Tập trung allowance ở organization theo tài liệu migration |
| Spending limit | Phụ thuộc hệ thống/gói | Organization/billing admins quản lý pay-as-you-go/spend controls |
| Payment methods | Trang workspace cũ hoặc billing cũ | Billing account/profile |
| Missed payment | Có tài liệu về downgrade xuống Free | New engine có thể **deactivate workspace** sau payment retry cycle |

**Không được tự đồng nhất “bị downgraded Free” và “bị deactivated”.** Hậu quả khi không thanh toán còn phụ thuộc billing engine mà subscription đang sử dụng.

### 11.3. Runbook chuyển đổi billing

1. Ghi current billing owner và backup owner.
2. Xác minh subscription thuộc đúng organization/billing account.
3. Đọc thông báo migration chính thức, không chỉ lời nhắn không xác thực.
4. Kiểm tra billing admins sau migration.
5. Kiểm tra phương thức thanh toán, invoice address, billing profile, tax information và email nhận thông báo.
6. Đối chiếu số users trên plan và forecast usage meters.
7. Xác minh các spending limits có còn phù hợp và đang được áp dụng đúng nơi.
8. Cập nhật runbook nội bộ **cả đường dẫn cũ và mới** trong giai đoạn chuyển.
9. Thử quyền **đọc** của hai người phụ trách; không phải thử thanh toán thật.
10. Lập lịch rà soát hóa đơn đầu tiên sau migration.

## 12. Ngoài seats: bốn usage meters có thể tạo chi phí

### 12.1. Các meter Bitbucket Cloud đang tài liệu hóa

Theo hướng dẫn quản lý gói hiện hành, Bitbucket Cloud theo dõi:

| Meter | Đơn vị | Điều làm tăng mức dùng |
| --- | --- | --- |
| **Pipelines Build Minutes** | Build minutes | Thời gian thực thi CI/CD tính theo kích thước runner |
| **Git LFS Storage** | GB lưu trữ | Binary assets được lưu bằng Git LFS |
| **Packages Storage** | GB lưu trữ | Container images và language packages lưu trong Bitbucket Packages |
| **Packages Network** | GB truyền | Download/pull packages từ registry |

**Số người dùng tính phí** và **metered usage** là hai thành phần khác nhau. Một đội có ít seats vẫn có thể tiêu tốn rất nhiều build minutes hoặc package network, trong khi một đội đông người chủ yếu review code có thể ít dùng meters.

### 12.2. Ví dụ build minutes có runner multiplier

Theo ví dụ Atlassian, thời gian tính phí bị ảnh hưởng bởi **runner size multiplier**:

~~~text
Step A chạy 5 phút trên runner size 2x
Build minutes tính = 5 × 2 = 10 phút

Step B chạy 12 phút trên runner size 1x
Build minutes tính = 12 × 1 = 12 phút

Tổng tham khảo = 22 build minutes
~~~

Ví dụ này **không phải chi phí tiền tệ**. Muốn tính hóa đơn cần lấy allowance, rates và kỳ thanh toán của gói đang dùng từ billing engine. Atlassian lưu ý builds chạy trên **self-hosted runners** không tính vào build-minute meter theo mô tả hiện hành, nhưng tổ chức vẫn phải trả chi phí host, máy ảo, network, vận hành và bảo trì runner.

### 12.3. Vì sao Packages Network dễ tăng?

~~~text
Một package có kích thước 1 GB.
Một CI job tải package 10 lần trong kỳ.
Network transfer tham khảo = 1 GB × 10 = 10 GB.
~~~

Trên thực tế có caching, layers và cách đo usage theo registry; không dùng công thức ví dụ để kết luận hóa đơn chính xác. Cần xem metered usage thực tế của Atlassian.

### 12.4. Những hoạt động không phải usage meters

Atlassian liệt kê nhiều hoạt động Git/PR thông thường **không tính thêm vào bốn meters**, chẳng hạn:

- Lưu repositories, branches, pull requests theo điều kiện gói.
- Review, comment hoặc approval PR.
- Browse code hoặc xem diff qua UI.
- Git push/pull thông thường.
- Merge checks, deployment permissions và access controls.

Tuy vậy, **người thực hiện vẫn có thể là workspace member billable**. “Không tăng metered usage” không có nghĩa user miễn phí.

### 12.5. Cách kiểm tra số dùng

**Đối với mô hình mới:**

1. Vào Atlassian Administration.
2. Chọn organization → **Usage → Meters**.
3. Chọn meter Bitbucket cần xem.
4. Kiểm tra allowance, current usage, kỳ tính và xu hướng.
5. Tìm workspace/repo đóng góp usage nếu dashboard hỗ trợ.
6. Đối chiếu với release schedule, thay đổi runner size và Pipelines runs.

**Đối với Bitbucket workspace:**

1. Mở Workspace settings.
2. Tìm **Plans and Billing** hoặc **Pipelines usage** theo trải nghiệm hiện hành.
3. Xem build minutes theo repository và run khi UI hỗ trợ.
4. Khoanh vùng job bất thường, mở pipeline details để chẩn đoán.
5. Nếu thấy usage spikes, hỏi Platform/DevOps trước khi chỉnh CI quan trọng.

Không sửa `bitbucket-pipelines.yml` hoặc tắt security scanning chỉ để giảm chi phí mà không có owner review.

## 13. Trách nhiệm kiểm soát chi phí: tránh surprise bills

### 13.1. Chi phí có hai trục

~~~text
Bitbucket Cloud cost governance
├── User-based:
│   ├── workspace members on plan
│   ├── số seats/tier và thời gian billing
│   └── changes khi onboarding/offboarding
└── Usage-based:
    ├── Pipelines Build Minutes
    ├── Git LFS Storage
    ├── Packages Storage
    └── Packages Network
~~~

Ngoài ra, một tổ chức có thể chi tiền cho runner tự quản lý, cloud registry ngoài hoặc license của ứng dụng tích hợp. Không hạch toán tất cả vào một “Bitbucket seats” rồi bỏ qua chi phí liên quan.

### 13.2. Chính sách đề xuất cho seats

1. Mọi yêu cầu thêm thành viên phải có team owner và cost center.
2. Mỗi tháng đối soát **users on plan**, không chỉ người có repo permission.
3. Chuyển group/role theo quy trình Mover.
4. Người nghỉ việc phải Remove workspace/product access sau khi chuyển ownership.
5. Nhà thầu có thời hạn access và owner kiểm tra định kỳ.
6. Rà soát bot/service identities và tránh tạo người dùng trả phí không cần thiết khi có loại access token đúng.
7. Mỗi subscription có billing owner và một backup owner.
8. Mọi thay đổi plan phải được phê duyệt về bảo mật và chi phí.

### 13.3. Chính sách đề xuất cho Pipelines/Packages

- Giảm trigger trùng lặp: branch, PR và custom triggers có thể cùng tạo nhiều runs.
- Dùng `changesets`/điều kiện chạy khi đúng về mặt chất lượng kiểm thử, không skip bước bảo mật bắt buộc.
- Dùng caching hợp lý, pin dependencies và giảm build image không cần thiết.
- Không rerun test fail cố định hàng loạt mà không điều tra.
- Xem runner size và thời gian, tránh luôn dùng cấu hình quá lớn.
- Có retention policy cho packages và Git LFS objects phù hợp, không xóa artifact đang được production sử dụng.
- Giới hạn việc download package lặp lại bằng cache được kiểm soát.
- Gắn monitoring usage spikes với owner repository, không chỉ chờ hóa đơn cuối kỳ.

### 13.4. Spend controls và cảnh báo

Ở trải nghiệm billing mới, Atlassian mô tả:

- **Organization/billing admins** có thể quản trị pay-as-you-go usage và spending limits theo quyền.
- Có usage notifications khi tiếp cận allowance/limits.
- Allowances của một số meters được theo dõi **ở cấp organization** trên những workspaces liên kết theo mô hình migration.
- Workspace admins có thể xem chi tiết tiêu thụ của repositories trong UI tương ứng.

**Spend cap có thể ảnh hưởng dịch vụ nếu ngăn vượt ngưỡng:** ví dụ pipeline quan trọng không tiếp tục được khi hết quota/allowance theo chế độ cài đặt. Cần thiết kế threshold/cảnh báo với DevOps và Finance, không đặt cap đột ngột mà thiếu kế hoạch xử lý outage.

## 14. Trách nhiệm bảo mật gắn với quản lý thành viên

### 14.1. 2SV và IP allowlisting

Bitbucket Cloud Premium có các tính năng **Access controls** như:

- Yêu cầu two-step verification (2SV) cho người truy cập private workspace content.
- Restrict access bằng IP allowlisting.
- Tùy chính sách Premium, hạn chế public content của workspace.

Kiểm tra tại **Workspace settings → Access controls** nếu plan/quyền hỗ trợ. Không nhầm một yêu cầu 2SV bảo vệ nội dung private với chính sách IAM/SSO chung của cả organization.

Nếu một người chưa đáp ứng 2SV/IP requirement, họ có thể không clone/push vào private repository dù membership tồn tại. **Không vì thế kết luận họ không chiếm seat**.

### 14.2. Service identities và tích hợp CI/CD

Khi tạo webhook, runner, OAuth consumer hoặc access token:

1. Xác định chủ sở hữu vận hành.
2. Chọn credential theo scope tối thiểu.
3. Lưu trong secret manager và thiết lập expiry/rotation.
4. Không dùng tài khoản cá nhân của người sắp nghỉ việc để làm owner duy nhất.
5. Kiểm tra danh tính đó có đang là workspace member billable hay không.
6. Khi offboarding, thu hồi các token có thể tiếp tục truy cập ngoài UI.
7. Không coi việc xóa seat là đủ để mọi webhook/runner tự ngừng.
8. Ghi liên hệ với repository, project, pipeline và dịch vụ tiêu thụ.

**Không có công thức “mỗi token = một seat”.** Một access token là credential, trong khi billable user dựa trên workspace membership của danh tính phù hợp. Cần dựa vào danh sách thực tế trong Atlassian.

### 14.3. Người ngoài tổ chức và repository công khai

- Public repositories có thể được xem bởi người ngoài mà không cần làm thành viên workspace.
- Nếu một nhà thầu được thêm làm workspace member để truy cập private repository, phải tính tới seat/budget và scope quyền.
- Không biến private source thành public chỉ để giảm seats.
- Một người ngoài được mời trực tiếp vào repository có thể trở thành member workspace tùy flow; **kiểm tra roster sau lời mời**.
- Đối với nhà thầu, xác định thời hạn và trách nhiệm xử lý dữ liệu cá nhân/điều khoản hợp đồng.

## 15. Điều gì xảy ra nếu không thanh toán đúng hạn?

Atlassian mô tả **khác nhau theo hệ thống billing**:

| Mô hình/cảnh báo | Hậu quả có thể xảy ra |
| --- | --- |
| **Billing cũ** | Subscription có thể bị downgrade về Free với giới hạn 5 users, mất một số Premium settings; private repositories có thể bị read-only khi vượt ngưỡng |
| **Billing engine mới/migrated** | Workspace có thể bị **deactivated** khi payment retry cycle đã hết và vẫn chưa thanh toán |
| **Vượt user cap Free** | Người dùng có thể không push được vào private repository; cần giảm users hoặc nâng gói |
| **Usage meter đạt giới hạn đặt ra** | Có thể bị hạn chế chạy/mở rộng hoạt động liên quan theo billing controls |

**Không tự đoán sẽ chỉ bị read-only hay sẽ bị deactivated.** Billing admin phải kiểm tra notification, subscription engine và chính sách hiện hành; nếu cần, liên hệ Atlassian Support để xử lý.

### 15.1. Runbook phòng sự cố thanh toán

1. Xác định billing admin chính và dự phòng, có ít nhất hai người theo khuyến nghị Atlassian.
2. Xác minh payment method chưa hết hạn, billing address và invoice recipient.
3. Theo dõi email/payment notifications, payment retry và hạn cuối theo subscription.
4. Rà soát số billable users trước khi gia hạn/đổi tier.
5. Theo dõi usage meters và overages để tránh biến động bất ngờ.
6. Nếu payment lỗi, báo Finance và billing admin ngay, không chờ repository bị hạn chế.
7. Không cho developer tự nhập thẻ cá nhân hoặc tạo workspace trả phí mới như biện pháp “cứu” không được duyệt.
8. Nếu dịch vụ đã bị hạn chế, làm việc qua billing admin/Support và đánh giá tác động tới CI, deployment và code collaboration.
9. Sau khôi phục, xác minh subscription, repository write, branch protections, pipelines và billing contacts.

## 16. Quy trình quản trị định kỳ trong tổ chức

### 16.1. Lịch đề xuất

| Chu kỳ | Công việc | Owner |
| --- | --- | --- |
| **Ngay khi có Joiner/Mover/Leaver** | Cấp hoặc thu hồi workspace/product/repository permissions | IAM + Team owner |
| **Hàng tuần** | Review pending invites, contractors, quyền admin phát sinh | Workspace owner |
| **Hàng tháng** | Export roster, reconcile seats, kiểm tra usage/overages | Workspace admin + FinOps |
| **Trước kỳ hóa đơn** | Kiểm tra payment/plan/allowance/contacts | Billing admin |
| **Hàng quý** | Access recertification, roles/admin, bot credentials, repo group defaults | Security + Project owners |
| **Trước migration/đổi gói** | Tính impact feature/budget, kiểm tra billing engine | Finance + Platform |
| **Sau incident** | Thu hồi quyền tạm, kiểm tra secrets và cập nhật runbook | Incident owner |

Đây là lịch mẫu, không phải chu kỳ bắt buộc của Atlassian. Tổ chức có thể chọn thời hạn nghiêm hơn theo dữ liệu và quy định kiểm toán.

### 16.2. Bộ tài liệu nên lưu (không chứa bí mật)

- Danh sách workspace → subscription/billing account reference.
- Workspace owner + backup owner.
- Billing admin(s) + backup contacts.
- RACI của IAM/Finance/Platform.
- Danh sách groups và định nghĩa quyền mặc định.
- Quy trình Joiner/Mover/Leaver có approval.
- Report seats và usage meters theo kỳ.
- Log các thay đổi plan/payment/permissions.
- Token/service identity inventory **chỉ ghi ID, owner, scope, expiry, không ghi secret**.
- Bằng chứng onboarding/offboarding thành công.

### 16.3. Khi một người giữ cả quyền repo admin và billing admin

Không nhất thiết phải cấm tuyệt đối, nhất là tổ chức nhỏ. Nhưng nên:

1. Có ít nhất hai người có thể xử lý billing nếu một người nghỉ việc.
2. Không để một cá nhân tự phê duyệt và tự thực hiện mọi thay đổi quan trọng.
3. Lưu audit của plan changes và permission grants.
4. Thực hiện quarterly access review.
5. Dùng MFA/2SV phù hợp và bảo vệ tài khoản đặc quyền.
6. Xác minh khi chuyển owner đã bàn giao cả phần kỹ thuật lẫn tài chính.

## 17. Bài thực hành A — Kiểm toán seats khi có thành viên không còn repo access

**Không thao tác trực tiếp trên workspace công ty.** Dùng dữ liệu giả lập sau:

~~~csv
alias,workspace_member,group,repo_permission,last_login_days_ago
an,true,backend-dev,orders-api:Write,1
binh,true,reviewers,orders-api:Read,8
chi,true,admins,orders-api:Admin,3
dung,true,onboarding,None,92
em,true,mobile-dev,mobile-app:Write,12
phuc,true,legacy-group,None,150
~~~

### Yêu cầu

1. Đếm tổng **workspace members**.
2. Đếm số người có direct/known repository access theo bảng.
3. Nếu workspace đang ở Free plan, đã vượt ngưỡng 5 users chưa?
4. Dung và Phuc không có repo access: họ còn được tính seat không?
5. Nếu admin chỉ xóa group `legacy-group`, có chắc đã giải phóng seat của Phuc không?
6. Cần yêu cầu owner xác minh điều gì trước khi thu hồi Dung/Phuc?
7. Nếu một trong hai là chủ sở hữu token CI hoặc webhook, cần bàn giao những gì?
8. Sau thao tác Remove workspace/product access được duyệt, bạn sẽ đối chiếu bằng màn hình/report nào?
9. Viết tóm tắt cho Finance dưới dạng “số seat đang dùng – rủi ro – hành động đề xuất”.
10. Giải thích vì sao báo cáo này không chứa thông tin thật của người dùng.

### Gợi ý lời giải

~~~text
Workspace members = 6
Người có repo permission ghi trong bảng = 4
Free plan threshold = 5
Kết luận = Vượt 1 người theo định nghĩa seat.

Dung và Phuc vẫn thuộc workspace ⇒ vẫn nằm trong tập billable.
Chỉ xóa group/permission chưa đảm bảo giảm seat.
Cần owner xác nhận nhu cầu, transfer ownership, rồi Remove
workspace membership/product access nếu không còn cần.
~~~

**Tiêu chí đạt:** Người học phân biệt được **ACL của một repo** và **membership ở workspace**, không xóa người chỉ vì last login lâu.

## 18. Bài thực hành B — Thiết kế quyền và RACI cho nhóm mới

### Bối cảnh

Một công ty tạo workspace `team-platform` với:

- 1 Platform owner.
- 3 Backend developers.
- 2 QA reviewers.
- 1 contractor chỉ hỗ trợ kiểm tra PR của `orders-api` trong một tháng.
- 1 Finance representative phụ trách invoices nhưng **không cần đọc source code**.

### Nhiệm vụ

1. Xác định ai **cần là workspace member** để làm công việc Bitbucket; không mời Finance vào workspace chỉ để xem hóa đơn nếu billing-admin role đủ.
2. Tạo groups tương ứng Developer, Reviewer, Contractor, Admin với quyền tối thiểu.
3. Đặt default group sao cho không tự động cấp Write vào mọi repository.
4. Thiết kế quyền `orders-api` (Read/Write/Admin).
5. Chỉ định owner phê duyệt quyền contractor và ngày hết hạn.
6. Định danh **workspace admin** và **billing admin** độc lập.
7. Nêu quy trình khi contractor kết thúc hợp đồng.
8. Nêu hậu quả nếu Finance có billing admin nhưng không phải workspace member.
9. Lập RACI cho thêm seat, đổi plan, xử lý failed payments.
10. Thiết kế cách kiểm tra sau onboarding: User directory/product access và Repository permissions.

### Mẫu đáp án

| Vai trò | Workspace membership | Repository access | Billing role |
| --- | --- | --- | --- |
| Platform owner | Có | Admin khi cần | Không bắt buộc |
| Backend developer | Có | Write `orders-api` | Không |
| QA reviewer | Có | Read hoặc Write theo policy | Không |
| Contractor | Có trong thời hạn hợp đồng | Read hẹp vào `orders-api` | Không |
| Finance rep | **Không bắt buộc** nếu không dùng Bitbucket | Không | Billing admin trong Atlassian Billing |

**Giá trị quản trị:** Một người có trách nhiệm thanh toán không nhất thiết phải tiêu tốn seat Bitbucket chỉ để nhận hóa đơn. Tuy nhiên, hãy kiểm tra chính sách Atlassian/account và quyền tương ứng của organization.

## 19. Bài thực hành C — Đối soát seat và usage khi chi phí tăng

### Bối cảnh giả lập

Workspace `team-platform` dùng một gói trả phí. Trong kỳ báo cáo:

~~~text
Tháng trước: 12 workspace members
Tháng này:   15 workspace members

Pipelines:
  Test A: 15 phút trên runner 2x, chạy 6 lần
  Test B: 10 phút trên runner 1x, chạy 8 lần
  Self-hosted job: 25 phút, chạy 4 lần

Packages:
  6 GB lưu trữ package
  20 GB truyền qua registry
Git LFS:
  30 GB stored
~~~

### Yêu cầu

1. Số workspace members tăng bao nhiêu?
2. Tính **build minutes** tham khảo của Test A và Test B.
3. Vì sao thời gian của self-hosted job không tự được cộng vào Pipelines build-minute meter theo mô tả Atlassian?
4. Vì sao vẫn phải dự trù hạ tầng cho self-hosted runner?
5. Meter nào ghi nhận 6 GB storage và 20 GB registry transfer?
6. Nếu build minute usage tăng do workflow PR và branch chạy trùng, đội nào cần điều tra?
7. Vì sao không thể tính hóa đơn cuối cùng khi chưa biết allowance, cycle, rates và tier?
8. Ai có quyền kiểm tra invoices/payment method, ai nên xem repository pipeline run?
9. Cần báo động khi nào để không chờ đến payment retry thất bại?
10. Đề xuất hai cách tối ưu chi phí **không làm mất security checks bắt buộc**.

### Gợi ý tính toán

~~~text
Thành viên tăng = 15 - 12 = 3 users.

Test A:
  15 phút × runner size 2 × 6 runs = 180 build minutes.

Test B:
  10 phút × runner size 1 × 8 runs = 80 build minutes.

Tổng hai loại cloud steps = 260 build minutes.

Self-hosted:
  25 phút × 4 runs = 100 phút thực thi trên host,
  không tự cộng vào meter cloud build minutes theo mô tả hiện hành,
  nhưng vẫn có chi phí máy và vận hành.

Metered values khác:
  Packages Storage = 6 GB
  Packages Network = 20 GB
  Git LFS Storage = 30 GB
~~~

**Lưu ý:** Đây là dữ liệu học tập, chưa tính included allowances, bậc subscription, các run khác, caching, shared allowance, currency/tax hoặc hóa đơn thực tế.

## 20. Tình huống xử lý sự cố phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Người bị xóa quyền repo vẫn có trên Users on plan | Còn workspace membership/group | Kiểm tra User directory/product access, không chỉ repo ACL |
| Free plan vượt 5 users, push thất bại | Vượt user cap | Kiểm kê members, giảm đúng membership hoặc duyệt nâng gói |
| Không thấy User groups trong Bitbucket | Workspace dùng centralized user management | Mở User management ở Atlassian Admin |
| Không có nút Remove user | Thiếu workspace/user access admin hoặc đặc thù workspace | Hỏi admin đúng role; kiểm tra workspace cá nhân |
| Mời người mới nhưng họ thấy quá nhiều repos | Default group có quyền rộng | Sửa default, thu hồi quyền ngoài nhu cầu, review repo/project groups |
| Xóa người khỏi group nhưng vẫn xem được mã | Có quyền qua group khác/project/direct grant | Kiểm tra toàn bộ effective permissions |
| Người có quyền Read vẫn không clone private repo | Premium 2SV/IP allowlist, chưa đáp ứng access control | Kiểm tra điều kiện và hướng dẫn người dùng |
| Workspace admin không thấy hóa đơn | Không có billing-admin role trên improved engine | Hỏi org admin/billing admin |
| Finance có billing admin nhưng không thấy repository | Billing role không phải repo access | Không cấp source access chỉ để xử lý hóa đơn |
| Org admin không sửa được thẻ thanh toán | Thiếu billing-admin role | Cấp đúng role sau approval |
| Billing bị chuyển sang trang khác | Subscription đang migration | Kiểm tra billing account và thông báo Atlassian |
| Bill cao dù không thêm seats | Build minutes/LFS/Packages overage | Xem Usage → Meters và workspace breakdown |
| Build minutes tăng bất thường | Rerun loop, PR/branch triggers trùng, runner size lớn | Mở repository pipeline history, tối ưu có review |
| Không thấy usage trên workspace | Meter được quản lý ở organization hoặc thiếu quyền | Kiểm tra new billing UI và role |
| Thanh toán thất bại | Payment method/credit line/hóa đơn chưa xử lý | Billing admin/Finance xử lý trước deadline |
| Workspace bị read-only/deactivated | Free cap hoặc payment failure khác nhau theo billing engine | Xác minh subscription, liên hệ Support |
| Ngày login cũ nhưng người vẫn cần quyền | User seasonal/on-call | Owner xác minh trước khi remove |
| Token của người nghỉ việc còn dùng trong CI | Offboarding chỉ xóa UI access | Rotate/revoke theo credential inventory |
| Không thể xóa chủ personal workspace | Ràng buộc personal workspace cũ | Đánh giá transfer repo, không xóa account tùy tiện |
| Report CSV chứa email bị chia sẻ rộng | Quy trình export thiếu bảo vệ dữ liệu | Giới hạn quyền, xóa bản sao, xử lý incident theo policy |

### Cây quyết định chẩn đoán

~~~text
Vấn đề liên quan thành viên hay chi phí?
│
├── Thành viên không đúng quyền
│   ├── Người đó còn là workspace member?
│   ├── Thuộc group nào, quyền project/repository nào?
│   ├── Legacy User directory hay Atlassian Administration?
│   └── Cần Mover, Leaver hoặc chỉ giảm một quyền?
│
├── Số seats vượt mức
│   ├── Kiểm tra Users on plan / product access.
│   ├── Có người không còn cần workspace không?
│   ├── Có bot/contractor hoặc nhóm rỗng quyền repo nhưng còn membership?
│   └── Có phê duyệt Remove hoặc tăng plan chưa?
│
└── Hóa đơn/usage bất thường
    ├── Billing engine cũ hay mới?
    ├── Có billing admin đủ quyền không?
    ├── User count/tier/cycle có thay đổi?
    ├── Meters: Pipelines, LFS, Packages Storage/Network?
    └── Có spend limit, cảnh báo và runbook payment failure?
~~~

## 21. Câu hỏi tự kiểm tra

1. Workspace member và repository Read user là hai khái niệm giống hay khác?
2. Bitbucket Cloud định nghĩa billable user theo hoạt động Git hay workspace membership?
3. Xóa quyền Write khỏi một repo có chắc giảm user count trên plan không?
4. Người ở hai groups trong cùng workspace có phải hai seats không?
5. Người không còn quyền repository nào nhưng vẫn thuộc workspace có được tính vào plan không?
6. Ngưỡng users của Free plan theo tài liệu hiện hành là bao nhiêu?
7. Vì sao public repository có nhiều người truy cập không có nghĩa tất cả đều là workspace members?
8. Quyền Read/Write/Admin khác nhau thế nào đối với repository?
9. Default group có thể gây rủi ro gì khi mời người mới?
10. Quyền group trên repository mới và hiện có có phải luôn được thay đổi cùng lúc?
11. Khi nào dùng Bitbucket.org User directory, khi nào dùng Atlassian Administration?
12. Vai trò nào có thể thu hồi product access trong centralized user management?
13. Vì sao xóa quyền repo chưa đủ để offboard người nghỉ việc?
14. Bạn phải chuyển giao những gì trước khi remove một workspace admin?
15. Vì sao CSV export phải được bảo vệ như dữ liệu cá nhân?
16. Workspace admin có tự xem, trả mọi hóa đơn trong improved billing không?
17. Billing admin có tự được đọc mọi repository code không?
18. Vì sao nên có ít nhất hai billing admins?
19. Ngày 26/10/2026 và cuối tháng 03/2027 liên quan tới thay đổi nào?
20. Vì sao “new user management” và “new billing engine” phải kiểm tra độc lập?
21. Bốn Bitbucket usage meters là gì?
22. Step 5 phút trên runner size 2x tính bao nhiêu build minutes?
23. Self-hosted runner không tính build minutes theo tài liệu có nghĩa là không mất chi phí không?
24. Mất thanh toán trên billing engine mới có thể gây hậu quả gì?
25. Vì sao không tự động xóa user chỉ dựa vào last login?
26. Khi contractor hết hợp đồng, cần kiểm tra groups, tokens và owners như thế nào?
27. Nhóm Finance cần đọc invoice có bắt buộc là workspace member không?
28. Một người có 2SV không đạt yêu cầu có thể vẫn chiếm seat không?
29. Vì sao không giảm chi phí bằng cách tắt security tests bắt buộc?
30. Ai nên chịu trách nhiệm hành động khi có spike về Packages Network?

### Gợi ý đáp án chính

- **Câu 2:** Workspace membership theo danh sách user của Bitbucket plan.
- **Câu 3:** Không. Cần xét còn workspace membership/product access hay không.
- **Câu 4:** Không đếm trùng danh tính vì nhiều groups.
- **Câu 5:** Có thể vẫn billable vì còn member.
- **Câu 6:** 5 users.
- **Câu 9:** New member có thể nhận quyền vào repo quá rộng.
- **Câu 12:** User access admin hoặc vai trò được ủy quyền thích hợp.
- **Câu 13:** Người vẫn còn workspace membership và credentials/quyền khác.
- **Câu 17:** Không; billing permissions và repo permissions khác nhau.
- **Câu 18:** Tránh mất khả năng truy cập billing nếu một người vắng mặt.
- **Câu 19:** Rollout pay-as-you-go billing cho monthly Bitbucket subscriptions.
- **Câu 21:** Pipelines Build Minutes, Git LFS Storage, Packages Storage, Packages Network.
- **Câu 22:** 10 build minutes.
- **Câu 23:** Không; host, cloud VM, vận hành và bảo trì vẫn có chi phí.
- **Câu 24:** Workspace có thể bị deactivated sau retry cycle.
- **Câu 27:** Không bắt buộc nếu billing-admin role đã đủ để xử lý nhu cầu.

## 22. Checklist trước khi chốt kỳ quản trị Cloud

- [ ] Tôi đã xác định workspace đang dùng legacy hay centralized user management.
- [ ] Tôi có danh sách members trên plan chứ không chỉ danh sách người có repo access.
- [ ] Tôi không nhầm group/repository ACL với billable seat.
- [ ] Tôi biết user nào là contractor, seasonal account, bot hoặc không còn nhu cầu.
- [ ] Mọi lời mời mới có team owner, purpose, level, thời hạn và budget approval.
- [ ] Default group không cấp quyền Admin/Write rộng ngoài chủ ý.
- [ ] Repository/project groups và direct grants được rà soát đầy đủ.
- [ ] Không còn quyền Write/Admin chưa được phê duyệt.
- [ ] Với người nghỉ việc, đã thu hồi **workspace/product access**, không chỉ repo permissions.
- [ ] Credentials/runner/webhook/service integrations của người nghỉ việc đã được bàn giao hoặc thu hồi.
- [ ] User directory/export có quyền xem giới hạn và retention rõ ràng.
- [ ] Tổ chức có workspace admin và backup owner.
- [ ] Tổ chức có billing admin và backup (nên ít nhất hai).
- [ ] Tôi đã xác định đúng billing account/profile/subscription và cost center.
- [ ] Tôi đã kiểm tra số users, plan/tier, billing cycle và forecast.
- [ ] Tôi biết subscription đang dùng old hay improved billing engine.
- [ ] Tôi đã xem bốn usage meters và xu hướng theo repo/workspace/organization.
- [ ] Tôi biết mức spending controls/alerts và tác động nếu chạm giới hạn.
- [ ] Payment method, sold-to address, invoice recipients được Finance xác nhận.
- [ ] Có runbook xử lý payment failure trước khi workspace bị hạn chế.
- [ ] Không dùng dữ liệu thanh toán/PII trong repository, PR comments hoặc CI logs.
- [ ] Premium Access controls được bật và kiểm chứng nếu chính sách yêu cầu.
- [ ] Thay đổi seats/plan/permissions đã có audit trail và approval.
- [ ] Tôi không đổi gói, thẻ thanh toán hoặc xóa người trên workspace thật chỉ để thử bài học.

## Tài liệu Atlassian chính thức

- [Bitbucket Cloud — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): định nghĩa billable workspace member, Free 5-user limit, user directory, usage meters và migration billing giai đoạn 2026–2027.
- [Bitbucket Cloud — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): thêm thành viên, default groups, project/repository permissions và View access.
- [Bitbucket Cloud — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): group permissions, default group và ảnh hưởng tới repository hiện có/mới.
- [Bitbucket Cloud — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): quyền Read/Write/Admin và cấp quyền trực tiếp.
- [Bitbucket Cloud — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): quyền project Read/Write/Create/Admin.
- [Bitbucket KB — Removing users from a workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/): hai cách Remove user theo legacy và Atlassian Administration.
- [Bitbucket KB — User removed from repo still listed on plan](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-removing-users-from-project-or-repository-settings-still-shows-under-users-on-plan/): vì sao workspace member vẫn billable.
- [Bitbucket KB — Push failed due to user limit](https://support.atlassian.com/bitbucket-cloud/kb/fix-error-your-push-failed-because-the-account-has-exceeded-its-user-limit/): triệu chứng và hướng khôi phục khi vượt giới hạn user.
- [Bitbucket Cloud — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): workspace, Atlassian Administration và phân quyền admin.
- [Bitbucket Cloud — Control access to private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): 2SV, IP allowlisting và Premium policies.
- [Atlassian — Understand billing administration](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-administration/): billing admin, billing account, liên hệ và yêu cầu backup owners.
- [Atlassian — Billing permissions by role](https://support.atlassian.com/subscriptions-and-billing/docs/billing-permissions-by-role/): bảng quyền đối với invoices, methods, plan, organization/site admins.
- [Atlassian — Understand billing accounts](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-accounts/): cơ chế billing account trong trải nghiệm mới.
- [Atlassian — Manage billing profiles](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-profiles/): payment method và sold-to address.
- [Atlassian — Manage payment methods](https://support.atlassian.com/subscriptions-and-billing/docs/manage-payment-methods/): quyền billing admin và cách cập nhật thẻ.
- [Atlassian — Unable to make payments](https://support.atlassian.com/subscriptions-and-billing/docs/unable-to-make-payments/): tác động payment failure khác nhau theo billing engine.

> **Ghi nhớ:** Quản trị Cloud hiệu quả phải đối chiếu đồng thời **“ai là thành viên workspace?”**, **“họ thực sự có quyền gì?”** và **“ai chịu trách nhiệm thanh toán cho quyền truy cập và tài nguyên đã sử dụng?”**. Xóa quyền repository chưa chắc giải phóng một seat; billing admin không tự là repo admin; và một workspace ít người vẫn có thể phát sinh chi phí CI/CD lớn. Giữ quy trình Joiner/Mover/Leaver, least privilege, billing ownership dự phòng và định kỳ rà soát users cùng usage meters để tổ chức cộng tác an toàn, ổn định và có trách nhiệm.
